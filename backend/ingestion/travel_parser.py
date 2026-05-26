"""
Concur-style corporate travel CSV parser for Breathe ESG.

Handles:
  - Air travel: IATA origin/destination → haversine GCD → DEFRA 2024 factors
    with Radiative Forcing; haul classification (domestic/short/long)
  - Hotels: country lookup → DEFRA 2024 / Cornell CHSB room-night factors
  - Car rental / taxis / rideshare: estimated km-based ground factors
  - Rail: estimated distance-based factors

Airport coordinates are sourced first from the airportsdata library,
with a built-in fallback dictionary for the 60+ most common airports.
"""

import logging
from datetime import date
from math import asin, cos, radians, sin, sqrt
from typing import Any

from dateutil import parser as dateutil_parser

from .emission_factors import (
    AIR_FACTORS,
    GROUND_FACTORS,
    HAUL_THRESHOLDS,
    HOTEL_FACTORS_BY_COUNTRY,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Airport coordinate fallback dictionary (IATA → (lat_deg, lon_deg))
# ---------------------------------------------------------------------------
AIRPORT_COORDS: dict[str, tuple[float, float]] = {
    # UK & Ireland
    'LHR': (51.4775,  -0.4614),   # London Heathrow
    'LGW': (51.1537,  -0.1821),   # London Gatwick
    'MAN': (53.3537,  -2.2750),   # Manchester
    'EDI': (55.9500,  -3.3725),   # Edinburgh
    'DUB': (53.4213,  -6.2701),   # Dublin
    # Western Europe
    'CDG': (49.0097,   2.5479),   # Paris Charles de Gaulle
    'ORY': (48.7233,   2.3794),   # Paris Orly
    'AMS': (52.3086,   4.7639),   # Amsterdam Schiphol
    'FRA': (50.0379,   8.5622),   # Frankfurt
    'MUC': (48.3538,  11.7861),   # Munich
    'MAD': (40.4936,  -3.5668),   # Madrid Barajas
    'BCN': (41.2971,   2.0785),   # Barcelona El Prat
    'FCO': (41.8003,  12.2389),   # Rome Fiumicino
    'ZRH': (47.4647,   8.5492),   # Zurich
    'VIE': (48.1103,  16.5697),   # Vienna
    'CPH': (55.6180,  12.6560),   # Copenhagen
    'ARN': (59.6519,  17.9186),   # Stockholm Arlanda
    'HEL': (60.3172,  24.9633),   # Helsinki
    'LIS': (38.7813,  -9.1359),   # Lisbon
    'ATH': (37.9364,  23.9445),   # Athens
    'WAW': (52.1657,  20.9671),   # Warsaw
    'BUD': (47.4298,  19.2611),   # Budapest
    'PRG': (50.1008,  14.2600),   # Prague
    # Middle East & Africa
    'DXB': (25.2528,  55.3644),   # Dubai International
    'DOH': (25.2731,  51.6081),   # Doha Hamad
    'AUH': (24.4330,  54.6511),   # Abu Dhabi
    'IST': (41.2753,  28.7519),   # Istanbul
    'CAI': (30.1219,  31.4056),   # Cairo
    'JNB': (26.1392,  28.2460),   # Johannesburg
    'NBO': ((-1.3192), 36.9275),  # Nairobi
    'ADD': (8.9779,   38.7993),   # Addis Ababa
    # Asia Pacific
    'SIN': (1.3644,  103.9915),   # Singapore Changi
    'HKG': (22.3080, 113.9185),   # Hong Kong
    'NRT': (35.7647, 140.3864),   # Tokyo Narita
    'HND': (35.5494, 139.7798),   # Tokyo Haneda
    'ICN': (37.4692, 126.4505),   # Seoul Incheon
    'PEK': (40.0799, 116.6031),   # Beijing Capital
    'PVG': (31.1443, 121.8083),   # Shanghai Pudong
    'SYD': ((-33.9399), 151.1753),# Sydney Kingsford Smith
    'MEL': ((-37.6690), 144.8410),# Melbourne Tullamarine
    'KUL': (2.7456,  101.7099),   # Kuala Lumpur
    'CGK': ((-6.1256), 106.6558), # Jakarta Soekarno-Hatta
    'BKK': (13.6900,  100.7501),  # Bangkok Suvarnabhumi
    'MNL': (14.5086,  121.0194),  # Manila Ninoy Aquino
    'DEL': (28.5665,   77.1031),  # New Delhi Indira Gandhi
    'BOM': (19.0887,   72.8679),  # Mumbai Chhatrapati Shivaji
    'BLR': (13.1986,   77.7066),  # Bengaluru Kempegowda
    # North America
    'JFK': (40.6413,  -73.7781),  # New York John F. Kennedy
    'EWR': (40.6895,  -74.1745),  # Newark Liberty
    'ORD': (41.9742,  -87.9073),  # Chicago O'Hare
    'LAX': (33.9425, -118.4081),  # Los Angeles
    'SFO': (37.6213, -122.3790),  # San Francisco
    'BOS': (42.3656,  -71.0096),  # Boston Logan
    'ATL': (33.6407,  -84.4277),  # Atlanta Hartsfield-Jackson
    'DFW': (32.8998,  -97.0403),  # Dallas/Fort Worth
    'DEN': (39.8561, -104.6737),  # Denver International
    'SEA': (47.4502, -122.3088),  # Seattle-Tacoma
    'MIA': (25.7959,  -80.2870),  # Miami International
    'YYZ': (43.6777,  -79.6248),  # Toronto Pearson
    'YVR': (49.1947, -123.1792),  # Vancouver International
    'YUL': (45.4706,  -73.7408),  # Montreal-Trudeau
    # Latin America
    'MEX': (19.4363, -99.0721),   # Mexico City
    'GRU': ((-23.4356), (-46.4731)),# São Paulo Guarulhos
    'EZE': ((-34.8222), (-58.5358)),# Buenos Aires Ezeiza
    'SCL': ((-33.3930), (-70.7858)),# Santiago
    'BOG': (4.7016,   -74.1469),  # Bogotá
}

# ---------------------------------------------------------------------------
# Haversine distance calculation
# ---------------------------------------------------------------------------

def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate the great-circle distance in kilometres between two points
    on Earth using the Haversine formula.
    """
    R = 6371  # Earth radius in km
    lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return 2 * R * asin(sqrt(a))


# ---------------------------------------------------------------------------
# airportsdata integration (optional — falls back gracefully)
# ---------------------------------------------------------------------------

_airports_db: dict | None = None
_airportsdata_available = False

try:
    import airportsdata
    _airports_db = airportsdata.load('IATA')
    _airportsdata_available = True
    logger.debug("airportsdata library loaded successfully (%d airports)", len(_airports_db))
except ImportError:
    logger.debug("airportsdata not installed; using built-in AIRPORT_COORDS fallback")


def _get_airport_coords(iata: str) -> tuple[float, float] | None:
    """
    Return (lat, lon) for an IATA code.

    Tries airportsdata library first, then falls back to AIRPORT_COORDS dict.
    """
    iata = iata.strip().upper()

    if _airportsdata_available and _airports_db:
        ap = _airports_db.get(iata)
        if ap:
            return (ap['lat'], ap['lon'])

    return AIRPORT_COORDS.get(iata)


# ---------------------------------------------------------------------------
# Expense type classification
# ---------------------------------------------------------------------------

_EXPENSE_TYPE_MAP: list[tuple[set[str], str]] = [
    # Keywords → canonical category
    ({'airfare', 'air', 'flight', 'airline', 'air fare', 'airticket', 'plane'}, 'air'),
    ({'hotel', 'accommodation', 'lodging', 'motel', 'inn', 'resort'}, 'hotel'),
    ({'car rental', 'rental car', 'car hire', 'vehicle rental', 'hire car'}, 'car_rental'),
    ({'ground transportation', 'ground transport', 'mileage', 'personal car',
      'personal vehicle', 'auto mileage'}, 'car'),
    ({'taxi', 'rideshare', 'uber', 'lyft', 'cab', 'bolt', 'grab', 'ola'}, 'taxi'),
    ({'train', 'rail', 'sncf', 'amtrak', 'eurostar', 'thalys', 'intercity',
      'subway', 'metro', 'tram', 'commuter rail'}, 'rail'),
    ({'bus', 'coach', 'shuttle'}, 'bus'),
]

CABIN_CLASS_MAP: dict[str, str] = {
    # Standard single-letter codes
    'y': 'Y', 'economy': 'Y', 'eco': 'Y', 'coach': 'Y', 'e': 'Y',
    'w': 'W', 'premium economy': 'W', 'premium': 'W', 'w+': 'W',
    'c': 'C', 'business': 'C', 'business class': 'C', 'j': 'C', '2': 'C',
    'f': 'F', 'first': 'F', 'first class': 'F', '1': 'F',
}


def _classify_expense_type(raw: str) -> str:
    """Map raw expense type string to canonical travel category."""
    clean = raw.strip().lower()
    for keyword_set, category in _EXPENSE_TYPE_MAP:
        for kw in keyword_set:
            if kw in clean:
                return category
    return 'unknown'


def _classify_haul(distance_km: float, origin_country: str = '', dest_country: str = '') -> str:
    """
    Classify a flight as domestic, short_haul, or long_haul.

    Domestic requires both origin and destination to be in the same country
    AND the great-circle distance to be under the domestic threshold.
    """
    same_country = (
        origin_country and dest_country and
        origin_country.upper() == dest_country.upper()
    )
    if distance_km < HAUL_THRESHOLDS['domestic'] and same_country:
        return 'domestic'
    elif distance_km < HAUL_THRESHOLDS['short_haul']:
        return 'short_haul'
    else:
        return 'long_haul'


# ---------------------------------------------------------------------------
# Column alias resolution (same approach as utility_parser)
# ---------------------------------------------------------------------------

_TRAVEL_COLUMN_ALIASES: dict[str, list[str]] = {
    'origin_airport':    ['Origin', 'origin', 'Origin_Airport', 'From_Airport', 'Departure_Airport', 'origin_iata'],
    'dest_airport':      ['Destination', 'destination', 'Dest_Airport', 'To_Airport', 'Arrival_Airport', 'dest_iata'],
    'cabin_class':       ['Cabin_Class', 'cabin_class', 'Class', 'cabin', 'Service_Class', 'fare_class'],
    'expense_type':      ['Expense_Type', 'expense_type', 'ExpenseType', 'Type', 'category', 'Category'],
    'travel_date':       ['Travel_Date', 'travel_date', 'Date', 'date', 'Trip_Date', 'Departure_Date', 'Start_Date'],
    'hotel_country':     ['Hotel_Country', 'hotel_country', 'Country', 'country', 'Destination_Country'],
    'hotel_name':        ['Hotel_Name', 'hotel_name', 'Hotel', 'Property', 'property_name'],
    'nights':            ['Nights', 'nights', 'num_nights', 'Number_of_Nights', 'room_nights', 'stay_nights'],
    'rental_days':       ['Rental_Days', 'rental_days', 'Days', 'duration_days', 'num_days'],
    'employee':          ['Employee', 'employee', 'Traveler', 'traveler', 'Employee_Name', 'Name'],
    'cost_center':       ['Cost_Center', 'cost_center', 'CostCenter', 'Department', 'department'],
    'report_id':         ['Report_ID', 'report_id', 'ReportID', 'Expense_Report', 'report_name'],
    'vendor':            ['Vendor', 'vendor', 'Supplier', 'Airline', 'airline', 'hotel_vendor'],
    'origin_country':    ['Origin_Country', 'origin_country', 'From_Country', 'departure_country'],
    'dest_country':      ['Dest_Country', 'dest_country', 'To_Country', 'arrival_country'],
    'amount':            ['Amount', 'amount', 'Total_Amount', 'total_amount', 'Cost', 'cost'],
    'currency':          ['Currency', 'currency', 'CCY'],
}


def _build_col_map(headers: list[str]) -> dict[str, str]:
    norm = {h.strip().lower(): h for h in headers}
    result: dict[str, str] = {}
    for canonical, aliases in _TRAVEL_COLUMN_ALIASES.items():
        for alias in aliases:
            if alias.strip().lower() in norm:
                result[canonical] = norm[alias.strip().lower()]
                break
    return result


def _get(row: dict, col_map: dict[str, str], key: str, default: Any = '') -> Any:
    col = col_map.get(key)
    if col is None:
        return default
    return row.get(col, default)


# ---------------------------------------------------------------------------
# Per-category emission calculators
# ---------------------------------------------------------------------------

def _calc_air(row: dict, col_map: dict, flags: list) -> dict:
    """Calculate Scope 3 air travel emissions."""
    origin = str(_get(row, col_map, 'origin_airport')).strip().upper()
    dest = str(_get(row, col_map, 'dest_airport')).strip().upper()
    cabin_raw = str(_get(row, col_map, 'cabin_class', 'Y')).strip().lower()
    cabin = CABIN_CLASS_MAP.get(cabin_raw, 'Y')

    origin_coords = _get_airport_coords(origin) if origin else None
    dest_coords = _get_airport_coords(dest) if dest else None

    origin_country = str(_get(row, col_map, 'origin_country', '')).strip().upper()
    dest_country = str(_get(row, col_map, 'dest_country', '')).strip().upper()

    # Try to get country from airportsdata
    if _airportsdata_available and _airports_db:
        if not origin_country and origin:
            ap = _airports_db.get(origin)
            if ap:
                origin_country = ap.get('country', '')
        if not dest_country and dest:
            ap = _airports_db.get(dest)
            if ap:
                dest_country = ap.get('country', '')

    if origin_coords is None or dest_coords is None:
        missing = [c for c, v in [(origin, origin_coords), (dest, dest_coords)] if v is None]
        flags.append(
            f'Airport coordinates not found for: {missing}. '
            'Distance could not be calculated; row flagged for manual review.'
        )
        return {
            'activity_value': 0.0, 'activity_unit': 'passenger-km',
            'activity_value_normalized': 0.0, 'normalized_unit': 'passenger-km',
            'emission_factor': AIR_FACTORS['long_haul']['default'],
            'emission_factor_source': 'DEFRA 2024 (long-haul default, no distance)',
            'emission_factor_unit': 'kg CO2e/passenger-km',
            'emissions_kg_co2e': 0.0,
            'metadata': {
                'origin_airport': origin, 'destination_airport': dest,
                'cabin_class': cabin, 'haul_type': 'unknown',
                'distance_km': None,
            },
        }

    # Great-circle distance × 1.08 routing uplift factor (DEFRA methodology)
    gcd_km = haversine_km(*origin_coords, *dest_coords)
    distance_km = round(gcd_km * 1.08, 1)

    haul_type = _classify_haul(distance_km, origin_country, dest_country)
    factor = AIR_FACTORS[haul_type].get(cabin, AIR_FACTORS[haul_type]['default'])
    emissions_kg = distance_km * factor

    return {
        'activity_value': distance_km,
        'activity_unit': 'passenger-km',
        'activity_value_normalized': distance_km,
        'normalized_unit': 'passenger-km',
        'emission_factor': factor,
        'emission_factor_source': f'DEFRA 2024 ({haul_type}, cabin {cabin}, with Radiative Forcing)',
        'emission_factor_unit': 'kg CO2e/passenger-km',
        'emissions_kg_co2e': round(emissions_kg, 6),
        'metadata': {
            'origin_airport':     origin,
            'destination_airport': dest,
            'cabin_class':        cabin,
            'haul_type':          haul_type,
            'distance_km':        distance_km,
            'gcd_km':             round(gcd_km, 1),
        },
    }


def _calc_hotel(row: dict, col_map: dict, flags: list) -> dict:
    """Calculate Scope 3 hotel stay emissions."""
    country_raw = str(_get(row, col_map, 'hotel_country', '')).strip().upper()
    hotel_name = str(_get(row, col_map, 'hotel_name', '')).strip()

    nights_raw = _get(row, col_map, 'nights', '')
    try:
        nights = float(str(nights_raw).strip())
        if nights <= 0:
            raise ValueError("Non-positive nights")
    except (ValueError, TypeError):
        nights = 1.0
        flags.append(
            f'Could not determine number of nights ({nights_raw!r}); defaulting to 1 night'
        )

    factor = HOTEL_FACTORS_BY_COUNTRY.get(country_raw, HOTEL_FACTORS_BY_COUNTRY['DEFAULT'])
    if country_raw not in HOTEL_FACTORS_BY_COUNTRY:
        flags.append(
            f'No hotel factor for country {country_raw!r}; using global average '
            f'({HOTEL_FACTORS_BY_COUNTRY["DEFAULT"]} kg CO2e/room-night)'
        )

    emissions_kg = nights * factor

    return {
        'activity_value': nights,
        'activity_unit': 'room-nights',
        'activity_value_normalized': nights,
        'normalized_unit': 'room-nights',
        'emission_factor': factor,
        'emission_factor_source': f'DEFRA 2024 / Cornell CHSB ({country_raw or "global average"})',
        'emission_factor_unit': 'kg CO2e/room-night',
        'emissions_kg_co2e': round(emissions_kg, 6),
        'metadata': {
            'hotel_name':    hotel_name,
            'hotel_country': country_raw,
            'nights':        nights,
        },
    }


def _calc_car_rental(row: dict, col_map: dict, flags: list) -> dict:
    """Estimate Scope 3 car rental emissions (60 km/day average)."""
    rental_days_raw = _get(row, col_map, 'rental_days', '')
    try:
        rental_days = float(str(rental_days_raw).strip())
        if rental_days <= 0:
            raise ValueError()
    except (ValueError, TypeError):
        rental_days = 1.0
        flags.append(f'Could not determine rental days ({rental_days_raw!r}); defaulting to 1 day')

    estimated_km = rental_days * 60.0  # 60 km/day industry average
    factor = GROUND_FACTORS['car_rental']
    emissions_kg = estimated_km * factor
    flags.append(
        f'Car rental distance estimated at 60 km/day × {rental_days:.0f} days = '
        f'{estimated_km:.0f} km. Provide actual mileage for precise figures.'
    )

    return {
        'activity_value': estimated_km,
        'activity_unit': 'vehicle-km',
        'activity_value_normalized': estimated_km,
        'normalized_unit': 'vehicle-km',
        'emission_factor': factor,
        'emission_factor_source': 'DEFRA 2024 (average petrol/diesel car)',
        'emission_factor_unit': 'kg CO2e/vehicle-km',
        'emissions_kg_co2e': round(emissions_kg, 6),
        'metadata': {
            'transport_mode': 'car_rental',
            'rental_days':    rental_days,
            'estimated_km':   estimated_km,
        },
    }


def _calc_taxi(flags: list) -> dict:
    """Estimate Scope 3 taxi/rideshare emissions (15 km/trip average)."""
    estimated_km = 15.0
    factor = GROUND_FACTORS['taxi']
    emissions_kg = estimated_km * factor
    flags.append(
        'Taxi/rideshare distance estimated at 15 km/trip. '
        'Provide actual distance for precise figures.'
    )

    return {
        'activity_value': estimated_km,
        'activity_unit': 'vehicle-km',
        'activity_value_normalized': estimated_km,
        'normalized_unit': 'vehicle-km',
        'emission_factor': factor,
        'emission_factor_source': 'DEFRA 2024 (taxi, average)',
        'emission_factor_unit': 'kg CO2e/vehicle-km',
        'emissions_kg_co2e': round(emissions_kg, 6),
        'metadata': {'transport_mode': 'taxi', 'estimated_km': estimated_km},
    }


def _calc_rail(flags: list) -> dict:
    """Estimate Scope 3 rail emissions (200 km average journey)."""
    estimated_km = 200.0
    factor = GROUND_FACTORS['rail']
    emissions_kg = estimated_km * factor
    flags.append(
        'Rail distance estimated at 200 km average. '
        'Provide actual distance for precise figures.'
    )

    return {
        'activity_value': estimated_km,
        'activity_unit': 'passenger-km',
        'activity_value_normalized': estimated_km,
        'normalized_unit': 'passenger-km',
        'emission_factor': factor,
        'emission_factor_source': 'DEFRA 2024 (national rail, average)',
        'emission_factor_unit': 'kg CO2e/passenger-km',
        'emissions_kg_co2e': round(emissions_kg, 6),
        'metadata': {'transport_mode': 'rail', 'estimated_km': estimated_km},
    }


def _calc_bus(flags: list) -> dict:
    """Estimate Scope 3 bus emissions (50 km average journey)."""
    estimated_km = 50.0
    factor = GROUND_FACTORS['bus']
    emissions_kg = estimated_km * factor
    flags.append(
        'Bus distance estimated at 50 km average. '
        'Provide actual distance for precise figures.'
    )

    return {
        'activity_value': estimated_km,
        'activity_unit': 'passenger-km',
        'activity_value_normalized': estimated_km,
        'normalized_unit': 'passenger-km',
        'emission_factor': factor,
        'emission_factor_source': 'DEFRA 2024 (average bus)',
        'emission_factor_unit': 'kg CO2e/passenger-km',
        'emissions_kg_co2e': round(emissions_kg, 6),
        'metadata': {'transport_mode': 'bus', 'estimated_km': estimated_km},
    }


# ---------------------------------------------------------------------------
# Main parser
# ---------------------------------------------------------------------------

import csv
import io


def parse_travel_file(file_content: str | bytes) -> list[dict[str, Any]]:
    """
    Parse a Concur-style corporate travel expense CSV export.

    Parameters
    ----------
    file_content : str or bytes
        Raw file content.

    Returns
    -------
    list of dict
        One dict per travel row, following the standard ingestion contract.
    """
    # --- Decode ---
    if isinstance(file_content, bytes):
        for encoding in ('utf-8-sig', 'utf-8', 'latin-1', 'cp1252'):
            try:
                file_content = file_content.decode(encoding)
                break
            except (UnicodeDecodeError, AttributeError):
                continue

    file_content = file_content.lstrip('\ufeff')

    # --- Strip comment lines ---
    lines = [
        l for l in file_content.splitlines()
        if not l.strip().startswith('#') and not l.strip().startswith('//')
    ]
    clean = '\n'.join(lines)
    if not clean.strip():
        return []

    # --- Detect delimiter ---
    sample_lines = [l for l in clean.splitlines() if l.strip()][:5]
    semi = sum(l.count(';') for l in sample_lines)
    comma = sum(l.count(',') for l in sample_lines)
    delimiter = ';' if semi > comma else ','

    reader = csv.DictReader(io.StringIO(clean), delimiter=delimiter)
    if reader.fieldnames is None:
        return []

    headers = list(reader.fieldnames)
    col_map = _build_col_map(headers)

    results: list[dict[str, Any]] = []

    for row_index, row in enumerate(reader):
        if not any(v and str(v).strip() for v in row.values()):
            continue

        flags: list[str] = []
        status = 'ok'
        raw_data = {k: str(v) for k, v in row.items()}

        # ---- Parse travel date ------------------------------------------
        date_raw = _get(row, col_map, 'travel_date', '')
        activity_date: date | None = None
        if date_raw:
            try:
                activity_date = dateutil_parser.parse(str(date_raw).strip(), dayfirst=False).date()
            except (ValueError, TypeError):
                flags.append(f'Could not parse travel date: {date_raw!r}')
                status = 'flagged'

        # ---- Classify expense type -------------------------------------
        expense_raw = str(_get(row, col_map, 'expense_type', '')).strip()
        expense_category = _classify_expense_type(expense_raw)

        # ---- Shared metadata fields ------------------------------------
        shared_meta = {
            'employee':    str(_get(row, col_map, 'employee', '')).strip(),
            'cost_center': str(_get(row, col_map, 'cost_center', '')).strip(),
            'report_id':   str(_get(row, col_map, 'report_id', '')).strip(),
            'vendor':      str(_get(row, col_map, 'vendor', '')).strip(),
        }

        # ---- Dispatch to per-category calculator -----------------------
        if expense_category == 'air':
            calc = _calc_air(row, col_map, flags)
            category = 'business_travel_air'
        elif expense_category == 'hotel':
            calc = _calc_hotel(row, col_map, flags)
            category = 'business_travel_hotel'
        elif expense_category == 'car_rental':
            calc = _calc_car_rental(row, col_map, flags)
            category = 'business_travel_ground'
        elif expense_category in ('car', 'taxi', 'rideshare'):
            calc = _calc_taxi(flags)
            category = 'business_travel_ground'
        elif expense_category == 'rail':
            calc = _calc_rail(flags)
            category = 'business_travel_ground'
        elif expense_category == 'bus':
            calc = _calc_bus(flags)
            category = 'business_travel_ground'
        else:
            flags.append(
                f'Unrecognised expense type: {expense_raw!r}. '
                'Row cannot be classified; flagged for manual categorisation.'
            )
            status = 'error'
            # Provide a zero-emission stub so the row is preserved
            calc = {
                'activity_value': 0.0,
                'activity_unit': '',
                'activity_value_normalized': 0.0,
                'normalized_unit': '',
                'emission_factor': 0.0,
                'emission_factor_source': 'Unknown expense type',
                'emission_factor_unit': '',
                'emissions_kg_co2e': 0.0,
                'metadata': {'transport_mode': 'unknown'},
            }
            category = 'business_travel_ground'

        # Merge shared metadata into calc metadata
        calc['metadata'].update(shared_meta)

        if flags and status == 'ok':
            status = 'flagged'

        results.append({
            'raw_data':                  raw_data,
            'status':                    status,
            'flags':                     flags,
            'scope':                     3,
            'category':                  category,
            'activity_date':             activity_date,
            'period_start':              activity_date,
            'period_end':                activity_date,
            'activity_value':            calc['activity_value'],
            'activity_unit':             calc['activity_unit'],
            'activity_value_normalized': calc['activity_value_normalized'],
            'normalized_unit':           calc['normalized_unit'],
            'emission_factor':           calc['emission_factor'],
            'emission_factor_source':    calc['emission_factor_source'],
            'emission_factor_unit':      calc['emission_factor_unit'],
            'emissions_kg_co2e':         calc['emissions_kg_co2e'],
            'metadata':                  calc['metadata'],
        })

    logger.info("Travel parser processed %d rows → %d results", row_index + 1 if results else 0, len(results))
    return results
