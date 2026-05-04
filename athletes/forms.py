from django import forms
from .models import Athlete

class OnboardingStep1Form(forms.Form):
    goal = forms.ChoiceField(choices=Athlete.GoalChoices.choices, widget=forms.RadioSelect)

class OnboardingStep2Form(forms.Form):
    DAYS_CHOICES = [(3, '3 Days'), (4, '4 Days'), (5, '5 Days'), (6, '6 Days')]
    DURATION_CHOICES = [(30, '30 Minutes'), (45, '45 Minutes'), (60, '60+ Minutes')]
    
    days_per_week = forms.ChoiceField(choices=DAYS_CHOICES, widget=forms.RadioSelect)
    session_duration = forms.ChoiceField(choices=DURATION_CHOICES, widget=forms.RadioSelect)

class OnboardingStep3Form(forms.Form):
    experience_level = forms.ChoiceField(choices=Athlete.ExperienceChoices.choices, widget=forms.RadioSelect)

class OnboardingStep4Form(forms.Form):
    weight = forms.DecimalField(max_digits=5, decimal_places=2, required=True, min_value=30, max_value=300)
    height = forms.IntegerField(required=False, min_value=100, max_value=250)
    age = forms.IntegerField(required=False, min_value=12, max_value=100)

class ProfileEditForm(forms.ModelForm):
    DAYS_CHOICES = [(3, '3 Days'), (4, '4 Days'), (5, '5 Days'), (6, '6 Days')]
    DURATION_CHOICES = [(30, '30 Minutes'), (45, '45 Minutes'), (60, '60+ Minutes')]

    first_name = forms.CharField(max_length=150, required=False)
    last_name = forms.CharField(max_length=150, required=False)
    days_per_week = forms.ChoiceField(choices=DAYS_CHOICES, widget=forms.Select)
    session_duration = forms.ChoiceField(choices=DURATION_CHOICES, widget=forms.Select)
    experience_level = forms.ChoiceField(choices=Athlete.ExperienceChoices.choices, widget=forms.Select)
    
    weight = forms.DecimalField(max_digits=5, decimal_places=2, min_value=30, max_value=300, required=False)
    height = forms.IntegerField(min_value=100, max_value=250, required=False)
    age = forms.IntegerField(min_value=12, max_value=100, required=False)
    profile_picture = forms.ImageField(required=False, widget=forms.FileInput)

    class Meta:
        model = Athlete
        exclude = ['user', 'created_at', 'updated_at', 'onboarding_completed']
