"""
Admin configuration for the tracker app.
"""

from django.contrib import admin
from .models import WorkoutSession, ExerciseLog, PersonalRecord


class ExerciseLogInline(admin.TabularInline):
    model = ExerciseLog
    extra = 0
    fields = ('exercise', 'set_number', 'weight', 'reps', 'completed', 'notes')
    readonly_fields = ()
    autocomplete_fields = ['exercise']


class PersonalRecordInline(admin.TabularInline):
    model = PersonalRecord
    extra = 0
    fields = ('exercise', 'weight', 'reps', 'estimated_1rm', 'previous_record', 'date')
    readonly_fields = ('estimated_1rm', 'previous_record', 'date')
    fk_name = 'session'


@admin.register(WorkoutSession)
class WorkoutSessionAdmin(admin.ModelAdmin):
    list_display = ('athlete', 'workout_name', 'date', 'duration_minutes', 'completed', 'total_volume')
    list_filter = ('completed', 'date', 'athlete')
    search_fields = ('athlete__user__username', 'notes')
    date_hierarchy = 'date'
    inlines = [ExerciseLogInline, PersonalRecordInline]

    def workout_name(self, obj):
        return obj.workout.name if obj.workout else 'Ad-hoc'
    workout_name.short_description = 'Workout'

    def total_volume(self, obj):
        vol = obj.get_total_volume()
        return f'{vol:,.0f} kg'
    total_volume.short_description = 'Volume'


@admin.register(ExerciseLog)
class ExerciseLogAdmin(admin.ModelAdmin):
    list_display = ('exercise', 'set_number', 'weight', 'reps', 'completed', 'session_date')
    list_filter = ('completed', 'exercise')
    search_fields = ('exercise__name',)

    def session_date(self, obj):
        return obj.session.date
    session_date.short_description = 'Date'


@admin.register(PersonalRecord)
class PersonalRecordAdmin(admin.ModelAdmin):
    list_display = ('athlete', 'exercise', 'weight', 'reps', 'estimated_1rm', 'date', 'improvement')
    list_filter = ('athlete', 'exercise', 'date')
    search_fields = ('exercise__name', 'athlete__user__username')

    def improvement(self, obj):
        imp = obj.get_improvement()
        if imp:
            return f'+{imp} kg'
        return '—'
    improvement.short_description = 'Δ'
