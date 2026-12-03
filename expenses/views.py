import datetime
import json
from datetime import date, timedelta
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.core.paginator import Paginator
from django.db.models import Sum
from django.db.models.functions import TruncMonth
from django.http import HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from goals.models import Goal
from userincome.models import Source, UserIncome
from userpreferences.models import UserPreference

from .ml import predict_expense_category, update_expense_dataset
from .models import Category, Expense, ExpenseLimit


@login_required(login_url='/authentication/login')
def dashboard(request):
    user = request.user
    today = datetime.date.today()
    first_of_month = today.replace(day=1)
    prev_month_end = first_of_month - timedelta(days=1)
    prev_month_start = prev_month_end.replace(day=1)

    expenses_qs = Expense.objects.filter(owner=user)
    income_qs = UserIncome.objects.filter(owner=user)
    goals_qs = Goal.objects.filter(owner=user)

    month_spent = expenses_qs.filter(date__gte=first_of_month, date__lte=today).aggregate(Sum('amount'))['amount__sum'] or 0
    prev_month_spent = expenses_qs.filter(date__gte=prev_month_start, date__lte=prev_month_end).aggregate(Sum('amount'))['amount__sum'] or 0

    month_income = income_qs.filter(date__gte=first_of_month, date__lte=today).aggregate(Sum('amount'))['amount__sum'] or 0
    prev_month_income = income_qs.filter(date__gte=prev_month_start, date__lte=prev_month_end).aggregate(Sum('amount'))['amount__sum'] or 0

    total_expenses = expenses_qs.aggregate(Sum('amount'))['amount__sum'] or 0
    total_income = income_qs.aggregate(Sum('amount'))['amount__sum'] or 0
    net_balance = total_income - total_expenses
    month_net = month_income - month_spent

    # Percentage deltas
    if prev_month_spent > 0:
        spent_delta = round(((month_spent - prev_month_spent) / prev_month_spent) * 100, 1)
    else:
        spent_delta = 0.0

    if prev_month_income > 0:
        income_delta = round(((month_income - prev_month_income) / prev_month_income) * 100, 1)
    else:
        income_delta = 0.0

    # Savings rate & Expense gauge ratio
    if month_income > 0:
        savings_rate = round(max(0.0, ((month_income - month_spent) / month_income) * 100), 1)
        expense_ratio = round(min(100.0, (month_spent / month_income) * 100), 1)
    elif total_income > 0:
        savings_rate = round(max(0.0, ((total_income - total_expenses) / total_income) * 100), 1)
        expense_ratio = round(min(100.0, (total_expenses / total_income) * 100), 1)
    else:
        savings_rate = 0.0
        expense_ratio = 0.0 if total_expenses == 0 else 100.0

    # Last 7 days mini bars for "Spent this month" card
    mini_bars = []
    max_day_val = 1.0
    day_totals = []
    for offset in range(5, -1, -1):
        d = today - timedelta(days=offset)
        val = expenses_qs.filter(date=d).aggregate(Sum('amount'))['amount__sum'] or 0
        day_totals.append((d.strftime('%a'), val))
        if val > max_day_val:
            max_day_val = val
    for label, val in day_totals:
        pct = int(max(14, round((val / max_day_val) * 100))) if val > 0 else 16
        mini_bars.append({'label': label, 'amount': round(val, 2), 'height': pct, 'active': val > 0})

    # Monthly cashflow series (last 8 months) for main chart
    chart_labels = []
    chart_income = []
    chart_expenses = []
    y = today.year
    m = today.month
    months_list = []
    for _ in range(8):
        months_list.append((y, m))
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    months_list.reverse()

    for yr, mo in months_list:
        chart_labels.append(datetime.date(yr, mo, 1).strftime('%b'))
        inc_val = income_qs.filter(date__year=yr, date__month=mo).aggregate(Sum('amount'))['amount__sum'] or 0
        exp_val = expenses_qs.filter(date__year=yr, date__month=mo).aggregate(Sum('amount'))['amount__sum'] or 0
        chart_income.append(round(inc_val, 2))
        chart_expenses.append(round(exp_val, 2))

    # Recent transfers / activity (expenses + incomes merged)
    recent_transactions = []
    for exp in expenses_qs.order_by('-date', '-id')[:5]:
        recent_transactions.append({
            'type': 'expense',
            'title': exp.description or exp.category,
            'subtitle': f'{exp.category.title()} • {exp.date.strftime("%b %d, %Y")}',
            'amount': round(exp.amount, 2),
            'date': exp.date,
            'id': exp.id,
        })
    for inc in income_qs.order_by('-date', '-id')[:5]:
        recent_transactions.append({
            'type': 'income',
            'title': inc.description or inc.source,
            'subtitle': f'{inc.source.title()} • {inc.date.strftime("%b %d, %Y")}',
            'amount': round(inc.amount, 2),
            'date': inc.date,
            'id': inc.id,
        })
    recent_transactions.sort(key=lambda x: x['date'], reverse=True)
    recent_transactions = recent_transactions[:4]

    # Daily limit
    limit_obj = ExpenseLimit.objects.filter(owner=user).first()
    daily_limit = limit_obj.daily_expense_limit if limit_obj else 5000
    today_spent = get_expense_of_day(user)

    # Top category this month
    top_cat = (
        expenses_qs.filter(date__gte=first_of_month, date__lte=today)
        .values('category')
        .annotate(total=Sum('amount'))
        .order_by('-total')
        .first()
    )

    # Primary goal
    primary_goal = goals_qs.order_by('end_date').first()
    primary_goal_progress = primary_goal.calculate_progress() if primary_goal else None

    context = {
        'month_spent': round(month_spent, 2),
        'month_income': round(month_income, 2),
        'month_net': round(month_net, 2),
        'total_expenses': round(total_expenses, 2),
        'total_income': round(total_income, 2),
        'net_balance': round(net_balance, 2),
        'spent_delta': spent_delta,
        'income_delta': income_delta,
        'savings_rate': savings_rate,
        'expense_ratio': expense_ratio,
        'mini_bars': mini_bars,
        'chart_labels_json': json.dumps(chart_labels),
        'chart_income_json': json.dumps(chart_income),
        'chart_expenses_json': json.dumps(chart_expenses),
        'recent_transactions': recent_transactions,
        'expenses_count': expenses_qs.count(),
        'income_count': income_qs.count(),
        'goals_count': goals_qs.count(),
        'sources_count': Source.objects.filter(owner=user).count(),
        'daily_limit': daily_limit,
        'today_spent': round(today_spent, 2),
        'top_category': top_cat,
        'primary_goal': primary_goal,
        'primary_goal_progress': primary_goal_progress,
    }
    return render(request, 'dashboard/index.html', context)


@login_required(login_url='/authentication/login')
def search_expenses(request):
    if request.method == 'POST':
        search_str = json.loads(request.body).get('searchText', '')
        expenses = (
            Expense.objects.filter(amount__istartswith=search_str, owner=request.user)
            | Expense.objects.filter(date__istartswith=search_str, owner=request.user)
            | Expense.objects.filter(description__icontains=search_str, owner=request.user)
            | Expense.objects.filter(category__icontains=search_str, owner=request.user)
        ).distinct().order_by('-date', '-id')
        data = list(expenses.values())
        return JsonResponse(data, safe=False)
    return JsonResponse([], safe=False)


@login_required(login_url='/authentication/login')
def index(request):
    categories = Category.objects.all()
    expenses = Expense.objects.filter(owner=request.user).order_by('-date', '-id')

    sort_order = request.GET.get('sort')
    if sort_order == 'amount_asc':
        expenses = expenses.order_by('amount')
    elif sort_order == 'amount_desc':
        expenses = expenses.order_by('-amount')
    elif sort_order == 'date_asc':
        expenses = expenses.order_by('date')
    elif sort_order == 'date_desc':
        expenses = expenses.order_by('-date')

    paginator = Paginator(expenses, 8)
    page_number = request.GET.get('page')
    page_obj = Paginator.get_page(paginator, page_number)
    try:
        currency = UserPreference.objects.get(user=request.user).currency
    except UserPreference.DoesNotExist:
        currency = None

    total_amount = expenses.aggregate(Sum('amount'))['amount__sum'] or 0
    total = page_obj.paginator.num_pages
    context = {
        'expenses': expenses,
        'categories': categories,
        'page_obj': page_obj,
        'currency': currency,
        'total': total,
        'total_amount': round(total_amount, 2),
        'sort_order': sort_order,
    }
    return render(request, 'expenses/index.html', context)


