"""
Views for the programs app.

Handles the My Program dashboard, program generation,
workout details, and block archive.
"""

from datetime import timedelta

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.utils import timezone

from athletes.decorators import onboarding_required
from tracker.models import WorkoutSession
from adjustments.models import DailyReadiness
from .models import TrainingBlock, Workout
from .generators import get_generator_for_goal


# ---------------------------------------------------------------------------
# Home / Dashboard
# ---------------------------------------------------------------------------

@onboarding_required
def program_view(request):
    """
    Home dashboard — shows today's workout from the active block.
    """
    athlete = request.user.athlete
    training_block = TrainingBlock.objects.filter(
        athlete=athlete,
        status=TrainingBlock.StatusChoices.ACTIVE,
    ).first()

    if not training_block:
        return render(request, 'programs/dashboard.html', {'training_block': None})

    # Find today's workout
    today = timezone.localdate()
    block_start_monday = training_block.start_date - timedelta(days=training_block.start_date.weekday())
    weeks_passed = (today - block_start_monday).days // 7
    current_week = max(1, min(weeks_passed + 1, training_block.duration_weeks or 4))

    if current_week != training_block.current_week:
        training_block.current_week = current_week
        training_block.save(update_fields=['current_week'])

    day_of_week = today.weekday()  # 0=Monday

    todays_workout = Workout.objects.filter(
        training_block=training_block,
        week_number=training_block.current_week,
        day_of_week=day_of_week,
        is_rest_day=False,
    ).first()

    workout_logged_today = False
    workout_exercises = []
    
    if todays_workout:
        workout_exercises = todays_workout.get_exercises_ordered()
        workout_logged_today = WorkoutSession.objects.filter(
            athlete=athlete,
            workout=todays_workout,
            date=today,
            completed=True
        ).exists()

    # Weekly overview
    week_workouts = training_block.get_week_workouts(training_block.current_week)

    # Calculate week date range aligned to Monday
    block_start_monday = training_block.start_date - timedelta(days=training_block.start_date.weekday())
    week_start = block_start_monday + timedelta(weeks=training_block.current_week - 1)
    week_end = week_start + timedelta(days=6)

    # Build weekly grid data
    current_week_days = []
    day_names = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
    workout_map = {wo.day_of_week: wo for wo in week_workouts}
    
    week_sessions_qs = WorkoutSession.objects.filter(
        athlete=athlete,
        training_block=training_block,
        date__gte=week_start,
        date__lte=week_end,
        completed=True
    )
    completed_workout_ids = set(week_sessions_qs.values_list('workout_id', flat=True))

    for day_idx in range(7):
        day_date = week_start + timedelta(days=day_idx)
        wo = workout_map.get(day_idx)
        
        status = 'upcoming'
        is_today = (day_date == today)
        
        if wo:
            if wo.is_rest_day:
                status = 'rest'
            elif wo.id in completed_workout_ids:
                status = 'completed'
            elif day_date < today:
                status = 'missed'
            else:
                status = 'upcoming'
        else:
            status = 'rest'
            
        tag = 'Rest'
        if wo and not wo.is_rest_day:
            tag = wo.name.split()[0] if len(wo.name.split()) > 0 else 'Workout'
            
        current_week_days.append({
            'day_name': day_names[day_idx],
            'date': day_date,
            'is_today': is_today,
            'status': status,
            'tag': tag
        })
        
    # Readiness
    latest_readiness = DailyReadiness.objects.filter(athlete=athlete).order_by('-date').first()
    
    fatigue_score = 0
    cns_stress = 0
    muscular_load = 0
    volume_load = 0
    
    if latest_readiness:
        fatigue_score = latest_readiness.fatigue_score or 0
        cns_stress = latest_readiness.cns_stress or 0
        muscular_load = int(((11 - (latest_readiness.muscle_soreness or 10)) / 10.0) * 100)
        volume_load = max(0, fatigue_score - 10)  # simplistic proxy for now
        
    gauge_offset = int(377 - (377 * fatigue_score / 100))

    context = {
        'training_block': training_block,
        'todays_workout': todays_workout,
        'workout_exercises': workout_exercises,
        'workout_logged_today': workout_logged_today,
        'current_week_days': current_week_days,
        'latest_readiness': latest_readiness,
        'fatigue_score': fatigue_score,
        'cns_stress': cns_stress,
        'muscular_load': muscular_load,
        'volume_load': volume_load,
        'gauge_offset': gauge_offset,
        'week_start': week_start,
        'week_end': week_end,
    }
    return render(request, 'programs/dashboard.html', context)


# ---------------------------------------------------------------------------
# My Program
# ---------------------------------------------------------------------------

