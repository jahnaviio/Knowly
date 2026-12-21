"""Evaluation run, history, detail, and comparison routes."""

from fastapi import APIRouter, HTTPException, Request

from ..evaluation.evaluator import EvaluationRunner
from ..schemas.evaluation import EvaluationRequest

router = APIRouter()


@router.post("/run")
async def run_evaluation(request: Request, payload: EvaluationRequest):
    settings = request.app.state.settings
    if payload.dataset_path:
        candidate = (settings.data_evaluation / payload.dataset_path).resolve()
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
