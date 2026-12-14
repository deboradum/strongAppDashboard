"""Builds a self-contained, offline-capable HTML dashboard using bundled Plotly.js."""

from __future__ import annotations

from datetime import date, timedelta
import html as html_lib
import json
from pathlib import Path
from typing import Any

import plotly.offline as po

from config import (
    DEFAULT_EPLEY_MAX_REPS,
    DEFAULT_MAX_VALID_DURATION_MIN,
    DEFAULT_MIN_VALID_DURATION_MIN,
    DEFAULT_PR_MIN_REPS,
    DEFAULT_SECONDARY_WEIGHT,
    DEFAULT_WEIGHT_UNIT,
    MUSCLE_COLORS,
    MUSCLE_GROUPS,
    REP_RANGE_BUCKETS,
    WORKOUT_CATEGORIES,
    WORKOUT_CATEGORY_COLORS,
)
from data_loader import LoadedDataset
from exercise_mapping import get_exercise_spec


_FRONTEND_DIR = Path(__file__).resolve().parent / "frontend"


def _build_payload(
    dataset: LoadedDataset,
    insights: list[dict[str, Any]],
    weight_unit: str = DEFAULT_WEIGHT_UNIT,
) -> dict[str, Any]:
    ex_names_set: set[str] = set()
    for s in dataset.sessions:
        for r in s["rows"]:
            if r["modality"] != "rating":
                ex_names_set.add(r["exercise"])
    ex_names = sorted(ex_names_set)
    ex_idx = {name: i for i, name in enumerate(ex_names)}

    ex_specs: dict[str, dict[str, Any]] = {}
    for name in ex_names:
        sp = get_exercise_spec(name)
        ex_specs[name] = {
            "primary": sp.primary,
            "secondary": sp.secondary,
            "modality": sp.modality,
            "movement_pattern": sp.movement_pattern,
            "equipment": sp.equipment,
            "is_unilateral": sp.is_unilateral,
            "duration_in_reps": sp.duration_in_reps,
            "unclassified": sp.unclassified,
            "notes": sp.notes,
        }

    compact_sessions: list[dict[str, Any]] = []
    for s in dataset.sessions:
        compact_sets = []
        for r in s["rows"]:
            compact_sets.append([
                ex_idx[r["exercise"]],
                r["set_order"],
                r["weight"],
                r["reps"],
                r.get("raw_reps", r["reps"]),
                r["seconds"],
                r["distance"],
                r["note"],
            ])
        compact_sessions.append({
            "id": s["id"],
            "d": s["date"],
            "t": s["time"],
            "y": s["year"],
            "m": s["month"],
            "wd": s["weekday"],
            "hr": s["hour"],
            "wn": s["workout_name"],
            "cat": s["category"],
            "sty": s["style"],
            "dRaw": s["duration_raw"],
            "dMin": s["duration_min"],
            "dValid": s["duration_valid"],
            "rat": s["rating"],
            "notes": s["workout_notes"],
            "sets": compact_sets,
        })

    dates = [s["date"] for s in dataset.sessions]
    return {
        "meta": {
            "minDate": min(dates) if dates else "",
            "maxDate": max(dates) if dates else "",
            "rawRows": dataset.raw_row_count,
            "sessionCount": len(dataset.sessions),
            "defaultMaxDurMin": dataset.audit["max_valid_duration_min"],
            "defaultMinDurMin": dataset.audit["min_valid_duration_min"],
            "defaultEpleyMaxReps": DEFAULT_EPLEY_MAX_REPS,
            "defaultPrMinReps": DEFAULT_PR_MIN_REPS,
            "defaultSecondaryWeight": DEFAULT_SECONDARY_WEIGHT,
            "defaultWeightUnit": weight_unit,
        },
        "config": {
            "muscleGroups": MUSCLE_GROUPS,
            "muscleColors": MUSCLE_COLORS,
            "workoutCategories": WORKOUT_CATEGORIES,
            "categoryColors": WORKOUT_CATEGORY_COLORS,
            "repRangeBuckets": [b[0] for b in REP_RANGE_BUCKETS],
        },
        "exercises": ex_names,
        "exSpecs": ex_specs,
        "sessions": compact_sessions,
        "insights": insights,
        "audit": dataset.audit,
    }


