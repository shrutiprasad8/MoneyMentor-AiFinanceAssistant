import datetime
import json
import os
import re
from datetime import timedelta
from decimal import Decimal

import requests
from django.conf import settings
from django.db.models import Sum

from expenses.ml import predict_expense_category
from expenses.models import Category, Expense, ExpenseLimit
from MoneyMentor.context_processors import get_currency_info
from goals.models import Goal
from userincome.models import Source, UserIncome

INCOME_KEYWORDS = {
    'income', 'salary', 'freelance', 'freelancing', 'earned', 'earn', 'received',
    'credited', 'bonus', 'dividend', 'paycheck', 'stipend', 'profit', 'revenue',
    'wage', 'wages', 'got paid', 'deposit', 'refund', 'gift money', 'allowance',
}

INCOME_SOURCES_MAP = {
    'salary': 'Salary',
    'paycheck': 'Salary',
    'wage': 'Salary',
    'stipend': 'Salary',
    'freelance': 'Freelancing',
    'freelancing': 'Freelancing',
    'client': 'Freelancing',
    'business': 'Business',
    'profit': 'Business',
    'revenue': 'Business',
    'dividend': 'Investment',
    'stock': 'Investment',
    'interest': 'Investment',
    'investment': 'Investment',
    'bonus': 'Bonus',
    'refund': 'Refund',
    'gift': 'Gift',
    'allowance': 'Allowance',
}

EXPENSE_KEYWORDS = {
    'spent', 'spend', 'paid', 'pay', 'bought', 'buy', 'purchased', 'purchase',
    'expense', 'expenses', 'cost', 'ordered', 'order', 'booked', 'book',
    'ate', 'lunch', 'dinner', 'breakfast', 'coffee', 'tea', 'uber', 'ola',
    'cab', 'taxi', 'groceries', 'grocery', 'bill', 'rent', 'recharge', 'ticket',
    'movie', 'medicine', 'shopping', 'fuel', 'petrol', 'diesel', 'snack',
}

GOAL_KEYWORDS = {'goal', 'target', 'save for', 'saving for', 'savings goal'}
LIMIT_KEYWORDS = {'daily limit', 'expense limit', 'daily expense limit', 'spending limit'}

QUESTION_STARTERS = (
    'how', 'what', 'why', 'when', 'where', 'which', 'who', 'can you', 'could you',
    'should i', 'suggest', 'suggestion', 'suggestions', 'advice', 'recommend',
    'tips', 'analyze', 'analysis', 'summary', 'summarize', 'status', 'show me',
    'tell me', 'am i', 'forecast', 'predict', 'budget', 'help me',
)

FILLER_WORDS = {
    'add', 'an', 'a', 'the', 'my', 'me', 'i', 'please', 'log', 'record',
    'create', 'set', 'spent', 'spend', 'paid', 'pay', 'bought', 'buy',
    'purchased', 'purchase', 'expense', 'expenses', 'income', 'earned', 'earn',
    'received', 'got', 'for', 'on', 'of', 'to', 'from', 'in', 'at', 'with',
    'rs', 'inr', 'usd', 'eur', 'gbp', 'rupees', 'rupee', 'dollars', 'dollar',
    'bucks', 'amount', 'worth', 'today', 'yesterday', 'new', 'entry', 'just',
}


