"""Test suite for FXPitcher."""
from __future__ import annotations

import asyncio
import pytest
from datetime import datetime, timezone
from pathlib import Path

# Add backend to path
import sys
BACKEND_DIR = Path(__file__).parent
sys.path.insert(0, str(BACKEND_DIR))

from core.models import (
    Order, Position, OrderSide, OrderStatus, PositionStatus,
    AIAnalysis, AIDecision, MarketRegime, RiskLevel, Price
)
from core.risk_engine import RiskEngine, RiskConfig
from core.market_data import MarketDataEngine
from core.position_manager import PositionManager
from utils import DataValidator, InputSanitizer


class TestModels:
    """Test data models."""

    def test_order_creation(self):
        """Test order creation."""
        order = Order(
            id="test1",
            symbol="EUR_USD",
            side=OrderSide.BUY,
            units=1000,
            entry_price=1.08500,
            stop_loss=1.08000,
            take_profit=1.09000
        )
        
        assert order.id == "test1"
        assert order.symbol == "EUR_USD"
        assert order.side == OrderSide.BUY
        assert order.units == 1000
        assert order.status == OrderStatus.PENDING

    def test_position_pnl_calculation(self):
        """Test position P&L calculation."""
        position = Position(
            id="pos1",
            symbol="EUR_USD",
            side=OrderSide.BUY,
            units=1000,
            entry_price=1.08500
        )
        
        # Test profit
        pnl, pnl_pct = position.calculate_pnl(1.09000)
        assert pnl == 500.0  # 1000 units * (1.09000 - 1.08500)
        assert pnl_pct > 0.45  # ~0.46%
        
        # Test loss
        pnl, pnl_pct = position.calculate_pnl(1.08000)
        assert pnl == -500.0
        assert pnl_pct < -0.45


class TestRiskEngine:
    """Test risk management."""

    @pytest.mark.asyncio
    async def test_position_size_calculation(self):
        """Test position sizing."""
        config = RiskConfig()
        engine = RiskEngine(None, config)
        
        # Risk $100 with $10,000 balance and 50 pips SL
        account_balance = 10000
        stop_loss_distance = 0.0050  # 50 pips
        
        position_size = engine.calculate_position_size(
            account_balance, stop_loss_distance, 0.01
        )
        
        assert position_size > 0
        # Should risk $100 (1% of 10k) / 0.005 = 20,000 units
        assert position_size <= 20000

    @pytest.mark.asyncio
    async def test_stop_loss_validation(self):
        """Test stop loss validation."""
        config = RiskConfig()
        engine = RiskEngine(None, config)
        
        order_buy = Order(
            id="test",
            symbol="EUR_USD",
            side=OrderSide.BUY,
            units=1000,
            entry_price=1.08500,
            stop_loss=1.08000
        )
        
        assert engine.validate_stop_loss(order_buy)
        
        # Invalid: SL above entry for BUY
        order_buy.stop_loss = 1.09000
        assert not engine.validate_stop_loss(order_buy)


class TestDataValidation:
    """Test input validation."""

    def test_validate_price(self):
        """Test price validation."""
        assert DataValidator.validate_price(1.08500)
        assert DataValidator.validate_price(0.001)
        assert not DataValidator.validate_price(-1.0)
        assert not DataValidator.validate_price(0)

    def test_validate_units(self):
        """Test units validation."""
        assert DataValidator.validate_units(1000)
        assert DataValidator.validate_units(1)
        assert not DataValidator.validate_units(0)
        assert not DataValidator.validate_units(-100)

    def test_validate_symbol(self):
        """Test symbol validation."""
        assert DataValidator.validate_symbol("EUR_USD")
        assert DataValidator.validate_symbol("EUR/USD")
        assert not DataValidator.validate_symbol("EUR")
        assert not DataValidator.validate_symbol("invalid symbol")

    def test_validate_order_data(self):
        """Test order data validation."""
        valid_order = {
            "symbol": "EUR_USD",
            "side": "BUY",
            "units": 1000,
            "entry_price": 1.08500,
            "stop_loss": 1.08000,
            "take_profit": 1.09000
        }
        
        passed, error = DataValidator.validate_order_data(valid_order)
        assert passed
        assert error is None
        
        # Test invalid
        invalid_order = {
            "symbol": "INVALID",
            "side": "BUY",
            "units": -100
        }
        
        passed, error = DataValidator.validate_order_data(invalid_order)
        assert not passed


