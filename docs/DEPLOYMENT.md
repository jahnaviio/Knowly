# Knowly — Deployment Guide (Vercel + Render)

Knowly supports **two deployment modes** without changing its architecture:
- **Local-first default (no API keys needed):** `LLM_PROVIDER=ollama`, `EMBEDDING_PROVIDER=local` (`all-MiniLM-L6-v2`).
- **Free-first cloud mode (Render Free `512 MB` RAM + Vercel Hobby):** `LLM_PROVIDER=gemini`, `EMBEDDING_PROVIDER=gemini` (zero PyTorch RAM loaded at runtime!).

---

## 1. Measured Memory Breakdown (Why `all-MiniLM-L6-v2` OOMs on Render Free)

Measured locally on Python `3.12.10` (CPU-only):

| Step | Process RSS | Delta |
| --- | :---: | :---: |
| Python baseline | `17.3 MB` | — |
| `fastapi` + `httpx` + `rank-bm25` + `pymupdf` + `python-docx` | `85.2 MB` | `+67.9 MB` |
| **`+ chromadb`** *(runtime footprint with `EMBEDDING_PROVIDER=gemini`)* | **`101.7 MB`** | **`+16.5 MB`** |
| `+ torch` | `260.6 MB` | `+158.9 MB` |
| `+ sentence_transformers` | `356.8 MB` | `+96.2 MB` |
| `+ all-MiniLM-L6-v2` loaded *(idle, before multi-doc encoding spikes)* | **`468.2 MB`** | `+111.4 MB` |

**Key takeaway:**
- The MiniLM weights are only **`~111 MB`** — **`torch` + `sentence_transformers` alone consume `~255 MB`** before loading any model!
- Under real multi-document indexing/querying, total RSS reaches **`~624–675 MB`**, which exceeds Render Free's **`512 MB` limit** and triggers OOM crashes. Even a smaller PyTorch sentence-transformers model cannot reliably leave safe headroom on `512 MB`.
- Switching to **`EMBEDDING_PROVIDER=gemini`** skips importing `torch`/`sentence_transformers` entirely, keeping runtime RSS around **`~102 MB`** (plenty of headroom on Render Free!).

> [!IMPORTANT]
> **Two Honest Caveats for Free-First Cloud Mode**
> 1. **Ephemeral filesystem without a paid disk:** On Render Free, do **NOT** set `STORAGE_DIR=/var/data/storage` (causes `PermissionError: [Errno 13] Permission denied: '/var/data'`). Use `/tmp/knowly/storage` and `/tmp/knowly/data` (writable by Render's non-root user). Uploaded files, ChromaDB vectors, and SQLite chats **will reset on every restart/redeploy** unless you later attach a paid Persistent Disk.
> 2. **Embedding dimension mismatch:** `all-MiniLM-L6-v2` (`384`-dim) and `gemini-embedding-001` (`3072`-dim) vectors are **incompatible**. Never mix them inside the same ChromaDB directory.
> 3. **Gemini Free Tier privacy:** Per Google AI Studio's terms, free-tier prompts/generations may be used by Google to improve its products. Do **not** upload sensitive, confidential, or personal documents on the free tier.

---

## 2. Exact Render Dashboard Settings (Free-First Backend)

| Setting | Exact Value |
| --- | --- |
| **Root Directory** | *(leave blank — repository root)* |
| **Runtime** | `Python 3` |
| **Branch** | `main` |
| **Build Command** | `pip install -r requirements.txt` |
| **Start Command** | `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT` |
| **Health Check Path** | `/api/health` |
| **Instance Type** | `Free` (`512 MB` RAM — works when `EMBEDDING_PROVIDER=gemini`!) |

### Render Environment Variables (Free-First Gemini Mode)
| Key | Value |
| --- | --- |
| `PYTHON_VERSION` | `3.12.10` |
| `APP_ENV` | `production` |
| `LLM_PROVIDER` | `gemini` |
| `GEMINI_API_KEY` | *(enter directly in Render Secret Env Vars — NEVER commit to Git)* |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` *(configurable; verified current on `ai.google.dev`)* |
| `EMBEDDING_PROVIDER` | `gemini` |
| `GEMINI_EMBEDDING_MODEL` | `gemini-embedding-001` |
| `STORAGE_DIR` | `/tmp/knowly/storage` *(fixes `PermissionError: '/var/data'` on Free tier!)* |
| `DATA_DIR` | `/tmp/knowly/data` *(writable ephemeral dir on Free tier)* |
| `CORS_ORIGINS` | `https://<your-vercel-project>.vercel.app` *(exact URL, **no wildcard `*`**)* |
| `ENABLE_CACHE` | `false` |

*(Remove any old `STORAGE_DIR=/var/data/storage`, `DATA_DIR=/var/data/data`, or `HF_HOME=/var/data/hf_cache` env vars!)*

*(Alternative: Paid Persistent Production uses Render **Standard `2 GB` RAM** + Persistent Disk at `/var/data`, with `STORAGE_DIR=/var/data/storage`, `DATA_DIR=/var/data/data`, and optionally `EMBEDDING_PROVIDER=local`.)*

---

## 3. Exact Vercel Dashboard Settings (Frontend)

| Setting | Exact Value |
| --- | --- |
| **Root Directory** | `frontend-react` |
| **Framework Preset** | `Vite` |
| **Branch** | `main` |
| **Install Command** | `npm install` |
| **Build Command** | `npm run build` |
| **Output Directory** | `dist` |

### Vercel Environment Variable
| Key | Value |
| --- | --- |
| `VITE_API_BASE_URL` | `https://<your-render-service>.onrender.com` *(trailing slashes stripped automatically)* |

SPA route fallback is configured in [frontend-react/vercel.json](../frontend-react/vercel.json).

---

## 4. Verification Endpoints After Deploying
- `GET https://<your-render-service>.onrender.com/api/health` → `{"status":"ok",...}`
- `GET https://<your-render-service>.onrender.com/api/llm/health` → `{"provider":"gemini","configured":true,"reachable":true,"model":"gemini-3.5-flash-lite",...}` *(never exposes the API key)*
- Open `https://<your-vercel-project>.vercel.app/settings` → verify **Backend** = `Connected` and **LLM connection (gemini)** = `Configured · gemini-3.5-flash-lite`.

---

## 5. Local Development (Unchanged)
- Default `LLM_PROVIDER=ollama` and `EMBEDDING_PROVIDER=local` (`sentence-transformers/all-MiniLM-L6-v2`).
- Default CORS origins remain `http://127.0.0.1:5173`, `http://localhost:5173`, `http://127.0.0.1:8501`, and `http://localhost:8501`.
- Optional local Gemini testing: set `LLM_PROVIDER=gemini` and `GEMINI_API_KEY=...` in your gitignored `.env` file.
