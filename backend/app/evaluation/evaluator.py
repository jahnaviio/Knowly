"""Repeatable evaluation runner for retrieval, answers, latency, and run persistence."""

import json
import platform
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from ..config import Settings
from ..optimization.latency import summarize_latency
from .answer_metrics import evaluate_answer
from .dataset import load_evaluation_dataset
from .retrieval_metrics import aggregate_retrieval_metrics

_SAFE_RUN_ID = re.compile(r"^[a-zA-Z0-9_-]{1,80}$")


class EvaluationRunner:
    def __init__(self, settings: Settings, services):
        self.settings = settings
        self.services = services
        self.runs_dir = settings.storage_dir / "evaluation_runs"
        self.runs_dir.mkdir(parents=True, exist_ok=True)

    def list_runs(self) -> list[dict]:
        runs = []
        for path in sorted(self.runs_dir.glob("*.json"), reverse=True):
            try:
                runs.append(json.loads(path.read_text(encoding="utf-8")))
            except json.JSONDecodeError:
                continue
        return runs

    def get_run(self, run_id: str) -> dict | None:
        if not _SAFE_RUN_ID.match(run_id or ""):
            return None
        path = (self.runs_dir / f"{run_id}.json").resolve()
        if self.runs_dir.resolve() not in path.parents or not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def run(self, dataset_path: Path, retrieval_mode: str, top_k: int) -> dict:
        records, dataset_version = load_evaluation_dataset(dataset_path)
        run_id = str(uuid.uuid4())
        retrieved_by_question: dict[str, list[str]] = {}
        retrieved_documents_by_question: dict[str, list[str]] = {}
        raw_results = []
        end_to_end_latencies = []
        retrieval_latencies = []
        generation_latencies = []
        answer_metrics = []
        unanswerable_metrics = []

        for record in records:
            start = perf_counter()
            chunks, retrieval_info = self.services.retrieve(record["question"], retrieval_mode, top_k)
            retrieval_latencies.append(retrieval_info["timings"].get("total_retrieval_ms", 0.0))
            retrieved_by_question[record["question_id"]] = [chunk["chunk_id"] for chunk in chunks]
            retrieved_documents_by_question[record["question_id"]] = [chunk["source_filename"] for chunk in chunks]

            answer_result = self.services.answer.generate(record["question"], chunks)
            generation_latency = answer_result["latency_ms"].get("generation_ms", 0.0)
            generation_latencies.append(generation_latency)
            end_to_end_latency = (perf_counter() - start) * 1000
            end_to_end_latencies.append(end_to_end_latency)

            metrics = evaluate_answer(record, answer_result["answer"], answer_result["citations"], answer_result["evidence_status"])
            answer_metrics.append(metrics)
            if record.get("answerability") == "unanswerable":
                unanswerable_metrics.append(float(metrics["unanswerable_behavior_correct"]))
            raw_results.append({
                "question_id": record["question_id"],
                "question": record["question"],
                "answerability": record.get("answerability", "answerable"),
                "retrieved_chunk_ids": [chunk["chunk_id"] for chunk in chunks],
                "retrieved_documents": [chunk["source_filename"] for chunk in chunks],
                "answer": answer_result["answer"],
                "citations": answer_result["citations"],
                "evidence_status": answer_result["evidence_status"],
                "rerank_status": retrieval_info["rerank_status"],
                "answer_metrics": metrics,
                "latency_ms": end_to_end_latency,
            })

        retrieval_metrics = aggregate_retrieval_metrics(
            records,
            retrieved_by_question,
            retrieved_documents_by_question,
            top_k=top_k,
        )
        aggregate_answer_metrics = {
            key: sum(float(item[key]) for item in answer_metrics) / len(answer_metrics)
            if answer_metrics else 0.0
            for key in ("reference_overlap_relevance", "correctness_approximation", "faithfulness_proxy", "citation_correct", "unanswerable_behavior_correct")
        }
        if unanswerable_metrics:
            aggregate_answer_metrics["unanswerable_accuracy"] = sum(unanswerable_metrics) / len(unanswerable_metrics)

        try:
            import psutil
            memory_gb = round(psutil.virtual_memory().total / (1024 ** 3), 2)
            cpu_count = psutil.cpu_count(logical=True)
        except ImportError:
            memory_gb = None
            cpu_count = None

        reranker_enabled = bool(getattr(self.services.reranker, "enabled", False))
        run = {
            "run_id": run_id,
            "date": datetime.now(timezone.utc).isoformat(),
            "status": "completed",
            "dataset_version": dataset_version,
            "question_count": len(records),
            "answerable_count": sum(1 for r in records if r.get("answerability") != "unanswerable"),
            "unanswerable_count": len(unanswerable_metrics),
            "retrieval_strategy": retrieval_mode,
            "top_k": top_k,
            "chunk_configuration": {"chunk_size": self.settings.chunk_size, "chunk_overlap": self.settings.chunk_overlap},
            "embedding_model": self.settings.active_embedding_model,
            "embedding_provider": self.settings.embedding_provider,
            "reranker_configuration": {
                "requested": retrieval_mode == "reranked",
                "enabled": reranker_enabled,
                "model": self.settings.reranker_model,
            },
            "generation_model": self.settings.active_llm_model,
            "llm_provider": self.settings.llm_provider,
            "hardware_software": {
                "platform": platform.platform(),
                "python": platform.python_version(),
                "cpu_count": cpu_count,
                "memory_gb": memory_gb,
            },
            "metrics": {**retrieval_metrics, **aggregate_answer_metrics},
            "latency": {
                "end_to_end": summarize_latency(end_to_end_latencies),
                "retrieval": summarize_latency(retrieval_latencies),
                "generation": summarize_latency(generation_latencies),
            },
            "raw_results": raw_results,
            "errors": [],
        }
        output = self.runs_dir / f"{run_id}.json"
        output.write_text(json.dumps(run, indent=2, ensure_ascii=False), encoding="utf-8")
        return run
