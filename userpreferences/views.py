import json
import os

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from expenses.models import ExpenseLimit
from .models import UserPreference


def _load_currencies():
    currency_data = []
    file_path = os.path.join(settings.BASE_DIR, 'currencies.json')
    if os.path.exists(file_path):
        with open(file_path, 'r', encoding='utf-8') as json_file:
            data = json.load(json_file)
            for k, v in data.items():
                currency_data.append({'name': k, 'value': v})
    return currency_data


@login_required(login_url='/authentication/login')
def index(request):
    daily_expense_limit, _ = ExpenseLimit.objects.get_or_create(
        owner=request.user,
        defaults={'daily_expense_limit': 5000},
    )
    user_preferences = UserPreference.objects.filter(user=request.user).first()
    currency_data = _load_currencies()

    if request.method == 'POST':
        currency = (request.POST.get('currency') or '').strip()
        if not currency:
            messages.error(request, 'Please select a currency before saving.')
            return redirect('preferences')

        if user_preferences:
            user_preferences.currency = currency
            user_preferences.save()
        else:
            user_preferences = UserPreference.objects.create(user=request.user, currency=currency)

        messages.success(request, 'Currency preference saved successfully!')
        return redirect('preferences')

    return render(
        request,
        'preferences/index.html',
        {
            'currencies': currency_data,
            'user_preferences': user_preferences,
            'daily_expense_limit': daily_expense_limit.daily_expense_limit,
        },
    )
