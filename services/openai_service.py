import json
import os
import logging
from openai import OpenAI

# the newest OpenAI model is "gpt-4o" which was released May 13, 2024.
# do not change this unless explicitly requested by the user
MODEL_NAME = "gpt-4o"

logger = logging.getLogger(__name__)

# Initialize OpenAI client
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "demo_key")
openai = OpenAI(api_key=OPENAI_API_KEY)

def get_financial_advice(query, profile=None):
    """
    Get financial advice from OpenAI based on user query and optional profile
    
    Args:
        query (str): User's financial question
        profile (dict, optional): User financial profile data
    
    Returns:
        str: Financial advice from AI
    """
    try:
        # Create a context with user profile if available
        context = ""
        if profile:
            context = f"""
            User's Financial Profile:
            - Monthly Income: ₹{profile.get('monthly_income', 0):,.2f}
            - Monthly Expenses: ₹{profile.get('monthly_expenses', 0):,.2f}
            - Savings Goal: ₹{profile.get('savings_goal', 0):,.2f}
            - Current Investments: ₹{profile.get('investment_amount', 0):,.2f}
            - Risk Tolerance: {profile.get('risk_tolerance', 'Moderate')}
            """
        
        messages = [
            {
                "role": "system",
                "content": """
                You are a professional financial advisor specializing in Indian finance.
                Provide accurate, helpful financial advice using Indian Rupee (₹) currency.
                Tailor your responses to the Indian financial market and taxation system.
                Be concise but comprehensive, and avoid generic advice.
                Include specific numbers, calculations, and percentages when relevant.
                Do not make up information - if you're uncertain, admit it.
                """
            },
            {
                "role": "user",
                "content": f"{context}\nUser Query: {query}"
            }
        ]
        
        response = openai.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            max_tokens=800,
        )
        
        return response.choices[0].message.content
    
    except Exception as e:
        logger.error(f"Error getting financial advice: {e}")
        return "I'm sorry, I couldn't process your request. Please try again later."

def get_investment_recommendation(profile):
    """
    Generate investment recommendations based on user's financial profile
    
    Args:
        profile (dict): User financial profile
        
    Returns:
        dict: Recommendations and allocation suggestions
    """
    try:
        monthly_income = profile.get('monthly_income', 0)
        monthly_expenses = profile.get('monthly_expenses', 0)
        savings_goal = profile.get('savings_goal', 0)
        investment_amount = profile.get('investment_amount', 0)
        risk_tolerance = profile.get('risk_tolerance', 'Moderate')
        
        prompt = f"""
        Provide personalized investment recommendations for an Indian investor with the following profile:
        - Monthly Income: ₹{monthly_income:,.2f}
        - Monthly Expenses: ₹{monthly_expenses:,.2f}
        - Savings Goal: ₹{savings_goal:,.2f}
        - Current Investments: ₹{investment_amount:,.2f}
        - Risk Tolerance: {risk_tolerance}
        
        Provide recommendations in JSON format with these fields:
        - summary: A brief summary of the investment strategy
        - investments: A list of recommended investment options with percentages
        - monthly_savings: Recommended monthly savings amount in rupees
        - emergency_fund: Recommended emergency fund amount in rupees
        - tips: List of 3 actionable investment tips
        """
        
        response = openai.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {
                    "role": "system",
                    "content": "You are an investment advisor specializing in Indian markets."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        return result
    
    except Exception as e:
        logger.error(f"Error generating investment recommendations: {e}")
        return {
            "summary": "Unable to generate recommendations at this time",
            "investments": [],
            "monthly_savings": 0,
            "emergency_fund": 0,
            "tips": ["Please try again later"]
        }

def analyze_expenses(expenses):
    """
    Analyze user expenses and provide insights
    
    Args:
        expenses (list): List of user expense data
        
    Returns:
        dict: Expense analysis and suggestions
    """
    try:
        # Format expenses for AI analysis
        expense_data = "\n".join([f"- {exp['category']}: ₹{exp['amount']:,.2f} ({exp['description']})" for exp in expenses])
        
        prompt = f"""
        Analyze the following expense data and provide insights:
        {expense_data}
        
        Provide analysis in JSON format with these fields:
        - summary: A brief summary of spending patterns
        - areas_of_concern: Areas where spending might be too high
        - savings_opportunities: Specific suggestions to reduce expenses
        - budget_recommendation: A recommended monthly budget by category
        """
        
        response = openai.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {
                    "role": "system",
                    "content": "You are a budget analysis expert specializing in Indian personal finance."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        return result
    
    except Exception as e:
        logger.error(f"Error analyzing expenses: {e}")
        return {
            "summary": "Unable to analyze expenses at this time",
            "areas_of_concern": [],
            "savings_opportunities": [],
            "budget_recommendation": {}
        }
