from django.test import TestCase
from django.utils import timezone
from django.contrib.auth import get_user_model
from decimal import Decimal
import datetime

from athletes.models import Athlete
from programs.models import Exercise, TrainingBlock
from adjustments.models import DailyReadiness, AdjustmentLog

User = get_user_model()

class DailyReadinessTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='adj_test', password='testpass')
        self.athlete = getattr(self.user, 'athlete')

    def test_fatigue_calculation(self):
        # Excellent readiness
        dr = DailyReadiness.objects.create(
            athlete=self.athlete,
            date=timezone.now().date(),
            sleep_quality=10,
            muscle_soreness=10,
            energy_level=10
        )
        self.assertEqual(dr.fatigue_score, 10) # ((11-10) + (11-10) + (11-10))/30 = 3/30 = 10%
        self.assertEqual(dr.cns_stress, 10) # ((1) * 1.5 + 1)/25 = 2.5/25 = 10%

    def test_poor_readiness_calculation(self):
        # Poor readiness
        dr = DailyReadiness.objects.create(
            athlete=self.athlete,
            date=timezone.now().date() - datetime.timedelta(days=1),
            sleep_quality=2,
            muscle_soreness=3,
            energy_level=2
        )
        # raw_fatigue = (9 + 8 + 9) / 30 = 26/30 = 86%
        self.assertEqual(dr.fatigue_score, 86)
        # raw_cns = (9 * 1.5 + 9) / 25 = 22.5/25 = 90%
        self.assertEqual(dr.cns_stress, 90)


class AdjustmentLogTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='adj_log_test', password='testpass')
        self.athlete = getattr(self.user, 'athlete')
        self.exercise = Exercise.objects.create(name='Bench Press', primary_muscle_group='Chest')

    def test_adjustment_creation(self):
        adj = AdjustmentLog.objects.create(
            athlete=self.athlete,
            exercise=self.exercise,
            title='Weight progression',
            model_used='ProgressionStrategy',
            reason='Hit target reps for 3 consecutive sessions.',
            impact_tags=[{"type": "increase", "text": "+5 kg -> 90 kg"}]
        )
        
        self.assertEqual(adj.title, 'Weight progression')
        self.assertEqual(len(adj.impact_tags), 1)
        self.assertEqual(adj.impact_tags[0]['type'], 'increase')
        self.assertEqual(str(adj), f"Weight progression ({adj.date})")
