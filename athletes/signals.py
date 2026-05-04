from django.db.models.signals import post_save
from django.dispatch import receiver
from django.conf import settings
from .models import Athlete

@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_athlete_profile(sender, instance, created, **kwargs):
    """Automatically create an Athlete profile when a new User is created."""
    if created:
        Athlete.objects.create(user=instance, onboarding_completed=False)

@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def save_athlete_profile(sender, instance, **kwargs):
    """Automatically save the Athlete profile when User is saved."""
    try:
        instance.athlete.save()
    except Athlete.DoesNotExist:
        pass
