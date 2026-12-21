"""Evaluation run, history, detail, dataset metadata, and comparison routes."""

from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

from ..evaluation.dataset import load_evaluation_dataset
from ..evaluation.evaluator import EvaluationRunner
from ..schemas.evaluation import EvaluationRequest

router = APIRouter()


@router.get("/datasets/demo")
async def get_demo_dataset_info(request: Request):
    settings = request.app.state.settings
    dataset_path = settings.data_evaluation / "demo_dataset.json"
    if not dataset_path.exists():
        raise HTTPException(status_code=404, detail="Demo evaluation dataset not found")
    records, dataset_version = load_evaluation_dataset(dataset_path)
    docs = {
        doc_id
        for record in records
        for doc_id in record.get("relevant_document_ids", [])
        if doc_id
    }
    return {
        "dataset_path": "demo_dataset.json",
        "dataset_version": dataset_version,
        "question_count": len(records),
        "answerable_count": sum(1 for r in records if r.get("answerability") != "unanswerable"),
        "unanswerable_count": sum(1 for r in records if r.get("answerability") == "unanswerable"),
        "document_count": len(docs),
    }


@router.post("/run")
async def run_evaluation(request: Request, payload: EvaluationRequest):
    settings = request.app.state.settings
    if payload.dataset_path:
        raw_path = Path(payload.dataset_path)
        if raw_path.is_absolute():
            raise HTTPException(status_code=400, detail="Dataset path must stay within data/evaluation")
        candidate = (settings.data_evaluation / raw_path).resolve()
        if settings.data_evaluation.resolve() not in candidate.parents:
            raise HTTPException(status_code=400, detail="Dataset path must stay within data/evaluation")
        dataset_path = candidate
    else:
        dataset_path = settings.data_evaluation / "demo_dataset.json"

    if not dataset_path.exists():
        raise HTTPException(status_code=404, detail="Evaluation dataset not found")

    runner = EvaluationRunner(settings, request.app.state.services)
    try:
        run = runner.run(dataset_path, payload.retrieval_mode, payload.top_k)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Evaluation failed: {type(exc).__name__}") from exc
    return run


@router.get("/runs")
async def list_runs(request: Request):
    runner = EvaluationRunner(request.app.state.settings, request.app.state.services)
    return {"runs": runner.list_runs()}


@router.get("/runs/{run_id}")
async def get_run(request: Request, run_id: str):
    runner = EvaluationRunner(request.app.state.settings, request.app.state.services)
    run = runner.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Evaluation run not found")
    return run


@router.get("/compare")
async def compare_runs(request: Request, run_ids: str):
    ids = [item.strip() for item in run_ids.split(",") if item.strip()]
    if not ids:
        raise HTTPException(status_code=400, detail="Provide comma-separated run_ids")
    runner = EvaluationRunner(request.app.state.settings, request.app.state.services)
    runs = [runner.get_run(run_id) for run_id in ids]
    return {"runs": [run for run in runs if run is not None]}
