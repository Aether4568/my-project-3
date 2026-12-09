from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.decorators import admin_required, owner_required
from accounts.models import OwnerProfile, User
from marketplace.forms import CategoryForm, SubcategoryForm
from marketplace.models import (
    EngineeringCategory,
    EngineeringSubcategory,
    Equipment,
    Favourite,
    Report,
)
from notifications.models import ContactMessage, Notification
from notifications.utils import notify_user
from rentals.models import RentalBooking, Review
from rentals.services import recalculate_ratings


@login_required
def redirect_dashboard_view(request):
    if request.user.is_platform_admin:
        return redirect('dashboard:admin_dashboard')
    if request.user.is_owner:
        return redirect('dashboard:owner')
    return redirect('dashboard:student')


@login_required
def student_dashboard_view(request):
    bookings = (
        RentalBooking.objects.filter(renter=request.user)
        .select_related('equipment', 'equipment__location', 'owner', 'owner__owner_profile')
        .prefetch_related('equipment__images')
    )
    stats = {
        'pending': bookings.filter(status=RentalBooking.STATUS_PENDING).count(),
        'approved': bookings.filter(status=RentalBooking.STATUS_APPROVED).count(),
        'active': bookings.filter(
            status__in=[RentalBooking.STATUS_ACTIVE, RentalBooking.STATUS_RETURN_REQUESTED]
        ).count(),
        'completed': bookings.filter(status=RentalBooking.STATUS_COMPLETED).count(),
        'favourites': Favourite.objects.filter(user=request.user).count(),
    }
    recent_bookings = bookings[:6]
    favourites = (
        Favourite.objects.filter(user=request.user)
        .select_related('equipment', 'equipment__pricing', 'equipment__location')
        .prefetch_related('equipment__images')[:4]
    )
    notifications = Notification.objects.filter(recipient=request.user)[:5]

    return render(request, 'dashboard/student_dashboard.html', {
        'stats': stats,
        'recent_bookings': recent_bookings,
        'favourites': favourites,
        'notifications': notifications,
    })


@owner_required
def owner_dashboard_view(request):
    listings = Equipment.objects.filter(owner=request.user).select_related('category', 'pricing', 'location')
    bookings = (
        RentalBooking.objects.filter(owner=request.user)
        .select_related('equipment', 'renter')
    )
    completed_revenue = (
        bookings.filter(status=RentalBooking.STATUS_COMPLETED).aggregate(total=Sum('rental_subtotal'))['total']
        or 0
    )

    stats = {
        'total_listings': listings.count(),
        'approved_listings': listings.filter(approval_status=Equipment.APPROVAL_APPROVED).count(),
        'pending_listings': listings.filter(approval_status=Equipment.APPROVAL_PENDING).count(),
        'pending_requests': bookings.filter(status=RentalBooking.STATUS_PENDING).count(),
        'active_rentals': bookings.filter(
            status__in=[RentalBooking.STATUS_APPROVED, RentalBooking.STATUS_ACTIVE, RentalBooking.STATUS_RETURN_REQUESTED]
        ).count(),
        'completed_rentals': bookings.filter(status=RentalBooking.STATUS_COMPLETED).count(),
        'completed_revenue': completed_revenue,
    }

    pending_bookings = bookings.filter(status=RentalBooking.STATUS_PENDING)[:6]
    active_bookings = bookings.filter(
        status__in=[RentalBooking.STATUS_APPROVED, RentalBooking.STATUS_ACTIVE, RentalBooking.STATUS_RETURN_REQUESTED]
    )[:6]
    inquiries = (
        ContactMessage.objects.filter(recipient=request.user, message_type=ContactMessage.TYPE_OWNER_INQUIRY)
        .select_related('equipment', 'sender')[:6]
    )
    recent_reviews = (
        Review.objects.filter(owner=request.user, is_visible=True)
        .select_related('equipment', 'reviewer')[:5]
    )

    return render(request, 'dashboard/owner_dashboard.html', {
        'stats': stats,
        'owner_profile': getattr(request.user, 'owner_profile', None),
        'pending_bookings': pending_bookings,
        'active_bookings': active_bookings,
        'inquiries': inquiries,
        'recent_reviews': recent_reviews,
    })


