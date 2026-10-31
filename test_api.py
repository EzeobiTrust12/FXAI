#!/usr/bin/env python3
"""Quick test of FreeCurrencyAPI endpoint."""
import json
from urllib import request, parse

api_key = "fca_live_gvJkhJqYaC8kg8maYzQfYhpT8ha4Yh8LYdS2nmVH"
endpoint = "https://api.freecurrencyapi.com/v1/latest"
params = {
    "apikey": api_key,
    "base_currency": "EUR",
    "currencies": "USD",
}

url = f"{endpoint}?{parse.urlencode(params)}"
print(f"Testing URL: {url}\n")

try:
    req = request.Request(url)
    with request.urlopen(req, timeout=10) as response:
        payload = json.loads(response.read().decode("utf-8"))
        print(f"Status: {response.status}")
        print(f"Response:\n{json.dumps(payload, indent=2)}")
        
        data = payload.get("data", {})
        print(f"\nData object: {data}")
        usd_rate = data.get("USD")
        print(f"USD rate: {usd_rate}")
except Exception as e:
    print(f"ERROR: {type(e).__name__}: {e}")
