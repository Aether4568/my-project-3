from decimal import Decimal
from io import BytesIO

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils.text import slugify
from PIL import Image, ImageDraw, ImageFont

from accounts.models import OwnerProfile, User, UserProfile
from marketplace.models import (
    EngineeringCategory,
    EngineeringSubcategory,
    Equipment,
    EquipmentImage,
    EquipmentLocation,
    RentalPricing,
)


CATEGORIES_DATA = [
    {
        'name': 'Electronics & Electrical Engineering',
        'department_code': 'ECE/EEE',
        'icon': 'cpu',
        'accent_color': '#1d4ed8',
        'display_order': 1,
        'description': 'Components, Arduino/Raspberry Pi development boards, sensors, oscilloscopes, power supplies, motors, and soldering gear.',
        'groups': {
            'Components': [
                'Resistors', 'Capacitors', 'Inductors', 'Diodes', 'Zener diodes',
                'Transistors', 'MOSFETs', 'LEDs', 'ICs (Integrated Circuits)',
                'Logic gates ICs', 'Op-amp ICs', 'Voltage regulators', 'Relays',
                'Connectors', 'Jumper wires', 'Breadboards', 'PCBs',
            ],
            'Development Boards': [
                'Arduino Uno', 'Arduino Mega', 'ESP32', 'ESP8266',
                'Raspberry Pi', 'NodeMCU', 'STM32 development boards',
            ],
            'Sensors': [
                'Ultrasonic sensors', 'IR sensors', 'Temperature sensors',
                'Humidity sensors', 'Gas sensors', 'PIR motion sensors',
                'LDR sensors', 'Pressure sensors', 'Accelerometers',
                'Gyroscope modules', 'Soil moisture sensors',
            ],
            'Electrical Equipment': [
                'DC motors', 'AC motors', 'Servo motors', 'Stepper motors',
                'Transformers', 'Power supplies', 'Batteries', 'Multimeters',
                'Oscilloscopes', 'Function generators', 'Soldering irons',
                'Digital clamp meters',
            ],
        },
    },
    {
        'name': 'Computer Engineering',
        'department_code': 'CSE/IT',
        'icon': 'terminal',
        'accent_color': '#0369a1',
        'display_order': 2,
        'description': 'Raspberry Pi kits, microcontroller kits, networking toolkits, routers, switches, peripherals, and embedded kits.',
        'groups': {
            'Hardware & Kits': [
                'Raspberry Pi kits', 'Microcontroller kits', 'Networking toolkits',
                'Ethernet crimping tools', 'Network switches', 'Routers',
                'Computer peripherals', 'SSDs and RAM modules',
                'Testing equipment', 'Embedded systems development kits',
            ],
        },
    },
    {
        'name': 'Mechanical Engineering',
        'department_code': 'MECH',
        'icon': 'cog',
        'accent_color': '#b45309',
        'display_order': 3,
        'description': 'Vernier calipers, micrometers, torque wrenches, tachometers, drilling machines, hydraulic kits, and 3D printers.',
        'groups': {
            'Tools & Machines': [
                'Vernier calipers', 'Micrometers', 'Tachometers', 'Torque wrenches',
                'Drilling machines', 'Hand tools', 'Gear models',
                'Hydraulic and pneumatic kits', 'Mechanical testing equipment', '3D printers',
            ],
        },
    },
    {
        'name': 'Civil Engineering',
        'department_code': 'CIVIL',
        'icon': 'compass',
        'accent_color': '#047857',
        'display_order': 4,
        'description': 'Total stations, auto levels, dumpy levels, theodolites, concrete & soil testing kits, surveying tripods, and safety gear.',
        'groups': {
            'Surveying & Testing': [
                'Measuring tapes', 'Auto levels', 'Dumpy levels', 'Theodolites',
                'Total stations', 'Laser distance meters', 'Surveying tripods',
                'Measuring wheels', 'Vernier calipers (Civil)', 'Concrete testing equipment',
                'Slump test equipment', 'Rebound hammers', 'Soil testing kits',
                'Sieve analysis equipment', 'Drawing boards (Civil)', 'T-squares',
                'Set squares (Civil)', 'Engineering scales', 'Drafting instruments',
                'Safety equipment',
            ],
        },
    },
    {
        'name': 'Drawing & Project Tools',
        'department_code': 'DRAW/PROJ',
        'icon': 'pen',
        'accent_color': '#4338ca',
        'display_order': 5,
        'description': 'Mini-drafters, engineering drawing kits, compass sets, cutting tools, and mini-project toolkits.',
        'groups': {
            'Drafting & Mini Projects': [
                'Engineering drawing kits', 'Drafter machines', 'Drawing boards',
                'Compass sets', 'Scales', 'Protractors', 'Set squares',
                'Cutting tools', 'Project toolkits', 'Mini project kits',
            ],
        },
    },
]


