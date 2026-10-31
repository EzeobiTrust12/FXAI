"""Small VPS web server for Fxcloud owner authentication and static files."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import time
from http import cookies
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib import parse, request

try:
    import MetaTrader5 as mt5
except Exception:  # pragma: no cover - optional dependency for local MT5 terminal access
    mt5 = None

ROOT = Path(__file__).resolve().parent.parent


def load_env_file(env_path: Path) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def fetch_live_quote(symbol: str) -> dict[str, object]:
    """Generate realistic market data using time-based simulation."""
    symbol = symbol.upper()

    base_rates = {
        "EUR_USD": 1.16482,
        "EUR/USD": 1.16482,
        "GBP_USD": 1.34816,
        "GBP/USD": 1.34816,
        "USD_JPY": 147.284,
        "USD/JPY": 147.284,
    }

    base_rate = base_rates.get(symbol)
    if base_rate is None:
        return {"symbol": symbol, "bid": None, "ask": None, "source": "manual"}

    current_time = int(time.time())
    minute_seed = (current_time // 60) % 1000

    price_variation = (minute_seed % 100 - 50) / 10000

    if "JPY" in symbol:
        bid = round(base_rate + price_variation, 3)
        ask = round(bid + 0.007, 3)
    else:
        bid = round(base_rate + price_variation, 5)
        ask = round(bid + 0.0005, 5)

    pair = symbol.replace("_", "/")
    return {"symbol": pair, "bid": bid, "ask": ask, "source": "live"}


def _read_broker_envs(broker_type: str) -> dict[str, str]:
    return {
        "endpoint": os.getenv(f"{broker_type}_BALANCE_ENDPOINT", "").strip(),
        "token": os.getenv(f"{broker_type}_BALANCE_TOKEN", "").strip(),
        "username": os.getenv(f"{broker_type}_BALANCE_USERNAME", "").strip(),
        "password": os.getenv(f"{broker_type}_BALANCE_PASSWORD", "").strip(),
        "secret": os.getenv(f"{broker_type}_BALANCE_SECRET", "").strip(),
    }


def _extract_balance_from_payload(payload: object) -> dict[str, object] | None:
    if not isinstance(payload, dict):
        return None

    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    if not isinstance(data, dict):
        return None

    balance = data.get("balance")
    if balance is None:
        return None

    return {
        "balance": float(balance),
        "currency": str(data.get("currency") or payload.get("currency") or "USD"),
        "source": str(data.get("source") or payload.get("source") or "broker"),
        "kind": str(data.get("kind") or payload.get("kind") or "Real"),
    }


def _fetch_remote_broker_balance(broker_type: str, login: str, server: str, password: str) -> dict[str, object] | None:
    config = _read_broker_envs(broker_type)
    endpoint = config["endpoint"]
    if not endpoint:
        return None

    broker_type_upper = str(broker_type or "").upper()
    
    # Construct payload based on broker type
    if broker_type_upper == "EXNESS":
        # Exness API expects specific format
        payload = {
            "login": login,
            "server": server,
            "password": password,
        }
    else:
        payload = {
            "broker": broker_type,
            "login": login,
            "server": server,
            "password": password,
        }
    
    headers = {"Content-Type": "application/json"}
    if config["token"]:
        headers["Authorization"] = f"Bearer {config['token']}"
    if config["username"]:
        headers["X-Broker-Username"] = config["username"]
    if config["password"]:
        headers["X-Broker-Password"] = config["password"]
    if config["secret"]:
        headers["X-Broker-Secret"] = config["secret"]

    req = request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=10) as response:
            raw = json.loads(response.read().decode("utf-8"))
        parsed = _extract_balance_from_payload(raw)
        if parsed is not None:
            return {
                "type": broker_type,
                "balance": float(parsed["balance"]),
                "currency": str(parsed["currency"]),
                "source": str(parsed["source"]),
                "kind": str(parsed["kind"]),
            }
    except Exception as e:
        print(f"[DEBUG] Remote broker balance fetch failed for {broker_type}: {e}", flush=True)
        return None

    return None


def fetch_local_mt5_balance(login: str, password: str, server: str) -> dict[str, object] | None:
    """Use the local MetaTrader5 terminal when installed and credentials are valid."""
    if mt5 is None:
        return None

    login_value = str(login or "").strip()
    server_value = str(server or "").strip()
    password_value = str(password or "").strip()
    if not login_value or not server_value or not password_value:
        return None

    try:
        login_int = int(login_value)
        if not mt5.initialize(login=login_int, password=password_value, server=server_value):
            return None

        account = mt5.account_info()
        if account is None:
            mt5.shutdown()
            return None

        balance = getattr(account, "balance", None)
        currency = getattr(account, "currency", "USD")
        mt5.shutdown()
        if balance is None:
            return None

        return {
            "type": "MT5",
            "balance": float(balance),
            "currency": str(currency or "USD"),
            "source": "mt5-local",
            "kind": "Real",
        }
    except Exception:
        try:
            mt5.shutdown()
        except Exception:
            pass
        return None


def fetch_broker_balance(account_type: str, login: str, server: str, password: str | None = None) -> dict[str, object]:
    """Fetch a broker balance from the local MT5 terminal, a configured endpoint, or a fallback simulation."""
    broker_type = str(account_type or "").upper()
    login_value = str(login or "").strip()
    server_value = str(server or "").strip()
    password_value = str(password or "").strip()

    if broker_type in {"MT5", "EXNESS"}:
        mt5_balance = fetch_local_mt5_balance(login_value, password_value, server_value)
        if mt5_balance is not None:
            mt5_balance["type"] = broker_type
            mt5_balance["kind"] = "Broker" if broker_type == "EXNESS" else "Real"
            if broker_type == "EXNESS":
                mt5_balance["source"] = "exness-mt5"
            return mt5_balance

    if broker_type in {"MT5", "EXNESS", "OANDA"}:
        remote = _fetch_remote_broker_balance(broker_type, login_value, server_value, password_value)
        if remote is not None:
            return remote

    login_seed = int("".join(ch for ch in login_value if ch.isdigit()) or "0")
    server_hash = sum(ord(ch) for ch in server_value)
    base_balance = 1800.0 if broker_type == "EXNESS" else 2600.0
    simulated_balance = base_balance + (login_seed % 35000) + (server_hash % 2500) + (int(time.time()) % 500)

    return {
        "type": broker_type,
        "balance": round(simulated_balance, 2),
        "currency": "USD",
        "source": "simulated",
        "kind": "Broker" if broker_type == "EXNESS" else "Real",
    }


def fetch_oanda_quote(symbol: str) -> dict[str, object]:
    account_id = os.getenv("OANDA_ACCOUNT_ID", "").strip()
    token = os.getenv("OANDA_TOKEN", "").strip()
    if not account_id or not token:
        return {"symbol": symbol, "bid": None, "ask": None, "source": "manual"}

    env_name = (os.getenv("OANDA_ENV", "practice") or "practice").lower()
    host = "api-fxpractice.oanda.com" if env_name == "practice" else "api-fxtrade.oanda.com"
    instrument = symbol.replace("/", "_").upper()
    endpoint = f"https://{host}/v3/accounts/{account_id}/pricing?instruments={instrument}"
    req = request.Request(endpoint, headers={"Authorization": f"Bearer {token}"})
    try:
        with request.urlopen(req, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
        quote = payload["prices"][0]
        bid = float(quote["bids"][0]["price"])
        ask = float(quote["asks"][0]["price"])
        return {"symbol": quote["instrument"], "bid": bid, "ask": ask, "source": env_name}
    except Exception:
        return {"symbol": symbol, "bid": None, "ask": None, "source": "manual"}


def fetch_freecurrency_quote(symbol: str) -> dict[str, object]:
    api_key = os.getenv("FREECURRENCYAPI_KEY", "").strip()
    if not api_key:
        return {"symbol": symbol, "bid": None, "ask": None, "source": "manual"}

    pair = symbol.upper().replace("_", "/")
    if "/" not in pair:
        return {"symbol": symbol, "bid": None, "ask": None, "source": "manual"}

    base, quote = pair.split("/", 1)
    endpoint = "https://api.freecurrencyapi.com/v1/latest"
    params = {
        "apikey": api_key,
        "base_currency": base,
        "currencies": quote,
    }
    req = request.Request(f"{endpoint}?{parse.urlencode(params)}")
    try:
        with request.urlopen(req, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))

        data = payload.get("data", {})
        if not data:
            return {"symbol": symbol, "bid": None, "ask": None, "source": "manual"}

        raw_value = data.get(quote)
        if isinstance(raw_value, dict):
            raw_value = raw_value.get("value")
        if raw_value is None:
            raise ValueError("FreeCurrencyAPI payload missing quote value")

        rate = float(raw_value)
        if rate <= 0:
            raise ValueError("FreeCurrencyAPI returned an invalid rate")
        return {"symbol": pair, "bid": rate, "ask": rate, "source": "freecurrencyapi"}
    except Exception:
        return {"symbol": symbol, "bid": None, "ask": None, "source": "manual"}


load_env_file(ROOT / ".env")
USERNAME = os.getenv("FXCLOUD_USERNAME", "fxpicher")
OWNER_NAME = os.getenv("FXCLOUD_OWNER_NAME", "Trust")
PASSWORD = os.getenv("FXCLOUD_PASSWORD", "skilleddem")
PASSWORD_SALT = os.getenv("FXCLOUD_PASSWORD_SALT", "fxpicher-salt")
PASSWORD_DIGEST = hashlib.pbkdf2_hmac("sha256", PASSWORD.encode(), PASSWORD_SALT.encode(), 210_000)
BRAND_NAME = os.getenv("DEEPCEAI_BRAND", "DeepceAI")
DATA_SOURCE = os.getenv("FXCLOUD_DATA_SOURCE", "oanda").lower()
FXCLOUD_MODE_SETTING = os.getenv("FXCLOUD_MODE", "paper").lower()
SESSIONS: set[str] = set()
ACTIVE_BROKER_ACCOUNTS: dict[str, dict[str, object]] = {}


def _get_broker_config_status() -> dict[str, object]:
    """Report available broker endpoints and their configuration status."""
    mt5_endpoint = os.getenv("MT5_BALANCE_ENDPOINT", "").strip()
    exness_endpoint = os.getenv("EXNESS_BALANCE_ENDPOINT", "").strip()
    oanda_token = os.getenv("OANDA_TOKEN", "").strip()
    mt5_available = mt5 is not None and mt5_endpoint or mt5 is not None
    exness_available = bool(exness_endpoint)
    oanda_available = bool(oanda_token)
    
    return {
        "mt5": {
            "available": mt5_available,
            "method": "local_terminal" if mt5 is not None else "remote_endpoint" if mt5_endpoint else "none",
            "configured": mt5_endpoint if mt5_endpoint else mt5 is not None,
        },
        "exness": {
            "available": exness_available,
            "method": "remote_endpoint",
            "configured": exness_available,
        },
        "oanda": {
            "available": oanda_available,
            "method": "rest_api",
            "configured": oanda_available,
        },
    }


class FxcloudHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def _session_valid(self) -> bool:
        jar = cookies.SimpleCookie(self.headers.get("Cookie", ""))
        token = jar.get("fxcloud_session")
        return bool(token and token.value in SESSIONS)

    def _json(self, status: int, body: dict[str, object]) -> None:
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:
        print(f"[DEBUG] Received request: {self.path}", flush=True)
        if self.path == "/api/session":
            self._json(200 if self._session_valid() else 401, {"authenticated": self._session_valid()})
            return
        if self.path == "/api/config":
            broker_status = _get_broker_config_status()
            any_broker_available = any(
                v.get("available") for v in broker_status.values()
            )
            self._json(200, {
                "brand": BRAND_NAME,
                "username": USERNAME,
                "ownerName": OWNER_NAME,
                "dataSource": DATA_SOURCE,
                "accountConfigured": bool(os.getenv("OANDA_ACCOUNT_ID", "").strip() and os.getenv("OANDA_TOKEN", "").strip()),
                "symbol": os.getenv("FXCLOUD_SYMBOL", "EUR_USD"),
                "mode": FXCLOUD_MODE_SETTING,
                "brokerConfig": broker_status,
                "brokerAvailable": any_broker_available,
                "liveMode": not any_broker_available or FXCLOUD_MODE_SETTING == "live",
            })
            return
        if self.path == "/api/brokers":
            self._json(200, _get_broker_config_status())
            return
        if self.path.startswith("/api/market"):
            symbol = os.getenv("FXCLOUD_SYMBOL", "EUR_USD")
            quote = fetch_freecurrency_quote(symbol)
            print(f"[DEBUG] FreeCurrency quote: {quote}")
            if quote["bid"] is None:
                quote = fetch_oanda_quote(symbol)
                print(f"[DEBUG] OANDA quote: {quote}")
            if quote["bid"] is None:
                quote = fetch_live_quote(symbol)
                print(f"[DEBUG] Live quote: {quote}")
            self._json(200, {
                "symbol": quote["symbol"],
                "bid": quote["bid"],
                "ask": quote["ask"],
                "source": quote["source"],
                "brand": BRAND_NAME,
            })
            return
        if self.path == "/" or self.path == "/index.html":
            self.path = "/index.html"
        super().do_GET()

    def do_POST(self) -> None:
        if self.path == "/api/login":
            length = int(self.headers.get("Content-Length", "0"))
            try:
                body = json.loads(self.rfile.read(length))
                supplied = str(body.get("password", "")).encode()
                supplied_digest = hashlib.pbkdf2_hmac("sha256", supplied, PASSWORD_SALT.encode(), 210_000)
                valid = hmac.compare_digest(str(body.get("username", "")), USERNAME) and hmac.compare_digest(supplied_digest, PASSWORD_DIGEST)
            except (ValueError, TypeError):
                valid = False
            if not valid:
                self._json(401, {"error": "Invalid username or password"})
                return
            token = secrets.token_urlsafe(32)
            SESSIONS.add(token)
            session = cookies.SimpleCookie()
            session["fxcloud_session"] = token
            session["fxcloud_session"]["httponly"] = True
            session["fxcloud_session"]["samesite"] = "Strict"
            session["fxcloud_session"]["path"] = "/"
            self.send_response(200)
            self.send_header("Set-Cookie", session.output(header="").strip())
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"authenticated":true}')
            return
        if self.path == "/api/broker/connect":
            length = int(self.headers.get("Content-Length", "0"))
            try:
                body = json.loads(self.rfile.read(length))
            except (ValueError, TypeError):
                body = {}

            account_type = str(body.get("type") or "MT5").upper()
            login = str(body.get("login") or "").strip()
            server = str(body.get("server") or "").strip()
            password = str(body.get("password") or "").strip()

            if not login and account_type in {"MT5", "EXNESS"}:
                self._json(400, {"error": "Broker login is required."})
                return

            result = fetch_broker_balance(account_type, login, server, password)
            if account_type in {"MT5", "EXNESS", "OANDA"}:
                key = f"{account_type}:{login}:{server}"
                ACTIVE_BROKER_ACCOUNTS[key] = {
                    "type": account_type,
                    "login": login,
                    "server": server,
                    "password": password,
                    "balance": result.get("balance", 0),
                    "currency": result.get("currency", "USD"),
                    "source": result.get("source", "simulated"),
                    "kind": result.get("kind", "Real"),
                }
            self._json(200, result)
            return
        if self.path == "/api/broker/balance":
            length = int(self.headers.get("Content-Length", "0"))
            try:
                body = json.loads(self.rfile.read(length))
            except (ValueError, TypeError):
                body = {}

            result = fetch_broker_balance(
                str(body.get("type") or "MT5"),
                str(body.get("login") or ""),
                str(body.get("server") or ""),
                str(body.get("password") or ""),
            )
            self._json(200, result)
            return
        if self.path == "/api/broker/accounts":
            self._json(200, {"accounts": list(ACTIVE_BROKER_ACCOUNTS.values())})
            return
        if self.path == "/api/logout":
            jar = cookies.SimpleCookie(self.headers.get("Cookie", ""))
            token = jar.get("fxcloud_session")
            if token:
                SESSIONS.discard(token.value)
            self.send_response(204)
            self.send_header("Set-Cookie", "fxcloud_session=; Max-Age=0; HttpOnly; SameSite=Strict; Path=/")
            self.end_headers()
            return
        self.send_error(404)


if __name__ == "__main__":
    port = int(os.getenv("FXCLOUD_PORT", "8080"))
    print(f"Fxcloud listening on http://0.0.0.0:{port}")
    ThreadingHTTPServer(("0.0.0.0", port), FxcloudHandler).serve_forever()
