#!/usr/bin/env python3
"""
WSGI configuration for production deployment
"""
import os
import sys
from app import app, socketio, db

# Ensure the logs directory exists
os.makedirs('logs', exist_ok=True)

# Create database tables if they don't exist
with app.app_context():
    db.create_all()

if __name__ == "__main__":
    # For development
    socketio.run(app, debug=False, host='0.0.0.0', port=int(os.environ.get('PORT', 5000))) 