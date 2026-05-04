"""
Views for the tracker app.

Handles workout logging, progress dashboard (stats + charts),
session overview (history), and session detail.
"""

import json
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db.models import Sum, Count, Q, Max, F
from django.utils import timezone

from athletes.decorators import onboarding_required
from programs.models import Exercise, Workout, WorkoutExercise, TrainingBlock
from programs.utils import estimate_1rm
from .models import WorkoutSession, ExerciseLog, PersonalRecord


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _calculate_streak(athlete):
    """
    Calculate the current consecutive-day workout streak.
    Counts backwards from today — each day with at least one session counts.
    """
    sessions = (
        WorkoutSession.objects
        .filter(athlete=athlete, completed=True)
        .values_list('date', flat=True)
        .distinct()
        .order_by('-date')
    )

    if not sessions:
        return 0

    session_dates = set(sessions)
    today = timezone.localdate()
    streak = 0
    current = today

    while current in session_dates:
        streak += 1
        current -= timedelta(days=1)

    return streak


def _get_weekly_volume_data(athlete, num_weeks=8):
    """
    Return weekly volume totals for Chart.js.
    Returns (labels, data) for the last `num_weeks` weeks.
    """
    today = timezone.localdate()
    labels = []
    data = []

    for i in range(num_weeks - 1, -1, -1):
        week_end = today - timedelta(weeks=i)
        week_start = week_end - timedelta(days=6)
        labels.append(f'W{num_weeks - i}')

        volume = (
            ExerciseLog.objects
            .filter(
                session__athlete=athlete,
                session__completed=True,
                session__date__gte=week_start,
                session__date__lte=week_end,
                completed=True,
            )
            .aggregate(
                total=Sum(F('weight') * F('reps'))
            )['total']
        ) or 0
        data.append(float(volume))

    return labels, data


def _get_completion_data(athlete):
    """
    Return (completed_count, missed_count) for the doughnut chart.
    Missed = planned sessions in past weeks that were never logged.
    """
    completed = WorkoutSession.objects.filter(
        athlete=athlete, completed=True
    ).count()

    # Estimate missed from the active block
    active_block = TrainingBlock.objects.filter(
        athlete=athlete,
        status=TrainingBlock.StatusChoices.ACTIVE,
    ).first()

    missed = 0
    if active_block:
        today = timezone.localdate()
        # Count planned non-rest sessions in past weeks of this block
        past_planned = Workout.objects.filter(
            training_block=active_block,
            week_number__lt=active_block.current_week,
            is_rest_day=False,
        ).count()

        # Count sessions logged for this block
        logged = WorkoutSession.objects.filter(
            athlete=athlete,
            training_block=active_block,
            completed=True,
        ).count()

        missed = max(0, past_planned - logged)

    return completed, missed


def _get_progression_data(athlete, num_weeks=12):
    """
    Return exercise progression data for the top 3 most-logged compound exercises.
    Returns {exercise_name: [weight_per_week...], ...}
    """
    today = timezone.localdate()
    start_date = today - timedelta(weeks=num_weeks)

    # Find top 3 compound exercises by log count
    top_exercises = (
        ExerciseLog.objects
        .filter(
            session__athlete=athlete,
            session__completed=True,
            exercise__type='COMPOUND',
            session__date__gte=start_date,
        )
        .values('exercise__id', 'exercise__name')
        .annotate(log_count=Count('id'))
        .order_by('-log_count')[:3]
    )

    if not top_exercises:
        return [], {}

    labels = [f'W{i+1}' for i in range(num_weeks)]
    datasets = {}

    for ex_info in top_exercises:
        ex_id = ex_info['exercise__id']
        ex_name = ex_info['exercise__name']
        weekly_weights = []

        for i in range(num_weeks):
            week_start = start_date + timedelta(weeks=i)
            week_end = week_start + timedelta(days=6)

            max_weight = (
                ExerciseLog.objects
                .filter(
                    session__athlete=athlete,
                    session__completed=True,
                    exercise_id=ex_id,
                    session__date__gte=week_start,
                    session__date__lte=week_end,
                    completed=True,
                )
                .aggregate(max_w=Max('weight'))['max_w']
            )

            if max_weight:
                weekly_weights.append(float(max_weight))
            elif weekly_weights:
                # Carry forward the last known weight
                weekly_weights.append(weekly_weights[-1])
            else:
                weekly_weights.append(0)

        datasets[ex_name] = weekly_weights

    return labels, datasets


