#!/usr/bin/env python3
"""
Quick start guide for FXPitcher.
Validates configuration and helps with initial setup.
"""

import os
import sys
from pathlib import Path

def check_env():
    """Check if .env exists."""
    env_file = Path(".env")
    if not env_file.exists():
        print("❌ .env file not found!")
        print("\nTo create it, run:")
        print("  cp .env.example .env")
        print("  # Then edit .env with your OANDA credentials")
        return False
    
    print("✅ .env file found")
    return True

def check_credentials():
    """Check if required credentials are set."""
    account_id = os.getenv("OANDA_ACCOUNT_ID", "").strip()
    token = os.getenv("OANDA_TOKEN", "").strip()
    
    if not account_id:
        print("❌ OANDA_ACCOUNT_ID not set in .env")
        return False
    
    if not token:
        print("❌ OANDA_TOKEN not set in .env")
        return False
    
    print(f"✅ OANDA_ACCOUNT_ID: {account_id}")
    print(f"✅ OANDA_TOKEN: {token[:20]}...")
    return True

def check_dependencies():
    """Check if required packages are installed."""
    required = ["fastapi", "uvicorn"]
    
    missing = []
    for package in required:
        try:
            __import__(package)
            print(f"✅ {package}")
        except ImportError:
            print(f"❌ {package}")
            missing.append(package)
    
    if missing:
        print(f"\nInstall missing packages with:")
        print(f"  pip install {' '.join(missing)}")
        return False
    
    return True

def main():
    print("=" * 60)
    print("FXPitcher Quick Start")
    print("=" * 60)
    print()
    
    # Check .env
    print("1. Checking configuration...")
    if not check_env():
        return 1
    print()
    
    # Load .env
    from pathlib import Path
    env_file = Path(".env")
    for line in env_file.read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            os.environ[key.strip()] = value.strip()
    
    # Check credentials
    print("2. Checking credentials...")
    if not check_credentials():
        return 1
    print()
    
    # Check dependencies
    print("3. Checking dependencies...")
    if not check_dependencies():
        print("\nRun: pip install -r requirements.txt")
        return 1
    print()
    
    # Show next steps
    print("=" * 60)
    print("✅ Ready to start FXPitcher!")
    print("=" * 60)
    print()
    print("Next steps:")
    print("1. cd backend")
    print("2. python run_server.py")
    print()
    print("The API will be available at:")
    print("  http://localhost:8000")
    print()
    print("View API docs at:")
    print("  http://localhost:8000/docs")
    print()
    print("Check status:")
    print("  curl http://localhost:8000/api/health")
    print()
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
