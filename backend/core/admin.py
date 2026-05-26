"""
Admin registration for the core app.
"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import CustomUser, DataSource, Organization


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'created_at')
    search_fields = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    """Extends the built-in UserAdmin with the organization field."""

    list_display = ('username', 'email', 'first_name', 'last_name', 'organization', 'is_staff')
    list_filter = ('organization', 'is_staff', 'is_superuser', 'is_active')
    search_fields = ('username', 'email', 'first_name', 'last_name')

    # Add the organization field to the existing UserAdmin fieldsets.
    fieldsets = UserAdmin.fieldsets + (
        ('Organisation', {'fields': ('organization',)}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Organisation', {'fields': ('organization',)}),
    )


@admin.register(DataSource)
class DataSourceAdmin(admin.ModelAdmin):
    list_display = (
        'file_name', 'source_type', 'organization', 'uploaded_by',
        'uploaded_at', 'status', 'row_count', 'success_count',
        'error_count', 'flag_count',
    )
    list_filter = ('source_type', 'status', 'organization')
    search_fields = ('file_name', 'organization__name', 'uploaded_by__username')
    readonly_fields = ('uploaded_at',)
