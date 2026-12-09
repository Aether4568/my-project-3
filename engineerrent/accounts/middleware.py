from django.contrib import messages
from django.contrib.auth import logout
from django.shortcuts import redirect


class SuspendedUserMiddleware:
    """Prevent suspended accounts from remaining authenticated."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and getattr(request.user, 'is_suspended', False):
            reason = request.user.suspension_reason or 'Policy violation or suspicious activity.'
            logout(request)
            messages.error(request, f'Your account has been suspended. Reason: {reason}')
            return redirect('accounts:login')
        return self.get_response(request)