def _detect_prs(session, athlete):
    """
    After logging a session, check each exercise for new personal records.
    Compares max weight × reps (estimated 1RM) against previous best.
    Returns list of newly created PersonalRecord objects.
    """
    new_prs = []

    # Group logs by exercise
    exercise_logs = defaultdict(list)
    for log in session.exercise_logs.filter(completed=True):
        exercise_logs[log.exercise_id].append(log)

    for exercise_id, logs in exercise_logs.items():
        exercise = logs[0].exercise

        # Find the best set in this session (by estimated 1RM)
        best_log = max(logs, key=lambda l: estimate_1rm(float(l.weight), l.reps))
        best_1rm = Decimal(str(estimate_1rm(float(best_log.weight), best_log.reps)))

        # Get previous best 1RM for this exercise
        prev_pr = (
            PersonalRecord.objects
            .filter(athlete=athlete, exercise=exercise)
            .order_by('-estimated_1rm')
            .first()
        )

        prev_1rm = prev_pr.estimated_1rm if prev_pr else Decimal('0')

        if best_1rm > prev_1rm and best_1rm > 0:
            pr = PersonalRecord.objects.create(
                athlete=athlete,
                exercise=exercise,
                weight=best_log.weight,
                reps=best_log.reps,
                estimated_1rm=best_1rm,
                session=session,
                date=session.date,
                previous_record=prev_pr.weight if prev_pr else None,
            )
            new_prs.append(pr)

    return new_prs


def _format_volume(volume):
    """Format volume as '~14k' or '~800'."""
    if volume >= 1000:
        return f'~{volume / 1000:.1f}k'
    return f'~{int(volume)}'


# ---------------------------------------------------------------------------
# Views
# ---------------------------------------------------------------------------

