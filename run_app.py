#!/usr/bin/env python3

import os
import sys

def main():
    os.makedirs('logs', exist_ok=True)
    
    if not hasattr(sys, 'real_prefix') and not (hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix):
        print("Warning: Virtual environment not detected. Please activate your virtual environment first.")
        print("Run: .venv\\Scripts\\Activate.ps1 (Windows PowerShell)")
        print("Or: .venv\\Scripts\\activate.bat (Windows Command Prompt)")
        return
    
    try:
        from app import app, socketio
        print("Starting FIX Pilot Dashboard...")
        print("Access the dashboard at: http://localhost:5000")
        print("Press Ctrl+C to stop the server")
        socketio.run(app, debug=True, host='0.0.0.0', port=5000)
    except ImportError as e:
        print(f"Import error: {e}")
        print("Please ensure all dependencies are installed: pip install -r requirements.txt")
    except Exception as e:
        print(f"Error starting application: {e}")

if __name__ == '__main__':
    main() 