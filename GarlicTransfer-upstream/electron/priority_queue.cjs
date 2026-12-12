// GarlicSaves Priority Queue: the account's priority status, read from
// GET /api/v1/account like the GarlicTransfer-iOS port does
// (SupporterMembership.swift), and the GarlicSaves pages to get, renew,
// manage or cancel it, opened in a window of the app.
const DEFAULT_ORIGIN = 'https://garlicsaves.com';
const MAX_BYTES = 64 * 1024;
const TIMEOUT_MS = 12 * 1000;
const DAY_MS = 24 * 60 * 60 * 1000;
// Pages the Priority Queue card opens. "manage" is the GarlicSaves account
// page, where a monthly plan is cancelled (billing goes through Stripe).
const PAGES = Object.freeze({ get: '/donate/priority', manage: '/account', dashboard: '/dashboard' });
// Sites the window may show itself: GarlicSaves and Stripe checkout/billing.
// Any other link opens in the default browser.
const STRIPE_HOSTS = ['stripe.com', 'stripe.network'];

// Function = Server Origin
// The configured server, https only; anything else falls back to GarlicSaves.
function serverOrigin(serverUrl) {
  try {
    const url = new URL(String(serverUrl || DEFAULT_ORIGIN));
    return url.protocol === 'https:' ? url.origin : DEFAULT_ORIGIN;
  } catch {
    return DEFAULT_ORIGIN;
  }
}

// Function = Priority Page
function priorityPage(kind, serverUrl) {
  if (!Object.hasOwn(PAGES, kind)) throw new Error('Unknown GarlicSaves page.');
  return new URL(PAGES[kind], serverOrigin(serverUrl)).href;
}

// Function = Window Allows
// True when the priority window may load this address itself.
function windowAllows(address, serverUrl) {
  let url;
  try { url = new URL(String(address)); } catch { return false; }
  if (url.protocol !== 'https:') return false;
  if (url.origin === serverOrigin(serverUrl)) return true;
  return STRIPE_HOSTS.some(host => url.hostname === host || url.hostname.endsWith(`.${host}`));
}

// Function = Parse Date
function parseDate(value) {
  if (value === null || value === undefined) return null;
  if (typeof value !== 'string' || value.length > 64) return undefined;
  const time = Date.parse(value);
  return Number.isFinite(time) ? new Date(time).toISOString() : undefined;
}

// Function = Parse Account
// The fields GarlicSaves sends (iOS GarlicSavesAccount). Billing fields may be
// null. Never guess a renewal or a period start from the expiry.
function parseAccount(data) {
  const bad = () => new Error('GarlicSaves sent account details this app does not understand.');
  if (!data || typeof data !== 'object') throw bad();
  const username = typeof data.username === 'string' ? data.username.trim() : '';
  if (!username || username.length > 512 || typeof data.supporter !== 'boolean') throw bad();
  const supporterUntil = parseDate(data.supporter_until);
  const nextRenewal = parseDate(data.next_renewal);
  if (supporterUntil === undefined || nextRenewal === undefined) throw bad();
  const type = typeof data.subscription_type === 'string' ? data.subscription_type.toLowerCase().replace(/[-\s]/g, '_') : '';
  return {
    username,
    supporter: data.supporter,
    supporterUntil,
    plan: type === 'monthly' ? 'monthly' : ['one_time', 'onetime', 'one_off', 'oneoff'].includes(type) ? 'oneTime' : 'unknown',
    autoRenew: typeof data.auto_renew === 'boolean' ? data.auto_renew : null,
    nextRenewal,
  };
}

// Function = Membership
// What the card shows: "active" (priority now), "expired" (a past expiry the
// server sent) or "none" (never taken, or no date to show).
function membership(account, now = Date.now()) {
  if (!account) return { state: 'none' };
  const expires = account.supporterUntil ? Date.parse(account.supporterUntil) : null;
  const active = account.supporter && (expires === null || expires > now);
  if (!active && !(expires !== null && expires <= now)) return { state: 'none', plan: account.plan };
  const days = expires === null ? null : Math.max(0, Math.ceil((expires - now) / DAY_MS));
  return {
    state: active ? 'active' : 'expired',
    plan: account.plan,
    expiresAt: account.supporterUntil,
    daysLeft: days,
    autoRenew: account.plan === 'oneTime' ? false : account.autoRenew,
    nextRenewal: active && account.autoRenew === true ? account.nextRenewal : null,
  };
}

