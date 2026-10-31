# FXPitcher + DeepSeek + MT5 - Complete Architecture

## 🧠 The Two-Brain Trading System

FXPitcher uses a **two-tier intelligent system**:

```
                    ┌──────────────────────┐
                    │   OANDA / MT5        │
                    │   Market Data        │
                    └──────────┬───────────┘
                              ↓
                    ┌──────────────────────┐
                    │  Market Data Engine  │
                    │  (Indicators, Structure)
                    └──────────┬───────────┘
                              ↓
                    ┌──────────────────────┐
                    │  🤖 DeepSeek AI      │
                    │  "Intelligence Brain"│
                    │  Analyzes: BUY/SELL  │
                    └──────────┬───────────┘
                              ↓
                    ┌──────────────────────┐
                    │  🔒 Validation Engine│
                    │  "Safety Brain"      │
                    │  Approves/Rejects    │
                    └──────────┬───────────┘
                              ↓
                    ┌──────────────────────┐
                    │  Risk Engine         │
                    │  Position Sizing     │
                    └──────────┬───────────┘
                              ↓
                    ┌──────────────────────┐
                    │  Order Executor      │
                    │  OANDA / MT5         │
                    │  Execute Trade       │
                    └──────────────────────┘
```

---

## 🤖 Brain #1: DeepSeek AI - The Intelligence Layer

**What it does:**
- Receives structured market data (indicators, trend, momentum, etc.)
- Analyzes relationships between multiple market conditions
- Recommends: **BUY**, **SELL**, **WAIT**, or **EXIT**
- Provides confidence level and reasoning

**What it CAN'T do:**
- ❌ Execute trades directly
- ❌ Determine position size
- ❌ Validate against safety rules
- ❌ Make final trading decisions

**Example:**
```
Input: Market snapshot for EURUSD
{
  "trend": "Bullish",
  "rsi_5m": 62,
  "macd": "Positive",
  "price_vs_ema20": "Above",
  "support": 1.0800,
  "current_price": 1.0850
}

DeepSeek Analysis:
→ "Multiple bullish indicators aligned"
→ "Price holding above support"
→ "RSI in bullish zone"

Output: BUY EUR/USD
Confidence: 78%
Entry: 1.0850
Stop Loss: 1.0820
Take Profit: 1.0900
```

**File:** `backend/core/deepseek_brain.py`

---

## 🔒 Brain #2: Validation Engine - The Safety Layer

**What it does:**
- Receives DeepSeek's recommendation
- Validates against safety rules
- Checks: Daily loss limits, Position limits, Spread, Risk/reward, Account health
- **APPROVES** or **REJECTS** the trade

**Safety Checks:**
1. **Emergency Stop** - Account loss exceeds 20%? STOP.
2. **Daily Loss Limit** - Lost 2% today? WAIT.
3. **Position Limit** - Already have 3 positions? WAIT.
4. **Spread Check** - Spread > 5 pips? WAIT (bad execution).
5. **Confidence Check** - AI confidence < 55%? REJECT.
6. **Consecutive Losses** - More than 5 losses in a row? WAIT.
7. **Risk/Reward** - At least 1:1 ratio? VALIDATE.

**Example:**
```
DeepSeek says: BUY EUR/USD (78% confidence)

Validation Engine checks:
✓ Emergency stop: OK (account loss 5%)
✓ Daily loss: OK (only -0.5% today)
✓ Positions: OK (2 open, max is 3)
✓ Spread: OK (2.0 pips < 5 limit)
✓ Confidence: OK (78% > 55% threshold)
✓ Consecutive losses: OK (1 loss, max 5)
✓ Risk/reward: OK (1.0850 buy, TP 1.0900, SL 1.0820 = 1:3 ratio)

Result: ✅ APPROVED
Final Action: BUY EUR/USD
```

**File:** `backend/core/decision_validation.py`

---

## 📊 How It Works Step-by-Step

### 1. Data Collection Phase
```python
market_snapshot = await market_data.collect_snapshot("EURUSD")
```
Collects:
- Current bid/ask price
- RSI (5m, 15m, 1h)
- MACD (5m, 15m, 1h)
- EMA 20, 50, 200
- ATR
- Support/Resistance levels
- Trend, Momentum, Volatility
- Account balance, Open positions
- Spread

