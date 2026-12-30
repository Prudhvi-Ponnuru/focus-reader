"""Compact source map. The reader and preview share the same word indices."""
from __future__ import annotations
import base64
import re

MAX_PREVIEW_BYTES = 16 * 1024 * 1024  # raw compressed PDF images, bounded per document


class SourceBuilder:
    def __init__(self, max_words=300_000):
        self.max_words = max_words
        self.words = []
        self.pages = []

    def add_page(self, label, blocks, image=None):
        start = len(self.words)
        paragraphs = []
        for text, bbox in blocks:
            tokens = re.findall(r'\S+', text)
            if not tokens:
                continue
            if len(self.words) + len(tokens) > self.max_words:
                raise ValueError(f"The document contains more than {self.max_words:,} words. Split it into smaller sections first.")
            # Long blocks remain one passage, with a bounded browser DOM.
            for i in range(0, len(tokens), 350):
                pstart = len(self.words)
                self.words.extend(tokens[i:i+350])
                paragraph = {'start': pstart, 'end': len(self.words)}
                if bbox is not None:
                    paragraph['box'] = bbox
                paragraphs.append(paragraph)
        if paragraphs:
            page = {'label': label, 'start': start, 'end': len(self.words), 'paragraphs': paragraphs}
            if image:
                page['image'] = image
            self.pages.append(page)
            return page
        return None


def text_sections(text, max_words=300_000, size=350):
    """Logical sections, never represented as physical Word/HTML page numbers."""
    builder = SourceBuilder(max_words)
    group = []
    count = 0
    def flush():
        nonlocal group, count
        if group:
            builder.add_page(f'Section {len(builder.pages)+1}', group)
        group, count = [], 0
    for line in text.splitlines():
        tokens = re.findall(r'\S+', line)
        offset = 0
        while offset < len(tokens):
            take = min(size-count, len(tokens)-offset)
            group.append((' '.join(tokens[offset:offset+take]), None))
            offset += take
            count += take
            if count >= size:
                flush()
    flush()
    for page in builder.pages:
        page['label'] += f' of {len(builder.pages)}'
    return builder


def pdf_source(data, max_words=300_000):
    import pymupdf
    builder = SourceBuilder(max_words)
    empty, missing_images = [], 0
    image_bytes = 0
    with pymupdf.open(stream=data, filetype='pdf') as doc:
        if doc.needs_pass:
            raise ValueError('This PDF is password-protected. Unlock it locally first.')
        total = len(doc)
        # Adjust resolution for long books. Rasterize a small original-page preview,
        # never a full-resolution copy of every page. Only the current image is decoded by the browser.
        dimension = max(300, min(760, int(760 * (350 / max(350, total))**.5)))
        for i, page in enumerate(doc):
            rect = page.rect
            blocks = []
            for block in page.get_text('blocks', sort=True):
                if block[6] != 0 or not block[4].strip():
                    continue
                r = pymupdf.Rect(block[:4]) * page.rotation_matrix
                r = r & rect
                box = None
                if not r.is_empty and rect.width > 0 and rect.height > 0:
                    box = [round(max(0, min(1, v)), 5) for v in ((r.x0-rect.x0)/rect.width, (r.y0-rect.y0)/rect.height, (r.x1-rect.x0)/rect.width, (r.y1-rect.y0)/rect.height)]
                blocks.append((block[4], box))
            mapped = builder.add_page(f'Page {i+1} of {total}', blocks)
            if mapped is None:
                empty.append(i+1)
                continue
            if image_bytes < MAX_PREVIEW_BYTES and rect.width > 0 and rect.height > 0:
                try:
                    scale = min(1.5, dimension / max(rect.width, rect.height))
                    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale,scale), colorspace=pymupdf.csRGB, alpha=False, annots=False)
                    jpeg = pix.tobytes('jpeg', jpg_quality=66)
                    if image_bytes + len(jpeg) <= MAX_PREVIEW_BYTES:
                        image_bytes += len(jpeg)
                        mapped['image'] = 'data:image/jpeg;base64,' + base64.b64encode(jpeg).decode('ascii')
                        mapped['width'], mapped['height'] = pix.width, pix.height
                except Exception:
                    # Text preview still follows the exact source range if rasterization fails.
                    pass
            if 'image' not in mapped:
                missing_images += 1
    warnings = ['PDF reading order is estimated from text-block positions; complex columns, tables and scans may need preprocessing. A source passage is a PDF text block, which may not exactly match a semantic paragraph.']
    if empty:
        shown = ', '.join(str(n) for n in empty[:12])
        warnings.append(f"No selectable text on {len(empty)} PDF page(s) ({shown}{', ...' if len(empty)>12 else ''}). Image-only text requires OCR before upload.")
    if missing_images:
        warnings.append(f'{missing_images} readable PDF page(s) use extracted-text previews because page rendering failed or the image size budget was reached.')
    return builder, warnings
