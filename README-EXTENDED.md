# Fxcloud Trading Dashboard

A production-ready VPS-deployable trading dashboard with multi-broker support (MT5, Exness, OANDA) and live market data integration.

## Features

- **Multi-Broker Support**
  - MetaTrader 5 (local terminal or remote API)
  - Exness (remote API)
  - OANDA (REST API)

- **Live Market Data**
  - FreeCurrencyAPI integration
  - OANDA market feeds
  - Fallback simulated pricing

- **Account Management**
  - Connect multiple broker accounts
  - Real-time balance fetching
  - Portfolio summary dashboard
  - Account switching and management

- **Production Ready**
  - Secure session authentication
  - VPS deployment scripts
  - Comprehensive logging
  - Broker configuration wizard

## Quick Start

### Local Development

```bash
# 1. Install Python 3.14+
python --version

# 2. Install dependencies (optional)
pip install -r requirements.txt

# 3. Copy environment template
cp .env.example .env

# 4. Start the server
python backend/fxcloud_server.py

# 5. Open dashboard
# Browser: http://localhost:8080
# Login: fxpicher / skilleddem
```

### VPS Deployment

```bash
# Windows
powershell -ExecutionPolicy Bypass -File start-vps.ps1

# Linux/macOS
bash start-vps.sh
```

## Configuration

### Environment Variables

Edit `.env` file:

```env
# Server
FXCLOUD_USERNAME=fxpicher
FXCLOUD_PASSWORD=skilleddem
FXCLOUD_PORT=8080

# Broker Configuration
MT5_BALANCE_ENDPOINT=https://...
EXNESS_BALANCE_ENDPOINT=https://...
OANDA_ACCOUNT_ID=...
OANDA_TOKEN=...

# Market Data
FREECURRENCYAPI_KEY=fca_live_...
```

### Broker Setup

Use the interactive setup wizard:

```bash
python setup-broker.py
```

Or configure manually in `.env`:

**MT5 - Local Terminal**
```
# No configuration needed if MT5 is installed
```

**MT5 - Remote Endpoint**
```env
MT5_BALANCE_ENDPOINT=https://api.your-broker.com/balance
MT5_BALANCE_TOKEN=your_api_key
```

**Exness - Remote API**
```env
EXNESS_BALANCE_ENDPOINT=https://api.exnessapi.com/v1/accounts/balance
EXNESS_BALANCE_TOKEN=your_api_key
EXNESS_BALANCE_USERNAME=your_username
EXNESS_BALANCE_PASSWORD=your_password
```

**OANDA - REST API**
```env
OANDA_ACCOUNT_ID=123-45-6789
OANDA_TOKEN=your_api_token
OANDA_ENV=practice
```

## API Endpoints

### Public Endpoints

- `GET /api/config` - Dashboard configuration
- `GET /api/brokers` - Broker availability status
- `GET /api/market` - Live market data
- `POST /api/broker/balance` - Fetch account balance

### Authentication

- `POST /api/login` - Authenticate user
- `POST /api/logout` - End session
- `GET /api/session` - Check authentication status

## Testing

Run the endpoint verification suite:

```bash
python test-endpoints.py
```

Expected output:
```
✓ Config Endpoint                               200 OK
✓ Broker Status Endpoint                        200 OK
✓ Market Feed Endpoint                          200 OK
✓ Balance Endpoint                              200 OK
✓ Dashboard (Static)                            200 OK
```

## Project Structure

```
fxai/
├── app.js                    # Frontend logic
├── index.html               # Dashboard UI
├── styles.css              # Styling
├── auth.css                # Auth screen styling
├── backend/
│   ├── fxcloud_server.py   # Main backend server
│   └── fxcloud_service.py  # Service templates
├── start-vps.ps1           # Windows startup script
├── start-vps.sh            # Linux/macOS startup script
├── setup-broker.py         # Interactive broker setup
├── test-endpoints.py       # Endpoint verification
├── .env                    # Configuration (git-ignored)
├── .env.example           # Configuration template
├── requirements.txt        # Python dependencies
├── DEPLOYMENT.md          # Full deployment guide
└── README.md              # This file
```

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Browser Client                        │
│  (app.js, index.html - Dashboard UI & Account Manager)  │
└────────────────────┬────────────────────────────────────┘
                     │
                     │ HTTP/JSON
                     │
