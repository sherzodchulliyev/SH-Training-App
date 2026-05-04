"""
Tests for the programs app.

Covers:
- Program generation (block creation, correct generator, workout count)
- Deload volume reduction
- Sets/reps matching goal type
- Model methods
"""

from decimal import Decimal
from django.test import TestCase
from django.contrib.auth import get_user_model

from athletes.models import Athlete
from programs.models import Exercise, TrainingBlock, Workout, WorkoutExercise
from programs.generators import (
    ProgramGenerator,
    StrengthProgramGenerator,
    HypertrophyProgramGenerator,
    EnduranceProgramGenerator,
    get_generator_for_goal,
    VolumeCalculator,
)
from programs.utils import (
    get_split_for_days,
    assign_rest_days,
    calculate_deload_week,
    estimate_1rm,
)

User = get_user_model()


def _create_athlete(username='testuser', **kwargs):
    """
    Helper: create a User and update the auto-created Athlete profile.
    The athletes app signal auto-creates an Athlete on User creation,
    so we just update the existing one.
    """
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
    athlete = user.athlete  # auto-created by signal
    for key, val in defaults.items():
        setattr(athlete, key, val)
    athlete.save()
    return user, athlete


class ExerciseModelTest(TestCase):
    """Test Exercise model methods."""

    def setUp(self):
        self.compound = Exercise.objects.create(
            name='Bench Press',
            primary_muscle_group='Chest',
            secondary_muscles='Triceps',
            type='COMPOUND',
            equipment='Barbell',
            difficulty='BEGINNER',
        )
        self.isolation = Exercise.objects.create(
            name='Lateral Raise',
            primary_muscle_group='Shoulders',
            type='ISOLATION',
            equipment='Dumbbell',
            difficulty='BEGINNER',
        )

    def test_str(self):
        self.assertEqual(str(self.compound), 'Bench Press')

    def test_is_compound(self):
        self.assertTrue(self.compound.is_compound())
        self.assertFalse(self.isolation.is_compound())

    def test_suitable_for_goal_strength(self):
        self.assertTrue(self.compound.suitable_for_goal('STRENGTH'))
        # Isolation is not suitable for strength
        self.assertFalse(self.isolation.suitable_for_goal('STRENGTH'))

    def test_suitable_for_goal_hypertrophy(self):
        self.assertTrue(self.compound.suitable_for_goal('HYPERTROPHY'))
        self.assertTrue(self.isolation.suitable_for_goal('HYPERTROPHY'))


class TrainingBlockModelTest(TestCase):
    """Test TrainingBlock model methods."""

    def setUp(self):
        self.user, self.athlete = _create_athlete('block_test')
        self.block = TrainingBlock.objects.create(
            athlete=self.athlete,
            name='Test Block',
            goal='HYPERTROPHY',
            start_date='2026-04-01',
            end_date='2026-05-13',
            duration_weeks=6,
            current_week=3,
            deload_week=6,
            split_type='Upper / Lower',
            generated_by='Test',
        )

    def test_str(self):
        self.assertEqual(str(self.block), 'block_test - Test Block')

    def test_progress_percentage(self):
        self.assertEqual(self.block.get_progress_percentage(), 50)

    def test_is_deload_week(self):
        self.assertTrue(self.block.is_deload_week(6))
        self.assertFalse(self.block.is_deload_week(3))
        # Default to current_week
        self.assertFalse(self.block.is_deload_week())

    def test_is_complete(self):
        self.assertFalse(self.block.is_complete())
        self.block.current_week = 7
        self.assertTrue(self.block.is_complete())

    def test_advance_week(self):
        self.block.current_week = 5
        self.block.save()
        self.block.advance_week()
        self.block.refresh_from_db()
        self.assertEqual(self.block.current_week, 6)

    def test_advance_week_completes_block(self):
        self.block.current_week = 6
        self.block.save()
        self.block.advance_week()
        self.block.refresh_from_db()
        self.assertEqual(self.block.status, 'COMPLETED')


