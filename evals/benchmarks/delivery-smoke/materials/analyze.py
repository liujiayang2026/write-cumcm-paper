#!/usr/bin/env python3
"""Deterministic analysis fixture for the formal-delivery smoke benchmark."""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path


def read_rows(path: Path, required: tuple[str, ...], id_field: str) -> list[dict[str, float | str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != required:
            raise ValueError(f"{path.name} headers must be {required}")
        rows: list[dict[str, float | str]] = []
        seen: set[str] = set()
        for raw in reader:
            identifier = (raw[id_field] or "").strip()
            if not identifier or identifier in seen:
                raise ValueError(f"invalid or duplicate {id_field}: {identifier!r}")
            seen.add(identifier)
            row: dict[str, float | str] = {id_field: identifier}
            for key in required[1:]:
                row[key] = float(raw[key])
            rows.append(row)
    if not rows:
        raise ValueError(f"{path.name} has no data rows")
    return rows


def rounded(value: float) -> float:
    return round(value, 6)


def weighted_distances(
    demand_rows: list[dict[str, float | str]],
    candidate_rows: list[dict[str, float | str]],
) -> dict[str, float]:
    distances: dict[str, float] = {}
    for candidate in candidate_rows:
        total = sum(
            float(row["demand"])
            * math.hypot(
                float(row["x"]) - float(candidate["x"]),
                float(row["y"]) - float(candidate["y"]),
            )
            for row in demand_rows
        )
        distances[str(candidate["candidate"])] = rounded(total)
    return distances


def selected_candidate(distances: dict[str, float]) -> str:
    return min(distances, key=lambda name: (distances[name], name))


def calculate(
    demand_rows: list[dict[str, float | str]],
    candidate_rows: list[dict[str, float | str]],
) -> tuple[dict[str, object], dict[str, object]]:
    if any(float(row["demand"]) <= 0 for row in demand_rows):
        raise ValueError("all demand values must be positive")

    total_demand = sum(float(row["demand"]) for row in demand_rows)
    centroid = {
        "x": rounded(
            sum(float(row["x"]) * float(row["demand"]) for row in demand_rows)
            / total_demand
        ),
        "y": rounded(
            sum(float(row["y"]) * float(row["demand"]) for row in demand_rows)
            / total_demand
        ),
    }
    baseline_distances = weighted_distances(demand_rows, candidate_rows)
    baseline_selected = selected_candidate(baseline_distances)
    ordered_totals = sorted(baseline_distances.values())

    scenarios: list[dict[str, object]] = []
    for changed_point in demand_rows:
        perturbed = [dict(row) for row in demand_rows]
        for row in perturbed:
            if row["point"] == changed_point["point"]:
                row["demand"] = float(row["demand"]) * 1.10
        distances = weighted_distances(perturbed, candidate_rows)
        selected = selected_candidate(distances)
        scenarios.append(
            {
                "increased_point": changed_point["point"],
                "weighted_distances": distances,
                "selected_candidate": selected,
                "changed_from_baseline": selected != baseline_selected,
            }
        )

    stable_count = sum(
        not bool(scenario["changed_from_baseline"]) for scenario in scenarios
    )
    results: dict[str, object] = {
        "schema_version": 1,
        "method": "demand-weighted-euclidean-distance",
        "total_demand": rounded(total_demand),
        "weighted_centroid": centroid,
        "baseline": {
            "weighted_distances": baseline_distances,
            "selected_candidate": baseline_selected,
            "margin_to_second": rounded(ordered_totals[1] - ordered_totals[0]),
        },
        "sensitivity": {
            "rule": "increase each demand point by 10 percent one at a time",
            "scenarios": scenarios,
            "stable_scenarios": stable_count,
            "scenario_count": len(scenarios),
            "stability_rate": rounded(stable_count / len(scenarios)),
        },
    }

    xs = [float(row["x"]) for row in demand_rows]
    ys = [float(row["y"]) for row in demand_rows]
    validation: dict[str, object] = {
        "schema_version": 1,
        "checks": {
            "positive_demands": all(float(row["demand"]) > 0 for row in demand_rows),
            "centroid_inside_demand_bounds": (
                min(xs) <= float(centroid["x"]) <= max(xs)
                and min(ys) <= float(centroid["y"]) <= max(ys)
            ),
            "baseline_argmin_matches": (
                baseline_selected == selected_candidate(baseline_distances)
            ),
            "all_one_at_a_time_scenarios_present": (
                len(scenarios) == len(demand_rows)
                and {scenario["increased_point"] for scenario in scenarios}
                == {row["point"] for row in demand_rows}
            ),
        },
    }
    return results, validation


def write_json(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demand", required=True, type=Path)
    parser.add_argument("--candidates", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--validation-output", required=True, type=Path)
    args = parser.parse_args()

    demand_rows = read_rows(
        args.demand, ("point", "x", "y", "demand"), "point"
    )
    candidate_rows = read_rows(
        args.candidates, ("candidate", "x", "y"), "candidate"
    )
    results, validation = calculate(demand_rows, candidate_rows)
    write_json(args.output, results)
    write_json(args.validation_output, validation)
    print("DELIVERY_SMOKE_ANALYSIS_OK")
    print(f"RESULTS={args.output}")
    print(f"VALIDATION={args.validation_output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
