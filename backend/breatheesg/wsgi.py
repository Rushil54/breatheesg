"""
WSGI config for Breathe ESG.

WhiteNoise wraps the application to serve static files directly from the
WSGI server without requiring a separate Nginx/CDN configuration.
"""

import os
from pathlib import Path

from django.core.wsgi import get_wsgi_application
from whitenoise import WhiteNoise

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'breatheesg.settings')

application = get_wsgi_application()

# Wrap with WhiteNoise so static files are served in production without a
# separate web server. Only activate when the staticfiles directory exists
# (i.e. after `collectstatic` has been run).
BASE_DIR = Path(__file__).resolve().parent.parent
static_dir = BASE_DIR / 'staticfiles'
if static_dir.exists():
    application = WhiteNoise(application, root=str(static_dir))
