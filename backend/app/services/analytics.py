"""Service-layer orchestration for Phase 8B bottlenecks and Phase 8C analytics."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import anyio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.exceptions import ErrorCode, NotFoundError, ServiceUnavailableError
from app.database.session import session_scope
from app.integrations.routing_adapter import (
    AUTHORITATIVE_SCENARIO_SPECS,
    compute_analytics_routing_metrics,
    compute_bottleneck_analysis,
    load_authoritative_scenarios,
)
from app.models.enums import EvidenceFreshness, ProfileStatus, UserRole
from app.repositories.analytics import AnalyticsRepository
from app.repositories.routing import RoutingRepository
from app.schemas.analytics import (
    AnalyticsMetricSources,
    BottleneckAnalysisResult,
    EvidenceFreshnessDistribution,
    ReportCountsSummary,
    VillageAnalyticsResult,
)
from app.schemas.common import format_utc_timestamp, utc_now
from app.schemas.simulations import PublicScenarioType
from app.services.auth import AuthenticatedUser
from app.services.village import _derive_freshness_status

_PRIVILEGED_ROLES = frozenset({UserRole.EMERGENCY_RESPONDER, UserRole.ADMINISTRATOR})


class AnalyticsService:
    """Computes village infrastructure bottlenecks and administrative analytics cleanly."""

    def __init__(
        self,
        *,
        settings: Settings,
        analytics_repo: AnalyticsRepository | None = None,
        routing_repo: RoutingRepository | None = None,
    ) -> None:
        self._settings = settings
        self._analytics_repo = analytics_repo or AnalyticsRepository()
        self._routing_repo = routing_repo or RoutingRepository()

    async def get_village_bottlenecks(
        self,
        *,
        session_factory: async_sessionmaker[AsyncSession],
        village_code: str,
        scenario_id: str | None,
        caller: AuthenticatedUser | None,
    ) -> tuple[BottleneckAnalysisResult, bool]:
        """Compute critical bridges, junctions, and facility isolations with privacy redaction."""
        async with session_scope(session_factory) as db_session:
            bundle = await self._routing_repo.load_village_routing_bundle(
                db_session, village_code=village_code
            )

        public_type: PublicScenarioType = "normal"
        internal_scenario = "normal"
        if scenario_id is not None:
            scenarios_dir = self._settings.resolved_gis_scenarios_dir
            if scenarios_dir.is_dir():
                defs = load_authoritative_scenarios(
                    scenarios_dir=scenarios_dir, village_code=village_code
                )
                matched = next((d for d in defs if d.metadata.scenario_id == scenario_id), None)
                if matched is None:
                    raise NotFoundError(
                        f"Scenario {scenario_id!r} was not found for village {village_code!r}."
                    )
                public_type = matched.metadata.scenario_type
                internal_scenario = matched.internal_scenario_name
            else:
                spec = next(
                    (row for row in AUTHORITATIVE_SCENARIO_SPECS if row[0] == scenario_id), None
                )
                if spec is None:
                    raise NotFoundError(f"Scenario {scenario_id!r} is unknown.")
                public_type = spec[2]
                internal_scenario = spec[1][:-5]

        is_privileged = (
            caller is not None
            and caller.status == ProfileStatus.ACTIVE
            and caller.role in _PRIVILEGED_ROLES
        )
        is_synthetic = bool(bundle.village["is_synthetic"])
        redact_nodes = (
            frozenset() if (is_synthetic or is_privileged) else bundle.residential_node_codes
        )

        try:
            result = await asyncio.wait_for(
                anyio.to_thread.run_sync(
                    lambda: compute_bottleneck_analysis(
                        village=bundle.village,
                        nodes=bundle.nodes,
                        segments=bundle.segments,
                        facilities=bundle.facilities,
                        residential_access=bundle.residential_access,
                        observations=bundle.observations,
                        suitability_records=bundle.suitability_records,
                        scenario_id=scenario_id,
                        public_scenario_type=public_type,
                        internal_scenario_name=internal_scenario,
                        scenarios_dir=self._settings.resolved_gis_scenarios_dir,
                        redact_node_ids=redact_nodes,
                    )
                ),
                timeout=15.0,
            )
        except TimeoutError:
            raise ServiceUnavailableError(
                "Infrastructure bottleneck computation exceeded execution timeout.",
                code=ErrorCode.ROUTING_SERVICE_UNAVAILABLE,
            ) from None

        is_unredacted_sensitive = bool(is_privileged and not is_synthetic and bundle.residential_node_codes)
        return result, is_unredacted_sensitive

    async def get_village_analytics(
        self,
        *,
        session_factory: async_sessionmaker[AsyncSession],
        village_code: str,
    ) -> VillageAnalyticsResult:
        """Compute aggregate database metrics + Member 4 graph bottleneck & facility metrics."""
        async with session_scope(session_factory) as db_session:
            agg = await self._analytics_repo.load_village_analytics(
                db_session, village_code=village_code
            )
            bundle = await self._routing_repo.load_village_routing_bundle(
                db_session, village_code=village_code
            )

        # Compute observation freshness accurately reusing Phase 4 _derive_freshness_status
        ref_ts = agg.reference_timestamp or datetime.now(timezone.utc)
        freshness_counts: dict[str, int] = {"fresh": 0, "aging": 0, "stale": 0, "unknown": 0}
        for obs in agg.observation_rows:
            fr = _derive_freshness_status(
                evidence_metadata=obs.get("evidence_metadata"),
                observed_at=obs["observed_at"],
                reference_ts=ref_ts,
            )
            key = fr.value if fr.value in freshness_counts else EvidenceFreshness.UNKNOWN.value
            freshness_counts[key] += 1

        try:
            critical_segs, fac_summaries, bottleneck_sum = await asyncio.wait_for(
                anyio.to_thread.run_sync(
                    lambda: compute_analytics_routing_metrics(
                        village=bundle.village,
                        nodes=bundle.nodes,
                        segments=bundle.segments,
                        facilities=bundle.facilities,
                        residential_access=bundle.residential_access,
                        observations=bundle.observations,
                        suitability_records=bundle.suitability_records,
                        scenarios_dir=self._settings.resolved_gis_scenarios_dir,
                    )
                ),
                timeout=15.0,
            )
        except TimeoutError:
            raise ServiceUnavailableError(
                "Analytics routing calculation exceeded execution timeout.",
                code=ErrorCode.ROUTING_SERVICE_UNAVAILABLE,
            ) from None

        db_source = "synthetic_fixture" if agg.is_synthetic else "database_aggregation"

        return VillageAnalyticsResult(
            village_id=agg.village_code,
            is_synthetic=agg.is_synthetic,
            metric_sources=AnalyticsMetricSources(
                road_condition_distribution=db_source,  # type: ignore[arg-type]
                report_counts="database_aggregation",
                evidence_freshness_distribution=db_source,  # type: ignore[arg-type]
                access_critical_segment_ids="routing_engine",
                essential_facility_accessibility="routing_engine",
            ),
            total_road_segments=agg.total_road_segments,
            total_road_length_m=agg.total_road_length_m,
            road_condition_distribution=agg.road_condition_distribution,
            report_counts=ReportCountsSummary(
                total=agg.report_total,
                pending=agg.report_pending,
                verified=agg.report_verified,
                rejected=agg.report_rejected,
                disputed=agg.report_disputed,
            ),
            evidence_freshness_distribution=EvidenceFreshnessDistribution(**freshness_counts),
            access_critical_segment_ids=critical_segs,
            essential_facility_accessibility=fac_summaries,
            bottleneck_summary=bottleneck_sum,
            generated_at=format_utc_timestamp(utc_now()),
        )
