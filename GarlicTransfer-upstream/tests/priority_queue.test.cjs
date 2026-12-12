// GarlicSaves Priority Queue: account status, membership, window and card.
const test = require('node:test');
const assert = require('node:assert/strict');
const { EventEmitter } = require('node:events');
const { JSDOM } = require('jsdom');
const {
  priorityPage, windowAllows, parseAccount, membership, createAccountReader, createPriorityWindow,
} = require('../electron/priority_queue.cjs');
const view = require('../electron/priority_queue_view.js');

const NOW = Date.parse('2026-12-08T12:00:00Z');
const DAY = 24 * 60 * 60 * 1000;
const account = fields => ({ username: 'tester', supporter: false, supporter_until: null, subscription_type: null, auto_renew: null, next_renewal: null, ...fields });

test('GarlicSaves pages stay on the configured https server', () => {
  assert.equal(priorityPage('get'), 'https://garlicsaves.com/donate/priority');
  assert.equal(priorityPage('manage', 'https://garlicsaves.com/'), 'https://garlicsaves.com/account');
  assert.equal(priorityPage('manage', 'http://evil.example'), 'https://garlicsaves.com/account');
  assert.equal(priorityPage('get', 'not a url'), 'https://garlicsaves.com/donate/priority');
  assert.throws(() => priorityPage('constructor'), /Unknown GarlicSaves page/);
});

test('the priority window only shows GarlicSaves and Stripe', () => {
  for (const url of ['https://garlicsaves.com/login', 'https://checkout.stripe.com/c/pay/x', 'https://billing.stripe.com/p/session/x', 'https://js.stripe.com/v3', 'https://m.stripe.network/inner.html']) {
    assert.equal(windowAllows(url), true, url);
  }
  for (const url of ['http://garlicsaves.com/login', 'https://garlicsaves.com.evil.example/', 'https://evilstripe.com/', 'https://github.com/', 'javascript:alert(1)', 'file:///etc/passwd']) {
    assert.equal(windowAllows(url), false, url);
  }
});

test('account answers are checked like the iOS port', () => {
  const parsed = parseAccount(account({ supporter: true, supporter_until: '2026-12-20T00:00:00Z', subscription_type: 'Monthly', auto_renew: true, next_renewal: '2026-12-20T00:00:00.000Z' }));
  assert.deepEqual(parsed, { username: 'tester', supporter: true, supporterUntil: '2026-12-20T00:00:00.000Z', plan: 'monthly', autoRenew: true, nextRenewal: '2026-12-20T00:00:00.000Z' });
  assert.equal(parseAccount(account({ subscription_type: 'one-time' })).plan, 'oneTime');
  assert.equal(parseAccount(account({ subscription_type: 'lifetime' })).plan, 'unknown');
  for (const bad of [null, [], account({ username: ' ' }), account({ supporter: 'yes' }), account({ supporter_until: 'soon' }), account({ next_renewal: 12 }), account({ username: 'x'.repeat(513) })]) {
    assert.throws(() => parseAccount(bad), /does not understand/);
  }
});

test('membership says active, expired or not taken, with the days left', () => {
  const at = days => new Date(NOW + days * DAY).toISOString();
  assert.deepEqual(membership(parseAccount(account()), NOW), { state: 'none', plan: 'unknown' });
  const monthly = membership(parseAccount(account({ supporter: true, supporter_until: at(12.2), subscription_type: 'monthly', auto_renew: true, next_renewal: at(12.2) })), NOW);
  assert.equal(monthly.state, 'active');
  assert.equal(monthly.daysLeft, 13);
  assert.equal(monthly.autoRenew, true);
  assert.equal(monthly.nextRenewal, at(12.2));
  const once = membership(parseAccount(account({ supporter: true, supporter_until: at(3), subscription_type: 'one_time', auto_renew: true })), NOW);
  assert.equal(once.autoRenew, false, 'a one-time plan never renews');
  assert.equal(once.nextRenewal, null);
  const ended = membership(parseAccount(account({ supporter: false, supporter_until: at(-2), subscription_type: 'monthly', auto_renew: false })), NOW);
  assert.deepEqual([ended.state, ended.daysLeft, ended.nextRenewal], ['expired', 0, null]);
  const pastButFlagged = membership(parseAccount(account({ supporter: true, supporter_until: at(-1) })), NOW);
  assert.equal(pastButFlagged.state, 'expired', 'an expiry in the past wins over supporter: true');
  const openEnded = membership(parseAccount(account({ supporter: true })), NOW);
  assert.deepEqual([openEnded.state, openEnded.daysLeft], ['active', null]);
});

