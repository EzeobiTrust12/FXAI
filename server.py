#!/usr/bin/env python3
"""Simple web server for FXAI Dashboard"""
import argparse
import os
import sys
from pathlib import Path

# Flask web server
try:
    from flask import Flask, render_template, jsonify, request
    from flask_cors import CORS
except ImportError:
    print("Installing required packages...")
    os.system("pip install flask flask-cors -q")
    from flask import Flask, render_template, jsonify, request
    from flask_cors import CORS

ROOT = Path(__file__).resolve().parent
app = Flask(__name__, static_folder=str(ROOT), template_folder=str(ROOT), static_url_path='')
CORS(app)


def resolve_port(argv=None):
    """Resolve the HTTP port from CLI arguments, defaulting to 8080."""
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--port", type=int, default=8080)
    parsed, _ = parser.parse_known_args(argv)
    return parsed.port

# Default broker data
DEFAULT_ACCOUNT = {
    "label": "Demo Account",
    "balance": 10000.00,
    "currency": "USD",
    "environment": "Live"
}

@app.route('/')
def index():
    """Serve the main HTML page"""
    return render_template('index.html')

@app.route('/api/health')
def health():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "server": "running",
        "timestamp": "2024-01-01T00:00:00Z"
    })

@app.route('/api/account')
def get_account():
    """Get account information"""
    return jsonify(DEFAULT_ACCOUNT)

@app.route('/api/brokers')
def get_brokers():
    """Get broker status"""
    return jsonify({
        "brokers": {
            "MT5": {"available": False, "configured": False},
            "EXNESS": {"available": False, "configured": False},
            "OANDA": {"available": False, "configured": False}
        },
        "live_mode": True
    })

@app.route('/api/login', methods=['POST'])
def login():
    """Handle login"""
    data = request.json or {}
    username = data.get('username', '')
    password = data.get('password', '')
    
    # Simple demo authentication
    if username and password:
        return jsonify({
            "success": True,
            "message": "Login successful",
            "user": username
        })
    
    return jsonify({
        "success": False,
        "message": "Invalid credentials"
    }), 401

if __name__ == '__main__':
    port = resolve_port(sys.argv[1:])
    print("\n" + "="*60)
    print("FXAI Trading Dashboard")
    print("="*60)
    print(f"🚀 Server starting on: http://localhost:{port}")
    print(f"📊 Dashboard ready at: http://localhost:{port}")
    print("="*60 + "\n")

    app.run(debug=True, host='0.0.0.0', port=port, use_reloader=False)
