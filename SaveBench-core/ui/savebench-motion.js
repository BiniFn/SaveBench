'use strict';
(() => {
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  const content = document.querySelector('main#main');
  if (!content) return;
  document.documentElement.classList.add('sb-motion-ready');
  const progress = document.createElement('div');
  progress.className = 'sb-scroll-progress';
  progress.setAttribute('aria-hidden', 'true');
  document.body.appendChild(progress);
  let armed = false, expiry, frame, animation;
  function arm() {
    if (reduced.matches) return;
    armed = true;
    clearTimeout(expiry);
    expiry = setTimeout(() => { armed = false; }, 700);
  }
  function enter() {
    if (!armed || frame) return;
    frame = requestAnimationFrame(() => {
      frame = 0;
      if (!armed) return;
      armed = false;
      clearTimeout(expiry);
      if (reduced.matches || !content.animate || animation) return;
      animation = content.animate([{opacity: .9}, {opacity: 1}], {duration: 150, easing: 'ease-out'});
      const active = animation;
      active.finished.catch(() => {}).finally(() => { if (animation === active) animation = null; });
    });
  }
  document.addEventListener('click', event => {
    if (event.target.closest?.('[data-sb-tab], [role="tab"], .mast-pill[data-act="go"], .steps .step')) arm();
  }, true);
  window.addEventListener('hashchange', arm);
  const observer = new MutationObserver(records => {
    if (!armed) return;
    if (records.some(record => record.target === content || Array.from(record.addedNodes)
      .some(node => node.nodeType === 1 && node.matches('[data-sb-view]')))) enter();
  });
  observer.observe(content, {childList: true, subtree: true});
  reduced.addEventListener?.('change', () => {
    if (reduced.matches) {
      armed = false;
      if (animation) animation.cancel();
    }
  });
})();
