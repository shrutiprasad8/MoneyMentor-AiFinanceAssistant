import csv
import json
from datetime import date, datetime, timedelta
from io import BytesIO

import openpyxl
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Sum
from django.db.models.functions import ExtractMonth
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import get_template
from django.utils import timezone
from xhtml2pdf import pisa

from expenses.models import Expense
from userpreferences.models import UserPreference

from .models import Source, UserIncome


@login_required(login_url='/authentication/login')
def search_income(request):
    if request.method == 'POST':
        search_str = json.loads(request.body).get('searchText', '')
        income = (
            UserIncome.objects.filter(amount__istartswith=search_str, owner=request.user)
            | UserIncome.objects.filter(date__istartswith=search_str, owner=request.user)
            | UserIncome.objects.filter(description__icontains=search_str, owner=request.user)
            | UserIncome.objects.filter(source__icontains=search_str, owner=request.user)
        ).distinct().order_by('-date', '-id')
        return JsonResponse(list(income.values()), safe=False)
    return JsonResponse([], safe=False)


@login_required(login_url='/authentication/login')
def index(request):
    categories = Source.objects.filter(owner=request.user)
    income = UserIncome.objects.filter(owner=request.user).order_by('-date', '-id')

    sort_order = request.GET.get('sort')
    if sort_order == 'amount_asc':
        income = income.order_by('amount')
    elif sort_order == 'amount_desc':
        income = income.order_by('-amount')
    elif sort_order == 'date_asc':
        income = income.order_by('date')
    elif sort_order == 'date_desc':
        income = income.order_by('-date')

    paginator = Paginator(income, 8)
    page_number = request.GET.get('page')
    page_obj = Paginator.get_page(paginator, page_number)
    try:
        currency = UserPreference.objects.get(user=request.user).currency
    except UserPreference.DoesNotExist:
        currency = None

    total_amount = income.aggregate(Sum('amount'))['amount__sum'] or 0
    total = page_obj.paginator.num_pages
    context = {
        'income': income,
        'categories': categories,
        'page_obj': page_obj,
        'currency': currency,
        'total': total,
        'total_amount': round(total_amount, 2),
        'sort_order': sort_order,
    }
    return render(request, 'income/index.html', context)


@login_required(login_url='/authentication/login')
def add_income(request):
    sources = Source.objects.filter(owner=request.user)
    if not sources.exists():
        for default_src in ['Salary', 'Freelancing', 'Business', 'Investment', 'Other']:
            Source.objects.get_or_create(name=default_src, owner=request.user)
        sources = Source.objects.filter(owner=request.user)

    today_str = date.today().strftime('%Y-%m-%d')
    context = {
        'sources': sources,
        'values': request.POST,
        'today_str': today_str,
    }
    if request.method == 'GET':
        return render(request, 'income/add_income.html', context)

    if request.method == 'POST':
        amount = request.POST.get('amount', '').strip()
        date_str = request.POST.get('income_date', '').strip() or today_str
        description = request.POST.get('description', '').strip()
        source = request.POST.get('source', '').strip() or 'Other'

        if not amount:
            messages.error(request, 'Amount is required')
            return render(request, 'income/add_income.html', context)

        try:
            amount_val = float(amount)
            if amount_val <= 0:
                messages.error(request, 'Amount must be greater than zero')
                return render(request, 'income/add_income.html', context)
        except ValueError:
            messages.error(request, 'Amount must be a valid number')
            return render(request, 'income/add_income.html', context)

        if not description:
            messages.error(request, 'Description is required')
            return render(request, 'income/add_income.html', context)

        try:
            parsed_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            today = datetime.now().date()

            if parsed_date > today:
                messages.error(request, 'Date cannot be in the future')
                return render(request, 'income/add_income.html', context)

            Source.objects.get_or_create(name=source, owner=request.user)
            UserIncome.objects.create(
                owner=request.user,
                amount=amount_val,
                date=parsed_date,
                source=source,
                description=description,
            )
            messages.success(request, 'Income saved successfully')
            return redirect('income')
        except ValueError:
            messages.error(request, 'Invalid date format')
            return render(request, 'income/add_income.html', context)


