from decimal import Decimal

from django import forms

from accounts.validators import validate_uploaded_image
from notifications.models import ContactMessage

from .location_data import lookup_coordinates
from .models import (
    EngineeringCategory,
    EngineeringSubcategory,
    Equipment,
    EquipmentLocation,
    RentalPricing,
    Report,
)


class EquipmentForm(forms.ModelForm):
    """Create or edit an equipment listing."""

    class Meta:
        model = Equipment
        fields = (
            'category', 'subcategory', 'name', 'product_type', 'brand',
            'model_number', 'condition', 'quantity_total', 'availability_status',
            'description', 'specifications',
        )
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Describe the equipment, ideal student projects, and condition details...'}),
            'specifications': forms.Textarea(attrs={'rows': 3, 'placeholder': 'e.g., Bandwidth: 100 MHz, Channels: 2, Includes 2× probes & USB cable'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['category'].queryset = EngineeringCategory.objects.filter(is_active=True)
        self.fields['subcategory'].queryset = EngineeringSubcategory.objects.filter(is_active=True)
        self.fields['subcategory'].required = False

        cat_id = None
        if self.data.get('category'):
            cat_id = self.data.get('category')
        elif self.instance and self.instance.pk and self.instance.category_id:
            cat_id = self.instance.category_id

        if cat_id:
            try:
                self.fields['subcategory'].queryset = EngineeringSubcategory.objects.filter(
                    category_id=int(cat_id),
                    is_active=True,
                )
            except (TypeError, ValueError):
                pass


class RentalPricingForm(forms.ModelForm):
    """Daily, weekly, monthly pricing and refundable security deposit."""

    class Meta:
        model = RentalPricing
        fields = (
            'daily_price', 'weekly_price', 'monthly_price',
            'security_deposit', 'minimum_rental_days', 'late_fee_per_day',
        )

    def clean_daily_price(self):
        val = self.cleaned_data['daily_price']
        if val <= Decimal('0.00'):
            raise forms.ValidationError('Daily rental price must be greater than zero.')
        return val

    def clean(self):
        cleaned = super().clean()
        daily = cleaned.get('daily_price')
        weekly = cleaned.get('weekly_price')
        monthly = cleaned.get('monthly_price')
        if weekly is not None and weekly == Decimal('0.00'):
            cleaned['weekly_price'] = None
        if monthly is not None and monthly == Decimal('0.00'):
            cleaned['monthly_price'] = None
        if daily and weekly and weekly < daily:
            self.add_error('weekly_price', 'Weekly price should not be less than a single day price.')
        if weekly and monthly and monthly < weekly:
            self.add_error('monthly_price', 'Monthly price should not be less than weekly price.')
        return cleaned


class EquipmentLocationForm(forms.ModelForm):
    """Public pickup location for equipment (never private residential addresses)."""

    class Meta:
        model = EquipmentLocation
        fields = (
            'state', 'district', 'city', 'locality', 'pin_code',
            'public_pickup_location', 'landmark', 'latitude', 'longitude',
        )
        widgets = {
            'public_pickup_location': forms.TextInput(
                attrs={'placeholder': 'e.g., Main Campus Gate, ECE Lab Block B, or TechHub Rental Counter'}
            ),
            'landmark': forms.TextInput(attrs={'placeholder': 'e.g., Near Central Library / Metro Gate 2'}),
            'latitude': forms.NumberInput(attrs={'step': '0.000001'}),
            'longitude': forms.NumberInput(attrs={'step': '0.000001'}),
        }

    def save(self, commit=True):
        loc = super().save(commit=False)
        if loc.latitude is None or loc.longitude is None:
            lat, lng = lookup_coordinates(loc.state, loc.district, loc.city, loc.locality, loc.pin_code)
            if lat is not None:
                loc.latitude = lat
                loc.longitude = lng
        if commit:
            loc.save()
        return loc


def validate_multiple_equipment_images(files):
    """Validate uploaded list of equipment photos."""
    if len(files) > 6:
        raise forms.ValidationError('You can upload up to 6 images at once.')
    for f in files:
        validate_uploaded_image(f)
    return files


class EquipmentReportForm(forms.ModelForm):
    class Meta:
        model = Report
        fields = ('reason', 'details')
        widgets = {
            'details': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Explain the issue clearly for our moderation team...'}),
        }


class OwnerInquiryForm(forms.ModelForm):
    """Form allowing a student to message an equipment owner."""

    class Meta:
        model = ContactMessage
        fields = ('name', 'email', 'phone', 'subject', 'message')
        widgets = {
            'message': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Ask about pickup timing, included cables/accessories, or compatibility...'}),
        }


class ContactUsForm(forms.ModelForm):
    """General platform contact form."""

    class Meta:
        model = ContactMessage
        fields = ('name', 'email', 'phone', 'subject', 'message')
        widgets = {
            'message': forms.Textarea(attrs={'rows': 4, 'placeholder': 'How can the EngineerRent team help you?'}),
        }


class CategoryForm(forms.ModelForm):
    class Meta:
        model = EngineeringCategory
        fields = ('name', 'department_code', 'icon', 'accent_color', 'description', 'display_order', 'is_active')
        widgets = {
            'description': forms.Textarea(attrs={'rows': 2}),
        }


class SubcategoryForm(forms.ModelForm):
    class Meta:
        model = EngineeringSubcategory
        fields = ('category', 'name', 'group_label', 'description', 'display_order', 'is_active')
        widgets = {
            'description': forms.Textarea(attrs={'rows': 2}),
        }
