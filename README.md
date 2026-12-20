# AIPG — AI-Powered Banking Transaction Intelligence

AIPG is an authenticated prototype for reviewing fictional banking transactions with four specialist review agents.

## User workflow
1. Sign in through Supabase Auth.
2. Choose one of 19 amount ranges from ₹1–2 lakh through ₹19–20 lakh.
3. View a single combined transaction list containing all payment modes.
4. Validate an individual transaction; only that record is reviewed.
5. Read the four-agent findings and payment-limit assessment.

## Agents
- Transaction Analysis: checks supplied sender, receiver, amount and transaction context.
- Fraud Detection: identifies supported risk indicators; absent behavioural history is reported as unknown.
- Banking Rules & Compliance: checks the configured payment-mode rule and identifies missing bank/transfer-rail details.
- Independent Verification: cross-checks the other findings and distinguishes missing evidence from confirmed exceptions.

## Payment-limit handling
The included UPI P2P threshold defaults to an illustrative ₹1,00,000 per transaction and can be overridden with `AIPG_DEMO_UPI_P2P_LIMIT` in the backend environment. NEFT, Net Banking and Account-to-Account checks return "Cannot verify" when bank-specific limits or the underlying transfer rail are not provided. This avoids treating channel names as payment rails or inventing a bank's daily limits. Confirm current RBI/NPCI rules and the selected bank's terms before using any real data.

A limit exception is not proof of fraud; a transaction within a limit is not proof of safety. The application does not approve, block or execute payments.

## Technology
- React + Vite frontend
- FastAPI backend
- Supabase Auth for access control
- Existing protocol/ML modules remain in the repository but are not exposed in the transaction-review UI.

## Run locally
Backend (Python 3.10+):
```powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Set SUPABASE_URL and SUPABASE_ANON_KEY in backend/.env
uvicorn app.main:app --reload --port 8000
```

Frontend:
```powershell
cd frontend
npm install
Copy-Item .env.example .env
# Set VITE_API_URL, VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY
npm run dev
```

Create authorized users in Supabase Dashboard → Authentication → Users. Never put a service-role key in frontend variables.

## Data and limitations
Demo transactions are fictional fixtures held in backend memory and reset on restart. Validation history is not yet persisted to Supabase; use a reviewed migration and user-scoped RLS before enabling persistent transaction history. This is not a production fraud-detection or regulatory-compliance system.
