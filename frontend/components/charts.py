"""Reusable Plotly chart helpers."""

import pandas as pd
import plotly.express as px


def latency_chart(run: dict):
    latency = run.get("latency", {})
    rows = []
    for stage, values in latency.items():
        rows.append({"stage": stage, "p50_ms": values.get("p50_ms", 0), "p95_ms": values.get("p95_ms", 0)})
    return px.bar(pd.DataFrame(rows), x="stage", y=["p50_ms", "p95_ms"], barmode="group", title="Stage latency")
