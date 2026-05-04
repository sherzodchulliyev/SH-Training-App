from django.db import models
from django.conf import settings
from django.utils import timezone

class Athlete(models.Model):
    class GoalChoices(models.TextChoices):
        STRENGTH = 'STRENGTH', 'Strength'
        HYPERTROPHY = 'HYPERTROPHY', 'Hypertrophy'
        ENDURANCE = 'ENDURANCE', 'Endurance'

    class ExperienceChoices(models.TextChoices):
        BEGINNER = 'BEGINNER', 'Beginner'
        INTERMEDIATE = 'INTERMEDIATE', 'Intermediate'
        ADVANCED = 'ADVANCED', 'Advanced'

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='athlete')
    
    # Training Preferences
    goal = models.CharField(max_length=20, choices=GoalChoices.choices, null=True, blank=True)
    days_per_week = models.IntegerField(null=True, blank=True)
    session_duration = models.IntegerField(null=True, blank=True)
    experience_level = models.CharField(max_length=20, choices=ExperienceChoices.choices, null=True, blank=True)
    
    # Personal Stats
    weight = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True) # in kg
    height = models.IntegerField(null=True, blank=True) # in cm
    age = models.IntegerField(null=True, blank=True)
    profile_picture = models.ImageField(upload_to='profile_pics/', null=True, blank=True)
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    onboarding_completed = models.BooleanField(default=False)

    def __str__(self):
        return self.user.username

    def get_goal_display_verbose(self):
        if self.goal == self.GoalChoices.HYPERTROPHY:
            return "8–12 reps · Higher volume · Muscle growth focus"
        elif self.goal == self.GoalChoices.STRENGTH:
            return "3–6 reps · Higher intensity · Max force production"
        elif self.goal == self.GoalChoices.ENDURANCE:
            return "15+ reps · Lower rest · Cardiovascular conditioning"
        return ""

    def get_experience_months(self):
        """Calculate months since creation for progression tracking."""
        if not self.created_at:
            return 0
        diff_days = (timezone.now() - self.created_at).days
        return diff_days // 30

    def get_bmi(self):
        """Calculate BMI if weight and height exist."""
        if self.weight and self.height:
            height_in_meters = self.height / 100
            return round(float(self.weight) / (height_in_meters ** 2), 1)
        return None

    @property
    def is_beginner(self):
        return self.experience_level == self.ExperienceChoices.BEGINNER

    @property
    def is_intermediate(self):
        return self.experience_level == self.ExperienceChoices.INTERMEDIATE

    @property
    def is_advanced(self):
        return self.experience_level == self.ExperienceChoices.ADVANCED
