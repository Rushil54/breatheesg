"""
SAP MB51 flat-file parser for Breathe ESG.

Handles the real-world messiness of SAP goods-movement exports:
  - Auto-detects delimiter (semicolon / tab / comma)
  - Normalises European decimal notation (1.234,56 → 1234.56)
  - Parses SAP date formats (YYYYMMDD, DD.MM.YYYY, MM/DD/YYYY, YYYY-MM-DD)
  - Maps German + English column headers to canonical SAP field names
  - Filters to movement types 201 (goods issue to cost centre) and
    261 (goods issue to production order) — actual fuel consumption events
  - Identifies fuel type from material description (MAKTX)
  - Converts all quantities to litres; calculates kg CO2e
  - Flags anomalies without discarding rows
"""

import csv
import io
import logging
import re
from datetime import date, datetime
from typing import Any

from .emission_factors import (
    FUEL_DENSITIES,
    FUEL_FACTORS,
    UNIT_TO_LITERS,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Movement types that represent real fuel consumption events.
VALID_MOVEMENT_TYPES = {'201', '261'}

# Quantity threshold above which a row is flagged for manual review.
LARGE_QUANTITY_THRESHOLD_L = 100_000  # litres

# ---------------------------------------------------------------------------
# Column header normalisation maps
# ---------------------------------------------------------------------------

# German → SAP technical field name
GERMAN_TO_SAPFIELD = {
    'buchungsdatum':        'BUDAT',
    'belegdatum':           'BLDAT',
    'materialbelegnummer':  'MBLNR',
    'materialbelegnnummer': 'MBLNR',   # common typo in SAP exports
    'werk':                 'WERKS',
    'kostenstelle':         'KOSTL',
    'menge':                'MENGE',
    'mengeneinheit':        'MEINS',
    'bewegungsart':         'BWART',
    'materialnummer':       'MATNR',
    'materialkurztext':     'MAKTX',
    'kurztext':             'MAKTX',
    'material':             'MATNR',
    'material description': 'MAKTX',
}

# English-ish labels → SAP technical field name (lowercase, spaces stripped)
ENGLISH_TO_SAPFIELD = {
    'posting date':          'BUDAT',
    'document date':         'BLDAT',
    'material document':     'MBLNR',
    'mat. document':         'MBLNR',
    'plant':                 'WERKS',
    'cost center':           'KOSTL',
    'cost centre':           'KOSTL',
    'quantity':              'MENGE',
    'unit of measure':       'MEINS',
    'base unit':             'MEINS',
    'uom':                   'MEINS',
    'movement type':         'BWART',
    'mov. type':             'BWART',
    'material number':       'MATNR',
    'material description':  'MAKTX',
    'short text':            'MAKTX',
}

# Combined lookup (lowercase, stripped)
_ALL_HEADER_MAP: dict[str, str] = {}
_ALL_HEADER_MAP.update(GERMAN_TO_SAPFIELD)
_ALL_HEADER_MAP.update(ENGLISH_TO_SAPFIELD)

# If the raw header IS already a SAP technical field name, keep it.
_SAP_FIELDS = {'BUDAT', 'BLDAT', 'MBLNR', 'WERKS', 'KOSTL', 'MENGE', 'MEINS', 'BWART', 'MATNR', 'MAKTX'}


def _normalize_header(raw: str) -> str:
    """Map a raw column header string to its canonical SAP field name."""
    clean = raw.strip().lower().replace('_', ' ')
    if raw.strip().upper() in _SAP_FIELDS:
        return raw.strip().upper()
    return _ALL_HEADER_MAP.get(clean, raw.strip())


# ---------------------------------------------------------------------------
# Fuel type identification
# ---------------------------------------------------------------------------

# Keyword → canonical fuel key (matches FUEL_FACTORS keys)
_FUEL_KEYWORDS: list[tuple[str, str]] = [
    ('adblue', 'adblue'),
    ('def ',   'adblue'),           # Diesel Exhaust Fluid
    ('natural gas', 'natural gas'),
    ('erdgas',      'natural gas'),
    ('biogas',      'natural gas'), # approximate — flag if needed
    ('diesel',  'diesel'),
    ('gasoil',  'diesel'),
    ('gas oil', 'diesel'),
    ('aviation turbine', 'jet'),
    ('jet',     'jet'),
    ('atf',     'jet'),
    ('jeta',    'jet'),
    ('petrol',  'petrol'),
    ('benzin',  'petrol'),
    ('gasoline','gasoline'),
    ('lpg',     'lpg'),
    ('flüssiggas', 'lpg'),
    ('propan',  'lpg'),
]


def _identify_fuel(description: str) -> str | None:
    """Return canonical fuel key from material description, or None if unknown."""
    desc = description.lower().strip()
    for keyword, fuel in _FUEL_KEYWORDS:
        if keyword in desc:
            return fuel
    return None


# ---------------------------------------------------------------------------
# Number parsing
# ---------------------------------------------------------------------------

def _parse_number(value: str) -> float:
    """
    Parse a quantity string that may use European or US decimal notation.

    EU:  '1.234,56'  → 1234.56
    US:  '1,234.56'  → 1234.56
    SAP: '1234.56'   → 1234.56
    """
    value = value.strip()
    if not value:
        raise ValueError("Empty quantity string")

    # Detect European format: ends with comma-based decimals (e.g. 1.234,56)
    if re.search(r'\.\d{3},', value) or (value.count(',') == 1 and value.count('.') >= 1 and value.rindex(',') > value.rindex('.')):
        # European: dots are thousands separators, comma is decimal
        value = value.replace('.', '').replace(',', '.')
    else:
        # US / standard: commas are thousands separators
        value = value.replace(',', '')

    return float(value)


# ---------------------------------------------------------------------------
# Date parsing
# ---------------------------------------------------------------------------

_DATE_FORMATS = [
    '%Y%m%d',      # SAP compact: 20231115
    '%d.%m.%Y',    # SAP German: 15.11.2023
    '%m/%d/%Y',    # US: 11/15/2023
    '%Y-%m-%d',    # ISO: 2023-11-15
    '%d/%m/%Y',    # UK: 15/11/2023
    '%d-%m-%Y',    # Alt: 15-11-2023
]


def _parse_date(value: str) -> date | None:
    """Try multiple date formats; return None if all fail."""
    value = value.strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


# ---------------------------------------------------------------------------
# Delimiter detection
# ---------------------------------------------------------------------------

def _detect_delimiter(sample: str) -> str:
    """
    Heuristically detect the field delimiter by counting occurrences per line.

    Tries semicolon, tab, then comma; returns whichever appears most
    consistently across the first 5 non-empty lines.
    """
    candidates = [';', '\t', ',']
    lines = [l for l in sample.splitlines() if l.strip()][:5]
    if not lines:
        return ','

    scores: dict[str, int] = {}
    for delim in candidates:
        counts = [line.count(delim) for line in lines]
        # Prefer delimiter that appears consistently (low variance, high count)
        avg = sum(counts) / len(counts)
        scores[delim] = int(avg)

    # Return delimiter with highest average occurrence
    best = max(scores, key=lambda d: scores[d])
    # If nothing was found, fall back to comma
    return best if scores[best] > 0 else ','


# ---------------------------------------------------------------------------
# Main parser
# ---------------------------------------------------------------------------

def parse_sap_file(file_content: str | bytes) -> list[dict[str, Any]]:
    """
    Parse a SAP MB51-style goods movement export.

    Parameters
    ----------
    file_content : str or bytes
        Raw file content. UTF-8 and Latin-1 encodings are both handled.

    Returns
    -------
    list of dict
        One dict per qualifying row with keys:
        raw_data, status, flags, scope, category, activity_date,
        activity_value, activity_unit, activity_value_normalized,
        normalized_unit, emission_factor, emission_factor_source,
        emission_factor_unit, emissions_kg_co2e, metadata
    """
    # --- Decode bytes if necessary ---
    if isinstance(file_content, bytes):
        for encoding in ('utf-8-sig', 'utf-8', 'latin-1', 'cp1252'):
            try:
                file_content = file_content.decode(encoding)
                break
            except (UnicodeDecodeError, AttributeError):
                continue

    # Strip BOM if present
    file_content = file_content.lstrip('\ufeff')

    # --- Detect delimiter ---
    delimiter = _detect_delimiter(file_content)
    logger.debug("SAP parser detected delimiter: %r", delimiter)

    reader = csv.DictReader(io.StringIO(file_content), delimiter=delimiter)

    # --- Normalise headers ---
    if reader.fieldnames is None:
        return []

    raw_fieldnames = list(reader.fieldnames)
    normalised_fieldnames = [_normalize_header(h) for h in raw_fieldnames]
    reader.fieldnames = normalised_fieldnames

    results: list[dict[str, Any]] = []

    for row_index, row in enumerate(reader):
        # Store verbatim row data (keyed by normalised field names)
        raw_data: dict[str, str] = dict(zip(normalised_fieldnames, row.values()))

        flags: list[str] = []
        status = 'ok'

        # ---- Movement type filter ----------------------------------------
        bwart = (row.get('BWART') or '').strip().lstrip('0')
        if bwart not in VALID_MOVEMENT_TYPES:
            # Not a consumption event — skip silently
            results.append({
                'raw_data': raw_data,
                'status': 'skipped',
                'flags': [f'Movement type {bwart!r} is not a consumption event (201/261)'],
                'scope': None,
                'category': None,
                'activity_date': None,
                'activity_value': 0.0,
                'activity_unit': '',
                'activity_value_normalized': None,
                'normalized_unit': None,
                'emission_factor': 0.0,
                'emission_factor_source': '',
                'emission_factor_unit': '',
                'emissions_kg_co2e': 0.0,
                'metadata': {'movement_type': bwart},
            })
            continue

        # ---- Date parsing ------------------------------------------------
        date_raw = (row.get('BUDAT') or row.get('BLDAT') or '').strip()
        activity_date = _parse_date(date_raw) if date_raw else None
        if activity_date is None:
            flags.append(f'Could not parse date: {date_raw!r}')
            status = 'flagged'

        # ---- Quantity parsing --------------------------------------------
        menge_raw = (row.get('MENGE') or '').strip()
        meins_raw = (row.get('MEINS') or '').strip().upper()

        try:
            quantity = _parse_number(menge_raw)
        except (ValueError, ZeroDivisionError):
            flags.append(f'Could not parse quantity: {menge_raw!r}')
            quantity = 0.0
            status = 'error'

        # ---- Fuel type identification ------------------------------------
        maktx = (row.get('MAKTX') or '').strip()
        fuel_type = _identify_fuel(maktx)

        if fuel_type is None:
            # Not a fuel material — skip with informational status
            results.append({
                'raw_data': raw_data,
                'status': 'skipped',
                'flags': [f'Material not identified as fuel: {maktx!r}'],
                'scope': None,
                'category': None,
                'activity_date': activity_date,
                'activity_value': quantity,
                'activity_unit': meins_raw,
                'activity_value_normalized': None,
                'normalized_unit': None,
                'emission_factor': 0.0,
                'emission_factor_source': '',
                'emission_factor_unit': '',
                'emissions_kg_co2e': 0.0,
                'metadata': {
                    'plant_code':            (row.get('WERKS') or '').strip(),
                    'cost_center':           (row.get('KOSTL') or '').strip(),
                    'material_description':  maktx,
                    'fuel_type':             None,
                    'document_number':       (row.get('MBLNR') or '').strip(),
                    'movement_type':         bwart,
                    'material_number':       (row.get('MATNR') or '').strip(),
                },
            })
            continue

        factor_info = FUEL_FACTORS[fuel_type]

        # ---- Unit conversion → litres ------------------------------------
        liters: float | None = None
        volume_flags: list[str] = []

        if meins_raw in UNIT_TO_LITERS:
            if fuel_type == 'natural gas' and meins_raw in ('M3', 'MTQ'):
                # Natural gas: keep in m³ for the emission factor
                liters = quantity  # factor unit is m³
            else:
                liters = quantity * UNIT_TO_LITERS[meins_raw]
        elif meins_raw in ('KG', 'G', 'TO', 'TNE'):
            # Mass unit — convert to volume using density
            if fuel_type in FUEL_DENSITIES:
                mass_kg = quantity
                if meins_raw == 'G':
                    mass_kg = quantity / 1000.0
                elif meins_raw in ('TO', 'TNE'):
                    mass_kg = quantity * 1000.0
                liters = mass_kg / FUEL_DENSITIES[fuel_type]
                volume_flags.append(f'Mass unit {meins_raw} converted via density ({FUEL_DENSITIES[fuel_type]} kg/L)')
            else:
                volume_flags.append(f'Mass unit {meins_raw} but no density for {fuel_type!r}; quantity kept as-is')
                liters = quantity
        else:
            volume_flags.append(f'Unrecognised unit {meins_raw!r}; quantity kept as-is')
            liters = quantity

        flags.extend(volume_flags)

        # ---- Large quantity flag -----------------------------------------
        if liters is not None and liters > LARGE_QUANTITY_THRESHOLD_L:
            flags.append(
                f'Large quantity: {liters:,.0f} L exceeds threshold '
                f'({LARGE_QUANTITY_THRESHOLD_L:,} L) — verify before approval'
            )
            if status == 'ok':
                status = 'flagged'

        # ---- AdBlue: zero emissions but keep the row --------------------
        ef = factor_info['factor']
        ef_unit = f"kg CO2e/{factor_info['unit']}"
        emissions_kg = (liters or 0.0) * ef

        # ---- Normalised activity values ----------------------------------
        if fuel_type == 'natural gas':
            activity_value_normalized = liters   # m³
            normalized_unit = 'm3'
        else:
            activity_value_normalized = liters   # litres
            normalized_unit = 'L'

        # ---- Final status logic -----------------------------------------
        if flags and status == 'ok':
            status = 'flagged'

        # ---- Metadata ---------------------------------------------------
        metadata = {
            'plant_code':           (row.get('WERKS') or '').strip(),
            'cost_center':          (row.get('KOSTL') or '').strip(),
            'material_description': maktx,
            'fuel_type':            fuel_type,
            'document_number':      (row.get('MBLNR') or '').strip(),
            'movement_type':        bwart,
            'material_number':      (row.get('MATNR') or '').strip(),
        }

        results.append({
            'raw_data':                  raw_data,
            'status':                    status,
            'flags':                     flags,
            'scope':                     1,
            'category':                  'fuel_combustion',
            'activity_date':             activity_date,
            'activity_value':            quantity,
            'activity_unit':             meins_raw,
            'activity_value_normalized': activity_value_normalized,
            'normalized_unit':           normalized_unit,
            'emission_factor':           ef,
            'emission_factor_source':    'DEFRA 2024',
            'emission_factor_unit':      ef_unit,
            'emissions_kg_co2e':         round(emissions_kg, 6),
            'metadata':                  metadata,
        })

    logger.info(
        "SAP parser processed %d rows → %d results",
        row_index + 1 if results else 0,
        len(results),
    )
    return results
