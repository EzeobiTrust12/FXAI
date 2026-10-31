"""Risk Management Engine - Phase 5: Risk Management Engine."""
from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta
from typing import Optional

from .models import (
    Order, Position, RiskValidation, Database, OrderSide, 
    PositionStatus, AIAnalysis
)

LOGGER = logging.getLogger(__name__)


class RiskConfig:
    """Risk management configuration."""

    def __init__(self):
        self.risk_per_trade: float = 0.01  # 1% per trade
        self.max_daily_loss: float = 0.02  # 2% per day
        self.max_open_positions: int = 3
        self.max_simultaneous_positions: int = 5
        self.max_exposure_per_currency: float = 0.10  # 10%
        self.max_position_size: int = 1000000  # units
        self.max_drawdown: float = 0.15  # 15%
        self.min_account_balance: float = 1000
        self.min_margin_level: float = 0.50  # 50%
        self.max_spread: float = 0.002  # 2 pips for major pairs
        self.emergency_shutdown_loss: float = 0.20  # 20% loss triggers shutdown
        self.trading_hours: Optional[tuple[int, int]] = None  # (start_hour, end_hour) UTC
        self.allow_news_trading: bool = False
        self.max_consecutive_losses: int = 5


class RiskEngine:
    """Risk management validation and enforcement."""

    def __init__(self, db: Database, config: Optional[RiskConfig] = None):
        self.db = db
        self.config = config or RiskConfig()
        self.daily_pnl = 0.0
        self.consecutive_losses = 0

    async def validate_order(self, order: Order, account_balance: float,
                           current_positions: list[Position],
                           current_price: float) -> RiskValidation:
        """Validate order against all risk rules."""
        blocked_rules = []
        
        # Check 1: Daily loss limit
        if self.daily_pnl + self._estimate_max_loss(order, current_price) < -account_balance * self.config.max_daily_loss:
            blocked_rules.append("Daily loss limit exceeded")
        
        # Check 2: Maximum open positions
        open_count = len([p for p in current_positions if p.status == PositionStatus.OPEN])
        if open_count >= self.config.max_open_positions:
            blocked_rules.append(f"Maximum open positions reached ({self.config.max_open_positions})")
        
        # Check 3: Maximum position size
        if order.units > self.config.max_position_size:
            blocked_rules.append(f"Position exceeds maximum size ({self.config.max_position_size})")
        
        # Check 4: Minimum account balance
        if account_balance < self.config.min_account_balance:
            blocked_rules.append(f"Account balance below minimum (${self.config.min_account_balance})")
        
        # Check 5: Stop loss validation
        if not order.stop_loss:
            blocked_rules.append("Stop loss required")
        elif order.side == OrderSide.BUY and order.stop_loss >= order.entry_price or \
             order.side == OrderSide.SELL and order.stop_loss <= order.entry_price:
            blocked_rules.append("Stop loss incorrectly placed")
        
        # Check 6: Duplicate position (same symbol)
        existing = [p for p in current_positions 
                   if p.symbol == order.symbol and p.status == PositionStatus.OPEN]
        if existing:
            blocked_rules.append(f"Position already exists for {order.symbol}")
        
        # Check 7: Consecutive losses
        if self.consecutive_losses >= self.config.max_consecutive_losses:
            blocked_rules.append(f"Max consecutive losses reached ({self.config.max_consecutive_losses})")
        
        # Check 8: Trading hours (if configured)
        if self.config.trading_hours:
            current_hour = datetime.now(timezone.utc).hour
            start, end = self.config.trading_hours
            if not (start <= current_hour < end):
                blocked_rules.append(f"Outside trading hours ({start}:00-{end}:00 UTC)")
        
        passed = len(blocked_rules) == 0
        
        return RiskValidation(
            passed=passed,
            reason=blocked_rules[0] if blocked_rules else None,
            blocked_rules=blocked_rules,
            available_units=max(0, self.config.max_position_size - order.units),
            daily_risk_used=abs(self.daily_pnl) / account_balance if account_balance > 0 else 0,
            daily_risk_limit=self.config.max_daily_loss
        )

    async def check_emergency_shutdown(self, account_balance: float, 
                                      initial_balance: float) -> bool:
        """Check if emergency shutdown should be triggered."""
        loss_pct = (account_balance - initial_balance) / initial_balance if initial_balance > 0 else 0
        
        if loss_pct < -self.config.emergency_shutdown_loss:
            LOGGER.warning(f"EMERGENCY SHUTDOWN: Loss {loss_pct:.2%} exceeds limit")
            return True
        
        return False

    async def check_margin_call(self, account_balance: float, 
                               margin_used: float) -> bool:
        """Check if margin call conditions are met."""
        if account_balance <= 0:
            return True
        
        margin_level = (account_balance / (margin_used or 1)) * 100 if margin_used else 100
        return margin_level < self.config.min_margin_level * 100

    async def update_daily_pnl(self, trades_today: list):
        """Update daily P&L from closed trades."""
        self.daily_pnl = sum(t.profit_loss for t in trades_today)
        
        # Update consecutive losses
        losses = [t for t in trades_today if t.profit_loss < 0]
        if losses and len(losses) == len(trades_today):
            self.consecutive_losses += 1
        else:
            self.consecutive_losses = 0

    def reset_daily_counters(self):
        """Reset daily risk counters."""
        self.daily_pnl = 0.0
        self.consecutive_losses = 0

    def _estimate_max_loss(self, order: Order, current_price: float) -> float:
        """Estimate maximum possible loss for an order."""
        if not order.stop_loss:
            return -abs(current_price * order.units) * 0.05  # Assume 5% max loss
        
        loss_per_unit = abs(current_price - order.stop_loss)
        return -loss_per_unit * order.units

    def calculate_position_size(self, account_balance: float, 
                               stop_loss_distance: float,
                               risk_percentage: Optional[float] = None) -> int:
        """Calculate position size based on risk management."""
        risk_pct = risk_percentage or self.config.risk_per_trade
        
        if stop_loss_distance <= 0 or account_balance <= 0:
            return 0
        
        # Risk amount = account_balance * risk_percentage
        risk_amount = account_balance * risk_pct
        
        # Position size = risk_amount / stop_loss_distance
        units = int(risk_amount / stop_loss_distance)
        
        # Ensure within limits
        units = min(units, self.config.max_position_size)
        
        return max(1, units)

    def validate_stop_loss(self, order: Order, min_distance_pips: float = 10) -> bool:
        """Validate stop loss placement."""
        if not order.stop_loss or not order.entry_price:
            return False
        
        distance = abs(order.entry_price - order.stop_loss)
        return distance >= min_distance_pips / 10000  # Convert pips to decimal

    def validate_take_profit(self, order: Order) -> bool:
        """Validate take profit placement."""
        if not order.take_profit or not order.entry_price:
            return True  # TP is optional
        
        if order.side == OrderSide.BUY:
            return order.take_profit > order.entry_price
        else:
            return order.take_profit < order.entry_price

    async def monitor_position_health(self, position: Position, 
                                     current_price: float) -> Optional[str]:
        """Monitor position and suggest closing if necessary."""
        pnl, pnl_pct = position.calculate_pnl(current_price)
        
        # Check if position is too far in loss
        if pnl_pct < -2.0:  # More than 2% loss
            return "POSITION_EXCEEDS_LOSS_THRESHOLD"
        
        # Check if stop loss is too close to current price
        if position.stop_loss and position.side == OrderSide.BUY:
            distance = current_price - position.stop_loss
            if distance < 0.0005:  # Less than 5 pips
                return "STOP_LOSS_TOO_CLOSE"
        elif position.stop_loss and position.side == OrderSide.SELL:
            distance = position.stop_loss - current_price
            if distance < 0.0005:
                return "STOP_LOSS_TOO_CLOSE"
        
        return None

    def suggest_stop_loss(self, entry_price: float, side: OrderSide,
                        atr: Optional[float] = None) -> float:
        """Suggest stop loss level based on ATR or fixed distance."""
        if atr:
            if side == OrderSide.BUY:
                return entry_price - (atr * 2)
            else:
                return entry_price + (atr * 2)
        else:
            # Default: 2% from entry
            distance = entry_price * 0.02
            if side == OrderSide.BUY:
                return entry_price - distance
            else:
                return entry_price + distance

    def suggest_take_profit(self, entry_price: float, side: OrderSide,
                          stop_loss: float, risk_reward: float = 2.0) -> float:
        """Suggest take profit level based on risk-reward ratio."""
        sl_distance = abs(entry_price - stop_loss)
        tp_distance = sl_distance * risk_reward
        
        if side == OrderSide.BUY:
            return entry_price + tp_distance
        else:
            return entry_price - tp_distance

    def log_risk_event(self, event_type: str, severity: str, 
                      description: str, action_taken: str):
        """Log risk management event."""
        LOGGER.warning(f"[{severity}] {event_type}: {description} -> {action_taken}")
        try:
            with __import__('sqlite3').connect(self.db.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO risk_events (timestamp, event_type, severity, description, action_taken)
                    VALUES (?, ?, ?, ?, ?)
                """, (datetime.now(timezone.utc).isoformat(), event_type, severity, description, action_taken))
                conn.commit()
        except Exception as e:
            LOGGER.error(f"Failed to log risk event: {e}")
