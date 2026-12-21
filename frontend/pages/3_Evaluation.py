"""Evaluation dashboard page."""

import streamlit as st

from utils.api_client import APIClient


st.set_page_config(page_title="Evaluation - Knowly", layout="wide")
st.title("Evaluation")
client = APIClient()

mode = st.selectbox("Retrieval strategy", ["semantic", "keyword", "hybrid", "reranked"])
top_k = st.slider("Top K", 1, 20, 5)
if st.button("Run demo evaluation", type="primary"):
    try:
        run = client.post("/api/evaluation/run", {"dataset_path": "demo_dataset.json", "retrieval_mode": mode, "top_k": top_k})
        st.success(f"Evaluation saved: {run['run_id']}")
    except Exception as exc:
        st.error(f"Evaluation could not run: {type(exc).__name__}")

try:
    result = client.get("/api/evaluation/runs")
except Exception:
    st.info("Start the backend to view evaluation runs.")
else:
    runs = result.get("runs", [])
    if not runs:
        st.info("No evaluation runs are saved yet. Run the demo evaluation to create the first benchmark.")
    else:
        run = runs[0]
        st.subheader("Latest run")
        st.caption(f"Dataset: {run['dataset_version']} | Strategy: {run['retrieval_strategy']} | Status: {run['status']}")
        metrics = run["metrics"]
        columns = st.columns(5)
        for column, key in zip(columns, ["recall@5", "recall@10", "mrr", "ndcg@5", "ndcg@10"]):
            column.metric(key, f"{metrics.get(key, 0):.3f}")
        st.subheader("Answer evaluation")
        st.json({key: value for key, value in metrics.items() if key not in {"recall@5", "recall@10", "mrr", "ndcg@5", "ndcg@10"}})
