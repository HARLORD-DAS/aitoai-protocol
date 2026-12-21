from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import CORS_ORIGINS
from app.services.agent_registry import seed_examples
from app.services.communication_engine import receiver_app

seed_examples()

app = FastAPI(title="National Indian Bank — Transaction Intelligence API", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)

__all__ = ["app", "receiver_app"]
