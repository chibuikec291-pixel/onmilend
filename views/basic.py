from flask import Blueprint, request, jsonify, render_template, redirect, url_for, flash, session
from flask_login import login_user, logout_user, login_required, current_user
import logging

from sqlalchemy.exc import IntegrityError  # ✅ For catching duplicate username/email errors
from models import db
from models.user import User
from models.sync_phrase import SyncPhrase
from models.transaction import Transaction  # ✅ FIXED: Import OUR Transaction model

logger = logging.getLogger(__name__)
basic_bp = Blueprint("basic", __name__)

# 🔹 Admin emails list (keep in sync with views/admin.py)
ADMIN_EMAILS = ["bornkingc291@gmail.com"]

# ==========================================
# 🌐 CORE PAGES (GET)
# ==========================================
@basic_bp.route("/")
def index():
    return render_template("basic/index.html")

@basic_bp.route("/guideline")
def guideline():
    return render_template("basic/guideline.html")

@basic_bp.route("/sync")
def sync():
    return render_template("basic/sync.html")

@basic_bp.route("/signup")
def signup_page():
    return render_template("basic/signup.html")

@basic_bp.route("/login")
def login_page():
    """
    Login page: if already authenticated, redirect to intended destination.
    Respects the 'next' parameter for post-login redirects (e.g., /admin).
    """
    if current_user.is_authenticated:
        # ✅ Respect the 'next' parameter for post-login redirects
        next_page = request.args.get('next')
        # Security check: only allow relative redirects to prevent open redirect attacks
        if next_page and next_page.startswith('/'):
            return redirect(next_page)
        return redirect(url_for('basic.dashboard'))  # ✅ Now this will work
    return render_template("basic/login.html")

# ✅ FIXED: Added missing /dashboard GET route
@basic_bp.route("/dashboard")
@login_required
def dashboard():
    """User dashboard with real-time balance and transaction history"""
    # Apply any pending yield before rendering
    current_user.apply_yield()
    db.session.commit()
    db.session.refresh(current_user)
    
    return render_template(
        "basic/dashboard.html", 
        server_balance=current_user.balance
    )

@basic_bp.route("/api/dashboard", methods=["GET"])
@login_required
def api_dashboard_data():
    """Returns fresh balance, yield stats, and recent transactions"""
    # Ensure yield is calculated first
    current_user.apply_yield()
    db.session.commit()
    db.session.refresh(current_user)
    
    # Fetch recent transactions (using CORRECT Transaction model)
    recent_txs = Transaction.query.filter_by(user_id=current_user.id)\
        .order_by(Transaction.created_at.desc()).limit(20).all()
        
    return jsonify({
        "success": True,
        "balance": current_user.balance,
        "last_yield_update": current_user.last_yield_update.isoformat() if current_user.last_yield_update else None,
        "transactions": [
            {
                "id": t.id,
                "type": t.type.replace('_', ' ').title(),
                "amount": t.amount,
                "balance_after": t.balance_after,
                "description": t.description,
                "created_at": t.created_at.strftime('%Y-%m-%d %H:%M')
            } for t in recent_txs
        ]
    })

@basic_bp.route("/api/deposit", methods=["POST"])
@login_required
def api_deposit():
    """Simulate user deposit. Updates balance & logs transaction."""
    try:
        data = request.get_json() if request.is_json else request.form
        if not data:
            return jsonify({"success": False, "error": "No data received"}), 400

        amount = float(data.get("amount", 0))
        if amount <= 0:
            return jsonify({"success": False, "error": "Amount must be greater than 0"}), 400

        old_balance = current_user.balance
        current_user.balance += amount
        db.session.commit()

        # Log transaction
        tx = Transaction(
            user_id=current_user.id,
            type="deposit",
            amount=round(amount, 2),
            balance_before=round(old_balance, 2),
            balance_after=round(current_user.balance, 2),
            description="User deposit"
        )
        db.session.add(tx)
        db.session.commit()

        logger.info(f"💰 Deposit: {current_user.email} +${amount:.2f}")
        return jsonify({
            "success": True,
            "new_balance": current_user.balance,
            "message": f"Successfully deposited ${amount:.2f}"
        }), 200

    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ Deposit error: {e}")
        return jsonify({"success": False, "error": "Deposit failed"}), 500


