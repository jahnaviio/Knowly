# Knowly Experiments Log

Track RAG configuration changes, retrieval/generation experiments, and benchmark results here.

## Experiment Template

- **Date:** YYYY-MM-DD
- **Experiment:** Short descriptive title
- **Changes:** Chunking, retrieval weights, reranker, prompt, model, caching, etc.
- **Dataset:** Name/version under `data/evaluation/`
- **Retrieval Metrics:** Recall@K, MRR, NDCG, etc.
- **Answer Metrics:** Faithfulness, relevance, correctness, etc.
- **Latency / Cost:** P50/P95 latency, tokens per query
- **Notes / Next Steps:** Key takeaways

## Runs

No historical benchmark run is recorded yet. `storage/evaluation_runs/` is intentionally empty until the benchmark runner completes and writes a run JSON file.

## Live Validation Status

- **Backend health:** Verified at `http://127.0.0.1:8000/api/health`.
- **Indexed demo documents:** 5 documents and 9 chunks verified through `/api/system/status`.
- **Hybrid retrieval:** Verified against the leave-policy question; the HR policy chunk ranked first.
- **Ollama answer:** Verified with `llama3.2:3b`; the answer cited `hr_leave_policy.txt` and was marked `supported`.
- **Full benchmark:** Not completed; no metrics or latency percentiles are published.

| Date | Experiment | Retrieval Mode | Top-K | Latency (ms) | Execution Status | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| — | Demo baseline placeholder | hybrid/RRF | 5 | — | **Implemented; live smoke-tested; full run incomplete** | Live hybrid retrieval returned the HR policy chunk for a leave-policy question. Live Ollama generation returned a cited answer. The 7-question benchmark was stopped before a JSON run was saved because repeated CPU generation remained slow. No benchmark metrics are claimed. |
