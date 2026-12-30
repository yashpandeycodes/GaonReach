"""Deterministic human-readable explanations for Monsoon Simulator."""

from __future__ import annotations

from typing import Any, Mapping, Sequence


def build_simulation_explanations(
    *,
    scenario_name: str,
    rainfall_intensity: float,
    vehicle: str,
    segment_states: Mapping[str, Mapping[str, Any]],
    segment_names: Mapping[str, str],
    route_comparison: Mapping[str, Any],
    network_impact: Mapping[str, Any] | None,
    handover: Mapping[str, Any] | None,
) -> tuple[list[str], list[str]]:
    """Return (explanations, machine_reason_codes) grounded in actual simulation results."""
    explanations: list[str] = []
    reason_codes: list[str] = []

    closed_segs = sorted(
        sid for sid, st in segment_states.items() if st.get("closed")
    )
    affected_segs = sorted(
        sid for sid, st in segment_states.items() if st.get("is_simulated")
    )

    if affected_segs:
        reason_codes.append("SCENARIO_SEGMENTS_AFFECTED")
        sample = ", ".join(
            f"{sid} ({segment_names.get(sid, sid)})" for sid in affected_segs[:4]
        )
        explanations.append(
            f"Scenario '{scenario_name}' (synthetic intensity {rainfall_intensity:g}/100) "
            f"affected {len(affected_segs)} segment(s) ({len(closed_segs)} closed/restricted), "
            f"including {sample}."
        )
    else:
        explanations.append(
            f"Scenario '{scenario_name}' (synthetic intensity {rainfall_intensity:g}/100) "
            "introduced no temporary segment restrictions beyond baseline conditions."
        )

    if route_comparison.get("access_lost"):
        reason_codes.append("SIMULATED_ACCESS_LOST")
        explanations.append(
            f"Direct {vehicle} access to the destination was lost under '{scenario_name}'."
        )
    elif route_comparison.get("rerouted"):
        reason_codes.append("SIMULATED_REROUTE")
        avoided = ", ".join(route_comparison.get("removed_segments", [])) or "affected segments"
        add_d = route_comparison.get("additional_distance_m")
        diff_txt = f" and adds {add_d:+.2f} m" if add_d is not None else ""
        explanations.append(
            f"The baseline route used {avoided}. The simulated {vehicle} route avoids "
            f"restricted segments{diff_txt}."
        )
    elif route_comparison.get("baseline_already_unreachable"):
        reason_codes.append("BASELINE_UNREACHABLE")
        explanations.append(
            f"Destination was already unreachable for {vehicle} under baseline conditions."
        )
    else:
        reason_codes.append("ROUTE_PRESERVED")
        explanations.append(
            f"The primary {vehicle} route remained intact under '{scenario_name}'."
        )

    if network_impact:
        iso_res = network_impact.get("newly_isolated_residential_ids", [])
        iso_fac = network_impact.get("newly_inaccessible_facility_ids", [])
        if iso_res or iso_fac:
            reason_codes.append("NEWLY_ISOLATED_DESTINATIONS")
            explanations.append(
                f"{len(iso_res)} previously reachable residential access point(s) and "
                f"{len(iso_fac)} essential facility/facilities became newly unreachable."
            )

    if handover and handover.get("handover_required"):
        if handover.get("status") == "handover_candidate_available":
            hp = handover["handover_candidate"]
            reason_codes.append("HANDOVER_CANDIDATE_IDENTIFIED")
            explanations.append(
                f"Handover candidate {hp['name']} ({hp['candidate_id']} at {hp['node_id']}, "
                f"{hp['verification_status']}) remains reachable with "
                f"{handover['remaining_network_distance_m']:.2f} m remaining mapped distance "
                "(access unverified; requires human field confirmation)."
            )
        else:
            reason_codes.append("NO_ELIGIBLE_HANDOVER")
            explanations.append(
                "No verified handover candidate with a connected remaining path is available."
            )

    return explanations, sorted(set(reason_codes))