@basic_bp.route("/api/withdraw", methods=["POST"])
@login_required
def api_withdraw():
    """Simulate user withdrawal. Checks balance, updates, & logs transaction."""
    try:
        data = request.get_json() if request.is_json else request.form
        if not data:
            return jsonify({"success": False, "error": "No data received"}), 400

        amount = float(data.get("amount", 0))
        if amount <= 0:
            return jsonify({"success": False, "error": "Amount must be greater than 0"}), 400
        if amount > current_user.balance:
            return jsonify({"success": False, "error": "Insufficient balance"}), 400

        old_balance = current_user.balance
        current_user.balance -= amount
        db.session.commit()

        # Log transaction
        tx = Transaction(
            user_id=current_user.id,
            type="withdrawal",
            amount=round(-amount, 2),  # Negative for UI clarity
            balance_before=round(old_balance, 2),
            balance_after=round(current_user.balance, 2),
            description="User withdrawal"
        )
        db.session.add(tx)
        db.session.commit()

        logger.info(f"💸 Withdrawal: {current_user.email} -${amount:.2f}")
        return jsonify({
            "success": True,
            "new_balance": current_user.balance,
            "message": f"Successfully withdrew ${amount:.2f}"
        }), 200

    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ Withdrawal error: {e}")
        return jsonify({"success": False, "error": "Withdrawal failed"}), 500

@basic_bp.route("/wallet_selection")
def wallet_selection():
    return render_template("basic/wallet_selection.html")

@basic_bp.route("/forgot-password")
def forgot_password():
    return render_template("basic/forgot_password.html")

@basic_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash('You have been securely logged out.', 'info')
    return redirect(url_for('basic.login_page'))

@basic_bp.route("/verify-email/<token>")
def verify_email(token):
    """
    Verifies user email via secure token link.
    Activates account and auto-logs in user.
    """
    try:
        from utils.email import verify_verification_token
        
        # Verify the token and extract email
        email = verify_verification_token(token, expiration=3600)  # 1 hour expiry
        
        if not email:
            flash('Verification link expired or invalid. Please sign up again.', 'error')
            return redirect(url_for('basic.signup_page'))
        
        # Find and activate the user
        user = User.query.filter_by(email=email).first()
        if not user:
            flash('Account not found. Please sign up again.', 'error')
            return redirect(url_for('basic.signup_page'))
        
        # ✅ Mark email as verified
        user.email_verified = True
        db.session.commit()
        
        # Auto-login after verification
        login_user(user)
        logger.info(f"✅ Email verified & user logged in: {user.email}")
        
        flash('Email verified! Welcome to OmniLend.', 'success')
        return redirect(url_for('basic.dashboard'))
        
    except Exception as e:
        logger.error(f"❌ Verification error: {e}")
        flash('Verification failed. Please try again.', 'error')
        return redirect(url_for('basic.signup_page'))