test('the account reader sends the key and the installation, and reads refusals', async () => {
  const calls = [];
  const reply = (status, body) => ({ ok: status >= 200 && status < 300, status, text: async () => body });
  let next = reply(200, JSON.stringify(account({ supporter: true, supporter_until: '2026-12-30T00:00:00Z', subscription_type: 'monthly', auto_renew: false })));
  const settings = { serverUrl: 'https://garlicsaves.com', workerKey: ' key-1 ', installationId: 'install-1' };
  const reader = createAccountReader({ fetchImpl: async (url, options) => { calls.push([url, options.headers]); return next; }, settings: () => settings, now: () => NOW });
  const ok = await reader.read();
  assert.equal(ok.state, 'ok');
  assert.equal(ok.username, 'tester');
  assert.equal(ok.membership.state, 'active');
  assert.equal(ok.membership.autoRenew, false);
  assert.deepEqual(calls[0], ['https://garlicsaves.com/api/v1/account', { Accept: 'application/json', 'X-Worker-Key': 'key-1', 'X-Installation-Id': 'install-1' }]);
  next = reply(401, '{"error":"Missing X-Worker-Key header"}');
  assert.deepEqual(await reader.read(), { state: 'rejected' });
  next = reply(500, 'oops');
  assert.match((await reader.read()).error, /HTTP 500/);
  next = reply(200, '<html>');
  assert.match((await reader.read()).error, /does not understand/);
  next = reply(200, 'x'.repeat(70 * 1024));
  assert.equal((await reader.read()).state, 'unavailable');
  settings.workerKey = '';
  const count = calls.length;
  assert.deepEqual(await reader.read(), { state: 'unauthorized' });
  assert.equal(calls.length, count, 'no request without a key');
  const slow = createAccountReader({ fetchImpl: async () => { const error = new Error('aborted'); error.name = 'AbortError'; throw error; }, settings: () => ({ workerKey: 'k' }) });
  assert.deepEqual(await slow.read(), { state: 'unavailable', error: 'GarlicSaves did not answer in time.' });
});

function fakeElectron() {
  const opened = [];
  const windows = [];
  const partition = { permission: null, proxy: null, setPermissionRequestHandler(fn) { this.permission = fn; }, async setProxy(value) { this.proxy = value; } };
  class FakeWindow extends EventEmitter {
    constructor(options) {
      super();
      this.options = options;
      this.urls = [];
      this.destroyed = false;
      this.webContents = new EventEmitter();
      this.webContents.setWindowOpenHandler = handler => { this.openHandler = handler; };
      windows.push(this);
    }
    loadURL(url) { this.urls.push(url); }
    isDestroyed() { return this.destroyed; }
    show() {} focus() {}
    close() { this.destroyed = true; this.emit('closed'); }
  }
  return {
    opened, windows, partition,
    BrowserWindow: FakeWindow,
    session: { fromPartition: name => { partition.name = name; return partition; } },
    shell: { openExternal: url => opened.push(url) },
  };
}

test('the GarlicSaves window keeps its own session, blocks other sites and ends on close', async () => {
  const electron = fakeElectron();
  const priority = createPriorityWindow({ ...electron, parent: null, settings: () => ({ serverUrl: 'https://garlicsaves.com', proxyUrl: 'socks5://127.0.0.1:1080' }) });
  const closed = priority.open('get');
  await new Promise(resolve => setImmediate(resolve));
  const [win] = electron.windows;
  assert.equal(electron.partition.name, 'persist:garlicsaves-priority');
  assert.deepEqual(electron.partition.proxy, { mode: 'fixed_servers', proxyRules: 'socks5://127.0.0.1:1080', proxyBypassRules: '<-loopback>' });
  let allowed = null;
  electron.partition.permission(null, 'notifications', value => { allowed = value; });
  assert.equal(allowed, false);
  const prefs = win.options.webPreferences;
  assert.deepEqual([prefs.sandbox, prefs.contextIsolation, prefs.nodeIntegration, prefs.preload], [true, true, false, undefined]);
  assert.deepEqual(win.urls, ['https://garlicsaves.com/donate/priority']);
  assert.deepEqual(win.openHandler({ url: 'https://checkout.stripe.com/c/pay/1' }), { action: 'deny' });
  assert.equal(win.urls.at(-1), 'https://checkout.stripe.com/c/pay/1', 'checkout opens in the same window');
  win.openHandler({ url: 'https://discord.gg/garlic' });
  assert.deepEqual(electron.opened, ['https://discord.gg/garlic']);
  let prevented = false;
  win.webContents.emit('will-navigate', { preventDefault: () => { prevented = true; } }, 'https://example.com/');
  assert.equal(prevented, true);
  win.webContents.emit('will-navigate', { preventDefault: () => { throw new Error('should stay'); } }, 'https://garlicsaves.com/account');
  const again = priority.open('manage');
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(electron.windows.length, 1, 'one window at a time');
  assert.equal(win.urls.at(-1), 'https://garlicsaves.com/account');
  assert.equal(priority.isOpen(), true);
  win.close();
  assert.deepEqual(await closed, { closed: true });
  assert.deepEqual(await again, { closed: true });
  assert.equal(priority.isOpen(), false);
});

