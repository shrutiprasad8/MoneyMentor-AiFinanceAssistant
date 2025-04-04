import logging
from models import FinancialProfile, Expense, FinancialChat
from app import db
from sqlalchemy.exc import SQLAlchemyError
from datetime import datetime
from dateutil.relativedelta import relativedelta
import calendar

logger = logging.getLogger(__name__)

def get_user_profile(user_id):
    """
    Get or create a financial profile for a user
    
    Args:
        user_id (int): User ID
        
    Returns:
        FinancialProfile: User's financial profile
    """
    try:
        profile = db.session.query(FinancialProfile).filter(FinancialProfile.user_id == user_id).first()
        if not profile:
            profile = FinancialProfile(user_id=user_id)
            db.session.add(profile)
            db.session.commit()
        return profile
    except SQLAlchemyError as e:
        logger.error(f"Database error retrieving user profile: {e}")
        db.session.rollback()
        return None

def update_financial_profile(user_id, profile_data):
    """
    Update a user's financial profile
    
    Args:
        user_id (int): User ID
        profile_data (dict): Financial profile data
        
    Returns:
        FinancialProfile: Updated profile or None if failure
    """
    try:
        profile = get_user_profile(user_id)
        if not profile:
            return None
            
        profile.monthly_income = profile_data.get('monthly_income', profile.monthly_income)
        profile.monthly_expenses = profile_data.get('monthly_expenses', profile.monthly_expenses)
        profile.savings_goal = profile_data.get('savings_goal', profile.savings_goal)
        profile.investment_amount = profile_data.get('investment_amount', profile.investment_amount)
        profile.risk_tolerance = profile_data.get('risk_tolerance', profile.risk_tolerance)
        profile.last_updated = datetime.utcnow()
        
        db.session.commit()
        return profile
    except SQLAlchemyError as e:
        logger.error(f"Database error updating profile: {e}")
        db.session.rollback()
        return None

def add_expense(user_id, expense_data):
    """
    Add a new expense for a user
    
    Args:
        user_id (int): User ID
        expense_data (dict): Expense data
        
    Returns:
        Expense: Created expense or None if failure
    """
    try:
        expense = Expense(
            user_id=user_id,
            category=expense_data.get('category'),
            amount=expense_data.get('amount'),
            description=expense_data.get('description', ''),
            date=expense_data.get('date', datetime.utcnow())
        )
        
        db.session.add(expense)
        db.session.commit()
        return expense
    except SQLAlchemyError as e:
        logger.error(f"Database error adding expense: {e}")
        db.session.rollback()
        return None

def get_user_expenses(user_id, months=1):
    """
    Get user expenses for a specific time period
    
    Args:
        user_id (int): User ID
        months (int): Number of months to look back
        
    Returns:
        list: List of expense objects
    """
    try:
        start_date = datetime.utcnow() - relativedelta(months=months)
        expenses = db.session.query(Expense).filter(Expense.user_id == user_id)\
            .filter(Expense.date >= start_date)\
            .order_by(Expense.date.desc())\
            .all()
        return expenses
    except SQLAlchemyError as e:
        logger.error(f"Database error retrieving expenses: {e}")
        return []

def get_expense_summary(user_id, months=1):
    """
    Get summary of expenses by category
    
    Args:
        user_id (int): User ID
        months (int): Number of months to look back
        
    Returns:
        dict: Summary of expenses by category
    """
    try:
        expenses = get_user_expenses(user_id, months)
        summary = {}
        
        # Group expenses by category
        for expense in expenses:
            if expense.category not in summary:
                summary[expense.category] = 0
            summary[expense.category] += expense.amount
            
        # Sort by amount (descending)
        sorted_summary = dict(sorted(summary.items(), key=lambda x: x[1], reverse=True))
        return sorted_summary
    except Exception as e:
        logger.error(f"Error generating expense summary: {e}")
        return {}

def get_monthly_expense_trend(user_id, months=6):
    """
    Get monthly expense trends for the past several months
    
    Args:
        user_id (int): User ID
        months (int): Number of months to analyze
        
    Returns:
        dict: Monthly expense data
    """
    try:
        today = datetime.utcnow()
        trend_data = {
            'labels': [],
            'data': []
        }
        
        for i in range(months-1, -1, -1):
            month_date = today - relativedelta(months=i)
            month_start = datetime(month_date.year, month_date.month, 1)
            month_end = datetime(month_date.year, month_date.month, 
                                calendar.monthrange(month_date.year, month_date.month)[1])
            
            # Query expenses for this month
            monthly_expenses = db.session.query(Expense)\
                .filter(Expense.user_id == user_id)\
                .filter(Expense.date >= month_start, Expense.date <= month_end)\
                .all()
            
            month_total = sum(expense.amount for expense in monthly_expenses)
            month_name = month_date.strftime('%b %Y')
            
            trend_data['labels'].append(month_name)
            trend_data['data'].append(month_total)
            
        return trend_data
    except Exception as e:
        logger.error(f"Error generating monthly trend data: {e}")
        return {'labels': [], 'data': []}

def save_chat_interaction(user_id, query, response):
    """
    Save a chat interaction to the database
    
    Args:
        user_id (int): User ID
        query (str): User query
        response (str): AI response
        
    Returns:
        FinancialChat: Chat object or None if failure
    """
    try:
        chat = FinancialChat(
            user_id=user_id,
            query=query,
            response=response,
            created_at=datetime.utcnow()
        )
        
        db.session.add(chat)
        db.session.commit()
        return chat
    except SQLAlchemyError as e:
        logger.error(f"Database error saving chat: {e}")
        db.session.rollback()
        return None

def get_recent_chats(user_id, limit=5):
    """
    Get recent chat interactions for a user
    
    Args:
        user_id (int): User ID
        limit (int): Maximum number of chats to return
        
    Returns:
        list: Recent chat interactions
    """
    try:
        chats = db.session.query(FinancialChat).filter(FinancialChat.user_id == user_id)\
            .order_by(FinancialChat.created_at.desc())\
            .limit(limit)\
            .all()
        return chats
    except SQLAlchemyError as e:
        logger.error(f"Database error retrieving chats: {e}")
        return []
