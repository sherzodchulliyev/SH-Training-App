from django.db import models
from django.utils import timezone
from athletes.models import Athlete
from programs.models import Exercise, TrainingBlock

class DailyReadiness(models.Model):
    """
    Tracks daily fatigue, sleep, and energy levels.
    """
    athlete = models.ForeignKey(Athlete, on_delete=models.CASCADE, related_name='readiness_logs')
    date = models.DateField(default=timezone.now)
    
    # Scale of 1-10
    sleep_quality = models.IntegerField(help_text="1 (Poor) to 10 (Excellent)")
    muscle_soreness = models.IntegerField(help_text="1 (Extreme) to 10 (None)")
    energy_level = models.IntegerField(help_text="1 (Exhausted) to 10 (High)")
    
    fatigue_score = models.IntegerField(help_text="Calculated 0-100 (higher means MORE fatigued)", null=True, blank=True)
    cns_stress = models.IntegerField(help_text="Calculated 0-100", null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ('athlete', 'date')
        ordering = ['-date']

    def __str__(self):
        return f"{self.athlete.user.username} - {self.date} (Fatigue: {self.fatigue_score})"

    def save(self, *args, **kwargs):
        # Calculate fatigue score (0-100)
        # Low sleep/soreness/energy = high fatigue.
        # Max inputs: sleep 10, soreness 10, energy 10.
        # Formula: Inverse of inputs out of 30.
        if self.sleep_quality and self.muscle_soreness and self.energy_level:
            raw_fatigue = ( (11 - self.sleep_quality) + (11 - self.muscle_soreness) + (11 - self.energy_level) ) / 30.0
            self.fatigue_score = int(raw_fatigue * 100)
            
            # Simple CNS proxy mostly driven by sleep and energy
            raw_cns = ( (11 - self.sleep_quality) * 1.5 + (11 - self.energy_level) ) / 25.0
            self.cns_stress = min(100, int(raw_cns * 100))
        super().save(*args, **kwargs)


class AdjustmentLog(models.Model):
    """
    Records an automated or manual adjustment made to the program.
    """
    athlete = models.ForeignKey(Athlete, on_delete=models.CASCADE, related_name='adjustments')
    training_block = models.ForeignKey(TrainingBlock, on_delete=models.SET_NULL, null=True, blank=True, related_name='adjustments')
    exercise = models.ForeignKey(Exercise, on_delete=models.SET_NULL, null=True, blank=True)
    
    date = models.DateField(default=timezone.now)
    title = models.CharField(max_length=200, help_text="e.g. 'Weight progression — Bench Press'")
    model_used = models.CharField(max_length=100, help_text="e.g. 'ProgressionStrategy', 'FatigueModel'")
    reason = models.TextField(help_text="e.g. 'Hit target reps for 3 consecutive sessions.'")
    
    impact_tags = models.JSONField(
        default=list, 
        help_text='List of dicts: [{"type": "increase|decrease|neutral", "text": "+5 kg -> 90 kg"}]'
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-date', '-created_at']

    def __str__(self):
        return f"{self.title} ({self.date})"
