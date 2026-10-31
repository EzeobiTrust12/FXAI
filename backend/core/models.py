"""Core data models for FXPitcher."""
from __future__ import annotations

import sqlite3
import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional, Any
from decimal import Decimal


class OrderSide(str, Enum):
    """Trading order sides."""
    BUY = "BUY"
    SELL = "SELL"


class OrderStatus(str, Enum):
    """Order lifecycle states."""
    PENDING = "PENDING"
    FILLED = "FILLED"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"


class PositionStatus(str, Enum):
    """Position states."""
    OPEN = "OPEN"
    CLOSING = "CLOSING"
    CLOSED = "CLOSED"


class TradeResult(str, Enum):
    """Trade outcome."""
    WIN = "WIN"
    LOSS = "LOSS"
    BREAKEVEN = "BREAKEVEN"


class AIDecision(str, Enum):
    """AI trading decisions."""
    BUY = "BUY"
    SELL = "SELL"
    WAIT = "WAIT"


class RiskLevel(str, Enum):
    """Risk classification."""
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class MarketRegime(str, Enum):
    """Market conditions."""
    TRENDING = "TRENDING"
    RANGE_BOUND = "RANGE_BOUND"
    CHOPPY = "CHOPPY"
    LOW_VOLATILITY = "LOW_VOLATILITY"
    HIGH_VOLATILITY = "HIGH_VOLATILITY"


@dataclass
class Price:
    """Market price data."""
    bid: float
    ask: float
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    spread: float = field(init=False)

    def __post_init__(self):
        self.spread = abs(self.ask - self.bid)


@dataclass
class Candle:
    """OHLC candle data."""
    timestamp: datetime
    timeframe: str  # "5M", "15M", "1H", "4H", "1D"
    symbol: str
    open: float
    high: float
    low: float
    close: float
    volume: int = 0
    bid_open: Optional[float] = None
    bid_high: Optional[float] = None
    bid_low: Optional[float] = None
    bid_close: Optional[float] = None


@dataclass
class AIAnalysis:
    """AI market analysis output."""
    symbol: str
    timeframe: str
    decision: AIDecision
    confidence: float  # 0.0-1.0
    market_regime: MarketRegime
    entry_reason: list[str] = field(default_factory=list)
    risk_level: RiskLevel = RiskLevel.MEDIUM
    recommended_stop_loss: Optional[float] = None
    recommended_take_profit: Optional[float] = None
    additional_notes: str = ""
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class RiskValidation:
    """Risk management validation result."""
    passed: bool
    reason: Optional[str] = None
    blocked_rules: list[str] = field(default_factory=list)
    available_units: int = 0
    daily_risk_used: float = 0.0
    daily_risk_limit: float = 0.0


@dataclass
class Order:
    """Trading order."""
    id: str
    symbol: str
    side: OrderSide
    units: int
    entry_price: Optional[float] = None
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    status: OrderStatus = OrderStatus.PENDING
    broker_order_id: Optional[str] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    filled_at: Optional[datetime] = None
    execution_latency_ms: int = 0
    ai_confidence: float = 0.0
    strategy_version: str = ""
    notes: str = ""


@dataclass
class Position:
    """Open trading position."""
    id: str
    symbol: str
    side: OrderSide
    units: int
    entry_price: float
    current_price: Optional[float] = None
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    status: PositionStatus = PositionStatus.OPEN
    opened_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    closed_at: Optional[datetime] = None
    close_reason: Optional[str] = None
    closing_price: Optional[float] = None
    profit_loss: Optional[float] = None
    profit_loss_pct: Optional[float] = None
    trailing_stop_enabled: bool = False
    trailing_stop_distance: Optional[float] = None

    def calculate_pnl(self, current_price: float) -> tuple[float, float]:
        """Calculate P&L in units and percentage."""
        if self.side == OrderSide.BUY:
            pnl_units = (current_price - self.entry_price) * self.units
        else:
            pnl_units = (self.entry_price - current_price) * self.units
        
        pnl_pct = ((current_price - self.entry_price) / self.entry_price) * 100 if self.entry_price else 0
        return pnl_units, pnl_pct


