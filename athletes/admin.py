from django.contrib import admin
from .models import Athlete

@admin.register(Athlete)
class AthleteAdmin(admin.ModelAdmin):
    list_display = ('user', 'goal', 'days_per_week', 'experience_level', 'onboarding_completed')
    list_filter = ('goal', 'experience_level', 'onboarding_completed')
    search_fields = ('user__username', 'user__email')
    readonly_fields = ('created_at', 'updated_at')
