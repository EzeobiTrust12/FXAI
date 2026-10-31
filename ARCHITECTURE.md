# FXPitcher System Architecture

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    MARKET DATA SOURCES                       │
│                    (OANDA REST API)                          │
└─────────────────────┬───────────────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────────────┐
│              MARKET DATA ENGINE                              │
│  • Price Collection (Bid/Ask/Spread)                         │
│  • Candle Building & Aggregation                             │
│  • Technical Indicators (RSI, MACD, ATR, Bollinger)          │
│  • Trend & Support/Resistance Detection                      │
│  • Real-time Volatility Calculation                          │
└─────────────────────┬───────────────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────────────┐
│              STRATEGY ENGINE (AI BRAIN)                      │
│  • Local Rule-Based Strategy (Default)                       │
│  • OpenAI GPT Integration (Optional)                         │
│  • Multi-Timeframe Analysis (1H, 4H, 1D)                     │
│  • Market Regime Detection                                   │
│  • Output: BUY / SELL / WAIT Decision                        │
│  • Confidence Score (0.0-1.0)                                │
│  • Recommended SL/TP Levels                                  │
└─────────────────────┬───────────────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────────────┐
│              DECISION VALIDATION ENGINE                      │
│  • Strategy Rules Check                                      │
│  • Risk Limits Validation                                    │
│  • Account Balance Check                                     │
│  • Margin Level Check                                        │
│  • Position Limits Check                                     │
│                                                              │
│                    Decision: APPROVE/REJECT                  │
└─────────┬───────────────────────────────────┬───────────────┘
          │                                   │
       REJECT                              APPROVE
          │                                   │
          ▼                                   ▼
   ┌──────────────┐              ┌──────────────────────────┐
   │ LOG & SKIP   │              │ RISK ENGINE              │
   │              │              │ • Position Sizing        │
   └──────────────┘              │ • SL/TP Validation       │
                                 │ • Stop Loss Distance     │
                                 │ • Take Profit Ratio      │
                                 └──────────┬───────────────┘
                                            │
                                            ▼
                                 ┌──────────────────────┐
                                 │ ORDER EXECUTOR       │
                                 │ • Create Order       │
                                 │ • Duplicate Check    │
                                 │ • Submit to Broker   │
                                 │ • Track Latency      │
                                 └──────────┬───────────┘
                                            │
                                            ▼
                        ┌───────────────────────────────────┐
                        │  BROKER (OANDA)                   │
                        │  REST API Execution               │
                        └───────────────┬───────────────────┘
                                        │
                                        ▼
                        ┌───────────────────────────────────┐
                        │  POSITION OPENED                  │
                        │  • Entry Price Confirmed          │
                        │  • P&L Tracking Begins            │
                        └───────────────┬───────────────────┘
                                        │
                                        ▼
                        ┌───────────────────────────────────┐
                        │  POSITION MANAGER                 │
                        │  • Real-Time P&L Updates          │
                        │  • SL/TP Hit Detection            │
                        │  • Trailing Stop Monitoring       │
                        └───────────────┬───────────────────┘
                                        │
                ┌───────────┬───────────┼───────────┬───────────┐
                │           │           │           │           │
             S/L Hit    TP Hit    Manual Exit   Time-based   AI Signal
                │           │           │           │           │
                ▼           ▼           ▼           ▼           ▼
        ┌───────────────────────────────────────────────────────┐
        │  POSITION CLOSER                                      │
        │  • Determine Exit Price (Bid/Ask)                     │
        │  • Calculate Final P&L                                │
        │  • Record Close Reason                                │
        └───────────────┬─────────────────────────────────────┘
                        │
                        ▼
        ┌───────────────────────────────────────────────────────┐
        │  DATABASE PERSISTENCE                                │
        │  • Save Trade Record                                  │
        │  • Update Performance Metrics                         │
        │  • Log Trade Analytics                                │
        └───────────────┬─────────────────────────────────────┘
                        │
                        ▼
        ┌───────────────────────────────────────────────────────┐
        │  PERFORMANCE ANALYTICS & AI FEEDBACK                 │
        │  • Win/Loss Tracking                                  │
        │  • Profit Factor Calculation                          │
        │  • Drawdown Analysis                                  │
        │  • Strategy Effectiveness Review                      │
        │  • Feedback to Strategy Engine                        │
        └───────────────────────────────────────────────────────┘

```

## Component Dependencies

```
fxpitcher.py (Main Orchestrator)
    ├── broker_interface.py (OANDA API)
    ├── market_data.py (Price & Indicators)
    ├── strategy_engine.py (AI Analysis)
    │   └── LocalStrategyProvider / OpenAIProvider
    ├── risk_engine.py (Risk Validation)
    │   └── RiskConfig
    ├── order_executor.py (Order Placement)
    ├── position_manager.py (Position Lifecycle)
    └── models.py (Data Models & DB)
        └── Database (SQLite)

api_server.py (REST API)
    ├── fxpitcher.py (Bot instance)
    ├── config.py (Configuration)
    └── security.py (Auth & Validation)

utils.py (Utilities)
    ├── NotificationManager
    ├── HealthCheck
    ├── RateLimiter
    ├── RetryPolicy
    ├── PerformanceMonitor
    └── DataValidator

security.py (Security)
    ├── SecretManager
    ├── AccessControl
    ├── InputSanitizer
    └── AuditLogger

backtesting.py (Backtesting)
    └── Uses models.py & broker_interface.py

