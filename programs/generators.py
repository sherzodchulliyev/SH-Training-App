"""
Program generation engine — OOP Strategy pattern.

Classes:
    ProgramGenerator     — base class with template method
    StrengthProgramGenerator
    HypertrophyProgramGenerator
    EnduranceProgramGenerator
    ExerciseSelector     — helper for picking exercises
    VolumeCalculator     — helper for volume/weight maths
"""

import random
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from .models import Exercise, TrainingBlock, Workout, WorkoutExercise
from .utils import (
    get_split_for_days,
    get_workout_names_for_split,
    assign_training_days,
    calculate_deload_week,
    get_muscle_groups_for_workout,
    get_duration_for_goal,
)


# ---------------------------------------------------------------------------
# Exercise Selector
# ---------------------------------------------------------------------------

class ExerciseSelector:
    """Helper class for picking exercises from the library."""

    @staticmethod
    def get_exercises_for_muscle(muscle_group, goal=None, difficulty=None):
        """
        Return exercises for a muscle group, optionally filtered by
        suitability for the goal and difficulty ceiling.
        """
        qs = Exercise.objects.filter(primary_muscle_group__iexact=muscle_group)
        if difficulty:
            difficulty_order = ['BEGINNER', 'INTERMEDIATE', 'ADVANCED']
            idx = difficulty_order.index(difficulty)
            allowed = difficulty_order[: idx + 1]
            qs = qs.filter(difficulty__in=allowed)
        if goal:
            qs = [e for e in qs if e.suitable_for_goal(goal)]
            return qs
        return list(qs)

    @staticmethod
    def get_compound_exercises(muscle_group):
        return list(
            Exercise.objects.filter(
                primary_muscle_group__iexact=muscle_group,
                type=Exercise.TypeChoices.COMPOUND,
            )
        )

    @staticmethod
    def get_isolation_exercises(muscle_group):
        return list(
            Exercise.objects.filter(
                primary_muscle_group__iexact=muscle_group,
                type__in=[Exercise.TypeChoices.ISOLATION, Exercise.TypeChoices.ACCESSORY],
            )
        )

    @staticmethod
    def filter_by_equipment(exercises, available_equipment):
        """Filter exercises to only those matching available equipment."""
        if not available_equipment:
            return exercises
        return [e for e in exercises if e.equipment in available_equipment]

    @staticmethod
    def randomize_variety(exercises, count=None):
        """
        Shuffle and truncate to introduce variety across blocks.
        Returns at most `count` exercises (default: all).
        """
        pool = list(exercises)
        random.shuffle(pool)
        if count is not None:
            return pool[:count]
        return pool


# ---------------------------------------------------------------------------
# Volume Calculator
# ---------------------------------------------------------------------------

class VolumeCalculator:
    """Calculates training volume, weights, and deload adjustments."""

    # Weekly set guidelines per muscle group by goal and experience
    _BASE_SETS = {
        'STRENGTH': {
            'BEGINNER': 10,
            'INTERMEDIATE': 14,
            'ADVANCED': 18,
        },
        'HYPERTROPHY': {
            'BEGINNER': 12,
            'INTERMEDIATE': 16,
            'ADVANCED': 20,
        },
        'ENDURANCE': {
            'BEGINNER': 8,
            'INTERMEDIATE': 10,
            'ADVANCED': 14,
        },
    }

    @classmethod
    def calculate_weekly_sets(cls, muscle_group, goal, experience):
        """Return recommended weekly sets for a muscle group."""
        goal_sets = cls._BASE_SETS.get(goal, cls._BASE_SETS['HYPERTROPHY'])
        return goal_sets.get(experience, 14)

    @staticmethod
    def distribute_volume(total_sets, days_per_week):
        """
        Distribute total weekly sets across training days.
        Returns a list of set counts per day.
        """
        if days_per_week <= 0:
            return []
        base = total_sets // days_per_week
        remainder = total_sets % days_per_week
        distribution = [base] * days_per_week
        for i in range(remainder):
            distribution[i] += 1
        return distribution

    @staticmethod
    def apply_deload_reduction(volume, deload_percentage=0.4):
        """
        Reduce volume by a given percentage for deload weeks.
        Default: 40% reduction → keep 60% of normal volume.
        """
        return round(volume * (1 - deload_percentage))

    @staticmethod
    def calculate_starting_weight(exercise, athlete_weight, experience):
        """
        Estimate a reasonable starting weight based on exercise,
        athlete body-weight, and experience level.
        """
        if athlete_weight is None:
            athlete_weight = Decimal('75')  # fallback

        athlete_weight = float(athlete_weight)

        # Body-weight ratio multipliers by experience
        multipliers = {
            'BEGINNER': 0.35,
            'INTERMEDIATE': 0.55,
            'ADVANCED': 0.75,
        }
        base = multipliers.get(experience, 0.45)

        # Adjust by exercise type — compounds are heavier
        if exercise.is_compound():
            # Primary compounds (bench, squat, deadlift) get higher ratio
            name_lower = exercise.name.lower()
            if any(k in name_lower for k in ['squat', 'deadlift', 'bench press']):
                factor = base * 1.8
            elif any(k in name_lower for k in ['row', 'press', 'pull']):
                factor = base * 1.3
            else:
                factor = base * 1.1
        else:
            factor = base * 0.5

        weight = round(athlete_weight * factor / 2.5) * 2.5  # round to nearest 2.5 kg
        return max(weight, 5.0)  # minimum 5 kg