@onboarding_required
def progress(request):
    """Progress dashboard — stats, charts, records, timeline."""
    athlete = request.user.athlete

    # --- Stats ---
    total_workouts = WorkoutSession.objects.filter(
        athlete=athlete, completed=True
    ).count()

    # This week's count
    today = timezone.localdate()
    week_start = today - timedelta(days=today.weekday())
    this_week_count = WorkoutSession.objects.filter(
        athlete=athlete,
        completed=True,
        date__gte=week_start,
    ).count()

    current_streak = _calculate_streak(athlete)

    # Total volume all-time
    total_volume_raw = (
        ExerciseLog.objects
        .filter(
            session__athlete=athlete,
            session__completed=True,
            completed=True,
        )
        .aggregate(total=Sum(F('weight') * F('reps')))['total']
    ) or 0
    total_volume_display = _format_volume(float(total_volume_raw))

    # Average weekly volume (over last 4 weeks)
    four_weeks_ago = today - timedelta(weeks=4)
    recent_volume = (
        ExerciseLog.objects
        .filter(
            session__athlete=athlete,
            session__completed=True,
            session__date__gte=four_weeks_ago,
            completed=True,
        )
        .aggregate(total=Sum(F('weight') * F('reps')))['total']
    ) or 0
    avg_weekly_volume = float(recent_volume) / 4.0
    avg_weekly_volume_display = _format_volume(avg_weekly_volume)

    # --- Charts ---
    volume_labels, volume_data = _get_weekly_volume_data(athlete)
    completed_count, missed_count = _get_completion_data(athlete)

    # Completion percentage
    total_planned = completed_count + missed_count
    completion_pct = round((completed_count / total_planned * 100)) if total_planned > 0 else 0

    progression_labels, progression_datasets = _get_progression_data(athlete)

    # Chart colors for progression
    chart_colors = ['#f20000', '#69b964', '#4a9fd4', '#d4881a', '#9b59b6']
    progression_chart_data = []
    for idx, (name, data) in enumerate(progression_datasets.items()):
        color = chart_colors[idx % len(chart_colors)]
        progression_chart_data.append({
            'label': name,
            'data': data,
            'borderColor': color,
            'backgroundColor': color,
            'tension': 0.2,
            'pointRadius': 3,
        })

    # --- Personal Records (latest per exercise, top 6) ---
    # Get the most recent PR per exercise
    personal_records = []
    seen_exercises = set()
    all_prs = (
        PersonalRecord.objects
        .filter(athlete=athlete)
        .select_related('exercise', 'session')
        .order_by('-date', '-created_at')
    )
    for pr in all_prs:
        if pr.exercise_id not in seen_exercises:
            seen_exercises.add(pr.exercise_id)
            personal_records.append(pr)
        if len(personal_records) >= 6:
            break

    # --- Recent Activity Timeline (last 10 sessions) ---
    recent_sessions = (
        WorkoutSession.objects
        .filter(athlete=athlete)
        .select_related('workout', 'training_block')
        .prefetch_related('personal_records__exercise')
        .order_by('-date', '-created_at')[:10]
    )

    # Enrich session data for template
    timeline_entries = []
    for session in recent_sessions:
        # Calculate relative date
        delta = (today - session.date).days
        if delta == 0:
            relative_date = 'Today'
        elif delta == 1:
            relative_date = 'Yesterday'
        elif delta < 7:
            relative_date = f'{delta} days ago'
        elif delta < 14:
            relative_date = '1 week ago'
        else:
            relative_date = f'{delta // 7} weeks ago'

        entry = {
            'session': session,
            'relative_date': relative_date,
            'workout_name': session.workout.name if session.workout else 'Ad-hoc',
            'week_number': session.workout.week_number if session.workout else None,
            'exercise_count': session.get_exercise_count(),
            'total_volume': session.get_total_volume(),
            'duration': session.duration_minutes,
            'prs': list(session.get_pr_list()),
            'has_prs': session.has_prs(),
        }
        timeline_entries.append(entry)

    # --- Determine chart Y-axis min ---
    volume_min = min(volume_data) * 0.9 if volume_data and max(volume_data) > 0 else 0
    progression_min = 0
    if progression_chart_data:
        all_weights = [w for ds in progression_chart_data for w in ds['data'] if w > 0]
        if all_weights:
            progression_min = min(all_weights) * 0.9

    context = {
        # Stats
        'total_workouts': total_workouts,
        'this_week_count': this_week_count,
        'current_streak': current_streak,
        'total_volume_display': total_volume_display,
        'avg_weekly_volume_display': avg_weekly_volume_display,
        # Charts (JSON for JS)
        'volume_labels': json.dumps(volume_labels),
        'volume_data': json.dumps(volume_data),
        'volume_min': json.dumps(int(volume_min)),
        'completed_count': completed_count,
        'missed_count': missed_count,
        'completion_pct': completion_pct,
        'progression_labels': json.dumps(progression_labels),
        'progression_datasets': json.dumps(progression_chart_data),
        'progression_min': json.dumps(int(progression_min)),
        # Records & Timeline
        'personal_records': personal_records,
        'timeline_entries': timeline_entries,
        'has_data': total_workouts > 0,
    }
    return render(request, 'tracker/progress.html', context)


