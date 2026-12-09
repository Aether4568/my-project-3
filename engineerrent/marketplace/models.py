from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.text import slugify


class EngineeringCategory(models.Model):
    """Top-level engineering department / category."""

    name = models.CharField(max_length=150, unique=True)
    slug = models.SlugField(max_length=160, unique=True)
    department_code = models.CharField(max_length=40, blank=True, db_index=True)
    icon = models.CharField(max_length=50, default='cpu')
    accent_color = models.CharField(max_length=20, default='#1d4ed8')
    description = models.TextField(blank=True)
    display_order = models.PositiveIntegerField(default=0, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'Engineering Categories'
        ordering = ['display_order', 'name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class EngineeringSubcategory(models.Model):
    """Subcategory under an engineering category (components, sensors, tools, etc.)."""

    category = models.ForeignKey(
        EngineeringCategory,
        on_delete=models.CASCADE,
        related_name='subcategories',
    )
    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=180, unique=True)
    group_label = models.CharField(max_length=100, blank=True, db_index=True)
    description = models.TextField(blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'Engineering Subcategories'
        unique_together = ('category', 'name')
        ordering = ['display_order', 'group_label', 'name']

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(f"{self.category.department_code or self.category.name}-{self.name}")
            self.slug = base[:180]
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.category.name} — {self.name}"


class Equipment(models.Model):
    """Engineering equipment item listed for rent."""

    CONDITION_NEW = 'new'
    CONDITION_LIKE_NEW = 'like_new'
    CONDITION_GOOD = 'good'
    CONDITION_FAIR = 'fair'

    CONDITION_CHOICES = [
        (CONDITION_NEW, 'Brand New'),
        (CONDITION_LIKE_NEW, 'Like New'),
        (CONDITION_GOOD, 'Good Working Condition'),
        (CONDITION_FAIR, 'Fair (Functional, Visible Wear)'),
    ]

    STATUS_AVAILABLE = 'available'
    STATUS_RENTED = 'currently_rented'
    STATUS_RESERVED = 'reserved'
    STATUS_MAINTENANCE = 'under_maintenance'
    STATUS_UNAVAILABLE = 'unavailable'

    AVAILABILITY_CHOICES = [
        (STATUS_AVAILABLE, 'Available'),
        (STATUS_RENTED, 'Currently Rented'),
        (STATUS_RESERVED, 'Reserved'),
        (STATUS_MAINTENANCE, 'Under Maintenance'),
        (STATUS_UNAVAILABLE, 'Unavailable'),
    ]

    APPROVAL_PENDING = 'pending'
    APPROVAL_APPROVED = 'approved'
    APPROVAL_REJECTED = 'rejected'

    APPROVAL_CHOICES = [
        (APPROVAL_PENDING, 'Pending Review'),
        (APPROVAL_APPROVED, 'Approved'),
        (APPROVAL_REJECTED, 'Rejected'),
    ]

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='equipment_listings',
    )
    category = models.ForeignKey(
        EngineeringCategory,
        on_delete=models.PROTECT,
        related_name='equipments',
    )
    subcategory = models.ForeignKey(
        EngineeringSubcategory,
        on_delete=models.PROTECT,
        related_name='equipments',
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=200, db_index=True)
    slug = models.SlugField(max_length=240, unique=True)
    product_type = models.CharField(max_length=120, blank=True, db_index=True)
    brand = models.CharField(max_length=100, blank=True, db_index=True)
    model_number = models.CharField(max_length=100, blank=True, db_index=True)
    description = models.TextField()
    specifications = models.TextField(
        blank=True,
        help_text='Technical specifications, included probes/cables, power rating, etc.',
    )
    condition = models.CharField(
        max_length=20,
        choices=CONDITION_CHOICES,
        default=CONDITION_GOOD,
        db_index=True,
    )
    quantity_total = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )
    quantity_available = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(0)],
    )
    availability_status = models.CharField(
        max_length=25,
        choices=AVAILABILITY_CHOICES,
        default=STATUS_AVAILABLE,
        db_index=True,
    )
    approval_status = models.CharField(
        max_length=20,
        choices=APPROVAL_CHOICES,
        default=APPROVAL_PENDING,
        db_index=True,
    )
    rejection_reason = models.TextField(blank=True)
    is_demo_data = models.BooleanField(default=False, db_index=True)
    views_count = models.PositiveIntegerField(default=0)
    average_rating = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(0), MaxValueValidator(5)],
        db_index=True,
    )
    review_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['approval_status', 'availability_status']),
            models.Index(fields=['category', 'approval_status']),
            models.Index(fields=['-average_rating', '-created_at']),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name)[:200] or 'equipment'
            slug = base_slug
            counter = 1
            while Equipment.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        if self.quantity_available > self.quantity_total:
            self.quantity_available = self.quantity_total
        super().save(*args, **kwargs)

    @property
    def primary_image(self):
        img = self.images.filter(is_primary=True).first()
        if not img:
            img = self.images.first()
        return img

    @property
    def is_bookable(self):
        return (
            self.approval_status == self.APPROVAL_APPROVED
            and self.availability_status in (self.STATUS_AVAILABLE, self.STATUS_RESERVED)
            and self.quantity_total > 0
            and not self.owner.is_suspended
        )

    def __str__(self):
        return self.name


