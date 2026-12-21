# How Knowly Works

Knowly is an application that searches your documents before asking an AI model to write an answer. This keeps the answer connected to real source material.

## The complete flow

```mermaid
flowchart LR
    A[Upload a PDF, TXT or DOCX] --> B[Extract text]
    B --> C[Clean text]
    C --> D[Split into passages]
    D --> E[Create embeddings]
    E --> F[Store in ChromaDB]
    D --> G[Build BM25 index]
    H[Ask a question] --> I[Search passages]
    F --> I
    G --> I
    I --> J[Choose relevant evidence]
    J --> K[Send evidence and question to Ollama]
    K --> L[Answer with source citations]
```

## Chunking

A chunk is a smaller section of a document. Long documents are split because AI retrieval and model context windows work better with bounded passages.

Example:

- Original document: a 40-page employee handbook
- Chunk size: roughly 512 characters
- Overlap: repeated text at boundaries to preserve context

## Embeddings

An embedding is a list of numbers that represents the meaning of text. Similar meanings produce vectors that are close together.

Knowly uses Sentence Transformers to turn chunks and questions into embeddings. ChromaDB stores and searches those vectors.

## Semantic search

Semantic search asks: “Which passages mean something similar to this question?” It can find relevant text even when the exact words differ.

Example: “How much vacation do new employees receive?” can match text that says “Employees receive 15 paid vacation days in their first year.”

## BM25 keyword search

BM25 is a ranked keyword method. It favors passages containing unusual, repeated or highly relevant terms.

This is useful when the question contains exact policy names, procedure codes or distinctive terminology.

## Hybrid search

Hybrid search combines semantic and keyword results. Knowly uses Reciprocal Rank Fusion (RRF), which combines positions in ranked lists without comparing unrelated raw scores directly.

RRF score behavior is configurable through `rrf_k`, but a score is not a factual-confidence score.

## Reranking

Reranking is optional. A cross-encoder rereads the question and candidate passages, then reorders them. It can improve ranking but uses additional memory and time, so it is disabled by default.

## Top K

Top K means “how many passages should Knowly inspect?”

- Lower K: faster, narrower context.
- Higher K: more possible evidence, higher cost and possible irrelevant passages.

## RAG

RAG means Retrieval-Augmented Generation. Knowly retrieves relevant passages and gives those passages to a local language model as evidence.

RAG is useful because it allows the answer to cite organizational documents. It does not automatically prove that every model statement is correct.

## Citations

A citation identifies the source document and page or passage used by an answer. Knowly creates citations only from retrieved chunks, not by guessing a page number.

## Insufficient evidence

If there are no relevant chunks or the evidence is weak, Knowly should say that the documents do not contain enough information. It must not invent a policy or procedure.

## Hallucination

A hallucination is a confident answer unsupported by evidence. Evidence-only prompts and citations reduce hallucination risk but do not remove it completely.

## Evaluation

Knowly measures retrieval and answer behavior separately:

- Recall@K: how much relevant evidence is found.
- MRR: where the first relevant result appears.
- NDCG: whether relevant results appear near the top.
- Answer overlap: a heuristic approximation of reference similarity.
- Citation correctness: whether cited chunks correspond to the answer context.
- Unanswerable behavior: whether missing-evidence questions are handled safely.

These metrics are useful engineering evidence, not an absolute promise of factual accuracy.

## Latency

Latency is the response time of a stage or complete request. P50 means the middle measured latency. P95 means 95 percent of measured requests are faster than that value.

The development machine is CPU-only and has 8 GB RAM. Embedding and Ollama model loading can therefore dominate measured response time.

## Persistence

Documents and indexes are stored locally. Conversation history and preferences use SQLite. Evaluation runs are saved as JSON files under `storage/evaluation_runs/`.
