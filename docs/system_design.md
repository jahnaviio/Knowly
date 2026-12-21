# Knowly System Design

## Design Principles

- Keep document ingestion, retrieval, generation, evaluation, and optimization behind distinct interfaces.
- Use configuration rather than code changes for normal model and retrieval experiments.
- Preserve document provenance through chunk metadata and API responses.
- Fail clearly at the responsible pipeline stage.
- Optimize for one small workstation first, then support larger deployments through replaceable components.
- Measure every optimization against a fixed evaluation dataset.

## Logical Components

### 1. Document Intelligence

Responsible modules:

- `loader.py`: discover and read source documents.
- `parser.py`: extract text and available metadata.
- `chunker.py`: clean text and create overlapping chunks.
- `indexer.py`: generate embeddings and update persistent stores.

Outputs: processed chunks, document metadata, and vector-index records.

### 2. Retrieval Engine

Responsible modules:

- `semantic.py`: retrieve chunks using vector similarity.
- `keyword.py`: retrieve chunks using BM25.
- `hybrid.py`: combine semantic and keyword candidate sets.
- `reranker.py`: optionally reorder candidates using a secondary model.

The retrieval interface should accept a query and configuration and return ranked chunks with source metadata and scores.

Hybrid retrieval implements Reciprocal Rank Fusion (RRF). RRF combines each document's rank in the semantic and keyword lists using $1/(k+r)$ with configurable $k$, avoiding direct comparison of raw similarity and BM25 scores. RRF is implemented but has not been benchmarked against the demo dataset; its current selection does not imply a measured quality advantage.

### 3. Answer Generation

Responsible modules:

- `prompts.py`: build evidence-constrained prompt templates.
- `llm.py`: connect to Ollama or another configurable provider.
- `answer.py`: assemble the answer, citations, evidence, and unanswerable status.

### 4. Evaluation Engine

Responsible modules:

- `dataset.py`: load and validate evaluation records.
- `retrieval_metrics.py`: calculate rank-based retrieval metrics.
- `answer_metrics.py`: calculate correctness and evidence-oriented answer metrics.
- `evaluator.py`: run strategies against datasets and aggregate results.

### 5. Optimization

Responsible modules:

- `benchmark.py`: execute repeatable performance runs.
- `latency.py`: measure stage timings and latency percentiles.
- `caching.py`: support optional caching for approved operations.

## Data Model

A document record should contain at least:

- stable document identifier;
- source path or URI;
- document title when available;
- format;
- ingestion status and timestamp;
- processed or removed state.

A chunk record should contain at least:

- chunk identifier;
- document identifier;
- text;
- chunk position;
- page or section metadata when available;
- embedding ID or associated vector store key;
- ingestion or index version.

An evaluation record should contain:

- question;
- reference answer or relevant chunk IDs;
- dataset name and version;
- optional question category;
- source restrictions.

## Runtime Data Flow

```mermaid
flowchart LR
    A[Raw documents] --> B[Document loader]
    B --> C[Parser and cleaner]
    C --> D[Chunker]
    D --> E[Embedding model]
    E --> F[ChromaDB vector index]
    D --> G[BM25 document index]

    H[User question] --> I[Retrieval mode]
    I --> F
    I --> G
    F --> J[Hybrid combiner]
    G --> J
    J --> K[Reranker optional]
    K --> L[Evidence context]
    L --> M[Prompt builder]
    M --> N[Local Ollama model]
    N --> O[Cited answer or unanswerable response]
    O --> P[FastAPI]
    P --> Q[Streamlit UI]
```

## Ingestion Flow

1. Discover documents from a configured source or API request.
2. Read the document and extract text and basic metadata.
3. Validate text and remove low-value artifacts.
4. Split text into overlapping chunks.
5. Generate embeddings in bounded batches.
6. Persist document and chunk metadata and write the vector/BM25 indexes.
7. Report counts, failures, and index version.

A failed document should be recorded as an ingestion failure rather than silently omitted.

## Query Flow

1. Receive and validate a natural-language question.
2. Generate a query embedding for semantic retrieval.
3. Run the selected semantic, keyword, or hybrid retrieval path.
4. Apply reranking only when enabled and available.
5. Limit evidence to the configured context budget.
6. Generate an answer with citations or an unanswerable response.
7. Return the answer, evidence, latency fields, and configuration metadata.

## Storage Boundaries

- **Raw data:** `data/raw/`.
- **Processed text and chunks:** `data/processed/`.
- **Evaluation datasets:** `data/evaluation/`.
- **Indexes and artifacts:** `storage/`.
- **Runtime settings:** `configs/settings.yaml` and environment variables.

ChromaDB is the initial vector store choice. FAISS and alternative stores remain future alternatives and should be introduced only if ChromaDB limits are measured.

## API Boundary

FastAPI should expose separate route groups for documents, queries, evaluation, and analytics. The API layer should validate inputs and call pipeline interfaces but should not contain retrieval algorithms or prompt construction logic.

## Configuration

Recommended configuration groups:

- application identity and logging;
- raw, processed, evaluation, and storage paths;
- chunk size and overlap;
- embedding model and batch size;
- retrieval strategy and weights;
- reranker enablement and candidate limit;
- generation provider, model, temperature, token limit;
- cache enablement and TTL;
- benchmark and evaluation settings.

The generation configuration uses Ollama `llama3.2:3b` as a conservative default. It was not selected through a completed benchmark. Embeddings use `sentence-transformers/all-MiniLM-L6-v2`, loaded lazily on the CPU. Reranking remains disabled until explicitly enabled.