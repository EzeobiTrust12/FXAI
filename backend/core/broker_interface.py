"""Broker API abstraction layer - Phase 1: Broker API Connection."""
from __future__ import annotations

import asyncio
import json
import logging
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Optional, Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .models import Price, Order, Position, Account, OrderSide, OrderStatus, PositionStatus

LOGGER = logging.getLogger(__name__)


class BrokerException(Exception):
    """Base broker-related exception."""
    pass


class BrokerAPIError(BrokerException):
    """Broker API error."""
    pass


class BrokerConnectionError(BrokerException):
    """Broker connection error."""
    pass


class BrokerInterface(ABC):
    """Abstract broker interface for pluggable broker implementations."""

    @abstractmethod
    async def authenticate(self) -> bool:
        """Authenticate with broker. Returns True if successful."""
        pass

    @abstractmethod
    async def get_account(self) -> Account:
        """Get current account information."""
        pass

    @abstractmethod
    async def get_price(self, symbol: str) -> Price:
        """Get current market price for symbol."""
        pass

    @abstractmethod
    async def get_positions(self) -> list[Position]:
        """Get all open positions."""
        pass

    @abstractmethod
    async def place_order(self, order: Order) -> Order:
        """Place a new order. Returns updated order with broker_order_id."""
        pass

    @abstractmethod
    async def modify_order(self, order_id: str, **kwargs) -> Order:
        """Modify an existing order."""
        pass

    @abstractmethod
    async def close_position(self, position_id: str, units: Optional[int] = None) -> Order:
        """Close a position or reduce units."""
        pass

    @abstractmethod
    async def cancel_order(self, order_id: str) -> bool:
        """Cancel an order. Returns True if successful."""
        pass

    @abstractmethod
    async def get_candles(self, symbol: str, timeframe: str, count: int = 100) -> list[dict]:
        """Get historical candle data."""
        pass