@onboarding_required
def session_overview(request):
    """Session history — list of all logged workout sessions."""
    athlete = request.user.athlete

    sessions = (
        WorkoutSession.objects
        .filter(athlete=athlete)
        .select_related('workout', 'training_block')
        .prefetch_related('personal_records')
        .order_by('-date', '-created_at')
    )

    # Annotate with volume
    session_list = []
    for session in sessions:
        session_list.append({
            'session': session,
            'workout_name': session.workout.name if session.workout else 'Ad-hoc',
            'total_volume': session.get_total_volume(),
            'exercise_count': session.get_exercise_count(),
            'total_sets': session.get_total_sets(),
            'has_prs': session.has_prs(),
            'pr_count': session.get_pr_count(),
        })

    context = {
        'sessions': session_list,
        'total_count': len(session_list),
    }
    return render(request, 'tracker/overview.html', context)


@onboarding_required
def log_workout(request, workout_id):
    """
    Log a workout session.
    GET  → Display the workout exercises pre-filled with target weight/reps.
    POST → Save all logged sets, detect PRs, redirect to progress.
    """
    athlete = request.user.athlete
    workout = get_object_or_404(
        Workout,
        pk=workout_id,
        training_block__athlete=athlete,
    )
    workout_exercises = workout.get_exercises_ordered()

    if request.method == 'POST':
        # Create session
        session = WorkoutSession.objects.create(
            athlete=athlete,
            workout=workout,
            training_block=workout.training_block,
            date=timezone.localdate(),
            duration_minutes=request.POST.get('duration', None) or None,
            notes=request.POST.get('notes', ''),
            completed=True,
        )

        # Parse exercise logs from form data
        # Form fields: weight_<exercise_id>_<set_num>, reps_<exercise_id>_<set_num>,
        #              logged_<exercise_id>_<set_num>
        for we in workout_exercises:
            for set_num in range(1, we.sets + 1):
                weight_key = f'weight_{we.exercise.id}_{set_num}'
                reps_key = f'reps_{we.exercise.id}_{set_num}'
                logged_key = f'logged_{we.exercise.id}_{set_num}'

                weight = request.POST.get(weight_key, '')
                reps = request.POST.get(reps_key, '')
                is_logged = request.POST.get(logged_key, '') == 'on'

                if weight and reps:
                    try:
                        ExerciseLog.objects.create(
                            session=session,
                            exercise=we.exercise,
                            set_number=set_num,
                            weight=Decimal(weight),
                            reps=int(reps),
                            completed=is_logged,
                        )
                    except (ValueError, TypeError):
                        continue

        # Detect PRs
        new_prs = _detect_prs(session, athlete)

        # Flash message
        volume = session.get_total_volume()
        pr_msg = f' · {len(new_prs)} new PR{"s" if len(new_prs) != 1 else ""}!' if new_prs else ''
        messages.success(
            request,
            f'Workout logged! {session.get_total_sets()} sets · {volume:,.0f} kg volume{pr_msg}'
        )

        return redirect('tracker:progress')

    # GET — display form
    exercise_cards = []
    for we in workout_exercises:
        sets_data = []
        for s in range(1, we.sets + 1):
            sets_data.append({
                'set_number': s,
                'target_weight': we.target_weight or Decimal('0'),
                'target_reps': we.reps_min,
            })

        exercise_cards.append({
            'workout_exercise': we,
            'exercise': we.exercise,
            'sets': sets_data,
            'target_rep_range': we.get_rep_range_display(),
        })

    context = {
        'workout': workout,
        'exercise_cards': exercise_cards,
        'training_block': workout.training_block,
    }
    return render(request, 'tracker/log_workout.html', context)


@onboarding_required
def session_detail(request, session_id):
    """View a single logged session's details."""
    athlete = request.user.athlete
    session = get_object_or_404(
        WorkoutSession,
        pk=session_id,
        athlete=athlete,
    )

    exercise_logs = (
        session.exercise_logs
        .select_related('exercise')
        .order_by('exercise__name', 'set_number')
    )

    # Group logs by exercise
    exercises = defaultdict(list)
    for log in exercise_logs:
        exercises[log.exercise].append(log)

    context = {
        'session': session,
        'exercises': dict(exercises),
        'total_volume': session.get_total_volume(),
        'prs': list(session.get_pr_list()),
    }
    return render(request, 'tracker/session_detail.html', context)
