from django.shortcuts import render, redirect
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.core.validators import validate_email
from django.core.exceptions import ValidationError


def landing(request):
    """Landing / home page."""
    return render(request, 'core/landing.html')


def sign_up(request):
    """Sign-up page – handles GET (render form) and POST (register user)."""
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')

        # Basic validation
        if not name or not email or not password:
            messages.error(request, 'All fields are required.')
            return render(request, 'core/sign_up.html')

        try:
            validate_email(email)
        except ValidationError:
            messages.error(request, 'Please enter a valid email address.')
            return render(request, 'core/sign_up.html')

        if User.objects.filter(username=email).exists():
            messages.error(request, 'An account with this email already exists.')
            return render(request, 'core/sign_up.html')

        # Create user – email is used as the username
        user = User.objects.create_user(
            username=email,
            email=email,
            password=password,
            first_name=name,
        )

        # Log the new user in and redirect to onboarding
        login(request, user, backend='django.contrib.auth.backends.ModelBackend')
        return redirect('athletes:profile_setup')

    return render(request, 'core/sign_up.html')


def sign_in(request):
    """Sign-in page – handles GET (render form) and POST (authenticate)."""
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')

        try:
            validate_email(email)
        except ValidationError:
            messages.error(request, 'Please enter a valid email address.')
            return render(request, 'core/sign_in.html')

        user = authenticate(request, username=email, password=password)

        if user is not None:
            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            return redirect('programs:dashboard')
        else:
            messages.error(request, 'Invalid email or password.')
            return render(request, 'core/sign_in.html')

    return render(request, 'core/sign_in.html')


def sign_out(request):
    """Log the user out and redirect to the sign-in page."""
    logout(request)
    return redirect('core:sign_in')


def reset_password(request):
    """Password-reset page."""
    return render(request, 'core/reset_password.html')
