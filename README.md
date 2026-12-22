# Knowly

**Local-first document intelligence & RAG evaluation platform.**

Knowly lets you upload PDF, TXT, and DOCX documents, search them with semantic embeddings, cached BM25, or hybrid Reciprocal Rank Fusion (RRF), generate cited answers with a local Ollama model (`llama3.2:3b`), surface conflicting policy statements deterministically, and evaluate retrieval quality and latency — **with zero paid APIs required**.

![Knowly Home Dashboard](docs/screenshots/01_home.png)

---

## The Problem Knowly Solves

Teams often store operational knowledge across scattered handbooks, policy PDFs, and Word manuals. Basic keyword search misses paraphrased questions, while generic single-file LLM chatbots:

- fabricate claims when documents do not contain an answer,
- hide conflicting policy rules by silently picking one value,
- drop key details from multi-part questions or get poisoned by prior conversation turns, and
- provide no way to measure whether retrieval actually improved.

Knowly treats document Q&A as a **measurable retrieval & grounding pipeline**, separating ingestion, hybrid search, generation, contradiction handling, persistence, and evaluation into testable FastAPI modules paired with a React/TypeScript workspace.

---

## Key Features

- **Document Library (`PDF`, `TXT`, `DOCX`):** Drag-and-drop multi-file upload, category selection & inline editing, duplicate detection (SHA-256), text preview, original-file download, deletion, and re-indexing. Extracts **DOCX tables** in reading order and stores raw files under UUID names to prevent overwrites, cross-deletions, and path traversal.
- **Boundary-Aware Chunking:** Greedy paragraph packing with prose-only full-sentence overlap (no mid-word chopping or stray punctuation fragments).
- **Hybrid Retrieval (`Semantic` + `BM25` + `RRF`):** Combines `all-MiniLM-L6-v2` embeddings in ChromaDB with an in-memory cached `BM25Okapi` index (preserving hyphenated IDs like `POL-FIN-006` and `E-503`) via Reciprocal Rank Fusion (`k=60`, internal fusion pool `max(top_k*4, 20)`).
- **Multi-Part & Multi-Turn Handling:** Deterministic sub-query decomposition with round-robin selection ensures multi-part questions cover each clause inside `Top-K`. Topic-switch isolation keeps unrelated prior turns out of both retrieval and generation context.
- **Deterministic Contradiction Cards:** When conflicting sources are detected, the backend builds a structured `contradiction` payload (preserving both conflicting excerpts, filenames, pages/sections), persists it in SQLite, and renders a dedicated alert card in the UI — never silently choosing one value.
- **Grounded Citations & Safe Refusal:** Strict JSON prompting, `bool`-safe source-number validation, and SQLite persistence of retrieved passage snippets so reopened conversations still show real supporting text.
- **Evaluation Lab & Performance Insights:** Run repeatable retrieval/answer evaluations, compare strategies side by side with Recharts, inspect live latency distributions (P50/P95), and export full CSV/JSON reports.
- **Live Ollama Health & Dark/Light Theme:** Settings queries `GET /api/ollama/health` for real connectivity and model availability, alongside responsive light/dark theming.

### What Is Optional or Not Implemented

- **Optional (disabled by default):** Cross-encoder reranker (`cross-encoder/ms-marco-MiniLM-L-6-v2`, `use_reranker: false`). Selecting `reranked` while disabled falls back deterministically to `hybrid` and reports `rerank_status: "disabled"`.
- **Scaffolded / not wired:** `TTLCache` (`caching.py`) and `semantic_weight`/`keyword_weight` config fields exist in code/YAML but are not currently active on the query hot path.
- **Not implemented:** OCR for scanned/image-only PDFs, authentication/RBAC, multi-tenant isolation, and hosted cloud deployment. Knowly is intentionally a **single-user, local-first** application.
- **Compatibility UI:** The legacy Streamlit app remains under `frontend/` (`localhost:8501`), while `frontend-react/` (`localhost:5173`) is the primary interface.

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 19, TypeScript, Vite 8, Tailwind CSS v4, Radix UI, Lucide Icons, Motion, Recharts, `react-markdown` |
| **Backend** | Python 3.12, FastAPI, Pydantic v2, `pydantic-settings`, Uvicorn, `httpx`, `psutil` |
| **Document Parsing** | PyMuPDF (`pymupdf`), `python-docx` (paragraphs + tables) |
| **Retrieval & Embeddings** | ChromaDB (persistent local client), `sentence-transformers/all-MiniLM-L6-v2`, `rank-bm25` (`BM25Okapi`), RRF |
| **Local LLM Generation** | Ollama (`llama3.2:3b`, JSON mode, `temperature=0.0`) |
| **Persistence** | SQLite (`storage/knowly.db` with `PRAGMA foreign_keys = ON`), JSON document registry, append-only evaluation run JSONs |
| **Testing & Tooling** | `pytest`, `oxlint`, TypeScript `tsc`, Vite build |

