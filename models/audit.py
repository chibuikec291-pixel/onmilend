from datetime import datetime, timezone
# ✅ Import the shared db instance from models/__init__.py
from models import db

class AdminAudit(db.Model):
    """
    Audit log for admin actions (balance changes, user modifications, etc.)
    """
    __tablename__ = 'admin_audit'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Who did it
    admin_email = db.Column(db.String(120), nullable=False, index=True)
    
    # What was changed
    target_user_email = db.Column(db.String(120), nullable=False, index=True)
    action_type = db.Column(db.String(50), nullable=False)  # 'balance_update', 'user_edit', etc.
    
    # Before/after values
    old_value = db.Column(db.String(255))  # JSON string or simple value
    new_value = db.Column(db.String(255))
    
    # Context
    reason = db.Column(db.Text)  # Admin-provided reason for change
    ip_address = db.Column(db.String(45))  # IPv6 max length
    user_agent = db.Column(db.String(255))
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    
    def __repr__(self):
        return f"<AdminAudit {self.action_type} by {self.admin_email} for {self.target_user_email}>"
    
    def to_dict(self):
        """Serialize for API responses"""
        return {
            'id': self.id,
            'admin_email': self.admin_email,
            'target_user_email': self.target_user_email,
            'action_type': self.action_type,
            'old_value': self.old_value,
            'new_value': self.new_value,
            'reason': self.reason,
            'ip_address': self.ip_address,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }