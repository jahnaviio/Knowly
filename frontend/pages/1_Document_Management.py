"""Document management page."""

import streamlit as st

from utils.api_client import APIClient


st.set_page_config(page_title="Documents - Knowly", layout="wide")
st.title("Document Management")
client = APIClient()

uploaded = st.file_uploader("Upload PDF, TXT, or DOCX", type=["pdf", "txt", "docx"])
if uploaded and st.button("Ingest document", type="primary"):
    try:
        result = client.upload("/api/documents/upload", uploaded.name, uploaded.getvalue())
        if result.get("duplicate"):
            st.info("This document was already indexed.")
        else:
            st.success(f"Indexed {result['chunk_count']} chunks.")
    except Exception as exc:
        st.error(f"Ingestion failed: {type(exc).__name__}")

try:
    data = client.get("/api/documents")
except Exception:
    st.error("The backend is unavailable.")
else:
    st.caption(f"Successful: {data['successful']} | Failed: {data['failed']} | Chunks: {data['chunks']}")
    if not data["documents"]:
        st.info("No documents are indexed. Upload a sample or source document to begin.")
    for document in data["documents"]:
        with st.container(border=True):
            col1, col2, col3 = st.columns([3, 2, 1])
            col1.write(document["source_filename"])
            col2.write(f"Chunks: {document.get('chunk_count', 0)} | {document['ingestion_status']}")
            confirm = col3.checkbox("Confirm", key=f"confirm-{document['document_id']}")
            if confirm and col3.button("Delete", key=f"delete-{document['document_id']}"):
                client.delete(f"/api/documents/{document['document_id']}")
                st.rerun()