### 2. AI Analysis Phase
```python
ai_decision = await deepseek_brain.analyze_market(market_snapshot)
```
DeepSeek receives the snapshot and responds:
```json
{
  "action": "BUY",
  "confidence": 0.78,
  "reasoning": "Bullish trend with positive momentum...",
  "entry_price": 1.0850,
  "stop_loss": 1.0820,
  "take_profit": 1.0900,
  "risk_level": "moderate"
}
```

### 3. Validation Phase
```python
validation = await validation_engine.validate_decision(
  ai_decision,
  market_snapshot,
  account_data,
  open_positions
)
```
Engine checks all safety rules and returns:
```json
{
  "approved": true,
  "action": "BUY",
  "reason": "All safety checks passed",
  "risk_score": 0.32,
  "checks_passed": {
    "emergency_stop": true,
    "daily_loss": true,
    "position_limit": true,
    "spread": true,
    "ai_confidence": true,
    "consecutive_losses": true,
    "risk_acceptable": true
  }
}
```

### 4. Execution Phase
If approved:
```python
# Risk engine calculates position size
position_size = risk_engine.calculate_position_size(
  account_balance=10000,
  risk_per_trade=0.01,  # 1% = $100
  stop_loss_distance=30_pips
)

# Order executor sends to broker
trade = await order_executor.send_order(
  symbol="EURUSD",
  type="BUY",
  volume=position_size,
  entry=1.0850,
  stop_loss=1.0820,
  take_profit=1.0900
)
```

If rejected:
```python
# No trade is sent
# Decision is logged
# System waits for next analysis cycle
```

---

## 🔌 MT5 Integration

FXPitcher can connect to your **MetaTrader 5 terminal**.

### Setup

1. **Update .env:**
```env
MT5_ENABLED=true
MT5_LOGIN=5055329764
MT5_PASSWORD=Bt@2WsEs
MT5_SERVER=MetaQuotes-Demo
```

2. **Keep MT5 running** on your PC with demo account logged in

3. **FXPitcher connects via bridge:**
```python
mt5_bridge = MT5Bridge(login, password, server)
await mt5_bridge.connect()
```

### What MT5 Bridge Provides

- ✅ Real-time bid/ask prices
- ✅ Historical candles (OHLC)
- ✅ Account information (balance, equity, margin)
- ✅ Open positions monitoring
- ✅ Send BUY/SELL orders
- ✅ Close positions with stop-loss/take-profit

**File:** `backend/core/mt5_bridge.py`

---

## ⚙️ DeepSeek API Setup

### 1. Get API Key
1. Go to https://platform.deepseek.com/api_keys
2. Create new API key
3. Copy the key

### 2. Update .env
```env
DEEPSEEK_API_KEY=sk_your_key_here
AI_PROVIDER=deepseek
AI_MODEL=deepseek-chat
```

### 3. Example: Call DeepSeek
```python
from backend.core.deepseek_brain import DeepSeekBrain, MarketSnapshot

brain = DeepSeekBrain(api_key="sk_xxx")

decision = await brain.analyze_market(market_snapshot)
print(f"AI says: {decision.action}")
print(f"Confidence: {decision.confidence:.1%}")
print(f"Reason: {decision.reasoning}")
```

---

## 🚀 Running the Complete System

### Step 1: Update Configuration
Edit `.env`:
```env
MT5_ENABLED=true
MT5_LOGIN=5055329764
MT5_PASSWORD=Bt@2WsEs
MT5_SERVER=MetaQuotes-Demo
DEEPSEEK_API_KEY=sk_your_deepseek_key
AI_PROVIDER=deepseek
```

### Step 2: Install Dependencies
```bash
pip install -r requirements.txt
pip install MetaTrader5  # For MT5 support
```

### Step 3: Start the Server
```bash
python webserver.py  # Web dashboard
```

In another terminal:
```bash
cd backend
python run_server.py  # Trading bot + API
```

### Step 4: Monitor Dashboard
Open browser: `http://localhost:8000/`

---

## 📈 Decision Tracking

Every decision is logged and tracked:

```
Decision History:
├─ 2024-01-15 10:30:15
│  ├─ Symbol: EURUSD
│  ├─ AI: BUY (78% confidence)
│  ├─ Approved: ✅ YES
│  └─ Executed: BUY 0.1 lot @ 1.0850
│
├─ 2024-01-15 10:35:42
│  ├─ Symbol: GBPUSD
│  ├─ AI: SELL (42% confidence)
│  ├─ Approved: ❌ NO (confidence < 55%)
│  └─ Action: WAIT
```

