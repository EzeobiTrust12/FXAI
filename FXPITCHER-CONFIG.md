# FXPitcher Configuration Guide

## Environment Setup

Create a `.env` file in the project root:

```bash
# === BROKER CONFIGURATION ===
FXPITCHER_BROKER=oanda
FXPITCHER_ENV=practice        # 'practice' or 'live'
OANDA_ACCOUNT_ID=your_account_id
OANDA_TOKEN=your_api_token

# === TRADING CONFIGURATION ===
TRADING_SYMBOLS=EUR_USD,GBP_USD,USD_JPY
POLL_INTERVAL=60              # seconds between checks
DEMO_MODE=true                # true for demo, false for paper trading

# === AI CONFIGURATION ===
AI_PROVIDER=local             # 'local' or 'openai'
OPENAI_API_KEY=               # Only needed if using OpenAI

# === RISK CONFIGURATION ===
# These can be overridden in code if needed
# Default values are used if not specified

# === LOGGING ===
LOG_LEVEL=INFO                # DEBUG, INFO, WARNING, ERROR, CRITICAL
```

## OANDA Configuration

### Step 1: Create OANDA Account

1. Go to https://www.oanda.com/
2. Sign up for a practice account (free)
3. Once confirmed, log in to your account

### Step 2: Generate API Token

1. In your OANDA account, go to Account Settings → Manage Accounts
2. Look for "API" or "Developer Options"
3. Create a new Personal Access Token
4. Copy the token (you'll only see it once)

### Step 3: Get Account ID

1. In OANDA dashboard, find your account ID
2. It's in format like: 123-ABC-456-XYZ

### Step 4: Update .env

```bash
OANDA_ACCOUNT_ID=123-ABC-456-XYZ
OANDA_TOKEN=paste_your_token_here
```

## Trading Configuration

### Symbols

Supported symbols (OANDA Practice):
- EUR_USD (most liquid)
- GBP_USD
- USD_JPY
- USD_CHF
- AUD_USD
- NZD_USD
- EUR_GBP
- EUR_JPY

Example:
```bash
TRADING_SYMBOLS=EUR_USD,GBP_USD
```

### Poll Interval

How often to check for trading signals (in seconds):

```bash
POLL_INTERVAL=60   # Check every 60 seconds (recommended)
POLL_INTERVAL=30   # Check every 30 seconds (more active)
```

Lower values = more frequent checks = higher CPU usage

### Demo vs Live

**Demo/Paper Mode** (RECOMMENDED for testing):
```bash
DEMO_MODE=true
```

- Paper trading with simulated execution
- Real market data
- No real money at risk
- Perfect for testing

**Live Mode** (ONLY after thorough testing):
```bash
DEMO_MODE=false
FXPITCHER_ENV=live
```

⚠️ **WARNING**: Only use live mode after:
1. Testing in demo for at least 1 week
2. Backtesting shows consistent profits
3. Small position sizes only
4. Complete understanding of risk

## AI Configuration

### Local Strategy (Default)

No configuration needed. Uses built-in rule-based strategy.

```bash
AI_PROVIDER=local
```

Advantages:
- No API key needed
- No latency
- Faster analysis
- Completely private

### OpenAI Integration

For advanced AI-powered trading analysis:

```bash
AI_PROVIDER=openai
OPENAI_API_KEY=sk-your_api_key_here
```

How to get OpenAI API key:
1. Go to https://platform.openai.com/
2. Sign up / log in
3. Go to API Keys
4. Create new secret key
5. Copy and paste in .env

Cost: ~$0.01-0.10 per analysis depending on model

## Risk Management

Configure in `backend/core/risk_engine.py`:

```python
class RiskConfig:
    risk_per_trade = 0.01          # Risk 1% per trade
    max_daily_loss = 0.02          # Stop at -2% daily
    max_open_positions = 3         # Maximum 3 concurrent trades
    max_position_size = 1000000    # Max 1M units
    max_consecutive_losses = 5     # Stop after 5 losses
    emergency_shutdown_loss = 0.20 # Auto-close all at -20%
```

### Conservative Setup (Recommended for beginners)

```python
class RiskConfig:
    risk_per_trade = 0.005         # 0.5% per trade
    max_daily_loss = 0.01          # Stop at -1% daily
    max_open_positions = 1         # Only 1 trade at a time
    max_position_size = 100000     # Max 100k units
```

### Aggressive Setup (For experienced traders)

```python
class RiskConfig:
    risk_per_trade = 0.02          # 2% per trade
    max_daily_loss = 0.05          # Stop at -5% daily
    max_open_positions = 5         # Up to 5 trades
    max_position_size = 1000000    # 1M units
```

## Running the Bot

### Option 1: Integrated Server (Recommended)

Runs both trading bot and API server:

```bash
cd backend
python run_server.py
```

Output:
```
FXPitcher Trading Bot + API Server v1.0
✓ Broker config valid
✓ Bot initialized
Starting services...
INFO:fxpitcher:FXPitcher started in DEMO mode
```

### Option 2: Just the Bot

Trading bot only (no API):

```bash
cd backend
python main.py
```

### Option 3: Just the API

Start trading bot in separate process, then API:

```bash
python run_server.py &
# Bot starts and runs in background
```

## Monitoring

### Check Bot Status

```bash
curl http://localhost:8000/api/health
```

Response:
```json
{
  "status": "healthy",
  "bot_running": true,
  "bot_mode": "DEMO",
  "timestamp": "2026-09-01T12:00:00Z"
}
```

### View Open Positions

```bash
curl http://localhost:8000/api/positions
```

### Get Performance Metrics

```bash
curl http://localhost:8000/api/performance
```

### Check Account

```bash
curl http://localhost:8000/api/account
```

## Logs

Bot logs to console and file:

```bash
# Follow live logs
tail -f FXPitcher.log

# Search for errors
grep ERROR FXPitcher.log

# View trades
grep TRADE FXPitcher.log
```

## Troubleshooting

### "Invalid broker configuration"

- Check OANDA_ACCOUNT_ID is set
- Check OANDA_TOKEN is set
- Verify values don't have extra spaces

### "Connection refused"

- Check internet connection
- OANDA might be down (check status page)
- Firewall blocking connection

### "No price data"

- Wait 30 seconds for market data to populate
- Check market is not closed
- Verify symbol is supported by OANDA

### Bot making no trades

- Check AI_PROVIDER is set correctly
- Verify risk settings allow trades
- Review logs for signal generation

## Advanced Configuration

### Custom Broker (MT5)

See `backend/core/broker_interface.py` - implement `BrokerInterface`

### Custom Strategy

Create new AI provider in `backend/core/strategy_engine.py`

### Custom Database

Change in `backend/core/models.py` - Database class handles SQLite

### Performance Tuning

- Increase POLL_INTERVAL for less CPU usage
- Decrease for more frequent trading opportunities
- Adjust risk settings based on account size

## Security Checklist

Before going live:

- [ ] .env file created (never commit it)
- [ ] OANDA token from secure API key generation
- [ ] No secrets in code/logs
- [ ] Demo mode tested for 1+ weeks
- [ ] Risk limits reviewed and appropriate
- [ ] Notifications set up (optional)
- [ ] Backup of important data
- [ ] Emergency procedures documented

## Support

- Check logs for detailed error messages
- Review bot status via API health check
- Verify configuration with test endpoint
- Monitor performance metrics regularly

---

**Remember**: Start small, test thoroughly, scale gradually.