def build_financial_context(user):
    today = datetime.date.today()
    first_of_month = today.replace(day=1)
    seven_days_ago = today - timedelta(days=7)

    expenses_qs = Expense.objects.filter(owner=user)
    income_qs = UserIncome.objects.filter(owner=user)
    goals_qs = Goal.objects.filter(owner=user)

    month_expenses = expenses_qs.filter(date__gte=first_of_month, date__lte=today).aggregate(Sum('amount'))['amount__sum'] or 0
    month_income = income_qs.filter(date__gte=first_of_month, date__lte=today).aggregate(Sum('amount'))['amount__sum'] or 0
    week_expenses = expenses_qs.filter(date__gte=seven_days_ago, date__lte=today).aggregate(Sum('amount'))['amount__sum'] or 0
    today_expenses = expenses_qs.filter(date=today).aggregate(Sum('amount'))['amount__sum'] or 0

    total_expenses = expenses_qs.aggregate(Sum('amount'))['amount__sum'] or 0
    total_income = income_qs.aggregate(Sum('amount'))['amount__sum'] or 0
    net_balance = total_income - total_expenses
    month_net = month_income - month_expenses

    savings_rate = round(((month_income - month_expenses) / month_income) * 100, 1) if month_income > 0 else 0.0

    top_categories = list(
        expenses_qs.filter(date__gte=first_of_month, date__lte=today)
        .values('category')
        .annotate(total=Sum('amount'))
        .order_by('-total')[:5]
    )
    if not top_categories:
        top_categories = list(
            expenses_qs.values('category')
            .annotate(total=Sum('amount'))
            .order_by('-total')[:5]
        )

    limit_obj = ExpenseLimit.objects.filter(owner=user).first()
    daily_limit = limit_obj.daily_expense_limit if limit_obj else 5000

    goals_summary = []
    for g in goals_qs.order_by('end_date'):
        prog = g.calculate_progress()
        goals_summary.append({
            'id': g.id,
            'name': g.name,
            'amount_to_save': float(g.amount_to_save),
            'current_saved': float(g.current_saved_amount),
            'saved_percentage': float(prog['saved_percentage']),
            'daily_savings_required': float(prog['daily_savings_required']),
            'end_date': g.end_date.strftime('%Y-%m-%d'),
        })

    code, symbol = get_currency_info(user)

    return {
        'currency_code': code,
        'currency_symbol': symbol,
        'today_expenses': round(today_expenses, 2),
        'week_expenses': round(week_expenses, 2),
        'month_expenses': round(month_expenses, 2),
        'month_income': round(month_income, 2),
        'month_net': round(month_net, 2),
        'total_expenses': round(total_expenses, 2),
        'total_income': round(total_income, 2),
        'net_balance': round(net_balance, 2),
        'savings_rate': savings_rate,
        'daily_limit': daily_limit,
        'limit_exceeded': today_expenses > daily_limit,
        'top_categories': [
            {'category': c['category'], 'total': round(float(c['total']), 2)}
            for c in top_categories
        ],
        'goals': goals_summary,
        'expense_count': expenses_qs.count(),
        'income_count': income_qs.count(),
    }


def generate_suggestions(user):
    ctx = build_financial_context(user)
    sym = ctx['currency_symbol']
    suggestions = []

    if ctx['month_expenses'] == 0 and ctx['month_income'] == 0:
        suggestions.append({
            'title': 'Start Logging with Voice or Text',
            'detail': 'Tell me something like "Spent 250 on lunch today" or "Add 50000 salary income" and I will categorize and save it automatically.',
            'tag': 'Getting Started',
            'tone': 'sage',
        })
    else:
        if ctx['limit_exceeded']:
            over = round(ctx['today_expenses'] - ctx['daily_limit'], 2)
            suggestions.append({
                'title': 'Daily Spending Limit Exceeded',
                'detail': f"Today's spending ({sym}{ctx['today_expenses']:,.2f}) is {sym}{over:,.2f} above your {sym}{ctx['daily_limit']:,.0f} daily limit. Pause non-essential purchases today.",
                'tag': 'Alert',
                'tone': 'danger',
            })
        elif ctx['daily_limit'] > 0:
            remaining = round(ctx['daily_limit'] - ctx['today_expenses'], 2)
            suggestions.append({
                'title': 'Daily Budget On Track',
                'detail': f"You have {sym}{remaining:,.2f} left in today's {sym}{ctx['daily_limit']:,.0f} spending limit.",
                'tag': 'On Track',
                'tone': 'sage',
            })

        if ctx['month_income'] > 0:
            if ctx['savings_rate'] < 20:
                suggestions.append({
                    'title': 'Boost Your Monthly Savings Rate',
                    'detail': f"Your current monthly savings rate is {ctx['savings_rate']}%. Aim for the 50/30/20 rule (at least 20% saved) by trimming discretionary categories.",
                    'tag': 'Savings',
                    'tone': 'warn',
                })
            else:
                suggestions.append({
                    'title': 'Strong Savings Momentum',
                    'detail': f"Great job! You are saving {ctx['savings_rate']}% of your income this month ({sym}{ctx['month_net']:,.2f} net surplus).",
                    'tag': 'Surplus',
                    'tone': 'sage',
                })

        if ctx['top_categories']:
            top = ctx['top_categories'][0]
            share = round((top['total'] / ctx['month_expenses']) * 100, 1) if ctx['month_expenses'] > 0 else 0
            suggestions.append({
                'title': f"Top Category: {top['category'].title()}",
                'detail': f"You spent {sym}{top['total']:,.2f} ({share}% of monthly spend) on {top['category']}. Cutting this by 15% frees up {sym}{top['total'] * 0.15:,.2f}/month.",
                'tag': 'Category Insight',
                'tone': 'neutral',
            })

    if ctx['goals']:
        g = ctx['goals'][0]
        suggestions.append({
            'title': f"Goal Focus: {g['name']}",
            'detail': f"{g['saved_percentage']}% funded. Save {sym}{g['daily_savings_required']:,.2f}/day to hit {sym}{g['amount_to_save']:,.0f} by {g['end_date']}.",
            'tag': 'Goal Pace',
            'tone': 'sage',
        })
    else:
        suggestions.append({
            'title': 'Set a Savings Goal',
            'detail': 'Ask me: "Create a goal to save 25000 for emergency fund in 3 months" so I can track your daily target.',
            'tag': 'Goal Tip',
            'tone': 'neutral',
        })

    return {'context': ctx, 'suggestions': suggestions[:4]}


