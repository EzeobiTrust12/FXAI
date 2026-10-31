"""Order Execution Engine - Phase 6: Order Execution."""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from .models import Order, OrderSide, OrderStatus, Database, PositionStatus
from .broker_interface import BrokerInterface
from .risk_engine import RiskEngine, RiskValidation

LOGGER = logging.getLogger(__name__)


class OrderExecutor:
    """Manages order placement and execution."""

    def __init__(self, broker: BrokerInterface, db: Database, risk_engine: RiskEngine):
        self.broker = broker
        self.db = db
        self.risk_engine = risk_engine
        self.order_cache = {}  # Track recent orders to prevent duplicates
        self.idempotency_key_map = {}  # Map idempotency keys to order IDs

    async def submit_order(self, symbol: str, side: OrderSide, units: int,
                          entry_price: Optional[float] = None,
                          stop_loss: Optional[float] = None,
                          take_profit: Optional[float] = None,
                          strategy_version: str = "",
                          ai_confidence: float = 0.0,
                          notes: str = "") -> Order:
        """Submit order through validation and execution pipeline."""
        
        # Generate unique order ID
        order_id = f"order_{uuid.uuid4().hex[:12]}"
        
        # Create order object
        order = Order(
            id=order_id,
            symbol=symbol,
            side=side,
            units=units,
            entry_price=entry_price,
            stop_loss=stop_loss,
            take_profit=take_profit,
            status=OrderStatus.PENDING,
            ai_confidence=ai_confidence,
            strategy_version=strategy_version,
            notes=notes
        )
        
        LOGGER.info(f"Order created: {order_id} {side.value} {units} {symbol}")
        
        # Save to database
        self.db.save_order(order)
        
        # Add to cache
        self.order_cache[order_id] = order
        
        return order

    async def execute_order(self, order: Order, 
                          risk_validation: Optional[RiskValidation] = None) -> Order:
        """Execute order on broker."""
        
        if not risk_validation or not risk_validation.passed:
            order.status = OrderStatus.REJECTED
            reason = risk_validation.reason if risk_validation else "Risk validation not provided"
            LOGGER.warning(f"Order {order.id} rejected: {reason}")
            self.db.save_order(order)
            return order
        
        try:
            # Check for duplicate order (idempotency)
            duplicate = self._check_duplicate_order(order)
            if duplicate:
                LOGGER.info(f"Duplicate order detected, returning existing order {duplicate.id}")
                return duplicate
            
            start_time = datetime.now(timezone.utc)
            
            # Execute on broker
            executed_order = await self.broker.place_order(order)
            
            end_time = datetime.now(timezone.utc)
            latency_ms = int((end_time - start_time).total_seconds() * 1000)
            
            executed_order.execution_latency_ms = latency_ms
            executed_order.status = OrderStatus.FILLED
            
            LOGGER.info(f"Order {order.id} executed on broker (latency: {latency_ms}ms)")
            
            # Save to database
            self.db.save_order(executed_order)
            
            # Store in cache
            self.order_cache[order.id] = executed_order
            
            return executed_order
            
        except Exception as e:
            LOGGER.error(f"Order execution failed: {e}")
            order.status = OrderStatus.REJECTED
            self.db.save_order(order)
            raise

    async def cancel_order(self, order_id: str) -> bool:
        """Cancel pending order."""
        order = self.order_cache.get(order_id)
        
        if not order:
            LOGGER.warning(f"Order {order_id} not found in cache")
            return False
        
        if order.status != OrderStatus.PENDING:
            LOGGER.warning(f"Cannot cancel order {order_id} with status {order.status}")
            return False
        
        try:
            success = await self.broker.cancel_order(order.broker_order_id or order_id)
            
            if success:
                order.status = OrderStatus.CANCELLED
                self.db.save_order(order)
                LOGGER.info(f"Order {order_id} cancelled")
            
            return success
        except Exception as e:
            LOGGER.error(f"Failed to cancel order {order_id}: {e}")
            return False

    async def modify_order(self, order_id: str, **kwargs) -> Order:
        """Modify order (e.g., SL/TP)."""
        order = self.order_cache.get(order_id)
        
        if not order:
            raise ValueError(f"Order {order_id} not found")
        
        try:
            modified_order = await self.broker.modify_order(
                order.broker_order_id or order_id,
                **kwargs
            )
            
            # Update local order object
            for key, value in kwargs.items():
                if hasattr(order, key):
                    setattr(order, key, value)
            
            self.db.save_order(order)
            LOGGER.info(f"Order {order_id} modified")
            
            return order
        except Exception as e:
            LOGGER.error(f"Failed to modify order {order_id}: {e}")
            raise

    def _check_duplicate_order(self, order: Order) -> Optional[Order]:
        """Check for duplicate order (prevent double-submission)."""
        for cached_id, cached_order in self.order_cache.items():
            # Check if order with same symbol, side, units was submitted recently
            if (cached_order.symbol == order.symbol and
                cached_order.side == order.side and
                cached_order.units == order.units and
                cached_order.status in (OrderStatus.PENDING, OrderStatus.FILLED)):
                
                # Check if within last 60 seconds
                age = (datetime.now(timezone.utc) - cached_order.created_at).total_seconds()
                if age < 60:
                    return cached_order
        
        return None

    async def reconcile_with_broker(self, account_id: str) -> None:
        """Reconcile pending orders with broker state."""
        LOGGER.info("Reconciling orders with broker...")
        
        # This would query broker for actual order state
        # For now, log the reconciliation
        pending_orders = [o for o in self.order_cache.values() 
                         if o.status in (OrderStatus.PENDING, OrderStatus.PARTIALLY_FILLED)]
        
        LOGGER.info(f"Found {len(pending_orders)} pending orders to reconcile")
        
        # TODO: Query broker API for actual status
        # If broker shows filled but we have pending, update our state
        # If broker shows nothing but we have pending, check if order is old and assume rejected

    async def cleanup_old_orders(self, max_age_hours: int = 24) -> None:
        """Clean up old cached orders."""
        now = datetime.now(timezone.utc)
        to_remove = []
        
        for order_id, order in self.order_cache.items():
            age = (now - order.created_at).total_seconds() / 3600
            if age > max_age_hours:
                to_remove.append(order_id)
        
        for order_id in to_remove:
            del self.order_cache[order_id]
        
        if to_remove:
            LOGGER.info(f"Cleaned up {len(to_remove)} old cached orders")

    def get_pending_orders(self) -> list[Order]:
        """Get all pending orders."""
        return [o for o in self.order_cache.values() 
               if o.status == OrderStatus.PENDING]

    def get_recent_orders(self, limit: int = 50) -> list[Order]:
        """Get recent orders."""
        orders = sorted(self.order_cache.values(), 
                       key=lambda o: o.created_at, reverse=True)
        return orders[:limit]