@login_required(login_url='/authentication/login')
def income_edit(request, id):
    income = get_object_or_404(UserIncome, pk=id, owner=request.user)
    sources = Source.objects.filter(owner=request.user)
    context = {
        'income': income,
        'values': income,
        'sources': sources,
    }
    if request.method == 'GET':
        return render(request, 'income/edit_income.html', context)
    if request.method == 'POST':
        amount = request.POST.get('amount', '').strip()
        date_str = request.POST.get('income_date', '').strip()
        description = request.POST.get('description', '').strip()
        source = request.POST.get('source', '').strip()

        if not amount:
            messages.error(request, 'Amount is required')
            return render(request, 'income/edit_income.html', context)

        try:
            amount_val = float(amount)
        except ValueError:
            messages.error(request, 'Amount must be a valid number')
            return render(request, 'income/edit_income.html', context)

        if not description:
            messages.error(request, 'Description is required')
            return render(request, 'income/edit_income.html', context)

        try:
            parsed_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            today = datetime.now().date()

            if parsed_date > today:
                messages.error(request, 'Date cannot be in the future')
                return render(request, 'income/edit_income.html', context)

            income.amount = amount_val
            income.date = parsed_date
            income.source = source or income.source
            income.description = description
            income.save()
            messages.success(request, 'Income saved successfully')
            return redirect('income')
        except ValueError:
            messages.error(request, 'Invalid date format')
            return render(request, 'income/edit_income.html', context)


@login_required(login_url='/authentication/login')
def delete_income(request, id):
    income = get_object_or_404(UserIncome, pk=id, owner=request.user)
    income.delete()
    messages.success(request, 'Income record removed')
    return redirect('income')


@login_required(login_url='/authentication/login')
def income_summary(request):
    user = request.user
    today = timezone.now().date()
    one_week_ago = today - timedelta(days=7)

    daily_income = user.userincome_set.filter(date=today).aggregate(Sum('amount'))['amount__sum'] or 0
    weekly_income = user.userincome_set.filter(date__range=[one_week_ago, today]).aggregate(Sum('amount'))['amount__sum'] or 0
    monthly_income = user.userincome_set.filter(date__year=today.year, date__month=today.month).aggregate(Sum('amount'))['amount__sum'] or 0
    yearly_income = user.userincome_set.filter(date__year=today.year).aggregate(Sum('amount'))['amount__sum'] or 0

    source_breakdown = (
        user.userincome_set.values('source')
        .annotate(total=Sum('amount'))
        .order_by('-total')
    )

    context = {
        'daily_income': round(daily_income, 2),
        'weekly_income': round(weekly_income, 2),
        'monthly_income': round(monthly_income, 2),
        'yearly_income': round(yearly_income, 2),
        'source_breakdown': source_breakdown,
    }
    return render(request, 'income/dashboard.html', context)


@login_required(login_url='/authentication/login')
def monthly_income_data(request):
    current_year = datetime.now().year
    monthly_income_list = [0] * 12

    monthly_data = (
        UserIncome.objects
        .filter(owner=request.user, date__year=current_year)
        .annotate(month=ExtractMonth('date'))
        .values('month')
        .annotate(total_income=Sum('amount'))
        .order_by('month')
    )

    for item in monthly_data:
        month_index = item['month'] - 1
        monthly_income_list[month_index] = round(item['total_income'], 2)

    return JsonResponse({'monthly_income_data': monthly_income_list})


@login_required(login_url='/authentication/login')
def get_monthly_income(request):
    today = date.today()
    first_day_of_year = today.replace(month=1, day=1)
    last_day_of_year = today.replace(month=12, day=31)

    monthly_data = [0] * 12
    income_data = UserIncome.objects.filter(
        date__range=(first_day_of_year, last_day_of_year),
        owner=request.user,
    ).values('date', 'amount')

    for entry in income_data:
        month = entry['date'].month - 1
        monthly_data[month] += entry['amount']

    return JsonResponse({'monthly_data': monthly_data})


def render_to_pdf(template_path, context_dict):
    template = get_template(template_path)
    html = template.render(context_dict)
    result = BytesIO()
    pdf = pisa.pisaDocument(BytesIO(html.encode("UTF-8")), result)
    if not pdf.err:
        response = HttpResponse(result.getvalue(), content_type="application/pdf")
        response["Content-Disposition"] = 'attachment; filename="expense_report.pdf"'
        return response
    return HttpResponse("Error rendering PDF", status=400)


