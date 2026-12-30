"""Safe HTML rendering for the embedded player and sample preview."""
import json
from pathlib import Path

SAMPLE = """Focus Reader helps you read one word at a time. Keep your eyes on the red letter in the center of the screen. Your attention stays in one place as each new word arrives. Start at a comfortable speed and increase it gradually. Use the play button to begin, the pause button to reflect, and the progress bar to return to an earlier passage. You can also turn on voice narration if your browser supports it. Upload your own document whenever you are ready."""


def reader_html(words, name, pages=None):
    content = {"words": words, "name": name}
    if pages is not None:
        content["pages"] = pages
    payload = json.dumps(content, ensure_ascii=True, separators=(",", ":"))
    # Prevent document content from breaking out of the inert JSON script element.
    payload = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return Path(__file__).with_name("reader.html").read_text(encoding="utf-8").replace("__READER_PAYLOAD__", payload, 1)
