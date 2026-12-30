"""Versioned API v1 router registering all 24 Phase 1–8 endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints.ai import router as ai_router
from app.api.v1.endpoints.analytics import router as analytics_router
from app.api.v1.endpoints.health import router as health_router
from app.api.v1.endpoints.live_map import router as live_map_router
from app.api.v1.endpoints.reports import router as reports_router
from app.api.v1.endpoints.routing import router as routing_router
from app.api.v1.endpoints.simulations import router as simulations_router
from app.api.v1.endpoints.users import router as users_router
from app.api.v1.endpoints.verification import router as verification_router
from app.api.v1.endpoints.villages import router as villages_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(villages_router)
api_v1_router.include_router(reports_router)
api_v1_router.include_router(verification_router)
api_v1_router.include_router(ai_router)
api_v1_router.include_router(routing_router)
api_v1_router.include_router(simulations_router)
api_v1_router.include_router(analytics_router)
api_v1_router.include_router(live_map_router)
