# Fxcloud VPS Deployment Guide

This guide walks you through deploying Fxcloud to a production VPS with live broker integration.

## Prerequisites

- Python 3.14+ installed
- Windows VPS (PowerShell 5.1+) or Linux/macOS VPS (bash)
- Broker account credentials (MT5, Exness, or OANDA)
- Broker API access (optional but recommended for live data)

## Quick Start

### 1. Clone or Deploy App

```bash
# On Windows
cd c:\Users\HomePC\SOCIAL NETWORKING\FXAI
powershell -ExecutionPolicy Bypass -File start-vps.ps1

# On Linux/macOS
cd ~/fxai
bash start-vps.sh
```

### 2. Configure Broker Access

Edit the `.env` file in the app root:

```bash
# Copy the template
cp .env.example .env

# Edit with your credentials
nano .env  # or use your preferred editor
```

## Broker Configuration

### MT5 - Local Terminal (Recommended)

If you have a MetaTrader 5 terminal installed on your VPS:

```env
# No additional configuration needed!
# The backend will automatically use the local MT5 terminal
```

When the backend starts, it will:
1. Detect the local MT5 terminal
2. Accept MT5 login credentials from the dashboard
3. Fetch real account balance directly

### MT5 - Remote API Endpoint

If you don't have a local terminal, configure a remote MT5 API:

```env
MT5_BALANCE_ENDPOINT=https://api.your-mt5-provider.com/account/balance
MT5_BALANCE_TOKEN=your_api_key_here
MT5_BALANCE_USERNAME=optional_username
MT5_BALANCE_PASSWORD=optional_password
MT5_BALANCE_SECRET=optional_secret_key
```

The API should expect a POST request with:
```json
{
  "login": "1001234",
  "server": "MetaQuotes-Demo",
  "password": "your_password"
}
```

And return:
```json
{
  "balance": 10000.00,
  "currency": "USD",
  "source": "mt5-broker",
  "kind": "Real"
}
```

### Exness - Remote API Endpoint

Exness primarily uses remote API access. Configure like this:

```env
EXNESS_BALANCE_ENDPOINT=https://api.exnessapi.com/v1/accounts/balance
EXNESS_BALANCE_TOKEN=your_exness_api_key
EXNESS_BALANCE_USERNAME=your_exness_username
EXNESS_BALANCE_PASSWORD=your_exness_password
EXNESS_BALANCE_SECRET=optional_secret_key
```

Common Exness API endpoints:
- **Demo**: `https://api.exnessapi.com/v1/demo/accounts/balance`
- **Live**: `https://api.exnessapi.com/v1/live/accounts/balance`
- **Account Info**: `https://api.exnessapi.com/v1/accounts/{accountId}`

Contact your Exness account manager for:
- Correct API endpoint URL for your account type
- API key generation
- Available authentication methods

### OANDA - REST API

OANDA provides direct REST API access:

```env
OANDA_ACCOUNT_ID=your_account_id
OANDA_TOKEN=your_api_token
OANDA_ENV=practice  # or live
```

Get these from:
1. Log in to OANDA v20 API dashboard
2. Generate an API token
3. Find your account ID in the account settings

## Deployment Checklist

- [ ] Python 3.14+ installed
- [ ] App files deployed to VPS
- [ ] `.env` file created with broker credentials
- [ ] Firewall allows port 8080 (or configure custom port in `.env`)
- [ ] Broker endpoints tested (see below)
- [ ] App starts successfully with startup script
- [ ] Dashboard accessible at `http://your-vps-ip:8080`

## Testing Broker Connectivity

Before going live, test each broker endpoint:

### Windows PowerShell

```powershell
# Test MT5 endpoint
$body = @{login="1001234"; server="MetaQuotes-Demo"; password="test"} | ConvertTo-Json
$headers = @{"Authorization"="Bearer YOUR_TOKEN"; "Content-Type"="application/json"}
Invoke-WebRequest -Uri "https://api.your-mt5-provider.com/account/balance" `
  -Method POST -Body $body -Headers $headers