Access via:
```python
performance = strategy.get_performance_summary()
print(performance["recent_decisions"])
```

---

## 🛡️ Safety Features

### Daily Loss Limit
```
If daily loss > 2% of account balance
→ STOP TRADING
→ ALERT USER
→ Resume next day
```

### Position Limits
```
Max 3 concurrent positions
→ AI can recommend BUY
→ But validation REJECTS if already 3 open
→ Must close 1 first
```

### Emergency Shutdown
```
If account loss > 20% total
→ ALL TRADING STOPS
→ USER MUST REVIEW & RESET
→ Prevents catastrophic losses
```

### Spread Protection
```
If bid/ask spread > 5 pips
→ DO NOT TRADE
→ Market is too volatile/illiquid
→ Wait for better conditions
```

---

## 🔄 The Complete Loop

Every 60 seconds (configurable):

```
1. Collect market data for all symbols
2. For each symbol:
   a. Send to DeepSeek AI for analysis
   b. Get recommendation (BUY/SELL/WAIT/EXIT)
   c. Validate against safety rules
   d. If approved: Execute trade
   e. Store decision in database
3. Monitor open positions
4. Check exit conditions
5. Update dashboard
6. Repeat
```

---

## 📊 Performance Tracking

DeepSeek improves over time by:

1. **Storing all decisions** - What AI recommended vs what actually happened
2. **Analyzing win/loss patterns** - Which recommendations work best
3. **Feedback loop** - Use performance data to refine prompts
4. **A/B testing** - Test different strategies safely in demo

Example:
```
AI Accuracy Report:
├─ BUY recommendations: 42 total, 28 won (66% win rate) ✅
├─ SELL recommendations: 35 total, 18 won (51% win rate) ⚠️
└─ WAIT recommendations: 103 total, 0 trades (100% avoidance) ✅
```

---

## ⚡ Performance Considerations

- **Market Data Collection:** 2-5 seconds
- **DeepSeek API Call:** 2-8 seconds
- **Validation & Checks:** < 1 second
- **Order Execution:** 1-3 seconds
- **Total Cycle Time:** ~10-15 seconds

For faster trading, adjust `POLL_INTERVAL` in `.env`

---

## 🐛 Troubleshooting

### DeepSeek Not Responding
```
Error: "DeepSeek API not available"
→ Check DEEPSEEK_API_KEY in .env
→ Check internet connection
→ Check API quota/limits
```

### MT5 Connection Failed
```
Error: "MT5 initialization failed"
→ MT5 terminal must be open with demo account
→ Check MT5_LOGIN, MT5_PASSWORD, MT5_SERVER
→ Ensure "Allow Expert Advisors" is enabled in MT5
```

### High Spread
```
Warning: "Spread too wide (12.5 pips > 5 limit)"
→ Market is illiquid
→ Trading hours are off-peak
→ Broker spreads are high at this time
→ System will WAIT for better conditions
```

---

## 📚 Files Reference

| File | Purpose |
|------|---------|
| `backend/core/deepseek_brain.py` | AI analysis engine |
| `backend/core/decision_validation.py` | Safety validation engine |
| `backend/core/mt5_bridge.py` | MT5 terminal connection |
| `backend/core/integrated_ai_strategy.py` | Complete workflow orchestration |
| `backend/config.py` | Configuration management |
| `.env` | Credentials and settings |
| `webserver.py` | Web dashboard server |

---

## 🎯 Next Steps

1. ✅ Get DeepSeek API key
2. ✅ Update .env with credentials
3. ✅ Open MT5 demo account (you did this!)
4. ✅ Run the web server
5. ✅ Monitor dashboard
6. ✅ Test in DEMO mode for 2+ weeks
7. ✅ Review performance data
8. ✅ Only switch to LIVE after thorough testing

---

**Remember:** FXPitcher + DeepSeek doesn't predict the future perfectly. It provides intelligent recommendations with safety guardrails. The key is consistent testing, monitoring, and continuous improvement.

**Trade smart. Trade safe. Let the brains work together.** 🧠🤖🔒
