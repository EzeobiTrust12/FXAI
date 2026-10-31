"""Security utilities for FXPitcher."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import logging
from typing import Optional

LOGGER = logging.getLogger(__name__)


class SecretManager:
    """Manage sensitive secrets securely."""

    # Never hardcode secrets - use environment variables
    DANGEROUS_SECRETS = [
        "OANDA_TOKEN",
        "OANDA_PASSWORD",
        "API_KEY",
        "DB_PASSWORD",
        "OPENAI_API_KEY"
    ]

    @staticmethod
    def redact_value(value: str, show_chars: int = 4) -> str:
        """Redact sensitive value for logging."""
        if len(value) <= show_chars:
            return "*" * len(value)
        
        return value[:show_chars] + "*" * (len(value) - show_chars)

    @staticmethod
    def redact_dict(data: dict) -> dict:
        """Redact all sensitive values in a dict."""
        redacted = {}
        
        for key, value in data.items():
            if any(secret in key.upper() for secret in SecretManager.DANGEROUS_SECRETS):
                if isinstance(value, str):
                    redacted[key] = SecretManager.redact_value(value)
                else:
                    redacted[key] = "***REDACTED***"
            else:
                redacted[key] = value
        
        return redacted

    @staticmethod
    def hash_password(password: str, salt: Optional[str] = None) -> tuple[str, str]:
        """Hash password with salt."""
        if not salt:
            salt = secrets.token_hex(16)
        
        hash_obj = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000)
        return hash_obj.hex(), salt

    @staticmethod
    def verify_password(password: str, password_hash: str, salt: str) -> bool:
        """Verify password against hash."""
        hash_obj = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000)
        return hmac.compare_digest(hash_obj.hex(), password_hash)


class AccessControl:
    """Access control for API endpoints."""

    def __init__(self):
        self.api_keys = {}  # Store API keys and their permissions
        self.rate_limits = {}

    def add_api_key(self, key: str, permissions: list[str]) -> None:
        """Add API key with permissions."""
        key_hash, _ = SecretManager.hash_password(key)
        self.api_keys[key_hash] = {
            "permissions": permissions,
            "created_at": __import__('datetime').datetime.now(__import__('datetime').timezone.utc)
        }

    def verify_api_key(self, key: str, required_permission: str) -> bool:
        """Verify API key has required permission."""
        key_hash, _ = SecretManager.hash_password(key)
        
        if key_hash not in self.api_keys:
            return False
        
        api_key_data = self.api_keys[key_hash]
        return required_permission in api_key_data["permissions"]


class InputSanitizer:
    """Sanitize user inputs."""

    @staticmethod
    def sanitize_symbol(symbol: str) -> str:
        """Sanitize symbol input."""
        # Remove any non-alphanumeric characters except underscore/slash
        cleaned = "".join(c for c in symbol.upper() if c.isalnum() or c in "_/")
        
        if len(cleaned) > 20:
            cleaned = cleaned[:20]
        
        return cleaned

    @staticmethod
    def sanitize_integer(value: any, min_val: int = 0, max_val: int = None) -> Optional[int]:
        """Sanitize integer input."""
        try:
            val = int(value)
            
            if val < min_val:
                return None
            
            if max_val and val > max_val:
                return None
            
            return val
        except (ValueError, TypeError):
            return None

    @staticmethod
    def sanitize_float(value: any, min_val: float = 0, max_val: float = None) -> Optional[float]:
        """Sanitize float input."""
        try:
            val = float(value)
            
            if val < min_val:
                return None
            
            if max_val and val > max_val:
                return None
            
            return val
        except (ValueError, TypeError):
            return None

    @staticmethod
    def sanitize_json(json_data: dict, allowed_keys: list[str]) -> dict:
        """Sanitize JSON input."""
        return {k: v for k, v in json_data.items() if k in allowed_keys}


class AuditLogger:
    """Audit log for security events."""

    def __init__(self, db):
        self.db = db

    def log_api_request(self, endpoint: str, method: str, 
                       user_id: Optional[str] = None, 
                       result: str = "SUCCESS") -> None:
        """Log API request."""
        message = f"API {method} {endpoint} - {result}"
        self.db.log_system_event("INFO", "API_ACCESS", message)

    def log_trade_execution(self, symbol: str, side: str, units: int) -> None:
        """Log trade execution."""
        message = f"Trade: {side} {units} {symbol}"
        self.db.log_system_event("INFO", "TRADE_EXECUTION", message)

    def log_security_event(self, event_type: str, description: str,
                          severity: str = "WARNING") -> None:
        """Log security event."""
        self.db.log_system_event(severity, "SECURITY", f"{event_type}: {description}")

    def log_authorization_failure(self, endpoint: str, reason: str) -> None:
        """Log failed authorization."""
        self.log_security_event(
            "AUTHORIZATION_FAILURE",
            f"Access denied to {endpoint}: {reason}",
            "WARNING"
        )

    def log_invalid_input(self, endpoint: str, parameter: str, value: str) -> None:
        """Log invalid input."""
        self.log_security_event(
            "INVALID_INPUT",
            f"Invalid input at {endpoint}: {parameter}={value[:50]}",
            "WARNING"
        )
