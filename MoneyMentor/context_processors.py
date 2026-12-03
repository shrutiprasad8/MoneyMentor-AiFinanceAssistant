import datetime
from django.db.models import Sum
from userpreferences.models import UserPreference
from expenses.models import Expense, ExpenseLimit
from goals.models import Goal

CURRENCY_SYMBOLS = {
    'INR': '₹',
    'USD': '$',
    'EUR': '€',
    'GBP': '£',
    'JPY': '¥',
    'CNY': '¥',
    'AUD': 'A$',
    'CAD': 'C$',
    'CHF': 'CHF ',
    'SGD': 'S$',
    'AED': 'AED ',
    'SAR': 'SAR ',
    'KRW': '₩',
    'RUB': '₽',
    'BRL': 'R$',
    'ZAR': 'R',
}


def get_currency_info(user):
    code = 'INR'
    if user and user.is_authenticated:
        pref = UserPreference.objects.filter(user=user).first()
        if pref and pref.currency:
            code = pref.currency.split(' - ')[0].strip().upper()
    symbol = CURRENCY_SYMBOLS.get(code, f'{code} ')
    return code, symbol


def global_context(request):
    user = getattr(request, 'user', None)
    code, symbol = get_currency_info(user)
    if not user or not user.is_authenticated:
        return {
            'currency_code': code,
            'currency_symbol': symbol,
            'nav_today_spent': 0,
            'nav_daily_limit': 5000,
            'nav_limit_exceeded': False,
            'nav_active_goals': 0,
        }

    today = datetime.date.today()
    today_spent = Expense.objects.filter(owner=user, date=today).aggregate(Sum('amount'))['amount__sum'] or 0
    limit_obj = ExpenseLimit.objects.filter(owner=user).first()
    daily_limit = limit_obj.daily_expense_limit if limit_obj else 5000
    active_goals = Goal.objects.filter(owner=user).count()

    return {
        'currency_code': code,
        'currency_symbol': symbol,
        'nav_today_spent': round(today_spent, 2),
        'nav_daily_limit': daily_limit,
        'nav_limit_exceeded': today_spent > daily_limit,
        'nav_active_goals': active_goals,
    }
