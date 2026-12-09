import math

# Pre-populated hyperlocal location hierarchy & reference coordinates for major engineering hubs.
# Users can select from these or enter any custom district/city/locality/PIN code.
LOCATION_HIERARCHY = {
    'Karnataka': {
        'Bengaluru Urban': {
            'Bengaluru': {
                'coords': (12.9716, 77.5946),
                'localities': [
                    ('Koramangala', '560034', 12.9352, 77.6245),
                    ('Malleshwaram', '560003', 13.0031, 77.5643),
                    ('Indiranagar', '560038', 12.9784, 77.6408),
                    ('Jayanagar', '560041', 12.9308, 77.5838),
                    ('Electronic City', '560100', 12.8399, 77.6770),
                    ('Yeshwanthpur', '560022', 13.0285, 77.5400),
                ],
            },
        },
        'Dakshina Kannada': {
            'Mangaluru': {
                'coords': (12.9141, 74.8560),
                'localities': [
                    ('Surathkal (NITK Campus)', '575025', 13.0108, 74.7943),
                    ('Hampankatta', '575001', 12.8698, 74.8430),
                ],
            },
        },
    },
    'Maharashtra': {
        'Pune': {
            'Pune': {
                'coords': (18.5204, 73.8567),
                'localities': [
                    ('Shivajinagar (COEP Tech Area)', '411005', 18.5308, 73.8475),
                    ('Kothrud', '411038', 18.5074, 73.8077),
                    ('Viman Nagar', '411014', 18.5679, 73.9143),
                    ('Pimpri-Chinchwad', '411018', 18.6298, 73.7997),
                ],
            },
        },
        'Mumbai Suburban': {
            'Mumbai': {
                'coords': (19.0760, 72.8777),
                'localities': [
                    ('Powai (IIT Bombay Area)', '400076', 19.1334, 72.9133),
                    ('Matunga (VJTI Area)', '400019', 19.0222, 72.8561),
                    ('Andheri West', '400053', 19.1197, 72.8464),
                ],
            },
        },
    },
    'Tamil Nadu': {
        'Chennai': {
            'Chennai': {
                'coords': (13.0827, 80.2707),
                'localities': [
                    ('Guindy (Anna Univ / IITM Area)', '600025', 13.0102, 80.2357),
                    ('Adyar', '600020', 13.0012, 80.2565),
                    ('T. Nagar', '600017', 13.0418, 80.2341),
                    ('Tambaram', '600045', 12.9249, 80.1000),
                ],
            },
        },
        'Coimbatore': {
            'Coimbatore': {
                'coords': (11.0168, 76.9558),
                'localities': [
                    ('Peelamedu (PSG Tech Area)', '641004', 11.0247, 77.0028),
                    ('Gandhipuram', '641012', 11.0183, 76.9684),
                ],
            },
        },
    },
    'Telangana': {
        'Hyderabad': {
            'Hyderabad': {
                'coords': (17.3850, 78.4867),
                'localities': [
                    ('Gachibowli (IIIT-H Area)', '500032', 17.4401, 78.3489),
                    ('Kukatpally (JNTU Area)', '500072', 17.4948, 78.3996),
                    ('Tarnaka (Osmania Area)', '500007', 17.4275, 78.5326),
                    ('Madhapur', '500081', 17.4483, 78.3915),
                ],
            },
        },
    },
    'Delhi': {
        'New Delhi': {
            'New Delhi': {
                'coords': (28.6139, 77.2090),
                'localities': [
                    ('Hauz Khas (IIT Delhi Area)', '110016', 28.5450, 77.1926),
                    ('Rohini (DTU Area)', '110042', 28.7495, 77.1184),
                    ('Dwarka (NSUT Area)', '110078', 28.6100, 77.0379),
                    ('Chandni Chowk (Electronics Market)', '110006', 28.6506, 77.2303),
                ],
            },
        },
    },
    'Uttar Pradesh': {
        'Gautam Buddha Nagar': {
            'Noida': {
                'coords': (28.5355, 77.3910),
                'localities': [
                    ('Sector 62 (Institutional Area)', '201309', 28.6279, 77.3649),
                    ('Sector 18', '201301', 28.5708, 77.3261),
                ],
            },
        },
        'Kanpur Nagar': {
            'Kanpur': {
                'coords': (26.4499, 80.3319),
                'localities': [
                    ('Kalyanpur (IITK Area)', '208016', 26.5123, 80.2329),
                ],
            },
        },
    },
    'West Bengal': {
        'Kolkata': {
            'Kolkata': {
                'coords': (22.5726, 88.3639),
                'localities': [
                    ('Jadavpur', '700032', 22.4989, 88.3714),
                    ('Salt Lake Sector V', '700091', 22.5735, 88.4331),
                ],
            },
        },
    },
}


def haversine_km(lat1, lon1, lat2, lon2):
    """Calculate great-circle distance in kilometers between two WGS84 points."""
    if None in (lat1, lon1, lat2, lon2):
        return None
    r = 6371.0
    phi1 = math.radians(float(lat1))
    phi2 = math.radians(float(lat2))
    d_phi = math.radians(float(lat2) - float(lat1))
    d_lam = math.radians(float(lon2) - float(lon1))
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(r * c, 2)


def lookup_coordinates(state='', district='', city='', locality='', pin_code=''):
    """Find best-effort approximate coordinates from location hierarchy or PIN code."""
    pin_clean = (pin_code or '').strip()
    city_clean = (city or '').strip().lower()
    loc_clean = (locality or '').strip().lower()

    for s_name, districts in LOCATION_HIERARCHY.items():
        for d_name, cities in districts.items():
            for c_name, c_info in cities.items():
                for l_name, l_pin, lat, lng in c_info['localities']:
                    if pin_clean and l_pin == pin_clean:
                        return lat, lng
                    if loc_clean and loc_clean in l_name.lower() and (not city_clean or city_clean in c_name.lower()):
                        return lat, lng
                if city_clean and city_clean == c_name.lower():
                    return c_info['coords']
    return None, None


def get_states_list():
    return sorted(LOCATION_HIERARCHY.keys())