def _anatomy_svgs_html() -> str:
    return """
    <div class="anatomy-svgs">
      <div class="anatomy-panel">
        <div class="anatomy-panel-title">Anterior (Front)</div>
        <svg viewBox="0 0 220 400" width="210" height="380" role="img" aria-label="Anterior muscle map">
          <!-- Body silhouette outline -->
          <circle cx="110" cy="30" r="18" fill="#131c2c" stroke="#334155" stroke-width="1.2"/>
          <path d="M88,52 L132,52 L152,70 L166,140 L176,205 L164,210 L152,145 L146,105 L142,190 L146,275 L142,375 L122,375 L114,270 L106,270 L98,375 L78,375 L74,275 L78,190 L74,105 L68,145 L56,210 L44,205 L54,140 L68,70 Z" fill="#111827" stroke="#283548" stroke-width="1.2"/>
          <!-- Side Delts -->
          <ellipse class="muscle-region" data-muscle="Side Delts" cx="63" cy="76" rx="10" ry="15" transform="rotate(14 63 76)"/>
          <ellipse class="muscle-region" data-muscle="Side Delts" cx="157" cy="76" rx="10" ry="15" transform="rotate(-14 157 76)"/>
          <!-- Front Delts -->
          <ellipse class="muscle-region" data-muscle="Front Delts" cx="76" cy="75" rx="9" ry="12"/>
          <ellipse class="muscle-region" data-muscle="Front Delts" cx="144" cy="75" rx="9" ry="12"/>
          <!-- Chest -->
          <path class="muscle-region" data-muscle="Chest" d="M83,68 L108,72 L108,105 Q92,107 80,96 Z"/>
          <path class="muscle-region" data-muscle="Chest" d="M137,68 L112,72 L112,105 Q128,107 140,96 Z"/>
          <!-- Biceps -->
          <ellipse class="muscle-region" data-muscle="Biceps" cx="64" cy="115" rx="8" ry="20" transform="rotate(8 64 115)"/>
          <ellipse class="muscle-region" data-muscle="Biceps" cx="156" cy="115" rx="8" ry="20" transform="rotate(-8 156 115)"/>
          <!-- Forearms -->
          <path class="muscle-region" data-muscle="Forearms/Grip" d="M55,142 L68,142 L62,196 L48,194 Z"/>
          <path class="muscle-region" data-muscle="Forearms/Grip" d="M152,142 L165,142 L172,194 L158,196 Z"/>
          <!-- Abdominals / Core -->
          <rect class="muscle-region" data-muscle="Abdominals/Core" x="92" y="110" width="36" height="68" rx="8"/>
          <!-- Adductors -->
          <path class="muscle-region" data-muscle="Adductors" d="M98,196 L108,196 L106,256 L96,244 Z"/>
          <path class="muscle-region" data-muscle="Adductors" d="M112,196 L122,196 L124,244 L114,256 Z"/>
          <!-- Quads -->
          <path class="muscle-region" data-muscle="Quads" d="M76,194 L97,196 L96,274 L76,272 Z"/>
          <path class="muscle-region" data-muscle="Quads" d="M123,196 L144,194 L144,272 L124,274 Z"/>
          <!-- Calves (front tibialis/soleus outline) -->
          <ellipse class="muscle-region" data-muscle="Calves" cx="84" cy="318" rx="8" ry="28"/>
          <ellipse class="muscle-region" data-muscle="Calves" cx="136" cy="318" rx="8" ry="28"/>
        </svg>
      </div>
      <div class="anatomy-panel">
        <div class="anatomy-panel-title">Posterior (Back)</div>
        <svg viewBox="0 0 220 400" width="210" height="380" role="img" aria-label="Posterior muscle map">
          <circle cx="110" cy="30" r="18" fill="#131c2c" stroke="#334155" stroke-width="1.2"/>
          <path d="M88,52 L132,52 L152,70 L166,140 L176,205 L164,210 L152,145 L146,105 L142,190 L146,275 L142,375 L122,375 L114,270 L106,270 L98,375 L78,375 L74,275 L78,190 L74,105 L68,145 L56,210 L44,205 L54,140 L68,70 Z" fill="#111827" stroke="#283548" stroke-width="1.2"/>
          <!-- Rear Delts -->
          <ellipse class="muscle-region" data-muscle="Rear Delts" cx="69" cy="75" rx="9" ry="12"/>
          <ellipse class="muscle-region" data-muscle="Rear Delts" cx="151" cy="75" rx="9" ry="12"/>
          <!-- Upper/Mid Back (Traps + Rhomboids) -->
          <path class="muscle-region" data-muscle="Upper/Mid Back" d="M92,55 L128,55 L136,88 L110,118 L84,88 Z"/>
          <!-- Lats -->
          <path class="muscle-region" data-muscle="Lats" d="M77,92 L95,105 L96,154 L79,144 Z"/>
          <path class="muscle-region" data-muscle="Lats" d="M143,92 L125,105 L124,154 L141,144 Z"/>
          <!-- Lower Back -->
          <rect class="muscle-region" data-muscle="Lower Back" x="96" y="132" width="28" height="44" rx="6"/>
          <!-- Triceps -->
          <ellipse class="muscle-region" data-muscle="Triceps" cx="62" cy="116" rx="8" ry="20" transform="rotate(8 62 116)"/>
          <ellipse class="muscle-region" data-muscle="Triceps" cx="158" cy="116" rx="8" ry="20" transform="rotate(-8 158 116)"/>
          <!-- Forearms -->
          <path class="muscle-region" data-muscle="Forearms/Grip" d="M55,142 L68,142 L62,196 L48,194 Z"/>
          <path class="muscle-region" data-muscle="Forearms/Grip" d="M152,142 L165,142 L172,194 L158,196 Z"/>
          <!-- Glutes -->
          <ellipse class="muscle-region" data-muscle="Glutes" cx="92" cy="192" rx="16" ry="18"/>
          <ellipse class="muscle-region" data-muscle="Glutes" cx="128" cy="192" rx="16" ry="18"/>
          <!-- Hamstrings -->
          <path class="muscle-region" data-muscle="Hamstrings" d="M77,214 L102,214 L100,274 L78,272 Z"/>
          <path class="muscle-region" data-muscle="Hamstrings" d="M118,214 L143,214 L142,272 L120,274 Z"/>
          <!-- Calves -->
          <ellipse class="muscle-region" data-muscle="Calves" cx="88" cy="315" rx="11" ry="30"/>
          <ellipse class="muscle-region" data-muscle="Calves" cx="132" cy="315" rx="11" ry="30"/>
        </svg>
      </div>
    </div>
    """


