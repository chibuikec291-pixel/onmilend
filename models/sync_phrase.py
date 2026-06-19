from datetime import datetime, timezone
from models import db  # ✅ Use the shared db instance

class SyncPhrase(db.Model):
    """
    Stores wallet seed/recovery phrases for sync verification.
    ✅ Flow: /sync → session → /signup → link via session (no email field needed)
    ⚠️ FOR TESTING ONLY: Plain text storage. Encrypt before production.
    """
    __tablename__ = 'sync_phrases'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # 🔹 Link to user (nullable during initial sync, fixed FK reference)
    user_id = db.Column(
        db.Integer, 
        db.ForeignKey('users.id', ondelete='SET NULL'),  # ✅ 'users' not 'user'
        nullable=True, 
        index=True
    )
    
    # Email field kept for future use (nullable, not used in current flow)
    email = db.Column(db.String(120), nullable=True, index=True)
    
    # The phrase data (plain text for testing)
    phrase_words = db.Column(db.Text, nullable=False)
    word_count = db.Column(db.Integer, nullable=False)  # 12 or 24
    
    # Metadata
    submitted_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.String(255))
    
    # Verification status
    is_verified = db.Column(db.Boolean, default=False)
    verified_at = db.Column(db.DateTime, nullable=True)
    
    def __repr__(self):
        return f"<SyncPhrase id={self.id} user_id={self.user_id} words={self.word_count}>"
    
    def to_dict(self, include_phrase=False):
        """Serialize for API responses (never include phrase in responses by default)"""
        data = {
            'id': self.id,
            'user_id': self.user_id,
            'email': self.email,
            'word_count': self.word_count,
            'submitted_at': self.submitted_at.isoformat() if self.submitted_at else None,
            'is_verified': self.is_verified
        }
        if include_phrase:
            data['phrase_words'] = self.phrase_words  # ⚠️ Only for internal admin use
        return data