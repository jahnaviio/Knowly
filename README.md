# Knowly

**Knowly — your organization's knowledge, at your fingertips.**

Knowly is a local-first knowledge intelligence application that ingests organizational documents, retrieves relevant evidence using semantic, keyword and hybrid search, generates cited answers with Ollama, and compares quality and response time through evaluation runs.

## Primary Experience

- **Home:** real document and conversation counts.
- **Ask Knowly:** persistent conversations, follow-up questions, Markdown answers and expandable sources.
- **Document Library:** drag-and-drop uploads, validation, duplicate detection, processing states, preview and deletion.
- **Evaluation Lab:** run the demo dataset and inspect real retrieval and answer metrics.
- **Performance Insights:** charts and exports generated from saved evaluation runs.
- **Settings:** theme, local models, search defaults and system status.

The React interface is the redesigned primary frontend. The existing Streamlit frontend remains available as a compatibility interface until the React replacement is retired explicitly.

## Technology

- React 19, TypeScript, Vite and Tailwind CSS
- Radix UI primitives, Lucide icons, Motion and Recharts
- Python 3.12, FastAPI and Pydantic
- Ollama with `llama3.2:3b` as a configurable default
- Sentence Transformers with `all-MiniLM-L6-v2`
- ChromaDB, BM25 and Reciprocal Rank Fusion
- SQLite for conversations and preferences
- pytest, Vite production builds and Oxlint

No paid API is required.

## Architecture

```mermaid
flowchart LR
    U[Employee or evaluator] --> R[React frontend]
    R --> A[FastAPI API]
    A --> D[Document parser and chunker]
    D --> E[Sentence Transformers]
    E --> C[ChromaDB]
    D --> B[BM25 index]
    A --> H[Semantic and keyword retrieval]
    C --> H
    B --> H
    H --> O[Ollama local model]
    O --> R
    A --> S[SQLite conversations and preferences]
    A --> J[JSON evaluation runs]
```

## Windows Installation

```powershell
cd C:\Users\jahna\OneDrive\Desktop\knowly
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env

cd frontend-react
npm install
cd ..

ollama serve
ollama pull llama3.2:3b
```

The first sentence embedding use may download `sentence-transformers/all-MiniLM-L6-v2`. Reranking is disabled by default.

## Run Knowly

Backend:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

React frontend:

```powershell
cd frontend-react
npm run dev -- --host 127.0.0.1 --port 5173
```

Open `http://127.0.0.1:5173`. API docs are at `http://127.0.0.1:8000/docs`.

Legacy Streamlit frontend:

```powershell
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501
```

## Demo Workflow

1. Open the React Document Library.
2. Use **Load demo documents** or upload a PDF, TXT or DOCX file.
3. Open Ask Knowly and ask a question.
4. Expand a source citation to inspect the supporting passage.
5. Open Evaluation Lab and run the demo dataset.
6. Open Performance Insights to inspect saved runs.

The demo dataset is fictional and not a human-validated ground-truth benchmark.

## Testing

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
cd frontend-react
npm run lint
npm run build
```

## Repository Structure

```text
backend/app/       FastAPI, RAG, persistence and evaluation
backend/tests/     Backend and SQLite tests
frontend-react/    React/TypeScript product frontend
frontend/          Legacy Streamlit frontend
configs/           YAML defaults
data/raw/          Source documents
data/evaluation/   Versioned evaluation datasets
docs/              Architecture and learning guides
scripts/           Ingestion and benchmark CLIs
storage/           ChromaDB, document registry and evaluation runs
```

## Screenshots

Add validated screenshots to this section after a demo walk-through.

## Known Limitations

- OCR is not implemented.
- Reranking requires an available compatible model and remains disabled by default.
- Ollama answers require a running Ollama service and locally installed model.
- Automatic answer metrics are heuristic estimates, not definitive factual correctness.
- Full benchmark runs may be slow on 8 GB CPU-only hardware.
- No public deployment, authentication, tenant isolation or enterprise access-control boundary is implemented.

## Documentation

- [How Knowly Works](docs/HOW_KNOWLY_WORKS.md)
- [Interview Guide](docs/INTERVIEW_GUIDE.md)
- [Architecture](docs/architecture.md)
- [System design](docs/system_design.md)
- [Requirements](docs/requirements.md)
- [Evaluation plan](docs/evaluation_plan.md)
- [Experiment log](docs/experiments.md)
