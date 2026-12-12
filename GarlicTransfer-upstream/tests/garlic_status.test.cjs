// GarlicSaves queue and workers online.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM } = require('jsdom');
const { parseStats, level, createStatusReader } = require('../electron/garlic_status.cjs');

const NOW = Date.UTC(2026, 11, 6, 12, 0, 0);
const sample = (queued, workers) => ({ queued, workers_online: workers, online_now: 40, stats: { rate: '97.5%', done: 10, failed: 1, total: 11, spm: 2 },
  timestamp: NOW / 1000 - 30 });

test('the load rule matches the iOS port', () => {
  assert.equal(level(0, 0), 'down');
  assert.equal(level(1, 4), 'ok');
  assert.equal(level(2, 4), 'busy');
  const parsed = parseStats(sample(3, 12), NOW);
  assert.deepEqual({ ...parsed, updated: undefined, details: undefined }, { queued: 3, workersOnline: 12, onlineNow: 40, freeQueued: null, freeRunning: null, freeQueueClosed: null, priorityQueued: null, priorityRunning: null, successRate: '97.5%', updated: undefined, fresh: true, level: 'ok', details: undefined });
  assert.deepEqual(parsed.details.totals, { done: 10, failed: 1, total: 11, perMinute: 2, rate: '97.5%', keysPerMinute: null, savesPerMinute: null });
  assert.equal(parseStats({ ...sample(3, 12), timestamp: NOW / 1000 - 3600 }, NOW).fresh, false);
  assert.throws(() => parseStats({ queued: -1, workers_online: 2 }, NOW), /does not understand/);
  assert.throws(() => parseStats(null, NOW), /does not understand/);
});

test('the reader asks the configured HTTPS server once a minute at most', async () => {
  const urls = [];
  let clock = NOW;
  const reader = createStatusReader({
    fetchImpl: async url => { urls.push(url); return { ok: true, status: 200, text: async () => JSON.stringify(sample(5, 2)) }; },
    serverUrl: () => 'https://garlicsaves.com/some/path', now: () => clock,
  });
  assert.equal((await reader.read()).level, 'busy');
  await reader.read();
  assert.deepEqual(urls, ['https://garlicsaves.com/api/v1/stats']);
  clock += 61000;
  await reader.read();
  await reader.read({ force: true });
  assert.equal(urls.length, 3);
  const plain = createStatusReader({ fetchImpl: async url => { urls.push(url); return { ok: false, status: 503, text: async () => '' }; },
    serverUrl: () => 'http://example.test', now: () => clock });
  await assert.rejects(plain.read(), /HTTP 503/);
  assert.equal(urls.at(-1), 'https://garlicsaves.com/api/v1/stats', 'never plain HTTP');
});

test('the sidebar shows the load and hides it while a jailbroken PS5 makes the keys', async () => {
  const dom = new JSDOM(`<input id="useRemoteOracle" type="checkbox" checked>
    <button id="garlicStatus" hidden><span id="garlicStatusDetail"></span></button>`, { url: 'http://localhost/', runScripts: 'outside-only' });
  const { window } = dom;
  try {
    window.eval(fs.readFileSync(path.join(__dirname, '../electron/garlic_status_ui.js'), 'utf8'));
    let status = { queued: 9, workersOnline: 3, level: 'busy' };
    const api = { garlicStatus: async () => status };
    const ui = window.GarlicStatusUi;
    ui.wireGarlicStatus(api, { setTimer: () => 0 });
    const badge = window.document.getElementById('garlicStatus');
    badge.click();
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(badge.hidden, false);
    assert.equal(badge.dataset.level, 'busy');
    assert.equal(window.document.getElementById('garlicStatusDetail').textContent, 'Busy: 9 waiting, 3 workers');
    status = { error: 'offline' };
    window.document.getElementById('useRemoteOracle').checked = false;
    window.document.getElementById('useRemoteOracle').dispatchEvent(new window.Event('change'));
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(badge.hidden, true, 'hidden while a jailbroken PS5 makes the keys');
    assert.deepEqual(ui.garlicStatusText({ error: 'x' }).level, 'unknown');
    // The sidebar shows the same queue as the panel's big tile.
    const both = { level: 'busy', queued: 436, freeQueued: 397, priorityQueued: 4, workersOnline: 36 };
    assert.equal(ui.garlicStatusText(both).text, 'Busy: 397 waiting, 36 workers', 'free queue, like the panel');
    assert.equal(ui.garlicStatusText(both, true).text, 'Busy: 4 waiting, 36 workers', 'a member sees the Priority Queue');
    assert.equal(ui.garlicStatusText({ level: 'ok', queued: 3, workersOnline: 12 }).text, '12 workers online, 3 waiting', 'older server: all queues');
  } finally {
    dom.window.close();
  }
});

