# EngineerRent — Hyperlocal Engineering Equipment Rental Platform

**Tagline:** *Rent Smart. Build More. Spend Less.*

EngineerRent is a full-stack hyperlocal engineering equipment rental marketplace connecting engineering students, college laboratories, workshops, individual owners, and local rental shops.

## Technology Stack

- **Frontend:** HTML5, Custom CSS3, Vanilla JavaScript (+ Leaflet.js / OpenStreetMap for pickup zone maps)
- **Backend:** Python, Django
- **Database:** MySQL (`mysqlclient`)
- **Media / Image Validation:** Pillow

## Project Structure

```text
engineerrent/
├── manage.py
├── requirements.txt
├── .env.example
├── config/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── accounts/          # Custom User, UserProfile, OwnerProfile, Auth, Decorators, Validators
├── marketplace/       # Categories, Subcategories, Equipment, Images, Locations, Pricing, Search
├── rentals/           # RentalBooking, Cost Calculator, Double-Booking Guard, Reviews
├── dashboard/         # Student Dashboard, Owner Dashboard, Custom Admin Dashboard
├── notifications/     # In-app Notifications, Contact & Owner Inquiries
├── templates/         # base.html, home.html, 404/500, and app templates
├── static/
│   ├── css/main.css
│   ├── js/app.js
│   └── images/
└── media/             # Uploaded equipment photos & avatars
```

## Local Setup Instructions

### 1. Create Python Virtual Environment & Install Dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r engineerrent/requirements.txt
```

### 2. MySQL Database Setup

Ensure MySQL Server is running, then create the `engineerrent` database and local user:

```sql
CREATE DATABASE IF NOT EXISTS engineerrent CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'engineerrent'@'localhost' IDENTIFIED BY 'EngineerRent@2026';
GRANT ALL PRIVILEGES ON engineerrent.* TO 'engineerrent'@'localhost';
GRANT ALL PRIVILEGES ON test_engineerrent.* TO 'engineerrent'@'localhost';
FLUSH PRIVILEGES;
```

Copy `engineerrent/.env.example` to `engineerrent/.env` and update credentials if needed:

```bash
cp engineerrent/.env.example engineerrent/.env
```

### 3. Run Django Migrations

```bash
cd engineerrent
python manage.py migrate
```

### 4. Seed Categories (and Optional Demonstration Listings)

To seed all 5 engineering departments and 97 subcategories:

```bash
python manage.py seed_engineerrent
```

To also include clearly-badged demonstration listings (`Demo Listing`) and demo accounts (`demo_student`, `demo_techhub_blr`, `demo_coep_lab` with password `DemoPass@123`):

```bash
python manage.py seed_engineerrent --with-demo
```

### 5. Create an Admin Account

```bash
python manage.py createsuperuser
```

### 6. Run the Website Locally

```bash
python manage.py runserver
```

Visit `http://127.0.0.1:8000/` in your browser (and `/dashboard/admin/` or `/django-admin/` for administration).

### 7. Run Automated Tests (against MySQL)

```bash
python manage.py test -v 2
```
