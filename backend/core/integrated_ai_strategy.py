"""Integrated AI Strategy Engine - Combines DeepSeek Brain + Validation Engine"""
from __future__ import annotations

import asyncio
import logging
from typing import Optional, Dict, Any

from .deepseek_brain import DeepSeekBrain, MarketSnapshot, AIDecisionResult
from .decision_validation import DecisionValidationEngine, ValidationResult
from .market_data import MarketDataEngine
from .models import Database

LOGGER = logging.getLogger(__name__)


class IntegratedAIStrategy:
    """
    The complete FXPitcher Brain System:
    
    ```
    Market Data Engine
            ↓
    [Collect Market Snapshot]
            ↓
    DeepSeek AI Brain
    [BUY/SELL/WAIT decision]
            ↓
    Decision Validation Engine
    [Safety checks, risk validation]
            ↓
    Action: APPROVE/REJECT
    ```
    """
    
    def __init__(self, 
                 deepseek_api_key: str,
                 market_data_engine: MarketDataEngine,
                 database: Database,
                 risk_config: Dict[str, Any] = None):
        """
        Initialize integrated AI strategy.
        
        Args:
            deepseek_api_key: DeepSeek API key for AI brain
            market_data_engine: Engine for collecting market data
            database: Database for storing decisions and trade history
            risk_config: Risk management configuration
        """
        
        # Initialize the two brains
        self.ai_brain = DeepSeekBrain(deepseek_api_key)
        
        self.validation_engine = DecisionValidationEngine(
            max_daily_loss=risk_config.get("max_daily_loss", 0.02) if risk_config else 0.02,
            risk_per_trade=risk_config.get("risk_per_trade", 0.01) if risk_config else 0.01,
            max_positions=risk_config.get("max_positions", 3) if risk_config else 3,
        )
        
        self.market_data = market_data_engine
        self.db = database
        
        # Decision history
        self.recent_decisions = []
    
    async def analyze_and_decide(self, 
                                symbol: str,
                                account_data: Dict[str, Any],
                                open_positions: int = 0) -> ValidationResult:
        """
        Complete trading decision workflow.
        
        1. Collect market snapshot
        2. Ask DeepSeek AI for recommendation
        3. Validate decision with safety checks
        4. Return final decision
        
        Args:
            symbol: Trading symbol (e.g., "EURUSD")
            account_data: Current account information
            open_positions: Number of open positions
            
        Returns:
            ValidationResult with final trading decision
        """
        
        try:
            LOGGER.info(f"🧠 Starting AI analysis for {symbol}...")
            
            # Step 1: Collect market snapshot
            LOGGER.debug(f"📊 Collecting market data for {symbol}...")
            snapshot = await self._collect_market_snapshot(symbol, account_data)
            
            if not snapshot:
                LOGGER.warning(f"Could not collect market data for {symbol}")
                return ValidationResult(
                    approved=False,
                    action="WAIT",
                    reason="Failed to collect market data",
                    modified_params={},
                    risk_score=0.5,
                    checks_passed={"data_collection": False}
                )
            
            # Step 2: Ask DeepSeek AI Brain for decision
            LOGGER.debug(f"🤖 Consulting DeepSeek AI...")
            ai_decision = await self.ai_brain.analyze_market(snapshot)
            
            LOGGER.info(
                f"🤖 AI Decision: {ai_decision.action} "
                f"(Confidence: {ai_decision.confidence:.1%})"
            )
            LOGGER.debug(f"   Reasoning: {ai_decision.reasoning}")
            
            # Step 3: Validate decision with safety engine
            LOGGER.debug(f"🔒 Running safety validation...")
            recent_trades = self.db.get_recent_trades(limit=20)
            
            validation_result = await self.validation_engine.validate_decision(
                ai_decision=ai_decision,
                market_snapshot=snapshot,
                account_data=account_data,
                open_positions=open_positions,
                recent_trades=recent_trades
            )
            
            LOGGER.info(
                f"✓ Final Decision: {validation_result.action} "
                f"{'✅ APPROVED' if validation_result.approved else '❌ REJECTED'}"
            )
            LOGGER.info(f"   Reason: {validation_result.reason}")
            
            # Store decision
            self._store_decision(symbol, ai_decision, validation_result)
            
            return validation_result
        
        except Exception as e:
            LOGGER.error(f"Analysis error: {e}", exc_info=True)
            return ValidationResult(
                approved=False,
                action="WAIT",
                reason=f"Analysis error: {str(e)}",
                modified_params={},
                risk_score=1.0,
                checks_passed={"error": False}
            )
    
    async def _collect_market_snapshot(self, symbol: str, 
                                       account_data: Dict[str, Any]) -> Optional[MarketSnapshot]:
        """Collect comprehensive market snapshot for AI analysis."""
        
        try:
            # Get current price
            price_data = await self.market_data.get_current_price(symbol)
            if not price_data:
                return None
            
            # Get indicators (5m, 15m, 1h)
            indicators_5m = await self.market_data.calculate_indicators(symbol, "M5")
            indicators_15m = await self.market_data.calculate_indicators(symbol, "M15")
            indicators_1h = await self.market_data.calculate_indicators(symbol, "H1")
            
            # Get support/resistance
            support, resistance = await self.market_data.get_support_resistance(symbol)
            
            # Get trend
            trend = await self._determine_trend(symbol, indicators_1h)
            
            # Create snapshot
            snapshot = MarketSnapshot(
                symbol=symbol,
                timestamp=price_data.get("time", "").isoformat(),
                current_price=price_data.get("current", 0.0),
                bid=price_data.get("bid", 0.0),
                ask=price_data.get("ask", 0.0),
                
                timeframes={
                    "5m": indicators_5m or {},
                    "15m": indicators_15m or {},
                    "1h": indicators_1h or {}
                },
                
                rsi={
                    "5m": indicators_5m.get("rsi", 50) if indicators_5m else 50,
                    "15m": indicators_15m.get("rsi", 50) if indicators_15m else 50,
                    "1h": indicators_1h.get("rsi", 50) if indicators_1h else 50
                },
                
                macd={
                    "5m": indicators_5m.get("macd", {}) if indicators_5m else {},
                    "15m": indicators_15m.get("macd", {}) if indicators_15m else {},
                    "1h": indicators_1h.get("macd", {}) if indicators_1h else {}
                },
                
                ema_20=indicators_5m.get("ema_20", 0.0) if indicators_5m else 0.0,
                ema_50=indicators_5m.get("ema_50", 0.0) if indicators_5m else 0.0,
                ema_200=indicators_1h.get("ema_200", 0.0) if indicators_1h else 0.0,
                atr=indicators_1h.get("atr", 0.0) if indicators_1h else 0.0,
                
                support_level=support or 0.0,
                resistance_level=resistance or 0.0,
                trend=trend,
                momentum=self._assess_momentum(indicators_5m, indicators_15m),
                volatility=self._assess_volatility(indicators_1h),
                
                spread=(price_data.get("ask", 0.0) - price_data.get("bid", 0.0)),
                account_balance=account_data.get("balance", 0.0),
                open_positions=account_data.get("open_positions", 0),
                recent_performance=self.db.get_recent_performance()
            )
            
            return snapshot
        
        except Exception as e:
            LOGGER.error(f"Failed to collect market snapshot: {e}")
            return None
    
    def _determine_trend(self, symbol: str, indicators: Dict[str, Any]) -> str:
        """Determine market trend from indicators."""
        if not indicators:
            return "Neutral"
        
        ema_20 = indicators.get("ema_20", 0)
        ema_50 = indicators.get("ema_50", 0)
        ema_200 = indicators.get("ema_200", 0)
        
        # Price above all EMAs = Bullish
        # Price below all EMAs = Bearish
        # Otherwise = Neutral
        
        return "Bullish" if (ema_20 > ema_50 > ema_200) else \
               "Bearish" if (ema_20 < ema_50 < ema_200) else \
               "Neutral"
    
    def _assess_momentum(self, ind_5m: Dict, ind_15m: Dict) -> str:
        """Assess market momentum."""
        if not ind_5m or not ind_15m:
            return "Weak"
        
        macd_5m = ind_5m.get("macd", {})
        macd_15m = ind_15m.get("macd", {})
        
        strength = 0
        
        # Check if MACD histogram is positive
        if macd_5m.get("histogram", 0) > 0:
            strength += 1
        if macd_15m.get("histogram", 0) > 0:
            strength += 1
        
        return "Strong" if strength >= 2 else \
               "Moderate" if strength >= 1 else \
               "Weak"
    
    def _assess_volatility(self, indicators: Dict[str, Any]) -> str:
        """Assess market volatility from ATR."""
        if not indicators:
            return "Medium"
        
        atr = indicators.get("atr", 0.01)
        
        return "High" if atr > 0.02 else \
               "Low" if atr < 0.005 else \
               "Medium"
    
    def _store_decision(self, symbol: str, ai_decision: AIDecisionResult, 
                       validation: ValidationResult):
        """Store decision in database for analysis."""
        try:
            self.db.store_decision({
                "symbol": symbol,
                "ai_action": ai_decision.action,
                "ai_confidence": ai_decision.confidence,
                "ai_reasoning": ai_decision.reasoning,
                "approved": validation.approved,
                "final_action": validation.action,
                "validation_reason": validation.reason,
                "risk_score": validation.risk_score,
                "checks": validation.checks_passed
            })
            
            self.recent_decisions.append({
                "symbol": symbol,
                "ai_decision": ai_decision.action,
                "final_decision": validation.action,
                "approved": validation.approved
            })
        except Exception as e:
            LOGGER.warning(f"Failed to store decision: {e}")
    
    def get_performance_summary(self) -> Dict[str, Any]:
        """Get AI strategy performance summary."""
        return {
            "recent_decisions": self.recent_decisions[-20:],
            "ai_brain_status": "healthy" if self.ai_brain.available else "unavailable",
            "decision_approval_rate": self.validation_engine._calculate_approval_rate(),
            "risk_report": self.validation_engine.get_risk_report()
        }
