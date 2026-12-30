"""Health endpoint response schemas aligned with contracts/openapi.yaml HealthPayload."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import APIResponse

HealthStatus = Literal["ok", "degraded"]
DatabaseStatus = Literal["connected", "unavailable", "unconfigured"]


class HealthPayload(BaseModel):
    """Typed health status payload matching OpenAPI 3.1.0 HealthPayload."""

    model_config = ConfigDict(extra="forbid")

    status: HealthStatus
    service: str = Field(..., min_length=1)
    version: str = Field(..., min_length=1)
    environment: str = Field(..., min_length=1)
    database_status: DatabaseStatus
    timestamp: str = Field(
        ...,
        pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$",
    )


HealthResponse = APIResponse[HealthPayload]
