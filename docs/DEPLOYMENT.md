# Knowly — Deployment Guide (Vercel + Render)

This guide documents how to deploy Knowly's **React + TypeScript + Vite frontend** on **Vercel** and its **FastAPI backend** on **Render**, without changing the local-first architecture.

> [!IMPORTANT]
> **Critical Cloud Hosting Constraints (Read Before Deploying)**
> 1. **Ollama cannot run inside a Render Web Service.** Knowly currently supports only `LLM_PROVIDER=ollama` (`backend/app/generation/llm.py`). On Render, `/api/ollama/health` will report `reachable: false` and answer generation will gracefully show an unavailable message (retrieval and citations still work) unless you either point `OLLAMA_BASE_URL` at an externally hosted Ollama server over HTTPS or add a cloud LLM adapter in a future change.
> 2. **Render Free tier (`512 MB` RAM) is too small for `sentence-transformers/all-MiniLM-L6-v2` + PyTorch.** Local audit measurements showed **~624–675 MB RSS** after loading the embedding model. Use at least **Render Standard (`2 GB` RAM)** for document indexing and semantic retrieval.
> 3. **Render's default filesystem is ephemeral.** Uploaded files (`data/raw/`), ChromaDB (`storage/chroma/`), SQLite (`storage/knowly.db`), and evaluation runs (`storage/evaluation_runs/`) are wiped on every restart/redeploy unless you attach a **Render Persistent Disk** (paid plan) mounted at e.g. `/var/data`.

---

## 1. Hosting Compatibility Matrix

| Component | Vercel | Render | Required Action |
| --- | :---: | :---: | --- |
| React 19 + Vite UI (`frontend-react/`) | **Works** | — | Set Root Directory to `frontend-react`; `vercel.json` handles SPA rewrites |
| FastAPI API (`backend.app.main:app`) | — | **Works** | Start with `--host 0.0.0.0 --port $PORT` |
| Document uploads (`PDF`/`TXT`/`DOCX` + tables) | — | **Needs Persistent Disk** | Mount disk (e.g. `/var/data`) & set `DATA_DIR=/var/data/data` |
| ChromaDB & SQLite (`storage/`) | — | **Needs Persistent Disk** | Set `STORAGE_DIR=/var/data/storage` |
| `all-MiniLM-L6-v2` embeddings (CPU) | — | **Needs ≥2 GB RAM** | Free tier (`512 MB`) will OOM; pick Standard (`2 GB`) or higher |
| BM25 keyword search (`rank-bm25`) | — | **Works** | Lightweight in-memory index |
| Ollama (`llama3.2:3b`) | — | **Not supported natively** | Point `OLLAMA_BASE_URL` to a separate GPU/VPS Ollama server, or add a cloud LLM provider later |
| Legacy Streamlit (`frontend/`) | — | Not needed | Included in `requirements.txt` (adds install time; kept to preserve existing compatibility) |

---

## 2. Exact Render Dashboard Settings (Backend)

Create a new **Web Service** on Render connected to your GitHub repository:

| Setting | Exact Value |
| --- | --- |
| **Root Directory** | *(leave blank — repository root)* |
| **Runtime** | `Python 3` |
| **Branch** | `main` |
| **Build Command** | `pip install -r requirements.txt` |
| **Start Command** | `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT` |
| **Health Check Path** | `/api/health` |
| **Instance Type** | **Standard (`2 GB` RAM)** minimum for Sentence Transformers |

### Render Environment Variables
| Key | Value |
| --- | --- |
| `PYTHON_VERSION` | `3.12.10` *(recommended)* |
| `APP_ENV` | `production` |
| `CORS_ORIGINS` | `https://<your-vercel-project>.vercel.app` *(exact URL, **no wildcard `*`**)* |
| `STORAGE_DIR` | `/var/data/storage` *(only when Persistent Disk is mounted at `/var/data`)* |
| `DATA_DIR` | `/var/data/data` *(only when Persistent Disk is mounted at `/var/data`)* |
| `OLLAMA_BASE_URL` | `https://<your-external-ollama-host>` *(required for live answers; leave unset if testing retrieval-only)* |
| `LLM_MODEL` | `llama3.2:3b` *(or whichever model is installed on your external Ollama host)* |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` |
| `ENABLE_CACHE` | `false` |

### Render Persistent Disk (Required to Keep Data Across Restarts)
- **Mount Path:** `/var/data`
- **Size:** `2 GB`–`5 GB` starter (scales with uploaded PDFs + ChromaDB vectors + HuggingFace cache if desired; optionally set `HF_HOME=/var/data/hf_cache` so MiniLM doesn't re-download on restarts).

> **Note:** On `config.py`, environment variables now properly take precedence over `configs/settings.yaml`, and `DATA_RAW` / `DATA_PROCESSED` / `DATA_EVALUATION` derive automatically from `DATA_DIR` when `DATA_DIR` is set.

---

## 3. Exact Vercel Dashboard Settings (Frontend)

Create a new **Project** on Vercel connected to the same GitHub repository:

| Setting | Exact Value |
| --- | --- |
| **Root Directory** | `frontend-react` |
| **Framework Preset** | `Vite` |
| **Branch** | `main` |
| **Install Command** | `npm install` *(default)* |
| **Build Command** | `npm run build` |
| **Output Directory** | `dist` |

### Vercel Environment Variable
| Key | Value |
| --- | --- |
| `VITE_API_BASE_URL` | `https://<your-render-service>.onrender.com` *(no trailing slash needed — client also trims trailing slashes automatically)* |

