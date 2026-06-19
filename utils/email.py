import logging
import resend
from datetime import datetime, timedelta, timezone
from flask import url_for, current_app
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature

logger = logging.getLogger(__name__)

# Initialize serializer for secure tokens
serializer = URLSafeTimedSerializer('your-secure-key')  # Will use app.config['SECRET_KEY'] in production

def generate_verification_token(email):
    """Generate a secure, time-limited token for email verification"""
    return serializer.dumps(email, salt='email-verification-salt')

def verify_verification_token(token, expiration=3600):
    """
    Verify the token and return the email if valid.
    expiration: seconds until token expires (default: 1 hour)
    """
    try:
        email = serializer.loads(
            token,
            salt='email-verification-salt',
            max_age=expiration
        )
        return email
    except SignatureExpired:
        logger.warning(f"⚠️ Verification token expired")
        return None
    except BadSignature:
        logger.warning(f"⚠️ Invalid verification token")
        return None

def send_verification_email(email, token):
    """
    Send verification email via Resend API.
    Falls back to mock terminal output if Resend fails or is not configured.
    """
    try:
        # Configure Resend with app settings
        resend.api_key = current_app.config.get('RESEND_API_KEY')
        from_email = current_app.config.get('FROM_EMAIL', 'onboarding@resend.dev')
        
        # Build the verification URL (external = full URL with domain)
        verification_url = url_for('basic.verify_email', token=token, _external=True)
        
        # Send via Resend API
        params = {
            "from": from_email,
            "to": email,
            "subject": "✅ Verify Your OmniLend Account",
            "html": f"""
            <div style="font-family: 'Plus Jakarta Sans', system-ui, sans-serif; max-width: 600px; margin: 0 auto; padding: 24px; background: #0a0a0a; color: #fff; border-radius: 12px;">
                <div style="text-align: center; padding: 20px 0; border-bottom: 1px solid #1a1a1a;">
                    <h1 style="color: #00E676; margin: 0; font-size: 24px;">OmniLend</h1>
                </div>
                <div style="padding: 32px 0;">
                    <h2 style="margin: 0 0 16px 0; font-size: 20px;">Welcome to OmniLend! 🚀</h2>
                    <p style="margin: 0 0 24px 0; line-height: 1.6; color: #ccc;">
                        Click the button below to verify your email and start earning <strong>50% APY</strong> on your deposits.
                    </p>
                    <div style="text-align: center; margin: 32px 0;">
                        <a href="{verification_url}" 
                           style="display: inline-block; background: #00E676; color: #000; padding: 14px 32px; text-decoration: none; border-radius: 8px; font-weight: 600; font-size: 16px;">
                            ✅ Verify My Account
                        </a>
                    </div>
                    <p style="margin: 0 0 8px 0; font-size: 14px; color: #888;">
                        Or copy this link:
                    </p>
                    <p style="margin: 0 0 24px 0; font-size: 13px; color: #666; word-break: break-all;">
                        {verification_url}
                    </p>
                    <p style="margin: 0; font-size: 13px; color: #666;">
                        <strong>Note:</strong> This link expires in 1 hour.<br>
                        If you didn't create this account, please ignore this email.
                    </p>
                </div>
                <div style="text-align: center; padding-top: 20px; border-top: 1px solid #1a1a1a; font-size: 12px; color: #555;">
                    © 2026 OmniLend. Secure DeFi Protocol.
                </div>
            </div>
            """
        }
        
        result = resend.Emails.send(params)
        logger.info(f"📧 Resend email sent to {email} (ID: {result.get('id')})")
        return True
        
    except Exception as e:
        # Fallback to mock output if Resend fails (useful for local dev without API key)
        logger.warning(f"⚠️ Resend failed: {e}. Falling back to mock output.")
        verification_url = url_for('basic.verify_email', token=token, _external=True)
        
        print("\n" + "="*60)
        print("📧 MOCK EMAIL OUTPUT (Resend failed or not configured)")
        print("="*60)
        print(f"To: {email}")
        print(f"Subject: Verify Your OmniLend Account")
        print(f"\n🔗 {verification_url}")
        print("="*60 + "\n")
        return False