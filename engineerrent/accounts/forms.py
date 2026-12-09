from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import UserCreationForm

from marketplace.location_data import lookup_coordinates

from .models import OwnerProfile, User, UserProfile
from .validators import validate_uploaded_image


class RegistrationForm(UserCreationForm):
    """Registration form for Students/Customers and Equipment Owners/Shops."""

    ACCOUNT_ROLE_CHOICES = [
        (User.ROLE_STUDENT, 'Student / Customer (Rent Equipment)'),
        (User.ROLE_OWNER, 'Equipment Owner / Shop / College Lab (List & Rent Out)'),
    ]

    role = forms.ChoiceField(
        choices=ACCOUNT_ROLE_CHOICES,
        initial=User.ROLE_STUDENT,
        widget=forms.RadioSelect(attrs={'class': 'role-radio-input'}),
    )
    first_name = forms.CharField(max_length=100, required=True)
    last_name = forms.CharField(max_length=100, required=False)
    email = forms.EmailField(required=True)
    phone = forms.CharField(max_length=20, required=False)

    # Optional role-specific fields captured seamlessly on registration
    college_name = forms.CharField(max_length=200, required=False, label='College / Institution')
    department = forms.CharField(max_length=120, required=False, label='Engineering Department')

    owner_type = forms.ChoiceField(
        choices=OwnerProfile.OWNER_TYPE_CHOICES,
        required=False,
        initial=OwnerProfile.TYPE_STUDENT_OWNER,
        label='Provider Type',
    )
    business_or_display_name = forms.CharField(
        max_length=180,
        required=False,
        label='Shop / Lab / Display Name',
    )
    public_pickup_location = forms.CharField(
        max_length=255,
        required=False,
        label='Public Pickup Point (Campus Gate / Shop Landmark)',
    )

    state = forms.CharField(max_length=100, required=False)
    district = forms.CharField(max_length=100, required=False)
    city = forms.CharField(max_length=100, required=False)
    locality = forms.CharField(max_length=120, required=False)
    pin_code = forms.CharField(max_length=12, required=False)

    class Meta:
        model = User
        fields = (
            'username', 'first_name', 'last_name', 'email', 'phone',
            'role', 'password1', 'password2',
        )

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email address already exists.')
        return email

    def clean(self):
        cleaned = super().clean()
        role = cleaned.get('role')
        if role == User.ROLE_OWNER:
            if not cleaned.get('business_or_display_name'):
                full = f"{cleaned.get('first_name', '')} {cleaned.get('last_name', '')}".strip()
                cleaned['business_or_display_name'] = full or cleaned.get('username', 'Equipment Provider')
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.role = self.cleaned_data['role']
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data.get('last_name', '')
        user.phone = self.cleaned_data.get('phone', '')

        if commit:
            user.save()
            state = self.cleaned_data.get('state', '')
            district = self.cleaned_data.get('district', '')
            city = self.cleaned_data.get('city', '')
            locality = self.cleaned_data.get('locality', '')
            pin_code = self.cleaned_data.get('pin_code', '')
            lat, lng = lookup_coordinates(state, district, city, locality, pin_code)

            UserProfile.objects.create(
                user=user,
                college_name=self.cleaned_data.get('college_name', ''),
                department=self.cleaned_data.get('department', ''),
                state=state,
                district=district,
                city=city,
                locality=locality,
                pin_code=pin_code,
                latitude=lat,
                longitude=lng,
            )

            if user.role == User.ROLE_OWNER:
                OwnerProfile.objects.create(
                    user=user,
                    owner_type=self.cleaned_data.get('owner_type') or OwnerProfile.TYPE_STUDENT_OWNER,
                    business_or_display_name=self.cleaned_data.get('business_or_display_name') or user.username,
                    college_or_institution=self.cleaned_data.get('college_name', ''),
                    public_contact_phone=user.phone,
                    public_pickup_location=self.cleaned_data.get('public_pickup_location', ''),
                    state=state,
                    district=district,
                    city=city,
                    locality=locality,
                    pin_code=pin_code,
                    latitude=lat,
                    longitude=lng,
                )
        return user


class LoginForm(forms.Form):
    """Login via username or email."""

    identifier = forms.CharField(
        max_length=150,
        label='Username or Email',
        widget=forms.TextInput(attrs={'placeholder': 'Enter username or email', 'autocomplete': 'username'}),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'placeholder': 'Enter password', 'autocomplete': 'current-password'}),
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user_cache = None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        identifier = (cleaned.get('identifier') or '').strip()
        password = cleaned.get('password')

        if identifier and password:
            username = identifier
            if '@' in identifier:
                matched = User.objects.filter(email__iexact=identifier).first()
                if matched:
                    username = matched.username

            user = authenticate(self.request, username=username, password=password)
            if user is None:
                raise forms.ValidationError('Invalid username/email or password.')
            if not user.is_active:
                raise forms.ValidationError('This account is inactive.')
            if user.is_suspended:
                reason = user.suspension_reason or 'Account suspended by administrator.'
                raise forms.ValidationError(f'Account suspended: {reason}')
            self.user_cache = user
        return cleaned

    def get_user(self):
        return self.user_cache


class UserAccountUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email', 'phone')

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('This email is already used by another account.')
        return email


class UserProfileForm(forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = (
            'college_name', 'department', 'student_id_number', 'year_of_study',
            'bio', 'avatar', 'state', 'district', 'city', 'locality', 'pin_code',
        )
        widgets = {
            'bio': forms.Textarea(attrs={'rows': 3}),
        }

    def clean_avatar(self):
        avatar = self.cleaned_data.get('avatar')
        if avatar and hasattr(avatar, 'read'):
            validate_uploaded_image(avatar)
        return avatar

    def save(self, commit=True):
        profile = super().save(commit=False)
        lat, lng = lookup_coordinates(
            profile.state, profile.district, profile.city, profile.locality, profile.pin_code
        )
        if lat is not None:
            profile.latitude = lat
            profile.longitude = lng
        if commit:
            profile.save()
        return profile


class OwnerProfileForm(forms.ModelForm):
    class Meta:
        model = OwnerProfile
        fields = (
            'owner_type', 'business_or_display_name', 'college_or_institution',
            'description', 'public_contact_phone', 'public_pickup_location',
            'state', 'district', 'city', 'locality', 'pin_code',
            'latitude', 'longitude',
        )
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'latitude': forms.NumberInput(attrs={'step': '0.000001'}),
            'longitude': forms.NumberInput(attrs={'step': '0.000001'}),
        }

    def save(self, commit=True):
        profile = super().save(commit=False)
        if profile.latitude is None or profile.longitude is None:
            lat, lng = lookup_coordinates(
                profile.state, profile.district, profile.city, profile.locality, profile.pin_code
            )
            if lat is not None:
                profile.latitude = lat
                profile.longitude = lng
        if commit:
            profile.save()
        return profile
