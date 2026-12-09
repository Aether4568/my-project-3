import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from marketplace.models import Equipment


class RentalBooking(models.Model):
    """Equipment rental booking request and lifecycle record."""

    STATUS_PENDING = 'pending'
    STATUS_APPROVED = 'approved'
    STATUS_REJECTED = 'rejected'
    STATUS_ACTIVE = 'active'
    STATUS_RETURN_REQUESTED = 'return_requested'
    STATUS_COMPLETED = 'completed'
    STATUS_CANCELLED = 'cancelled'

    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_APPROVED, 'Approved'),
        (STATUS_REJECTED, 'Rejected'),
        (STATUS_ACTIVE, 'Active'),
        (STATUS_RETURN_REQUESTED, 'Return Requested'),
        (STATUS_COMPLETED, 'Completed'),
        (STATUS_CANCELLED, 'Cancelled'),
    ]

    # Statuses that reserve inventory and block conflicting bookings
    COMMITTED_STATUSES = (STATUS_APPROVED, STATUS_ACTIVE, STATUS_RETURN_REQUESTED)

    PAYMENT_CASH = 'cash_on_pickup'
    PAYMENT_OFFLINE_UPI = 'offline_upi_on_pickup'
    PAYMENT_LAB_REQ = 'college_requisition'

    PAYMENT_METHOD_CHOICES = [
        (PAYMENT_CASH, 'Cash on Pickup (Offline)'),
        (PAYMENT_OFFLINE_UPI, 'UPI / Bank Transfer at Pickup (Offline)'),
        (PAYMENT_LAB_REQ, 'College Lab Requisition / ID Verification'),
    ]

    PAY_STATUS_PENDING = 'pending_pickup'
    PAY_STATUS_PAID = 'paid_on_pickup'
    PAY_STATUS_REFUNDED = 'deposit_refunded'

    PAYMENT_STATUS_CHOICES = [
        (PAY_STATUS_PENDING, 'Payable at Pickup'),
        (PAY_STATUS_PAID, 'Collected Offline (Deposit Held)'),
        (PAY_STATUS_REFUNDED, 'Settled & Deposit Refunded'),
    ]

    booking_reference = models.CharField(max_length=24, unique=True, editable=False, db_index=True)
    equipment = models.ForeignKey(
        Equipment,
        on_delete=models.CASCADE,
        related_name='bookings',
    )
    renter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='rental_bookings',
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='received_bookings',
    )
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    start_date = models.DateField(db_index=True)
    end_date = models.DateField(db_index=True)
    duration_days = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    pricing_summary = models.CharField(max_length=180, blank=True)
    daily_rate_snapshot = models.DecimalField(max_digits=10, decimal_places=2)
    rental_subtotal = models.DecimalField(max_digits=10, decimal_places=2)
    security_deposit = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    total_payable_on_pickup = models.DecimalField(max_digits=10, decimal_places=2)

    payment_method = models.CharField(
        max_length=30,
        choices=PAYMENT_METHOD_CHOICES,
        default=PAYMENT_CASH,
    )
    payment_status = models.CharField(
        max_length=30,
        choices=PAYMENT_STATUS_CHOICES,
        default=PAY_STATUS_PENDING,
    )
    status = models.CharField(
        max_length=25,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        db_index=True,
    )

    project_purpose = models.CharField(max_length=200, blank=True)
    pickup_notes = models.TextField(blank=True)
    owner_notes = models.TextField(blank=True)
    rejection_reason = models.TextField(blank=True)
    cancellation_reason = models.TextField(blank=True)

    approved_at = models.DateTimeField(null=True, blank=True)
    handed_over_at = models.DateTimeField(null=True, blank=True)
    return_requested_at = models.DateTimeField(null=True, blank=True)
    returned_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['equipment', 'status', 'start_date', 'end_date']),
            models.Index(fields=['renter', 'status']),
            models.Index(fields=['owner', 'status']),
        ]

    def save(self, *args, **kwargs):
        if not self.booking_reference:
            self.booking_reference = f"ER-{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)

    @property
    def can_cancel_by_renter(self):
        return self.status in (self.STATUS_PENDING, self.STATUS_APPROVED)

    @property
    def can_review(self):
        return self.status == self.STATUS_COMPLETED and not hasattr(self, 'review')

    def __str__(self):
        return f"{self.booking_reference} - {self.equipment.name} ({self.status})"


class Review(models.Model):
    """Customer rating and review submitted after a completed rental."""

    equipment = models.ForeignKey(
        Equipment,
        on_delete=models.CASCADE,
        related_name='reviews',
    )
    booking = models.OneToOneField(
        RentalBooking,
        on_delete=models.CASCADE,
        related_name='review',
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='reviews_written',
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='reviews_received',
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        db_index=True,
    )
    title = models.CharField(max_length=140)
    comment = models.TextField()
    is_visible = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.rating}★ on {self.equipment.name} by {self.reviewer.username}"