@admin_required
def admin_dashboard_view(request):
    active_tab = request.GET.get('tab', 'overview')

    stats = {
        'total_users': User.objects.count(),
        'student_count': User.objects.filter(role=User.ROLE_STUDENT).count(),
        'owner_count': User.objects.filter(role=User.ROLE_OWNER).count(),
        'suspended_count': User.objects.filter(is_suspended=True).count(),
        'total_listings': Equipment.objects.count(),
        'pending_listings': Equipment.objects.filter(approval_status=Equipment.APPROVAL_PENDING).count(),
        'approved_listings': Equipment.objects.filter(approval_status=Equipment.APPROVAL_APPROVED).count(),
        'total_bookings': RentalBooking.objects.count(),
        'active_bookings': RentalBooking.objects.filter(
            status__in=[RentalBooking.STATUS_APPROVED, RentalBooking.STATUS_ACTIVE, RentalBooking.STATUS_RETURN_REQUESTED]
        ).count(),
        'completed_bookings': RentalBooking.objects.filter(status=RentalBooking.STATUS_COMPLETED).count(),
        'open_reports': Report.objects.filter(status__in=[Report.STATUS_OPEN, Report.STATUS_REVIEW]).count(),
        'total_reviews': Review.objects.count(),
        'unread_contacts': ContactMessage.objects.filter(
            message_type=ContactMessage.TYPE_GENERAL, is_read=False
        ).count(),
    }

    pending_equipments = (
        Equipment.objects.filter(approval_status=Equipment.APPROVAL_PENDING)
        .select_related('owner', 'owner__owner_profile', 'category', 'pricing', 'location')
        .prefetch_related('images')
    )
    all_equipments = (
        Equipment.objects.all()
        .select_related('owner', 'owner__owner_profile', 'category', 'pricing')
        .order_by('-created_at')[:30]
    )
    users_list = User.objects.all().select_related('owner_profile', 'user_profile').order_by('-date_joined')[:50]
    owners_list = OwnerProfile.objects.select_related('user').order_by('-created_at')[:40]
    categories = EngineeringCategory.objects.prefetch_related('subcategories').order_by('display_order', 'name')
    reports = Report.objects.select_related('equipment', 'reporter', 'reported_user').order_by('-created_at')[:30]
    bookings = RentalBooking.objects.select_related('equipment', 'renter', 'owner').order_by('-created_at')[:30]
    reviews = Review.objects.select_related('equipment', 'reviewer', 'owner').order_by('-created_at')[:30]
    contact_messages = ContactMessage.objects.filter(
        message_type=ContactMessage.TYPE_GENERAL
    ).order_by('-created_at')[:30]

    category_form = CategoryForm()
    subcategory_form = SubcategoryForm()

    return render(request, 'dashboard/admin_dashboard.html', {
        'active_tab': active_tab,
        'stats': stats,
        'pending_equipments': pending_equipments,
        'all_equipments': all_equipments,
        'users_list': users_list,
        'owners_list': owners_list,
        'categories': categories,
        'reports': reports,
        'bookings': bookings,
        'reviews': reviews,
        'contact_messages': contact_messages,
        'category_form': category_form,
        'subcategory_form': subcategory_form,
    })


@admin_required
@require_POST
def admin_moderate_equipment_view(request, pk):
    equipment = get_object_or_404(Equipment, pk=pk)
    action = request.POST.get('action')
    reason = (request.POST.get('reason') or '').strip()

    if action == 'approve':
        equipment.approval_status = Equipment.APPROVAL_APPROVED
        equipment.rejection_reason = ''
        equipment.save(update_fields=['approval_status', 'rejection_reason', 'updated_at'])
        notify_user(
            recipient=equipment.owner,
            title=f"Listing approved: {equipment.name}",
            message=f"Your equipment '{equipment.name}' is now live on the EngineerRent marketplace.",
            notification_type=Notification.TYPE_APPROVAL,
            link_url=reverse('marketplace:equipment_detail', kwargs={'slug': equipment.slug}),
        )
        messages.success(request, f"Approved '{equipment.name}'.")
    elif action == 'reject':
        equipment.approval_status = Equipment.APPROVAL_REJECTED
        equipment.rejection_reason = reason or 'Did not meet listing quality or safety guidelines.'
        equipment.save(update_fields=['approval_status', 'rejection_reason', 'updated_at'])
        notify_user(
            recipient=equipment.owner,
            title=f"Listing requires changes: {equipment.name}",
            message=f"Your listing '{equipment.name}' was rejected. Reason: {equipment.rejection_reason}",
            notification_type=Notification.TYPE_APPROVAL,
            link_url=reverse('marketplace:edit_equipment', kwargs={'pk': equipment.pk}),
        )
        messages.info(request, f"Rejected '{equipment.name}'.")
    return redirect(f"{reverse('dashboard:admin_dashboard')}?tab=listings")


