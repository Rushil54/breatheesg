"""
DRF serializers for Breathe ESG API.
"""

from rest_framework import serializers

from core.models import DataSource
from emissions.models import AuditEvent, EmissionRecord, RawRecord


class DataSourceSerializer(serializers.ModelSerializer):
    """Full DataSource representation, used for upload responses and list views."""

    uploaded_by = serializers.StringRelatedField()
    source_type_display = serializers.CharField(
        source='get_source_type_display', read_only=True
    )

    class Meta:
        model = DataSource
        fields = '__all__'


class AuditEventSerializer(serializers.ModelSerializer):
    """Audit trail entry."""

    actor = serializers.StringRelatedField()

    class Meta:
        model = AuditEvent
        fields = '__all__'


class EmissionRecordListSerializer(serializers.ModelSerializer):
    """
    Compact serializer used in list views.

    Includes denormalised source type and file name for display convenience,
    avoiding N+1 queries when the caller uses select_related.
    """

    source_type = serializers.CharField(source='data_source.source_type', read_only=True)
    source_file = serializers.CharField(source='data_source.file_name', read_only=True)
    category_display = serializers.CharField(source='get_category_display', read_only=True)

    class Meta:
        model = EmissionRecord
        fields = [
            'id',
            'scope',
            'category',
            'category_display',
            'activity_date',
            'period_start',
            'period_end',
            'activity_value',
            'activity_unit',
            'emissions_kg_co2e',
            'status',
            'flag_reason',
            'source_type',
            'source_file',
            'metadata',
            'created_at',
            'is_edited',
        ]


class EmissionRecordDetailSerializer(serializers.ModelSerializer):
    """
    Full serializer for detail / update views.

    Includes the linked raw source row and full audit trail.
    The raw_data field is pulled from the related RawRecord to give
    reviewers access to the original source values.
    """

    source_type = serializers.CharField(source='data_source.source_type', read_only=True)
    source_file = serializers.CharField(source='data_source.file_name', read_only=True)
    category_display = serializers.CharField(source='get_category_display', read_only=True)
    edited_by = serializers.StringRelatedField()
    locked_by = serializers.StringRelatedField()
    raw_data = serializers.SerializerMethodField()
    audit_events = AuditEventSerializer(many=True, read_only=True)

    def get_raw_data(self, obj: EmissionRecord):
        """Return the verbatim parsed row from the linked RawRecord."""
        if obj.raw_record:
            return obj.raw_record.raw_data
        return None

    class Meta:
        model = EmissionRecord
        fields = '__all__'
        # These are read-only computed / derived fields; prevent accidental writes.
        read_only_fields = [
            'organization', 'data_source', 'raw_record', 'scope',
            'created_at', 'updated_at', 'locked_by', 'locked_at',
            'edited_at',
        ]
