from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from flask_login import login_required, current_user
from models import db
from models.user import User
from models.audit import AdminAudit
import logging

logger = logging.getLogger(__name__)
admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

# 🔒 Simple admin gate: only allow specific email(s)
ADMIN_EMAILS = ["bornkingc291@gmail.com"]  # ✅ Add more emails here if needed

def admin_required(f):
    """Decorator: block access unless current_user is an admin"""
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated or current_user.email not in ADMIN_EMAILS:
            flash('Admin access required.', 'error')
            return redirect(url_for('basic.login_page'))
        return f(*args, **kwargs)
    wrapped.__name__ = f.__name__
    return wrapped

@admin_bp.route("/")
@login_required
@admin_required
def dashboard():
    """Admin dashboard: list all users with basic stats"""
    # Get filter params from URL
    search = request.args.get('search', '').strip().lower()
    role_filter = request.args.get('role', '')
    verified_filter = request.args.get('verified', '')  # 'true', 'false', or ''
    
    # Base query
    query = User.query
    
    # Apply filters
    if search:
        query = query.filter(
            (User.email.ilike(f'%{search}%')) | 
            (User.username.ilike(f'%{search}%'))
        )
    if role_filter:
        query = query.filter_by(role=role_filter)
    if verified_filter == 'true':
        query = query.filter_by(email_verified=True)
    elif verified_filter == 'false':
        query = query.filter_by(email_verified=False)
    
    # Execute query + calculate stats
    users = query.order_by(User.created_at.desc()).all()
    total_users = User.query.count()
    total_balance = db.session.query(db.func.sum(User.balance)).scalar() or 0
    verified_count = User.query.filter_by(email_verified=True).count()
    
    return render_template(
        "admin/dashboard.html",
        users=users,
        stats={
            'total_users': total_users,
            'total_balance': total_balance,
            'verified_count': verified_count,
            'unverified_count': total_users - verified_count
        },
        filters={
            'search': search,
            'role': role_filter,
            'verified': verified_filter
        }
    )

@admin_bp.route("/api/users/<int:user_id>/balance", methods=["POST"])
@login_required
@admin_required
def update_balance(user_id):
    """
    API: Admin-adjust a user's balance.
    Automatically logs the change in admin_audit table + user transaction history.
    """
    try:
        from datetime import datetime  # ✅ Import Python datetime
        from models.transaction import Transaction
        
        # Parse input
        data = request.get_json() if request.is_json else request.form
        if not data:
            return jsonify({"success": False, "error": "No data received"}), 400

        new_balance = float(data.get('balance', 0))
        reason = data.get('reason', 'Admin adjustment')
        
        # Get target user
        user = User.query.get_or_404(user_id)
        old_balance = user.balance
        
        # ✅ 1. Create Audit Log Entry
        audit_entry = AdminAudit(
            admin_email=current_user.email,
            target_user_email=user.email,
            action_type='balance_update',
            old_value=str(old_balance),
            new_value=str(new_balance),
            reason=reason,
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent', 'Unknown')
        )
        db.session.add(audit_entry)
        
        # ✅ 2. Update Balance (use Python datetime, NOT db.func.now())
        user.balance = new_balance
        user.last_yield_update = datetime.utcnow()  # ✅ FIXED: Matches SQLite datetime storage
        
        # ✅ 3. Log Transaction for user history
        tx = Transaction(
            user_id=user.id,
            type='admin_adjustment',
            amount=round(new_balance - old_balance, 2),
            balance_before=round(old_balance, 2),
            balance_after=round(new_balance, 2),
            description=f'Admin adjustment: {reason}'
        )
        db.session.add(tx)
        db.session.commit()
        
        logger.info(f"🔧 Admin {current_user.email} updated {user.email} balance: ${old_balance} -> ${new_balance}")
        
        return jsonify({
            "success": True,
            "message": f"Balance updated: ${old_balance:.2f} -> ${new_balance:.2f}",
            "new_balance": new_balance
        }), 200
        
    except Exception as e:
        db.session.rollback()
        # ✅ Log full traceback for debugging
        import traceback
        logger.error(f"❌ Balance update error: {type(e).__name__} - {e}")
        logger.error(f"❌ Traceback:\n{traceback.format_exc()}")
        
        # ✅ TEMP: Show actual error in response for debugging (remove before production)
        return jsonify({"success": False, "error": f"Database error: {str(e)}"}), 500
    
# ✅ FIXED: This route was incorrectly indented inside update_balance()
@admin_bp.route("/audit")
@login_required
@admin_required
def audit_logs():
    """View all admin audit logs"""
    # Get latest 50 logs (can add pagination later)
    logs = AdminAudit.query.order_by(AdminAudit.created_at.desc()).limit(50).all()
    
    return render_template(
        "admin/audit.html",
        logs=logs,
        stats={
            'total_logs': AdminAudit.query.count()
        }
    )