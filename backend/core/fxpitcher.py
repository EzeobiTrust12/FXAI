"""Main FXPitcher Trading Bot Orchestrator."""
from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timezone
from typing import Optional

from .models import Database, AIDecision, OrderSide, PositionStatus, TradeResult
from .broker_interface import BrokerInterface, OandaBroker
from .market_data import MarketDataEngine
from .risk_engine import RiskEngine, RiskConfig
from .order_executor import OrderExecutor
from .position_manager import PositionManager
from .strategy_engine import StrategyEngine, LocalStrategyProvider

LOGGER = logging.getLogger(__name__)


class BotMode:
    """Bot operating modes."""
    DEMO = "DEMO"
    PAPER = "PAPER"
    ANALYSIS_ONLY = "ANALYSIS_ONLY"
    PAUSED = "PAUSED"
    STOPPED = "STOPPED"


class FXPitcher:
    """Main FXPitcher trading bot."""

    def __init__(self, account_id: str, api_token: str, 
                 broker_env: str = "practice", db_path: str = "fxpitcher.db"):
        """Initialize FXPitcher bot."""
        
        self.account_id = account_id
        self.api_token = api_token
        self.broker_env = broker_env
        self.mode = BotMode.DEMO
        
        # Initialize core components
        self.db = Database(db_path)
        self.broker = OandaBroker(account_id, api_token, broker_env)
        self.market_data = MarketDataEngine(self.broker, self.db)
        
        # Risk management
        risk_config = RiskConfig()
        self.risk_engine = RiskEngine(self.db, risk_config)
        
        # Order execution
        self.order_executor = OrderExecutor(self.broker, self.db, self.risk_engine)
        
        # Position management
        self.position_manager = PositionManager(self.broker, self.db)
        
        # Strategy engine
        strategy_provider = LocalStrategyProvider(self.db)
        self.strategy_engine = StrategyEngine(strategy_provider, self.market_data)
        
        # State
        self.running = False
        self.symbols = ["EUR_USD", "GBP_USD", "USD_JPY"]  # Default symbols
        self.current_account = None
        self.market_data_task = None
        self.trading_task = None

    async def startup(self) -> bool:
        """Initialize and authenticate with broker."""
        LOGGER.info("FXPitcher starting up...")
        
        try:
            # Authenticate with broker
            if not await self.broker.authenticate():
                LOGGER.error("Broker authentication failed")
                return False
            
            # Get initial account state
            self.current_account = await self.broker.get_account()
            LOGGER.info(
                f"Authenticated with broker. "
                f"Account: {self.current_account.account_id}, "
                f"Balance: ${self.current_account.balance:.2f}"
            )
            
            self.running = True
            return True
        except Exception as e:
            LOGGER.error(f"Startup failed: {e}", exc_info=True)
            return False

    async def start_trading_loop(self):
        """Start continuous trading loop."""
        if not self.running:
            LOGGER.error("Bot not running. Call startup() first.")
            return
        
        LOGGER.info("Starting trading loop...")
        
        try:
            # Start market data collection
            self.market_data_task = asyncio.create_task(
                self.market_data.start(self.symbols, poll_interval=5)
            )
            
            # Start trading loop
            self.trading_task = asyncio.create_task(self._trading_loop())
            
            # Wait for trading loop to complete (or be cancelled)
            await self.trading_task
        except asyncio.CancelledError:
            LOGGER.info("Trading loop cancelled")
        except Exception as e:
            LOGGER.error(f"Trading loop error: {e}", exc_info=True)

    async def _trading_loop(self):
        """Main trading loop."""
        poll_interval = 60  # Check conditions every 60 seconds
        
        while self.running:
            try:
                # Update account state
                self.current_account = await self.broker.get_account()
                
                # Check emergency conditions
                if await self.risk_engine.check_emergency_shutdown(
                    self.current_account.balance, 
                    self.current_account.balance * 1.2  # Initial balance estimate
                ):
                    await self.emergency_stop()
                    break
                
                # Monitor open positions
                if self.mode not in (BotMode.PAUSED, BotMode.STOPPED):
                    await self._monitor_positions()
                
                # Generate signals (if not analysis-only)
                if self.mode == BotMode.ANALYSIS_ONLY:
                    await self._analyze_only()
                elif self.mode in (BotMode.DEMO, BotMode.PAPER):
                    await self._evaluate_new_trades()
                
                # Cleanup old orders
                await self.order_executor.cleanup_old_orders()
                
                await asyncio.sleep(poll_interval)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                LOGGER.error(f"Trading loop iteration error: {e}", exc_info=True)
                await asyncio.sleep(10)  # Backoff on error

    async def _monitor_positions(self):
        """Monitor open positions and close if necessary."""
        positions = await self.position_manager.get_open_positions()
        
        current_prices = {}
        for symbol in self.symbols:
            price = self.market_data.get_latest_price(symbol)
            if price:
                current_prices[symbol] = (price.bid + price.ask) / 2
        
        # Check positions for exit conditions
        actions = await self.position_manager.monitor_all_positions(current_prices)
        
        for position, action in actions:
            current_price = current_prices.get(position.symbol)
            if current_price:
                await self.position_manager.close_position(
                    position.id, current_price, action
                )
                LOGGER.info(f"Position {position.id} closed: {action}")

    async def _analyze_only(self):
        """Run analysis without executing trades."""
        for symbol in self.symbols:
            try:
                analysis = await self.strategy_engine.analyze_symbol(
                    symbol,
                    {
                        "balance": self.current_account.balance,
                        "equity": self.current_account.equity,
                        "open_positions": self.current_account.open_positions
                    }
                )
                
                # Log analysis to database
                self.db.log_system_event(
                    "INFO", "STRATEGY",
                    f"{symbol}: {analysis.decision.value} "
                    f"(confidence: {analysis.confidence:.2%})"
                )
            except Exception as e:
                LOGGER.error(f"Analysis failed for {symbol}: {e}")

    async def _evaluate_new_trades(self):
        """Evaluate and place new trades."""
        for symbol in self.symbols:
            try:
                # Get market analysis
                analysis = await self.strategy_engine.analyze_symbol(
                    symbol,
                    {
                        "balance": self.current_account.balance,
                        "equity": self.current_account.equity,
                        "open_positions": self.current_account.open_positions
                    }
                )
                
                # Check if we should trade
                if analysis.decision == AIDecision.WAIT:
                    continue
                
                # Validate risk
                current_positions = await self.position_manager.get_open_positions()
                current_price = self.market_data.get_latest_price(symbol)
                
                if not current_price:
                    continue
                
                # Calculate position size
                stop_loss = analysis.recommended_stop_loss or (
                    current_price.bid - (current_price.bid * 0.02)
                )
                
                position_size = self.risk_engine.calculate_position_size(
                    self.current_account.balance,
                    abs(current_price.bid - stop_loss)
                )
                
                # Create order
                order_side = OrderSide.BUY if analysis.decision == AIDecision.BUY else OrderSide.SELL
                
                order = await self.order_executor.submit_order(
                    symbol=symbol,
                    side=order_side,
                    units=position_size,
                    entry_price=current_price.bid if order_side == OrderSide.BUY else current_price.ask,
                    stop_loss=analysis.recommended_stop_loss,
                    take_profit=analysis.recommended_take_profit,
                    ai_confidence=analysis.confidence,
                    notes="; ".join(analysis.entry_reason)
                )
                
                # Validate and execute order
                risk_validation = await self.risk_engine.validate_order(
                    order, self.current_account.balance, current_positions, current_price.bid
                )
                
                if risk_validation.passed:
                    executed = await self.order_executor.execute_order(order, risk_validation)
                    
                    if executed.broker_order_id:
                        # Open position
                        await self.position_manager.open_position(executed)
                        LOGGER.info(f"Trade executed: {symbol} {order_side.value} {position_size}")
                else:
                    LOGGER.warning(f"Trade rejected for {symbol}: {risk_validation.reason}")
            
            except Exception as e:
                LOGGER.error(f"Trade evaluation failed for {symbol}: {e}", exc_info=True)

    async def emergency_stop(self):
        """Emergency stop - close all positions immediately."""
        LOGGER.critical("EMERGENCY STOP ACTIVATED")
        
        self.mode = BotMode.STOPPED
        
        # Close all positions
        current_prices = {}
        for symbol in self.symbols:
            price = self.market_data.get_latest_price(symbol)
            if price:
                current_prices[symbol] = (price.bid + price.ask) / 2
        
        closed = await self.position_manager.close_all_positions(
            current_prices, "EMERGENCY_STOP"
        )
        
        LOGGER.critical(f"Closed {len(closed)} positions in emergency stop")
        
        # Stop market data collection
        if self.market_data_task:
            self.market_data_task.cancel()
        
        self.running = False

    async def shutdown(self):
        """Graceful shutdown."""
        LOGGER.info("Shutting down FXPitcher...")
        
        self.running = False
        
        # Cancel tasks
        if self.market_data_task:
            self.market_data_task.cancel()
            try:
                await self.market_data_task
            except asyncio.CancelledError:
                pass
        
        if self.trading_task:
            self.trading_task.cancel()
            try:
                await self.trading_task
            except asyncio.CancelledError:
                pass
        
        LOGGER.info("FXPitcher shut down complete")

    def set_mode(self, mode: str):
        """Change bot mode."""
        if mode in (BotMode.DEMO, BotMode.PAPER, BotMode.ANALYSIS_ONLY, 
                    BotMode.PAUSED, BotMode.STOPPED):
            self.mode = mode
            LOGGER.info(f"Bot mode changed to: {mode}")
        else:
            LOGGER.error(f"Invalid mode: {mode}")

    def get_status(self) -> dict:
        """Get current bot status."""
        return {
            "running": self.running,
            "mode": self.mode,
            "account_id": self.account_id,
            "balance": self.current_account.balance if self.current_account else None,
            "equity": self.current_account.equity if self.current_account else None,
            "open_positions": self.current_account.open_positions if self.current_account else None,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
