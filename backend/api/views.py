"""
API views for Breathe ESG.

All views (except login) require TokenAuthentication and IsAuthenticated.
All querysets are scoped to request.user.organization to enforce multi-tenancy.

Endpoints:
  POST   /api/auth/login/            — obtain token
  POST   /api/auth/logout/           — delete token
  GET    /api/auth/me/               — current user info
  POST   /api/uploads/               — upload & parse a file
  GET    /api/uploads/list/          — list DataSources for org
  GET    /api/uploads/<pk>/          — retrieve DataSource
  GET    /api/records/               — list EmissionRecords (filterable)
  GET    /api/records/<pk>/          — retrieve EmissionRecord detail
  PATCH  /api/records/<pk>/          — update EmissionRecord (not if locked)
  POST   /api/records/<pk>/approve/  — approve a record
  POST   /api/records/<pk>/flag/     — flag a record with a reason
  POST   /api/records/<pk>/lock/     — lock an approved record
  POST   /api/records/bulk_approve/  — bulk approve by IDs
  GET    /api/dashboard/             — summary aggregation
  GET    /api/audit/                 — recent audit events for org
"""

import logging
from datetime import datetime

from django.contrib.auth import authenticate
from django.db.models import F, FloatField, Sum, Value
from django.db.models.functions import Coalesce, TruncMonth
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.models import DataSource
from emissions.models import AuditEvent, EmissionRecord, RawRecord

