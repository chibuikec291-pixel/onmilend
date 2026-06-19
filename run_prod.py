"""
Production entry point for OmniLend.
Use this instead of app.py for deployment.
"""
import os
import sys
import traceback

print("🚀 OmniLend Production Startup", file=sys.stderr)
print(f"📁 Working directory: {os.getcwd()}", file=sys.stderr)
print(f"🐍 Python executable: {sys.executable}", file=sys.stderr)
print(f"🔑 FLASK_ENV: {os.getenv('FLASK_ENV')}", file=sys.stderr)
print(f"🔐 SECRET_KEY set: {bool(os.getenv('SECRET_KEY'))}", file=sys.stderr)

try:
    # ✅ Import Flask app with explicit error catching
    print("📦 Importing Flask app...", file=sys.stderr)
    from app import app
    print("✅ Flask app imported successfully", file=sys.stderr)
    
    # ✅ Verify app config
    print(f"🌐 Server name: {app.config.get('SERVER_NAME')}", file=sys.stderr)
    print(f"🗄️  Database URI: {app.config.get('SQLALCHEMY_DATABASE_URI')[:20]}...", file=sys.stderr)
    
    # ✅ Import Waitress
    print("📦 Importing Waitress...", file=sys.stderr)
    from waitress import serve
    print("✅ Waitress imported successfully", file=sys.stderr)
    
    # ✅ Server configuration
    host = '0.0.0.0'
    port = int(os.getenv('PORT', 8000))
    threads = 4
    connection_limit = 100
    
    print(f"\n🔧 Waitress Configuration:", file=sys.stderr)
    print(f"   Host: {host}", file=sys.stderr)
    print(f"   Port: {port}", file=sys.stderr)
    print(f"   Threads: {threads}", file=sys.stderr)
    print(f"   Connection limit: {connection_limit}", file=sys.stderr)
    print(f"\n🌐 Starting server at http://{host.replace('0.0.0.0', '127.0.0.1')}:{port}", file=sys.stderr)
    print("=" * 60, file=sys.stderr)
    
    # ✅ Start Waitress
    serve(
        app,
        host=host,
        port=port,
        threads=threads,
        connection_limit=connection_limit,
        channel_timeout=30,
    )
    
except ImportError as e:
    print(f"\n❌ IMPORT ERROR: {e}", file=sys.stderr)
    print("🔍 Full traceback:", file=sys.stderr)
    traceback.print_exc(file=sys.stderr)
    sys.exit(1)
    
except Exception as e:
    print(f"\n❌ STARTUP ERROR: {type(e).__name__}: {e}", file=sys.stderr)
    print("🔍 Full traceback:", file=sys.stderr)
    traceback.print_exc(file=sys.stderr)
    sys.exit(1)