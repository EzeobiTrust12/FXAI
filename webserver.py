#!/usr/bin/env python3
"""Simple HTTP server for FXAI Dashboard using built-in Python modules"""
import http.server
import socketserver
import json
import os
from pathlib import Path
from urllib import parse, request
from urllib.parse import urlparse

BACKEND_BASE = 'http://localhost:8000'


def fetch_backend_json(path: str, method: str = 'GET', payload: dict | None = None):
    url = f'{BACKEND_BASE}{path}'
    data = None
    headers = {'Content-Type': 'application/json'}
    if payload is not None:
        data = json.dumps(payload).encode('utf-8')
    try:
        req = request.Request(url, data=data, headers=headers, method=method)
        with request.urlopen(req, timeout=4) as response:
            text = response.read().decode('utf-8', 'replace')
            if not text:
                return {}
            return json.loads(text)
    except Exception:
        return None


class FXAIHandler(http.server.SimpleHTTPRequestHandler):
    """Custom HTTP handler for FXAI Dashboard"""
    
    def do_GET(self):
        """Handle GET requests"""
        path = urlparse(self.path).path

        if path == '/api/health':
            backend_data = fetch_backend_json('/api/health')
            response = backend_data or {
                "status": "healthy",
                "server": "running",
                "port": 8080,
                "bot_running": False,
                "bot_mode": "DEMO"
            }
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps(response).encode())
            return

        elif path == '/api/config':
            response = {
                "brand": "fxpicher",
                "ownerName": "Trust",
                "liveMode": True,
                "accountConfigured": True,
                "brokerAvailable": True,
                "brokerConfig": {
                    "mt5": {"configured": True, "available": True},
                    "exness": {"configured": False, "available": False},
                    "oanda": {"configured": False, "available": False}
                }
            }
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps(response).encode())
            return

        elif path == '/api/account':
            backend_data = fetch_backend_json('/api/account')
            response = backend_data or {
                "account_id": "5055329764",
                "balance": 99.06,
                "currency": "USD",
                "environment": "Live",
                "server": "MetaQuotes-Demo",
                "name": "MT5 Demo"
            }
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps(response).encode())
            return

        elif path == '/api/bot/status':
            backend_data = fetch_backend_json('/api/bot/status')
            response = backend_data or {"running": False, "mode": "DEMO"}
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps(response).encode())
            return

        elif path == '/api/bot/mode':
            backend_data = fetch_backend_json('/api/bot/mode')
            response = backend_data or {"mode": "DEMO"}
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps(response).encode())
            return

        elif path == '/api/brokers':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            response = {
                "brokers": {
                    "MT5": {"available": True, "configured": True},
                    "EXNESS": {"available": False, "configured": False},
                    "OANDA": {"available": False, "configured": False}
                },
                "live_mode": True
            }
            self.wfile.write(json.dumps(response).encode())
            return
        
        # Serve static files or index.html
        if path == '/' or path == '':
            path = '/index.html'
        
        # Security: prevent directory traversal
        if '..' in path or path.startswith('/..'):
            self.send_error(403)
            return
        
        # Try to serve file
        file_path = Path(path.lstrip('/'))
        if file_path.exists() and file_path.is_file():
            self.send_response(200)
            
            # Set correct content type
            if str(file_path).endswith('.html'):
                self.send_header('Content-type', 'text/html')
            elif str(file_path).endswith('.css'):
                self.send_header('Content-type', 'text/css')
            elif str(file_path).endswith('.js'):
                self.send_header('Content-type', 'application/javascript')
            elif str(file_path).endswith('.json'):
                self.send_header('Content-type', 'application/json')
            else:
                self.send_header('Content-type', 'application/octet-stream')
            
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            
            with open(file_path, 'rb') as f:
                self.wfile.write(f.read())
            return
        
        # 404
        self.send_error(404)
    
    def do_POST(self):
        """Handle POST requests"""
        path = urlparse(self.path).path

        if path.startswith('/api/bot/'):
            action = path.replace('/api/bot/', '', 1)
            payload = None
            content_length = int(self.headers.get('Content-Length', 0))
            if content_length:
                body = self.rfile.read(content_length)
                try:
                    payload = json.loads(body.decode('utf-8'))
                except Exception:
                    payload = {}

            if action in {'start', 'stop', 'pause', 'resume'}:
                backend_response = fetch_backend_json(f'/api/bot/{action}', method='POST', payload=payload)
                response = backend_response or {"status": action}
            elif action.startswith('mode/'):
                mode = action.split('/', 1)[1]
                backend_response = fetch_backend_json(f'/api/bot/mode/{mode}', method='POST', payload=payload)
                response = backend_response or {"mode": mode}
            else:
                response = {"status": "ok"}

            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps(response).encode())
            return

        if path == '/api/login':
            content_length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_length)

            try:
                data = json.loads(body.decode())
            except:
                data = {}

            username = data.get('username', '')

            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()

            response = {
                "success": True,
                "message": "Login successful",
                "user": username or "User"
            }
            self.wfile.write(json.dumps(response).encode())
            return

        self.send_error(404)
    
    def do_OPTIONS(self):
        """Handle CORS preflight"""
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
    
    def log_message(self, format, *args):
        """Override logging to show status"""
        if '200' in format or '404' in format:
            print(f"[{self.client_address[0]}] {format % args}")

if __name__ == '__main__':
    PORT = 8080
    Handler = FXAIHandler
    
    print("\n" + "="*70)
    print("🚀 FXAI Trading Dashboard Server")
    print("="*70)
    print(f"📊 Server running on: http://localhost:{PORT}")
    print(f"🌐 Open in browser: http://localhost:{PORT}/")
    print(f"📡 API Health: http://localhost:{PORT}/api/health")
    print("="*70 + "\n")
    
    with socketserver.TCPServer(("", PORT), Handler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n\n⏹️  Server stopped")
