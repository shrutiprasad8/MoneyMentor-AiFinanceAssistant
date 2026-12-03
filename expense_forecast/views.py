import json
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils.timezone import now
from statsmodels.tsa.arima.model import ARIMA
from expenses.models import Expense


@login_required(login_url='/authentication/login')
def forecast(request):
    expenses = Expense.objects.filter(owner=request.user).order_by('date')

    if expenses.count() < 5:
        messages.info(
            request,
            "Add at least 5 expenses to generate a 30-day ARIMA expense forecast. You can also ask the AI Assistant to add expenses quickly!",
        )
        return render(request, 'expense_forecast/index.html', {'insufficient_data': True})

    raw_df = pd.DataFrame({
        'Date': pd.to_datetime([expense.date for expense in expenses]),
        'Expenses': [float(expense.amount) for expense in expenses],
        'Category': [expense.category for expense in expenses],
    })

    daily_series = raw_df.groupby('Date')['Expenses'].sum().sort_index()
    recent_daily = daily_series.tail(60)

    forecast_steps = 30
    current_date = now().date()
    next_day = pd.Timestamp(current_date) + pd.DateOffset(days=1)
    forecast_index = pd.date_range(start=next_day, periods=forecast_steps, freq='D')

    try:
        if len(recent_daily) >= 8 and recent_daily.nunique() > 1:
            model = ARIMA(recent_daily.values, order=(min(5, len(recent_daily) - 2), 1, 0))
            model_fit = model.fit()
            forecast_vals = np.maximum(0, model_fit.forecast(steps=forecast_steps))
        else:
            avg_val = float(recent_daily.mean())
            forecast_vals = np.full(forecast_steps, avg_val)
    except Exception:
        avg_val = float(recent_daily.mean())
        forecast_vals = np.full(forecast_steps, avg_val)

    forecast_data_list = [
        {
            'Date': dt.strftime('%Y-%m-%d'),
            'DateLabel': dt.strftime('%b %d'),
            'Forecasted_Expenses': round(float(val), 2),
        }
        for dt, val in zip(forecast_index, forecast_vals)
    ]

    total_forecasted_expenses = round(float(np.sum(forecast_vals)), 2)
    daily_avg_forecast = round(float(np.mean(forecast_vals)), 2)

    # Category share scaled to forecasted total
    cat_totals = raw_df.groupby('Category')['Expenses'].sum()
    cat_sum = float(cat_totals.sum()) or 1.0
    category_forecasts = {
        cat: round((float(val) / cat_sum) * total_forecasted_expenses, 2)
        for cat, val in cat_totals.sort_values(ascending=False).items()
    }

    # Generate matplotlib plot too (kept for compatibility)
    try:
        plt.figure(figsize=(10, 4.5))
        plt.plot(recent_daily.index, recent_daily.values, label='Historical Daily Spend', color='#141517', linewidth=2)
        plt.plot(forecast_index, forecast_vals, label='30-Day Forecast', color='#4f7261', linewidth=2.2, linestyle='--')
        plt.fill_between(forecast_index, forecast_vals, color='#4f7261', alpha=0.12)
        plt.xlabel('Date')
        plt.ylabel('Expenses')
        plt.title('Expense Forecast for Next 30 Days')
        plt.legend()
        plt.tight_layout()
        plot_dir = os.path.join(settings.BASE_DIR, 'static', 'img')
        os.makedirs(plot_dir, exist_ok=True)
        plt.savefig(os.path.join(plot_dir, 'forecast_plot.png'))
        plt.close()
    except Exception:
        pass

    context = {
        'forecast_data': forecast_data_list,
        'total_forecasted_expenses': total_forecasted_expenses,
        'daily_avg_forecast': daily_avg_forecast,
        'category_forecasts': category_forecasts,
        'hist_labels_json': json.dumps([d.strftime('%b %d') for d in recent_daily.index]),
        'hist_values_json': json.dumps([round(float(v), 2) for v in recent_daily.values]),
        'forecast_labels_json': json.dumps([r['DateLabel'] for r in forecast_data_list]),
        'forecast_values_json': json.dumps([r['Forecasted_Expenses'] for r in forecast_data_list]),
    }
    return render(request, 'expense_forecast/index.html', context)
