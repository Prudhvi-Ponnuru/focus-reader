# Focus Reader 3.0

A lightweight, local Streamlit app using rapid serial visual presentation (RSVP): one word at a time, with the middle letter aligned to a stationary red focal point. The app runs its player in the browser so it does not need a Streamlit rerun for each word.

## Install and run (Windows)

1. Extract the ZIP to a folder, open that folder in PowerShell, and check that Python 3.10 or newer is installed (`py --version`). Python 3.11 or 3.12 is recommended.
2. Double-click `run_windows.bat` to create a local virtual environment, install dependencies on first launch, and start the app. Alternatively, run these commands from the extracted `focus_reader` directory:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open http://localhost:8501 if the browser does not open automatically. To stop, press Ctrl+C in the terminal. The virtual environment commands do not require changing PowerShell execution policy.

### macOS / Linux

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

## What's new in 3.0: Live Source Preview

- **Live PDF page preview:** Desktop mode automatically shows a small image of the original PDF page above the fixed red-letter reader. The source block is outlined in red, with the physical page number and current passage number. The text stream and source preview use the same indexed source ranges, including when you pause, seek, restart, or advance between pages.
- **Enlarged active passage:** Read the current source passage in larger text on the right of the page thumbnail. The current word is underlined and automatically scrolled into view. It is extracted text, not a zoomed crop of the original typesetting.
- **Enlarge:** Pause playback and inspect a larger view of the current page with the source block highlighted. Close the dialog and press Play to resume. For non-PDF formats, Enlarge opens the corresponding extracted-text section.
- **Navigation:** The arrows in the source preview jump to the beginning of the previous or next readable page/slide/section. Blank or image-only pages with no extracted text are skipped, but original PDF page numbers and PowerPoint slide numbers remain accurate.
- **Show or hide:** The source preview is open by default in Desktop mode and closed by default in Mobile mode. Click Source preview / Hide preview (or press P while focus is in the player) to switch it on/off. Hide controls also hides the source preview for distraction-free desktop reading. The middle focal letter stays centered.
- **Large documents:** PDF thumbnails are compressed and their total compressed image data is capped at 16 MiB before base64 encoding. The app prepares thumbnails on upload, and the browser only renders the current page image. Pages beyond the image budget or pages that cannot be rasterized use a clearly labeled extracted-text preview. Each source passage is capped at 350 words for responsive rendering. The 300,000-word and 50 MB upload limits remain unchanged.
- **Other formats:** PowerPoint retains actual slide numbering and displays extracted slide text; Word, Excel, EPUB, HTML and other formats display logical sections of extracted text (up to 350 words) rather than simulated physical page numbers. Export a document to PDF before upload if original visual page layout is required.
- **Audio:** The existing V2 voice-following mode is unchanged. The visual mode follows the WPM timer; voice mode follows browser speech boundaries and reports actual observed WPM. It cannot guarantee high-speed speech.

## What's new in 2.0

- **Desktop mode:** a full-screen dark reading stage, with the red focal letter at the center of the viewport. Switch back to Mobile mode at any time without resetting the document position, WPM, or playback. If a browser blocks fullscreen, the desktop layout still works in the embedded player; the Full screen button retries.
- **Mobile mode:** the original compact square reading panel, with all controls below it.
- **Hide controls:** click Hide controls in Desktop mode (or press H when not typing in a control). Use Space or click the reading stage to play/pause; press H or click Show controls to restore controls. Esc exits browser fullscreen.
- **Target and actual speed:** visual timing is driven by an absolute monotonic browser clock instead of the speech engine. Measured WPM appears after enough words have been displayed. The app preserves every word after a browser stall instead of skipping to catch up, so actual speed can be lower under heavy load.
- **Voice sync:** the optional voice follows speech boundary events. It adjusts the requested voice rate between chunks and displays measured word-progress WPM, rather than claiming that requested WPM is achieved. The voice may have a much lower maximum speed. Turn Voice off for accurate visual playback. If a voice does not supply reliable boundary timing, the player switches to visual mode.

