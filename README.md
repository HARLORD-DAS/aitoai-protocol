# AI-to-AI Protocol Generator (AIPG)

A clean blue-and-white developer dashboard for defining, validating and simulating structured communication between heterogeneous AI agents.

## MVP features
- Agent registry with language, framework, capabilities and JSON Schema contracts.
- Rule-based protocol generation with version, transport, schema, timeout, retry, authentication and error-handling metadata.
- JSON Schema and protocol validation.
- Sender-output / receiver-input compatibility checks.
- HTTP/JSON simulation using HTTPX ASGI transport to a local FastAPI receiver.
- Protocol history, communication logs, JSON copy/download.
- Supplied Supabase schema and environment configuration.
- A2A interoperability-oriented design; MCP is a complementary future adapter, not a replacement standard.

## Requirements
Python 3.10+, Node.js 18+, npm.

## Run on Windows PowerShell
Open two terminals at the repository root.

### Backend
```powershell
cd backend
py -3 -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
API docs: http://127.0.0.1:8000/docs

### Frontend
```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```
Open http://localhost:5173.

The backend seeds Python Research Data Agent and JavaScript Report Generation Agent when its in-memory registry starts empty. Local records reset when the backend restarts.

## Tests
```powershell
cd backend
pytest -q
```

## Supabase
Apply database/schema.sql in the Supabase SQL editor. Configure SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY only in the backend environment. Never expose the service-role key to the frontend. The SQL schema is supplied, but persistent runtime repositories and Supabase Auth are not yet connected to the MVP.

## Deployment
**Vercel:** import repository, set root directory frontend, build npm run build, output dist, and set VITE_API_URL to the backend URL.

**Render:** create a Python web service with root directory backend, build pip install -r requirements.txt, start uvicorn app.main:app --host 0.0.0.0 --port $PORT, and set CORS_ORIGINS to the deployed frontend origin.

## API
GET /health, POST/GET /agents, POST /generate, POST /validate, POST /compatibility, POST /simulate, GET /protocols, GET /logs.

## Known MVP limitations
- Runtime persistence is in-memory; data resets on restart.
- Supabase Auth and persistent database adapters are not wired yet.
- LLM provider adapters are not implemented; the app reports rule-based demo mode.
- The simulator uses an in-process ASGI receiver, not a deployed external agent endpoint.
- Endpoint URL registration is metadata only; outbound endpoint delivery and production credential management remain future work.
- Production rate limiting, hardened audit controls and secret-vault integration are not included.
