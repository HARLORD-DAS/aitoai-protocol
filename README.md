# AIPG — AI-Powered Transaction Intelligence

AIPG is a focused, authenticated demonstration of four specialist AI agents reviewing exactly two prepared banking transaction scenarios.

## User experience
1. An authorized user signs in through Supabase Auth.
2. The workspace presents exactly two prepared transaction runs.
3. The user selects Run 1 (normal demonstration) or Run 2 (suspicious demonstration).
4. Four specialist agents review the same transaction: Transaction Analysis, Fraud & Risk Detection, Banking Compliance, and Independent Verification.
5. The user receives a plain-language assessment and a separate list of issues identified.

The frontend intentionally does not expose raw JSON, API payloads, agent prompts, developer logs, protocol editors, model graphs, or configuration dashboards.

## Architecture
- Frontend: React 18 + Vite + Supabase Auth.
- Backend: FastAPI.
- AI: Google Gemini when configured; a deterministic fallback is used when Gemini is unavailable.
- Authentication: Supabase Auth session is checked by the backend against Supabase Auth for every transaction-run request.
- Existing protocol-generation, validation, compatibility and ML modules are retained in the backend repository but are no longer part of the end-user interface.

## Local setup

### Backend
Use Python 3.10 or 3.11.
```powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```
Set `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and `GEMINI_API_KEY` in `backend/.env`. Gemini is recommended for live AI agent analysis. Set `GEMINI_MODEL=gemini-2.5-flash`.
Start the API:
```powershell
uvicorn app.main:app --reload --port 8000
```

### Frontend
```powershell
cd frontend
npm install
Copy-Item .env.example .env
```
Set `VITE_API_URL=http://localhost:8000`, `VITE_SUPABASE_URL`, and `VITE_SUPABASE_ANON_KEY` in `frontend/.env`.
Start the UI:
```powershell
npm run dev
```
Create or authorize users in Supabase Dashboard → Authentication → Users. Never expose a service-role key in the frontend.

## Demonstration limits
- Run 1 and Run 2 use prepared illustrative transaction facts, not live banking data.
- The application does not connect to payment rails and cannot authorize, block, or execute payments.
- Gemini structured responses are parsed internally by the backend; raw responses are never displayed in the UI.
- If Gemini is not configured or a request fails, deterministic scenario rules are used and the result's engine mode indicates that fallback.
- This prototype is not a production fraud-detection or regulatory-compliance system.
