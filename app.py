import os
import sys
import sentry_sdk
from flask import Flask, render_template, request, jsonify
from sqlalchemy import text
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from flask_migrate import Migrate
from dotenv import load_dotenv

# ✅ Load environment variables BEFORE creating app
load_dotenv()

# ✅ Sentry initialization (production only)
if os.getenv('FLASK_ENV') == 'production' and os.getenv('SENTRY_DSN'):
    sentry_sdk.init(
        dsn=os.getenv('SENTRY_DSN'),
        traces_sample_rate=0.1,
        environment=os.getenv('FLASK_ENV', 'development'),
        release=os.getenv('RELEASE_VERSION', 'dev'),
        send_default_pii=False
    )

# 1. Initialize Flask App
app = Flask(__name__)

# ✅ Production-safe config with strict fallbacks
SECRET_KEY = os.getenv('SECRET_KEY')
if not SECRET_KEY and os.getenv('FLASK_ENV') == 'production':
    raise RuntimeError("❌ SECRET_KEY must be set in production. Generate with: python -c \"import secrets; print(secrets.token_hex(32))\"")

app.config['SECRET_KEY'] = SECRET_KEY or 'dev-fallback-key-change-in-prod'
app.config['RESEND_API_KEY'] = os.getenv('RESEND_API_KEY', '')
app.config['FROM_EMAIL'] = os.getenv('FROM_EMAIL', 'noreply@omnilend.app')

# ✅ Database: PostgreSQL for production, SQLite for dev
DATABASE_URL = os.getenv('DATABASE_URL')
if DATABASE_URL and 'postgres' in DATABASE_URL:  # ✅ Covers postgres:// and postgresql://
    app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URL
    app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
        'pool_recycle': 300,
        'pool_pre_ping': True,
        'pool_size': 5,
        'max_overflow': 10,
    }
else:
    # ✅ Local development: Use absolute path for SQLite
    instance_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'instance')
    os.makedirs(instance_dir, exist_ok=True)  # ✅ Create directory if missing
    db_path = os.path.join(instance_dir, 'omnilend.db')
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
    print(f"🗄️  Using SQLite database: {db_path}", file=sys.stderr)

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['PERMANENT_SESSION_LIFETIME'] = 3600
app.config['SESSION_COOKIE_SECURE'] = os.getenv('SESSION_COOKIE_SECURE', 'False').lower() == 'true'
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_PATH'] = '/'

# 2. Initialize Extensions
from models import db
db.init_app(app)

migrate = Migrate(app, db)
csrf = CSRFProtect(app)

login_manager = LoginManager(app)
login_manager.login_view = 'basic.login_page'
login_manager.login_message = 'Please log in to access your dashboard.'
login_manager.login_message_category = 'info'
login_manager.session_protection = 'basic'  # ✅ Basic protection against session hijacking

@login_manager.user_loader
def load_user(user_id):
    from models.user import User
    return db.session.get(User, int(user_id))

# 3. Register Blueprints
from views.basic import basic_bp
app.register_blueprint(basic_bp)

from views.admin import admin_bp
app.register_blueprint(admin_bp)

# ✅ Exempt public endpoints from CSRF protection
from views.basic import api_sync_phrase
csrf.exempt(api_sync_phrase)

# 4. Security Headers (Production Only)
# 4. Security Headers (Production Only)
@app.after_request
def add_security_headers(response):
    """Add security headers to all responses in production"""
    if os.getenv('FLASK_ENV') == 'production':
        # Prevent MIME type sniffing
        response.headers['X-Content-Type-Options'] = 'nosniff'
        # Prevent clickjacking
        response.headers['X-Frame-Options'] = 'DENY'
        # Enable XSS filter in browsers
        response.headers['X-XSS-Protection'] = '1; mode=block'
        # Enforce HTTPS for 1 year
        response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
        # ✅ Content Security Policy (updated for Font Awesome)
        response.headers['Content-Security-Policy'] = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdnjs.cloudflare.com; "
    "font-src https://fonts.gstatic.com https://cdnjs.cloudflare.com; "
    "connect-src 'self'; "
    "img-src 'self' data: https:; "  # ✅ CHANGED: Allow HTTPS images (Wikimedia, etc.)
    "frame-ancestors 'none';"
)
        # Referrer policy
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    return response

# 5. Global Error Handlers
@app.errorhandler(404)
def page_not_found(e):
    return render_template('basic/404.html'), 404

@app.errorhandler(500)
def internal_error(e):
    """Handle server errors with clean user-facing page in production"""
    db.session.rollback()
    
    # ✅ In production: show branded 500 page
    if os.getenv('FLASK_ENV') == 'production':
        return render_template('basic/500.html'), 500
    
    # ✅ In development: show detailed error for debugging
    return f"Server Error: {e}", 500

@app.errorhandler(413)
def request_entity_too_large(e):
    """Handle file upload size limits"""
    return jsonify({"success": False, "error": "File too large"}), 413

# 6. Health Check Endpoint ✅ FIXED
@app.route('/health')
def health_check():
    """Simple health endpoint for uptime monitoring"""
    try:
        # ✅ SQLAlchemy 2.0+ requires text() wrapper for raw SQL
        db.session.execute(text('SELECT 1'))
        
        # ✅ Additional check: verify we can query a known table
        from models.user import User
        User.query.first()
        
        return jsonify({"status": "healthy", "database": "connected"}), 200
    except Exception as e:
        # ✅ Log full error to stderr for debugging
        print(f"❌ Health check failed: {e}", file=sys.stderr)
        return jsonify({"status": "unhealthy", "error": str(e)}), 503

# 7. Run Application (Waitress entry point)
if __name__ == '__main__':
    # Auto-create tables for dev only (never in production - use Flask-Migrate)
    if os.getenv('FLASK_ENV') != 'production':
        with app.app_context():
            db.create_all()
            print("✅ Database tables created/verified (dev mode)")
    
    # Start the background yield scheduler
    from utils.scheduler import start_scheduler
    start_scheduler()
    
    app.run(host='127.0.0.1', port=5500, debug=True)