// Function = Account Reader
// Reads the account of the authorized installation. Never logs the answer or
// the key. A refused key gives { state: 'rejected' }, no key { state: 'unauthorized' }.
function createAccountReader({ fetchImpl, settings, now = () => Date.now() }) {
  let pending = null;
  async function read() {
    if (pending) return pending;
    pending = (async () => {
      const current = settings() || {};
      const key = String(current.workerKey || '').trim();
      if (!key) return { state: 'unauthorized' };
      const headers = { Accept: 'application/json', 'X-Worker-Key': key };
      const installation = String(current.installationId || '').trim();
      if (installation) headers['X-Installation-Id'] = installation;
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
      try {
        const response = await fetchImpl(new URL('/api/v1/account', serverOrigin(current.serverUrl)).href, {
          headers, signal: controller.signal, cache: 'no-store',
        });
        if (response.status === 401 || response.status === 403) return { state: 'rejected' };
        if (!response.ok) throw new Error(`GarlicSaves account status is not available (HTTP ${response.status}).`);
        const text = await response.text();
        if (text.length > MAX_BYTES) throw new Error('GarlicSaves sent account details this app does not understand.');
        let data;
        try { data = JSON.parse(text); } catch { throw new Error('GarlicSaves sent account details this app does not understand.'); }
        const account = parseAccount(data);
        return { state: 'ok', username: account.username, membership: membership(account, now()), checked: new Date(now()).toISOString() };
      } catch (error) {
        return { state: 'unavailable', error: error.name === 'AbortError' ? 'GarlicSaves did not answer in time.' : error.message };
      } finally {
        clearTimeout(timer);
      }
    })();
    try { return await pending; } finally { pending = null; }
  }
  return { read };
}

// Function = Priority Window
// One window of the app for the GarlicSaves pages (sign in, checkout, account).
// Its own persistent session keeps the GarlicSaves sign-in; no Node.js, no
// preload. The promise resolves when the window closes, so the card can read
// the status again.
function createPriorityWindow({ BrowserWindow, session, shell, parent, settings, title = 'GarlicSaves' }) {
  let current = null;
  let closed = null;
  async function open(kind) {
    const { serverUrl, proxyUrl } = settings() || {};
    const url = priorityPage(kind, serverUrl);
    if (current && !current.isDestroyed()) {
      current.loadURL(url);
      current.show();
      current.focus();
      return closed;
    }
    const ses = session.fromPartition('persist:garlicsaves-priority');
    ses.setPermissionRequestHandler((_contents, _permission, callback) => callback(false));
    await ses.setProxy(proxyUrl ? { mode: 'fixed_servers', proxyRules: String(proxyUrl), proxyBypassRules: '<-loopback>' } : { mode: 'system' });
    const owner = typeof parent === 'function' ? parent() : parent;
    const win = new BrowserWindow({
      width: 1040, height: 780, minWidth: 420, minHeight: 480,
      parent: owner && !owner.isDestroyed() ? owner : undefined,
      title, autoHideMenuBar: true, show: false,
      webPreferences: { session: ses, sandbox: true, contextIsolation: true, nodeIntegration: false, spellcheck: false },
    });
    current = win;
    const outside = target => {
      if (/^https:\/\//i.test(target)) shell.openExternal(target);
    };
    win.webContents.setWindowOpenHandler(({ url: target }) => {
      if (windowAllows(target, serverUrl)) win.loadURL(target);
      else outside(target);
      return { action: 'deny' };
    });
    win.webContents.on('will-navigate', (event, target) => {
      if (windowAllows(target, serverUrl)) return;
      event.preventDefault();
      outside(target);
    });
    win.once('ready-to-show', () => win.show());
    closed = new Promise(resolve => win.once('closed', () => {
      if (current === win) current = null;
      resolve({ closed: true });
    }));
    win.loadURL(url);
    return closed;
  }
  function close() {
    if (current && !current.isDestroyed()) current.close();
  }
  return { open, close, isOpen: () => Boolean(current && !current.isDestroyed()) };
}

module.exports = {
  PAGES, serverOrigin, priorityPage, windowAllows, parseAccount, membership,
  createAccountReader, createPriorityWindow,
};
