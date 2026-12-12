// The GarlicSaves statistics panel that opens from
// the sidebar badge, like the GarlicTransfer-iOS dashboard
// (GarlicSavesStatsDashboard.swift). It only draws what garlic_status.cjs
// read from the public GET /api/v1/stats: no account, no personal data.
(function (root, build) {
  const api = build();
  if (typeof module === 'object' && module.exports) module.exports = api;
  if (root) root.GarlicStatsView = api;
})(typeof window !== 'undefined' ? window : null, function () {
  const SVG = 'http://www.w3.org/2000/svg';
  // GarlicSaves takes up to 500 jobs in its free queue: "Jobs waiting" shows
  // XX/500 and turns red only above it.
  const FREE_QUEUE_LIMIT = 500;
  // 24 × 24 outline icons (stroke only, so they follow the skin's colors).
  const ICONS = {
    queue: 'M4 7h16M4 12h16M4 17h10',
    workers: 'M7 7h10v10H7zM10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4',
    online: 'M3 12h4l3-7 4 14 3-7h4',
    running: 'M12 3a9 9 0 1 0 9 9M12 7v5l3 2M17 3h4v4',
    priority: 'M12 3l2.6 5.6 6.1.7-4.5 4.2 1.2 6L12 16.6 6.6 19.5l1.2-6L3.3 9.3l6.1-.7z',
    keys: 'M15 7a4 4 0 1 1-3.9 4.9L4 19v-3h2v-2h2l1.1-1.1A4 4 0 0 1 15 7zM16 10h.01',
    users: 'M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM3 20c0-3.3 2.7-6 6-6s6 2.7 6 6M16 5.3a3 3 0 0 1 0 5.4M18 14.5c1.8.9 3 2.8 3 5.5',
    day: 'M12 7v5l3 2M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z',
    week: 'M4 6h16v14H4zM4 10h16M9 3v4M15 3v4',
    speed: 'M13 3 4 14h7l-1 7 9-11h-7z',
    rate: 'M12 3l7 3v5c0 4.5-3 8.3-7 10-4-1.7-7-5.5-7-10V6zM9 12l2 2 4-4',
    total: 'M4 7c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zM4 7v10c0 1.7 3.6 3 8 3s8-1.3 8-3V7M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3',
  };

  // Function = Icon
  function icon(document, name) {
    const svg = document.createElementNS(SVG, 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('aria-hidden', 'true');
    svg.classList.add('gs-icon');
    const path = document.createElementNS(SVG, 'path');
    path.setAttribute('d', ICONS[name] || ICONS.total);
    svg.append(path);
    return svg;
  }

  // Function = Element
  function el(document, tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  // Function = Operation Label
  // GarlicSaves operation names, as the iOS dashboard names them.
  function operationLabel(name, t) {
    switch (name) {
      case 'ppr_derive': return t('Transfer keys (PPR)');
      case 'decrypt': return t('Decrypt');
      case 'encrypt': return t('Encrypt');
      case 'resign': return t('Resign');
      case 'convert': return t('Convert');
      case 'createsave': return t('Create a save');
      case 'reregion': return t('ReRegion');
      case 'save-swap': return t('Save swap');
      case 'quickcodes': return t('Quick Codes');
      default: return name;
    }
  }

  // Function = Level Text
  function levelText(status, t) {
    if (!status || status.error) return { level: 'unknown', text: t('Status unavailable') };
    if (status.level === 'down') return { level: 'down', text: t('No worker online') };
    if (status.level === 'busy') return { level: 'busy', text: t('Busy: jobs wait longer than usual') };
    return { level: 'ok', text: t('Running normally') };
  }

  // Function = Relative Time
  function relative(updated, now, language) {
    const seconds = Math.round((Date.parse(updated) - now) / 1000);
    if (!Number.isFinite(seconds)) return '';
    const format = new Intl.RelativeTimeFormat(language || undefined, { numeric: 'auto' });
    const size = Math.abs(seconds);
    if (size < 60) return format.format(seconds, 'second');
    if (size < 3600) return format.format(Math.round(seconds / 60), 'minute');
    if (size < 86400) return format.format(Math.round(seconds / 3600), 'hour');
    return format.format(Math.round(seconds / 86400), 'day');
  }

  // Function = Render
  // Draws `status` (from garlic_status.cjs, or { error }) in `container`.
  // `previous` keeps the last good values on screen when a refresh fails.
  // Plain English when no translator is given (tests, other ports).
  const plain = (source, ...values) => (Array.isArray(source)
    ? source.reduce((text, part, index) => text + part + (index < values.length ? values[index] : ''), '') : source);

  // `priority`: the Priority Queue membership (priority_queue.cjs) or null.
  function render(container, status, { t = plain, language = '', now = Date.now(), previous = null, loading = false, priority = null } = {}) {
    const document = container.ownerDocument;
    const shown = status && !status.error ? status : previous;
    const number = new Intl.NumberFormat(language || undefined);
    const decimal = new Intl.NumberFormat(language || undefined, { maximumFractionDigits: 1 });
    const value = (input, format = number) => (input === null || input === undefined ? '—' : format.format(input));
    // "97.6%" from the server, written the way the interface language writes it.
    const percent = new Intl.NumberFormat(language || undefined, { style: 'percent', maximumFractionDigits: 1 });
    const rateText = input => (input ? percent.format(Number.parseFloat(input) / 100) : '');
    const nodes = [];

    const head = el(document, 'div', 'gs-head');
    const state = levelText(status && !status.error ? status : null, t);
    const pill = el(document, 'span', `gs-pill gs-${state.level}`);
    pill.append(el(document, 'span', 'gs-dot'), el(document, 'span', '', state.text));
    head.append(pill);
    if (shown?.updated) {
      head.append(el(document, 'span', 'gs-updated', t`Updated ${relative(shown.updated, now, language)}`));
    }
    nodes.push(head);

    if (!shown) {
      nodes.push(el(document, 'p', 'gs-empty', loading ? t('Loading statistics…') : t('Statistics unavailable. Check your connection, then refresh.')));
      container.replaceChildren(...nodes);
      return;
    }
    if (status?.error) {
      nodes.push(el(document, 'p', 'gs-warning', t('Could not refresh the statistics. The last values are shown.')));
    }

    const details = shown.details || {};
    const totals = details.totals || {};
    // Priority Queue members see their queue; everyone else sees the free
    // queue against its 500-job limit. When the priority ends, the free
    // queue comes back (and the other way round when it is bought).
    const priorityActive = priority?.state === 'active';
    const freeWaiting = shown.freeQueued ?? shown.queued;
    const closed = shown.freeQueueClosed === true;
    const overLimit = freeWaiting > FREE_QUEUE_LIMIT;
    const caption = el(document, 'div', 'gs-queue-head');
    caption.append(el(document, 'h3', 'gs-queue-title', priorityActive ? t('Your Priority Queue') : t('Free queue')));
    if (priorityActive) {
      const until = priority.expiresAt ? new Date(priority.expiresAt) : null;
      const note = until && Number.isFinite(until.getTime())
        ? t`Active until ${until.toLocaleDateString(language || undefined, { day: 'numeric', month: 'long', year: 'numeric' })}`
        : t('Active');
      caption.append(el(document, 'span', 'gs-queue-badge gs-queue-priority', note));
    } else if (closed) {
      caption.append(el(document, 'span', 'gs-queue-badge gs-queue-closed', t('Closed for now')));
    }
    nodes.push(caption);
    const hero = el(document, 'div', 'gs-hero');
    const heroTiles = priorityActive
      ? [
        ['priority', t('Priority jobs waiting'), shown.priorityQueued ?? null, ''],
        ['running', t('Priority jobs running'), shown.priorityRunning ?? null, ''],
      ]
      : [
        ['queue', t('Jobs waiting'), freeWaiting, overLimit || closed ? 'gs-over' : ''],
        ['running', t('Jobs running'), shown.freeRunning ?? null, ''],
      ];
    heroTiles.push(
      ['workers', t('Workers online'), shown.workersOnline, shown.workersOnline ? '' : 'gs-bad'],
      ['online', t('Users online now'), shown.onlineNow, ''],
    );
    for (const [name, label, amount, tone] of heroTiles) {
      // A figure the server does not send is left out (older GarlicSaves).
      if (name !== 'queue' && name !== 'workers' && (amount === null || amount === undefined)) continue;
      const tile = el(document, 'div', `gs-tile gs-tile-hero gs-hero-${name} ${tone}`.trim());
      const shownValue = name === 'queue' && amount !== null && amount !== undefined
        ? `${value(amount)}/${number.format(FREE_QUEUE_LIMIT)}` : value(amount);
      tile.append(icon(document, name), el(document, 'strong', 'gs-value', shownValue), el(document, 'span', 'gs-label', label));
      if (name === 'queue') {
        tile.dataset.limit = String(FREE_QUEUE_LIMIT);
        tile.title = t`The free queue takes up to ${number.format(FREE_QUEUE_LIMIT)} waiting jobs.`;
        if (overLimit) tile.append(el(document, 'span', 'gs-limit', t('Over the free queue limit')));
        else if (closed) tile.append(el(document, 'span', 'gs-limit', t('GarlicSaves closed the free queue for now')));
      }
      hero.append(tile);
    }
    nodes.push(hero);
    if (shown.workersOnline) {
      const perWorker = shown.queued / shown.workersOnline;
      nodes.push(el(document, 'p', 'gs-load', t`About ${decimal.format(perWorker)} job(s) waiting per worker.`));
    }

    const grid = el(document, 'div', 'gs-grid');
    for (const [name, label, amount, format] of [
      ['queue', t('Jobs waiting in all queues'), shown.queued, number],
      ['speed', t('Saves per minute'), totals.perMinute, decimal],
      ['keys', t('Transfer key requests per minute'), totals.keysPerMinute, decimal],
      ['speed', t('Save requests per minute'), totals.savesPerMinute, decimal],
      ['rate', t('Success rate'), rateText(totals.rate) || null, null],
      ['total', t('Total jobs'), totals.total, number],
      ['week', t('Jobs in the last 7 days'), details.weeklyJobs, number],
      ['users', t('Total users'), details.totalUsers, number],
      ['users', t('Weekly active users'), details.weeklyActive, number],
      ['day', t('New users per day'), details.usersPerDay, decimal],
    ]) {
      const tile = el(document, 'div', 'gs-tile');
      const shownValue = format ? value(amount, format) : (amount || '—');
      tile.append(icon(document, name), el(document, 'strong', 'gs-value', shownValue), el(document, 'span', 'gs-label', label));
      grid.append(tile);
    }
    nodes.push(grid);

    if (totals.total) {
      const done = totals.done ?? 0, failed = totals.failed ?? 0;
      const box = el(document, 'section', 'gs-section');
      box.append(el(document, 'h3', '', t('All jobs')));
      const bar = el(document, 'div', 'gs-split');
      bar.setAttribute('role', 'img');
      bar.setAttribute('aria-label', t`Completed ${number.format(done)}, failed ${number.format(failed)}`);
      const ok = el(document, 'span', 'gs-split-ok'), bad = el(document, 'span', 'gs-split-bad');
      ok.style.setProperty('--share', `${(done / totals.total) * 100}%`);
      bad.style.setProperty('--share', `${(failed / totals.total) * 100}%`);
      bar.append(ok, bad);
      const legend = el(document, 'div', 'gs-legend');
      legend.append(el(document, 'span', 'gs-legend-ok', t`Completed ${number.format(done)}`),
        el(document, 'span', 'gs-legend-bad', t`Failed ${number.format(failed)}`));
      box.append(bar, legend);
      nodes.push(box);
    }

    const operations = details.operations || [];
    if (operations.length) {
      const box = el(document, 'section', 'gs-section');
      box.append(el(document, 'h3', '', t('Jobs by operation')));
      const largest = Math.max(1, ...operations.map(item => item.total));
      const list = el(document, 'ol', 'gs-ops');
      for (const item of operations) {
        const row = el(document, 'li', 'gs-op');
        const top = el(document, 'div', 'gs-op-top');
        top.append(el(document, 'span', 'gs-op-name', operationLabel(item.operation, t)), el(document, 'strong', 'gs-op-total', number.format(item.total)));
        const track = el(document, 'div', 'gs-op-track');
        const fill = el(document, 'span', 'gs-op-fill');
        fill.style.setProperty('--share', `${(item.total / largest) * 100}%`);
        track.append(fill);
        const foot = el(document, 'div', 'gs-op-foot');
        foot.append(el(document, 'span', '', t`Completed ${number.format(item.done)} · failed ${number.format(item.failed)}`),
          el(document, 'span', 'gs-op-rate', rateText(item.rate)));
        row.append(top, track, foot);
        list.append(row);
      }
      box.append(list);
      nodes.push(box);
    }
    container.replaceChildren(...nodes);
  }

  return { render, operationLabel, levelText, relative, FREE_QUEUE_LIMIT };
});
