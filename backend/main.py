"""Main entry point for FXPitcher."""
from __future__ import annotations

import asyncio
import logging
import sys
import signal
from pathlib import Path

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s"
)
LOGGER = logging.getLogger("fxpitcher")

# Add backend to path
BACKEND_DIR = Path(__file__).parent
sys.path.insert(0, str(BACKEND_DIR))

from core.fxpitcher import FXPitcher, BotMode
from config import Config


async def main():
    """Main entry point."""
    
    LOGGER.info("=" * 60)
    LOGGER.info("FXPitcher Trading Bot v1.0")
    LOGGER.info("=" * 60)
    
    # Load configuration
    broker_config = Config.from_env()
    
    if not Config.validate_broker_config(broker_config):
        LOGGER.error("Invalid broker configuration. Check environment variables.")
        LOGGER.error("Required: OANDA_ACCOUNT_ID, OANDA_TOKEN")
        return
    
    LOGGER.info(f"Broker: {broker_config.provider}")
    LOGGER.info(f"Environment: {broker_config.environment}")
    LOGGER.info(f"Account ID: {broker_config.account_id}")
    
    # Create bot instance
    bot = FXPitcher(
        account_id=broker_config.account_id,
        api_token=broker_config.api_token,
        broker_env=broker_config.environment
    )
    
    # Startup bot
    LOGGER.info("Starting bot...")
    if not await bot.startup():
        LOGGER.error("Failed to start bot")
        return
    
    # Get trading config
    trading_config = Config.get_trading_config()
    bot.symbols = trading_config.symbols
    
    LOGGER.info(f"Trading symbols: {', '.join(bot.symbols)}")
    LOGGER.info(f"Mode: {bot.mode}")
    
    # Setup graceful shutdown
    def signal_handler(sig, frame):
        LOGGER.info("Shutdown signal received")
        bot.running = False
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Start trading loop
    try:
        await bot.start_trading_loop()
    except KeyboardInterrupt:
        LOGGER.info("Interrupted by user")
    finally:
        await bot.shutdown()
        LOGGER.info("Goodbye!")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        LOGGER.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)
