"""Reusable Streamlit metric cards."""

import streamlit as st


def metric_row(metrics: dict, keys: list[str]) -> None:
    columns = st.columns(len(keys))
    for column, key in zip(columns, keys):
        value = metrics.get(key, 0)
        column.metric(key, f"{float(value):.3f}" if isinstance(value, (int, float)) else str(value))
