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
    evidence_routes,
    alerts_routes,
    officer_dashboard,
    case_notes,
    notifications,
    query_routes,
)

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
# AUTH (Login, Me, Logout, Debug-Hash)
# ===========================
app.include_router(
    auth_routes.router,
    prefix=f"{settings.API_V1_PREFIX}/auth",
    tags=["Auth"]
)

# ===========================
# INGESTION
# ===========================
app.include_router(
    ingestion_routes.router,
    prefix=f"{settings.API_V1_PREFIX}/ingestion",
    tags=["Ingestion"]
)

# ===========================
# REPORTS
# ===========================
app.include_router(
    reporting_routes.router,
    prefix=f"{settings.API_V1_PREFIX}/reports",
    tags=["Reports"]
)

# ===========================
# CASE MODULE
# ===========================
app.include_router(case_routes.router, prefix=f"{settings.API_V1_PREFIX}/cases", tags=["Cases"])
app.include_router(case_dashboard.router, prefix=f"{settings.API_V1_PREFIX}", tags=["Case Dashboard"])
app.include_router(case_charts.router, prefix=f"{settings.API_V1_PREFIX}", tags=["Case Charts"])

# ===========================
# OFFICER MODULE
# ===========================
app.include_router(officer_heatmap.router, prefix=f"{settings.API_V1_PREFIX}", tags=["Officer Heatmap"])
app.include_router(officer_dashboard.router, prefix=f"{settings.API_V1_PREFIX}", tags=["Officer Dashboard"])

# ===========================
# EVIDENCE / ALERTS
# ===========================
app.include_router(evidence_routes.router, prefix=f"{settings.API_V1_PREFIX}", tags=["Evidence"])
app.include_router(alerts_routes.router, prefix=f"{settings.API_V1_PREFIX}", tags=["Alerts"])

# ===========================
# NOTES / NOTIFICATIONS
# ===========================
app.include_router(case_notes.router, prefix=f"{settings.API_V1_PREFIX}", tags=["Case Notes"])
app.include_router(notifications.router, prefix=f"{settings.API_V1_PREFIX}", tags=["Notifications"])

# ===========================
# NLP QUERY
# ===========================
app.include_router(query_routes.router, prefix=f"{settings.API_V1_PREFIX}", tags=["Query NLP"])


@app.get("/")
def read_root():
    return {"message": "NIA UFDR AI Tool - Phase 1 API is running"}
