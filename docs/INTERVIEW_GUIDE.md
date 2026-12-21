# Knowly Interview Guide

## 30-second introduction

Knowly is a local-first document intelligence application that helps employees search organizational documents and receive evidence-based answers. It combines semantic search, BM25, hybrid ranking and Ollama generation, with a React interface and FastAPI backend. It also includes evaluation runs so retrieval quality and response time can be measured.

## Two-minute explanation

Organizations have large document collections, and keyword search alone misses useful wording variants. Knowly first extracts and chunks documents, creates local embeddings and stores them in ChromaDB. It also builds a BM25 index for lexical search. A user question can use semantic, keyword or hybrid RRF retrieval. The retrieved passages are sent to a local Ollama model with instructions to answer only from that evidence and cite real source passages.

The React frontend provides a simple employee experience for document upload, conversation history and source inspection. An advanced area provides evaluation datasets, retrieval metrics, latency observations and saved run history. The backend exposes thin FastAPI routes and keeps document, retrieval, generation and evaluation logic in separate modules. SQLite persists conversations and preferences, while evaluation runs are saved as JSON.

## Why React?

React provides reusable components and clear routing for the employee and administration experiences. Vite gives fast local development. Tailwind and Radix-compatible components provide consistent styling and accessible primitives.

## Why FastAPI?

FastAPI is Python-native, works well with Pydantic validation, provides interactive API documentation and is independent from the frontend. It can expose the existing RAG modules without embedding product logic in Streamlit or React.

## Why Ollama?

Ollama runs open-source language models locally. It avoids mandatory paid APIs and keeps documents and prompts on the development machine. It does require model setup and can be slow on CPU hardware.

## Why ChromaDB?

ChromaDB is a lightweight persistent vector store suitable for local development and a portfolio application. It also keeps the system understandable without a separate database server.

## Why Sentence Transformers?

Sentence Transformers can generate semantic embeddings in Python and run on CPU. MiniLM is small enough for the initial hardware target, though embedding quality should be measured rather than assumed.

## Why BM25 and RRF?

BM25 captures exact terminology. Semantic search captures meaning. Hybrid RRF combines rank positions instead of comparing raw scores from different systems. RRF is configurable and testable rather than assumed to be the best method.

## Important engineering decisions

- The frontend uses no paid API client.
- Embedding and Ollama models are lazily reused instead of loaded for every call.
- Reranking is disabled by default to protect 8 GB RAM machines.
- Sources are assembled from retrieved chunks and never fabricated.
- Conversations persist in SQLite.
- Evaluation runs append JSON files instead of overwriting previous runs.
- The Streamlit frontend remains available during React migration.

## Tradeoffs

- Local Ollama generation can be slower than a hosted API.
- MiniLM is lighter but less powerful than larger embeddings.
- Text extraction cannot recover scanned text without OCR.
- BM25 indexes are rebuilt from persisted chunk metadata when retrieval runs start.
- Automatic answer overlap metrics are approximations.
- SQLite is suitable for local single-device use, not distributed production.

## Common interview questions

**What happens when a document is uploaded?**

The backend validates the file type and size, parses text and page information, cleans and chunks the text, generates embeddings, stores the vectors and metadata, and saves a document registry record.

**How do you prevent hallucination?**

Knowly retrieves evidence first, includes it in a constrained prompt and returns citations only from retrieved chunks. It also has a missing-evidence response. Model output is still not guaranteed factual without human review.

**How does follow-up context work?**

A conversation ID sends the recent conversation turns into the retrieval and generation request so a question such as “Does this apply to probation employees?” can refer to the previous leave-policy discussion.

**How does evaluation work?**

A versioned JSON dataset supplies questions, reference answers and relevant document or chunk IDs. The runner executes retrieval and generation, calculates rank metrics and answer heuristics, records latency and hardware details, and saves append-only JSON results.

**What has been tested?**

Python unit/API tests are runnable, a production React build has been completed, lint has passed, demo ingestion has indexed documents, hybrid retrieval has been tested live, and one Ollama answer was returned with a real source citation. The full 7-question benchmark was not completed on the CPU-only machine.

**What would you improve next?**

- Implement PDF text-preview rendering.
- Add OCR as an optional component.
- Add streamed Ollama responses.
- Complete P50/P95 benchmark comparison across all modes.
- Add human-review fields to evaluation runs.
- Add authentication and role-based access for production use.

## Demonstration order

1. Open the React home dashboard.
2. Upload or load demo documents.
3. Open a document preview.
4. Ask “How many paid vacation days are available in the first year?”
5. Expand the source citation.
6. Ask a follow-up question.
7. Open Evaluation Lab and run the demo dataset.
8. Open Performance Insights and explain the empty or saved-run state honestly.
9. Open Settings and demonstrate theme and search preferences.

Do not claim benchmark improvement or performance optimization without a completed saved run.