@login_required(login_url='/authentication/login')
def export_pdf(request):
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    incomes = UserIncome.objects.filter(owner=request.user, date__range=[start_date, end_date])
    expenses = Expense.objects.filter(owner=request.user, date__range=[start_date, end_date])

    total_income = incomes.aggregate(Sum('amount'))['amount__sum'] or 0
    total_expense = expenses.aggregate(Sum('amount'))['amount__sum'] or 0
    savings = total_income - total_expense

    context = {
        'incomes': incomes,
        'expenses': expenses,
        'total_income': round(total_income, 2),
        'total_expense': round(total_expense, 2),
        'savings': round(savings, 2),
        'start_date': start_date,
        'end_date': end_date,
    }
    return render_to_pdf('income/pdf_template.html', context)


@login_required(login_url='/authentication/login')
def report(request):
    today = date.today()
    first_of_month = today.replace(day=1).strftime('%Y-%m-%d')
    return render(request, 'income/report.html', {
        'report_generated': False,
        'default_start': first_of_month,
        'default_end': today.strftime('%Y-%m-%d'),
    })


@login_required(login_url='/authentication/login')
def generate_report(request):
    if request.method == "POST":
        start_date = request.POST.get('start_date')
        end_date = request.POST.get('end_date')
        user = request.user

        if not start_date or not end_date or start_date > end_date:
            messages.error(request, "Start date cannot be greater than end date.")
            return redirect('report')

        incomes = UserIncome.objects.filter(owner=user, date__range=[start_date, end_date]).order_by('-date')
        expenses = Expense.objects.filter(owner=user, date__range=[start_date, end_date]).order_by('-date')

        total_income = incomes.aggregate(Sum('amount'))['amount__sum'] or 0
        total_expense = expenses.aggregate(Sum('amount'))['amount__sum'] or 0
        savings = total_income - total_expense

        context = {
            'incomes': incomes,
            'expenses': expenses,
            'total_income': round(total_income, 2),
            'total_expense': round(total_expense, 2),
            'savings': round(savings, 2),
            'start_date': start_date,
            'end_date': end_date,
            'default_start': start_date,
            'default_end': end_date,
            'report_generated': True,
        }
        return render(request, 'income/report.html', context)
    return redirect('report')


@login_required(login_url='/authentication/login')
def export_csv(request):
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    incomes = UserIncome.objects.filter(owner=request.user, date__range=[start_date, end_date])
    expenses = Expense.objects.filter(owner=request.user, date__range=[start_date, end_date])

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="report_{start_date}_to_{end_date}.csv"'

    writer = csv.writer(response)
    writer.writerow(['Income'])
    writer.writerow(['Date', 'Source', 'Description', 'Amount'])

    income_total = 0
    for inc in incomes:
        writer.writerow([inc.date, inc.source, inc.description, inc.amount])
        income_total += inc.amount
    writer.writerow(['', '', f'Total Income: {income_total}'])

    writer.writerow([])
    writer.writerow(['Expenses'])
    writer.writerow(['Date', 'Category', 'Description', 'Amount'])

    expense_total = 0
    for exp in expenses:
        writer.writerow([exp.date, exp.category, exp.description, exp.amount])
        expense_total += exp.amount
    writer.writerow([])
    writer.writerow(['', '', f'Total Expenses: {expense_total}'])
    return response


@login_required(login_url='/authentication/login')
def export_xlsx(request):
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    incomes = UserIncome.objects.filter(owner=request.user, date__range=[start_date, end_date])
    expenses = Expense.objects.filter(owner=request.user, date__range=[start_date, end_date])

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename="report_{start_date}_to_{end_date}.xlsx"'

    wb = openpyxl.Workbook()
    ws = wb.active

    ws.append(['Income'])
    ws.append(['Date', 'Source', 'Description', 'Amount'])
    income_total = 0
    for inc in incomes:
        ws.append([inc.date, inc.source, inc.description, inc.amount])
        income_total += inc.amount
    ws.append(['', '', f'Total Income: {income_total}'])

    ws.append([])
    ws.append(['Expenses'])
    ws.append(['Date', 'Category', 'Description', 'Amount'])
    expense_total = 0
    for exp in expenses:
        ws.append([exp.date, exp.category, exp.description, exp.amount])
        expense_total += exp.amount
    ws.append([])
    ws.append(['', '', f'Total Expenses: {expense_total}'])

    wb.save(response)
    return response