@login_required(login_url='/authentication/login')
def add_expense(request):
    categories = Category.objects.all()
    today_str = datetime.date.today().strftime('%Y-%m-%d')
    context = {
        'categories': categories,
        'values': request.POST,
        'today_str': today_str,
    }
    if request.method == 'GET':
        return render(request, 'expenses/add_expense.html', context)

    if request.method == 'POST':
        amount = request.POST.get('amount', '').strip()
        date_str = request.POST.get('expense_date', '').strip() or today_str
        description = request.POST.get('description', '').strip()
        predicted_category = request.POST.get('category', '').strip()

        if not amount:
            messages.error(request, 'Amount is required')
            return render(request, 'expenses/add_expense.html', context)

        try:
            amount_val = float(amount)
            if amount_val <= 0:
                messages.error(request, 'Amount must be greater than zero')
                return render(request, 'expenses/add_expense.html', context)
        except ValueError:
            messages.error(request, 'Amount must be a valid number')
            return render(request, 'expenses/add_expense.html', context)

        if not description:
            messages.error(request, 'Description is required')
            return render(request, 'expenses/add_expense.html', context)

        if not predicted_category:
            predicted_category = predict_expense_category(description)

        initial_predicted_category = request.POST.get('initial_predicted_category', '').strip()
        if initial_predicted_category and predicted_category != initial_predicted_category:
            try:
                update_expense_dataset(description, predicted_category)
            except Exception:
                pass

        try:
            parsed_date = datetime.datetime.strptime(date_str, '%Y-%m-%d').date()
            today = datetime.date.today()

            if parsed_date > today:
                messages.error(request, 'Date cannot be in the future')
                return render(request, 'expenses/add_expense.html', context)

            user = request.user
            expense_limits = ExpenseLimit.objects.filter(owner=user)
            daily_expense_limit = expense_limits.first().daily_expense_limit if expense_limits.exists() else 5000

            total_expenses_today = get_expense_of_day(user) + amount_val
            if parsed_date == today and total_expenses_today > daily_expense_limit:
                try:
                    if user.email:
                        subject = 'Daily Expense Limit Exceeded'
                        message = (
                            f'Hello {user.username},\n\n'
                            f'Your expenses for today ({total_expenses_today:.2f}) have exceeded your daily expense limit ({daily_expense_limit}).'
                        )
                        send_mail(subject, message, settings.EMAIL_HOST_USER, [user.email], fail_silently=True)
                except Exception:
                    pass
                messages.warning(request, 'Your expenses for today exceed your daily expense limit')

            Expense.objects.create(
                owner=request.user,
                amount=amount_val,
                date=parsed_date,
                category=predicted_category,
                description=description,
            )
            messages.success(request, 'Expense saved successfully')
            return redirect('expenses')
        except ValueError:
            messages.error(request, 'Invalid date format')
            return render(request, 'expenses/add_expense.html', context)


