# NATIONAL INDIAN BANK — AI-Powered Banking Transaction Intelligence Platform

NATIONAL INDIAN BANK Transaction Intelligence is an authenticated decision-support prototype for reviewing fictional banking transactions with four specialist review agents and Supabase persistence.

## User workflow
1. Create an account or sign in with email and password through Supabase Auth (with password recovery and email verification support).
2. View the main dashboard with 19 clickable transaction amount ranges (`₹1–2 lakh` through `₹19–20 lakh`) and transaction counts.
3. Click any range to open a single combined transaction table displaying all payment modes together (`UPI`, `NEFT`, `Net Banking`, `Account to Account`, `IMPS`, `RTGS`).
4. Click `Validate` on an individual transaction to execute the four-agent workflow for that record alone.
5. Inspect the readable validation report (`CLEAR`, `POTENTIALLY SUSPICIOUS`, or `NEEDS REVIEW`), payment-limit assessment, supporting evidence, missing information, and recommended human-review action.
6. Revisit previously saved validation reports anytime in **Validation History** and review summaries in **Reports**.

## Four-agent architecture
1. **Transaction Analysis Agent**: examines transaction amount, sender/receiver context, customer historical baseline, frequency, and missing information.
2. **Fraud Detection Agent**: checks for evidence-supported splitting clusters, unusual frequency spikes, and behavioural anomalies. Never declares fraud based only on a high transaction amount.
3. **Banking Rules & Compliance Agent**: identifies payment mode and underlying transfer rail, evaluates configurable RBI/NPCI and bank-specific rules (`banking_rule_configs`) with source and effective date, and returns `Cannot Verify` when bank or rail details are missing.
4. **Independent Verification Agent**: independently cross-checks Agents 1–3, identifies disagreements, challenges unsupported claims, verifies rule application, and produces the consolidated assessment.

Each agent uses the Gemini API when `GEMINI_API_KEY` is configured and transparently falls back to deterministic rule-based reasoning if Gemini is unavailable or fails.

## Payment-limit handling
Rules are stored in the configurable `banking_rule_configs` table (with fallback defaults in `backend/app/services/banking_store.py`), recording rule scope (`rbi_npci` vs `bank_specific`), `rule_source`, `effective_date`, and `rule_version`:
- **UPI**: Distinguishes `P2P` (standard ₹1,00,000 cap, configurable via `AIPG_DEMO_UPI_P2P_LIMIT` for demos) and `P2M` (higher ₹5,00,000 cap applies only when an eligible merchant category is verified).
- **NEFT**: RBI does not prescribe a universal upper cap; bank-specific restrictions govern and missing bank caps return `Cannot Verify`.
- **Net Banking & Account-to-Account**: Treated as channels/destinations rather than standalone rails; evaluated against the resolved underlying rail (`INTERNAL`, `IMPS`, `NEFT`, `RTGS`) or `Cannot Verify` when missing.
- **IMPS**: Checked against the ₹5,00,000 NPCI cap and configured bank-specific restrictions.
- **RTGS**: Checked against the ₹2,00,000 RBI minimum threshold and configured bank-specific limits.

A limit exception is not automatic proof of fraud, and compliance with a limit is not automatic proof of safety. National Indian Bank Transaction Intelligence never approves, rejects, blocks, or executes real banking transactions.

## Technology stack
- Frontend: React + Vite (`frontend/`)
- Backend: Python + FastAPI (`backend/`)
- Database & Auth: Supabase (`supabase/migrations/`) with Row Level Security
- AI Reasoning: Gemini API (`GEMINI_API_KEY`, `GEMINI_MODEL`) with deterministic fallback

## Run locally
Backend (Python 3.10+):
```powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Set SUPABASE_URL, SUPABASE_ANON_KEY (and optional GEMINI_API_KEY) in backend/.env
uvicorn app.main:app --reload --port 8000
```

Frontend:
```powershell
cd frontend
npm install
Copy-Item .env.example .env
# Set VITE_API_URL, VITE_SUPABASE_URL, and VITE_SUPABASE_ANON_KEY (never use service_role key in frontend)
npm run dev
```

## Database migrations
Apply `supabase/migrations/001_banking_transaction_intelligence.sql`, `supabase/migrations/002_seed_demo_transactions_and_rules.sql`, and `supabase/migrations/003_national_indian_bank_enhancements.sql` to your Supabase project. All validation reports, agent findings, and validation history rows are protected by user-scoped Row Level Security (`auth.uid() = user_id`), and demo records are explicitly separated (`is_demo = true`, `record_scope = 'demo'`).
