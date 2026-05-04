"""
Models for the tracker app.

WorkoutSession — a single completed workout instance
ExerciseLog    — one set of one exercise within a session
PersonalRecord — best-ever performance on an exercise for an athlete
"""

from decimal import Decimal
from django.db import models
from django.utils import timezone

from athletes.models import Athlete
from programs.models import Exercise, TrainingBlock, Workout


# ---------------------------------------------------------------------------
# WorkoutSession
# ---------------------------------------------------------------------------

class WorkoutSession(models.Model):
    """
    A completed (or in-progress) workout session.
    Links to the programmed Workout template, but can also
    stand alone for ad-hoc sessions.
    """

    athlete = models.ForeignKey(
        Athlete,
        on_delete=models.CASCADE,
        related_name='workout_sessions',
    )
    workout = models.ForeignKey(
        Workout,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sessions',
        help_text='The programmed workout this session is based on.',
    )
    training_block = models.ForeignKey(
        TrainingBlock,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sessions',
        help_text='The training block this session belongs to.',
    )

    date = models.DateField(default=timezone.now)
    duration_minutes = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text='Session duration in minutes.',
    )
    notes = models.TextField(blank=True, default='')
    completed = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-created_at']

    def __str__(self):
        workout_name = self.workout.name if self.workout else 'Ad-hoc'
        return f'{self.athlete.user.username} — {workout_name} ({self.date})'

    def get_total_volume(self):
        """Total volume = sum(weight × reps) across all completed sets."""
        total = Decimal('0')
        for log in self.exercise_logs.filter(completed=True):
            total += log.get_volume()
        return total

    def get_exercise_count(self):
        """Number of distinct exercises logged in this session."""
        return self.exercise_logs.values('exercise').distinct().count()

    def get_total_sets(self):
        """Total completed sets in this session."""
        return self.exercise_logs.filter(completed=True).count()

    def get_pr_count(self):
        """Number of personal records set in this session."""
        return self.personal_records.count()

    def has_prs(self):
        """Whether any PRs were set during this session."""
        return self.personal_records.exists()

    def get_pr_list(self):
        """Return list of PR details for display."""
        return self.personal_records.select_related('exercise').all()


# ---------------------------------------------------------------------------
# ExerciseLog
# ---------------------------------------------------------------------------

class ExerciseLog(models.Model):
    """
    One set of one exercise within a workout session.
    E.g. "Bench Press — Set 2: 80 kg × 10 reps"
    """

    session = models.ForeignKey(
        WorkoutSession,
        on_delete=models.CASCADE,
        related_name='exercise_logs',
    )
    exercise = models.ForeignKey(
        Exercise,
        on_delete=models.CASCADE,
        related_name='logs',
    )

    set_number = models.PositiveIntegerField()
    weight = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        help_text='Weight in kg.',
    )
    reps = models.PositiveIntegerField()
    completed = models.BooleanField(
        default=True,
        help_text='Whether this set was completed as logged.',
    )
    notes = models.CharField(max_length=200, blank=True, default='')

    class Meta:
        ordering = ['exercise', 'set_number']

    def __str__(self):
        return f'{self.exercise.name} — Set {self.set_number}: {self.weight} kg × {self.reps}'

    def get_volume(self):
        """Volume for this set = weight × reps."""
        return self.weight * self.reps


# ---------------------------------------------------------------------------
# PersonalRecord
# ---------------------------------------------------------------------------

class PersonalRecord(models.Model):
    """
    Best-ever performance on an exercise for an athlete.
    Auto-detected when a workout is logged.
    """

    athlete = models.ForeignKey(
        Athlete,
        on_delete=models.CASCADE,
        related_name='personal_records',
    )
    exercise = models.ForeignKey(
        Exercise,
        on_delete=models.CASCADE,
        related_name='records',
    )

    weight = models.DecimalField(max_digits=7, decimal_places=2)
    reps = models.PositiveIntegerField()
    estimated_1rm = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        null=True,
        blank=True,
        help_text='Estimated 1RM using Epley formula.',
    )

    session = models.ForeignKey(
        WorkoutSession,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='personal_records',
    )
    date = models.DateField(default=timezone.now)
    previous_record = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        null=True,
        blank=True,
        help_text='Previous best weight for this exercise.',
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date']

    def __str__(self):
        return f'{self.exercise.name} PR: {self.weight} kg × {self.reps} ({self.athlete.user.username})'

    def get_display(self):
        """Human-readable display of this record."""
        if self.weight and self.weight > 0:
            return f'{self.weight} kg'
        return f'BW × {self.reps}'

    def get_improvement(self):
        """How much weight was added over the previous PR."""
        if self.previous_record:
            return self.weight - self.previous_record
        return None
