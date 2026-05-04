from django.contrib import admin
from .models import DailyReadiness, AdjustmentLog

@admin.register(DailyReadiness)
class DailyReadinessAdmin(admin.ModelAdmin):
    list_display = ('athlete', 'date', 'fatigue_score', 'cns_stress', 'sleep_quality', 'muscle_soreness', 'energy_level')
    list_filter = ('athlete', 'date')
    readonly_fields = ('fatigue_score', 'cns_stress')


@admin.register(AdjustmentLog)
class AdjustmentLogAdmin(admin.ModelAdmin):
    list_display = ('title', 'athlete', 'date', 'model_used')
    list_filter = ('athlete', 'model_used', 'date')
    search_fields = ('title', 'reason')
