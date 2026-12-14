"""Deterministic, data-backed training insights engine."""

from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from datetime import date, timedelta
from typing import Any

from analytics import epley_1rm, rep_range_bucket
from config import DEFAULT_EPLEY_MAX_REPS
from data_loader import LoadedDataset
from exercise_mapping import get_exercise_spec


_WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def generate_insights(dataset: LoadedDataset, analytics_bundle: dict[str, Any]) -> list[dict[str, Any]]:
    """Discover data-backed historical insights with exact metrics and target chart links."""
    sessions = [s for s in dataset.sessions if s.get("has_valid_activity")]
    if not sessions:
        return []

    insights: list[dict[str, Any]] = []
    last_date_str = max(s["date"] for s in sessions)
    last_dt = date.fromisoformat(last_date_str)
    first_date_str = min(s["date"] for s in sessions)
    first_dt = date.fromisoformat(first_date_str)

    # 1. Most consistent 180-day window (sliding by 7 days)
    all_dates = sorted({s["date"] for s in sessions})
    sess_dates = [date.fromisoformat(s["date"]) for s in sessions]
    day_dates = [date.fromisoformat(d) for d in all_dates]
    best_win = None
    cur = first_dt
    while cur + timedelta(days=179) <= last_dt:
        win_end = cur + timedelta(days=179)
        days_in_win = sum(1 for d in day_dates if cur <= d <= win_end)
        sess_in_win = sum(1 for d in sess_dates if cur <= d <= win_end)
        if best_win is None or days_in_win > best_win["days"]:
            best_win = {
                "start": cur.isoformat(),
                "end": win_end.isoformat(),
                "days": days_in_win,
                "sessions": sess_in_win,
            }
        cur += timedelta(days=7)

    if best_win:
        per_wk = round(best_win["sessions"] / (180.0 / 7.0), 2)
        insights.append({
            "id": "most-consistent-window",
            "category": "Consistency",
            "headline": f"Peak 6-month consistency: {best_win['days']} training days ({per_wk} sessions/wk)",
            "numbers": f"{best_win['sessions']} sessions across {best_win['days']} distinct days out of 180",
            "period": f"{best_win['start']} to {best_win['end']}",
            "interpretation": "Your highest sustained training cadence in the recorded log occurred in this 180-day window.",
            "target_tab": "calendar",
            "target_label": "View Training Calendar",
        })

    # 2. Most frequently trained & least recently trained muscle groups
    muscles = analytics_bundle["muscles"]
    direct_filtered = {
        m: v for m, v in muscles["direct_sets"].items()
        if m != "Other / Unclassified" and v > 0
    }
    if direct_filtered:
        top_m, top_m_sets = max(direct_filtered.items(), key=lambda x: x[1])
        total_dir = sum(direct_filtered.values())
        top_pct = round((top_m_sets / total_dir) * 100, 1) if total_dir > 0 else 0
        insights.append({
            "id": "top-muscle",
            "category": "Muscle Focus",
            "headline": f"Highest direct-set volume: {top_m} ({top_m_sets:,.0f} sets, {top_pct}%)",
            "numbers": f"{top_m_sets:,.1f} direct sets across {muscles['spacing'][top_m]['training_days']} training days",
            "period": f"All Time ({first_date_str} to {last_date_str})",
            "interpretation": f"{top_m} leads all anatomical groups in allocated primary sets.",
            "target_tab": "muscles",
            "target_label": "Open Muscle Analysis",
        })

        # Least recently trained (among muscles with >= 10 training days so one-off muscles don't dominate)
        recurring_muscles = [
            (m, info) for m, info in muscles["spacing"].items()
            if m != "Other / Unclassified" and info["training_days"] >= 10 and info["days_since_last"] is not None
        ]
        if recurring_muscles:
            stale_m, stale_info = max(recurring_muscles, key=lambda x: x[1]["days_since_last"])
            insights.append({
                "id": "least-recent-muscle",
                "category": "Muscle Focus",
                "headline": f"Longest since last trained: {stale_m} ({stale_info['days_since_last']} days)",
                "numbers": f"Last trained {stale_info['last_trained_date']} (median spacing: {stale_info['median_interval_days']}d)",
                "period": f"As of {last_date_str}",
                "interpretation": f"Among muscles trained on at least 10 days, {stale_m} has the longest elapsed time since its last logged session.",
                "target_tab": "muscles",
                "target_label": "Inspect Muscle Spacing",
            })

    # 3. Muscle group emphasis shift: Last 180 days vs Prior 180 days
    r180_start = (last_dt - timedelta(days=179)).isoformat()
    p180_start = (last_dt - timedelta(days=359)).isoformat()
    p180_end = (last_dt - timedelta(days=180)).isoformat()

    def _muscle_shares(start_d: str, end_d: str) -> tuple[dict[str, float], float]:
        counts: dict[str, float] = defaultdict(float)
        tot = 0.0
        for s in sessions:
            if start_d <= s["date"] <= end_d:
                for r in s["rows"]:
                    if not r.get("is_qualifying_resistance"):
                        continue
                    spec = get_exercise_spec(r["exercise"])
                    for m, sh in spec.primary.items():
                        if m != "Other / Unclassified":
                            counts[m] += sh
                            tot += sh
        return counts, tot

    cur_m_cnt, cur_m_tot = _muscle_shares(r180_start, last_date_str)
    prev_m_cnt, prev_m_tot = _muscle_shares(p180_start, p180_end)
    if cur_m_tot >= 100 and prev_m_tot >= 100:
        diffs = []
        for m in set(cur_m_cnt) | set(prev_m_cnt):
            c_pct = (cur_m_cnt.get(m, 0.0) / cur_m_tot) * 100.0
            p_pct = (prev_m_cnt.get(m, 0.0) / prev_m_tot) * 100.0
            diffs.append((m, round(c_pct - p_pct, 1), round(p_pct, 1), round(c_pct, 1)))
        gainer = max(diffs, key=lambda x: x[1])
        loser = min(diffs, key=lambda x: x[1])
        insights.append({
            "id": "muscle-shift-180d",
            "category": "Muscle Shift",
            "headline": f"Emphasis shift: {gainer[0]} (+{gainer[1]} pp) vs {loser[0]} ({loser[1]} pp)",
            "numbers": f"{gainer[0]}: {gainer[2]}% -> {gainer[3]}% | {loser[0]}: {loser[2]}% -> {loser[3]}%",
            "period": f"{r180_start}..{last_date_str} vs {p180_start}..{p180_end}",
            "interpretation": "Measured as share of total direct resistance sets across equal 180-day windows.",
            "target_tab": "muscles",
            "target_label": "Compare Muscle Priorities",
        })

    # 4. Weekday specialization (day-of-week × muscle group)
    wd_muscle: dict[tuple[int, str], set[str]] = defaultdict(set)
    muscle_all_days: dict[str, set[str]] = defaultdict(set)
    for s in sessions:
        for r in s["rows"]:
            if not r.get("is_qualifying_resistance"):
                continue
            spec = get_exercise_spec(r["exercise"])
            for m in spec.primary:
                if m != "Other / Unclassified":
                    wd_muscle[(s["weekday"], m)].add(s["date"])
                    muscle_all_days[m].add(s["date"])
    best_wd = None
    for (wd, m), ds in wd_muscle.items():
        tot_days = len(muscle_all_days[m])
        if tot_days >= 30:
            share = len(ds) / tot_days
            if best_wd is None or share > best_wd["share"]:
                best_wd = {"weekday": _WEEKDAYS[wd], "muscle": m, "days": len(ds), "total": tot_days, "share": share}
    if best_wd and best_wd["share"] > 0.20:
        pct = round(best_wd["share"] * 100, 1)
        insights.append({
            "id": "weekday-muscle-pattern",
            "category": "Schedule",
            "headline": f"{best_wd['weekday']}s anchor {best_wd['muscle']} ({pct}% of {best_wd['muscle']} days)",
            "numbers": f"{best_wd['days']} of {best_wd['total']} training days targeting {best_wd['muscle']}",
            "period": f"All Time ({first_date_str} to {last_date_str})",
            "interpretation": f"Your weekly schedule shows a clear concentration of {best_wd['muscle']} work on {best_wd['weekday']}s compared to a uniform 14.3% baseline.",
            "target_tab": "calendar",
            "target_label": "Open Weekday Matrix",
        })

    # 5. Recent 90-day volume & frequency vs prior 90 days
    r90_start = (last_dt - timedelta(days=89)).isoformat()
    p90_start = (last_dt - timedelta(days=179)).isoformat()
    p90_end = (last_dt - timedelta(days=90)).isoformat()
    r90_s = [s for s in sessions if r90_start <= s["date"] <= last_date_str]
    p90_s = [s for s in sessions if p90_start <= s["date"] <= p90_end]
    if r90_s and p90_s:
        r_wk = len(r90_s) / (90.0 / 7.0)
        p_wk = len(p90_s) / (90.0 / 7.0)
        r_sets_wk = sum(s["resistance_sets"] for s in r90_s) / (90.0 / 7.0)
        p_sets_wk = sum(s["resistance_sets"] for s in p90_s) / (90.0 / 7.0)
        freq_chg = ((r_wk - p_wk) / p_wk * 100.0) if p_wk > 0 else 0.0
        vol_chg = ((r_sets_wk - p_sets_wk) / p_sets_wk * 100.0) if p_sets_wk > 0 else 0.0
        insights.append({
            "id": "recent-90d-pace",
            "category": "Volume & Frequency",
            "headline": f"Last 90d pace: {r_wk:.2f} sessions/wk ({freq_chg:+.1f}% vs prior 90d)",
            "numbers": f"{len(r90_s)} vs {len(p90_s)} sessions | {r_sets_wk:.1f} vs {p_sets_wk:.1f} sets/wk ({vol_chg:+.1f}%)",
            "period": f"{r90_start}..{last_date_str} vs {p90_start}..{p90_end}",
            "interpretation": "Equal 90-day window comparison avoiding incomplete-calendar-period bias.",
            "target_tab": "overview",
            "target_label": "View Activity Timeline",
        })

    # 6. Strongest sustained improvement in a well-observed weighted exercise (>= 25 sessions, >= 365 days)
    ex_sums = analytics_bundle["exercises"]
    qualified_gains = [
        info for info in ex_sums.values()
        if info["modality"] == "weighted_resistance"
        and info["sessions"] >= 25
        and info["span_days"] >= 365
        and info["pct_gain_median3"] is not None
        and info["pct_gain_median3"] > 0
    ]
    if qualified_gains:
        top_gain = max(qualified_gains, key=lambda x: x["pct_gain_median3"])
        insights.append({
            "id": "strongest-improvement",
            "category": "Strength",
            "headline": f"Strongest sustained e1RM gain: {top_gain['exercise']} (+{top_gain['pct_gain_median3']}%)",
            "numbers": f"+{top_gain['abs_gain_median3']} kg median-3 e1RM across {top_gain['sessions']} sessions (peak {top_gain['highest_e1rm']} kg)",
            "period": f"{top_gain['first_date']} to {top_gain['last_date']}",
            "interpretation": "Compares the median of the first 3 logged sessions against the median of the most recent 3 sessions.",
            "target_tab": "strength",
            "target_exercise": top_gain["exercise"],
            "target_label": f"Inspect {top_gain['exercise']}",
        })

    # 7. PR cadence & plateau detection
    pr_events = analytics_bundle["prs"]["events"]
    r180_prs = [e for e in pr_events if r180_start <= e["date"] <= last_date_str]
    p180_prs = [e for e in pr_events if p180_start <= e["date"] <= p180_end]
    insights.append({
        "id": "pr-cadence",
        "category": "Personal Records",
        "headline": f"PR cadence: {len(r180_prs)} PR events in last 180d (vs {len(p180_prs)} prior 180d)",
        "numbers": f"{len(pr_events)} total post-baseline PRs recorded across all metrics",
        "period": f"{r180_start}..{last_date_str} vs {p180_start}..{p180_end}",
        "interpretation": "Counts Weight, e1RM, Volume, Bodyweight Rep, and Duration improvements beyond each exercise's initial baseline.",
        "target_tab": "strength",
        "target_label": "View PR Timeline",
    })

    # Plateau check: high-frequency exercise (>= 30 sessions, active in last 90 days) with longest time since last e1RM/weight PR
    plateau_candidates = []
    for ex, info in ex_sums.items():
        if info["sessions"] >= 30 and info["last_date"] >= r90_start and info["last_pr_date"]:
            days_no_pr = (last_dt - date.fromisoformat(info["last_pr_date"])).days
            if days_no_pr >= 180:
                plateau_candidates.append((ex, days_no_pr, info))
    if plateau_candidates:
        p_ex, p_days, p_info = max(plateau_candidates, key=lambda x: x[1])
        insights.append({
            "id": "longest-plateau",
            "category": "Personal Records",
            "headline": f"Sustained plateau: {p_ex} ({p_days} days since last recorded PR)",
            "numbers": f"Last PR on {p_info['last_pr_date']} | {p_info['sessions']} total sessions, active through {p_info['last_date']}",
            "period": f"Through {last_date_str}",
            "interpretation": "Frequently performed recently without surpassing earlier recorded Weight, e1RM, or Volume marks.",
            "target_tab": "strength",
            "target_exercise": p_ex,
            "target_label": f"Inspect {p_ex}",
        })

    # 8. Training style & rep-range shift across years (first vs last year)
    yr_rep_buckets: dict[int, Counter] = defaultdict(Counter)
    yr_styles: dict[int, Counter] = defaultdict(Counter)
    for s in sessions:
        yr_styles[s["year"]][s["style"]] += 1
        for r in s["rows"]:
            if r.get("is_qualifying_resistance") and r["reps"] > 0:
                b = rep_range_bucket(r["reps"])
                if b:
                    yr_rep_buckets[s["year"]][b] += 1

    rep_years = sorted(y for y, c in yr_rep_buckets.items() if sum(c.values()) >= 20)
    if len(rep_years) >= 2:
        y0, y1 = rep_years[0], rep_years[-1]
        t0 = sum(yr_rep_buckets[y0].values())
        t1 = sum(yr_rep_buckets[y1].values())
        low0 = round((yr_rep_buckets[y0]["1-5"] + yr_rep_buckets[y0]["6-8"]) / t0 * 100, 1)
        low1 = round((yr_rep_buckets[y1]["1-5"] + yr_rep_buckets[y1]["6-8"]) / t1 * 100, 1)
        high0 = round((yr_rep_buckets[y0]["13-20"] + yr_rep_buckets[y0]["21+"]) / t0 * 100, 1)
        high1 = round((yr_rep_buckets[y1]["13-20"] + yr_rep_buckets[y1]["21+"]) / t1 * 100, 1)
        direction = "toward 1-8 reps" if low1 > low0 else "toward higher reps (13+)" if high1 > high0 else "across rep ranges"
        insights.append({
            "id": "rep-range-shift",
            "category": "Program Evolution",
            "headline": f"Repetition profile shifted {direction} (1-8 reps: {low0}% in {y0} -> {low1}% in {y1})",
            "numbers": f"1-8 rep sets: {low0}% -> {low1}% | 13+ rep sets: {high0}% -> {high1}%",
            "period": f"{y0} vs {y1}",
            "interpretation": "Measured independently from logged repetitions across all qualifying resistance sets.",
            "target_tab": "patterns",
            "target_label": "Explore Training Patterns",
        })

    # 9. Valid session duration trend across years (first vs last year)
    yr_durs: dict[int, list[float]] = defaultdict(list)
    for s in sessions:
        if s["duration_valid"]:
            yr_durs[s["year"]].append(s["duration_min"])
    dur_years = sorted(y for y, ds in yr_durs.items() if len(ds) >= 5)
    if len(dur_years) >= 2:
        y0, y1 = dur_years[0], dur_years[-1]
        m0 = statistics.median(yr_durs[y0])
        m1 = statistics.median(yr_durs[y1])
        max_thr = dataset.audit.get("max_valid_duration_min", 180)
        min_thr = dataset.audit.get("min_valid_duration_min", 1)
        insights.append({
            "id": "duration-trend",
            "category": "Efficiency",
            "headline": f"Median valid session duration: {m0:.0f}m ({y0}) -> {m1:.0f}m ({y1})",
            "numbers": f"{y0} mean {statistics.mean(yr_durs[y0]):.1f}m (n={len(yr_durs[y0])}) vs {y1} mean {statistics.mean(yr_durs[y1]):.1f}m (n={len(yr_durs[y1])})",
            "period": f"{y0} vs {y1} (valid-duration sessions only)",
            "interpretation": f"Excludes flagged duration outliers (>{max_thr:.0f}m or <{min_thr:.0f}m) so timer-left-running sessions do not skew session length.",
            "target_tab": "patterns",
            "target_label": "Inspect Duration & Density",
        })

    # 10. Most consistently performed exercise by active months
    ex_months: dict[str, set[str]] = defaultdict(set)
    for s in sessions:
        for ex in s["exercises"]:
            ex_months[ex].add(s["month"])
    if ex_months:
        top_con_ex, top_months = max(ex_months.items(), key=lambda x: (len(x[1]), ex_sums[x[0]]["sessions"]))
        total_active_months = len({s["month"] for s in sessions})
        insights.append({
            "id": "most-consistent-exercise",
            "category": "Exercise Selection",
            "headline": f"Most persistent staple: {top_con_ex} ({len(top_months)} of {total_active_months} active months)",
            "numbers": f"{ex_sums[top_con_ex]['sessions']} sessions, {ex_sums[top_con_ex]['total_sets']} total sets",
            "period": f"All Time ({first_date_str} to {last_date_str})",
            "interpretation": "Appears across more distinct calendar months than any other exercise in your log.",
            "target_tab": "strength",
            "target_exercise": top_con_ex,
            "target_label": f"Open {top_con_ex}",
        })

    return insights
