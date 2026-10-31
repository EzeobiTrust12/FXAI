"""Integrated FXPitcher Server with API and Trading Bot."""
from __future__ import annotations

import asyncio
import logging
import sys
import os
from pathlib import Path

# Load .env file
env_path = Path(__file__).parent.parent / ".env"
if env_path.exists():
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ[key.strip()] = value.strip()

# Add backend to path
BACKEND_DIR = Path(__file__).parent
sys.path.insert(0, str(BACKEND_DIR))

from core.fxpitcher import FXPitcher, BotMode
from api_server import APIServer
from config import Config
from utils import NotificationManager, HealthCheck
from mt5_service import MT5Service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s:%(levelname)s] %(message)s"
)
LOGGER = logging.getLogger("fxpitcher")


class MT5DashboardBot:
    """Minimal bot wrapper used when the dashboard is driven by MT5 data only."""

    def __init__(self):
        self.running = True
        self.mode = BotMode.DEMO
        self.symbols = ["EURUSD", "GBPUSD", "USDJPY"]
        self.current_account = None
        self.db = type("DB", (), {
            "get_recent_trades": lambda self, limit=50: [],
            "log_system_event": lambda *args, **kwargs: None,
        })()
        self.position_manager = type("PM", (), {
            "get_open_positions": lambda self: [],
            "close_all_positions": lambda self, *args, **kwargs: [],
        })()
        self.market_data = type("MD", (), {
            "get_latest_price": lambda self, symbol: None,
        })()
        self.order_executor = type("OE", (), {
            "get_recent_orders": lambda self, limit=50: [],
        })()

    async def startup(self):
        return True

    async def shutdown(self):
        return None

    async def start_trading_loop(self):
        while self.running:
            await asyncio.sleep(60)

    def set_mode(self, mode):
        self.mode = mode

    def get_status(self):
        return {"running": self.running, "mode": self.mode}


async def run_server():
    """Run integrated FXPitcher server."""
    
    LOGGER.info("=" * 70)
    LOGGER.info("FXPitcher Trading Bot + API Server v1.0")
    LOGGER.info("=" * 70)
    
    # Load broker configuration
    broker_config = Config.from_env()
    
    if not Config.validate_broker_config(broker_config):
        LOGGER.error("❌ Invalid broker configuration")
        
        if broker_config.provider == "mt5":
            LOGGER.error("Required MT5 environment variables:")
            LOGGER.error("  - MT5_LOGIN")
            LOGGER.error("  - MT5_PASSWORD")
            LOGGER.error("  - MT5_SERVER")
        else:
            LOGGER.error("Required OANDA environment variables:")
            LOGGER.error("  - OANDA_ACCOUNT_ID")
            LOGGER.error("  - OANDA_TOKEN")
            LOGGER.error("  - FXPITCHER_ENV (practice or live)")
        return
    
    LOGGER.info("✓ Broker config valid")
    LOGGER.info(f"  Provider: {broker_config.provider}")
    LOGGER.info(f"  Environment: {broker_config.environment}")
    
    # Handle MT5 broker
    if broker_config.provider == "mt5":
        LOGGER.info("🌉 Using MT5 Bridge connection")
        mt5_config = Config.get_mt5_config()
        LOGGER.info(f"  Login: {mt5_config.login}")
        LOGGER.info(f"  Server: {mt5_config.server}")
        
        # Create MT5 service
        mt5_service = MT5Service(mt5_config.login, mt5_config.password, mt5_config.server)
        
        # Try to connect
        connected = await mt5_service.connect()
        
        if not connected:
            LOGGER.error(f"❌ MT5 Connection failed: {mt5_service.last_error}")
            LOGGER.error("   Make sure:")
            LOGGER.error("   1. MetaTrader 5 is open")
            LOGGER.error("   2. You are logged into the demo account")
            LOGGER.error("   3. Expert Advisors are allowed in settings")
            return
        
        # Get account info
        account_data = await mt5_service.fetch_account_info()
        
        if account_data:
            LOGGER.info(f"✅ Connected to MT5!")
            LOGGER.info(f"   Account: {account_data['login']}")
            LOGGER.info(f"   Balance: {account_data['balance']} {account_data['currency']}")
            LOGGER.info(f"   Server: {account_data['server']}")

            # Store in a global variable so API can access it
            import sys
            sys.mt5_service = mt5_service

            bot = MT5DashboardBot()
            api_server = APIServer(bot, port=8000)
            LOGGER.info("✓ API server configured (port 8000)")

            LOGGER.info("Starting dashboard services...")
            try:
                api_task = asyncio.create_task(api_server.run())
                await asyncio.gather(api_task)
            except KeyboardInterrupt:
                LOGGER.info("⏸ Shutdown signal received")
            except Exception as e:
                LOGGER.error(f"❌ Fatal error: {e}", exc_info=True)
            finally:
                LOGGER.info("Cleaning up...")
                await mt5_service.disconnect()
                LOGGER.info("✓ Server shut down complete")
            return
        else:
            LOGGER.error("❌ Could not fetch account information")
            await mt5_service.disconnect()
            return
    
    # Handle OANDA broker
    LOGGER.info("📊 Using OANDA connection")
    
    # Create bot
    bot = FXPitcher(
        account_id=broker_config.account_id,
        api_token=broker_config.api_token,
        broker_env=broker_config.environment
    )
    
    # Setup notification manager
    notifications = NotificationManager()
    
    # Setup health checks
    health = HealthCheck()
    
    # Initialize bot
    LOGGER.info("Initializing bot...")
    if not await bot.startup():
        LOGGER.error("❌ Failed to initialize bot")
        return
    
    LOGGER.info("✓ Bot initialized")
    
    # Load trading config
    trading_config = Config.get_trading_config()
    bot.symbols = trading_config.symbols
    
    LOGGER.info(f"Trading symbols: {', '.join(bot.symbols)}")
    LOGGER.info(f"Bot mode: {bot.mode}")
    LOGGER.info(f"Poll interval: {trading_config.poll_interval}s")
    
    # Create API server
    api_server = APIServer(bot, port=8000)
    
    LOGGER.info("✓ API server configured (port 8000)")
    
    # Create tasks
    LOGGER.info("Starting services...")
    
    try:
        # Start trading bot
        bot_task = asyncio.create_task(bot.start_trading_loop())
        
        # Start API server
        api_task = asyncio.create_task(api_server.run())
        
        # Wait for either to complete/fail
        await asyncio.gather(bot_task, api_task)
        
    except KeyboardInterrupt:
        LOGGER.info("⏸ Shutdown signal received")
    except Exception as e:
        LOGGER.error(f"❌ Fatal error: {e}", exc_info=True)
    finally:
        LOGGER.info("Cleaning up...")
        await bot.shutdown()
        LOGGER.info("✓ Server shut down complete")


if __name__ == "__main__":
    try:
        asyncio.run(run_server())
    except Exception as e:
        LOGGER.error(f"❌ Failed to start server: {e}")
        sys.exit(1)
