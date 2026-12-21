# Knowly Architecture

## Architecture Summary

Knowly is a modular, local-first RAG application organized into a Streamlit presentation layer, a FastAPI orchestration layer, modular pipeline services, and persisted data stores. The repository structure separates source code, configuration, datasets, generated artifacts, documentation, and tests.

This document describes the intended architecture. It does not assert that every component is implemented.

## High-Level Architecture

```mermaid
flowchart TB
    subgraph Presentation[Streamlit frontend]
        DM[Document management]
        ASK[Ask Knowly]
        EV[Evaluation]
        OPT[Optimization]
    end

    subgraph API[FastAPI backend]
        ROUTES[API route layer]
        SCHEMAS[Request and response schemas]
    end

    subgraph Pipeline[RAG pipeline]
        ING[Document ingestion]
        RET[Semantic and BM25 retrieval]
        GEN[Evidence-grounded generation]
        EVAL[Evaluation and benchmarking]
    end

    subgraph Stores[Local data and storage]
        RAW[Raw documents]
        PROC[Processed chunks]
        CHROMA[ChromaDB vector index]
        BM25[BM25 index]
        DATA[Evaluation datasets]
    end

    DM --> ROUTES
    ASK --> ROUTES
    EV --> ROUTES
    OPT --> ROUTES
    ROUTES --> SCHEMAS
    SCHEMAS --> Pipeline

    RAW --> ING
    ING --> PROC
    ING --> CHROMA
    ING --> BM25
    RET --> CHROMA
    RET --> BM25
    RET --> GEN
    EVAL --> DATA
    EVAL --> RET
    EVAL --> GEN
```

## Component Responsibilities

### React Product Frontend

- `frontend-react/`: Vite, React and TypeScript employee-facing and administration interface.
- `src/pages/`: Home, document library, Ask Knowly, Evaluation Lab, Performance Insights and Settings.
- `src/components/`: reusable navigation, branding and shared UI surfaces.
- `src/lib/api.ts`: centralized API client and environment-based backend URL.

The React frontend should contain presentation state only. Document, retrieval, generation and evaluation logic remains in FastAPI services.

### Legacy Streamlit Frontend

- `frontend/app.py`: application entry point.
- `frontend/pages/`: document management, question answering, evaluation, and optimization views.
- `frontend/components/`: reusable UI elements.
- `frontend/utils/api_client.py`: HTTP communication with FastAPI.

The frontend should contain presentation logic only. Pipeline rules belong in the backend modules.

### FastAPI Backend

- `backend/app/main.py`: application startup and router registration.
- `backend/app/api/`: document, query, evaluation, and analytics endpoints.
- `backend/app/schemas/`: request and response models.
- `backend/app/config.py`: configuration loading.

The route layer validates input and delegates work to pipeline services.

### Document Intelligence

- `loader.py`: discovers and opens documents.
- `parser.py`: extracts text and metadata.
- `chunker.py`: cleans text and creates chunks.
- `indexer.py`: writes embeddings and metadata to storage.

### Retrieval Engine

- `semantic.py`: Sentence Transformers and ChromaDB similarity retrieval.
- `keyword.py`: BM25 ranking over processed chunks.
- `hybrid.py`: combines semantic and keyword candidate rankings.
- `reranker.py`: optional cross-encoder or lightweight reranking stage.

Sentence Transformers, BM25, ChromaDB, and reranking are independent boundaries so they can be benchmarked or replaced.

### Answer Generation

- `prompts.py`: evidence-only prompt templates.
- `llm.py`: Ollama provider adapter and future provider abstraction.
- `answer.py`: citation assembly and unanswerable behavior.

### Evaluation and Optimization

- `dataset.py`: evaluation data loading and validation.
- `retrieval_metrics.py`: Recall@K, MRR, and NDCG.
- `answer_metrics.py`: correctness, relevance, faithfulness, and attribution measures.
- `evaluator.py`: orchestrates repeatable evaluation runs.
- `benchmark.py`: compares configurations.
- `latency.py`: stage-level timing and percentile summaries.
- `caching.py`: optional caching, disabled by default.

## Repository Layout

- `frontend-react/`: redesigned React product frontend.
- `frontend/`: legacy Streamlit application retained until React verification is complete.
- `backend/app/`: backend and pipeline implementation.
- `backend/tests/`: component and integration tests.
- `configs/`: YAML configuration.
- `data/raw/`: source documents.
- `data/processed/`: processed chunks and intermediate outputs.
- `data/evaluation/`: versioned evaluation datasets.
- `storage/`: local vector indexes and generated artifacts.
- `scripts/`: ingestion and benchmark entry points.
- `docs/`: project planning and operating documentation.

## Data Flow

```mermaid
flowchart LR
    A[Source document] --> B[Parse and clean]
    B --> C[Chunk]
    C --> D[Embed]
    D --> E[ChromaDB]
    C --> F[BM25 index]
    G[Question] --> H[Semantic and/or keyword retrieval]
    E --> H
    F --> H
    H --> I[Optional reranking]
    I --> J[Retrieved evidence]
    J --> K[Ollama prompt]
    K --> L[Answer and citations]
```

## Deployment View

The initial deployment is intended to run three local processes:

1. Ollama as a local model server.
2. FastAPI on a configurable local port.
3. Streamlit as the browser interface.

ChromaDB and BM25 indexes are local files or local stores. A later deployment can replace or extend storage and provider adapters without moving presentation logic into the pipeline.

## Technology Status

- **Confirmed direction:** Python, FastAPI, Streamlit, ChromaDB, Sentence Transformers, BM25, and Ollama.
- **Implemented frontend:** React product dashboard and pages integrated with FastAPI.
- **Implemented backend foundation:** Modular API, schemas, settings loader, ingestion indexer, retrieval engines, Ollama answer generation, SQLite conversations/preferences and evaluation runner.
- **Resource-conscious defaults:** Ollama `llama3.2:3b`, MiniLM embeddings, Top-K 5, RRF k=60, reranking disabled, caching disabled.
- **External setup:** Ollama must be running and the configured model/embedding model must be available or downloadable.
- **Needs runtime validation:** Retrieval quality, reranking, cache behavior, latency, memory use, and actual Ollama response parsing.
- **Not benchmarked:** No repository code or documentation should imply that the current defaults have measured performance advantages.