"""Run a saved evaluation benchmark through the shared application services."""

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.config import get_settings
from backend.app.evaluation.evaluator import EvaluationRunner
from backend.app.services import AppServices


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a Knowly evaluation benchmark")
    parser.add_argument("--dataset", default="demo_dataset.json")
    parser.add_argument("--mode", choices=["semantic", "keyword", "hybrid", "reranked"], default="hybrid")
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()

    settings = get_settings()
    services = AppServices(settings)
    runner = EvaluationRunner(settings, services)
    run = runner.run(settings.data_evaluation / args.dataset, args.mode, args.top_k)
    print(run["run_id"])
    print(run["metrics"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