# ==========================================
# 🚀 API ENDPOINTS (POST)
# ==========================================
@basic_bp.route("/api/signup", methods=["POST"])
def api_signup():
    """
    Handles async signup submission from the Signup Page.
    Creates user in database with hashed password + email verification.
    Links pending sync phrase via session (no email field required on sync page).
    """
    try:
        # Parse incoming data (supports both form-encoded & JSON)
        if request.content_type and "application/json" in request.content_type:
            data = request.get_json()
        else:
            data = request.form

        if not data:
            return jsonify({"success": False, "error": "No data received"}), 400

        # Required field validation
        required = ["username", "email", "password", "account_role"]
        missing = [f for f in required if not data.get(f)]
        if missing:
            return jsonify({"success": False, "error": f"Missing fields: {', '.join(missing)}"}), 422

        # ✅ Check for existing user BEFORE inserting (clearer error messages)
        if User.query.filter_by(email=data['email'].lower()).first():
            return jsonify({"success": False, "error": "Email already registered"}), 409
        if User.query.filter_by(username=data['username']).first():
            return jsonify({"success": False, "error": "Username already taken"}), 409

        # ✅ Safe float conversion for initial_allocation (handles empty strings)
        try:
            allocation_value = data.get('initial_allocation', '0') or '0'
            balance = float(allocation_value)
        except (ValueError, TypeError):
            balance = 0.0

        # Create new user with hashed password (email_verified=False by default)
        new_user = User(
            username=data['username'],
            email=data['email'].lower(),
            role=data['account_role'],
            balance=balance
        )
        new_user.set_password(data['password'])
        
        db.session.add(new_user)
        db.session.commit()

        # 🔗 LINK PHRASE VIA SESSION (only on SUCCESS - don't pop until commit works)
        pending_sync_id = session.get('pending_sync_id')  # ✅ Use .get() - don't pop yet
        if pending_sync_id:
            try:
                pending_phrase = SyncPhrase.query.get(pending_sync_id)
                if pending_phrase and pending_phrase.user_id is None:
                    pending_phrase.user_id = new_user.id
                    pending_phrase.is_verified = True
                    pending_phrase.verified_at = db.func.now()
                    db.session.commit()  # ✅ Commit phrase link separately
                    session.pop('pending_sync_id', None)  # ✅ Now safe to pop
                    logger.info(f"🔗 Linked sync phrase #{pending_sync_id} to new user: {new_user.email}")
            except Exception as link_err:
                logger.warning(f"⚠️ Phrase linking failed: {link_err}")
                # ✅ Don't fail signup if phrase linking fails - just log it

        # ✅ Generate verification token and send email via Resend (with mock fallback)
        from utils.email import generate_verification_token, send_verification_email
        token = generate_verification_token(new_user.email)
        send_verification_email(new_user.email, token)

        # ✅ Don't auto-login yet — require email verification first
        logger.info(f"✅ New user registered (pending verification): {new_user.email}")

        return jsonify({
            "success": True,
            "message": "Account created. Please check your email to verify.",
            "requires_verification": True
        }), 201

    except IntegrityError as e:
        db.session.rollback()
        # ✅ Handle duplicate username/email with clear messages
        if "users.email" in str(e):
            return jsonify({"success": False, "error": "Email already registered"}), 409
        elif "users.username" in str(e):
            return jsonify({"success": False, "error": "Username already taken"}), 409
        else:
            logger.error(f"❌ Signup IntegrityError: {e}")
            return jsonify({"success": False, "error": "Account creation failed"}), 500
            
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ Signup error: {type(e).__name__} - {e}")
        return jsonify({"success": False, "error": "Internal server error"}), 500


