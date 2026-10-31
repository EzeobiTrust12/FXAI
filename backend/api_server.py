"""FastAPI REST API for FXPitcher."""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, Any
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))

try:
    from fastapi import FastAPI, HTTPException, Depends, status, WebSocket
    from fastapi.responses import JSONResponse
    from fastapi.staticfiles import StaticFiles
    from fastapi.middleware.cors import CORSMiddleware
    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

try:
    from core.fxpitcher import FXPitcher, BotMode
    from core.models import OrderSide, AIDecision
except ImportError:
    from .fxpitcher import FXPitcher, BotMode
    from .models import OrderSide, AIDecision

LOGGER = logging.getLogger(__name__)


class APIServer:
    """FastAPI server for FXPitcher."""

    def __init__(self, bot: FXPitcher, port: int = 8000):
        if not HAS_FASTAPI:
            raise ImportError("FastAPI not installed. Install with: pip install fastapi uvicorn")
        
        self.bot = bot
        self.port = port
        self.app = self._create_app()

    def _create_app(self) -> FastAPI:
        """Create FastAPI app."""
        app = FastAPI(
            title="FXPitcher Trading Bot API",
            description="AI-powered forex trading system",
            version="1.0.0"
        )
        
        # CORS middleware
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
        
        # Routes
        @app.get("/api/health")
        async def health():
            """Health check."""
            return {
                "status": "healthy",
                "bot_running": self.bot.running,
                "bot_mode": self.bot.mode,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        
        @app.get("/api/account")
        async def get_account():
            """Get account information from MT5 or bot."""
            # First try to get from MT5 service
            import sys
            if hasattr(sys, 'mt5_service'):
                mt5_service = sys.mt5_service
                account_data = mt5_service.get_account_data()
                
                if account_data:
                    return {
                        "account_id": str(account_data.get("login", "N/A")),
                        "balance": account_data.get("balance", 0),
                        "equity": account_data.get("equity", 0),
                        "margin_used": account_data.get("margin", 0),
                        "margin_available": account_data.get("margin_free", 0),
                        "margin_level": account_data.get("margin_level", 0),
                        "currency": account_data.get("currency", "USD"),
                        "server": account_data.get("server", "N/A"),
                        "name": account_data.get("name", "N/A"),
                        "company": account_data.get("company", "N/A"),
                        "profit": account_data.get("profit", 0),
                        "last_updated": account_data.get("timestamp", "")
                    }
            
            # Fallback to bot's account if available
            if self.bot.current_account:
                acc = self.bot.current_account
                return {
                    "account_id": acc.account_id,
                    "balance": acc.balance,
                    "equity": acc.equity,
                    "margin_used": acc.margin_used,
                    "margin_available": acc.margin_available,
                    "margin_level": acc.margin_level,
                    "open_positions": acc.open_positions,
                    "last_updated": acc.last_updated.isoformat()
                }
            
            raise HTTPException(status_code=503, detail="Account data not available")
        
        @app.get("/api/positions")
        async def get_positions():
            """Get all open positions."""
            positions = await self.bot.position_manager.get_open_positions()
            
            result = []
            for pos in positions:
                pnl = pos.profit_loss or 0
                pnl_pct = pos.profit_loss_pct or 0
                result.append({
                    "id": pos.id,
                    "symbol": pos.symbol,
                    "side": pos.side.value,
                    "units": pos.units,
                    "entry_price": pos.entry_price,
                    "current_price": pos.current_price,
                    "stop_loss": pos.stop_loss,
                    "take_profit": pos.take_profit,
                    "profit_loss": pnl,
                    "profit_loss_pct": pnl_pct,
                    "opened_at": pos.opened_at.isoformat(),
                    "trailing_stop_enabled": pos.trailing_stop_enabled
                })
            
            return result
        
        @app.get("/api/trades")
        async def get_trades(limit: int = 50):
            """Get recent trades."""
            trades = self.bot.db.get_recent_trades(limit)
            
            result = []
            for trade in trades:
                result.append({
                    "id": trade.id,
                    "symbol": trade.symbol,
                    "side": trade.side.value,
                    "units": trade.units,
                    "entry_price": trade.entry_price,
                    "exit_price": trade.exit_price,
                    "profit_loss": trade.profit_loss,
                    "profit_loss_pct": trade.profit_loss_pct,
                    "result": trade.result.value,
                    "opened_at": trade.opened_at.isoformat(),
                    "closed_at": trade.closed_at.isoformat(),
                    "close_reason": trade.close_reason,
                    "ai_confidence": trade.ai_confidence
                })
            
            return result
        
        @app.get("/api/orders")
        async def get_orders():
            """Get recent orders."""
            orders = self.bot.order_executor.get_recent_orders(50)
            
            result = []
            for order in orders:
                result.append({
                    "id": order.id,
                    "symbol": order.symbol,
                    "side": order.side.value,
                    "units": order.units,
                    "entry_price": order.entry_price,
                    "stop_loss": order.stop_loss,
                    "take_profit": order.take_profit,
                    "status": order.status.value,
                    "created_at": order.created_at.isoformat(),
                    "execution_latency_ms": order.execution_latency_ms,
                    "ai_confidence": order.ai_confidence
                })
            
            return result
        
        @app.post("/api/orders")
        async def create_order(data: dict):
            """Create a new order."""
            try:
                symbol = data.get("symbol")
                side = OrderSide[data.get("side", "BUY")]
                units = int(data.get("units", 0))
                
                if not symbol or units <= 0:
                    raise ValueError("Invalid order parameters")
                
                order = await self.bot.order_executor.submit_order(
                    symbol=symbol,
                    side=side,
                    units=units,
                    stop_loss=data.get("stop_loss"),
                    take_profit=data.get("take_profit")
                )
                
                return {
                    "id": order.id,
                    "status": order.status.value,
                    "created_at": order.created_at.isoformat()
                }
            except Exception as e:
                raise HTTPException(status_code=400, detail=str(e))
        
        @app.delete("/api/positions/{position_id}")
        async def close_position(position_id: str):
            """Close a position."""
            try:
                position = await self.bot.position_manager.get_position(position_id)
                if not position:
                    raise HTTPException(status_code=404, detail="Position not found")
                
                current_price = self.bot.market_data.get_latest_price(position.symbol)
                if not current_price:
                    raise HTTPException(status_code=503, detail="Price data unavailable")
                
                exit_price = (current_price.bid + current_price.ask) / 2
                closed = await self.bot.position_manager.close_position(
                    position_id, exit_price, "MANUAL_CLOSE"
                )
                
                return {
                    "id": closed.id,
                    "profit_loss": closed.profit_loss,
                    "closed_at": closed.closed_at.isoformat()
                }
            except Exception as e:
                raise HTTPException(status_code=400, detail=str(e))
        
        @app.post("/api/bot/start")
        async def start_bot():
            """Start the bot."""
            if not self.bot.running:
                if not await self.bot.startup():
                    raise HTTPException(status_code=503, detail="Failed to start bot")
                
                # Start trading loop in background
                asyncio.create_task(self.bot.start_trading_loop())
            
            return {"status": "started"}
        
        @app.post("/api/bot/stop")
        async def stop_bot():
            """Stop the bot."""
            await self.bot.shutdown()
            return {"status": "stopped"}
        
        @app.post("/api/bot/pause")
        async def pause_bot():
            """Pause bot (no new trades)."""
            self.bot.set_mode(BotMode.PAUSED)
            return {"status": "paused"}
        
        @app.post("/api/bot/resume")
        async def resume_bot():
            """Resume bot trading."""
            self.bot.set_mode(BotMode.DEMO)
            return {"status": "resumed"}
        
        @app.post("/api/bot/emergency-stop")
        async def emergency_stop():
            """Emergency stop - close all positions."""
            await self.bot.emergency_stop()
            return {"status": "emergency_stopped"}
        
        @app.post("/api/bot/close-all")
        async def close_all():
            """Close all positions."""
            current_prices = {}
            for symbol in self.bot.symbols:
                price = self.bot.market_data.get_latest_price(symbol)
                if price:
                    current_prices[symbol] = (price.bid + price.ask) / 2
            
            closed = await self.bot.position_manager.close_all_positions(
                current_prices, "MANUAL_CLOSE_ALL"
            )
            
            return {
                "closed_count": len(closed),
                "positions": [{"symbol": p.symbol, "pnl": p.profit_loss} for p in closed]
            }
        
        @app.get("/api/bot/status")
        async def get_bot_status():
            """Get bot status."""
            status = self.bot.get_status()
            return status
        
        @app.get("/api/bot/mode")
        async def get_bot_mode():
            """Get current bot mode."""
            return {"mode": self.bot.mode}
        
        @app.post("/api/bot/mode/{mode}")
        async def set_bot_mode(mode: str):
            """Set bot mode."""
            valid_modes = [BotMode.DEMO, BotMode.PAPER, BotMode.ANALYSIS_ONLY, 
                          BotMode.PAUSED, BotMode.STOPPED]
            if mode not in valid_modes:
                raise HTTPException(status_code=400, detail=f"Invalid mode. Valid: {valid_modes}")
            
            self.bot.set_mode(mode)
            return {"mode": self.bot.mode}
        
        @app.get("/api/performance")
        async def get_performance():
            """Get performance metrics."""
            metrics = self.bot.db.get_recent_trades(100)
            
            if not metrics:
                return {
                    "total_trades": 0,
                    "win_rate": 0,
                    "total_pnl": 0,
                    "average_win": 0,
                    "average_loss": 0
                }
            
            wins = len([t for t in metrics if t.profit_loss > 0])
            losses = len([t for t in metrics if t.profit_loss < 0])
            total = len(metrics)
            
            total_pnl = sum(t.profit_loss for t in metrics)
            avg_win = sum(t.profit_loss for t in metrics if t.profit_loss > 0) / wins if wins > 0 else 0
            avg_loss = sum(t.profit_loss for t in metrics if t.profit_loss < 0) / losses if losses > 0 else 0
            
            return {
                "total_trades": total,
                "win_rate": wins / total if total > 0 else 0,
                "total_pnl": total_pnl,
                "average_win": avg_win,
                "average_loss": avg_loss,
                "winning_trades": wins,
                "losing_trades": losses
            }
        
        @app.get("/api/mt5/account")
        async def get_mt5_account():
            """Get MT5 account data."""
            import sys
            if not hasattr(sys, 'mt5_service'):
                raise HTTPException(status_code=503, detail="MT5 service not available")
            
            mt5_service = sys.mt5_service
            account_data = mt5_service.get_account_data()
            
            if not account_data:
                raise HTTPException(status_code=503, detail="Could not fetch MT5 account data")
            
            return account_data
        
        @app.get("/api/mt5/prices")
        async def get_mt5_prices(symbols: str = "EURUSD,GBPUSD,USDJPY"):
            """Get current prices from MT5."""
            import sys
            if not hasattr(sys, 'mt5_service'):
                raise HTTPException(status_code=503, detail="MT5 service not available")
            
            mt5_service = sys.mt5_service
            symbol_list = [s.strip() for s in symbols.split(",")]
            
            prices = await mt5_service.get_all_prices(symbol_list)
            
            return {"prices": prices}
        
        @app.get("/api/mt5/positions")
        async def get_mt5_positions():
            """Get MT5 open positions."""
            import sys
            if not hasattr(sys, 'mt5_service'):
                raise HTTPException(status_code=503, detail="MT5 service not available")
            
            mt5_service = sys.mt5_service
            positions = await mt5_service.get_positions()
            
            return {"positions": positions}
        
        @app.get("/api/mt5/status")
        async def get_mt5_status():
            """Get MT5 connection status."""
            import sys
            if not hasattr(sys, 'mt5_service'):
                return {"connected": False, "message": "MT5 service not initialized"}
            
            mt5_service = sys.mt5_service
            status = mt5_service.get_status()
            
            return status
        
        return app

    async def run(self):
        """Run the API server."""
        import uvicorn
        
        config = uvicorn.Config(
            self.app,
            host="0.0.0.0",
            port=self.port,
            log_level="info"
        )
        
        server = uvicorn.Server(config)
        await server.serve()