const FULL = {
  queued: 6, workers_online: 4, online_now: 37, total_users: 12840, users_per_day: 142.6, wau: 2210, weekly_jobs: 18311,
  stats: { done: 401233, failed: 9817, total: 411050, spm: 3.6, rate: '97.6%' },
  op_stats: [
    { operation: 'decrypt', done: '120000', failed: '2100', total: '122100', rate: '98.3%' },
    { operation: 'ppr_derive', done: '200000', failed: '5000', total: '205000', rate: '97.6%' },
    { operation: 'bogus', done: '9', failed: '1', total: '5', rate: '50%' },
    { operation: 'decrypt', done: '1', failed: '0', total: '1', rate: '100%' },
  ],
  timestamp: NOW / 1000 - 90,
};

test('the details of /api/v1/stats are read like the iOS dashboard, and wrong values are left out', () => {
  const { parseDetails } = require('../electron/garlic_status.cjs');
  const details = parseDetails(FULL);
  assert.equal(details.totalUsers, 12840);
  assert.equal(details.usersPerDay, 142.6);
  assert.deepEqual(details.operations.map(item => item.operation), ['ppr_derive', 'decrypt'], 'sorted, invalid and duplicate rows dropped');
  const broken = parseDetails({ total_users: -4, users_per_day: 'x', stats: { done: 9, failed: 0, total: 3, rate: '120%' }, op_stats: 'nope' });
  assert.equal(broken.totalUsers, null);
  assert.equal(broken.usersPerDay, null);
  assert.equal(broken.totals.done, null);
  assert.equal(broken.totals.rate, '');
  assert.deepEqual(broken.operations, []);
});

test('the statistics panel draws the load, the tiles and the jobs by operation, and keeps old values when a refresh fails', () => {
  const { render } = require('../electron/garlic_stats_view.js');
  const dom = new JSDOM('<div id="panel"></div>');
  const panel = dom.window.document.getElementById('panel');
  const status = parseStats(FULL, NOW);
  render(panel, status, { language: 'en', now: NOW });
  assert.match(panel.querySelector('.gs-pill').textContent, /Busy/);
  assert.equal(panel.querySelector('.gs-pill').classList.contains('gs-busy'), true);
  assert.match(panel.querySelector('.gs-updated').textContent, /minute ago|minutes ago/);
  assert.deepEqual([...panel.querySelectorAll('.gs-tile-hero .gs-value')].map(node => node.textContent), ['6/500', '4', '37']);
  const queue = panel.querySelector('.gs-tile-hero');
  assert.equal(queue.classList.contains('gs-over'), false, 'busy, but under the free queue limit: not red');
  assert.match(panel.textContent, /About 1\.5 job\(s\) waiting per worker/);
  assert.match(panel.textContent, /12,840/);
  assert.deepEqual([...panel.querySelectorAll('.gs-op-name')].map(node => node.textContent), ['Transfer keys (PPR)', 'Decrypt']);
  assert.equal(panel.querySelector('.gs-op-fill').style.getPropertyValue('--share'), '100%');
  assert.equal(panel.querySelectorAll('svg.gs-icon').length, 13);
  render(panel, { error: 'offline' }, { language: 'en', now: NOW, previous: status });
  assert.match(panel.textContent, /Could not refresh the statistics/);
  assert.match(panel.textContent, /12,840/, 'the last values stay');
  render(panel, { error: 'offline' }, { language: 'en', now: NOW });
  assert.match(panel.textContent, /Statistics unavailable/);
  render(panel, { error: 'offline' }, { language: 'fr', now: NOW, previous: status });
  assert.match(panel.textContent, /12\s840/, 'numbers in the interface language');
  dom.window.close();
});