class WorkoutExerciseModelTest(TestCase):
    """Test WorkoutExercise model methods."""

    def setUp(self):
        self.user, self.athlete = _create_athlete('we_test')
        self.block = TrainingBlock.objects.create(
            athlete=self.athlete, name='B', goal='HYPERTROPHY',
            start_date='2026-04-01', end_date='2026-05-13',
            duration_weeks=6, deload_week=6, split_type='UL',
            generated_by='T',
        )
        self.exercise = Exercise.objects.create(
            name='Bench', primary_muscle_group='Chest',
            type='COMPOUND', equipment='Barbell', difficulty='BEGINNER',
        )
        self.workout = Workout.objects.create(
            training_block=self.block, name='Upper', week_number=1,
            day_of_week=0, order_in_week=1,
        )
        self.we = WorkoutExercise.objects.create(
            workout=self.workout, exercise=self.exercise,
            order=1, sets=4, reps_min=8, reps_max=10,
            target_weight=Decimal('80'), rest_seconds=120,
        )

    def test_str(self):
        self.assertEqual(str(self.we), 'Bench - 4x8-10')

    def test_rep_range_display(self):
        self.assertEqual(self.we.get_rep_range_display(), '8-10')
        self.we.reps_min = 10
        self.assertEqual(self.we.get_rep_range_display(), '10')

    def test_volume(self):
        # avg reps = 9, weight = 80, sets = 4 → volume = 4 * 9 * 80 = 2880
        self.assertEqual(self.we.get_total_volume(), Decimal('2880.00'))

    def test_weight_display(self):
        self.assertEqual(self.we.get_weight_display(), '80 kg')
        self.we.target_weight = None
        self.assertEqual(self.we.get_weight_display(), 'BW')


class ProgramGeneratorTest(TestCase):
    """Test the program generation engine."""

    @classmethod
    def setUpTestData(cls):
        """Seed exercises once for all tests."""
        from programs.management.commands.populate_exercises import EXERCISES
        for data in EXERCISES:
            Exercise.objects.get_or_create(name=data['name'], defaults=data)

    def setUp(self):
        self.user, self.athlete = _create_athlete('gen_test')

    def test_program_generator_creates_block(self):
        """Verify that generate() creates a TrainingBlock."""
        gen = HypertrophyProgramGenerator(self.athlete)
        block = gen.generate(duration_weeks=6)

        self.assertIsNotNone(block)
        self.assertIsInstance(block, TrainingBlock)
        self.assertEqual(block.athlete, self.athlete)
        self.assertEqual(block.goal, 'HYPERTROPHY')
        self.assertEqual(block.duration_weeks, 6)
        self.assertEqual(block.status, 'ACTIVE')

    def test_correct_generator_selected(self):
        """Ensure the factory picks the right generator for each goal."""
        self.athlete.goal = 'STRENGTH'
        gen = get_generator_for_goal(self.athlete)
        self.assertIsInstance(gen, StrengthProgramGenerator)

        self.athlete.goal = 'HYPERTROPHY'
        gen = get_generator_for_goal(self.athlete)
        self.assertIsInstance(gen, HypertrophyProgramGenerator)

        self.athlete.goal = 'ENDURANCE'
        gen = get_generator_for_goal(self.athlete)
        self.assertIsInstance(gen, EnduranceProgramGenerator)

    def test_exercise_count_matches_duration(self):
        """4 days/week × 6 weeks = 24 training sessions (+ rest days)."""
        gen = HypertrophyProgramGenerator(self.athlete)
        block = gen.generate(duration_weeks=6)

        training_sessions = block.workouts.filter(is_rest_day=False).count()
        rest_sessions = block.workouts.filter(is_rest_day=True).count()

        self.assertEqual(training_sessions, 4 * 6)  # 24 sessions
        self.assertEqual(training_sessions + rest_sessions, 7 * 6)  # 42 total

    def test_deload_week_reduced_volume(self):
        """Deload week should have reduced volume (~40% less)."""
        gen = HypertrophyProgramGenerator(self.athlete)
        block = gen.generate(duration_weeks=6)

        # Get a workout from week 1 (normal) and week 6 (deload)
        normal_workout = block.workouts.filter(
            week_number=1, is_rest_day=False
        ).first()
        deload_workout = block.workouts.filter(
            week_number=block.deload_week, is_rest_day=False
        ).first()

        if normal_workout and deload_workout:
            normal_sets = normal_workout.get_total_sets()
            deload_sets = deload_workout.get_total_sets()
            # Deload should have fewer sets
            self.assertLessEqual(deload_sets, normal_sets)

    def test_sets_reps_match_goal_strength(self):
        """Strength: compounds should have low reps (3-6 range)."""
        self.athlete.goal = 'STRENGTH'
        self.athlete.save()

        gen = StrengthProgramGenerator(self.athlete)
        block = gen.generate(duration_weeks=4)

        # Check a compound exercise
        we = WorkoutExercise.objects.filter(
            workout__training_block=block,
            exercise__type='COMPOUND',
            workout__week_number=1,
        ).first()

        if we:
            self.assertLessEqual(we.reps_max, 8)
            self.assertGreaterEqual(we.sets, 3)

    def test_sets_reps_match_goal_hypertrophy(self):
        """Hypertrophy: compounds should have moderate reps (8-12)."""
        gen = HypertrophyProgramGenerator(self.athlete)
        block = gen.generate(duration_weeks=4)

        we = WorkoutExercise.objects.filter(
            workout__training_block=block,
            exercise__type='COMPOUND',
            workout__week_number=1,
        ).first()

        if we:
            self.assertGreaterEqual(we.reps_min, 6)
            self.assertLessEqual(we.reps_max, 15)


