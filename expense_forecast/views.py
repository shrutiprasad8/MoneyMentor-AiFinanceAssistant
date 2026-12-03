import json
from collections import defaultdict
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils.timezone import now
from expenses.models import Expense


def _holt_linear_forecast(values, steps=30, alpha=0.35, beta=0.15):
    if not values:
        return [0.0] * steps
    if len(values) == 1:
        return [max(0.0, float(values[0]))] * steps

    level = float(values[0])
    trend = float(values[1] - values[0])
    for val in values[1:]:
        prev_level = level
        level = alpha * float(val) + (1 - alpha) * (level + trend)
        trend = beta * (level - prev_level) + (1 - beta) * trend

    return [max(0.0, level + (i + 1) * trend) for i in range(steps)]


@login_required(login_url='/authentication/login')
def forecast(request):
    expenses = Expense.objects.filter(owner=request.user).order_by('date')

    if expenses.count() < 5:
        messages.info(
            request,
            "Add at least 5 expenses to generate a 30-day expense forecast. You can also ask the AI Assistant to add expenses quickly!",
        )
        return render(request, 'expense_forecast/index.html', {'insufficient_data': True})

    daily_totals = defaultdict(float)
    cat_totals = defaultdict(float)
    for exp in expenses:
        daily_totals[exp.date] += float(exp.amount)
        cat_totals[exp.category] += float(exp.amount)

    sorted_dates = sorted(daily_totals.keys())[-60:]
    recent_values = [daily_totals[d] for d in sorted_dates]

    forecast_steps = 30
    current_date = now().date()
    forecast_dates = [current_date + timedelta(days=i + 1) for i in range(forecast_steps)]

    forecast_vals = None
    try:
        import numpy as np
        from statsmodels.tsa.arima.model import ARIMA

        if len(recent_values) >= 8 and len(set(recent_values)) > 1:
            model = ARIMA(recent_values, order=(min(5, len(recent_values) - 2), 1, 0))
            model_fit = model.fit()
            forecast_vals = [max(0.0, float(v)) for v in np.maximum(0, model_fit.forecast(steps=forecast_steps))]
    except Exception:
        forecast_vals = None

    if forecast_vals is None:
        forecast_vals = _holt_linear_forecast(recent_values, steps=forecast_steps)

    forecast_data_list = [
        {
            'Date': dt.strftime('%Y-%m-%d'),
            'DateLabel': dt.strftime('%b %d'),
            'Forecasted_Expenses': round(float(val), 2),
        }
        for dt, val in zip(forecast_dates, forecast_vals)
    ]

    total_forecasted_expenses = round(sum(forecast_vals), 2)
    daily_avg_forecast = round(total_forecasted_expenses / forecast_steps, 2)

    cat_sum = sum(cat_totals.values()) or 1.0
    category_forecasts = {
        cat: round((val / cat_sum) * total_forecasted_expenses, 2)
        for cat, val in sorted(cat_totals.items(), key=lambda x: x[1], reverse=True)
    }

    context = {
        'forecast_data': forecast_data_list,
        'total_forecasted_expenses': total_forecasted_expenses,
        'daily_avg_forecast': daily_avg_forecast,
        'category_forecasts': category_forecasts,
        'hist_labels_json': json.dumps([d.strftime('%b %d') for d in sorted_dates]),
        'hist_values_json': json.dumps([round(float(v), 2) for v in recent_values]),
        'forecast_labels_json': json.dumps([r['DateLabel'] for r in forecast_data_list]),
        'forecast_values_json': json.dumps([r['Forecasted_Expenses'] for r in forecast_data_list]),
    }
    return render(request, 'expense_forecast/index.html', context)
