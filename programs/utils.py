"""
Utility functions for the programs app.
Split selection, rest-day scheduling, deload logic, and 1RM estimation.
"""


def get_split_for_days(days_per_week):
    """
    Return the recommended training split name based on training frequency.

    2-3 days → Full Body
    4 days   → Upper / Lower
    5 days   → Upper / Lower / Push / Pull / Legs
    6 days   → Push / Pull / Legs (×2)
    """
    if days_per_week is None:
        days_per_week = 4  # sensible default

    if days_per_week <= 3:
        return 'Full Body'
    elif days_per_week == 4:
        return 'Upper / Lower'
    elif days_per_week == 5:
        return 'Upper / Lower / Push / Pull / Legs'
    else:
        return 'Push / Pull / Legs'


def get_workout_names_for_split(split_type):
    """
    Return a list of workout names for a given split type.
    These are the distinct session templates that repeat each week.
    """
    if split_type == 'Full Body':
        return ['Full Body A', 'Full Body B', 'Full Body C']
    elif split_type == 'Upper / Lower':
        return ['Upper Push', 'Lower A', 'Upper Pull', 'Lower B']
    elif split_type == 'Upper / Lower / Push / Pull / Legs':
        return ['Upper Push', 'Lower A', 'Upper Pull', 'Lower B', 'Legs']
    elif split_type == 'Push / Pull / Legs':
        return ['Push', 'Pull', 'Legs', 'Push B', 'Pull B', 'Legs B']
    return ['Full Body A', 'Full Body B']


def assign_training_days(days_per_week):
    """
    Return a list of day-of-week indices (0=Mon..6=Sun) for training days,
    spreading them out with rest days between where possible.
    """
    schedules = {
        2: [0, 3],              # Mon, Thu
        3: [0, 2, 4],           # Mon, Wed, Fri
        4: [0, 2, 3, 4],        # Mon, Wed, Thu, Fri
        5: [0, 1, 2, 3, 4],     # Mon-Fri
        6: [0, 1, 2, 3, 4, 5],  # Mon-Sat
    }
    if days_per_week is None:
        days_per_week = 4
    return schedules.get(days_per_week, schedules[4])


def assign_rest_days(days_per_week):
    """
    Return a list of day-of-week indices that are rest days.
    """
    training = assign_training_days(days_per_week)
    return [d for d in range(7) if d not in training]


def calculate_deload_week(duration_weeks):
    """
    Determine which week should be the deload week.
    Typically the last week of the block.
    """
    return duration_weeks


def estimate_1rm(weight, reps):
    """
    Estimate 1-rep max using the Epley formula.
    1RM = weight × (1 + reps / 30)
    Returns 0 if inputs are invalid.
    """
    if not weight or not reps or reps <= 0:
        return 0
    return round(float(weight) * (1 + reps / 30), 1)


def get_muscle_groups_for_workout(workout_name):
    """
    Return the primary muscle groups targeted by a workout name.
    Used by the generator to decide which exercises to assign.
    """
    workout_lower = workout_name.lower()

    if 'push' in workout_lower or 'upper push' in workout_lower:
        return ['Chest', 'Shoulders', 'Triceps']
    elif 'pull' in workout_lower or 'upper pull' in workout_lower:
        return ['Back', 'Biceps', 'Rear Delt']
    elif 'lower a' in workout_lower or 'legs' in workout_lower:
        return ['Quads', 'Glutes', 'Hamstrings', 'Calves']
    elif 'lower b' in workout_lower:
        return ['Hamstrings', 'Glutes', 'Quads', 'Calves']
    elif 'full body' in workout_lower:
        return ['Chest', 'Back', 'Quads', 'Shoulders', 'Hamstrings']
    else:
        return ['Chest', 'Back', 'Shoulders', 'Quads']


def get_duration_for_goal(goal, exercise_count):
    """
    Estimate workout duration in minutes based on goal and exercise count.
    Strength workouts take longer (more rest), endurance shorter.
    """
    if goal == 'STRENGTH':
        return exercise_count * 12  # ~12 min per exercise
    elif goal == 'HYPERTROPHY':
        return exercise_count * 11  # ~11 min per exercise
    elif goal == 'ENDURANCE':
        return exercise_count * 8   # ~8 min per exercise
    return exercise_count * 10