run_server.py (Server Runner)
    ├── fxpitcher.py
    ├── api_server.py
    ├── config.py
    └── utils.py
```

## Data Flow Examples

### Example 1: Trade Execution Flow

```
1. Market Data Received (EUR_USD: Bid=1.08500, Ask=1.08510)
                    ↓
2. Strategy Analysis (Local or OpenAI)
   - Trend: UPTREND
   - RSI: 35 (oversold)
   - MACD: Bullish crossover
   - Recommendation: BUY
   - Confidence: 0.75
   - Suggested SL: 1.08000
   - Suggested TP: 1.09500
                    ↓
3. Risk Validation Check
   - Daily loss? No
   - Max positions? No (1 < 3)
   - Position size valid? Yes
   - SL placement valid? Yes
   - TP placement valid? Yes
   → APPROVED
                    ↓
4. Risk Engine Calculations
   - Account Balance: $10,000
   - Risk per trade: 1% = $100
   - SL distance: 50 pips = 0.005
   - Position size: 100,000 / 50 = 20,000 units
                    ↓
5. Order Submission
   - Order ID: order_abc123
   - Symbol: EUR_USD
   - Side: BUY
   - Units: 20,000
   - SL: 1.08000
   - TP: 1.09500
   - Submitted to OANDA
                    ↓
6. Execution Confirmation
   - Filled at: 1.08505
   - Latency: 245ms
   - Position opened: pos_xyz789
                    ↓
7. Position Monitoring
   - P&L updated every tick
   - SL/TP hit detection active
   - Trailing stop ready
                    ↓
8. Position Close (TP Hit)
   - Price reached 1.09500
   - Closing at take profit
   - Final P&L: +$1,995
   - Trade result: WIN
   - Recorded in database
```

### Example 2: Risk Management Trigger

```
Current Account: $10,000
Daily Loss So Far: -1.5%
New Trade Opportunity: EUR_USD (Estimated max loss: 1.2%)

Risk Check:
  Daily loss (1.5%) + New max loss (1.2%) = 2.7%
  Max daily limit: 2%
  
Result: REJECTED
Reason: "Daily loss limit exceeded"
Action: Trade not submitted, continues monitoring
```

### Example 3: Emergency Shutdown

```
Account Started: $10,000
Current Balance: $7,950 (Loss: 20.5%)

Emergency Threshold Check:
  Loss (20.5%) > Emergency Limit (20%)
  
Triggered Actions:
  1. Cancel all pending orders
  2. Close all open positions immediately
  3. Set mode to STOPPED
  4. Log critical event
  5. Send notification (if configured)
  6. Cease all trading
  
Bot Status: EMERGENCY STOPPED
```

## Database Schema

```
accounts                     positions
├── account_id (PK)         ├── id (PK)
├── balance                 ├── symbol
├── equity                  ├── side (BUY/SELL)
├── margin_used             ├── units
├── margin_available        ├── entry_price
├── margin_level            ├── current_price
├── open_positions          ├── stop_loss
└── last_updated            ├── take_profit
                            ├── status
orders                      ├── opened_at
├── id (PK)                 ├── closed_at
├── symbol                  ├── profit_loss
├── side                    ├── profit_loss_pct
├── units                   └── trailing_stop_enabled
├── entry_price
├── stop_loss               trades
├── take_profit             ├── id (PK)
├── status                  ├── symbol
├── broker_order_id         ├── side
├── created_at              ├── units
└── execution_latency_ms    ├── entry_price
                            ├── exit_price
candles                     ├── profit_loss
├── timestamp (UK)          ├── profit_loss_pct
├── timeframe (UK)          ├── result (WIN/LOSS)
├── symbol (UK)             ├── opened_at
├── open                    └── closed_at
├── high
├── low                     ai_decisions
├── close                   ├── timestamp
└── volume                  ├── symbol
                            ├── decision (BUY/SELL/WAIT)
                            ├── confidence
                            ├── market_regime
                            └── recommended_sl/tp

risk_events                 system_logs
├── timestamp               ├── timestamp
├── event_type              ├── level (INFO/WARNING/ERROR)
├── severity                ├── component
├── description             └── message
└── action_taken
```

## Configuration Hierarchy

```
Environment Variables (.env)
        ↓
config.py loads & validates
        ↓
Broker Settings
├── OANDA_ACCOUNT_ID
├── OANDA_TOKEN
└── FXPITCHER_ENV (practice/live)
        ↓
Trading Settings
├── TRADING_SYMBOLS
├── POLL_INTERVAL
└── DEMO_MODE
        ↓
AI Settings
├── AI_PROVIDER (local/openai)
├── OPENAI_API_KEY
└── AI_MODEL
        ↓
Risk Settings (in code)
├── risk_per_trade
├── max_daily_loss
├── max_open_positions
└── emergency_shutdown_loss
```

## Security Architecture

```
User Input
    ↓
Input Sanitization
├── Symbol validation (EUR_USD format)
├── Integer bounds checking
├── Float range validation
└── JSON key whitelisting
    ↓
API Key Validation
├── Check API key exists
├── Verify permissions
└── Rate limit check
    ↓
Database Operation
├── Use parameterized queries
├── Transaction support
└── Audit log all operations
    ↓
Secret Handling
├── Redact in logs
├── Hash passwords with salt
├── Never log API keys
└── Use environment variables only
```

---

This architecture ensures FXPitcher operates safely, efficiently, and with complete audit trails for all trading activity.
