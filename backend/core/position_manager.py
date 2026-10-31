"""Position Manager - Phase 7: Position Management."""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from .models import (
    Position, Order, OrderSide, OrderStatus, PositionStatus,
    Database, TradeResult
)
from .broker_interface import BrokerInterface

LOGGER = logging.getLogger(__name__)


class PositionManager:
    """Manages open positions and position lifecycle."""

    def __init__(self, broker: BrokerInterface, db: Database):
        self.broker = broker
        self.db = db
        self.positions_cache = {}

    async def open_position(self, order: Order) -> Position:
        """Open a new position from a filled order."""
        
        position_id = f"pos_{uuid.uuid4().hex[:12]}"
        
        position = Position(
            id=position_id,
            symbol=order.symbol,
            side=order.side,
            units=order.units,
            entry_price=order.entry_price,
            stop_loss=order.stop_loss,
            take_profit=order.take_profit,
            status=PositionStatus.OPEN,
            opened_at=datetime.now(timezone.utc)
        )
        
        self.db.save_position(position)
        self.positions_cache[position_id] = position
        
        LOGGER.info(f"Position opened: {position_id} {order.side.value} {order.units} {order.symbol} @ {order.entry_price}")
        
        return position

    async def close_position(self, position_id: str, 
                            closing_price: float,
                            close_reason: str = "Manual") -> Position:
        """Close an open position."""
        
        position = self.positions_cache.get(position_id)
        if not position:
            position = self._load_position_from_db(position_id)
        
        if not position:
            raise ValueError(f"Position {position_id} not found")
        
        # Calculate P&L
        pnl, pnl_pct = position.calculate_pnl(closing_price)
        
        # Update position
        position.status = PositionStatus.CLOSED
        position.closed_at = datetime.now(timezone.utc)
        position.closing_price = closing_price
        position.profit_loss = pnl
        position.profit_loss_pct = pnl_pct
        position.close_reason = close_reason
        
        # Save to database
        self.db.save_position(position)
        
        LOGGER.info(
            f"Position closed: {position_id} {position.symbol} "
            f"P&L: ${pnl:.2f} ({pnl_pct:.2f}%) - {close_reason}"
        )
        
        return position

    async def update_position_price(self, position_id: str, current_price: float) -> None:
        """Update position current price and P&L."""
        position = self.positions_cache.get(position_id)
        if not position:
            return
        
        position.current_price = current_price
        pnl, pnl_pct = position.calculate_pnl(current_price)
        position.profit_loss = pnl
        position.profit_loss_pct = pnl_pct

    async def modify_position_sl_tp(self, position_id: str,
                                   stop_loss: Optional[float] = None,
                                   take_profit: Optional[float] = None) -> Position:
        """Modify stop loss and/or take profit."""
        
        position = self.positions_cache.get(position_id)
        if not position:
            raise ValueError(f"Position {position_id} not found")
        
        if stop_loss:
            position.stop_loss = stop_loss
        if take_profit:
            position.take_profit = take_profit
        
        self.db.save_position(position)
        
        LOGGER.info(f"Position {position_id} modified: SL={stop_loss}, TP={take_profit}")
        
        return position

    async def enable_trailing_stop(self, position_id: str, 
                                  distance: float) -> Position:
        """Enable trailing stop on position."""
        
        position = self.positions_cache.get(position_id)
        if not position:
            raise ValueError(f"Position {position_id} not found")
        
        position.trailing_stop_enabled = True
        position.trailing_stop_distance = distance
        
        self.db.save_position(position)
        
        LOGGER.info(f"Trailing stop enabled on {position_id}: {distance}")
        
        return position

    async def check_stop_loss_hit(self, position: Position, 
                                 current_price: float) -> bool:
        """Check if stop loss has been hit."""
        if not position.stop_loss:
            return False
        
        if position.side == OrderSide.BUY:
            return current_price <= position.stop_loss
        else:
            return current_price >= position.stop_loss

    async def check_take_profit_hit(self, position: Position,
                                   current_price: float) -> bool:
        """Check if take profit has been hit."""
        if not position.take_profit:
            return False
        
        if position.side == OrderSide.BUY:
            return current_price >= position.take_profit
        else:
            return current_price <= position.take_profit

    async def check_trailing_stop_hit(self, position: Position,
                                     current_price: float) -> bool:
        """Check if trailing stop has been triggered."""
        if not position.trailing_stop_enabled or not position.trailing_stop_distance:
            return False
        
        if not position.current_price:
            # First update
            return False
        
        prev_price = position.current_price
        
        if position.side == OrderSide.BUY:
            # For long, trigger if price drops X from high
            if prev_price > current_price:
                drop = prev_price - current_price
                if drop >= position.trailing_stop_distance:
                    return True
        else:
            # For short, trigger if price rises X from low
            if prev_price < current_price:
                rise = current_price - prev_price
                if rise >= position.trailing_stop_distance:
                    return True
        
        return False

    async def get_open_positions(self) -> list[Position]:
        """Get all open positions."""
        return [p for p in self.positions_cache.values() 
               if p.status == PositionStatus.OPEN]

    async def get_position(self, position_id: str) -> Optional[Position]:
        """Get position by ID."""
        return self.positions_cache.get(position_id)

    async def monitor_all_positions(self, current_prices: dict[str, float]) -> list[tuple[Position, str]]:
        """Monitor all positions and return any that need action.
        
        Returns list of (position, action_reason) tuples.
        """
        actions = []
        
        for position in await self.get_open_positions():
            current_price = current_prices.get(position.symbol)
            if not current_price:
                continue
            
            await self.update_position_price(position.id, current_price)
            
            # Check stop loss
            if await self.check_stop_loss_hit(position, current_price):
                actions.append((position, "STOP_LOSS_HIT"))
                continue
            
            # Check take profit
            if await self.check_take_profit_hit(position, current_price):
                actions.append((position, "TAKE_PROFIT_HIT"))
                continue
            
            # Check trailing stop
            if await self.check_trailing_stop_hit(position, current_price):
                actions.append((position, "TRAILING_STOP_HIT"))
        
        return actions

    async def close_all_positions(self, current_prices: dict[str, float],
                                 reason: str = "Manual close all") -> list[Position]:
        """Close all open positions."""
        closed = []
        
        for position in await self.get_open_positions():
            current_price = current_prices.get(position.symbol)
            if current_price:
                closed_pos = await self.close_position(position.id, current_price, reason)
                closed.append(closed_pos)
        
        LOGGER.info(f"Closed {len(closed)} positions")
        return closed

    def _load_position_from_db(self, position_id: str) -> Optional[Position]:
        """Load position from database."""
        # This would query the database
        # For now, return None
        return None

    def get_positions_by_symbol(self, symbol: str) -> list[Position]:
        """Get all open positions for a symbol."""
        return [p for p in self.positions_cache.values()
               if p.symbol == symbol and p.status == PositionStatus.OPEN]

    def get_total_exposure(self) -> dict[str, float]:
        """Get total exposure by currency pair."""
        exposure = {}
        for position in self.positions_cache.values():
            if position.status == PositionStatus.OPEN:
                symbol = position.symbol.split("_")[0]  # Get base currency
                if symbol not in exposure:
                    exposure[symbol] = 0
                exposure[symbol] += position.units
        return exposure

    def get_net_pnl(self) -> float:
        """Get total unrealized P&L from open positions."""
        return sum(p.profit_loss for p in self.positions_cache.values()
                  if p.profit_loss is not None)
