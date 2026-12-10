import os
from dotenv import load_dotenv
load_dotenv()
APP_ENV=os.getenv("APP_ENV","development")
CORS_ORIGINS=[x.strip() for x in os.getenv("CORS_ORIGINS","http://localhost:5173").split(",") if x.strip()]
