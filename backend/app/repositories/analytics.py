"""Set-based PostgreSQL aggregations for Phase 8C village administrative analytics."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ErrorCode, NotFoundError, ServiceUnavailableError
from app.models.enums import (
    HumanVerificationStatus,
    ReportWorkflowStatus,
    RoadCondition,
)
from app.models.facility import Facility
from app.models.report import Report
from app.models.road_node import RoadNode
from app.models.road_observation import RoadObservation
from app.models.road_segment import RoadSegment
from app.models.village import Village


@dataclass(frozen=True, slots=True)
class VillageAnalyticsAggregates:
    """Raw PostgreSQL aggregates for one village before routing/facility enrichment."""

    village_id: uuid.UUID
    village_code: str
    is_synthetic: bool
    provenance: str
    reference_timestamp: datetime | None
    total_road_segments: int
    total_road_length_m: float
    road_condition_distribution: dict[str, int]
    report_total: int
    report_pending: int
    report_verified: int
    report_rejected: int
    report_disputed: int
    observation_rows: list[dict[str, Any]]
    facility_rows: list[dict[str, Any]]


class AnalyticsRepository:
    """Efficient SQL aggregation queries strictly scoped to the target village."""

    async def load_village_analytics(
        self,
        session: AsyncSession,
        *,
        village_code: str,
    ) -> VillageAnalyticsAggregates:
        try:
            v_row = (
                await session.execute(
                    select(
                        Village.id,
                        Village.village_code,
                        Village.is_synthetic,
                        Village.provenance,
                        Village.reference_timestamp,
                    ).where(Village.village_code == village_code)
                )
            ).first()
            if v_row is None:
                raise NotFoundError(f"Village {village_code!r} was not found.")
            village_id = v_row.id

            # Fetch road segments once alongside latest confirmed observation per segment
            seg_rows = (
                await session.execute(
                    select(
                        RoadSegment.id,
                        RoadSegment.length_m,
                        RoadSegment.baseline_condition,
                        RoadSegment.is_closed_confirmed,
                    ).where(RoadSegment.village_id == village_id)
                )
            ).all()

            confirmed_obs_rows = (
                await session.execute(
                    select(
                        RoadObservation.segment_id,
                        RoadObservation.condition,
                    )
                    .where(
                        RoadObservation.village_id == village_id,
                        RoadObservation.verification_status == HumanVerificationStatus.CONFIRMED.value,
                    )
                    .order_by(RoadObservation.observed_at.desc())
                )
            ).all()

            latest_confirmed_by_seg: dict[uuid.UUID, str] = {}
            for seg_id, cond in confirmed_obs_rows:
                if seg_id not in latest_confirmed_by_seg:
                    latest_confirmed_by_seg[seg_id] = str(cond)

            total_segments = len(seg_rows)
            total_length_m = round(sum(float(r.length_m) for r in seg_rows), 2)
            cond_dist: dict[str, int] = {}
            for r in seg_rows:
                effective_cond = latest_confirmed_by_seg.get(r.id) or str(r.baseline_condition)
                if effective_cond not in {m.value for m in RoadCondition}:
                    effective_cond = RoadCondition.UNKNOWN.value
                cond_dist[effective_cond] = cond_dist.get(effective_cond, 0) + 1

            # Aggregate citizen report workflow counts without join fanout
            rep_agg = (
                await session.execute(
                    select(
                        func.count(Report.id).label("total"),
                        func.coalesce(
                            func.sum(
                                case(
                                    (
                                        Report.workflow_status.in_(
                                            [
                                                ReportWorkflowStatus.SUBMITTED.value,
                                                ReportWorkflowStatus.AI_ANALYZING.value,
                                                ReportWorkflowStatus.PENDING_VERIFICATION.value,
                                            ]
                                        ),
                                        1,
                                    ),
                                    else_=0,
                                )
                            ),
                            0,
                        ).label("pending"),
                        func.coalesce(
                            func.sum(
                                case(
                                    (Report.workflow_status == ReportWorkflowStatus.VERIFIED.value, 1),
                                    else_=0,
                                )
                            ),
                            0,
                        ).label("verified"),
                        func.coalesce(
                            func.sum(
                                case(
                                    (Report.workflow_status == ReportWorkflowStatus.REJECTED.value, 1),
                                    else_=0,
                                )
                            ),
                            0,
                        ).label("rejected"),
                        func.coalesce(
                            func.sum(
                                case(
                                    (Report.workflow_status == ReportWorkflowStatus.DISPUTED.value, 1),
                                    else_=0,
                                )
                            ),
                            0,
                        ).label("disputed"),
                    ).where(Report.village_id == village_id)
                )
            ).one()

            obs_meta_rows = (
                await session.execute(
                    select(
                        RoadObservation.observed_at,
                        RoadObservation.evidence_metadata,
                    ).where(RoadObservation.village_id == village_id)
                )
            ).mappings().all()

            fac_rows = (
                await session.execute(
                    select(
                        Facility.facility_code,
                        Facility.name,
                        Facility.category,
                        RoadNode.node_code.label("access_node_code"),
                    )
                    .join(
                        RoadNode,
                        (Facility.village_id == RoadNode.village_id)
                        & (Facility.access_node_id == RoadNode.id),
                    )
                    .where(Facility.village_id == village_id)
                    .order_by(Facility.facility_code.asc())
                )
            ).mappings().all()
        except NotFoundError:
            raise
        except SQLAlchemyError as exc:
            raise ServiceUnavailableError(
                "Database error loading village analytics aggregations.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from exc

        return VillageAnalyticsAggregates(
            village_id=village_id,
            village_code=str(v_row.village_code),
            is_synthetic=bool(v_row.is_synthetic),
            provenance=str(v_row.provenance),
            reference_timestamp=v_row.reference_timestamp,
            total_road_segments=total_segments,
            total_road_length_m=total_length_m,
            road_condition_distribution=cond_dist,
            report_total=int(rep_agg.total or 0),
            report_pending=int(rep_agg.pending or 0),
            report_verified=int(rep_agg.verified or 0),
            report_rejected=int(rep_agg.rejected or 0),
            report_disputed=int(rep_agg.disputed or 0),
            observation_rows=[dict(r) for r in obs_meta_rows],
            facility_rows=[dict(r) for r in fac_rows],
        )
