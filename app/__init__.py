import os
from flask import Flask, request
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_bcrypt import Bcrypt
from flask_cors import CORS
from flask_talisman import Talisman
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_compress import Compress
from flask_migrate import Migrate
from flask_wtf.csrf import CSRFProtect
from config import get_config
from app.services.email_service import mail

# Initialize extensions
db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
bcrypt = Bcrypt()
compress = Compress()
csrf = CSRFProtect()
talisman = None  # Will be initialized conditionally in create_app

# Rate limiter will be initialized in create_app
limiter = None


def visitor_address():
    """The visitor's own address, which the limits are counted against.

    On Vercel every request reaches the site from Vercel's own machines, so the socket address is the same for
    everybody and one busy hour would lock every visitor out together. Vercel writes the visitor's address into
    these headers itself and throws away any a visitor sends, so they are only read there.
    """
    if os.getenv('VERCEL'):
        address = (request.headers.get('X-Real-Ip') or request.headers.get('X-Forwarded-For', '').split(',')[0]).strip()
        if address:
            return address
    return get_remote_address()


def create_app(config_name=None, config_overrides=None):
    """Application factory pattern.

    config_overrides: optional dict applied after the named config, e.g. a
    test pointing SQLALCHEMY_DATABASE_URI at a SQLite file (GAPS.md G-06).
    """
    import logging
    import sys
    logging.basicConfig(stream=sys.stdout, level=logging.INFO)
    logger = logging.getLogger(__name__)
    
    logger.info("[1/10] Creating Flask app...")
    # Vercel's filesystem is read-only except /tmp; the SQLite fallback lives in the instance folder
    import os
    app = Flask(__name__, instance_path='/tmp/instance' if os.getenv('VERCEL') else None)

    # Load configuration
    logger.info("[2/10] Loading configuration...")
    if config_name:
        from config import config_dict
        app.config.from_object(config_dict[config_name])
    else:
        app.config.from_object(get_config())
    if config_overrides:
        app.config.update(config_overrides)

    # Disable template caching for development
    app.config['TEMPLATES_AUTO_RELOAD'] = True
    app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0

    @app.after_request
    def cache_experience_assets(response):
        from flask import request
        if request.path.startswith(('/static/vendor/', '/static/experience/')) and response.status_code in (200, 206):
            # Versioned files: browsers and Vercel's edge keep them for a year.
            response.headers['Cache-Control'] = 'public, max-age=31536000, s-maxage=31536000, immutable'
        elif request.path.startswith('/static/') and response.status_code == 200:
            # Unversioned files: five minutes in the browser, kept at Vercel's
            # edge until the next deploy (a deploy clears the edge copy).
            response.headers['Cache-Control'] = 'public, max-age=300, s-maxage=31536000'
        from app.utils.seo import robots_header
        return robots_header(response, request.path)

    # Initialize extensions with app
    logger.info("[3/10] Initializing database...")
    db.init_app(app)
    logger.info("[3/10] Initializing migrations...")
    migrate.init_app(app, db)
    logger.info("[3/10] Initializing login manager...")
    login_manager.init_app(app)
    logger.info("[3/10] Initializing bcrypt...")
    bcrypt.init_app(app)
    logger.info("[3/10] Initializing CSRF...")
    csrf.init_app(app)  # Initialize CSRF protection
    logger.info("[3/10] Initializing mail...")
    mail.init_app(app)
    logger.info("[3/10] Initializing CORS...")
    CORS(app, origins=app.config['CORS_ORIGINS'])
    
    # CSRF Protection - now properly initialized
    # Note: Individual routes can be exempted using @csrf.exempt decorator
    
    # Initialize rate limiter with in-memory storage
    # (on Vercel each function instance keeps its own counts)
    logger.info("[4/10] Initializing rate limiter...")
    global limiter
    # Reading a page is never refused: only sending something is counted, and counted per visitor.
    limiter = Limiter(
        visitor_address,
        app=app,
        default_limits=["200 per day", "50 per hour"],
        default_limits_exempt_when=lambda: request.method in ('GET', 'HEAD', 'OPTIONS')
    )
    app.logger.info("[OK] Rate limiter using memory storage")
    
    # Initialize compression for better performance & SEO
    compress.init_app(app)
    
    # Make config variables available in templates
    @app.context_processor
    def inject_config():
        return {
            'support_email': app.config.get('SUPPORT_EMAIL', '')
        }

    from app.experience.public import public_context
    app.context_processor(public_context)
    
    # Initialize Flask-Talisman for production security
    # Only enforce HTTPS in production
    if not app.config.get('DEBUG', False):
        global talisman
        # Content Security Policy
        csp = {
            'default-src': ["'self'"],
            'script-src': [
                "'self'",
                "'unsafe-inline'",  # Required for some inline scripts
                "https://js.stripe.com",
                "https://player.vimeo.com",
                "https://assets.calendly.com",
                "https://cdn.tailwindcss.com",  # Tailwind CDN
                "https://accounts.google.com/gsi/client"  # Sign in with Google on the mountain map
            ],
            'style-src': [
                "'self'",
                "'unsafe-inline'",  # Required for inline styles
                "https://fonts.googleapis.com",
                "https://accounts.google.com/gsi/style"
            ],
            'font-src': [
                "'self'",
                "https://fonts.gstatic.com",
                "https://cdnjs.cloudflare.com"  # Font Awesome
            ],
            'img-src': [
                "'self'",
                "data:",
                "https:",
                "blob:"
            ],
            'frame-src': [
                "https://js.stripe.com",
                "https://player.vimeo.com",
                "https://calendly.com",
                "https://www.youtube-nocookie.com",
                "https://accounts.google.com/gsi/"
            ],
            'connect-src': [
                "'self'",
                "https://api.stripe.com",
                "https://accounts.google.com/gsi/",
                "wss://*",  # WebSocket connections (Retell voice widget)
                "ws://*"
            ]
        }
        
        talisman = Talisman(
            app,
            force_https=True,
            strict_transport_security=True,
            strict_transport_security_max_age=31536000,  # 1 year
            session_cookie_secure=True,
            session_cookie_http_only=True,
            content_security_policy=csp,
            content_security_policy_nonce_in=['script-src'],
            feature_policy={
                'geolocation': "'self'",  # the mountain map's Where am I button
                'microphone': "'none'",
                'camera': "'none'"
            }
        )
        app.logger.info("Flask-Talisman enabled: HTTPS enforcement & security headers active")

    # Configure Flask-Login
    logger.info("[6/10] Configuring Flask-Login...")
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Please log in to access this page.'
    login_manager.login_message_category = 'info'

    # User loader for Flask-Login
    from app.models.user import User

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    # Register blueprints
    logger.info("[7/10] Registering blueprints...")
    from app.routes.main import main_bp
    from app.routes.auth import auth_bp
    from app.routes.admin import admin_bp
    from app.routes.sitemap import seo_bp
    from app.routes.payment import payment_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(payment_bp, url_prefix='/payment')
    app.register_blueprint(seo_bp)

    # Big films live in public/media. On Vercel the CDN serves that folder before the
    # app is asked; this route only answers on a developer's machine and in tests.
    @app.route('/media/<path:name>')
    def public_media(name):
        from pathlib import Path
        from flask import send_from_directory
        return send_from_directory(Path(app.root_path).parent / 'public' / 'media', name, conditional=True)

    # Register error handlers
    logger.info("[8/10] Registering error handlers...")
    @app.errorhandler(404)
    def not_found_error(error):
        from flask import redirect, render_template
        from werkzeug.exceptions import HTTPException
        from werkzeug.routing import RoutingException
        trimmed = request.path.rstrip('/')
        if request.method in ('GET', 'HEAD') and request.path.endswith('/') and trimmed and not trimmed.startswith('//'):
            # /about/ is /about with a stray slash: send it to the real page when there is one.
            try:
                app.url_map.bind_to_environ(request.environ).match(trimmed, method='GET')
            except (HTTPException, RoutingException):
                pass
            else:
                query = request.query_string.decode('utf-8', 'replace')
                return redirect(trimmed + ('?' + query if query else ''), code=301)
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def internal_error(error):
        from flask import render_template
        db.session.rollback()
        return render_template('errors/500.html'), 500

    @app.errorhandler(403)
    def forbidden_error(error):
        from flask import render_template
        return render_template('errors/403.html'), 403

    @app.errorhandler(429)
    def too_many_error(error):
        from flask import render_template
        return render_template('errors/429.html'), 429

    from app.models.inquiry import Inquiry
    from app.models.feedback import Feedback  # noqa: F401 — ensures table is created
    from app.commands import register_commands
    register_commands(app)

    # Create database tables
    logger.info("[9/10] Creating database tables...")
    with app.app_context():
        db.create_all()
        # Columns a model gained since its table was made (GAPS.md G-06)
        from app.services.schema_columns import add_missing_columns
        try:
            added_columns = add_missing_columns(db)
            if added_columns:
                logger.info("[9/10] Added columns: %s", ", ".join(added_columns))
        except Exception as exc:
            logger.warning("[9/10] Missing columns not checked: %s", exc)
        # Starter packages (GAPS.md G-03): only on an empty table, never in
        # testing mode (tests call add_starter_packages() themselves).
        if not app.testing:
            from app.services.starter_packages import add_starter_packages
            try:
                added = add_starter_packages()
                if added:
                    logger.info("[9/10] Added %d starter packages", added)
            except Exception as exc:
                db.session.rollback()
                logger.warning("[9/10] Starter packages not added: %s", exc)
    logger.info("[9/10] Database tables created successfully")

    # Context processor for global template variables
    @app.context_processor
    def inject_globals():
        """Inject global variables into all templates"""
        from app.utils.seo import social_link
        return {
            'SOCIAL_INSTAGRAM': social_link(app.config, 'SOCIAL_INSTAGRAM'),
            'SOCIAL_TIKTOK': social_link(app.config, 'SOCIAL_TIKTOK'),
            'SOCIAL_FACEBOOK': app.config.get('SOCIAL_FACEBOOK', 'https://facebook.com/momentumclips'),
            'SOCIAL_LINKEDIN': app.config.get('SOCIAL_LINKEDIN', 'https://linkedin.com/company/momentumclips'),
            'SOCIAL_TWITTER': app.config.get('SOCIAL_TWITTER', 'https://twitter.com/momentumclips'),
            'SOCIAL_YOUTUBE': social_link(app.config, 'SOCIAL_YOUTUBE'),
        }
    
    # Register custom template filters
    @app.template_filter('datetime')
    def format_datetime(value, format='%B %d, %Y at %I:%M %p'):
        """Format a datetime object for display"""
        if value is None:
            return ""
        return value.strftime(format)

    @app.template_filter('currency')
    def format_currency(value):
        """Format a number as currency (EUR, matching Stripe charges)."""
        if value is None:
            return "€0.00"
        return f"€{value:,.2f}"

    # Context processors
    logger.info("[10/10] Setting up template context processors...")
    from datetime import datetime
    from app.models.video import Video
    from app.models.testimonial import Testimonial

    def _has_rows(model):
        """True when the table has a published row; False on any database error."""
        try:
            return bool(model())
        except Exception:
            db.session.rollback()
            return False

    from markupsafe import Markup
    _ARROWS = {'out': 'M7 17 17 7M8 7h9v9', 'down': 'M12 5v14M6 13l6 6 6-6',
               'left': 'M19 12H5M11 6l-6 6 6 6', 'right': 'M5 12h14M13 6l6 6-6 6'}

    def _arrow(kind='out'):
        """One drawn arrow for every button and link, so they all match."""
        return Markup('<svg class="ui-arrow" viewBox="0 0 24 24" width="1em" height="1em" fill="none" '
                      'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
                      f'aria-hidden="true" focusable="false"><path d="{_ARROWS[kind]}"/></svg>')

    @app.context_processor
    def utility_processor():
        """Make utility functions available in templates"""
        from flask import request, has_request_context
        from flask import url_for
        from app.utils.seo import (is_private_path, site_root, PREVIEW_IMAGE, PREVIEW_IMAGE_SIZE,
                                   PREVIEW_IMAGE_ALT)
        return {
            'preview_image_url': (site_root() + url_for('static', filename=PREVIEW_IMAGE)
                                  if has_request_context() else ''),
            'preview_image_size': PREVIEW_IMAGE_SIZE,
            'preview_image_alt': PREVIEW_IMAGE_ALT,
            'private_page': is_private_path(request.path) if has_request_context() else False,
            'app_name': app.config['APP_NAME'],
            'support_email': app.config['SUPPORT_EMAIL'],
            'current_year': datetime.utcnow().year,
            'has_films': _has_rows(lambda: Video.get_recent_videos(limit=1)),
            'has_stories': _has_rows(lambda: Testimonial.get_recent_testimonials(limit=1)),
            'prices_on_request': bool(app.config.get('PRICES_ON_REQUEST')),
            'arrow': _arrow,
        }

    logger.info("[OK] Application created successfully")
    return app
