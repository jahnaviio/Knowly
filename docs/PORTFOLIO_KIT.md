# Knowly — Portfolio & Interview Kit

## Short GitHub Repository Description
> Local-first RAG document intelligence & evaluation platform built with React, FastAPI, ChromaDB, BM25/RRF hybrid search, SQLite, and Ollama — featuring grounded citations, deterministic contradiction cards, multipart query decomposition, and measurable retrieval benchmarks.

## Suggested GitHub Topics
`rag` `retrieval-augmented-generation` `fastapi` `react` `typescript` `chromadb` `bm25` `ollama` `sentence-transformers` `nlp` `ai-engineering` `llm-evaluation` `information-retrieval` `local-llm` `python`

## Concise Project Overview
Knowly is a local-first document intelligence platform that lets users upload PDF, TXT, and DOCX files (including DOCX tables), search them using semantic embeddings, BM25 keyword search, or hybrid Reciprocal Rank Fusion (RRF), and generate cited answers with a local Ollama model (`llama3.2:3b`) — with **no paid APIs required**. Beyond basic document Q&A, Knowly includes deterministic contradiction detection UI/API cards, sub-query decomposition for multi-part questions, topic-switch context isolation, SQLite conversation/evidence persistence, and a dedicated Evaluation Lab for reproducible Recall@K, MRR, NDCG@K, and latency tracking.

## 2–3 Minute Demo Video Script

1. **Hook & Home Dashboard (0:00–0:20):**  
   *"Hi, I'm demonstrating Knowly — a local-first RAG document intelligence and evaluation platform built with React, FastAPI, ChromaDB, BM25, and Ollama. Everything runs locally without paid APIs."* Show real document/conversation counts on **Home**.
2. **Document Library & Safety (0:20–0:45):**  
   Open **Document Library**. Show uploading/loading fictional policy docs, category selection, duplicate detection, text preview, and mention boundary-aware chunking + DOCX table extraction + safe UUID-based raw storage.
3. **Ask Knowly + Citations (0:45–1:25):**  
   Ask a multi-part question (*"How many paid leaves and sick leaves are available, and how do I apply?"*). Expand the source citations to show exact supporting passages. Switch topics in the same chat (*"What is the password policy?"*) to demonstrate context isolation, then ask an unanswerable question (*"What is the CEO's personal phone number?"*) to show safe refusal.
4. **Deterministic Contradiction Card (1:25–1:55):**  
   Query the two conflicting leave addenda (`20 days` vs `24 days`). Show the **Contradictory evidence** alert card displaying both sources, sections, and excerpts side by side without silently picking one value.
5. **Evaluation Lab & Performance Insights (1:55–2:25):**  
   Show **Evaluation Lab** (dataset stats, strategy selector, Recall@K/MRR/NDCG@K explanations) and **Performance Insights** (run comparison charts + CSV/JSON export). Briefly note our measured Meridian benchmark (`Hybrid Recall@5 = 1.0000`, `MRR = 0.9417`, `NDCG@5 = 0.9457`, `38/38` backend tests passing) and honestly mention the `llama3.2:3b` CPU latency/terseness trade-off.
6. **Settings & Wrap-up (2:25–2:40):**  
   Show **Settings** with real live `/api/ollama/health` status, theme toggle (light/dark), and close with GitHub/contact info.

## Three Resume Bullet Points (Evidence-Based)
- Engineered **Knowly**, a local-first RAG platform using **FastAPI, React 19/TypeScript, ChromaDB, cached BM25, and Ollama (`llama3.2:3b`)**, combining semantic and lexical retrieval via Reciprocal Rank Fusion (`Recall@5 = 1.0000`, `Recall@1 = 0.7917`, `MRR = 0.9417`, `NDCG@5 = 0.9457` on a 25-question, 8-document fictional evaluation corpus).
- Hardened RAG reliability by diagnosing and fixing retrieval/evaluation bugs: implemented boundary-aware chunking (`32 → 2` TXT boundary breaks), multipart sub-query decomposition, topic-switch context isolation, bounded document-deduplicated `NDCG@K`, path-traversal-safe document storage, and DOCX table extraction — backed by **38 passing pytest tests**.
- Built deterministic contradiction handling across schema, SQLite persistence, API, and React UI so conflicting documents surface both sources side by side rather than silently returning one value, alongside an Evaluation Lab and Performance Insights dashboard with live Ollama health checks and CSV/JSON exports.

## Likely AI Engineering Interview Questions (and Grounded Answers)

1. **Why combine BM25 and vector search with RRF instead of just using embeddings?**  
   Embeddings handle paraphrasing (e.g., *"yearly paid vacation"*), while BM25 catches exact codes/IDs like `POL-FIN-006` (ranked #1 in BM25 with score `14.754` while missed in MiniLM top-10). RRF fuses rank positions without normalizing incompatible raw score scales, and widening the internal candidate pool to `20` before slicing to `top_k=5` restored `Hybrid Recall@5` from `0.9083` to `1.0000`.
2. **How did you debug `Hybrid Recall@5` dropping after adding recursive chunking?**  
   I ran a 6-variant ablation on identical TXT/PDF corpora and discovered mid-sentence overlap prefixes glued irrelevant tails across sections (`26` mid-sentence starts), pushing cross-document hits out of Top-5. Switching to greedy paragraph packing with prose-only full-sentence overlap and a deeper RRF pool cut TXT breaks from `32` to `2` and recovered `Recall@5 = 1.0000` (and `Recall@1` from `0.7417 → 0.7917`).
3. **Why did your original `NDCG@K` exceed `1.0`, and how did you fix it?**  
   When datasets used document-level IDs instead of chunk IDs, multiple chunks from the same document accumulated DCG credit while IDCG assumed only one relevant item. Deduplicating retrieved document names while preserving first rank bounded `NDCG@K` strictly in `[0, 1]`, and filtering `unanswerable` records out of retrieval metrics prevented false `0.0` dilution.
4. **How do you handle conflicting documents without letting a small LLM hide the conflict?**  
   When `evidence_status == "contradictory"`, the backend constructs a deterministic `contradiction` payload (backfilling a second distinct source if the model only cited one), overrides terse model prose with both excerpts, persists it in SQLite, and renders a dedicated alert card in React showing both sources and sections.
5. **How did you handle multi-part questions and multi-turn topic switches?**  
   On `How many paid leaves and sick leaves are available, and how do I apply?`, the single combined query ranked `Annual Paid Leave (20 days)` at #6 outside `Top-5`. Splitting into 3 deterministic sub-queries placed each answer at #1. For follow-ups, `_is_referential_followup()` keeps unrelated prior turns out of both retrieval and generation context when the user switches topics (e.g., leave → password policy).
6. **How did you handle ChromaDB's distance metric?**  
   New collections use `hnsw:space: cosine`. For legacy collections created with Chroma's default squared L2 space, `distance_to_similarity()` applies `1 - distance / 2` (exact identity for unit-normalized embeddings) so scores stay meaningful in `[0, 1]` without forcing destructive re-indexing.
7. **What are Knowly's honest limitations?**  
   `llama3.2:3b` on CPU takes ~12–45 s per answer and occasionally compresses nuance on follow-ups; automatic lexical answer overlap is only a heuristic (human review remains ground truth); OCR for scanned PDFs and cross-encoder reranking are not enabled by default; authentication and multi-tenant isolation are out of scope for this local-first app.