@dataclass
class Trade:
    """Completed trade record."""
    id: str
    order_id: str
    position_id: str
    symbol: str
    side: OrderSide
    units: int
    entry_price: float
    exit_price: float
    stop_loss: Optional[float]
    take_profit: Optional[float]
    profit_loss: float
    profit_loss_pct: float
    result: TradeResult
    opened_at: datetime
    closed_at: datetime
    close_reason: str
    ai_confidence: float
    ai_decision: AIDecision
    strategy_version: str
    market_regime: str = ""
    execution_latency_ms: int = 0


@dataclass
class Account:
    """Trading account state."""
    account_id: str
    balance: float
    equity: float
    margin_used: float
    margin_available: float
    margin_level: float
    open_positions: int
    last_updated: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class PerformanceMetrics:
    """Trading performance statistics."""
    total_trades: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    win_rate: float = 0.0
    total_profit_loss: float = 0.0
    average_win: float = 0.0
    average_loss: float = 0.0
    profit_factor: float = 0.0
    max_drawdown: float = 0.0
    consecutive_losses: int = 0
    max_consecutive_losses: int = 0
    sharpe_ratio: Optional[float] = None
    calculated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class Database:
    """Lightweight SQLite database for FXPitcher."""

    def __init__(self, db_path: str | Path = "fxpitcher.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self):
        """Initialize database schema."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Accounts table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS accounts (
                    account_id TEXT PRIMARY KEY,
                    balance REAL,
                    equity REAL,
                    margin_used REAL,
                    margin_available REAL,
                    margin_level REAL,
                    open_positions INTEGER,
                    last_updated TEXT
                )
            """)

            # Orders table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS orders (
                    id TEXT PRIMARY KEY,
                    symbol TEXT,
                    side TEXT,
                    units INTEGER,
                    entry_price REAL,
                    stop_loss REAL,
                    take_profit REAL,
                    status TEXT,
                    broker_order_id TEXT,
                    created_at TEXT,
                    filled_at TEXT,
                    execution_latency_ms INTEGER,
                    ai_confidence REAL,
                    strategy_version TEXT,
                    notes TEXT
                )
            """)

            # Positions table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS positions (
                    id TEXT PRIMARY KEY,
                    symbol TEXT,
                    side TEXT,
                    units INTEGER,
                    entry_price REAL,
                    current_price REAL,
                    stop_loss REAL,
                    take_profit REAL,
                    status TEXT,
                    opened_at TEXT,
                    closed_at TEXT,
                    close_reason TEXT,
                    closing_price REAL,
                    profit_loss REAL,
                    profit_loss_pct REAL,
                    trailing_stop_enabled INTEGER,
                    trailing_stop_distance REAL
                )
            """)

            # Trades table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS trades (
                    id TEXT PRIMARY KEY,
                    order_id TEXT,
                    position_id TEXT,
                    symbol TEXT,
                    side TEXT,
                    units INTEGER,
                    entry_price REAL,
                    exit_price REAL,
                    stop_loss REAL,
                    take_profit REAL,
                    profit_loss REAL,
                    profit_loss_pct REAL,
                    result TEXT,
                    opened_at TEXT,
                    closed_at TEXT,
                    close_reason TEXT,
                    ai_confidence REAL,
                    ai_decision TEXT,
                    strategy_version TEXT,
                    market_regime TEXT,
                    execution_latency_ms INTEGER
                )
            """)

            # Candles table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS candles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT,
                    timeframe TEXT,
                    symbol TEXT,
                    open REAL,
                    high REAL,
                    low REAL,
                    close REAL,
                    volume INTEGER,
                    bid_open REAL,
                    bid_high REAL,
                    bid_low REAL,
                    bid_close REAL,
                    UNIQUE(timestamp, timeframe, symbol)
                )
            """)

            # AI Decisions table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS ai_decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT,
                    symbol TEXT,
                    timeframe TEXT,
                    decision TEXT,
                    confidence REAL,
                    market_regime TEXT,
                    entry_reason TEXT,
                    risk_level TEXT,
                    recommended_stop_loss REAL,
                    recommended_take_profit REAL,
                    notes TEXT
                )
            """)

            # Risk Events table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS risk_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT,
                    event_type TEXT,
                    severity TEXT,
                    description TEXT,
                    action_taken TEXT
                )
            """)

            # System Logs table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS system_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT,
                    level TEXT,
                    component TEXT,
                    message TEXT
                )
            """)

            conn.commit()

    def save_order(self, order: Order):
        """Save order to database."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                order.id, order.symbol, order.side.value, order.units,
                order.entry_price, order.stop_loss, order.take_profit,
                order.status.value, order.broker_order_id,
                order.created_at.isoformat(), 
                order.filled_at.isoformat() if order.filled_at else None,
                order.execution_latency_ms, order.ai_confidence,
                order.strategy_version, order.notes
            ))
            conn.commit()

    def save_position(self, position: Position):
        """Save position to database."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO positions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                position.id, position.symbol, position.side.value, position.units,
                position.entry_price, position.current_price, position.stop_loss,
                position.take_profit, position.status.value,
                position.opened_at.isoformat(),
                position.closed_at.isoformat() if position.closed_at else None,
                position.close_reason, position.closing_price,
                position.profit_loss, position.profit_loss_pct,
                1 if position.trailing_stop_enabled else 0,
                position.trailing_stop_distance
            ))
            conn.commit()

    def save_trade(self, trade: Trade):
        """Save completed trade to database."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO trades VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                trade.id, trade.order_id, trade.position_id, trade.symbol,
                trade.side.value, trade.units, trade.entry_price, trade.exit_price,
                trade.stop_loss, trade.take_profit, trade.profit_loss, trade.profit_loss_pct,
                trade.result.value, trade.opened_at.isoformat(), trade.closed_at.isoformat(),
                trade.close_reason, trade.ai_confidence, trade.ai_decision.value,
                trade.strategy_version, trade.market_regime, trade.execution_latency_ms
            ))
            conn.commit()

    def get_open_positions(self) -> list[Position]:
        """Retrieve all open positions."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM positions WHERE status = ? ORDER BY opened_at DESC
            """, (PositionStatus.OPEN.value,))
            
            positions = []
            for row in cursor.fetchall():
                positions.append(Position(
                    id=row['id'],
                    symbol=row['symbol'],
                    side=OrderSide(row['side']),
                    units=row['units'],
                    entry_price=row['entry_price'],
                    current_price=row['current_price'],
                    stop_loss=row['stop_loss'],
                    take_profit=row['take_profit'],
                    status=PositionStatus(row['status']),
                    opened_at=datetime.fromisoformat(row['opened_at']),
                    closed_at=datetime.fromisoformat(row['closed_at']) if row['closed_at'] else None,
                    close_reason=row['close_reason'],
                    closing_price=row['closing_price'],
                    profit_loss=row['profit_loss'],
                    profit_loss_pct=row['profit_loss_pct'],
                    trailing_stop_enabled=bool(row['trailing_stop_enabled']),
                    trailing_stop_distance=row['trailing_stop_distance']
                ))
            return positions

    def get_recent_trades(self, limit: int = 50) -> list[Trade]:
        """Get recent completed trades."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM trades ORDER BY closed_at DESC LIMIT ?
            """, (limit,))
            
            trades = []
            for row in cursor.fetchall():
                trades.append(Trade(
                    id=row['id'],
                    order_id=row['order_id'],
                    position_id=row['position_id'],
                    symbol=row['symbol'],
                    side=OrderSide(row['side']),
                    units=row['units'],
                    entry_price=row['entry_price'],
                    exit_price=row['exit_price'],
                    stop_loss=row['stop_loss'],
                    take_profit=row['take_profit'],
                    profit_loss=row['profit_loss'],
                    profit_loss_pct=row['profit_loss_pct'],
                    result=TradeResult(row['result']),
                    opened_at=datetime.fromisoformat(row['opened_at']),
                    closed_at=datetime.fromisoformat(row['closed_at']),
                    close_reason=row['close_reason'],
                    ai_confidence=row['ai_confidence'],
                    ai_decision=AIDecision(row['ai_decision']),
                    strategy_version=row['strategy_version'],
                    market_regime=row['market_regime'],
                    execution_latency_ms=row['execution_latency_ms']
                ))
            return trades

    def log_system_event(self, level: str, component: str, message: str):
        """Log system event."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO system_logs (timestamp, level, component, message)
                VALUES (?, ?, ?, ?)
            """, (datetime.now(timezone.utc).isoformat(), level, component, message))
            conn.commit()
