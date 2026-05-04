from django.contrib import admin
from .models import Exercise, TrainingBlock, Workout, WorkoutExercise


# ---------------------------------------------------------------------------
# Inlines
# ---------------------------------------------------------------------------

class WorkoutExerciseInline(admin.TabularInline):
    model = WorkoutExercise
    extra = 0
    fields = ('order', 'exercise', 'sets', 'reps_min', 'reps_max', 'target_weight', 'rest_seconds', 'notes')
    ordering = ('order',)


class WorkoutInline(admin.TabularInline):
    model = Workout
    extra = 0
    fields = ('name', 'week_number', 'day_of_week', 'order_in_week', 'is_rest_day', 'estimated_duration')
    ordering = ('week_number', 'day_of_week')
    show_change_link = True


# ---------------------------------------------------------------------------
# Model Admin
# ---------------------------------------------------------------------------

@admin.register(Exercise)
class ExerciseAdmin(admin.ModelAdmin):
    list_display = ('name', 'primary_muscle_group', 'type', 'difficulty', 'equipment')
    list_filter = ('type', 'difficulty', 'primary_muscle_group')
    search_fields = ('name',)
    ordering = ('primary_muscle_group', 'name')


@admin.register(TrainingBlock)
class TrainingBlockAdmin(admin.ModelAdmin):
    list_display = ('athlete', 'name', 'goal', 'status', 'current_week', 'duration_weeks', 'created_at')
    list_filter = ('status', 'goal', 'duration_weeks')
    readonly_fields = ('created_at',)
    inlines = [WorkoutInline]
    ordering = ('-created_at',)


@admin.register(Workout)
class WorkoutAdmin(admin.ModelAdmin):
    list_display = ('training_block', 'name', 'week_number', 'day_of_week', 'is_rest_day', 'estimated_duration')
    list_filter = ('week_number', 'is_rest_day')
    inlines = [WorkoutExerciseInline]
    ordering = ('training_block', 'week_number', 'day_of_week')


@admin.register(WorkoutExercise)
class WorkoutExerciseAdmin(admin.ModelAdmin):
    list_display = ('workout', 'exercise', 'order', 'sets', 'reps_min', 'reps_max', 'target_weight')
    list_filter = ('exercise__type',)
    ordering = ('workout', 'order')