# Test Exness endpoint
$body = @{login="1600123"; server="Exness-MT5Trial"; password="test"} | ConvertTo-Json
$headers = @{"Authorization"="Bearer YOUR_EXNESS_TOKEN"}
Invoke-WebRequest -Uri "https://api.exnessapi.com/v1/accounts/balance" `
  -Method POST -Body $body -Headers $headers
```

### Linux/macOS

```bash
# Test MT5 endpoint
curl -X POST https://api.your-mt5-provider.com/account/balance \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"login":"1001234","server":"MetaQuotes-Demo","password":"test"}'

# Test Exness endpoint
curl -X POST https://api.exnessapi.com/v1/accounts/balance \
  -H "Authorization: Bearer YOUR_EXNESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"login":"1600123","server":"Exness-MT5Trial","password":"test"}'
```

## Network & Security

### Firewall Configuration

Allow incoming traffic on port 8080 (or your custom FXCLOUD_PORT):

```bash
# Linux - UFW
sudo ufw allow 8080/tcp

# Linux - iptables
sudo iptables -A INPUT -p tcp --dport 8080 -j ACCEPT

# Windows - PowerShell (as Administrator)
New-NetFirewallRule -DisplayName "Fxcloud" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8080
```

### Reverse Proxy (Recommended)

For production, use a reverse proxy like Nginx:

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://localhost:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

### SSL/TLS Certificate

Use Let's Encrypt for free HTTPS:

```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d your-domain.com
```

## Monitoring & Logging

### View Live Logs

```bash
# Windows
tail -f fxcloud-server.log

# Linux/macOS
tail -f fxcloud-server.log
```

### Check Broker Status

The dashboard exposes broker availability at:
```
GET http://your-vps-ip:8080/api/brokers
```

Returns:
```json
{
  "mt5": {"available": true, "method": "local_terminal", "configured": true},
  "exness": {"available": true, "method": "remote_endpoint", "configured": true},
  "oanda": {"available": false, "method": "rest_api", "configured": false}
}
```

### Health Check

```bash
curl http://your-vps-ip:8080/api/config | jq .brokerAvailable
```

## Troubleshooting

### Issue: "No brokers configured"

**Solution**: Check your `.env` file has at least one broker endpoint configured.

```bash
# Verify environment
grep -E "BALANCE_ENDPOINT|OANDA_TOKEN|MT5" .env
```

### Issue: "Connection failed. Balance fetch failed"

**Solution**: Test the broker endpoint directly:

```bash
curl -X POST https://your-endpoint/balance \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"login":"test","server":"test","password":"test"}'
```

### Issue: Port 8080 already in use

**Solution**: Change the port in `.env`:

```env
FXCLOUD_PORT=3000
```

Then restart the app.

### Issue: "Live mode required but broker endpoint unavailable"

**Solution**: Either:
1. Configure a broker endpoint in `.env`, or
2. Change `FXCLOUD_MODE=paper` to `FXCLOUD_MODE=paper`

## Production Best Practices

1. **Use environment variables** - Never hardcode credentials
2. **Enable HTTPS** - Use a reverse proxy with SSL/TLS
3. **Monitor uptime** - Set up alerts for port 8080 availability
4. **Regular backups** - Backup your `.env` file (securely)
5. **Update dependencies** - Keep Python packages current
6. **Rotate credentials** - Change API keys regularly
7. **Use firewalls** - Restrict access by IP when possible
8. **Enable logging** - Save logs for audit trails

## Support & Resources

- Fxcloud Repository: https://github.com/your-org/fxcloud
- Exness API Docs: https://developers.exness.io/
- OANDA API Docs: https://developer.oanda.com/
- MetaTrader 5 Python: https://pypi.org/project/MetaTrader5/