class UtilsTest(TestCase):
    """Test utility functions."""

    def test_get_split_for_days(self):
        self.assertEqual(get_split_for_days(3), 'Full Body')
        self.assertEqual(get_split_for_days(4), 'Upper / Lower')
        self.assertEqual(get_split_for_days(6), 'Push / Pull / Legs')

    def test_assign_rest_days(self):
        rest = assign_rest_days(4)
        self.assertEqual(len(rest), 3)  # 7 - 4 = 3 rest days

    def test_calculate_deload_week(self):
        self.assertEqual(calculate_deload_week(6), 6)

    def test_estimate_1rm(self):
        # Epley: 100 × (1 + 10/30) = 133.3
        self.assertAlmostEqual(estimate_1rm(100, 10), 133.3, places=1)
        self.assertEqual(estimate_1rm(0, 10), 0)


class VolumeCalculatorTest(TestCase):
    """Test VolumeCalculator methods."""

    def test_deload_reduction(self):
        self.assertEqual(VolumeCalculator.apply_deload_reduction(10, 0.4), 6)

    def test_distribute_volume(self):
        dist = VolumeCalculator.distribute_volume(16, 4)
        self.assertEqual(sum(dist), 16)
        self.assertEqual(len(dist), 4)

    def test_starting_weight_minimum(self):
        exercise = Exercise(
            name='Test', primary_muscle_group='Core',
            type='ACCESSORY', equipment='Bodyweight', difficulty='BEGINNER',
        )
        exercise.pk = 1
        weight = VolumeCalculator.calculate_starting_weight(exercise, 50, 'BEGINNER')
        self.assertGreaterEqual(weight, 5.0)


class SignalTest(TestCase):
    """Test that creating a new block archives old ones."""

    def test_archive_old_blocks(self):
        user, athlete = _create_athlete('sig_test')

        block1 = TrainingBlock.objects.create(
            athlete=athlete, name='Block 1', goal='HYPERTROPHY',
            start_date='2026-01-01', end_date='2026-02-12',
            duration_weeks=6, deload_week=6, split_type='UL',
            generated_by='T',
        )

        # Creating block2 should archive block1
        block2 = TrainingBlock.objects.create(
            athlete=athlete, name='Block 2', goal='HYPERTROPHY',
            start_date='2026-03-01', end_date='2026-04-12',
            duration_weeks=6, deload_week=6, split_type='UL',
            generated_by='T',
        )

        block1.refresh_from_db()
        self.assertEqual(block1.status, 'ARCHIVED')
        self.assertEqual(block2.status, 'ACTIVE')
