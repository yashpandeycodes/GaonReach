"""Custom exception hierarchy for GaonReach routing and GIS modules."""

from typing import Any


class RoutingError(Exception):
    """Base exception for all GaonReach routing and geospatial failures."""

    default_code: str = "routing_error"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        self.details: dict[str, Any] = details if details is not None else {}

    def to_dict(self) -> dict[str, Any]:
        """Serialize exception context without leaking internal stack traces."""
        return {
            "error": self.code,
            "message": self.message,
            "details": self.details,
        }


class InvalidNetworkError(RoutingError):
    """Raised when a road network payload or graph structure is invalid."""

    default_code = "invalid_network"


class InvalidCoordinateError(RoutingError):
    """Raised when coordinates fall outside valid WGS84 bounds or format."""

    default_code = "invalid_coordinate"


class RoadSegmentNotFoundError(RoutingError):
    """Raised when a requested or snapped road segment cannot be located."""

    default_code = "road_segment_not_found"


class InvalidVehicleError(RoutingError):
    """Raised when an unsupported or invalid vehicle category is requested."""

    default_code = "invalid_vehicle"


class InvalidScenarioError(RoutingError):
    """Raised when an unsupported or malformed simulation scenario is requested."""

    default_code = "invalid_scenario"
