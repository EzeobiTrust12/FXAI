# FXPitcher + DeepSeek + MT5 - Quick Start Checklist

## ✅ Setup Checklist

### Phase 1: Configuration (5 minutes)

- [ ] **1. Get DeepSeek API Key**
  - Visit: https://platform.deepseek.com/api_keys
  - Create new API key
  - Copy the full key (starts with `sk_`)

- [ ] **2. Update .env File**
  - Open: `.env`
  - Find: `DEEPSEEK_API_KEY=your_deepseek_api_key_here`
  - Replace with your actual API key
  - Save file

- [ ] **3. Verify MT5 Settings**
  - Open: `.env`
  - Verify:
    ```
    MT5_ENABLED=true
    MT5_LOGIN=5055329764
    MT5_PASSWORD=Bt@2WsEs
    MT5_SERVER=MetaQuotes-Demo
    ```

### Phase 2: System Setup (10 minutes)

- [ ] **4. Install Python Dependencies**
  ```bash
  pip install -r requirements.txt
  pip install MetaTrader5 requests
  ```

- [ ] **5. Verify Python Version**
  ```bash
  python --version  # Should be 3.8 or higher
  ```

- [ ] **6. Open MT5 Demo Account**
  - Launch MetaTrader 5
  - Login with: `5055329764` / `Bt@2WsEs`
  - Server: `MetaQuotes-Demo`
  - Keep it **RUNNING** in background
  - Do NOT close it while trading

### Phase 3: Start the System (5 minutes)

- [ ] **7. Start Web Server**
  - Terminal 1:
  ```bash
  cd c:\Users\HomePC\SOCIAL NETWORKING\FXAI
  python webserver.py
  ```
  - Wait for: `📊 Server running on: http://localhost:8000`

- [ ] **8. Start Trading Bot**
  - Terminal 2:
  ```bash
  cd c:\Users\HomePC\SOCIAL NETWORKING\FXAI\backend
  python run_server.py
  ```
  - Wait for: `✓ Bot initialized`

- [ ] **9. Open Dashboard**
  - Browser: http://localhost:8000/
  - Should show login screen

### Phase 4: Testing (15 minutes)

- [ ] **10. Login to Dashboard**
  - Username: anything
  - Password: anything
  - (Demo mode - any credentials work)

- [ ] **11. Check System Status**
  - Look for green indicators
  - Verify connection to MT5
  - Check account balance display

- [ ] **12. Monitor First Analysis**
  - Wait 60 seconds for first market analysis
  - Check console logs for DeepSeek decision
  - Verify validation engine approved/rejected

- [ ] **13. Review Decision Log**
  - Check: AI recommendation vs final decision
  - Verify all safety checks passed
  - Confirm risk score is acceptable

### Phase 5: Demo Trading (Days 1-14)

- [ ] **14. Run in DEMO Mode**
  - Keep `DEMO_MODE=true` in .env
  - Run for **AT LEAST 2 WEEKS**
  - Collect 50+ trading decisions
  - Analyze performance

- [ ] **15. Monitor Positions**
  - Watch open trades in dashboard
  - Verify stop-loss and take-profit levels
  - Check exit logic works correctly

- [ ] **16. Track Performance**
  - Document win/loss rates
  - Note which AI decisions are most profitable
  - Identify patterns

- [ ] **17. Test Risk Management**
  - Trigger daily loss limit: Make 3-5 losing trades
  - Verify system STOPS trading after 2% loss
  - Confirm it resumes next day

- [ ] **18. Test Emergency Stop**
  - Let system run until 20% account drawdown
  - Verify COMPLETE SHUTDOWN
  - Check all positions are closed

### Phase 6: Go Live (Only after 2 weeks demo)

- [ ] **19. Create Live MT5 Account**
  - Deposit minimum amount
  - Get live login credentials
  - DO NOT share login with anyone

- [ ] **20. Update .env for Live**
  ```env
  FXPITCHER_ENV=live
  MT5_LOGIN=your_live_login
  MT5_PASSWORD=your_live_password
  DEMO_MODE=false
  ```

- [ ] **21. Start with Micro Lots**
  - Set `RISK_PER_TRADE=0.005` (0.5%)
  - Trade 0.01 lots instead of full size
  - Build confidence gradually

- [ ] **22. Monitor Closely First Week**
  - Check dashboard every few hours
  - Review every trade decision
  - Be ready to stop if needed

- [ ] **23. Gradual Increase**
  - After 1 week live: `RISK_PER_TRADE=0.01`
  - After 2 weeks live: `RISK_PER_TRADE=0.02`
  - Never exceed 0.02 (2% per trade)

---

## 🔧 Troubleshooting

