from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import owner_required
from marketplace.models import Equipment
from notifications.models import Notification
from notifications.utils import notify_user

from .forms import RentalBookingForm, ReviewForm
from .models import RentalBooking
from .services import (
    calculate_rental_cost,
    get_available_quantity_for_dates,
    recalculate_ratings,
    sync_equipment_current_availability,
)


@login_required
def request_booking_view(request, slug):
    equipment = get_object_or_404(
        Equipment.objects.select_related('owner', 'owner__owner_profile', 'pricing', 'location', 'category'),
        slug=slug,
    )

    if equipment.owner == request.user:
        messages.warning(request, 'You cannot rent your own equipment listing.')
        return redirect('marketplace:equipment_detail', slug=equipment.slug)

    if not equipment.is_bookable:
        messages.error(request, 'This equipment is currently not available for booking.')
        return redirect('marketplace:equipment_detail', slug=equipment.slug)

    initial = {}
    if request.GET.get('start_date'):
        initial['start_date'] = request.GET.get('start_date')
    if request.GET.get('end_date'):
        initial['end_date'] = request.GET.get('end_date')
    if request.GET.get('quantity'):
        initial['quantity'] = request.GET.get('quantity')

    estimate = None
    if request.method == 'POST':
        form = RentalBookingForm(request.POST, equipment=equipment)
        if form.is_valid():
            start_date = form.cleaned_data['start_date']
            end_date = form.cleaned_data['end_date']
            quantity = form.cleaned_data['quantity']

            with transaction.atomic():
                locked_eq = Equipment.objects.select_for_update().get(pk=equipment.pk)
                available_for_dates = get_available_quantity_for_dates(locked_eq, start_date, end_date)
                if not locked_eq.is_bookable:
                    messages.error(request, 'This equipment is no longer bookable.')
                    return redirect('marketplace:equipment_detail', slug=equipment.slug)
                if quantity > available_for_dates:
                    messages.error(
                        request,
                        f"Only {available_for_dates} unit(s) available between {start_date} and {end_date}.",
                    )
                else:
                    calc = calculate_rental_cost(locked_eq.pricing, start_date, end_date, quantity)
                    booking = form.save(commit=False)
                    booking.equipment = locked_eq
                    booking.renter = request.user
                    booking.owner = locked_eq.owner
                    booking.duration_days = calc['duration_days']
                    booking.pricing_summary = calc['pricing_summary']
                    booking.daily_rate_snapshot = calc['daily_rate_snapshot']
                    booking.rental_subtotal = calc['rental_subtotal']
                    booking.security_deposit = calc['security_deposit']
                    booking.total_payable_on_pickup = calc['total_payable_on_pickup']
                    booking.status = RentalBooking.STATUS_PENDING
                    booking.save()

                    notify_user(
                        recipient=locked_eq.owner,
                        title=f"New rental request ({booking.booking_reference})",
                        message=(
                            f"{request.user.display_name} requested {quantity}× {locked_eq.name} "
                            f"from {start_date} to {end_date} (Total on pickup: ₹{booking.total_payable_on_pickup})."
                        ),
                        notification_type=Notification.TYPE_BOOKING,
                        link_url=reverse('rentals:owner_requests'),
                    )
                    messages.success(
                        request,
                        f"Rental request {booking.booking_reference} submitted! Payment is offline on pickup once approved.",
                    )
                    return redirect('rentals:my_bookings')
    else:
        form = RentalBookingForm(initial=initial, equipment=equipment)
        if initial.get('start_date') and initial.get('end_date'):
            try:
                sd = date.fromisoformat(initial['start_date'])
                ed = date.fromisoformat(initial['end_date'])
                qty = max(1, int(initial.get('quantity') or 1))
                if ed >= sd:
                    estimate = calculate_rental_cost(equipment.pricing, sd, ed, qty)
            except (ValueError, TypeError):
                pass

    return render(request, 'rentals/request_booking.html', {
        'equipment': equipment,
        'form': form,
        'estimate': estimate,
    })


@login_required
def my_bookings_view(request):
    status_filter = request.GET.get('status', '').strip()
    qs = (
        RentalBooking.objects.filter(renter=request.user)
        .select_related(
            'equipment', 'equipment__location', 'equipment__pricing',
            'owner', 'owner__owner_profile',
        )
        .prefetch_related('equipment__images', 'review')
    )
    if status_filter in dict(RentalBooking.STATUS_CHOICES):
        qs = qs.filter(status=status_filter)

    return render(request, 'rentals/my_bookings.html', {
        'bookings': qs,
        'status_filter': status_filter,
        'status_choices': RentalBooking.STATUS_CHOICES,
    })


