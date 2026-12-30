"""Village metadata ORM model with EPSG:4326 spatial center and bounding box."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from geoalchemy2 import Geometry
from sqlalchemy import Boolean, CheckConstraint, DateTime, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import DataProvenance, enum_check_constraint
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.profile import Profile
    from app.models.road_node import RoadNode
    from app.models.road_segment import RoadSegment


class Village(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Pilot or operational village metadata root entity."""

    __tablename__ = "villages"
    __table_args__ = (
        enum_check_constraint("provenance", DataProvenance, constraint_name="valid_provenance"),
        CheckConstraint("char_length(country_code) = 2", name="country_code_iso2"),
    )

    village_code: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    district: Mapped[str | None] = mapped_column(String(120), nullable=True)
    state: Mapped[str] = mapped_column(String(120), nullable=False)
    country_code: Mapped[str] = mapped_column(
        String(2),
        nullable=False,
        default="IN",
        server_default="IN",
    )
    center_geom: Mapped[Any] = mapped_column(
        Geometry(geometry_type="POINT", srid=4326, spatial_index=True),
        nullable=False,
    )
    bounding_box: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    provenance: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=DataProvenance.SYNTHETIC.value,
    )
    is_synthetic: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )
    dataset_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    disclaimer: Mapped[str | None] = mapped_column(Text, nullable=True)
    reference_timestamp: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    profiles: Mapped[list[Profile]] = relationship(
        "Profile",
        back_populates="village",
        lazy="raise",
    )
    nodes: Mapped[list[RoadNode]] = relationship(
        "RoadNode",
        back_populates="village",
        lazy="raise",
    )
    segments: Mapped[list[RoadSegment]] = relationship(
        "RoadSegment",
        back_populates="village",
        lazy="raise",
    )
