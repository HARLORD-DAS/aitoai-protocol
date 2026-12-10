# AIPG Architecture

## Overview
AIPG (AI-to-AI Protocol Generator) is a full-stack interoperability platform designed to translate natural-language multi-agent communication requirements into validated JSON communication contracts, assess agent compatibility deterministically and via TensorFlow/Keras, and simulate HTTP/JSON agent exchanges.

## System Components

### 1. Frontend (`frontend/`)
- **React 18 + Vite + Lucide React** providing an 8-page workspace:
  - Dashboard (`/`)
  - Agent Registry (`/agents`)
  - AI Protocol Generator (`/generator`)
  - Protocol Validator (`/validator`)
  - ML Compatibility Dashboard (`/compatibility`)
  - Communication Simulator (`/simulator`)
  - Protocol History (`/history`)
  - AI System Status & Settings (`/settings`)
- Communicates with FastAPI via `src/services/api.js`.

### 2. Backend API (`backend/app/`)
- **FastAPI + Pydantic + HTTPX + JSON Schema**:
  - `app/main.py`: FastAPI entrypoint, CORS middleware, initial seed loading, and router mounting.
  - `app/api/routes.py`: REST endpoints for agents, standard & AI protocol generation, validation, deterministic & ML compatibility, training, simulation, health, and logs.
  - `app/core/config.py`: Environment variable loading for Gemini, Supabase, CORS, and ML model paths.
  - `app/schemas/models.py`: Strict Pydantic request validation models.

### 3. Hybrid AI Protocol Engine
1. **Natural-Language Understanding (`app/adapters/gemini_adapter.py`, `app/services/llm_service.py`)**:
   - Sends structured JSON-mode requests to the Google Gemini API (`generateContent`) using HTTPX with configurable timeouts and retry backoff.
   - Extracts sender/receiver selection, capabilities, input/output formats, communication method, protocol overrides, explanation, and missing information.
   - Falls back deterministically via `app/engines/intent_engine.py` whenever Gemini is unconfigured, disabled, unreachable, or returns invalid JSON.
2. **Protocol Synthesis & Validation (`app/engines/protocol_generator.py`, `app/engines/schema_builder.py`, `app/engines/protocol_validator.py`)**:
   - Builds an AIPG JSON protocol and JSON Schema Draft 2020-12 envelope.
   - Validates required fields, schema correctness, semantic versioning, timeouts, and authentication consistency.
3. **Deterministic & ML Compatibility (`app/engines/compatibility_engine.py`, `app/ml/`)**:
   - `feature_extractor.py` extracts 28 numeric features across capabilities, roles/languages, schema alignment, formats, authentication, transport method, and task requirements.
   - `dataset.py` defines the documented training record format and generates synthetic benchmark pairs explicitly flagged `is_synthetic=True`.
   - `compatibility_model.py` defines the TensorFlow/Keras Sequential MLP (`64 -> 32 -> 3`) and artifact persistence.
   - `model_training.py` splits train/test sets before fitting `StandardScaler` to avoid leakage, trains with early stopping, and computes accuracy, precision, recall, F1, and confusion matrix via `scikit-learn`.
   - `prediction_service.py` checks for saved artifacts; if absent, it reports `"ML model not trained"` and delegates to deterministic checks. Hard deterministic failures always override ML predictions.

### 4. Communication Simulation (`app/services/simulator.py`, `app/services/communication_engine.py`)
- Executes a real HTTP/JSON `POST /receive` call through `httpx.ASGITransport` against the local FastAPI `receiver_app`, recording step-by-step execution logs without contacting external production agents.

### 5. Database Layer (`database/schema.sql`, `app/services/supabase_client.py`, `app/services/repository.py`)
- PostgreSQL schema for `agents`, `protocols`, `validation_results`, `compatibility_predictions`, `simulation_logs`, and `ml_training_metadata` with foreign keys, indexes, `updated_at` triggers, and Row Level Security (`auth.uid() = user_id`).
- Operates seamlessly in local in-memory demo mode when `SUPABASE_URL` / `SUPABASE_SERVICE_ROLE_KEY` are not configured.
