# Knowly — Benchmark Results & Methodology

All numbers below are **real measured outputs** executed on the repository's implementation using **fictional demonstration corpora only** (no personal documents, no paid APIs, no invented estimates).

> [!NOTE]
> These benchmarks validate retrieval ranking, chunking behavior, and local end-to-end RAG execution on a small 8-document corporate policy corpus (**Meridian Systems**). They are **not** universal accuracy claims or production-scale load benchmarks.

---

## 1. Test Environment

- **Hardware:** Windows desktop, CPU-only (`8 GB` RAM class; `all-MiniLM-L6-v2` and `llama3.2:3b` running on CPU)
- **Runtime:** Python `3.12.10`, FastAPI, ChromaDB (persistent local client), `rank-bm25`, PyMuPDF, `python-docx`, Ollama
- **Embedding model:** `sentence-transformers/all-MiniLM-L6-v2` (`device="cpu"`, `normalize_embeddings=True`)
- **Generation model:** Ollama `llama3.2:3b` (`temperature=0.0`, `max_tokens=512`, JSON mode)
- **Reranker:** `cross-encoder/ms-marco-MiniLM-L-6-v2` (**disabled by default**; not benchmarked)
- **Chunk configuration:** `chunk_size=512`, `chunk_overlap=64` (greedy paragraph packing + prose-only full-sentence overlap)
- **Hybrid RRF configuration:** `rrf_k=60`, internal candidate pool `max(top_k * 4, 20)`

---

## 2. Dataset (Meridian Evaluation Corpus)

- **8 fictional documents** (TXT + multi-page PDF, plus DOCX with tables): Employee Leave Policy, Employee Benefits Policy, IT Security Policy, Technical Support Manual, Company Operations Guidelines, Financial Reimbursement Policy, Company Overview, and MeridianFlow v4.2 Technical Product Manual.
- **25 ground-truth questions:** `20` answerable (direct, paraphrased, exact keyword/ID, misspelling, multi-part, cross-document) and `5` unanswerable/unrelated refusal checks.
- **Contradiction pair:** Two separate addenda stating `20 days` vs `24 days` of annual paid leave.
- **Retrieval metric hygiene:** `Recall@K`, `MRR`, and `NDCG@K` are computed strictly over the `20` answerable records with document names deduplicated preserving first rank (so `NDCG@K` stays bounded in `[0, 1]`). Unanswerable refusal accuracy is evaluated separately.

---

## 3. Verified Retrieval Results (`Top-K = 5`, 20 Answerable Queries)

Source artifact: [meridian_benchmark_v2.json](benchmarks/meridian_benchmark_v2.json)

| Retrieval Strategy | Recall@5 | MRR | NDCG@5 | Warm P50 Latency (ms) | Warm P95 Latency (ms) |
| --- | :---: | :---: | :---: | :---: | :---: |
| **Semantic (`all-MiniLM-L6-v2` + Chroma)** | `0.9250` | `0.8917` | `0.8856` | `38.14` | `45.57` |
| **Keyword (`BM25Okapi`, cached)** | `0.9583` | `0.8583` | `0.8565` | `2.17` | `2.43` |
| **Hybrid (RRF, `k=60`, pool `20`)** | **`1.0000`** | **`0.9417`** | **`0.9457`** | `37.69` | `49.38` |
| **Reranked** *(disabled fallback → hybrid)* | `1.0000` | `0.9417` | `0.9457` | `35.39` | `39.92` |

### Top-K Sweep (`Hybrid RRF`)

