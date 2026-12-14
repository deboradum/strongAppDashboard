"""Automated verification tests for Strong training analytics."""

from __future__ import annotations

import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from analytics import compute_muscle_metrics, detect_all_prs, epley_1rm, run_full_analytics
from config import EXERCISE_CLASSIFICATION_OVERRIDES
from data_loader import load_strong_csv, parse_duration_seconds
from exercise_mapping import EXERCISE_MAP, get_exercise_spec, load_custom_mappings
from html_builder import build_dashboard_html
from insights import generate_insights


class TestStrongAnalytics(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.csv_path = ROOT / "strong.csv"
        cls.dataset = load_strong_csv(cls.csv_path)

    def test_duration_parsing(self) -> None:
        self.assertEqual(parse_duration_seconds("43m"), 43 * 60)
        self.assertEqual(parse_duration_seconds("1h 11m"), 3600 + 11 * 60)
        self.assertEqual(parse_duration_seconds("415h"), 415 * 3600)
        self.assertEqual(parse_duration_seconds("11s"), 11)
        self.assertEqual(parse_duration_seconds("0s"), 0)
        self.assertEqual(parse_duration_seconds("1h 2m 3s"), 3723)
        self.assertIsNone(parse_duration_seconds(""))

    def test_session_and_yearly_counts(self) -> None:
        self.assertEqual(self.dataset.raw_row_count, 17947)
        self.assertEqual(self.dataset.audit["sessions_loaded"], 988)
        self.assertEqual(self.dataset.audit["distinct_logged_dates"], 963)
        cov = {c["year"]: c["sessions"] for c in self.dataset.audit["coverage_by_year"]}
        self.assertEqual(cov, {2022: 276, 2023: 168, 2024: 184, 2025: 181, 2026: 179})

    def test_rating_extraction_and_exclusion(self) -> None:
        self.assertEqual(len(self.dataset.ratings), 189)
        rating_vals = [r["rating"] for r in self.dataset.ratings]
        self.assertTrue(all(2 <= v <= 5 for v in rating_vals))
        self.assertTrue(all(r["date"] >= "2025-10-13" for r in self.dataset.ratings))
        self.assertFalse(any(s["exercise"] == "Rating" for s in self.dataset.sets))

    def test_exercise_mapping_completeness_and_muscle_attribution(self) -> None:
        with self.csv_path.open(newline="", encoding="utf-8-sig") as f:
            csv_exercises = {r["Exercise Name"].strip() for r in csv.DictReader(f)}
        self.assertEqual(len(csv_exercises), 161)
        self.assertTrue(csv_exercises.issubset(set(EXERCISE_MAP.keys())))

        muscles = compute_muscle_metrics(self.dataset.sessions)
        total_res_sets = sum(s["resistance_sets"] for s in self.dataset.sessions)
        self.assertAlmostEqual(muscles["total_direct_sets"], float(total_res_sets), places=4)

    def test_duration_anomalies_flagged(self) -> None:
        flagged = {a["session_id"]: a for a in self.dataset.audit["duration_anomalies"]}
        self.assertIn("2024-05-11 09:34:08", flagged)  # 415h
        self.assertIn("2025-07-26 10:43:22", flagged)  # 241h 55m
        self.assertIn("2025-09-18 13:41:12", flagged)  # 11s
        # Flagged sessions remain accessible in dataset.sessions
        self.assertEqual(len(self.dataset.sessions), 988)

    def test_pr_detection_rules(self) -> None:
        self.assertAlmostEqual(epley_1rm(100.0, 1), 100.0)
        self.assertAlmostEqual(epley_1rm(100.0, 6), 120.0)

        # Synthetic sessions: baseline, tie (no PR), valid PR, 0-rep attempt (ignored)
        fake_sessions = [
            {
                "id": "2024-01-01 10:00:00",
                "date": "2024-01-01",
                "year": 2024,
                "month": "2024-01",
                "rows": [
                    {
                        "exercise": "Bench Press (Barbell)",
                        "modality": "weighted_resistance",
                        "weight": 100.0,
                        "reps": 5,
                        "seconds": 0.0,
                        "is_qualifying_resistance": True,
                    }
                ],
            },
            {
                "id": "2024-01-08 10:00:00",
                "date": "2024-01-08",
                "year": 2024,
                "month": "2024-01",
                "rows": [
                    {
                        "exercise": "Bench Press (Barbell)",
                        "modality": "weighted_resistance",
                        "weight": 100.0,
                        "reps": 5,
                        "seconds": 0.0,
                        "is_qualifying_resistance": True,
                    }
                ],
            },
            {
                "id": "2024-01-15 10:00:00",
                "date": "2024-01-15",
                "year": 2024,
                "month": "2024-01",
                "rows": [
                    {
                        "exercise": "Bench Press (Barbell)",
                        "modality": "weighted_resistance",
                        "weight": 130.0,
                        "reps": 0,
                        "seconds": 0.0,
                        "is_qualifying_resistance": False,
                    }
                ],
            },
            {
                "id": "2024-01-22 10:00:00",
                "date": "2024-01-22",
                "year": 2024,
                "month": "2024-01",
                "rows": [
                    {
                        "exercise": "Bench Press (Barbell)",
                        "modality": "weighted_resistance",
                        "weight": 105.0,
                        "reps": 5,
                        "seconds": 0.0,
                        "is_qualifying_resistance": True,
                    }
                ],
            },
        ]
        res = detect_all_prs(fake_sessions)
        w_events = [e for e in res["events"] if e["metric"] == "weight"]
        self.assertEqual(len(w_events), 1)
        self.assertEqual(w_events[0]["date"], "2024-01-22")
        self.assertEqual(w_events[0]["prev_best"], 100.0)
        self.assertEqual(w_events[0]["new_best"], 105.0)

        # Also check real Bench Press max weight ignores 130kg x 0 reps
        real_prs = detect_all_prs(self.dataset.sessions)
        self.assertLess(real_prs["current_bests"]["Bench Press (Barbell)"]["weight"], 130.0)

    def test_general_purpose_semicolon_csv_and_fallback_mapping(self) -> None:
        """Verify arbitrary Strong exports (semicolon delim, reverse order, W/D sets, RPE, unseen exercises)."""
        csv_content = "\n".join([
            "Date;Workout Name;Duration;Exercise Name;Set Order;Weight;Weight Unit;Reps;RPE;Notes",
            "2025-03-10 18:00:00;Pull Day;1:05:00;Deadlift (Barbell);1;140,5;lbs;5;8.5;",
            "2025-03-10 18:00:00;Pull Day;1:05:00;Custom Cable Row;D;50;lbs;12;;drop",
            "2025-03-10 18:00:00;Pull Day;1:05:00;Custom Cable Row;Rest Timer;0;lbs;0;;",
            "2025-03-03 18:00:00;Pull Day;55m;Deadlift (Barbell);W;100;lbs;5;;",
            "2025-03-03 18:00:00;Pull Day;55m;Deadlift (Barbell);1;135;lbs;5;8;",
            "2025-03-03 18:00:00;Pull Day;55m;Mystery Z99;1;20;lbs;10;;",
        ])
        with tempfile.TemporaryDirectory() as tmp:
            csv_p = Path(tmp) / "other_user.csv"
            out_p = Path(tmp) / "out.html"
            csv_p.write_text(csv_content, encoding="utf-8")

            ds = load_strong_csv(csv_p)
            self.assertEqual(ds.audit["sessions_loaded"], 2)
            # Sorted chronologically even though CSV was newest-first
            self.assertEqual(ds.sessions[0]["date"], "2025-03-03")
            self.assertEqual(ds.sessions[1]["date"], "2025-03-10")
            self.assertEqual(ds.audit["detected_weight_unit"], "lbs")
            self.assertEqual(ds.audit["rpe_non_empty_rows"], 2)
            self.assertEqual(ds.audit["rating_rows"], 0)
            self.assertEqual(ds.sessions[1]["duration_min"], 65.0)
            # Rest Timer row skipped; Custom Cable Row keyword-inferred; Mystery Z99 left unclassified
            self.assertEqual(len(ds.sets), 5)
            self.assertEqual([u["exercise"] for u in ds.audit["unclassified_exercises"]], ["Mystery Z99"])
            self.assertEqual([i["exercise"] for i in ds.audit["inferred_exercises"]], ["Custom Cable Row"])

            ab = run_full_analytics(ds)
            ins = generate_insights(ds, ab)
            html_file = build_dashboard_html(ds, ins, out_p, weight_unit="lbs", title="Custom Log")
            html_txt = html_file.read_text(encoding="utf-8")
            self.assertIn("Custom Log", html_txt)
            self.assertNotIn("2022–2026", html_txt)
            self.assertNotIn("988 / 988", html_txt)

    def test_custom_mapping_file_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mp = Path(tmp) / "map.json"
            mp.write_text(json.dumps({
                "Mystery Z99": {
                    "primary": {"Calves": 1.0},
                    "modality": "weighted_resistance",
                    "movement_pattern": "legs",
                }
            }), encoding="utf-8")
            try:
                cnt = load_custom_mappings(mp)
                self.assertEqual(cnt, 1)
                sp = get_exercise_spec("Mystery Z99")
                self.assertFalse(sp.unclassified)
                self.assertEqual(sp.primary, {"Calves": 1.0})
            finally:
                EXERCISE_CLASSIFICATION_OVERRIDES.pop("Mystery Z99", None)


if __name__ == "__main__":
    unittest.main()