class EquipmentImage(models.Model):
    """Photographs uploaded for an equipment listing."""

    equipment = models.ForeignKey(
        Equipment,
        on_delete=models.CASCADE,
        related_name='images',
    )
    image = models.ImageField(upload_to='equipment/%Y/%m/')
    alt_text = models.CharField(max_length=200, blank=True)
    is_primary = models.BooleanField(default=False, db_index=True)
    display_order = models.PositiveIntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_primary', 'display_order', 'uploaded_at']

    def __str__(self):
        return f"Image for {self.equipment.name}"


class EquipmentLocation(models.Model):
    """Hyperlocal pickup location for an equipment item (never private home address)."""

    equipment = models.OneToOneField(
        Equipment,
        on_delete=models.CASCADE,
        related_name='location',
    )
    state = models.CharField(max_length=100, db_index=True)
    district = models.CharField(max_length=100, db_index=True)
    city = models.CharField(max_length=100, db_index=True)
    locality = models.CharField(max_length=120, db_index=True)
    pin_code = models.CharField(max_length=12, db_index=True)
    public_pickup_location = models.CharField(
        max_length=255,
        help_text='Public campus gate, workshop, or shop counter. Do not expose private home addresses.',
    )
    landmark = models.CharField(max_length=180, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True, db_index=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['state', 'district', 'city']),
            models.Index(fields=['city', 'locality']),
        ]

    @property
    def short_location(self):
        parts = [p for p in (self.locality, self.city, self.state) if p]
        return ', '.join(parts)

    def __str__(self):
        return f"{self.equipment.name} @ {self.short_location}"


class RentalPricing(models.Model):
    """Rental rates and refundable security deposit for an equipment listing."""

    equipment = models.OneToOneField(
        Equipment,
        on_delete=models.CASCADE,
        related_name='pricing',
    )
    daily_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('1.00'))],
        db_index=True,
    )
    weekly_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    monthly_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    security_deposit = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    minimum_rental_days = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )
    late_fee_per_day = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Pricing for {self.equipment.name}: ₹{self.daily_price}/day"


class Favourite(models.Model):
    """Saved favourite equipment items for a user."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='favourites',
    )
    equipment = models.ForeignKey(
        Equipment,
        on_delete=models.CASCADE,
        related_name='favourited_by',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'equipment')
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} ♥ {self.equipment.name}"


class Report(models.Model):
    """User-submitted report against an equipment listing or suspicious account."""

    REASON_INACCURATE = 'inaccurate_listing'
    REASON_DAMAGED = 'damaged_equipment'
    REASON_PROHIBITED = 'prohibited_item'
    REASON_FRAUD = 'suspected_fraud'
    REASON_INAPPROPRIATE = 'inappropriate_content'
    REASON_OTHER = 'other'

    REASON_CHOICES = [
        (REASON_INACCURATE, 'Inaccurate description or pricing'),
        (REASON_DAMAGED, 'Unsafe or damaged equipment'),
        (REASON_PROHIBITED, 'Prohibited or restricted item'),
        (REASON_FRAUD, 'Suspected fraud / scam'),
        (REASON_INAPPROPRIATE, 'Inappropriate content or private address exposed'),
        (REASON_OTHER, 'Other'),
    ]

    STATUS_OPEN = 'open'
    STATUS_REVIEW = 'under_review'
    STATUS_RESOLVED = 'resolved'
    STATUS_DISMISSED = 'dismissed'

    STATUS_CHOICES = [
        (STATUS_OPEN, 'Open'),
        (STATUS_REVIEW, 'Under Review'),
        (STATUS_RESOLVED, 'Resolved'),
        (STATUS_DISMISSED, 'Dismissed'),
    ]

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='submitted_reports',
    )
    equipment = models.ForeignKey(
        Equipment,
        on_delete=models.CASCADE,
        related_name='reports',
    )
    reported_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reports_against',
    )
    reason = models.CharField(max_length=35, choices=REASON_CHOICES)
    details = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_OPEN,
        db_index=True,
    )
    admin_notes = models.TextField(blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='resolved_reports',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Report #{self.pk} on {self.equipment.name} ({self.status})"
