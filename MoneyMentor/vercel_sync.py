import os
from django.core import signing
from django.core.management import call_command
from django.db import connections

ACCOUNT_COOKIE_NAME = 'mm_acct'
_MIGRATED_FLAG = False


def is_vercel_ephemeral():
    return bool(os.environ.get('VERCEL')) and not (
        os.environ.get('DATABASE_URL') or os.environ.get('POSTGRES_URL')
    )


def ensure_vercel_db_migrated():
    global _MIGRATED_FLAG
    if _MIGRATED_FLAG:
        return
    try:
        conn = connections['default']
        existing_tables = conn.introspection.table_names()
        if 'auth_user' not in existing_tables or 'assistant_assistantmessage' not in existing_tables:
            call_command('migrate', interactive=False, verbosity=0)
        _MIGRATED_FLAG = True
    except Exception:
        try:
            call_command('migrate', interactive=False, verbosity=0)
            _MIGRATED_FLAG = True
        except Exception:
            pass


def set_account_cookie(response, user):
    if not is_vercel_ephemeral() or not user or not user.is_authenticated:
        return response
    payload = {
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'password': user.password,
        'is_active': user.is_active,
    }
    token = signing.dumps(payload, salt='mm-vercel-acct')
    response.set_cookie(
        ACCOUNT_COOKIE_NAME,
        token,
        max_age=60 * 60 * 24 * 30,
        httponly=True,
        samesite='Lax',
        secure=True,
    )
    return response


class VercelEphemeralSyncMiddleware:
    """
    On Vercel without an external DB, SQLite lives in per-container /tmp.
    This ensures /tmp is migrated and restores the caller's signed PBKDF2-hashed
    user record if a request lands on a fresh serverless container.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if is_vercel_ephemeral():
            ensure_vercel_db_migrated()
            token = request.COOKIES.get(ACCOUNT_COOKIE_NAME)
            if token:
                try:
                    data = signing.loads(token, salt='mm-vercel-acct', max_age=60 * 60 * 24 * 30)
                    from django.contrib.auth.models import User

                    username = data.get('username')
                    uid = data.get('id')
                    if username and not User.objects.filter(username=username).exists():
                        kwargs = {
                            'username': username,
                            'email': data.get('email', ''),
                            'password': data.get('password', ''),
                            'is_active': data.get('is_active', True),
                        }
                        if uid and not User.objects.filter(pk=uid).exists():
                            kwargs['id'] = uid
                        User.objects.create(**kwargs)
                except Exception:
                    pass

        return self.get_response(request)
