# Deploy Focus Reader V3

Extract the archive. Upload its contents (not the ZIP) to a GitHub repository, preserving the .streamlit directory. Set app.py as the main file, main as the branch if that is your repository branch, and Python 3.12 in Streamlit Community Cloud at https://share.streamlit.io/. No secrets are required.

Render alternative: create a Python Web Service from the same repository. Build: pip install -r requirements.txt. Start: streamlit run app.py --server.address=0.0.0.0 --server.port=$PORT --server.headless=true

The cloud configuration removes the original local-only server address and retains the 50 MB per-file limit. Free hosting has memory and idle limits. Uploaded documents are processed on the hosting server; avoid uploading confidential documents to unapproved services. For local-only use, start with streamlit run app.py --server.address=127.0.0.1.
