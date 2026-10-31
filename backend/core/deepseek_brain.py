"""DeepSeek AI Brain for FXPitcher - Market Analysis & Decision Making"""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime
from typing import Optional, Dict, Any
from dataclasses import dataclass, asdict

LOGGER = logging.getLogger(__name__)


@dataclass
class MarketSnapshot:
    """Structured market data for DeepSeek analysis."""
    symbol: str
    timestamp: str
    current_price: float
    bid: float
    ask: float
    
    # Timeframe data
    timeframes: Dict[str, Any]  # {"5m": {...}, "15m": {...}, "1h": {...}}
    
    # Indicators
    rsi: Dict[str, float]  # {"5m": 45.2, "15m": 52.1, "1h": 48.5}
    macd: Dict[str, Dict[str, float]]  # {"5m": {"line": 0.001, "signal": 0.0005, "histogram": 0.0005}, ...}
    ema_20: float
    ema_50: float
    ema_200: float
    atr: float
    
    # Structure
    support_level: float
    resistance_level: float
    trend: str  # "Bullish", "Bearish", "Neutral"
    momentum: str  # "Strong", "Moderate", "Weak"
    volatility: str  # "Low", "Medium", "High"
    
    # Spread & Account
    spread: float
    account_balance: float
    open_positions: int
    recent_performance: Dict[str, Any]  # {"wins": 5, "losses": 2, "win_rate": 0.714}


@dataclass
class AIDecisionResult:
    """DeepSeek AI Decision."""
    action: str  # "BUY", "SELL", "WAIT", "EXIT"
    confidence: float  # 0.0 - 1.0
    reasoning: str
    entry_price: Optional[float] = None
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    risk_level: str = "moderate"  # "low", "moderate", "high"
    conditions: Dict[str, Any] = None  # Additional analysis


