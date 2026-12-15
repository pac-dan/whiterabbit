import os
from datetime import timedelta
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# SQLAlchemy 2.0+ only accepts postgresql:// (Render, Neon and others hand out postgres://)
if os.getenv('DATABASE_URL', '').startswith('postgres://'):
    os.environ['DATABASE_URL'] = os.environ['DATABASE_URL'].replace('postgres://', 'postgresql://', 1)


# The address people type. Used as SITE_URL on the live deployment when the setting is absent.
MAIN_SITE_URL = 'https://www.momentumclips.com'


def current_env():
    """Which settings to run with: FLASK_ENV when it is set, production on the live Vercel deployment,
    development everywhere else.

    The host never had FLASK_ENV, so until 13 Dec 2026 the live site ran with the development settings:
    debug on, no Secure flag on the sign-in cookie and no security headers. Vercel sets VERCEL_ENV itself,
    so the live deployment can no longer be left in development mode by a forgotten setting.
    """
    return os.getenv('FLASK_ENV') or ('production' if os.getenv('VERCEL_ENV') == 'production' else 'development')


def validate_production_secrets():
    """Validate that all required secrets are set in production and not placeholders"""
    env = current_env()
    
    if env != 'production':
        return  # Only validate in production
    
    # Only these two stop the site (GAPS.md G-11). Payment and email settings
    # are optional: when missing they show on /admin/readiness and those
    # features fail closed.
    required_secrets = {
        'SECRET_KEY': os.getenv('SECRET_KEY'),
        'DATABASE_URL': os.getenv('DATABASE_URL'),
    }
    
    # Optional secrets (log warnings but don't block)
    optional_secrets = {
        'STRIPE_SECRET_KEY': os.getenv('STRIPE_SECRET_KEY'),
        'STRIPE_WEBHOOK_SECRET': os.getenv('STRIPE_WEBHOOK_SECRET'),
        'MAIL_USERNAME': os.getenv('MAIL_USERNAME'),
        'MAIL_PASSWORD': os.getenv('MAIL_PASSWORD'),
    }
    
    # Check for missing or placeholder values
    placeholder_keywords = ['PLACEHOLDER', 'CHANGE_THIS', 'your-email', 'dev-secret-key']
    errors = []
    
    for key, value in required_secrets.items():
        if not value:
            errors.append(f"[ERROR] {key} is missing or empty")
        elif any(placeholder in value for placeholder in placeholder_keywords):
            errors.append(f"[ERROR] {key} still contains a placeholder value")
    
    if errors:
        error_msg = "\n".join([
            "PRODUCTION SECURITY ERROR",
            "Cannot start in production mode with missing or placeholder secrets:",
            "",
            *errors,
            "",
            "Fix this by:",
            "1. Copy .env.example to .env",
            "2. Replace ALL placeholder values with real secrets",
            "3. Ensure FLASK_ENV=production is set",
            "",
            "This check protects your production deployment."
        ])
        raise ValueError(error_msg)
    
    # Check optional secrets and warn if missing
    import logging
    logger = logging.getLogger(__name__)
    
    warnings = []
    for key, value in optional_secrets.items():
        if not value or any(placeholder in value for placeholder in placeholder_keywords):
            warnings.append(f"{key} is not configured - related features will be disabled")
    
    if warnings:
        for warning in warnings:
            logger.warning(warning)
    
    logger.info("All required production secrets validated successfully")


