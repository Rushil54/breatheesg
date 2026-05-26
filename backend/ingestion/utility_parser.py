"""
Utility bill CSV parser for Breathe ESG.

Ingests electricity billing data from any utility provider export format.
Handles flexible column naming, estimated-read flags, eGRID subregion
lookups, and produces Scope 2 emission records with both location-based
and market-based figures.

Market-based emissions are flagged as requiring REC/PPA documentation
for finalisation.
"""

import csv
import io
import logging
from datetime import date
from typing import Any

from dateutil import parser as dateutil_parser

from .emission_factors import EGRID_FACTORS

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Column alias maps — detect columns regardless of the utility's naming
# ---------------------------------------------------------------------------

_COLUMN_ALIASES: dict[str, list[str]] = {
    'total_kwh': [
        'Total_kWh', 'total_kwh', 'USAGE (kWh)', 'Usage (kWh)', 'kWh',
        'Total kWh', 'usage', 'net_kwh', 'Energy (kWh)', 'energy_kwh',
        'Consumption (kWh)', 'Electric Usage', 'electricity_kwh',
    ],
    'billing_start_date': [
        'Billing_Start_Date', 'Start_Date', 'Service_Start', 'Period_Start',
        'From_Date', 'bill_start', 'ServiceStartDate', 'start',
    ],
    'billing_end_date': [
        'Billing_End_Date', 'End_Date', 'Service_End', 'Period_End',
        'To_Date', 'bill_end', 'ServiceEndDate', 'end',
    ],
    'meter_id': [
        'Meter_ID', 'MeterID', 'Meter ID', 'meter_number', 'meter_serial',
        'Meter Number', 'MeterNumber', 'meter', 'service_point',
    ],
    'account_number': [
        'Account_Number', 'AccountNumber', 'Account Number', 'account_no',
        'AccountNo', 'customer_account',
    ],
    'egrid_subregion': [
        'eGRID_Subregion', 'egrid_subregion', 'eGRID', 'Grid_Region',
        'Subregion', 'grid_subregion', 'EGRID_Region', 'egrid',
    ],
    'read_method': [
        'Read_Method', 'ReadMethod', 'read_type', 'ReadType',
        'estimation_flag', 'read_code',
    ],
    'property_name': [
        'Property_Name', 'property_name', 'Site_Name', 'site_name',
        'Location', 'location', 'building', 'Building',
    ],
    'peak_demand_kw': [
        'Peak_Demand_kW', 'peak_demand_kw', 'Demand (kW)', 'demand_kw',
        'Peak Demand', 'peak_kw', 'Max_Demand_kW',
    ],
    'tariff_code': [
        'Tariff_Code', 'tariff_code', 'Rate_Code', 'rate_code',
        'tariff', 'RateSchedule', 'rate_schedule',
    ],
    'billing_days': [
        'Billing_Days', 'billing_days', 'Days', 'days_in_period',
        'num_days', 'bill_days',
    ],
}

