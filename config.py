"""Configuration defaults and editable overrides for Strong training analytics."""

from __future__ import annotations

DEFAULT_MIN_VALID_DURATION_MIN: float = 1.0
DEFAULT_MAX_VALID_DURATION_MIN: float = 180.0
DEFAULT_WEIGHT_UNIT: str = "kg"
DEFAULT_EPLEY_MAX_REPS: int = 12
DEFAULT_EPLEY_MIN_REPS: int = 1
DEFAULT_SECONDARY_WEIGHT: float = 0.5
DEFAULT_PR_MIN_REPS: int = 1

REP_RANGE_BUCKETS: list[tuple[str, int, int | None]] = [
    ("1-5", 1, 5),
    ("6-8", 6, 8),
    ("9-12", 9, 12),
    ("13-20", 13, 20),
    ("21+", 21, None),
]

MUSCLE_GROUPS: list[str] = [
    "Chest",
    "Front Delts",
    "Side Delts",
    "Rear Delts",
    "Biceps",
    "Triceps",
    "Lats",
    "Upper/Mid Back",
    "Lower Back",
    "Quads",
    "Hamstrings",
    "Glutes",
    "Adductors",
    "Calves",
    "Abdominals/Core",
    "Forearms/Grip",
    "Other / Unclassified",
]

# Restrained, cohesive terminal-grade palette consistent across every chart.
MUSCLE_COLORS: dict[str, str] = {
    "Chest": "#4F8EF7",
    "Front Delts": "#7C6FF6",
    "Side Delts": "#9D8DF7",
    "Rear Delts": "#B9A8F9",
    "Biceps": "#2CC4A6",
    "Triceps": "#38BDF8",
    "Lats": "#E6A23C",
    "Upper/Mid Back": "#F59E0B",
    "Lower Back": "#D97706",
    "Quads": "#EC6B6B",
    "Hamstrings": "#E85D9E",
    "Glutes": "#F472B6",
    "Adductors": "#C084FC",
    "Calves": "#FB7185",
    "Abdominals/Core": "#6EE7B7",
    "Forearms/Grip": "#94A3B8",
    "Other / Unclassified": "#64748B",
}

WORKOUT_CATEGORIES: list[str] = [
    "Chest",
    "Arms",
    "Shoulders",
    "Back",
    "Legs",
    "Core",
    "Full Body",
    "Cardio",
    "Mixed / Other",
]

WORKOUT_CATEGORY_COLORS: dict[str, str] = {
    "Chest": "#4F8EF7",
    "Arms": "#2CC4A6",
    "Shoulders": "#8B7DF8",
    "Back": "#E6A23C",
    "Legs": "#EC6B6B",
    "Core": "#6EE7B7",
    "Full Body": "#38BDF8",
    "Cardio": "#F472B6",
    "Mixed / Other": "#94A3B8",
}

# Editable session-level duration overrides:
# Map exact session timestamp ("YYYY-MM-DD HH:MM:SS") -> True (force valid) or False (force invalid).
DURATION_OVERRIDE_SESSIONS: dict[str, bool] = {}

# Editable exercise classification overrides:
# Map trimmed Exercise Name -> dict with keys: primary, secondary, modality, movement_pattern, equipment, notes.
EXERCISE_CLASSIFICATION_OVERRIDES: dict[str, dict] = {}
