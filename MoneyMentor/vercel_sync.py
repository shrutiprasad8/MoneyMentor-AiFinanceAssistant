import base64
import datetime
import json
import os
import zlib
from decimal import Decimal

from django.core import signing
from django.core.management import call_command
from django.db import connections

ACCOUNT_COOKIE_NAME = 'mm_acct'
DATA_COOKIE_NAME = 'mm_data'
_MIGRATED_FLAG = False


def is_vercel_ephemeral():
    return bool(os.environ.get('VERCEL')) and not (
        os.environ.get('DATABASE_URL')
        or os.environ.get('POSTGRES_URL')
        or os.environ.get('POSTGRES_PRISMA_URL')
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


def _serialize_user_data(user):
    from expenses.models import Category, Expense, ExpenseLimit
    from goals.models import Goal
    from userincome.models import Source, UserIncome
    from userpreferences.models import UserPreference

    pref = UserPreference.objects.filter(user=user).first()
    limit_obj = ExpenseLimit.objects.filter(owner=user).first()

    data = {
        'u': user.username,
        'pref': pref.currency if pref else None,
        'limit': limit_obj.daily_expense_limit if limit_obj else None,
        'sources': list(Source.objects.filter(owner=user).values_list('name', flat=True)[:20]),
        'expenses': [
            [round(float(e.amount), 2), e.date.strftime('%Y-%m-%d'), e.category, e.description[:80]]
            for e in Expense.objects.filter(owner=user).order_by('-date', '-id')[:30]
        ],
        'incomes': [
            [round(float(i.amount), 2), i.date.strftime('%Y-%m-%d'), i.source, i.description[:80]]
            for i in UserIncome.objects.filter(owner=user).order_by('-date', '-id')[:20]
        ],
        'goals': [
            [
                g.name[:60],
                g.start_date.strftime('%Y-%m-%d'),
                g.end_date.strftime('%Y-%m-%d'),
                str(g.amount_to_save),
                str(g.current_saved_amount),
            ]
            for g in Goal.objects.filter(owner=user).order_by('end_date')[:15]
        ],
    }
    raw_bytes = json.dumps(data, separators=(',', ':')).encode('utf-8')
    compressed = base64.urlsafe_b64encode(zlib.compress(raw_bytes, level=9)).decode('ascii')
    return signing.dumps(compressed, salt='mm-vercel-data')


def _restore_user_data(user, token):
    from expenses.models import Category, Expense, ExpenseLimit
    from goals.models import Goal
    from userincome.models import Source, UserIncome
    from userpreferences.models import UserPreference

    try:
        compressed = signing.loads(token, salt='mm-vercel-data', max_age=60 * 60 * 24 * 30)
        raw_bytes = zlib.decompress(base64.urlsafe_b64decode(compressed.encode('ascii')))
        data = json.loads(raw_bytes.decode('utf-8'))
    except Exception:
        return

    if data.get('u') != user.username:
        return

    if data.get('pref') and not UserPreference.objects.filter(user=user).exists():
        UserPreference.objects.create(user=user, currency=data['pref'])

    if data.get('limit') is not None and not ExpenseLimit.objects.filter(owner=user).exists():
        ExpenseLimit.objects.create(owner=user, daily_expense_limit=int(data['limit']))

    for s_name in data.get('sources', []):
        Source.objects.get_or_create(name=s_name, owner=user)

    if not Expense.objects.filter(owner=user).exists():
        for amt, d_str, cat, desc in reversed(data.get('expenses', [])):
            try:
                dt = datetime.datetime.strptime(d_str, '%Y-%m-%d').date()
                Category.objects.get_or_create(name=cat)
                Expense.objects.create(owner=user, amount=amt, date=dt, category=cat, description=desc)
            except Exception:
                pass

    if not UserIncome.objects.filter(owner=user).exists():
        for amt, d_str, src, desc in reversed(data.get('incomes', [])):
            try:
                dt = datetime.datetime.strptime(d_str, '%Y-%m-%d').date()
                Source.objects.get_or_create(name=src, owner=user)
                UserIncome.objects.create(owner=user, amount=amt, date=dt, source=src, description=desc)
            except Exception:
                pass

    if not Goal.objects.filter(owner=user).exists():
        for name, s_str, e_str, target, saved in data.get('goals', []):
            try:
                s_dt = datetime.datetime.strptime(s_str, '%Y-%m-%d').date()
                e_dt = datetime.datetime.strptime(e_str, '%Y-%m-%d').date()
                Goal.objects.create(
                    owner=user,
                    name=name,
                    start_date=s_dt,
                    end_date=e_dt,
                    amount_to_save=Decimal(target),
                    current_saved_amount=Decimal(saved),
                )
            except Exception:
                pass


class VercelEphemeralSyncMiddleware:
    """
    On Vercel without an external DB, SQLite lives in per-container /tmp.
    This ensures /tmp is migrated, restores the user's signed account & records
    on fresh containers, and updates the signed snapshot cookie after writes.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not is_vercel_ephemeral():
            return self.get_response(request)

        ensure_vercel_db_migrated()
        restored_user = None
        acct_token = request.COOKIES.get(ACCOUNT_COOKIE_NAME)
        if acct_token:
            try:
                data = signing.loads(acct_token, salt='mm-vercel-acct', max_age=60 * 60 * 24 * 30)
                from django.contrib.auth.models import User

                username = data.get('username')
                uid = data.get('id')
                if username:
                    restored_user = User.objects.filter(username=username).first()
                    if restored_user is None:
                        kwargs = {
                            'username': username,
                            'email': data.get('email', ''),
                            'password': data.get('password', ''),
                            'is_active': data.get('is_active', True),
                        }
                        if uid and not User.objects.filter(pk=uid).exists():
                            kwargs['id'] = uid
                        restored_user = User.objects.create(**kwargs)
            except Exception:
                restored_user = None

        data_token = request.COOKIES.get(DATA_COOKIE_NAME)
        if restored_user and data_token:
            _restore_user_data(restored_user, data_token)

        response = self.get_response(request)

        try:
            user = getattr(request, 'user', None)
            if (
                (request.method == 'POST' or 'delete' in request.path.lower())
                and user is not None
                and user.is_authenticated
                and response.status_code in (200, 302)
            ):
                snapshot_token = _serialize_user_data(user)
                if len(snapshot_token) < 3800:
                    response.set_cookie(
                        DATA_COOKIE_NAME,
                        snapshot_token,
                        max_age=60 * 60 * 24 * 30,
                        httponly=True,
                        samesite='Lax',
                        secure=True,
                    )
        except Exception:
            pass

        return response