SPA route fallback is already configured in [frontend-react/vercel.json](../frontend-react/vercel.json) so refreshing `/ask`, `/documents`, `/evaluation`, `/insights`, or `/settings` never returns `404`.

---

## 4. Values Requiring Your Input (Before Deploying)

1. **GitHub repository URL** (to push `main` first).
2. **Your Render service URL** (`https://<your-render-service>.onrender.com`) → enter into Vercel `VITE_API_BASE_URL`.
3. **Your Vercel production URL** (`https://<your-vercel-project>.vercel.app`) → enter into Render `CORS_ORIGINS`.
4. **Your cloud LLM strategy:**
   - Option A: External HTTPS Ollama host URL (`OLLAMA_BASE_URL`).
   - Option B: Future code update adding a cloud LLM adapter (e.g., Groq/OpenRouter/Gemini/OpenAI API).
5. **Render plan / Persistent Disk decision:** Standard (`2 GB` RAM) + Persistent Disk mounted at `/var/data` (required for reliable embeddings and persistent uploads).

---

## 5. Beginner-Friendly Deployment Checklist

1. **Push `main` to GitHub** *(after you create the GitHub repo and approve the push)*.
2. **Deploy Backend on Render:**
   - New → **Web Service** → select your GitHub `knowly` repo.
   - Leave **Root Directory** blank.
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`
   - Health Check Path: `/api/health`
   - Choose **Standard (`2 GB` RAM)** if using local `all-MiniLM-L6-v2` embeddings.
   - Attach a **Persistent Disk** at `/var/data`.
   - Add env vars: `PYTHON_VERSION=3.12.10`, `APP_ENV=production`, `STORAGE_DIR=/var/data/storage`, `DATA_DIR=/var/data/data`, `HF_HOME=/var/data/hf_cache`.
   - Deploy and copy the generated Render URL (`https://<your-render-service>.onrender.com`).
   - Confirm `https://<your-render-service>.onrender.com/api/health` returns `{"status":"ok",...}`.
3. **Deploy Frontend on Vercel:**
   - New Project → import the same GitHub `knowly` repo.
   - Set **Root Directory** to `frontend-react`.
   - Framework Preset: `Vite`, Build Command: `npm run build`, Output Directory: `dist`.
   - Add env var: `VITE_API_BASE_URL` = your Render URL.
   - Deploy and copy the generated Vercel URL (`https://<your-vercel-project>.vercel.app`).
4. **Connect CORS on Render:**
   - Go back to Render → Environment → add `CORS_ORIGINS` = `https://<your-vercel-project>.vercel.app` (if you later add a custom domain, comma-separate both — **never use `*`**).
   - Save (Render automatically restarts the service).
5. **Verify Live:**
   - Open your Vercel URL → check **Settings** (Backend = `Connected`, Ollama badge accurately reflects external Ollama status).
   - Refresh `/documents` and `/ask` directly in the browser (confirms `vercel.json` SPA routing works).
   - Upload a small test PDF/TXT and verify it persists after a Render restart (confirms Persistent Disk works).

---

## 6. Local Development (Unchanged)

Without any `.env` changes, local defaults continue working identically:
- Backend: `.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000`
- Frontend: `cd frontend-react && npm run dev -- --host 127.0.0.1 --port 5173`
- Default allowed CORS origins include `http://127.0.0.1:5173`, `http://localhost:5173`, `http://127.0.0.1:8501`, and `http://localhost:8501`.
