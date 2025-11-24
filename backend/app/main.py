# backend/app/main.py

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.db import models
from app.db.session import engine
from app.api.v1 import auth_routes, ingestion_routes, ai_text_routes, reporting_routes

# Create DB tables
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title=settings.PROJECT_NAME)

# Simple CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # in production, restrict this
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_routes.router, prefix=f"{settings.API_V1_PREFIX}/auth", tags=["Auth"])
app.include_router(ingestion_routes.router, prefix=f"{settings.API_V1_PREFIX}/ingestion", tags=["Ingestion"])
app.include_router(ai_text_routes.router, prefix=f"{settings.API_V1_PREFIX}/ai-text", tags=["AI Text"])
app.include_router(reporting_routes.router, prefix=f"{settings.API_V1_PREFIX}/reporting", tags=["Reporting"])


@app.get("/")
def read_root():
    return {"message": "NIA UFDR AI Tool - Phase 1 API is running"}
