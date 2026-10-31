"""Market Data Engine - Phase 2: Market Data Engine."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from collections import deque
from typing import Optional

from .models import Candle, Price, Database
from .broker_interface import BrokerInterface

LOGGER = logging.getLogger(__name__)


class MarketDataEngine:
    """Handles real-time market data collection and processing."""

    def __init__(self, broker: BrokerInterface, db: Database):
        self.broker = broker
        self.db = db
        self.prices: dict[str, deque] = {}  # Recent prices for each symbol
        self.candles: dict[str, dict[str, deque]] = {}  # Candles by symbol and timeframe
        self.max_price_history = 1000
        self.indicators_cache = {}

    async def start(self, symbols: list[str], poll_interval: int = 5):
        """Start continuous market data collection."""
        LOGGER.info(f"Starting market data engine for {symbols}")
        
        # Initialize structures
        for symbol in symbols:
            self.prices[symbol] = deque(maxlen=self.max_price_history)
            self.candles[symbol] = {}
        
        try:
            while True:
                await self.update_prices(symbols)
                await asyncio.sleep(poll_interval)
        except asyncio.CancelledError:
            LOGGER.info("Market data engine stopped")
        except Exception as e:
            LOGGER.error(f"Market data engine error: {e}", exc_info=True)
            raise

    async def update_prices(self, symbols: list[str]):
        """Fetch latest prices for symbols."""
        tasks = [self._fetch_single_price(symbol) for symbol in symbols]
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _fetch_single_price(self, symbol: str):
        """Fetch price for single symbol."""
        try:
            price = await self.broker.get_price(symbol)
            self.prices[symbol].append(price)
            LOGGER.debug(f"{symbol}: Bid={price.bid}, Ask={price.ask}, Spread={price.spread}")
        except Exception as e:
            LOGGER.warning(f"Failed to fetch price for {symbol}: {e}")

    async def build_candle(self, symbol: str, timeframe: str, 
                          prices_window: Optional[list[Price]] = None) -> Optional[Candle]:
        """Build candle from recent prices."""
        if not prices_window:
            prices_window = list(self.prices.get(symbol, []))
        
        if len(prices_window) < 2:
            return None
        
        # Use midpoint for candle
        opens = [p.bid + (p.ask - p.bid) / 2 for p in prices_window]
        bids = [p.bid for p in prices_window]
        asks = [p.ask for p in prices_window]
        
        candle = Candle(
            timestamp=datetime.now(timezone.utc),
            timeframe=timeframe,
            symbol=symbol,
            open=opens[0],
            high=max(asks),
            low=min(bids),
            close=opens[-1],
            volume=len(prices_window),
            bid_open=bids[0],
            bid_high=max(bids),
            bid_low=min(bids),
            bid_close=bids[-1]
        )
        
        return candle

    async def load_historical_candles(self, symbol: str, timeframe: str, 
                                     count: int = 100) -> list[Candle]:
        """Load historical candle data from broker."""
        try:
            candle_data = await self.broker.get_candles(symbol, timeframe, count)
            
            candles = []
            for data in candle_data:
                candle = Candle(
                    timestamp=datetime.fromisoformat(data["timestamp"].replace("Z", "+00:00")),
                    timeframe=timeframe,
                    symbol=symbol,
                    open=data["open"],
                    high=data["high"],
                    low=data["low"],
                    close=data["close"],
                    volume=data.get("volume", 0)
                )
                candles.append(candle)
                self.db_save_candle(candle)
            
            LOGGER.info(f"Loaded {len(candles)} {timeframe} candles for {symbol}")
            return candles
        except Exception as e:
            LOGGER.error(f"Failed to load candles for {symbol} {timeframe}: {e}")
            return []

    def db_save_candle(self, candle: Candle):
        """Save candle to database."""
        try:
            with __import__('sqlite3').connect(self.db.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT OR REPLACE INTO candles 
                    (timestamp, timeframe, symbol, open, high, low, close, volume, 
                     bid_open, bid_high, bid_low, bid_close)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    candle.timestamp.isoformat(),
                    candle.timeframe,
                    candle.symbol,
                    candle.open,
                    candle.high,
                    candle.low,
                    candle.close,
                    candle.volume,
                    candle.bid_open,
                    candle.bid_high,
                    candle.bid_low,
                    candle.bid_close
                ))
                conn.commit()
        except Exception as e:
            LOGGER.error(f"Failed to save candle: {e}")

    def calculate_rsi(self, prices: list[float], period: int = 14) -> Optional[float]:
        """Calculate RSI indicator."""
        if len(prices) < period + 1:
            return None
        
        deltas = [prices[i] - prices[i-1] for i in range(1, len(prices))]
        gains = [d if d > 0 else 0 for d in deltas]
        losses = [-d if d < 0 else 0 for d in deltas]
        
        avg_gain = sum(gains[-period:]) / period
        avg_loss = sum(losses[-period:]) / period
        
        if avg_loss == 0:
            return 100.0 if avg_gain > 0 else 50.0
        
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        return rsi

    def calculate_macd(self, prices: list[float], fast: int = 12, slow: int = 26, 
                      signal: int = 9) -> Optional[tuple[float, float, float]]:
        """Calculate MACD indicator."""
        if len(prices) < slow:
            return None
        
        ema_fast = self._calculate_ema(prices, fast)
        ema_slow = self._calculate_ema(prices, slow)
        
        if ema_fast is None or ema_slow is None:
            return None
        
        macd = ema_fast - ema_slow
        
        # For signal line, we'd need multiple MACD values
        # Simplified: return current MACD
        return macd, None, None

    def calculate_moving_average(self, prices: list[float], period: int = 20) -> Optional[float]:
        """Calculate simple moving average."""
        if len(prices) < period:
            return None
        return sum(prices[-period:]) / period

    def calculate_ema(self, prices: list[float], period: int = 20) -> Optional[float]:
        """Calculate exponential moving average."""
        return self._calculate_ema(prices, period)

    def _calculate_ema(self, prices: list[float], period: int) -> Optional[float]:
        """Internal EMA calculation."""
        if len(prices) < period:
            return None
        
        multiplier = 2 / (period + 1)
        sma = sum(prices[-period:]) / period
        ema = sma
        
        for price in prices[-period+1:]:
            ema = price * multiplier + ema * (1 - multiplier)
        
        return ema

    def calculate_atr(self, candles: list[Candle], period: int = 14) -> Optional[float]:
        """Calculate Average True Range."""
        if len(candles) < period:
            return None
        
        trs = []
        for i in range(1, len(candles)):
            high_low = candles[i].high - candles[i].low
            high_close = abs(candles[i].high - candles[i-1].close)
            low_close = abs(candles[i].low - candles[i-1].close)
            tr = max(high_low, high_close, low_close)
            trs.append(tr)
        
        return sum(trs[-period:]) / period

    def calculate_bollinger_bands(self, prices: list[float], period: int = 20, 
                                 std_dev: int = 2) -> Optional[tuple[float, float, float]]:
        """Calculate Bollinger Bands."""
        if len(prices) < period:
            return None
        
        sma = sum(prices[-period:]) / period
        variance = sum((p - sma) ** 2 for p in prices[-period:]) / period
        std = variance ** 0.5
        
        upper = sma + (std * std_dev)
        lower = sma - (std * std_dev)
        
        return lower, sma, upper

    def detect_support_resistance(self, candles: list[Candle], 
                                 lookback: int = 20) -> tuple[Optional[float], Optional[float]]:
        """Detect support and resistance levels."""
        if len(candles) < lookback:
            return None, None
        
        recent = candles[-lookback:]
        lows = [c.low for c in recent]
        highs = [c.high for c in recent]
        
        # Simple support/resistance as recent min/max
        support = min(lows)
        resistance = max(highs)
        
        return support, resistance

    def detect_trend(self, prices: list[float], period: int = 20) -> Optional[str]:
        """Detect price trend."""
        if len(prices) < period:
            return None
        
        recent_prices = prices[-period:]
        
        # Simple trend detection
        start = recent_prices[0]
        end = recent_prices[-1]
        
        change_pct = ((end - start) / start) * 100 if start != 0 else 0
        
        if change_pct > 1:
            return "UPTREND"
        elif change_pct < -1:
            return "DOWNTREND"
        else:
            return "SIDEWAYS"

    def get_latest_price(self, symbol: str) -> Optional[Price]:
        """Get latest price for symbol."""
        prices = self.prices.get(symbol, [])
        return prices[-1] if prices else None

    def get_price_history(self, symbol: str, count: Optional[int] = None) -> list[Price]:
        """Get price history for symbol."""
        prices = self.prices.get(symbol, [])
        if count:
            return list(prices)[-count:]
        return list(prices)

    def get_bid_ask_spread(self, symbol: str) -> Optional[float]:
        """Get current bid-ask spread."""
        price = self.get_latest_price(symbol)
        return price.spread if price else None

    def get_volatility(self, symbol: str, period: int = 20) -> Optional[float]:
        """Calculate price volatility."""
        prices = self.get_price_history(symbol, period)
        if len(prices) < 2:
            return None
        
        midpoints = [(p.bid + p.ask) / 2 for p in prices]
        changes = [abs(midpoints[i] - midpoints[i-1]) / midpoints[i-1] 
                  for i in range(1, len(midpoints))]
        
        return sum(changes) / len(changes) if changes else None