---

## System Architecture

```mermaid
flowchart TB
    U["User / Evaluator"] --> R["React 19 + TypeScript Frontend<br/>(frontend-react/)"]
    U -.->|"Legacy compatibility UI"| ST["Streamlit Frontend<br/>(frontend/)"]

    subgraph API["FastAPI Backend (backend/app/)"]
        DOC["/api/documents<br/>upload, list, category, download, delete, reindex"]
        QRY["/api/query & /api/query/retrieve<br/>multipart split & follow-up guard"]
        CONV["/api/conversations<br/>history & preferences"]
        EVALAPI["/api/evaluation<br/>run, runs, compare, datasets/demo"]
        SYS["/api/health, /api/system/status,<br/>/api/config, /api/ollama/health"]
    end

    R --> API
    ST -.-> API

    subgraph Ingestion["Document Ingestion Pipeline"]
        PARSE["parser.py<br/>PDF, TXT, DOCX + tables"]
        CHUNK["chunker.py<br/>Greedy paragraph + sentence-only overlap"]
        EMB["indexer.py<br/>all-MiniLM-L6-v2 (CPU, normalized)"]
    end

    subgraph Retrieval["Hybrid Retrieval Engine"]
        SEM["semantic.py<br/>ChromaDB cosine/L2 similarity"]
        BM25["keyword.py<br/>Cached BM25Okapi + hyphenated IDs"]
        RRF["hybrid.py<br/>RRF (k=60, internal pool ≥20)"]
        RERANK["reranker.py<br/>Optional CrossEncoder (disabled default)"]
    end

    subgraph Generation["Grounded Generation"]
        PROMPT["prompts.py<br/>Evidence-only JSON prompt"]
        OLLAMA["llm.py<br/>Local Ollama (llama3.2:3b)"]
        ANS["answer.py<br/>Citation check + deterministic contradiction payload"]
    end

    subgraph Stores["Local Persistence"]
        RAW["data/raw/<br/>UUID-named source files"]
        REG["storage/documents.json<br/>document registry"]
        CHROMA["storage/chroma/<br/>vector index"]
        SQL["storage/knowly.db<br/>conversations, chunks, contradiction, prefs"]
        RUNS["storage/evaluation_runs/<br/>append-only JSON runs"]
    end

    DOC --> PARSE --> CHUNK --> EMB
    EMB --> CHROMA
    CHUNK --> REG
    EMB --> RAW

    QRY --> SEM
    QRY --> BM25
    CHROMA --> SEM
    REG --> BM25
    SEM --> RRF
    BM25 --> RRF
    RRF --> RERANK

    RERANK --> PROMPT --> OLLAMA --> ANS
    ANS --> QRY
    QRY --> SQL
    CONV --> SQL

    EVALAPI --> RRF
    EVALAPI --> ANS
    EVALAPI --> RUNS
    SYS --> REG
    SYS -.->|"GET /api/tags"| OLLAMA
```

Full architectural notes live in [docs/architecture.md](docs/architecture.md).

---

## Screenshots

Captured from the live React + FastAPI application using fictional **Meridian Systems** demonstration documents and real measured evaluation/Ollama outputs.

### Document Library
![Knowly Document Library](docs/screenshots/02_documents.png)

