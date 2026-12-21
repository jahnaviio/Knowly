"""Evaluation dataset loading and validation."""

import json
from pathlib import Path

from ..schemas.evaluation import EvaluationRecord


def load_evaluation_dataset(path: Path) -> tuple[list[dict], str]:
    if not path.exists():
        raise FileNotFoundError(f"Evaluation dataset not found: {path.name}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        items = data.get("records", [])
        dataset_version = str(data.get("dataset_version", "unspecified"))
    else:
        items = data
        dataset_version = "unspecified"

    records = []
    seen_ids = set()
    for item in items:
        record = EvaluationRecord.model_validate(item)
        if record.question_id in seen_ids:
            raise ValueError(f"Duplicate question_id: {record.question_id}")
        seen_ids.add(record.question_id)
        records.append(record.model_dump())
    if not records:
        raise ValueError("Evaluation dataset contains no records")
    return records, dataset_version