### Issue: "DeepSeek API key not valid"
```
Solution:
1. Check .env file - verify API key format (should start with sk_)
2. Go to https://platform.deepseek.com/api_keys
3. Verify key is ACTIVE (not disabled)
4. Check for typos or extra spaces
5. Restart system after updating .env
```

### Issue: "MT5 connection failed"
```
Solution:
1. Open MetaTrader 5 application
2. Verify you're logged into demo account
3. Check: Settings → Expert Advisors → Allow Expert Advisors is ON
4. Verify login/password/server in .env
5. Restart MT5 and try again
```

### Issue: "Market data not available"
```
Solution:
1. MT5 terminal needs time to connect
2. Wait 30-60 seconds after login
3. Check if trading hours (market open)
4. Verify symbol spelling: EURUSD not EUR_USD for MT5
```

### Issue: "No trades are executing"
```
Solution:
1. Check validation engine logs
2. Look for rejection reasons:
   - Daily loss limit reached
   - Position limit reached
   - Spread too wide
   - AI confidence too low
   - Emergency stop active
3. Review console output for details
```

### Issue: "Validation engine keeps rejecting trades"
```
Solution:
1. Check account balance (must be > $100 for useful lot sizes)
2. Review risk settings in .env
3. Increase MAX_DAILY_LOSS temporarily for testing
4. Check if daily loss limit was exceeded
5. Reset next day to try again
```

---

## 📊 Monitoring Commands

### Check System Status
```bash
# View recent logs
tail -f fxpitcher.log

# Check processes running
tasklist | findstr python

# View network connections
netstat -an | findstr 8000
```

### Check MT5 Connection
```python
# In Python console
from backend.core.mt5_bridge import MT5Bridge

bridge = MT5Bridge("5055329764", "Bt@2WsEs", "MetaQuotes-Demo")
await bridge.connect()
account = await bridge.get_account_info()
print(account)
```

### View Decision History
```
Navigate to: http://localhost:8000/api/decisions
Shows: Recent AI decisions and outcomes
```

---

## 📈 Performance Targets

| Metric | Target | Acceptable |
|--------|--------|-----------|
| Win Rate | 55%+ | 50%+ |
| Risk/Reward Ratio | 1:2+ | 1:1+ |
| Profit Factor | 1.5+ | 1.2+ |
| Max Drawdown | <10% | <15% |
| Sharpe Ratio | 1.0+ | 0.5+ |

**Sharpe Ratio = Return / Volatility**

Example: If making 10% return with 10% volatility = Sharpe of 1.0

---

## ⏱️ Timeline

```
Week 1-2:    DEMO MODE - Testing & optimization
             Run all 3 symbols, track performance
             Verify all safety systems work
             Test emergency stops

Week 3:      Prepare for LIVE
             Create live MT5 account
             Update credentials
             Set to DEMO_MODE=false

Week 4+:     LIVE TRADING
             Start with 0.5% risk per trade
             Trade minimal lot sizes
             Monitor closely for first 2 weeks
             Gradually increase size as confidence builds
```

---

## 🚨 Emergency Procedures

### If Market Crashes
1. System should halt automatically (emergency stop at 20% loss)
2. All positions closed
3. Check dashboard for status
4. Review what happened in logs

### If DeepSeek API Down
1. System falls back to `WAIT` action
2. No trades placed
3. Check DeepSeek status: https://status.deepseek.com
4. Restart system when API back online

### If MT5 Disconnects
1. System logs the disconnection
2. Attempts to reconnect every 30 seconds
3. No trades while disconnected
4. Reopen MT5 terminal to restore connection

### If You Need to STOP Everything
```bash
# Kill all Python processes
taskkill /F /IM python.exe

# Or just close terminal windows:
1. Close Terminal 1 (webserver)
2. Close Terminal 2 (trading bot)
3. Close Terminal 3 (if any)
4. Close MT5
```

---

## 📞 Support Resources

- **DeepSeek Docs:** https://platform.deepseek.com/docs
- **MetaTrader 5:** https://www.metatrader5.com
- **Python Docs:** https://docs.python.org/3
- **FastAPI Docs:** https://fastapi.tiangolo.com

---

## ✨ Key Reminders

1. 🎯 **Always test in DEMO first** - No exceptions
2. 💰 **Start small** - 0.01 lot size minimum
3. 📊 **Monitor actively** - Don't set and forget
4. ⏹️ **Have emergency stop ready** - Can always close manually
5. 📝 **Document everything** - Track what works and doesn't
6. 🔐 **Secure credentials** - Never share API keys
7. 🛡️ **Trust the safety system** - Risk management is your friend
8. 📈 **Be patient** - Great traders build gradually

---

**Status: Ready to Deploy** ✅

Next step: Get your DeepSeek API key and update .env!
