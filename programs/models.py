from django.db import models
from django.conf import settings
from django.utils import timezone
from decimal import Decimal


class Exercise(models.Model):
    """
    Exercise library — pre-populated via the populate_exercises management command.
    Each exercise belongs to a muscle group, has a type, and difficulty level.
    """

    class TypeChoices(models.TextChoices):
        COMPOUND = 'COMPOUND', 'Compound'
        ISOLATION = 'ISOLATION', 'Isolation'
        ACCESSORY = 'ACCESSORY', 'Accessory'

    class DifficultyChoices(models.TextChoices):
        BEGINNER = 'BEGINNER', 'Beginner'
        INTERMEDIATE = 'INTERMEDIATE', 'Intermediate'
        ADVANCED = 'ADVANCED', 'Advanced'

    name = models.CharField(max_length=255)
    primary_muscle_group = models.CharField(max_length=100)
    secondary_muscles = models.CharField(max_length=255, blank=True, null=True)
    type = models.CharField(max_length=20, choices=TypeChoices.choices)
    equipment = models.CharField(max_length=100)
    difficulty = models.CharField(max_length=20, choices=DifficultyChoices.choices)
    description = models.TextField(blank=True, null=True)

    class Meta:
        ordering = ['primary_muscle_group', 'name']

    def __str__(self):
        return self.name

    def is_compound(self):
        """Check whether this exercise is a compound movement."""
        return self.type == self.TypeChoices.COMPOUND

    def suitable_for_goal(self, goal):
        """
        Returns True if the exercise fits the given training goal.
        - STRENGTH → prioritise compound lifts
        - HYPERTROPHY → compound + isolation
        - ENDURANCE → all types welcome, lighter / circuit-friendly
        """
        if goal == 'STRENGTH':
            return self.type in (self.TypeChoices.COMPOUND, self.TypeChoices.ACCESSORY)
        elif goal == 'HYPERTROPHY':
            return True  # all types fit hypertrophy training
        elif goal == 'ENDURANCE':
            return True  # all types work, volume/weight adjusted elsewhere
        return True


class TrainingBlock(models.Model):
    """
    Represents a 4-6 week periodised training programme.
    Each block has a goal, schedule, and tracks weekly progress.
    """

    class GoalChoices(models.TextChoices):
        STRENGTH = 'STRENGTH', 'Strength'
        HYPERTROPHY = 'HYPERTROPHY', 'Hypertrophy'
        ENDURANCE = 'ENDURANCE', 'Endurance'

    class StatusChoices(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        COMPLETED = 'COMPLETED', 'Completed'
        ARCHIVED = 'ARCHIVED', 'Archived'

    athlete = models.ForeignKey(
        'athletes.Athlete',
        on_delete=models.CASCADE,
        related_name='training_blocks',
    )
    name = models.CharField(max_length=255)
    goal = models.CharField(max_length=20, choices=GoalChoices.choices)
    start_date = models.DateField()
    end_date = models.DateField()
    duration_weeks = models.IntegerField()
    current_week = models.IntegerField(default=1)
    status = models.CharField(
        max_length=20,
        choices=StatusChoices.choices,
        default=StatusChoices.ACTIVE,
    )
    deload_week = models.IntegerField()
    split_type = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    generated_by = models.CharField(max_length=100)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.athlete.user.username} - {self.name}"

    def get_progress_percentage(self):
        """Return current progress as a percentage (0-100)."""
        if self.duration_weeks == 0:
            return 0
        return round((self.current_week / self.duration_weeks) * 100)

    def is_deload_week(self, week_num=None):
        """Check if a given week (or current week) is the deload week."""
        week = week_num if week_num is not None else self.current_week
        return week == self.deload_week

    def get_week_workouts(self, week_num):
        """Return all workouts for a specific week number."""
        return self.workouts.filter(week_number=week_num).order_by('day_of_week', 'order_in_week')

    def advance_week(self):
        """Increment current_week and mark complete if finished."""
        self.current_week += 1
        if self.is_complete():
            self.status = self.StatusChoices.COMPLETED
        self.save()

    def is_complete(self):
        """Check if the block is finished."""
        return self.current_week > self.duration_weeks

    def get_unique_workouts(self):
        """
        Return distinct workouts for week 1 (the template workouts).
        These are re-used across all weeks, so week 1 gives the canonical list.
        """
        return self.workouts.filter(week_number=1, is_rest_day=False).order_by('order_in_week')

    def get_total_sessions(self):
        """Total non-rest workouts in the entire block."""
        return self.workouts.filter(is_rest_day=False).count()

    def get_weeks_until_deload(self):
        """Return how many weeks until the deload week."""
        diff = self.deload_week - self.current_week
        return max(diff, 0)

    def get_start_date_display(self):
        """Format start date like 'Apr 07'."""
        return self.start_date.strftime('%b %d')

    def get_end_date_display(self):
        """Format end date like 'May 18'."""
        return self.end_date.strftime('%b %d')


