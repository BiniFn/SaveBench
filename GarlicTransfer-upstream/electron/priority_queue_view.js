// The GarlicSaves Priority Queue card in Settings: whether this account has
// priority, its plan, how many days are left, when it ends or renews, and the
// buttons that open the GarlicSaves pages in a window of the app (get or renew
// priority, manage or cancel it on the account page). Same information as the
// supporter card of the GarlicTransfer-iOS port (SupporterMembershipCard.swift).
(function (root, build) {
  const api = build();
  if (typeof module === 'object' && module.exports) module.exports = api;
  if (root) root.GarlicPriorityView = api;
})(typeof window !== 'undefined' ? window : null, function () {
  const plain = (source, ...values) => (typeof source === 'string' ? source
    : source.reduce((text, part, index) => text + part + (index < values.length ? values[index] : ''), ''));

  // Function = Element
  function el(document, tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  // Function = Date Text
  function dateText(value, language) {
    const date = new Date(value);
    if (!Number.isFinite(date.getTime())) return '';
    try { return new Intl.DateTimeFormat(language || undefined, { year: 'numeric', month: 'short', day: 'numeric', timeZone: 'UTC' }).format(date); }
    catch { return date.toISOString().slice(0, 10); }
  }

  // Function = Row
  function row(document, label, value, className) {
    const item = el(document, 'div', `priority-row${className ? ` ${className}` : ''}`);
    item.append(el(document, 'span', 'priority-row-label', label), el(document, 'strong', 'priority-row-value', value));
    return item;
  }

  // Function = Benefits
  function benefits(document, t, muted) {
    const list = el(document, 'ul', `priority-benefits${muted ? ' muted' : ''}`);
    for (const text of [t('Your jobs start before the free queue'), t('Faster decrypt, encrypt and resign'), t('Service capacity and limits may vary.')]) {
      list.append(el(document, 'li', '', text));
    }
    return list;
  }

  // Function = Offer
  // The two GarlicSaves plans, as the priority page shows them.
  function offer(document, t) {
    const plans = el(document, 'div', 'priority-plans');
    const plan = (name, price, detail) => {
      const box = el(document, 'div', 'priority-plan');
      box.append(el(document, 'span', 'priority-plan-name', name), el(document, 'strong', 'priority-plan-price', price), el(document, 'small', '', detail));
      return box;
    };
    plans.append(
      plan(t('One-time'), t('$5 for 31 days'), t('Up to 12 months at once, no automatic renewal')),
      plan(t('Monthly'), t('$5 per month'), t('Renews automatically, cancel anytime')),
    );
    return plans;
  }

  // Function = Renewal Note
  function renewalNote(t, info) {
    if (info.state === 'expired') return t('Priority has ended. Renew it on GarlicSaves to get priority again.');
    if (info.plan === 'oneTime') return t('This plan does not renew. Renew it before the end date to keep priority.');
    if (info.autoRenew === true) return t('Your plan renews automatically. Manage or cancel opens your GarlicSaves account, where you can cancel it; priority stays until the end date.');
    if (info.autoRenew === false) return t('Automatic renewal is off. Priority stays until the end date.');
    return t('GarlicSaves did not say whether the plan renews. Check it in your GarlicSaves account.');
  }

  // Function = Error Text
  // Messages of priority_queue.cjs, translated.
  function errorText(t, error) {
    const text = String(error || '');
    const http = text.match(/^GarlicSaves account status is not available \(HTTP (\d{3})\)\.$/);
    if (http) return t`GarlicSaves account status is not available (HTTP ${http[1]}).`;
    if (text === 'GarlicSaves sent account details this app does not understand.') return t('GarlicSaves sent account details this app does not understand.');
    if (text === 'GarlicSaves did not answer in time.') return t('GarlicSaves did not answer in time.');
    return text || t('GarlicSaves did not answer. Try again in a moment.');
  }

  // Function = Render
  // status: { state: 'loading' | 'unauthorized' | 'rejected' | 'unavailable' | 'ok', ... }
  function render(card, status, options = {}) {
    const document = card.ownerDocument;
    const t = options.t || plain;
    const language = options.language || document.documentElement.lang || undefined;
    const body = card.querySelector('#priorityBody');
    const get = card.querySelector('#priorityGetBtn');
    const manage = card.querySelector('#priorityManageBtn');
    const info = status?.state === 'ok' ? status.membership || { state: 'none' } : null;
    const state = info ? info.state : status?.state || 'loading';
    card.dataset.priority = state;
    const badge = (text, kind) => el(document, 'p', `priority-badge priority-badge-${kind}`, text);
    const parts = [];
    if (state === 'loading') parts.push(badge(t('Checking your GarlicSaves account…'), 'muted'));
    else if (state === 'unauthorized') {
      parts.push(badge(t('Not signed in'), 'muted'),
        el(document, 'p', 'card-hint', t('Authorize this installation in Oracle to see your priority status here. You can still get priority on GarlicSaves.')),
        offer(document, t), benefits(document, t, true));
    } else if (state === 'rejected') {
      parts.push(badge(t('Key refused'), 'warn'),
        el(document, 'p', 'card-hint', t('GarlicSaves refused this installation\'s key. Authorize this installation again in Oracle.')));
    } else if (state === 'unavailable') {
      parts.push(badge(t('Status unavailable'), 'warn'), el(document, 'p', 'card-hint', errorText(t, status.error)));
    } else if (state === 'none') {
      parts.push(badge(t('Not taken'), 'muted'),
        el(document, 'p', 'card-hint', t('This account has no priority. Jobs wait in the free queue.')),
        offer(document, t), benefits(document, t, true));
    } else {
      const active = state === 'active';
      parts.push(badge(active ? t('Priority active') : t('Priority expired'), active ? 'ok' : 'warn'));
      const plan = info.plan === 'monthly' ? t('Monthly plan') : info.plan === 'oneTime' ? t('One-time plan') : t('Priority plan');
      const summary = el(document, 'div', 'priority-summary');
      if (info.daysLeft !== null && info.daysLeft !== undefined) {
        const days = el(document, 'div', 'priority-days');
        days.append(el(document, 'strong', '', String(info.daysLeft)),
          el(document, 'span', '', active ? (info.daysLeft === 1 ? t('day left') : t('days left')) : t('Access has ended')));
        summary.append(days);
      }
      const rows = el(document, 'div', 'priority-rows');
      rows.append(row(document, t('Plan'), plan));
      if (status.username) {
        const account = row(document, t('Account'), status.username);
        account.querySelector('.priority-row-value').dataset.youtubePrivate = '';
        rows.append(account);
      }
      if (info.expiresAt) rows.append(row(document, active ? t('Ends on') : t('Ended on'), dateText(info.expiresAt, language)));
      if (info.plan !== 'oneTime' && (info.plan === 'monthly' || info.autoRenew !== null)) {
        const value = info.autoRenew === true ? t('On') : info.autoRenew === false ? t('Off') : t('Not verified');
        rows.append(row(document, t('Automatic renewal'), value, info.autoRenew === true ? 'on' : ''));
      }
      if (active && info.nextRenewal) rows.append(row(document, t('Next renewal'), dateText(info.nextRenewal, language)));
      summary.append(rows);
      parts.push(summary, el(document, 'p', 'priority-note', renewalNote(t, info)), benefits(document, t, !active));
    }
    if (status?.checked) parts.push(el(document, 'p', 'priority-checked', t`Checked at ${dateText(status.checked, language)} ${new Date(status.checked).toLocaleTimeString(language || undefined, { hour: '2-digit', minute: '2-digit' })}`));
    body.replaceChildren(...parts);
    if (get) {
      const renew = state === 'expired' || (state === 'active' && (info.plan === 'oneTime' || info.autoRenew === false));
      get.textContent = renew ? t('Renew priority') : t('Get priority');
      get.hidden = state === 'active' && !renew;
    }
    if (manage) manage.hidden = !['active', 'expired', 'rejected', 'unavailable'].includes(state);
    return state;
  }

  // Function = Wire
  // api: { priorityStatus(), priorityOpen(kind) }. The open promise ends when
  // the GarlicSaves window closes; the card then reads the status again.
  function wire(card, api, options = {}) {
    if (!card || !api || card.dataset.wired) return null;
    card.dataset.wired = '1';
    const t = options.t || plain;
    const note = card.querySelector('#priorityStatus');
    const buttons = ['#priorityGetBtn', '#priorityManageBtn', '#priorityRefreshBtn'].map(selector => card.querySelector(selector));
    let reading = null;
    async function refresh() {
      if (reading) return reading;
      buttons[2] && (buttons[2].disabled = true);
      reading = (async () => {
        try {
          let status;
          try { status = await api.priorityStatus(); } catch (error) { status = { state: 'unavailable', error: error.message }; }
          // The GarlicSaves statistics panel follows it (free queue or yours).
          try { options.onStatus?.(status); } catch {}
          return render(card, status, options);
        } finally { reading = null; if (buttons[2]) buttons[2].disabled = false; }
      })();
      return reading;
    }
    async function open(kind) {
      if (note) note.textContent = t('GarlicSaves is open in a window. Close it when you are done to update the status here.');
      try {
        await api.priorityOpen(kind);
        if (note) note.textContent = '';
      } catch (error) {
        if (note) note.textContent = t`Could not open GarlicSaves: ${error.message}`;
      }
      await refresh();
    }
    buttons[0]?.addEventListener('click', () => open('get'));
    buttons[1]?.addEventListener('click', () => open('manage'));
    buttons[2]?.addEventListener('click', () => refresh());
    render(card, { state: 'loading' }, options);
    return { refresh, open };
  }

  return { render, wire, dateText };
});
