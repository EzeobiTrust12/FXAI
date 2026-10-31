"""FXPitcher Decision Validation Engine - The Safety Brain"""
from __future__ import annotations

import logging
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from dataclasses import dataclass

LOGGER = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    """Result of decision validation."""
    approved: bool
    action: str  # The final action: BUY, SELL, WAIT, or REJECT
    reason: str
    modified_params: Dict[str, Any]  # Any parameters modified by risk engine
    risk_score: float  # 0.0 - 1.0
    checks_passed: Dict[str, bool]


class DecisionValidationEngine:
    """
    FXPitcher's Safety Brain - Validates DeepSeek AI decisions.
    
    This is the second tier of the two-brain system:
    1. DeepSeek AI Brain = Intelligence layer (what to do)
    2. Validation Engine = Safety layer (should we really do it)
    
    DeepSeek can recommend, but this engine decides whether to execute.
    """
    
    def __init__(self, max_daily_loss: float = 0.02, 
                 risk_per_trade: float = 0.01,
                 max_positions: int = 3,
                 max_spread: float = 5.0,
                 emergency_shutdown_loss: float = 0.20):
        """
        Initialize validation engine with risk parameters.
        
        Args:
            max_daily_loss: Max loss allowed per day (percentage of balance)
            risk_per_trade: Max risk per individual trade
            max_positions: Max concurrent open positions
            max_spread: Max acceptable spread in pips
            emergency_shutdown_loss: Emergency stop if total loss exceeds this
        """
        self.max_daily_loss = max_daily_loss
        self.risk_per_trade = risk_per_trade
        self.max_positions = max_positions
        self.max_spread = max_spread
        self.emergency_shutdown_loss = emergency_shutdown_loss
        
        # Tracking
        self.daily_pnl = 0.0
        self.daily_reset_time = datetime.utcnow()
        self.trade_history = []
    
    async def validate_decision(self, 
                               ai_decision,  # AIDecisionResult from DeepSeek
                               market_snapshot,  # Current market data
                               account_data: Dict[str, Any],  # Account info
                               open_positions: int = 0,
                               recent_trades: list = None) -> ValidationResult:
        """
        Validate AI decision against safety rules.
        
        Args:
            ai_decision: DeepSeek AI's trading decision
            market_snapshot: Current market conditions
            account_data: Account balance, equity, margin, etc.
            open_positions: Number of currently open positions
            recent_trades: Recent trade results for context
            
        Returns:
            ValidationResult with approval status and reasoning
        """
        
        if recent_trades is None:
            recent_trades = []
        
        # Track all checks
        checks_passed = {}
        reasons = []
        
        # 1. Emergency shutdown check
        checks_passed["emergency_stop"] = self._check_emergency_stop(account_data)
        if not checks_passed["emergency_stop"]:
            return ValidationResult(
                approved=False,
                action="WAIT",
                reason="❌ EMERGENCY: Account loss exceeds shutdown threshold. Trading halted.",
                modified_params={},
                risk_score=1.0,
                checks_passed=checks_passed
            )
        
        # 2. DeepSeek confidence check
        checks_passed["ai_confidence"] = ai_decision.confidence >= 0.55
        if not checks_passed["ai_confidence"]:
            reasons.append(f"AI confidence too low ({ai_decision.confidence:.1%})")
        
        # 3. Daily loss limit check
        daily_loss_pct = self._get_daily_loss_pct(account_data)
        checks_passed["daily_loss"] = daily_loss_pct < self.max_daily_loss
        if not checks_passed["daily_loss"]:
            reasons.append(f"Daily loss limit reached ({daily_loss_pct:.2%})")
        
        # 4. Position limit check
        checks_passed["position_limit"] = open_positions < self.max_positions
        if not checks_passed["position_limit"]:
            reasons.append(f"Max positions reached ({open_positions}/{self.max_positions})")
        
        # 5. Spread check
        spread_pips = (market_snapshot.ask - market_snapshot.bid) * 10000
        checks_passed["spread"] = spread_pips <= self.max_spread
        if not checks_passed["spread"]:
            reasons.append(f"Spread too wide ({spread_pips:.1f} pips > {self.max_spread} limit)")
        
        # 6. Consecutive losses check
        consecutive_losses = self._count_consecutive_losses(recent_trades)
        max_consecutive = 5
        checks_passed["consecutive_losses"] = consecutive_losses < max_consecutive
        if not checks_passed["consecutive_losses"]:
            reasons.append(f"Too many consecutive losses ({consecutive_losses})")
        
        # 7. Risk management check
        checks_passed["risk_acceptable"] = self._validate_risk_setup(
            ai_decision, market_snapshot, account_data
        )
        if not checks_passed["risk_acceptable"]:
            reasons.append("Risk setup not acceptable")
        
        # 8. Action-specific checks
        if ai_decision.action in ["BUY", "SELL"]:
            checks_passed["entry_valid"] = self._validate_entry(
                ai_decision, market_snapshot
            )
            if not checks_passed["entry_valid"]:
                reasons.append("Entry price not optimal")
        
        elif ai_decision.action == "EXIT":
            checks_passed["exit_valid"] = True  # Exit is always valid if decision reached here
        
        # Calculate overall approval
        critical_checks = ["emergency_stop", "daily_loss", "position_limit", "spread"]
        critical_passed = all(checks_passed.get(c, False) for c in critical_checks)
        
        recommendation_passed = checks_passed.get("ai_confidence", False)
        
        # Decision logic
        if not critical_passed:
            approved = False
            action = "WAIT"
            final_reason = "❌ Critical safety check failed: " + "; ".join(reasons)
        elif ai_decision.action == "WAIT":
            approved = True
            action = "WAIT"
            final_reason = "✓ AI recommends waiting"
        elif recommendation_passed and all(checks_passed.values()):
            approved = True
            action = ai_decision.action
            final_reason = f"✓ {ai_decision.action} approved: All checks passed. {ai_decision.reasoning}"
        else:
            approved = False
            action = "WAIT"
            final_reason = f"⚠️ {ai_decision.action} rejected: {'; '.join(reasons)}"
        
        # Calculate risk score
        risk_score = self._calculate_risk_score(checks_passed, ai_decision)
        
        # Record this validation
        self.trade_history.append({
            "timestamp": datetime.utcnow().isoformat(),
            "ai_action": ai_decision.action,
            "ai_confidence": ai_decision.confidence,
            "approved": approved,
            "final_action": action,
            "checks": checks_passed
        })
        
        return ValidationResult(
            approved=approved,
            action=action,
            reason=final_reason,
            modified_params={},
            risk_score=risk_score,
            checks_passed=checks_passed
        )
    
    def _check_emergency_stop(self, account_data: Dict[str, Any]) -> bool:
        """Check if emergency stop should activate."""
        balance = account_data.get("balance", 0)
        equity = account_data.get("equity", balance)
        
        if balance <= 0:
            return False
        
        loss_pct = (balance - equity) / balance
        return loss_pct < self.emergency_shutdown_loss
    
    def _get_daily_loss_pct(self, account_data: Dict[str, Any]) -> float:
        """Calculate daily P&L percentage."""
        # Reset daily tracking if new day
        now = datetime.utcnow()
        if (now - self.daily_reset_time).days >= 1:
            self.daily_pnl = 0.0
            self.daily_reset_time = now
        
        balance = account_data.get("balance", 1)  # Avoid division by zero
        return abs(self.daily_pnl) / balance
    
    def _count_consecutive_losses(self, recent_trades: list) -> int:
        """Count consecutive losing trades."""
        if not recent_trades:
            return 0
        
        count = 0
        for trade in reversed(recent_trades):
            if trade.get("profit", 0) < 0:
                count += 1
            else:
                break
        return count
    
    def _validate_risk_setup(self, ai_decision, market_snapshot, 
                            account_data: Dict[str, Any]) -> bool:
        """Validate risk/reward setup."""
        
        # Skip if no entry/stop levels
        if not ai_decision.entry_price or not ai_decision.stop_loss:
            return True  # Let it through if not specified
        
        # Risk/reward should be reasonable (at least 1:1)
        if ai_decision.take_profit:
            entry = ai_decision.entry_price
            stop = abs(entry - ai_decision.stop_loss)
            profit = abs(ai_decision.take_profit - entry)
            
            if stop == 0:
                return False
            
            ratio = profit / stop
            return ratio >= 1.0  # At least 1:1 risk/reward
        
        return True
    
    def _validate_entry(self, ai_decision, market_snapshot) -> bool:
        """Validate entry price is reasonable."""
        current = market_snapshot.current_price
        entry = ai_decision.entry_price
        
        if not entry:
            return True
        
        # Entry should not be too far from current price (max 100 pips slippage)
        distance = abs(entry - current) * 10000
        return distance <= 100
    
    def _calculate_risk_score(self, checks_passed: Dict[str, bool], 
                             ai_decision) -> float:
        """Calculate overall risk score 0.0-1.0 (1.0 = highest risk)."""
        
        critical = ["emergency_stop", "daily_loss", "position_limit", "spread"]
        critical_score = sum(1 for c in critical if not checks_passed.get(c, False)) / len(critical)
        
        confidence_score = 1.0 - ai_decision.confidence
        
        return (critical_score * 0.7 + confidence_score * 0.3)
    
    def update_daily_pnl(self, pnl: float):
        """Update daily P&L tracking."""
        self.daily_pnl += pnl
        LOGGER.info(f"Daily P&L updated: ${self.daily_pnl:.2f}")
    
    def get_risk_report(self) -> Dict[str, Any]:
        """Get current risk report."""
        return {
            "daily_pnl": self.daily_pnl,
            "max_daily_loss_allowed": f"{self.max_daily_loss:.1%}",
            "risk_per_trade": f"{self.risk_per_trade:.1%}",
            "max_positions": self.max_positions,
            "max_spread_pips": self.max_spread,
            "recent_trades": len(self.trade_history),
            "approval_rate": self._calculate_approval_rate()
        }
    
    def _calculate_approval_rate(self) -> float:
        """Calculate percentage of decisions approved."""
        if not self.trade_history:
            return 0.0
        
        approved = sum(1 for t in self.trade_history if t["approved"])
        return approved / len(self.trade_history)