@login_required(login_url='/authentication/login')
def expense_edit(request, id):
    expense = get_object_or_404(Expense, pk=id, owner=request.user)
    categories = Category.objects.all()
    context = {
        'expense': expense,
        'values': expense,
        'categories': categories,
    }
    if request.method == 'GET':
        return render(request, 'expenses/edit-expense.html', context)
    if request.method == 'POST':
        amount = request.POST.get('amount', '').strip()
        date_str = request.POST.get('expense_date', '').strip()
        description = request.POST.get('description', '').strip()
        category = request.POST.get('category', '').strip()

        if not amount:
            messages.error(request, 'Amount is required')
            return render(request, 'expenses/edit-expense.html', context)

        try:
            amount_val = float(amount)
        except ValueError:
            messages.error(request, 'Amount must be a valid number')
            return render(request, 'expenses/edit-expense.html', context)

        if not description:
            messages.error(request, 'Description is required')
            return render(request, 'expenses/edit-expense.html', context)

        try:
            parsed_date = datetime.datetime.strptime(date_str, '%Y-%m-%d').date()
            today = datetime.date.today()

            if parsed_date > today:
                messages.error(request, 'Date cannot be in the future')
                return render(request, 'expenses/edit-expense.html', context)

            expense.owner = request.user
            expense.amount = amount_val
            expense.date = parsed_date
            expense.category = category or expense.category
            expense.description = description
            expense.save()
            messages.success(request, 'Expense saved successfully')
            return redirect('expenses')
        except ValueError:
            messages.error(request, 'Invalid date format')
            return render(request, 'expenses/edit-expense.html', context)


@login_required(login_url='/authentication/login')
def delete_expense(request, id):
    expense = get_object_or_404(Expense, pk=id, owner=request.user)
    expense.delete()
    messages.success(request, 'Expense removed')
    return redirect('expenses')


@login_required(login_url='/authentication/login')
def expense_category_summary(request):
    todays_date = datetime.date.today()
    six_months_ago = todays_date - datetime.timedelta(days=30 * 6)
    expenses = Expense.objects.filter(
        owner=request.user,
        date__gte=six_months_ago,
        date__lte=todays_date,
    )
    finalrep = {}
    for item in expenses:
        finalrep[item.category] = finalrep.get(item.category, 0) + item.amount
    return JsonResponse({'expense_category_data': finalrep}, safe=False)


@login_required(login_url='/authentication/login')
def stats_view(request):
    todays_date = datetime.date.today()
    six_months_ago = todays_date - datetime.timedelta(days=30 * 6)
    expenses = Expense.objects.filter(
        owner=request.user,
        date__gte=six_months_ago,
        date__lte=todays_date,
    )
    category_totals = {}
    total_6m = 0
    for item in expenses:
        category_totals[item.category] = category_totals.get(item.category, 0) + item.amount
        total_6m += item.amount

    sorted_categories = sorted(category_totals.items(), key=lambda x: x[1], reverse=True)
    category_breakdown = [
        {
            'name': name,
            'amount': round(val, 2),
            'percentage': round((val / total_6m) * 100, 1) if total_6m > 0 else 0,
        }
        for name, val in sorted_categories
    ]
    return render(request, 'expenses/stats.html', {
        'category_breakdown': category_breakdown,
        'total_6m': round(total_6m, 2),
        'expense_count': expenses.count(),
    })


@login_required(login_url='/authentication/login')
def set_expense_limit(request):
    if request.method == 'POST':
        daily_expense_limit = request.POST.get('daily_expense_limit')
        if daily_expense_limit:
            existing_limit = ExpenseLimit.objects.filter(owner=request.user).first()
            if existing_limit:
                existing_limit.daily_expense_limit = int(float(daily_expense_limit))
                existing_limit.save()
            else:
                ExpenseLimit.objects.create(owner=request.user, daily_expense_limit=int(float(daily_expense_limit)))
            messages.success(request, 'Daily Expense Limit Updated Successfully!')
        return HttpResponseRedirect('/preferences/')
    return HttpResponseRedirect('/preferences/')


def get_expense_of_day(user):
    current_date = date.today()
    expenses = Expense.objects.filter(owner=user, date=current_date)
    return sum(expense.amount for expense in expenses)
