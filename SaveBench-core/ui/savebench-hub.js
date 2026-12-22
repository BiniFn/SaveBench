'use strict';
// SaveBench Unified Hub — Astra XO v2.1.14 tools + GarlicTransfer v0.4.30 companion workspace.
// Zero external dependencies. Safari-safe (zero regex lookbehind). XSS-safe via esc().
// Exposes window.SaveBenchHub for app.js (#tools, #doctor, #saves, #transfer).
(() => {
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[c]));

  const fmtBytes = b => {
    const n = Number(b);
    if (!Number.isFinite(n) || n < 0) return '—';
    if (n < 1024) return `${n} B`;
    if (n < 1048576) return `${(n / 1024).toFixed(1)} KB`;
    if (n < 1073741824) return `${(n / 1048576).toFixed(2)} MB`;
    return `${(n / 1073741824).toFixed(2)} GB`;
  };

  const fmtDate = v => {
    if (!v) return '—';
    const d = typeof v === 'number' ? new Date(v < 1e12 ? v * 1000 : v) : new Date(v);
    if (Number.isNaN(d.getTime())) return String(v);
    return d.toLocaleString();
  };

  const apiJson = async (url, opts = {}) => {
    const init = {
      method: opts.method || (opts.body !== undefined ? 'POST' : 'GET'),
      credentials: 'same-origin',
      headers: {...(opts.headers || {})}
    };
    if (opts.raw !== undefined) {
      init.body = opts.raw;
    } else if (opts.body !== undefined) {
      init.headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(opts.body);
    }
    const res = await fetch(url, init);
    const ct = res.headers.get('content-type') || '';
    const data = ct.includes('json') ? await res.json().catch(() => ({})) : await res.text().catch(() => '');
    if (!res.ok) {
      const msg = (data && typeof data === 'object' && (data.error || data.detail || data.message)) || `HTTP ${res.status}`;
      const err = new Error(String(msg));
      err.status = res.status;
      err.payload = data;
      throw err;
    }
    return data;
  };

  const toast = (msg, kind = 'info') => {
    if (window.SaveBenchToast) { window.SaveBenchToast(msg, kind); return; }
    let el = document.getElementById('toast');
    if (!el) return;
    el.textContent = msg;
    el.className = `toast is-on is-${kind}`;
    clearTimeout(toast._t);
    toast._t = setTimeout(() => { el.className = 'toast'; }, 4200);
  };

  const state = {
    info: null,
    toolsTab: 'doctor',
    busy: {},
    errors: {},
    // Astraxo state
    features: null,
    doctor: null,
    inspect: null,
    mysaves: null,
    snapshotQuery: '',
    snapshotSort: 'recent',
    explore: null,
    exploreSel: {uniquecars: true, stunts: true, activities: true, fishing: true, waink: false, explore: false},
    murals: null,
    medals: null,
    completeMore: null,
    timemachine: null,
    gamemodes: null,
    scene: null,
    learnResult: null,
    maskwheel: null,
    npcResult: null,
    shareResult: null,
    shareInput: '',
    qrResult: null,
    qrInput: '',
    bodyInput: '',
    bodyResult: null,
    outfitRoom: null,
    carWraps: null,
    carWrapQuery: '',
    carStance: null,
    carGeometry: null,
    carWearProof: null,
    // Transfer Hub state
    readiness: null,
    library: null,
    libQuery: '',
    libPlatform: 'all',
    libSort: 'name',
    history: null,
    errorQuery: '',
    errorLookup: null,
    discover: null,
    preflight: null,
    preflightFile: null,
    titles: null,
    titleQuery: '',
    // Draft form state so re-renders preserve text
    drafts: {
      saveName: '',
      npcText: '',
      plate: '',
      carHash: '',
      tmTarget: '',
      sceneWeather: '',
      sceneSeason: '',
      sceneDate: '',
      sceneProp: '',
      scenePin: '',
      maskInput: ''
    },
    initializedTools: false,
    initializedTransfer: false,
    initializedProviders: false,
    providers: null,
    providersLastLoaded: 0
  };

  const toolsTabIds = new Set(['doctor', 'replay', 'progress', 'wardrobe', 'mysaves', 'community', 'editors']);
  const toolRenderers = {community: null, editors: null};

  const isBusy = key => !!state.busy[key];
  const runTask = async (key, fn, afterOk) => {
    if (state.busy[key]) return;
    state.busy[key] = true;
    delete state.errors[key];
    refreshCurrent();
    try {
      const res = await fn();
      if (afterOk) afterOk(res);
      return res;
    } catch (e) {
      state.errors[key] = e.message || String(e);
      toast(e.message || 'Request failed.', 'error');
      return null;
    } finally {
      state.busy[key] = false;
      refreshCurrent();
    }
  };

  const pickList = (obj, keys) => {
    if (Array.isArray(obj)) return obj;
    if (!obj || typeof obj !== 'object') return [];
    for (const k of keys) {
      if (Array.isArray(obj[k])) return obj[k];
    }
    return [];
  };

  const noSaveError = msg => /no.?save|load a|not.?open|save.?first|missing.?save|404/i.test(String(msg || ''));

  const chip = (text, tone = '') => `<span class="sb-chip${tone ? ' is-' + tone : ''}">${esc(text)}</span>`;
  const banner = (text, tone = '') => `<div class="sb-banner${tone ? ' is-' + tone : ''}" role="status"><span>${esc(text)}</span></div>`;

  const renderDoctorRing = scoreRaw => {
    const score = Number.isFinite(Number(scoreRaw)) ? Math.max(0, Math.min(100, Math.round(Number(scoreRaw)))) : null;
    const r = 46;
    const circ = 2 * Math.PI * r;
    const offset = score === null ? circ : circ * (1 - score / 100);
    const tone = score === null ? '' : score >= 85 ? '' : score >= 60 ? 'is-warn' : 'is-bad';
    return `<div class="sb-ring-wrap" role="img" aria-label="${esc(score === null ? 'Not scanned yet' : `Health score ${score} out of 100`)}">
      <svg viewBox="0 0 108 108" aria-hidden="true">
        <circle class="sb-ring-bg" cx="54" cy="54" r="${r}"/>
        <circle class="sb-ring-fg ${tone}" cx="54" cy="54" r="${r}" stroke-dasharray="${circ.toFixed(2)}" stroke-dashoffset="${offset.toFixed(2)}"/>
      </svg>
      <div class="sb-ring-val"><strong>${score === null ? '—' : score}</strong><span>/ 100</span></div>
    </div>`;
  };

  const renderJsonSummary = (obj, maxChars = 1800) => {
    if (obj == null) return '';
    const text = typeof obj === 'string' ? obj : JSON.stringify(obj, null, 2);
    const shown = text.length > maxChars ? text.slice(0, maxChars) + '\n…' : text;
    return `<pre class="sb-pre">${esc(shown)}</pre>`;
  };

  // ------------------------------------------------------------ Data loaders
  async function loadInfo() {
    try {
      state.info = await apiJson('/api/sb/info');
    } catch {
      state.info = null;
    }
  }

  async function loadToolsBoot() {
    if (state.initializedTools) return;
    state.initializedTools = true;
    await Promise.allSettled([
      loadInfo(),
      apiJson('/api/sb/astraxo/features').then(d => { state.features = d; }).catch(() => {}),
      apiJson('/api/sb/astraxo/mysaves/list').then(d => { state.mysaves = d; }).catch(() => {}),
      apiJson('/api/sb/transfer/library').then(d => { state.library = d; }).catch(() => {}),
      apiJson('/api/sb/astraxo/gamemodes/list').then(d => { state.gamemodes = d; }).catch(() => {}),
      apiJson('/api/sb/astraxo/car-extras/wraps').then(d => { state.carWraps = d; }).catch(() => {}),
      apiJson('/api/sb/astraxo/car-extras/stance').then(d => { state.carStance = d; }).catch(() => {}),
      apiJson('/api/sb/astraxo/car-extras/geometry').then(d => { state.carGeometry = d; }).catch(() => {}),
      apiJson('/api/sb/astraxo/car-extras/wear-proof').then(d => { state.carWearProof = d; }).catch(() => {}),
      apiJson('/api/sb/transfer/titles').then(d => { state.titles = d; }).catch(() => {})
    ]);
    refreshCurrent();
  }

  async function loadTransferBoot() {
    if (state.initializedTransfer) return;
    state.initializedTransfer = true;
    await Promise.allSettled([
      loadInfo(),
      apiJson('/api/sb/transfer/readiness').then(d => { state.readiness = d; }).catch(e => { state.errors.readiness = e.message; }),
      apiJson('/api/sb/transfer/history').then(d => { state.history = d; }).catch(e => { state.errors.history = e.message; }),
      apiJson('/api/sb/transfer/library').then(d => { state.library = d; }).catch(e => { state.errors.library = e.message; }),
      apiJson('/api/sb/transfer/errors').then(d => { state.errorLookup = d; }).catch(e => { state.errors.errors = e.message; }),
      apiJson('/api/sb/transfer/titles').then(d => { state.titles = d; }).catch(() => {})
    ]);
    refreshCurrent();
  }

  async function loadProvidersBoot(force = false) {
    if (state.initializedProviders && !force) return;
    state.initializedProviders = true;
    try {
      state.providers = await apiJson('/api/sb/providers/status');
      state.providersLastLoaded = Date.now();
      delete state.errors.providers;
    } catch (e) {
      state.errors.providers = e.message || String(e);
    }
    refreshCurrent();
  }

  const provTone = status => {
    const s = String(status || '').toLowerCase();
    if (s === 'available' || s === 'online' || s === 'completed') return 'ok';
    if (s === 'busy' || s === 'queued' || s === 'queued_local' || s === 'cooldown' || s === 'rate_limited' || s === 'degraded' || s === 'accepted' || s === 'running') return 'warn';
    if (s === 'unavailable' || s === 'auth_error' || s === 'failed' || s === 'offline') return 'bad';
    return 'info';
  };

  const fmtMs = v => {
    const n = Number(v);
    if (!Number.isFinite(n) || n < 0) return '—';
    return n < 1000 ? `${Math.round(n)} ms` : `${(n / 1000).toFixed(2)} s`;
  };

  function renderProviderCard(p, activeId, preferredId, labelRole) {
    const id = p.id || '';
    const isActive = activeId === id;
    const isPref = preferredId === id;
    const status = p.disabledByMode ? 'disabled by mode' : (p.connectionStatus || 'unknown');
    const tone = p.disabledByMode ? '' : provTone(p.connectionStatus);
    const wait = p.rateLimitRemainingSeconds > 0
      ? `Rate-limit Retry-After: ${Math.ceil(p.rateLimitRemainingSeconds)}s`
      : (p.cooldownRemainingSeconds > 0 ? `Cooldown: ${Math.ceil(p.cooldownRemainingSeconds)}s` : '');
    const queueLabel = p.queueClosed === true
      ? `Closed${p.queueDepth != null ? ` (${p.queueDepth} queued)` : ''}`
      : (p.queueDepth != null ? `${p.queueDepth} queued` : (p.activeJobs ? `${p.activeJobs} active` : 'Idle / unknown'));
    return `<section class="sb-card${isActive ? ' sb-provider-card-active is-emphasis' : ''}">
      <div class="sb-card-head">
        <div>
          <h2>${esc(p.label || id)}</h2>
          <p class="sb-muted">${esc(labelRole)}</p>
        </div>
        <div class="sb-provider-head-badges">
          ${isPref ? chip('Preferred', 'info') : ''}
          ${isActive ? chip('Active', 'ok') : ''}
          <span class="sb-chip${tone ? ' is-' + tone : ''}"><span class="sb-status-dot" aria-hidden="true"></span>${esc(status.replace(/_/g, ' '))}</span>
        </div>
      </div>
      <div class="sb-kv-grid">
        <div class="sb-kv-cell"><span>Queue / Load</span><strong>${esc(queueLabel)}</strong></div>
        <div class="sb-kv-cell"><span>Workers Online</span><strong>${p.workersOnline != null ? esc(p.workersOnline) : '—'}</strong></div>
        <div class="sb-kv-cell"><span>Response Time</span><strong>${esc(fmtMs(p.lastLatencyMs))}</strong></div>
        <div class="sb-kv-cell"><span>Avg Latency</span><strong>${esc(fmtMs(p.avgLatencyMs))}</strong></div>
        <div class="sb-kv-cell"><span>Succeeded</span><strong>${esc(p.successCount ?? 0)}</strong></div>
        <div class="sb-kv-cell"><span>Failures</span><strong>${esc(p.failureCount ?? 0)}</strong></div>
      </div>
      ${wait ? banner(wait, 'warn') : ''}
      ${p.detail ? `<p class="sb-small">${esc(p.detail)}</p>` : ''}
      ${p.lastError ? `<div class="sb-banner is-bad"><span><strong>Last failure (${esc(p.lastErrorCategory || 'error')}):</strong> ${esc(p.lastError)}</span></div>` : ''}
      <div class="sb-actions">
        <button class="btn tonal" type="button" data-sb-act="prov-probe" data-provider="${esc(id)}" ${isBusy('provProbe_' + id) ? 'disabled' : ''}>${isBusy('provProbe_' + id) ? 'Testing…' : `Test ${esc(p.label || id)}`}</button>
        ${id === 'velocity' ? `<button class="btn outlined" type="button" data-act="go" data-view="velocity">Velocity Transfer Dashboard</button>` : `<button class="btn outlined" type="button" data-act="go" data-view="queue">Queue Status</button>`}
      </div>
    </section>`;
  }

  function renderProviders() {
    loadProvidersBoot();
    const data = state.providers;
    const settings = data?.settings || {mode: 'auto', primary: 'garlic', velocityTransferKeys: true, velocityCryptEnabled: true, queueWhenUnavailable: true, respectPriorityGuard: true};
    const effMode = data?.effectiveMode || settings.mode;
    const provs = data?.providers || {};
    const garlic = provs.garlic || {id: 'garlic', label: 'GarlicSaves', connectionStatus: 'unknown'};
    const velocity = provs.velocity || {id: 'velocity', label: 'Velocity', connectionStatus: 'unknown'};
    const caps = pickList(data?.capabilities, ['operations']);
    const jobs = pickList(data, ['jobs']);
    const failures = pickList(data, ['recentFailures']);
    const failovers = pickList(data, ['failoverHistory']);
    const activity = pickList(data, ['activityLog']);
    const counts = data?.counts || {};
    const envOv = data?.envOverrides || {};
    const modeDefs = [
      ['garlic_only', 'GarlicSaves Only', 'Exclusively use GarlicSaves'],
      ['velocity_only', 'Velocity Only', 'Exclusively use Velocity'],
      ['auto', 'Automatic Mode', 'Intelligent dual-provider failover']
    ];

    return `<div class="sb-hub" data-sb-view="providers">
      <section class="sb-hero">
        <div>
          <span class="sb-eyebrow">SaveBench Dual Provider System</span>
          <h1>Providers</h1>
          <p>Choose GarlicSaves Only, Velocity Only, or Automatic Mode with pre-acceptance failover, Retry-After cooldowns, sidecar preservation, and local queueing.</p>
        </div>
        <div class="sb-actions">
          <button class="btn primary" type="button" data-sb-act="prov-probe-all" ${isBusy('provProbeAll') ? 'disabled' : ''}>${isBusy('provProbeAll') ? 'Checking…' : 'Probe Both Providers'}</button>
          <button class="btn tonal" type="button" data-sb-act="prov-process-queue" ${isBusy('provQueue') ? 'disabled' : ''}>${isBusy('provQueue') ? 'Processing…' : `Process Local Queue (${counts.queuedLocal || 0})`}</button>
          <button class="btn outlined" type="button" data-sb-act="prov-refresh" ${isBusy('provRefresh') ? 'disabled' : ''}>Refresh</button>
        </div>
      </section>

      ${state.errors.providers ? banner(state.errors.providers, 'bad') : ''}
      ${envOv.velocityEnvOnly ? banner('SAVEGARAGE_CRYPT=velocity is set in the environment and temporarily forces Velocity Only.', 'warn') : ''}
      ${envOv.velocityEnvOff ? banner('SAVEGARAGE_VELOCITY=off is set in the environment and disables Velocity inside Automatic Mode.', 'warn') : ''}

      <section class="sb-card is-emphasis">
        <div class="sb-card-head">
          <div>
            <h2>Recommended Service Responsibilities</h2>
            <p class="sb-muted">How SaveBench assigns each integrated service cleanly while keeping GarlicTransfer as a separate PS5 transfer companion.</p>
          </div>
          ${chip(data?.modeLabel || 'Automatic Mode', 'info')}
        </div>
        <div class="sb-table-wrap">
          <table class="sb-table">
            <thead><tr><th>Service</th><th>Responsibility</th><th>Role in SaveBench</th></tr></thead>
            <tbody>
              <tr><th>Velocity</th><td>PS5 transfer keys &amp; save crypt fallback</td><td>Primary PS5 pairing, download/refresh, and upload transfer keys (handshake, IP, and host ID only; never save files for key requests). In Automatic Mode, also handles save decrypt, encrypt, and resign when GarlicSaves is busy or unavailable. Save files are sent to api.vty.dev for these operations.</td></tr>
              <tr><th>GarlicSaves</th><td>Primary save encryption/decryption</td><td>Preferred save decrypt, encrypt, and resign engine (with chives.dat template handling); confirmed Priority accounts stay here.</td></tr>
              <tr><th>Astra XO</th><td>Save editing interface</td><td>Save Doctor, Inventory Inspector, Time Machine, Scene Builder, Game Modes, and workbench tools.</td></tr>
              <tr><th>GarlicTransfer</th><td>Separate transfer companion</td><td>Standalone desktop app for Data Transfer save downloads and uploads.</td></tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="sb-card">
        <div class="sb-card-head">
          <div>
            <h2>Provider Mode &amp; Priority</h2>
            <p class="sb-muted">Changes persist immediately across restarts. Accepted jobs never switch providers midway.</p>
          </div>
          <div class="sb-actions">
            <button class="btn outlined" type="button" data-sb-act="prov-clear-cooldowns" ${isBusy('provClear') ? 'disabled' : ''}>Clear Cooldowns</button>
            <button class="btn outlined" type="button" data-sb-act="prov-reset-metrics" ${isBusy('provReset') ? 'disabled' : ''}>Reset Metrics</button>
          </div>
        </div>
        <div class="sb-mode-group" role="group" aria-label="Provider mode">
          ${modeDefs.map(([id, label, desc]) => `<button type="button" class="sb-mode-btn${settings.mode === id ? ' is-active' : ''}" data-sb-act="prov-set-mode" data-mode="${esc(id)}" aria-pressed="${settings.mode === id}" title="${esc(desc)}" ${isBusy('provMode') ? 'disabled' : ''}>${esc(label)}</button>`).join('')}
        </div>
        <div class="sb-form-row">
          <div class="sb-field">
            <label for="sb-prov-primary">Preferred primary for save crypto in Automatic Mode</label>
            <select id="sb-prov-primary" data-sb-prov-select="primary" ${settings.mode !== 'auto' ? 'disabled' : ''}>
              <option value="garlic" ${settings.primary === 'garlic' ? 'selected' : ''}>GarlicSaves (Default, recommended)</option>
              <option value="velocity" ${settings.primary === 'velocity' ? 'selected' : ''}>Velocity</option>
            </select>
          </div>
          <label class="sb-toggle"><input type="checkbox" data-sb-prov-toggle="velocityTransferKeys" ${settings.velocityTransferKeys !== false ? 'checked' : ''} ${settings.mode !== 'auto' ? 'disabled' : ''}><span>Use Velocity for PS5 transfer keys (pairing, download/refresh, upload; no save files sent)</span></label>
          <label class="sb-toggle"><input type="checkbox" data-sb-prov-toggle="velocityCryptEnabled" ${settings.velocityCryptEnabled !== false ? 'checked' : ''} ${settings.mode !== 'auto' ? 'disabled' : ''}><span>Allow Velocity save encryption/decryption/resign fallback when GarlicSaves is busy or unavailable (on by default; sends save files to api.vty.dev)</span></label>
          <label class="sb-toggle"><input type="checkbox" data-sb-prov-toggle="queueWhenUnavailable" ${settings.queueWhenUnavailable !== false ? 'checked' : ''}><span>Queue locally when both providers are unavailable</span></label>
          <label class="sb-toggle"><input type="checkbox" data-sb-prov-toggle="respectPriorityGuard" ${settings.respectPriorityGuard !== false ? 'checked' : ''}><span>Keep Garlic Priority accounts off Velocity save-crypt failover</span></label>
        </div>
        <div class="sb-metric-row">
          <div class="sb-metric-tile"><span>Effective Mode</span><strong>${esc(effMode === 'garlic_only' ? 'GarlicSaves Only' : effMode === 'velocity_only' ? 'Velocity Only' : 'Automatic Mode')}</strong></div>
          <div class="sb-metric-tile"><span>Preferred Provider</span><strong>${esc(data?.preferredProvider === 'velocity' ? 'Velocity' : 'GarlicSaves')}</strong></div>
          <div class="sb-metric-tile"><span>Active Provider</span><strong>${esc(data?.activeProviderLabel || '—')}</strong></div>
          <div class="sb-metric-tile"><span>Local Queue</span><strong>${esc(counts.queuedLocal ?? 0)}</strong></div>
          <div class="sb-metric-tile"><span>Failovers Recorded</span><strong>${esc(counts.failovers ?? 0)}</strong></div>
          <div class="sb-metric-tile"><span>Restart Pending</span><strong>${esc(counts.recoveryPending ?? 0)}</strong></div>
        </div>
      </section>

      <div class="sb-grid-2">
        ${renderProviderCard(garlic, data?.activeProvider, data?.preferredProvider, 'Preferred save encryption / decryption & resigning provider; confirmed Priority accounts remain here.')}
        ${renderProviderCard(velocity, data?.activeProvider, data?.preferredProvider, 'Primary PS5 transfer keys (handshake/IP/host ID only) and Automatic Mode save crypto fallback when GarlicSaves is busy or unavailable.')}
      </div>

      <section class="sb-card">
        <div class="sb-card-head">
          <div>
            <h2>Provider Capability Matrix</h2>
            <p class="sb-muted">Automatic failover only switches when both the operation and save sidecar format are compatible.</p>
          </div>
          ${chip('Sidecar-safe', 'info')}
        </div>
        <div class="sb-table-wrap">
          <table class="sb-table">
            <thead><tr><th>Operation</th><th>GarlicSaves</th><th>Velocity</th><th>Compatibility Notes</th></tr></thead>
            <tbody>
              ${caps.map(row => {
                const g = row.garlic || {};
                const v = row.velocity || {};
                return `<tr>
                  <th>${esc(row.label || row.operation)}</th>
                  <td>${chip(g.supported ? 'Supported' : 'No', g.supported ? 'ok' : '')}</td>
                  <td>${chip(v.supported ? 'Supported' : 'No', v.supported ? 'ok' : '')}</td>
                  <td><span class="sb-small">${esc([g.notes, v.notes].filter(Boolean).join(' · '))}</span></td>
                </tr>`;
              }).join('')}
            </tbody>
          </table>
        </div>
      </section>

      <div class="sb-grid-2">
        <section class="sb-card">
          <div class="sb-card-head">
            <div>
              <h2>Tracked Jobs &amp; Local Queue</h2>
              <p class="sb-muted">Distinguishes requested, accepted (locked), running, queued locally, completed, and hardware-verified states.</p>
            </div>
            ${chip(`${jobs.length} shown`, 'info')}
          </div>
          ${jobs.length ? `<div class="sb-table-wrap"><table class="sb-table"><thead><tr><th>Op</th><th>Provider</th><th>State</th><th>HW Verified</th><th>Action</th></tr></thead><tbody>
            ${jobs.slice(0, 18).map(j => `<tr>
              <th>${esc(j.operation)}</th>
              <td>${esc(j.provider || 'local queue')}${j.providerLocked ? ' ' + chip('locked', 'info') : ''}</td>
              <td>${chip(j.recoveryPending ? 'restart pending' : (j.state || 'unknown'), provTone(j.state))}</td>
              <td>${j.hardwareVerified ? chip('Verified', 'ok') : chip('Unverified', '')}</td>
              <td><div class="sb-actions">
                ${j.recoveryPending ? `<button class="btn outlined" type="button" data-sb-act="prov-reconcile" data-job="${esc(j.id)}">Reconcile</button>` : ''}
                ${['requested', 'queued_local', 'accepted', 'running'].includes(j.state) ? `<button class="btn outlined" type="button" data-sb-act="prov-cancel" data-job="${esc(j.id)}">Cancel</button>` : ''}
                ${['queued_local', 'completed', 'failed', 'cancelled'].includes(j.state) ? `<button class="btn outlined" type="button" data-sb-act="prov-remove" data-job="${esc(j.id)}">Remove</button>` : ''}
              </div></td>
            </tr>`).join('')}
          </tbody></table></div>` : `<p class="sb-small">No dual-provider jobs recorded yet.</p>`}
        </section>

        <section class="sb-card">
          <div class="sb-card-head">
            <div>
              <h2>Automatic Failover History</h2>
              <p class="sb-muted">Every pre-acceptance handoff between GarlicSaves and Velocity.</p>
            </div>
            ${chip(`${failovers.length}`, 'info')}
          </div>
          ${failovers.length ? `<div class="sb-table-wrap"><table class="sb-table"><thead><tr><th>When</th><th>Op</th><th>Route</th><th>Reason</th></tr></thead><tbody>
            ${failovers.slice(0, 15).map(f => `<tr>
              <td>${esc(fmtDate(f.at))}</td>
              <th>${esc(f.operation)}</th>
              <td>${esc(f.fromProvider)} → ${esc(f.toProvider)}</td>
              <td><span class="sb-small">${esc(f.reason)}</span></td>
            </tr>`).join('')}
          </tbody></table></div>` : `<p class="sb-small">No failovers have occurred.</p>`}
        </section>
      </div>

      <div class="sb-grid-2">
        <section class="sb-card">
          <div class="sb-card-head">
            <div>
              <h2>Recent Failures</h2>
              <p class="sb-muted">Redacted errors classified by failover eligibility.</p>
            </div>
            ${chip(`${failures.length}`, failures.length ? 'warn' : 'ok')}
          </div>
          ${failures.length ? `<ul class="sb-list">${failures.slice(0, 12).map(f => `<li class="sb-list-item">
            <div><strong>${esc(f.provider)} · ${esc(f.operation)}</strong><span class="sb-small">${esc(f.detail)}</span></div>
            <div class="sb-chip-row">${chip(f.category || 'error', f.failoverEligible ? 'warn' : 'bad')}${f.retryAfter ? chip(`Retry ${Math.ceil(f.retryAfter)}s`, 'info') : ''}</div>
          </li>`).join('')}</ul>` : `<p class="sb-small">No provider failures recorded.</p>`}
        </section>

        <section class="sb-card">
          <div class="sb-card-head">
            <div>
              <h2>Activity Log</h2>
              <p class="sb-muted">Recent redacted routing, recovery, and mode changes.</p>
            </div>
            ${chip(`${activity.length}`, 'info')}
          </div>
          ${activity.length ? `<ul class="sb-list">${activity.slice(0, 12).map(a => `<li class="sb-list-item">
            <div><strong>${esc(a.event || 'event')}</strong><span class="sb-small">${esc(a.message)}</span></div>
            <span class="sb-small">${esc(fmtDate(a.at))}</span>
          </li>`).join('')}</ul>` : `<p class="sb-small">No activity logged yet.</p>`}
        </section>
      </div>
    </div>`;
  }

  // ------------------------------------------------------------ Tools Hub Tabs
  function tabDoctor() {
    const doc = state.doctor;
    const score = doc?.score ?? doc?.healthScore ?? doc?.health ?? null;
    const issues = pickList(doc, ['issues', 'findings', 'problems', 'items', 'checks']);
    const vehIssues = pickList(doc, ['vehicleIssues', 'vehicles', 'carIssues']);
    const ins = state.inspect;
    const insPairs = ins && typeof ins === 'object'
      ? Object.entries(ins).filter(([k, v]) => k !== 'ok' && (typeof v === 'string' || typeof v === 'number' || typeof v === 'boolean'))
      : [];
    const insSections = pickList(ins, ['sections', 'inventory', 'items', 'summary', 'categories']);
    const docErr = state.errors.doctor;
    const insErr = state.errors.inspect;

    return `<div class="sb-grid-2">
      <section class="sb-card is-emphasis">
        <div class="sb-card-head">
          <div>
            <h2>Save Doctor &amp; Vehicle Doctor</h2>
            <p class="sb-muted">Scan the loaded GTA VI story save for structural faults, vehicle mismatches, and safe repairs.</p>
          </div>
          ${doc ? chip(`${issues.length} issue${issues.length === 1 ? '' : 's'}`, issues.length ? 'warn' : 'ok') : chip('Ready')}
        </div>
        <div class="sb-doctor-hero">
          ${renderDoctorRing(score)}
          <div style="flex:1 1 14rem;display:grid;gap:.65rem;">
            <p class="sb-muted">${doc ? esc(doc.summary || doc.message || 'Scan completed. Review any flagged entries below before applying repairs.') : 'Load a GTA VI save in Edit first, then run a scan. Local tools (Share Scanner, Body Codes, Error Lookup, Preflight, My Saves) always work without a save.'}</p>
            <div class="sb-actions">
              <button class="btn primary" type="button" data-sb-act="doctor-scan" ${isBusy('doctor') ? 'disabled' : ''}>${isBusy('doctor') ? 'Scanning…' : 'Run Save Doctor'}</button>
              <button class="btn tonal" type="button" data-sb-act="doctor-fix" ${isBusy('doctorFix') || !doc ? 'disabled' : ''}>${isBusy('doctorFix') ? 'Fixing…' : 'Fix All Safe Issues'}</button>
            </div>
          </div>
        </div>
        ${docErr ? banner(noSaveError(docErr) ? 'Load a GTA VI save first to scan or edit it — local tools like Share Scanner, QR, Body Codes, Title Lookup, Error Lookup, Preflight, and My Saves work anytime without a save.' : docErr, noSaveError(docErr) ? '' : 'warn') : ''}
        ${issues.length ? `<ul class="sb-list">${issues.map(it => {
          const title = typeof it === 'string' ? it : (it.title || it.name || it.label || it.code || it.id || 'Issue');
          const desc = typeof it === 'object' ? (it.detail || it.description || it.message || it.why || '') : '';
          const sev = typeof it === 'object' ? String(it.severity || it.level || 'warn').toLowerCase() : 'warn';
          const fixable = typeof it === 'object' && (it.fixable || it.canFix);
          const tone = sev === 'error' || sev === 'critical' || sev === 'high' ? 'bad' : sev === 'ok' || sev === 'info' ? 'info' : 'warn';
          return `<li class="sb-list-item"><div><strong>${esc(title)}</strong>${desc ? `<span class="sb-small">${esc(desc)}</span>` : ''}</div><div class="sb-chip-row">${chip(sev, tone)}${fixable ? chip('fixable', 'ok') : ''}</div></li>`;
        }).join('')}</ul>` : (doc ? banner('No save issues detected by Save Doctor.', '') : '')}
        ${vehIssues.length ? `<div><h4>Vehicle Doctor</h4><ul class="sb-list" style="margin-top:.5rem">${vehIssues.slice(0, 12).map(v => `<li class="sb-list-item"><div><strong>${esc(typeof v === 'string' ? v : (v.name || v.vehicle || v.plate || v.id || 'Vehicle'))}</strong><span class="sb-small">${esc(typeof v === 'object' ? (v.issue || v.detail || v.status || '') : '')}</span></div></li>`).join('')}</ul></div>` : ''}
      </section>

      <section class="sb-card">
        <div class="sb-card-head">
          <div>
            <h2>Inspect Save Inventory</h2>
            <p class="sb-muted">Read-only snapshot of characters, garages, outfits, money, progression, and save sections.</p>
          </div>
          <button class="btn tonal" type="button" data-sb-act="inspect-run" ${isBusy('inspect') ? 'disabled' : ''}>${isBusy('inspect') ? 'Inspecting…' : 'Inspect Save'}</button>
        </div>
        ${insErr ? banner(noSaveError(insErr) ? 'Load a GTA VI save first to inspect its inventory.' : insErr, noSaveError(insErr) ? '' : 'warn') : ''}
        ${insPairs.length ? `<div class="sb-kv-grid">${insPairs.slice(0, 12).map(([k, v]) => `<div class="sb-kv-cell"><span>${esc(k.replace(/([A-Z])/g, ' $1').replace(/_/g, ' '))}</span><strong>${esc(typeof v === 'boolean' ? (v ? 'Yes' : 'No') : v)}</strong></div>`).join('')}</div>` : ''}
        ${insSections.length ? `<div class="sb-table-wrap"><table class="sb-table"><thead><tr><th>Section</th><th>Count / State</th><th>Details</th></tr></thead><tbody>${insSections.slice(0, 24).map(row => {
          if (typeof row !== 'object' || !row) return `<tr><td colspan="3">${esc(row)}</td></tr>`;
          return `<tr><th>${esc(row.name || row.label || row.id || row.section || '—')}</th><td>${esc(row.count ?? row.value ?? row.status ?? '—')}</td><td>${esc(row.detail || row.note || '')}</td></tr>`;
        }).join('')}</tbody></table></div>` : ''}
        ${!ins && !insErr ? banner('Click Inspect Save after loading a save file to browse its inventory grid.', '') : ''}
        ${ins && !insPairs.length && !insSections.length ? renderJsonSummary(ins) : ''}
      </section>
    </div>`;
  }

  function tabReplay() {
    const tm = state.timemachine;
    const gmList = pickList(state.gamemodes, ['modes', 'items', 'list', 'gamemodes']);
    const fallbackModes = [
      {id: 'tank', name: 'Unstoppable (Tank)', desc: 'Full bars, top stats (Jason strength kept PS5-safe at 3), full armour, Focus, skills 99, combat cheats.'},
      {id: 'survivor', name: 'Survivor', desc: '$100 cash, new-game starting bars, level 0, no vest, low health at 21:30.'},
      {id: 'godfather', name: 'Godfather', desc: 'Max bank, Professional, Hot Together, purchasable garages unlocked (Ch. 2+), noon.'},
      {id: 'hunted', name: 'Hunted', desc: 'Escalates known gangs in Enterprises.GangsData so they seek revenge (experimental).'}
    ];
    const modes = gmList.length ? gmList : fallbackModes;
    const sc = state.scene;
    const targets = pickList(tm, ['targets', 'chapters', 'presets', 'items']);

    return `<div class="sb-grid">
      <section class="sb-card is-emphasis">
        <div class="sb-card-head">
          <div>
            <h2>Time Machine / NG+ Carry-Over</h2>
            <p class="sb-muted">Jump or replay story progress while carrying unlocked cars, cash, outfits, or skills forward.</p>
          </div>
          <button class="btn tonal" type="button" data-sb-act="tm-load" ${isBusy('tm') ? 'disabled' : ''}>${isBusy('tm') ? 'Loading…' : 'Check Save'}</button>
        </div>
        ${state.errors.tm ? banner(noSaveError(state.errors.tm) ? 'Load a GTA VI save first to read Time Machine options.' : state.errors.tm, noSaveError(state.errors.tm) ? '' : 'warn') : ''}
        ${tm ? `<div class="sb-chip-row">${tm.chapter != null ? chip(`Chapter ${tm.chapter}`, 'info') : ''}${tm.progress != null ? chip(`${tm.progress}%`, 'ok') : ''}${tm.mission ? chip(tm.mission) : ''}</div>` : ''}
        <div class="sb-form-row">
          <div class="sb-field">
            <label for="sb-tm-target">Target chapter or preset</label>
            ${targets.length
              ? `<select id="sb-tm-target" data-sb-draft="tmTarget">${targets.map(t => {
                  const v = typeof t === 'string' ? t : (t.id || t.key || t.value || t.name);
                  const l = typeof t === 'string' ? t : (t.label || t.name || t.title || v);
                  return `<option value="${esc(v)}" ${state.drafts.tmTarget === String(v) ? 'selected' : ''}>${esc(l)}</option>`;
                }).join('')}</select>`
              : `<input id="sb-tm-target" type="text" data-sb-draft="tmTarget" value="${esc(state.drafts.tmTarget)}" placeholder="e.g. ng_plus, ch2, ch1">`}
          </div>
          <button class="btn primary" type="button" data-sb-act="tm-apply" ${isBusy('tmApply') ? 'disabled' : ''}>${isBusy('tmApply') ? 'Applying…' : 'Apply Time Machine'}</button>
        </div>
        ${tm && !targets.length ? renderJsonSummary(tm, 900) : ''}
      </section>

      <section class="sb-card">
        <div class="sb-card-head">
          <div>
            <h2>Scene Builder</h2>
            <p class="sb-muted">Adjust weather, season, date, map pins, props, and out-of-garage vehicles.</p>
          </div>
          <button class="btn tonal" type="button" data-sb-act="scene-load" ${isBusy('scene') ? 'disabled' : ''}>${isBusy('scene') ? 'Loading…' : 'Read Scene'}</button>
        </div>
        ${state.errors.scene ? banner(noSaveError(state.errors.scene) ? 'Load a GTA VI save first to read or modify the scene.' : state.errors.scene, noSaveError(state.errors.scene) ? '' : 'warn') : ''}
        <div class="sb-form-row">
          <div class="sb-field"><label for="sb-sc-weather">Weather</label><input id="sb-sc-weather" type="text" data-sb-draft="sceneWeather" value="${esc(state.drafts.sceneWeather)}" placeholder="clear, rain, storm, fog"></div>
          <div class="sb-field"><label for="sb-sc-season">Season</label><input id="sb-sc-season" type="text" data-sb-draft="sceneSeason" value="${esc(state.drafts.sceneSeason)}" placeholder="summer, autumn, …"></div>
          <div class="sb-field"><label for="sb-sc-date">Date / time</label><input id="sb-sc-date" type="text" data-sb-draft="sceneDate" value="${esc(state.drafts.sceneDate)}" placeholder="optional"></div>
        </div>
        <div class="sb-form-row">
          <div class="sb-field"><label for="sb-sc-prop">Prop preset / ID</label><input id="sb-sc-prop" type="text" data-sb-draft="sceneProp" value="${esc(state.drafts.sceneProp)}" placeholder="optional prop id"></div>
          <div class="sb-field"><label for="sb-sc-pin">Map pin label or coords</label><input id="sb-sc-pin" type="text" data-sb-draft="scenePin" value="${esc(state.drafts.scenePin)}" placeholder="optional pin"></div>
        </div>
        <div class="sb-actions">
          <button class="btn primary" type="button" data-sb-act="scene-apply" ${isBusy('sceneApply') ? 'disabled' : ''}>${isBusy('sceneApply') ? 'Applying…' : 'Apply Scene'}</button>
        </div>
        ${sc ? renderJsonSummary(sc, 1000) : ''}
      </section>
    </div>

    <section class="sb-card">
      <div class="sb-card-head">
        <div>
          <h2>One-Tap Game Modes</h2>
          <p class="sb-muted">Composable story-safe save presets ported from Astra XO. Only targeted sections change.</p>
        </div>
        ${chip(`${modes.length} modes`, 'info')}
      </div>
      <div class="sb-grid-4">
        ${modes.map(m => {
          const id = m.id || m.key || '';
          const name = m.name || m.label || m.title || id;
          const desc = m.desc || m.description || m.summary || '';
          return `<article class="sb-mode-card">
            <div class="sb-card-head"><h4>${esc(name)}</h4>${chip(id, id === 'hunted' ? 'warn' : 'ok')}</div>
            <p class="sb-small">${esc(desc)}</p>
            <button class="btn tonal" type="button" data-sb-act="gamemode-apply" data-mode="${esc(id)}" ${isBusy('gm_' + id) ? 'disabled' : ''}>${isBusy('gm_' + id) ? 'Applying…' : `Apply ${name.split(' ')[0]}`}</button>
          </article>`;
        }).join('')}
      </div>
    </section>`;
  }

  function tabProgress() {
    const exp = state.explore;
    const mur = state.murals;
    const med = state.medals;
    const cm = state.completeMore;
    const wrapRows = pickList(state.carWraps, ['wraps', 'items', 'list', 'liveries']);
    const q = state.carWrapQuery.trim().toLowerCase();
    const filteredWraps = q
      ? wrapRows.filter(w => JSON.stringify(w).toLowerCase().includes(q))
      : wrapRows;

    const expDefs = [
      ['uniquecars', 'Unique Cars Discovered', 'Marks standout discoveries without inventing invalid stats.'],
      ['stunts', 'All Stunts Completed', 'Marks jumps and stunts complete (no fake records).'],
      ['activities', 'Races, Ranges & Drones', 'Marks races, race challenges, shooting ranges, and drones.'],
      ['fishing', 'Fishing Log Filled', 'Fills the fishing compendium entries.'],
      ['waink', 'WAiNK Scans + Map (Locked while story gate closed)', 'Safe guard prevents breaking Wyman’s collection early.']
    ];

    return `<div class="sb-grid-2">
      <section class="sb-card is-emphasis">
        <div class="sb-card-head">
          <div>
            <h2>Whiteshark Exploration Pack</h2>
            <p class="sb-muted">Six curated completion toggles with strict post-write verification and WAiNK mission safety.</p>
          </div>
          <button class="btn tonal" type="button" data-sb-act="explore-load" ${isBusy('explore') ? 'disabled' : ''}>${isBusy('explore') ? 'Checking…' : 'Check Status'}</button>
        </div>
        ${state.errors.explore ? banner(noSaveError(state.errors.explore) ? 'Load a GTA VI save first to check or apply the Exploration Pack.' : state.errors.explore, noSaveError(state.errors.explore) ? '' : 'warn') : ''}
        <div style="display:grid;gap:.45rem;">
          ${expDefs.map(([id, label, desc]) => `<label class="sb-toggle">
            <input type="checkbox" data-sb-explore="${esc(id)}" ${state.exploreSel[id] ? 'checked' : ''}>
            <span><strong>${esc(label)}</strong><span class="sb-small">${esc(desc)}</span></span>
          </label>`).join('')}
        </div>
        <div class="sb-actions">
          <button class="btn primary" type="button" data-sb-act="explore-apply" ${isBusy('exploreApply') ? 'disabled' : ''}>${isBusy('exploreApply') ? 'Applying…' : 'Apply Selected'}</button>
          <button class="btn outlined" type="button" data-sb-act="explore-all" ${isBusy('exploreApply') ? 'disabled' : ''}>Explore Everything Safe</button>
        </div>
        ${exp ? renderJsonSummary(exp, 900) : ''}
      </section>

      <div style="display:grid;gap:1rem;align-content:start;">
        <section class="sb-card">
          <div class="sb-card-head">
            <div>
              <h2>1010 × Grotti Mural Guard</h2>
              <p class="sb-muted">Protects the 5 mission murals (#099–#103) from being prematurely marked complete.</p>
            </div>
            <div class="sb-actions">
              <button class="btn tonal" type="button" data-sb-act="murals-check" ${isBusy('murals') ? 'disabled' : ''}>Check</button>
              <button class="btn primary" type="button" data-sb-act="murals-apply" ${isBusy('muralsApply') ? 'disabled' : ''}>Apply Safe Fix</button>
            </div>
          </div>
          ${mur ? `<div class="sb-chip-row">${mur.state ? chip(`Mission: ${mur.state}`, 'info') : ''}${mur.marked != null ? chip(`Marked: ${Array.isArray(mur.marked) ? mur.marked.length : mur.marked}`) : ''}</div>${renderJsonSummary(mur, 500)}` : ''}
        </section>

        <section class="sb-card">
          <div class="sb-card-head">
            <div>
              <h2>Shooting Range Gold Medals</h2>
              <p class="sb-muted">42 challenges with locked-pool readout so you only unlock valid ranges.</p>
            </div>
            <div class="sb-actions">
              <button class="btn tonal" type="button" data-sb-act="medals-load" ${isBusy('medals') ? 'disabled' : ''}>Read</button>
              <button class="btn primary" type="button" data-sb-act="medals-apply" ${isBusy('medalsApply') ? 'disabled' : ''}>Award Gold</button>
            </div>
          </div>
          ${med ? renderJsonSummary(med, 650) : ''}
        </section>

        <section class="sb-card">
          <div class="sb-card-head">
            <div>
              <h2>Complete More</h2>
              <p class="sb-muted">Race records and map medals omitted by standard tables (opened series only).</p>
            </div>
            <div class="sb-actions">
              <button class="btn tonal" type="button" data-sb-act="complete-load" ${isBusy('cm') ? 'disabled' : ''}>Check</button>
              <button class="btn primary" type="button" data-sb-act="complete-apply" ${isBusy('cmApply') ? 'disabled' : ''}>Apply</button>
            </div>
          </div>
          ${cm ? renderJsonSummary(cm, 650) : ''}
        </section>
      </div>
    </div>

    <div class="sb-grid-2">
      <section class="sb-card">
        <div class="sb-card-head">
          <div>
            <h2>Learn a Car by Plate &amp; Outfit Room Check</h2>
            <p class="sb-muted">Inspect/register a vehicle from your save by license plate, and verify outfit slot headroom.</p>
          </div>
        </div>
        <div class="sb-form-row">
          <div class="sb-field"><label for="sb-plate">License plate</label><input id="sb-plate" type="text" data-sb-draft="plate" value="${esc(state.drafts.plate)}" placeholder="e.g. VICE01"></div>
          <button class="btn primary" type="button" data-sb-act="learn-vehicle" ${isBusy('learn') ? 'disabled' : ''}>${isBusy('learn') ? 'Scanning…' : 'Learn Car'}</button>
          <button class="btn tonal" type="button" data-sb-act="outfit-room" ${isBusy('outfitRoom') ? 'disabled' : ''}>Check Outfit Room</button>
        </div>
        ${state.learnResult ? renderJsonSummary(state.learnResult, 700) : ''}
        ${state.outfitRoom ? renderJsonSummary(state.outfitRoom, 700) : ''}
      </section>

      <section class="sb-card">
        <div class="sb-card-head">
          <div>
            <h2>Car Wraps, Stance &amp; Fit-Check</h2>
            <p class="sb-muted">Offline lookup across wraps, stance limits, geometry, and wear-proof parts.</p>
          </div>
          <div class="sb-chip-row">
            ${chip(`${wrapRows.length} wraps`, 'info')}
            <button class="btn tonal" type="button" data-sb-act="car-extras-load" ${isBusy('carExtras') ? 'disabled' : ''}>Reload</button>
          </div>
        </div>
        <div class="sb-form-row">
          <div class="sb-field"><label for="sb-wrap-q">Search wraps / liveries</label><input id="sb-wrap-q" type="search" data-sb-filter="carWrapQuery" value="${esc(state.carWrapQuery)}" placeholder="Filter by car name, hash, wrap…"></div>
          <div class="sb-field"><label for="sb-car-hash">Check car hash (optional)</label><input id="sb-car-hash" type="text" data-sb-draft="carHash" value="${esc(state.drafts.carHash)}" placeholder="8-digit hex hash"></div>
          <button class="btn outlined" type="button" data-sb-act="car-fit-check">Fit-Check</button>
        </div>
        ${filteredWraps.length ? `<div class="sb-table-wrap"><table class="sb-table"><thead><tr><th>Name / Model</th><th>ID / Hash</th><th>Info</th></tr></thead><tbody>${filteredWraps.slice(0, 20).map(w => {
          if (typeof w !== 'object' || !w) return `<tr><td colspan="3">${esc(w)}</td></tr>`;
          return `<tr><th>${esc(w.name || w.label || w.title || '—')}</th><td><span class="sb-code">${esc(w.id || w.hash || w.key || '—')}</span></td><td>${esc(w.category || w.vehicle || w.note || '')}</td></tr>`;
        }).join('')}</tbody></table></div>` : `<p class="sb-small">${wrapRows.length ? 'No wraps match that filter.' : 'Click Reload to query /api/sb/astraxo/car-extras/wraps.'}</p>`}
        ${(state.carStance || state.carGeometry || state.carWearProof) ? `<details><summary class="sb-small" style="cursor:pointer;font-weight:600;">Stance, geometry &amp; wear-proof metadata</summary><div style="margin-top:.6rem;display:grid;gap:.5rem;">${state.carStance ? renderJsonSummary(state.carStance, 450) : ''}${state.carGeometry ? renderJsonSummary(state.carGeometry, 450) : ''}${state.carWearProof ? renderJsonSummary(state.carWearProof, 450) : ''}</div></details>` : ''}
      </section>
    </div>`;
  }

  function tabWardrobe() {
    const mw = state.maskwheel;
    const share = state.shareResult;
    const shareCodes = pickList(share, ['codes', 'found', 'items', 'results']);
    const qr = state.qrResult;
    const qrSvg = qr?.svg || qr?.markup || '';
    const qrImg = qr?.dataUrl || qr?.png || qr?.image || '';
    const bodyRes = state.bodyResult;

    return `<div class="sb-grid-2">
      <section class="sb-card is-emphasis">
        <div class="sb-card-head">
          <div>
            <h2>Multi-Code Share Scanner &amp; QR Card</h2>
            <p class="sb-muted">Paste any Discord message to detect <span class="sb-code">SG1</span>, <span class="sb-code">SG2</span>, <span class="sb-code">SGV</span>, <span class="sb-code">SGP</span>, <span class="sb-code">SGBODY</span>, and <span class="sb-code">AXBODY</span> codes offline. Works without a save loaded.</p>
          </div>
        </div>
        <div class="sb-field">
          <label for="sb-share-in">Paste message or codes</label>
          <textarea id="sb-share-in" data-sb-share-input placeholder="Example: my Lucia look AXBODY1-... and car SGV1-...">${esc(state.shareInput)}</textarea>
        </div>
        <div class="sb-actions">
          <button class="btn primary" type="button" data-sb-act="share-scan" ${isBusy('share') ? 'disabled' : ''}>${isBusy('share') ? 'Scanning…' : 'Scan All Codes'}</button>
          <button class="btn tonal" type="button" data-sb-act="share-qr" ${isBusy('qr') ? 'disabled' : ''}>${isBusy('qr') ? 'Rendering…' : 'Generate QR Card'}</button>
        </div>
        ${shareCodes.length ? `<ul class="sb-list">${shareCodes.map(c => {
          const code = typeof c === 'string' ? c : (c.code || c.value || '');
          const kind = typeof c === 'object' ? (c.kind || c.type || 'code') : 'code';
          return `<li class="sb-list-item"><div><strong>${esc(kind)}</strong><span class="sb-code">${esc(code)}</span></div><div class="sb-actions"><button class="btn small tonal" type="button" data-sb-copy="${esc(code)}">Copy</button><button class="btn small outlined" type="button" data-sb-act="share-qr-one" data-code="${esc(code)}">QR</button></div></li>`;
        }).join('')}</ul>` : (share ? renderJsonSummary(share, 900) : '')}
        ${(qrSvg || qrImg) ? `<div style="display:grid;gap:.5rem;">
          <h4>QR Card</h4>
          <div class="sb-qr-box">${qrImg ? `<img src="${esc(qrImg)}" alt="Share code QR">` : ''}</div>
          ${!qrImg && qrSvg ? `<p class="sb-small">SVG payload generated (${esc(qrSvg.length)} bytes).</p>` : ''}
        </div>` : ''}
      </section>

      <div style="display:grid;gap:1rem;align-content:start;">
        <section class="sb-card">
          <div class="sb-card-head">
            <div>
              <h2>Body Code Converter</h2>
              <p class="sb-muted">Instant local <span class="sb-code">AXBODY1-</span> ↔ <span class="sb-code">SGBODY1-</span> inspection and conversion via <span class="sb-code">ui/body-code.js</span>.</p>
            </div>
            ${chip('Offline', 'ok')}
          </div>
          <div class="sb-field">
            <label for="sb-body-in">Paste AXBODY1- or SGBODY1- code</label>
            <input id="sb-body-in" type="text" data-sb-body-input value="${esc(state.bodyInput)}" placeholder="AXBODY1-... or SGBODY1-...">
          </div>
          <div class="sb-actions">
            <button class="btn primary" type="button" data-sb-act="body-decode">Inspect / Convert</button>
          </div>
          ${bodyRes ? (bodyRes.error
            ? banner(`Body code error: ${bodyRes.error}`, 'warn')
            : `<div class="sb-chip-row">${chip(bodyRes.kind === 'ax' ? 'AXBODY1' : 'SGBODY1', 'info')}${bodyRes.who === 0 ? chip('Lucia') : bodyRes.who === 1 ? chip('Jason') : ''}${bodyRes.name ? chip(`Name: ${bodyRes.name}`) : ''}${bodyRes.tattoos?.length ? chip(`${bodyRes.tattoos.length} tattoos`) : ''}${bodyRes.hair ? chip(`Hair: ${Object.keys(bodyRes.hair).length}`) : ''}</div>
               ${bodyRes.tableRequired ? `<p class="sb-small">Checksum and structure valid. Open the Wardrobe Body Sliders tab (with the slider table loaded) for exact kit↔amount translation.</p>` : ''}
               ${renderJsonSummary(bodyRes, 900)}`) : ''}
        </section>

        <section class="sb-card">
          <div class="sb-card-head">
            <div>
              <h2>Mask Wheel Editor</h2>
              <p class="sb-muted">Inspect and assign masks to the quick weapon/mask wheel.</p>
            </div>
            <button class="btn tonal" type="button" data-sb-act="mask-load" ${isBusy('mask') ? 'disabled' : ''}>Load Wheel</button>
          </div>
          <div class="sb-form-row">
            <div class="sb-field"><label for="sb-mask-in">Mask slot JSON or hash</label><input id="sb-mask-in" type="text" data-sb-draft="maskInput" value="${esc(state.drafts.maskInput)}" placeholder="mask hash or JSON update"></div>
            <button class="btn primary" type="button" data-sb-act="mask-apply" ${isBusy('maskApply') ? 'disabled' : ''}>Apply Mask</button>
          </div>
          ${mw ? renderJsonSummary(mw, 700) : ''}
        </section>

        <section class="sb-card">
          <div class="sb-card-head">
            <div>
              <h2>NPC IDs Parser</h2>
              <p class="sb-muted">Paste <span class="sb-code">saved_npcs.ini</span> contents to extract usable character hashes.</p>
            </div>
          </div>
          <div class="sb-field">
            <label for="sb-npc-in">saved_npcs.ini text</label>
            <textarea id="sb-npc-in" data-sb-draft="npcText" placeholder="[NPC]\nModel=...">${esc(state.drafts.npcText)}</textarea>
          </div>
          <div class="sb-actions">
            <button class="btn primary" type="button" data-sb-act="npc-parse" ${isBusy('npc') ? 'disabled' : ''}>Parse NPC IDs</button>
          </div>
          ${state.npcResult ? renderJsonSummary(state.npcResult, 900) : ''}
        </section>
      </div>
    </div>`;
  }

  function renderLibrarySection() {
    const raw = pickList(state.library, ['saves', 'items', 'entries', 'library', 'files']);
    const q = state.libQuery.trim().toLowerCase();
    let rows = raw.filter(item => {
      const plat = String(item.platform || item.console || (String(item.titleId || item.id || '').startsWith('CUSA') ? 'ps4' : 'ps5')).toLowerCase();
      if (state.libPlatform !== 'all' && !plat.includes(state.libPlatform)) return false;
      if (q && !JSON.stringify(item).toLowerCase().includes(q)) return false;
      return true;
    });
    rows = rows.slice().sort((a, b) => {
      if (state.libSort === 'size') return (Number(b.size || b.bytes || 0) - Number(a.size || a.bytes || 0));
      if (state.libSort === 'date') return String(b.mtime || b.updated || b.date || '').localeCompare(String(a.mtime || a.updated || a.date || ''));
      return String(a.title || a.name || a.titleId || '').localeCompare(String(b.title || b.name || b.titleId || ''));
    });

    return `<section class="sb-card">
      <div class="sb-card-head">
        <div>
          <h2>GarlicTransfer Local Save Library</h2>
          <p class="sb-muted">Browse local PS4/PS5 saves with offline title-name lookup.</p>
        </div>
        <button class="btn tonal" type="button" data-sb-act="lib-reload" ${isBusy('lib') ? 'disabled' : ''}>Refresh</button>
      </div>
      <div class="sb-form-row">
        <div class="sb-field"><label for="sb-lib-q">Search title ID or name</label><input id="sb-lib-q" type="search" data-sb-filter="libQuery" value="${esc(state.libQuery)}" placeholder="PPSA / CUSA / game name…"></div>
        <div class="sb-field">
          <label for="sb-lib-sort">Sort by</label>
          <select id="sb-lib-sort" data-sb-filter="libSort">
            <option value="name" ${state.libSort === 'name' ? 'selected' : ''}>Name</option>
            <option value="size" ${state.libSort === 'size' ? 'selected' : ''}>Size</option>
            <option value="date" ${state.libSort === 'date' ? 'selected' : ''}>Date</option>
          </select>
        </div>
        <div class="sb-chip-row">
          ${['all', 'ps5', 'ps4'].map(p => `<button class="sb-chip${state.libPlatform === p ? ' is-selected' : ''}" type="button" data-sb-lib-plat="${p}">${p.toUpperCase()}</button>`).join('')}
        </div>
      </div>
      ${rows.length ? `<div class="sb-table-wrap"><table class="sb-table"><thead><tr><th>Title</th><th>ID</th><th>Platform</th><th>Size</th><th>Updated</th></tr></thead><tbody>${rows.slice(0, 60).map(r => `<tr>
        <th>${esc(r.title || r.gameName || r.name || 'Unknown title')}</th>
        <td><span class="sb-code">${esc(r.titleId || r.cusa || r.ppsa || r.id || '—')}</span></td>
        <td>${chip(String(r.platform || (String(r.titleId || '').startsWith('CUSA') ? 'PS4' : 'PS5')).toUpperCase(), 'info')}</td>
        <td>${esc(fmtBytes(r.size ?? r.bytes))}</td>
        <td>${esc(fmtDate(r.mtime || r.updated || r.date))}</td>
      </tr>`).join('')}</tbody></table></div>` : `<p class="sb-small">${raw.length ? 'No saves match your current filter.' : 'No local GarlicTransfer library entries found yet.'}</p>`}
    </section>`;
  }

  function tabMySaves() {
    const items = pickList(state.mysaves, ['saves', 'items', 'list', 'entries']);
    const query = state.snapshotQuery.trim().toLowerCase();
    const stamp = v => {
      if (typeof v === 'number') return v < 1e12 ? v * 1000 : v;
      return Date.parse(v || '') || 0;
    };
    const shown = items.filter(s => [s.name, s.label, s.title, s.id, s.note]
      .some(v => String(v || '').toLowerCase().includes(query)))
      .sort((a, b) => {
        if (state.snapshotSort === 'name') return String(a.name || a.id).localeCompare(String(b.name || b.id));
        if (state.snapshotSort === 'size') return Number(b.sizeBytes || b.size || b.bytes || 0) - Number(a.sizeBytes || a.size || a.bytes || 0);
        return stamp(b.updatedAt || b.createdAt || b.date) - stamp(a.updatedAt || a.createdAt || a.date);
      });
    const titleRows = pickList(state.titles, ['titles', 'items', 'results']);
    const tq = state.titleQuery.trim().toLowerCase();
    const matchedTitles = tq ? titleRows.filter(t => JSON.stringify(t).toLowerCase().includes(tq)).slice(0, 20) : titleRows.slice(0, 12);

    return `<div class="sb-grid">
      <section class="sb-card is-emphasis">
        <div class="sb-card-head">
          <div>
            <h2>My Saves — Re-Edit Library</h2>
            <p class="sb-muted">Save local named snapshots of the currently open story save to compare, rename, reload, or delete anytime.</p>
          </div>
          <button class="btn tonal" type="button" data-sb-act="mysaves-refresh" ${isBusy('mysaves') ? 'disabled' : ''}>Refresh</button>
        </div>
        <div class="sb-form-row">
          <div class="sb-field"><label for="sb-save-name">Snapshot name</label><input id="sb-save-name" type="text" data-sb-draft="saveName" value="${esc(state.drafts.saveName)}" placeholder="e.g. Ch2 Clean Backup"></div>
          <button class="btn primary" type="button" data-sb-act="mysaves-save" ${isBusy('mysavesSave') ? 'disabled' : ''}>${isBusy('mysavesSave') ? 'Saving…' : 'Save Snapshot'}</button>
        </div>
        ${state.errors.mysaves ? banner(state.errors.mysaves, 'warn') : ''}
        ${items.length ? `<div class="sb-form-row">
          <div class="sb-field"><label for="sb-snapshot-query">Search snapshots</label><input id="sb-snapshot-query" type="search" data-sb-filter="snapshotQuery" value="${esc(state.snapshotQuery)}" placeholder="Name, note or ID"></div>
          <div class="sb-field"><label for="sb-snapshot-sort">Sort by</label><select id="sb-snapshot-sort" data-sb-filter="snapshotSort">
            <option value="recent" ${state.snapshotSort === 'recent' ? 'selected' : ''}>Most recent</option>
            <option value="name" ${state.snapshotSort === 'name' ? 'selected' : ''}>Name</option>
            <option value="size" ${state.snapshotSort === 'size' ? 'selected' : ''}>Size</option>
          </select></div>
        </div>` : ''}
        ${shown.length ? `<ul class="sb-list">${shown.map(s => {
          const id = s.id || s.key || s.name || '';
          const name = s.name || s.label || s.title || id;
          return `<li class="sb-list-item">
            <div><strong>${esc(name)}</strong><span class="sb-small">${esc(fmtBytes(s.sizeBytes ?? s.size ?? s.bytes))} · ${esc(fmtDate(s.updatedAt || s.savedAt || s.mtime || s.createdAt || s.date))}</span></div>
            <div class="sb-actions">
              <button class="btn small primary" type="button" data-sb-act="mysaves-load" data-id="${esc(id)}">Load</button>
              <button class="btn small tonal" type="button" data-sb-act="mysaves-rename" data-id="${esc(id)}" data-name="${esc(name)}">Rename</button>
              <button class="btn small danger" type="button" data-sb-act="mysaves-delete" data-id="${esc(id)}">Delete</button>
            </div>
          </li>`;
        }).join('')}</ul>` : items.length ? `<p class="sb-small">No snapshots match your search.</p>` : `<p class="sb-small">No snapshots saved yet. Open a GTA VI save and click Save Snapshot above.</p>`}
      </section>

      <section class="sb-card">
        <div class="sb-card-head">
          <div>
            <h2>Offline Title ID Lookup</h2>
            <p class="sb-muted">Search bundled PS4/PS5 <span class="sb-code">CUSA</span> / <span class="sb-code">PPSA</span> title names and regions offline.</p>
          </div>
          ${chip(`${titleRows.length} loaded`, 'info')}
        </div>
        <div class="sb-form-row">
          <div class="sb-field"><label for="sb-title-q">Search game name or ID</label><input id="sb-title-q" type="search" data-sb-filter="titleQuery" value="${esc(state.titleQuery)}" placeholder="PPSA01234, CUSA, GTA…"></div>
          <button class="btn tonal" type="button" data-sb-act="titles-search">Lookup</button>
        </div>
        ${matchedTitles.length ? `<div class="sb-table-wrap"><table class="sb-table"><thead><tr><th>Title ID</th><th>Name</th><th>Region</th></tr></thead><tbody>${matchedTitles.map(t => `<tr><td><span class="sb-code">${esc(t.id || t.titleId || '—')}</span></td><th>${esc(t.name || t.title || '—')}</th><td>${esc(t.region || '—')}</td></tr>`).join('')}</tbody></table></div>` : `<p class="sb-small">Enter a title ID or click Lookup to query <span class="sb-code">/api/sb/transfer/titles</span>.</p>`}
      </section>
    </div>
    ${renderLibrarySection()}`;
  }

  function renderTools() {
    loadToolsBoot();
    const tabs = [
      ['doctor', 'Doctor & Inspect'],
      ['replay', 'Replay & World'],
      ['progress', 'Progress & Cars'],
      ['wardrobe', 'Wardrobe & Codes'],
      ['mysaves', 'My Saves'],
      ['community', 'Community Saves'],
      ['editors', '3D Editors']
    ];
    const body = state.toolsTab === 'replay' ? tabReplay()
      : state.toolsTab === 'progress' ? tabProgress()
      : state.toolsTab === 'wardrobe' ? tabWardrobe()
      : state.toolsTab === 'mysaves' ? tabMySaves()
      : state.toolsTab === 'community' ? renderToolExtension('community', 'Community Saves')
      : state.toolsTab === 'editors' ? renderToolExtension('editors', '3D Editors')
      : tabDoctor();

    const ver = state.info?.version || state.info?.coreVersion || '1.67.0';
    return `<div class="sb-hub" data-sb-view="tools">
      <section class="sb-hero">
        <div>
          <span class="sb-eyebrow">SaveBench Tools · Astra XO v2.1.14</span>
          <h1>Unified SaveBench Hub</h1>
          <p>Save Doctor, Replay/NG+, Game Modes, Scene Builder, Whiteshark Exploration Pack, Multi-Code Scanner, Body Codes, and My Saves — all running locally.</p>
        </div>
        <div class="sb-actions">
          <div class="sb-chip-row">${chip(`Core ${ver}`, 'ok')}${chip('Offline-ready', 'info')}</div>
          <button class="btn outlined" type="button" data-act="go" data-view="transfer">Open Transfer Hub</button>
          <a class="btn outlined" href="https://github.com/jazzbuzz/astraxo-gta6-save-editor" target="_blank" rel="noopener noreferrer">Astra XO on GitHub</a>
        </div>
      </section>

      <nav class="sb-tabs" role="tablist" aria-label="SaveBench tools">
        ${tabs.map(([id, label]) => `<button type="button" role="tab" class="sb-tab${state.toolsTab === id ? ' is-active' : ''}" aria-selected="${state.toolsTab === id}" tabindex="${state.toolsTab === id ? 0 : -1}" data-sb-tab="${id}">${esc(label)}</button>`).join('')}
      </nav>

      <p class="sb-tool-description">${esc(({
        doctor: 'Review the open save and inspect its general information.',
        replay: 'Explore options for replaying story content and changing the world.',
        progress: 'Review progress and organize vehicle settings.',
        wardrobe: 'Browse appearance options and saved codes.',
        mysaves: 'Save named snapshots and reload them later.',
        community: 'Browse community saves, shared codes, and contributions.',
        editors: 'Open 3D outfit, vehicle, and save object editing tools.'
      })[state.toolsTab] || '')}</p>
      ${body}
    </div>`;
  }

  function renderToolExtension(kind, title) {
    const fallback = `<section class="sb-card is-emphasis" aria-live="polite">
      <div class="sb-card-head"><div><h2>${esc(title)}</h2>
        <p class="sb-muted">This tool panel is not available right now.</p>
      </div></div>
    </section>`;
    const renderer = toolRenderers[kind];
    if (typeof renderer !== 'function') return fallback;
    try {
      const html = renderer();
      return typeof html === 'string' && html.trim() ? html : fallback;
    } catch (error) {
      console.warn(`SaveBench ${kind} renderer failed.`, error);
      return fallback;
    }
  }

  // ------------------------------------------------------------ Transfer Hub
  function renderTransfer() {
    loadTransferBoot();
    const pf = state.preflight;
    const pfFiles = pickList(pf, ['files', 'entries', 'contents']);
    const rd = state.readiness;
    const rdChecks = pickList(rd, ['checks', 'items', 'results']);
    const hist = pickList(state.history, ['history', 'items', 'transfers', 'entries']);
    const errs = pickList(state.errorLookup, ['errors', 'items', 'codes', 'entries']);
    const eq = state.errorQuery.trim().toLowerCase();
    const shownErrs = eq ? errs.filter(e => JSON.stringify(e).toLowerCase().includes(eq)) : errs.slice(0, 14);
    const disc = pickList(state.discover, ['consoles', 'devices', 'results', 'ps5']);

    return `<div class="sb-hub" data-sb-view="transfer">
      <section class="sb-hero">
        <div>
          <span class="sb-eyebrow">PS5 Transfer · GarlicTransfer v0.4.30</span>
          <h1>Transfer Hub</h1>
          <p>Inspect save ZIPs before upload, verify network and dependency readiness, look up PS5 error codes, export redacted diagnostics, and launch GarlicTransfer v0.4.30.</p>
        </div>
        <div class="sb-actions">
          <button class="btn primary" type="button" data-act="transfer-launch">Open GarlicTransfer v0.4.30</button>
          <button class="btn tonal" type="button" data-sb-act="diag-export" ${isBusy('diag') ? 'disabled' : ''}>${isBusy('diag') ? 'Exporting…' : 'Export Diagnostics ZIP'}</button>
        </div>
      </section>

      <div class="sb-grid-2">
        <section class="sb-card is-emphasis">
          <div class="sb-card-head">
            <div>
              <h2>ZIP Preflight Inspector</h2>
              <p class="sb-muted">Drop or choose a <span class="sb-code">.zip</span> to detect title ID, offline game name/region, <span class="sb-code">pfsSKKey</span>, companion <span class="sb-code">.bin</span> files, and warnings before sending it to GarlicTransfer.</p>
            </div>
            ${pf ? chip(pf.ok === false ? 'Warnings found' : 'Ready to review', pf.ok === false ? 'warn' : 'ok') : chip('Local check')}
          </div>
          <input id="transfer-save-zip" type="file" accept=".zip,application/zip" hidden>
          <div class="sb-dropzone" id="sb-zip-dropzone" role="button" tabindex="0" aria-label="Drop a save ZIP or click to pick">
            <strong>${state.preflightFile ? esc(state.preflightFile.name) : 'Drop a save .zip here'}</strong>
            <span class="sb-small">${isBusy('preflight') ? 'Inspecting archive locally…' : 'or click to select a ZIP file — runs /api/sb/transfer/preflight locally'}</span>
            <div class="sb-actions" style="margin-top:.35rem;">
              <button class="btn tonal" type="button" data-sb-act="preflight-pick">Choose ZIP to Preflight</button>
              <button class="btn outlined" type="button" data-act="transfer-zip-pick">Open Directly in GarlicTransfer</button>
            </div>
          </div>
          ${pf ? `<div class="sb-kv-grid">
            <div class="sb-kv-cell"><span>Detected Title ID</span><strong>${esc(pf.titleId || pf.cusa || pf.ppsa || 'Not detected')}</strong></div>
            <div class="sb-kv-cell"><span>Game / Region</span><strong>${esc([pf.titleName || pf.gameName || '—', pf.region || ''].filter(Boolean).join(' · '))}</strong></div>
            <div class="sb-kv-cell"><span>pfsSKKey</span><strong>${esc(pf.hasPfsKey || pf.pfsSKKey ? 'Present' : 'Missing')}</strong></div>
            <div class="sb-kv-cell"><span>Companion .bin</span><strong>${esc(pf.hasCompanionBin || pf.companionBins?.length ? 'Found' : 'None')}</strong></div>
          </div>
          ${pickList(pf, ['warnings', 'missing', 'issues']).length ? banner(pickList(pf, ['warnings', 'missing', 'issues']).map(w => typeof w === 'string' ? w : (w.message || w.detail || JSON.stringify(w))).join(' · '), 'warn') : ''}
          ${pfFiles.length ? `<div class="sb-table-wrap"><table class="sb-table"><thead><tr><th>Archive Entry</th><th>Size</th></tr></thead><tbody>${pfFiles.slice(0, 24).map(f => `<tr><td><span class="sb-code">${esc(typeof f === 'string' ? f : (f.name || f.path || '—'))}</span></td><td>${esc(typeof f === 'object' ? fmtBytes(f.size ?? f.bytes) : '—')}</td></tr>`).join('')}</tbody></table></div>` : ''}
          ${state.preflightFile ? `<div class="sb-actions"><button class="btn primary" type="button" data-sb-act="preflight-open-gt">Open in GarlicTransfer Upload</button></div>` : ''}` : ''}
        </section>

        <section class="sb-card">
          <div class="sb-card-head">
            <div>
              <h2>Readiness Checklist</h2>
              <p class="sb-muted">Checks Python, Node, ports 1004/1005/1006, IPv4/VPN/NIC, storage permissions, pairing, worker auth, and GarlicTransfer setup.</p>
            </div>
            <button class="btn tonal" type="button" data-sb-act="readiness-refresh" ${isBusy('readiness') ? 'disabled' : ''}>${isBusy('readiness') ? 'Checking…' : 'Recheck'}</button>
          </div>
          ${state.errors.readiness ? banner(state.errors.readiness, 'warn') : ''}
          ${rdChecks.length ? `<ul class="sb-list">${rdChecks.map(c => {
            const ok = c.ok === true || c.status === 'ok' || c.status === 'pass' || c.state === 'ok';
            const warn = c.status === 'warn' || c.status === 'warning' || c.state === 'warn';
            return `<li class="sb-list-item">
              <div><strong>${esc(c.label || c.name || c.id || 'Check')}</strong><span class="sb-small">${esc(c.detail || c.message || c.advice || c.fix || '')}</span></div>
              ${chip(ok ? 'OK' : warn ? 'Check' : 'Needs fix', ok ? 'ok' : warn ? 'warn' : 'bad')}
            </li>`;
          }).join('')}</ul>` : (rd ? renderJsonSummary(rd, 1200) : `<p class="sb-small">Click Recheck to inspect local transfer readiness.</p>`)}
        </section>
      </div>

      <div class="sb-grid-2">
        <section class="sb-card">
          <div class="sb-card-head">
            <div>
              <h2>Transfer History &amp; Retry Guidance</h2>
              <p class="sb-muted">Recent sanitized transfers with safe retry advice and live free-queue awareness.</p>
            </div>
            <div class="sb-actions">
              <button class="btn tonal" type="button" data-act="go" data-view="queue">Queue Status</button>
              <button class="btn outlined" type="button" data-sb-act="history-refresh">Refresh</button>
            </div>
          </div>
          ${hist.length ? `<div class="sb-table-wrap"><table class="sb-table"><thead><tr><th>When</th><th>Title</th><th>Result</th><th>Guidance</th></tr></thead><tbody>${hist.slice(0, 20).map(h => `<tr>
            <td>${esc(fmtDate(h.at || h.timestamp || h.date))}</td>
            <th>${esc(h.titleName || h.titleId || h.name || '—')}</th>
            <td>${chip(h.status || (h.ok ? 'ok' : 'failed'), h.ok || h.status === 'ok' ? 'ok' : 'warn')}</td>
            <td>${esc(h.retryAdvice || h.note || h.detail || '')}</td>
          </tr>`).join('')}</tbody></table></div>` : `<p class="sb-small">No sanitized transfer history recorded yet. Failed transfers leave local backups intact so you can retry safely once the queue is open.</p>`}
        </section>

        <section class="sb-card">
          <div class="sb-card-head">
            <div>
              <h2>PS5 Error Lookup &amp; LAN Discovery</h2>
              <p class="sb-muted">Search <span class="sb-code">CE-*</span>, <span class="sb-code">NW-*</span>, <span class="sb-code">0x11</span>, or <span class="sb-code">0x17</span> codes, or scan your LAN for a PS5.</p>
            </div>
            <button class="btn tonal" type="button" data-sb-act="discover-ps5" ${isBusy('discover') ? 'disabled' : ''}>${isBusy('discover') ? 'Scanning…' : 'Scan LAN for PS5'}</button>
          </div>
          <div class="sb-form-row">
            <div class="sb-field"><label for="sb-err-q">Search error code</label><input id="sb-err-q" type="search" data-sb-filter="errorQuery" value="${esc(state.errorQuery)}" placeholder="CE-112025, NW-102254, 0x11…"></div>
            <button class="btn outlined" type="button" data-sb-act="errors-search">Explain</button>
          </div>
          ${disc.length ? `<ul class="sb-list">${disc.map(d => `<li class="sb-list-item"><div><strong>${esc(d.name || d.host || 'PS5')}</strong><span class="sb-small">${esc(d.ip || d.address || '')} ${esc(d.firmware || d.version || '')}</span></div>${chip('Found', 'ok')}</li>`).join('')}</ul>` : (state.discover ? banner('No PS5 answered on the local subnet right now. Make sure the PS5 is on and on the same Wi-Fi/LAN.', 'warn') : '')}
          ${shownErrs.length ? `<ul class="sb-list">${shownErrs.map(e => `<li class="sb-list-item"><div><strong><span class="sb-code">${esc(e.code || e.id || '')}</span> ${esc(e.title || e.name || '')}</strong><span class="sb-small">${esc(e.explanation || e.why || e.fix || e.detail || '')}</span></div></li>`).join('')}</ul>` : `<p class="sb-small">No matching error entries found.</p>`}
        </section>
      </div>

      ${renderLibrarySection()}

      <section class="sb-card is-tonal">
        <div class="sb-card-head">
          <div>
            <h2>Companion &amp; Diagnostics</h2>
            <p class="sb-muted">GarlicTransfer v0.4.30 runs in its own Electron window for native Data Transfer pairing, downloads, and uploads. Always verify game ID and receiving PSN user before confirming.</p>
          </div>
          <div class="sb-actions">
            <button class="btn primary" type="button" data-act="transfer-launch">Open GarlicTransfer v0.4.30</button>
            <button class="btn tonal" type="button" data-sb-act="diag-export" ${isBusy('diag') ? 'disabled' : ''}>Export Redacted Diagnostics ZIP</button>
          </div>
        </div>
      </section>
    </div>`;
  }

  // ------------------------------------------------------------ Event Wiring
  function refreshCurrent() {
    const host = document.querySelector('[data-sb-view]');
    if (!host) return;
    const kind = host.getAttribute('data-sb-view');
    const active = document.activeElement;
    const focusId = active && active.id ? active.id : null;
    const selStart = active && typeof active.selectionStart === 'number' ? active.selectionStart : null;
    const selEnd = active && typeof active.selectionEnd === 'number' ? active.selectionEnd : null;
    const html = kind === 'transfer' ? renderTransfer() : kind === 'providers' ? renderProviders() : renderTools();
    const wrap = document.createElement('div');
    wrap.innerHTML = html;
    const next = wrap.firstElementChild;
    if (next) host.replaceWith(next);
    if (focusId) {
      const el = document.getElementById(focusId);
      if (el) {
        el.focus({preventScroll: true});
        if (selStart !== null && selEnd !== null && typeof el.setSelectionRange === 'function') {
          try { el.setSelectionRange(selStart, selEnd); } catch { /* ignore */ }
        }
      }
    }
  }

  async function preflightFile(file) {
    if (!file) return;
    state.preflightFile = file;
    await runTask('preflight', async () => {
      const buf = await file.arrayBuffer();
      const data = await apiJson('/api/sb/transfer/preflight?filename=' + encodeURIComponent(file.name), {
        method: 'POST',
        headers: {'Content-Type': 'application/zip'},
        raw: buf
      });
      state.preflight = data;
      toast('ZIP preflight complete.', data?.ok === false ? 'info' : 'ok');
    });
  }

  async function sendFileToGarlicTransfer(file) {
    if (!file) return;
    try {
      const res = await apiJson('/api/garlictransfer/open-zip?filename=' + encodeURIComponent(file.name), {
        method: 'POST',
        headers: {'Content-Type': 'application/zip'},
        raw: await file.arrayBuffer()
      });
      toast(res?.firstRun
        ? 'Opening ZIP in GarlicTransfer. First setup may take a few minutes.'
        : 'Opening ZIP in GarlicTransfer Upload page. Check title ID and user before uploading.', 'ok');
    } catch (e) {
      toast(e.message || 'Could not open ZIP in GarlicTransfer.', 'error');
    }
  }

  async function exportDiagnostics() {
    await runTask('diag', async () => {
      const res = await fetch('/api/sb/transfer/diagnostics/export', {method: 'POST', credentials: 'same-origin'});
      if (!res.ok) throw new Error(`Diagnostics export failed (HTTP ${res.status})`);
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'savebench-diagnostics.zip';
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 4000);
      toast('Redacted diagnostics ZIP downloaded.', 'ok');
    });
  }

  document.addEventListener('keydown', e => {
    const tab = e.target.closest?.('[data-sb-tab]');
    if (!tab || !['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(e.key)) return;
    const tabs = Array.from(tab.parentElement.querySelectorAll('[data-sb-tab]'));
    const index = tabs.indexOf(tab);
    if (index < 0) return;
    e.preventDefault();
    const next = e.key === 'Home' ? 0 : e.key === 'End' ? tabs.length - 1
      : (index + (e.key === 'ArrowRight' ? 1 : -1) + tabs.length) % tabs.length;
    const id = tabs[next].getAttribute('data-sb-tab');
    if (!toolsTabIds.has(id)) return;
    state.toolsTab = id;
    refreshCurrent();
    Array.from(document.querySelectorAll('[data-sb-tab]'))
      .find(button => button.getAttribute('data-sb-tab') === id)?.focus();
  });

  document.addEventListener('click', e => {
    const tabBtn = e.target.closest?.('[data-sb-tab]');
    if (tabBtn) {
      const id = tabBtn.getAttribute('data-sb-tab') || 'doctor';
      if (!toolsTabIds.has(id)) return;
      state.toolsTab = id;
      refreshCurrent();
      Array.from(document.querySelectorAll('[data-sb-tab]'))
        .find(button => button.getAttribute('data-sb-tab') === state.toolsTab)?.focus();
      return;
    }

    const platBtn = e.target.closest?.('[data-sb-lib-plat]');
    if (platBtn) {
      state.libPlatform = platBtn.getAttribute('data-sb-lib-plat') || 'all';
      refreshCurrent();
      return;
    }

    const copyBtn = e.target.closest?.('[data-sb-copy]');
    if (copyBtn) {
      const text = copyBtn.getAttribute('data-sb-copy') || '';
      navigator.clipboard?.writeText(text).then(() => toast('Copied code.', 'ok')).catch(() => toast('Select and copy manually.', 'info'));
      return;
    }

    const dz = e.target.closest?.('#sb-zip-dropzone');
    if (dz && !e.target.closest('button')) {
      document.getElementById('transfer-save-zip')?.click();
      return;
    }

    const btn = e.target.closest?.('[data-sb-act]');
    if (!btn) return;
    const act = btn.getAttribute('data-sb-act');

    if (act === 'doctor-scan') {
      runTask('doctor', async () => { state.doctor = await apiJson('/api/sb/astraxo/doctor/scan', {method: 'POST', body: {}}); toast('Save Doctor scan complete.', 'ok'); });
    } else if (act === 'doctor-fix') {
      runTask('doctorFix', async () => {
        const res = await apiJson('/api/sb/astraxo/doctor/fix', {method: 'POST', body: {}});
        state.doctor = res?.scan || await apiJson('/api/sb/astraxo/doctor/scan', {method: 'POST', body: {}}).catch(() => res);
        toast('Applied safe Save Doctor fixes.', 'ok');
      });
    } else if (act === 'inspect-run') {
      runTask('inspect', async () => { state.inspect = await apiJson('/api/sb/astraxo/inspect'); toast('Save inventory loaded.', 'ok'); });
    } else if (act === 'tm-load') {
      runTask('tm', async () => { state.timemachine = await apiJson('/api/sb/astraxo/timemachine/info'); });
    } else if (act === 'tm-apply') {
      runTask('tmApply', async () => {
        state.timemachine = await apiJson('/api/sb/astraxo/timemachine/apply', {body: {target: state.drafts.tmTarget}});
        toast('Time Machine update applied.', 'ok');
      });
    } else if (act === 'gamemode-apply') {
      const mode = btn.getAttribute('data-mode') || '';
      runTask('gm_' + mode, async () => {
        await apiJson('/api/sb/astraxo/gamemodes/apply', {body: {mode, id: mode}});
        toast(`Applied ${mode} mode.`, 'ok');
      });
    } else if (act === 'scene-load') {
      runTask('scene', async () => { state.scene = await apiJson('/api/sb/astraxo/scene/info'); });
    } else if (act === 'scene-apply') {
      runTask('sceneApply', async () => {
        state.scene = await apiJson('/api/sb/astraxo/scene/apply', {
          body: {
            weather: state.drafts.sceneWeather || undefined,
            season: state.drafts.sceneSeason || undefined,
            date: state.drafts.sceneDate || undefined,
            prop: state.drafts.sceneProp || undefined,
            pin: state.drafts.scenePin || undefined
          }
        });
        toast('Scene settings applied.', 'ok');
      });
    } else if (act === 'explore-load') {
      runTask('explore', async () => { state.explore = await apiJson('/api/sb/astraxo/explore/info'); });
    } else if (act === 'explore-apply') {
      const ids = Object.entries(state.exploreSel).filter(([, v]) => v).map(([k]) => k);
      runTask('exploreApply', async () => {
        state.explore = await apiJson('/api/sb/astraxo/explore/apply', {body: {ids}});
        toast('Exploration Pack changes applied.', 'ok');
      });
    } else if (act === 'explore-all') {
      runTask('exploreApply', async () => {
        state.explore = await apiJson('/api/sb/astraxo/explore/apply', {body: {ids: ['explore']}});
        toast('Applied safe Explore Everything pack.', 'ok');
      });
    } else if (act === 'murals-check') {
      runTask('murals', async () => { state.murals = await apiJson('/api/sb/astraxo/murals/check'); });
    } else if (act === 'murals-apply') {
      runTask('muralsApply', async () => { state.murals = await apiJson('/api/sb/astraxo/murals/apply', {method: 'POST', body: {}}); toast('Mural guard applied.', 'ok'); });
    } else if (act === 'medals-load') {
      runTask('medals', async () => { state.medals = await apiJson('/api/sb/astraxo/medals/info'); });
    } else if (act === 'medals-apply') {
      runTask('medalsApply', async () => { state.medals = await apiJson('/api/sb/astraxo/medals/apply', {method: 'POST', body: {}}); toast('Shooting Range gold medals applied.', 'ok'); });
    } else if (act === 'complete-load') {
      runTask('cm', async () => { state.completeMore = await apiJson('/api/sb/astraxo/complete-more/info'); });
    } else if (act === 'complete-apply') {
      runTask('cmApply', async () => { state.completeMore = await apiJson('/api/sb/astraxo/complete-more/apply', {method: 'POST', body: {}}); toast('Complete More applied.', 'ok'); });
    } else if (act === 'learn-vehicle') {
      runTask('learn', async () => { state.learnResult = await apiJson('/api/sb/astraxo/learn-vehicle', {body: {plate: state.drafts.plate}}); toast('Vehicle plate lookup complete.', 'ok'); });
    } else if (act === 'outfit-room') {
      runTask('outfitRoom', async () => { state.outfitRoom = await apiJson('/api/sb/astraxo/outfit-room'); });
    } else if (act === 'car-extras-load') {
      runTask('carExtras', async () => {
        const [wraps, stance, geom, wear] = await Promise.all([
          apiJson('/api/sb/astraxo/car-extras/wraps').catch(() => null),
          apiJson('/api/sb/astraxo/car-extras/stance').catch(() => null),
          apiJson('/api/sb/astraxo/car-extras/geometry').catch(() => null),
          apiJson('/api/sb/astraxo/car-extras/wear-proof').catch(() => null)
        ]);
        state.carWraps = wraps; state.carStance = stance; state.carGeometry = geom; state.carWearProof = wear;
      });
    } else if (act === 'car-fit-check') {
      const hash = state.drafts.carHash.trim();
      runTask('carExtras', async () => {
        const q = hash ? `?model=${encodeURIComponent(hash)}` : '';
        state.carGeometry = await apiJson('/api/sb/astraxo/car-extras/geometry' + q);
        state.carStance = await apiJson('/api/sb/astraxo/car-extras/stance' + q).catch(() => state.carStance);
        toast('Fit-check updated.', 'ok');
      });
    } else if (act === 'share-scan') {
      runTask('share', async () => {
        const localBody = window.SaveBenchBodyCode?.scanAll ? window.SaveBenchBodyCode.scanAll(state.shareInput) : [];
        const srv = await apiJson('/api/sb/astraxo/share/scan', {body: {text: state.shareInput}}).catch(() => ({codes: []}));
        const merged = pickList(srv, ['codes', 'found', 'items', 'results']).slice();
        for (const lb of localBody) {
          if (!merged.some(x => (typeof x === 'string' ? x : x.code) === lb.code)) merged.push(lb);
        }
        state.shareResult = {...(srv && typeof srv === 'object' ? srv : {}), codes: merged};
        toast(`Found ${merged.length} code${merged.length === 1 ? '' : 's'}.`, 'ok');
      });
    } else if (act === 'share-qr') {
      const code = state.qrInput || state.shareInput.trim();
      runTask('qr', async () => { state.qrResult = await apiJson('/api/sb/astraxo/share/qr', {body: {code, text: code}}); });
    } else if (act === 'share-qr-one') {
      const code = btn.getAttribute('data-code') || '';
      state.qrInput = code;
      runTask('qr', async () => { state.qrResult = await apiJson('/api/sb/astraxo/share/qr', {body: {code, text: code}}); });
    } else if (act === 'body-decode') {
      state.bodyResult = window.SaveBenchBodyCode ? window.SaveBenchBodyCode.convert(state.bodyInput, null) : {error: 'body-code.js not loaded'};
      refreshCurrent();
    } else if (act === 'mask-load') {
      runTask('mask', async () => { state.maskwheel = await apiJson('/api/sb/astraxo/maskwheel/info'); });
    } else if (act === 'mask-apply') {
      runTask('maskApply', async () => {
        let payload = {value: state.drafts.maskInput};
        try { const parsed = JSON.parse(state.drafts.maskInput); if (parsed && typeof parsed === 'object') payload = parsed; } catch { /* treat as raw hash */ }
        state.maskwheel = await apiJson('/api/sb/astraxo/maskwheel/apply', {body: payload});
        toast('Mask Wheel updated.', 'ok');
      });
    } else if (act === 'npc-parse') {
      runTask('npc', async () => { state.npcResult = await apiJson('/api/sb/astraxo/npc-ids/parse', {body: {text: state.drafts.npcText}}); });
    } else if (act === 'mysaves-refresh') {
      runTask('mysaves', async () => { state.mysaves = await apiJson('/api/sb/astraxo/mysaves/list'); });
    } else if (act === 'mysaves-save') {
      runTask('mysavesSave', async () => {
        await apiJson('/api/sb/astraxo/mysaves/save', {body: {name: state.drafts.saveName || 'Snapshot'}});
        state.drafts.saveName = '';
        state.mysaves = await apiJson('/api/sb/astraxo/mysaves/list');
        toast('Snapshot saved to My Saves.', 'ok');
      });
    } else if (act === 'mysaves-load') {
      const id = btn.getAttribute('data-id') || '';
      runTask('mysaves', async () => { await apiJson('/api/sb/astraxo/mysaves/load', {body: {id}}); toast('Loaded snapshot from My Saves.', 'ok'); });
    } else if (act === 'mysaves-rename') {
      const id = btn.getAttribute('data-id') || '';
      const cur = btn.getAttribute('data-name') || '';
      const next = window.prompt('Rename snapshot:', cur);
      if (!next || next === cur) return;
      runTask('mysaves', async () => {
        await apiJson('/api/sb/astraxo/mysaves/rename', {body: {id, name: next}});
        state.mysaves = await apiJson('/api/sb/astraxo/mysaves/list');
        toast('Snapshot renamed.', 'ok');
      });
    } else if (act === 'mysaves-delete') {
      const id = btn.getAttribute('data-id') || '';
      if (!window.confirm('Delete this saved snapshot from My Saves?')) return;
      runTask('mysaves', async () => {
        await apiJson('/api/sb/astraxo/mysaves/delete', {body: {id}});
        state.mysaves = await apiJson('/api/sb/astraxo/mysaves/list');
        toast('Snapshot deleted.', 'ok');
      });
    } else if (act === 'titles-search') {
      runTask('titles', async () => {
        const q = state.titleQuery.trim();
        state.titles = await apiJson('/api/sb/transfer/titles' + (q ? '?q=' + encodeURIComponent(q) : ''));
      });
    } else if (act === 'lib-reload') {
      runTask('lib', async () => { state.library = await apiJson('/api/sb/transfer/library'); });
    } else if (act === 'preflight-pick') {
      document.getElementById('transfer-save-zip')?.click();
    } else if (act === 'preflight-open-gt') {
      sendFileToGarlicTransfer(state.preflightFile);
    } else if (act === 'readiness-refresh') {
      runTask('readiness', async () => { state.readiness = await apiJson('/api/sb/transfer/readiness'); toast('Readiness updated.', 'ok'); });
    } else if (act === 'history-refresh') {
      runTask('history', async () => { state.history = await apiJson('/api/sb/transfer/history'); });
    } else if (act === 'errors-search') {
      runTask('errors', async () => {
        const q = state.errorQuery.trim();
        state.errorLookup = await apiJson('/api/sb/transfer/errors' + (q ? '?q=' + encodeURIComponent(q) : ''));
      });
    } else if (act === 'discover-ps5') {
      runTask('discover', async () => { state.discover = await apiJson('/api/sb/transfer/discover', {method: 'POST', body: {}}); });
    } else if (act === 'diag-export') {
      exportDiagnostics();
    } else if (act === 'prov-refresh') {
      runTask('provRefresh', async () => { state.providers = await apiJson('/api/sb/providers/status'); state.providersLastLoaded = Date.now(); });
    } else if (act === 'prov-probe-all') {
      runTask('provProbeAll', async () => {
        const res = await apiJson('/api/sb/providers/probe', {method: 'POST', body: {}});
        state.providers = res.status || res;
        toast('Provider health probes completed.', 'ok');
      });
    } else if (act === 'prov-probe') {
      const provider = btn.getAttribute('data-provider') || '';
      runTask('provProbe_' + provider, async () => {
        const res = await apiJson('/api/sb/providers/probe', {method: 'POST', body: {provider}});
        state.providers = res.status || res;
        toast(`${provider === 'velocity' ? 'Velocity' : 'GarlicSaves'} probe completed.`, 'ok');
      });
    } else if (act === 'prov-set-mode') {
      const mode = btn.getAttribute('data-mode') || 'auto';
      runTask('provMode', async () => {
        const res = await apiJson('/api/sb/providers/settings', {method: 'POST', body: {mode}});
        state.providers = res.status || state.providers;
        toast(`Provider mode set to ${mode.replace(/_/g, ' ')}.`, 'ok');
      });
    } else if (act === 'prov-process-queue') {
      runTask('provQueue', async () => {
        const res = await apiJson('/api/sb/providers/queue/process', {method: 'POST', body: {}});
        state.providers = res.status || state.providers;
        toast(`Dispatched ${(res.dispatched || []).length} queued job(s).`, 'ok');
      });
    } else if (act === 'prov-clear-cooldowns') {
      runTask('provClear', async () => {
        const res = await apiJson('/api/sb/providers/cooldowns/clear', {method: 'POST', body: {}});
        state.providers = res.status || res;
        toast('Provider cooldowns cleared.', 'ok');
      });
    } else if (act === 'prov-reset-metrics') {
      if (!window.confirm('Reset provider counters and failure/failover history?')) return;
      runTask('provReset', async () => {
        const res = await apiJson('/api/sb/providers/metrics/reset', {method: 'POST', body: {}});
        state.providers = res.status || res;
        toast('Provider metrics reset.', 'ok');
      });
    } else if (act === 'prov-cancel') {
      const jid = btn.getAttribute('data-job') || '';
      runTask('provCancel_' + jid, async () => {
        await apiJson('/api/sb/providers/jobs/' + encodeURIComponent(jid) + '/cancel', {method: 'POST', body: {}});
        state.providers = await apiJson('/api/sb/providers/status');
        toast('Cancellation sent.', 'ok');
      });
    } else if (act === 'prov-reconcile') {
      const jid = btn.getAttribute('data-job') || '';
      runTask('provReconcile_' + jid, async () => {
        await apiJson('/api/sb/providers/jobs/' + encodeURIComponent(jid) + '/reconcile', {method: 'POST', body: {}});
        state.providers = await apiJson('/api/sb/providers/status');
        toast('Job status reconciled.', 'ok');
      });
    } else if (act === 'prov-remove') {
      const jid = btn.getAttribute('data-job') || '';
      runTask('provRemove_' + jid, async () => {
        await apiJson('/api/sb/providers/queue/' + encodeURIComponent(jid), {method: 'DELETE'});
        state.providers = await apiJson('/api/sb/providers/status');
        toast('Removed job entry.', 'ok');
      });
    }
  });

  document.addEventListener('input', e => {
    const el = e.target;
    if (el.matches?.('[data-sb-draft]')) {
      state.drafts[el.getAttribute('data-sb-draft')] = el.value;
    } else if (el.matches?.('[data-sb-share-input]')) {
      state.shareInput = el.value;
    } else if (el.matches?.('[data-sb-body-input]')) {
      state.bodyInput = el.value;
    } else if (el.matches?.('[data-sb-filter]')) {
      const k = el.getAttribute('data-sb-filter');
      state[k] = el.value;
      refreshCurrent();
    }
  });

  document.addEventListener('change', e => {
    const el = e.target;
    if (el.matches?.('[data-sb-explore]')) {
      state.exploreSel[el.getAttribute('data-sb-explore')] = !!el.checked;
    } else if (el.matches?.('[data-sb-filter="libSort"]')) {
      state.libSort = el.value;
      refreshCurrent();
    } else if (el.matches?.('[data-sb-prov-select="primary"]')) {
      const primary = el.value;
      runTask('provPrimary', async () => {
        const res = await apiJson('/api/sb/providers/settings', {method: 'POST', body: {primary}});
        state.providers = res.status || state.providers;
        toast(`Preferred provider set to ${primary === 'velocity' ? 'Velocity' : 'GarlicSaves'}.`, 'ok');
      });
    } else if (el.matches?.('[data-sb-prov-toggle]')) {
      const key = el.getAttribute('data-sb-prov-toggle');
      const body = {};
      body[key] = !!el.checked;
      runTask('provToggle_' + key, async () => {
        const res = await apiJson('/api/sb/providers/settings', {method: 'POST', body});
        state.providers = res.status || state.providers;
      });
    }
  });

  document.addEventListener('dragover', e => {
    const dz = e.target.closest?.('#sb-zip-dropzone');
    if (dz) { e.preventDefault(); dz.classList.add('is-drag'); }
  });
  document.addEventListener('dragleave', e => {
    const dz = e.target.closest?.('#sb-zip-dropzone');
    if (dz) dz.classList.remove('is-drag');
  });
  document.addEventListener('drop', e => {
    const dz = e.target.closest?.('#sb-zip-dropzone');
    if (!dz) return;
    e.preventDefault();
    dz.classList.remove('is-drag');
    const file = e.dataTransfer?.files?.[0];
    if (file) preflightFile(file);
  });

  window.SaveBenchHub = Object.freeze({
    renderTools,
    renderTransfer,
    renderProviders,
    refreshProviders() { return loadProvidersBoot(true); },
    preflightFile,
    setCommunityRenderer(renderer) {
      const next = typeof renderer === 'function' ? renderer : null;
      if (toolRenderers.community === next) return;
      toolRenderers.community = next;
      refreshCurrent();
    },
    set3dRenderer(renderer) {
      const next = typeof renderer === 'function' ? renderer : null;
      if (toolRenderers.editors === next) return;
      toolRenderers.editors = next;
      refreshCurrent();
    },
    setToolsTab(tab) {
      if (toolsTabIds.has(tab)) {
        state.toolsTab = tab;
        refreshCurrent();
      }
    }
  });
})();
