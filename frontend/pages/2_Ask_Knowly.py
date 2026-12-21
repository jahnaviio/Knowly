"""Ask Knowly question-answering page."""

import streamlit as st

from utils.api_client import APIClient


st.set_page_config(page_title="Ask Knowly", layout="wide")
st.title("Ask Knowly")
client = APIClient()

try:
    config = client.get("/api/config")
except Exception:
    config = {"top_k": 5}

mode = st.selectbox("Retrieval strategy", ["semantic", "keyword", "hybrid", "reranked"])
top_k = st.slider("Top K", 1, 20, int(config.get("top_k", 5)))
question = st.text_area("Question", placeholder="Ask a question about the indexed documents")

if st.button("Ask", type="primary", disabled=not question.strip()):
    try:
        with st.spinner("Retrieving evidence and generating an answer"):
            result = client.post("/api/query", {"question": question, "mode": mode, "top_k": top_k, "include_evidence": True})
    except Exception as exc:
        st.error(f"The query could not be completed: {type(exc).__name__}")
    else:
        st.subheader("Answer")
        st.write(result["answer"])
        st.caption(f"Evidence status: {result['evidence_status']} | Model: {result['model']}")

        citations = result.get("citations", [])
        if citations:
            st.subheader("Citations")
            for citation in citations:
                page = f", page {citation['page_number']}" if citation.get("page_number") else ""
                st.write(f"- {citation['source_filename']}{page}")

        st.subheader("Retrieved evidence")
        for chunk in result.get("retrieved_chunks", []):
            page = f", page {chunk['page_number']}" if chunk.get("page_number") else ""
            with st.expander(f"{chunk['source_filename']}{page} | rank {chunk['rank']}"):
                st.write(chunk["text"])

        st.caption(f"Retrieval/generation timing: {result.get('latency_ms', {})}")