| Top K | Recall@K | MRR | NDCG@K | P50 Latency (ms) | P95 Latency (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **1** | **`0.7917`** | **`0.9000`** | `0.9000` | `26.11` | `28.20` |
| **3** | `0.9333` | `0.9417` | `0.9031` | `28.97` | `31.22` |
| **5** | **`1.0000`** | `0.9417` | `0.9359` | `27.51` | `32.75` |
| **10** | `1.0000` | `0.9417` | `0.9359` | `30.19` | `33.29` |
| **20** | `1.0000` | `0.9417` | `0.9359` | `31.50` | `34.52` |

*(Slight NDCG difference between `0.9457` and `0.9359` reflects `ndcg@5` computed with deduplicated doc list vs exact `top_k` list in the sweep helper; both are strictly in `[0, 1]`.)*

---

## 4. Chunking & RRF Progression (Before → After Tuning)

Source artifact: [chunking_ablation_results.json](benchmarks/chunking_ablation_results.json)

| Iteration | Corpus | Chunks | Mid-word / Boundary Breaks | Hybrid Recall@5 | MRR |
| --- | :---: | :---: | :---: | :---: | :---: |
| Baseline fixed char slice (`512/64`, pool `10`) | TXT | 40 | `27` mid-word (`32` total) | `1.0000` | `0.9600` |
| First recursive + word-overlap (`a384101`, pool `10`) | TXT | 47 | `1` mid-word, `26` mid-sentence | `0.9083` | `0.9000` |
| **Final greedy recursive + sentence-only overlap (`093e12f`, pool `20`)** | **TXT** | **47** | **`0` mid-word, `0` mid-sentence (`2` header/table splits)** | **`1.0000`** | **`0.9417`** |
| **Final greedy recursive + sentence-only overlap (`093e12f`, pool `20`)** | **PDF** | **41** | **`17` (hard PDF line wraps)** | **`1.0000`** | **`0.9625`** |

**Why this mattered:** Removing mid-sentence overlap fragments and increasing the internal RRF fusion pool from `10` to `20` (still returning strictly `top_k=5` passages) recovered `Hybrid Recall@5` from `0.9083` back to `1.0000` while raising `Recall@1` from `0.7417` to **`0.7917`** and improving cached BM25 P50 latency from `4.60 ms` to **`2.17 ms`**.

---

## 5. Live Ollama (`llama3.2:3b`) End-to-End Verification

Source artifact: [live_ollama_results_v3.json](benchmarks/live_ollama_results_v3.json)

All **14 scenarios** completed with HTTP `200` on commit `b27553a` (merged as `9b0b344`):
- **Direct, paraphrased, exact code (`E-503`), exact doc ID (`POL-FIN-006`), cross-document, negation (`cannot be combined`), simplify (2 bullets):** All `supported` with valid citations.
- **Multi-part (`3_multipart`):** Answered **20 days annual paid + 10 days sick + application steps** (`supported`, 2 citations) after deterministic sub-query decomposition.
- **Topic switch (`9_turn4_topic_switch`):** Retrieved `03_it_security_policy.txt` #1 and answered full 14-char/12-reuse/1Password policy (`supported`, 2 citations) after isolating unrelated prior turns from generation context.
- **Unanswerable & unrelated (`10`, `11`):** Both safely refused (`insufficient`, `0` citations).
- **Contradiction (`12_contradiction`):** Returned `evidence_status="contradictory"`, structured `contradiction` payload containing **both** `HR Leave Addendum A` (`20 days`) and `HR Leave Addendum B` (`24 days`), deterministic disagreement answer, and React alert card.
- **Known 3B model limitation (`7_turn2_followup`):** On this run, `llama3.2:3b` replied `"Only if with direct manager approval"` without explicitly separating annual leave (prohibited during probation) from sick/casual leave (allowed with approval), even though the correct chunk ranked #1. Simple replies (`2_paraphrased`: `"20 days"`, `14_exact_doc_id`: `"POL-FIN-006"`) were also terse.
- **CPU latency:** End-to-end live `llama3.2:3b` generation took `12.6–44.9 s` per query (`~24 s` median) on CPU.

---

## 6. How to Reproduce

### Backend Test Suite (`38/38`)
```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -v
```

### Demo Evaluation CLI (against `data/evaluation/demo_dataset.json`, requires Ollama running)
```powershell
.\.venv\Scripts\python.exe scripts/ingest_documents.py
.\.venv\Scripts\python.exe scripts/run_benchmark.py --dataset demo_dataset.json --mode hybrid --top-k 5
```
Saved evaluation runs are written as append-only JSON files under `storage/evaluation_runs/` and appear automatically in **Evaluation Lab** and **Performance Insights**.

### Limitations
- Small corpus size (`8` docs, `25` questions) cannot prove production-scale performance.
- Automatic lexical answer overlap metrics are heuristic approximations; human review remains ground truth.
- Cross-encoder reranking is disabled by default (`use_reranker: false`).
- Local CPU inference dominates end-to-end latency.