from .serializers import (
    AuditEventSerializer,
    DataSourceSerializer,
    EmissionRecordDetailSerializer,
    EmissionRecordListSerializer,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Auth views
# ---------------------------------------------------------------------------

@api_view(['POST'])
@permission_classes([AllowAny])
def login_view(request):
    """
    POST /api/auth/login/
    Body: { "username": "...", "password": "..." }
    Returns: { "token": "...", "user_id": ..., "username": "...", "organization": "..." }
    """
    username = request.data.get('username', '').strip()
    password = request.data.get('password', '')

    if not username or not password:
        return Response(
            {'error': 'Username and password are required.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user = authenticate(request, username=username, password=password)
    if user is None:
        return Response(
            {'error': 'Invalid credentials.'},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    token, _ = Token.objects.get_or_create(user=user)
    return Response({
        'token':        token.key,
        'user_id':      user.pk,
        'username':     user.username,
        'email':        user.email,
        'first_name':   user.first_name,
        'last_name':    user.last_name,
        'is_staff':     user.is_staff,
        'organization': str(user.organization) if user.organization else None,
        'org_slug':     user.organization.slug if user.organization else None,
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout_view(request):
    """DELETE the user's auth token, effectively logging them out."""
    try:
        request.user.auth_token.delete()
    except Token.DoesNotExist:
        pass
    return Response({'detail': 'Logged out successfully.'}, status=status.HTTP_200_OK)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def me_view(request):
    """Return current user's profile information."""
    user = request.user
    return Response({
        'user_id':      user.pk,
        'username':     user.username,
        'email':        user.email,
        'first_name':   user.first_name,
        'last_name':    user.last_name,
        'is_staff':     user.is_staff,
        'organization': str(user.organization) if user.organization else None,
        'org_slug':     user.organization.slug if user.organization else None,
    })


# ---------------------------------------------------------------------------
# Upload view — parses the uploaded file and creates DB records
# ---------------------------------------------------------------------------

class UploadView(APIView):
    """
    POST /api/uploads/

    Accepts multipart/form-data with:
      - file        : the CSV/flat file to ingest
      - source_type : one of 'sap', 'utility', 'travel'

    Runs the appropriate parser, persists RawRecord + EmissionRecord rows,
    creates a 'created' AuditEvent for each emission record, and returns
    the completed DataSource object.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        org = user.organization

        if org is None:
            return Response(
                {'error': 'Your account is not linked to an organisation.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        uploaded_file = request.FILES.get('file')
        source_type = request.data.get('source_type', '').strip().lower()

        if uploaded_file is None:
            return Response({'error': 'No file provided.'}, status=status.HTTP_400_BAD_REQUEST)

        if source_type not in ('sap', 'utility', 'travel'):
            return Response(
                {'error': f'Invalid source_type: {source_type!r}. Choose sap, utility, or travel.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # --- Create DataSource record (status=processing) ---
        ds = DataSource.objects.create(
            organization=org,
            source_type=source_type,
            file_name=uploaded_file.name,
            uploaded_by=user,
            status='processing',
        )

        try:
            file_bytes = uploaded_file.read()
            parsed_rows = self._parse(source_type, file_bytes)
        except Exception as exc:
            logger.exception("Parsing failed for DataSource %d", ds.pk)
            ds.status = 'failed'
            ds.error_detail = str(exc)
            ds.save(update_fields=['status', 'error_detail'])
            return Response(
                {'error': f'File parsing failed: {exc}', 'data_source_id': ds.pk},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        # --- Persist rows ---
        row_count = success_count = error_count = flag_count = 0

        for idx, row in enumerate(parsed_rows):
            row_count += 1
            row_status = row.get('status', 'ok')

            raw = RawRecord.objects.create(
                data_source=ds,
                row_index=idx,
                raw_data=row.get('raw_data', {}),
                parse_status=row_status if row_status in ('ok', 'error', 'skipped') else 'ok',
                parse_error='; '.join(row.get('flags', [])),
            )

            if row_status == 'skipped':
                continue  # Don't create emission records for skipped rows

            if row_status == 'error':
                error_count += 1
                continue

            if row.get('scope') is None:
                # Explicitly skipped by parser (non-fuel material, wrong movement type, etc.)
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
                        'file_name':   uploaded_file.name,
                        'row_index':   idx,
                        'flags':       row.get('flags', []),
                    },
                )

                if row_status == 'flagged':
                    flag_count += 1
                else:
                    success_count += 1

            except Exception as exc:
                logger.exception("Failed to create EmissionRecord for row %d", idx)
                error_count += 1

        # --- Finalise DataSource ---
        ds.status = 'failed' if error_count == row_count else 'completed'
        ds.row_count = row_count
        ds.success_count = success_count
        ds.error_count = error_count
        ds.flag_count = flag_count
        ds.save(update_fields=['status', 'row_count', 'success_count', 'error_count', 'flag_count'])

        return Response(DataSourceSerializer(ds).data, status=status.HTTP_201_CREATED)

    @staticmethod
    def _parse(source_type: str, file_bytes: bytes) -> list:
        """Route to the correct parser based on source_type."""
        if source_type == 'sap':
            from ingestion.sap_parser import parse_sap_file
            return parse_sap_file(file_bytes)
        elif source_type == 'utility':
            from ingestion.utility_parser import parse_utility_file
            return parse_utility_file(file_bytes)
        elif source_type == 'travel':
            from ingestion.travel_parser import parse_travel_file
            return parse_travel_file(file_bytes)
        raise ValueError(f"Unknown source_type: {source_type}")


# ---------------------------------------------------------------------------
# DataSource views
# ---------------------------------------------------------------------------

class DataSourceListView(generics.ListAPIView):
    """GET /api/uploads/list/ — list all DataSources for the user's organisation."""

    serializer_class = DataSourceSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        org = self.request.user.organization
        if org is None:
            return DataSource.objects.none()
        return DataSource.objects.filter(organization=org).select_related('uploaded_by')


class DataSourceDetailView(generics.RetrieveAPIView):
    """GET /api/uploads/<pk>/ — retrieve a single DataSource."""

    serializer_class = DataSourceSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        org = self.request.user.organization
        if org is None:
            return DataSource.objects.none()
        return DataSource.objects.filter(organization=org)


# ---------------------------------------------------------------------------
# EmissionRecord views
# ---------------------------------------------------------------------------

class EmissionRecordListView(generics.ListAPIView):
    """
    GET /api/records/

    Supports query filters:
      ?status=pending|flagged|approved|locked
      ?scope=1|2|3
      ?source_type=sap|utility|travel
      ?category=fuel_combustion|purchased_electricity|...
    """

    serializer_class = EmissionRecordListSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        org = self.request.user.organization
        if org is None:
            return EmissionRecord.objects.none()

        qs = EmissionRecord.objects.filter(organization=org).select_related(
            'data_source', 'raw_record'
        )

        # Apply optional filters from query params
        status_filter = self.request.query_params.get('status')
        if status_filter:
            qs = qs.filter(status=status_filter)

        scope_filter = self.request.query_params.get('scope')
        if scope_filter:
            try:
                qs = qs.filter(scope=int(scope_filter))
            except ValueError:
                pass

        source_type_filter = self.request.query_params.get('source_type')
        if source_type_filter:
            qs = qs.filter(data_source__source_type=source_type_filter)

        category_filter = self.request.query_params.get('category')
        if category_filter:
            qs = qs.filter(category=category_filter)

        return qs


class EmissionRecordDetailView(generics.RetrieveUpdateAPIView):
    """
    GET  /api/records/<pk>/ — full detail with raw source data + audit trail
    PATCH /api/records/<pk>/ — update fields (rejected if status='locked')
    """

    serializer_class = EmissionRecordDetailSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        org = self.request.user.organization
        if org is None:
            return EmissionRecord.objects.none()
        return EmissionRecord.objects.filter(organization=org).select_related(
            'data_source', 'raw_record', 'edited_by', 'locked_by'
        ).prefetch_related('audit_events__actor')

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.status == 'locked':
            return Response(
                {'error': 'This record is locked and cannot be edited.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        # Track edit metadata before delegating to parent update
        partial = kwargs.pop('partial', True)  # default PATCH behaviour
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)

        # Capture previous values for audit log
        old_values = {
            field: getattr(instance, field)
            for field in serializer.validated_data.keys()
            if hasattr(instance, field)
        }

        # Set edit tracking fields
        serializer.save(
            is_edited=True,
            edited_by=request.user,
            edited_at=timezone.now(),
        )

        AuditEvent.objects.create(
            emission_record=instance,
            actor=request.user,
            action='edited',
            detail={
                'fields_changed': list(serializer.validated_data.keys()),
                'previous_values': {k: str(v) for k, v in old_values.items()},
            },
        )

        return Response(serializer.data)


# ---------------------------------------------------------------------------
# Record action endpoints
# ---------------------------------------------------------------------------

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def approve_record(request, pk):
    """POST /api/records/<pk>/approve/ — set status to 'approved'."""
    try:
        record = EmissionRecord.objects.get(
            pk=pk, organization=request.user.organization
        )
    except EmissionRecord.DoesNotExist:
        return Response({'error': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)

    if record.status == 'locked':
        return Response(
            {'error': 'Locked records cannot be re-approved.'},
            status=status.HTTP_403_FORBIDDEN,
        )

    record.status = 'approved'
    record.flag_reason = ''
    record.save(update_fields=['status', 'flag_reason', 'updated_at'])

    AuditEvent.objects.create(
        emission_record=record,
        actor=request.user,
        action='approved',
        detail={'previous_status': record.status},
    )

    return Response({'detail': 'Record approved.', 'id': record.pk})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def flag_record(request, pk):
    """POST /api/records/<pk>/flag/ — set status to 'flagged' with a reason."""
    try:
        record = EmissionRecord.objects.get(
            pk=pk, organization=request.user.organization
        )
    except EmissionRecord.DoesNotExist:
        return Response({'error': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)

    if record.status == 'locked':
        return Response(
            {'error': 'Locked records cannot be flagged.'},
            status=status.HTTP_403_FORBIDDEN,
        )

    reason = request.data.get('reason', '').strip()
    if not reason:
        return Response(
            {'error': 'A flag reason is required.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    record.status = 'flagged'
    record.flag_reason = reason
    record.save(update_fields=['status', 'flag_reason', 'updated_at'])

    AuditEvent.objects.create(
        emission_record=record,
        actor=request.user,
        action='flagged',
        detail={'reason': reason},
    )

    return Response({'detail': 'Record flagged.', 'id': record.pk})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def lock_record(request, pk):
    """
    POST /api/records/<pk>/lock/

    Only approved records can be locked. Locking is irreversible via the API
    (requires admin intervention to unlock).
    """
    try:
        record = EmissionRecord.objects.get(
            pk=pk, organization=request.user.organization
        )
    except EmissionRecord.DoesNotExist:
        return Response({'error': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)

    if record.status != 'approved':
        return Response(
            {'error': f'Only approved records can be locked. Current status: {record.status!r}.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    now = timezone.now()
    record.status = 'locked'
    record.locked_by = request.user
    record.locked_at = now
    record.save(update_fields=['status', 'locked_by', 'locked_at', 'updated_at'])

    AuditEvent.objects.create(
        emission_record=record,
        actor=request.user,
        action='locked',
        detail={'locked_at': now.isoformat()},
    )

    return Response({'detail': 'Record locked.', 'id': record.pk})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def bulk_approve(request):
    """
    POST /api/records/bulk_approve/
    Body: { "ids": [1, 2, 3, ...] }

    Approves all non-locked records from the provided ID list that belong
    to the user's organisation.
    """
    ids = request.data.get('ids', [])
    if not isinstance(ids, list) or not ids:
        return Response(
            {'error': 'Provide a non-empty list of record IDs.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    org = request.user.organization
    records = EmissionRecord.objects.filter(
        pk__in=ids,
        organization=org,
    ).exclude(status='locked')

    approved_ids = []
    for record in records:
        record.status = 'approved'
        record.flag_reason = ''
        record.save(update_fields=['status', 'flag_reason', 'updated_at'])

        AuditEvent.objects.create(
            emission_record=record,
            actor=request.user,
            action='approved',
            detail={'bulk': True},
        )
        approved_ids.append(record.pk)

    return Response({
        'detail': f'{len(approved_ids)} record(s) approved.',
        'approved_ids': approved_ids,
    })


# ---------------------------------------------------------------------------
# Dashboard summary
# ---------------------------------------------------------------------------

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def dashboard_summary(request):
    """
    GET /api/dashboard/

    Returns aggregated metrics for the user's organisation:
      - total_emissions_kg / total_emissions_t
      - status_counts (pending, flagged, approved, locked)
      - by_scope  [{scope, emissions_kg}]
      - by_source [{source_type, label, emissions_kg}]
      - by_month  [{month, scope1, scope2, scope3}] (last 12 months)
      - upload_count, record_count
    """
    org = request.user.organization
    if org is None:
        return Response({
            'total_emissions_kg': 0.0, 'total_emissions_t': 0.0,
            'status_counts': {}, 'by_scope': [], 'by_source': [],
            'by_month': [], 'upload_count': 0, 'record_count': 0,
        })

    qs = EmissionRecord.objects.filter(organization=org)

    # ---- Totals ---------------------------------------------------------
    total_kg = qs.aggregate(
        total=Coalesce(Sum('emissions_kg_co2e'), Value(0.0), output_field=FloatField())
    )['total']

    # ---- Status counts --------------------------------------------------
    status_counts = {'pending': 0, 'flagged': 0, 'approved': 0, 'locked': 0}
    for row in qs.values('status').annotate(count=Sum(Value(1))):
        status_counts[row['status']] = row['count']

    # ---- By scope -------------------------------------------------------
    by_scope_raw = (
        qs.values('scope')
        .annotate(emissions_kg=Coalesce(Sum('emissions_kg_co2e'), Value(0.0), output_field=FloatField()))
        .order_by('scope')
    )
    by_scope = [
        {'scope': row['scope'], 'emissions_kg': round(row['emissions_kg'], 3)}
        for row in by_scope_raw
    ]

    # ---- By source type -------------------------------------------------
    source_labels = dict(DataSource.SOURCE_TYPES)
    by_source_raw = (
        qs.values('data_source__source_type')
        .annotate(emissions_kg=Coalesce(Sum('emissions_kg_co2e'), Value(0.0), output_field=FloatField()))
        .order_by('data_source__source_type')
    )
    by_source = [
        {
            'source_type':  row['data_source__source_type'],
            'label':        source_labels.get(row['data_source__source_type'], row['data_source__source_type']),
            'emissions_kg': round(row['emissions_kg'], 3),
        }
        for row in by_source_raw
    ]

    # ---- By month × scope (last 12 months) -----------------------------
    from django.db.models import Case, When
    monthly_raw = (
        qs.filter(activity_date__isnull=False)
        .annotate(month=TruncMonth('activity_date'))
        .values('month', 'scope')
        .annotate(emissions_kg=Coalesce(Sum('emissions_kg_co2e'), Value(0.0), output_field=FloatField()))
        .order_by('month', 'scope')
    )

    # Pivot into {month_str: {scope1, scope2, scope3}}
    month_pivot: dict[str, dict] = {}
    for row in monthly_raw:
        month_str = row['month'].strftime('%Y-%m') if row['month'] else 'unknown'
        if month_str not in month_pivot:
            month_pivot[month_str] = {'month': month_str, 'scope1': 0.0, 'scope2': 0.0, 'scope3': 0.0}
        scope_key = f"scope{row['scope']}"
        if scope_key in month_pivot[month_str]:
            month_pivot[month_str][scope_key] += round(row['emissions_kg'], 3)

    by_month = sorted(month_pivot.values(), key=lambda x: x['month'])

    # ---- Counts ---------------------------------------------------------
    upload_count = DataSource.objects.filter(organization=org).count()
    record_count = qs.count()

    return Response({
        'total_emissions_kg':  round(total_kg, 3),
        'total_emissions_t':   round(total_kg / 1000, 6),
        'status_counts':       status_counts,
        'by_scope':            by_scope,
        'by_source':           by_source,
        'by_month':            by_month,
        'upload_count':        upload_count,
        'record_count':        record_count,
    })


# ---------------------------------------------------------------------------
# Audit event list
# ---------------------------------------------------------------------------

class AuditEventListView(generics.ListAPIView):
    """
    GET /api/audit/

    Returns the last 500 audit events across all records for the user's
    organisation. Ordered by most recent first.
    """

    serializer_class = AuditEventSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        org = self.request.user.organization
        if org is None:
            return AuditEvent.objects.none()
        return (
            AuditEvent.objects.filter(emission_record__organization=org)
            .select_related('actor', 'emission_record')
            .order_by('-timestamp')[:500]
        )
