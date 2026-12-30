"""Command-line demonstration for Phase 7 infrastructure analysis."""

from __future__ import annotations

import argparse
import json

from .constants import VehicleCategory
from .exceptions import RoutingError
from .infrastructure import InfrastructureEngine


def _show_rankings(engine: InfrastructureEngine, args: argparse.Namespace) -> None:
    report = engine.analyse_village(
        origin_node_id=args.origin,
        vehicle=args.vehicle,
        scenario=args.scenario,
        top=args.top,
    )
    print(f"Village: {report.village_id} • Vehicle: {report.vehicle} • Scenario: {report.scenario}")
    print(f"Summary: {json.dumps(report.summary, sort_keys=True)}")
    print("Top road priorities (decision support; not maintenance orders):")
    for item in report.priority_roads:
        failure = item.failure_result
        print(
            f"  {item.rank}. {item.segment_id} {item.road_name} — "
            f"{item.category} ({item.priority_score:.2f}/100); "
            f"residential access loss={len(item.affected_residential_ids)}, "
            f"facility access loss={len(item.affected_facility_ids)}, "
            f"mean detour={failure.average_additional_distance_m}"
        )
        print(f"     {item.explanation}")
    if report.critical_junctions:
        print("Critical junctions:")
        for junction in report.critical_junctions:
            print(
                f"  {junction.node_id} {junction.junction_name}: "
                f"{len(junction.affected_residential_ids)} residential and "
                f"{len(junction.affected_facility_ids)} facility destination(s) affected"
            )
    else:
        print("Critical junctions: none detected.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Explainable, synthetic-pilot road failure and restoration analysis. "
            "Results support inspection review and do not prescribe repairs."
        )
    )
    parser.add_argument("--top", type=int, default=5, help="Number of priority roads to display.")
    parser.add_argument(
        "--vehicle",
        choices=[item.value for item in VehicleCategory],
        default=VehicleCategory.AMBULANCE.value,
    )
    parser.add_argument("--scenario", default="normal", help="Scenario JSON stem.")
    parser.add_argument("--origin", default="N-001", help="Analysis origin node ID.")
    parser.add_argument("--road", help="Show a selected physical road failure analysis.")
    parser.add_argument(
        "--restore",
        help="Simulate restoring this scenario-restricted road.",
    )
    parser.add_argument(
        "--compare-vehicles",
        action="store_true",
        help="Compare the four configured vehicle categories.",
    )
    parser.add_argument(
        "--export",
        action="store_true",
        help="Write Phase 7 JSON and GeoJSON exports.",
    )
    parser.add_argument(
        "--objective",
        choices=["residential", "facilities", "destinations", "detour"],
        default="destinations",
        help="Objective for ranking road restoration actions.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.top < 1:
        parser.error("--top must be at least one.")
    try:
        engine = InfrastructureEngine.from_dataset()
        restoration = (
            engine.simulate_road_restoration(
                args.restore,
                origin_node_id=args.origin,
                vehicle=args.vehicle,
                scenario=args.scenario,
            )
            if args.restore
            else None
        )
        _show_rankings(engine, args)
        if args.road:
            result = engine.analyse_segment_failure(
                args.road,
                origin_node_id=args.origin,
                vehicle=args.vehicle,
                scenario=args.scenario,
            )
            print("Selected road failure:")
            print(json.dumps(result.model_dump(mode="json"), indent=2))
        if restoration is not None:
            print("What-if restoration (simulation only):")
            print(json.dumps(restoration.model_dump(mode="json"), indent=2))
        elif args.scenario != "normal":
            candidates = engine.rank_restoration_candidates(
                origin_node_id=args.origin,
                vehicle=args.vehicle,
                scenario=args.scenario,
                objective=args.objective,
            )
            if candidates:
                print(f"Restoration candidates ranked for {args.objective}:")
                for result in candidates[: args.top]:
                    print(
                        f"  {result.segment_id} {result.road_name}: "
                        f"+{len(result.newly_reconnected_residential_ids)} residential, "
                        f"+{len(result.newly_reconnected_facility_ids)} facilities; "
                        f"{result.explanation}"
                    )
            else:
                print(
                    f"No temporarily restricted eligible roads are available for restoration "
                    f"in scenario '{args.scenario}'. No benefit is inferred."
                )
        if args.compare_vehicles:
            comparison = engine.compare_vehicle_criticality(
                origin_node_id=args.origin,
                scenario=args.scenario,
                top=args.top,
            )
            for vehicle, result in comparison["vehicles"].items():
                print(
                    f"{vehicle}: critical road IDs="
                    f"{','.join(result['critical_segment_ids']) or 'none'}"
                )
        if args.export:
            print("Exported files:")
            for name, path in engine.export_geojson(
                origin_node_id=args.origin,
                vehicle=args.vehicle,
                scenario=args.scenario,
                top=args.top,
            ).items():
                print(f"  {name}: {path}")
        return 0
    except RoutingError as exc:
        parser.error(exc.message)


if __name__ == "__main__":
    raise SystemExit(main())
