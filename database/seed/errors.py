"""Sanitized exception hierarchy for GaonReach GIS dataset seeding."""

from __future__ import annotations


class SeedError(Exception):
    """Base error raised by the GaonReach deterministic GIS dataset importer."""


class SourceLoadError(SeedError):
    """Raised when pinned Git or allowlisted local dataset loading fails."""


class ChecksumVerificationError(SeedError):
    """Raised when file byte counts or SHA-256 checksums do not match the manifest."""


class SeedValidationError(SeedError):
    """Raised when dataset schema, geometry, enum, or relational validation fails."""


class PersistencePreflightError(SeedError):
    """Raised when live database preflight verification fails before any write."""


class PersistenceConflictError(SeedError):
    """Raised when an existing record conflicts on identity or operational data."""
