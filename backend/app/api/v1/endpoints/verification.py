"""Administrator verification endpoint aligned with contracts/openapi.yaml."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import require_administrator
from app.database.session import get_db_session
from app.schemas.common import build_response_meta
from app.schemas.errors import ErrorResponse
from app.schemas.verification import ReportVerificationRequest, ReportVerificationResponse
from app.services.auth import AuthenticatedUser
from app.services.verification import VerificationService

router = APIRouter(tags=["Verification"])
_verification_service = VerificationService()


@router.post(
    "/reports/{id}/verify",
    operation_id="verifyReport",
    summary="Verify or adjudicate a citizen report",
    description=(
        "Allow an active administrator to confirm, reject, dispute, or flag a citizen report "
        "for review (`needs_review`). Reviewer UUID and UTC timestamp are server-assigned."
    ),
    response_model=ReportVerificationResponse,
    responses={
        401: {"description": "Missing or invalid Bearer token.", "model": ErrorResponse},
        403: {"description": "Caller is not an active administrator.", "model": ErrorResponse},
        404: {"description": "Report or referenced observation not found.", "model": ErrorResponse},
        409: {"description": "Illegal report workflow or verification state transition.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
        503: {"description": "Database unavailable.", "model": ErrorResponse},
    },
)
async def verify_report(
    request: Request,
    response: Response,
    id: Annotated[uuid.UUID, Path(description="UUID of the citizen road report.")],
    body: ReportVerificationRequest,
    administrator: AuthenticatedUser = Depends(require_administrator),
    db: AsyncSession = Depends(get_db_session),
) -> ReportVerificationResponse:
    record = await _verification_service.verify_report(
        db,
        report_id=id,
        administrator=administrator,
        payload=body,
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return ReportVerificationResponse(data=record, meta=build_response_meta(request))