@admin_required
@require_POST
def admin_toggle_user_suspension_view(request, pk):
    target = get_object_or_404(User, pk=pk)
    if target == request.user:
        messages.error(request, 'You cannot suspend your own administrator account.')
        return redirect(f"{reverse('dashboard:admin_dashboard')}?tab=users")

    action = request.POST.get('action')
    if action == 'suspend':
        target.is_suspended = True
        target.suspension_reason = (request.POST.get('reason') or '').strip() or 'Suspended by administrator.'
        target.save(update_fields=['is_suspended', 'suspension_reason'])
        messages.warning(request, f"Suspended user '{target.username}'.")
    elif action == 'unsuspend':
        target.is_suspended = False
        target.suspension_reason = ''
        target.save(update_fields=['is_suspended', 'suspension_reason'])
        messages.success(request, f"Reactivated user '{target.username}'.")
    return redirect(f"{reverse('dashboard:admin_dashboard')}?tab=users")


@admin_required
@require_POST
def admin_toggle_owner_verified_view(request, pk):
    owner_profile = get_object_or_404(OwnerProfile, pk=pk)
    owner_profile.is_verified = not owner_profile.is_verified
    owner_profile.save(update_fields=['is_verified'])
    state = 'verified' if owner_profile.is_verified else 'unverified'
    notify_user(
        recipient=owner_profile.user,
        title=f"Provider verification {state}",
        message=f"Your owner profile '{owner_profile.business_or_display_name}' is now marked {state}.",
        notification_type=Notification.TYPE_SYSTEM,
        link_url=reverse('dashboard:owner'),
    )
    messages.success(request, f"{owner_profile.business_or_display_name} marked {state}.")
    return redirect(f"{reverse('dashboard:admin_dashboard')}?tab=owners")


@admin_required
@require_POST
def admin_add_category_view(request):
    form = CategoryForm(request.POST)
    if form.is_valid():
        cat = form.save()
        messages.success(request, f"Category '{cat.name}' added.")
    else:
        messages.error(request, 'Could not add category. Check for duplicate name or invalid fields.')
    return redirect(f"{reverse('dashboard:admin_dashboard')}?tab=categories")


@admin_required
@require_POST
def admin_add_subcategory_view(request):
    form = SubcategoryForm(request.POST)
    if form.is_valid():
        sub = form.save()
        messages.success(request, f"Subcategory '{sub.name}' added to {sub.category.name}.")
    else:
        messages.error(request, 'Could not add subcategory. Check for duplicate name in that category.')
    return redirect(f"{reverse('dashboard:admin_dashboard')}?tab=categories")


@admin_required
@require_POST
def admin_resolve_report_view(request, pk):
    report = get_object_or_404(Report, pk=pk)
    new_status = request.POST.get('status')
    if new_status in dict(Report.STATUS_CHOICES):
        report.status = new_status
        report.admin_notes = (request.POST.get('admin_notes') or '').strip()
        report.resolved_by = request.user
        report.save(update_fields=['status', 'admin_notes', 'resolved_by', 'updated_at'])
        messages.success(request, f"Report #{report.pk} updated to {report.get_status_display()}.")
    return redirect(f"{reverse('dashboard:admin_dashboard')}?tab=reports")


@admin_required
@require_POST
def admin_toggle_review_visibility_view(request, pk):
    review = get_object_or_404(Review, pk=pk)
    review.is_visible = not review.is_visible
    review.save(update_fields=['is_visible'])
    recalculate_ratings(review.equipment)
    messages.success(request, f"Review #{review.pk} visibility updated.")
    return redirect(f"{reverse('dashboard:admin_dashboard')}?tab=reviews")


@admin_required
@require_POST
def admin_mark_contact_read_view(request, pk):
    msg = get_object_or_404(ContactMessage, pk=pk)
    msg.is_read = True
    msg.save(update_fields=['is_read'])
    messages.success(request, 'Contact message marked as read.')
    return redirect(f"{reverse('dashboard:admin_dashboard')}?tab=messages")
