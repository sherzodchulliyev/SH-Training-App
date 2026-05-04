from django.shortcuts import redirect
from functools import wraps

def onboarding_required(view_func):
    """
    Decorator for views that checks that the user has completed onboarding.
    If they have not, they are redirected to the setup wizard.
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('account_login')
            
        try:
            athlete = request.user.athlete
            if not athlete.onboarding_completed:
                return redirect('athletes:profile_setup')
        except AttributeError:
            # If the user somehow has no athlete profile (signal failed?), redirect to setup
            return redirect('athletes:profile_setup')
            
        return view_func(request, *args, **kwargs)
        
    return _wrapped_view
