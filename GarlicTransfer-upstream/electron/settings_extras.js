// Settings → Support the project, Settings → GarlicSaves Priority Queue and
// Console → Clear remembered pairings. Loaded after renderer.js (uiText,
// refreshLocatorPairing).
(function (root) {
  const document = root.document;
  const api = root.saveTransfer;
  const t = root.GarlicI18n?.t || ((source, ...values) => (typeof source === 'string' ? source
    : source.reduce((text, part, index) => text + part + (index < values.length ? values[index] : ''), '')));

  // Function = Support Card
  async function renderSupport() {
    const list = document.getElementById('supportLinks');
    const note = document.getElementById('supportStatus');
    if (!list || typeof api?.supportLinks !== 'function') return false;
    const links = await api.supportLinks();
    list.replaceChildren(...links.map(link => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'support-link';
      button.dataset.supportId = link.id;
      const label = document.createElement('strong');
      label.textContent = t(link.label);
      const detail = document.createElement('small');
      detail.textContent = link.id === 'repository' ? link.detail : t(link.detail);
      button.append(label, detail);
      button.addEventListener('click', async () => {
        button.disabled = true;
        if (note) note.textContent = '';
        try { await api.openSupport(link.id); }
        catch (error) { if (note) note.textContent = t`Could not open the link: ${error.message}`; }
        finally { button.disabled = false; }
      });
      return button;
    }));
    return true;
  }

  // Function = Priority Queue Card
  // The status is read when Settings opens (at most once a minute) and after
  // each GarlicSaves window closes.
  function wirePriority() {
    const card = document.getElementById('priorityCard');
    if (!card || typeof api?.priorityStatus !== 'function' || !root.GarlicPriorityView) return null;
    // The GarlicSaves statistics panel follows each status it reads
    // (garlic_status_ui.js: free queue, or the member's Priority Queue).
    const control = root.GarlicPriorityView.wire(card, api, {
      t, onStatus: status => document.dispatchEvent(new root.CustomEvent('garlic-priority', { detail: status || null })),
    });
    if (!control) return null;
    const page = document.getElementById('settingsPage');
    let last = 0;
    const maybe = () => {
      if (page?.hidden || Date.now() - last < 60000) return;
      last = Date.now();
      void control.refresh();
    };
    if (page && root.MutationObserver) new root.MutationObserver(maybe).observe(page, { attributes: true, attributeFilter: ['hidden'] });
    maybe();
    return control;
  }

  // Function = Clear Remembered Pairings
  function wireClearPairings() {
    const button = document.getElementById('clearPairingsBtn');
    const note = document.getElementById('clearPairingsStatus');
    if (!button || typeof api?.clearPairings !== 'function') return false;
    button.addEventListener('click', async () => {
      const question = t('Clear every remembered PS5 pairing? Each PS5 must be paired again before its next transfer.');
      if (!await api.confirm(question)) return;
      button.disabled = true;
      try {
        const { cleared } = await api.clearPairings();
        if (note) note.textContent = t`Remembered pairings cleared: ${cleared} PS5.`;
        if (typeof root.refreshLocatorPairing === 'function') await root.refreshLocatorPairing();
      } catch (error) {
        if (note) note.textContent = t`Could not clear the remembered pairings: ${error.message}`;
      } finally {
        button.disabled = false;
      }
    });
    return true;
  }

  function start() {
    renderSupport().catch(() => {});
    wirePriority();
    wireClearPairings();
  }

  root.GarlicSettingsExtras = { renderSupport, wirePriority, wireClearPairings };
  if (typeof module === 'object' && module.exports) module.exports = root.GarlicSettingsExtras;
  if (document?.readyState === 'loading') document.addEventListener('DOMContentLoaded', start, { once: true });
  else if (document) start();
})(typeof window !== 'undefined' ? window : globalThis);
