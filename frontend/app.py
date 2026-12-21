"""Knowly Streamlit application overview."""

import streamlit as st

from utils.api_client import APIClient


st.set_page_config(page_title="Knowly", page_icon="K", layout="wide")
st.title("Knowly")
st.caption("Enterprise Knowledge Intelligence and RAG Evaluation")

client = APIClient()
try:
    status = client.get("/api/system/status")
except Exception as exc:
    st.error("Backend unavailable. Start FastAPI and keep both services on loopback.")
    st.caption(type(exc).__name__)
else:
    columns = st.columns(5)
    columns[0].metric("Indexed documents", status["indexed_documents"])
    columns[1].metric("Indexed chunks", status["total_chunks"])
    columns[2].metric("Retrieval mode", status["retrieval_mode"])
    columns[3].metric("Memory available", f"{status['memory']['available_gb']} GB")
    columns[4].metric("CPU usage", f"{status['cpu_percent']}%")

    st.subheader("Current configuration")
    st.json({
        "embedding_model": status["embedding_model"],
        "llm_model": status["llm_model"],
        "reranker_enabled": status["reranker_enabled"],
    })

st.info("No benchmark result is shown until an evaluation run has been executed and saved.")
