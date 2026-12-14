"""CSV loading, validation, duration parsing, and session reconstruction."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from config import (
    DEFAULT_MAX_VALID_DURATION_MIN,
    DEFAULT_MIN_VALID_DURATION_MIN,
    DURATION_OVERRIDE_SESSIONS,
)
from exercise_mapping import classify_workout_name, get_exercise_spec


_DURATION_TOKEN_RE = re.compile(r"^\s*(?:(\d+)\s*h)?\s*(?:(\d+)\s*m)?\s*(?:(\d+)\s*s)?\s*$")
_DURATION_COLON_RE = re.compile(r"^\s*(\d+):(\d{1,2})(?::(\d{1,2}))?\s*$")


def parse_duration_seconds(raw: str) -> int | None:
    """Parse Strong duration strings like '1h 11m', '43m', '11s', '1:11:00', or raw seconds."""
    if raw is None:
        return None
    s = raw.strip().lower()
    if not s:
        return None
    m = _DURATION_TOKEN_RE.match(s)
    if m and any(m.groups()):
        hours = int(m.group(1) or 0)
        minutes = int(m.group(2) or 0)
        seconds = int(m.group(3) or 0)
        return hours * 3600 + minutes * 60 + seconds
    mc = _DURATION_COLON_RE.match(s)
    if mc:
        a, b, c = int(mc.group(1)), int(mc.group(2)), mc.group(3)
        if c is not None:
            return a * 3600 + b * 60 + int(c)
        return a * 60 + b
    if s.isdigit():
        return int(s)
    return None


def _parse_timestamp(raw: str) -> tuple[datetime, str]:
    """Parse common Strong export date formats into (datetime, canonical YYYY-MM-DD HH:MM:SS)."""
    s = raw.strip()
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%d",
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y %H:%M",
        "%m/%d/%Y %H:%M:%S",
        "%m/%d/%Y %H:%M",
    ):
        try:
            dt = datetime.strptime(s, fmt)
            return dt, dt.strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
    raise ValueError(f"Unrecognized timestamp format in Date column: {raw!r}")


def _to_float(val: str) -> float:
    if val is None:
        return 0.0
    s = val.strip()
    if not s:
        return 0.0
    return float(s.replace(",", "."))


def _to_int(val: str) -> int:
    if val is None:
        return 0
    s = val.strip()
    if not s:
        return 0
    try:
        return int(float(s.replace(",", ".")))
    except ValueError:
        return 0


def _detect_delimiter(sample_line: str) -> str:
    """Detect CSV delimiter (comma, semicolon, or tab) from header line."""
    for delim in (",", ";", "\t"):
        if delim in sample_line and sample_line.count(delim) >= 3:
            return delim
    return ","


@dataclass
class LoadedDataset:
    raw_row_count: int
    sessions: list[dict[str, Any]]
    sets: list[dict[str, Any]]
    ratings: list[dict[str, Any]]
    audit: dict[str, Any] = field(default_factory=dict)


def load_strong_csv(
    csv_path: str | Path,
    min_valid_duration_min: float = DEFAULT_MIN_VALID_DURATION_MIN,
    max_valid_duration_min: float = DEFAULT_MAX_VALID_DURATION_MIN,
) -> LoadedDataset:
    """Load any Strong CSV export, reconstruct sessions, classify exercises/workouts, and build audit."""
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"CSV file not found: {path}")

    with path.open(newline="", encoding="utf-8-sig") as f:
        header_line = f.readline()
        delim = _detect_delimiter(header_line)
        f.seek(0)
        reader = csv.DictReader(f, delimiter=delim)
        fieldnames = reader.fieldnames or []
        col_lookup = {c.strip(): c for c in fieldnames}

        # Resolve column aliases across Strong export versions
        date_col = col_lookup.get("Date")
        wn_col = col_lookup.get("Workout Name")
        ex_col = col_lookup.get("Exercise Name")
        if not (date_col and wn_col and ex_col):
            raise ValueError(
                f"CSV missing required Strong columns ('Date', 'Workout Name', 'Exercise Name'). Found: {fieldnames}"
            )

        dur_col = col_lookup.get("Duration") or col_lookup.get("Workout Duration")
        set_col = col_lookup.get("Set Order")
        weight_col = col_lookup.get("Weight") or col_lookup.get("Weight (kg)") or col_lookup.get("Weight (lbs)")
        unit_col = col_lookup.get("Weight Unit")
        reps_col = col_lookup.get("Reps")
        dist_col = col_lookup.get("Distance")
        sec_col = col_lookup.get("Seconds")
        notes_col = col_lookup.get("Notes")
        wnotes_col = col_lookup.get("Workout Notes")
        rpe_col = col_lookup.get("RPE")

        detected_unit = None
        if "Weight (lbs)" in col_lookup:
            detected_unit = "lbs"
        elif "Weight (kg)" in col_lookup:
            detected_unit = "kg"

        raw_rows = list(reader)

    if not raw_rows:
        raise ValueError(f"CSV file contains 0 data rows: {path}")

    sessions_by_ts: dict[str, dict[str, Any]] = {}
    session_order: list[str] = []

    duplicate_tracker: dict[tuple[str, ...], list[int]] = {}
    trimmed_workout_names: set[str] = set()
    trimmed_exercise_names: set[str] = set()
    rpe_non_empty = 0
    zero_rep_weighted_rows: list[dict[str, Any]] = []
    zero_measurement_rows: list[dict[str, Any]] = []
    zero_weight_resistance_count = 0
    unparseable_durations: list[dict[str, Any]] = []

    all_sets: list[dict[str, Any]] = []
    all_ratings: list[dict[str, Any]] = []

    for idx, row in enumerate(raw_rows, start=1):
        raw_ts = (row.get(date_col) or "").strip()
        if not raw_ts:
            continue
        dt, ts = _parse_timestamp(raw_ts)
        raw_wn = row.get(wn_col) or "Workout"
        wn = raw_wn.strip() or "Workout"
        if raw_wn != wn:
            trimmed_workout_names.add(raw_wn)

        raw_ex = row.get(ex_col) or ""
        ex = raw_ex.strip()
        if not ex:
            continue
        if raw_ex != ex:
            trimmed_exercise_names.add(raw_ex)

        # Strong exports occasionally include 'Rest Timer' metadata rows
        set_raw = (row.get(set_col) or "").strip() if set_col else ""
        if set_raw.lower() in ("rest timer", "note"):
            continue

        if unit_col and not detected_unit:
            uval = (row.get(unit_col) or "").strip().lower()
            if uval in ("kg", "lbs"):
                detected_unit = uval

        dur_raw = (row.get(dur_col) or "").strip() if dur_col else ""
        dur_sec = parse_duration_seconds(dur_raw) if dur_raw else 0
        if dur_raw and dur_sec is None:
            unparseable_durations.append({"row": idx, "date": ts, "duration": dur_raw})
            dur_sec = 0
        dur_sec = dur_sec or 0

        if rpe_col and (row.get(rpe_col) or "").strip():
            rpe_non_empty += 1

        row_sig = tuple((row.get(c) or "") for c in fieldnames)
        duplicate_tracker.setdefault(row_sig, []).append(idx)

        if ts not in sessions_by_ts:
            dur_min = dur_sec / 60.0
            has_dur = bool(dur_raw)
            is_valid_dur = has_dur and (min_valid_duration_min <= dur_min <= max_valid_duration_min)
            if ts in DURATION_OVERRIDE_SESSIONS:
                is_valid_dur = DURATION_OVERRIDE_SESSIONS[ts]

            sessions_by_ts[ts] = {
                "id": ts,
                "date": ts[:10],
                "time": ts[11:16],
                "year": dt.year,
                "month": ts[:7],
                "weekday": dt.weekday(),  # 0=Mon..6=Sun
                "hour": dt.hour,
                "workout_name": wn,
                "raw_workout_name": raw_wn,
                "duration_raw": dur_raw or "0s",
                "duration_sec": dur_sec,
                "duration_min": round(dur_min, 2),
                "duration_valid": is_valid_dur,
                "duration_flag": (
                    "ok"
                    if is_valid_dur
                    else ("too_long" if dur_min > max_valid_duration_min else "too_short")
                ),
                "rating": None,
                "workout_notes": [],
                "rows": [],
            }
            session_order.append(ts)

        sess = sessions_by_ts[ts]
        wnote = (row.get(wnotes_col) or "").strip() if wnotes_col else ""
        if wnote and wnote not in sess["workout_notes"]:
            sess["workout_notes"].append(wnote)

        weight = _to_float(row.get(weight_col) or "") if weight_col else 0.0
        reps = _to_int(row.get(reps_col) or "") if reps_col else 0
        distance = _to_float(row.get(dist_col) or "") if dist_col else 0.0
        seconds = _to_float(row.get(sec_col) or "") if sec_col else 0.0
        set_order = _to_int(set_raw)
        if set_order == 0 and set_raw:
            # Preserve sequential counter for 'W' (warmup), 'D' (drop), 'F' (failure)
            set_order = len(sess["rows"]) + 1
        note = (row.get(notes_col) or "").strip() if notes_col else ""
        if set_raw.upper() in ("W", "D", "F"):
            tag = {"W": "Warmup", "D": "Dropset", "F": "Failure"}[set_raw.upper()]
            note = f"[{tag}] {note}".strip() if note else f"[{tag}]"

        spec = get_exercise_spec(ex)

        if spec.modality == "rating":
            rating_entry = {
                "row": idx,
                "session_id": ts,
                "date": ts[:10],
                "year": sess["year"],
                "month": ts[:7],
                "weekday": sess["weekday"],
                "rating": reps,
            }
            sess["rating"] = reps
            all_ratings.append(rating_entry)
            continue

        if spec.modality == "non_exercise":
            sess["rows"].append({
                "row": idx,
                "session_id": ts,
                "date": ts[:10],
                "year": sess["year"],
                "month": ts[:7],
                "weekday": sess["weekday"],
                "exercise": ex,
                "set_order": set_order,
                "weight": weight,
                "reps": reps,
                "distance": distance,
                "seconds": seconds,
                "note": note,
                "modality": spec.modality,
                "movement_pattern": spec.movement_pattern,
                "equipment": spec.equipment,
                "is_unilateral": spec.is_unilateral,
                "is_qualifying_resistance": False,
                "is_qualifying_timed": False,
                "is_qualifying_cardio": False,
                "is_qualifying_set": False,
                "tonnage": 0.0,
            })
            continue

        # Identify suspicious zero measurements
        if weight == 0 and reps == 0 and distance == 0 and seconds == 0:
            zero_measurement_rows.append({
                "row": idx,
                "date": ts,
                "workout_name": wn,
                "exercise": ex,
                "set_order": set_order,
            })

        if weight > 0 and reps == 0 and seconds == 0 and not spec.duration_in_reps:
            zero_rep_weighted_rows.append({
                "row": idx,
                "date": ts,
                "workout_name": wn,
                "exercise": ex,
                "set_order": set_order,
                "weight": weight,
                "reps": reps,
            })

        is_resistance = spec.modality in ("weighted_resistance", "weighted_bodyweight", "bodyweight")
        is_timed = spec.modality == "timed_hold"
        is_cardio = spec.modality == "cardio"

        # Effective hold seconds for timed_hold exercises
        hold_seconds = float(reps) if (is_timed and spec.duration_in_reps and seconds == 0) else seconds
        effective_reps = 0 if (is_timed and spec.duration_in_reps) else reps

        # Qualifying set definition:
        # Resistance set counts if reps > 0; timed/cardio set counts as timed/cardio set if seconds > 0 or reps > 0 or distance > 0
        is_qualifying_resistance = is_resistance and effective_reps > 0
        is_qualifying_timed = is_timed and (hold_seconds > 0 or weight > 0)
        is_qualifying_cardio = is_cardio and (seconds > 0 or distance > 0 or reps > 0)

        if is_resistance and weight == 0 and is_qualifying_resistance:
            zero_weight_resistance_count += 1

        # Tonnage = weight * reps strictly for positive weight and positive reps on resistance exercises
        tonnage = (weight * effective_reps) if (is_resistance and weight > 0 and effective_reps > 0) else 0.0

        set_rec = {
            "row": idx,
            "session_id": ts,
            "date": ts[:10],
            "year": sess["year"],
            "month": ts[:7],
            "weekday": sess["weekday"],
            "exercise": ex,
            "set_order": set_order,
            "weight": weight,
            "reps": effective_reps,
            "raw_reps": reps,
            "distance": distance,
            "seconds": hold_seconds if is_timed else seconds,
            "note": note,
            "modality": spec.modality,
            "movement_pattern": spec.movement_pattern,
            "equipment": spec.equipment,
            "is_unilateral": spec.is_unilateral,
            "is_qualifying_resistance": is_qualifying_resistance,
            "is_qualifying_timed": is_qualifying_timed,
            "is_qualifying_cardio": is_qualifying_cardio,
            "is_qualifying_set": is_qualifying_resistance or is_qualifying_timed or is_qualifying_cardio,
            "tonnage": tonnage,
        }
        sess["rows"].append(set_rec)
        all_sets.append(set_rec)

    # Second pass on sessions: sort chronologically, categorize workouts, compute muscle emphasis
    sessions: list[dict[str, Any]] = []
    for ts in sorted(session_order):
        sess = sessions_by_ts[ts]
        cat, style = classify_workout_name(sess["workout_name"], sess["rows"])
        sess["category"] = cat
        sess["style"] = style

        res_sets = [r for r in sess["rows"] if r["is_qualifying_resistance"]]
        timed_sets = [r for r in sess["rows"] if r.get("is_qualifying_timed")]
        cardio_sets = [r for r in sess["rows"] if r.get("is_qualifying_cardio")]
        exercises_seen: list[str] = []
        for r in sess["rows"]:
            if r["modality"] != "non_exercise" and r["exercise"] not in exercises_seen:
                exercises_seen.append(r["exercise"])

        muscle_scores: dict[str, float] = {}
        for r in res_sets:
            spec = get_exercise_spec(r["exercise"])
            for m, w in spec.primary.items():
                muscle_scores[m] = muscle_scores.get(m, 0.0) + w
        sorted_muscles = sorted(
            [(m, round(v, 2)) for m, v in muscle_scores.items() if m != "Other / Unclassified"],
            key=lambda x: (-x[1], x[0]),
        )
        if not sorted_muscles and timed_sets:
            for r in timed_sets:
                spec = get_exercise_spec(r["exercise"])
                for m, w in spec.primary.items():
                    if m != "Other / Unclassified":
                        muscle_scores[m] = muscle_scores.get(m, 0.0) + w
            sorted_muscles = sorted([(m, round(v, 2)) for m, v in muscle_scores.items()], key=lambda x: (-x[1], x[0]))

        sess["exercise_count"] = len(exercises_seen)
        sess["exercises"] = exercises_seen
        sess["resistance_sets"] = len(res_sets)
        sess["timed_sets"] = len(timed_sets)
        sess["cardio_sets"] = len(cardio_sets)
        sess["total_sets"] = len(res_sets) + len(timed_sets) + len(cardio_sets)
        sess["total_reps"] = sum(r["reps"] for r in res_sets)
        sess["tonnage"] = round(sum(r["tonnage"] for r in res_sets), 2)
        sess["primary_muscles"] = [m for m, _ in sorted_muscles[:3]]
        sess["muscle_breakdown"] = dict(sorted_muscles)
        sess["has_valid_activity"] = sess["total_sets"] > 0
        sessions.append(sess)

    # Audit summary (resolve column positions safely for duplicates)
    def _sig_val(sig: tuple[str, ...], col: str | None) -> str:
        if not col or col not in fieldnames:
            return ""
        return sig[fieldnames.index(col)].strip()

    duplicate_rows = [
        {
            "rows": row_nums,
            "count": len(row_nums),
            "date": _sig_val(sig, date_col),
            "workout_name": _sig_val(sig, wn_col),
            "exercise": _sig_val(sig, ex_col),
            "set_order": _sig_val(sig, set_col),
            "weight": _sig_val(sig, weight_col),
            "reps": _sig_val(sig, reps_col),
            "seconds": _sig_val(sig, sec_col),
        }
        for sig, row_nums in duplicate_tracker.items()
        if len(row_nums) > 1
    ]

    duration_anomalies = [
        {
            "session_id": s["id"],
            "date": s["date"],
            "workout_name": s["workout_name"],
            "duration_raw": s["duration_raw"],
            "duration_min": s["duration_min"],
            "flag": s["duration_flag"],
            "total_sets": s["total_sets"],
        }
        for s in sessions
        if not s["duration_valid"]
    ]

    unclassified_exercises = []
    inferred_exercises = []
    ex_set_counts: dict[str, int] = {}
    for r in all_sets:
        ex_set_counts[r["exercise"]] = ex_set_counts.get(r["exercise"], 0) + 1
    non_ex_counts: dict[str, int] = {}
    for s in sessions:
        for r in s["rows"]:
            if r["modality"] == "non_exercise":
                non_ex_counts[r["exercise"]] = non_ex_counts.get(r["exercise"], 0) + 1

    all_seen_exercises = set(ex_set_counts) | set(non_ex_counts)
    for ex_name in sorted(all_seen_exercises):
        spec = get_exercise_spec(ex_name)
        row_cnt = ex_set_counts.get(ex_name, 0) + non_ex_counts.get(ex_name, 0)
        if spec.unclassified:
            unclassified_exercises.append({
                "exercise": ex_name,
                "modality": spec.modality,
                "rows": row_cnt,
                "notes": spec.notes,
            })
        elif spec.inferred:
            inferred_exercises.append({
                "exercise": ex_name,
                "primary": ", ".join(spec.primary.keys()),
                "modality": spec.modality,
                "rows": row_cnt,
            })

    coverage_by_year: dict[int, dict[str, Any]] = {}
    for s in sessions:
        yr = s["year"]
        cov = coverage_by_year.setdefault(
            yr,
            {
                "year": yr,
                "sessions": 0,
                "training_days": set(),
                "resistance_sets": 0,
                "timed_cardio_sets": 0,
                "ratings": 0,
                "invalid_durations": 0,
                "min_date": s["date"],
                "max_date": s["date"],
            },
        )
        cov["sessions"] += 1
        if s["has_valid_activity"]:
            cov["training_days"].add(s["date"])
        cov["resistance_sets"] += s["resistance_sets"]
        cov["timed_cardio_sets"] += s["timed_sets"] + s["cardio_sets"]
        if s["rating"] is not None:
            cov["ratings"] += 1
        if not s["duration_valid"]:
            cov["invalid_durations"] += 1
        cov["min_date"] = min(cov["min_date"], s["date"])
        cov["max_date"] = max(cov["max_date"], s["date"])

    sorted_years = sorted(coverage_by_year)
    min_yr = sorted_years[0] if sorted_years else None
    max_yr = sorted_years[-1] if sorted_years else None
    coverage_list = []
    for yr in sorted_years:
        c = coverage_by_year[yr]
        starts_late = (yr == min_yr and c["min_date"][5:] > "01-15")
        ends_early = (yr == max_yr and c["max_date"][5:] < "12-15")
        is_partial = starts_late or ends_early
        coverage_list.append({
            "year": yr,
            "sessions": c["sessions"],
            "training_days": len(c["training_days"]),
            "resistance_sets": c["resistance_sets"],
            "timed_cardio_sets": c["timed_cardio_sets"],
            "ratings": c["ratings"],
            "invalid_durations": c["invalid_durations"],
            "min_date": c["min_date"],
            "max_date": c["max_date"],
            "is_partial": is_partial,
        })

    audit = {
        "raw_rows": len(raw_rows),
        "sessions_loaded": len(sessions),
        "distinct_training_days": len({s["date"] for s in sessions if s["has_valid_activity"]}),
        "distinct_logged_dates": len({s["date"] for s in sessions}),
        "distinct_exercises_total": len(all_seen_exercises) + (1 if all_ratings else 0),
        "distinct_exercises_mapped": len(all_seen_exercises) - len(unclassified_exercises),
        "inferred_exercises": inferred_exercises,
        "detected_weight_unit": detected_unit,
        "rating_rows": len(all_ratings),
        "non_exercise_rows": sum(non_ex_counts.values()),
        "rpe_non_empty_rows": rpe_non_empty,
        "zero_weight_resistance_sets": zero_weight_resistance_count,
        "trimmed_workout_names": sorted(trimmed_workout_names),
        "trimmed_exercise_names": sorted(trimmed_exercise_names),
        "unparseable_durations": unparseable_durations,
        "duration_anomalies": duration_anomalies,
        "duplicate_rows": duplicate_rows,
        "zero_rep_weighted_rows": zero_rep_weighted_rows,
        "zero_measurement_rows": zero_measurement_rows,
        "unclassified_exercises": unclassified_exercises,
        "coverage_by_year": coverage_list,
        "min_valid_duration_min": min_valid_duration_min,
        "max_valid_duration_min": max_valid_duration_min,
    }

    return LoadedDataset(
        raw_row_count=len(raw_rows),
        sessions=sessions,
        sets=all_sets,
        ratings=all_ratings,
        audit=audit,
    )