test('the watch reads GarlicSaves every 5 seconds in the main process, one request at a time', async () => {
  const { createStatusWatch } = require('../electron/garlic_status.cjs');
  const timers = [];
  const sent = [];
  let reads = 0, fail = false;
  const reader = { read: async ({ force }) => { assert.equal(force, true); reads++; if (fail) throw new Error('offline'); return { queued: reads, workersOnline: 2, level: 'ok' }; } };
  const watch = createStatusWatch({ reader, send: update => sent.push(update), setTimer: (fn, ms) => { timers.push({ fn, ms }); return timers.length; }, clearTimer: () => {}, now: () => 0 });
  assert.equal(watch.watch(true), true);
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(reads, 1);
  assert.equal(sent[0].status.queued, 1);
  assert.equal(sent[0].checkedAt, new Date(0).toISOString());
  assert.equal(timers.at(-1).ms, 5000);
  const flush = async () => { for (let i = 0; i < 4; i++) await new Promise(resolve => setImmediate(resolve)); };
  timers.at(-1).fn(); await flush();
  assert.equal(reads, 2);
  fail = true;
  timers.at(-1).fn(); await flush();
  assert.equal(sent.at(-1).status.error, 'offline');
  assert.equal(timers.at(-1).ms, 15000, 'a failing server is asked less often');
  fail = false;
  const both = await Promise.all([watch.refresh(), watch.refresh()]);
  assert.equal(both[0], both[1], 'two Refresh clicks share one request');
  watch.watch(false);
  const before = reads;
  timers.at(-1).fn(); await flush();
  assert.equal(reads, before, 'nothing is read once the window stops watching');
});

test('pushed updates repaint the sidebar and the open panel only when GarlicSaves changed', async () => {
  const dom = new JSDOM(`<input id="useRemoteOracle" type="checkbox" checked>
    <button id="garlicStatus" hidden><span id="garlicStatusDetail"></span></button><div id="log"></div>
    <dialog id="garlicStatsDialog"><div id="garlicStatsBody"></div><button id="garlicStatsRefresh"></button><span id="garlicStatsChecked"></span></dialog>`, { url: 'http://localhost/', pretendToBeVisual: true, runScripts: 'outside-only' });
  const { window } = dom;
  try {
    window.HTMLDialogElement.prototype.showModal = function () { this.open = true; };
    window.HTMLDialogElement.prototype.close = function () { this.open = false; this.dispatchEvent(new window.Event('close')); };
    window.eval(fs.readFileSync(path.join(__dirname, '../electron/garlic_stats_view.js'), 'utf8'));
    window.eval(fs.readFileSync(path.join(__dirname, '../electron/garlic_status_ui.js'), 'utf8'));
    let listener = null;
    const watches = [];
    let renders = 0;
    const realRender = window.GarlicStatsView.render;
    window.GarlicStatsView.render = (...args) => { renders++; return realRender(...args); };
    const status = { queued: 4, workersOnline: 8, level: 'ok', details: {} };
    const api = { garlicStatus: async () => status, watchGarlicStatus: on => watches.push(on), onGarlicStatus: fn => { listener = fn; } };
    window.GarlicStatusUi.wireGarlicStatus(api, { setTimer: () => { throw new Error('no page timer when the main process pushes'); } });
    window.document.getElementById('garlicStatus').click();
    await new Promise(resolve => setImmediate(resolve));
    await new Promise(resolve => setImmediate(resolve));
    assert.deepEqual(watches, [true]);
    const detail = window.document.getElementById('garlicStatusDetail');
    assert.equal(detail.textContent, '8 workers online, 4 waiting');
    const after = renders;
    listener({ status: { ...status }, checkedAt: '2026-12-07T20:00:05.000Z' });
    assert.equal(renders, after, 'same figures: the panel is not drawn again');
    assert.match(window.document.getElementById('garlicStatsChecked').textContent, /Checked at/);
    listener({ status: { ...status, queued: 30, level: 'busy' }, checkedAt: '2026-12-07T20:00:10.000Z' });
    assert.equal(renders, after + 1);
    assert.equal(detail.textContent, 'Busy: 30 waiting, 8 workers');
    window.document.getElementById('useRemoteOracle').checked = false;
    window.document.getElementById('useRemoteOracle').dispatchEvent(new window.Event('change'));
    window.document.getElementById('garlicStatsDialog').close();
    assert.deepEqual(watches, [true, false], 'the main process stops once nothing shows the status');
  } finally {
    dom.window.close();
  }
});

