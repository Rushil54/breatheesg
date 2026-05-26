"""
Admin registration for the emissions app.
"""

from django.contrib import admin

from .models import AuditEvent, EmissionRecord, RawRecord


@admin.register(RawRecord)
class RawRecordAdmin(admin.ModelAdmin):
    list_display = ('id', 'data_source', 'row_index', 'parse_status')
    list_filter = ('parse_status', 'data_source__source_type')
    search_fields = ('data_source__file_name', 'parse_error')
    readonly_fields = ('raw_data',)


@admin.register(EmissionRecord)
class EmissionRecordAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'organization', 'scope', 'category', 'activity_date',
        'activity_value', 'activity_unit', 'emissions_kg_co2e',
        'status', 'is_edited', 'created_at',
    )
    list_filter = ('scope', 'category', 'status', 'organization', 'is_edited')
    search_fields = (
        'organization__name', 'data_source__file_name',
        'metadata', 'flag_reason',
    )
    readonly_fields = (
        'created_at', 'updated_at', 'locked_at', 'locked_by',
        'edited_at', 'edited_by',
    )
    date_hierarchy = 'activity_date'

    fieldsets = (
        ('Classification', {
            'fields': ('organization', 'data_source', 'raw_record', 'scope', 'category'),
        }),
        ('Time Period', {
            'fields': ('activity_date', 'period_start', 'period_end'),
        }),
        ('Activity', {
            'fields': (
                'activity_value', 'activity_unit',
                'activity_value_normalized', 'normalized_unit',
            ),
        }),
        ('Emission Factor', {
            'fields': ('emission_factor', 'emission_factor_source', 'emission_factor_unit'),
        }),
        ('Calculated Emissions', {
            'fields': (
                'emissions_kg_co2e',
                'emissions_location_kg_co2e',
                'emissions_market_kg_co2e',
            ),
        }),
        ('Review Workflow', {
            'fields': ('status', 'flag_reason'),
        }),
        ('Edit & Lock Tracking', {
            'fields': (
                'is_edited', 'edited_by', 'edited_at',
                'locked_by', 'locked_at',
            ),
        }),
        ('Metadata', {
            'fields': ('metadata', 'created_at', 'updated_at'),
        }),
    )


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ('id', 'emission_record', 'actor', 'action', 'timestamp')
    list_filter = ('action',)
    search_fields = ('actor__username', 'emission_record__id')
    readonly_fields = ('timestamp', 'detail')