@onboarding_required
def my_program(request):
    """
    Full program dashboard — block overview, weekly matrix, exercise breakdown.
    """
    athlete = request.user.athlete
    training_block = TrainingBlock.objects.filter(
        athlete=athlete,
        status=TrainingBlock.StatusChoices.ACTIVE,
    ).first()

    if not training_block:
        return render(request, 'programs/no_program.html', {'athlete': athlete})

    # ----- Block overview data -----
    progress_pct = training_block.get_progress_percentage()
    total_sessions = training_block.get_total_sessions()
    weeks_until_deload = training_block.get_weeks_until_deload()

    # Week markers (W1, W2, ..., Wn)
    week_markers = []
    for w in range(1, training_block.duration_weeks + 1):
        marker = {
            'number': w,
            'label': f'W{w}',
            'is_current': w == training_block.current_week,
            'is_deload': w == training_block.deload_week,
            'is_past': w < training_block.current_week,
        }
        if w == training_block.deload_week:
            marker['label'] = f'W{w} ↓'
        week_markers.append(marker)

    # ----- Weekly matrix data -----
    day_names = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
    matrix_weeks = []
    
    block_start_monday = training_block.start_date - timedelta(days=training_block.start_date.weekday())
    
    for w in range(1, training_block.duration_weeks + 1):
        week_start = block_start_monday + timedelta(weeks=w - 1)
        week_end = week_start + timedelta(days=6)
        matrix_weeks.append({
            'number': w,
            'label': f'W{w}',
            'date_range': f"{week_start.strftime('%b %-d')}–{week_end.strftime('%-d')}",
            'is_current': w == training_block.current_week,
            'is_deload': w == training_block.deload_week,
        })

    # Build matrix: 7 rows (days) × N columns (weeks)
    # Each cell = workout for that day+week
    all_workouts = Workout.objects.filter(
        training_block=training_block
    ).order_by('week_number', 'day_of_week')

    # Index workouts by (week, day)
    workout_map = {}
    for wo in all_workouts:
        workout_map[(wo.week_number, wo.day_of_week)] = wo

    matrix_rows = []
    for day_idx in range(7):
        row = {
            'day_name': day_names[day_idx],
            'cells': [],
        }
        for w in range(1, training_block.duration_weeks + 1):
            workout = workout_map.get((w, day_idx))
            cell = {
                'week': w,
                'is_current_week': w == training_block.current_week,
                'is_deload': w == training_block.deload_week,
                'workout': workout,
            }

            if workout:
                if workout.is_rest_day:
                    cell['status'] = 'rest'
                    cell['display'] = 'Rest'
                elif w < training_block.current_week:
                    cell['status'] = 'done'
                    cell['display'] = workout.name
                elif w == training_block.current_week:
                    # Check if today
                    today = timezone.localdate()
                    workout_date = block_start_monday + timedelta(
                        weeks=w - 1, days=day_idx
                    )
                    if workout_date == today:
                        cell['status'] = 'today'
                        cell['display'] = workout.name
                    elif workout_date < today:
                        cell['status'] = 'done'
                        cell['display'] = workout.name
                    else:
                        cell['status'] = 'upcoming'
                        cell['display'] = workout.name
                elif w == training_block.deload_week:
                    cell['status'] = 'deload'
                    cell['display'] = workout.name
                else:
                    cell['status'] = 'upcoming'
                    cell['display'] = workout.name
            else:
                cell['status'] = 'rest'
                cell['display'] = 'Rest'

            row['cells'].append(cell)
        matrix_rows.append(row)

    # ----- Exercise breakdown (unique workouts from week 1) -----
    unique_workouts = training_block.get_unique_workouts()
    workout_breakdowns = []
    workout_colors = ['var(--brand-red)', 'var(--success-green)', '#4a9fd4', '#d4881a', '#9b59b6', '#e67e22']
    for idx, wo in enumerate(unique_workouts):
        exercises_ordered = wo.get_exercises_ordered()
        # Determine the days this workout appears on
        day_indices = Workout.objects.filter(
            training_block=training_block,
            name=wo.name,
            week_number=1,
            is_rest_day=False,
        ).values_list('day_of_week', flat=True)
        days_display = ' / '.join(day_names[d] for d in day_indices)

        workout_breakdowns.append({
            'workout': wo,
            'exercises': exercises_ordered,
            'color': workout_colors[idx % len(workout_colors)],
            'days_display': days_display,
            'index': idx + 1,
        })

    # ----- Weekly volume estimate -----
    week1_workouts = training_block.get_week_workouts(1)
    weekly_volume = sum(
        float(wo.get_total_volume()) for wo in week1_workouts if not wo.is_rest_day
    )
    if weekly_volume >= 1000:
        volume_display = f"~{int(weekly_volume / 1000)}k"
    else:
        volume_display = f"~{int(weekly_volume)}"

    context = {
        'training_block': training_block,
        'athlete': athlete,
        'progress_pct': progress_pct,
        'total_sessions': total_sessions,
        'weeks_until_deload': weeks_until_deload,
        'week_markers': week_markers,
        'matrix_weeks': matrix_weeks,
        'matrix_rows': matrix_rows,
        'workout_breakdowns': workout_breakdowns,
        'volume_display': volume_display,
        'duration_weeks': training_block.duration_weeks,
    }
    return render(request, 'programs/my_program.html', context)


