import os
import logging
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase
from flask_login import LoginManager

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

class Base(DeclarativeBase):
    pass

# Initialize SQLAlchemy with the Base class
db = SQLAlchemy(model_class=Base)

# Create the Flask application
app = Flask(__name__)

# Configure secret key from environment variable
app.secret_key = os.environ.get("SESSION_SECRET", "dev_secret_key")
logger.info("Application initialized with secret key")

# Configure the database
database_url = os.environ.get("DATABASE_URL", "sqlite:///finance_assistant.db")
# Fix PostgreSQL URI if needed (handle "postgres://" vs "postgresql://")
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Initialize the database with the app
db.init_app(app)

# Initialize Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'auth.login'
login_manager.login_message = "Please log in to access this page."
login_manager.login_message_category = "info"

# Create all database tables
with app.app_context():
    # Import models here to avoid circular imports
    from models import User
    
    # Create tables
    db.create_all()
    logger.info("Database tables created successfully")

# Import and register blueprints
from routes.auth import auth_bp
from routes.main import main_bp
from routes.finance import finance_bp

app.register_blueprint(auth_bp)
app.register_blueprint(main_bp)
app.register_blueprint(finance_bp)

# Setup user loader for Flask-Login
@login_manager.user_loader
def load_user(user_id):
    from models import User
    return User.query.get(int(user_id))

logger.info("Application setup complete")
