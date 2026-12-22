// Same-origin adapter between the React shell and the unchanged Save Garage document.
// The shell may ask for an existing route; Save Garage remains the sole owner of this document's DOM and app state.
(() => {
  'use strict';

  const FLOW = new Set(['connect', 'signin', 'pair', 'download', 'edit', 'send']);
  const SIDE = new Set(['queue', 'stats', 'transfer', 'tools', 'providers', 'velocity', 'usage', 'help', 'credits', 'discord']);
  const HASH = new Map([
    ['#queue', 'queue'], ['#stats', 'stats'], ['#transfer', 'transfer'], ['#tools', 'tools'],
    ['#providers', 'providers'], ['#velocity', 'velocity'], ['#usage', 'usage'],
    ['#doctor', 'tools'], ['#saves', 'tools'],
  ]);
  let pinnedRoute = null;
  let pending = false;

  function validView(view) {
    return FLOW.has(view) || SIDE.has(view) || view === 'dashboard';
  }

  function inferView() {
    if (pinnedRoute) return pinnedRoute;
    const hashView = HASH.get(location.hash);
    if (hashView) return hashView;
    const currentStep = document.querySelector('#route .step[aria-current="step"]');
    const stepView = currentStep?.dataset.view;
    return FLOW.has(stepView) ? stepView : 'connect';
  }

  function report(view = inferView()) {
    if (!validView(view)) return;
    window.parent.postMessage({type: 'savebench:route', view, hash: location.hash}, location.origin);
  }

  function reportSoon() {
    if (pending) return;
    pending = true;
    requestAnimationFrame(() => {
      pending = false;
      report();
    });
  }

  function navigate(view) {
    if (!validView(view)) return;
    if (view === 'dashboard') view = 'connect';
    pinnedRoute = SIDE.has(view) ? view : null;
    report(view);

    // This is the same delegated action the existing masthead and workflow buttons use. It preserves its
    // state transitions, backup checks, focus handling, and Save Garage route guards.
    const main = document.getElementById('main');
    if (!main) return;
    const action = document.createElement('button');
    action.type = 'button';
    action.hidden = true;
    action.dataset.act = 'go';
    action.dataset.view = view;
    main.append(action);
    action.click();
    action.remove();
    reportSoon();
  }

  window.addEventListener('message', event => {
    if (event.source !== window.parent || event.origin !== location.origin) return;
    const message = event.data;
    if (!message || typeof message !== 'object' || message.type !== 'savebench:navigate' || typeof message.view !== 'string') return;
    navigate(message.view);
  });

  // Keep shell selection aligned when a feature's own controls navigate between Save Garage workspaces.
  document.addEventListener('click', event => {
    const action = event.target?.closest?.('[data-act="go"][data-view]');
    const view = action?.dataset.view;
    if (view === 'back') {
      pinnedRoute = null;
      reportSoon();
      return;
    }
    if (!view || !validView(view)) return;
    pinnedRoute = SIDE.has(view) ? view : null;
    report(view === 'dashboard' ? 'connect' : view);
  }, true);

  window.addEventListener('hashchange', () => {
    pinnedRoute = HASH.get(location.hash) || null;
    reportSoon();
  });

  const main = document.getElementById('main');
  const route = document.getElementById('route');
  const observer = new MutationObserver(reportSoon);
  for (const element of [main, route]) {
    if (element) observer.observe(element, {subtree: true, childList: true, attributes: true, attributeFilter: ['aria-current']});
  }
  reportSoon();
})();
