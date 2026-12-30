"""Focus Reader: local Streamlit app for rapid serial visual presentation."""
from hashlib import sha256

import streamlit as st
import streamlit.components.v1 as components

from extractor import extract_document, SUPPORTED

from renderer import SAMPLE, reader_html
from source_preview import text_sections


def main():
    st.set_page_config(page_title="Focus Reader", page_icon="\U0001f4d6", layout="wide")
    st.markdown("""<style>
    .block-container {max-width: 1500px; padding-top: 2rem; padding-bottom: 1.5rem;}
    [data-testid="stHeader"] {background: transparent;}
    </style>""", unsafe_allow_html=True)
    st.title("Focus Reader")
    st.caption("One word. One focal point. Exact visual pacing, synchronized source previews or optional narration.")
    uploaded = st.file_uploader("Upload a document", type=list(SUPPORTED), help="PDF, PowerPoint, Word, text, Markdown, CSV/TSV, Excel, HTML, EPUB and OpenDocument Text. Up to 50 MB.")

    if uploaded is None:
        st.session_state.pop("focus_document", None)
        sample = text_sections(SAMPLE)
        words, pages, name = sample.words, sample.pages, "Sample passage"
        st.caption("Try the reader below, or upload a document to read your own content.")
    else:
        data = uploaded.getvalue()
        key = (uploaded.name, sha256(data).hexdigest())
        saved = st.session_state.get("focus_document")
        if not saved or saved[0] != key:
            try:
                with st.spinner("Extracting text and preparing synchronized source previews..."):
                    document = extract_document(uploaded.name, data)
                st.session_state["focus_document"] = (key, document)
            except Exception as error:
                st.session_state.pop("focus_document", None)
                # Show a friendly validation message, not a raw parser stack trace.
                if isinstance(error, ValueError):
                    st.error(str(error))
                else:
                    st.error("The file could not be read. Check that it is valid, unlocked and saved in the selected format.")
                st.stop()
        document = st.session_state["focus_document"][1]
        words, pages, name = document.words, document.pages, uploaded.name
        st.caption(f"{document.kind} | {len(words):,} words extracted")
        if document.warnings:
            with st.expander("Extraction notes"):
                for warning in document.warnings:
                    st.write(warning)
    components.html(reader_html(words, name, pages), height=1050, scrolling=True)
    st.caption("Text is processed by this Streamlit server. Narration uses the selected browser voice; remote voices may send text to a speech service. No microphone access is needed.")


if __name__ == "__main__":
    main()
