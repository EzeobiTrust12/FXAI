"""Configuration management for FXPitcher."""
from __future__ import annotations

import os
from pathlib import Path
from dataclasses import dataclass

@dataclass
class BrokerConfig:
    """Broker configuration."""
    provider: str  # "oanda", "mt5", "exness"
    environment: str  # "practice" or "live"
    account_id: str
    api_token: str
    server: str = ""  # For MT5


@dataclass
class AIConfig:
    """AI provider configuration."""
    provider: str  # "deepseek", "openai", "local"
    api_key: str = ""
    model: str = "deepseek-chat"  # For DeepSeek


@dataclass
class MT5Config:
    """MT5 Bridge configuration."""
    login: str = ""
    password: str = ""
    server: str = ""
    enabled: bool = False


@dataclass
class RiskConfig:
    """Risk management configuration."""
    risk_per_trade: float = 0.01
    max_daily_loss: float = 0.02
    max_open_positions: int = 3
    max_position_size: int = 1000000
    max_consecutive_losses: int = 5
    emergency_shutdown_loss: float = 0.20


@dataclass
class TradingConfig:
    """Trading configuration."""
    symbols: list[str]
    poll_interval: int = 60  # seconds
    demo_mode: bool = True
    paper_trading: bool = False


class Config:
    """Main configuration loader."""

    @staticmethod
    def from_env() -> BrokerConfig:
        """Load configuration from environment variables."""
        return BrokerConfig(
            provider=os.getenv("FXPITCHER_BROKER", "oanda").lower(),
            environment=os.getenv("FXPITCHER_ENV", "practice").lower(),
            account_id=os.getenv("OANDA_ACCOUNT_ID", ""),
            api_token=os.getenv("OANDA_TOKEN", ""),
        )

    @staticmethod
    def from_file(path: str | Path) -> dict:
        """Load configuration from JSON file."""
        import json
        
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Config file not found: {path}")
        
        with open(path) as f:
            return json.load(f)

    @staticmethod
    def get_ai_config() -> AIConfig:
        """Get AI provider configuration."""
        return AIConfig(
            provider=os.getenv("AI_PROVIDER", "deepseek"),
            api_key=os.getenv("DEEPSEEK_API_KEY", os.getenv("OPENAI_API_KEY", "")),
            model=os.getenv("AI_MODEL", "deepseek-chat")
        )

    @staticmethod
    def get_mt5_config() -> MT5Config:
        """Get MT5 bridge configuration."""
        return MT5Config(
            login=os.getenv("MT5_LOGIN", ""),
            password=os.getenv("MT5_PASSWORD", ""),
            server=os.getenv("MT5_SERVER", ""),
            enabled=os.getenv("MT5_ENABLED", "false").lower() == "true"
        )

    @staticmethod
    def get_trading_config() -> TradingConfig:
        """Get trading configuration."""
        symbols_str = os.getenv("TRADING_SYMBOLS", "EUR_USD,GBP_USD,USD_JPY")
        symbols = [s.strip() for s in symbols_str.split(",")]
        
        return TradingConfig(
            symbols=symbols,
            poll_interval=int(os.getenv("POLL_INTERVAL", "60")),
            demo_mode=os.getenv("DEMO_MODE", "true").lower() == "true",
            paper_trading=os.getenv("PAPER_TRADING", "false").lower() == "true"
        )

    @staticmethod
    def validate_broker_config(config: BrokerConfig) -> bool:
        """Validate broker configuration."""
        # MT5 broker - requires MT5 credentials
        if config.provider == "mt5":
            mt5_config = Config.get_mt5_config()
            if not mt5_config.login or not mt5_config.password or not mt5_config.server:
                return False
            return True
        
        # OANDA broker - requires OANDA credentials
        if config.provider == "oanda":
            if not config.account_id:
                return False
            if not config.api_token:
                return False
            if config.environment not in ("practice", "live"):
                return False
            return True
        
        # Other brokers
        return False
