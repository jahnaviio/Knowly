# Knowly Evaluation Plan

## Evaluation Principles

Knowly should be evaluated as a pipeline, not only as a chatbot. Retrieval, answer generation, latency, and resource use can fail independently. Evaluation runs must use a versioned dataset and retain configuration details so results are repeatable.

No benchmark result should be added to documentation until it is produced by an actual run.

## Evaluation Dataset

The initial dataset should include:

- at least one question per supported content type;
- reference answers or relevant document chunk IDs;
- direct, cross-document, and unanswerable questions;
- questions with different terminology and paraphrases;
- document metadata and a known source set.

Dataset files should be versioned under `data/evaluation/`. Reference answers may be used for offline answer evaluation, while human review should remain the ground truth for ambiguous cases.

## Retrieval Metrics

### Recall@K

The proportion of relevant chunks retrieved within the top $K$ results, averaged across queries. This means Recall@K is the fraction of the known relevant set found in the retrieved top $K$, not merely whether at least one result is relevant.

For a query $q$, if $R_q$ is the set of relevant chunks and $A_{q,K}$ is the retrieved top-$K$ set:

$$\text{Recall@K}(q)=\frac{|R_q \cap A_{q,K}|}{|R_q|}$$

Report the mean across the dataset. Start with $K=5$ and add $K=10$ when retrieval output supports it.

### Mean Reciprocal Rank (MRR)

The reciprocal rank of the first relevant retrieved chunk, averaged across questions:

$$\text{RR}(q)=
\begin{cases}
\frac{1}{r_q}, & \text{if the first relevant result is at rank } r_q\\
0, & \text{if no relevant result is retrieved}
\end{cases}$$

$$\text{MRR}=\frac{1}{N}\sum_{i=1}^{N}\text{RR}(q_i)$$

This rewards configurations that place the first correct chunk near the top. A query with no relevant result contributes $0$ to MRR rather than being excluded from the average.

### Normalized Discounted Cumulative Gain (NDCG@K)

Measures ranking quality by rewarding more relevant chunks at higher positions. Use binary relevance initially, then graded relevance if relevance levels are added.

Report NDCG@5 and NDCG@10 where the dataset size supports both values.

## Answer Metrics

Answer metrics should be separated into automatic and human-reviewed measures.

### Correctness

- **Automatic:** compare the generated answer with the reference answer using an LLM judge or a clearly documented metric.
- **Human:** independent reviewers mark the answer as correct, partially correct, or incorrect.
- **Scale:** pass/partial/fail per answer.

An LLM judge is useful for iteration but should not be presented as perfect ground truth.

### Relevance

Check whether the answer directly addresses the question without major irrelevant material. Report a $0$–$1$ or $0$–$5$ rubric consistently.

### Faithfulness

Determine whether answer claims are supported by the retrieved evidence. Flag unsupported, contradicted, or source-misrepresented claims.

### Source Attribution

Check whether a cited source exists, whether the citation points to the relevant evidence, and whether the answer includes all critical sources required to support its conclusion.

### Unanswerable Accuracy

For questions outside the evidence set, measure whether the system refuses or admits uncertainty rather than fabricating an answer. Also measure whether the system incorrectly refuses a well-supported answer.

## Latency and Resource Metrics

Record the following for each query:

- end-to-end latency;
- retrieval latency;
- reranking latency when enabled;
- generation latency;
- P50, P95, and P99 latency;
- peak memory usage where reliable measurement is available;
- CPU utilization;
- generated token count and prompt token count if reported by the provider;
- embedding and model cache status.

Exact measurement tools and resource counters must be documented with each run. A single timing sample is insufficient for a performance conclusion.

## Initial Experimental Matrix

| Experiment | Retrieval | Reranker | Embedding | Generation | Status |
|---|---|---|---|---:|---|
| Baseline keyword | BM25 | Off | N/A | Ollama, selected model | Proposed |
| Baseline semantic | Semantic | Off | Selected model | Ollama, selected model | Proposed |
| Hybrid default | Hybrid 0.7/0.3 | Off | Selected model | Ollama, selected model | Proposed; weights need validation |
| RRF hybrid | Reciprocal Rank Fusion | Off | Sentence Transformers MiniLM | Ollama llama3.2:3b | Implemented; not yet benchmarked |
| Hybrid reranked | Hybrid | On | Selected model | Ollama, selected model | Investigate |
| Chunking comparison | Same as best baseline | Off | Selected model | Ollama, selected model | Proposed |

Top-$K$, chunk size, chunk overlap, models, and weights must be fixed for each run and saved with results.

## Hardware-Aware Benchmark Setup

- Run on the 8 GB RAM, integrated-graphics development machine for the baseline.
- Keep unrelated applications closed when collecting resource measurements.
- Warm up the embedding and generation services before timed runs.
- Use a fixed, repeatable query set and at least several repetitions per query if runtime permits.
- Avoid concurrent benchmark queries unless concurrency is itself being measured.
- Record the operating system, Python version, Ollama version, model identifiers, and package versions.
- Start with a CPU-compatible, bounded embedding batch size and a small or moderate local language model.

## Cost Evaluation

For local Ollama use, cost categories are:

- approximate electricity cost per benchmark run;
- disk storage for models and indexes;
- developer time spent on model or index setup;
- peak memory and model loading cost.

Cloud provider costs are not included in the initial Ollama-first plan. If a hosted provider is tested, report token prices, request counts, input/output tokens, and network latency.

## Execution Procedure

1. Freeze the evaluation dataset and source documents.
2. Record software and hardware versions.
3. Rebuild or reuse the exact index version named in the run configuration.
4. Run retrieval-only metrics first.
5. Run answer generation against the fixed retrieved evidence.
6. Record latency and resource observations.
7. Apply human review to ambiguous or low-scoring answers.
8. Export raw results and an aggregate summary.
9. Save conclusions to `docs/experiments.md` only after verifying the run.

## Reporting Format

Every benchmark should include:

- run date and identifier;
- dataset name and version;
- source document/index version;
- retrieval mode and parameters;
- embedding and reranker model identifiers;
- generation provider and model;
- hardware and software environment;
- retrieval and answer metric aggregates;
- P50/P95/P99 latency;
- resource observations;
- limitations and next experiments.

## Baseline Targets

Initial targets are planning hypotheses, not achieved outcomes:

- establish a repeatable retrieval baseline before advanced reranking;
- use Recall@5 and MRR to identify whether relevant evidence reaches the top results;
- target more than 90% of valid answers to be grounded in retrieved evidence; exact correctness targets should be set after a human-reviewed dataset is available;
- target P95 end-to-end latency below 10 seconds on the development machine, subject to model and hardware validation.

These targets must be revised after the first reproducible benchmark if they are unrealistic.