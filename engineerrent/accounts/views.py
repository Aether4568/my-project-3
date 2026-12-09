from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from marketplace.location_data import LOCATION_HIERARCHY
from marketplace.models import Equipment
from rentals.models import Review

from .forms import (
    LoginForm,
    OwnerProfileForm,
    RegistrationForm,
    UserAccountUpdateForm,
    UserProfileForm,
)
from .models import OwnerProfile, User, UserProfile


def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard:redirect_dashboard')

    initial_role = request.GET.get('role', User.ROLE_STUDENT)
    if initial_role not in (User.ROLE_STUDENT, User.ROLE_OWNER):
        initial_role = User.ROLE_STUDENT

    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(
                request,
                f"Welcome to EngineerRent, {user.first_name or user.username}! Your account is ready.",
            )
            return redirect('dashboard:redirect_dashboard')
        messages.error(request, 'Please correct the highlighted errors below.')
    else:
        form = RegistrationForm(initial={'role': initial_role})

    return render(request, 'accounts/register.html', {
        'form': form,
        'location_hierarchy': LOCATION_HIERARCHY,
    })


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard:redirect_dashboard')

    next_url = request.GET.get('next') or request.POST.get('next') or ''

    if request.method == 'POST':
        form = LoginForm(request, request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"Signed in as {user.display_name}.")
            if next_url and next_url.startswith('/'):
                return redirect(next_url)
            return redirect('dashboard:redirect_dashboard')
        messages.error(request, 'Login failed. Please check your credentials.')
    else:
        form = LoginForm(request)

    return render(request, 'accounts/login.html', {
        'form': form,
        'next': next_url,
    })


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'You have been logged out securely.')
    return redirect('marketplace:home')


@login_required
def profile_view(request):
    user = request.user
    user_profile, _ = UserProfile.objects.get_or_create(user=user)
    owner_profile = getattr(user, 'owner_profile', None)

    if request.method == 'POST':
        action = request.POST.get('action', 'update_profile')
        if action == 'become_owner' and not user.is_owner:
            user.role = User.ROLE_OWNER
            user.save(update_fields=['role'])
            OwnerProfile.objects.get_or_create(
                user=user,
                defaults={
                    'business_or_display_name': user.get_full_name() or user.username,
                    'college_or_institution': user_profile.college_name,
                    'public_contact_phone': user.phone,
                    'state': user_profile.state,
                    'district': user_profile.district,
                    'city': user_profile.city,
                    'locality': user_profile.locality,
                    'pin_code': user_profile.pin_code,
                    'latitude': user_profile.latitude,
                    'longitude': user_profile.longitude,
                },
            )
            messages.success(request, 'Owner profile activated! You can now list engineering equipment.')
            return redirect('accounts:profile')

        account_form = UserAccountUpdateForm(request.POST, instance=user)
        profile_form = UserProfileForm(request.POST, request.FILES, instance=user_profile)
        owner_form = (
            OwnerProfileForm(request.POST, instance=owner_profile, prefix='owner')
            if (user.is_owner and owner_profile)
            else None
        )

        valid = account_form.is_valid() and profile_form.is_valid()
        if owner_form is not None:
            valid = valid and owner_form.is_valid()

        if valid:
            account_form.save()
            profile_form.save()
            if owner_form is not None:
                owner_form.save()
            messages.success(request, 'Your profile has been updated.')
            return redirect('accounts:profile')
        messages.error(request, 'Please fix the errors in your profile form.')
    else:
        account_form = UserAccountUpdateForm(instance=user)
        profile_form = UserProfileForm(instance=user_profile)
        owner_form = (
            OwnerProfileForm(instance=owner_profile, prefix='owner')
            if (user.is_owner and owner_profile)
            else None
        )

    return render(request, 'accounts/profile.html', {
        'account_form': account_form,
        'profile_form': profile_form,
        'owner_form': owner_form,
        'user_profile': user_profile,
        'owner_profile': owner_profile,
        'location_hierarchy': LOCATION_HIERARCHY,
    })


def owner_public_profile_view(request, username):
    owner_user = get_object_or_404(User, username=username, is_suspended=False)
    owner_profile = get_object_or_404(OwnerProfile, user=owner_user)
    listings = (
        Equipment.objects.filter(
            owner=owner_user,
            approval_status=Equipment.APPROVAL_APPROVED,
        )
        .select_related('category', 'subcategory', 'pricing', 'location')
        .prefetch_related('images')
    )
    reviews = (
        Review.objects.filter(owner=owner_user, is_visible=True)
        .select_related('equipment', 'reviewer')
        .order_by('-created_at')[:15]
    )

    return render(request, 'accounts/owner_profile.html', {
        'owner_user': owner_user,
        'owner_profile': owner_profile,
        'listings': listings,
        'reviews': reviews,
    })
