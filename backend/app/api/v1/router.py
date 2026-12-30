"""Versioned API v1 router registering implemented Phase 1–5 endpoints only."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints.health import router as health_router
from app.api.v1.endpoints.reports import router as reports_router
from app.api.v1.endpoints.users import router as users_router
from app.api.v1.endpoints.villages import router as villages_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(villages_router)
api_v1_router.include_router(reports_router)
