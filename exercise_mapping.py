"""Explicit exercise-to-muscle and workout-category mappings."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from config import EXERCISE_CLASSIFICATION_OVERRIDES


@dataclass(frozen=True)
class ExerciseSpec:
    name: str
    primary: dict[str, float]
    secondary: dict[str, float] = field(default_factory=dict)
    modality: str = "weighted_resistance"  # weighted_resistance | weighted_bodyweight | bodyweight | timed_hold | cardio | rating | non_exercise
    movement_pattern: str = "other"        # push | pull | legs | core | cardio | other
    equipment: str = "other"               # barbell | dumbbell | cable | machine | plate_loaded | smith_machine | bodyweight | band | cardio | other
    is_unilateral: bool = False
    duration_in_reps: bool = False         # True when Reps column actually logs hold duration in seconds
    unclassified: bool = False
    inferred: bool = False
    notes: str = ""


def _spec(
    name: str,
    primary: dict[str, float],
    secondary: dict[str, float] | None = None,
    modality: str = "weighted_resistance",
    movement_pattern: str = "other",
    equipment: str = "other",
    is_unilateral: bool = False,
    duration_in_reps: bool = False,
    unclassified: bool = False,
    notes: str = "",
) -> tuple[str, ExerciseSpec]:
    total_primary = sum(primary.values())
    if abs(total_primary - 1.0) > 1e-6:
        raise ValueError(f"Primary allocation for {name!r} must sum to 1.0, got {total_primary}")
    return name, ExerciseSpec(
        name=name,
        primary=primary,
        secondary=secondary or {},
        modality=modality,
        movement_pattern=movement_pattern,
        equipment=equipment,
        is_unilateral=is_unilateral,
        duration_in_reps=duration_in_reps,
        unclassified=unclassified,
        notes=notes,
    )


EXERCISE_MAP: dict[str, ExerciseSpec] = dict([
    # --- Chest ---
    _spec("Bench Press (Barbell)", {"Chest": 1.0}, {"Triceps": 0.5, "Front Delts": 0.5}, "weighted_resistance", "push", "barbell"),
    _spec("Bench Press (Dumbbell)", {"Chest": 1.0}, {"Triceps": 0.5, "Front Delts": 0.5}, "weighted_resistance", "push", "dumbbell"),
    _spec("Bench Press (Smith Machine)", {"Chest": 1.0}, {"Triceps": 0.5, "Front Delts": 0.5}, "weighted_resistance", "push", "smith_machine"),
    _spec("Decline Bench Press (Barbell)", {"Chest": 1.0}, {"Triceps": 0.5, "Front Delts": 0.35}, "weighted_resistance", "push", "barbell"),
    _spec("Iso-lateral Horizontal Bench Press", {"Chest": 1.0}, {"Triceps": 0.5, "Front Delts": 0.5}, "weighted_resistance", "push", "plate_loaded"),
    _spec("Chest Press (Machine)", {"Chest": 1.0}, {"Triceps": 0.5, "Front Delts": 0.5}, "weighted_resistance", "push", "machine"),
    _spec("Chest Press (Plate Loaded)", {"Chest": 1.0}, {"Triceps": 0.5, "Front Delts": 0.5}, "weighted_resistance", "push", "plate_loaded"),
    _spec("Iso-Lateral Chest Press (Machine)", {"Chest": 1.0}, {"Triceps": 0.5, "Front Delts": 0.5}, "weighted_resistance", "push", "machine"),
    _spec("Weight Chest Press (?)", {"Chest": 1.0}, {"Triceps": 0.5, "Front Delts": 0.5}, "weighted_resistance", "push", "machine", notes="Custom equipment name preserved as logged"),
    _spec("Incline Bench Press (Barbell)", {"Chest": 0.75, "Front Delts": 0.25}, {"Triceps": 0.5}, "weighted_resistance", "push", "barbell"),
    _spec("Incline Bench Press (Dumbbell)", {"Chest": 0.75, "Front Delts": 0.25}, {"Triceps": 0.5}, "weighted_resistance", "push", "dumbbell"),
    _spec("Incline Bench Press (Machine)", {"Chest": 0.75, "Front Delts": 0.25}, {"Triceps": 0.5}, "weighted_resistance", "push", "machine"),
    _spec("Incline Bench Press (Smith Machine)", {"Chest": 0.75, "Front Delts": 0.25}, {"Triceps": 0.5}, "weighted_resistance", "push", "smith_machine"),
    _spec("Incline Chest Press (Machine)", {"Chest": 0.75, "Front Delts": 0.25}, {"Triceps": 0.5}, "weighted_resistance", "push", "machine"),
    _spec("Chest Fly", {"Chest": 1.0}, {"Front Delts": 0.3}, "weighted_resistance", "push", "machine"),
    _spec("Chest Fly (Band)", {"Chest": 1.0}, {"Front Delts": 0.3}, "weighted_resistance", "push", "band"),
    _spec("Chest Fly (Basic Fit)", {"Chest": 1.0}, {"Front Delts": 0.3}, "weighted_resistance", "push", "machine"),
    _spec("Chest Fly (Dumbbell)", {"Chest": 1.0}, {"Front Delts": 0.3}, "weighted_resistance", "push", "dumbbell"),
    _spec("Chest Fly(Clubsportive)", {"Chest": 1.0}, {"Front Delts": 0.3}, "weighted_resistance", "push", "machine"),
    _spec("Incline Chest Fly (Dumbbell)", {"Chest": 0.8, "Front Delts": 0.2}, {}, "weighted_resistance", "push", "dumbbell"),
    _spec("Cable Crossover", {"Chest": 1.0}, {"Front Delts": 0.3}, "weighted_resistance", "push", "cable"),
    _spec("Upward Cable Crossover", {"Chest": 0.8, "Front Delts": 0.2}, {}, "weighted_resistance", "push", "cable"),
    _spec("One Arm Upward Cable", {"Chest": 0.8, "Front Delts": 0.2}, {}, "weighted_resistance", "push", "cable", is_unilateral=True),
    _spec("Chest Dip", {"Chest": 0.65, "Triceps": 0.35}, {"Front Delts": 0.4}, "bodyweight", "push", "bodyweight"),
    _spec("Push Up", {"Chest": 1.0}, {"Triceps": 0.5, "Front Delts": 0.4}, "bodyweight", "push", "bodyweight"),
    _spec("Decline Pushups", {"Chest": 0.75, "Front Delts": 0.25}, {"Triceps": 0.5}, "bodyweight", "push", "bodyweight"),
    _spec("Wide Push Up", {"Chest": 1.0}, {"Triceps": 0.4, "Front Delts": 0.4}, "bodyweight", "push", "bodyweight"),
    _spec("Push Up (Half Stability Ball)", {"Chest": 1.0}, {"Triceps": 0.5, "Front Delts": 0.4, "Abdominals/Core": 0.3}, "bodyweight", "push", "bodyweight"),
    _spec("Diamond Push Up", {"Chest": 0.5, "Triceps": 0.5}, {"Front Delts": 0.4}, "bodyweight", "push", "bodyweight"),

    # --- Shoulders ---
    _spec("Overhead Press (Barbell)", {"Front Delts": 1.0}, {"Triceps": 0.5, "Side Delts": 0.35}, "weighted_resistance", "push", "barbell"),
    _spec("Overhead Press (Smith Machine)", {"Front Delts": 1.0}, {"Triceps": 0.5, "Side Delts": 0.35}, "weighted_resistance", "push", "smith_machine"),
    _spec("Seated Overhead Press (Dumbbell)", {"Front Delts": 1.0}, {"Triceps": 0.5, "Side Delts": 0.35}, "weighted_resistance", "push", "dumbbell"),
    _spec("Seated Overhead Press (Smith Machine)", {"Front Delts": 1.0}, {"Triceps": 0.5, "Side Delts": 0.35}, "weighted_resistance", "push", "smith_machine"),
    _spec("Arnold Press (Dumbbell)", {"Front Delts": 0.75, "Side Delts": 0.25}, {"Triceps": 0.5}, "weighted_resistance", "push", "dumbbell"),
    _spec("Shoulder Press (Machine)", {"Front Delts": 1.0}, {"Triceps": 0.5, "Side Delts": 0.35}, "weighted_resistance", "push", "machine"),
    _spec("Shoulder Press (Plate Loaded)", {"Front Delts": 1.0}, {"Triceps": 0.5, "Side Delts": 0.35}, "weighted_resistance", "push", "plate_loaded"),
    _spec("Handstand Push Up", {"Front Delts": 0.7, "Triceps": 0.3}, {"Side Delts": 0.4, "Abdominals/Core": 0.3}, "bodyweight", "push", "bodyweight"),
    _spec("Front Raise (Barbell)", {"Front Delts": 1.0}, {"Side Delts": 0.2}, "weighted_resistance", "push", "barbell"),
    _spec("Front Raise (Dumbbell)", {"Front Delts": 1.0}, {"Side Delts": 0.2}, "weighted_resistance", "push", "dumbbell"),
    _spec("Front Raise (Plate)", {"Front Delts": 1.0}, {"Side Delts": 0.2}, "weighted_resistance", "push", "other"),
    _spec("Lateral Raise (Cable)", {"Side Delts": 1.0}, {"Front Delts": 0.2}, "weighted_resistance", "push", "cable"),
    _spec("Lateral Raise (Dumbbell)", {"Side Delts": 1.0}, {"Front Delts": 0.2}, "weighted_resistance", "push", "dumbbell"),
    _spec("Lateral Raise (Machine)", {"Side Delts": 1.0}, {"Front Delts": 0.2}, "weighted_resistance", "push", "machine"),
    _spec("Lu Raise", {"Side Delts": 0.75, "Front Delts": 0.25}, {"Upper/Mid Back": 0.3}, "weighted_resistance", "push", "dumbbell"),
    _spec("Upright Row (Dumbbell)", {"Side Delts": 0.65, "Upper/Mid Back": 0.35}, {"Front Delts": 0.3, "Biceps": 0.3}, "weighted_resistance", "pull", "dumbbell"),
    _spec("Reverse Fly (Basic Fit)", {"Rear Delts": 1.0}, {"Upper/Mid Back": 0.4}, "weighted_resistance", "pull", "machine"),
    _spec("Reverse Fly (Cable)", {"Rear Delts": 1.0}, {"Upper/Mid Back": 0.4}, "weighted_resistance", "pull", "cable"),
    _spec("Reverse Fly (Dumbbell)", {"Rear Delts": 1.0}, {"Upper/Mid Back": 0.4}, "weighted_resistance", "pull", "dumbbell"),
    _spec("Reverse Fly (Machine)", {"Rear Delts": 1.0}, {"Upper/Mid Back": 0.4}, "weighted_resistance", "pull", "machine"),
    _spec("Rear Delt Bench Dumbbell Raise", {"Rear Delts": 1.0}, {"Upper/Mid Back": 0.4}, "weighted_resistance", "pull", "dumbbell"),

    # --- Biceps ---
    _spec("Bicep Curl (Barbell)", {"Biceps": 1.0}, {"Forearms/Grip": 0.3}, "weighted_resistance", "pull", "barbell"),
    _spec("Bicep Curl (Cable)", {"Biceps": 1.0}, {"Forearms/Grip": 0.3}, "weighted_resistance", "pull", "cable"),
    _spec("Bicep Curl (Dumbbell)", {"Biceps": 1.0}, {"Forearms/Grip": 0.3}, "weighted_resistance", "pull", "dumbbell"),
    _spec("Bicep Curl (Machine)", {"Biceps": 1.0}, {"Forearms/Grip": 0.3}, "weighted_resistance", "pull", "machine"),
    _spec("Bicep Curl (Pressure Cable)", {"Biceps": 1.0}, {"Forearms/Grip": 0.3}, "weighted_resistance", "pull", "cable"),
    _spec("One Arm Bicep Curl (Cable)", {"Biceps": 1.0}, {"Forearms/Grip": 0.3}, "weighted_resistance", "pull", "cable", is_unilateral=True),
    _spec("Preacher Curl (Barbell)", {"Biceps": 1.0}, {"Forearms/Grip": 0.25}, "weighted_resistance", "pull", "barbell"),
    _spec("Preacher Curl (Machine)", {"Biceps": 1.0}, {"Forearms/Grip": 0.25}, "weighted_resistance", "pull", "machine"),
    _spec("Concentration Curl (Dumbbell)", {"Biceps": 1.0}, {"Forearms/Grip": 0.25}, "weighted_resistance", "pull", "dumbbell", is_unilateral=True),
    _spec("Hammer Curl (Barbell)", {"Biceps": 0.8, "Forearms/Grip": 0.2}, {}, "weighted_resistance", "pull", "barbell"),
    _spec("Hammer Curl (Dumbbell)", {"Biceps": 0.8, "Forearms/Grip": 0.2}, {}, "weighted_resistance", "pull", "dumbbell"),

    # --- Triceps ---
    _spec("Skullcrusher (Barbell)", {"Triceps": 1.0}, {}, "weighted_resistance", "push", "barbell"),
    _spec("Skullcrusher (Dumbbell)", {"Triceps": 1.0}, {}, "weighted_resistance", "push", "dumbbell"),
    _spec("One Arm Triceps Pushdown (Cable)", {"Triceps": 1.0}, {}, "weighted_resistance", "push", "cable", is_unilateral=True),
    _spec("Tricep Push down (cable, Rope)", {"Triceps": 1.0}, {}, "weighted_resistance", "push", "cable"),
    _spec("Triceps Pushdown (Cable - Straight Bar)", {"Triceps": 1.0}, {}, "weighted_resistance", "push", "cable"),
    _spec("Cross Triceps Pushdown", {"Triceps": 1.0}, {}, "weighted_resistance", "push", "cable"),
    _spec("Reverse Triceps Pulldown", {"Triceps": 1.0}, {}, "weighted_resistance", "push", "cable"),
    _spec("Triceps Extension", {"Triceps": 1.0}, {}, "weighted_resistance", "push", "cable"),
    _spec("Triceps Extension (Barbell)", {"Triceps": 1.0}, {}, "weighted_resistance", "push", "barbell"),
    _spec("Triceps Extension (Cable)", {"Triceps": 1.0}, {}, "weighted_resistance", "push", "cable"),
    _spec("Triceps Extension (Dumbbell)", {"Triceps": 1.0}, {}, "weighted_resistance", "push", "dumbbell"),
    _spec("Triceps Extension (Machine)", {"Triceps": 1.0}, {}, "weighted_resistance", "push", "machine"),
    _spec("Triceps Dip", {"Triceps": 0.7, "Chest": 0.3}, {"Front Delts": 0.4}, "weighted_bodyweight", "push", "bodyweight", notes="Logged weight is added external load, not total body mass"),
    _spec("Triceps Dip (Ring)", {"Triceps": 0.7, "Chest": 0.3}, {"Front Delts": 0.4}, "bodyweight", "push", "bodyweight"),

    # --- Back (Lats / Upper-Mid Back / Lower Back) ---
    _spec("Pull Up", {"Lats": 1.0}, {"Biceps": 0.5, "Upper/Mid Back": 0.5}, "weighted_bodyweight", "pull", "bodyweight", notes="Logged weight is added external load, not total body mass"),
    _spec("L Pull up", {"Lats": 0.75, "Abdominals/Core": 0.25}, {"Biceps": 0.5, "Upper/Mid Back": 0.4}, "bodyweight", "pull", "bodyweight"),
    _spec("Lat Pulldown (Cable)", {"Lats": 1.0}, {"Biceps": 0.45, "Upper/Mid Back": 0.45}, "weighted_resistance", "pull", "cable"),
    _spec("Lat Pulldown (Cable) (Close Grip)", {"Lats": 1.0}, {"Biceps": 0.5, "Upper/Mid Back": 0.4}, "weighted_resistance", "pull", "cable"),
    _spec("Lat Pulldown (Machine)", {"Lats": 1.0}, {"Biceps": 0.45, "Upper/Mid Back": 0.45}, "weighted_resistance", "pull", "machine"),
    _spec("Lat Pulldown (underhand Grip) (machine", {"Lats": 0.85, "Biceps": 0.15}, {"Upper/Mid Back": 0.4}, "weighted_resistance", "pull", "machine"),
    _spec("Lat Pulldown - Wide Grip (Cable)", {"Lats": 1.0}, {"Upper/Mid Back": 0.5, "Biceps": 0.35}, "weighted_resistance", "pull", "cable"),
    _spec("One Arm Lat Pulldown", {"Lats": 1.0}, {"Biceps": 0.45, "Upper/Mid Back": 0.4}, "weighted_resistance", "pull", "cable", is_unilateral=True),
    _spec("Pullover (Machine)", {"Lats": 1.0}, {"Chest": 0.3, "Triceps": 0.2}, "weighted_resistance", "pull", "machine"),
    _spec("Seated Row (Cable)", {"Upper/Mid Back": 0.65, "Lats": 0.35}, {"Biceps": 0.4, "Rear Delts": 0.35}, "weighted_resistance", "pull", "cable"),
    _spec("Seated Row (Machine)", {"Upper/Mid Back": 0.65, "Lats": 0.35}, {"Biceps": 0.4, "Rear Delts": 0.35}, "weighted_resistance", "pull", "machine"),
    _spec("Seated Wide-Grip Row (Cable)", {"Upper/Mid Back": 0.8, "Rear Delts": 0.2}, {"Lats": 0.35, "Biceps": 0.35}, "weighted_resistance", "pull", "cable"),
    _spec("One Arm Row (Machine)", {"Upper/Mid Back": 0.55, "Lats": 0.45}, {"Biceps": 0.4, "Rear Delts": 0.35}, "weighted_resistance", "pull", "machine", is_unilateral=True),
    _spec("One Arm Row (Plated Machine)", {"Upper/Mid Back": 0.55, "Lats": 0.45}, {"Biceps": 0.4, "Rear Delts": 0.35}, "weighted_resistance", "pull", "plate_loaded", is_unilateral=True),
    _spec("Iso-Lateral Row (Machine)", {"Upper/Mid Back": 0.6, "Lats": 0.4}, {"Biceps": 0.4, "Rear Delts": 0.35}, "weighted_resistance", "pull", "machine"),
    _spec("Incline Row (played Machine)", {"Upper/Mid Back": 0.7, "Lats": 0.3}, {"Rear Delts": 0.4, "Biceps": 0.35}, "weighted_resistance", "pull", "plate_loaded"),
    _spec("Low Pull Basic Machine", {"Lats": 0.5, "Upper/Mid Back": 0.5}, {"Biceps": 0.4}, "weighted_resistance", "pull", "machine"),
    _spec("T Bar Row", {"Upper/Mid Back": 0.65, "Lats": 0.35}, {"Biceps": 0.4, "Rear Delts": 0.35, "Lower Back": 0.25}, "weighted_resistance", "pull", "plate_loaded"),
    _spec("Bent Over Row (Barbell)", {"Upper/Mid Back": 0.6, "Lats": 0.4}, {"Lower Back": 0.4, "Biceps": 0.4, "Rear Delts": 0.35}, "weighted_resistance", "pull", "barbell"),
    _spec("Bent Over One Arm Row (Dumbbell)", {"Lats": 0.55, "Upper/Mid Back": 0.45}, {"Biceps": 0.4, "Rear Delts": 0.3}, "weighted_resistance", "pull", "dumbbell", is_unilateral=True),
    _spec("Pendlay Row (Barbell)", {"Upper/Mid Back": 0.65, "Lats": 0.35}, {"Lower Back": 0.4, "Biceps": 0.4, "Rear Delts": 0.35}, "weighted_resistance", "pull", "barbell"),
    _spec("Push Up Dumbell Rows", {"Upper/Mid Back": 0.5, "Chest": 0.5}, {"Lats": 0.4, "Abdominals/Core": 0.4, "Triceps": 0.3, "Biceps": 0.3}, "weighted_resistance", "other", "dumbbell"),
    _spec("Shrug (Dumbbell)", {"Upper/Mid Back": 1.0}, {"Forearms/Grip": 0.35}, "weighted_resistance", "pull", "dumbbell"),
    _spec("Back Extension (Machine)", {"Lower Back": 1.0}, {"Glutes": 0.4, "Hamstrings": 0.3}, "weighted_resistance", "pull", "machine"),
    _spec("Rope Climb", {"Lats": 0.5, "Biceps": 0.5}, {"Forearms/Grip": 0.5, "Upper/Mid Back": 0.3}, "weighted_bodyweight", "pull", "bodyweight"),

    # --- Legs (Quads / Hamstrings / Glutes / Adductors / Calves) ---
    _spec("Squat (Barbell)", {"Quads": 0.65, "Glutes": 0.35}, {"Lower Back": 0.3, "Abdominals/Core": 0.25}, "weighted_resistance", "legs", "barbell"),
    _spec("Squat (Machine)", {"Quads": 0.7, "Glutes": 0.3}, {}, "weighted_resistance", "legs", "machine"),
    _spec("Squat (Smith Machine)", {"Quads": 0.7, "Glutes": 0.3}, {"Lower Back": 0.2}, "weighted_resistance", "legs", "smith_machine"),
    _spec("Hack Squat", {"Quads": 0.8, "Glutes": 0.2}, {}, "weighted_resistance", "legs", "plate_loaded"),
    _spec("Seated Leg Press (Machine)", {"Quads": 0.7, "Glutes": 0.3}, {}, "weighted_resistance", "legs", "machine"),
    _spec("Leg Press", {"Quads": 0.7, "Glutes": 0.3}, {}, "weighted_resistance", "legs", "plate_loaded"),
    _spec("Leg Press (Plate Loaded)", {"Quads": 0.7, "Glutes": 0.3}, {}, "weighted_resistance", "legs", "plate_loaded"),
    _spec("Bulgarian Split Squat", {"Quads": 0.6, "Glutes": 0.4}, {"Hamstrings": 0.2}, "weighted_resistance", "legs", "dumbbell", is_unilateral=True),
    _spec("Lunge (Barbell)", {"Quads": 0.6, "Glutes": 0.4}, {"Hamstrings": 0.2}, "weighted_resistance", "legs", "barbell", is_unilateral=True),
    _spec("Pistol Squat", {"Quads": 0.7, "Glutes": 0.3}, {"Abdominals/Core": 0.25}, "bodyweight", "legs", "bodyweight", is_unilateral=True),
    _spec("Side Laying Dragon Squat Drill", {"Quads": 0.7, "Glutes": 0.3}, {"Abdominals/Core": 0.25}, "bodyweight", "legs", "bodyweight", is_unilateral=True),
    _spec("Negative Dragon Squat", {"Quads": 0.7, "Glutes": 0.3}, {"Abdominals/Core": 0.25}, "bodyweight", "legs", "bodyweight", is_unilateral=True),
    _spec("Leg Extension (Machine)", {"Quads": 1.0}, {}, "weighted_resistance", "legs", "machine"),
    _spec("Leg Extension (Plate Loaded) Trainmore", {"Quads": 1.0}, {}, "weighted_resistance", "legs", "plate_loaded"),
    _spec("Single Leg Leg Extension", {"Quads": 1.0}, {}, "weighted_resistance", "legs", "machine", is_unilateral=True),
    _spec("Lying Leg Curl (Machine)", {"Hamstrings": 1.0}, {}, "weighted_resistance", "legs", "machine"),
    _spec("Seated Leg Curl (Machine)", {"Hamstrings": 1.0}, {}, "weighted_resistance", "legs", "machine"),
    _spec("Single Leg Lying Leg Curl", {"Hamstrings": 1.0}, {}, "weighted_resistance", "legs", "machine", is_unilateral=True),
    _spec("Single Leg Seated Leg Curl", {"Hamstrings": 1.0}, {}, "weighted_resistance", "legs", "machine", is_unilateral=True),
    _spec("Romanian Deadlift (Smith Machine)", {"Hamstrings": 0.65, "Glutes": 0.35}, {"Lower Back": 0.5}, "weighted_resistance", "legs", "smith_machine"),
    _spec("Glute Ham Raise", {"Hamstrings": 0.65, "Glutes": 0.35}, {"Lower Back": 0.3}, "weighted_resistance", "legs", "bodyweight"),
    _spec("Hip Thrust (Barbell)", {"Glutes": 1.0}, {"Hamstrings": 0.4}, "weighted_resistance", "legs", "barbell"),
    _spec("Hip Abductor (Machine)", {"Glutes": 1.0}, {}, "weighted_resistance", "legs", "machine"),
    _spec("Hip Adductor (Machine)", {"Adductors": 1.0}, {}, "weighted_resistance", "legs", "machine"),
    _spec("Seated Calf Raise (Machine)", {"Calves": 1.0}, {}, "weighted_resistance", "legs", "machine"),
    _spec("Seated Calf Raise (Plate Loaded)", {"Calves": 1.0}, {}, "weighted_resistance", "legs", "plate_loaded"),
    _spec("Standing Calf Raise (Dumbbell)", {"Calves": 1.0}, {}, "weighted_resistance", "legs", "dumbbell"),
    _spec("Standing Calf Raise (Machine)", {"Calves": 1.0}, {}, "weighted_resistance", "legs", "machine"),
    _spec("Calf Press on Seated Leg Press", {"Calves": 1.0}, {}, "weighted_resistance", "legs", "machine"),

    # --- Abdominals / Core ---
    _spec("Ab Wheel", {"Abdominals/Core": 1.0}, {}, "bodyweight", "core", "bodyweight"),
    _spec("Knee Raise (Captain's Chair)", {"Abdominals/Core": 1.0}, {}, "bodyweight", "core", "bodyweight"),
    _spec("Hanging Leg Raise", {"Abdominals/Core": 1.0}, {}, "weighted_bodyweight", "core", "bodyweight"),
    _spec("Hanging Knee Raise", {"Abdominals/Core": 1.0}, {}, "bodyweight", "core", "bodyweight"),
    _spec("Hanging Leg Circles", {"Abdominals/Core": 1.0}, {}, "bodyweight", "core", "bodyweight"),
    _spec("Knees to Elbows", {"Abdominals/Core": 1.0}, {"Lats": 0.2}, "bodyweight", "core", "bodyweight"),
    _spec("Flat Leg Raise", {"Abdominals/Core": 1.0}, {}, "bodyweight", "core", "bodyweight"),
    _spec("Crunch (Stability Ball)", {"Abdominals/Core": 1.0}, {}, "bodyweight", "core", "bodyweight"),
    _spec("Bicycle Crunch", {"Abdominals/Core": 1.0}, {}, "bodyweight", "core", "bodyweight"),
    _spec("Russian Twist", {"Abdominals/Core": 1.0}, {}, "bodyweight", "core", "bodyweight"),
    _spec("Wall Touch", {"Abdominals/Core": 1.0}, {}, "bodyweight", "core", "bodyweight"),
    _spec("Side Wall Touch", {"Abdominals/Core": 1.0}, {}, "bodyweight", "core", "bodyweight"),
    _spec("Alternating Sitting Elbow To Knees", {"Abdominals/Core": 1.0}, {}, "bodyweight", "core", "bodyweight"),
    _spec("Weighted Leg Raise", {"Abdominals/Core": 1.0}, {}, "weighted_resistance", "core", "other"),
    _spec("Crunch (Machine)", {"Abdominals/Core": 1.0}, {}, "weighted_resistance", "core", "machine"),
    _spec("Abdominal Crunch (machine)", {"Abdominals/Core": 1.0}, {}, "weighted_resistance", "core", "machine"),
    _spec("Cable Crunch", {"Abdominals/Core": 1.0}, {}, "weighted_resistance", "core", "cable"),

    # --- Timed Holds & Isometric Skill Work ---
    _spec("Plank", {"Abdominals/Core": 1.0}, {}, "timed_hold", "core", "bodyweight"),
    _spec("Side Plank", {"Abdominals/Core": 1.0}, {}, "timed_hold", "core", "bodyweight"),
    _spec("Reverse Plank", {"Lower Back": 0.5, "Glutes": 0.5}, {"Abdominals/Core": 0.4, "Hamstrings": 0.3}, "timed_hold", "core", "bodyweight"),
    _spec("Handstand Practice", {"Front Delts": 0.6, "Side Delts": 0.4}, {"Abdominals/Core": 0.5, "Triceps": 0.4}, "timed_hold", "push", "bodyweight"),
    _spec("Handstand (seconds)", {"Front Delts": 0.6, "Side Delts": 0.4}, {"Abdominals/Core": 0.5, "Triceps": 0.4}, "timed_hold", "push", "bodyweight", duration_in_reps=True, notes="Hold duration (seconds) stored in Reps column"),
    _spec("Disk Hold", {"Forearms/Grip": 1.0}, {}, "timed_hold", "other", "other", duration_in_reps=True, notes="Timed plate hold; hold seconds logged in Reps column"),
    _spec("Cable Hold", {"Forearms/Grip": 1.0}, {}, "timed_hold", "other", "cable", duration_in_reps=True, notes="Timed cable hold; hold seconds logged in Reps column"),

    # --- Cardio ---
    _spec("Cycling (Indoor)", {"Other / Unclassified": 1.0}, {}, "cardio", "cardio", "cardio"),
    _spec("Skipping Rope", {"Other / Unclassified": 1.0}, {"Calves": 0.3}, "cardio", "cardio", "cardio"),
    _spec("Running (Treadmill)", {"Other / Unclassified": 1.0}, {}, "cardio", "cardio", "cardio"),
    _spec("Boulderen", {"Other / Unclassified": 1.0}, {"Forearms/Grip": 0.4, "Lats": 0.3}, "cardio", "other", "other", notes="Climbing session; excluded from gym resistance sets"),

    # --- Special / Unclassified / Ambiguous ---
    _spec("Rating", {"Other / Unclassified": 1.0}, {}, "rating", "other", "other", notes="Subjective session rating (2-5) stored in Reps"),
    _spec("Forgot", {"Other / Unclassified": 1.0}, {}, "non_exercise", "other", "other", unclassified=True, notes="Placeholder row; excluded from workout analytics"),
    _spec("Gekke Basic Cable Machine", {"Other / Unclassified": 1.0}, {}, "weighted_resistance", "other", "cable", unclassified=True, notes="Ambiguous custom cable machine name; left unclassified for transparency"),
    _spec("Tricep Curl", {"Other / Unclassified": 1.0}, {}, "weighted_resistance", "other", "other", unclassified=True, notes="Ambiguous name ('Tricep Curl'); left unclassified unless overridden"),

    # --- Standard Strong App Exercises (General-Purpose Coverage) ---
    _spec("Deadlift (Barbell)", {"Hamstrings": 0.4, "Glutes": 0.35, "Lower Back": 0.25}, {"Upper/Mid Back": 0.4, "Quads": 0.3, "Forearms/Grip": 0.4}, "weighted_resistance", "pull", "barbell"),
    _spec("Deadlift (Trap Bar)", {"Quads": 0.45, "Glutes": 0.35, "Hamstrings": 0.2}, {"Lower Back": 0.35, "Upper/Mid Back": 0.3, "Forearms/Grip": 0.35}, "weighted_resistance", "legs", "barbell"),
    _spec("Sumo Deadlift (Barbell)", {"Glutes": 0.45, "Quads": 0.3, "Hamstrings": 0.25}, {"Adductors": 0.4, "Lower Back": 0.3, "Forearms/Grip": 0.35}, "weighted_resistance", "pull", "barbell"),
    _spec("Romanian Deadlift (Barbell)", {"Hamstrings": 0.65, "Glutes": 0.35}, {"Lower Back": 0.5, "Forearms/Grip": 0.3}, "weighted_resistance", "legs", "barbell"),
    _spec("Romanian Deadlift (Dumbbell)", {"Hamstrings": 0.65, "Glutes": 0.35}, {"Lower Back": 0.4, "Forearms/Grip": 0.3}, "weighted_resistance", "legs", "dumbbell"),
    _spec("Stiff Leg Deadlift (Barbell)", {"Hamstrings": 0.7, "Glutes": 0.3}, {"Lower Back": 0.5}, "weighted_resistance", "legs", "barbell"),
    _spec("Rack Pull (Barbell)", {"Upper/Mid Back": 0.5, "Lower Back": 0.5}, {"Glutes": 0.4, "Hamstrings": 0.3, "Forearms/Grip": 0.4}, "weighted_resistance", "pull", "barbell"),
    _spec("Good Morning (Barbell)", {"Hamstrings": 0.5, "Lower Back": 0.5}, {"Glutes": 0.4}, "weighted_resistance", "legs", "barbell"),
    _spec("Front Squat (Barbell)", {"Quads": 0.8, "Glutes": 0.2}, {"Abdominals/Core": 0.4, "Upper/Mid Back": 0.3}, "weighted_resistance", "legs", "barbell"),
    _spec("Goblet Squat (Kettlebell)", {"Quads": 0.7, "Glutes": 0.3}, {"Abdominals/Core": 0.3}, "weighted_resistance", "legs", "other"),
    _spec("Leg Press (Machine)", {"Quads": 0.7, "Glutes": 0.3}, {}, "weighted_resistance", "legs", "machine"),
    _spec("Calf Press on Leg Press", {"Calves": 1.0}, {}, "weighted_resistance", "legs", "machine"),
    _spec("Standing Calf Raise (Barbell)", {"Calves": 1.0}, {}, "weighted_resistance", "legs", "barbell"),
    _spec("Chin Up", {"Lats": 0.7, "Biceps": 0.3}, {"Upper/Mid Back": 0.45, "Forearms/Grip": 0.3}, "weighted_bodyweight", "pull", "bodyweight", notes="Logged weight is added external load, not total body mass"),
    _spec("Pull Up (Assisted)", {"Lats": 1.0}, {"Biceps": 0.45, "Upper/Mid Back": 0.45}, "weighted_resistance", "pull", "machine"),
    _spec("Chest Dip (Assisted)", {"Chest": 0.6, "Triceps": 0.4}, {"Front Delts": 0.4}, "weighted_resistance", "push", "machine"),
    _spec("Dip", {"Chest": 0.5, "Triceps": 0.5}, {"Front Delts": 0.4}, "weighted_bodyweight", "push", "bodyweight", notes="Logged weight is added external load, not total body mass"),
    _spec("Face Pull (Cable)", {"Rear Delts": 0.6, "Upper/Mid Back": 0.4}, {}, "weighted_resistance", "pull", "cable"),
    _spec("Bent Over Row (Dumbbell)", {"Upper/Mid Back": 0.6, "Lats": 0.4}, {"Biceps": 0.4, "Rear Delts": 0.3}, "weighted_resistance", "pull", "dumbbell"),
    _spec("T-Bar Row", {"Upper/Mid Back": 0.65, "Lats": 0.35}, {"Biceps": 0.4, "Rear Delts": 0.35}, "weighted_resistance", "pull", "plate_loaded"),
    _spec("Iso-Lateral Chest Press", {"Chest": 1.0}, {"Triceps": 0.5, "Front Delts": 0.5}, "weighted_resistance", "push", "plate_loaded"),
    _spec("Pec Deck (Machine)", {"Chest": 1.0}, {"Front Delts": 0.3}, "weighted_resistance", "push", "machine"),
    _spec("Cable Fly", {"Chest": 1.0}, {"Front Delts": 0.3}, "weighted_resistance", "push", "cable"),
    _spec("Military Press (Barbell)", {"Front Delts": 1.0}, {"Triceps": 0.5, "Side Delts": 0.35}, "weighted_resistance", "push", "barbell"),
    _spec("Seated Overhead Press (Barbell)", {"Front Delts": 1.0}, {"Triceps": 0.5, "Side Delts": 0.35}, "weighted_resistance", "push", "barbell"),
    _spec("Push Press", {"Front Delts": 0.75, "Quads": 0.25}, {"Triceps": 0.45, "Side Delts": 0.3}, "weighted_resistance", "push", "barbell"),
    _spec("Incline Dumbbell Curl", {"Biceps": 1.0}, {"Forearms/Grip": 0.25}, "weighted_resistance", "pull", "dumbbell"),
    _spec("EZ Bar Bicep Curl", {"Biceps": 1.0}, {"Forearms/Grip": 0.3}, "weighted_resistance", "pull", "barbell"),
    _spec("Hammer Curl (Cable)", {"Biceps": 0.8, "Forearms/Grip": 0.2}, {}, "weighted_resistance", "pull", "cable"),
    _spec("Triceps Rope Pushdown", {"Triceps": 1.0}, {}, "weighted_resistance", "push", "cable"),
    _spec("Overhead Triceps Extension (Dumbbell)", {"Triceps": 1.0}, {}, "weighted_resistance", "push", "dumbbell"),
    _spec("Sit Up", {"Abdominals/Core": 1.0}, {}, "bodyweight", "core", "bodyweight"),
    _spec("Decline Crunch", {"Abdominals/Core": 1.0}, {}, "bodyweight", "core", "bodyweight"),
    _spec("Crunch", {"Abdominals/Core": 1.0}, {}, "bodyweight", "core", "bodyweight"),
    _spec("Farmer's Walk", {"Forearms/Grip": 0.6, "Upper/Mid Back": 0.4}, {"Abdominals/Core": 0.4}, "weighted_resistance", "other", "dumbbell"),
    _spec("Running", {"Other / Unclassified": 1.0}, {}, "cardio", "cardio", "cardio"),
    _spec("Running (Outdoor)", {"Other / Unclassified": 1.0}, {}, "cardio", "cardio", "cardio"),
    _spec("Cycling", {"Other / Unclassified": 1.0}, {}, "cardio", "cardio", "cardio"),
    _spec("Rowing (Machine)", {"Other / Unclassified": 1.0}, {"Lats": 0.3, "Upper/Mid Back": 0.3}, "cardio", "cardio", "cardio"),
    _spec("Elliptical Trainer", {"Other / Unclassified": 1.0}, {}, "cardio", "cardio", "cardio"),
    _spec("Stairmaster", {"Other / Unclassified": 1.0}, {"Quads": 0.3, "Glutes": 0.3}, "cardio", "cardio", "cardio"),
    _spec("Walking", {"Other / Unclassified": 1.0}, {}, "cardio", "cardio", "cardio"),
    _spec("Swimming", {"Other / Unclassified": 1.0}, {}, "cardio", "cardio", "cardio"),
])


def load_custom_mappings(mapping_path: str | Path) -> int:
    """Load custom exercise mappings from a JSON file into EXERCISE_CLASSIFICATION_OVERRIDES."""
    path = Path(mapping_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Custom mapping JSON must be an object mapping exercise names to specs.")
    count = 0
    for ex_name, spec_dict in data.items():
        if isinstance(spec_dict, dict):
            EXERCISE_CLASSIFICATION_OVERRIDES[ex_name.strip()] = spec_dict
            count += 1
    return count


def _detect_equipment(lower: str) -> str:
    if "smith" in lower:
        return "smith_machine"
    if "barbell" in lower or "ez bar" in lower:
        return "barbell"
    if "dumbbell" in lower:
        return "dumbbell"
    if "cable" in lower:
        return "cable"
    if "plate loaded" in lower:
        return "plate_loaded"
    if "machine" in lower:
        return "machine"
    if "band" in lower:
        return "band"
    if "bodyweight" in lower:
        return "bodyweight"
    return "other"


def _infer_exercise_spec(clean: str) -> ExerciseSpec:
    """Heuristic fallback classifier for custom/unseen exercises based on standard anatomical terms."""
    lower = clean.lower()
    equip = _detect_equipment(lower)
    is_uni = any(k in lower for k in ("single ", "one arm", "one-arm", "single-leg", "unilateral", "bulgarian"))

    def make(primary: dict[str, float], secondary: dict[str, float], modality: str, pattern: str) -> ExerciseSpec:
        return ExerciseSpec(
            name=clean,
            primary=primary,
            secondary=secondary,
            modality=modality,
            movement_pattern=pattern,
            equipment=equip,
            is_unilateral=is_uni,
            unclassified=False,
            inferred=True,
            notes="Auto-classified by keyword; override via --mapping-file or config.py",
        )

    if any(k in lower for k in ("run", "jog", "cycling", "bike", "rowing", "elliptical", "stair", "treadmill", "swim", "walk", "hiit", "cardio", "jump rope")):
        return make({"Other / Unclassified": 1.0}, {}, "cardio", "cardio")
    if "plank" in lower or "wall sit" in lower or "dead hang" in lower:
        if "plank" in lower:
            return make({"Abdominals/Core": 1.0}, {}, "timed_hold", "core")
        return make({"Forearms/Grip": 1.0}, {"Lats": 0.3}, "timed_hold", "pull")
    if any(k in lower for k in ("bench press", "chest press", "chest fly", "pec ", "push up", "push-up", "pushup", "cable crossover")):
        mod = "bodyweight" if ("push up" in lower or "push-up" in lower or "pushup" in lower) and equip == "other" else "weighted_resistance"
        if "incline" in lower:
            return make({"Chest": 0.75, "Front Delts": 0.25}, {"Triceps": 0.5}, mod, "push")
        return make({"Chest": 1.0}, {"Triceps": 0.5, "Front Delts": 0.4}, mod, "push")
    if any(k in lower for k in ("overhead press", "shoulder press", "military press", "arnold press", "front raise")):
        return make({"Front Delts": 1.0}, {"Triceps": 0.5, "Side Delts": 0.35}, "weighted_resistance", "push")
    if "lateral raise" in lower or "lu raise" in lower:
        return make({"Side Delts": 1.0}, {"Front Delts": 0.2}, "weighted_resistance", "push")
    if any(k in lower for k in ("reverse fly", "rear delt", "face pull")):
        return make({"Rear Delts": 1.0}, {"Upper/Mid Back": 0.4}, "weighted_resistance", "pull")
    if any(k in lower for k in ("bicep", "preacher curl", "hammer curl", "concentration curl", "spider curl", "bayesian curl")):
        return make({"Biceps": 1.0}, {"Forearms/Grip": 0.3}, "weighted_resistance", "pull")
    if any(k in lower for k in ("tricep", "skullcrusher", "skull crusher", "pushdown", "dip")):
        if "dip" in lower and equip == "other":
            return make({"Triceps": 0.6, "Chest": 0.4}, {"Front Delts": 0.4}, "weighted_bodyweight", "push")
        return make({"Triceps": 1.0}, {}, "weighted_resistance", "push")
    if any(k in lower for k in ("pull up", "pull-up", "chin up", "chin-up", "lat pulldown", "pulldown", "pullover")):
        mod = "weighted_bodyweight" if ("pull up" in lower or "pull-up" in lower or "chin" in lower) and "machine" not in lower and "assisted" not in lower else "weighted_resistance"
        return make({"Lats": 1.0}, {"Biceps": 0.45, "Upper/Mid Back": 0.45}, mod, "pull")
    if any(k in lower for k in ("row", "shrug")):
        if "shrug" in lower:
            return make({"Upper/Mid Back": 1.0}, {"Forearms/Grip": 0.3}, "weighted_resistance", "pull")
        return make({"Upper/Mid Back": 0.65, "Lats": 0.35}, {"Biceps": 0.4, "Rear Delts": 0.35}, "weighted_resistance", "pull")
    if "romanian deadlift" in lower or "rdl" in lower or "leg curl" in lower or "hamstring" in lower:
        return make({"Hamstrings": 0.7, "Glutes": 0.3}, {"Lower Back": 0.3}, "weighted_resistance", "legs")
    if "deadlift" in lower or "back extension" in lower or "hyperextension" in lower:
        if "deadlift" in lower:
            return make({"Hamstrings": 0.4, "Glutes": 0.35, "Lower Back": 0.25}, {"Upper/Mid Back": 0.4, "Forearms/Grip": 0.35}, "weighted_resistance", "pull")
        return make({"Lower Back": 1.0}, {"Glutes": 0.35}, "weighted_resistance", "pull")
    if any(k in lower for k in ("squat", "leg press", "leg extension", "lunge", "split squat", "step up", "step-up")):
        if "extension" in lower:
            return make({"Quads": 1.0}, {}, "weighted_resistance", "legs")
        return make({"Quads": 0.7, "Glutes": 0.3}, {}, "weighted_resistance", "legs")
    if "hip thrust" in lower or "glute" in lower or "abductor" in lower:
        return make({"Glutes": 1.0}, {"Hamstrings": 0.3}, "weighted_resistance", "legs")
    if "adductor" in lower:
        return make({"Adductors": 1.0}, {}, "weighted_resistance", "legs")
    if "calf" in lower or "calves" in lower:
        return make({"Calves": 1.0}, {}, "weighted_resistance", "legs")
    if any(k in lower for k in ("crunch", "sit up", "sit-up", "leg raise", "knee raise", "ab wheel", "ab ", "core", "russian twist", "woodchop")):
        mod = "weighted_resistance" if equip in ("cable", "machine", "dumbbell", "plate_loaded") else "bodyweight"
        return make({"Abdominals/Core": 1.0}, {}, mod, "core")
    if "wrist" in lower or "forearm" in lower or "grip" in lower or "farmer" in lower:
        return make({"Forearms/Grip": 1.0}, {}, "weighted_resistance", "other")

    return ExerciseSpec(
        name=clean,
        primary={"Other / Unclassified": 1.0},
        secondary={},
        modality="weighted_resistance",
        movement_pattern="other",
        equipment=equip,
        is_unilateral=is_uni,
        unclassified=True,
        inferred=False,
        notes="Unmapped exercise; override via --mapping-file or config.py",
    )


def get_exercise_spec(name: str) -> ExerciseSpec:
    """Return classification spec for a trimmed exercise name, applying overrides or keyword fallback."""
    clean = name.strip()
    if clean in EXERCISE_CLASSIFICATION_OVERRIDES:
        ov: dict[str, Any] = EXERCISE_CLASSIFICATION_OVERRIDES[clean]
        base = EXERCISE_MAP.get(clean)
        primary = ov.get("primary", base.primary if base else {"Other / Unclassified": 1.0})
        return ExerciseSpec(
            name=clean,
            primary=primary,
            secondary=ov.get("secondary", base.secondary if base else {}),
            modality=ov.get("modality", base.modality if base else "weighted_resistance"),
            movement_pattern=ov.get("movement_pattern", base.movement_pattern if base else "other"),
            equipment=ov.get("equipment", base.equipment if base else "other"),
            is_unilateral=ov.get("is_unilateral", base.is_unilateral if base else False),
            duration_in_reps=ov.get("duration_in_reps", base.duration_in_reps if base else False),
            unclassified=ov.get("unclassified", False),
            inferred=False,
            notes=ov.get("notes", base.notes if base else "User override"),
        )
    if clean in EXERCISE_MAP:
        return EXERCISE_MAP[clean]
    return _infer_exercise_spec(clean)


EXPLICIT_WORKOUT_CATEGORY_MAP: dict[str, str] = {
    # Chest
    "chest": "Chest",
    "chest reps": "Chest",
    "chest zwaar": "Chest",
    "chest gewicht": "Chest",
    "chest daniel": "Chest",
    "chest thuis": "Chest",
    "chest ziekjes": "Chest",
    "kleine chest": "Chest",
    "chest shutze": "Chest",
    "half ziek rustig aan chest": "Chest",
    "thuis chest": "Chest",
    "shitty home chest": "Chest",
    "push": "Chest",
    # Arms
    "armen": "Arms",
    "armen zwaar": "Arms",
    "armen reps": "Arms",
    "armen ziekjes": "Arms",
    # Shoulders
    "schouders": "Shoulders",
    "schouders zwaar": "Shoulders",
    "schouders reps": "Shoulders",
    "schouder": "Shoulders",
    "schouder thuis": "Shoulders",
    "schouders thuis": "Shoulders",
    "schouders ziekjes": "Shoulders",
    "schouders daniël": "Shoulders",
    "schouders timo": "Shoulders",
    # Back
    "back": "Back",
    # Legs
    "benen": "Legs",
    "anterior leg day": "Legs",
    "posterior leg day": "Legs",
    "benen timo": "Legs",
    "benen thuis": "Legs",
    # Core
    "abs": "Core",
    "abs home": "Core",
    "abs thuis": "Core",
    "core lichaams": "Core",
    "abs thuis ziekjes": "Core",
    "thuis abs": "Core",
    "thuis abs enzo": "Core",
    "abs calisthenics": "Core",
    "and": "Core",
    "entrenamiento por la tarde noche": "Core",
    # Full Body
    "full body": "Full Body",
    "bishkek full body": "Full Body",
    "laatste nl workout fullbody": "Full Body",
    "thuis full body": "Full Body",
    "china fullbody": "Full Body",
    "tashkent full body": "Full Body",
    "urumqi full body": "Full Body",
    "thuislichaamsgewicht": "Full Body",
    "morning lichaamsgewicht": "Full Body",
    "thuis ziek bodyweight": "Full Body",
    "pull&push ups": "Full Body",
    "yoojin": "Full Body",
    "train more timo": "Full Body",
    # Cardio
    "bike": "Cardio",
    "touwspringen": "Cardio",
    "boulderen": "Cardio",
    # Mixed / Compound Splits
    "schouder rug": "Mixed / Other",
    "back shoulders": "Mixed / Other",
    "back shoulder": "Mixed / Other",
    "schouders rug thuis reps": "Mixed / Other",
    "schouder rug daniël": "Mixed / Other",
    "chest shoulders": "Mixed / Other",
    "armen / schouder": "Mixed / Other",
    "schouder bicep timo": "Mixed / Other",
    "timo chest back": "Mixed / Other",
    "yoojin leg/ back/ shoulder": "Mixed / Other",
    "thuis, arms & core": "Mixed / Other",
    "thuis upper body": "Mixed / Other",
    "daniël daan basic": "Mixed / Other",
    "hostel sessie": "Mixed / Other",
    "hotel workout": "Mixed / Other",
    "tamarinde sessie": "Mixed / Other",
    "la fortuna gym sessie": "Mixed / Other",
    "strand sessie": "Mixed / Other",
}


def classify_workout_name(raw_name: str, session_exercises: list[dict[str, Any]] | None = None) -> tuple[str, str]:
    """Return (normalized_category, style_tag) for any workout name."""
    trimmed = raw_name.strip()
    lower = trimmed.lower()

    if any(k in lower for k in ("zwaar", "heavy", "strength", "power", "max", "gewicht")):
        style = "Heavy (Zwaar)"
    elif any(k in lower for k in ("reps", "hypertrophy", "volume", "high rep", "pump")):
        style = "Repetition (Reps)"
    elif any(k in lower for k in ("ziek", "rustig", "shitty", "deload", "light", "recovery")):
        style = "Light / Sick"
    elif any(k in lower for k in ("thuis", "home", "hotel", "hostel", "lichaamsgewicht", "bodyweight", "travel", "calisthenics")):
        style = "Home / Travel"
    else:
        style = "Standard"

    if lower in EXPLICIT_WORKOUT_CATEGORY_MAP:
        return EXPLICIT_WORKOUT_CATEGORY_MAP[lower], style

    # General keyword matching when explicit map has no exact match
    if any(k in lower for k in ("full body", "fullbody", "total body")):
        return "Full Body", style
    if any(k in lower for k in ("cardio", "run", "cycling", "bike", "swim", "hiit", "conditioning")):
        return "Cardio", style
    if "leg" in lower or "lower" in lower or "squat" in lower or "benen" in lower:
        if "upper" not in lower:
            return "Legs", style
    if any(k in lower for k in ("abs", "core")):
        if not any(k in lower for k in ("chest", "back", "arm", "shoulder", "leg", "upper", "full")):
            return "Core", style
    if "chest" in lower and not any(k in lower for k in ("back", "shoulder", "arm", "leg")):
        return "Chest", style
    if ("back" in lower or "rug" in lower) and not any(k in lower for k in ("chest", "shoulder", "arm", "leg")):
        return "Back", style
    if ("shoulder" in lower or "schouder" in lower or "delt" in lower) and not any(k in lower for k in ("chest", "back", "arm", "leg")):
        return "Shoulders", style
    if ("arm" in lower or "bicep" in lower or "tricep" in lower) and not any(k in lower for k in ("chest", "back", "shoulder", "leg")):
        return "Arms", style

    # Generic time-of-day or location names ('Thuis', 'Morning Workout', 'Afternoon Workout', 'Evening Workout')
    # Classify using primary muscle group distribution if dominant, else Mixed / Other.
    if session_exercises:
        muscle_counts: dict[str, float] = {}
        cardio_sets = 0
        total_res_sets = 0
        for s in session_exercises:
            spec = get_exercise_spec(s["exercise"])
            if spec.modality in ("rating", "non_exercise"):
                continue
            if spec.modality == "cardio":
                cardio_sets += 1
                continue
            total_res_sets += 1
            for m, share in spec.primary.items():
                muscle_counts[m] = muscle_counts.get(m, 0.0) + share

        if cardio_sets > 0 and total_res_sets == 0:
            return "Cardio", style
        if total_res_sets > 0:
            group_map = {
                "Chest": "Chest",
                "Biceps": "Arms",
                "Triceps": "Arms",
                "Forearms/Grip": "Arms",
                "Front Delts": "Shoulders",
                "Side Delts": "Shoulders",
                "Rear Delts": "Shoulders",
                "Lats": "Back",
                "Upper/Mid Back": "Back",
                "Lower Back": "Back",
                "Quads": "Legs",
                "Hamstrings": "Legs",
                "Glutes": "Legs",
                "Adductors": "Legs",
                "Calves": "Legs",
                "Abdominals/Core": "Core",
            }
            cat_counts: dict[str, float] = {}
            for m, val in muscle_counts.items():
                c = group_map.get(m)
                if c:
                    cat_counts[c] = cat_counts.get(c, 0.0) + val
            if cat_counts:
                top_cat, top_val = max(cat_counts.items(), key=lambda x: x[1])
                if top_val / total_res_sets >= 0.65:
                    return top_cat, style
                if len(cat_counts) >= 3:
                    return "Full Body", style
        return "Mixed / Other", style

    return "Mixed / Other", style
