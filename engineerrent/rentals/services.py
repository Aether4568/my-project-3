from decimal import Decimal

from django.db.models import Avg, Count, Sum

from .models import RentalBooking, Review


def calculate_rental_cost(pricing, start_date, end_date, quantity=1):
    """
    Calculate inclusive rental duration, optimal tier pricing, and refundable deposit.
    Returns a dict with duration_days, unit_subtotal, rental_subtotal, security_deposit,
    total_payable_on_pickup, and pricing_summary.
    """
    duration_days = (end_date - start_date).days + 1
    if duration_days < 1:
        raise ValueError('Return date must be on or after the rental start date.')
    if quantity < 1:
        raise ValueError('Quantity must be at least 1.')

    daily = Decimal(pricing.daily_price)
    weekly = Decimal(pricing.weekly_price) if pricing.weekly_price and pricing.weekly_price > 0 else None
    monthly = Decimal(pricing.monthly_price) if pricing.monthly_price and pricing.monthly_price > 0 else None

    remaining = duration_days
    parts = []
    unit_subtotal = Decimal('0.00')

    if monthly and remaining >= 30:
        months = remaining // 30
        month_cost = months * monthly
        # Ensure monthly rate isn't more expensive than daily equivalent
        if month_cost <= (months * 30 * daily):
            unit_subtotal += month_cost
            remaining %= 30
            parts.append(f"{months} mo × ₹{monthly}")

    if weekly and remaining >= 7:
        weeks = remaining // 7
        week_cost = weeks * weekly
        if week_cost <= (weeks * 7 * daily):
            unit_subtotal += week_cost
            remaining %= 7
            parts.append(f"{weeks} wk × ₹{weekly}")

    if remaining > 0:
        rem_cost = remaining * daily
        # Cap remainder at weekly or monthly rate if shorter remainder would exceed full tier
        if weekly and rem_cost > weekly:
            rem_cost = weekly
            parts.append(f"1 wk cap (₹{weekly})")
        elif monthly and rem_cost > monthly:
            rem_cost = monthly
            parts.append(f"1 mo cap (₹{monthly})")
        else:
            parts.append(f"{remaining} day(s) × ₹{daily}")
        unit_subtotal += rem_cost

    # Cap total unit cost at monthly rate if total <= 30 days and monthly is cheaper
    if monthly and duration_days <= 30 and unit_subtotal > monthly:
        unit_subtotal = monthly
        parts = [f"1 mo cap (₹{monthly})"]

    qty = Decimal(quantity)
    rental_subtotal = (unit_subtotal * qty).quantize(Decimal('0.01'))
    security_deposit = (Decimal(pricing.security_deposit) * qty).quantize(Decimal('0.01'))
    total_payable = (rental_subtotal + security_deposit).quantize(Decimal('0.01'))

    summary = f"{duration_days} day(s) ({' + '.join(parts)})"
    if quantity > 1:
        summary += f" × {quantity} units"

    return {
        'duration_days': duration_days,
        'daily_rate_snapshot': daily,
        'unit_subtotal': unit_subtotal.quantize(Decimal('0.01')),
        'rental_subtotal': rental_subtotal,
        'security_deposit': security_deposit,
        'total_payable_on_pickup': total_payable,
        'pricing_summary': summary,
    }


def get_overlapping_reserved_quantity(equipment, start_date, end_date, exclude_booking_id=None):
    """Return total quantity already reserved by committed bookings overlapping [start_date, end_date]."""
    qs = RentalBooking.objects.filter(
        equipment=equipment,
        status__in=RentalBooking.COMMITTED_STATUSES,
        start_date__lte=end_date,
        end_date__gte=start_date,
    )
    if exclude_booking_id:
        qs = qs.exclude(pk=exclude_booking_id)
    agg = qs.aggregate(total=Sum('quantity'))
    return agg['total'] or 0


def get_available_quantity_for_dates(equipment, start_date, end_date, exclude_booking_id=None):
    """Return remaining units available for a specific date range."""
    if not equipment.is_bookable:
        return 0
    reserved = get_overlapping_reserved_quantity(
        equipment, start_date, end_date, exclude_booking_id=exclude_booking_id
    )
    return max(0, equipment.quantity_total - reserved)


def sync_equipment_current_availability(equipment):
    """Update equipment.quantity_available and availability_status based on currently active bookings."""
    from django.utils import timezone

    today = timezone.localdate()
    active_qty = (
        RentalBooking.objects.filter(
            equipment=equipment,
            status__in=[RentalBooking.STATUS_ACTIVE, RentalBooking.STATUS_RETURN_REQUESTED],
        ).aggregate(total=Sum('quantity'))['total']
        or 0
    )
    approved_today_qty = (
        RentalBooking.objects.filter(
            equipment=equipment,
            status=RentalBooking.STATUS_APPROVED,
            start_date__lte=today,
            end_date__gte=today,
        ).aggregate(total=Sum('quantity'))['total']
        or 0
    )

    used_qty = active_qty + approved_today_qty
    remaining = max(0, equipment.quantity_total - used_qty)
    equipment.quantity_available = remaining

    if equipment.availability_status not in (
        equipment.STATUS_MAINTENANCE,
        equipment.STATUS_UNAVAILABLE,
    ):
        if remaining == 0:
            equipment.availability_status = (
                equipment.STATUS_RENTED if active_qty > 0 else equipment.STATUS_RESERVED
            )
        else:
            equipment.availability_status = equipment.STATUS_AVAILABLE

    equipment.save(update_fields=['quantity_available', 'availability_status', 'updated_at'])


def recalculate_ratings(equipment):
    """Recalculate average rating and counts for both equipment and its owner."""
    eq_stats = Review.objects.filter(equipment=equipment, is_visible=True).aggregate(
        avg=Avg('rating'),
        cnt=Count('id'),
    )
    equipment.average_rating = round(Decimal(eq_stats['avg'] or 0), 2)
    equipment.review_count = eq_stats['cnt'] or 0
    equipment.save(update_fields=['average_rating', 'review_count', 'updated_at'])

    owner = equipment.owner
    if hasattr(owner, 'owner_profile'):
        owner_stats = Review.objects.filter(owner=owner, is_visible=True).aggregate(
            avg=Avg('rating'),
            cnt=Count('id'),
        )
        profile = owner.owner_profile
        profile.average_rating = round(Decimal(owner_stats['avg'] or 0), 2)
        profile.total_reviews = owner_stats['cnt'] or 0
        profile.save(update_fields=['average_rating', 'total_reviews', 'updated_at'])
