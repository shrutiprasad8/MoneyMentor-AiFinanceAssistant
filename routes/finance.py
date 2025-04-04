from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user
from forms import FinancialChatForm, FinancialProfileForm, ExpenseForm
from services.openai_service import get_financial_advice, get_investment_recommendation, analyze_expenses
from services.finance_service import (
    get_user_profile, update_financial_profile, add_expense, 
    get_user_expenses, get_expense_summary, save_chat_interaction,
    get_recent_chats
)
import logging

logger = logging.getLogger(__name__)

finance_bp = Blueprint('finance', __name__)

@finance_bp.route('/chat', methods=['GET', 'POST'])
@login_required
def chat():
    """Financial AI chat page"""
    form = FinancialChatForm()
    recent_chats = get_recent_chats(current_user.id)
    
    return render_template(
        'chat.html', 
        form=form,
        recent_chats=recent_chats
    )

@finance_bp.route('/ask', methods=['POST'])
@login_required
def ask_question():
    """Handle AI chat questions via AJAX"""
    try:
        data = request.json
        query = data.get('query', '')
        
        if not query:
            return jsonify({
                'status': 'error',
                'message': 'Question is required'
            }), 400
        
        # Get user profile for context
        profile = get_user_profile(current_user.id)
        profile_dict = None
        
        if profile:
            profile_dict = {
                'monthly_income': profile.monthly_income,
                'monthly_expenses': profile.monthly_expenses,
                'savings_goal': profile.savings_goal,
                'investment_amount': profile.investment_amount,
                'risk_tolerance': profile.risk_tolerance
            }
        
        # Get AI response
        response = get_financial_advice(query, profile_dict)
        
        # Save the interaction
        chat = save_chat_interaction(current_user.id, query, response)
        
        return jsonify({
            'status': 'success',
            'response': response
        })
    
    except Exception as e:
        logger.error(f"Error processing finance query: {e}")
        return jsonify({
            'status': 'error',
            'message': 'An error occurred processing your question'
        }), 500

@finance_bp.route('/update-profile', methods=['POST'])
@login_required
def update_profile():
    """Update user financial profile"""
    form = FinancialProfileForm()
    
    if form.validate_on_submit():
        profile_data = {
            'monthly_income': form.monthly_income.data,
            'monthly_expenses': form.monthly_expenses.data,
            'savings_goal': form.savings_goal.data,
            'investment_amount': form.investment_amount.data,
            'risk_tolerance': form.risk_tolerance.data
        }
        
        profile = update_financial_profile(current_user.id, profile_data)
        
        if profile:
            flash('Your financial profile has been updated.', 'success')
        else:
            flash('An error occurred updating your profile.', 'danger')
            
        return redirect(url_for('main.profile'))
    
    # If form validation fails
    for field, errors in form.errors.items():
        for error in errors:
            flash(f"{getattr(form, field).label.text}: {error}", 'danger')
    
    return redirect(url_for('main.profile'))

@finance_bp.route('/add-expense', methods=['POST'])
@login_required
def record_expense():
    """Add a new expense"""
    form = ExpenseForm()
    
    if form.validate_on_submit():
        expense_data = {
            'category': form.category.data,
            'amount': form.amount.data,
            'description': form.description.data
        }
        
        expense = add_expense(current_user.id, expense_data)
        
        if expense:
            flash('Expense recorded successfully.', 'success')
        else:
            flash('An error occurred recording your expense.', 'danger')
    else:
        # If form validation fails
        for field, errors in form.errors.items():
            for error in errors:
                flash(f"{getattr(form, field).label.text}: {error}", 'danger')
    
    return redirect(url_for('main.dashboard'))

@finance_bp.route('/get-recommendations', methods=['GET'])
@login_required
def get_recommendations():
    """Get investment recommendations based on profile"""
    try:
        profile = get_user_profile(current_user.id)
        
        if not profile:
            return jsonify({
                'status': 'error',
                'message': 'Profile not found'
            }), 404
            
        profile_dict = {
            'monthly_income': profile.monthly_income,
            'monthly_expenses': profile.monthly_expenses,
            'savings_goal': profile.savings_goal,
            'investment_amount': profile.investment_amount,
            'risk_tolerance': profile.risk_tolerance
        }
        
        recommendations = get_investment_recommendation(profile_dict)
        
        return jsonify({
            'status': 'success',
            'recommendations': recommendations
        })
        
    except Exception as e:
        logger.error(f"Error generating recommendations: {e}")
        return jsonify({
            'status': 'error',
            'message': 'Failed to generate recommendations'
        }), 500

@finance_bp.route('/analyze-expenses', methods=['GET'])
@login_required
def get_expense_analysis():
    """Get AI analysis of expenses"""
    try:
        expenses = get_user_expenses(current_user.id, months=3)
        
        if not expenses:
            return jsonify({
                'status': 'error',
                'message': 'No expense data found for analysis'
            }), 404
            
        # Format expenses for analysis
        expense_list = [
            {
                'category': exp.category,
                'amount': exp.amount,
                'description': exp.description,
                'date': exp.date.strftime('%Y-%m-%d')
            } for exp in expenses
        ]
        
        analysis = analyze_expenses(expense_list)
        
        return jsonify({
            'status': 'success',
            'analysis': analysis
        })
        
    except Exception as e:
        logger.error(f"Error analyzing expenses: {e}")
        return jsonify({
            'status': 'error',
            'message': 'Failed to analyze expenses'
        }), 500