class TestInputSanitization:
    """Test input sanitization."""

    def test_sanitize_symbol(self):
        """Test symbol sanitization."""
        assert InputSanitizer.sanitize_symbol("eur_usd") == "EUR_USD"
        assert InputSanitizer.sanitize_symbol("EUR/USD") == "EUR/USD"
        assert InputSanitizer.sanitize_symbol("EUR USD!@#") == "EURUSD"

    def test_sanitize_integer(self):
        """Test integer sanitization."""
        assert InputSanitizer.sanitize_integer("1000") == 1000
        assert InputSanitizer.sanitize_integer(1000) == 1000
        assert InputSanitizer.sanitize_integer("invalid") is None
        assert InputSanitizer.sanitize_integer("-100", min_val=0) is None

    def test_sanitize_float(self):
        """Test float sanitization."""
        assert InputSanitizer.sanitize_float("1.085") == 1.085
        assert InputSanitizer.sanitize_float(1.085) == 1.085
        assert InputSanitizer.sanitize_float("invalid") is None


class TestPriceData:
    """Test price data handling."""

    def test_price_creation(self):
        """Test price data structure."""
        price = Price(bid=1.08500, ask=1.08510)
        
        assert price.bid == 1.08500
        assert price.ask == 1.08510
        assert price.spread == 0.00010  # 1 pip

    def test_price_spread_calculation(self):
        """Test spread calculation."""
        # Wide spread
        price_wide = Price(bid=1.08500, ask=1.08550)
        assert price_wide.spread == 0.00050  # 5 pips
        
        # Tight spread
        price_tight = Price(bid=1.08500, ask=1.08502)
        assert price_tight.spread == 0.00002  # 0.2 pips


@pytest.mark.asyncio
async def test_run_server_mt5_keeps_api_server_alive(monkeypatch):
    """MT5 startup must continue into API startup instead of exiting early."""
    import importlib

    run_server_module = importlib.import_module("run_server")

    created = {}

    class DummyMT5Service:
        def __init__(self, login, password, server):
            self.login = login
            self.password = password
            self.server = server
            self.last_error = None

        async def connect(self):
            return True

        async def fetch_account_info(self):
            return {"login": "123", "balance": 99.06, "currency": "USD", "server": "MetaQuotes-Demo"}

        async def disconnect(self):
            return True

    class DummyBot:
        def __init__(self, *args, **kwargs):
            self.running = True
            self.mode = "DEMO"
            self.symbols = ["EURUSD"]
            self.current_account = None

        async def startup(self):
            return True

        async def start_trading_loop(self):
            return None

        async def shutdown(self):
            return None

        def set_mode(self, mode):
            self.mode = mode

        def get_status(self):
            return {"running": self.running, "mode": self.mode}

    class DummyAPIServer:
        def __init__(self, bot, port=8000):
            created["bot"] = bot
            created["port"] = port

        async def run(self):
            return None

    class DummyConfig:
        @staticmethod
        def from_env():
            return type("Cfg", (), {"provider": "mt5", "environment": "practice", "account_id": "", "api_token": ""})()

        @staticmethod
        def validate_broker_config(config):
            return True

        @staticmethod
        def get_trading_config():
            return type("Trading", (), {"symbols": ["EURUSD"], "poll_interval": 60})()

    monkeypatch.setattr(run_server_module, "Config", DummyConfig)
    monkeypatch.setattr(run_server_module, "FXPitcher", DummyBot)
    monkeypatch.setattr(run_server_module, "APIServer", DummyAPIServer)
    monkeypatch.setattr(run_server_module, "MT5Service", DummyMT5Service)
    monkeypatch.setattr(run_server_module.asyncio, "create_task", lambda *args, **kwargs: object())
    async def fake_gather(*args, **kwargs):
        return [None, None]
    monkeypatch.setattr(run_server_module.asyncio, "gather", fake_gather)

    await run_server_module.run_server()

    assert created.get("bot") is not None
    assert created.get("port") == 8000
    assert hasattr(sys, "mt5_service")


def run_tests():
    """Run all tests."""
    pytest.main([__file__, "-v", "--tb=short"])


if __name__ == "__main__":
    run_tests()
