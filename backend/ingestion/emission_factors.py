"""
Emission factor reference data for Breathe ESG ingestion pipeline.

Sources:
  - DEFRA 2024 Conversion Factors for Company Reporting
  - US EPA eGRID 2023
  - CEA (India) 2023
  - NGER (Australia) 2023
  - Cornell CHSB Hotel Carbon Measurement Initiative

All factors are in kg CO2e per unit of activity.
"""

# ---------------------------------------------------------------------------
# Scope 1: Fuel combustion — DEFRA 2024
# ---------------------------------------------------------------------------
# Factors are kg CO2e per litre for liquid fuels; per m³ for natural gas.
FUEL_FACTORS = {
    'diesel':       {'factor': 2.68443,  'unit': 'L',  'scope': 1, 'name': 'Diesel'},
    'petrol':       {'factor': 2.30942,  'unit': 'L',  'scope': 1, 'name': 'Petrol/Gasoline'},
    'gasoline':     {'factor': 2.30942,  'unit': 'L',  'scope': 1, 'name': 'Petrol/Gasoline'},
    'lpg':          {'factor': 1.55535,  'unit': 'L',  'scope': 1, 'name': 'LPG'},
    'natural gas':  {'factor': 2.02249,  'unit': 'm3', 'scope': 1, 'name': 'Natural Gas'},
    'adblue':       {'factor': 0.0,      'unit': 'L',  'scope': 1, 'name': 'AdBlue DEF (non-combustion)'},
    'jet':          {'factor': 2.52849,  'unit': 'L',  'scope': 1, 'name': 'Aviation Turbine Fuel'},
    'aviation':     {'factor': 2.52849,  'unit': 'L',  'scope': 1, 'name': 'Aviation Turbine Fuel'},
}

# ---------------------------------------------------------------------------
# Unit → litres conversion factors
# SAP uses a variety of unit codes; map them all to litres for normalisation.
# ---------------------------------------------------------------------------
UNIT_TO_LITERS = {
    # Litres
    'L':   1.0,
    'LTR': 1.0,
    'l':   1.0,
    # US gallon
    'GLL': 3.78541,
    'GAL': 3.78541,
    # UK Imperial gallon
    'GLI': 4.54609,
    # Cubic metre (used for natural gas; 1 m³ ≈ 1000 L for liquid fuels,
    # but kept here for volume-based calcs — gas uses a separate m³ factor)
    'M3':  1000.0,
    'MTQ': 1000.0,
    # Millilitre
    'ML':  0.001,
}

# ---------------------------------------------------------------------------
# Fuel densities (kg/L) — used to convert mass-based SAP quantities to volume
# ---------------------------------------------------------------------------
FUEL_DENSITIES = {
    'diesel':   0.832,
    'petrol':   0.740,
    'gasoline': 0.740,
    'lpg':      0.493,
    'jet':      0.804,
    'aviation': 0.804,
}

# ---------------------------------------------------------------------------
# Scope 2: Electricity — eGRID 2023 location-based factors (kg CO2e / kWh)
# ---------------------------------------------------------------------------
EGRID_FACTORS = {
    # US eGRID subregions
    'CAMX': 0.1944,   # California
    'MROW': 0.6339,   # Midwest Reliability Organization West
    'SRVC': 0.2677,   # SERC Virginia/Carolina
    'RFCE': 0.2708,   # RFC East
    'RFCW': 0.4133,   # RFC West
    'SRSO': 0.3821,   # SERC South
    'SPNO': 0.3910,   # SPP North
    'NEWE': 0.2447,   # New England
    'NYUP': 0.1098,   # NY Upstate
    'SRMV': 0.5467,   # SERC Mississippi Valley
    'SRMW': 0.7152,   # SERC Midwest
    # International
    'UK':  0.2123,    # DEFRA 2024 UK grid average
    'EU':  0.2950,    # EU average
    'IN':  0.7082,    # India (CEA 2023)
    'AU':  0.5140,    # Australia (NGER 2023)
    # Fallbacks
    'US_AVG':  0.3894,
    'DEFAULT': 0.3894,
}

# ---------------------------------------------------------------------------
# Scope 3: Business travel — Air
# DEFRA 2024, kg CO2e per passenger-km INCLUDING Radiative Forcing (RF)
# RF accounts for high-altitude contrail and NOx effects (~≈2× vs non-RF)
# ---------------------------------------------------------------------------
AIR_FACTORS = {
    'domestic': {
        'Y': 0.27257,   # Economy
        'W': 0.27257,   # Premium Economy (same as economy for domestic)
        'C': 0.27257,   # Business
        'F': 0.27257,   # First
        'default': 0.27257,
    },
    'short_haul': {
        'Y': 0.18287,
        'W': 0.27430,
        'C': 0.27430,
        'F': 0.27430,
        'default': 0.18592,
    },
    'long_haul': {
        'Y': 0.20011,
        'W': 0.32015,
        'C': 0.58028,
        'F': 0.80040,
        'default': 0.26128,
    },
}

# Haul classification thresholds (km, great-circle distance × routing uplift)
HAUL_THRESHOLDS = {
    'domestic':   700,    # < 700 km → domestic
    'short_haul': 3700,   # 700–3700 km → short-haul
    # >= 3700 km → long-haul
}

# ---------------------------------------------------------------------------
# Scope 3: Business travel — Hotels
# DEFRA 2024 / Cornell CHSB, kg CO2e per room-night
# ---------------------------------------------------------------------------
HOTEL_FACTORS_BY_COUNTRY = {
    'GB':  10.4,  'UK': 10.4,
    'US':  16.2,  'USA': 16.2,
    'FR':   8.3,
    'DE':   7.2,
    'IN':  12.8,
    'AU':  15.7,
    'CA':  14.5,
    'JP':  11.2,
    'SG':  13.8,
    'AE':  22.4,
    'CN':  19.6,
    'NL':   8.1,
    'ES':   9.7,
    'IT':   9.2,
    'CH':   6.8,
    'SE':   5.9,
    'NO':   4.2,
    'DK':   6.1,
    'DEFAULT': 18.0,
}

# ---------------------------------------------------------------------------
# Scope 3: Business travel — Ground transport
# DEFRA 2024, kg CO2e per vehicle-km (car/taxi) or passenger-km (rail/bus)
# ---------------------------------------------------------------------------
GROUND_FACTORS = {
    'rail':       0.03546,   # passenger-km
    'train':      0.03546,
    'car':        0.16620,   # vehicle-km, average petrol/diesel car
    'car_rental': 0.16620,
    'taxi':       0.14862,   # vehicle-km
    'rideshare':  0.14862,
    'bus':        0.10267,   # passenger-km
    'DEFAULT':    0.16620,
}
