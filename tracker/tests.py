"""
Tests for the tracker app.

Covers:
- WorkoutSession creation and volume calculation
- ExerciseLog volume
- PR detection logic
- Streak calculation
- Chart data helpers
- Log workout POST flow
"""

from decimal import Decimal
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from django.contrib.auth import get_user_model
from athletes.models import Athlete
from programs.models import Exercise, TrainingBlock, Workout, WorkoutExercise
from tracker.models import WorkoutSession, ExerciseLog, PersonalRecord
from tracker.views import _calculate_streak, _get_weekly_volume_data, _detect_prs

User = get_user_model()


def _create_athlete(username='tracker_test', **kwargs):
    """Create a User and update the auto-created Athlete profile."""
    defaults = {
        'goal': 'HYPERTROPHY',
        'days_per_week': 4,
        'experience_level': 'INTERMEDIATE',
        'session_duration': 60,
        'weight': Decimal('80'),
        'onboarding_completed': True,
    }
    defaults.update(kwargs)
    user = User.objects.create_user(username=username, password='testpass')
    athlete = user.athlete
    for key, val in defaults.items():
        setattr(athlete, key, val)
    athlete.save()
    return user, athlete


def _create_exercise(name='Bench Press', **kwargs):
    defaults = {
        'primary_muscle_group': 'Chest',
        'type': 'COMPOUND',
        'equipment': 'Barbell',
        'difficulty': 'BEGINNER',
    }
    defaults.update(kwargs)
    return Exercise.objects.create(name=name, **defaults)


class WorkoutSessionModelTest(TestCase):
    """Test WorkoutSession model methods."""

    def setUp(self):
        self.user, self.athlete = _create_athlete('session_test')
        self.exercise = _create_exercise()
        self.session = WorkoutSession.objects.create(
            athlete=self.athlete,
            date=timezone.now().date(),
            completed=True,
        )

    def test_str(self):
        self.assertIn('session_test', str(self.session))

    def test_get_total_volume(self):
        ExerciseLog.objects.create(
            session=self.session, exercise=self.exercise,
            set_number=1, weight=Decimal('80'), reps=10, completed=True,
        )
        ExerciseLog.objects.create(
            session=self.session, exercise=self.exercise,
            set_number=2, weight=Decimal('80'), reps=8, completed=True,
        )
        # 80*10 + 80*8 = 1440
        self.assertEqual(self.session.get_total_volume(), Decimal('1440'))

    def test_get_total_volume_excludes_incomplete(self):
        ExerciseLog.objects.create(
            session=self.session, exercise=self.exercise,
            set_number=1, weight=Decimal('80'), reps=10, completed=True,
        )
        ExerciseLog.objects.create(
            session=self.session, exercise=self.exercise,
            set_number=2, weight=Decimal('80'), reps=8, completed=False,
        )
        # Only completed: 80*10 = 800
        self.assertEqual(self.session.get_total_volume(), Decimal('800'))

    def test_get_exercise_count(self):
        ex2 = _create_exercise('Squat', primary_muscle_group='Legs')
        ExerciseLog.objects.create(
            session=self.session, exercise=self.exercise,
            set_number=1, weight=Decimal('80'), reps=10,
        )
        ExerciseLog.objects.create(
            session=self.session, exercise=ex2,
            set_number=1, weight=Decimal('100'), reps=5,
        )
        self.assertEqual(self.session.get_exercise_count(), 2)

    def test_get_total_sets(self):
        ExerciseLog.objects.create(
            session=self.session, exercise=self.exercise,
            set_number=1, weight=Decimal('80'), reps=10, completed=True,
        )
        ExerciseLog.objects.create(
            session=self.session, exercise=self.exercise,
            set_number=2, weight=Decimal('80'), reps=8, completed=True,
        )
        self.assertEqual(self.session.get_total_sets(), 2)


class ExerciseLogModelTest(TestCase):
    """Test ExerciseLog model methods."""

    def setUp(self):
        _, self.athlete = _create_athlete('log_test')
        self.exercise = _create_exercise('Deadlift')
        self.session = WorkoutSession.objects.create(
            athlete=self.athlete, date=timezone.now().date(),
        )
        self.log = ExerciseLog.objects.create(
            session=self.session, exercise=self.exercise,
            set_number=1, weight=Decimal('140'), reps=5,
        )

    def test_str(self):
        self.assertIn('Deadlift', str(self.log))
        self.assertIn('140', str(self.log))

    def test_get_volume(self):
        # 140 * 5 = 700
        self.assertEqual(self.log.get_volume(), Decimal('700'))


class PersonalRecordModelTest(TestCase):
    """Test PersonalRecord model methods."""

    def setUp(self):
        _, self.athlete = _create_athlete('pr_test')
        self.exercise = _create_exercise('OHP')

    def test_get_display(self):
        pr = PersonalRecord.objects.create(
            athlete=self.athlete, exercise=self.exercise,
            weight=Decimal('60'), reps=5, estimated_1rm=Decimal('70'),
            date=timezone.now().date(),
        )
        self.assertEqual(pr.get_display(), '60 kg')

    def test_get_improvement(self):
        pr = PersonalRecord.objects.create(
            athlete=self.athlete, exercise=self.exercise,
            weight=Decimal('60'), reps=5, estimated_1rm=Decimal('70'),
            date=timezone.now().date(), previous_record=Decimal('55'),
        )
        self.assertEqual(pr.get_improvement(), Decimal('5'))

    def test_get_improvement_no_previous(self):
        pr = PersonalRecord.objects.create(
            athlete=self.athlete, exercise=self.exercise,
            weight=Decimal('60'), reps=5, estimated_1rm=Decimal('70'),
            date=timezone.now().date(),
        )
        self.assertIsNone(pr.get_improvement())


