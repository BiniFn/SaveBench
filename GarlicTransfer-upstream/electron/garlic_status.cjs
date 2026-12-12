// How busy GarlicSaves is (queue and workers online),
// from its public statistics, as the GarlicTransfer-iOS port shows them
// (GarlicSavesStatsDashboard.swift: GET /api/v1/stats). Read-only, no account.
const MAX_BYTES = 2 * 1024 * 1024;
const CACHE_MS = 4 * 1000;
// The sidebar and the statistics panel follow GarlicSaves every 5 seconds.
const WATCH_MS = 5 * 1000;
const WATCH_ERROR_MS = 15 * 1000;
const FRESH_MS = 10 * 60 * 1000;

// Function = Parse Stats
function parseStats(data, now = Date.now()) {
  const count = value => Number.isSafeInteger(value) && value >= 0;
  if (!data || typeof data !== 'object' || !count(data.queued) || !count(data.workers_online)) {
    throw new Error('GarlicSaves sent statistics this app does not understand.');
  }
  const timestamp = Number(data.timestamp);
  const updated = Number.isFinite(timestamp) && timestamp > 0 ? timestamp * 1000 : now;
  const age = now - updated;
  return {
    queued: data.queued,
    workersOnline: data.workers_online,
    onlineNow: count(data.online_now) ? data.online_now : null,
    // The two queues GarlicSaves runs: the free one (up to 500 waiting jobs,
    // closed by GarlicSaves when it is full) and the Priority Queue.
    freeQueued: count(data.free_queued) ? data.free_queued : null,
    freeRunning: count(data.free_running) ? data.free_running : null,
    freeQueueClosed: typeof data.free_queue_closed === 'boolean' ? data.free_queue_closed : null,
    priorityQueued: count(data.priority_queued) ? data.priority_queued : null,
    priorityRunning: count(data.priority_running) ? data.priority_running : null,
    successRate: rate(data.stats?.rate),
    updated: new Date(updated).toISOString(),
    fresh: age >= -60000 && age <= FRESH_MS,
    level: level(data.queued, data.workers_online),
    details: parseDetails(data),
  };
}

// A "97.5%" rate between 0 and 100 %, or ''.
function rate(value) {
  if (typeof value !== 'string' || !/^\d{1,3}(?:\.\d+)?%$/.test(value)) return '';
  return Number.parseFloat(value) <= 100 ? value : '';
}

// Function = Parse Details
// The rest of GET /api/v1/stats, as the iOS dashboard shows it. Every field is
// optional: a value the app does not understand becomes null instead of
// hiding the queue and the workers.
function parseDetails(data) {
  const count = value => (Number.isSafeInteger(value) && value >= 0 ? value : null);
  const number = value => (typeof value === 'number' && Number.isFinite(value) && value >= 0 ? value : null);
  const text = value => (typeof value === 'string' && /^\d{1,15}$/.test(value) ? Number(value) : count(value));
  const stats = data.stats && typeof data.stats === 'object' ? data.stats : {};
  const totals = {
    done: text(stats.done), failed: text(stats.failed), total: text(stats.total), perMinute: number(stats.spm), rate: rate(stats.rate),
    // Requests sent to GarlicSaves per minute: transfer keys and save jobs.
    keysPerMinute: number(stats.ppr_submissions_per_min), savesPerMinute: number(stats.save_submissions_per_min),
  };
  if (totals.total !== null && ((totals.done ?? 0) > totals.total || (totals.failed ?? 0) > totals.total)) {
    totals.done = null; totals.failed = null;
  }
  const seen = new Set();
  const operations = (Array.isArray(data.op_stats) ? data.op_stats : []).slice(0, 100).flatMap(item => {
    const name = typeof item?.operation === 'string' ? item.operation.trim() : '';
    const done = text(item?.done), failed = text(item?.failed), total = text(item?.total);
    if (!name || name.length > 80 || seen.has(name) || total === null || done === null || failed === null
      || done > total || failed > total) return [];
    seen.add(name);
    return [{ operation: name, done, failed, total, rate: rate(item.rate) }];
  }).sort((a, b) => b.total - a.total);
  return {
    totalUsers: count(data.total_users), usersPerDay: number(data.users_per_day), weeklyActive: count(data.wau),
    weeklyJobs: count(data.weekly_jobs), totals, operations,
  };
}