@login_required
@require_POST
def cancel_booking_view(request, pk):
    booking = get_object_or_404(RentalBooking, pk=pk, renter=request.user)
    if not booking.can_cancel_by_renter:
        messages.error(request, 'This booking can no longer be cancelled.')
        return redirect('rentals:my_bookings')

    reason = (request.POST.get('cancellation_reason') or '').strip()
    with transaction.atomic():
        booking.status = RentalBooking.STATUS_CANCELLED
        booking.cancellation_reason = reason or 'Cancelled by student.'
        booking.cancelled_at = timezone.now()
        booking.save(update_fields=['status', 'cancellation_reason', 'cancelled_at', 'updated_at'])
        sync_equipment_current_availability(booking.equipment)

    notify_user(
        recipient=booking.owner,
        title=f"Booking {booking.booking_reference} cancelled",
        message=f"{request.user.display_name} cancelled their request for {booking.equipment.name}.",
        notification_type=Notification.TYPE_BOOKING,
        link_url=reverse('rentals:owner_requests'),
    )
    messages.info(request, f"Booking {booking.booking_reference} has been cancelled.")
    return redirect('rentals:my_bookings')


@login_required
@require_POST
def request_return_view(request, pk):
    booking = get_object_or_404(RentalBooking, pk=pk, renter=request.user)
    if booking.status != RentalBooking.STATUS_ACTIVE:
        messages.error(request, 'Return can only be requested for active rentals.')
        return redirect('rentals:my_bookings')

    booking.status = RentalBooking.STATUS_RETURN_REQUESTED
    booking.return_requested_at = timezone.now()
    booking.save(update_fields=['status', 'return_requested_at', 'updated_at'])

    notify_user(
        recipient=booking.owner,
        title=f"Return requested ({booking.booking_reference})",
        message=f"{request.user.display_name} is ready to return {booking.equipment.name}. Please confirm once inspected.",
        notification_type=Notification.TYPE_BOOKING,
        link_url=reverse('rentals:owner_requests'),
    )
    messages.success(request, 'Return request sent to the equipment owner.')
    return redirect('rentals:my_bookings')


@owner_required
def owner_rental_requests_view(request):
    status_filter = request.GET.get('status', '').strip()
    qs = (
        RentalBooking.objects.filter(owner=request.user)
        .select_related('equipment', 'renter', 'renter__user_profile', 'equipment__location')
        .prefetch_related('equipment__images')
    )
    if status_filter in dict(RentalBooking.STATUS_CHOICES):
        qs = qs.filter(status=status_filter)

    return render(request, 'rentals/owner_requests.html', {
        'bookings': qs,
        'status_filter': status_filter,
        'status_choices': RentalBooking.STATUS_CHOICES,
    })


@owner_required
@require_POST
def owner_booking_action_view(request, pk):
    booking = get_object_or_404(RentalBooking, pk=pk)
    if booking.owner != request.user and not request.user.is_platform_admin:
        raise PermissionDenied

    action = request.POST.get('action')
    note = (request.POST.get('note') or '').strip()

    with transaction.atomic():
        locked_eq = Equipment.objects.select_for_update().get(pk=booking.equipment_id)
        booking = RentalBooking.objects.select_for_update().get(pk=booking.pk)

        if action == 'approve':
            if booking.status != RentalBooking.STATUS_PENDING:
                messages.error(request, 'Only pending bookings can be approved.')
            else:
                avail = get_available_quantity_for_dates(
                    locked_eq, booking.start_date, booking.end_date, exclude_booking_id=booking.pk
                )
                if booking.quantity > avail:
                    messages.error(
                        request,
                        f"Cannot approve: only {avail} unit(s) remain available for {booking.start_date} to {booking.end_date}.",
                    )
                else:
                    booking.status = RentalBooking.STATUS_APPROVED
                    booking.approved_at = timezone.now()
                    if note:
                        booking.owner_notes = note
                    booking.save()
                    sync_equipment_current_availability(locked_eq)
                    notify_user(
                        recipient=booking.renter,
                        title=f"Booking approved! ({booking.booking_reference})",
                        message=(
                            f"Your rental for {locked_eq.name} ({booking.start_date} to {booking.end_date}) "
                            f"is approved. Pickup at: {locked_eq.location.public_pickup_location}."
                        ),
                        notification_type=Notification.TYPE_BOOKING,
                        link_url=reverse('rentals:my_bookings'),
                    )
                    messages.success(request, f"Booking {booking.booking_reference} approved.")

        elif action == 'reject':
            if booking.status != RentalBooking.STATUS_PENDING:
                messages.error(request, 'Only pending bookings can be rejected.')
            else:
                booking.status = RentalBooking.STATUS_REJECTED
                booking.rejection_reason = note or 'Declined by equipment owner.'
                booking.save()
                notify_user(
                    recipient=booking.renter,
                    title=f"Booking declined ({booking.booking_reference})",
                    message=f"Your request for {locked_eq.name} was declined. Reason: {booking.rejection_reason}",
                    notification_type=Notification.TYPE_BOOKING,
                    link_url=reverse('rentals:my_bookings'),
                )
                messages.info(request, f"Booking {booking.booking_reference} rejected.")

        elif action == 'handover':
            if booking.status != RentalBooking.STATUS_APPROVED:
                messages.error(request, 'Only approved bookings can be marked as handed over (active).')
            else:
                booking.status = RentalBooking.STATUS_ACTIVE
                booking.handed_over_at = timezone.now()
                booking.payment_status = RentalBooking.PAY_STATUS_PAID
                if note:
                    booking.owner_notes = note
                booking.save()
                sync_equipment_current_availability(locked_eq)
                notify_user(
                    recipient=booking.renter,
                    title=f"Equipment handed over ({booking.booking_reference})",
                    message=f"{locked_eq.name} is now active. Offline payment & deposit recorded.",
                    notification_type=Notification.TYPE_BOOKING,
                    link_url=reverse('rentals:my_bookings'),
                )
                messages.success(request, f"Marked {booking.booking_reference} as Active (handed over).")

        elif action == 'confirm_return':
            if booking.status not in (RentalBooking.STATUS_ACTIVE, RentalBooking.STATUS_RETURN_REQUESTED):
                messages.error(request, 'Only active or return-requested rentals can be completed.')
            else:
                booking.status = RentalBooking.STATUS_COMPLETED
                booking.returned_at = timezone.now()
                booking.payment_status = RentalBooking.PAY_STATUS_REFUNDED
                if note:
                    booking.owner_notes = note
                booking.save()
                sync_equipment_current_availability(locked_eq)
                notify_user(
                    recipient=booking.renter,
                    title=f"Rental completed ({booking.booking_reference})",
                    message=f"Return confirmed for {locked_eq.name} and deposit marked refunded. Leave a review!",
                    notification_type=Notification.TYPE_BOOKING,
                    link_url=reverse('rentals:submit_review', kwargs={'pk': booking.pk}),
                )
                messages.success(request, f"Booking {booking.booking_reference} marked Completed.")
        else:
            messages.error(request, 'Unknown booking action.')

    return redirect('rentals:owner_requests')


