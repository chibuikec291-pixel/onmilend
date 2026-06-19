from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime, timedelta
from app import app
from models import db
from models.user import User

scheduler = BackgroundScheduler()

def update_daily_yield():
    """Background job: Compounds all user balances daily (50% APY)"""
    print("⏰ [SCHEDULER] Running yield job...")
    
    with app.app_context():
        # Fetch all users with active balances
        users = User.query.filter(User.balance > 0).all()
        print(f"📊 Found {len(users)} user(s) with balance > 0")
        
        updated_count = 0
        for user in users:
            old_balance = user.balance
            user.apply_yield()
            if user.balance != old_balance:
                updated_count += 1
                print(f"💰 {user.email}: ${old_balance:.2f} → ${user.balance:.2f}")
                
        db.session.commit()
        
        if updated_count > 0:
            print(f"📈 Daily yield updated for {updated_count} user(s)")
        else:
            print("ℹ️ No balances to update this cycle")

def start_scheduler():
    """Initialize and start the background scheduler"""
    print("🚀 [SCHEDULER] Initializing...")
    
    if not scheduler.running:
        # Schedule every 10 seconds for testing
        scheduler.add_job(
            update_daily_yield, 
            'interval', 
            days=1,  
            id='fast_yield_job',
            replace_existing=True
        )
        scheduler.start()
        print("⚙️ [SCHEDULER] Started successfully. Job scheduled every 24hrs.")
    else:
        print("⚠️ [SCHEDULER] Already running, skipping duplicate start.")