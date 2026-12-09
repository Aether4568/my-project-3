from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect


def owner_required(view_func):
    """Allow access only to equipment owners or platform admins."""

    @wraps(view_func)
    @login_required
    def _wrapped(request, *args, **kwargs):
        if request.user.is_owner or request.user.is_platform_admin:
            return view_func(request, *args, **kwargs)
        messages.error(request, 'This section is restricted to equipment owners and shops.')
        return redirect('dashboard:student')

    return _wrapped


def student_required(view_func):
    """Allow access to students/customers (or any authenticated non-suspended user for booking)."""

    @wraps(view_func)
    @login_required
    def _wrapped(request, *args, **kwargs):
        if request.user.is_student or request.user.is_platform_admin or request.user.is_owner:
            return view_func(request, *args, **kwargs)
        raise PermissionDenied

    return _wrapped


def admin_required(view_func):
    """Allow access only to platform admins / superusers."""

    @wraps(view_func)
    @login_required
    def _wrapped(request, *args, **kwargs):
        if request.user.is_platform_admin:
            return view_func(request, *args, **kwargs)
        messages.error(request, 'Administrator privileges are required to access this page.')
        return redirect('marketplace:home')

    return _wrapped
