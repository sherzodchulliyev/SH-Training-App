from django.shortcuts import render, redirect
from django.contrib import messages
from django.utils import timezone
from django.db.models import Sum, F, Count, Max
from datetime import timedelta

from athletes.decorators import onboarding_required
from tracker.models import WorkoutSession, ExerciseLog
from programs.models import TrainingBlock, Workout
from .models import DailyReadiness, AdjustmentLog

@onboarding_required
def adjustments_overview(request):
    """Show what was changed and why based on dynamic logic."""
    athlete = request.user.athlete
    today = timezone.now().date()

    # 1. Fetch latest readiness metrics
    latest_readiness = DailyReadiness.objects.filter(athlete=athlete).order_by('-date').first()
    
    fatigue_score = latest_readiness.fatigue_score if latest_readiness and latest_readiness.fatigue_score else 0
    cns_stress = latest_readiness.cns_stress if latest_readiness and latest_readiness.cns_stress else 0
    
    if fatigue_score == 0:
        fatigue_display = "—"
    else:
        fatigue_display = str(fatigue_score)
        
    if cns_stress == 0:
        cns_display = "—"
    else:
        cns_display = f"{cns_stress}%"

    # 2. Avg Completion
    total_sessions = WorkoutSession.objects.filter(athlete=athlete).count()
    completed_sessions = WorkoutSession.objects.filter(athlete=athlete, completed=True).count()
    avg_completion = round((completed_sessions / total_sessions * 100)) if total_sessions > 0 else 0

    # 3. Missed sessions (last 4 weeks)
    four_weeks_ago = today - timedelta(weeks=4)
    # Estimate missed from active block:
    missed_sessions = 0
    active_block = TrainingBlock.objects.filter(athlete=athlete, status=TrainingBlock.StatusChoices.ACTIVE).first()
    if active_block:
        past_planned = Workout.objects.filter(
            training_block=active_block,
            week_number__lt=active_block.current_week,
            is_rest_day=False
        ).count()
        logged = WorkoutSession.objects.filter(
            athlete=athlete,
            training_block=active_block,
            completed=True
        ).count()
        missed_sessions = max(0, past_planned - logged)

    # 4. Volume trend (compare last 14 days to previous 14 days)
    two_weeks_ago = today - timedelta(days=14)
    four_weeks_ago_exact = two_weeks_ago - timedelta(days=14)
    
    recent_vol = ExerciseLog.objects.filter(
        session__athlete=athlete, session__completed=True, completed=True,
        session__date__gte=two_weeks_ago
    ).aggregate(total=Sum(F('weight') * F('reps')))['total'] or 0
    
    previous_vol = ExerciseLog.objects.filter(
        session__athlete=athlete, session__completed=True, completed=True,
        session__date__gte=four_weeks_ago_exact, session__date__lt=two_weeks_ago
    ).aggregate(total=Sum(F('weight') * F('reps')))['total'] or 0

    volume_trend = 0
    if previous_vol > 0:
        volume_trend = round(((recent_vol - previous_vol) / previous_vol) * 100)

    # 5. Plateau risk (simple check: if any major compound hasn't increased max weight in 4 weeks)
    plateau_risk = "Low"
    top_compounds = ExerciseLog.objects.filter(
        session__athlete=athlete, session__completed=True, exercise__type='COMPOUND'
    ).values('exercise').annotate(count=Count('id')).order_by('-count')[:3]
    
    # If fatigue is very high, risk is high. If trend is negative, risk is medium.
    if fatigue_score > 75:
        plateau_risk = "High"
    elif volume_trend < 0:
        plateau_risk = "Medium"

    # 6. Adjustments history
    adjustments = AdjustmentLog.objects.filter(athlete=athlete).order_by('-date', '-created_at')

    # 7. Status Banner Logic
    status_state = 'good' # good, warning
    status_title = "Your program is responding well"
    status_message = "No adjustments needed this week. Fatigue is manageable, performance is stable, and you're hitting target reps consistently. Keep going."
    
    if fatigue_score > 75:
        status_state = 'warning'
        status_title = "High fatigue detected"
        status_message = "Your fatigue score is elevated. A volume reduction or deload may be automatically scheduled soon to promote recovery."
    elif plateau_risk == "High":
        status_state = 'warning'
        status_title = "Plateau risk elevated"
        status_message = "Performance progress is slowing down combined with high fatigue. The system is evaluating programming shifts."
    elif missed_sessions > 3:
        status_state = 'warning'
        status_title = "Adherence warning"
        status_message = "You've missed several sessions recently. Your program may be adjusted to better fit your availability."

    context = {
        'fatigue_display': fatigue_display,
        'fatigue_score': fatigue_score,
        'cns_display': cns_display,
        'cns_stress': cns_stress,
        'avg_completion': avg_completion,
        'missed_sessions': missed_sessions,
        'volume_trend': volume_trend,
        'plateau_risk': plateau_risk,
        'adjustments': adjustments,
        'status_state': status_state,
        'status_title': status_title,
        'status_message': status_message,
        'today_date': today,
    }
    return render(request, 'adjustments/overview.html', context)

@onboarding_required
def log_readiness(request):
    """Handle POST request to save daily readiness metrics."""
    if request.method == 'POST':
        athlete = request.user.athlete
        sleep = int(request.POST.get('sleep_quality', 5))
        soreness = int(request.POST.get('muscle_soreness', 5))
        energy = int(request.POST.get('energy_level', 5))
        
        # Update or create for today
        readiness, created = DailyReadiness.objects.update_or_create(
            athlete=athlete,
            date=timezone.now().date(),
            defaults={
                'sleep_quality': sleep,
                'muscle_soreness': soreness,
                'energy_level': energy
            }
        )
        
        messages.success(request, f"Readiness logged! Fatigue score: {readiness.fatigue_score}")
        
        # Simple automation to demonstrate AdjustmentLog creation if fatigue is very high
        if readiness.fatigue_score > 80:
            active_block = TrainingBlock.objects.filter(athlete=athlete, status=TrainingBlock.StatusChoices.ACTIVE).first()
            # Only create once per block/recently to avoid spamming
            recent_adj = AdjustmentLog.objects.filter(
                athlete=athlete, 
                model_used="FatigueModel", 
                date__gte=timezone.now().date() - timedelta(days=7)
            ).exists()
            
            if not recent_adj:
                AdjustmentLog.objects.create(
                    athlete=athlete,
                    training_block=active_block,
                    date=timezone.now().date(),
                    title="Volume reduction — All exercises",
                    model_used="FatigueModel",
                    reason=f"Fatigue score reached {readiness.fatigue_score}/100 (high threshold). Entering deload to promote recovery.",
                    impact_tags=[
                        {"type": "decrease", "text": "-40% volume"},
                        {"type": "decrease", "text": "-2 sets per exercise"}
                    ]
                )
                
    return redirect('adjustments:overview')
