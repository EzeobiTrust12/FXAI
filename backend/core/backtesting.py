"""Backtesting Engine - Phase 9: Backtesting."""
from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta
from typing import Optional
from decimal import Decimal

from .models import (
    Candle, Order, Position, Trade, PerformanceMetrics,
    OrderSide, PositionStatus, TradeResult, AIDecision
)

LOGGER = logging.getLogger(__name__)


class BacktestingEngine:
    """Engine for backtesting trading strategies."""

    def __init__(self):
        self.trades = []
        self.positions = {}
        self.account_balance = 10000.0
        self.starting_balance = 10000.0
        self.spread = 0.0002  # Typical spread
        self.commission_per_trade = 5.0

    async def backtest(self, symbol: str, candles: list[Candle],
                      strategy_fn, initial_balance: float = 10000.0) -> PerformanceMetrics:
        """Run backtest on historical candles."""
        
        self.starting_balance = initial_balance
        self.account_balance = initial_balance
        self.trades = []
        self.positions = {}
        
        LOGGER.info(f"Starting backtest for {symbol} with {len(candles)} candles")
        
        for i, candle in enumerate(candles):
            try:
                # Get previous candles for context
                lookback = candles[max(0, i-20):i+1]
                
                # Run strategy
                signal = await strategy_fn(symbol, lookback)
                
                # Process signal
                if signal:
                    await self._process_signal(symbol, candle, signal)
                
                # Check for stop loss / take profit hits
                await self._check_exits(candle)
            
            except Exception as e:
                LOGGER.error(f"Backtest iteration error at {candle.timestamp}: {e}")
        
        # Close remaining positions at end of backtest
        await self._close_all_positions(candles[-1] if candles else None)
        
        # Calculate metrics
        metrics = self._calculate_metrics()
        
        LOGGER.info(f"Backtest complete. Final balance: ${self.account_balance:.2f}")
        
        return metrics

    async def _process_signal(self, symbol: str, candle: Candle, signal: dict):
        """Process trading signal."""
        
        if signal.get("decision") == AIDecision.WAIT:
            return
        
        # Check if already have position
        if symbol in self.positions:
            return
        
        # Calculate position size
        stop_loss = signal.get("stop_loss")
        if not stop_loss:
            return
        
        sl_distance = abs(candle.close - stop_loss)
        position_size = int((self.account_balance * 0.01) / sl_distance)  # Risk 1% per trade
        
        if position_size <= 0:
            return
        
        # Check if we have enough balance
        margin_required = position_size * candle.close
        if margin_required > self.account_balance * 0.5:  # Max 50% margin usage
            return
        
        # Open position
        order_side = signal.get("decision")
        entry_price = candle.close + self.spread if order_side == AIDecision.SELL else candle.close - self.spread
        
        position = Position(
            id=f"{symbol}_{len(self.trades)}",
            symbol=symbol,
            side=OrderSide.BUY if order_side == AIDecision.BUY else OrderSide.SELL,
            units=position_size,
            entry_price=entry_price,
            stop_loss=stop_loss,
            take_profit=signal.get("take_profit"),
            opened_at=candle.timestamp
        )
        
        self.positions[symbol] = position
        
        # Deduct commission
        self.account_balance -= self.commission_per_trade
        
        LOGGER.debug(f"Position opened: {symbol} {order_side} {position_size} @ {entry_price:.5f}")

    async def _check_exits(self, candle: Candle):
        """Check for exits on stop loss or take profit."""
        
        closed = []
        
        for symbol, position in self.positions.items():
            if symbol != candle.symbol or position.status != PositionStatus.OPEN:
                continue
            
            # Check stop loss
            if position.side == OrderSide.BUY:
                if candle.low <= position.stop_loss:
                    await self._close_position(symbol, position.stop_loss, "STOP_LOSS")
                    closed.append(symbol)
                elif position.take_profit and candle.high >= position.take_profit:
                    await self._close_position(symbol, position.take_profit, "TAKE_PROFIT")
                    closed.append(symbol)
            else:  # SELL
                if candle.high >= position.stop_loss:
                    await self._close_position(symbol, position.stop_loss, "STOP_LOSS")
                    closed.append(symbol)
                elif position.take_profit and candle.low <= position.take_profit:
                    await self._close_position(symbol, position.take_profit, "TAKE_PROFIT")
                    closed.append(symbol)
        
        for symbol in closed:
            del self.positions[symbol]

    async def _close_position(self, symbol: str, exit_price: float, reason: str):
        """Close position and record trade."""
        
        position = self.positions.get(symbol)
        if not position:
            return
        
        pnl, pnl_pct = position.calculate_pnl(exit_price)
        
        # Apply spread
        if position.side == OrderSide.BUY:
            exit_price -= self.spread
        else:
            exit_price += self.spread
        
        # Recalculate PNL with spread
        pnl, pnl_pct = position.calculate_pnl(exit_price)
        
        # Update balance
        self.account_balance += pnl - self.commission_per_trade
        
        # Record trade
        trade = Trade(
            id=f"trade_{len(self.trades)}",
            order_id=f"order_{len(self.trades)}",
            position_id=position.id,
            symbol=symbol,
            side=position.side,
            units=position.units,
            entry_price=position.entry_price,
            exit_price=exit_price,
            stop_loss=position.stop_loss,
            take_profit=position.take_profit,
            profit_loss=pnl,
            profit_loss_pct=pnl_pct,
            result=TradeResult.WIN if pnl > 0 else (TradeResult.LOSS if pnl < 0 else TradeResult.BREAKEVEN),
            opened_at=position.opened_at,
            closed_at=datetime.now(timezone.utc),
            close_reason=reason,
            ai_confidence=0.75,
            ai_decision=AIDecision.BUY if position.side == OrderSide.BUY else AIDecision.SELL,
            strategy_version="backtest"
        )
        
        self.trades.append(trade)
        
        LOGGER.debug(f"Trade closed: {symbol} {reason} P&L: ${pnl:.2f}")

    async def _close_all_positions(self, final_candle: Optional[Candle]):
        """Close remaining positions at end of backtest."""
        if not final_candle:
            return
        
        for symbol in list(self.positions.keys()):
            await self._close_position(symbol, final_candle.close, "BACKTEST_END")

    def _calculate_metrics(self) -> PerformanceMetrics:
        """Calculate performance metrics from trades."""
        
        if not self.trades:
            return PerformanceMetrics()
        
        total_trades = len(self.trades)
        winning_trades = len([t for t in self.trades if t.result == TradeResult.WIN])
        losing_trades = len([t for t in self.trades if t.result == TradeResult.LOSS])
        
        win_rate = winning_trades / total_trades if total_trades > 0 else 0
        
        total_pnl = sum(t.profit_loss for t in self.trades)
        
        winning_pnls = [t.profit_loss for t in self.trades if t.result == TradeResult.WIN]
        losing_pnls = [t.profit_loss for t in self.trades if t.result == TradeResult.LOSS]
        
        avg_win = sum(winning_pnls) / len(winning_pnls) if winning_pnls else 0
        avg_loss = sum(losing_pnls) / len(losing_pnls) if losing_pnls else 0
        
        profit_factor = abs(sum(winning_pnls) / sum(losing_pnls)) if losing_pnls and sum(losing_pnls) != 0 else 0
        
        # Calculate max drawdown
        max_drawdown = self._calculate_max_drawdown()
        
        # Track consecutive losses
        max_consecutive_losses = 0
        current_consecutive = 0
        for trade in self.trades:
            if trade.result == TradeResult.LOSS:
                current_consecutive += 1
                max_consecutive_losses = max(max_consecutive_losses, current_consecutive)
            else:
                current_consecutive = 0
        
        # Calculate Sharpe ratio (simplified)
        returns = [t.profit_loss_pct for t in self.trades]
        sharpe = self._calculate_sharpe_ratio(returns) if returns else None
        
        return PerformanceMetrics(
            total_trades=total_trades,
            winning_trades=winning_trades,
            losing_trades=losing_trades,
            win_rate=win_rate,
            total_profit_loss=total_pnl,
            average_win=avg_win,
            average_loss=avg_loss,
            profit_factor=profit_factor,
            max_drawdown=max_drawdown,
            max_consecutive_losses=max_consecutive_losses,
            sharpe_ratio=sharpe
        )

    def _calculate_max_drawdown(self) -> float:
        """Calculate maximum drawdown."""
        if not self.trades:
            return 0
        
        balance = self.starting_balance
        peak = balance
        max_dd = 0
        
        for trade in self.trades:
            balance += trade.profit_loss
            if balance > peak:
                peak = balance
            dd = (peak - balance) / peak if peak > 0 else 0
            max_dd = max(max_dd, dd)
        
        return max_dd

    def _calculate_sharpe_ratio(self, returns: list[float], 
                               risk_free_rate: float = 0.02) -> Optional[float]:
        """Calculate Sharpe ratio."""
        if len(returns) < 2:
            return None
        
        avg_return = sum(returns) / len(returns)
        variance = sum((r - avg_return) ** 2 for r in returns) / len(returns)
        
        if variance == 0:
            return 0
        
        std_dev = variance ** 0.5
        sharpe = (avg_return - risk_free_rate) / std_dev if std_dev > 0 else 0
        
        return sharpe

    def get_trades(self) -> list[Trade]:
        """Get all trades from backtest."""
        return self.trades

    def get_metrics(self) -> PerformanceMetrics:
        """Get performance metrics."""
        return self._calculate_metrics()
