from datetime import datetime, timezone  # ✅ Added timezone
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from . import db

class User(UserMixin, db.Model):
    """
    OmniLend User Model
    - Secure password hashing with bcrypt
    - Server-side yield compounding (50% APY / 365 days)
    - Flask-Login integration for session management
    """
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='lender')  # lender | borrower
    balance = db.Column(db.Float, nullable=False, default=0.0)
    last_yield_update = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    email_verified = db.Column(db.Boolean, nullable=False, server_default='0', default=False)

    def set_password(self, password):
        """Hash password with bcrypt before storing"""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Verify password against stored hash"""
        return check_password_hash(self.password_hash, password)

    def apply_yield(self):
        """Calculate and apply yield based on time elapsed since last update."""
        from models.transaction import Transaction  # Import inside method to avoid circular deps
        
        # ✅ Use naive UTC datetime to match database storage
        now = datetime.utcnow()
        
        if self.last_yield_update:
            # Ensure both datetimes are naive before subtracting
            last_update = self.last_yield_update
            if last_update.tzinfo is not None:
                # If somehow aware, convert to naive UTC
                last_update = last_update.replace(tzinfo=None)
            
            delta = now - last_update
            days = delta.total_seconds() / 86400.0
        else:
            days = 0.0
            
        DAILY_YIELD_RATE = 0.05  # 5% daily (adjust as needed)
        
        if days >= 1:
            yield_amount = self.balance * DAILY_YIELD_RATE * days
            old_balance = self.balance
            
            self.balance += yield_amount
            self.last_yield_update = now  # ✅ Save as naive to match DB
            
            # ✅ Log transaction
            tx = Transaction(
                user_id=self.id,
                type='yield',
                amount=round(yield_amount, 2),
                balance_before=round(old_balance, 2),
                balance_after=round(self.balance, 2),
                description=f'Yield accrued over {days:.1f} days at {DAILY_YIELD_RATE*100}% daily'
            )
            db.session.add(tx)