class StreakTest(TestCase):
    """Test the streak calculation helper."""

    def setUp(self):
        _, self.athlete = _create_athlete('streak_test')

    def test_zero_streak(self):
        self.assertEqual(_calculate_streak(self.athlete), 0)

    def test_streak_today_only(self):
        WorkoutSession.objects.create(
            athlete=self.athlete, date=timezone.now().date(), completed=True,
        )
        self.assertEqual(_calculate_streak(self.athlete), 1)

    def test_consecutive_days(self):
        today = timezone.now().date()
        for i in range(5):
            WorkoutSession.objects.create(
                athlete=self.athlete, date=today - timedelta(days=i), completed=True,
            )
        self.assertEqual(_calculate_streak(self.athlete), 5)

    def test_broken_streak(self):
        today = timezone.now().date()
        # Today and yesterday logged
        WorkoutSession.objects.create(athlete=self.athlete, date=today, completed=True)
        WorkoutSession.objects.create(athlete=self.athlete, date=today - timedelta(days=1), completed=True)
        # Day before yesterday = gap
        # 3 days ago logged
        WorkoutSession.objects.create(athlete=self.athlete, date=today - timedelta(days=3), completed=True)
        self.assertEqual(_calculate_streak(self.athlete), 2)


class PRDetectionTest(TestCase):
    """Test automatic PR detection on session save."""

    def setUp(self):
        _, self.athlete = _create_athlete('pr_detect_test')
        self.exercise = _create_exercise('Bench PR Test')

    def test_first_session_creates_pr(self):
        session = WorkoutSession.objects.create(
            athlete=self.athlete, date=timezone.now().date(),
        )
        ExerciseLog.objects.create(
            session=session, exercise=self.exercise,
            set_number=1, weight=Decimal('80'), reps=8, completed=True,
        )
        prs = _detect_prs(session, self.athlete)
        self.assertEqual(len(prs), 1)
        self.assertEqual(prs[0].weight, Decimal('80'))

    def test_higher_weight_creates_new_pr(self):
        # First session
        s1 = WorkoutSession.objects.create(
            athlete=self.athlete, date=timezone.now().date() - timedelta(days=7),
        )
        ExerciseLog.objects.create(
            session=s1, exercise=self.exercise,
            set_number=1, weight=Decimal('80'), reps=8, completed=True,
        )
        _detect_prs(s1, self.athlete)

        # Second session with heavier weight
        s2 = WorkoutSession.objects.create(
            athlete=self.athlete, date=timezone.now().date(),
        )
        ExerciseLog.objects.create(
            session=s2, exercise=self.exercise,
            set_number=1, weight=Decimal('85'), reps=8, completed=True,
        )
        prs = _detect_prs(s2, self.athlete)
        self.assertEqual(len(prs), 1)
        self.assertEqual(prs[0].weight, Decimal('85'))
        self.assertEqual(prs[0].previous_record, Decimal('80'))

    def test_lower_weight_no_pr(self):
        # First session
        s1 = WorkoutSession.objects.create(
            athlete=self.athlete, date=timezone.now().date() - timedelta(days=7),
        )
        ExerciseLog.objects.create(
            session=s1, exercise=self.exercise,
            set_number=1, weight=Decimal('80'), reps=8, completed=True,
        )
        _detect_prs(s1, self.athlete)

        # Second session with lighter weight
        s2 = WorkoutSession.objects.create(
            athlete=self.athlete, date=timezone.now().date(),
        )
        ExerciseLog.objects.create(
            session=s2, exercise=self.exercise,
            set_number=1, weight=Decimal('70'), reps=8, completed=True,
        )
        prs = _detect_prs(s2, self.athlete)
        self.assertEqual(len(prs), 0)


class VolumeDataTest(TestCase):
    """Test weekly volume chart data generation."""

    def setUp(self):
        _, self.athlete = _create_athlete('volume_test')
        self.exercise = _create_exercise('Volume Bench')

    def test_empty_returns_zeros(self):
        labels, data = _get_weekly_volume_data(self.athlete, num_weeks=4)
        self.assertEqual(len(labels), 4)
        self.assertEqual(len(data), 4)
        self.assertTrue(all(v == 0 for v in data))

    def test_volume_appears_in_correct_week(self):
        today = timezone.now().date()
        session = WorkoutSession.objects.create(
            athlete=self.athlete, date=today, completed=True,
        )
        ExerciseLog.objects.create(
            session=session, exercise=self.exercise,
            set_number=1, weight=Decimal('100'), reps=10, completed=True,
        )
        labels, data = _get_weekly_volume_data(self.athlete, num_weeks=4)
        # Last week should have 1000
        self.assertEqual(data[-1], 1000.0)
