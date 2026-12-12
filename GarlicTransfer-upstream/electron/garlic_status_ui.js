// GarlicSaves queue and volunteer workers online, in the sidebar, while
// GarlicSaves workers make the keys (electron/garlic_status.cjs reads them).
(function (root) {
  const uiText = root.GarlicI18n?.t || ((source, ...values) =>
    (Array.isArray(source) ? source.reduce((text, part, index) => text + part + (index < values.length ? values[index] : ''), '') : source));
  const STATUS_EVERY_MS = 3 * 60 * 1000;

  // Function = Waiting Jobs
  // The queue the statistics panel shows: the free queue, or the Priority
  // Queue while it is active. All queues only when the server gives no detail.
  function waitingJobs(status, priorityActive = false) {
    const queue = priorityActive ? status?.priorityQueued : status?.freeQueued;
    return Number.isSafeInteger(queue) ? queue : status?.queued;
  }

  // Function = Status Text
  function garlicStatusText(status, priorityActive = false) {
    if (!status || status.error) return { level: 'unknown', text: uiText('Status unavailable') };
    if (status.level === 'down') return { level: 'down', text: uiText('No worker online right now') };
    const waiting = waitingJobs(status, priorityActive);
    if (status.level === 'busy') return { level: 'busy', text: uiText`Busy: ${waiting} waiting, ${status.workersOnline} workers` };
    return { level: 'ok', text: uiText`${status.workersOnline} workers online, ${waiting} waiting` };
  }

  // Function = Wire Status
  // Hidden while a jailbroken PS5 makes the keys. Click for the statistics.
  function wireGarlicStatus(api = root.saveTransfer, { every = STATUS_EVERY_MS, setTimer = setInterval } = {}) {
    const document = root.document;
    const badge = document.getElementById('garlicStatus');
    const detail = document.getElementById('garlicStatusDetail');
    const workers = document.getElementById('useRemoteOracle');
    if (!api?.garlicStatus || !badge || !detail || badge.dataset.wired) return null;
    badge.dataset.wired = '1';
    const dialog = document.getElementById('garlicStatsDialog');
    const body = document.getElementById('garlicStatsBody');
    const refreshButton = document.getElementById('garlicStatsRefresh');
    const checked = document.getElementById('garlicStatsChecked');
    // The main process reads GarlicSaves every 5 seconds and sends each result
    // (garlic_status.cjs, createStatusWatch): it keeps going when the window
    // is minimized or behind another application. Without it (older preload,
    // tests), the page asks by itself every few minutes.
    const pushed = typeof api.onGarlicStatus === 'function' && typeof api.watchGarlicStatus === 'function';
    let last = null, lastAt = 0, checkedAt = '';
    let good = null, panelLoading = false, panelDirty = false, panelSignature = '', badgeText = '';
    let watching = null, panelTimer = null;
    // Priority Queue membership: the panel shows the free queue (XX/500) or,
    // for members, their queue. Read when the panel opens (once a minute at
    // most) and whenever the Settings card reads it (after a purchase too).
    let priority = null, priorityAt = 0, priorityReading = null;
    const membership = () => (priority?.state === 'ok' ? priority.membership || null : null);
    const readPriority = async () => {
      if (typeof api.priorityStatus !== 'function' || Date.now() - priorityAt < 60000) return;
      if (priorityReading) return priorityReading;
      priorityReading = (async () => {
        let status;
        try { status = await api.priorityStatus(); } catch { status = null; }
        if (status) document.dispatchEvent(new root.CustomEvent('garlic-priority', { detail: status }));
      })();
      try { await priorityReading; } finally { priorityReading = null; }
    };
    document.addEventListener('garlic-priority', event => {
      const before = membership()?.state === 'active';
      priority = event.detail; priorityAt = Date.now();
      const now = membership()?.state === 'active';
      if (last) paint();
      drawPanel(true);
      // Bought or ended: read the queues again for the new view.
      if (before !== now && dialog?.open) void refreshPanel();
    });
    const language = () => document.documentElement.lang || 'en';
    const signature = status => { try { return JSON.stringify(status); } catch { return String(Math.random()); } };
    // Only what changed is drawn again, so a refresh during a transfer costs
    // nothing when GarlicSaves did not change.
    const paint = () => {
      const { level, text } = garlicStatusText(last, membership()?.state === 'active');
      const next = `${level}|${text}`;
      if (next === badgeText) return;
      badgeText = next;
      badge.dataset.level = level;
      detail.textContent = text;
      badge.classList.toggle('connected', level === 'ok');
    };
    const paintChecked = () => {
      if (!checked) return;
      const date = new Date(checkedAt || lastAt || 0);
      checked.textContent = Number.isFinite(date.getTime()) && date.getTime() > 0
        ? uiText`Checked at ${date.toLocaleTimeString(language(), { hour: '2-digit', minute: '2-digit', second: '2-digit' })}` : '';
    };
    const drawPanel = (force = false) => {
      if (!body || !root.GarlicStatsView || !dialog?.open) return;
      if (document.hidden) { panelDirty = true; return; }
      if (last && !last.error) good = last;
      const next = `${panelLoading}|${membership()?.state || ''}|${signature(last)}`;
      if (force || panelDirty || next !== panelSignature) {
        panelSignature = next; panelDirty = false;
        root.GarlicStatsView.render(body, last, { t: uiText, language: language(), previous: good, loading: panelLoading, priority: membership() });
      }
      paintChecked();
    };
    const apply = (status, at = '') => {
      last = status; lastAt = Date.now(); checkedAt = at || new Date(lastAt).toISOString();
      paint(); drawPanel();
    };
    const syncWatch = () => {
      badge.hidden = workers ? !workers.checked : false;
      const next = !badge.hidden || Boolean(dialog?.open);
      if (!pushed || next === watching) return;
      watching = next;
      void Promise.resolve(api.watchGarlicStatus(next)).catch(() => {});
    };
    const refresh = async (force = false) => {
      syncWatch();
      if (!force && (badge.hidden || document.hidden)) return last;
      if (!force && pushed && last && Date.now() - lastAt < 10000) return last;
      let status;
      try { status = await api.garlicStatus(force); } catch (error) { status = { error: error.message }; }
      apply(status);
      return last;
    };
    if (pushed) api.onGarlicStatus(update => { if (update && typeof update === 'object') apply(update.status || { error: 'Status unavailable' }, update.checkedAt); });
    // "Refresh": asks GarlicSaves again now; the button says it is working and
    // cannot be pressed twice.
    const refreshPanel = async () => {
      if (panelLoading) return;
      panelLoading = true;
      refreshButton?.setAttribute('aria-busy', 'true');
      if (refreshButton) refreshButton.disabled = true;
      drawPanel();
      try { await refresh(true); } finally {
        panelLoading = false;
        refreshButton?.removeAttribute('aria-busy');
        if (refreshButton) refreshButton.disabled = false;
        drawPanel(true);
      }
    };
    const openPanel = () => {
      if (!dialog || typeof dialog.showModal !== 'function' || !body) { void refresh(true); return; }
      if (!dialog.open) dialog.showModal();
      syncWatch();
      drawPanel(true);
      void refreshPanel();
      void readPriority();
      if (!pushed) {
        clearInterval(panelTimer);
        panelTimer = setInterval(() => { if (dialog.open && !document.hidden) void refreshPanel(); }, 30000);
      }
    };
    dialog?.addEventListener('close', () => { clearInterval(panelTimer); panelTimer = null; syncWatch(); });
    document.addEventListener('visibilitychange', () => { if (!document.hidden && panelDirty) drawPanel(true); });
    document.getElementById('garlicStatsClose')?.addEventListener('click', () => dialog.close());
    refreshButton?.addEventListener('click', () => { void refreshPanel(); });
    document.getElementById('garlicStatsSite')?.addEventListener('click', () => { void api.openGarlicStats?.(); });
    badge.addEventListener('click', openPanel);
    workers?.addEventListener('change', () => { void refresh(); });
    if (!pushed) setTimer(() => { void refresh(); }, every);
    return { refresh: async (force = false) => { if (pushed) syncWatch(); return refresh(force); } };
  }

  root.GarlicStatusUi = { garlicStatusText, wireGarlicStatus };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.GarlicStatusUi;
  if (root.document && root.saveTransfer?.garlicStatus) {
    const start = () => { const wired = wireGarlicStatus(); if (wired) setTimeout(() => { void wired.refresh(); }, 1500); };
    if (root.document.readyState === 'loading') root.document.addEventListener('DOMContentLoaded', start, { once: true });
    else start();
  }
})(typeof window !== 'undefined' ? window : globalThis);