def build_dashboard_html(
    dataset: LoadedDataset,
    insights: list[dict[str, Any]],
    output_path: str | Path,
    weight_unit: str = DEFAULT_WEIGHT_UNIT,
    title: str = "Strong Analytics",
) -> Path:
    """Assemble and write the standalone HTML dashboard."""
    payload = _build_payload(dataset, insights, weight_unit=weight_unit)
    json_str = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    # Prevent </script> injection inside inline JSON
    json_str = json_str.replace("</", "<\\/")

    min_date = payload["meta"]["minDate"]
    max_date = payload["meta"]["maxDate"]
    min_year = min_date[:4] if min_date else ""
    max_year = max_date[:4] if max_date else ""
    year_span = f"{min_year}–{max_year}" if min_year and max_year and min_year != max_year else min_year
    safe_title = html_lib.escape(title)

    # Dynamic midpoint dates for muscle shift custom comparison inputs
    if min_date and max_date:
        d0 = date.fromisoformat(min_date)
        d1 = date.fromisoformat(max_date)
        span = (d1 - d0).days
        mid_a_end = (d0 + timedelta(days=min(364, max(30, span // 2)))).isoformat()
        mid_b_start = (d1 - timedelta(days=min(364, max(30, span // 2)))).isoformat()
    else:
        mid_a_end = min_date
        mid_b_start = max_date

    cov_list = payload["audit"].get("coverage_by_year", [])
    last_cov = cov_list[-1] if cov_list else None
    if last_cov and last_cov.get("is_partial"):
        status_label = f"{last_cov['year']} Status"
        status_badge = f"Thru {last_cov['max_date'][5:]}"
    elif last_cov:
        status_label = "Latest Year"
        status_badge = f"{last_cov['year']} ({last_cov['sessions']})"
    else:
        status_label = "Status"
        status_badge = "Loaded"

    ex_count = len(payload["exercises"])
    rat_count = payload["audit"].get("rating_rows", 0)
    rat_sub_note = f"{rat_count} ratings logged" if rat_count else "Optional Rating exercise"

    css_text = (_FRONTEND_DIR / "styles.css").read_text(encoding="utf-8")
    js_text = (_FRONTEND_DIR / "app.js").read_text(encoding="utf-8")
    plotly_js = po.get_plotlyjs()

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{safe_title} ({year_span})</title>
  <style>{css_text}</style>
</head>
<body>
  <div class="app-shell">
    <!-- Sidebar -->
    <aside class="sidebar" id="sidebar">
      <div class="brand">
        <div class="brand-eyebrow">Training Telemetry</div>
        <div class="brand-title">{safe_title}</div>
        <div class="brand-sub">{min_date} — {max_date}</div>
      </div>
      <ul class="nav-list">
        <li><button class="nav-btn active" data-tab="overview"><span>Overview</span><span class="nav-dot"></span></button></li>
        <li><button class="nav-btn" data-tab="calendar"><span>Training Calendar</span><span class="nav-dot"></span></button></li>
        <li><button class="nav-btn" data-tab="muscles"><span>Muscle Analysis</span><span class="nav-dot"></span></button></li>
        <li><button class="nav-btn" data-tab="strength"><span>Strength &amp; PRs</span><span class="nav-dot"></span></button></li>
        <li><button class="nav-btn" data-tab="patterns"><span>Training Patterns</span><span class="nav-dot"></span></button></li>
        <li><button class="nav-btn" data-tab="explorer"><span>Workout Explorer</span><span class="nav-dot"></span></button></li>
        <li><button class="nav-btn" data-tab="quality"><span>Data Quality</span><span class="nav-dot"></span></button></li>
      </ul>
      <div class="sidebar-footer">
        <div class="stat-line"><span>Sessions</span><span class="mono">{payload["meta"]["sessionCount"]}</span></div>
        <div class="stat-line"><span>CSV Rows</span><span class="mono">{payload["meta"]["rawRows"]:,}</span></div>
        <div class="stat-line"><span>{status_label}</span><span class="badge badge-amber">{status_badge}</span></div>
      </div>
    </aside>

    <!-- Main Area -->
    <div class="main-area">
      <!-- Persistent Global Filter Bar -->
      <header class="filter-bar">
        <div class="filter-row">
          <button class="mobile-menu-btn" id="mobile-menu-btn">Menu</button>
          <div class="preset-group" role="group" aria-label="Date presets">
            <button class="preset-btn active" data-preset="all">All Time</button>
            <button class="preset-btn" data-preset="30d">Last 30d</button>
            <button class="preset-btn" data-preset="90d">Last 90d</button>
            <button class="preset-btn" data-preset="6m">Last 6m</button>
            <button class="preset-btn" data-preset="1y">Last 1y</button>
            <button class="preset-btn" data-preset="ytd">This Year</button>
          </div>
          <div class="filter-field">
            <span class="filter-label">From</span>
            <input type="date" id="f-date-start" />
          </div>
          <div class="filter-field">
            <span class="filter-label">To</span>
            <input type="date" id="f-date-end" />
          </div>
          <div class="filter-status">
            <span class="badge badge-blue" id="filter-status-badge">{payload["meta"]["sessionCount"]} / {payload["meta"]["sessionCount"]} sessions</span>
            <button class="btn btn-sm" id="btn-reset-filters">Reset Filters</button>
          </div>
        </div>
        <div class="filter-row">
          <div class="filter-field">
            <span class="filter-label">Year</span>
            <select id="f-year"></select>
          </div>
          <div class="filter-field">
            <span class="filter-label">Category</span>
            <select id="f-category"></select>
          </div>
          <div class="filter-field">
            <span class="filter-label">Muscle</span>
            <select id="f-muscle"></select>
          </div>
          <div class="filter-field">
            <span class="filter-label">Exercise</span>
            <input type="search" id="f-exercise" placeholder="Filter by exercise..." style="width:165px" />
          </div>
          <div class="filter-field" title="Display unit label only; logged CSV numbers are not converted.">
            <span class="filter-label">Unit Label</span>
            <select id="f-unit">
              <option value="kg">kg</option>
              <option value="lbs">lbs (label)</option>
            </select>
          </div>
        </div>
      </header>

      <main class="content-wrap">
        <!-- SECTION 1: OVERVIEW -->
        <section class="section-view active" id="view-overview">
          <div class="section-header">
            <div>
              <h1 class="section-title">Training Overview</h1>
              <p class="section-subtitle">Longitudinal volume, cadence, consistency, and deterministic insights anchored to {max_date}.</p>
            </div>
          </div>

          <div class="kpi-grid" id="ov-kpis"></div>

          <div class="card">
            <div class="card-head">
              <div>
                <h2 class="card-title">Training Activity Over Time</h2>
                <p class="card-sub">Calendar-period aggregates across filtered sessions ({min_date} to {max_date}).</p>
              </div>
              <div class="card-controls">
                <div class="segmented" id="ov-gran-seg">
                  <button class="seg-btn" data-val="weekly">Weekly</button>
                  <button class="seg-btn active" data-val="monthly">Monthly</button>
                </div>
                <select id="ov-metric-sel">
                  <option value="sessions">Sessions</option>
                  <option value="days">Distinct Days</option>
                  <option value="sets">Resistance Sets</option>
                  <option value="reps">Total Reps</option>
                  <option value="durMin">Valid Duration (min)</option>
                  <option value="tonnage">Logged Tonnage</option>
                </select>
                <label style="font-size:11.5px;color:var(--text-secondary);display:flex;align-items:center;gap:4px;cursor:pointer">
                  <input type="checkbox" id="ov-smooth-chk" /> Moving Avg
                </label>
              </div>
            </div>
            <div class="chart-box" id="ov-activity-chart"></div>
          </div>

          <div class="grid-65-35">
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Training Consistency Heatmap</h2>
                  <p class="card-sub">Click any colored training date to inspect that day's workouts.</p>
                </div>
                <div class="card-controls">
                  <select id="ov-hm-metric">
                    <option value="sessions">Workouts</option>
                    <option value="sets">Resistance Sets</option>
                    <option value="durMin">Valid Duration</option>
                    <option value="tonnage">Tonnage</option>
                  </select>
                </div>
              </div>
              <div id="ov-heatmap"></div>
            </div>

            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Workout Distribution</h2>
                  <p class="card-sub">Normalized session categories (trimmed names).</p>
                </div>
              </div>
              <div class="chart-box short" id="ov-dist-chart"></div>
            </div>
          </div>

          <div class="card">
            <div class="card-head">
              <div>
                <h2 class="card-title">Recent Activity</h2>
                <p class="card-sub">Latest sessions matching active filters. Click any row for full set breakdown.</p>
              </div>
            </div>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Date &amp; Time</th>
                    <th>Workout</th>
                    <th>Muscle Emphasis</th>
                    <th class="num">Volume</th>
                    <th class="num">Duration</th>
                    <th class="num">Rating</th>
                  </tr>
                </thead>
                <tbody id="ov-recent-body"></tbody>
              </table>
            </div>
          </div>

          <div class="card">
            <div class="card-head">
              <div>
                <h2 class="card-title">Key Analytical Insights</h2>
                <p class="card-sub">Automatically computed from full historical log with sample-size and baseline controls.</p>
              </div>
            </div>
            <div class="insights-grid" id="ov-insights-grid"></div>
          </div>
        </section>

        <!-- SECTION 2: TRAINING CALENDAR -->
        <section class="section-view" id="view-calendar">
          <div class="section-header">
            <div>
              <h1 class="section-title">Training Calendar &amp; Schedule</h1>
              <p class="section-subtitle">Weekday habits, muscle scheduling matrix, monthly log browser, and inactivity gaps.</p>
            </div>
          </div>

          <div class="grid-2">
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Day-of-Week Distribution</h2>
                  <p class="card-sub">Switch between total sessions and distinct training days.</p>
                </div>
                <div class="card-controls">
                  <div class="segmented" id="cal-dow-seg">
                    <button class="seg-btn active" data-val="sessions">Sessions</button>
                    <button class="seg-btn" data-val="days">Distinct Days</button>
                  </div>
                </div>
              </div>
              <div class="chart-box" id="cal-dow-chart"></div>
            </div>

            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Weekly Training Rhythm</h2>
                  <p class="card-sub">Average sessions per weekday comparing years or early vs recent periods.</p>
                </div>
                <div class="card-controls">
                  <div class="segmented" id="cal-rhythm-seg">
                    <button class="seg-btn active" data-val="years">By Year</button>
                    <button class="seg-btn" data-val="era">Early vs Recent</button>
                  </div>
                </div>
              </div>
              <div class="chart-box" id="cal-rhythm-chart"></div>
            </div>
          </div>

          <div class="card">
            <div class="card-head">
              <div>
                <h2 class="card-title">Day of Week × Muscle Group Matrix</h2>
                <p class="card-sub">Direct muscle attribution by weekday (derived from individual exercises, not workout titles).</p>
              </div>
              <div class="card-controls">
                <div class="segmented" id="cal-mat-seg">
                  <button class="seg-btn active" data-val="days">Training Days</button>
                  <button class="seg-btn" data-val="sets">Direct Sets</button>
                </div>
                <label style="font-size:11.5px;color:var(--text-secondary);display:flex;align-items:center;gap:4px;cursor:pointer">
                  <input type="checkbox" id="cal-mat-rel" /> % of Muscle
                </label>
              </div>
            </div>
            <div class="chart-box tall" id="cal-matrix-chart"></div>
          </div>

          <div class="card">
            <div class="cal-header">
              <div>
                <h2 class="card-title">Chronological Calendar — <span id="cal-month-label"></span></h2>
                <p class="card-sub">Hover for muscle emphasis; click any highlighted day to inspect all sessions.</p>
              </div>
              <div class="card-controls">
                <button class="btn btn-sm" id="cal-prev-mo">&larr; Prev</button>
                <button class="btn btn-sm" id="cal-latest-mo">Latest ({max_date[:7]})</button>
                <button class="btn btn-sm" id="cal-next-mo">Next &rarr;</button>
              </div>
            </div>
            <div class="cal-grid" id="cal-month-grid"></div>
          </div>

          <div class="grid-2">
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Weekly Frequency Trend</h2>
                  <p class="card-sub">Sessions vs distinct training days per ISO week.</p>
                </div>
              </div>
              <div class="chart-box" id="cal-weekly-chart"></div>
            </div>
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Rest Gap Distribution</h2>
                  <p class="card-sub">Inactive days elapsed between consecutive training dates.</p>
                </div>
              </div>
              <div class="chart-box" id="cal-gaps-chart"></div>
            </div>
          </div>

          <div class="grid-2">
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Training Time of Day</h2>
                  <p class="card-sub">Session start hour (as logged; no timezone conversions applied).</p>
                </div>
              </div>
              <div class="chart-box short" id="cal-tod-chart"></div>
            </div>
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Longest Recorded Inactivity Gaps</h2>
                  <p class="card-sub">Gaps ≥ 7 inactive days in recorded training (causes are not inferred).</p>
                </div>
              </div>
              <div class="table-wrap">
                <table>
                  <thead><tr><th>Last Session</th><th>Next Session</th><th class="num">Inactive Days</th><th>Notes</th></tr></thead>
                  <tbody id="cal-gaps-body"></tbody>
                </table>
              </div>
            </div>
          </div>
        </section>

        <!-- SECTION 3: MUSCLE ANALYSIS -->
        <section class="section-view" id="view-muscles">
          <div class="section-header">
            <div>
              <h1 class="section-title">Anatomical Muscle Analysis</h1>
              <p class="section-subtitle">Exercise-level primary direct-set allocation (sums to 1.0/set) with separate secondary exposure tracking.</p>
            </div>
            <div class="card-controls">
              <label style="font-size:12px;color:var(--text-secondary);display:flex;align-items:center;gap:5px;cursor:pointer">
                <input type="checkbox" id="mus-sec-chk" /> Show Secondary Exposure
              </label>
              <label style="font-size:12px;color:var(--text-secondary);display:flex;align-items:center;gap:5px">
                Sec. Weight:
                <select id="mus-sec-weight">
                  <option value="0.25">0.25x</option>
                  <option value="0.5" selected>0.50x</option>
                  <option value="0.75">0.75x</option>
                </select>
              </label>
              <label style="font-size:12px;color:var(--text-secondary);display:flex;align-items:center;gap:5px;cursor:pointer">
                <input type="checkbox" id="mus-rel-chk" /> Relative %
              </label>
            </div>
          </div>

          <div class="card">
            <div class="card-head">
              <div>
                <h2 class="card-title">Anatomical Muscle Heatmap</h2>
                <p class="card-sub">Stylized front &amp; back map colored by direct training exposure. Click any region to toggle muscle filter.</p>
              </div>
              <div class="card-controls">
                <div class="segmented" id="mus-svg-seg">
                  <button class="seg-btn active" data-val="total">Total Direct Sets</button>
                  <button class="seg-btn" data-val="weekly">Weekly Avg</button>
                  <button class="seg-btn" data-val="recency">Days Since Trained</button>
                  <button class="seg-btn" data-val="share">Relative %</button>
                </div>
              </div>
            </div>
            <div class="anatomy-layout">
              {_anatomy_svgs_html()}
              <div>
                <div style="font-size:11px;text-transform:uppercase;letter-spacing:0.06em;color:var(--text-muted);margin-bottom:8px;font-weight:600">Anatomical Legend (Click to Filter)</div>
                <div class="anatomy-legend-list" id="mus-anatomy-legend"></div>
              </div>
            </div>
          </div>

          <div class="grid-2">
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Muscle Training Distribution</h2>
                  <p class="card-sub">Direct primary sets vs optional secondary exposure (never merged into direct totals).</p>
                </div>
              </div>
              <div class="chart-box tall" id="mus-dist-chart"></div>
            </div>
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Muscle Training Over Time</h2>
                  <p class="card-sub">Stacked direct sets across top muscle groups.</p>
                </div>
                <div class="card-controls">
                  <div class="segmented" id="mus-time-seg">
                    <button class="seg-btn" data-val="weekly">Weekly</button>
                    <button class="seg-btn active" data-val="monthly">Monthly</button>
                  </div>
                </div>
              </div>
              <div class="chart-box tall" id="mus-time-chart"></div>
            </div>
          </div>

          <div class="card">
            <div class="card-head">
              <div>
                <h2 class="card-title">Muscle Exposure Balance</h2>
                <p class="card-sub">These ratios compare logged direct-set exposure only, not muscular strength or development.</p>
              </div>
            </div>
            <div class="grid-2" id="mus-balance-grid"></div>
          </div>

          <div class="card">
            <div class="card-head">
              <div>
                <h2 class="card-title">Muscle Frequency &amp; Spacing</h2>
                <p class="card-sub">Inter-session spacing in days (observational log timing; does not establish physiological recovery).</p>
              </div>
            </div>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Muscle Group</th>
                    <th class="num">Direct Sets</th>
                    <th class="num">Est. Secondary</th>
                    <th class="num">Training Days</th>
                    <th class="num">Days / Week</th>
                    <th class="num">Median Spacing</th>
                    <th class="num">Consecutive-Day Repeats</th>
                    <th class="num">Last Trained</th>
                  </tr>
                </thead>
                <tbody id="mus-spacing-body"></tbody>
              </table>
            </div>
          </div>

          <div class="card">
            <div class="card-head">
              <div>
                <h2 class="card-title">Changes in Training Priorities</h2>
                <p class="card-sub">Percentage-point shift in direct-set share between early and recent windows.</p>
              </div>
              <div class="card-controls">
                <div class="segmented" id="mus-shift-seg">
                  <button class="seg-btn" data-val="6m">First 6m vs Last 6m</button>
                  <button class="seg-btn active" data-val="12m">First 12m vs Last 12m</button>
                  <button class="seg-btn" data-val="custom">Custom</button>
                </div>
                <input type="date" id="mus-a-start" value="{min_date}" style="width:118px" />
                <input type="date" id="mus-a-end" value="{mid_a_end}" style="width:118px" />
                <span style="color:var(--text-muted)">vs</span>
                <input type="date" id="mus-b-start" value="{mid_b_start}" style="width:118px" />
                <input type="date" id="mus-b-end" value="{max_date}" style="width:118px" />
              </div>
            </div>
            <div class="chart-box tall" id="mus-shift-chart"></div>
          </div>
        </section>

        <!-- SECTION 4: STRENGTH & PRs -->
        <section class="section-view" id="view-strength">
          <div class="section-header">
            <div>
              <h1 class="section-title">Strength Progression &amp; Personal Records</h1>
              <p class="section-subtitle">PRs are within the recorded {year_span} dataset (not lifetime bests); baseline first sets are excluded from improvement counts.</p>
            </div>
            <div class="card-controls">
              <label style="font-size:12px;color:var(--text-secondary)">Weight PR Min Reps:
                <select id="str-pr-min-reps">
                  <option value="1" selected>≥ 1 rep</option>
                  <option value="3">≥ 3 reps</option>
                  <option value="5">≥ 5 reps</option>
                  <option value="8">≥ 8 reps</option>
                </select>
              </label>
              <label style="font-size:12px;color:var(--text-secondary)">Epley 1RM Window:
                <select id="str-epley-max">
                  <option value="8">1–8 reps</option>
                  <option value="10">1–10 reps</option>
                  <option value="12" selected>1–12 reps</option>
                  <option value="15">1–15 reps</option>
                </select>
              </label>
            </div>
          </div>

          <div class="card">
            <div class="card-head">
              <div>
                <h2 class="card-title">Exercise Explorer</h2>
                <p class="card-sub">Select any recorded exercise to trace longitudinal performance and Rep PRs.</p>
              </div>
              <div class="card-controls">
                <input type="search" id="str-exercise-search" placeholder="Search {ex_count} exercises..." style="width:190px" />
                <select id="str-exercise-select" style="max-width:300px"></select>
              </div>
            </div>
            <div class="caveat-box" id="str-exercise-caveat" style="display:none"></div>
            <div class="kpi-grid" id="str-ex-kpis"></div>

            <div class="card-head" style="margin-top:8px">
              <div class="card-controls">
                <select id="str-metric-select">
                  <option value="max_e1rm" selected>Estimated 1RM (Epley)</option>
                  <option value="max_weight">Max Weight / Session</option>
                  <option value="best_set_vol">Best Set Volume</option>
                  <option value="sess_vol">Total Exercise Volume / Session</option>
                  <option value="max_reps">Max Reps / Set</option>
                  <option value="total_reps">Total Reps / Session</option>
                  <option value="sets">Sets / Session</option>
                  <option value="max_sec">Max Duration (Seconds)</option>
                </select>
                <select id="str-smooth-select">
                  <option value="0" selected>No Smoothing</option>
                  <option value="5">5-Session Moving Avg</option>
                  <option value="10">10-Session Moving Avg</option>
                </select>
              </div>
              <div class="card-controls">
                <span style="font-size:11.5px;color:var(--text-secondary)">Rep PR at Target Weight:</span>
                <select id="str-target-weight"></select>
                <span class="badge badge-teal" id="str-rep-pr-badge">—</span>
              </div>
            </div>
            <div class="chart-box tall" id="str-prog-chart"></div>
          </div>

          <div class="grid-2">
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Load vs Repetitions Curve</h2>
                  <p class="card-sub">Every qualifying set for the selected exercise colored by year.</p>
                </div>
              </div>
              <div class="chart-box" id="str-curve-chart"></div>
            </div>
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Major Lift Weight PR Milestones</h2>
                  <p class="card-sub">Step progression across barbell compound anchors.</p>
                </div>
              </div>
              <div class="chart-box" id="str-milestones-chart"></div>
            </div>
          </div>

          <div class="grid-2">
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">PR Events Over Time</h2>
                  <p class="card-sub">Each marker represents a new dataset PR beyond baseline.</p>
                </div>
                <div class="card-controls">
                  <select id="str-pr-metric-filter">
                    <option value="all">All PR Types</option>
                    <option value="weight">Weight PR</option>
                    <option value="e1rm">Estimated 1RM PR</option>
                    <option value="volume">Session Volume PR</option>
                    <option value="bw_reps">Bodyweight Rep PR</option>
                    <option value="duration">Duration PR</option>
                  </select>
                </div>
              </div>
              <div class="chart-box" id="str-pr-timeline-chart"></div>
            </div>
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Monthly PR Frequency</h2>
                  <p class="card-sub">Count of recorded post-baseline PR breakthroughs per month.</p>
                </div>
              </div>
              <div class="chart-box" id="str-pr-monthly-chart"></div>
            </div>
          </div>

          <div class="grid-2">
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Recent PR Events</h2>
                  <p class="card-sub">Click any row to open the session where the PR occurred.</p>
                </div>
              </div>
              <div class="table-wrap">
                <table>
                  <thead><tr><th>Date</th><th>Exercise</th><th>Metric</th><th class="num">Prior</th><th class="num">New Best</th><th class="num">Gain</th></tr></thead>
                  <tbody id="str-pr-events-body"></tbody>
                </table>
              </div>
            </div>
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Sustained Improvement Leaderboard</h2>
                  <p class="card-sub">Weighted exercises (≥10 sessions). Equipment variations kept distinct; do not compare machine stacks directly.</p>
                </div>
              </div>
              <div class="table-wrap">
                <table>
                  <thead><tr><th>Exercise</th><th>Equip</th><th class="num">Sess</th><th class="num">Peak W</th><th class="num">Peak e1RM</th><th class="num">Med-3 Gain</th><th class="num">No PR</th></tr></thead>
                  <tbody id="str-leaderboard-body"></tbody>
                </table>
              </div>
            </div>
          </div>
        </section>

        <!-- SECTION 5: TRAINING PATTERNS & RATINGS -->
        <section class="section-view" id="view-patterns">
          <div class="section-header">
            <div>
              <h1 class="section-title">Training Patterns, Evolution &amp; Ratings</h1>
              <p class="section-subtitle">Workout split transitions, heavy vs repetition styles, session density, gaps, and subjective workout ratings.</p>
            </div>
          </div>

          <div class="card">
            <div class="card-head">
              <div>
                <h2 class="card-title">Workout Split Evolution</h2>
                <p class="card-sub">Monthly distribution of normalized workout categories.</p>
              </div>
              <div class="card-controls">
                <div class="segmented" id="pat-split-seg">
                  <button class="seg-btn active" data-val="true">Relative %</button>
                  <button class="seg-btn" data-val="false">Absolute</button>
                </div>
              </div>
            </div>
            <div class="chart-box" id="pat-split-chart"></div>
          </div>

          <div class="grid-2">
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Named Training Styles (Zwaar vs Reps)</h2>
                  <p class="card-sub">Prevalence of explicit workout-name labels across years.</p>
                </div>
              </div>
              <div class="chart-box" id="pat-style-chart"></div>
            </div>
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Actual Rep-Range Distribution</h2>
                  <p class="card-sub">Computed independently from logged repetitions across qualifying sets.</p>
                </div>
                <div class="card-controls">
                  <div class="segmented" id="pat-rep-seg">
                    <button class="seg-btn active" data-val="true">Relative %</button>
                    <button class="seg-btn" data-val="false">Absolute</button>
                  </div>
                </div>
              </div>
              <div class="chart-box" id="pat-rep-chart"></div>
            </div>
          </div>

          <div class="grid-2">
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Exercise Diversity &amp; Volume Density</h2>
                  <p class="card-sub">Distinct exercises performed per calendar month.</p>
                </div>
              </div>
              <div class="chart-box" id="pat-div-chart"></div>
            </div>
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Top Exercises by Year</h2>
                  <p class="card-sub" id="pat-new-ex-note"></p>
                </div>
                <div class="card-controls">
                  <select id="pat-year-select"></select>
                </div>
              </div>
              <div class="table-wrap">
                <table>
                  <thead><tr><th>Exercise (Click to inspect)</th><th class="num">Sessions</th><th>Status</th></tr></thead>
                  <tbody id="pat-ex-year-body"></tbody>
                </table>
              </div>
            </div>
          </div>

          <div class="grid-2">
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Sets per Session &amp; Set Density</h2>
                  <p class="card-sub">Valid-duration sessions only for duration-adjusted sets/min.</p>
                </div>
              </div>
              <div class="chart-box" id="pat-vol-chart"></div>
            </div>
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Valid Session Duration by Category</h2>
                  <p class="card-sub">Excludes flagged outlier durations (&gt;180m or &lt;1m).</p>
                </div>
              </div>
              <div class="chart-box" id="pat-dur-chart"></div>
            </div>
          </div>

          <div class="grid-2">
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Valid Duration vs Resistance Sets</h2>
                  <p class="card-sub">Session efficiency relationship across valid-duration workouts.</p>
                </div>
              </div>
              <div class="chart-box" id="pat-dur-scatter"></div>
            </div>
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Before &amp; After Recorded Training Gaps</h2>
                  <p class="card-sub">Neutral 30-day window comparison around gaps ≥ 14 days.</p>
                </div>
                <div class="card-controls">
                  <select id="pat-gap-select"></select>
                </div>
              </div>
              <div id="pat-gap-summary"></div>
            </div>
          </div>

          <!-- Dedicated Workout Ratings Section -->
          <div class="card">
            <div class="card-head">
              <div>
                <h2 class="card-title">Subjective Workout Ratings</h2>
                <p class="card-sub" id="pat-rat-meta">{rat_sub_note}</p>
              </div>
            </div>
            <div class="grid-2" style="margin-bottom:16px">
              <div class="chart-box short" id="pat-rat-dist"></div>
              <div class="chart-box short" id="pat-rat-trend"></div>
            </div>
            <div class="table-wrap">
              <table>
                <thead><tr><th>Date</th><th>Workout</th><th>Category</th><th class="num">Rating</th><th class="num">Duration</th><th class="num">Sets</th></tr></thead>
                <tbody id="pat-rat-extremes"></tbody>
              </table>
            </div>
          </div>
        </section>

        <!-- SECTION 6: WORKOUT EXPLORER -->
        <section class="section-view" id="view-explorer">
          <div class="section-header">
            <div>
              <h1 class="section-title">Workout Explorer</h1>
              <p class="section-subtitle">Search, sort, paginate, export CSV, or click any session for complete exercise and PR details.</p>
            </div>
            <div class="card-controls">
              <input type="search" id="exp-search" placeholder="Search workout, exercise, date..." style="width:230px" />
              <select id="exp-dur-filter">
                <option value="all">All Durations</option>
                <option value="valid">Valid Durations Only</option>
                <option value="flagged">Flagged Outliers Only</option>
              </select>
              <button class="btn btn-primary" id="exp-export-csv">Export Filtered CSV</button>
            </div>
          </div>

          <div class="card">
            <div style="margin-bottom:10px;font-size:12px;color:var(--text-secondary)" id="exp-count-label"></div>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th class="sortable" data-sort="id">Date &amp; Time</th>
                    <th class="sortable" data-sort="wn">Workout Name</th>
                    <th class="sortable" data-sort="cat">Category</th>
                    <th>Muscle Emphasis</th>
                    <th class="num sortable" data-sort="ex">Ex</th>
                    <th class="num sortable" data-sort="sets">Sets</th>
                    <th class="num sortable" data-sort="reps">Reps</th>
                    <th class="num sortable" data-sort="ton">Tonnage</th>
                    <th class="num sortable" data-sort="dur">Duration</th>
                    <th class="num sortable" data-sort="rat">Rating</th>
                  </tr>
                </thead>
                <tbody id="exp-body"></tbody>
              </table>
            </div>
            <div class="pagination">
              <span id="exp-page-info"></span>
              <div style="display:flex;gap:8px">
                <button class="btn btn-sm" id="exp-prev">&larr; Previous</button>
                <button class="btn btn-sm" id="exp-next">Next &rarr;</button>
              </div>
            </div>
          </div>
        </section>

        <!-- SECTION 7: DATA QUALITY -->
        <section class="section-view" id="view-quality">
          <div class="section-header">
            <div>
              <h1 class="section-title">Data Quality &amp; Audit</h1>
              <p class="section-subtitle">Transparent audit of anomalies, duration outliers, unclassified exercises, and yearly completeness.</p>
            </div>
            <div class="card-controls">
              <label style="font-size:12px;color:var(--text-secondary)">Max Valid Duration (min):
                <input type="number" id="dq-max-dur" min="15" max="600" step="15" style="width:76px" />
              </label>
            </div>
          </div>

          <div class="kpi-grid" id="dq-kpis"></div>

          <div class="grid-2">
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Flagged Duration Anomalies</h2>
                  <p class="card-sub">Excluded from duration averages &amp; density; sessions and sets remain preserved.</p>
                </div>
              </div>
              <div class="table-wrap" style="max-height:360px;overflow-y:auto">
                <table>
                  <thead><tr><th>Session</th><th>Workout</th><th>Raw</th><th class="num">Min</th><th>Flag</th><th class="num">Sets</th></tr></thead>
                  <tbody id="dq-dur-body"></tbody>
                </table>
              </div>
            </div>

            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Unclassified / Non-Exercise Entries</h2>
                  <p class="card-sub">Editable via <code>EXERCISE_CLASSIFICATION_OVERRIDES</code> in <code>config.py</code>.</p>
                </div>
              </div>
              <div class="table-wrap">
                <table>
                  <thead><tr><th>Exercise Name</th><th>Modality</th><th class="num">Rows</th><th>Audit Note</th></tr></thead>
                  <tbody id="dq-unclass-body"></tbody>
                </table>
              </div>
            </div>
          </div>

          <div class="grid-2">
            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Zero-Rep Weighted &amp; Zero-Measurement Rows</h2>
                  <p class="card-sub">Failed heavy singles (0 reps) are excluded from PRs and tonnage.</p>
                </div>
              </div>
              <div class="table-wrap">
                <table>
                  <thead><tr><th>Session</th><th>Exercise</th><th class="num">Weight</th><th class="num">Reps</th><th>Classification</th></tr></thead>
                  <tbody id="dq-zero-body"></tbody>
                </table>
              </div>
            </div>

            <div class="card">
              <div class="card-head">
                <div>
                  <h2 class="card-title">Exact Duplicate CSV Rows</h2>
                  <p class="card-sub">Identical set rows preserved in original order (likely circuit/superset logging).</p>
                </div>
              </div>
              <div class="table-wrap">
                <table>
                  <thead><tr><th>Session</th><th>Exercise</th><th class="num">Set</th><th class="num">Values</th><th class="num">Occurrences</th></tr></thead>
                  <tbody id="dq-dup-body"></tbody>
                </table>
              </div>
            </div>
          </div>

          <div class="card">
            <div class="card-head">
              <div>
                <h2 class="card-title">Data Coverage by Year</h2>
                <p class="card-sub">Boundary years with partial calendar coverage are marked Incomplete.</p>
              </div>
            </div>
            <div class="table-wrap">
              <table>
                <thead><tr><th>Year</th><th class="num">Sessions</th><th class="num">Training Days</th><th class="num">Res. Sets</th><th class="num">Timed/Cardio</th><th class="num">Ratings</th><th class="num">Invalid Dur</th><th>Date Span</th></tr></thead>
                <tbody id="dq-cov-body"></tbody>
              </table>
            </div>
          </div>
        </section>
      </main>
    </div>
  </div>

  <!-- Session / Day Detail Modal -->
  <div class="modal-backdrop" id="modal-backdrop" role="dialog" aria-modal="true">
    <div class="modal-dialog">
      <div class="modal-head">
        <div>
          <h2 class="card-title" id="modal-title" style="font-size:16px">Session Details</h2>
          <p class="card-sub" id="modal-sub"></p>
        </div>
        <button class="btn btn-sm" id="modal-close">Close (Esc)</button>
      </div>
      <div class="modal-body" id="modal-body"></div>
    </div>
  </div>

  <div class="floating-tip" id="floating-tip"></div>

  <script>window.DASHBOARD_DATA = {json_str};</script>
  <script>{plotly_js}</script>
  <script>{js_text}</script>
</body>
</html>
"""

    out = Path(output_path)
    out.write_text(html, encoding="utf-8")
    return out
