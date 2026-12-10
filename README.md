# AIPG — AI-to-AI Protocol Generator

An AI-powered full-stack platform for designing, validating, predicting compatibility for, and simulating structured communication protocols between heterogeneous AI agents.

## Problem Statement
Modern AI systems combine specialized agents built across different programming languages, frameworks, and data schemas (e.g., Python data-analysis services and JavaScript report-generation services). Without formal contracts, schema mismatches, missing authentication metadata, and incompatible transport expectations cause runtime failures.

## Project Objectives
- Translate natural-language task descriptions into structured, versioned JSON communication protocols using Google Gemini (with deterministic rule-based fallback).
- Enforce contract correctness with JSON Schema Draft 2020-12 and deterministic protocol validation.
- Predict agent-to-agent communication compatibility and risk using a TensorFlow/Keras neural network alongside hard deterministic compatibility checks.
- Simulate end-to-end HTTP/JSON message exchange and persist agents, protocols, predictions, and logs.

## System Architecture
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for component diagrams and module details.

1. **User Task Input**: Natural-language task entered in the React UI.
2. **Gemini NLU & Agent Matching**: `llm_service.py` + `gemini_adapter.py` identify sender/receiver agents, capabilities, formats, method, explanation, and missing details (falling back to `intent_engine.py` if unavailable).
3. **Protocol Generation & Schema Validation**: `protocol_generator.py` builds the contract; `protocol_validator.py` validates against JSON Schema Draft 2020-12.
4. **Hybrid Compatibility Assessment**: `compatibility_engine.py` enforces hard field/type checks while `app/ml/prediction_service.py` runs TensorFlow/Keras predictions when a trained model is present. Hard validation failures are never overridden by ML predictions.
5. **Communication Simulation & Persistence**: `simulator.py` executes an in-process ASGI HTTP/JSON exchange and records history in memory or Supabase PostgreSQL.

## Tech Stack
- **Languages**: Python, JavaScript, HTML5, CSS3, SQL, JSON
- **Frontend**: React 18, Vite 6, React Router, Lucide React
- **Backend**: FastAPI, Pydantic, HTTPX, JSON Schema (`jsonschema`), python-dotenv
- **AI & ML**: Google Gemini API (`generateContent`), TensorFlow / Keras, scikit-learn, NumPy
- **Database & Hosting**: Supabase (PostgreSQL + RLS), GitHub, Vercel (frontend), Render (backend)

## AI & Machine Learning Integration

### Google Gemini Integration
- Implemented in `backend/app/adapters/gemini_adapter.py` and `backend/app/services/llm_service.py`.
- Uses `GEMINI_API_KEY` and `GEMINI_MODEL` (default `gemini-2.5-flash`) from environment variables.
- Supports configurable timeouts (`LLM_TIMEOUT_SECONDS`), retry backoff (`LLM_MAX_RETRIES`), structured JSON parsing, and automatic rule-based fallback.
- Connection status is reported honestly: `/ai/status` only reports `connected` after a live API check succeeds (`?test_connection=true`).

### TensorFlow / Keras Compatibility Model
Located in `backend/app/ml/`:
- `feature_extractor.py`: Extracts 28 numeric features covering capabilities, languages, roles, input/output schema overlap, data-type mismatches/widening, communication method, authentication, and task requirements.
- `dataset.py`: Documents the training record schema and generates synthetic benchmark samples (`is_synthetic=True`) for pipeline verification.
- `compatibility_model.py`: Keras Sequential MLP (`64 -> 32 -> 3` softmax over `incompatible`, `conditional_risk`, `compatible`).
- `model_training.py`: Splits train/test sets before fitting `StandardScaler` (preventing data leakage) and evaluates accuracy, weighted precision, recall, F1-score, and confusion matrix using `scikit-learn`.
- `prediction_service.py`: Loads saved artifacts from `ML_MODEL_DIR` (`backend/models` by default). When no trained model exists, it reports `"ML model not trained"` and returns deterministic compatibility checks without fabricating ML scores.

#### Dataset Format
Each training record contains:
- `sender`: agent dict (`language`, `role`, `capabilities`, `supported_formats`, `output_schema`)
- `receiver`: agent dict (`language`, `role`, `capabilities`, `supported_formats`, `auth_scheme`, `endpoint_url`, `input_schema`)
- `requirements`: natural-language task string
- `communication_method`: `http_json` | `webhook_json` | `in_process_json`
- `label`: `incompatible` | `conditional_risk` | `compatible`