### Ask Knowly (Multi-Part Answer with Expanded Citations)
![Ask Knowly with Citations](docs/screenshots/03_ask_citations.png)

### Deterministic Contradictory Evidence Presentation
![Knowly Contradictory Evidence Card](docs/screenshots/04_contradiction.png)

### Evaluation Lab
![Knowly Evaluation Lab](docs/screenshots/05_evaluation.png)

### Performance Insights
![Knowly Performance Insights](docs/screenshots/06_insights.png)

### Settings & Live Ollama Health
![Knowly Settings](docs/screenshots/07_settings.png)

---

## Workflows

### 1. Document Ingestion
`Upload` → sanitize filename & validate extension/size → parse in temp file (`PDF`/`TXT`/`DOCX` + tables) → greedy paragraph chunking (`512/64`) → embed with `all-MiniLM-L6-v2` → upsert to ChromaDB → save raw file as `{document_id}{ext}` → update `storage/documents.json`.

### 2. Question Answering
`Question` → referential follow-up check (isolates topic switches) → deterministic multipart sub-query decomposition → `Semantic` + cached `BM25` → RRF fusion (`pool ≥ 20`, returns `top_k`) → evidence-only JSON prompt → Ollama `llama3.2:3b` → `bool`-safe citation check & deterministic contradiction formatting → persist answer, citations, snippets, and contradiction metadata in SQLite.

### 3. Evaluation Methodology
`Recall@K`, `MRR`, and `NDCG@K` are computed strictly over **answerable** records with document-level deduplication preserving first rank (keeping `NDCG@K` bounded in `[0, 1]`). Unanswerable refusal accuracy is reported separately. Automatic lexical answer-overlap scores are explicitly labeled as heuristics rather than definitive factual accuracy.

---

## Verified Benchmark Results

Measured on a fictional 8-document corporate policy corpus (**Meridian Systems**, `25` questions: `20` answerable + `5` unanswerable, CPU-only Windows desktop, `Top-K = 5`, `rrf_k = 60`, `chunk_size = 512`, `chunk_overlap = 64`). Full methodology, Top-K sweep, ablation table, and raw JSON artifacts are in [docs/BENCHMARKS.md](docs/BENCHMARKS.md).

| Retrieval Strategy | Recall@5 | MRR | NDCG@5 | Warm P50 (ms) |
| --- | :---: | :---: | :---: | :---: |
| Semantic (`all-MiniLM-L6-v2` + Chroma) | `0.9250` | `0.8917` | `0.8856` | `38.14` |
| Keyword (`BM25Okapi`, cached) | `0.9583` | `0.8583` | `0.8565` | `2.17` |
| **Hybrid (RRF, `k=60`, pool `20`)** | **`1.0000`** | **`0.9417`** | **`0.9457`** | `37.69` |

- **Hybrid `Recall@1` (`Top-K=1`):** `0.7917` (`MRR = 0.9000`).
- **Chunking quality (TXT):** Reduced boundary breaks from `32` (`27` mid-word) down to `2` (`0` mid-word / mid-sentence starts).
- **Automated tests:** `38 / 38` backend `pytest` tests passing, `0` `oxlint` warnings/errors, `0` TypeScript errors.
- **Limitations:** Small `8`-document evaluation corpus; not a universal 100% accuracy claim. Local `llama3.2:3b` on CPU takes ~`12–45 s` per answer and can occasionally compress nuance on complex follow-ups or write terse single-value responses on simple queries.

---

## Windows Installation & Setup