class OandaBroker(BrokerInterface):
    """OANDA forex broker API implementation."""

    def __init__(self, account_id: str, api_token: str, environment: str = "practice"):
        """
        Initialize OANDA broker connection.
        
        Args:
            account_id: OANDA account ID
            api_token: OANDA API token
            environment: 'practice' or 'live'
        """
        self.account_id = account_id
        self.api_token = api_token
        self.environment = environment.lower()
        
        if self.environment not in ("practice", "live"):
            raise ValueError(f"Invalid environment: {environment}. Must be 'practice' or 'live'")
        
        self.base_url = self._get_base_url()
        self.headers = {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json",
            "AcceptDatetimeFormat": "UNIX"
        }
        self._authenticated = False

    def _get_base_url(self) -> str:
        """Get OANDA API base URL."""
        if self.environment == "practice":
            return "https://api-fxpractice.oanda.com/v3"
        else:
            return "https://api-fxtrade.oanda.com/v3"

    def _make_request(self, method: str, endpoint: str, data: Optional[dict] = None) -> dict:
        """Make HTTP request to OANDA API."""
        url = f"{self.base_url}/{endpoint}"
        
        try:
            if data:
                data = json.dumps(data).encode("utf-8")
            
            req = Request(url, data=data, headers=self.headers, method=method)
            
            with urlopen(req, timeout=10) as response:
                response_data = json.loads(response.read().decode("utf-8"))
                return response_data
                
        except HTTPError as e:
            error_body = e.read().decode("utf-8")
            LOGGER.error(f"OANDA API error: {e.code} - {error_body}")
            raise BrokerAPIError(f"OANDA API error: {e.code}")
        except URLError as e:
            LOGGER.error(f"Connection error to OANDA: {e}")
            raise BrokerConnectionError(f"Failed to connect to OANDA: {e}")
        except json.JSONDecodeError as e:
            LOGGER.error(f"Invalid JSON response from OANDA: {e}")
            raise BrokerAPIError("Invalid response from OANDA")

    async def authenticate(self) -> bool:
        """Verify connection to OANDA."""
        try:
            response = self._make_request("GET", f"accounts/{self.account_id}")
            if "account" in response:
                self._authenticated = True
                LOGGER.info(f"Authenticated with OANDA account {self.account_id}")
                return True
            return False
        except BrokerException as e:
            LOGGER.error(f"Authentication failed: {e}")
            return False

    async def get_account(self) -> Account:
        """Get OANDA account information."""
        response = self._make_request("GET", f"accounts/{self.account_id}")
        
        if "account" not in response:
            raise BrokerAPIError("Invalid account response from OANDA")
        
        acc = response["account"]
        
        return Account(
            account_id=acc["id"],
            balance=float(acc.get("balance", 0)),
            equity=float(acc.get("balance", 0)),  # OANDA balance is equity
            margin_used=float(acc.get("marginUsed", 0)),
            margin_available=float(acc.get("marginAvailable", 0)),
            margin_level=float(acc.get("marginRate", 0)),
            open_positions=len(acc.get("openPositionCount", []))
        )

    async def get_price(self, symbol: str) -> Price:
        """Get current price from OANDA."""
        response = self._make_request("GET", f"accounts/{self.account_id}/pricing", 
                                     f"?instruments={symbol}")
        
        if "prices" not in response or not response["prices"]:
            raise BrokerAPIError(f"No price data for {symbol}")
        
        price_data = response["prices"][0]
        
        bid = float(price_data["bids"][0]["price"]) if price_data.get("bids") else None
        ask = float(price_data["asks"][0]["price"]) if price_data.get("asks") else None
        
        if bid is None or ask is None:
            raise BrokerAPIError(f"Invalid price data for {symbol}")
        
        return Price(bid=bid, ask=ask)

    async def get_positions(self) -> list[Position]:
        """Get open positions from OANDA."""
        response = self._make_request("GET", f"accounts/{self.account_id}/openPositions")
        
        positions = []
        for pos_data in response.get("positions", []):
            # OANDA returns long and short positions separately
            for side_key in ["long", "short"]:
                side_data = pos_data.get(side_key, {})
                if not side_data.get("units"):
                    continue
                
                side = OrderSide.BUY if side_key == "long" else OrderSide.SELL
                
                position = Position(
                    id=f"{self.account_id}_{pos_data['instrument']}_{side_key}",
                    symbol=pos_data["instrument"],
                    side=side,
                    units=abs(int(side_data.get("units", 0))),
                    entry_price=float(side_data.get("averagePrice", 0)),
                    status=PositionStatus.OPEN if side_data.get("units") else PositionStatus.CLOSED
                )
                positions.append(position)
        
        return positions

    async def place_order(self, order: Order) -> Order:
        """Place order on OANDA."""
        order_spec = {
            "order": {
                "instrument": order.symbol,
                "units": order.units if order.side == OrderSide.BUY else -order.units,
                "type": "MARKET",
                "priceBound": order.entry_price if order.entry_price else None,
            }
        }
        
        # Add take profit and stop loss if specified
        if order.take_profit:
            order_spec["order"]["takeProfitOnFill"] = {
                "price": str(order.take_profit)
            }
        
        if order.stop_loss:
            order_spec["order"]["stopLossOnFill"] = {
                "price": str(order.stop_loss)
            }
        
        response = self._make_request("POST", f"accounts/{self.account_id}/orders", order_spec)
        
        if "orderFillTransaction" in response:
            txn = response["orderFillTransaction"]
            order.broker_order_id = txn.get("id")
            order.status = OrderStatus.FILLED
            order.entry_price = float(txn.get("price", order.entry_price))
            LOGGER.info(f"Order placed on OANDA: {order.broker_order_id}")
            return order
        
        raise BrokerAPIError("Failed to place order on OANDA")

    async def modify_order(self, order_id: str, **kwargs) -> Order:
        """Modify order on OANDA."""
        update_spec = {"order": {}}
        
        if "stop_loss" in kwargs:
            update_spec["order"]["stopLossOnFill"] = {
                "price": str(kwargs["stop_loss"])
            }
        
        if "take_profit" in kwargs:
            update_spec["order"]["takeProfitOnFill"] = {
                "price": str(kwargs["take_profit"])
            }
        
        response = self._make_request("PUT", 
                                     f"accounts/{self.account_id}/orders/{order_id}",
                                     update_spec)
        
        if "orderUpdateTransaction" in response:
            LOGGER.info(f"Order modified on OANDA: {order_id}")
            return Order(id=order_id)  # Return minimal order object
        
        raise BrokerAPIError("Failed to modify order on OANDA")

    async def close_position(self, position_id: str, units: Optional[int] = None) -> Order:
        """Close position on OANDA."""
        # Extract symbol from position_id format: account_SYMBOL_side
        parts = position_id.split("_")
        if len(parts) < 2:
            raise BrokerAPIError(f"Invalid position ID: {position_id}")
        
        symbol = "_".join(parts[1:-1])
        
        # Get current position to determine units
        positions = await self.get_positions()
        current_pos = next((p for p in positions if p.id == position_id), None)
        
        if not current_pos:
            raise BrokerAPIError(f"Position not found: {position_id}")
        
        close_units = units or current_pos.units
        close_side = OrderSide.SELL if current_pos.side == OrderSide.BUY else OrderSide.BUY
        
        close_order = Order(
            id=f"close_{position_id}",
            symbol=symbol,
            side=close_side,
            units=close_units
        )
        
        return await self.place_order(close_order)

    async def cancel_order(self, order_id: str) -> bool:
        """Cancel order on OANDA."""
        try:
            response = self._make_request("PUT", 
                                         f"accounts/{self.account_id}/orders/{order_id}/cancel")
            
            if "orderCancelTransaction" in response:
                LOGGER.info(f"Order cancelled on OANDA: {order_id}")
                return True
            return False
        except BrokerException:
            return False

    async def get_candles(self, symbol: str, timeframe: str, count: int = 100) -> list[dict]:
        """Get historical candles from OANDA."""
        # Map timeframes to OANDA format
        tf_map = {
            "1M": "M1", "5M": "M5", "15M": "M15", "30M": "M30",
            "1H": "H1", "4H": "H4", "1D": "D"
        }
        
        oanda_tf = tf_map.get(timeframe, timeframe)
        
        response = self._make_request("GET", 
                                     f"instruments/{symbol}/candles",
                                     f"?granularity={oanda_tf}&count={count}")
        
        candles = []
        for candle in response.get("candles", []):
            candles.append({
                "timestamp": candle.get("time"),
                "open": float(candle.get("mid", {}).get("o", 0)),
                "high": float(candle.get("mid", {}).get("h", 0)),
                "low": float(candle.get("mid", {}).get("l", 0)),
                "close": float(candle.get("mid", {}).get("c", 0)),
                "volume": int(candle.get("volume", 0))
            })
        
        return candles
