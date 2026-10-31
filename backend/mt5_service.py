"""MT5 Service - Manages MT5 Connection and Data Fetching"""
from __future__ import annotations

import asyncio
import logging
from typing import Optional, Dict, Any
from datetime import datetime

LOGGER = logging.getLogger(__name__)


class MT5Service:
    """Service to manage MT5 connection and data operations."""
    
    def __init__(self, login: str, password: str, server: str):
        """
        Initialize MT5 service.
        
        Args:
            login: MT5 login number
            password: MT5 password
            server: MT5 server name
        """
        self.login = login
        self.password = password
        self.server = server
        
        self.connected = False
        self.mt5 = None
        self.account_data = None
        self.last_error = None
        
        # Try to import MetaTrader5
        try:
            import MetaTrader5 as mt5
            self.mt5 = mt5
            LOGGER.info("✅ MetaTrader5 library loaded")
        except ImportError:
            LOGGER.error("❌ MetaTrader5 library not found")
            LOGGER.info("   Install with: pip install MetaTrader5")
    
    async def connect(self) -> bool:
        """
        Connect to MT5 terminal.
        
        Returns:
            True if connected successfully
        """
        if not self.mt5:
            self.last_error = "MetaTrader5 library not available"
            return False
        
        try:
            LOGGER.info(f"🔌 Connecting to MT5...")
            LOGGER.info(f"   Login: {self.login}")
            LOGGER.info(f"   Server: {self.server}")
            
            # Initialize connection
            if not self.mt5.initialize():
                self.last_error = f"Initialization failed: {self.mt5.last_error()}"
                LOGGER.error(f"❌ {self.last_error}")
                return False
            
            # Login
            if not self.mt5.login(int(self.login), self.password, self.server):
                self.last_error = f"Login failed: {self.mt5.last_error()}"
                LOGGER.error(f"❌ {self.last_error}")
                self.mt5.shutdown()
                return False
            
            self.connected = True
            LOGGER.info("✅ Connected to MT5")
            
            # Fetch initial account data
            await self.fetch_account_info()
            
            return True
        
        except Exception as e:
            self.last_error = str(e)
            LOGGER.error(f"❌ Connection error: {e}")
            return False
    
    async def disconnect(self) -> bool:
        """Disconnect from MT5."""
        if not self.mt5 or not self.connected:
            return True
        
        try:
            self.mt5.shutdown()
            self.connected = False
            LOGGER.info("🔌 Disconnected from MT5")
            return True
        except Exception as e:
            LOGGER.error(f"Disconnect error: {e}")
            return False
    
    async def fetch_account_info(self) -> Optional[Dict[str, Any]]:
        """
        Fetch account information from MT5.
        
        Returns:
            Dictionary with account data or None if failed
        """
        if not self.connected or not self.mt5:
            return None
        
        try:
            account_info = self.mt5.account_info()
            
            if account_info is None:
                LOGGER.warning("Could not retrieve account info")
                return None
            
            self.account_data = {
                "login": account_info.login,
                "server": account_info.server,
                "balance": account_info.balance,
                "equity": account_info.equity,
                "margin": account_info.margin,
                "margin_free": account_info.margin_free,
                "margin_level": account_info.margin_level,
                "currency": account_info.currency,
                "company": account_info.company,
                "name": account_info.name,
                "profit": account_info.profit,
                "timestamp": datetime.now().isoformat()
            }
            
            LOGGER.info(f"📊 Account Info Updated")
            LOGGER.info(f"   Balance: {self.account_data['balance']} {self.account_data['currency']}")
            LOGGER.info(f"   Equity: {self.account_data['equity']}")
            LOGGER.info(f"   Margin Level: {self.account_data['margin_level']:.2f}%")
            
            return self.account_data
        
        except Exception as e:
            LOGGER.error(f"Error fetching account info: {e}")
            return None
    
    async def get_current_price(self, symbol: str) -> Optional[Dict[str, float]]:
        """
        Get current bid/ask price for a symbol.
        
        Args:
            symbol: Trading symbol (e.g., "EURUSD")
            
        Returns:
            Dict with bid, ask, last price or None
        """
        if not self.connected or not self.mt5:
            return None
        
        try:
            tick = self.mt5.symbol_info_tick(symbol)
            
            if tick is None:
                LOGGER.warning(f"Could not get price for {symbol}")
                return None
            
            return {
                "symbol": symbol,
                "bid": tick.bid,
                "ask": tick.ask,
                "last": tick.last,
                "volume": tick.volume,
                "time": datetime.fromtimestamp(tick.time).isoformat()
            }
        
        except Exception as e:
            LOGGER.error(f"Error getting price for {symbol}: {e}")
            return None
    
    async def get_all_prices(self, symbols: list) -> Dict[str, Dict]:
        """Get prices for multiple symbols."""
        prices = {}
        
        for symbol in symbols:
            price = await self.get_current_price(symbol)
            if price:
                prices[symbol] = price
        
        return prices
    
    async def get_positions(self) -> list:
        """Get all open positions."""
        if not self.connected or not self.mt5:
            return []
        
        try:
            positions = self.mt5.positions_get()
            
            if not positions:
                return []
            
            result = []
            for pos in positions:
                result.append({
                    "ticket": pos.ticket,
                    "symbol": pos.symbol,
                    "type": "BUY" if pos.type == 0 else "SELL",
                    "volume": pos.volume,
                    "entry_price": pos.price_open,
                    "current_price": pos.price_current,
                    "stop_loss": pos.sl,
                    "take_profit": pos.tp,
                    "profit": pos.profit,
                    "open_time": datetime.fromtimestamp(pos.time).isoformat()
                })
            
            return result
        
        except Exception as e:
            LOGGER.error(f"Error getting positions: {e}")
            return []
    
    async def is_connected(self) -> bool:
        """Check if still connected to MT5."""
        if not self.mt5:
            return False
        
        try:
            # Try to get account info as a connection test
            account = self.mt5.account_info()
            self.connected = account is not None
            return self.connected
        except:
            self.connected = False
            return False
    
    def get_account_data(self) -> Optional[Dict[str, Any]]:
        """Get cached account data."""
        return self.account_data
    
    def get_status(self) -> Dict[str, Any]:
        """Get service status."""
        return {
            "connected": self.connected,
            "login": self.login if self.connected else None,
            "server": self.server if self.connected else None,
            "account_data": self.account_data,
            "last_error": self.last_error
        }
