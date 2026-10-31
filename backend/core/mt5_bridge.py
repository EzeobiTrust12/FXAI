"""MT5 Bridge - Connection to MetaTrader 5 Terminal"""
from __future__ import annotations

import logging
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
from dataclasses import dataclass

LOGGER = logging.getLogger(__name__)


@dataclass
class MT5Account:
    """MT5 Account information."""
    login: int
    server: str
    balance: float
    equity: float
    margin_used: float
    margin_available: float
    margin_level: float
    open_positions: int


@dataclass
class MT5Order:
    """MT5 Order/Position."""
    ticket: int
    symbol: str
    type: str  # "BUY" or "SELL"
    volume: float
    entry_price: float
    current_price: float
    stop_loss: float
    take_profit: float
    open_time: datetime
    profit: float


class MT5Bridge:
    """Bridge to MetaTrader 5 terminal on local machine."""
    
    def __init__(self, login: str, password: str, server: str):
        """Initialize MT5 bridge.
        
        Args:
            login: MT5 account login
            password: MT5 account password
            server: MT5 server (e.g., "MetaQuotes-Demo")
        """
        self.login = login
        self.password = password
        self.server = server
        self.connected = False
        self.mt5 = None
        
        # Try to import MetaTrader5
        try:
            import MetaTrader5 as mt5
            self.mt5 = mt5
            LOGGER.info("MetaTrader5 library available")
        except ImportError:
            LOGGER.warning("MetaTrader5 library not installed. Install with: pip install MetaTrader5")
    
    async def connect(self) -> bool:
        """Connect to MT5 terminal.
        
        Returns:
            True if connected successfully
        """
        if not self.mt5:
            LOGGER.error("MetaTrader5 library not available")
            return False
        
        try:
            # Initialize MT5 connection
            if not self.mt5.initialize():
                LOGGER.error(f"MT5 initialization failed: {self.mt5.last_error()}")
                return False
            
            # Login
            if not self.mt5.login(int(self.login), self.password, self.server):
                LOGGER.error(f"MT5 login failed: {self.mt5.last_error()}")
                return False
            
            LOGGER.info(f"Connected to MT5 - Login: {self.login}, Server: {self.server}")
            self.connected = True
            return True
            
        except Exception as e:
            LOGGER.error(f"MT5 connection error: {e}")
            return False
    
    async def disconnect(self) -> bool:
        """Disconnect from MT5."""
        if not self.mt5 or not self.connected:
            return True
        
        try:
            self.mt5.shutdown()
            self.connected = False
            LOGGER.info("Disconnected from MT5")
            return True
        except Exception as e:
            LOGGER.error(f"MT5 disconnect error: {e}")
            return False
    
    async def get_account_info(self) -> Optional[MT5Account]:
        """Get account information from MT5."""
        if not self.connected or not self.mt5:
            return None
        
        try:
            account_info = self.mt5.account_info()
            
            if account_info is None:
                LOGGER.error("Failed to get account info")
                return None
            
            return MT5Account(
                login=account_info.login,
                server=account_info.server,
                balance=account_info.balance,
                equity=account_info.equity,
                margin_used=account_info.margin,
                margin_available=account_info.margin_free,
                margin_level=account_info.margin_level,
                open_positions=len(self._get_positions())
            )
        except Exception as e:
            LOGGER.error(f"Failed to get account info: {e}")
            return None
    
    async def get_open_positions(self) -> List[MT5Order]:
        """Get all open positions."""
        if not self.connected or not self.mt5:
            return []
        
        try:
            positions = self._get_positions()
            orders = []
            
            for pos in positions:
                orders.append(MT5Order(
                    ticket=pos.ticket,
                    symbol=pos.symbol,
                    type="BUY" if pos.type == self.mt5.ORDER_TYPE_BUY else "SELL",
                    volume=pos.volume,
                    entry_price=pos.price_open,
                    current_price=pos.price_current,
                    stop_loss=pos.sl,
                    take_profit=pos.tp,
                    open_time=datetime.fromtimestamp(pos.time),
                    profit=pos.profit
                ))
            
            return orders
        except Exception as e:
            LOGGER.error(f"Failed to get positions: {e}")
            return []
    
    def _get_positions(self) -> tuple:
        """Helper to get positions from MT5."""
        if not self.mt5:
            return ()
        
        try:
            return self.mt5.positions_get()
        except:
            return ()
    
    async def get_market_price(self, symbol: str) -> Optional[Dict[str, float]]:
        """Get current bid/ask for a symbol.
        
        Args:
            symbol: Trading symbol (e.g., "EURUSD")
            
        Returns:
            {"bid": 1.0850, "ask": 1.0852}
        """
        if not self.connected or not self.mt5:
            return None
        
        try:
            tick = self.mt5.symbol_info_tick(symbol)
            
            if tick is None:
                LOGGER.warning(f"Could not get price for {symbol}")
                return None
            
            return {
                "bid": tick.bid,
                "ask": tick.ask,
                "last": tick.last,
                "volume": tick.volume,
                "time": datetime.fromtimestamp(tick.time)
            }
        except Exception as e:
            LOGGER.error(f"Failed to get price for {symbol}: {e}")
            return None
    
    async def get_candles(self, symbol: str, timeframe: str, count: int = 100) -> Optional[List[Dict]]:
        """Get historical candles.
        
        Args:
            symbol: Trading symbol
            timeframe: "M1", "M5", "M15", "H1", "D1", etc.
            count: Number of candles to retrieve
            
        Returns:
            List of candle data
        """
        if not self.connected or not self.mt5:
            return None
        
        try:
            # Convert timeframe string to MT5 constant
            tf_map = {
                "M1": self.mt5.TIMEFRAME_M1,
                "M5": self.mt5.TIMEFRAME_M5,
                "M15": self.mt5.TIMEFRAME_M15,
                "M30": self.mt5.TIMEFRAME_M30,
                "H1": self.mt5.TIMEFRAME_H1,
                "H4": self.mt5.TIMEFRAME_H4,
                "D1": self.mt5.TIMEFRAME_D1,
                "W1": self.mt5.TIMEFRAME_W1,
            }
            
            tf = tf_map.get(timeframe.upper())
            if not tf:
                LOGGER.error(f"Unknown timeframe: {timeframe}")
                return None
            
            candles = self.mt5.copy_rates_from_pos(symbol, tf, 0, count)
            
            if candles is None:
                LOGGER.warning(f"Failed to get candles for {symbol}")
                return None
            
            result = []
            for candle in candles:
                result.append({
                    "time": datetime.fromtimestamp(candle[0]),
                    "open": candle[1],
                    "high": candle[2],
                    "low": candle[3],
                    "close": candle[4],
                    "volume": candle[5]
                })
            
            return result
        except Exception as e:
            LOGGER.error(f"Failed to get candles: {e}")
            return None
    
    async def send_order(self, symbol: str, action: str, volume: float,
                        entry_price: Optional[float] = None,
                        stop_loss: Optional[float] = None,
                        take_profit: Optional[float] = None,
                        comment: str = "") -> Optional[int]:
        """Send order to MT5.
        
        Args:
            symbol: Trading symbol
            action: "BUY" or "SELL"
            volume: Order volume in lots
            entry_price: Entry price (None = market)
            stop_loss: Stop loss price
            take_profit: Take profit price
            comment: Order comment
            
        Returns:
            Order ticket on success, None on failure
        """
        if not self.connected or not self.mt5:
            LOGGER.error("Not connected to MT5")
            return None
        
        try:
            # Prepare order
            order_type = self.mt5.ORDER_TYPE_BUY if action == "BUY" else self.mt5.ORDER_TYPE_SELL
            
            request = {
                "action": self.mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
                "volume": volume,
                "type": order_type,
                "price": entry_price,
                "sl": stop_loss,
                "tp": take_profit,
                "comment": comment,
                "type_time": self.mt5.ORDER_TIME_GTC,
                "type_filling": self.mt5.ORDER_FILLING_IOC,
            }
            
            # Send order
            result = self.mt5.order_send(request)
            
            if result.retcode != self.mt5.TRADE_RETCODE_DONE:
                LOGGER.error(f"Order failed: {result.comment}")
                return None
            
            LOGGER.info(f"Order sent: {action} {volume} {symbol} @ {entry_price}")
            return result.order
            
        except Exception as e:
            LOGGER.error(f"Failed to send order: {e}")
            return None
    
    async def close_position(self, ticket: int) -> bool:
        """Close an open position.
        
        Args:
            ticket: Position ticket
            
        Returns:
            True if closed successfully
        """
        if not self.connected or not self.mt5:
            return False
        
        try:
            # Get position details
            position = self.mt5.positions_get(ticket=ticket)
            
            if not position:
                LOGGER.warning(f"Position {ticket} not found")
                return False
            
            position = position[0]
            
            # Create close request
            close_type = self.mt5.ORDER_TYPE_SELL if position.type == self.mt5.ORDER_TYPE_BUY else self.mt5.ORDER_TYPE_BUY
            
            request = {
                "action": self.mt5.TRADE_ACTION_DEAL,
                "symbol": position.symbol,
                "volume": position.volume,
                "type": close_type,
                "position": ticket,
                "comment": f"Close position {ticket}",
                "type_time": self.mt5.ORDER_TIME_GTC,
                "type_filling": self.mt5.ORDER_FILLING_IOC,
            }
            
            result = self.mt5.order_send(request)
            
            if result.retcode != self.mt5.TRADE_RETCODE_DONE:
                LOGGER.error(f"Close failed: {result.comment}")
                return False
            
            LOGGER.info(f"Position {ticket} closed")
            return True
            
        except Exception as e:
            LOGGER.error(f"Failed to close position: {e}")
            return False