# ---------------------------------------------------------------------------
# Generate Program
# ---------------------------------------------------------------------------

@onboarding_required
def program_generate_view(request):
    """
    Trigger program generation.
    POST: create a new TrainingBlock using the appropriate generator.
    GET: show confirmation page.
    """
    athlete = request.user.athlete

    if request.method == 'POST':
        generator = get_generator_for_goal(athlete)
        new_block = generator.generate()
        messages.success(
            request,
            f'New program generated: "{new_block.name}" — {new_block.duration_weeks} weeks, {new_block.split_type} split.'
        )
        return redirect('programs:my_program')

    # GET — show generate confirmation page
    existing = TrainingBlock.objects.filter(
        athlete=athlete,
        status=TrainingBlock.StatusChoices.ACTIVE,
    ).first()

    context = {
        'athlete': athlete,
        'existing_block': existing,
    }
    return render(request, 'programs/generate.html', context)


# ---------------------------------------------------------------------------
# Program Detail (full block view)
# ---------------------------------------------------------------------------

@onboarding_required
def program_detail_view(request, block_id):
    """View a specific training block in detail."""
    athlete = request.user.athlete
    training_block = get_object_or_404(TrainingBlock, pk=block_id, athlete=athlete)

    workouts = training_block.workouts.filter(is_rest_day=False).order_by('week_number', 'order_in_week')

    context = {
        'training_block': training_block,
        'workouts': workouts,
    }
    return render(request, 'programs/detail.html', context)


# ---------------------------------------------------------------------------
# Workout Detail
# ---------------------------------------------------------------------------

@onboarding_required
def workout_detail_view(request, workout_id):
    """Show a single workout's exercises, sets, reps, and weights."""
    athlete = request.user.athlete
    workout = get_object_or_404(
        Workout,
        pk=workout_id,
        training_block__athlete=athlete,
    )
    exercises = workout.get_exercises_ordered()

    context = {
        'workout': workout,
        'exercises': exercises,
        'training_block': workout.training_block,
    }
    return render(request, 'programs/workout_detail.html', context)


# ---------------------------------------------------------------------------
# Block Archive
# ---------------------------------------------------------------------------

@onboarding_required
def block_archive_view(request):
    """List all completed / archived blocks for the athlete."""
    athlete = request.user.athlete
    blocks = TrainingBlock.objects.filter(
        athlete=athlete,
        status__in=[
            TrainingBlock.StatusChoices.COMPLETED,
            TrainingBlock.StatusChoices.ARCHIVED,
        ],
    ).order_by('-created_at')

    context = {
        'blocks': blocks,
        'athlete': athlete,
    }
    return render(request, 'programs/block_archive.html', context)


# ---------------------------------------------------------------------------
# Log Workout (existing stub — kept for sidebar link)
# ---------------------------------------------------------------------------

@onboarding_required
def log_workout(request):
    """
    Log a workout session.
    Finds today's workout and redirects to the tracker's log form.
    If no workout today or already logged, renders the log_workout template with context.
    """
    athlete = request.user.athlete
    training_block = TrainingBlock.objects.filter(
        athlete=athlete,
        status=TrainingBlock.StatusChoices.ACTIVE,
    ).first()

    # Find today's workout for pre-populating the log form
    todays_workout = None
    workout_logged_today = False
    
    if training_block:
        today = timezone.localdate()
        day_of_week = today.weekday()
        todays_workout = Workout.objects.filter(
            training_block=training_block,
            week_number=training_block.current_week,
            day_of_week=day_of_week,
            is_rest_day=False,
        ).first()

        # Check if already logged
        if todays_workout:
            workout_logged_today = WorkoutSession.objects.filter(
                athlete=athlete,
                workout=todays_workout,
                date=today,
                completed=True
            ).exists()
            
            # Redirect to tracker log form if workout found AND not already logged
            if not workout_logged_today:
                return redirect('tracker:log_workout', workout_id=todays_workout.pk)

    context = {
        'training_block': training_block,
        'workout': todays_workout,
        'workout_logged_today': workout_logged_today,
    }
    return render(request, 'programs/log_workout.html', context)
