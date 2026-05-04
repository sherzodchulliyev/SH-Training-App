from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.urls import reverse
from .models import Athlete
from .forms import OnboardingStep1Form, OnboardingStep2Form, OnboardingStep3Form, OnboardingStep4Form, ProfileEditForm
from .decorators import onboarding_required

@login_required
def profile_setup_view(request, step=1):
    """Multi-step onboarding wizard."""
    # If user already completed onboarding, redirect to home
    try:
        athlete = request.user.athlete
        if athlete.onboarding_completed:
            return redirect('programs:dashboard')
    except Athlete.DoesNotExist:
        athlete = Athlete.objects.create(user=request.user)

    # Initialize session data if not exists
    if 'onboarding_data' not in request.session:
        request.session['onboarding_data'] = {}

    session_data = request.session['onboarding_data']

    # Step 6 is review & generate
    if step == 6:
        if request.method == 'POST':
            # Save data to Athlete model
            athlete.goal = session_data.get('goal')
            athlete.days_per_week = int(session_data.get('days_per_week')) if session_data.get('days_per_week') else None
            athlete.session_duration = int(session_data.get('session_duration')) if session_data.get('session_duration') else None
            athlete.experience_level = session_data.get('experience_level')
            athlete.weight = session_data.get('weight')
            athlete.height = session_data.get('height')
            athlete.age = session_data.get('age')
            athlete.onboarding_completed = True
            athlete.save()
            
            # Clear session
            del request.session['onboarding_data']
            
            messages.success(request, 'Your profile has been created and program generated!')
            return redirect('programs:my_program')
            
        return render(request, 'athletes/setup_step6.html', {'data': session_data})

    # Steps 1 to 5 handling
    form_classes = {
        2: OnboardingStep1Form, # Goal
        3: OnboardingStep2Form, # Schedule
        4: OnboardingStep3Form, # Experience
        5: OnboardingStep4Form, # Body Stats
    }
    
    if step == 1:
        # Intro step doesn't have a form, just proceeds on POST
        if request.method == 'POST':
            return redirect('athletes:profile_setup_step', step=2)
        return render(request, 'athletes/setup_step1.html', {'step': 1})

    if step not in form_classes:
        return redirect('athletes:profile_setup_step', step=1)
        
    form_class = form_classes[step]
    
    if request.method == 'POST':
        form = form_class(request.POST)
        if form.is_valid():
            # Update session data
            session_data.update(form.cleaned_data)
            # Serialize Decimal types
            if 'weight' in session_data and session_data['weight']:
                session_data['weight'] = float(session_data['weight'])
            request.session['onboarding_data'] = session_data
            request.session.modified = True
            
            # Go to next step
            return redirect('athletes:profile_setup_step', step=step + 1)
    else:
        # Pre-fill form with session data if available
        initial_data = {k: session_data.get(k) for k in form_class.base_fields.keys()}
        form = form_class(initial=initial_data)

    template_name = f'athletes/setup_step{step}.html'
    return render(request, template_name, {'form': form, 'step': step})

@onboarding_required
def profile_view(request):
    """View athlete profile & goals."""
    athlete = request.user.athlete
    
    # Calculate stats here (e.g., total sessions, streak) from tracker app
    stats = {
        'total_sessions': 0, # Placeholder
        'streak': 0, # Placeholder
    }
    
    context = {
        'athlete': athlete,
        'stats': stats
    }
    return render(request, 'athletes/profile.html', context)

@onboarding_required
def profile_edit_view(request):
    """Edit athlete profile details."""
    athlete = request.user.athlete
    
    if request.method == 'POST':
        form = ProfileEditForm(request.POST, request.FILES, instance=athlete)
        if form.is_valid():
            athlete = form.save()
            # Update user model fields
            user = request.user
            user.first_name = form.cleaned_data.get('first_name')
            user.last_name = form.cleaned_data.get('last_name')
            user.save()
            messages.success(request, 'Profile updated successfully.')
            return redirect('athletes:profile')
    else:
        initial = {
            'first_name': request.user.first_name,
            'last_name': request.user.last_name,
        }
        form = ProfileEditForm(instance=athlete, initial=initial)
        
    return render(request, 'athletes/profile_edit.html', {'form': form})

@onboarding_required
def change_goal_view(request):
    """Change primary goal and regenerate program."""
    athlete = request.user.athlete
    
    if request.method == 'POST':
        new_goal = request.POST.get('goal')
        if new_goal in dict(Athlete.GoalChoices.choices):
            athlete.goal = new_goal
            athlete.save()
            # Archive existing active block
            from programs.models import TrainingBlock
            TrainingBlock.objects.filter(
                athlete=athlete, 
                status=TrainingBlock.StatusChoices.ACTIVE
            ).update(status=TrainingBlock.StatusChoices.ARCHIVED)
            
            # Trigger ProgramGenerator
            from programs.generators import get_generator_for_goal
            generator = get_generator_for_goal(athlete)
            generator.generate()
            
            messages.success(request, 'Goal updated and new program generated.')
            return redirect('athletes:profile')
            
    return render(request, 'athletes/change_goal.html', {'athlete': athlete})
