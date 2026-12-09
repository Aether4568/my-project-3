from django import forms
from django.utils import timezone

from .models import RentalBooking, Review


class RentalBookingForm(forms.ModelForm):
    """Form for students/customers to request an equipment rental."""

    class Meta:
        model = RentalBooking
        fields = (
            'start_date', 'end_date', 'quantity',
            'payment_method', 'project_purpose', 'pickup_notes',
        )
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
            'quantity': forms.NumberInput(attrs={'min': 1}),
            'project_purpose': forms.TextInput(
                attrs={'placeholder': 'e.g., Final year IoT prototype, Robotics workshop, Lab mini-project'}
            ),
            'pickup_notes': forms.Textarea(
                attrs={'rows': 2, 'placeholder': 'Preferred pickup time window or questions for the owner...'}
            ),
        }

    def __init__(self, *args, equipment=None, **kwargs):
        self.equipment = equipment
        super().__init__(*args, **kwargs)
        if equipment:
            self.fields['quantity'].widget.attrs['max'] = equipment.quantity_total
        today_iso = timezone.localdate().isoformat()
        self.fields['start_date'].widget.attrs['min'] = today_iso
        self.fields['end_date'].widget.attrs['min'] = today_iso

    def clean(self):
        cleaned = super().clean()
        start_date = cleaned.get('start_date')
        end_date = cleaned.get('end_date')
        quantity = cleaned.get('quantity') or 1
        today = timezone.localdate()

        if start_date and start_date < today:
            self.add_error('start_date', 'Rental start date cannot be in the past.')
        if start_date and end_date:
            if end_date < start_date:
                self.add_error('end_date', 'Return date must be on or after the start date.')
            elif self.equipment and hasattr(self.equipment, 'pricing'):
                days = (end_date - start_date).days + 1
                min_days = self.equipment.pricing.minimum_rental_days
                if days < min_days:
                    self.add_error(
                        'end_date',
                        f"Minimum rental duration for this equipment is {min_days} day(s).",
                    )
        if self.equipment and quantity > self.equipment.quantity_total:
            self.add_error(
                'quantity',
                f"Only {self.equipment.quantity_total} unit(s) exist in this listing.",
            )
        return cleaned


class ReviewForm(forms.ModelForm):
    """Rating and review form for completed rentals."""

    RATING_CHOICES = [
        (5, '5 - Excellent'),
        (4, '4 - Very Good'),
        (3, '3 - Good'),
        (2, '2 - Fair'),
        (1, '1 - Poor'),
    ]

    rating = forms.TypedChoiceField(
        choices=RATING_CHOICES,
        coerce=int,
        widget=forms.Select(),
    )

    class Meta:
        model = Review
        fields = ('rating', 'title', 'comment')
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'Summarize your rental experience'}),
            'comment': forms.Textarea(
                attrs={'rows': 4, 'placeholder': 'Comment on equipment accuracy, condition, and handover experience...'}
            ),
        }