# ---------------------------------------------------------------------------
# Base Program Generator
# ---------------------------------------------------------------------------

class ProgramGenerator:
    """
    Base class for generating a TrainingBlock.
    Sub-classes override _calculate_sets_reps and _assign_exercises
    to implement goal-specific programming.
    """

    GENERATOR_VERSION = 'ProgramGenerator v1'

    def __init__(self, athlete):
        self.athlete = athlete
        self.goal = athlete.goal or 'HYPERTROPHY'
        self.days_per_week = athlete.days_per_week or 4
        self.experience_level = athlete.experience_level or 'INTERMEDIATE'
        self.session_duration = athlete.session_duration or 60
        self.selector = ExerciseSelector()
        self.volume_calc = VolumeCalculator()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate(self, duration_weeks=6, name=None):
        """
        Main entry point — create a complete TrainingBlock with workouts.
        Returns the created TrainingBlock instance.
        """
        split_type = self._select_split()
        deload_week = self._schedule_deload(duration_weeks)
        start_date = timezone.now().date()
        end_date = start_date + timedelta(weeks=duration_weeks)

        if name is None:
            name = self._generate_block_name()

        block = TrainingBlock.objects.create(
            athlete=self.athlete,
            name=name,
            goal=self.goal,
            start_date=start_date,
            end_date=end_date,
            duration_weeks=duration_weeks,
            current_week=1,
            status=TrainingBlock.StatusChoices.ACTIVE,
            deload_week=deload_week,
            split_type=split_type,
            generated_by=self.GENERATOR_VERSION,
        )

        self._generate_workouts(block, split_type, duration_weeks, deload_week)
        return block

    # ------------------------------------------------------------------
    # Template methods (override in subclasses)
    # ------------------------------------------------------------------

    def _select_split(self):
        return get_split_for_days(self.days_per_week)

    def _schedule_deload(self, duration_weeks):
        return calculate_deload_week(duration_weeks)

    def _generate_block_name(self):
        goal_names = {
            'STRENGTH': 'Strength Foundation',
            'HYPERTROPHY': 'Volume Foundation',
            'ENDURANCE': 'Endurance Base',
        }
        return f"Phase 1 — {goal_names.get(self.goal, 'Training Block')}"

    def _generate_workouts(self, block, split_type, duration_weeks, deload_week):
        """Create Workout objects for every day of every week."""
        workout_names = get_workout_names_for_split(split_type)
        training_days = assign_training_days(self.days_per_week)

        for week in range(1, duration_weeks + 1):
            is_deload = (week == deload_week)
            order = 1

            for day in range(7):  # 0=Mon..6=Sun
                if day in training_days:
                    workout_idx = training_days.index(day) % len(workout_names)
                    wname = workout_names[workout_idx]

                    workout = Workout.objects.create(
                        training_block=block,
                        name=wname,
                        week_number=week,
                        day_of_week=day,
                        order_in_week=order,
                        is_rest_day=False,
                        notes='Deload — reduced volume' if is_deload else '',
                    )

                    self._assign_exercises(workout, wname, is_deload)

                    # Compute estimated duration after exercises are assigned
                    workout.estimated_duration = get_duration_for_goal(
                        self.goal, workout.get_exercise_count()
                    )
                    workout.save(update_fields=['estimated_duration'])

                    order += 1
                else:
                    # Rest day
                    Workout.objects.create(
                        training_block=block,
                        name='Rest',
                        week_number=week,
                        day_of_week=day,
                        order_in_week=order,
                        is_rest_day=True,
                        estimated_duration=0,
                    )
                    order += 1

    def _assign_exercises(self, workout, workout_name, is_deload=False):
        """
        Pick exercises for a workout and create WorkoutExercise rows.
        Base implementation: 5 exercises per workout.
        """
        muscle_groups = get_muscle_groups_for_workout(workout_name)
        exercises_per_muscle = max(1, 5 // len(muscle_groups))
        order = 1

        for i, muscle in enumerate(muscle_groups):
            # First muscle gets compounds, rest gets a mix
            if i == 0:
                pool = self.selector.get_compound_exercises(muscle)
                if not pool:
                    pool = self.selector.get_exercises_for_muscle(
                        muscle, self.goal, self.experience_level
                    )
            else:
                pool = self.selector.get_exercises_for_muscle(
                    muscle, self.goal, self.experience_level
                )

            if not pool:
                continue

            selected = self.selector.randomize_variety(pool, exercises_per_muscle)

            for ex in selected:
                sets, reps_min, reps_max = self._calculate_sets_reps(ex, is_deload)
                weight = self._calculate_weights(ex)

                if is_deload:
                    weight = round(weight * 0.6 / 2.5) * 2.5
                    weight = max(weight, 5.0)

                rest_seconds = self._get_rest_seconds(ex)

                WorkoutExercise.objects.create(
                    workout=workout,
                    exercise=ex,
                    order=order,
                    sets=sets,
                    reps_min=reps_min,
                    reps_max=reps_max,
                    target_weight=Decimal(str(weight)),
                    rest_seconds=rest_seconds,
                )
                order += 1

    def _calculate_sets_reps(self, exercise, is_deload=False):
        """
        Return (sets, reps_min, reps_max) for an exercise.
        Base: 3 sets × 8-12 reps.
        """
        sets = 3
        reps_min = 8
        reps_max = 12

        if is_deload:
            sets = VolumeCalculator.apply_deload_reduction(sets)
            sets = max(sets, 2)

        return sets, reps_min, reps_max

    def _calculate_weights(self, exercise):
        """Estimate starting weight for an exercise."""
        return VolumeCalculator.calculate_starting_weight(
            exercise, self.athlete.weight, self.experience_level
        )

    def _get_rest_seconds(self, exercise):
        """Return rest time in seconds based on exercise type."""
        if exercise.is_compound():
            return 120
        return 90


# ---------------------------------------------------------------------------
# Strength Generator
# ---------------------------------------------------------------------------

class StrengthProgramGenerator(ProgramGenerator):
    """
    Strength-focused programming.
    Heavy loads · low reps · long rest · compound-dominant.
    """

    GENERATOR_VERSION = 'StrengthGenerator v1'

    def _generate_block_name(self):
        return 'Phase 1 — Strength Foundation'

    def _calculate_sets_reps(self, exercise, is_deload=False):
        if exercise.is_compound():
            sets, reps_min, reps_max = 5, 3, 5
        else:
            sets, reps_min, reps_max = 3, 5, 8

        if is_deload:
            sets = max(VolumeCalculator.apply_deload_reduction(sets), 2)

        return sets, reps_min, reps_max

    def _assign_exercises(self, workout, workout_name, is_deload=False):
        """Strength: prioritise compound lifts — at least 3 compounds."""
        muscle_groups = get_muscle_groups_for_workout(workout_name)
        order = 1

        # Assign 2-3 compounds from the primary muscles
        for muscle in muscle_groups[:2]:
            compounds = self.selector.get_compound_exercises(muscle)
            if not compounds:
                compounds = self.selector.get_exercises_for_muscle(
                    muscle, self.goal, self.experience_level
                )
            selected = self.selector.randomize_variety(compounds, 1)
            for ex in selected:
                sets, reps_min, reps_max = self._calculate_sets_reps(ex, is_deload)
                weight = self._calculate_weights(ex)
                if is_deload:
                    weight = round(weight * 0.6 / 2.5) * 2.5
                    weight = max(weight, 5.0)
                WorkoutExercise.objects.create(
                    workout=workout, exercise=ex, order=order,
                    sets=sets, reps_min=reps_min, reps_max=reps_max,
                    target_weight=Decimal(str(weight)),
                    rest_seconds=180,
                )
                order += 1

        # Fill remaining slots with accessories / secondary compounds
        remaining = 5 - (order - 1)
        for muscle in muscle_groups:
            if remaining <= 0:
                break
            pool = self.selector.get_exercises_for_muscle(
                muscle, self.goal, self.experience_level
            )
            selected = self.selector.randomize_variety(pool, 1)
            for ex in selected:
                sets, reps_min, reps_max = self._calculate_sets_reps(ex, is_deload)
                weight = self._calculate_weights(ex)
                if is_deload:
                    weight = round(weight * 0.6 / 2.5) * 2.5
                    weight = max(weight, 5.0)
                WorkoutExercise.objects.create(
                    workout=workout, exercise=ex, order=order,
                    sets=sets, reps_min=reps_min, reps_max=reps_max,
                    target_weight=Decimal(str(weight)),
                    rest_seconds=120,
                )
                order += 1
                remaining -= 1

    def _get_rest_seconds(self, exercise):
        if exercise.is_compound():
            return 180
        return 120


# ---------------------------------------------------------------------------
# Hypertrophy Generator
# ---------------------------------------------------------------------------

class HypertrophyProgramGenerator(ProgramGenerator):
    """
    Hypertrophy-focused programming.
    Moderate loads · moderate reps · moderate rest · compound + isolation mix.
    """

    GENERATOR_VERSION = 'HypertrophyGenerator v1'

    def _generate_block_name(self):
        return 'Phase 1 — Volume Foundation'

    def _calculate_sets_reps(self, exercise, is_deload=False):
        if exercise.is_compound():
            sets, reps_min, reps_max = 4, 8, 10
        elif exercise.type == Exercise.TypeChoices.ISOLATION:
            sets, reps_min, reps_max = 3, 12, 15
        else:
            sets, reps_min, reps_max = 3, 10, 12

        if is_deload:
            sets = max(VolumeCalculator.apply_deload_reduction(sets), 2)

        return sets, reps_min, reps_max

    def _get_rest_seconds(self, exercise):
        if exercise.is_compound():
            return 120
        return 90


# ---------------------------------------------------------------------------
# Endurance Generator
# ---------------------------------------------------------------------------

class EnduranceProgramGenerator(ProgramGenerator):
    """
    Endurance-focused programming.
    Lower weight · high reps · short rest · circuit-friendly.
    """

    GENERATOR_VERSION = 'EnduranceGenerator v1'

    def _generate_block_name(self):
        return 'Phase 1 — Endurance Base'

    def _calculate_sets_reps(self, exercise, is_deload=False):
        if exercise.is_compound():
            sets, reps_min, reps_max = 3, 12, 15
        else:
            sets, reps_min, reps_max = 2, 15, 20

        if is_deload:
            sets = max(VolumeCalculator.apply_deload_reduction(sets), 2)

        return sets, reps_min, reps_max

    def _calculate_weights(self, exercise):
        """Endurance uses lighter weights — 60% of normal."""
        base = super()._calculate_weights(exercise)
        weight = round(base * 0.6 / 2.5) * 2.5
        return max(weight, 5.0)

    def _get_rest_seconds(self, exercise):
        return 60


# ---------------------------------------------------------------------------
# Factory function
# ---------------------------------------------------------------------------

def get_generator_for_goal(athlete):
    """
    Factory: return the correct ProgramGenerator subclass
    based on the athlete's goal.
    """
    generators = {
        'STRENGTH': StrengthProgramGenerator,
        'HYPERTROPHY': HypertrophyProgramGenerator,
        'ENDURANCE': EnduranceProgramGenerator,
    }
    cls = generators.get(athlete.goal, HypertrophyProgramGenerator)
    return cls(athlete)