// Same rule as the iOS port (ServerLoadPolicy.congested): no worker, or at
// least half a job waiting per worker, is busy.
function level(queued, workers) {
  if (!workers) return 'down';
  return queued / workers >= 0.5 ? 'busy' : 'ok';
}

// Function = Status Reader
function createStatusReader({ fetchImpl, serverUrl = () => 'https://garlicsaves.com', now = () => Date.now() }) {
  let cached = null;
  let pending = null;
  async function read({ force = false } = {}) {
    if (!force && cached && now() - cached.at < CACHE_MS) return cached.value;
    if (pending) return pending;
    pending = (async () => {
      let base;
      try { base = new URL(serverUrl() || 'https://garlicsaves.com'); } catch { base = new URL('https://garlicsaves.com'); }
      if (base.protocol !== 'https:') base = new URL('https://garlicsaves.com');
      const url = new URL('/api/v1/stats', base.origin);
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 15000);
      try {
        const response = await fetchImpl(url.href, { signal: controller.signal, headers: { Accept: 'application/json' } });
        if (!response.ok) throw new Error(`GarlicSaves statistics are not available (HTTP ${response.status}).`);
        const text = await response.text();
        if (text.length > MAX_BYTES) throw new Error('GarlicSaves sent statistics this app does not understand.');
        let data;
        try { data = JSON.parse(text); } catch { throw new Error('GarlicSaves sent statistics this app does not understand.'); }
        const value = parseStats(data, now());
        cached = { at: now(), value };
        return value;
      } finally {
        clearTimeout(timer);
      }
    })();
    try { return await pending; } finally { pending = null; }
  }
  return { read };
}

// Function = Status Watch
// Reads the statistics in the main process every 5 seconds while the window
// asks for them (GarlicSaves workers in use, or the panel open) and sends each
// result to it. Timers of the main process keep running when the window is
// minimized or behind another application, unlike the page's own timers.
// One request at a time; a failing server is asked every 15 seconds.
function createStatusWatch({ reader, send, every = WATCH_MS, errorEvery = WATCH_ERROR_MS,
  setTimer = setTimeout, clearTimer = clearTimeout, now = () => Date.now() }) {
  let active = false, timer = null, running = null;
  const errorText = error => (error?.name === 'AbortError' ? 'GarlicSaves did not answer in time.' : error?.message || String(error));
  async function check() {
    if (running) return running;
    running = (async () => {
      let status;
      try { status = await reader.read({ force: true }); } catch (error) { status = { error: errorText(error) }; }
      try { send({ status, checkedAt: new Date(now()).toISOString() }); } catch {}
      return status;
    })();
    try { return await running; } finally { running = null; }
  }
  function schedule(delay) {
    clearTimer(timer);
    timer = active ? setTimer(() => { void tick(); }, delay) : null;
  }
  async function tick() {
    timer = null;
    if (!active) return;
    const status = await check();
    schedule(status?.error ? errorEvery : every);
  }
  return {
    // on = true starts at once; false stops the timer.
    watch(on) {
      const next = on === true;
      if (next === active) return active;
      active = next;
      if (active) void tick(); else schedule(0);
      return active;
    },
    // "Refresh": read now and restart the 5-second count from here.
    async refresh() {
      const status = await check();
      if (active) schedule(status?.error ? errorEvery : every);
      return status;
    },
    get active() { return active; },
  };
}

module.exports = { parseStats, parseDetails, level, createStatusReader, createStatusWatch, WATCH_MS };
