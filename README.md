# Strong Training Analytics Dashboard

A standalone, offline-capable interactive strength training analytics terminal generated in Python from any [Strong](https://www.strong.app/) CSV workout export.

## Project Structure

```text
strongAppDashboard/
├── strong.csv              # Example Strong CSV export
├── config.py               # Thresholds, muscle palette, and editable overrides
├── exercise_mapping.py     # Explicit anatomical mapping + keyword fallback classifier
├── data_loader.py          # CSV ingestion (comma/semicolon/tab), duration & date parsing
├── analytics.py            # Streaks, gaps, PR engine, muscle exposure, and summaries
├── insights.py             # Deterministic historical insights engine
├── html_builder.py         # Bundles Plotly.js, CSS, JS, and JSON into standalone HTML
├── generate_dashboard.py   # CLI entrypoint
├── frontend/
│   ├── styles.css          # Dark terminal styling
│   └── app.js              # Interactive filtering, charts, calendar, and modals
├── tests/
│   └── test_analytics.py   # Automated verification tests
├── requirements.txt
├── README.md
└── dashboard.html          # Generated standalone dashboard
```

## Installation & Usage

1. Install dependencies (only `plotly` is required so `plotly.min.js` can be bundled offline):

```bash
pip install -r requirements.txt
```

2. Generate the standalone dashboard from **any** Strong CSV export:

```bash
python generate_dashboard.py --input path/to/your_strong_export.csv --output dashboard.html
```

Optional CLI flags:
- `--mapping-file custom_mappings.json`: JSON file adding or overriding exercise-to-muscle mappings without editing Python files.
- `--title "My Training Log"`: Custom dashboard title shown in the browser tab and sidebar.
- `--max-duration-minutes 180`: Flag sessions longer than this threshold as duration outliers (default `180`).
- `--min-duration-minutes 1`: Flag sessions shorter than this threshold as duration outliers (default `1`).
- `--weight-unit kg|lbs`: Display weight unit label without converting raw logged numbers (auto-detected from `Weight Unit` or `Weight (kg)`/`Weight (lbs)` columns when present; defaults to `kg`).

3. Open `dashboard.html` directly in any modern browser (Safari, Chrome, Firefox, Edge). No server or internet connection is required.

## Automated Tests

```bash
python -m unittest discover -s tests -v
```

## Supported Strong CSV Formats & Data Rules

- **CSV Dialects & Columns**: Auto-detects comma (`,`), semicolon (`;`), or tab delimiters, decimal commas (`82,5`), chronological or reverse-chronological exports, `Duration` / `Workout Duration` (`1h 11m`, `43m`, `1:05:00`, or seconds), `Weight (kg)` / `Weight (lbs)` / `Weight Unit`, and Strong `Set Order` tags (`W` warmup, `D` dropset, `F` failure, skipping `Rest Timer`/`Note` rows).
- **Session Reconstruction**: Rows sharing the exact `Date` timestamp belong to the same session. Original row order is preserved. Distinct calendar dates are tracked separately from session count when multiple sessions occur on the same day.
- **Optional `Rating` Exercise**: If an export contains `Rating` rows (subjective session rating in `Reps`), they are extracted to session metadata and excluded from sets, tonnage, muscle volume, and PRs. Exports without `Rating` rows handle the Ratings panel cleanly.
- **Muscle Attribution**: Standard Strong exercises are explicitly mapped in `exercise_mapping.py` so primary muscle shares sum to `1.0` per set. Unseen exercises with recognizable anatomical keywords are auto-classified transparently (`inferred`), while opaque/ambiguous names remain visibly `Other / Unclassified` in **Data Quality** until overridden.
- **Personal Records & Epley 1RM**:
  - `estimated_1RM = weight * (1 + reps / 30)` (with `estimated_1RM = weight` at `1` rep), restricted to `weighted_resistance` sets within the configurable rep window (default `1–12`).
  - Failed attempts (`weight > 0, reps == 0`) are excluded from PRs and tonnage.
  - Weighted bodyweight movements (`Pull Up`, `Chin Up`, `Triceps Dip`, `Dip`) are labeled as **added external load** and omitted from total-system 1RM estimates.
  - The first recorded performance establishes a lift's baseline and is not counted as an improvement PR event; ties do not trigger new PRs.
- **Duration Outliers**: Sessions outside `[1m, 180m]` are flagged and excluded from duration totals, averages, and set-density metrics while remaining browsable in Workout Explorer and Data Quality.

## Customizing Classifications (`--mapping-file`)

Create a JSON file (for example `custom_mappings.json`) to map any gym-specific or custom exercise names:

```json
{
  "My Custom Chest Machine": {
    "primary": {"Chest": 1.0},
    "secondary": {"Triceps": 0.5, "Front Delts": 0.5},
    "modality": "weighted_resistance",
    "movement_pattern": "push",
    "equipment": "machine"
  }
}
```

Then run:

```bash
python generate_dashboard.py --input strong.csv --output dashboard.html --mapping-file custom_mappings.json
```

You can also edit `EXERCISE_CLASSIFICATION_OVERRIDES` or `DURATION_OVERRIDE_SESSIONS` directly in `config.py`.

## Limitations

- Strong CSV exports that omit `Weight Unit` do not specify `kg` vs `lbs`, per-set timestamps, rest intervals, or user bodyweight; unilateral weights are logged as recorded without guessing per-side vs combined totals.
- Boundary years with partial calendar coverage are automatically flagged as incomplete in coverage tables and charts.
- Observational metrics (muscle spacing, inactivity gaps, subjective ratings) are descriptive only and do not establish physiological recovery, injury causes, or causation.