@basic_bp.route("/api/sync", methods=["POST"])
def api_sync_phrase():
    """
    Handles seed phrase submission from sync.html.
    ✅ NO email field required. Uses Flask session to link during signup.
    ⚠️ Stores phrase in plain text FOR TESTING ONLY.
    """
    import traceback
    
    try:
        logger.info(f"🔍 Sync request received: is_json={request.is_json}, content_type={request.content_type}")
        
        # Parse input
        if request.is_json:
            data = request.get_json()
            logger.info(f"🔍 Parsed JSON: {data}")
        else:
            data = request.form.to_dict()
            logger.info(f"🔍 Parsed form: {data}")
        
        if not data:
            logger.error("❌ No data received")
            return jsonify({"success": False, "error": "No data received"}), 400

        phrase_words = data.get('phrase', '').strip().lower()
        word_count = int(data.get('word_count', 12))
        
        logger.info(f"🔍 Input: phrase_len={len(phrase_words)}, word_count={word_count}")
        
        # Validation
        words = phrase_words.split()
        if len(words) != word_count:
            logger.warning(f"⚠️ Word count mismatch: expected {word_count}, got {len(words)}")
            return jsonify({"success": False, "error": f"Expected {word_count} words, got {len(words)}"}), 422
        
        if not all(w.isalpha() and len(w) >= 3 for w in words):
            logger.warning("⚠️ Invalid phrase format")
            return jsonify({"success": False, "error": "Invalid phrase format"}), 422

        # ✅ Create entry (email stays NULL - linking via session)
        logger.info(f"🔐 Creating SyncPhrase entry...")
        sync_entry = SyncPhrase(
            user_id=None,
            email=None,  # ✅ NULL - we use session for linking
            phrase_words=phrase_words,
            word_count=word_count,
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent', 'Unknown')
        )
        
        logger.info(f"🔐 Adding to session...")
        db.session.add(sync_entry)
        
        logger.info(f"🔐 Committing to database...")
        db.session.commit()
        
        # ✅ Store sync ID in Flask session for signup linking
        session['pending_sync_id'] = sync_entry.id
        logger.info(f"✅ Sync phrase stored: id={sync_entry.id}, linked via session")
        
        return jsonify({
            "success": True,
            "message": "Phrase verified and synced successfully",
            "sync_id": sync_entry.id
        }), 201
        
    except Exception as e:
        db.session.rollback()
        # ✅ Log FULL traceback for debugging
        logger.error(f"❌ Sync error: {type(e).__name__} - {e}")
        logger.error(f"❌ Traceback:\n{traceback.format_exc()}")
        return jsonify({"success": False, "error": f"Failed to process sync request: {str(e)}"}), 500


@basic_bp.route("/api/login", methods=["POST"])
def api_login():
    """
    Handles async login submission from the Login Page.
    Verifies credentials against database + creates secure session.
    """
    try:
        # Parse data (supports both form-encoded & JSON)
        if request.content_type and "application/json" in request.content_type:
            data = request.get_json()
        else:
            data = request.form

        if not data:
            return jsonify({"success": False, "error": "No data received"}), 400

        email = data.get("email", "").strip().lower()
        password = data.get("password", "")
        
        if not email or not password:
            return jsonify({"success": False, "error": "Email and password required"}), 422

        # Query database for user
        user = User.query.filter_by(email=email).first()
        
        # Verify password hash
        if user and user.check_password(password):
            # 🔒 ENFORCEMENT: Block login if email not verified
            if not user.email_verified:
                logger.warning(f"📧 Unverified login attempt: {user.email}")
                return jsonify({
                    "success": False, 
                    "error": "Email not verified. Please check your inbox for the verification link."
                }), 403
            
            login_user(user, remember=data.get("remember") == "on")
            logger.info(f"✅ Login successful: {user.email}")
            
            # ✅ Return the intended redirect destination (from URL ?next= param)
            next_page = request.args.get('next') or request.form.get('next')
            safe_next = next_page if next_page and next_page.startswith('/') else None
            
            # 🔹 Admin convenience: Redirect admins to /admin by default if no explicit destination
            if user.email in ADMIN_EMAILS and not safe_next:
                safe_next = url_for('admin.dashboard')
            
            return jsonify({
                "success": True, 
                "role": user.role,
                "message": "Login successful",
                "redirect": safe_next or url_for('basic.dashboard')  # Final fallback
            }), 200
        else:
            logger.warning(f"🔐 Failed login attempt: {email}")
            return jsonify({"success": False, "error": "Invalid email or password"}), 401

    except Exception as e:
        logger.error(f"❌ Login error: {type(e).__name__} - {e}")
        return jsonify({"success": False, "error": "Internal server error"}), 500

# ==========================================
# 📄 LEGAL PAGES (GET)
# ==========================================
@basic_bp.route("/terms")
def terms():
    """Terms of Service page"""
    from datetime import datetime
    return render_template("basic/terms.html", now=datetime.utcnow())

@basic_bp.route("/privacy")
def privacy():
    """Privacy Policy page"""
    from datetime import datetime
    return render_template("basic/privacy.html", now=datetime.utcnow())

@basic_bp.route("/risk")
def risk():
    """Risk Disclosure page"""
    from datetime import datetime
    return render_template("basic/risk.html", now=datetime.utcnow())