def _generate_demo_image(title, subtitle, accent_hex='#1d4ed8'):
    """Generate a crisp studio-style demonstration product card image using Pillow."""
    w, h = 800, 500
    img = Image.new('RGB', (w, h), '#f1f5f9')
    draw = ImageDraw.Draw(img)

    # Subtle grid and clean card border
    for x in range(0, w, 40):
        draw.line([(x, 0), (x, h)], fill='#e2e8f0', width=1)
    for y in range(0, h, 40):
        draw.line([(0, y), (w, y)], fill='#e2e8f0', width=1)

    draw.rounded_rectangle([40, 40, w - 40, h - 40], radius=20, fill='#ffffff', outline='#cbd5e1', width=3)
    draw.rounded_rectangle([65, 65, 295, 102], radius=8, fill=accent_hex)

    font_lg = ImageFont.load_default()
    draw.text((80, 76), 'DEMO HARDWARE PHOTO', fill='#ffffff', font=font_lg)
    draw.text((80, 175), title[:46], fill='#0f172a', font=font_lg)
    draw.text((80, 215), subtitle[:62], fill='#475569', font=font_lg)

    # Stylized hardware schematic box
    draw.rounded_rectangle([80, 270, w - 80, 415], radius=12, fill='#eff6ff', outline=accent_hex, width=2)
    draw.ellipse([120, 305, 195, 380], fill=accent_hex)
    draw.rectangle([230, 315, 520, 335], fill='#94a3b8')
    draw.rectangle([230, 355, 430, 372], fill='#cbd5e1')
    draw.rounded_rectangle([580, 305, 680, 380], radius=8, fill='#0f172a')

    buf = BytesIO()
    img.save(buf, format='PNG')
    return ContentFile(buf.getvalue(), name=f"{slugify(title)[:40]}.png")


