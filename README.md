# Multi-Turn AI Chatbot with LLaMA 3

A full-stack conversational AI web application that lets a signed-in user have multi-turn conversations with the **LLaMA 3** large-language model running **locally** on the machine (via Ollama). The user can rate every reply, and an analytics dashboard turns those ratings and chat logs into charts.


## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 19, Vite, Redux Toolkit, React Router, Tailwind CSS, Axios, Plotly |
| Backend | Python 3.11+, FastAPI, Uvicorn, Pydantic v2 |
| Model | LLaMA 3 served locally via Ollama |
| Database | MongoDB (local service) via Motor (async driver) |
| Auth | Google OAuth 2.0 + JWT (python-jose) |
| Analytics | pandas, scikit-learn, Plotly |

---

## Project Structure

```
Multi-Turn AI Chatbot with LLaMA 3/
│
├── README.md                  ← you are here
│
├── backend/                   ← FastAPI server
│   ├── .env.example           ← copy to .env and fill in
│   ├── requirements.txt
│   └── app/
│       ├── main.py            ← FastAPI entry-point + lifespan startup
│       ├── config/            ← settings loaded from .env (pydantic-settings)
│       ├── database/          ← MongoDB (Motor) connection helpers
│       ├── models/            ← Pydantic schemas for User / Chat / Feedback
│       ├── schemas/           ← Request / response models for the API
│       ├── routes/            ← HTTP routes
│       │   ├── auth.py        ← Google OAuth + JWT
│       │   ├── chat.py        ← chat sessions and messages
│       │   ├── feedback.py    ← rating / correctness / length feedback
│       │   ├── analytics.py   ← dashboard data endpoints
│       │   └── health.py      ← /health probe
│       ├── auth/              ← JWT dependency for protected routes
│       ├── services/
│       │   ├── llama_service.py   ← talks to Ollama
│       │   └── google_oauth.py    ← Google ID-token verification
│       ├── analytics/         ← topic classification + chart data
│       ├── middleware/        ← request/response middleware
│       └── utils/             ← shared helpers
│
└── frontend/                  ← React + Vite client
    ├── .env.example
    ├── package.json
    ├── vite.config.js
    ├── index.html
    └── src/
        ├── main.jsx           ← React entry-point
        ├── App.jsx            ← router + global providers
        ├── api/client.js      ← axios instance with auth interceptor
        ├── pages/
        │   ├── Login.jsx      ← Google sign-in page
        │   ├── Chat.jsx       ← main chat interface
        │   └── Analytics.jsx  ← dashboard with Plotly charts
        ├── components/
        │   ├── chat/          ← MessageList, PromptInput, FeedbackPanel, …
        │   ├── layout/        ← Sidebar, TopBar, AuthLayout, UserMenu
        │   └── ui/            ← reusable Button / Input / Logo
        ├── redux/             ← authSlice + store
        ├── hooks/             ← custom React hooks
        └── lib/               ← utility helpers
```

---

## Setting Up the Project

Follow these steps in order. Anything in `<angle-brackets>` should be replaced with your own value.

### 1. Prerequisites

Install these once, system-wide:

| Tool | Version | Where to get it |
|---|---|---|
| **Python** | 3.11 or newer | <https://www.python.org/downloads/> (tick "Add Python to PATH") |
| **Node.js** | 18 LTS or newer (ships with npm) | <https://nodejs.org/> |
| **MongoDB Community Server** | 6.x or 7.x | <https://www.mongodb.com/try/download/community> — install as a Windows service so it starts automatically |
| **Ollama** | latest | <https://ollama.com/download> |


After installing Ollama, open a terminal and pull the LLaMA 3 model **once**:

```powershell
ollama pull llama3
```

This downloads ~4–5 GB. After that, `ollama serve` will host the model at <http://localhost:11434>. The Ollama installer usually adds a startup entry, so the server is normally already running in the background.

### 2. Get the Code

Either:
- Unzip the submitted project zip into a folder

The folder should now contain `backend/`, `frontend/`, and this `README.md`.

