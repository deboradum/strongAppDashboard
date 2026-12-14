"""Core mathematical analytics: streaks, gaps, muscle exposure, PR detection, and leaderboards."""

from __future__ import annotations

import statistics
from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any

from config import (
    DEFAULT_EPLEY_MAX_REPS,
    DEFAULT_EPLEY_MIN_REPS,
    DEFAULT_PR_MIN_REPS,
    DEFAULT_SECONDARY_WEIGHT,
    MUSCLE_GROUPS,
    REP_RANGE_BUCKETS,
)
from data_loader import LoadedDataset
from exercise_mapping import get_exercise_spec


def epley_1rm(weight: float, reps: int) -> float:
    """Compute Epley estimated 1RM. For 1 rep, returns actual weight."""
    if weight <= 0 or reps <= 0:
        return 0.0
    if reps == 1:
        return float(weight)
    return float(weight) * (1.0 + float(reps) / 30.0)


def rep_range_bucket(reps: int) -> str | None:
    """Map repetition count to configured bucket label."""
    if reps <= 0:
        return None
    for label, lo, hi in REP_RANGE_BUCKETS:
        if hi is None:
            if reps >= lo:
                return label
        elif lo <= reps <= hi:
            return label
    return None


def compute_streaks_and_gaps(sessions: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute consecutive-day streaks, rest streaks, and inactivity gaps."""
    date_strs = sorted({s["date"] for s in sessions if s.get("has_valid_activity", True)})
    if not date_strs:
        return {
            "longest_streak": 0,
            "longest_streak_start": None,
            "longest_streak_end": None,
            "current_streak": 0,
            "current_streak_start": None,
            "last_training_date": None,
            "longest_gap_days": 0,
            "top_gaps": [],
            "gap_distribution": [],
        }

    dates = [date.fromisoformat(d) for d in date_strs]

    # Consecutive training streaks
    best_len = 1
    best_start = dates[0]
    best_end = dates[0]
    cur_len = 1
    cur_start = dates[0]

    for i in range(1, len(dates)):
        if (dates[i] - dates[i - 1]).days == 1:
            cur_len += 1
        else:
            if cur_len > best_len:
                best_len = cur_len
                best_start = cur_start
                best_end = dates[i - 1]
            cur_len = 1
            cur_start = dates[i]
    if cur_len > best_len:
        best_len = cur_len
        best_start = cur_start
        best_end = dates[-1]

    # Current streak as of dataset's last recorded date
    current_streak = cur_len
    current_streak_start = cur_start

    # Gaps between consecutive training dates (inactivity days = delta_days - 1; gap_days = delta_days)
    gaps: list[dict[str, Any]] = []
    gap_deltas: list[int] = []
    for i in range(1, len(dates)):
        delta = (dates[i] - dates[i - 1]).days
        rest_days = delta - 1
        gap_deltas.append(rest_days)
        if rest_days >= 7:
            gaps.append({
                "from_date": dates[i - 1].isoformat(),
                "to_date": dates[i].isoformat(),
                "days_between_sessions": delta,
                "inactive_days": rest_days,
            })

    gaps.sort(key=lambda g: (-g["inactive_days"], g["from_date"]))

    return {
        "longest_streak": best_len,
        "longest_streak_start": best_start.isoformat(),
        "longest_streak_end": best_end.isoformat(),
        "current_streak": current_streak,
        "current_streak_start": current_streak_start.isoformat(),
        "last_training_date": dates[-1].isoformat(),
        "longest_gap_days": gaps[0]["inactive_days"] if gaps else 0,
        "top_gaps": gaps[:15],
        "gap_rest_days_list": gap_deltas,
    }


def detect_all_prs(
    sessions: list[dict[str, Any]],
    pr_min_reps: int = DEFAULT_PR_MIN_REPS,
    epley_min_reps: int = DEFAULT_EPLEY_MIN_REPS,
    epley_max_reps: int = DEFAULT_EPLEY_MAX_REPS,
) -> dict[str, Any]:
    """Detect baseline-excluded PR events across weight, e1RM, volume, bodyweight reps, and duration."""
    # Group sets per (session_index, exercise) preserving chronological session order
    ordered_sessions = sorted(sessions, key=lambda s: s["id"])

    # Per-exercise best state: {ex: {metric: best_val}}
    baselines: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    best_vals: dict[str, dict[str, float]] = defaultdict(dict)
    events: list[dict[str, Any]] = []

    for sess in ordered_sessions:
        sess_by_ex: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in sess["rows"]:
            if r["modality"] in ("rating", "non_exercise"):
                continue
            sess_by_ex[r["exercise"]].append(r)

        for ex, ex_rows in sess_by_ex.items():
            spec = get_exercise_spec(ex)
            is_weighted_res = spec.modality == "weighted_resistance"
            is_weighted_bw = spec.modality == "weighted_bodyweight"
            is_bw = spec.modality == "bodyweight"
            is_timed_or_cardio = spec.modality in ("timed_hold", "cardio")

            candidates: dict[str, tuple[float, dict[str, Any]]] = {}

            # 1. Weight PR (positive weight, reps >= pr_min_reps)
            if is_weighted_res or is_weighted_bw:
                qual_w = [r for r in ex_rows if r["weight"] > 0 and r["reps"] >= pr_min_reps]
                if qual_w:
                    best_r = max(qual_w, key=lambda r: (r["weight"], r["reps"]))
                    candidates["weight"] = (
                        best_r["weight"],
                        {"weight": best_r["weight"], "reps": best_r["reps"], "added_load": is_weighted_bw},
                    )

            # 2. Estimated 1RM PR (weighted_resistance only, within Epley rep window)
            if is_weighted_res:
                qual_1rm = [
                    r for r in ex_rows
                    if r["weight"] > 0 and epley_min_reps <= r["reps"] <= epley_max_reps
                ]
                if qual_1rm:
                    best_r = max(qual_1rm, key=lambda r: (epley_1rm(r["weight"], r["reps"]), r["weight"]))
                    val_1rm = round(epley_1rm(best_r["weight"], best_r["reps"]), 2)
                    candidates["e1rm"] = (
                        val_1rm,
                        {"weight": best_r["weight"], "reps": best_r["reps"]},
                    )

                # 3. Session Volume PR
                vol_sets = [r for r in ex_rows if r["weight"] > 0 and r["reps"] > 0]
                if vol_sets:
                    sess_vol = round(sum(r["weight"] * r["reps"] for r in vol_sets), 2)
                    candidates["volume"] = (
                        sess_vol,
                        {"sets": len(vol_sets), "reps": sum(r["reps"] for r in vol_sets)},
                    )

            # 4. Bodyweight Max Reps PR
            if is_bw or is_weighted_bw:
                bw_sets = [r for r in ex_rows if r["weight"] == 0 and r["reps"] > 0]
                if bw_sets:
                    best_r = max(bw_sets, key=lambda r: r["reps"])
                    candidates["bw_reps"] = (float(best_r["reps"]), {"reps": best_r["reps"]})

            # 5. Duration PR (for timed holds and cardio)
            if is_timed_or_cardio:
                dur_sets = [r for r in ex_rows if r["seconds"] > 0]
                if dur_sets:
                    best_r = max(dur_sets, key=lambda r: r["seconds"])
                    candidates["duration"] = (float(best_r["seconds"]), {"seconds": best_r["seconds"]})

            for metric, (val, meta) in candidates.items():
                if metric not in best_vals[ex]:
                    # First recorded performance establishes baseline (not counted as a PR improvement event)
                    best_vals[ex][metric] = val
                    baselines[ex][metric] = {
                        "date": sess["date"],
                        "session_id": sess["id"],
                        "value": val,
                        "meta": meta,
                    }
                elif val > best_vals[ex][metric]:
                    prev = best_vals[ex][metric]
                    abs_imp = round(val - prev, 2)
                    pct_imp = round(((val - prev) / prev) * 100.0, 2) if prev > 0 else 0.0
                    best_vals[ex][metric] = val
                    events.append({
                        "date": sess["date"],
                        "session_id": sess["id"],
                        "year": sess["year"],
                        "month": sess["month"],
                        "exercise": ex,
                        "metric": metric,
                        "prev_best": prev,
                        "new_best": val,
                        "abs_improvement": abs_imp,
                        "pct_improvement": pct_imp,
                        "meta": meta,
                    })

    return {
        "events": events,
        "baselines": dict(baselines),
        "current_bests": dict(best_vals),
    }


def compute_muscle_metrics(
    sessions: list[dict[str, Any]],
    secondary_weight: float = DEFAULT_SECONDARY_WEIGHT,
) -> dict[str, Any]:
    """Compute direct sets, secondary exposure, frequency, spacing, and balances."""
    direct_sets: dict[str, float] = {m: 0.0 for m in MUSCLE_GROUPS}
    secondary_exposure: dict[str, float] = {m: 0.0 for m in MUSCLE_GROUPS}
    muscle_dates: dict[str, set[str]] = {m: set() for m in MUSCLE_GROUPS}
    pattern_sets: dict[str, int] = defaultdict(int)

    for sess in sessions:
        for r in sess["rows"]:
            if not r.get("is_qualifying_resistance"):
                continue
            spec = get_exercise_spec(r["exercise"])
            pattern_sets[spec.movement_pattern] += 1
            for m, share in spec.primary.items():
                direct_sets[m] = direct_sets.get(m, 0.0) + share
                if share > 0:
                    muscle_dates[m].add(sess["date"])
            for m, share in spec.secondary.items():
                secondary_exposure[m] = secondary_exposure.get(m, 0.0) + share * secondary_weight

    # Recovery spacing (intervals between distinct dates directly training each muscle)
    last_date_str = max((s["date"] for s in sessions if s.get("has_valid_activity")), default=None)
    last_dt = date.fromisoformat(last_date_str) if last_date_str else None

    spacing: dict[str, dict[str, Any]] = {}
    for m in MUSCLE_GROUPS:
        ds = sorted(date.fromisoformat(d) for d in muscle_dates[m])
        intervals = [(ds[i] - ds[i - 1]).days for i in range(1, len(ds))]
        consecutive = sum(1 for gap in intervals if gap == 1)
        days_since = (last_dt - ds[-1]).days if (ds and last_dt) else None
        spacing[m] = {
            "training_days": len(ds),
            "median_interval_days": round(statistics.median(intervals), 1) if intervals else None,
            "mean_interval_days": round(statistics.mean(intervals), 1) if intervals else None,
            "consecutive_day_repeats": consecutive,
            "days_since_last": days_since,
            "last_trained_date": ds[-1].isoformat() if ds else None,
        }

    total_direct = sum(direct_sets.values())
    balances = {
        "chest_vs_back": {
            "a_label": "Chest",
            "b_label": "Back (Lats + Upper/Mid + Lower)",
            "a_sets": round(direct_sets["Chest"], 1),
            "b_sets": round(direct_sets["Lats"] + direct_sets["Upper/Mid Back"] + direct_sets["Lower Back"], 1),
        },
        "biceps_vs_triceps": {
            "a_label": "Biceps",
            "b_label": "Triceps",
            "a_sets": round(direct_sets["Biceps"], 1),
            "b_sets": round(direct_sets["Triceps"], 1),
        },
        "quads_vs_hamstrings": {
            "a_label": "Quads",
            "b_label": "Hamstrings",
            "a_sets": round(direct_sets["Quads"], 1),
            "b_sets": round(direct_sets["Hamstrings"], 1),
        },
        "push_vs_pull": {
            "a_label": "Push Movements",
            "b_label": "Pull Movements",
            "a_sets": pattern_sets["push"],
            "b_sets": pattern_sets["pull"],
        },
    }

    return {
        "direct_sets": {k: round(v, 2) for k, v in direct_sets.items()},
        "secondary_exposure": {k: round(v, 2) for k, v in secondary_exposure.items()},
        "total_direct_sets": round(total_direct, 2),
        "spacing": spacing,
        "balances": balances,
        "pattern_sets": dict(pattern_sets),
    }


def build_exercise_summaries(
    sessions: list[dict[str, Any]],
    pr_result: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """Build per-exercise summaries, progressions, and improvements."""
    by_ex_sessions: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for sess in sorted(sessions, key=lambda s: s["id"]):
        ex_rows: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in sess["rows"]:
            if r["modality"] in ("rating", "non_exercise"):
                continue
            ex_rows[r["exercise"]].append(r)
        for ex, rows in ex_rows.items():
            qual_res = [r for r in rows if r["is_qualifying_resistance"]]
            qual_w = [r for r in qual_res if r["weight"] > 0]
            qual_1rm = [r for r in qual_w if 1 <= r["reps"] <= DEFAULT_EPLEY_MAX_REPS]
            max_w = max((r["weight"] for r in qual_w), default=0.0)
            max_1rm = max((epley_1rm(r["weight"], r["reps"]) for r in qual_1rm), default=0.0)
            max_reps = max((r["reps"] for r in qual_res), default=0)
            best_set_vol = max((r["weight"] * r["reps"] for r in qual_w), default=0.0)
            sess_vol = sum(r["weight"] * r["reps"] for r in qual_w)
            max_sec = max((r["seconds"] for r in rows), default=0.0)
            by_ex_sessions[ex].append({
                "session_id": sess["id"],
                "date": sess["date"],
                "year": sess["year"],
                "sets": len(qual_res) or len(rows),
                "reps": sum(r["reps"] for r in qual_res),
                "max_weight": round(max_w, 2),
                "max_e1rm": round(max_1rm, 2),
                "max_reps": max_reps,
                "best_set_volume": round(best_set_vol, 2),
                "session_volume": round(sess_vol, 2),
                "max_seconds": round(max_sec, 1),
            })

    pr_events_by_ex: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for ev in pr_result["events"]:
        pr_events_by_ex[ev["exercise"]].append(ev)

    summaries: dict[str, dict[str, Any]] = {}
    for ex, s_list in by_ex_sessions.items():
        spec = get_exercise_spec(ex)
        evs = pr_events_by_ex.get(ex, [])
        first_date = s_list[0]["date"]
        last_date = s_list[-1]["date"]
        span_days = (date.fromisoformat(last_date) - date.fromisoformat(first_date)).days

        # Improvement calculation (compare median of first 3 sessions vs median of last 3 sessions when >= 6 sessions)
        metric_key = "max_e1rm" if spec.modality == "weighted_resistance" else (
            "max_weight" if spec.modality == "weighted_bodyweight" else (
                "max_reps" if spec.modality == "bodyweight" else "max_seconds"
            )
        )
        series_vals = [x[metric_key] for x in s_list if x[metric_key] > 0]
        abs_gain = None
        pct_gain = None
        if len(series_vals) >= 6 and span_days >= 30:
            early = statistics.median(series_vals[:3])
            recent = statistics.median(series_vals[-3:])
            if early > 0:
                abs_gain = round(recent - early, 2)
                pct_gain = round(((recent - early) / early) * 100.0, 1)

        summaries[ex] = {
            "exercise": ex,
            "modality": spec.modality,
            "movement_pattern": spec.movement_pattern,
            "equipment": spec.equipment,
            "primary": spec.primary,
            "secondary": spec.secondary,
            "unclassified": spec.unclassified,
            "notes": spec.notes,
            "sessions": len(s_list),
            "total_sets": sum(x["sets"] for x in s_list),
            "total_reps": sum(x["reps"] for x in s_list),
            "first_date": first_date,
            "last_date": last_date,
            "span_days": span_days,
            "highest_weight": max((x["max_weight"] for x in s_list), default=0.0),
            "highest_e1rm": max((x["max_e1rm"] for x in s_list), default=0.0),
            "max_reps": max((x["max_reps"] for x in s_list), default=0),
            "max_session_volume": max((x["session_volume"] for x in s_list), default=0.0),
            "max_seconds": max((x["max_seconds"] for x in s_list), default=0.0),
            "pr_count": len(evs),
            "last_pr_date": evs[-1]["date"] if evs else None,
            "abs_gain_median3": abs_gain,
            "pct_gain_median3": pct_gain,
            "gain_metric": metric_key,
        }

    return summaries


def run_full_analytics(dataset: LoadedDataset) -> dict[str, Any]:
    """Compute canonical all-time analytics bundle from a LoadedDataset."""
    sessions = dataset.sessions
    streaks_gaps = compute_streaks_and_gaps(sessions)
    prs = detect_all_prs(sessions)
    muscles = compute_muscle_metrics(sessions)
    exercises = build_exercise_summaries(sessions, prs)
    return {
        "streaks_gaps": streaks_gaps,
        "prs": prs,
        "muscles": muscles,
        "exercises": exercises,
    }
