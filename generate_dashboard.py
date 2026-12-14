#!/usr/bin/env python3
"""Generate a self-contained interactive Strong training analytics HTML dashboard."""

from __future__ import annotations

import argparse
from pathlib import Path

from analytics import run_full_analytics
from config import (
    DEFAULT_MAX_VALID_DURATION_MIN,
    DEFAULT_MIN_VALID_DURATION_MIN,
    DEFAULT_WEIGHT_UNIT,
)
from data_loader import load_strong_csv
from exercise_mapping import load_custom_mappings
from html_builder import build_dashboard_html
from insights import generate_insights


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build an offline, interactive HTML training analytics dashboard from any Strong CSV export."
    )
    parser.add_argument(
        "--input",
        "-i",
        default="strong.csv",
        help="Path to Strong CSV export (default: strong.csv)",
    )
    parser.add_argument(
        "--output",
        "-o",
        default="dashboard.html",
        help="Output HTML file path (default: dashboard.html)",
    )
    parser.add_argument(
        "--mapping-file",
        default=None,
        help="Optional JSON file overriding or adding custom exercise-to-muscle mappings",
    )
    parser.add_argument(
        "--title",
        default="Strong Analytics",
        help="Dashboard title shown in browser tab and sidebar (default: Strong Analytics)",
    )
    parser.add_argument(
        "--max-duration-minutes",
        type=float,
        default=DEFAULT_MAX_VALID_DURATION_MIN,
        help=f"Maximum valid workout duration in minutes (default: {DEFAULT_MAX_VALID_DURATION_MIN})",
    )
    parser.add_argument(
        "--min-duration-minutes",
        type=float,
        default=DEFAULT_MIN_VALID_DURATION_MIN,
        help=f"Minimum valid workout duration in minutes (default: {DEFAULT_MIN_VALID_DURATION_MIN})",
    )
    parser.add_argument(
        "--weight-unit",
        choices=["kg", "lbs"],
        default=None,
        help=f"Display weight unit label without converting logged numbers (auto-detected or defaults to {DEFAULT_WEIGHT_UNIT})",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.mapping_file:
        loaded = load_custom_mappings(args.mapping_file)
        print(f"Loaded {loaded} custom exercise mapping(s) from {args.mapping_file}")

    dataset = load_strong_csv(
        args.input,
        min_valid_duration_min=args.min_duration_minutes,
        max_valid_duration_min=args.max_duration_minutes,
    )
    unit = args.weight_unit or dataset.audit.get("detected_weight_unit") or DEFAULT_WEIGHT_UNIT
    analytics_bundle = run_full_analytics(dataset)
    insights = generate_insights(dataset, analytics_bundle)
    out_path = build_dashboard_html(
        dataset,
        insights,
        args.output,
        weight_unit=unit,
        title=args.title,
    )
    size_mb = Path(out_path).stat().st_size / (1024 * 1024)
    print(
        f"Generated {out_path} ({size_mb:.2f} MB) | "
        f"{dataset.audit['sessions_loaded']} sessions, "
        f"{dataset.raw_row_count:,} CSV rows, "
        f"{len(insights)} insights."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
