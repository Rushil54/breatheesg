"""
Emissions data models for Breathe ESG.

  RawRecord       → verbatim parsed row, immutable source of truth
  EmissionRecord  → calculated, reviewable emission entry
  AuditEvent      → full audit trail for every status change
"""

from django.db import models
from core.models import CustomUser, DataSource, Organization


class RawRecord(models.Model):
    """
    Stores the raw parsed row exactly as it came from the source file.

    This is the immutable source of truth. EmissionRecord values can be
    manually corrected, but the original data is always preserved here.
    """

    PARSE_STATUS_CHOICES = [
        ('ok', 'OK'),
        ('error', 'Parse Error'),
        ('skipped', 'Skipped'),
    ]

    data_source = models.ForeignKey(
        DataSource,
        on_delete=models.CASCADE,
        related_name='raw_records',
    )
    row_index = models.IntegerField(help_text='0-based row index in the source file')
    raw_data = models.JSONField(help_text='Verbatim parsed row as a key-value dict')
    parse_status = models.CharField(
        max_length=20,
        choices=PARSE_STATUS_CHOICES,
        default='ok',
    )
    parse_error = models.TextField(blank=True)

    class Meta:
        ordering = ['row_index']

    def __str__(self):
        return f"Row {self.row_index} of {self.data_source}"


class EmissionRecord(models.Model):
    """
    A single calculated greenhouse-gas emission entry.

    Links back to its RawRecord source and carries the full audit chain.
    Scope 2 records carry both location-based and market-based figures.
    """

    SCOPE_CHOICES = [
        (1, 'Scope 1'),
        (2, 'Scope 2'),
        (3, 'Scope 3'),
    ]

    CATEGORY_CHOICES = [
        ('fuel_combustion', 'Fuel Combustion'),
        ('purchased_electricity', 'Purchased Electricity'),
        ('business_travel_air', 'Business Travel - Air'),
        ('business_travel_hotel', 'Business Travel - Hotel'),
        ('business_travel_ground', 'Business Travel - Ground'),
    ]

    STATUS_CHOICES = [
        ('pending', 'Pending Review'),
        ('flagged', 'Flagged'),
        ('approved', 'Approved'),
        ('locked', 'Locked'),
    ]

    # Relationships
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name='emission_records',
    )
    data_source = models.ForeignKey(
        DataSource,
        on_delete=models.CASCADE,
        related_name='emission_records',
    )
    raw_record = models.OneToOneField(
        RawRecord,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='emission_record',
    )

    # Classification
    scope = models.IntegerField(choices=SCOPE_CHOICES)
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES)

    # Time period
    period_start = models.DateField(null=True, blank=True)
    period_end = models.DateField(null=True, blank=True)
    activity_date = models.DateField(null=True, blank=True)

    # Activity data
    activity_value = models.FloatField()
    activity_unit = models.CharField(max_length=20)
    activity_value_normalized = models.FloatField(null=True, blank=True)
    normalized_unit = models.CharField(max_length=20, blank=True)

    # Emission factor
    emission_factor = models.FloatField()
    emission_factor_source = models.CharField(max_length=200)
    emission_factor_unit = models.CharField(max_length=100)

    # Calculated emissions
    emissions_kg_co2e = models.FloatField()
    emissions_location_kg_co2e = models.FloatField(
        null=True, blank=True,
        help_text='Scope 2 location-based figure',
    )
    emissions_market_kg_co2e = models.FloatField(
        null=True, blank=True,
        help_text='Scope 2 market-based figure (requires REC/PPA documentation)',
    )

    # Review workflow
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    flag_reason = models.TextField(blank=True)

    # Edit tracking
    is_edited = models.BooleanField(default=False)
    edited_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='edited_records',
    )
    edited_at = models.DateTimeField(null=True, blank=True)

    # Lock tracking
    locked_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='locked_records',
    )
    locked_at = models.DateTimeField(null=True, blank=True)

    # Flexible extra data (plant code, meter ID, airport codes, etc.)
    metadata = models.JSONField(default=dict)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return (
            f"Scope {self.scope} | {self.category} | "
            f"{self.emissions_kg_co2e:.2f} kg CO2e"
        )


class AuditEvent(models.Model):
    """
    Immutable log entry for every status change or comment on an EmissionRecord.

    Supports full regulatory audit trails — never deleted or modified.
    """

    ACTION_CHOICES = [
        ('created', 'Created'),
        ('approved', 'Approved'),
        ('flagged', 'Flagged'),
        ('locked', 'Locked'),
        ('edited', 'Edited'),
        ('comment', 'Comment'),
    ]

    emission_record = models.ForeignKey(
        EmissionRecord,
        on_delete=models.CASCADE,
        related_name='audit_events',
    )
    actor = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        related_name='audit_events',
    )
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    timestamp = models.DateTimeField(auto_now_add=True)
    detail = models.JSONField(default=dict, help_text='Arbitrary context: old/new values, reasons, etc.')

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.action} by {self.actor} on record {self.emission_record_id}"
