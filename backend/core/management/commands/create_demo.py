import os
from pathlib import Path
from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import Organization, CustomUser, DataSource
from emissions.models import EmissionRecord, RawRecord, AuditEvent
from ingestion.sap_parser import parse_sap_file
from ingestion.utility_parser import parse_utility_file
from ingestion.travel_parser import parse_travel_file

class Command(BaseCommand):
    help = 'Creates demo data and loads sample CSV files'

    @transaction.atomic
    def handle(self, *args, **options):
        # 1. Create Organization
        org, _ = Organization.objects.get_or_create(
            slug='acme-manufacturing',
            defaults={'name': 'Acme Manufacturing'}
        )

        # 2. Create Analyst User
        analyst, created = CustomUser.objects.get_or_create(
            username='analyst',
            defaults={
                'email': 'analyst@acmemfg.com',
                'first_name': 'Alex',
                'last_name': 'Chen',
                'organization': org
            }
        )
        if created:
            analyst.set_password('breathe2024')
            analyst.save()

        # 3. Create Admin User
        admin_user, admin_created = CustomUser.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@breatheesg.com',
                'is_staff': True,
                'is_superuser': True,
                'organization': org
            }
        )
        if admin_created:
            admin_user.set_password('breatheadmin')
            admin_user.save()

        self.stdout.write(self.style.SUCCESS('Demo users created: analyst/breathe2024 | admin/breatheadmin'))

        # Load sample data
        base_dir = Path(__file__).resolve().parent.parent.parent.parent.parent
        sample_data_dir = base_dir / 'sample_data'
        
        if not sample_data_dir.exists():
            self.stdout.write(self.style.WARNING(f"Sample data directory not found at {sample_data_dir}"))
            return
            
        self.load_file(analyst, org, sample_data_dir / 'sample_sap_fuel_mb51.csv', 'sap', parse_sap_file)
        self.load_file(analyst, org, sample_data_dir / 'sample_utility_bills.csv', 'utility', parse_utility_file)
        self.load_file(analyst, org, sample_data_dir / 'sample_travel_concur.csv', 'travel', parse_travel_file)
        
        self.stdout.write(self.style.SUCCESS('Successfully loaded sample data.'))
        
    def load_file(self, user, org, filepath, source_type, parse_fn):
        if not filepath.exists():
            self.stdout.write(self.style.WARNING(f"File not found: {filepath}"))
            return
            
        filename = filepath.name
        # Check if already loaded
        if DataSource.objects.filter(file_name=filename, organization=org).exists():
            self.stdout.write(f"File {filename} already loaded. Skipping.")
            return
            
        with open(filepath, 'rb') as f:
            file_bytes = f.read()
            
        parsed_rows = parse_fn(file_bytes)
        
        ds = DataSource.objects.create(
            organization=org,
            source_type=source_type,
            file_name=filename,
            uploaded_by=user,
            status='completed',
            row_count=len(parsed_rows)
        )
        
        success_count = 0
        error_count = 0
        flag_count = 0
        
        for idx, row in enumerate(parsed_rows):
            row_status = row.get('status', 'ok')
            
            raw = RawRecord.objects.create(
                data_source=ds,
                row_index=idx,
                raw_data=row.get('raw_data', {}),
                parse_status=row_status if row_status in ('ok', 'error', 'skipped') else 'ok',
                parse_error='; '.join(row.get('flags', [])),
            )
            
            if row_status == 'skipped':
                continue
                
            if row_status == 'error':
                error_count += 1
                continue
                
            if row.get('scope') is None:
                continue
                
            try:
                er = EmissionRecord.objects.create(
                    organization=org,
                    data_source=ds,
                    raw_record=raw,
                    scope=row['scope'],
                    category=row['category'],
                    period_start=row.get('period_start') or row.get('activity_date'),
                    period_end=row.get('period_end') or row.get('activity_date'),
                    activity_date=row.get('activity_date'),
                    activity_value=row.get('activity_value', 0.0),
                    activity_unit=row.get('activity_unit', ''),
                    activity_value_normalized=row.get('activity_value_normalized'),
                    normalized_unit=row.get('normalized_unit', ''),
                    emission_factor=row.get('emission_factor', 0.0),
                    emission_factor_source=row.get('emission_factor_source', ''),
                    emission_factor_unit=row.get('emission_factor_unit', ''),
                    emissions_kg_co2e=row.get('emissions_kg_co2e', 0.0),
                    emissions_location_kg_co2e=row.get('emissions_location_kg_co2e'),
                    emissions_market_kg_co2e=row.get('emissions_market_kg_co2e'),
                    status='flagged' if row_status == 'flagged' else 'pending',
                    flag_reason='; '.join(row.get('flags', [])),
                    metadata=row.get('metadata', {}),
                )
                
                AuditEvent.objects.create(
                    emission_record=er,
                    actor=user,
                    action='created',
                    detail={
                        'source_type': source_type,
                        'file_name': filename,
                        'row_index': idx,
                        'flags': row.get('flags', []),
                    },
                )
                
                if row_status == 'flagged':
                    flag_count += 1
                else:
                    success_count += 1
                    
            except Exception as exc:
                self.stdout.write(self.style.ERROR(f"Error saving record row {idx}: {exc}"))
                error_count += 1
                
        ds.success_count = success_count
        ds.error_count = error_count
        ds.flag_count = flag_count
        ds.save(update_fields=['success_count', 'error_count', 'flag_count'])
        self.stdout.write(self.style.SUCCESS(f"Loaded {filename}: {success_count} success, {flag_count} flagged, {error_count} errors."))