### 3. Configure Google OAuth (one-time)

1. Go to <https://console.cloud.google.com/> and create a project (or pick an existing one).
2. Open **APIs & Services → Credentials → Create Credentials → OAuth Client ID**.
3. Application type: **Web application**.
4. Authorized JavaScript origins: `http://localhost:5173`
5. Authorized redirect URIs: `http://localhost:8000/auth/google/callback`
6. Copy the **Client ID** and **Client Secret**, paste them into `.env` files in the next steps.

### 4. Backend Setup

Open a terminal in the project root.

```powershell
cd backend

# create + activate a virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1     # PowerShell on Windows
# (use venv\Scripts\activate.bat on cmd.exe, or source venv/bin/activate on macOS/Linux)

# install Python dependencies
pip install -r requirements.txt

# create your .env from the template
copy .env.example .env
```

Open `backend/.env` in a text editor and fill in:

- `JWT_SECRET` — any long random string. Generate one with:
  ```powershell
  python -c "import secrets; print(secrets.token_urlsafe(64))"
  ```
- `GOOGLE_CLIENT_ID` — from step 3
- `GOOGLE_CLIENT_SECRET` — from step 3

Leave the other defaults as-is unless MongoDB or Ollama are running on non-standard ports.

Start the backend:

```powershell
uvicorn app.main:app --reload --port 8000
```

When you see `Application startup complete`, open <http://localhost:8000/docs> — you should see the FastAPI interactive API docs.

### 5. Frontend Setup

Open a **second** terminal (leave the backend running).

```powershell
cd frontend

# install Node dependencies
npm install

# create your .env from the template
copy .env.example .env
```

Open `frontend/.env` and set:

- `VITE_GOOGLE_CLIENT_ID` — the **same** Client ID you used in `backend/.env`

Start the frontend:

```powershell
npm run dev
```

Vite prints a URL — open <http://localhost:5173> in your browser.

### 6. Using the Application

1. Click **Sign in with Google** and authorize the project.
2. You are taken to the **Chat** page. Type a question and hit send — the message travels through FastAPI to Ollama and the LLaMA 3 reply streams back.
3. Use the **feedback panel** under any reply to rate it (rating / correctness / length).
4. Open **Analytics** from the sidebar to see charts built from your chat logs and feedback.

---

## Common Issues

| Symptom | Fix |
|---|---|
| `ollama: command not found` | Re-open the terminal after installing Ollama; make sure it is on PATH. |
| Backend logs `Ollama not ready` | Run `ollama serve` in another terminal, or restart the Ollama service. |
| Backend logs Mongo timeout | Make sure the **MongoDB Server** Windows service is running (`services.msc`). |
| Google login error `redirect_uri_mismatch` | The redirect URI in Google Cloud Console must exactly match `GOOGLE_REDIRECT_URI` in `backend/.env`. |
| Frontend can't reach backend (CORS / network error) | Check that `VITE_API_URL` points to the backend's URL and that `CORS_ORIGINS` in `backend/.env` includes the frontend's URL. |
| Port already in use | Change `APP_PORT` in `backend/.env` or pass `--port` to `npm run dev` / `uvicorn`. |

---

## Quick Run Checklist (after first-time setup)

1. Make sure **MongoDB** service is running.
2. Make sure **Ollama** is running (`ollama serve` if not auto-started).
3. In one terminal: `cd backend && .\venv\Scripts\Activate.ps1 && uvicorn app.main:app --reload`
4. In another terminal: `cd frontend && npm run dev`
5. Open <http://localhost:5173>.

---

## Submission Notes (for the supervisor)

- The whole codebase is split into two top-level folders (`backend/`, `frontend/`) so each side can be reviewed independently.
- `.env` files are **not** included in the zip for security; `.env.example` files document every required variable.
- `backend/venv/`, `frontend/node_modules/`, `frontend/dist/`, and `__pycache__/` folders are not required for review — they are regenerated by the setup steps above.
- API documentation is auto-generated by FastAPI and available at `/docs` when the backend is running.