class Workout(models.Model):
    """
    A single training session within a TrainingBlock.
    Linked to exercises via the WorkoutExercise through table.
    """

    DAY_NAMES = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

    training_block = models.ForeignKey(
        TrainingBlock,
        on_delete=models.CASCADE,
        related_name='workouts',
    )
    name = models.CharField(max_length=255)
    week_number = models.IntegerField()
    day_of_week = models.IntegerField()  # 0=Monday ... 6=Sunday
    order_in_week = models.IntegerField()
    is_rest_day = models.BooleanField(default=False)
    estimated_duration = models.IntegerField(blank=True, null=True)  # minutes
    notes = models.TextField(blank=True, null=True)
    exercises = models.ManyToManyField(
        Exercise,
        through='WorkoutExercise',
        related_name='workouts',
    )

    class Meta:
        ordering = ['week_number', 'day_of_week', 'order_in_week']

    def __str__(self):
        return f"Week {self.week_number} - {self.name}"

    def get_day_name(self):
        """Return the day name (Mon, Tue, etc.)."""
        if 0 <= self.day_of_week <= 6:
            return self.DAY_NAMES[self.day_of_week]
        return ''

    def get_total_sets(self):
        """Sum all sets across every exercise in this workout."""
        total = self.workout_exercises.aggregate(total=models.Sum('sets'))
        return total['total'] or 0

    def get_total_volume(self):
        """
        Calculate total volume (kg) for the workout.
        Volume = sum of (sets × avg_reps × target_weight) per exercise.
        """
        total = Decimal('0')
        for we in self.workout_exercises.all():
            total += we.get_total_volume()
        return total

    def get_exercises_ordered(self):
        """Return WorkoutExercise objects in correct order."""
        return self.workout_exercises.select_related('exercise').order_by('order')

    def get_exercise_count(self):
        """Return the number of exercises in this workout."""
        return self.workout_exercises.count()


class WorkoutExercise(models.Model):
    """
    Through table linking Exercise to Workout with session-specific
    programming details (sets, reps, weight, rest).
    """

    workout = models.ForeignKey(
        Workout,
        on_delete=models.CASCADE,
        related_name='workout_exercises',
    )
    exercise = models.ForeignKey(
        Exercise,
        on_delete=models.CASCADE,
        related_name='workout_exercises',
    )
    order = models.IntegerField()
    sets = models.IntegerField()
    reps_min = models.IntegerField()
    reps_max = models.IntegerField()
    target_weight = models.DecimalField(
        max_digits=6, decimal_places=2, blank=True, null=True
    )
    rest_seconds = models.IntegerField()
    notes = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        ordering = ['order']

    def __str__(self):
        return f"{self.exercise.name} - {self.sets}x{self.reps_min}-{self.reps_max}"

    def get_rep_range_display(self):
        """Return '8-10' or '12' if min==max."""
        if self.reps_min == self.reps_max:
            return str(self.reps_min)
        return f"{self.reps_min}-{self.reps_max}"

    @property
    def reps_avg(self):
        """Average of min and max reps."""
        return (self.reps_min + self.reps_max) / 2

    def get_volume_per_set(self):
        """Volume for a single set: avg_reps × target_weight."""
        weight = self.target_weight or Decimal('0')
        return Decimal(str(self.reps_avg)) * weight

    def get_total_volume(self):
        """Total volume: sets × avg_reps × target_weight."""
        return self.sets * self.get_volume_per_set()

    def get_weight_display(self):
        """Format weight for display, e.g. '80 kg' or 'BW'."""
        if self.target_weight is None or self.target_weight == 0:
            return 'BW'
        # Remove trailing zeros
        weight = self.target_weight.normalize()
        if weight == weight.to_integral_value():
            return f"{int(weight)} kg"
        return f"{weight} kg"
