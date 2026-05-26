"""
URL configuration for Breathe ESG.

API routes are served under /api/.
All other non-static routes fall through to the React SPA index.html
so that client-side routing works correctly.
"""

from django.contrib import admin
from django.urls import path, include, re_path
from django.views.generic import TemplateView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('api.urls')),
    # Serve React SPA for all non-api, non-admin, non-static routes.
    # The regex negative lookahead ensures we don't intercept Django's own paths.
    re_path(
        r'^(?!api/)(?!admin/)(?!static/).*$',
        TemplateView.as_view(template_name='index.html'),
    ),
]