### 1. Prerequisites
- Python `3.12`
- Node.js `20+` and `npm`
- [Ollama](https://ollama.com/download)

### 2. Clone & Install Dependencies
```powershell
git clone <your-repo-url> knowly
cd knowly

py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env

cd frontend-react
npm install
cd ..
```

### 3. Install & Start Ollama Model
```powershell
ollama serve
ollama pull llama3.2:3b
```
*(The first embedding call downloads `sentence-transformers/all-MiniLM-L6-v2` if not already cached locally.)*

### 4. Configuration
Defaults live in `configs/settings.yaml` and can be overridden via `.env` (see `.env.example`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `APP_HOST` / `APP_PORT` | `127.0.0.1` / `8000` | FastAPI server bind address |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Local Ollama endpoint |
| `LLM_MODEL` | `llama3.2:3b` | Local generation model |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Local CPU embedding model |
| `STORAGE_DIR` / `DATA_DIR` | `storage` / `data` | Local index, SQLite, and raw data paths |
| `ENABLE_CACHE` | `false` | Optional cache flag (currently unwired) |

### 5. Run Knowly

Backend (Terminal 1):
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

React Frontend (Terminal 2):
```powershell
cd frontend-react
npm run dev -- --host 127.0.0.1 --port 5173
```

Open `http://127.0.0.1:5173` (interactive API docs at `http://127.0.0.1:8000/docs`).  
Legacy Streamlit UI (optional):
```powershell
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501
```

---

## Testing & Verification

```powershell
# Backend tests (38 unit, API, persistence, security, and RAG regression tests)
.\.venv\Scripts\python.exe -m pytest backend/tests -v

# Frontend checks
cd frontend-react
npm run lint
npx tsc -b --noEmit
npm run build
```

Reproduce ingestion and evaluation CLI against the bundled demo dataset (requires Ollama running):
```powershell
.\.venv\Scripts\python.exe scripts/ingest_documents.py
.\.venv\Scripts\python.exe scripts/run_benchmark.py --dataset demo_dataset.json --mode hybrid --top-k 5
```

---

## Project Structure

```text
knowly/
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI routers (documents, query, conversations, evaluation, analytics)
│   │   ├── ingestion/      # Parser (PDF/TXT/DOCX tables), boundary chunker, safe indexer
│   │   ├── retrieval/      # Semantic (ChromaDB), cached BM25, Hybrid RRF, optional reranker
│   │   ├── generation/     # Evidence-only prompt, Ollama client, contradiction/citation builder
│   │   ├── evaluation/     # Dataset validator, Recall@K/MRR/NDCG@K, answer heuristics, runner
│   │   ├── optimization/   # Latency percentiles, optional TTLCache, benchmark helper
│   │   ├── schemas/        # Pydantic request/response models
│   │   ├── config.py       # YAML + env settings loader
│   │   ├── persistence.py  # SQLite conversations, snippets, contradictions, preferences
│   │   ├── services.py     # Shared pipeline composition
│   │   └── main.py         # FastAPI app & CORS
│   └── tests/              # 38 isolated pytest tests
├── frontend-react/         # Primary React 19 + TypeScript + Vite UI
├── frontend/               # Legacy Streamlit compatibility UI
├── configs/settings.yaml   # Default RAG configuration
├── data/
│   ├── raw/                # Fictional demo source documents (keep private files out of Git)
│   ├── processed/          # Generated chunks (ignored by Git)
│   └── evaluation/         # Versioned evaluation datasets (demo_dataset.json)
├── docs/
│   ├── architecture.md     # Verified Mermaid diagram & component table
│   ├── BENCHMARKS.md       # Full retrieval, chunking, and live Ollama benchmark report
│   ├── PORTFOLIO_KIT.md    # GitHub metadata, demo script, resume bullets, interview Q&A
│   ├── benchmarks/         # Preserved sanitized JSON benchmark artifacts
│   └── screenshots/        # Curated UI screenshots
├── scripts/                # CLI ingestion & benchmark scripts
├── storage/                # Local ChromaDB, SQLite, registry, eval runs (ignored by Git)
├── .env.example            # Safe environment template
├── requirements.txt        # Bounded Python dependencies
└── LICENSE                 # MIT License
```

---

## Documentation Index

- [Architecture & Component Status](docs/architecture.md)
- [Benchmarks & Reproduction Guide](docs/BENCHMARKS.md)
- [Portfolio & Interview Kit](docs/PORTFOLIO_KIT.md)
- [How Knowly Works (Plain-English Guide)](docs/HOW_KNOWLY_WORKS.md)
- [Interview Guide](docs/INTERVIEW_GUIDE.md)
- [Experiments Log](docs/experiments.md)

## License

MIT License — see [LICENSE](LICENSE).
