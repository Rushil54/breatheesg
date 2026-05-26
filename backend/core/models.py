"""
Core models for Breathe ESG.

Defines the multi-tenant foundation:
  - Organization  → top-level tenant
  - CustomUser    → extends AbstractUser with org FK
  - DataSource    → tracks every uploaded file and its ingestion status
"""

from django.contrib.auth.models import AbstractUser
from django.db import models


class Organization(models.Model):
    """A tenant organisation that owns all its users and data."""

    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class CustomUser(AbstractUser):
    """Extends Django's AbstractUser with an organisation relationship."""

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='users',
    )

    def __str__(self):
        return self.username


class DataSource(models.Model):
    """
    Represents a single uploaded file.

    Tracks metadata (who, when, what kind), processing counters, and
    the overall ingestion status. Immutable once status='locked'.
    """

    SOURCE_TYPES = [
        ('sap', 'SAP Fuel & Procurement'),
        ('utility', 'Utility Electricity'),
        ('travel', 'Corporate Travel'),
    ]

    STATUS_CHOICES = [
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name='data_sources',
    )
    source_type = models.CharField(max_length=20, choices=SOURCE_TYPES)
    file_name = models.CharField(max_length=255)
    uploaded_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        related_name='uploads',
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='processing')

    # Ingestion counters — updated at the end of parsing.
    row_count = models.IntegerField(default=0)
    success_count = models.IntegerField(default=0)
    error_count = models.IntegerField(default=0)
    flag_count = models.IntegerField(default=0)

    # Optional detail for failed/partially-failed uploads.
    error_detail = models.TextField(blank=True)

    class Meta:
        ordering = ['-uploaded_at']

    def __str__(self):
        return f"{self.source_type}: {self.file_name}"
