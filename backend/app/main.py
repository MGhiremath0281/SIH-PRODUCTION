from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.db import models
from app.db.session import engine

from app.api.v1 import (
    auth_routes,
    reporting_routes,
    case_routes,
    case_dashboard,
    ingestion_routes,
    officer_heatmap,
    case_charts,
    evidence_routes,      # <-- Evidence route (NO extra prefix inside)
    alerts_routes,
    officer_dashboard,
    case_notes,
    notifications,
    query_routes,
)

# Create tables
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title=settings.PROJECT_NAME)

# ===========================
# CORS
# ===========================
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ===========================
# AUTH ROUTES
# ===========================
app.include_router(
    auth_routes.router,
    prefix=f"{settings.API_V1_PREFIX}/auth",
    tags=["Auth"]
)

# ===========================
# OTHER ROUTES
# ===========================
app.include_router(
    ingestion_routes.router,
    prefix=f"{settings.API_V1_PREFIX}/ingestion",
    tags=["Ingestion"]
)

app.include_router(
    reporting_routes.router,
    prefix=f"{settings.API_V1_PREFIX}/reports",
    tags=["Reports"]
)

app.include_router(
    case_routes.router,
    prefix=f"{settings.API_V1_PREFIX}/cases",
    tags=["Cases"]
)

app.include_router(
    case_dashboard.router,
    prefix=f"{settings.API_V1_PREFIX}",
    tags=["Case Dashboard"]
)

app.include_router(
    case_charts.router,
    prefix=f"{settings.API_V1_PREFIX}",
    tags=["Case Charts"]
)

app.include_router(
    officer_heatmap.router,
    prefix=f"{settings.API_V1_PREFIX}",
    tags=["Officer Heatmap"]
)

app.include_router(
    officer_dashboard.router,
    prefix=f"{settings.API_V1_PREFIX}",
    tags=["Officer Dashboard"]
)

# ===========================
# FIXED EVIDENCE ROUTER (BEST OPTION)
# ===========================
# evidence_routes.py MUST NOT have prefix="/evidence"
# only mounted here:
app.include_router(
    evidence_routes.router,
    prefix=f"{settings.API_V1_PREFIX}/evidence",
    tags=["Evidence"]
)

app.include_router(
    alerts_routes.router,
    prefix=f"{settings.API_V1_PREFIX}",
    tags=["Alerts"]
)

app.include_router(
    case_notes.router,
    prefix=f"{settings.API_V1_PREFIX}",
    tags=["Case Notes"]
)

app.include_router(
    notifications.router,
    prefix=f"{settings.API_V1_PREFIX}",
    tags=["Notifications"]
)

# ===========================
# AI QUERY ROUTER
# ===========================
app.include_router(
    query_routes.router,
    prefix=f"{settings.API_V1_PREFIX}/query",
    tags=["AI Query"]
)

@app.get("/")
def read_root():
    return {"message": "NIA UFDR AI Tool - Phase 1 API is running"}
