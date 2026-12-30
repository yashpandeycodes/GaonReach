"""Evidence confidence, freshness, and verification tracking module.

Planned responsibility (later phase):
- Implement `EvidenceEvaluator` to measure report freshness and confidence.
- Detect duplicates (never count copies as independent confirmation) and flag
  conflicting reports.
- Keep `community_reported`, `ai_inferred`, and `field_verified` counts separate.
"""
