"""Performance monitoring and experiment history page."""

import pandas as pd
import streamlit as st

from utils.api_client import APIClient


st.set_page_config(page_title="Optimization - Knowly", layout="wide")
st.title("Performance and Experiment History")
client = APIClient()

try:
    result = client.get("/api/evaluation/runs")
except Exception:
    st.error("The backend is unavailable.")
else:
    runs = result.get("runs", [])
    if not runs:
        st.info("No benchmark runs exist. Execute the demo evaluation before comparing performance.")
    else:
        rows = []
        for run in runs:
            latency = run.get("latency", {}).get("end_to_end", {})
            rows.append({
                "run_id": run["run_id"],
                "strategy": run["retrieval_strategy"],
                "top_k": run["top_k"],
                "p50_ms": latency.get("p50_ms", 0),
                "p95_ms": latency.get("p95_ms", 0),
                "status": run["status"],
            })
        frame = pd.DataFrame(rows)
        st.dataframe(frame, use_container_width=True)
        st.bar_chart(frame.set_index("strategy")[["p50_ms", "p95_ms"]])

        selected = st.multiselect("Compare run IDs", frame["run_id"].tolist())
        if len(selected) >= 2:
            selected_runs = [run for run in runs if run["run_id"] in selected]
            comparison = [{"run_id": run["run_id"], "strategy": run["retrieval_strategy"], **run["metrics"]} for run in selected_runs]
            st.dataframe(pd.DataFrame(comparison), use_container_width=True)
