# Knowly Architecture

This diagram and component summary match the **actual implemented codebase** on `main` (`9b0b344`).

## End-to-End Architecture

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
        PARSE["parser.py<br/>PDF (PyMuPDF), TXT, DOCX + tables"]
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

## Implemented vs Optional / Planned

| Component | Status | Notes |
| --- | --- | --- |
| React 19 + TypeScript UI (6 pages) | **Implemented** | Home, Ask Knowly, Document Library, Evaluation Lab, Performance Insights, Settings |
| Legacy Streamlit UI | **Compatibility** | Kept under `frontend/`; CORS allows `localhost:8501` |
| PDF / TXT / DOCX (+ tables) ingestion | **Implemented** | Safe UUID filenames, path-traversal guards, temp-file validation |
| Boundary-aware chunking (`512 / 64`) | **Implemented** | Greedy paragraph packing + prose-only full-sentence overlap |
| Semantic + cached BM25 + RRF Hybrid | **Implemented** | `all-MiniLM-L6-v2` + ChromaDB + `BM25Okapi` + RRF (`k=60`, pool `20`) |
| Multipart decomposition & topic-switch guard | **Implemented** | Deterministic sub-query round-robin + `_is_referential_followup()` |
| Grounded Ollama generation (`llama3.2:3b`) | **Implemented** | Strict JSON mode, `bool`-safe citation check, safe refusal |
| Deterministic contradiction handling | **Implemented** | Backend `contradiction` schema, SQLite persistence, React alert card |
| Evaluation Lab & Insights | **Implemented** | Bounded doc-deduplicated `NDCG@K`, unanswerable filtering, CSV/JSON export |
| Live Ollama health endpoint | **Implemented** | `GET /api/ollama/health` surfaced in Settings |
| Cross-encoder reranker | **Optional (disabled)** | Implemented in `reranker.py`; disabled by default (`use_reranker: false`) |
| `TTLCache` / weighted RRF | **Scaffolded / unused** | Present in repo (`caching.py`, config fields); not wired into hot path |
| OCR for scanned PDFs | **Not implemented** | Blank/image-only PDFs return a clear extraction error |
| Authentication & multi-tenancy | **Not implemented** | Designed strictly as a single-user, local-first application |
