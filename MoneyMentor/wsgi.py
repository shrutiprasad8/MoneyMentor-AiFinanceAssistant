"""
WSGI config for MoneyMentor project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/4.2/howto/deployment/wsgi/
"""

import os
import ssl
ssl._create_default_https_context = ssl._create_unverified_context

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'MoneyMentor.settings')

application = get_wsgi_application()
