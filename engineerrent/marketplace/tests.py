from decimal import Decimal
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from accounts.models import OwnerProfile, User, UserProfile
from notifications.models import ContactMessage

from .models import (
    EngineeringCategory,
    EngineeringSubcategory,
    Equipment,
    EquipmentImage,
    EquipmentLocation,
    Favourite,
    RentalPricing,
    Report,
)


def make_test_png(name='test.png'):
    buf = BytesIO()
    Image.new('RGB', (120, 80), '#1d4ed8').save(buf, format='PNG')
    buf.seek(0)
    return SimpleUploadedFile(name, buf.read(), content_type='image/png')


class MarketplaceTests(TestCase):
    def setUp(self):
        self.cat_ece = EngineeringCategory.objects.create(
            name='Electronics & Electrical Engineering',
            department_code='ECE',
            slug='ece',
        )
        self.sub_osc = EngineeringSubcategory.objects.create(
            category=self.cat_ece,
            name='Oscilloscopes',
            slug='ece-oscilloscopes',
        )
        self.owner = User.objects.create_user(
            username='owner1', email='owner1@ex.com', password='StrongPass@2026', role=User.ROLE_OWNER
        )
        OwnerProfile.objects.create(
            user=self.owner, business_or_display_name='Spark Lab', city='Bengaluru', state='Karnataka'
        )
        self.other_owner = User.objects.create_user(
            username='owner2', email='owner2@ex.com', password='StrongPass@2026', role=User.ROLE_OWNER
        )
        OwnerProfile.objects.create(
            user=self.other_owner, business_or_display_name='Other Lab', city='Pune', state='Maharashtra'
        )
        self.student = User.objects.create_user(
            username='student1', email='student1@ex.com', password='StrongPass@2026', role=User.ROLE_STUDENT
        )
        UserProfile.objects.create(user=self.student, city='Bengaluru', state='Karnataka')
        self.admin_user = User.objects.create_user(
            username='admin1', email='admin1@ex.com', password='StrongPass@2026',
            role=User.ROLE_ADMIN, is_staff=True, is_superuser=True,
        )

        self.eq = Equipment.objects.create(
            owner=self.owner,
            category=self.cat_ece,
            subcategory=self.sub_osc,
            name='Tektronix TBS1052B Oscilloscope',
            brand='Tektronix',
            model_number='TBS1052B',
            description='Dual channel oscilloscope.',
            condition=Equipment.CONDITION_GOOD,
            quantity_total=2,
            quantity_available=2,
            approval_status=Equipment.APPROVAL_APPROVED,
        )
        RentalPricing.objects.create(
            equipment=self.eq,
            daily_price=Decimal('250.00'),
            weekly_price=Decimal('1400.00'),
            monthly_price=Decimal('4500.00'),
            security_deposit=Decimal('2000.00'),
        )
        EquipmentLocation.objects.create(
            equipment=self.eq,
            state='Karnataka',
            district='Bengaluru Urban',
            city='Bengaluru',
            locality='Koramangala',
            pin_code='560034',
            public_pickup_location='Koramangala Campus Gate',
            latitude=Decimal('12.935200'),
            longitude=Decimal('77.624500'),
        )
        EquipmentImage.objects.create(equipment=self.eq, image=make_test_png(), is_primary=True)

    def test_public_pages_render_200(self):
        urls = [
            reverse('marketplace:home'),
            reverse('marketplace:marketplace_list'),
            reverse('marketplace:category_list'),
            reverse('marketplace:category_detail', kwargs={'slug': self.cat_ece.slug}),
            reverse('marketplace:nearby_equipment'),
            reverse('marketplace:equipment_detail', kwargs={'slug': self.eq.slug}),
            reverse('accounts:owner_public_profile', kwargs={'username': self.owner.username}),
            reverse('marketplace:about'),
            reverse('marketplace:contact'),
            reverse('marketplace:how_it_works'),
            reverse('marketplace:terms'),
            reverse('marketplace:privacy'),
            reverse('accounts:login'),
            reverse('accounts:register'),
        ]
        for url in urls:
            res = self.client.get(url)
            self.assertEqual(res.status_code, 200, f'Failed on {url}')

    def test_404_custom_page(self):
        res = self.client.get('/nonexistent-page-xyz/')
        self.assertEqual(res.status_code, 404)

    def test_search_and_distance_filter(self):
        res = self.client.get(reverse('marketplace:marketplace_list'), {'q': 'Tektronix', 'city': 'Bengaluru'})
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Tektronix TBS1052B')

        # Nearby distance filter around Koramangala (0 km away)
        res_near = self.client.get(reverse('marketplace:nearby_equipment'), {
            'lat': '12.9352', 'lng': '77.6245', 'distance': '5', 'sort': 'nearest'
        })
        self.assertContains(res_near, 'Tektronix TBS1052B')

        # Far away radius excludes item
        res_far = self.client.get(reverse('marketplace:nearby_equipment'), {
            'lat': '28.6139', 'lng': '77.2090', 'distance': '10', 'sort': 'nearest'
        })
        self.assertNotContains(res_far, 'Tektronix TBS1052B')

    def test_owner_can_add_equipment_and_cannot_edit_others(self):
        self.client.force_login(self.owner)
        res = self.client.post(reverse('marketplace:add_equipment'), {
            'category': self.cat_ece.id,
            'subcategory': self.sub_osc.id,
            'name': 'Fluke 87V Digital Multimeter',
            'product_type': 'Multimeter',
            'brand': 'Fluke',
            'model_number': '87V',
            'condition': Equipment.CONDITION_LIKE_NEW,
            'quantity_total': 1,
            'availability_status': Equipment.STATUS_AVAILABLE,
            'description': 'Industrial true-RMS multimeter.',
            'specifications': 'CAT IV 600V',
            'pricing-daily_price': '120.00',
            'pricing-weekly_price': '650.00',
            'pricing-monthly_price': '2000.00',
            'pricing-security_deposit': '1000.00',
            'pricing-minimum_rental_days': '1',
            'pricing-late_fee_per_day': '20.00',
            'loc-state': 'Karnataka',
            'loc-district': 'Bengaluru Urban',
            'loc-city': 'Bengaluru',
            'loc-locality': 'Indiranagar',
            'loc-pin_code': '560038',
            'loc-public_pickup_location': 'Indiranagar Metro Gate',
            'images': [make_test_png('fluke.png')],
        })
        self.assertRedirects(res, reverse('marketplace:manage_listings'), fetch_redirect_response=False)
        created_eq = Equipment.objects.get(name='Fluke 87V Digital Multimeter')
        self.assertEqual(created_eq.approval_status, Equipment.APPROVAL_PENDING)

        # Other owner cannot edit owner1's equipment
        self.client.force_login(self.other_owner)
        forbidden = self.client.get(reverse('marketplace:edit_equipment', kwargs={'pk': self.eq.pk}))
        self.assertEqual(forbidden.status_code, 403)

    def test_add_equipment_rejects_invalid_image_extension(self):
        self.client.force_login(self.owner)
        bad_file = SimpleUploadedFile('script.txt', b'hello world', content_type='text/plain')
        res = self.client.post(reverse('marketplace:add_equipment'), {
            'category': self.cat_ece.id,
            'subcategory': self.sub_osc.id,
            'name': 'Bad Upload Test',
            'condition': Equipment.CONDITION_GOOD,
            'quantity_total': 1,
            'availability_status': Equipment.STATUS_AVAILABLE,
            'description': 'Test description',
            'pricing-daily_price': '100.00',
            'pricing-security_deposit': '200.00',
            'pricing-minimum_rental_days': '1',
            'pricing-late_fee_per_day': '0.00',
            'loc-state': 'Karnataka',
            'loc-district': 'Bengaluru Urban',
            'loc-city': 'Bengaluru',
            'loc-locality': 'Koramangala',
            'loc-pin_code': '560034',
            'loc-public_pickup_location': 'Gate 1',
            'images': [bad_file],
        })
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Unsupported image format')

    def test_student_favourite_inquiry_and_report(self):
        self.client.force_login(self.student)
        fav_res = self.client.post(
            reverse('marketplace:toggle_favourite', kwargs={'pk': self.eq.pk}),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(fav_res.status_code, 200)
        self.assertTrue(Favourite.objects.filter(user=self.student, equipment=self.eq).exists())

        inq_res = self.client.post(reverse('marketplace:equipment_detail', kwargs={'slug': self.eq.slug}), {
            'form_type': 'owner_inquiry',
            'name': 'Student One',
            'email': 'student1@ex.com',
            'subject': 'Probe availability',
            'message': 'Are 2 probes included?',
        })
        self.assertEqual(inq_res.status_code, 302)
        self.assertTrue(ContactMessage.objects.filter(equipment=self.eq, recipient=self.owner).exists())

        rep_res = self.client.post(reverse('marketplace:report_equipment', kwargs={'pk': self.eq.pk}), {
            'reason': Report.REASON_INACCURATE,
            'details': 'Model number typo check.',
        })
        self.assertEqual(rep_res.status_code, 302)
        self.assertTrue(Report.objects.filter(equipment=self.eq, reporter=self.student).exists())

    def test_admin_moderation_and_category_creation(self):
        pending_eq = Equipment.objects.create(
            owner=self.owner,
            category=self.cat_ece,
            name='Pending Bench PSU',
            description='30V 5A PSU',
            quantity_total=1,
            quantity_available=1,
            approval_status=Equipment.APPROVAL_PENDING,
        )
        RentalPricing.objects.create(equipment=pending_eq, daily_price=Decimal('90.00'))
        EquipmentLocation.objects.create(
            equipment=pending_eq, state='Karnataka', district='Bengaluru Urban',
            city='Bengaluru', locality='Koramangala', pin_code='560034',
            public_pickup_location='Gate 1',
        )

        # Student denied admin dashboard
        self.client.force_login(self.student)
        denied = self.client.get(reverse('dashboard:admin_dashboard'))
        self.assertEqual(denied.status_code, 302)

        # Admin approves equipment & adds new category
        self.client.force_login(self.admin_user)
        adm_page = self.client.get(reverse('dashboard:admin_dashboard'))
        self.assertEqual(adm_page.status_code, 200)

        self.client.post(reverse('dashboard:admin_moderate_equipment', kwargs={'pk': pending_eq.pk}), {
            'action': 'approve',
        })
        pending_eq.refresh_from_db()
        self.assertEqual(pending_eq.approval_status, Equipment.APPROVAL_APPROVED)

        self.client.post(reverse('dashboard:admin_add_category'), {
            'name': 'Robotics & Mechatronics',
            'department_code': 'ROBO',
            'icon': 'cog',
            'accent_color': '#1d4ed8',
            'description': 'Robotic arms and LiDAR sensors.',
            'display_order': 6,
            'is_active': True,
        })
        self.assertTrue(EngineeringCategory.objects.filter(name='Robotics & Mechatronics').exists())
