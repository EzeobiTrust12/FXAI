# Production Deployment Checklist for Fxcloud
# Complete each step before going live

## Pre-Deployment Setup

### Server Preparation
- [ ] VPS provisioned (Windows 2019+ or Ubuntu 20.04+)
- [ ] Python 3.14+ installed
- [ ] Firewall configured (allow port 8080 or custom FXCLOUD_PORT)
- [ ] Network connectivity verified

### Application Setup
- [ ] Fxcloud repository cloned/deployed to VPS
- [ ] `.env` file created from `.env.example`
- [ ] Dependencies installed: `pip install -r requirements.txt`
- [ ] File permissions set correctly (readable/writable for app directory)

### Broker Account Configuration

#### For MT5 Support:
- [ ] MetaTrader5 terminal installed on VPS (for local access)
  - OR
- [ ] MT5 remote endpoint URL obtained from broker
- [ ] MT5 API credentials (token, username, password) configured
- [ ] MT5 test login credentials prepared

#### For Exness Support:
- [ ] Exness developer account created (https://developers.exness.io/)
- [ ] API endpoint URL obtained (demo or live)
- [ ] API token generated
- [ ] API credentials (username, password) configured
- [ ] Test account credentials prepared

#### For OANDA Support:
- [ ] OANDA v20 API account set up
- [ ] API token generated and secured
- [ ] Account ID obtained
- [ ] Practice account ready for testing

### Market Data Configuration
- [ ] FreeCurrencyAPI key configured (or alternative set)
- [ ] Live market data endpoint selected
- [ ] Fallback pricing acceptable

## Configuration Checklist

### .env File Setup
- [ ] `FXCLOUD_USERNAME` changed from default
- [ ] `FXCLOUD_PASSWORD` changed to secure password
- [ ] `FXCLOUD_PORT` set (default 8080)
- [ ] `FXCLOUD_MODE` set (paper/live)
- [ ] `DEEPCEAI_BRAND` set for your organization

### Broker Endpoints Configured
- [ ] `MT5_BALANCE_ENDPOINT` (if using remote)
- [ ] `EXNESS_BALANCE_ENDPOINT` configured
- [ ] `OANDA_ACCOUNT_ID` set
- [ ] `OANDA_TOKEN` set securely
- [ ] Market data source configured

## Pre-Launch Testing

### Backend Verification
- [ ] Start server: `powershell -File start-vps.ps1` (or `bash start-vps.sh`)
- [ ] Verify listening: "Fxcloud listening on http://0.0.0.0:8080"
- [ ] Test endpoints: `python test-endpoints.py`
- [ ] Verify results: "All endpoints are working!"

### API Endpoint Testing
```bash
# Test /api/config
curl http://localhost:8080/api/config

# Test /api/brokers
curl http://localhost:8080/api/brokers

# Test /api/market
curl http://localhost:8080/api/market

# Test /api/broker/balance
curl -X POST http://localhost:8080/api/broker/balance \
  -H "Content-Type: application/json" \
  -d '{"type":"MT5","login":"test","server":"test","password":"test"}'
```

### Dashboard Testing
- [ ] Open http://localhost:8080 in browser
- [ ] Login successful (fxpicher / skilleddem)
- [ ] Dashboard loads without errors
- [ ] Market data displays
- [ ] Navigation works

### Broker Connection Testing
- [ ] Add MT5 account with test credentials
- [ ] Verify balance fetches from broker
- [ ] Test Exness account (if configured)
- [ ] Test OANDA account (if configured)
- [ ] Verify account switching works

### Security Testing
- [ ] Change default username/password in .env
- [ ] Verify password is masked in UI
- [ ] Test session timeout (if configured)
- [ ] Check HTTPS redirect (if behind reverse proxy)

## Network & Security Configuration

### Firewall Rules
- [ ] Allow port 8080 (or custom port) for your IP/network
- [ ] Restrict SSH/RDP access to authorized IPs
- [ ] Enable WAF rules (if using cloud provider)
- [ ] Test DDoS protection (if applicable)

### SSL/TLS Configuration
- [ ] SSL certificate obtained (Let's Encrypt or commercial)
- [ ] Reverse proxy configured (Nginx/Apache)
- [ ] HTTPS redirect enabled
- [ ] Certificate auto-renewal configured
- [ ] SSL/TLS version updated (TLS 1.2+)

### Access Control
- [ ] VPN configured (optional but recommended)
- [ ] IP whitelist enabled (if possible)
- [ ] API rate limiting configured
- [ ] Logging enabled for audit trail

## Monitoring & Logging

### Log Configuration
- [ ] Log rotation set up (prevent disk full)
- [ ] Log retention policy defined
- [ ] Real-time logging to file enabled
- [ ] Critical errors monitored

### Health Monitoring
- [ ] Uptime monitoring configured
- [ ] Port 8080 monitored
- [ ] Broker API connectivity monitored
- [ ] Market data feed monitored
- [ ] Alerts configured for failures

### Backup & Recovery
- [ ] `.env` file backed up securely
- [ ] Backup strategy defined (daily/weekly)
- [ ] Recovery procedure tested
- [ ] Off-site backup location configured

## Performance Tuning

### Server Optimization
- [ ] Python process CPU/memory limits set
- [ ] Connection pooling enabled (if applicable)
- [ ] API timeout values optimized
- [ ] Cache settings configured
- [ ] Load testing performed

### Database/State (if used)
- [ ] Database backed up regularly
- [ ] Indexes optimized
- [ ] Query performance reviewed
- [ ] Connection pool tuned

## Deployment Steps

1. [ ] Run startup script on VPS
2. [ ] Verify server is listening
3. [ ] Test all endpoints from external source
4. [ ] Monitor logs for errors
5. [ ] Test each broker connection
6. [ ] Verify balance fetching works
7. [ ] Confirm market data updates
8. [ ] Enable automated monitoring
9. [ ] Document any customizations
10. [ ] Notify users of availability

## Go-Live Checklist

- [ ] All tests passed
- [ ] No critical errors in logs
- [ ] Broker connectivity verified
- [ ] Performance acceptable
- [ ] Monitoring active
- [ ] Backup in place
- [ ] Team trained on recovery procedures
- [ ] Documentation complete
- [ ] Runbook created for operations
- [ ] Post-launch support plan ready

## Post-Deployment

### First Week
- [ ] Monitor logs daily
- [ ] Check broker connectivity
- [ ] Verify balance updates
- [ ] Monitor performance metrics
- [ ] Address any issues
- [ ] Document findings

### Ongoing Maintenance
- [ ] Weekly log review
- [ ] Monthly broker endpoint checks
- [ ] Quarterly security reviews
- [ ] Regular backup verification
- [ ] Update Python/dependencies (security patches)
- [ ] Review and rotate API keys

## Troubleshooting Reference

### Common Issues
1. **Port already in use**
   - Change FXCLOUD_PORT in .env
   - Or kill existing process: `Get-Process python | Stop-Process`

2. **Broker endpoint not responding**
   - Verify URL is correct
   - Check API credentials
   - Test with curl/Postman
   - Review firewall rules

3. **Balance shows $0**
   - Verify broker endpoint is configured
   - Check login credentials format
   - Review API response format
   - Check logs for errors

4. **Market data not updating**
   - Verify FreeCurrencyAPI key is valid
   - Check OANDA credentials (if using)
   - Review API rate limits
   - Check network connectivity

## Support & Escalation

- **Documentation**: See README.md and DEPLOYMENT.md
- **Logs**: Check fxcloud-server.log for errors
- **Endpoints**: Run test-endpoints.py for diagnostics
- **Broker Setup**: Run setup-broker.py for interactive configuration
- **Support Team**: Contact DeepceAI support team

---

**Last Updated**: 2026-08-28
**Version**: 1.0 Production Ready
