# Knowly Requirements

## Requirement Status

- **Confirmed:** The architectural and technical directions listed in this document.
- **Proposed:** Behavior or implementation details that should be validated during development.
- **Investigate:** Choices that require benchmarks or compatibility checks before selection.

## Functional Requirements

### F1. Document Intelligence

- F1.1 The system shall accept documents from configured local directories or uploaded files where supported.
- F1.2 The system shall extract text and basic document metadata.
- F1.3 The system shall clean and normalize text before chunking.
- F1.4 The system shall split documents into overlapping chunks with configurable size and overlap.
- F1.5 The system shall retain source document identity and available page or section metadata for each chunk.
- F1.6 The system shall create embeddings and persist chunks and metadata in a vector index.
- F1.7 The system shall provide a repeatable ingestion status and support re-ingestion of changed documents.
- F1.8 PDF/image OCR support is **investigate** status and shall not be assumed for the initial implementation.

### F2. Retrieval Engine

- F2.1 The system shall support semantic retrieval using embeddings.
- F2.2 The system shall support BM25 keyword retrieval.
- F2.3 The system shall support hybrid retrieval with configurable semantic and keyword weights.
- F2.4 The system shall return a configurable number of ranked chunks.
- F2.5 Reranking is implemented as an optional lazy cross-encoder stage and remains disabled by default. An unavailable model returns the original candidate ranking.
- F2.6 Reciprocal Rank Fusion (RRF) is implemented as the hybrid score-combination method. It has not been benchmarked or proven superior.
- F2.7 The selected strategy shall be recorded with each benchmark or evaluation run.
- F2.8 Results shall include source identity and retrieval metadata for traceability.

### F3. Answer Generation

- F3.1 The system shall generate answers only from retrieved context.
- F3.2 The answer shall cite the source document and available section or page metadata.
- F3.3 The system shall return an explicit unanswerable response when evidence is insufficient or conflicting.
- F3.4 The system shall expose the retrieved evidence used to generate the answer.
- F3.5 Prompt templates shall be configurable or stored separately from orchestration code.
- F3.6 Ollama is the local inference backend; `llama3.2:3b` is the configurable conservative default and must not be presented as benchmark-selected.
- F3.7 Provider configuration shall be environment-driven and must not require secrets to be committed to source control.

### F4. Evaluation Engine

- F4.1 The system shall load versioned evaluation datasets containing questions and reference answers or relevant chunk identifiers.
- F4.2 The system shall calculate retrieval metrics including Recall@K, MRR, and NDCG.
- F4.3 The system shall calculate answer metrics for correctness, relevance, faithfulness, and source attribution where the selected method supports it.
- F4.4 The system shall measure end-to-end, retrieval, and generation latency.
- F4.5 The system shall record configuration, model, dataset, and system environment for repeatability.
- F4.6 The system shall support human-readable aggregate reports and machine-readable raw results.

### F5. Optimization Dashboard

- F5.1 The Streamlit frontend shall compare retrieval strategies over the same evaluation dataset.
- F5.2 The dashboard shall show retrieval metrics, answer metrics, latency percentiles, and resource observations.
- F5.3 The frontend shall show whether each configuration is an implementation result or merely a proposed configuration.
- F5.4 The dashboard shall not claim success without a saved benchmark run.
- F5.5 Cache behavior is proposed and shall not be enabled by default for correctness-sensitive evaluation runs.

### F6. API and Frontend

- F6.1 FastAPI shall expose document, query, evaluation, and analytics routes.
- F6.2 The API shall validate request and response data using Pydantic schemas.
- F6.3 Streamlit shall communicate with the backend through an HTTP API client.
- F6.4 API errors shall be returned consistently and shall not expose secrets or internal stack traces.
- F6.5 The API shall support local development and bind to a configurable host and port.

## Non-Functional Requirements

### Performance

- NFR-1 Development and evaluation shall be viable on 8 GB RAM and integrated graphics.
- NFR-2 The implementation shall avoid GPU-only dependencies and shall prefer CPU-compatible models and libraries.
- NFR-3 Embedding model batch size and candidate count shall be configurable to limit memory use.
- NFR-4 Latency shall be measured per stage and reported as P50/P95/P99 for repeatable queries.
- NFR-5 Initial targets are proposed targets: P95 end-to-end latency below 10 seconds on local test hardware. Final targets shall be set after baseline benchmarking.

### Reliability

- NFR-6 Optional reranking and caching shall degrade gracefully. If reranking is unavailable, the system shall return the original hybrid or semantic/keyword candidate ranking and record a warning. If caching is unavailable or a cache read/write fails, the system shall bypass the cache, execute the operation normally, and record the bypass or failure. Reranking and caching shall remain disabled by default.
- NFR-7 Document and answer failures shall be observable and attributed to the affected stage.
- NFR-8 Evaluation runs shall use deterministic settings where possible and shall record model and configuration versions.

### Security and Privacy

- NFR-9 Organizational documents and generated answers shall remain local by default.
- NFR-10 Secrets and credentials shall be supplied through environment variables or a secret store, not source files.
- NFR-11 The initial implementation shall not place documents or prompts in cloud services without explicit configuration.
- NFR-12 Authentication, authorization, tenant isolation, and content-level access control are required for production deployment but are outside the initial foundation.

### Maintainability and Portability

- NFR-13 Components shall have clear boundaries and testable interfaces.
- NFR-14 Configuration shall be externalized in YAML and environment variables.
- NFR-15 Dependencies shall be open-source or free for development where practical.
- NFR-16 The system shall provide logging with enough context to trace retrieval and generation failures.
- NFR-17 The repository shall document required Python and system dependencies.

### Usability

- NFR-18 Citations shall be readable and linked to the source available in the local system.
- NFR-19 Unanswerable questions shall produce a concise, actionable response.
- NFR-20 Configuration changes shall not require source-code edits for normal retrieval experiments.

## Hardware, Cost, and Deployment Constraints

- **Development target:** Windows workstation with 8 GB RAM and integrated graphics.
- **Compute:** CPU-first. GPU acceleration is optional and shall not be a hard requirement.
- **Storage:** Local disk capacity must accommodate raw documents, processed chunks, vector indexes, model caches, evaluation artifacts, and logs.
- **Memory:** Embedding, reranker, vector index, and LLM processes may compete for memory; limits and model selection must account for this.
- **Cost:** Prefer local open-source components and no required paid API. Ollama is the documented default provider; an optional paid provider must not be required for local development or evaluation.
- **Deployment:** Initial deployment is local or single-host. Containerization and distributed deployment remain future decisions.
- **Networking:** Ollama and backend services should default to loopback or private network bindings for development; production exposure requires authentication and TLS.

## Acceptance Basis

Acceptance for the foundation documentation is:

1. The project problem and scope are clearly stated.
2. Functional and non-functional requirements are traceable to system modules.
3. Hardware and deployment limits are realistic.
4. The distinction between confirmed, proposed, and investigated choices is visible.
5. No benchmark claim or completed feature is presented as fact.