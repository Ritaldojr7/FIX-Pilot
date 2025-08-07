#!/usr/bin/env python3
"""
Test script to verify FIX Pilot setup
"""
import sys
import os

def test_imports():
    """Test all required imports"""
    print("🔍 Testing imports...")
    
    try:
        import flask
        print("✅ Flask imported successfully")
    except ImportError as e:
        print(f"❌ Flask import failed: {e}")
        return False
    
    try:
        import flask_socketio
        print("✅ Flask-SocketIO imported successfully")
    except ImportError as e:
        print(f"❌ Flask-SocketIO import failed: {e}")
        return False
    
    try:
        import redis
        print("✅ Redis imported successfully")
    except ImportError as e:
        print(f"❌ Redis import failed: {e}")
        return False
    
    try:
        import eventlet
        print("✅ Eventlet imported successfully")
    except ImportError as e:
        print(f"❌ Eventlet import failed: {e}")
        return False
    
    try:
        import loguru
        print("✅ Loguru imported successfully")
    except ImportError as e:
        print(f"❌ Loguru import failed: {e}")
        return False
    
    try:
        import yfinance
        print("✅ YFinance imported successfully")
    except ImportError as e:
        print(f"❌ YFinance import failed: {e}")
        return False
    
    return True

def test_redis_connection():
    """Test Redis connection"""
    print("\n🔍 Testing Redis connection...")
    
    try:
        import redis
        r = redis.Redis(host='localhost', port=6379, db=0)
        r.ping()
        print("✅ Redis connection successful")
        return True
    except Exception as e:
        print(f"❌ Redis connection failed: {e}")
        print("💡 Run setup_redis.bat to start Redis locally")
        return False

def test_app_import():
    """Test application import"""
    print("\n🔍 Testing application import...")
    
    try:
        from app import app, socketio
        print("✅ Application imported successfully")
        return True
    except Exception as e:
        print(f"❌ Application import failed: {e}")
        return False

def test_database():
    """Test database setup"""
    print("\n🔍 Testing database...")
    
    try:
        from app import app, db
        with app.app_context():
            db.create_all()
            print("✅ Database tables created successfully")
        return True
    except Exception as e:
        print(f"❌ Database setup failed: {e}")
        return False

def main():
    """Run all tests"""
    print("🚀 FIX Pilot Setup Test")
    print("=" * 40)
    
    # Test imports
    if not test_imports():
        print("\n❌ Import tests failed. Please install missing packages:")
        print("pip install -r requirements.txt")
        return False
    
    # Test Redis (optional for basic functionality)
    redis_ok = test_redis_connection()
    
    # Test app import
    if not test_app_import():
        print("\n❌ Application import failed")
        return False
    
    # Test database
    if not test_database():
        print("\n❌ Database setup failed")
        return False
    
    print("\n" + "=" * 40)
    if redis_ok:
        print("🎉 All tests passed! Your FIX Pilot is ready to run.")
        print("\n🚀 To start the application:")
        print("python app.py")
        print("\n🌐 Open your browser to: http://localhost:5000")
    else:
        print("⚠️  Most tests passed, but Redis is not available.")
        print("💡 For full real-time functionality, run: setup_redis.bat")
        print("\n🚀 You can still start the application:")
        print("python app.py")
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1) 