## How to use

- A sample passage is available immediately. Upload a document to replace it.
- Set the reading speed between 100 and 1,000 words per minute (default 300). The visual interval is `60,000 / WPM` milliseconds; at 300 WPM a word is displayed for approximately 200 ms.
- Press Play. Only the current word is displayed, with its middle letter highlighted in red (the left-middle letter for even-length words; surrounding punctuation is not counted when choosing the focal letter).
- Pause, step one word backward/forward, skip ten words, seek using the document progress slider, or restart. Press Space or Left/Right when focus is inside the player and not on a control.
- Voice: turn on optional speech synthesis and select a browser voice. The button is a speaker control, not speech recognition; no microphone access is requested. Narration follows actual word boundary events and measures the observed word-progress speed. It adjusts the requested voice rate after each chunk, but the WPM setting is still a target, not a guarantee. If a voice does not provide reliable boundaries or speech fails, the player switches to exact visual mode and shows a notice. Speech engines may omit timing for punctuation or other tokens, so use visual-only mode when every token must be shown in exact sequence. At very high WPM, audio is likely slower or unintelligible. Browser and operating-system voices differ.

## Supported uploads

| Format | Extraction |
| --- | --- |
| PDF | Selectable page text, in page order; layout-based reading order |
| DOCX | Main body paragraphs and tables in document order |
| PPTX | Slides in order, stored text shape order and table cells |
| TXT / MD | Text in file order, including Markdown syntax |
| EPUB | Linear chapters in spine order |
| ODT | Main body paragraphs and headings, including tables |
| HTML / HTM | Visible textual markup content, without scripts/styles |
| CSV / TSV | Rows and fields in order |
| XLSX | Visible sheets, rows and cached cell values |

The app reproduces small original PDF page thumbnails and extracts synchronized text from PDF text blocks. PDF block-based reading order can differ from the previous version, especially for multicolumn or complex documents. Paragraph boundaries are estimated from blocks, not semantic analysis. Other formats use extracted text rather than their original visual layout. It does not include OCR, DRM handling, legacy `.doc` / `.ppt` / `.xls`, or extraction from charts, embedded images, slide notes, Word headers/footers or text boxes. Complex PDF layouts may extract in an imperfect order. For scans, run OCR locally before uploading. Word extraction preserves case, punctuation and whitespace-delimited token order; it does not summarize or translate. It is best suited to whitespace-delimited languages. File size is limited to 50 MB, and a document may contain up to 300,000 words. Split larger books into sections. Uploading a new document or refreshing the browser resets reading position.

## Privacy and architecture

- Python extracts text on the Streamlit server. JavaScript receives the text and runs a browser-side timer; it does not ask the server to update every word.
- The app binds to localhost by default and does not use API keys, databases or external AI APIs. Files are retained only in the active Streamlit session by the app, rather than saved to disk by the app.
- The browser's own Web Speech API handles optional narration. Choose a local voice for sensitive material; remote voices may send the text to a vendor speech service. Disable narration if you cannot confirm your voice is local. No microphone is used.
- For company or confidential documents, use an approved environment and follow your organization's information-handling policy.

## Tests

Run `python -m unittest discover -s tests` from the app folder after installing requirements. All 15 extraction and source-index tests passed, including physical page/slide numbering, rotated PDF bounds, and a synthetic 258,438-word text document. The V3 browser player was tested in Chromium with synthetic PDF content: page/paragraph synchronization, seek, page navigation, visibility, enlarged page dialog, mobile/desktop layout, and visual timing at 300 and 1,000 WPM with the preview on. Actual installed speech voices and the full Streamlit server were not available in the test environment; the real user PDF was not supplied. A separate ready-to-open HTML sample preview is supplied alongside the ZIP; the full Streamlit app is needed for document upload. The template `reader.html` requires a JSON payload generated by `renderer.py`.