class DeepSeekBrain:
    """DeepSeek AI analysis engine for FXPitcher."""
    
    def __init__(self, api_key: str, model: str = "deepseek-chat"):
        """Initialize DeepSeek brain.
        
        Args:
            api_key: DeepSeek API key
            model: Model to use (default: deepseek-chat)
        """
        self.api_key = api_key
        self.model = model
        self.base_url = "https://api.deepseek.com"
        self.decision_history = []
        
        # Import requests here to avoid hard dependency
        try:
            import requests
            self.requests = requests
            self.available = True
        except ImportError:
            LOGGER.warning("requests library not found. DeepSeek brain disabled.")
            self.available = False
    
    async def analyze_market(self, snapshot: MarketSnapshot) -> AIDecisionResult:
        """
        Analyze market snapshot and return AI decision.
        
        This is where DeepSeek does the intelligent analysis.
        FXPitcher will validate the decision before execution.
        
        Args:
            snapshot: Market snapshot with all indicators and data
            
        Returns:
            AIDecisionResult with decision, confidence, and reasoning
        """
        
        if not self.available:
            LOGGER.warning("DeepSeek not available, returning WAIT")
            return AIDecisionResult(
                action="WAIT",
                confidence=0.0,
                reasoning="DeepSeek API not available"
            )
        
        try:
            # Prepare the prompt for DeepSeek
            prompt = self._build_analysis_prompt(snapshot)
            
            # Call DeepSeek API
            response = await self._call_deepseek_api(prompt)
            
            # Parse the response
            decision = self._parse_deepseek_response(response, snapshot)
            
            # Store in history
            self.decision_history.append({
                "timestamp": datetime.utcnow().isoformat(),
                "symbol": snapshot.symbol,
                "decision": asdict(decision)
            })
            
            return decision
            
        except Exception as e:
            LOGGER.error(f"DeepSeek analysis failed: {e}")
            return AIDecisionResult(
                action="WAIT",
                confidence=0.0,
                reasoning=f"Analysis error: {str(e)}"
            )
    
    def _build_analysis_prompt(self, snapshot: MarketSnapshot) -> str:
        """Build the prompt for DeepSeek analysis."""
        
        prompt = f"""
You are an AI forex market analyst. Analyze the following market snapshot and provide a trading decision.

MARKET SNAPSHOT FOR {snapshot.symbol}
Timestamp: {snapshot.timestamp}
Current Price: {snapshot.current_price}
Bid/Ask: {snapshot.bid} / {snapshot.ask}
Spread: {snapshot.spread} pips

=== TECHNICAL INDICATORS ===
RSI:
  5m:  {snapshot.rsi.get('5m', 'N/A')}
  15m: {snapshot.rsi.get('15m', 'N/A')}
  1h:  {snapshot.rsi.get('1h', 'N/A')}

MACD:
  5m:  Line={snapshot.macd.get('5m', {}).get('line', 'N/A')}, Signal={snapshot.macd.get('5m', {}).get('signal', 'N/A')}, Histogram={snapshot.macd.get('5m', {}).get('histogram', 'N/A')}
  15m: Line={snapshot.macd.get('15m', {}).get('line', 'N/A')}, Signal={snapshot.macd.get('15m', {}).get('signal', 'N/A')}, Histogram={snapshot.macd.get('15m', {}).get('histogram', 'N/A')}
  1h:  Line={snapshot.macd.get('1h', {}).get('line', 'N/A')}, Signal={snapshot.macd.get('1h', {}).get('signal', 'N/A')}, Histogram={snapshot.macd.get('1h', {}).get('histogram', 'N/A')}

Moving Averages:
  EMA 20:  {snapshot.ema_20}
  EMA 50:  {snapshot.ema_50}
  EMA 200: {snapshot.ema_200}
  Price Position: {'Above' if snapshot.current_price > snapshot.ema_20 else 'Below'} EMA20

ATR: {snapshot.atr}

=== MARKET STRUCTURE ===
Trend: {snapshot.trend}
Momentum: {snapshot.momentum}
Volatility: {snapshot.volatility}
Support Level: {snapshot.support_level}
Resistance Level: {snapshot.resistance_level}
Distance to Support: {snapshot.current_price - snapshot.support_level:.5f}
Distance to Resistance: {snapshot.resistance_level - snapshot.current_price:.5f}

=== ACCOUNT INFO ===
Balance: ${snapshot.account_balance:,.2f}
Open Positions: {snapshot.open_positions}
Recent Win Rate: {snapshot.recent_performance.get('win_rate', 0):.1%}

=== YOUR TASK ===
1. Analyze the market conditions comprehensively
2. Consider multiple timeframes (5m, 15m, 1h)
3. Evaluate risk/reward setup
4. Provide ONE decision: BUY, SELL, WAIT, or EXIT
5. Include your confidence level (0.0 - 1.0)
6. Explain your reasoning in 2-3 sentences

=== RESPONSE FORMAT ===
Respond ONLY with valid JSON (no markdown, no code blocks):
{{
    "action": "BUY|SELL|WAIT|EXIT",
    "confidence": 0.75,
    "reasoning": "Brief explanation of why",
    "entry_price": 1.0850,
    "stop_loss": 1.0820,
    "take_profit": 1.0900,
    "risk_level": "moderate",
    "conditions": {
        "timeframe_agreement": "5m bullish, 15m bullish, 1h neutral",
        "key_factors": ["RSI in bullish zone", "Price above EMA20"]
    }}
}}

Remember: You are providing RECOMMENDATIONS, not guaranteed trades. FXPitcher's Risk Engine will validate before execution.
DO NOT trade if uncertainty is high. WAIT instead.
"""
        return prompt
    
    async def _call_deepseek_api(self, prompt: str) -> str:
        """Call DeepSeek API."""
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": "You are a professional forex market analyst. Provide precise, data-driven trading analysis."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "temperature": 0.7,
            "max_tokens": 500
        }
        
        try:
            response = self.requests.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
                timeout=10
            )
            response.raise_for_status()
            
            result = response.json()
            
            if "choices" in result and len(result["choices"]) > 0:
                return result["choices"][0]["message"]["content"]
            else:
                raise ValueError("Unexpected API response format")
                
        except Exception as e:
            LOGGER.error(f"DeepSeek API call failed: {e}")
            raise
    
    def _parse_deepseek_response(self, response_text: str, snapshot: MarketSnapshot) -> AIDecisionResult:
        """Parse DeepSeek API response into AIDecisionResult."""
        
        try:
            # Try to extract JSON from response
            json_str = response_text.strip()
            
            # Remove markdown code blocks if present
            if json_str.startswith("```"):
                json_str = json_str.split("```")[1]
                if json_str.startswith("json"):
                    json_str = json_str[4:]
            
            data = json.loads(json_str)
            
            return AIDecisionResult(
                action=data.get("action", "WAIT").upper(),
                confidence=float(data.get("confidence", 0.0)),
                reasoning=data.get("reasoning", "No reasoning provided"),
                entry_price=data.get("entry_price"),
                stop_loss=data.get("stop_loss"),
                take_profit=data.get("take_profit"),
                risk_level=data.get("risk_level", "moderate"),
                conditions=data.get("conditions", {})
            )
        except json.JSONDecodeError as e:
            LOGGER.error(f"Failed to parse DeepSeek response: {response_text[:200]}")
            return AIDecisionResult(
                action="WAIT",
                confidence=0.0,
                reasoning=f"Failed to parse AI response: {str(e)}"
            )
    
    async def analyze_position_exit(self, snapshot: MarketSnapshot, 
                                   position_data: Dict[str, Any]) -> AIDecisionResult:
        """
        Analyze whether to exit an open position.
        
        Args:
            snapshot: Current market snapshot
            position_data: Open position details (entry_price, size, P&L, etc.)
            
        Returns:
            AIDecisionResult with HOLD or EXIT decision
        """
        
        exit_prompt = f"""
Analyze whether to EXIT the following open position:

Symbol: {snapshot.symbol}
Entry Price: {position_data.get('entry_price')}
Current Price: {snapshot.current_price}
Position Size: {position_data.get('size')}
Current P&L: {position_data.get('pnl')} ({position_data.get('pnl_pct')}%)

Current Market:
Trend: {snapshot.trend}
RSI: {snapshot.rsi.get('5m')} (5m)
Support: {snapshot.support_level}
Resistance: {snapshot.resistance_level}

Decision: Should we HOLD or EXIT this position?
Respond with valid JSON only:
{{
    "action": "HOLD|EXIT",
    "confidence": 0.85,
    "reasoning": "Your reason for holding or exiting"
}}
"""
        
        try:
            response = await self._call_deepseek_api(exit_prompt)
            return self._parse_deepseek_response(response, snapshot)
        except Exception as e:
            LOGGER.error(f"Position exit analysis failed: {e}")
            return AIDecisionResult(
                action="HOLD",
                confidence=0.0,
                reasoning="Could not analyze position"
            )
    
    def get_decision_history(self, limit: int = 100) -> list:
        """Get recent decision history."""
        return self.decision_history[-limit:]
