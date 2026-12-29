# UniPilot

UniPilot is an MMDU-focused student assistant with a web dashboard and a
FastAPI backend. It brings university Q&A, student profile management,
attendance tracking, email drafting, form assistance, and university updates
into one workspace.

## Features

- **MMDU knowledge assistant** — asks university-related questions and can use
  locally indexed source material. It reports when a verified source is not
  available instead of presenting the index as complete.
- **Student profile** — stores profile details locally for personalized drafts
  and form workflows.
- **Writing assistant** — generates university email drafts through a configured
  LLM provider. Drafts are for review; the app does not send them through Gmail.
- **Form assistance** — previews detected form fields and supports a separate,
  user-confirmed submission step.
- **Attendance and updates** — records subject attendance locally. Live
  university notices are not yet ingested, so the updates page explains that
  limitation.
- **Dashboard** — a dark React interface for these student workflows.

Some dashboard cards are illustrative and are not yet connected to live
services. In particular, live notice ingestion and Gmail sending are not
configured by default.

## Technology

- Frontend: React, TypeScript, Vite, and Lucide icons
- Backend: Python, FastAPI, and Pydantic
- Optional services and integrations: PostgreSQL, Redis, LLM providers, and
  Playwright-based form assistance

## Requirements

- Python 3.10 or later
- Node.js and npm
- An LLM API key (Groq or Mistral) for chat and email drafting

The backend runs without an LLM key, but AI generation endpoints return a
configuration error until one is set.

## Run locally

### Backend

From the project root, install the Python dependencies:

```powershell
python -m pip install -r backend\requirements.txt
```

Copy `backend\.env.example` to `backend\.env` and set `GROQ_API_KEY` (or
`MISTRAL_API_KEY`) to enable AI generation. Keep your real `.env` file private;
it is excluded from Git.

Start the API from the project root:

```powershell
$env:PYTHONPATH = (Get-Location).Path
python -m uvicorn backend.app.main:app
```

The API is available at `http://127.0.0.1:8000`; its health check is
`http://127.0.0.1:8000/health` and interactive API docs are at
`http://127.0.0.1:8000/docs`.

On Windows, start Uvicorn without `--reload`: reload mode can interfere with
the Playwright subprocess used by form assistance.

### Frontend

In a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Vite serves the frontend at `http://localhost:5173`. By default it calls the
backend at `http://127.0.0.1:8000/api/v1`. To use another API URL, set
`VITE_API_URL` in the frontend environment.

## API overview

The API is mounted at `/api/v1`. It currently includes:

| Endpoint | Purpose |
| --- | --- |
| `POST /chat` | MMDU-focused assistant |
| `POST /email/draft` | Generate an email draft |
| `GET /profile`, `POST /profile` | Read or save the local student profile |
| `GET /attendance`, `POST /attendance` | Read or update attendance records |
| `GET /updates` | University update status |
| `POST /knowledge/ingest`, `GET /knowledge/search` | Ingest and search the local knowledge index |
| `POST /forms/autofill`, `POST /forms/submit` | Preview form autofill and submit after review |

## Local data and credentials

The backend stores the local profile, attendance records, knowledge index, and
form preview under `backend\data\`. This directory is intentionally ignored by
Git because it can contain personal student data and locally collected content.
Environment files, credentials, dependency folders, and build/test artifacts
are also excluded. Use `.env.example` as a template, never as a place for live
credentials.

## Development

Build the frontend with:

```powershell
cd frontend
npm run build
```

Run the backend tests from the project root with:

```powershell
python -m pytest backend\tests
```
