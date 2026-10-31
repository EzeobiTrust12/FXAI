# 🔑 How to Connect FXPitcher to Your Real OANDA Account

## Step 1: Get Your OANDA Account ID

1. Log in to your OANDA account: https://www.oanda.com/
2. Go to **Account Dashboard**
3. Find your **Account ID** (looks like: `123-456-789-XYZ`)
4. Copy it

## Step 2: Generate OANDA API Token

1. In OANDA dashboard, go to **Settings → API**
2. Or go to: https://www.oanda.com/account/settings/dev
3. Click **Generate Personal Access Token**
4. Give it a name: `FXPitcher`
5. Copy the token (you'll only see it once!)

## Step 3: Update Your .env File

Edit `.env` in the FXPitcher directory:

```bash
OANDA_ACCOUNT_ID=your_account_id_here
OANDA_TOKEN=your_api_token_here
```

**Example:**
```bash
OANDA_ACCOUNT_ID=123-456-789-XYZ
OANDA_TOKEN=abc123def456ghi789jkl
```

## Step 4: Choose Mode

### 🟢 DEMO Mode (Recommended First)
```bash
FXPITCHER_ENV=practice
DEMO_MODE=true
```
- Uses your real account for credentials
- But executes trades as **paper trading** (simulated)
- No real money at risk
- Perfect for testing

### 🔴 LIVE Mode (After Testing)
```bash
FXPITCHER_ENV=live
DEMO_MODE=false
```
- **REAL TRADING** with real money
- Only use after 2+ weeks of DEMO testing
- Start with very small position sizes
- Monitor constantly

## Step 5: Verify Connection

```bash
python quickstart.py
```

Should show:
```
✅ OANDA_ACCOUNT_ID: 123-456-789-XYZ
✅ OANDA_TOKEN: abc123def456...
✅ All dependencies
```

## Step 6: Start Trading

```bash
cd backend
python run_server.py
```

Then visit: http://localhost:8000

---

## ⚠️ Safety Checklist

Before going LIVE:

- [ ] Tested in DEMO mode for 2+ weeks
- [ ] Reviewed all trades in demo
- [ ] Understand risk management settings
- [ ] Know emergency stop procedure
- [ ] Small position sizes planned (0.5% risk per trade)
- [ ] Monitoring system in place
- [ ] .env is secure (never commit to git)

## Risk Settings (in backend/core/risk_engine.py)

Default safe settings:
```python
risk_per_trade = 0.01          # 1% per trade
max_daily_loss = 0.02          # 2% daily max
max_open_positions = 3         # Max 3 trades
emergency_shutdown_loss = 0.20 # Auto-stop at 20%
```

## API Endpoints to Test

Once running, test these:

```bash
# Check health
curl http://localhost:8000/api/health

# Get account info
curl http://localhost:8000/api/account

# Check positions
curl http://localhost:8000/api/positions

# Get performance
curl http://localhost:8000/api/performance
```

---

## Troubleshooting

### "Invalid credentials"
- Verify OANDA_ACCOUNT_ID format (123-456-789-XYZ)
- Verify OANDA_TOKEN is complete (not truncated)
- Regenerate token if unsure

### "Connection refused"
- Check internet connection
- OANDA API might be down (check status)
- Try again in 1 minute

### "No price data"
- Wait 30 seconds for data collection
- Check TRADING_SYMBOLS are valid
- Review logs for errors

---

## What's Different Between DEMO and LIVE?

| Feature | DEMO | LIVE |
|---------|------|------|
| Real credentials | ✅ | ✅ |
| Real market data | ✅ | ✅ |
| Real execution | ❌ | ✅ |
| Real money | ❌ | ✅ |
| Risk | None | Real |
| Testing | ✅ | ❌ |

**Recommendation**: Stay in DEMO for at least 2 weeks before any LIVE trading.

---

**Good luck! Remember: Only risk what you can afford to lose! 🚀**