#### Training the Model
Trigger training from the **Compatibility** page UI (`Train Model (Synthetic Test Data)`) or via API:
```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/ml/train -ContentType "application/json" -Body '{"num_samples": 600, "epochs": 25}'
```
> Note: Synthetic data is intended only for testing and verifying the training/inference pipeline, not for claiming production accuracy.

## Database Architecture (`database/schema.sql`)
Supabase PostgreSQL schema defines 6 tables with `created_at`/`updated_at` timestamps, foreign-key indexes, and Row Level Security (`(select auth.uid()) = user_id`):
- `agents`
- `protocols`
- `validation_results`
- `compatibility_predictions`
- `simulation_logs`
- `ml_training_metadata`

Apply `database/schema.sql` in the Supabase SQL Editor. When `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` are unset, the backend runs in local in-memory demo mode.

## Windows Setup Instructions

### Prerequisites
- Python 3.10 or 3.11 (compatible with TensorFlow 2.18/2.19 on Windows)
- Node.js 18+ and npm

### 1. Backend Setup
```powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --port 8000
```
API docs: http://127.0.0.1:8000/docs

### 2. Frontend Setup
```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```
Open http://localhost:5173.

## Environment Variables

### Backend (`backend/.env`)
| Variable | Purpose | Default |
|---|---|---|
| `APP_ENV` | Runtime environment | `development` |
| `CORS_ORIGINS` | Allowed frontend origins (comma-separated) | `http://localhost:5173,http://127.0.0.1:5173` |
| `SUPABASE_URL` | Supabase project URL (optional) | empty |
| `SUPABASE_ANON_KEY` | Supabase anon key (optional) | empty |
| `SUPABASE_SERVICE_ROLE_KEY` | Backend service role key (optional, never expose to frontend) | empty |
| `SUPABASE_DEFAULT_USER_ID` | Optional UUID for single-workspace Supabase inserts | empty |
| `LLM_PROVIDER` | LLM provider (`gemini` or `none`) | `gemini` |
| `GEMINI_API_KEY` | Google Gemini API key | empty |
| `GEMINI_MODEL` | Gemini model ID | `gemini-2.5-flash` |
| `LLM_TIMEOUT_SECONDS` | Gemini HTTP timeout in seconds | `20` |
| `LLM_MAX_RETRIES` | Retry count on transient errors | `2` |
| `ML_MODEL_DIR` | Directory for saved Keras model & scaler metadata | `models` |

### Frontend (`frontend/.env`)
- `VITE_API_URL=http://localhost:8000`
- `VITE_SUPABASE_URL=`
- `VITE_SUPABASE_ANON_KEY=`

## API Endpoints
- `GET /health` — Backend, LLM, ML, and Supabase status (`?test_connections=true` runs live checks)
- `GET /agents`, `POST /agents` — List and register AI agents
- `POST /generate` — Deterministic protocol generation (backward-compatible)
- `POST /ai/generate` — Hybrid Gemini + Validation + Deterministic + ML protocol generation
- `GET /ai/status`, `GET /ai/providers` — Gemini configuration and live connection test (`?test_connection=true`)
- `POST /validate` — JSON Schema Draft 2020-12 and protocol validation
- `POST /compatibility` — Deterministic sender/receiver field compatibility check
- `POST /ml/predict-compatibility` — Hybrid deterministic + TensorFlow compatibility prediction
- `GET /ml/status` — TensorFlow availability and model training status
- `POST /ml/train` — Train and evaluate Keras model (synthetic benchmark or custom dataset)
- `POST /simulate` — Run in-process HTTPX ASGI agent communication simulation
- `GET /protocols`, `GET /logs`, `GET /predictions` — Inspect stored records

## Testing
```powershell
cd backend
.\.venv\Scripts\pytest.exe -q
```
```powershell
cd frontend
npm run build
```

## Deployment
- **Frontend (Vercel)**: Root directory `frontend`, build command `npm run build`, output directory `dist`, set `VITE_API_URL` to your deployed backend URL.
- **Backend (Render)**: Root directory `backend`, build command `pip install -r requirements.txt`, start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, set `CORS_ORIGINS`, `GEMINI_API_KEY`, and Supabase env vars.

## Current Limitations
- No pre-trained production ML dataset is bundled; ML model training uses synthetic benchmark data unless a labeled custom dataset is provided.
- Without Supabase credentials, runtime storage is in-memory and resets when the backend restarts.
- The communication simulator uses an in-process FastAPI ASGI receiver rather than calling live external third-party agent endpoints.
- End-user authentication (Supabase Auth login flows) is not enforced in the single-workspace UI.
