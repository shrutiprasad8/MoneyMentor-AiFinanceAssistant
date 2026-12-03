"""
WSGI config for MoneyMentor project.
"""

import os
import ssl
ssl._create_default_https_context = ssl._create_unverified_context

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'MoneyMentor.settings')

application = get_wsgi_application()

if os.environ.get('VERCEL'):
    try:
        from django.core.management import call_command
        call_command('migrate', interactive=False, verbosity=0)
    except Exception:
        pass

app = application
