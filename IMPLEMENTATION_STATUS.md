# Knowly Implementation Status

## Completed

- React/TypeScript/Vite product frontend.
- Responsive light/dark Knowly design system.
- Sidebar navigation and mobile navigation.
- Real Home dashboard data.
- Document library upload, demo loader, search, filtering, sorting, preview and deletion.
- Persistent document registry and ChromaDB indexing.
- Semantic, BM25 and hybrid RRF retrieval.
- Ollama answer generation with source citations.
- SQLite conversations and preferences.
- Follow-up question context from recent conversation turns.
- Evaluation Lab with real run execution and saved JSON runs.
- Performance Insights with real run history and Recharts.
- Settings with persisted preferences and system status.
- Backend CORS for the local React origin.
- 19 backend tests passing.
- React lint passing.
- React production build passing.
- Desktop and mobile browser verification on the document library.

## Implemented but Requires External Setup or Runtime Validation

- Live Ollama generation requires `ollama serve` and a local model.
- The first MiniLM embedding use may download model data.
- Optional reranking requires loading a cross-encoder model and remains disabled by default.
- Full evaluation benchmarks are slow on 8 GB CPU-only hardware.
- PDF preview currently opens or exposes the source file and text excerpts rather than an embedded PDF viewer.

## Not Implemented

- OCR for scanned PDFs.
- Human-validated ground-truth answer review.
- Definitive factual-correctness metrics.
- Authentication and role-based access.
- Public deployment and production security controls.
- Tenant isolation and multi-user isolation.
- Multi-user concurrent benchmark controls.

## Remaining next steps

1. Add an embedded PDF page viewer if page-level preview becomes necessary.
2. Add OCR behind an explicit optional setting.
3. Run the full evaluation suite on hardware that can support acceptable Ollama latency.
4. Add human-reviewed answer correctness fields.
5. Add backend streaming for Ollama responses.
6. Add frontend interaction tests for upload, chat and evaluation workflows.
7. Update experiment logs only after JSON benchmark runs complete.

## Exact validation commands

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
cd frontend-react
npm run lint
npm run build
```

## Local start commands

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
cd frontend-react
npm run dev -- --host 127.0.0.1 --port 5173
```
