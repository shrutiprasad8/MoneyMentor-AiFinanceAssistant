from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, FloatField, SelectField, TextAreaField
from wtforms.validators import DataRequired, Email, EqualTo, Length, ValidationError
from models import User

class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Login')

class RegisterForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=4, max=64)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=8)])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Register')

    def validate_username(self, username):
        user = User.query.filter_by(username=username.data).first()
        if user:
            raise ValidationError('Username already taken. Please choose a different one.')

    def validate_email(self, email):
        user = User.query.filter_by(email=email.data).first()
        if user:
            raise ValidationError('Email already registered. Please use a different one.')

class FinancialChatForm(FlaskForm):
    query = TextAreaField('Ask Financial Question', validators=[DataRequired()])
    submit = SubmitField('Send')

class FinancialProfileForm(FlaskForm):
    monthly_income = FloatField('Monthly Income (₹)', validators=[DataRequired()])
    monthly_expenses = FloatField('Monthly Expenses (₹)', validators=[DataRequired()])
    savings_goal = FloatField('Savings Goal (₹)', validators=[DataRequired()])
    investment_amount = FloatField('Current Investment Amount (₹)', validators=[DataRequired()])
    risk_tolerance = SelectField('Risk Tolerance', choices=[
        ('Low', 'Low - Safety First'),
        ('Moderate', 'Moderate - Balanced Approach'),
        ('High', 'High - Growth Focused')
    ], validators=[DataRequired()])
    submit = SubmitField('Update Profile')

class ExpenseForm(FlaskForm):
    category = SelectField('Category', choices=[
        ('Housing', 'Housing'),
        ('Transportation', 'Transportation'),
        ('Food', 'Food'),
        ('Utilities', 'Utilities'),
        ('Healthcare', 'Healthcare'),
        ('Entertainment', 'Entertainment'),
        ('Education', 'Education'),
        ('Shopping', 'Shopping'),
        ('Other', 'Other')
    ], validators=[DataRequired()])
    amount = FloatField('Amount (₹)', validators=[DataRequired()])
    description = StringField('Description', validators=[Length(max=200)])
    submit = SubmitField('Add Expense')