test('"Jobs waiting" turns red only above the free queue limit of 500, and back', () => {
  const { render, FREE_QUEUE_LIMIT } = require('../electron/garlic_stats_view.js');
  assert.equal(FREE_QUEUE_LIMIT, 500);
  const dom = new JSDOM('<div id="panel"></div>');
  const panel = dom.window.document.getElementById('panel');
  const tiles = () => [...panel.querySelectorAll('.gs-tile-hero')];
  for (const [queued, over] of [[500, false], [501, true], [1204, true], [12, false]]) {
    render(panel, parseStats({ ...FULL, queued, workers_online: 4 }, NOW), { language: 'en', now: NOW });
    const [queue, workers, online] = tiles();
    assert.equal(queue.classList.contains('gs-over'), over, `${queued} waiting`);
    assert.equal(queue.querySelector('.gs-value').textContent, `${queued.toLocaleString('en')}/500`);
    assert.equal(Boolean(queue.querySelector('.gs-limit')), over);
    for (const tile of [workers, online]) assert.equal(tile.classList.contains('gs-over'), false, 'only the queue turns red');
  }
  render(panel, parseStats({ ...FULL, queued: 1204, workers_online: 4 }, NOW), { language: 'fr', now: NOW });
  assert.match(panel.querySelector('.gs-tile-hero .gs-value').textContent, /^1\s204\/500$/);
  dom.window.close();
});

// GET /api/v1/stats as GarlicSaves sends it in December 2026: both queues,
// counts in strings, and requests per minute.
const LIVE = {
  free_queue_closed: true, free_queued: 123, free_running: 50, online_now: 644,
  op_stats: [{ done: '1045666', failed: '5114', operation: 'ppr_derive', rate: '99%', total: '1050896' }],
  priority_queued: 4, priority_running: 3, queued: 177,
  stats: { done: '1919472', failed: '58831', ppr_submissions_per_min: 64.6, rate: '97%', save_submissions_per_min: 66.3, spm: 53.1, total: '1984595', total_display: '1.98M' },
  timestamp: NOW / 1000 - 20, total_users: 93517, users_per_day: 5737.3, wau: 40161, weekly_jobs: 1131438, workers_online: 30,
};

test('both GarlicSaves queues and the requests per minute are read, counts in strings included', () => {
  const status = parseStats(LIVE, NOW);
  assert.deepEqual([status.freeQueued, status.freeRunning, status.freeQueueClosed, status.priorityQueued, status.priorityRunning],
    [123, 50, true, 4, 3]);
  assert.deepEqual(status.details.totals, { done: 1919472, failed: 58831, total: 1984595, perMinute: 53.1, rate: '97%', keysPerMinute: 64.6, savesPerMinute: 66.3 });
  const old = parseStats({ queued: 2, workers_online: 1 }, NOW);
  assert.deepEqual([old.freeQueued, old.freeQueueClosed, old.priorityQueued], [null, null, null], 'an older server still works');
});

