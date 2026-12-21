"""Evaluation metric and dataset tests."""

import json

import pytest

from backend.app.evaluation.dataset import load_evaluation_dataset
from backend.app.evaluation.retrieval_metrics import recall_at_k, reciprocal_rank, ndcg_at_k


def test_recall_at_k():
    assert recall_at_k({"b", "c"}, ["a", "b", "d"], 5) == 0.5


def test_mrr_no_result_is_zero():
    assert reciprocal_rank({"b"}, ["a", "c"]) == 0.0


def test_ndcg_is_bounded_and_first_relevant_ranked_first():
    assert ndcg_at_k({"b"}, ["b", "a"], 5) == 1.0
    assert 0.0 <= ndcg_at_k({"b"}, ["a"], 5) <= 1.0


def test_dataset_validation(tmp_path):
    path = tmp_path / "dataset.json"
    path.write_text(json.dumps({"dataset_version": "test-v1", "records": [{
        "question_id": "q1", "question": "Question?", "reference_answer": "Answer",
        "relevant_document_ids": [], "relevant_chunk_ids": [],
        "question_category": "direct", "answerability": "answerable",
    }]}), encoding="utf-8")
    records, version = load_evaluation_dataset(path)
    assert version == "test-v1"
    assert records[0]["question_id"] == "q1"
