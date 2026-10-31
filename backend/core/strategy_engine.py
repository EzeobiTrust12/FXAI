"""Strategy Engine and Decision Making - Phase 4 & 8: Strategy and AI Brain."""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Optional, Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .models import (
    AIAnalysis, AIDecision, MarketRegime, RiskLevel, Candle, Price, Database
)
from .market_data import MarketDataEngine

LOGGER = logging.getLogger(__name__)


class AIProvider:
    """Abstract AI provider interface."""
    
    async def analyze_market(self, **context) -> AIAnalysis:
        """Analyze market and return trading signal."""
        raise NotImplementedError


class OpenAIProvider(AIProvider):
    """OpenAI GPT-based AI provider."""
    
    def __init__(self, api_key: str, model: str = "gpt-4o-mini"):
        self.api_key = api_key
        self.model = model
        self.api_url = "https://api.openai.com/v1/chat/completions"
    
    async def analyze_market(self, symbol: str, timeframes: dict[str, list[Candle]],
                            indicators: dict[str, Any], current_price: Price,
                            account_info: dict[str, Any], **kwargs) -> AIAnalysis:
        """Analyze market using OpenAI."""
        
        # Build market analysis prompt
        prompt = self._build_analysis_prompt(
            symbol, timeframes, indicators, current_price, account_info
        )
        
        try:
            response = await self._call_openai(prompt)
            analysis = self._parse_analysis_response(response, symbol)
            return analysis
        except Exception as e:
            LOGGER.error(f"AI analysis failed: {e}")
            # Return neutral WAIT signal on error
            return AIAnalysis(
                symbol=symbol,
                timeframe="1H",
                decision=AIDecision.WAIT,
                confidence=0.0,
                market_regime=MarketRegime.CHOPPY,
                additional_notes=f"Analysis failed: {str(e)}"
            )
    
    def _build_analysis_prompt(self, symbol: str, timeframes: dict[str, list[Candle]],
                              indicators: dict[str, Any], current_price: Price,
                              account_info: dict[str, Any]) -> str:
        """Build market analysis prompt for AI."""
        
        # Format market data
        market_data = {
            "symbol": symbol,
            "current_bid": current_price.bid,
            "current_ask": current_price.ask,
            "spread": current_price.spread,
            "timeframes": {}
        }
        
        for tf, candles in timeframes.items():
            if candles:
                latest = candles[-1]
                market_data["timeframes"][tf] = {
                    "open": latest.open,
                    "high": latest.high,
                    "low": latest.low,
                    "close": latest.close,
                    "candle_count": len(candles)
                }
        
        # Format indicators
        market_data["indicators"] = indicators
        market_data["account"] = {
            "balance": account_info.get("balance"),
            "equity": account_info.get("equity"),
            "open_positions": account_info.get("open_positions", 0)
        }
        
        prompt = f"""You are an expert forex trading AI analyst. Analyze the following market data and provide a trading decision.

Market Data:
{json.dumps(market_data, indent=2)}

Respond with a JSON object containing:
{{
  "decision": "BUY" | "SELL" | "WAIT",
  "confidence": 0.0-1.0,
  "market_regime": "TRENDING" | "RANGE_BOUND" | "CHOPPY" | "LOW_VOLATILITY" | "HIGH_VOLATILITY",
  "entry_reason": ["reason1", "reason2", ...],
  "risk_level": "LOW" | "MEDIUM" | "HIGH",
  "recommended_stop_loss": float | null,
  "recommended_take_profit": float | null,
  "additional_notes": "explanation"
}}

Important Rules:
- You MUST be allowed to choose WAIT when conditions are unclear
- Do NOT recommend trades during low liquidity periods
- Include multiple factors in your analysis (trend, support/resistance, volatility, momentum)
- Be conservative with confidence scores
- Stop loss is mandatory for BUY/SELL decisions
"""
        
        return prompt
    
    async def _call_openai(self, prompt: str) -> dict:
        """Call OpenAI API."""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        data = json.dumps({
            "model": self.model,
            "messages": [
                {"role": "system", "content": "You are a professional forex trading analyst."},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.3,
            "max_tokens": 500
        }).encode("utf-8")
        
        try:
            req = Request(self.api_url, data=data, headers=headers, method="POST")
            with urlopen(req, timeout=30) as response:
                result = json.loads(response.read().decode("utf-8"))
                return result
        except HTTPError as e:
            error_body = e.read().decode("utf-8")
            LOGGER.error(f"OpenAI API error: {e.code} - {error_body}")
            raise
        except URLError as e:
            LOGGER.error(f"OpenAI connection error: {e}")
            raise
    
    def _parse_analysis_response(self, response: dict, symbol: str) -> AIAnalysis:
        """Parse OpenAI response into AIAnalysis."""
        
        try:
            # Extract the message content
            content = response["choices"][0]["message"]["content"]
            
            # Try to extract JSON from the response
            json_start = content.find("{")
            json_end = content.rfind("}") + 1
            
            if json_start >= 0 and json_end > json_start:
                json_str = content[json_start:json_end]
                analysis_data = json.loads(json_str)
            else:
                raise ValueError("No JSON found in response")
            
            # Map to AIAnalysis
            return AIAnalysis(
                symbol=symbol,
                timeframe="1H",  # Multi-timeframe should be handled by caller
                decision=AIDecision(analysis_data.get("decision", "WAIT")),
                confidence=float(analysis_data.get("confidence", 0.5)),
                market_regime=MarketRegime(analysis_data.get("market_regime", "CHOPPY")),
                entry_reason=analysis_data.get("entry_reason", []),
                risk_level=RiskLevel(analysis_data.get("risk_level", "MEDIUM")),
                recommended_stop_loss=analysis_data.get("recommended_stop_loss"),
                recommended_take_profit=analysis_data.get("recommended_take_profit"),
                additional_notes=analysis_data.get("additional_notes", "")
            )
        
        except Exception as e:
            LOGGER.error(f"Failed to parse AI response: {e}")
            raise


class LocalStrategyProvider(AIProvider):
    """Local rule-based strategy provider (no external API)."""
    
    def __init__(self, db: Database):
        self.db = db
    
    async def analyze_market(self, symbol: str, timeframes: dict[str, list[Candle]],
                            indicators: dict[str, Any], current_price: Price,
                            account_info: dict[str, Any], **kwargs) -> AIAnalysis:
        """Analyze market using local rules."""
        
        # Extract timeframe data
        hourly_candles = timeframes.get("1H", [])
        daily_candles = timeframes.get("1D", [])
        
        if not hourly_candles:
            return AIAnalysis(
                symbol=symbol,
                timeframe="1H",
                decision=AIDecision.WAIT,
                confidence=0.0,
                market_regime=MarketRegime.CHOPPY,
                additional_notes="Insufficient data"
            )
        
        # Analyze trend
        trend = self._detect_trend(hourly_candles)
        
        # Analyze momentum
        rsi = indicators.get("rsi_14")
        macd = indicators.get("macd")
        
        # Analyze volatility
        volatility = indicators.get("volatility")
        
        # Make decision
        decision = self._make_decision(trend, rsi, macd, volatility, current_price)
        confidence = self._calculate_confidence(trend, rsi, macd, volatility)
        
        # Suggest levels
        atr = indicators.get("atr_14")
        sl, tp = self._suggest_levels(hourly_candles[-1], decision, atr)
        
        return AIAnalysis(
            symbol=symbol,
            timeframe="1H",
            decision=decision,
            confidence=confidence,
            market_regime=self._detect_market_regime(volatility, trend),
            entry_reason=self._get_entry_reasons(trend, rsi, macd),
            risk_level=self._assess_risk_level(volatility, confidence),
            recommended_stop_loss=sl,
            recommended_take_profit=tp,
            additional_notes=f"Trend: {trend}, RSI: {rsi:.1f if rsi else 'N/A'}, Volatility: {volatility:.4f if volatility else 'N/A'}"
        )
    
    def _detect_trend(self, candles: list[Candle]) -> str:
        """Detect uptrend/downtrend."""
        if len(candles) < 5:
            return "UNKNOWN"
        
        recent = candles[-5:]
        open_prices = [c.open for c in recent]
        close_prices = [c.close for c in recent]
        
        avg_open = sum(open_prices) / len(open_prices)
        avg_close = sum(close_prices) / len(close_prices)
        
        if avg_close > avg_open * 1.001:
            return "UPTREND"
        elif avg_close < avg_open * 0.999:
            return "DOWNTREND"
        else:
            return "SIDEWAYS"
    
    def _make_decision(self, trend: str, rsi: Optional[float], 
                      macd: Optional[tuple], volatility: Optional[float],
                      price: Price) -> AIDecision:
        """Make trading decision."""
        
        buy_signals = 0
        sell_signals = 0
        
        # Trend signals
        if trend == "UPTREND":
            buy_signals += 2
        elif trend == "DOWNTREND":
            sell_signals += 2
        
        # RSI signals
        if rsi:
            if rsi < 30:
                buy_signals += 1
            elif rsi > 70:
                sell_signals += 1
        
        # Volatility filter
        if volatility and volatility < 0.001:
            return AIDecision.WAIT  # Too low volatility
        
        if buy_signals > sell_signals + 1:
            return AIDecision.BUY
        elif sell_signals > buy_signals + 1:
            return AIDecision.SELL
        else:
            return AIDecision.WAIT
    
    def _calculate_confidence(self, trend: str, rsi: Optional[float],
                             macd: Optional[tuple], volatility: Optional[float]) -> float:
        """Calculate confidence score."""
        confidence = 0.5  # Base
        
        if trend == "UPTREND":
            confidence += 0.1
        elif trend == "DOWNTREND":
            confidence += 0.1
        
        if rsi and (rsi < 30 or rsi > 70):
            confidence += 0.1
        
        if volatility and volatility > 0.001:
            confidence += 0.05
        
        return min(0.95, confidence)
    
    def _detect_market_regime(self, volatility: Optional[float], 
                             trend: str) -> MarketRegime:
        """Detect market regime."""
        if not volatility:
            return MarketRegime.CHOPPY
        
        if volatility < 0.0005:
            return MarketRegime.LOW_VOLATILITY
        elif volatility > 0.002:
            return MarketRegime.HIGH_VOLATILITY
        elif trend in ("UPTREND", "DOWNTREND"):
            return MarketRegime.TRENDING
        else:
            return MarketRegime.RANGE_BOUND
    
    def _assess_risk_level(self, volatility: Optional[float],
                          confidence: float) -> RiskLevel:
        """Assess risk level."""
        if confidence < 0.5:
            return RiskLevel.HIGH
        elif volatility and volatility > 0.002:
            return RiskLevel.MEDIUM
        else:
            return RiskLevel.LOW
    
    def _get_entry_reasons(self, trend: str, rsi: Optional[float],
                          macd: Optional[tuple]) -> list[str]:
        """Get entry reasons."""
        reasons = []
        
        if trend in ("UPTREND", "DOWNTREND"):
            reasons.append(f"{trend.lower().replace('trend', '')} structure")
        
        if rsi and rsi < 30:
            reasons.append("Oversold conditions (RSI < 30)")
        elif rsi and rsi > 70:
            reasons.append("Overbought conditions (RSI > 70)")
        
        return reasons or ["Market signal"]
    
    def _suggest_levels(self, candle: Candle, decision: AIDecision,
                       atr: Optional[float]) -> tuple[Optional[float], Optional[float]]:
        """Suggest stop loss and take profit."""
        
        if decision == AIDecision.WAIT:
            return None, None
        
        if decision == AIDecision.BUY:
            sl = candle.low - (atr or candle.low * 0.01)
            tp = candle.close + ((candle.close - sl) * 2)
        else:  # SELL
            sl = candle.high + (atr or candle.high * 0.01)
            tp = candle.close - ((sl - candle.close) * 2)
        
        return sl, tp


class StrategyEngine:
    """Main strategy engine that coordinates analysis."""
    
    def __init__(self, ai_provider: AIProvider, market_data: MarketDataEngine):
        self.ai_provider = ai_provider
        self.market_data = market_data
    
    async def analyze_symbol(self, symbol: str, 
                            account_info: dict[str, Any]) -> AIAnalysis:
        """Perform complete market analysis for a symbol."""
        
        # Get current price
        current_price = self.market_data.get_latest_price(symbol)
        if not current_price:
            return AIAnalysis(
                symbol=symbol,
                timeframe="1H",
                decision=AIDecision.WAIT,
                confidence=0.0,
                market_regime=MarketRegime.CHOPPY,
                additional_notes="No price data"
            )
        
        # Collect timeframe data
        timeframes = {
            "1H": [],  # Would need historical data
            "4H": [],
            "1D": []
        }
        
        # Calculate indicators
        price_history = self.market_data.get_price_history(symbol, 100)
        prices = [(p.bid + p.ask) / 2 for p in price_history]
        
        indicators = {
            "rsi_14": self.market_data.calculate_rsi(prices, 14),
            "macd": self.market_data.calculate_macd(prices, 12, 26, 9),
            "ema_20": self.market_data.calculate_ema(prices, 20),
            "sma_50": self.market_data.calculate_moving_average(prices, 50),
            "volatility": self.market_data.get_volatility(symbol, 20)
        }
        
        # Run AI analysis
        analysis = await self.ai_provider.analyze_market(
            symbol=symbol,
            timeframes=timeframes,
            indicators=indicators,
            current_price=current_price,
            account_info=account_info
        )
        
        LOGGER.info(
            f"Analysis complete for {symbol}: "
            f"{analysis.decision.value} (confidence: {analysis.confidence:.2%})"
        )
        
        return analysis
