from flask import Blueprint, render_template, redirect, url_for
from flask_login import login_required, current_user
import logging

logger = logging.getLogger(__name__)

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    """Homepage route"""
    # If user is already logged in, redirect to dashboard
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    return render_template('index.html')

@main_bp.route('/dashboard')
@login_required
def dashboard():
    """User dashboard route"""
    from services.finance_service import (
        get_user_profile, 
        get_expense_summary,
        get_monthly_expense_trend
    )
    
    # Get user's financial profile
    profile = get_user_profile(current_user.id)
    
    # Get expense summary (last month)
    expense_summary = get_expense_summary(current_user.id, months=1)
    
    # Get monthly expense trends
    expense_trends = get_monthly_expense_trend(current_user.id, months=6)
    
    # Calculate simple financial metrics
    savings_rate = 0
    if profile and profile.monthly_income > 0:
        savings_rate = ((profile.monthly_income - profile.monthly_expenses) / 
                        profile.monthly_income * 100)
    
    # Calculate progress towards savings goal
    savings_progress = 0
    if profile and profile.savings_goal > 0:
        current_savings = profile.monthly_income - profile.monthly_expenses
        savings_progress = min(100, (current_savings / profile.savings_goal) * 100)
    
    return render_template(
        'dashboard.html',
        profile=profile,
        expense_summary=expense_summary,
        expense_trends=expense_trends,
        savings_rate=savings_rate,
        savings_progress=savings_progress
    )

@main_bp.route('/profile')
@login_required
def profile():
    """User profile page"""
    from forms import FinancialProfileForm
    from services.finance_service import get_user_profile
    
    # Get user's financial profile
    profile = get_user_profile(current_user.id)
    
    # Initialize the form with current profile data
    form = FinancialProfileForm()
    if profile:
        form.monthly_income.data = profile.monthly_income
        form.monthly_expenses.data = profile.monthly_expenses
        form.savings_goal.data = profile.savings_goal
        form.investment_amount.data = profile.investment_amount
        form.risk_tolerance.data = profile.risk_tolerance
    
    return render_template('profile.html', form=form, profile=profile)
