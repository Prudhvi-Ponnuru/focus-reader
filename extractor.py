"""Extract document text in page/slide/body order without sending it to an API."""
from __future__ import annotations

from dataclasses import dataclass, field
from html.parser import HTMLParser
from io import BytesIO
from pathlib import PurePosixPath
import csv
import posixpath
import re
import zipfile

from source_preview import SourceBuilder, pdf_source, text_sections

MAX_FILE_BYTES = 50 * 1024 * 1024
MAX_WORDS = 300_000
MAX_ZIP_EXPANDED = 250 * 1024 * 1024
SUPPORTED = ("pdf", "pptx", "docx", "txt", "md", "csv", "tsv", "xlsx", "html", "htm", "epub", "odt")


@dataclass
class Document:
    words: list[str]
    warnings: list[str]
    kind: str
    pages: list[dict] = field(default_factory=list)


def _decode(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _check_zip(data: bytes) -> None:
    with zipfile.ZipFile(BytesIO(data)) as archive:
        entries = archive.infolist()
        if len(entries) > 20_000 or sum(e.file_size for e in entries) > MAX_ZIP_EXPANDED:
            raise ValueError("The document expands beyond the safe processing limit.")


class _HTMLText(HTMLParser):
    BLOCKS = set("address article aside blockquote br dd div dl dt figcaption figure footer h1 h2 h3 h4 h5 h6 header hr li main nav ol p pre section table td th tr ul".split())
    HIDDEN = {"script", "style", "head", "noscript", "template", "svg"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in self.HIDDEN:
            self.hidden.append(tag)
        if not self.hidden and tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if self.hidden and self.hidden[-1] == tag:
            self.hidden.pop()
        if not self.hidden and tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def _html_text(text: str) -> str:
    parser = _HTMLText()
    parser.feed(text)
    parser.close()
    return "".join(parser.parts)


def _docx(data: bytes) -> str:
    from docx import Document as WordDocument
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    doc = WordDocument(BytesIO(data))
    parts = []

    def walk(container):
        for item in container.iter_inner_content():
            if isinstance(item, Paragraph):
                parts.append(item.text)
            elif isinstance(item, Table):
                seen = set()
                for row in item.rows:
                    for cell in row.cells:
                        if cell._tc not in seen:
                            seen.add(cell._tc)
                            walk(cell)

    walk(doc)
    return "\n".join(parts)


def _pptx(data: bytes) -> SourceBuilder:
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    presentation = Presentation(BytesIO(data))
    builder = SourceBuilder(MAX_WORDS)
    parts = []

    def visit(shapes):
        # Respect the shape sequence saved in the presentation.
        for shape in shapes:
            if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                visit(shape.shapes)
            elif shape.has_table:
                for row in shape.table.rows:
                    for cell in row.cells:
                        if not cell.is_spanned:
                            parts.append(cell.text)
            elif shape.has_text_frame:
                parts.extend(p.text for p in shape.text_frame.paragraphs)

    total = len(presentation.slides)
    for i, slide in enumerate(presentation.slides):
        parts.clear()
        visit(slide.shapes)
        builder.add_page(f"Slide {i+1} of {total}", [(part, None) for part in parts])
    return builder


def _xlsx(data: bytes) -> str:
    from openpyxl import load_workbook
    workbook = load_workbook(BytesIO(data), read_only=True, data_only=True, keep_links=False)
    parts = []
    try:
        for sheet in workbook:
            if sheet.sheet_state != "visible":
                continue
            for row in sheet.iter_rows(values_only=True):
                parts.append(" ".join(str(v) for v in row if v is not None))
    finally:
        workbook.close()
    return "\n".join(parts)


def _epub(data: bytes) -> str:
    from defusedxml.ElementTree import fromstring
    with zipfile.ZipFile(BytesIO(data)) as archive:
        container = fromstring(archive.read("META-INF/container.xml"))
        rootfile = container.find(".//{*}rootfile")
        if rootfile is None:
            raise ValueError("Could not locate the EPUB book manifest.")
        opf = rootfile.attrib["full-path"]
        package = fromstring(archive.read(opf))
        manifest = {item.attrib["id"]: item.attrib["href"] for item in package.findall(".//{*}manifest/{*}item")}
        from urllib.parse import unquote, urlsplit
        parts = []
        for itemref in package.findall(".//{*}spine/{*}itemref"):
            if itemref.get("linear") == "no":
                continue
            href = manifest.get(itemref.get("idref", ""))
            if href:
                path = posixpath.normpath(posixpath.join(posixpath.dirname(opf), unquote(urlsplit(href).path)))
                parts.append(_html_text(_decode(archive.read(path))))
        return "\n".join(parts)


def _odt(data: bytes) -> str:
    from defusedxml.ElementTree import fromstring
    with zipfile.ZipFile(BytesIO(data)) as archive:
        root = fromstring(archive.read("content.xml"))
    body = root.find(".//{*}body/{*}text")
    if body is None:
        return ""
    parts = []
    ns = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
    paragraph_tags = {f"{{{ns}}}p", f"{{{ns}}}h"}

    def inline(element):
        out = [element.text or ""]
        for child in element:
            if child.tag == f"{{{ns}}}s":
                out.append(" " * min(int(child.get(f"{{{ns}}}c", "1")), 1000))
            elif child.tag in {f"{{{ns}}}tab", f"{{{ns}}}line-break"}:
                out.append(" ")
            else:
                out.append(inline(child))
            out.append(child.tail or "")
        return "".join(out)

    def walk(element):
        if element.tag in paragraph_tags:
            parts.append(inline(element))
        else:
            for child in element:
                walk(child)

    walk(body)
    return "\n".join(parts)


def extract_document(filename: str, data: bytes) -> Document:
    if not data:
        raise ValueError("The uploaded file is empty.")
    if len(data) > MAX_FILE_BYTES:
        raise ValueError("The file exceeds the 50 MB upload limit.")
    ext = PurePosixPath(filename).suffix.lower().lstrip(".")
    if ext not in SUPPORTED:
        raise ValueError("Unsupported format. Convert legacy DOC or PPT files to DOCX, PPTX or PDF first.")
    if ext in {"docx", "pptx", "xlsx", "epub", "odt"}:
        _check_zip(data)
    warnings: list[str] = []
    builder = None
    if ext == "pdf":
        builder, warnings = pdf_source(data, MAX_WORDS)
    elif ext == "docx":
        text = _docx(data)
        warnings.append("Main document paragraphs and tables are included; headers, footers, text boxes and images are not extracted.")
    elif ext == "pptx":
        builder = _pptx(data)
        warnings.append("Slides are read in slide order and stored shape order. Images, charts and speaker notes are not extracted.")
    elif ext == "xlsx":
        text = _xlsx(data)
        warnings.append("Visible worksheets are read row by row; formulas without cached results are omitted.")
    elif ext in {"html", "htm"}:
        text = _html_text(_decode(data))
    elif ext == "epub":
        text = _epub(data)
    elif ext == "odt":
        text = _odt(data)
    elif ext in {"csv", "tsv"}:
        decoded = _decode(data)
        delimiter = "\t" if ext == "tsv" else ","
        if ext == "csv":
            try:
                delimiter = csv.Sniffer().sniff(decoded[:8192], delimiters=",;\t|").delimiter
            except csv.Error:
                pass
        text = "\n".join(" ".join(row) for row in csv.reader(decoded.splitlines(keepends=True), delimiter=delimiter))
    else:
        text = _decode(data)
    # The same source map produces the word stream and the preview, avoiding drift.
    if builder is None:
        builder = text_sections(text, MAX_WORDS)
    if not builder.words:
        extra = " If this is a scanned PDF, run OCR first." if ext == "pdf" else ""
        raise ValueError("No readable text was found." + extra)
    return Document(builder.words, warnings, ext.upper(), builder.pages)