@login_required
def submit_review_view(request, pk):
    booking = get_object_or_404(
        RentalBooking.objects.select_related('equipment', 'owner'),
        pk=pk,
        renter=request.user,
    )
    if booking.status != RentalBooking.STATUS_COMPLETED:
        messages.error(request, 'You can only review a rental after it is completed.')
        return redirect('rentals:my_bookings')

    if hasattr(booking, 'review'):
        messages.info(request, 'You have already submitted a review for this booking.')
        return redirect('marketplace:equipment_detail', slug=booking.equipment.slug)

    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.equipment = booking.equipment
            review.booking = booking
            review.reviewer = request.user
            review.owner = booking.owner
            review.save()
            recalculate_ratings(booking.equipment)

            notify_user(
                recipient=booking.owner,
                title=f"New {review.rating}★ review on {booking.equipment.name}",
                message=f"{request.user.display_name} reviewed {booking.equipment.name}: \"{review.title}\"",
                notification_type=Notification.TYPE_REVIEW,
                link_url=reverse('marketplace:equipment_detail', kwargs={'slug': booking.equipment.slug}),
            )
            messages.success(request, 'Thank you! Your review has been published.')
            return redirect('marketplace:equipment_detail', slug=booking.equipment.slug)
    else:
        form = ReviewForm()

    return render(request, 'rentals/submit_review.html', {
        'booking': booking,
        'form': form,
    })


def api_calculate_price_view(request):
    """JSON price & availability estimator used by Vanilla JS on detail/booking pages."""
    eq_id = request.GET.get('equipment_id')
    start_str = request.GET.get('start_date')
    end_str = request.GET.get('end_date')
    qty_str = request.GET.get('quantity', '1')

    if not all([eq_id, start_str, end_str]):
        return JsonResponse({'ok': False, 'error': 'Missing parameters.'}, status=400)

    equipment = get_object_or_404(Equipment.objects.select_related('pricing'), pk=eq_id)
    try:
        sd = date.fromisoformat(start_str)
        ed = date.fromisoformat(end_str)
        qty = max(1, int(qty_str))
    except (ValueError, TypeError):
        return JsonResponse({'ok': False, 'error': 'Invalid dates or quantity.'}, status=400)

    if sd < timezone.localdate():
        return JsonResponse({'ok': False, 'error': 'Start date cannot be in the past.'})
    if ed < sd:
        return JsonResponse({'ok': False, 'error': 'Return date must be on or after start date.'})

    calc = calculate_rental_cost(equipment.pricing, sd, ed, qty)
    available_units = get_available_quantity_for_dates(equipment, sd, ed)
    min_days = equipment.pricing.minimum_rental_days
    meets_min_days = calc['duration_days'] >= min_days

    return JsonResponse({
        'ok': True,
        'duration_days': calc['duration_days'],
        'rental_subtotal': str(calc['rental_subtotal']),
        'security_deposit': str(calc['security_deposit']),
        'total_payable_on_pickup': str(calc['total_payable_on_pickup']),
        'pricing_summary': calc['pricing_summary'],
        'available_units': available_units,
        'is_available': (available_units >= qty and meets_min_days and equipment.is_bookable),
        'min_days_error': (
            f"Minimum rental duration is {min_days} day(s)." if not meets_min_days else ''
        ),
    })
