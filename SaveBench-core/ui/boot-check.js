// Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
// The page's start check, loaded before every other script (index.html). Two parts:
// 1. Stand-ins for the few newer browser features the page's scripts use that Safari, and the macOS app's window
//    (WebKit), lack before 15.4 and 16 (macOS 11 and 12 without the Safari updates): Array and String .at(),
//    Object.hasOwn, AbortSignal.timeout and structuredClone. Each is added only where the browser has none.
// 2. A watchdog for the middle of the page. When app.js doesn't start (a script the browser can't read, a file that
//    didn't load) or the page stays empty, it shows a card with the reason, Open in browser (the Mac and Windows
//    apps) and Reload, instead of an empty window (1.56.0 Mac app, Discord, 10 Dec 2026: the middle was empty, no
//    Connect step).
// Written in old JavaScript (var, function, no arrows or ?.) on purpose: it has to run where the others can't.
(function () {
  'use strict';
  var W = window;

  // ------------------------------------------------------------ 1. stand-ins
  function define(obj, name, fn) {
    if (obj && typeof obj[name] !== 'function') {
      try { Object.defineProperty(obj, name, {value: fn, writable: true, configurable: true, enumerable: false}); } catch (e) { /* a frozen object */ }
    }
  }
  function at(i) {
    var n = this.length >>> 0, k = Math.trunc ? Math.trunc(Number(i) || 0) : (Number(i) || 0);
    if (k < 0) k += n;
    return k < 0 || k >= n ? undefined : this[k];
  }
  define(Array.prototype, 'at', at);
  define(String.prototype, 'at', function (i) { return at.call(String(this), i); });
  define(Object, 'hasOwn', function (o, k) { return Object.prototype.hasOwnProperty.call(Object(o), k); });
  if (typeof W.AbortController === 'function' && W.AbortSignal) {
    define(W.AbortSignal, 'timeout', function (ms) {
      var c = new W.AbortController();
      setTimeout(function () {
        var why;
        try { why = new DOMException('The operation timed out.', 'TimeoutError'); } catch (e) { why = undefined; }
        c.abort(why);
      }, ms);
      return c.signal;
    });
  }
  // structuredClone for what the page clones: plain objects and arrays of data (a car's trunk), plus Date, Map, Set,
  // typed arrays and loops back to an object already copied
  function clone(v, seen) {
    if (v === null || typeof v !== 'object') {
      if (typeof v === 'function' || typeof v === 'symbol') throw new TypeError('could not be cloned');
      return v;
    }
    if (seen.has(v)) return seen.get(v);
    var out, keys, i;
    if (v instanceof Date) out = new Date(v.getTime());
    else if (v instanceof RegExp) out = new RegExp(v.source, v.flags);
    else if (ArrayBuffer.isView(v)) out = new v.constructor(v);
    else if (v instanceof ArrayBuffer) out = v.slice(0);
    if (out) { seen.set(v, out); return out; }
    if (v instanceof Map) {
      out = new Map(); seen.set(v, out);
      v.forEach(function (val, key) { out.set(clone(key, seen), clone(val, seen)); });
      return out;
    }
    if (v instanceof Set) {
      out = new Set(); seen.set(v, out);
      v.forEach(function (val) { out.add(clone(val, seen)); });
      return out;
    }
    out = Array.isArray(v) ? new Array(v.length) : {};
    seen.set(v, out);
    keys = Object.keys(v);
    for (i = 0; i < keys.length; i++) out[keys[i]] = clone(v[keys[i]], seen);
    return out;
  }
  if (typeof W.structuredClone !== 'function') W.structuredClone = function (v) { return clone(v, new Map()); };

  // ------------------------------------------------------------ 2. the watchdog
  var START_GRACE = 1500, ERROR_WAIT = 5000, SLOW_WAIT = 20000;     // ms after the page's scripts have run
  var boot = W.SGBoot = {started: false, errors: [], shown: '', readyAt: 0, check: check, card: card, oldWebKit: oldWebKit};
  boot.start = function () { boot.started = true; };                // the first thing app.js does
  // app.js: a drawing of the page that failed (its poll catches these, so they never reach the error event)
  boot.problem = function (err, where) { note(err && err.message ? err.name + ': ' + err.message : String(err), where || 'app.js', 0); };

  function note(message, file, line) {
    if (boot.errors.length >= 8) return;
    boot.errors.push({message: String(message || 'unknown error').slice(0, 300), file: String(file || ''), line: line || 0});
  }
  W.addEventListener('error', function (e) {
    var t = e.target;
    if (t && t !== W && t.tagName === 'SCRIPT') { note('a file did not load', t.src || '', 0); return; }   // a <script> that failed to load
    if (t && t !== W) return;                                          // a picture or a font: not the page's start
    note(e.message || (e.error && e.error.message), e.filename, e.lineno);
  }, true);

  // whether this Safari / WebKit is one the page's scripts were too new for (no lookbehind: before 16.4)
  function oldWebKit() {
    try { new RegExp('(?<=a)b'); return false; } catch (e) { return true; }
  }
  // the macOS app's window: WKWebView with "SaveGarage/<version>" in its user agent; its sg-app://browser link opens
  // the page in the default browser, signed in (desktop/macos WebWindow.swift, AppDelegate.webWindowAction)
  function inMacApp() {
    var ua = W.navigator && W.navigator.userAgent || '';
    return /\bSaveGarage\//.test(ua) && /Macintosh/.test(ua) && !/Chrome|Edg\//.test(ua);
  }
  // the Windows app's window: WebView2 with "SaveGarage/<version>" at the end of its user agent (from 1.57.0); it
  // catches the same sg-app://browser link and opens the page in the default browser, signed in (desktop/windows
  // WebHost.cs, BrowserAsked)
  function inWinApp() {
    var ua = W.navigator && W.navigator.userAgent || '';
    return /\bSaveGarage\//.test(ua) && /Windows/.test(ua);
  }
  function mainEl() { return document.getElementById('main'); }
  // whether app.js has put something in the middle of the page (anything but <noscript> and this card)
  function hasContent(m) {
    for (var el = m && m.firstElementChild; el; el = el.nextElementSibling) {
      if (el.tagName !== 'NOSCRIPT' && !el.hasAttribute('data-boot-card')) return true;
    }
    return false;
  }
  function fileName(f) {
    var s = String(f || '').split('?')[0].split('#')[0];
    return s.slice(s.lastIndexOf('/') + 1);
  }
  // the reason shown: an error from app.js first, else the first one
  function reason() {
    var pick = null, i;
    for (i = 0; i < boot.errors.length; i++) if (fileName(boot.errors[i].file) === 'app.js') { pick = boot.errors[i]; break; }
    pick = pick || boot.errors[0];
    if (!pick) return '';
    var where = fileName(pick.file);
    return pick.message + (where ? ' (' + where + (pick.line ? ', line ' + pick.line : '') + ')' : '');
  }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text) e.textContent = text;
    return e;
  }
  // kind: 'not_started' (app.js never ran), 'error' (it stopped with an error), 'slow' (nothing shown yet, no error)
  function card(kind) {
    var m = mainEl();
    if (!m) return null;
    var old = m.querySelector('[data-boot-card]');
    if (old) old.parentNode.removeChild(old);
    var mac = inMacApp(), win = !mac && inWinApp(), why = reason(), c = el('section', 'panel boot-card');
    c.setAttribute('data-boot-card', kind);
    c.setAttribute('role', 'alert');
    c.appendChild(el('h2', '', kind === 'slow' ? 'SaveBench is taking longer than usual to start' : 'SaveBench’s page didn’t start'));
    c.appendChild(el('p', '', kind === 'slow'
      ? 'The page is open, but the editor hasn’t shown anything yet. Nothing on your PS5 or in your saves was changed.'
      : 'The window opened, but the editor stopped before it could show anything. Nothing on your PS5 or in your saves was changed.'));
    if (oldWebKit()) {
      c.appendChild(el('p', '', mac
        ? 'This Mac’s web engine (Safari) is older than SaveBench needs. Install the macOS and Safari updates in Software Update. Until then, make Chrome or Firefox your default browser and use Open in browser.'
        : 'This browser is older than SaveBench needs. Update it, or open SaveBench in Chrome, Firefox or Edge.'));
    }
    if (why) {
      var p = el('p', 'boot-why');
      p.appendChild(el('span', '', 'Reason:'));
      p.appendChild(document.createTextNode(' '));
      var code = el('code', '', why);
      code.setAttribute('data-no-i18n', '');
      p.appendChild(code);
      c.appendChild(p);
    }
    var row = el('div', 'boot-actions');
    if (mac || win) {
      var open = el('a', 'btn primary', 'Open in browser');
      open.href = 'sg-app://browser';
      row.appendChild(open);
    }
    var again = el('button', mac || win ? 'btn' : 'btn primary', 'Reload');
    again.type = 'button';
    again.addEventListener('click', function () { W.location.reload(); });
    row.appendChild(again);
    c.appendChild(row);
    c.appendChild(el('p', 'boot-hint', mac
      ? 'You can also choose View, then Open in Browser (Shift-Command-O). Keep this window open while you use it.'
      : win
        ? 'You can also right-click the SaveBench icon by the clock and choose Open in your browser. Keep this window open while you use it.'
        : 'If it stays like this, open SaveBench in another browser, such as Chrome, Firefox or Edge.'));
    m.appendChild(c);
    boot.shown = kind;
    return c;
  }

  // what the card should say now, or '' for no card; ms: time since the page's scripts ran
  function verdict(ms) {
    if (hasContent(mainEl())) return '';
    if (!boot.started) return ms >= START_GRACE ? 'not_started' : '';
    if (boot.errors.length) return ms >= ERROR_WAIT ? 'error' : '';
    return ms >= SLOW_WAIT ? 'slow' : '';
  }
  var timer = 0;
  function check(now) {
    var ms = (now === undefined ? Date.now() : now) - boot.readyAt;
    if (hasContent(mainEl())) {                     // app.js has drawn the page (which also replaces a card): done
      if (timer) { clearInterval(timer); timer = 0; }
      return '';
    }
    var kind = verdict(ms);
    if (kind && kind !== boot.shown) card(kind);   // a later, better reason (an error after "slow") replaces the card
    if (kind === 'not_started' && timer) { clearInterval(timer); timer = 0; }   // app.js won't run now: nothing more to watch
    return kind;
  }
  boot.verdict = verdict;
  function ready() {
    boot.readyAt = Date.now();                     // deferred scripts (app.js among them) have run by now
    timer = setInterval(check, 500);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ready); else ready();
})();
