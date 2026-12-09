from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from .models import OwnerProfile, User, UserProfile


class AccountsTests(TestCase):
    def test_student_registration_and_login_by_email(self):
        res = self.client.post(reverse('accounts:register'), {
            'role': User.ROLE_STUDENT,
            'username': 'student_ravi',
            'first_name': 'Ravi',
            'last_name': 'Verma',
            'email': 'ravi@college.edu',
            'phone': '9876543210',
            'college_name': 'NIT Demo',
            'department': 'ECE',
            'state': 'Karnataka',
            'district': 'Bengaluru Urban',
            'city': 'Bengaluru',
            'locality': 'Koramangala',
            'pin_code': '560034',
            'password1': 'StrongPass@2026',
            'password2': 'StrongPass@2026',
        })
        self.assertRedirects(res, reverse('dashboard:redirect_dashboard'), fetch_redirect_response=False)
        user = User.objects.get(username='student_ravi')
        self.assertTrue(user.is_student)
        self.assertTrue(UserProfile.objects.filter(user=user).exists())
        self.assertIsNotNone(user.user_profile.latitude)

        self.client.post(reverse('accounts:logout'))
        login_res = self.client.post(reverse('accounts:login'), {
            'identifier': 'ravi@college.edu',
            'password': 'StrongPass@2026',
        })
        self.assertRedirects(login_res, reverse('dashboard:redirect_dashboard'), fetch_redirect_response=False)

    def test_owner_registration_creates_owner_profile(self):
        res = self.client.post(reverse('accounts:register'), {
            'role': User.ROLE_OWNER,
            'username': 'shop_owner1',
            'first_name': 'Meera',
            'last_name': 'Nair',
            'email': 'meera@lab.edu',
            'owner_type': OwnerProfile.TYPE_RENTAL_SHOP,
            'business_or_display_name': 'Meera Robotics Lab',
            'public_pickup_location': 'Campus Gate 1',
            'city': 'Pune',
            'state': 'Maharashtra',
            'pin_code': '411005',
            'password1': 'StrongPass@2026',
            'password2': 'StrongPass@2026',
        })
        self.assertRedirects(res, reverse('dashboard:redirect_dashboard'), fetch_redirect_response=False)
        user = User.objects.get(username='shop_owner1')
        self.assertTrue(user.is_owner)
        self.assertEqual(user.owner_profile.business_or_display_name, 'Meera Robotics Lab')

    def test_suspended_user_cannot_login_or_stay_logged_in(self):
        user = User.objects.create_user(
            username='baduser',
            email='bad@example.com',
            password='StrongPass@2026',
            is_suspended=True,
            suspension_reason='Fraudulent listing',
        )
        res = self.client.post(reverse('accounts:login'), {
            'identifier': 'baduser',
            'password': 'StrongPass@2026',
        })
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Account suspended')
        self.assertNotIn('_auth_user_id', self.client.session)

        # Even if suspended mid-session, middleware logs out
        user.is_suspended = False
        user.save()
        self.client.force_login(user)
        user.is_suspended = True
        user.save()
        mid_res = self.client.get(reverse('marketplace:home'))
        self.assertRedirects(mid_res, reverse('accounts:login'), fetch_redirect_response=False)

    def test_avatar_rejects_non_image_file(self):
        user = User.objects.create_user(username='s1', email='s1@ex.com', password='StrongPass@2026')
        UserProfile.objects.create(user=user)
        self.client.force_login(user)
        bad_file = SimpleUploadedFile('malware.png', b'not-an-image', content_type='image/png')
        res = self.client.post(reverse('accounts:profile'), {
            'action': 'update_profile',
            'first_name': 'S1',
            'last_name': '',
            'email': 's1@ex.com',
            'avatar': bad_file,
        })
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Upload a valid image')