def _parse_date_from_text(text):
    today = datetime.date.today()
    lower = text.lower()

    if 'day before yesterday' in lower:
        return today - timedelta(days=2)
    if 'yesterday' in lower:
        return today - timedelta(days=1)
    if 'today' in lower:
        return today

    iso_match = re.search(r'\b(\d{4}-\d{1,2}-\d{1,2})\b', text)
    if iso_match:
        try:
            parsed = datetime.datetime.strptime(iso_match.group(1), '%Y-%m-%d').date()
            return min(parsed, today)
        except ValueError:
            pass

    dmy_match = re.search(r'\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b', text)
    if dmy_match:
        d, m, y = int(dmy_match.group(1)), int(dmy_match.group(2)), int(dmy_match.group(3))
        if y < 100:
            y += 2000
        try:
            parsed = datetime.date(y, m, d)
            return min(parsed, today)
        except ValueError:
            pass

    return today


def _parse_future_date_from_text(text, default_days=90):
    today = datetime.date.today()
    lower = text.lower()

    iso_match = re.search(r'\b(\d{4}-\d{1,2}-\d{1,2})\b', text)
    if iso_match:
        try:
            parsed = datetime.datetime.strptime(iso_match.group(1), '%Y-%m-%d').date()
            if parsed > today:
                return parsed
        except ValueError:
            pass

    dmy_match = re.search(r'\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b', text)
    if dmy_match:
        d, m, y = int(dmy_match.group(1)), int(dmy_match.group(2)), int(dmy_match.group(3))
        if y < 100:
            y += 2000
        try:
            parsed = datetime.date(y, m, d)
            if parsed > today:
                return parsed
        except ValueError:
            pass

    rel_match = re.search(r'\bin\s+(\d+)\s+(day|days|week|weeks|month|months|year|years)\b', lower)
    if rel_match:
        num = int(rel_match.group(1))
        unit = rel_match.group(2)
        if 'day' in unit:
            return today + timedelta(days=num)
        if 'week' in unit:
            return today + timedelta(weeks=num)
        if 'month' in unit:
            return today + timedelta(days=num * 30)
        if 'year' in unit:
            return today + timedelta(days=num * 365)

    if 'next month' in lower:
        return today + timedelta(days=30)
    if 'next week' in lower:
        return today + timedelta(days=7)
    if 'next year' in lower:
        return today + timedelta(days=365)

    return today + timedelta(days=default_days)


