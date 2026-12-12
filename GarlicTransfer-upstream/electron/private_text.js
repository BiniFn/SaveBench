// Personal details inside free text: hidden in bug reports.
//
// Privacy mode used to blur whole areas (the activity log, every status line),
// which hid what the app was doing. It now blurs only what identifies the
// player: file paths (they hold the Windows user name), network addresses,
// console IDs, PSN account IDs, e-mail addresses and the account and console
// names the app has seen.
(function (root, build) {
  const api = build();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.GarlicPrivateText = api;
})(typeof window === 'object' ? window : globalThis, function build() {
  const PARTS = [
    /[A-Za-z]:[\\/][^\s"'<>|]*/.source, // C:\Users\name\…
    /\\\\[^\s"'<>|]+/.source, // \\server\share\…
    /(?<![\w.:/~-])(?:~|\/)(?:[\w.~ -]*[\w~-])?(?:\/[^\s"'<>|/]+)+\/?/.source, // /home/name/…, ~/…
    /\b(?:\d{1,3}\.){3}\d{1,3}(?::\d{1,5})?\b/.source, // 192.168.1.20:9022
    /\b[0-9a-f]{1,4}(?::[0-9a-f]{1,4})*::(?:[0-9a-f]{1,4}(?::[0-9a-f]{1,4})*)?\b/.source, // fe80::1
    /[\w.+-]+@[\w-]+(?:\.[\w-]+)+/.source, // e-mail
    /\b(?=[0-9A-Fa-f]*\d)(?:[0-9A-Fa-f]{16}|[0-9A-Fa-f]{12})\b/.source, // account ID, console ID
  ];
  // Names the app knows (PSN account names, console names, the name shown on
  // the PS5), added by the interface as they appear.
  const names = new Set();
  let source = `(?:${PARTS.join('|')})`;
  const escape = value => value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  function rebuild() {
    const known = [...names].sort((a, b) => b.length - a.length).map(name => `(?<![\\p{L}\\p{N}_])${escape(name)}(?![\\p{L}\\p{N}_])`);
    source = `(?:${[...PARTS, ...known].join('|')})`;
  }
  // Short or common words would blur ordinary text: they are left out.
  const COMMON = new Set(['ps5', 'ps4', 'user', 'console', 'garlictransfer', 'localfolder', 'playstation']);
  function addNames(list = []) {
    let changed = false;
    for (const value of list) {
      const name = String(value ?? '').trim();
      if (name.length < 3 || COMMON.has(name.toLowerCase()) || names.has(name)) continue;
      names.add(name);
      changed = true;
    }
    if (changed) rebuild();
    return changed;
  }

  // Function = Private Pieces
  // Splits a text into [{ text, private }] pieces, in order.
  function split(value) {
    const text = String(value ?? '');
    const pattern = new RegExp(source, 'giu');
    const pieces = [];
    let last = 0;
    for (const match of text.matchAll(pattern)) {
      if (!match[0]) continue;
      if (match.index > last) pieces.push({ text: text.slice(last, match.index), private: false });
      pieces.push({ text: match[0], private: true });
      last = match.index + match[0].length;
    }
    if (last < text.length) pieces.push({ text: text.slice(last), private: false });
    return pieces;
  }

  // Function = Has Private Details
  function contains(value) {
    return new RegExp(source, 'iu').test(String(value ?? ''));
  }

  // Function = Redact
  // The text with every personal detail replaced, for "Copy" in Privacy mode.
  function redact(value, mask = '[hidden]') {
    return String(value ?? '').replace(new RegExp(source, 'giu'), mask);
  }

  // Function = Fill Element
  // Writes a text into an element, each personal detail in its own span that
  // Privacy mode blurs (youtube_mode.css: [data-youtube-private]).
  function fill(element, value) {
    const document = element.ownerDocument;
    const nodes = split(value).map(piece => {
      if (!piece.private) return document.createTextNode(piece.text);
      const span = document.createElement('span');
      span.dataset.youtubePrivate = '';
      span.textContent = piece.text;
      return span;
    });
    element.replaceChildren(...nodes);
  }

  return { split, contains, redact, fill, addNames };
});