class Config:
    """Base configuration class"""

    # Flask Core
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')

    # Database
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL', 'sqlite:///snowboard_media.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_pre_ping': True,
        'pool_recycle': 300,
    }

    # Session (Flask's signed cookie)
    SESSION_PERMANENT = True
    PERMANENT_SESSION_LIFETIME = timedelta(hours=1)

    # Flask-Login
    REMEMBER_COOKIE_DURATION = timedelta(days=7)
    REMEMBER_COOKIE_SECURE = True
    REMEMBER_COOKIE_HTTPONLY = True

    # File Upload
    MAX_CONTENT_LENGTH = int(os.getenv('MAX_CONTENT_LENGTH', 524288000))  # 500MB
    UPLOAD_FOLDER = os.getenv('UPLOAD_FOLDER', 'app/static/uploads')
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'mp4', 'mov', 'avi'}

    # API Keys
    STRIPE_SECRET_KEY = os.getenv('STRIPE_SECRET_KEY')
    STRIPE_PUBLISHABLE_KEY = os.getenv('STRIPE_PUBLISHABLE_KEY')
    STRIPE_WEBHOOK_SECRET = os.getenv('STRIPE_WEBHOOK_SECRET')
    VIMEO_ACCESS_TOKEN = os.getenv('VIMEO_ACCESS_TOKEN')

    # Email Configuration
    MAIL_SERVER = os.getenv('MAIL_SERVER', 'smtp.gmail.com')
    MAIL_PORT = int(os.getenv('MAIL_PORT', 587))
    MAIL_USE_TLS = os.getenv('MAIL_USE_TLS', 'True').lower() == 'true'
    MAIL_USERNAME = os.getenv('MAIL_USERNAME')
    MAIL_PASSWORD = os.getenv('MAIL_PASSWORD')
    # With Resend the SMTP username is the word "resend", so the From address is its own setting.
    MAIL_DEFAULT_SENDER = os.getenv('MAIL_DEFAULT_SENDER') or os.getenv('MAIL_USERNAME')

    # Application Settings
    APP_NAME = os.getenv('APP_NAME', 'Momentum Crew')
    ADMIN_EMAIL = os.getenv('ADMIN_EMAIL', 'admin@momentumclips.com')
    SUPPORT_EMAIL = os.getenv('SUPPORT_EMAIL', 'social@momentumclips.com')

    # The crew's social accounts. Unset: the address in app/utils/seo.py; an account with no address is left off the pages.
    SOCIAL_INSTAGRAM = os.getenv('SOCIAL_INSTAGRAM')
    SOCIAL_TIKTOK = os.getenv('SOCIAL_TIKTOK')
    SOCIAL_YOUTUBE = os.getenv('SOCIAL_YOUTUBE')
    # Visitor counting (Vercel Web Analytics, no cookies). Set VISITOR_COUNT=on once it is switched on in the Vercel project.
    VISITOR_COUNT = os.getenv('VISITOR_COUNT', '').strip().lower() in ('1', 'true', 'on', 'yes')

    # Prices are hidden and every package button leads to the contact page until
    # the owners settle their prices (owner decision, 8 Dec 2026). Set to 'false' to show them.
    PRICES_ON_REQUEST = os.getenv('PRICES_ON_REQUEST', 'true').lower() != 'false'

    # Go-live facts read by the readiness page (GAPS.md G-11); both default to no
    LEGAL_CHECKED = os.getenv('LEGAL_CHECKED', 'no')
    # The public address. On the live Vercel deployment it is the main address unless SITE_URL says
    # otherwise, so canonical tags, the sitemap and link previews never name a vercel.app address.
    SITE_URL = os.getenv('SITE_URL') or (MAIN_SITE_URL if os.getenv('VERCEL_ENV') == 'production' else '')

    # Ownership tags for Google Search Console and Bing Webmaster Tools (the code from their HTML tag option)
    GOOGLE_SITE_VERIFICATION = os.getenv('GOOGLE_SITE_VERIFICATION', '')
    BING_SITE_VERIFICATION = os.getenv('BING_SITE_VERIFICATION', '')

    # Security
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = None
    WTF_CSRF_CHECK_DEFAULT = True
    CORS_ORIGINS = os.getenv('CORS_ORIGINS', 'http://localhost:5000').split(',')

    # Booking System
    BOOKING_ADVANCE_DAYS = 90  # How far in advance users can book
    BOOKING_BUFFER_HOURS = 24  # Minimum hours before booking date
    DEFAULT_BOOKING_DURATION = 4  # Default session duration in hours

    # Pagination
    ITEMS_PER_PAGE = 12
    ADMIN_ITEMS_PER_PAGE = 20


class DevelopmentConfig(Config):
    """Development configuration"""
    DEBUG = True
    TESTING = False

    # Use SQLite for development if MySQL not available
    if not os.getenv('DATABASE_URL'):
        SQLALCHEMY_DATABASE_URI = 'sqlite:///dev_snowboard_media.db'

    # Less strict security for development
    REMEMBER_COOKIE_SECURE = False
    WTF_CSRF_ENABLED = True  # CSRF enabled even in dev for better testing

    # Verbose logging
    SQLALCHEMY_ECHO = False  # Set to True to see SQL queries


class ProductionConfig(Config):
    """Production configuration"""
    DEBUG = False
    TESTING = False
    
    def __init__(self):
        # Validate all secrets on initialization
        validate_production_secrets()

    # Enforce HTTPS
    PREFERRED_URL_SCHEME = 'https'

    # Strict security
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    REMEMBER_COOKIE_SECURE = True
    REMEMBER_COOKIE_HTTPONLY = True

    # Database connection pooling
    # Vercel (VERCEL=1) runs many short-lived instances, so each keeps a tiny pool
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_pre_ping': True,
        'pool_recycle': 300,
        'pool_size': 1 if os.getenv('VERCEL') else 10,
        'max_overflow': 2 if os.getenv('VERCEL') else 20,
    }

    # Production logging
    LOG_TO_STDOUT = True
    LOG_LEVEL = 'INFO'


class TestingConfig(Config):
    """Testing configuration"""
    TESTING = True
    DEBUG = True
    PRICES_ON_REQUEST = False  # the suite covers the priced flow; test_prices_on_request.py covers the other

    # Use in-memory SQLite for tests
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'

    # Disable CSRF for easier testing
    WTF_CSRF_ENABLED = False

    # Fast password hashing for tests
    BCRYPT_LOG_ROUNDS = 4

    # Disable rate limiting in tests
    RATELIMIT_ENABLED = False


# Configuration dictionary
config_dict = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}


def get_config():
    """Get configuration for current_env()"""
    env = current_env()
    
    # Validate production secrets before returning config
    if env == 'production':
        validate_production_secrets()
    
    return config_dict.get(env, DevelopmentConfig)