# Estimated read indicators — flag these rows
_ESTIMATED_READ_INDICATORS = {
    'e', 'est', 'estimated', 'estimate', 'e1', 'e2', 'read_estimate',
    'actual_estimate', '1',  # some utilities use 1=estimated, 0=actual
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _detect_delimiter(sample: str) -> str:
    """Count semicolons vs commas across the first few lines."""
    lines = [l for l in sample.splitlines() if l.strip()][:5]
    if not lines:
        return ','
    semi = sum(l.count(';') for l in lines)
    comma = sum(l.count(',') for l in lines)
    return ';' if semi > comma else ','


def _build_column_map(headers: list[str]) -> dict[str, str]:
    """
    Build a mapping from canonical field name → actual CSV column header.

    Performs case-insensitive, whitespace-stripped matching.
    """
    # Normalise headers for comparison
    norm = {h.strip().lower(): h for h in headers}
    result: dict[str, str] = {}
    for canonical, aliases in _COLUMN_ALIASES.items():
        for alias in aliases:
            alias_norm = alias.strip().lower()
            if alias_norm in norm:
                result[canonical] = norm[alias_norm]
                break
    return result


def _get_field(row: dict, col_map: dict[str, str], canonical: str, default: Any = None) -> Any:
    """Safely fetch a value from a row using the column map."""
    col = col_map.get(canonical)
    if col is None:
        return default
    return row.get(col, default)


def _parse_float(value: str | None) -> float | None:
    """Parse a float from a string, handling commas as thousands separators."""
    if value is None:
        return None
    value = str(value).strip().replace(',', '')
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def _parse_date_flexible(value: str | None) -> date | None:
    """Parse a date string using dateutil for maximum format flexibility."""
    if not value or not str(value).strip():
        return None
    try:
        return dateutil_parser.parse(str(value).strip(), dayfirst=False).date()
    except (ValueError, OverflowError, TypeError):
        return None


# ---------------------------------------------------------------------------
# Main parser
# ---------------------------------------------------------------------------

def parse_utility_file(file_content: str | bytes) -> list[dict[str, Any]]:
    """
    Parse a utility electricity bill CSV export.

    Parameters
    ----------
    file_content : str or bytes
        Raw file content. UTF-8 and Latin-1 are both handled.

    Returns
    -------
    list of dict
        One dict per billing row. Fields match the standard ingestion
        contract used by the upload view.
    """
    # --- Decode bytes ---
    if isinstance(file_content, bytes):
        for encoding in ('utf-8-sig', 'utf-8', 'latin-1', 'cp1252'):
            try:
                file_content = file_content.decode(encoding)
                break
            except (UnicodeDecodeError, AttributeError):
                continue

    file_content = file_content.lstrip('\ufeff')

    # --- Strip comment lines (# or //) ---
    filtered_lines = [
        line for line in file_content.splitlines()
        if not line.strip().startswith('#') and not line.strip().startswith('//')
    ]
    clean_content = '\n'.join(filtered_lines)

    if not clean_content.strip():
        return []

    delimiter = _detect_delimiter(clean_content)
    reader = csv.DictReader(io.StringIO(clean_content), delimiter=delimiter)

    if reader.fieldnames is None:
        return []

    headers = list(reader.fieldnames)
    col_map = _build_column_map(headers)

    results: list[dict[str, Any]] = []

    for row_index, row in enumerate(reader):
        # Skip completely blank rows
        if not any(v and str(v).strip() for v in row.values()):
            continue

        flags: list[str] = []
        status = 'ok'

        # ---- Core fields -------------------------------------------------
        total_kwh_raw = _get_field(row, col_map, 'total_kwh', '')
        total_kwh = _parse_float(total_kwh_raw)
        if total_kwh is None:
            flags.append(f'Could not parse total_kwh: {total_kwh_raw!r}')
            status = 'error'
            total_kwh = 0.0

        start_date = _parse_date_flexible(_get_field(row, col_map, 'billing_start_date'))
        end_date = _parse_date_flexible(_get_field(row, col_map, 'billing_end_date'))

        if start_date is None:
            flags.append('Missing or unparseable billing_start_date')
            if status == 'ok':
                status = 'flagged'
        if end_date is None:
            flags.append('Missing or unparseable billing_end_date')
            if status == 'ok':
                status = 'flagged'

        # ---- Billing days ------------------------------------------------
        billing_days_raw = _get_field(row, col_map, 'billing_days')
        billing_days = _parse_float(billing_days_raw)

        if billing_days is None and start_date and end_date:
            billing_days = (end_date - start_date).days

        if billing_days is not None:
            if billing_days > 35:
                flags.append(
                    f'Billing period {billing_days:.0f} days exceeds 35 — '
                    'possible double-billing or skipped read'
                )
                if status == 'ok':
                    status = 'flagged'
            elif billing_days < 20:
                flags.append(
                    f'Billing period only {billing_days:.0f} days — '
                    'unusually short; check read date accuracy'
                )
                if status == 'ok':
                    status = 'flagged'

        # ---- Read method / estimated flag --------------------------------
        read_method = _get_field(row, col_map, 'read_method', '')
        read_method_str = str(read_method).strip().lower() if read_method else ''
        is_estimated = read_method_str in _ESTIMATED_READ_INDICATORS
        if is_estimated:
            flags.append(
                f'Estimated read ({read_method!r}) — verify consumption '
                'accuracy; consider replacing with actual read when available'
            )
            if status == 'ok':
                status = 'flagged'

        # ---- eGRID subregion lookup -------------------------------------
        egrid_raw = _get_field(row, col_map, 'egrid_subregion', '')
        egrid_key = str(egrid_raw).strip().upper() if egrid_raw else ''

        if egrid_key and egrid_key in EGRID_FACTORS:
            ef_location = EGRID_FACTORS[egrid_key]
            ef_source = f'US EPA eGRID 2023 ({egrid_key})'
        elif egrid_key in EGRID_FACTORS:
            ef_location = EGRID_FACTORS[egrid_key]
            ef_source = f'Regional grid factor ({egrid_key})'
        else:
            ef_location = EGRID_FACTORS['DEFAULT']
            ef_source = 'US EPA eGRID 2023 (US average — eGRID subregion not provided)'
            flags.append(
                'eGRID subregion not specified; using US average emission factor. '
                'Provide eGRID subregion for more accurate location-based reporting.'
            )
            if status == 'ok':
                status = 'flagged'

        # ---- Large consumption flag -------------------------------------
        if total_kwh > 500_000:
            flags.append(
                f'Very high consumption: {total_kwh:,.0f} kWh — '
                'verify meter multiplier and billing period'
            )
            if status == 'ok':
                status = 'flagged'

        # ---- Emissions calculation --------------------------------------
        emissions_location = total_kwh * ef_location
        # Market-based requires REC/PPA documentation; placeholder = location
        emissions_market = emissions_location

        # ---- Optional fields -------------------------------------------
        meter_id = _get_field(row, col_map, 'meter_id', '')
        account_number = _get_field(row, col_map, 'account_number', '')
        property_name = _get_field(row, col_map, 'property_name', '')
        peak_demand_kw = _parse_float(_get_field(row, col_map, 'peak_demand_kw'))
        tariff_code = _get_field(row, col_map, 'tariff_code', '')

        # ---- Metadata --------------------------------------------------
        metadata = {
            'meter_id':        str(meter_id).strip() if meter_id else '',
            'account_number':  str(account_number).strip() if account_number else '',
            'property_name':   str(property_name).strip() if property_name else '',
            'billing_days':    billing_days,
            'read_method':     str(read_method).strip() if read_method else '',
            'egrid_subregion': egrid_key,
            'tariff_code':     str(tariff_code).strip() if tariff_code else '',
            'peak_demand_kw':  peak_demand_kw,
            'market_based_note': (
                'Market-based equals location-based as placeholder. '
                'Provide REC, REGO, or PPA documentation to update.'
            ),
        }

        # ---- Build result dict ----------------------------------------
        raw_data: dict[str, str] = {k: str(v) for k, v in row.items()}

        results.append({
            'raw_data':                  raw_data,
            'status':                    status,
            'flags':                     flags,
            'scope':                     2,
            'category':                  'purchased_electricity',
            'activity_date':             start_date,
            'period_start':              start_date,
            'period_end':                end_date,
            'activity_value':            total_kwh,
            'activity_unit':             'kWh',
            'activity_value_normalized': total_kwh,
            'normalized_unit':           'kWh',
            'emission_factor':           ef_location,
            'emission_factor_source':    ef_source,
            'emission_factor_unit':      'kg CO2e/kWh',
            'emissions_kg_co2e':         round(emissions_location, 6),
            'emissions_location_kg_co2e': round(emissions_location, 6),
            'emissions_market_kg_co2e':   round(emissions_market, 6),
            'metadata':                  metadata,
        })

    logger.info("Utility parser processed %d rows → %d results", row_index + 1 if results else 0, len(results))
    return results
