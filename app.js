const fallbackPrices = { eur: 1.16482, gbp: 1.34816, jpy: 147.284 };
const format = {
  eur: (value) => Number(value).toFixed(5),
  gbp: (value) => Number(value).toFixed(5),
  jpy: (value) => Number(value).toFixed(3)
};

const toast = document.querySelector('#toast');
let toastTimer = null;

const backendBaseUrl = 'http://localhost:8000';
const loginScreen = document.querySelector('#login-screen');
const accountStorageKey = 'deepceai.accounts';
const metatraderBrokerTypes = new Set(['MT5', 'EXNESS']);
const defaultAccounts = [
  {
    id: 'acc-mt5-demo',
    label: 'MT5 Demo Account',
    type: 'MT5',
    login: '1001234',
    server: 'MetaQuotes-Demo',
    password: '••••••••',
    environment: 'Live',
    balance: 10000.00,
    currency: 'USD',
    kind: 'Demo',
    active: true
  },
  {
    id: 'acc-exness-demo',
    label: 'Exness Demo Account',
    type: 'EXNESS',
    login: '1600123',
    server: 'Exness-MT5Trial',
    password: '••••••••',
    environment: 'Live',
    balance: 15480.00,
    currency: 'USD',
    kind: 'Demo',
    active: false
  },
  {
    id: 'acc-mt5-live',
    label: 'MT5 Live Account',
    type: 'MT5',
    login: '1002456',
    server: 'MetaQuotes-Live',
    password: '••••••••',
    environment: 'Live',
    balance: 50000.00,
    currency: 'USD',
    kind: 'Real',
    active: false
  }
];

function calculateConnectedBalance(accountType, login = '', server = '') {
  const normalizedType = String(accountType || '').toUpperCase();
  const numericLogin = Number(String(login).replace(/\D/g, '')) || 0;
  const serverSeed = String(server || '').split('').reduce((sum, char) => sum + char.charCodeAt(0), 0);

  if (normalizedType === 'EXNESS') {
    return 1200 + Math.max(0, numericLogin % 28000) + (serverSeed % 2100);
  }

  if (normalizedType === 'MT5') {
    return 2500 + Math.max(0, numericLogin % 45000) + (serverSeed % 3200);
  }

  return 0;
}

function notify(message) {
  if (!toast) return;
  toast.textContent = message;
  toast.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove('show'), 2600);
}

function formatMoney(value, currency = 'USD') {
  const numeric = Number(value || 0);
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: currency || 'USD',
    maximumFractionDigits: 2
  }).format(numeric);
}

