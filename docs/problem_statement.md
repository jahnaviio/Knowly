# Knowly Problem Statement

## Real-World Problem

Organizations maintain large collections of policies, procedures, technical manuals, reports, and internal knowledge resources. Employees need accurate answers quickly, but traditional keyword search depends on exact wording and often returns documents that are not relevant to the question. General-purpose chatbots may generate fluent answers that are unsupported by the organization's sources or may be slow and expensive to run.

Knowly addresses this problem by combining controlled document retrieval with answer generation. The system should retrieve evidence from approved organizational documents, generate an answer grounded in that evidence, identify the source passages, and say when the available information is insufficient rather than inventing an answer.

## Target Users

- **Employees and general users:** Search organizational knowledge in natural language and receive cited answers.
- **HR and operations teams:** Find and explain policy information while preserving traceability to source documents.
- **Engineering and support teams:** Search technical documentation and troubleshoot from internal material.
- **Document owners and administrators:** Manage ingestion, monitor document coverage, and identify stale or missing content.
- **Researchers and evaluators:** Measure retrieval quality, answer quality, latency, and resource use across configurations.

## Real-World Use Cases

1. An employee asks for the company's leave policy and receives a direct answer with policy citations and relevant section references.
2. A support engineer searches a technical runbook and asks for the correct recovery sequence for an incident.
3. A manager asks for a comparison between procedures in two report versions and receives evidence for both conclusions.
4. A question falls outside the indexed documents; the system reports that it cannot answer reliably instead of hallucinating.
5. An administrator compares hybrid retrieval against semantic or keyword retrieval using the evaluation dataset.

## Project Objectives

1. Build a modular Python RAG pipeline for document ingestion, retrieval, answer generation, evaluation, and optimization.
2. Support semantic search, BM25 keyword search, configurable hybrid retrieval, and reranking as investigation and implementation progress.
3. Produce evidence-based answers with source citations and explicit unanswerable-question behavior.
4. Measure retrieval and answer quality with repeatable offline datasets and public, documented metrics.
5. Benchmark latency, memory use, and CPU utilization so configuration choices are evidence-based.
6. Keep the initial implementation lightweight enough for an 8 GB RAM Windows development machine.

## Scope

### Initial Scope

- Local document ingestion and indexing.
- PDF and text-oriented document support; additional formats are to be investigated.
- Chunk-level metadata for document title, source, page or section where available, and ingestion timestamp.
- Semantic, keyword, hybrid, and reranking experiments.
- Local LLM answer generation through Ollama, subject to model compatibility and resource limits.
- Citation-bearing answers and a conservative unanswerable response.
- Evaluation datasets, retrieval metrics, answer metrics, and latency benchmarks.
- A Streamlit interface for document management, questions, evaluation, and optimization views.
- A FastAPI backend that separates API concerns from retrieval and generation services.

### Explicitly Out of Scope for the Foundation Phase

- Production identity and access management.
- Fine-tuning or training custom embedding or language models.
- Real-time synchronization with external document stores.
- Enterprise-grade content security, encryption, and audit controls.
- Guaranteed support for every document format or language.
- Production-scale load balancing, multi-region deployment, or formal service-level guarantees.

## Success Criteria

The implementation is successful when the modular RAG pipeline, evidence behavior, evaluation system, dashboard, and repeatable benchmarks are demonstrably runnable. No benchmark result should be reported until it is produced and saved by an executed run.

## Risks and Constraints

- **Limited hardware:** 8 GB RAM and integrated graphics require small models, bounded batch sizes, CPU-compatible libraries, and realistic concurrency limits.
- **Hallucination:** Generation must remain constrained by retrieved evidence and must expose source passages.
- **Retrieval ambiguity:** Documents may use inconsistent terminology or contain tables and diagrams.
- **Parsing quality:** OCR, layout extraction, tables, and file format handling vary in reliability and are not assumed solved.
- **Cost and privacy:** Local Ollama and open-source components reduce cloud cost and improve data locality, but model deployment and storage still consume resources.
- **Index drift:** Changes to source documents require re-ingestion and, if needed, re-evaluation.

## Proposed Design Status

Knowly now implements a Python/FastAPI/Streamlit scaffold with ChromaDB, Sentence Transformers, BM25, RRF, optional reranking, Ollama generation, and modular evaluation. Conservative defaults are Ollama `llama3.2:3b`, MiniLM embeddings, and RRF k=60. Chunk settings and model quality still require runtime benchmarking; OCR and reranking quality are not yet validated.