def _extract_amount(text):
    # Match currency-prefixed or standalone numbers (ignoring years like 2026 in ISO dates)
    cleaned = re.sub(r'\b\d{4}-\d{1,2}-\d{1,2}\b', ' ', text)
    cleaned = re.sub(r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b', ' ', cleaned)
    cleaned = re.sub(r'\bin\s+\d+\s+(?:day|days|week|weeks|month|months|year|years)\b', ' ', cleaned, flags=re.I)

    curr_match = re.search(r'(?:₹|\$|€|£|rs\.?|inr|usd)\s*([\d,]+(?:\.\d{1,2})?)', cleaned, re.I)
    if curr_match:
        try:
            return float(curr_match.group(1).replace(',', ''))
        except ValueError:
            pass

    num_match = re.search(r'\b([\d,]+(?:\.\d{1,2})?)\b', cleaned)
    if num_match:
        try:
            val = float(num_match.group(1).replace(',', ''))
            if val > 0:
                return val
        except ValueError:
            pass
    return None


def _clean_description(segment, fallback='General'):
    cleaned = re.sub(r'\b\d{4}-\d{1,2}-\d{1,2}\b', ' ', segment)
    cleaned = re.sub(r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b', ' ', cleaned)
    cleaned = re.sub(r'(?:₹|\$|€|£|rs\.?|inr|usd)\s*[\d,]+(?:\.\d{1,2})?', ' ', cleaned, flags=re.I)
    cleaned = re.sub(r'\b[\d,]+(?:\.\d{1,2})?\b', ' ', cleaned)
    words = re.findall(r"[A-Za-z0-9'&-]+", cleaned)
    kept = [w for w in words if w.lower() not in FILLER_WORDS]
    result = ' '.join(kept).strip()
    return result.title() if result else fallback


def _create_expense_record(user, amount, description, parsed_date, category=None):
    cat = (category or predict_expense_category(description)).strip().lower()
    Category.objects.get_or_create(name=cat)
    exp = Expense.objects.create(
        owner=user,
        amount=round(float(amount), 2),
        date=parsed_date,
        category=cat,
        description=description,
    )
    limit_obj = ExpenseLimit.objects.filter(owner=user).first()
    daily_limit = limit_obj.daily_expense_limit if limit_obj else 5000
    today = datetime.date.today()
    today_total = Expense.objects.filter(owner=user, date=today).aggregate(Sum('amount'))['amount__sum'] or 0
    limit_warning = parsed_date == today and today_total > daily_limit

    return {
        'type': 'expense',
        'id': exp.id,
        'amount': round(float(exp.amount), 2),
        'category': exp.category,
        'description': exp.description,
        'date': exp.date.strftime('%Y-%m-%d'),
        'limit_warning': limit_warning,
        'daily_limit': daily_limit,
        'today_total': round(float(today_total), 2),
        'status': 'created',
    }


def _create_income_record(user, amount, description, parsed_date, source=None):
    if not source:
        lower = description.lower()
        source = 'Other'
        for kw, mapped in INCOME_SOURCES_MAP.items():
            if kw in lower:
                source = mapped
                break
        # Also check user's existing custom sources
        for existing in Source.objects.filter(owner=user):
            if existing.name.lower() in lower:
                source = existing.name
                break

    Source.objects.get_or_create(name=source, owner=user)
    inc = UserIncome.objects.create(
        owner=user,
        amount=round(float(amount), 2),
        date=parsed_date,
        source=source,
        description=description,
    )
    return {
        'type': 'income',
        'id': inc.id,
        'amount': round(float(inc.amount), 2),
        'source': inc.source,
        'description': inc.description,
        'date': inc.date.strftime('%Y-%m-%d'),
        'status': 'created',
    }


def _create_or_update_goal(user, text):
    lower = text.lower()
    amount = _extract_amount(text)
    if not amount:
        return None, "Please include an amount for your goal, e.g., \"Create a goal to save 20000 for laptop in 3 months\"."

    # Check if contributing to an existing goal
    if any(cue in lower for cue in ['add ', 'contribute', 'deposit', 'put ', 'toward', 'towards']) and 'create' not in lower and 'new goal' not in lower:
        goals = Goal.objects.filter(owner=user)
        matched_goal = None
        for g in goals:
            if g.name.lower() in lower:
                matched_goal = g
                break
        if matched_goal is None and goals.count() == 1:
            matched_goal = goals.first()

        if matched_goal is not None:
            add_dec = Decimal(str(round(amount, 2)))
            remaining = matched_goal.amount_to_save - matched_goal.current_saved_amount
            if add_dec > remaining:
                add_dec = remaining
            matched_goal.current_saved_amount += add_dec
            matched_goal.save()
            prog = matched_goal.calculate_progress()
            return {
                'type': 'goal_contribution',
                'id': matched_goal.id,
                'name': matched_goal.name,
                'added_amount': float(add_dec),
                'current_saved': float(matched_goal.current_saved_amount),
                'amount_to_save': float(matched_goal.amount_to_save),
                'saved_percentage': float(prog['saved_percentage']),
                'status': 'updated',
            }, None

    # Create new goal
    today = datetime.date.today()
    end_date = _parse_future_date_from_text(text, default_days=90)

    # Extract goal name cleanly
    name_match = re.search(r'(?:for|called|named)\s+([A-Za-z0-9\s&-]+?)(?:\s+(?:by|before|in|on|with)\b|$)', text, re.I)
    if name_match:
        goal_name = _clean_description(name_match.group(1), fallback='Savings Goal')
    else:
        goal_name = _clean_description(
            re.sub(r'\b(goal|goals|target|save|saving|savings|create|set|add|new|by|before|next|month|week|year)\b', ' ', text, flags=re.I),
            fallback='Savings Goal',
        )

    goal = Goal.objects.create(
        owner=user,
        name=goal_name[:100],
        start_date=today,
        end_date=end_date,
        amount_to_save=Decimal(str(round(amount, 2))),
        current_saved_amount=Decimal('0.00'),
    )
    prog = goal.calculate_progress()
    return {
        'type': 'goal',
        'id': goal.id,
        'name': goal.name,
        'amount_to_save': float(goal.amount_to_save),
        'start_date': goal.start_date.strftime('%Y-%m-%d'),
        'end_date': goal.end_date.strftime('%Y-%m-%d'),
        'daily_savings_required': float(prog['daily_savings_required']),
        'status': 'created',
    }, None


def _try_llm_parse_or_answer(user, message_text, ctx):
    """
    Optional LLM enhancement when GEMINI_API_KEY or OPENAI_API_KEY is configured.
    Returns (reply_text, structured_actions) or None if no key / request fails.
    """
    gemini_key = os.environ.get('GEMINI_API_KEY') or getattr(settings, 'GEMINI_API_KEY', '')
    openai_key = os.environ.get('OPENAI_API_KEY') or getattr(settings, 'OPENAI_API_KEY', '')
    if not gemini_key and not openai_key:
        return None

    today_str = datetime.date.today().strftime('%Y-%m-%d')
    system_prompt = (
        f"You are MoneyMentor AI, a concise personal finance assistant. Today is {today_str}. "
        f"User financial summary ({ctx['currency_code']} {ctx['currency_symbol']}): "
        f"month_income={ctx['month_income']}, month_expenses={ctx['month_expenses']}, "
        f"net_balance={ctx['net_balance']}, savings_rate={ctx['savings_rate']}%, "
        f"daily_limit={ctx['daily_limit']}, today_expenses={ctx['today_expenses']}, "
        f"top_categories={ctx['top_categories']}, goals={ctx['goals']}. "
        "Respond ONLY as valid JSON with keys: "
        '{"reply": "<helpful concise answer/suggestion>", "actions": ['
        '{"kind": "expense"|"income"|"goal"|"limit", "amount": number, "description": string, '
        '"category_or_source": string, "date": "YYYY-MM-DD", "end_date": "YYYY-MM-DD"}]}. '
        "Include actions ONLY when the user asks to log/add/create/update an expense, income, goal, or daily limit."
    )

    try:
        raw_text = None
        if gemini_key:
            for model_name in ('gemini-3.5-flash-lite', 'gemini-3-flash-preview', 'gemini-flash-latest'):
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={gemini_key}"
                resp = requests.post(
                    url,
                    json={
                        'contents': [{'parts': [{'text': f"{system_prompt}\n\nUser: {message_text}"}]}],
                        'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0.2},
                    },
                    timeout=10,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    raw_text = data['candidates'][0]['content']['parts'][0]['text']
                    break
        elif openai_key:
            resp = requests.post(
                'https://api.openai.com/v1/chat/completions',
                headers={'Authorization': f'Bearer {openai_key}'},
                json={
                    'model': 'gpt-4o-mini',
                    'response_format': {'type': 'json_object'},
                    'messages': [
                        {'role': 'system', 'content': system_prompt},
                        {'role': 'user', 'content': message_text},
                    ],
                    'temperature': 0.2,
                },
                timeout=12,
            )
            if resp.status_code == 200:
                raw_text = resp.json()['choices'][0]['message']['content']

        if not raw_text:
            return None

        parsed = json.loads(raw_text)
        reply = parsed.get('reply', '').strip()
        raw_actions = parsed.get('actions') or []
        executed_actions = []
        today = datetime.date.today()

        for act in raw_actions:
            kind = act.get('kind')
            amt = float(act.get('amount') or 0)
            if amt <= 0:
                continue
            desc = (act.get('description') or 'Assistant Entry').strip()
            cat_src = (act.get('category_or_source') or '').strip()
            date_str = act.get('date') or today.strftime('%Y-%m-%d')
            try:
                p_date = min(datetime.datetime.strptime(date_str, '%Y-%m-%d').date(), today)
            except Exception:
                p_date = today

            if kind == 'expense':
                executed_actions.append(_create_expense_record(user, amt, desc, p_date, category=cat_src or None))
            elif kind == 'income':
                executed_actions.append(_create_income_record(user, amt, desc, p_date, source=cat_src or None))
            elif kind == 'goal':
                end_str = act.get('end_date')
                try:
                    end_dt = datetime.datetime.strptime(end_str, '%Y-%m-%d').date() if end_str else today + timedelta(days=90)
                except Exception:
                    end_dt = today + timedelta(days=90)
                goal = Goal.objects.create(
                    owner=user,
                    name=desc[:100],
                    start_date=today,
                    end_date=end_dt,
                    amount_to_save=Decimal(str(round(amt, 2))),
                )
                prog = goal.calculate_progress()
                executed_actions.append({
                    'type': 'goal',
                    'id': goal.id,
                    'name': goal.name,
                    'amount_to_save': float(goal.amount_to_save),
                    'start_date': goal.start_date.strftime('%Y-%m-%d'),
                    'end_date': goal.end_date.strftime('%Y-%m-%d'),
                    'daily_savings_required': float(prog['daily_savings_required']),
                    'status': 'created',
                })
            elif kind == 'limit':
                limit_obj, _ = ExpenseLimit.objects.get_or_create(
                    owner=user,
                    defaults={'daily_expense_limit': int(amt)},
                )
                limit_obj.daily_expense_limit = int(amt)
                limit_obj.save()
                executed_actions.append({
                    'type': 'limit',
                    'daily_limit': int(amt),
                    'status': 'updated',
                })

        if reply or executed_actions:
            return reply or 'Done! I updated your records.', executed_actions
    except Exception:
        return None
    return None


def _answer_financial_question(user, text, ctx):
    lower = text.lower()
    sym = ctx['currency_symbol']

    if any(w in lower for w in ['goal', 'goals', 'target']):
        if not ctx['goals']:
            return (
                f"You don't have any active savings goals yet. Your current net balance is {sym}{ctx['net_balance']:,.2f}. "
                'Say or type: "Create a goal to save 20000 for laptop in 3 months" and I will set it up for you!'
            )
        lines = [f"You have {len(ctx['goals'])} active goal(s):"]
        for g in ctx['goals']:
            lines.append(
                f"• {g['name']}: {sym}{g['current_saved']:,.2f} / {sym}{g['amount_to_save']:,.2f} "
                f"({g['saved_percentage']}%) — save {sym}{g['daily_savings_required']:,.2f}/day by {g['end_date']}"
            )
        return '\n'.join(lines)

    if any(w in lower for w in ['top', 'category', 'categories', 'where', 'most']):
        if not ctx['top_categories']:
            return "You haven't logged any expenses yet. Tell me what you spent (e.g., \"Spent 250 on coffee\") to start tracking."
        lines = [f"Here are your top spending categories ({sym}{ctx['month_expenses']:,.2f} spent this month):"]
        for c in ctx['top_categories'][:4]:
            pct = round((c['total'] / ctx['month_expenses']) * 100, 1) if ctx['month_expenses'] > 0 else 0
            lines.append(f"• {c['category'].title()}: {sym}{c['total']:,.2f} ({pct}%)")
        top = ctx['top_categories'][0]
        lines.append(f"Tip: Trimming {top['category'].title()} by 15% would save {sym}{top['total'] * 0.15:,.2f} this month.")
        return '\n'.join(lines)

    if any(w in lower for w in ['suggest', 'suggestion', 'suggestions', 'advice', 'save', 'reduce', 'cut', 'tip', 'tips', 'budget', 'improve']):
        sug = generate_suggestions(user)['suggestions']
        lines = [
            f"Based on your finances (Monthly Income: {sym}{ctx['month_income']:,.2f}, Monthly Expenses: {sym}{ctx['month_expenses']:,.2f}, Savings Rate: {ctx['savings_rate']}%):"
        ]
        for s in sug:
            lines.append(f"• {s['title']}: {s['detail']}")
        return '\n'.join(lines)

    if any(w in lower for w in ['spent', 'spend', 'expense', 'expenses', 'today', 'week', 'month', 'balance', 'income', 'summary', 'status', 'how much']):
        return (
            f"Financial Snapshot:\n"
            f"• Today's Spend: {sym}{ctx['today_expenses']:,.2f} (Daily Limit: {sym}{ctx['daily_limit']:,.0f})\n"
            f"• This Week: {sym}{ctx['week_expenses']:,.2f}\n"
            f"• This Month: {sym}{ctx['month_expenses']:,.2f} spent vs {sym}{ctx['month_income']:,.2f} earned (Savings Rate: {ctx['savings_rate']}%)\n"
            f"• Overall Net Balance: {sym}{ctx['net_balance']:,.2f}"
        )

    return (
        f"I can both answer questions and automatically log your transactions! Here's your quick snapshot: "
        f"Net Balance {sym}{ctx['net_balance']:,.2f}, Monthly Spend {sym}{ctx['month_expenses']:,.2f}, Monthly Income {sym}{ctx['month_income']:,.2f}.\n\n"
        'Try saying or typing:\n'
        '• "Spent 350 on groceries and 120 on uber today"\n'
        '• "Add 50000 salary income"\n'
        '• "Create a goal to save 25000 for laptop in 4 months"\n'
        '• "Give me suggestions to save more"'
    )


def process_user_message(user, message_text, source_mode='text'):
    text = (message_text or '').strip()
    if not text:
        return {
            'reply': 'Please type or speak a message so I can help you.',
            'actions': [],
        }

    ctx = build_financial_context(user)
    sym = ctx['currency_symbol']

    # 1) Optional LLM enhancement if API key is present in environment
    llm_res = _try_llm_parse_or_answer(user, text, ctx)
    if llm_res is not None:
        reply_text, actions = llm_res
        return {'reply': reply_text, 'actions': actions}

    lower = text.lower().strip()

    # 2) Pure question / suggestion request (only if not explicitly an "add/spent/log" command with an amount)
    has_amount = _extract_amount(text) is not None
    is_question = lower.endswith('?') or any(lower.startswith(q) for q in QUESTION_STARTERS)
    explicit_add = any(w in lower for w in ['add ', 'log ', 'record ', 'spent ', 'paid ', 'bought ', 'earned ', 'received ', 'create a goal', 'set daily'])
    if is_question and not explicit_add:
        return {
            'reply': _answer_financial_question(user, text, ctx),
            'actions': [],
        }

    # 3) Update Daily Limit
    if any(k in lower for k in LIMIT_KEYWORDS) and has_amount:
        amt = _extract_amount(text)
        limit_obj, _ = ExpenseLimit.objects.get_or_create(
            owner=user,
            defaults={'daily_expense_limit': int(amt)},
        )
        limit_obj.daily_expense_limit = int(amt)
        limit_obj.save()
        action = {'type': 'limit', 'daily_limit': int(amt), 'status': 'updated'}
        return {
            'reply': f"Updated your daily expense limit to {sym}{int(amt):,}.",
            'actions': [action],
        }

    # 4) Goal creation / contribution
    if any(k in lower for k in GOAL_KEYWORDS) or (lower.startswith('save ') and (' for ' in lower or ' by ' in lower or ' in ' in lower) and has_amount):
        action, err = _create_or_update_goal(user, text)
        if err:
            return {'reply': err, 'actions': []}
        if action['type'] == 'goal':
            return {
                'reply': (
                    f"Created savings goal \"{action['name']}\" for {sym}{action['amount_to_save']:,.2f} "
                    f"(target date: {action['end_date']}, daily pace: {sym}{action['daily_savings_required']:,.2f}/day)."
                ),
                'actions': [action],
            }
        return {
            'reply': (
                f"Added {sym}{action['added_amount']:,.2f} toward \"{action['name']}\"! "
                f"Progress is now {action['saved_percentage']}% ({sym}{action['current_saved']:,.2f} / {sym}{action['amount_to_save']:,.2f})."
            ),
            'actions': [action],
        }

    # 5) Income vs Expense creation (supports multi-item sentences like "spent 200 on lunch and 150 on cab today")
    parsed_date = _parse_date_from_text(text)
    is_income = any(re.search(rf'\b{re.escape(kw)}\b', lower) for kw in INCOME_KEYWORDS) and not any(
        re.search(rf'\b{re.escape(ek)}\b', lower) for ek in ['spent', 'bought', 'paid for', 'expense']
    )

    if is_income and has_amount:
        amt = _extract_amount(text)
        desc = _clean_description(text, fallback='Income')
        action = _create_income_record(user, amt, desc, parsed_date)
        return {
            'reply': f"Added income of {sym}{action['amount']:,.2f} under {action['source']} ({action['description']}) for {action['date']}.",
            'actions': [action],
        }

    # Try splitting compound expense segments ("and", ",", ";")
    segments = [s.strip() for s in re.split(r'\s*(?:,|\band\b|;)\s*', text, flags=re.I) if s.strip()]
    multi_actions = []
    if len(segments) > 1 and all(_extract_amount(seg) is not None for seg in segments):
        for seg in segments:
            amt = _extract_amount(seg)
            seg_date = _parse_date_from_text(seg) if any(w in seg.lower() for w in ['today', 'yesterday']) else parsed_date
            desc = _clean_description(seg, fallback='Expense')
            multi_actions.append(_create_expense_record(user, amt, desc, seg_date))
    elif has_amount:
        amt = _extract_amount(text)
        desc = _clean_description(text, fallback='Expense')
        multi_actions.append(_create_expense_record(user, amt, desc, parsed_date))

    if multi_actions:
        summary_parts = [
            f"{sym}{a['amount']:,.2f} ({a['category'].title()} — {a['description']})"
            for a in multi_actions
        ]
        reply = f"Added {len(multi_actions)} expense(s) for {multi_actions[0]['date']}: " + ", ".join(summary_parts) + "."
        if any(a.get('limit_warning') for a in multi_actions):
            last = multi_actions[-1]
            reply += f" Heads up: today's total ({sym}{last['today_total']:,.2f}) exceeds your daily limit ({sym}{last['daily_limit']:,})."
        return {'reply': reply, 'actions': multi_actions}

    # 6) Fallback to financial Q&A / helpful guidance
    return {
        'reply': _answer_financial_question(user, text, ctx),
        'actions': [],
    }
