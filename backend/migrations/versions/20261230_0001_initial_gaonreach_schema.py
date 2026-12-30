"""Initial GaonReach schema, PostGIS spatial indexes, Auth FK, and RLS lock-down.

Revision ID: 20261230_0001
Revises:
Create Date: 2026-12-30 20:35:00
"""

from __future__ import annotations

from collections.abc import Sequence

import geoalchemy2
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "20261230_0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APPLICATION_TABLES: tuple[str, ...] = (
    "villages",
    "profiles",
    "road_nodes",
    "facilities",
    "landmarks",
    "residential_access_points",
    "road_segments",
    "route_history",
    "simulation_history",
    "reports",
    "report_media",
    "road_observations",
    "verifications",
    "ai_analyses",
)


def upgrade() -> None:
    """Create initial 14 GaonReach application tables, spatial indexes, Auth FK, and RLS."""
    op.execute("SET LOCAL search_path TO public, extensions")

    # 1. villages
    op.create_table(
        "villages",
        sa.Column("village_code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("district", sa.String(length=120), nullable=True),
        sa.Column("state", sa.String(length=120), nullable=False),
        sa.Column(
            "country_code",
            sa.String(length=2),
            server_default=sa.text("'IN'"),
            nullable=False,
        ),
        sa.Column(
            "center_geom",
            geoalchemy2.Geometry(geometry_type="POINT", srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column("bounding_box", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("provenance", sa.String(length=32), nullable=False),
        sa.Column(
            "is_synthetic",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("dataset_version", sa.String(length=64), nullable=True),
        sa.Column("disclaimer", sa.Text(), nullable=True),
        sa.Column("reference_timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_villages"),
        sa.UniqueConstraint("village_code", name="uq_villages_village_code"),
        sa.CheckConstraint(
            "provenance IN ('observed', 'simulated', 'ai_inferred', 'verified', 'synthetic', 'unknown')",
            name=op.f("ck_villages_valid_provenance"),
        ),
        sa.CheckConstraint("char_length(country_code) = 2", name=op.f("ck_villages_country_code_iso2")),
        schema="public",
    )
    op.create_index(
        "idx_villages_center_geom",
        "villages",
        ["center_geom"],
        unique=False,
        postgresql_using="gist",
        schema="public",
    )

    # 2. profiles (+ manually managed cross-schema FK to Supabase auth.users)
    op.create_table(
        "profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column(
            "role",
            sa.String(length=32),
            server_default=sa.text("'citizen'"),
            nullable=False,
        ),
        sa.Column("village_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "status",
            sa.String(length=24),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
        sa.Column("preferred_language", sa.String(length=16), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_profiles"),
        sa.ForeignKeyConstraint(
            ["village_id"],
            ["public.villages.id"],
            name="fk_profiles_village_id_villages",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "role IN ('citizen', 'emergency_responder', 'administrator')",
            name=op.f("ck_profiles_valid_role"),
        ),
        sa.CheckConstraint(
            "status IN ('active', 'pending', 'suspended')",
            name=op.f("ck_profiles_valid_status"),
        ),
        schema="public",
    )
    op.create_index("ix_profiles_role", "profiles", ["role"], unique=False, schema="public")
    op.create_index(
        "ix_profiles_village_id", "profiles", ["village_id"], unique=False, schema="public"
    )
    op.execute(
        "ALTER TABLE public.profiles "
        "ADD CONSTRAINT fk_profiles_id_auth_users "
        "FOREIGN KEY (id) REFERENCES auth.users(id) ON DELETE RESTRICT"
    )

    # 3. road_nodes
    op.create_table(
        "road_nodes",
        sa.Column("village_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("node_code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("node_type", sa.String(length=32), nullable=False),
        sa.Column(
            "geom",
            geoalchemy2.Geometry(geometry_type="POINT", srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column(
            "is_entry_point",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "is_handover_candidate",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("provenance", sa.String(length=32), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column(
            "is_synthetic",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("source_name", sa.String(length=64), nullable=True),
        sa.Column("source_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_road_nodes"),
        sa.UniqueConstraint("village_id", "node_code", name="uq_road_nodes_village_node_code"),
        sa.UniqueConstraint("village_id", "id", name="uq_road_nodes_village_id_id"),
        sa.ForeignKeyConstraint(
            ["village_id"],
            ["public.villages.id"],
            name="fk_road_nodes_village_id_villages",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "node_type IN ('entrance', 'junction', 'residential_access', 'facility_access', 'landmark', 'bridge', 'dead_end', 'handover_candidate')",
            name=op.f("ck_road_nodes_valid_node_type"),
        ),
        sa.CheckConstraint(
            "provenance IN ('observed', 'simulated', 'ai_inferred', 'verified', 'synthetic', 'unknown')",
            name=op.f("ck_road_nodes_valid_provenance"),
        ),
        sa.CheckConstraint(
            "verification_status IN ('unverified', 'pending_review', 'community_reported', 'simulated_verified', 'confirmed', 'disputed', 'rejected')",
            name=op.f("ck_road_nodes_valid_verification_status"),
        ),
        schema="public",
    )
    op.create_index(
        "idx_road_nodes_geom",
        "road_nodes",
        ["geom"],
        unique=False,
        postgresql_using="gist",
        schema="public",
    )
    op.create_index(
        "ix_road_nodes_village_node_type",
        "road_nodes",
        ["village_id", "node_type"],
        unique=False,
        schema="public",
    )

    # 4. facilities
    op.create_table(
        "facilities",
        sa.Column("village_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("facility_code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("category", sa.String(length=48), nullable=False),
        sa.Column("access_node_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "geom",
            geoalchemy2.Geometry(geometry_type="POINT", srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("accessibility_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("is_operational", sa.Boolean(), nullable=True),
        sa.Column("provenance", sa.String(length=32), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column(
            "is_synthetic",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("source_name", sa.String(length=64), nullable=True),
        sa.Column("source_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_facilities"),
        sa.UniqueConstraint("village_id", "facility_code", name="uq_facilities_village_fac_code"),
        sa.ForeignKeyConstraint(
            ["village_id", "access_node_id"],
            ["public.road_nodes.village_id", "public.road_nodes.id"],
            name="fk_facilities_access_node_village",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["village_id"],
            ["public.villages.id"],
            name="fk_facilities_village_id_villages",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "category IN ('health_centre', 'school', 'government_office', 'community_centre', 'market', 'child_care', 'emergency_assembly', 'water_supply')",
            name=op.f("ck_facilities_valid_category"),
        ),
        sa.CheckConstraint(
            "provenance IN ('observed', 'simulated', 'ai_inferred', 'verified', 'synthetic', 'unknown')",
            name=op.f("ck_facilities_valid_provenance"),
        ),
        sa.CheckConstraint(
            "verification_status IN ('unverified', 'pending_review', 'community_reported', 'simulated_verified', 'confirmed', 'disputed', 'rejected')",
            name=op.f("ck_facilities_valid_verification_status"),
        ),
        schema="public",
    )
    op.create_index(
        "idx_facilities_geom",
        "facilities",
        ["geom"],
        unique=False,
        postgresql_using="gist",
        schema="public",
    )
    op.create_index(
        "ix_facilities_access_node_id",
        "facilities",
        ["access_node_id"],
        unique=False,
        schema="public",
    )
    op.create_index(
        "ix_facilities_village_category",
        "facilities",
        ["village_id", "category"],
        unique=False,
        schema="public",
    )

    # 5. landmarks
    op.create_table(
        "landmarks",
        sa.Column("village_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("landmark_code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("node_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "geom",
            geoalchemy2.Geometry(geometry_type="POINT", srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column("local_aliases", postgresql.ARRAY(sa.String(length=160)), nullable=False),
        sa.Column("hindi_aliases", postgresql.ARRAY(sa.String(length=160)), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("provenance", sa.String(length=32), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column(
            "is_synthetic",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("source_name", sa.String(length=64), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_landmarks"),
        sa.UniqueConstraint("village_id", "landmark_code", name="uq_landmarks_village_lmk_code"),
        sa.UniqueConstraint("village_id", "id", name="uq_landmarks_village_id_id"),
        sa.ForeignKeyConstraint(
            ["village_id", "node_id"],
            ["public.road_nodes.village_id", "public.road_nodes.id"],
            name="fk_landmarks_node_village",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["village_id"],
            ["public.villages.id"],
            name="fk_landmarks_village_id_villages",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "provenance IN ('observed', 'simulated', 'ai_inferred', 'verified', 'synthetic', 'unknown')",
            name=op.f("ck_landmarks_valid_provenance"),
        ),
        sa.CheckConstraint(
            "verification_status IN ('unverified', 'pending_review', 'community_reported', 'simulated_verified', 'confirmed', 'disputed', 'rejected')",
            name=op.f("ck_landmarks_valid_verification_status"),
        ),
        schema="public",
    )
    op.create_index(
        "idx_landmarks_geom",
        "landmarks",
        ["geom"],
        unique=False,
        postgresql_using="gist",
        schema="public",
    )
    op.create_index("ix_landmarks_node_id", "landmarks", ["node_id"], unique=False, schema="public")
    op.create_index(
        "ix_landmarks_village_category",
        "landmarks",
        ["village_id", "category"],
        unique=False,
        schema="public",
    )

    # 6. residential_access_points
    op.create_table(
        "residential_access_points",
        sa.Column("village_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("access_code", sa.String(length=64), nullable=False),
        sa.Column("restricted_label", sa.String(length=160), nullable=False),
        sa.Column("cluster_name", sa.String(length=120), nullable=False),
        sa.Column("node_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "geom",
            geoalchemy2.Geometry(geometry_type="POINT", srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column("provenance", sa.String(length=32), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column(
            "is_synthetic",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("source_name", sa.String(length=64), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_residential_access_points"),
        sa.UniqueConstraint("village_id", "access_code", name="uq_res_access_village_code"),
        sa.ForeignKeyConstraint(
            ["village_id", "node_id"],
            ["public.road_nodes.village_id", "public.road_nodes.id"],
            name="fk_res_access_node_village",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["village_id"],
            ["public.villages.id"],
            name="fk_residential_access_points_village_id_villages",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "provenance IN ('observed', 'simulated', 'ai_inferred', 'verified', 'synthetic', 'unknown')",
            name=op.f("ck_residential_access_points_valid_provenance"),
        ),
        sa.CheckConstraint(
            "verification_status IN ('unverified', 'pending_review', 'community_reported', 'simulated_verified', 'confirmed', 'disputed', 'rejected')",
            name=op.f("ck_residential_access_points_valid_verification_status"),
        ),
        schema="public",
    )
    op.create_index(
        "idx_residential_access_points_geom",
        "residential_access_points",
        ["geom"],
        unique=False,
        postgresql_using="gist",
        schema="public",
    )
    op.create_index(
        "ix_residential_access_points_node_id",
        "residential_access_points",
        ["node_id"],
        unique=False,
        schema="public",
    )

    # 7. road_segments
    op.create_table(
        "road_segments",
        sa.Column("village_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("segment_code", sa.String(length=64), nullable=False),
        sa.Column("start_node_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("end_node_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column(
            "geom",
            geoalchemy2.Geometry(geometry_type="LINESTRING", srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column("length_m", sa.Float(), nullable=False),
        sa.Column("width_m", sa.Float(), nullable=True),
        sa.Column("surface", sa.String(length=32), nullable=True),
        sa.Column("road_type", sa.String(length=32), nullable=False),
        sa.Column("baseline_condition", sa.String(length=32), nullable=False),
        sa.Column(
            "is_bidirectional",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "is_bridge",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "waterlogging_prone",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("drainage_quality", sa.String(length=32), nullable=True),
        sa.Column("physical_restrictions", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "is_closed_confirmed",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("provenance", sa.String(length=32), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column(
            "is_synthetic",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("source_name", sa.String(length=64), nullable=True),
        sa.Column("source_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_road_segments"),
        sa.UniqueConstraint("village_id", "segment_code", name="uq_road_segments_village_seg_code"),
        sa.UniqueConstraint("village_id", "id", name="uq_road_segments_village_id_id"),
        sa.ForeignKeyConstraint(
            ["village_id", "start_node_id"],
            ["public.road_nodes.village_id", "public.road_nodes.id"],
            name="fk_road_segments_start_node_village",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["village_id", "end_node_id"],
            ["public.road_nodes.village_id", "public.road_nodes.id"],
            name="fk_road_segments_end_node_village",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["village_id"],
            ["public.villages.id"],
            name="fk_road_segments_village_id_villages",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("start_node_id <> end_node_id", name=op.f("ck_road_segments_no_self_loop")),
        sa.CheckConstraint("length_m > 0", name=op.f("ck_road_segments_positive_length_m")),
        sa.CheckConstraint(
            "width_m IS NULL OR width_m > 0",
            name=op.f("ck_road_segments_positive_width_m"),
        ),
        sa.CheckConstraint(
            "surface IS NULL OR (surface IN ('paved', 'concrete', 'gravel', 'dirt', 'mixed', 'unknown'))",
            name=op.f("ck_road_segments_valid_surface"),
        ),
        sa.CheckConstraint(
            "road_type IN ('approach_road', 'main_road', 'secondary_road', 'residential_lane', 'service_road', 'agricultural_road', 'bridge')",
            name=op.f("ck_road_segments_valid_road_type"),
        ),
        sa.CheckConstraint(
            "baseline_condition IN ('normal', 'potholes', 'damaged', 'muddy', 'waterlogging', 'obstruction', 'unknown')",
            name=op.f("ck_road_segments_valid_baseline_condition"),
        ),
        sa.CheckConstraint(
            "provenance IN ('observed', 'simulated', 'ai_inferred', 'verified', 'synthetic', 'unknown')",
            name=op.f("ck_road_segments_valid_provenance"),
        ),
        sa.CheckConstraint(
            "verification_status IN ('unverified', 'pending_review', 'community_reported', 'simulated_verified', 'confirmed', 'disputed', 'rejected')",
            name=op.f("ck_road_segments_valid_verification_status"),
        ),
        schema="public",
    )
    op.create_index(
        "idx_road_segments_geom",
        "road_segments",
        ["geom"],
        unique=False,
        postgresql_using="gist",
        schema="public",
    )
    op.create_index(
        "ix_road_segments_end_node_id",
        "road_segments",
        ["end_node_id"],
        unique=False,
        schema="public",
    )
    op.create_index(
        "ix_road_segments_start_node_id",
        "road_segments",
        ["start_node_id"],
        unique=False,
        schema="public",
    )
    op.create_index(
        "ix_road_segments_village_waterlogging",
        "road_segments",
        ["village_id", "waterlogging_prone"],
        unique=False,
        schema="public",
    )

    # 8. route_history
    op.create_table(
        "route_history",
        sa.Column("requester_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("village_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("vehicle_category", sa.String(length=24), nullable=False),
        sa.Column("origin_node_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("destination_node_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column("total_distance_m", sa.Float(), nullable=True),
        sa.Column("estimated_duration_s", sa.Float(), nullable=True),
        sa.Column(
            "recommended_route_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "alternatives_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("handover_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("evidence_timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("algorithm_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "contains_residential_access",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_route_history"),
        sa.ForeignKeyConstraint(
            ["village_id", "origin_node_id"],
            ["public.road_nodes.village_id", "public.road_nodes.id"],
            name="fk_route_history_origin_village",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["village_id", "destination_node_id"],
            ["public.road_nodes.village_id", "public.road_nodes.id"],
            name="fk_route_history_dest_village",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["requester_id"],
            ["public.profiles.id"],
            name="fk_route_history_requester_id_profiles",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["village_id"],
            ["public.villages.id"],
            name="fk_route_history_village_id_villages",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "total_distance_m IS NULL OR total_distance_m >= 0.0",
            name=op.f("ck_route_history_nonneg_distance"),
        ),
        sa.CheckConstraint(
            "estimated_duration_s IS NULL OR estimated_duration_s >= 0.0",
            name=op.f("ck_route_history_nonneg_duration"),
        ),
        sa.CheckConstraint(
            "vehicle_category IN ('ambulance', 'car', 'two_wheeler', 'fire_truck')",
            name=op.f("ck_route_history_valid_vehicle"),
        ),
        sa.CheckConstraint(
            "outcome IN ('route_found', 'handover_available', 'no_feasible_route', 'insufficient_evidence')",
            name=op.f("ck_route_history_valid_outcome"),
        ),
        schema="public",
    )
    op.create_index(
        "ix_route_history_requester_id",
        "route_history",
        ["requester_id"],
        unique=False,
        schema="public",
    )
    op.create_index(
        "ix_route_history_village_created",
        "route_history",
        ["village_id", "created_at"],
        unique=False,
        schema="public",
    )

    # 9. simulation_history
    op.create_table(
        "simulation_history",
        sa.Column("requester_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("village_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("scenario_code", sa.String(length=64), nullable=True),
        sa.Column("scenario_type", sa.String(length=32), nullable=False),
        sa.Column(
            "is_preset",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("vehicle_category", sa.String(length=24), nullable=False),
        sa.Column("origin_node_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("destination_node_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("parameters", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "affected_segments_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "baseline_result_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "simulated_result_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "disconnected_destinations_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("comparison_metrics", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("provenance", sa.String(length=32), nullable=False),
        sa.Column(
            "is_simulated",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_simulation_history"),
        sa.ForeignKeyConstraint(
            ["village_id", "origin_node_id"],
            ["public.road_nodes.village_id", "public.road_nodes.id"],
            name="fk_sim_history_origin_village",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["village_id", "destination_node_id"],
            ["public.road_nodes.village_id", "public.road_nodes.id"],
            name="fk_sim_history_dest_village",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["requester_id"],
            ["public.profiles.id"],
            name="fk_simulation_history_requester_id_profiles",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["village_id"],
            ["public.villages.id"],
            name="fk_simulation_history_village_id_villages",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "provenance = 'simulated'",
            name=op.f("ck_simulation_history_simulation_provenance"),
        ),
        sa.CheckConstraint(
            "is_simulated IS TRUE",
            name=op.f("ck_simulation_history_must_be_simulated"),
        ),
        sa.CheckConstraint(
            "scenario_type IN ('normal', 'light_rain', 'moderate_rain', 'heavy_rain', 'extreme_rain', 'waterlogging', 'localized_waterlogging', 'bridge_closure', 'restricted_final_lane', 'custom_closure')",
            name=op.f("ck_simulation_history_valid_scenario_type"),
        ),
        sa.CheckConstraint(
            "vehicle_category IN ('ambulance', 'car', 'two_wheeler', 'fire_truck')",
            name=op.f("ck_simulation_history_valid_vehicle"),
        ),
        sa.CheckConstraint(
            "provenance IN ('observed', 'simulated', 'ai_inferred', 'verified', 'synthetic', 'unknown')",
            name=op.f("ck_simulation_history_valid_provenance"),
        ),
        schema="public",
    )
    op.create_index(
        "ix_simulation_history_scenario_code",
        "simulation_history",
        ["village_id", "scenario_code"],
        unique=False,
        schema="public",
    )
    op.create_index(
        "ix_simulation_history_village_created",
        "simulation_history",
        ["village_id", "created_at"],
        unique=False,
        schema="public",
    )

    # 10. reports
    op.create_table(
        "reports",
        sa.Column("reporter_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("village_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("segment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("landmark_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "gps_geom",
            geoalchemy2.Geometry(geometry_type="POINT", srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column("issue_category", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("landmark_text", sa.String(length=200), nullable=True),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("workflow_status", sa.String(length=32), nullable=False),
        sa.Column("ai_analysis_status", sa.String(length=32), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_reports"),
        sa.UniqueConstraint("village_id", "id", name="uq_reports_village_id_id"),
        sa.ForeignKeyConstraint(
            ["village_id", "segment_id"],
            ["public.road_segments.village_id", "public.road_segments.id"],
            name="fk_reports_segment_village",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["village_id", "landmark_id"],
            ["public.landmarks.village_id", "public.landmarks.id"],
            name="fk_reports_landmark_village",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reporter_id"],
            ["public.profiles.id"],
            name="fk_reports_reporter_id_profiles",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["village_id"],
            ["public.villages.id"],
            name="fk_reports_village_id_villages",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "issue_category IN ('normal', 'potholes', 'damaged', 'muddy', 'waterlogging', 'obstruction', 'unknown')",
            name=op.f("ck_reports_valid_issue_cat"),
        ),
        sa.CheckConstraint(
            "workflow_status IN ('submitted', 'ai_analyzing', 'pending_verification', 'verified', 'rejected', 'disputed')",
            name=op.f("ck_reports_valid_workflow_status"),
        ),
        sa.CheckConstraint(
            "ai_analysis_status IN ('not_requested', 'pending', 'completed', 'failed', 'unavailable')",
            name=op.f("ck_reports_valid_ai_status"),
        ),
        sa.CheckConstraint(
            "verification_status IN ('unverified', 'pending_review', 'community_reported', 'simulated_verified', 'confirmed', 'disputed', 'rejected')",
            name=op.f("ck_reports_valid_verification_status"),
        ),
        schema="public",
    )
    op.create_index(
        "idx_reports_gps_geom",
        "reports",
        ["gps_geom"],
        unique=False,
        postgresql_using="gist",
        schema="public",
    )
    op.create_index(
        "ix_reports_reporter_created",
        "reports",
        ["reporter_id", "created_at"],
        unique=False,
        schema="public",
    )
    op.create_index(
        "ix_reports_village_workflow",
        "reports",
        ["village_id", "workflow_status", "verification_status"],
        unique=False,
        schema="public",
    )

    # 11. report_media
    op.create_table(
        "report_media",
        sa.Column("uploaded_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("village_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("report_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("media_type", sa.String(length=16), nullable=False),
        sa.Column("mime_type", sa.String(length=64), nullable=False),
        sa.Column("storage_bucket", sa.String(length=120), nullable=False),
        sa.Column("storage_object_path", sa.String(length=512), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("attachment_status", sa.String(length=24), nullable=False),
        sa.Column(
            "uploaded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attached_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("media_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_report_media"),
        sa.UniqueConstraint(
            "storage_bucket", "storage_object_path", name="uq_report_media_storage_object"
        ),
        sa.UniqueConstraint("report_id", "id", name="uq_report_media_report_id_id"),
        sa.ForeignKeyConstraint(
            ["village_id", "report_id"],
            ["public.reports.village_id", "public.reports.id"],
            name="fk_report_media_report_village",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by"],
            ["public.profiles.id"],
            name="fk_report_media_uploaded_by_profiles",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["village_id"],
            ["public.villages.id"],
            name="fk_report_media_village_id_villages",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "size_bytes > 0 AND size_bytes <= 10485760",
            name=op.f("ck_report_media_valid_size_bytes"),
        ),
        sa.CheckConstraint(
            "((attachment_status = 'unattached' AND report_id IS NULL AND attached_at IS NULL) "
            "OR (attachment_status = 'attached' AND report_id IS NOT NULL AND attached_at IS NOT NULL) "
            "OR (attachment_status = 'expired' AND report_id IS NULL))",
            name=op.f("ck_report_media_valid_attachment_lifecycle"),
        ),
        sa.CheckConstraint(
            "media_type IN ('image', 'voice')",
            name=op.f("ck_report_media_valid_media_type"),
        ),
        sa.CheckConstraint(
            "attachment_status IN ('unattached', 'attached', 'expired')",
            name=op.f("ck_report_media_valid_attachment_status"),
        ),
        schema="public",
    )
    op.create_index(
        "ix_report_media_status_expires",
        "report_media",
        ["attachment_status", "expires_at"],
        unique=False,
        schema="public",
    )
    op.create_index(
        "ix_report_media_uploader_status",
        "report_media",
        ["uploaded_by", "attachment_status"],
        unique=False,
        schema="public",
    )

    # 12. road_observations
    op.create_table(
        "road_observations",
        sa.Column("observation_code", sa.String(length=64), nullable=True),
        sa.Column("village_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("segment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("report_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_type", sa.String(length=48), nullable=False),
        sa.Column("condition", sa.String(length=32), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("provenance", sa.String(length=32), nullable=False),
        sa.Column(
            "is_synthetic",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("evidence_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_road_observations"),
        sa.UniqueConstraint(
            "village_id", "observation_code", name="uq_road_observations_village_code"
        ),
        sa.ForeignKeyConstraint(
            ["village_id", "segment_id"],
            ["public.road_segments.village_id", "public.road_segments.id"],
            name="fk_observations_segment_village",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["village_id", "report_id"],
            ["public.reports.village_id", "public.reports.id"],
            name="fk_observations_report_village",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["village_id"],
            ["public.villages.id"],
            name="fk_road_observations_village_id_villages",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "confidence IS NULL OR (confidence >= 0.0 AND confidence <= 1.0)",
            name=op.f("ck_road_observations_confidence_range"),
        ),
        sa.CheckConstraint(
            "source_type IN ('community_report', 'voice_report', 'voice_report_placeholder', 'image_analysis', 'field_inspection', 'historical_placeholder')",
            name=op.f("ck_road_observations_valid_source_type"),
        ),
        sa.CheckConstraint(
            "condition IN ('normal', 'potholes', 'damaged', 'muddy', 'waterlogging', 'obstruction', 'unknown')",
            name=op.f("ck_road_observations_valid_condition"),
        ),
        sa.CheckConstraint(
            "severity IN ('none', 'low', 'moderate', 'high', 'critical', 'unknown')",
            name=op.f("ck_road_observations_valid_severity"),
        ),
        sa.CheckConstraint(
            "provenance IN ('observed', 'simulated', 'ai_inferred', 'verified', 'synthetic', 'unknown')",
            name=op.f("ck_road_observations_valid_provenance"),
        ),
        sa.CheckConstraint(
            "verification_status IN ('unverified', 'pending_review', 'community_reported', 'simulated_verified', 'confirmed', 'disputed', 'rejected')",
            name=op.f("ck_road_observations_valid_verification_status"),
        ),
        schema="public",
    )
    op.create_index(
        "ix_road_observations_seg_observed_at",
        "road_observations",
        ["segment_id", "observed_at"],
        unique=False,
        schema="public",
    )
    op.create_index(
        "ix_road_observations_village_verif",
        "road_observations",
        ["village_id", "verification_status"],
        unique=False,
        schema="public",
    )

    # 13. verifications
    op.create_table(
        "verifications",
        sa.Column("report_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reviewer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("decision", sa.String(length=24), nullable=False),
        sa.Column("previous_verification_status", sa.String(length=32), nullable=False),
        sa.Column("new_verification_status", sa.String(length=32), nullable=False),
        sa.Column(
            "is_closed_confirmed",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("reviewer_notes", sa.Text(), nullable=True),
        sa.Column(
            "evidence_observation_ids",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "verified_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_verifications"),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["public.reports.id"],
            name="fk_verifications_report_id_reports",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_id"],
            ["public.profiles.id"],
            name="fk_verifications_reviewer_id_profiles",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "decision IN ('confirmed', 'rejected', 'needs_review', 'disputed')",
            name=op.f("ck_verifications_valid_decision"),
        ),
        sa.CheckConstraint(
            "previous_verification_status IN ('unverified', 'pending_review', 'community_reported', 'simulated_verified', 'confirmed', 'disputed', 'rejected')",
            name=op.f("ck_verifications_valid_prev_status"),
        ),
        sa.CheckConstraint(
            "new_verification_status IN ('unverified', 'pending_review', 'community_reported', 'simulated_verified', 'confirmed', 'disputed', 'rejected')",
            name=op.f("ck_verifications_valid_new_status"),
        ),
        schema="public",
    )
    op.create_index(
        "ix_verifications_report_verified_at",
        "verifications",
        ["report_id", "verified_at"],
        unique=False,
        schema="public",
    )
    op.create_index(
        "ix_verifications_reviewer_id",
        "verifications",
        ["reviewer_id"],
        unique=False,
        schema="public",
    )

    # 14. ai_analyses
    op.create_table(
        "ai_analyses",
        sa.Column("report_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("media_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("analysis_type", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("structured_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("provenance", sa.String(length=32), nullable=False),
        sa.Column(
            "requires_human_verification",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("model_provider", sa.String(length=64), nullable=True),
        sa.Column("model_version", sa.String(length=64), nullable=True),
        sa.Column("processing_duration_ms", sa.Integer(), nullable=True),
        sa.Column("failure_category", sa.String(length=64), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ai_analyses"),
        sa.ForeignKeyConstraint(
            ["report_id", "media_id"],
            ["public.report_media.report_id", "public.report_media.id"],
            name="fk_ai_analyses_report_media_match",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["public.reports.id"],
            name="fk_ai_analyses_report_id_reports",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "confidence IS NULL OR (confidence >= 0.0 AND confidence <= 1.0)",
            name=op.f("ck_ai_analyses_confidence_range"),
        ),
        sa.CheckConstraint(
            "processing_duration_ms IS NULL OR processing_duration_ms >= 0",
            name=op.f("ck_ai_analyses_nonneg_duration"),
        ),
        sa.CheckConstraint(
            "requires_human_verification IS TRUE",
            name=op.f("ck_ai_analyses_requires_human_verification"),
        ),
        sa.CheckConstraint(
            "provenance = 'ai_inferred'",
            name=op.f("ck_ai_analyses_ai_inferred_provenance"),
        ),
        sa.CheckConstraint(
            "analysis_type IN ('vision', 'voice', 'passability', 'evidence_assessment')",
            name=op.f("ck_ai_analyses_valid_type"),
        ),
        sa.CheckConstraint(
            "status IN ('not_requested', 'pending', 'completed', 'failed', 'unavailable')",
            name=op.f("ck_ai_analyses_valid_status"),
        ),
        sa.CheckConstraint(
            "provenance IN ('observed', 'simulated', 'ai_inferred', 'verified', 'synthetic', 'unknown')",
            name=op.f("ck_ai_analyses_valid_provenance"),
        ),
        schema="public",
    )
    op.create_index(
        "ix_ai_analyses_report_id", "ai_analyses", ["report_id"], unique=False, schema="public"
    )
    op.create_index("ix_ai_analyses_status", "ai_analyses", ["status"], unique=False, schema="public")

    # Lock down Data API and direct role privileges across all 14 application tables
    # plus public.alembic_version (default-deny RLS with zero permissive policies).
    for table_name in APPLICATION_TABLES:
        op.execute(f"ALTER TABLE public.{table_name} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"REVOKE ALL ON TABLE public.{table_name} "
            "FROM PUBLIC, anon, authenticated, service_role"
        )

    op.execute("ALTER TABLE public.alembic_version ENABLE ROW LEVEL SECURITY")
    op.execute(
        "REVOKE ALL ON TABLE public.alembic_version "
        "FROM PUBLIC, anon, authenticated, service_role"
    )


def downgrade() -> None:
    """Drop all GaonReach application tables and indexes in reverse dependency order.

    WARNING: Executing this downgrade against a live database permanently destroys all
    application tables and persisted data owned by this initial schema revision.
    PostGIS, extensions, and Supabase-managed schemas (auth, storage, etc.) are untouched.
    """
    op.execute("SET LOCAL search_path TO public, extensions")

    # 14. ai_analyses
    op.drop_index("ix_ai_analyses_status", table_name="ai_analyses", schema="public")
    op.drop_index("ix_ai_analyses_report_id", table_name="ai_analyses", schema="public")
    op.drop_table("ai_analyses", schema="public")

    # 13. verifications
    op.drop_index("ix_verifications_reviewer_id", table_name="verifications", schema="public")
    op.drop_index(
        "ix_verifications_report_verified_at", table_name="verifications", schema="public"
    )
    op.drop_table("verifications", schema="public")

    # 12. road_observations
    op.drop_index(
        "ix_road_observations_village_verif", table_name="road_observations", schema="public"
    )
    op.drop_index(
        "ix_road_observations_seg_observed_at", table_name="road_observations", schema="public"
    )
    op.drop_table("road_observations", schema="public")

    # 11. report_media
    op.drop_index("ix_report_media_uploader_status", table_name="report_media", schema="public")
    op.drop_index("ix_report_media_status_expires", table_name="report_media", schema="public")
    op.drop_table("report_media", schema="public")

    # 10. reports
    op.drop_index("ix_reports_village_workflow", table_name="reports", schema="public")
    op.drop_index("ix_reports_reporter_created", table_name="reports", schema="public")
    op.drop_index(
        "idx_reports_gps_geom", table_name="reports", postgresql_using="gist", schema="public"
    )
    op.drop_table("reports", schema="public")

    # 9. simulation_history
    op.drop_index(
        "ix_simulation_history_village_created", table_name="simulation_history", schema="public"
    )
    op.drop_index(
        "ix_simulation_history_scenario_code", table_name="simulation_history", schema="public"
    )
    op.drop_table("simulation_history", schema="public")

    # 8. route_history
    op.drop_index("ix_route_history_village_created", table_name="route_history", schema="public")
    op.drop_index("ix_route_history_requester_id", table_name="route_history", schema="public")
    op.drop_table("route_history", schema="public")

    # 7. road_segments
    op.drop_index(
        "ix_road_segments_village_waterlogging", table_name="road_segments", schema="public"
    )
    op.drop_index("ix_road_segments_start_node_id", table_name="road_segments", schema="public")
    op.drop_index("ix_road_segments_end_node_id", table_name="road_segments", schema="public")
    op.drop_index(
        "idx_road_segments_geom",
        table_name="road_segments",
        postgresql_using="gist",
        schema="public",
    )
    op.drop_table("road_segments", schema="public")

    # 6. residential_access_points
    op.drop_index(
        "ix_residential_access_points_node_id",
        table_name="residential_access_points",
        schema="public",
    )
    op.drop_index(
        "idx_residential_access_points_geom",
        table_name="residential_access_points",
        postgresql_using="gist",
        schema="public",
    )
    op.drop_table("residential_access_points", schema="public")

    # 5. landmarks
    op.drop_index("ix_landmarks_village_category", table_name="landmarks", schema="public")
    op.drop_index("ix_landmarks_node_id", table_name="landmarks", schema="public")
    op.drop_index(
        "idx_landmarks_geom", table_name="landmarks", postgresql_using="gist", schema="public"
    )
    op.drop_table("landmarks", schema="public")

    # 4. facilities
    op.drop_index("ix_facilities_village_category", table_name="facilities", schema="public")
    op.drop_index("ix_facilities_access_node_id", table_name="facilities", schema="public")
    op.drop_index(
        "idx_facilities_geom", table_name="facilities", postgresql_using="gist", schema="public"
    )
    op.drop_table("facilities", schema="public")

    # 3. road_nodes
    op.drop_index("ix_road_nodes_village_node_type", table_name="road_nodes", schema="public")
    op.drop_index(
        "idx_road_nodes_geom", table_name="road_nodes", postgresql_using="gist", schema="public"
    )
    op.drop_table("road_nodes", schema="public")

    # 2. profiles (remove cross-schema auth FK first)
    op.execute("ALTER TABLE public.profiles DROP CONSTRAINT fk_profiles_id_auth_users")
    op.drop_index("ix_profiles_village_id", table_name="profiles", schema="public")
    op.drop_index("ix_profiles_role", table_name="profiles", schema="public")
    op.drop_table("profiles", schema="public")

    # 1. villages
    op.drop_index(
        "idx_villages_center_geom", table_name="villages", postgresql_using="gist", schema="public"
    )
    op.drop_table("villages", schema="public")