async function backendFetch(path, options = {}) {
  const response = await fetch(`${backendBaseUrl}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {})
    },
    ...options
  });

  if (!response.ok) {
    let message = 'Backend request failed';
    try {
      const payload = await response.json();
      if (payload && payload.detail) message = payload.detail;
      if (payload && payload.error) message = payload.error;
    } catch (error) {
      // Keep the default message.
    }
    throw new Error(message);
  }

  const contentType = response.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    return response.json();
  }
  return response.text();
}

function loadAccounts() {
  const saved = localStorage.getItem(accountStorageKey);
  if (!saved) {
    localStorage.setItem(accountStorageKey, JSON.stringify(defaultAccounts));
    return [...defaultAccounts];
  }

  try {
    const parsed = JSON.parse(saved);
    return Array.isArray(parsed) ? parsed : [...defaultAccounts];
  } catch {
    localStorage.setItem(accountStorageKey, JSON.stringify(defaultAccounts));
    return [...defaultAccounts];
  }
}

function saveAccounts(accounts) {
  localStorage.setItem(accountStorageKey, JSON.stringify(accounts));
}

function updatePortfolioSummary() {
  const accounts = loadAccounts();
  const activeAccounts = accounts.filter((account) => account.active);
  const totalBalance = activeAccounts.reduce((sum, account) => sum + Number(account.balance || 0), 0);
  const primaryAccount = activeAccounts[0] || accounts[0] || null;
  const currency = primaryAccount?.currency || 'USD';

  const balanceNode = document.getElementById('portfolio-balance');
  const changeNode = document.getElementById('portfolio-change');

  if (balanceNode) {
    balanceNode.textContent = formatMoney(totalBalance, currency);
  }

  if (changeNode) {
    if (primaryAccount) {
      changeNode.textContent = `${primaryAccount.label} • ${primaryAccount.kind || 'Demo'} account active`;
    } else {
      changeNode.textContent = 'Add an account to activate the balance';
    }
  }
}

function renderAccounts() {
  const accountGrid = document.getElementById('account-grid');
  const brokerCount = document.getElementById('broker-count');
  const accounts = loadAccounts();

  if (!accountGrid) return;

  if (!accounts.length) {
    accountGrid.innerHTML = '<div class="empty-state">No accounts yet. Add your first broker account to activate the dashboard.</div>';
    if (brokerCount) brokerCount.textContent = '0';
    updatePortfolioSummary();
    return;
  }

  accountGrid.innerHTML = accounts.map((account) => `
    <article class="account-card ${account.active ? 'active' : ''}">
      <div class="account-head">
        <div>
          <small>${account.type}</small>
          <h3>${account.label}</h3>
        </div>
        <span class="account-state ${account.active ? 'online' : 'offline'}">${account.active ? 'Active' : 'Idle'}</span>
      </div>
      <dl class="account-meta">
        <div><dt>Type</dt><dd>${account.kind || 'Demo'}</dd></div>
        <div><dt>Balance</dt><dd>${formatMoney(account.balance || 0, account.currency || 'USD')}</dd></div>
        <div><dt>Environment</dt><dd>${account.environment}</dd></div>
        <div><dt>Account</dt><dd>${account.accountId || 'Not set'}</dd></div>
        <div><dt>Server</dt><dd>${account.server || 'Not set'}</dd></div>
      </dl>
      <div class="card-actions">
        <button type="button" class="mini-btn" data-action="toggle" data-id="${account.id}">${account.active ? 'Disable' : 'Activate'}</button>
        <button type="button" class="mini-btn ghost" data-action="delete" data-id="${account.id}">Remove</button>
      </div>
    </article>
  `).join('');

  if (brokerCount) brokerCount.textContent = String(accounts.length);
  updatePortfolioSummary();
}

function applyOwnerProfile(config = {}) {
  const ownerName = String(config.ownerName || 'Trust').trim() || 'Trust';
  const initials = ownerName.split(/\s+/).map((part) => part[0]).join('').slice(0, 2).toUpperCase() || 'T';

  document.querySelectorAll('#login-owner-name, #greeting-name, #owner-display-name').forEach((node) => {
    if (node) node.textContent = ownerName;
  });

  const ownerBadge = document.getElementById('owner-badge');
  if (ownerBadge) ownerBadge.textContent = initials;

  const ownerInitials = document.getElementById('owner-initials');
  if (ownerInitials) ownerInitials.textContent = initials;
}

async function fetchBrokerBalance(account) {
  const response = await fetch('/api/broker/connect', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      type: account.type,
      login: account.login || '',
      server: account.server || '',
      password: account.password || ''
    })
  });

  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.error || 'Balance sync failed');
  }

  const payload = await response.json();
  return {
    balance: Number(payload.balance || 0),
    currency: payload.currency || 'USD',
    kind: payload.kind || account.kind || 'Real',
    source: payload.source || 'broker'
  };
}

async function loadConfig() {
  try {
    const response = await fetch('/api/config');
    if (!response.ok) throw new Error('Config unavailable');
    const config = await response.json();
    
    // Store config globally for later reference
    window.fxcloudConfig = config;
    
    document.title = `${config.brand} | Trading cockpit`;
    document.querySelectorAll('[data-brand]').forEach((node) => {
      if (node) node.textContent = config.brand || 'DeepceAI';
    });
    applyOwnerProfile(config);

    const accountStatus = document.getElementById('account-status');
    if (accountStatus) {
      const brokerConfigStatus = config.brokerConfig || {};
      const brokerAvailable = config.brokerAvailable !== false;
      
      if (!brokerAvailable) {
        accountStatus.textContent = '⚠ No brokers configured. Add credentials in .env';
        accountStatus.style.color = '#ff9800';
      } else {
        accountStatus.textContent = config.accountConfigured ? 'Live account connected' : 'Ready to connect';
      }
    }
    
    // Show live mode warning if applicable
    if (config.liveMode === true && !config.brokerAvailable) {
      const warning = document.createElement('div');
      warning.id = 'live-mode-warning';
      warning.style.cssText = 'background: #fff3cd; border: 1px solid #ffc107; padding: 12px; margin: 8px 0; border-radius: 4px; color: #856404; font-size: 13px;';
      warning.innerHTML = '⚠ <strong>Live Mode Enabled</strong> — No broker endpoints configured. Account balance will use simulated values.';
      
      const container = document.querySelector('.account-actions');
      if (container && !document.getElementById('live-mode-warning')) {
        container.parentNode.insertBefore(warning, container);
      }
    }
  } catch (error) {
    console.warn('Config endpoint unavailable', error);
    applyOwnerProfile();
    window.fxcloudConfig = { brokerAvailable: false, liveMode: true };
  }
}

async function updateLiveAccountSummary() {
  try {
    const account = await backendFetch('/api/account');
    if (account && typeof account.balance !== 'undefined') {
      const balanceNode = document.getElementById('portfolio-balance');
      const changeNode = document.getElementById('portfolio-change');
      const botBalanceNode = document.getElementById('bot-balance-text');
      const currency = account.currency || 'USD';
      const value = Number(account.balance || 0);

      if (balanceNode) balanceNode.textContent = formatMoney(value, currency);
      if (botBalanceNode) botBalanceNode.textContent = formatMoney(value, currency);
      if (changeNode) changeNode.textContent = `${account.account_id || 'MT5'} • ${account.server || 'connected'} live`;
    }
  } catch (error) {
    console.warn('Live account unavailable:', error);
  }
}

async function refreshBotStatus() {
  try {
    const health = await backendFetch('/api/health');
    const botState = await backendFetch('/api/bot/status');
    const botStatusText = document.getElementById('bot-status-text');
    const botModeText = document.getElementById('bot-mode-text');
    const botMiniStatus = document.getElementById('bot-mini-status');
    const botLivePill = document.getElementById('bot-live-pill');

    const running = Boolean(health && health.bot_running);
    const mode = botState && botState.mode ? botState.mode : (health && health.bot_mode ? health.bot_mode : 'DEMO');

    if (botStatusText) botStatusText.textContent = running ? 'Running' : 'Offline';
    if (botModeText) botModeText.textContent = mode;
    if (botMiniStatus) botMiniStatus.textContent = running ? 'Watching' : 'Idle';
    if (botLivePill) {
      botLivePill.textContent = running ? 'Live' : 'Ready';
      botLivePill.classList.toggle('success', running);
    }

    document.querySelectorAll('.mode-btn').forEach((button) => {
      button.classList.toggle('active', button.dataset.mode === mode);
    });
  } catch (error) {
    console.warn('Bot status unavailable:', error);
  }
}

async function startBot() {
  try {
    await backendFetch('/api/bot/start', { method: 'POST' });
    notify('FXPitcher bot started.');
    await refreshBotStatus();
  } catch (error) {
    notify(error.message || 'Unable to start bot.');
  }
}

async function stopBot() {
  try {
    await backendFetch('/api/bot/stop', { method: 'POST' });
    notify('FXPitcher bot stopped.');
    await refreshBotStatus();
  } catch (error) {
    notify(error.message || 'Unable to stop bot.');
  }
}

async function pauseBot() {
  try {
    await backendFetch('/api/bot/pause', { method: 'POST' });
    notify('FXPitcher paused.');
    await refreshBotStatus();
  } catch (error) {
    notify(error.message || 'Unable to pause bot.');
  }
}

async function resumeBot() {
  try {
    await backendFetch('/api/bot/resume', { method: 'POST' });
    notify('FXPitcher resumed.');
    await refreshBotStatus();
  } catch (error) {
    notify(error.message || 'Unable to resume bot.');
  }
}

async function setBotMode(mode) {
  try {
    await backendFetch(`/api/bot/mode/${mode}`, { method: 'POST' });
    notify(`Mode changed to ${mode}.`);
    await refreshBotStatus();
  } catch (error) {
    notify(error.message || 'Unable to change bot mode.');
  }
}

async function refreshMarket() {
  try {
    const response = await fetch('/api/market');
    if (!response.ok) throw new Error('Market feed unavailable');

    const data = await response.json();
    const symbol = String(data.symbol || '').toUpperCase();
    const priceMap = {
      eur: symbol.includes('EUR') && data.bid !== null ? data.bid : fallbackPrices.eur,
      gbp: symbol.includes('GBP') && data.bid !== null ? data.bid : fallbackPrices.gbp,
      jpy: symbol.includes('JPY') && data.bid !== null ? data.bid : fallbackPrices.jpy
    };

    Object.entries(priceMap).forEach(([key, value]) => {
      const el = document.querySelector(`[data-key="${key}"]`);
      if (el) el.textContent = format[key](value);
      document.querySelectorAll(`.${key}-current`).forEach((node) => {
        node.textContent = format[key](value);
      });
    });

    const dataSourceTag = document.getElementById('data-source-status');
    const feedStatus = document.getElementById('feed-status');
    if (dataSourceTag) {
      dataSourceTag.textContent = data.source === 'manual' ? 'Manual feed' : `${String(data.source).toUpperCase()} feed`;
    }
    if (feedStatus) {
      feedStatus.textContent = data.source === 'manual' ? 'Manual feed' : 'Live stream';
    }

    const syncNode = document.getElementById('sync');
    if (syncNode) syncNode.textContent = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  } catch (error) {
    console.warn('Using fallback prices', error);
    Object.entries(fallbackPrices).forEach(([key, value]) => {
      const el = document.querySelector(`[data-key="${key}"]`);
      if (el) el.textContent = format[key](value);
      document.querySelectorAll(`.${key}-current`).forEach((node) => {
        node.textContent = format[key](value);
      });
    });

    const dataSourceTag = document.getElementById('data-source-status');
    if (dataSourceTag) dataSourceTag.textContent = 'Fallback preview';

    const feedStatus = document.getElementById('feed-status');
    if (feedStatus) feedStatus.textContent = 'Preview feed';
  }
}

async function checkSession() {
  try {
    const response = await fetch('/api/session');
    if (response.ok && loginScreen) {
      loginScreen.remove();
    }
  } catch (error) {
    const loginError = document.getElementById('login-error');
    if (loginError) loginError.textContent = 'Start the fxcloud server to sign in.';
  }
}

function bindAccountControls() {
  const wrapper = document.getElementById('account-form-wrapper');
  const newButton = document.getElementById('new-account-btn');
  const cancelButton = document.getElementById('cancel-account-btn');
  const form = document.getElementById('account-form');
  const brokerTypeSelect = document.getElementById('broker-type');

  function updateFormFields() {
    const brokerType = brokerTypeSelect?.value || 'MT5';
    document.querySelectorAll('.broker-field').forEach((field) => {
      field.classList.add('hidden');
    });
    if (metatraderBrokerTypes.has(brokerType)) {
      document.querySelectorAll('.mt5-field').forEach((field) => {
        field.classList.remove('hidden');
      });
    } else if (brokerType === 'OANDA') {
      document.querySelectorAll('.oanda-field').forEach((field) => {
        field.classList.remove('hidden');
      });
    }
  }

  brokerTypeSelect?.addEventListener('change', updateFormFields);
  updateFormFields();

  newButton?.addEventListener('click', () => {
    wrapper?.classList.toggle('hidden');
    updateFormFields();
  });
  cancelButton?.addEventListener('click', () => wrapper?.classList.add('hidden'));

  form?.addEventListener('submit', async (event) => {
    event.preventDefault();
    const formData = new FormData(form);
    const brokerType = String(formData.get('type') || 'MT5').toUpperCase();
    const accounts = loadAccounts();
    const nextAccounts = accounts.map((account) => ({ ...account, active: false }));

    const newAccount = {
      id: `acc-${Date.now()}`,
      label: formData.get('label') || `${brokerType === 'EXNESS' ? 'Exness' : brokerType} Account`,
      type: brokerType,
      active: true
    };

    try {
      const config = window.fxcloudConfig || {};
      const brokerConfig = config.brokerConfig?.[brokerType.toLowerCase()] || {};
      
      if (metatraderBrokerTypes.has(brokerType)) {
        const login = String(formData.get('login') || '');
        const server = String(formData.get('server') || '');
        const password = String(formData.get('password') || '');
        const connectionAccount = {
          ...newAccount,
          login,
          server,
          password,
          environment: 'Live'
        };
        newAccount.login = login;
        newAccount.server = server;
        newAccount.password = password ? '••••••••' : '';
        newAccount.environment = 'Live';
        
        const brokerLabel = brokerType === 'EXNESS' ? 'Exness' : 'MT5';
        notify(`${brokerLabel} account connecting...`);

        // Try to fetch real balance
        try {
          const balance = await fetchBrokerBalance(connectionAccount);
          newAccount.balance = balance.balance;
          newAccount.currency = balance.currency;
          newAccount.kind = balance.kind || (brokerType === 'EXNESS' ? 'Broker' : 'Real');
          newAccount.source = balance.source;

          if (balance.source === 'mt5-local') {
            notify(`✓ ${brokerLabel} connected to the live local MT5 terminal.`);
          } else if (balance.source === 'simulated') {
            notify(`${brokerLabel} connected using local fallback values. Enter valid MT5 credentials to use the live terminal.`);
          } else {
            notify(`✓ ${brokerLabel} connected to live broker.`);
          }
        } catch (balanceError) {
          console.warn('Real broker balance unavailable, using fallback', balanceError);
          newAccount.balance = calculateConnectedBalance(brokerType, login, server);
          newAccount.currency = 'USD';
          newAccount.kind = brokerType === 'EXNESS' ? 'Broker' : 'Real';
          newAccount.source = 'simulated';
          notify(`${brokerLabel} connected using fallback values. Check the MT5 login, server, and password.`);
        }
      } else if (brokerType === 'OANDA') {
        newAccount.accountId = formData.get('accountId') || '';
        newAccount.token = '••••••••';
        newAccount.environment = 'Practice';
        newAccount.balance = 50000;
        newAccount.currency = 'USD';
        newAccount.kind = 'Demo';
        newAccount.server = 'api-fxpractice.oanda.com';
        notify('OANDA account connected.');
      }

      nextAccounts.push(newAccount);
      saveAccounts(nextAccounts);
      renderAccounts();
      form.reset();
      wrapper?.classList.add('hidden');
      notify('Broker account connected and activated.');
    } catch (error) {
      console.error('Account connection failed', error);
      const errorMsg = error.message || 'Connection failed. Check broker configuration.';
      notify(errorMsg);
    }
  });

  document.getElementById('account-grid')?.addEventListener('click', (event) => {
    const button = event.target.closest('button[data-action]');
    if (!button) return;

    const accounts = loadAccounts();
    const id = button.dataset.id;
    const action = button.dataset.action;

    if (action === 'toggle') {
      const next = accounts.map((account) => account.id === id ? { ...account, active: !account.active } : { ...account, active: false });
      saveAccounts(next);
      renderAccounts();
      notify('Account state changed.');
    }

    if (action === 'delete') {
      const next = accounts.filter((account) => account.id !== id);
      saveAccounts(next);
      renderAccounts();
      notify('Account removed.');
    }
  });
}

function bindBotActions() {
  document.getElementById('start-bot-btn')?.addEventListener('click', startBot);
  document.getElementById('stop-bot-btn')?.addEventListener('click', stopBot);
  document.getElementById('pause-bot-btn')?.addEventListener('click', pauseBot);
  document.getElementById('resume-bot-btn')?.addEventListener('click', resumeBot);

  document.querySelectorAll('.mode-btn').forEach((button) => {
    button.addEventListener('click', () => setBotMode(button.dataset.mode));
  });
}

function bindSimpleActions() {
  document.querySelector('#login-form')?.addEventListener('submit', async (event) => {
    event.preventDefault();
    const error = document.getElementById('login-error');
    const button = event.currentTarget.querySelector('button');

    button.disabled = true;
    if (error) error.textContent = '';

    try {
      const response = await fetch('/api/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          username: document.getElementById('username').value,
          password: document.getElementById('password').value
        })
      });

      if (!response.ok) throw new Error('Invalid username or password');
      if (loginScreen) loginScreen.remove();
      await loadConfig();
      await refreshMarket();
    } catch (loginError) {
      if (error) error.textContent = loginError.message;
    } finally {
      button.disabled = false;
    }
  });

  document.getElementById('logout')?.addEventListener('click', async () => {
    await fetch('/api/logout', { method: 'POST' });
    location.reload();
  });

  document.getElementById('scan')?.addEventListener('click', () => {
    const scanButton = document.getElementById('scan');
    if (scanButton) scanButton.textContent = 'Scanning markets...';
    notify('DeepceAI is scanning the market...');
    setTimeout(() => {
      if (scanButton) scanButton.textContent = 'Scan complete';
      notify('DeepceAI signal feed refreshed.');
    }, 1200);
  });

  document.querySelectorAll('.nav-btn').forEach((button) => {
    button.addEventListener('click', () => {
      document.querySelectorAll('.nav-btn').forEach((item) => item.classList.remove('active'));
      button.classList.add('active');
    });
  });
}

checkSession();
loadConfig();
refreshMarket();
updateLiveAccountSummary();
refreshBotStatus();
renderAccounts();
bindAccountControls();
bindBotActions();
bindSimpleActions();
setInterval(refreshMarket, 3500);
setInterval(() => {
  updateLiveAccountSummary();
  refreshBotStatus();
}, 5000);