┌────────────────────▼────────────────────────────────────┐
│              Fxcloud Backend Server                      │
│  (fxcloud_server.py - VPS HTTP Server)                  │
├──────────────────────────────────────────────────────────┤
│                                                           │
│  ┌──────────────────────────────────────────────────┐   │
│  │  Local Services (if available)                   │   │
│  ├──────────────────────────────────────────────────┤   │
│  │ • MetaTrader5 Terminal (MT5 local accounts)      │   │
│  └──────────────────────────────────────────────────┘   │
│                                                           │
│  ┌──────────────────────────────────────────────────┐   │
│  │  External Broker APIs                             │   │
│  ├──────────────────────────────────────────────────┤   │
│  │ • Exness API (Remote balance fetch)              │   │
│  │ • MT5 Provider API (Remote broker endpoint)       │   │
│  │ • OANDA REST API (Practice/Live accounts)         │   │
│  │ • FreeCurrencyAPI (Market data)                   │   │
│  └──────────────────────────────────────────────────┘   │
│                                                           │
│  ┌──────────────────────────────────────────────────┐   │
│  │  Fallback Services (for demo/testing)             │   │
│  ├──────────────────────────────────────────────────┤   │
│  │ • Simulated pricing (if real API unavailable)     │   │
│  │ • Calculated balances (deterministic per login)   │   │
│  └──────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────┘
```

## Broker Balance Fetch Strategy

1. **Try Local MT5 Terminal** (if configured)
   - Direct connection to MetaTrader5
   - Real-time account balance
   - Requires MT5 installed on VPS

2. **Try Remote Broker Endpoint** (if configured)
   - API call to broker's balance endpoint
   - Works anywhere without local MT5
   - Requires valid broker API credentials

3. **Fall Back to Simulated Balance**
   - Deterministic calculation based on login/server
   - Useful for demo and testing
   - Consistent across sessions

## Production Checklist

- [ ] Python 3.14+ installed on VPS
- [ ] `.env` file configured with broker credentials
- [ ] Firewall allows port 8080 (or custom FXCLOUD_PORT)
- [ ] Reverse proxy (Nginx/Apache) configured for HTTPS
- [ ] SSL/TLS certificate installed
- [ ] Regular backups of `.env` file
- [ ] Monitoring/alerting set up
- [ ] Log rotation configured
- [ ] Broker endpoints tested and working

## Troubleshooting

### Connection Issues

```bash
# Test broker endpoint
curl -X POST https://your-endpoint/balance \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"login":"test","server":"test","password":"test"}'
```

### Port Already in Use

```env
# Change port in .env
FXCLOUD_PORT=3000
```

### Broker Not Responding

Check logs:
```bash
tail -f fxcloud-server.log
```

Verify endpoint:
- Correct URL
- Valid API token/credentials
- Correct request payload format

### Local MT5 Terminal Issues

Ensure:
- MetaTrader5 is installed
- Terminal is running
- Account login credentials are correct
- `MetaTrader5` Python package is installed: `pip install MetaTrader5`

## Security Best Practices

1. **Change Default Credentials**
   ```env
   FXCLOUD_USERNAME=your_unique_username
   FXCLOUD_PASSWORD=your_strong_password
   ```

2. **Use HTTPS**
   - Configure reverse proxy with SSL/TLS
   - Use Let's Encrypt for free certificates

3. **Protect API Keys**
   - Never commit `.env` to version control
   - Use strong, unique API keys per broker
   - Rotate keys regularly

4. **Restrict Network Access**
   - Use firewall rules to limit IP access
   - Run behind a VPN when possible
   - Disable unnecessary endpoints

5. **Monitor Activity**
   - Enable logging
   - Review logs regularly
   - Set up alerting

## Development

### Adding a New Broker

1. Add endpoint configuration to `.env.example`:
   ```env
   NEWBROKER_BALANCE_ENDPOINT=
   NEWBROKER_BALANCE_TOKEN=
   ```

2. Update `_get_broker_config_status()` in `fxcloud_server.py`

3. Update broker selector in `index.html`

4. Add connection logic in `app.js` form handler

5. Test with `test-endpoints.py`

### Extending Market Data

Add new data source in `fxcloud_server.py`:

```python
def fetch_mybrokerage_quote(symbol: str) -> dict[str, object]:
    # Implement your data source
    pass
```

Then add to the chain in `do_GET()` for `/api/market`.

## Support & Documentation

- **Deployment Guide**: See [DEPLOYMENT.md](DEPLOYMENT.md)
- **Broker Setup**: Run `python setup-broker.py`
- **API Testing**: Run `python test-endpoints.py`

## License

Proprietary - DeepceAI Trading Dashboard

## Contributing

Report issues and suggestions to the development team.

---

**Status**: Production Ready ✓

Fxcloud is ready for VPS deployment with live broker integration.
