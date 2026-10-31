"""Utilities for FXPitcher."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone, timedelta
from typing import Callable, Any, Optional

LOGGER = logging.getLogger(__name__)


class NotificationManager:
    """Manages notifications (email, Telegram, etc.)."""

    def __init__(self):
        self.handlers = {}

    def register_handler(self, channel: str, handler: Callable):
        """Register notification handler."""
        self.handlers[channel] = handler
        LOGGER.info(f"Registered notification handler: {channel}")

    async def notify(self, message: str, level: str = "INFO", 
                    channels: Optional[list[str]] = None):
        """Send notification."""
        if not channels:
            channels = list(self.handlers.keys())
        
        for channel in channels:
            if channel in self.handlers:
                try:
                    handler = self.handlers[channel]
                    if asyncio.iscoroutinefunction(handler):
                        await handler(message, level)
                    else:
                        handler(message, level)
                except Exception as e:
                    LOGGER.error(f"Notification send failed ({channel}): {e}")

    async def notify_trade_opened(self, symbol: str, side: str, units: int, price: float):
        """Notify trade opening."""
        message = f"🟢 TRADE OPENED: {side} {units} {symbol} @ {price:.5f}"
        await self.notify(message, "INFO")

    async def notify_trade_closed(self, symbol: str, pnl: float, pnl_pct: float):
        """Notify trade closing."""
        emoji = "🟢" if pnl > 0 else "🔴" if pnl < 0 else "⚪"
        message = f"{emoji} TRADE CLOSED: {symbol} | P&L: ${pnl:.2f} ({pnl_pct:.2f}%)"
        await self.notify(message, "INFO")

    async def notify_risk_event(self, event_type: str, description: str):
        """Notify risk event."""
        message = f"⚠️ RISK EVENT: {event_type} - {description}"
        await self.notify(message, "WARNING")

    async def notify_error(self, error: str):
        """Notify error."""
        message = f"❌ ERROR: {error}"
        await self.notify(message, "ERROR")


class HealthCheck:
    """System health check."""

    def __init__(self):
        self.checks = {}
        self.last_check = None
        self.failures = {}

    def register_check(self, name: str, check_fn: Callable) -> None:
        """Register health check."""
        self.checks[name] = check_fn

    async def run_all_checks(self) -> dict[str, bool]:
        """Run all health checks."""
        results = {}
        
        for name, check_fn in self.checks.items():
            try:
                result = check_fn() if not asyncio.iscoroutinefunction(check_fn) else await check_fn()
                results[name] = result
                
                if not result:
                    self.failures[name] = datetime.now(timezone.utc)
                else:
                    self.failures.pop(name, None)
            except Exception as e:
                LOGGER.error(f"Health check failed ({name}): {e}")
                results[name] = False
                self.failures[name] = datetime.now(timezone.utc)
        
        self.last_check = datetime.now(timezone.utc)
        return results

    def get_status(self) -> dict:
        """Get health status."""
        return {
            "timestamp": self.last_check.isoformat() if self.last_check else None,
            "checks": self.checks.keys() if self.checks else [],
            "failures": list(self.failures.keys()) if self.failures else []
        }


class RateLimiter:
    """Simple rate limiter."""

    def __init__(self, max_calls: int, period: timedelta):
        self.max_calls = max_calls
        self.period = period
        self.calls = []

    async def check_limit(self) -> bool:
        """Check if rate limit exceeded."""
        now = datetime.now(timezone.utc)
        
        # Remove old calls outside the period
        self.calls = [c for c in self.calls if now - c < self.period]
        
        if len(self.calls) >= self.max_calls:
            return False
        
        self.calls.append(now)
        return True


class RetryPolicy:
    """Retry policy for API calls."""

    def __init__(self, max_retries: int = 3, 
                 initial_delay: float = 1.0,
                 exponential_base: float = 2.0):
        self.max_retries = max_retries
        self.initial_delay = initial_delay
        self.exponential_base = exponential_base

    async def execute(self, func, *args, **kwargs):
        """Execute function with retry policy."""
        last_error = None
        
        for attempt in range(self.max_retries + 1):
            try:
                if asyncio.iscoroutinefunction(func):
                    return await func(*args, **kwargs)
                else:
                    return func(*args, **kwargs)
            except Exception as e:
                last_error = e
                
                if attempt < self.max_retries:
                    delay = self.initial_delay * (self.exponential_base ** attempt)
                    LOGGER.warning(
                        f"Attempt {attempt + 1} failed, retrying in {delay:.1f}s: {e}"
                    )
                    await asyncio.sleep(delay)
        
        raise last_error


class PerformanceMonitor:
    """Monitor system performance."""

    def __init__(self):
        self.metrics = {}
        self.operation_times = {}

    def start_operation(self, operation_id: str) -> None:
        """Start timing an operation."""
        self.operation_times[operation_id] = datetime.now(timezone.utc)

    def end_operation(self, operation_id: str) -> float:
        """End timing and return duration in milliseconds."""
        if operation_id not in self.operation_times:
            return 0
        
        start = self.operation_times.pop(operation_id)
        duration = (datetime.now(timezone.utc) - start).total_seconds() * 1000
        
        if operation_id not in self.metrics:
            self.metrics[operation_id] = []
        
        self.metrics[operation_id].append(duration)
        return duration

    def get_statistics(self, operation_id: str) -> dict:
        """Get performance statistics for operation."""
        if operation_id not in self.metrics:
            return {}
        
        times = self.metrics[operation_id]
        
        return {
            "operation": operation_id,
            "count": len(times),
            "avg_ms": sum(times) / len(times),
            "min_ms": min(times),
            "max_ms": max(times),
            "p95_ms": sorted(times)[int(len(times) * 0.95)] if times else 0
        }


class DataValidator:
    """Validate trading data."""

    @staticmethod
    def validate_price(price: float) -> bool:
        """Validate price value."""
        return isinstance(price, (int, float)) and price > 0

    @staticmethod
    def validate_units(units: int) -> bool:
        """Validate unit quantity."""
        return isinstance(units, int) and units > 0

    @staticmethod
    def validate_symbol(symbol: str) -> bool:
        """Validate symbol format."""
        if not isinstance(symbol, str):
            return False
        
        # Should be format like EUR_USD or EUR/USD
        return "_" in symbol or "/" in symbol

    @staticmethod
    def validate_order_data(order_data: dict) -> tuple[bool, Optional[str]]:
        """Validate order data."""
        symbol = order_data.get("symbol")
        side = order_data.get("side")
        units = order_data.get("units")
        entry_price = order_data.get("entry_price")
        stop_loss = order_data.get("stop_loss")
        take_profit = order_data.get("take_profit")
        
        if not DataValidator.validate_symbol(symbol):
            return False, "Invalid symbol"
        
        if side not in ("BUY", "SELL"):
            return False, "Invalid side"
        
        if not DataValidator.validate_units(units):
            return False, "Invalid units"
        
        if entry_price and not DataValidator.validate_price(entry_price):
            return False, "Invalid entry price"
        
        if stop_loss and not DataValidator.validate_price(stop_loss):
            return False, "Invalid stop loss"
        
        if take_profit and not DataValidator.validate_price(take_profit):
            return False, "Invalid take profit"
        
        return True, None