function card() {
  const dom = new JSDOM(`<div id="priorityCard"><div id="priorityBody"></div>
    <button id="priorityGetBtn"></button><button id="priorityManageBtn" hidden></button><button id="priorityRefreshBtn"></button>
    <p id="priorityStatus"></p></div>`);
  return dom.window.document.getElementById('priorityCard');
}

test('the card shows every state with the right buttons', () => {
  const el = card();
  const text = () => el.querySelector('#priorityBody').textContent;
  const get = el.querySelector('#priorityGetBtn'), manage = el.querySelector('#priorityManageBtn');
  view.render(el, { state: 'unauthorized' }, { language: 'en-US' });
  assert.match(text(), /Not signed in.*Authorize this installation.*\$5 per month/);
  assert.deepEqual([get.textContent, get.hidden, manage.hidden], ['Get priority', false, true]);
  view.render(el, { state: 'ok', username: 'tester', membership: { state: 'none' } });
  assert.match(text(), /Not taken.*free queue/);
  const active = { state: 'active', plan: 'monthly', expiresAt: '2026-12-20T00:00:00.000Z', daysLeft: 12, autoRenew: true, nextRenewal: '2026-12-20T00:00:00.000Z' };
  view.render(el, { state: 'ok', username: 'tester', membership: active, checked: '2026-12-08T12:00:00.000Z' }, { language: 'en-US' });
  assert.match(text(), /Priority active/);
  assert.match(text(), /12days left/);
  assert.match(text(), /PlanMonthly plan/);
  assert.match(text(), /Ends onDec 20, 2026/);
  assert.match(text(), /Automatic renewalOn/);
  assert.match(text(), /Next renewalDec 20, 2026/);
  assert.match(text(), /cancel it/);
  assert.ok(el.querySelector('[data-youtube-private]').textContent === 'tester', 'the account name blurs in Privacy mode');
  assert.deepEqual([get.hidden, manage.hidden, el.dataset.priority], [true, false, 'active']);
  view.render(el, { state: 'ok', membership: { ...active, plan: 'oneTime', autoRenew: false, nextRenewal: null, daysLeft: 1 } });
  assert.match(text(), /1day left/);
  assert.doesNotMatch(text(), /Automatic renewal/);
  assert.deepEqual([get.textContent, get.hidden], ['Renew priority', false]);
  view.render(el, { state: 'ok', membership: { ...active, state: 'expired', daysLeft: 0, autoRenew: false, nextRenewal: null } });
  assert.match(text(), /Priority expired.*Access has ended.*Ended on/);
  assert.doesNotMatch(text(), /Next renewal/);
  assert.equal(get.textContent, 'Renew priority');
  view.render(el, { state: 'rejected' });
  assert.match(text(), /Key refused/);
  assert.equal(manage.hidden, false);
  view.render(el, { state: 'unavailable', error: 'GarlicSaves account status is not available (HTTP 502).' });
  assert.match(text(), /Status unavailable.*HTTP 502/);
});

test('the card translates its texts', () => {
  const el = card();
  const t = (source, ...values) => `«${typeof source === 'string' ? source : source.join('{}')}»${values.join('')}`;
  view.render(el, { state: 'ok', membership: { state: 'none' } }, { t });
  assert.match(el.textContent, /«Not taken»/);
  assert.match(el.querySelector('#priorityGetBtn').textContent, /«Get priority»/);
});

test('opening GarlicSaves reads the status again when the window closes', async () => {
  const el = card();
  const calls = [];
  let finish;
  const api = {
    priorityStatus: async () => { calls.push('status'); return { state: 'ok', membership: { state: 'none' } }; },
    priorityOpen: kind => { calls.push(kind); return new Promise(resolve => { finish = resolve; }); },
  };
  const control = view.wire(el, api);
  assert.equal(view.wire(el, api), null, 'wired once');
  assert.match(el.textContent, /Checking your GarlicSaves account/);
  await control.refresh();
  assert.match(el.textContent, /Not taken/);
  el.querySelector('#priorityGetBtn').click();
  await new Promise(resolve => setImmediate(resolve));
  assert.match(el.querySelector('#priorityStatus').textContent, /open in a window/);
  finish({ closed: true });
  await new Promise(resolve => setTimeout(resolve, 10));
  assert.deepEqual(calls, ['status', 'get', 'status']);
  assert.equal(el.querySelector('#priorityStatus').textContent, '');
  api.priorityOpen = async () => { throw new Error('no window'); };
  await control.open('manage');
  assert.match(el.querySelector('#priorityStatus').textContent, /Could not open GarlicSaves: no window/);
});
