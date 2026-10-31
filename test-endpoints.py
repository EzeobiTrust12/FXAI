#!/usr/bin/env python3
"""
Fxcloud Endpoint Test Suite
Verifies all API endpoints are working correctly.
"""

import json
import sys
from urllib import request, error
from urllib.parse import urljoin


BASE_URL = "http://localhost:8080"
ENDPOINTS = [
    {
        "name": "Config Endpoint",
        "method": "GET",
        "path": "/api/config",
        "expected_keys": ["brand", "brokerAvailable", "liveMode", "mode"],
    },
    {
        "name": "Broker Status Endpoint",
        "method": "GET",
        "path": "/api/brokers",
        "expected_keys": ["mt5", "exness", "oanda"],
    },
    {
        "name": "Market Feed Endpoint",
        "method": "GET",
        "path": "/api/market",
        "expected_keys": ["symbol", "bid", "ask", "source"],
    },
    {
        "name": "Balance Endpoint",
        "method": "POST",
        "path": "/api/broker/balance",
        "payload": {"type": "MT5", "login": "test", "server": "test", "password": "test"},
        "expected_keys": ["type", "balance", "currency", "source"],
    },
    {
        "name": "Dashboard (Static)",
        "method": "GET",
        "path": "/index.html",
        "check_content": True,
    },
]


def test_endpoint(endpoint):
    """Test a single endpoint."""
    name = endpoint["name"]
    method = endpoint["method"]
    url = urljoin(BASE_URL, endpoint["path"])

    try:
        if method == "GET":
            req = request.Request(url)
            with request.urlopen(req, timeout=5) as response:
                content = response.read().decode("utf-8")
                status = response.status
        else:  # POST
            payload = endpoint.get("payload", {})
            data = json.dumps(payload).encode("utf-8")
            req = request.Request(
                url,
                data=data,
                headers={"Content-Type": "application/json"},
                method=method,
            )
            with request.urlopen(req, timeout=5) as response:
                content = response.read().decode("utf-8")
                status = response.status

        if endpoint.get("check_content"):
            # Just check it's HTML
            if "<html" in content.lower() or "<!doctype" in content.lower():
                print(f"✓ {name:40} {status} OK")
                return True
            else:
                print(f"✗ {name:40} {status} (unexpected content)")
                return False

        # Try to parse as JSON
        try:
            data = json.loads(content)
            expected_keys = endpoint.get("expected_keys", [])

            if expected_keys:
                missing = [k for k in expected_keys if k not in data]
                if missing:
                    print(f"✗ {name:40} {status} (missing keys: {missing})")
                    return False

            print(f"✓ {name:40} {status} OK")
            return True
        except json.JSONDecodeError:
            print(f"✗ {name:40} {status} (invalid JSON)")
            return False

    except error.HTTPError as e:
        print(f"✗ {name:40} HTTP {e.code}")
        return False
    except error.URLError as e:
        print(f"✗ {name:40} Connection error: {e.reason}")
        return False
    except Exception as e:
        print(f"✗ {name:40} Error: {e}")
        return False


def main():
    """Run all endpoint tests."""
    print("\n" + "=" * 70)
    print("Fxcloud Endpoint Test Suite")
    print("=" * 70)
    print(f"Testing server at: {BASE_URL}\n")

    results = []
    for endpoint in ENDPOINTS:
        results.append(test_endpoint(endpoint))

    print("\n" + "=" * 70)
    passed = sum(results)
    total = len(results)
    print(f"Results: {passed}/{total} endpoints working")
    print("=" * 70)

    if passed == total:
        print("✓ All endpoints are working!")
        return 0
    else:
        print("✗ Some endpoints failed. Check the server logs.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