class Command(BaseCommand):
    help = 'Seed EngineerRent categories, subcategories, and optional clearly-marked demonstration data.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--with-demo',
            action='store_true',
            help='Also create demonstration owner/student accounts and clearly-marked demo listings.',
        )

    def handle(self, *args, **options):
        cat_count = 0
        sub_count = 0

        for cat_data in CATEGORIES_DATA:
            cat, created = EngineeringCategory.objects.get_or_create(
                name=cat_data['name'],
                defaults={
                    'slug': slugify(cat_data['name']),
                    'department_code': cat_data['department_code'],
                    'icon': cat_data['icon'],
                    'accent_color': cat_data['accent_color'],
                    'description': cat_data['description'],
                    'display_order': cat_data['display_order'],
                    'is_active': True,
                },
            )
            if created:
                cat_count += 1

            order = 1
            for group_label, names in cat_data['groups'].items():
                for sub_name in names:
                    sub_slug = slugify(f"{cat.department_code}-{sub_name}")[:175]
                    _, sub_created = EngineeringSubcategory.objects.get_or_create(
                        category=cat,
                        name=sub_name,
                        defaults={
                            'slug': sub_slug,
                            'group_label': group_label,
                            'display_order': order,
                            'is_active': True,
                        },
                    )
                    if sub_created:
                        sub_count += 1
                    order += 1

        self.stdout.write(self.style.SUCCESS(
            f'Seeded categories: +{cat_count} new, subcategories: +{sub_count} new.'
        ))

        if not options['with_demo']:
            return

        # Create demo owners & student (password: DemoPass@123)
        demo_shop, _ = User.objects.get_or_create(
            username='demo_techhub_blr',
            defaults={
                'email': 'techhub.demo@engineerrent.local',
                'first_name': 'TechHub',
                'last_name': 'Rentals',
                'role': User.ROLE_OWNER,
                'phone': '9800000001',
            },
        )
        if not demo_shop.has_usable_password():
            demo_shop.set_password('DemoPass@123')
            demo_shop.save()
        UserProfile.objects.get_or_create(user=demo_shop, defaults={'city': 'Bengaluru', 'state': 'Karnataka'})
        OwnerProfile.objects.get_or_create(
            user=demo_shop,
            defaults={
                'owner_type': OwnerProfile.TYPE_RENTAL_SHOP,
                'business_or_display_name': 'TechHub Engineering Rentals (Demo)',
                'description': 'Demonstration rental shop near Koramangala offering calibrated test gear & dev kits.',
                'public_pickup_location': 'Koramangala 4th Block Main Gate Counter',
                'state': 'Karnataka',
                'district': 'Bengaluru Urban',
                'city': 'Bengaluru',
                'locality': 'Koramangala',
                'pin_code': '560034',
                'latitude': Decimal('12.935200'),
                'longitude': Decimal('77.624500'),
                'is_verified': True,
            },
        )

        demo_lab, _ = User.objects.get_or_create(
            username='demo_coep_lab',
            defaults={
                'email': 'coep.lab.demo@engineerrent.local',
                'first_name': 'Campus',
                'last_name': 'MakersLab',
                'role': User.ROLE_OWNER,
                'phone': '9800000002',
            },
        )
        if not demo_lab.has_usable_password():
            demo_lab.set_password('DemoPass@123')
            demo_lab.save()
        UserProfile.objects.get_or_create(user=demo_lab, defaults={'city': 'Pune', 'state': 'Maharashtra'})
        OwnerProfile.objects.get_or_create(
            user=demo_lab,
            defaults={
                'owner_type': OwnerProfile.TYPE_COLLEGE_LAB,
                'business_or_display_name': 'Shivajinagar Campus MakersLab (Demo)',
                'college_or_institution': 'Pune Engineering Hub',
                'description': 'Demonstration college workshop sharing surveying and mechanical tools with students.',
                'public_pickup_location': 'Engineering Block Main Reception Desk',
                'state': 'Maharashtra',
                'district': 'Pune',
                'city': 'Pune',
                'locality': 'Shivajinagar (COEP Tech Area)',
                'pin_code': '411005',
                'latitude': Decimal('18.530800'),
                'longitude': Decimal('73.847500'),
                'is_verified': True,
            },
        )

        demo_student, _ = User.objects.get_or_create(
            username='demo_student',
            defaults={
                'email': 'student.demo@engineerrent.local',
                'first_name': 'Aarav',
                'last_name': 'Sharma',
                'role': User.ROLE_STUDENT,
                'phone': '9800000003',
            },
        )
        if not demo_student.has_usable_password():
            demo_student.set_password('DemoPass@123')
            demo_student.save()
        UserProfile.objects.get_or_create(
            user=demo_student,
            defaults={
                'college_name': 'Demo Institute of Technology',
                'department': 'Electronics & Communication',
                'state': 'Karnataka',
                'district': 'Bengaluru Urban',
                'city': 'Bengaluru',
                'locality': 'Koramangala',
                'pin_code': '560034',
                'latitude': Decimal('12.935200'),
                'longitude': Decimal('77.624500'),
            },
        )

        demo_listings = [
            {
                'owner': demo_shop,
                'category': 'Electronics & Electrical Engineering',
                'subcategory': 'Oscilloscopes',
                'name': 'Rigol DS1054Z 4-Channel Digital Oscilloscope',
                'product_type': 'Digital Storage Oscilloscope',
                'brand': 'Rigol',
                'model_number': 'DS1054Z',
                'condition': Equipment.CONDITION_LIKE_NEW,
                'qty': 2,
                'daily': '280.00',
                'weekly': '1500.00',
                'monthly': '4800.00',
                'deposit': '2500.00',
                'specs': '50 MHz bandwidth, 4 analog channels, 1 GSa/s sampling rate, includes 4× 150 MHz probes.',
                'desc': '[Demonstration Listing] Calibrated 4-channel digital oscilloscope ideal for embedded debugging, power electronics labs, and signal analysis.',
                'loc': ('Karnataka', 'Bengaluru Urban', 'Bengaluru', 'Koramangala', '560034', 'Koramangala 4th Block Main Gate Counter', '12.935200', '77.624500'),
            },
            {
                'owner': demo_shop,
                'category': 'Electronics & Electrical Engineering',
                'subcategory': 'Arduino Uno',
                'name': 'Arduino Uno R3 + 37-in-1 Sensor Project Kit',
                'product_type': 'Microcontroller Starter Kit',
                'brand': 'Arduino',
                'model_number': 'A000066-KIT',
                'condition': Equipment.CONDITION_GOOD,
                'qty': 5,
                'daily': '60.00',
                'weekly': '320.00',
                'monthly': '950.00',
                'deposit': '500.00',
                'specs': 'Arduino Uno R3 ATmega328P, 830-point breadboard, jumper bundle, ultrasonic, DHT11, IR, servo & relay.',
                'desc': '[Demonstration Listing] Complete IoT and embedded mini-project starter kit ready for hackathons and lab coursework.',
                'loc': ('Karnataka', 'Bengaluru Urban', 'Bengaluru', 'Koramangala', '560034', 'Koramangala 4th Block Main Gate Counter', '12.935200', '77.624500'),
            },
            {
                'owner': demo_shop,
                'category': 'Computer Engineering',
                'subcategory': 'Raspberry Pi kits',
                'name': 'Raspberry Pi 4 Model B (8GB) Complete Developer Kit',
                'product_type': 'Single Board Computer Kit',
                'brand': 'Raspberry Pi',
                'model_number': 'RPI4-8GB',
                'condition': Equipment.CONDITION_LIKE_NEW,
                'qty': 3,
                'daily': '140.00',
                'weekly': '750.00',
                'monthly': '2400.00',
                'deposit': '1500.00',
                'specs': '8GB LPDDR4 RAM, 64GB MicroSD card, USB-C official PSU, Micro-HDMI cable, aluminum heatsink case.',
                'desc': '[Demonstration Listing] High-memory Raspberry Pi 4 kit suited for edge AI, OpenCV vision, and Linux server prototypes.',
                'loc': ('Karnataka', 'Bengaluru Urban', 'Bengaluru', 'Indiranagar', '560038', 'Indiranagar Metro Station East Gate', '12.978400', '77.640800'),
            },
            {
                'owner': demo_lab,
                'category': 'Mechanical Engineering',
                'subcategory': '3D printers',
                'name': 'Creality Ender-3 V2 Neo Desktop 3D Printer',
                'product_type': 'FDM 3D Printer',
                'brand': 'Creality',
                'model_number': 'Ender-3 V2 Neo',
                'condition': Equipment.CONDITION_GOOD,
                'qty': 2,
                'daily': '350.00',
                'weekly': '1900.00',
                'monthly': '6000.00',
                'deposit': '3000.00',
                'specs': '220x220x250 mm build volume, CR Touch auto-leveling, PEI magnetic bed, PLA compatible.',
                'desc': '[Demonstration Listing] Reliable FDM 3D printer for rapid mechanical enclosures, drone frames, and robotics gears.',
                'loc': ('Maharashtra', 'Pune', 'Pune', 'Shivajinagar (COEP Tech Area)', '411005', 'Engineering Block Main Reception Desk', '18.530800', '73.847500'),
            },
            {
                'owner': demo_lab,
                'category': 'Civil Engineering',
                'subcategory': 'Auto levels',
                'name': 'Bosch GOL 26D Optical Auto Level + Surveying Tripod',
                'product_type': 'Optical Surveying Level',
                'brand': 'Bosch',
                'model_number': 'GOL 26D',
                'condition': Equipment.CONDITION_LIKE_NEW,
                'qty': 2,
                'daily': '260.00',
                'weekly': '1400.00',
                'monthly': '4200.00',
                'deposit': '2500.00',
                'specs': '26x magnification, 100 m working range, aluminum tripod and 5 m leveling staff included.',
                'desc': '[Demonstration Listing] Field-ready optical auto level package for civil surveying camps and site elevation checks.',
                'loc': ('Maharashtra', 'Pune', 'Pune', 'Shivajinagar (COEP Tech Area)', '411005', 'Engineering Block Main Reception Desk', '18.530800', '73.847500'),
            },
            {
                'owner': demo_lab,
                'category': 'Drawing & Project Tools',
                'subcategory': 'Drafter machines',
                'name': 'Omega Mini-Drafter & A2 Engineering Drawing Kit',
                'product_type': 'Engineering Drafting Kit',
                'brand': 'Omega',
                'model_number': 'MD-A2-PRO',
                'condition': Equipment.CONDITION_GOOD,
                'qty': 6,
                'daily': '45.00',
                'weekly': '220.00',
                'monthly': '650.00',
                'deposit': '400.00',
                'specs': 'Precision parallel bar mini-drafter, A2 drawing board, engineering scale set, compass & divider.',
                'desc': '[Demonstration Listing] Complete first-year engineering graphics and machine drawing kit.',
                'loc': ('Maharashtra', 'Pune', 'Pune', 'Kothrud', '411038', 'Kothrud Campus Gate Book Stall', '18.507400', '73.807700'),
            },
        ]

        created_eq = 0
        for item in demo_listings:
            cat = EngineeringCategory.objects.get(name=item['category'])
            sub = EngineeringSubcategory.objects.filter(category=cat, name=item['subcategory']).first()
            slug = slugify(item['name'])
            if Equipment.objects.filter(slug=slug).exists():
                continue

            eq = Equipment.objects.create(
                owner=item['owner'],
                category=cat,
                subcategory=sub,
                name=item['name'],
                slug=slug,
                product_type=item['product_type'],
                brand=item['brand'],
                model_number=item['model_number'],
                description=item['desc'],
                specifications=item['specs'],
                condition=item['condition'],
                quantity_total=item['qty'],
                quantity_available=item['qty'],
                availability_status=Equipment.STATUS_AVAILABLE,
                approval_status=Equipment.APPROVAL_APPROVED,
                is_demo_data=True,
            )
            RentalPricing.objects.create(
                equipment=eq,
                daily_price=Decimal(item['daily']),
                weekly_price=Decimal(item['weekly']),
                monthly_price=Decimal(item['monthly']),
                security_deposit=Decimal(item['deposit']),
                minimum_rental_days=1,
            )
            st, dist, ct, loc_name, pin, pickup, lat, lng = item['loc']
            EquipmentLocation.objects.create(
                equipment=eq,
                state=st,
                district=dist,
                city=ct,
                locality=loc_name,
                pin_code=pin,
                public_pickup_location=pickup,
                latitude=Decimal(lat),
                longitude=Decimal(lng),
            )
            img_file = _generate_demo_image(item['name'], f"{item['brand']} | {ct} | Demo", cat.accent_color)
            EquipmentImage.objects.create(
                equipment=eq,
                image=img_file,
                alt_text=item['name'],
                is_primary=True,
                display_order=0,
            )
            created_eq += 1

        self.stdout.write(self.style.SUCCESS(
            f'Created {created_eq} clearly-marked demonstration listing(s) and demo accounts.'
        ))
