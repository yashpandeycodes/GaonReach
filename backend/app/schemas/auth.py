"""Pydantic v2 response schemas aligned with contracts/schemas/auth.schema.json."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ProfileStatus, UserRole
from app.schemas.common import APIResponse


class CurrentUserPayload(BaseModel):
    """Canonical server-resolved current user profile payload."""

    model_config = ConfigDict(extra="forbid")

    user_id: uuid.UUID
    display_name: str = Field(..., min_length=1, max_length=120)
    role: UserRole
    village_id: str | None = Field(
        default=None,
        pattern=r"^V-[0-9A-Za-z_-]+$",
    )
    status: ProfileStatus
    created_at: str = Field(
        ...,
        pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$",
    )


CurrentUserResponse = APIResponse[CurrentUserPayload]
