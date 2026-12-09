from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class User(AbstractUser):
    """Custom user supporting Student/Customer, Equipment Owner/Shop, and Admin roles."""

    ROLE_STUDENT = 'student'
    ROLE_OWNER = 'owner'
    ROLE_ADMIN = 'admin'

    ROLE_CHOICES = [
        (ROLE_STUDENT, 'Student / Customer'),
        (ROLE_OWNER, 'Equipment Owner / Shop'),
        (ROLE_ADMIN, 'Platform Admin'),
    ]

    email = models.EmailField(unique=True, db_index=True)
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default=ROLE_STUDENT,
        db_index=True,
    )
    phone = models.CharField(max_length=20, blank=True)
    is_suspended = models.BooleanField(default=False, db_index=True)
    suspension_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['role', 'is_suspended']),
        ]

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"

    @property
    def is_student(self):
        return self.role == self.ROLE_STUDENT

    @property
    def is_owner(self):
        return self.role == self.ROLE_OWNER

    @property
    def is_platform_admin(self):
        return self.role == self.ROLE_ADMIN or self.is_superuser or self.is_staff

    @property
    def display_name(self):
        if self.is_owner and hasattr(self, 'owner_profile'):
            return self.owner_profile.business_or_display_name
        full = self.get_full_name().strip()
        return full or self.username


class UserProfile(models.Model):
    """Student / customer profile with academic & location preferences."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='user_profile',
    )
    college_name = models.CharField(max_length=200, blank=True)
    department = models.CharField(max_length=120, blank=True)
    student_id_number = models.CharField(max_length=60, blank=True)
    year_of_study = models.CharField(max_length=40, blank=True)
    bio = models.TextField(blank=True)
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)

    state = models.CharField(max_length=100, blank=True, db_index=True)
    district = models.CharField(max_length=100, blank=True, db_index=True)
    city = models.CharField(max_length=100, blank=True, db_index=True)
    locality = models.CharField(max_length=120, blank=True)
    pin_code = models.CharField(max_length=12, blank=True, db_index=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Student Profile: {self.user.username}"


class OwnerProfile(models.Model):
    """Equipment owner, rental shop, or college lab public storefront profile."""

    TYPE_STUDENT_OWNER = 'individual_student'
    TYPE_RENTAL_SHOP = 'rental_shop'
    TYPE_COLLEGE_LAB = 'college_lab'
    TYPE_INDIVIDUAL = 'individual_owner'

    OWNER_TYPE_CHOICES = [
        (TYPE_STUDENT_OWNER, 'Student Equipment Owner'),
        (TYPE_RENTAL_SHOP, 'Rental Shop / Vendor'),
        (TYPE_COLLEGE_LAB, 'College Lab / Workshop'),
        (TYPE_INDIVIDUAL, 'Individual Owner'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='owner_profile',
    )
    owner_type = models.CharField(
        max_length=30,
        choices=OWNER_TYPE_CHOICES,
        default=TYPE_STUDENT_OWNER,
        db_index=True,
    )
    business_or_display_name = models.CharField(max_length=180, db_index=True)
    college_or_institution = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    public_contact_phone = models.CharField(max_length=20, blank=True)
    public_pickup_location = models.CharField(
        max_length=255,
        blank=True,
        help_text='Public campus gate, workshop, or shop landmark. Never share private home addresses.',
    )
    state = models.CharField(max_length=100, blank=True, db_index=True)
    district = models.CharField(max_length=100, blank=True, db_index=True)
    city = models.CharField(max_length=100, blank=True, db_index=True)
    locality = models.CharField(max_length=120, blank=True)
    pin_code = models.CharField(max_length=12, blank=True, db_index=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    is_verified = models.BooleanField(default=False, db_index=True)
    average_rating = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=0.00,
        validators=[MinValueValidator(0), MaxValueValidator(5)],
    )
    total_reviews = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.business_or_display_name} ({self.get_owner_type_display()})"
