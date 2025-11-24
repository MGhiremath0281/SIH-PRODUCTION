from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.db import models
from app.db.session import engine
from app.api.v1 import (
    auth_routes,
    ingestion_routes,
    ai_text_routes,
    reporting_routes,
    case_routes,
    case_dashboard,
)

from app.api.v1 import case_charts
from app.api.v1 import evidence_routes
from app.api.v1 import alerts_routes

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title=settings.PROJECT_NAME)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_routes.router, prefix=f"{settings.API_V1_PREFIX}/auth")
app.include_router(ingestion_routes.router, prefix=f"{settings.API_V1_PREFIX}/ingestion")
app.include_router(ai_text_routes.router, prefix=f"{settings.API_V1_PREFIX}/ai-text")
app.include_router(reporting_routes.router, prefix=f"{settings.API_V1_PREFIX}/reporting")
app.include_router(case_routes.router, prefix=f"{settings.API_V1_PREFIX}/cases")
app.include_router(case_dashboard.router, prefix=f"{settings.API_V1_PREFIX}")
app.include_router(case_charts.router, prefix=f"{settings.API_V1_PREFIX}", tags=["Case Charts"])
app.include_router(
    evidence_routes.router,
    prefix=f"{settings.API_V1_PREFIX}",
    tags=["Evidence"]
)
app.include_router(alerts_routes.router, prefix=f"{settings.API_V1_PREFIX}", tags=["Live Alerts"])

@app.get("/")
def read_root():
    return {"message": "NIA UFDR AI Tool - Phase 1 API is running"}