test('without the Priority Queue the panel shows the free queue, closed or over the limit in red', () => {
  const { render } = require('../electron/garlic_stats_view.js');
  const dom = new JSDOM('<div id="panel"></div>');
  const panel = dom.window.document.getElementById('panel');
  for (const priority of [null, { state: 'none' }, { state: 'expired', plan: 'monthly' }]) {
    render(panel, parseStats(LIVE, NOW), { language: 'en', now: NOW, priority });
    assert.equal(panel.querySelector('.gs-queue-title').textContent, 'Free queue');
    assert.deepEqual([...panel.querySelectorAll('.gs-tile-hero .gs-label')].map(node => node.textContent),
      ['Jobs waiting', 'Jobs running', 'Workers online', 'Users online now']);
    assert.deepEqual([...panel.querySelectorAll('.gs-tile-hero .gs-value')].map(node => node.textContent), ['123/500', '50', '30', '644']);
    assert.equal(panel.querySelector('.gs-hero-queue').classList.contains('gs-over'), true, 'closed by GarlicSaves: red');
    assert.match(panel.querySelector('.gs-hero-queue .gs-limit').textContent, /closed the free queue/);
    assert.match(panel.querySelector('.gs-queue-closed').textContent, /Closed for now/);
    assert.equal(panel.textContent.includes('Priority jobs'), false, 'no priority figures for a free user');
  }
  render(panel, parseStats({ ...LIVE, free_queue_closed: false }, NOW), { language: 'en', now: NOW });
  assert.equal(panel.querySelector('.gs-hero-queue').classList.contains('gs-over'), false, 'open and under 500: normal');
  assert.equal(panel.querySelector('.gs-queue-closed'), null);
  const labels = [...panel.querySelectorAll('.gs-grid .gs-label')].map(node => node.textContent);
  for (const label of ['Jobs waiting in all queues', 'Saves per minute', 'Transfer key requests per minute', 'Save requests per minute'])
    assert.ok(labels.includes(label), label);
  assert.match(panel.textContent, /64\.6/);
  dom.window.close();
});

test('with the Priority Queue (monthly or 31 days) the panel shows that queue instead of XX/500, and back when it ends', () => {
  const { render } = require('../electron/garlic_stats_view.js');
  const dom = new JSDOM('<div id="panel"></div>');
  const panel = dom.window.document.getElementById('panel');
  for (const plan of ['monthly', 'oneTime']) {
    render(panel, parseStats(LIVE, NOW), { language: 'en', now: NOW,
      priority: { state: 'active', plan, expiresAt: '2027-01-10T12:00:00Z', daysLeft: 31 } });
    assert.equal(panel.querySelector('.gs-queue-title').textContent, 'Your Priority Queue');
    assert.match(panel.querySelector('.gs-queue-priority').textContent, /Active until January 10, 2027/);
    assert.deepEqual([...panel.querySelectorAll('.gs-tile-hero .gs-label')].map(node => node.textContent),
      ['Priority jobs waiting', 'Priority jobs running', 'Workers online', 'Users online now']);
    assert.deepEqual([...panel.querySelectorAll('.gs-tile-hero .gs-value')].map(node => node.textContent), ['4', '3', '30', '644']);
    assert.equal(panel.querySelector('.gs-hero-queue'), null, 'no XX/500 for a member');
    assert.equal(panel.querySelector('.gs-over'), null, 'the closed free queue does not concern a member');
    assert.equal(panel.querySelector('.gs-queue-closed'), null);
  }
  render(panel, parseStats(LIVE, NOW), { language: 'en', now: NOW, priority: { state: 'expired', plan: 'oneTime' } });
  assert.equal(panel.querySelector('.gs-hero-queue .gs-value').textContent, '123/500', 'the free queue is back');
  dom.window.close();
});

test('the Priority Queue card tells the statistics panel each status it reads', async () => {
  const view = require('../electron/priority_queue_view.js');
  const dom = new JSDOM('<section id="card"><div id="priorityBody"></div><p id="priorityStatus"></p><button id="priorityGetBtn"></button><button id="priorityManageBtn"></button><button id="priorityRefreshBtn"></button></section>');
  const seen = [];
  const status = { state: 'ok', username: 'player', membership: { state: 'active', plan: 'monthly', expiresAt: '2027-01-10T12:00:00Z' } };
  const control = view.wire(dom.window.document.getElementById('card'), { priorityStatus: async () => status, priorityOpen: async () => ({}) },
    { onStatus: value => seen.push(value) });
  await control.refresh();
  assert.deepEqual(seen, [status]);
  dom.window.close();
});

