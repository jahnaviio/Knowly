"""Reusable sidebar configuration controls."""

import streamlit as st


def render_sidebar(config: dict) -> tuple[str, int]:
    st.sidebar.title("Knowly controls")
    mode = st.sidebar.selectbox("Retrieval strategy", ["semantic", "keyword", "hybrid", "reranked"])
    top_k = st.sidebar.slider("Top K", 1, 20, int(config.get("top_k", 5)))
    st.sidebar.caption(f"Embedding: {config.get('embedding_model', 'Not selected')}")
    st.sidebar.caption(f"LLM: {config.get('llm_model', 'Not selected')}")
    return mode, top_k
