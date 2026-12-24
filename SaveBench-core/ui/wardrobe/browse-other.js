// Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
// NPC clothes (1.65.0, npcclothesui; renamed from "Other Clothing Items" in 1.66.0 npcclothesname): a view inside Browse (lane D's private file, mounted and shown by
// browse.js) that lists EVERY garment in the 3D export's manifest, not just the per-character wardrobe split: the
// pieces other characters wear are here too. The catalogue is the page's own parsed manifest
// (host.models3d().manifest.items[who], built from the export's garments_by_item), so nothing new is fetched and the
// same 3D the wardrobe draws is reused: hovering or picking a tile previews that garment on the model through the
// shared viewer (item:preview), and a tile whose manifest file is missing shows a clean placeholder instead of a
// broken view. A friendly filter per manifest slot, a Lucia / Jason / Both character filter and the text search
// (ui/garmentsearch.js) narrow 6000+ pieces, drawn through a windowed grid so the list stays smooth.
//
// Trying one on, or pasting any item code with "Add any item", reuses the builder's item:try flow: it writes through
// the Outfit editor's existing allowUnwritten override (outfiteditor.py), as an 'unwritten_garment', honouring the
// engine's own gates (bad_state, not_compatible, not_shown on Xbox, hides_outfit). It works for a hash the catalogue
// does not even hold: the preview is then a placeholder, but the apply still goes through the same gated path. This
// file never writes to a save itself.
export const NAME = 'browse-other';
export const LANE = 'D';
// a manifest slot -> the friendly filter it falls under. Anything not named (head, lashes, eyes, teeth, brows, the
// body and body-hair slots, and any new slot) falls under 'other', so the mapping covers every slot value.
const SLOT_OF = Object.freeze({top: 'tops', bottom: 'bottoms', feet: 'shoes', outer: 'outerwear', hat: 'hats',
  full: 'full', neck: 'neck', gloves: 'gloves', mask: 'masks', watch: 'watches', bracelet: 'bracelets',
  accessory: 'accessories', hair: 'hair', beard: 'beards'});
export function filterOf(slot) { return SLOT_OF[String(slot || '')] || 'other'; }
// forcelocalscope-166: a garment that carries its own body skin or dresses the whole ped. These are a body/skin
// piece (the manifest's kind==='body', so item.body), body hair, legs-that-are-skin, or a "Full outfits" one-piece
// (slot 'full'). Forcing one resets the character's own face and torso (a full-ped garment overrides the rendered
// ped, and a body-skin drawable mismatches the custom body), so it stays behind the outfit's Experimental "allow
// pieces the game hasn't given" switch instead of forcing by default like ordinary clothing. Classified from the 3D
// manifest item (its body/kind flag and raw slot word, 'body upper'/'body_lower'/'body_hair' in any delimiter form).
export function skinOrFull(item) {
  if (!item) return false;
  const slot = String(item.slot || '');
  return item.body === true || slot === 'full' || /^body/i.test(slot);
}
// the filter chips, in order: [key, English label, sprite icon]
export const SLOT_FILTERS = Object.freeze([
  ['all', 'All', 'grid'], ['tops', 'Tops', 'shirt'], ['bottoms', 'Bottoms', 'pants'], ['shoes', 'Shoes', 'shoe'],
  ['outerwear', 'Outerwear', 'hanger'], ['hats', 'Hats', 'hat'], ['full', 'Full outfits', 'hanger'],
  ['neck', 'Neck', 'tag'], ['gloves', 'Gloves', 'tag'], ['masks', 'Masks', 'tag'], ['watches', 'Watches', 'gem'],
  ['bracelets', 'Bracelets', 'gem'], ['accessories', 'Accessories', 'gem'], ['hair', 'Hair', 'scissors'],
  ['beards', 'Beards', 'scissors'], ['other', 'Other', 'bag']]);
const CHARS = Object.freeze([['lucia', 'Lucia'], ['jason', 'Jason'], ['both', 'Both characters']]);
export const LIMIT_MSG = Object.freeze({
  bad_state: 'The game has no wearable state for this on your character.',
  not_compatible: 'Made for another character. A PS5 may drop it from a saved outfit.',
  not_shown: 'Your Xbox save never shows this one.',
  hides_outfit: 'This one can’t be written to your save.',
  garment_dropped: 'This one can’t be written to your save.',
  unverified_garment: 'Turn on Experimental options to write this one.',
  unowned_garment: 'Turn on Experimental options to write this one.',
  unwritten_garment: 'Turn on Experimental options to write this one.'});
export const HEX8 = /^[0-9a-f]{8}$/;
// npcpanelredesign-168: the same generous metric as the "Your wardrobe" grid (browse.js GRID), so the two tabs size
// their tiles the same: ~2-3 across depending on width, a square studio thumbnail over two lines of text.
const TILE_MIN = 112, TILE_GAP = 12, ROW_TEXT = 50, BUFFER = 2;     // grid metrics (a tile is square plus its text)
const escHtml = s => String(s ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const icon = (name, cls = '') => `<svg class="icon${cls ? ' ' + cls : ''}" aria-hidden="true"><use href="#i-${name}"/></svg>`;

// pure: build the catalogue for one character from a parsed manifest (host.models3d().manifest). Every garment the
// manifest holds for that character, body and face pieces included, each with its raw slot and whether a 3D file is
// there. Exported for the tests (they mock a tiny manifest).
// names is the optional shipped names index (npcNames(), item_id hex -> {name, cat}). npcnameflip-168: the curated
// human name from that index wins (nm), because a garment's own g.n is the raw model code (garment_s01_... ) for
// thousands of NPC pieces and reads worse than the shipped name; g.n is the fallback when the index has no entry, and
// the hash (id) is the last resort. The hash still shows as the small secondary line. Without an index (as the tests
// call it) the name falls back to g.n, then the hash, exactly as before.
export function catalogFrom(manifest, who, names) {
  const items = manifest && manifest.items && manifest.items[who] ? manifest.items[who] : {};
  const idx = names && typeof names === 'object' ? names : null;
  const out = [];
  for (const id of Object.keys(items)) {
    if (!HEX8.test(id)) continue;
    const g = items[id] || {};
    const gn = typeof g.n === 'string' && g.n ? g.n : '';
    const nm = idx && idx[id] && typeof idx[id].name === 'string' && idx[id].name ? idx[id].name : '';
    out.push({id, who, slot: String(g.slot || ''), filter: filterOf(g.slot), body: g.body === true,
      name: nm || gn || id, hasModel: !!(g.src && g.src.web)});
  }
  out.sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : a.id < b.id ? -1 : 1));
  return out;
}

// npcclothesnames-166: the shipped names index (ui/wardrobe/npc-names.json, item_id hex -> {name, cat}), so a tile
// shows a real item name instead of its 8-hex hash. Lazy-loaded once the first time an NPC-clothes view opens, parsed
// once and cached at module scope (both mounts, the new Wardrobe panel and the classic Outfit editor, share it) for
// O(1) lookup by id. Fetched relative to this module (the bundled offline asset the app and the demo both serve from
// ui/), never from the network. A failure just leaves the hashes showing.
let NAMES = null, namesPending = null;
export function npcNames() { return NAMES; }
export function loadNames() {
  if (NAMES) return Promise.resolve(NAMES);
  if (namesPending) return namesPending;
  if (typeof fetch === 'undefined' || typeof import.meta === 'undefined') { NAMES = {}; return Promise.resolve(NAMES); }
  let url;
  try { const base = new URL(import.meta.url); url = new URL('./npc-names.json' + base.search, base).href; }
  catch { NAMES = {}; return Promise.resolve(NAMES); }
  namesPending = fetch(url, {credentials: 'omit', referrerPolicy: 'no-referrer', cache: 'force-cache'})
    .then(r => (r && r.ok ? r.json() : {}))
    .then(j => { NAMES = j && typeof j === 'object' ? j : {}; namesPending = null; return NAMES; })
    .catch(() => { NAMES = {}; namesPending = null; return NAMES; });
  return namesPending;
}

export function create(ctx = {}) {
  const bus = ctx.bus, host = ctx.host || {};
  const esc = typeof ctx.esc === 'function' ? ctx.esc : escHtml;
  const tr = (s, ...a) => (typeof ctx.t === 'function' ? ctx.t(s, ...a) : String(s).replace(/\{(\d+)\}/g, (m, i) => a[i] ?? m));
  const emit = (n, d) => { try { return bus?.emit(n, d); } catch { return 0; } };
  const search = () => (typeof window !== 'undefined' ? window.SGSearch : globalThis.SGSearch) || null;
  // onescroll-168: scroller is the panel root (.wdx-oc) itself, so the chrome and the tile grid scroll as ONE region
  // with no nested scroll strip; gridBox wraps the windowed rows and carries the full-list height.
  let el = null, box = null, scroller = null, gridBox = null, spaceEl = null, offs = [], active = false;
  let cat = {lucia: null, jason: null}, filter = 'all', charFilter = null, q = '', list = [], lay = null, raf = 0, previewId = null;
  let addHash = '';
  // npcwearmerge-168: the NPC pieces the user has tapped on here, per character (a growing set). Reconciled against what
  // the builder actually has on, so a piece knocked off by a same-slot pick drops out of the set too.
  const picked = {lucia: new Set(), jason: new Set()};

  const curWho = () => (typeof host.who === 'function' ? host.who() : 'lucia');
  function manifest() { try { return typeof host.models3d === 'function' ? (host.models3d() || {}).manifest || null : null; } catch { return null; } }
  function catalogue(who) {
    if (cat[who]) return cat[who];
    const m = manifest();
    cat[who] = m ? catalogFrom(m, who, NAMES) : [];
    return cat[who];
  }
  function drawable(id, who) {
    try { const m = manifest(); if (m && m.items && m.items[who] && m.items[who][id] && m.items[who][id].src && m.items[who][id].src.web) return true; } catch { /* none */ }
    try { if (ctx.data && ctx.data.item && ctx.data.item(id, who)) return true; } catch { /* none */ }
    return false;
  }
  function thumb(id, who) { try { return (ctx.data && ctx.data.thumb && ctx.data.thumb(id, who)) || null; } catch { return null; } }

  // the pieces on view now: the character filter, the slot filter and the search, over the full catalogue
  function recompute() {
    const want = charFilter || curWho();
    let src = want === 'both' ? [...catalogue('lucia'), ...catalogue('jason')] : catalogue(want).slice();
    if (filter !== 'all') src = src.filter(e => e.filter === filter);
    const S = search(), compiled = q && S ? S.compile(q, {partial: true}) : null;
    if (compiled) {
      const label = f => (SLOT_FILTERS.find(([k]) => k === f) || [])[1] || '';
      src = src.filter(e => compiled.test([e.name, e.id, label(e.filter), tr(label(e.filter))]));
    }
    list = src;
  }
  function counts() {
    const want = charFilter || curWho();
    const src = want === 'both' ? [...catalogue('lucia'), ...catalogue('jason')] : catalogue(want);
    const by = {all: src.length};
    for (const e of src) by[e.filter] = (by[e.filter] || 0) + 1;
    return by;
  }

  // ---- the windowed grid: only the rows in view are in the DOM, so thousands of tiles stay smooth ----
  // onescroll-168: the grid's own width drives the column count (the scroller is now the whole panel, chrome included).
  function metrics() {
    const w = (gridBox && gridBox.clientWidth) || (scroller && scroller.clientWidth) || 320;
    const cols = Math.max(2, Math.floor((w + TILE_GAP) / (TILE_MIN + TILE_GAP)));
    const tileW = Math.floor((w - (cols - 1) * TILE_GAP) / cols);
    const rowH = tileW + ROW_TEXT + TILE_GAP;
    const rows = Math.ceil(list.length / cols);
    return {cols, tileW, rowH, rows, height: rows * rowH};
  }
  // npcthumbsheet-168: a sprite-sheet thumbnail (data.js thumbOf returns {sheet, x, y, w, h, sw, sh}) must be placed to
  // its single cell, exactly as browse.js's picHtml does, or background-size:cover showed the whole montage sheet in
  // every tile (Discord 1.68.0: "the images do not show correctly"). Needs the sheet's own pixel size (sw, sh); without
  // it the cell can't be placed, so the tile falls back to the clean placeholder below rather than a garbled sheet.
  function spriteStyle(th) {
    if (!(th.sw > 0 && th.sh > 0)) return '';
    const size = `background-size: ${th.sw * (100 / Math.max(1, th.w))}% ${th.sh * (100 / Math.max(1, th.h))}%;`;
    const pos = `background-position: ${th.sw > th.w ? (th.x / (th.sw - th.w)) * 100 : 0}% ${th.sh > th.h ? (th.y / (th.sh - th.h)) * 100 : 0}%;`;
    return size + pos;
  }
  function tileHtml(e) {
    const th = e.hasModel ? thumb(e.id, e.who) : null;
    const sprite = th && th.sheet ? spriteStyle(th) : '';
    const pic = th && th.url ? `<span class="wdx-oc-pic"><img src="${esc(th.url)}" alt="" loading="lazy" decoding="async" draggable="false" width="256" height="256"></span>`
      : sprite ? `<span class="wdx-oc-pic"><span class="wdx-oc-cell" style="background-image: url(&quot;${esc(th.sheet)}&quot;); ${sprite}"></span></span>`
        : `<span class="wdx-oc-pic wdx-is-ph">${icon(e.hasModel ? 'cube' : 'eyeoff', 'wdx-oc-ic')}</span>`;
    const no3d = e.hasModel ? '' : `<span class="wdx-oc-pill">${icon('eyeoff')}<span>No 3D</span></span>`;
    return `<button type="button" class="wdx-oc-tile${previewId === e.id ? ' wdx-is-preview' : ''}" role="gridcell" data-wdx-oc-try data-wdx-id="${esc(e.id)}" data-wdx-who="${esc(e.who)}" title="${esc(tr('Try on'))}: ${esc(e.name)}" data-no-i18n>
      <span class="wdx-oc-picwrap">${pic}<span class="wdx-oc-badges">${no3d}</span></span>
      <span class="wdx-oc-txt"><span class="wdx-oc-name" data-no-i18n>${esc(e.name)}</span><span class="wdx-oc-hash" data-no-i18n>${esc(e.id)}</span></span>
      <span class="wdx-oc-limit" data-wdx-oc-limit hidden></span>
    </button>`;
  }
  // onescroll-168: the grid is virtualised against the OUTER panel scroller (.wdx-oc), not a dedicated scroll box. The
  // window of visible rows is worked out from how far the grid's own top has passed the top of the panel's viewport
  // (live rects, so the chrome's height above the grid is accounted for automatically), and the panel's visible height.
  // So only the rows on screen are ever in the DOM even though the chrome and the grid share one smooth scroll.
  function paint() {
    if (!spaceEl || !scroller || typeof document === 'undefined') return;
    lay = metrics();
    spaceEl.style.blockSize = lay.height + 'px';
    const sTop = scroller.getBoundingClientRect().top, gTop = spaceEl.getBoundingClientRect().top;
    const above = Math.max(0, sTop - gTop), h = scroller.clientHeight || 600;
    const first = Math.max(0, Math.floor(above / lay.rowH) - BUFFER);
    const last = Math.min(lay.rows - 1, Math.ceil((above + h) / lay.rowH) + BUFFER);
    let html = '';
    for (let r = first; r <= last; r++) {
      html += `<div class="wdx-oc-row" role="row" style="transform: translateY(${r * lay.rowH}px); block-size: ${lay.rowH - TILE_GAP}px; --wdx-oc-cols: ${lay.cols};">`;
      for (let c = 0; c < lay.cols; c++) { const i = r * lay.cols + c; if (i < list.length) html += tileHtml(list[i]); }
      html += '</div>';
    }
    spaceEl.innerHTML = html;
    markWorn();
  }
  function schedule() { if (raf || typeof requestAnimationFrame === 'undefined') return; raf = requestAnimationFrame(() => { raf = 0; paint(); }); }
  // onescroll-168: on a category/character/search change, scroll the panel so the first results sit at the top of the
  // view (the category cards stay just above), instead of leaving the user stranded deep in the old, longer list.
  function toResults() {
    if (!scroller || !spaceEl) return;
    const gTopContent = spaceEl.getBoundingClientRect().top - scroller.getBoundingClientRect().top + scroller.scrollTop;
    scroller.scrollTop = Math.max(0, gTopContent - 8);
  }
  function draw() {
    if (!box) return;
    drawFilters();
    recompute();
    const empty = box.querySelector('[data-wdx-oc-empty]'), loading = box.querySelector('[data-wdx-oc-loading]');
    const ready = !!manifest();
    if (loading) loading.hidden = ready;
    if (empty) empty.hidden = !(ready && !list.length);
    syncWear();
    paint();
  }
  function drawFilters() {
    const by = counts(), fbar = box.querySelector('[data-wdx-oc-filters]');
    if (fbar) fbar.innerHTML = SLOT_FILTERS.filter(([k]) => k === 'all' || by[k]).map(([k, label, ic]) =>
      `<button type="button" class="wdx-oc-chip${filter === k ? ' wdx-is-on' : ''}" data-wdx-oc-filter="${k}" aria-pressed="${filter === k}">${icon(ic)}<span>${esc(tr(label))}</span><span class="wdx-oc-n" data-no-i18n>${by[k] || 0}</span></button>`).join('');
    const cbar = box.querySelector('[data-wdx-oc-chars]'), want = charFilter || curWho();
    if (cbar) for (const b of cbar.querySelectorAll('[data-wdx-oc-char]')) {
      const on = b.dataset.wdxOcChar === want; b.setAttribute('aria-pressed', String(on)); b.classList.toggle('wdx-is-on', on);
    }
  }

  // reflect the builder's outcome for pieces on view: a refused or experimental tried-on piece shows its honest line
  function markWorn() {
    if (!box || !ctx.builder || typeof ctx.builder.status !== 'function') return;
    const codes = {};
    try { for (const w of ['lucia', 'jason']) for (const b of (ctx.builder.blockers ? ctx.builder.blockers(w) : []) || []) for (const id of (b.ids || [])) codes[id] = b.code; } catch { /* none */ }
    for (const t of box.querySelectorAll('[data-wdx-oc-try]')) {
      const id = t.dataset.wdxId, w = t.dataset.wdxWho, limit = t.querySelector('[data-wdx-oc-limit]');
      let st = 'unknown';
      try { st = ctx.builder.status(id, w) || 'unknown'; } catch { st = 'unknown'; }
      const code = codes[id], msg = code && LIMIT_MSG[code] ? tr(LIMIT_MSG[code]) : (st === 'refused' ? tr('This one can’t be written to your save.') : '');
      if (limit) { if (msg) { limit.textContent = msg; limit.hidden = false; limit.dataset.wdxState = st; } else { limit.textContent = ''; limit.hidden = true; } }
    }
  }

  // ---- npcwearmerge-168: wear MULTIPLE NPC pieces for real, merged (engine npcwear.py, savedit 'npcWear') ----
  // Tapping a tile tries the piece on through the builder, so it joins the growing "What you're wearing" set and shows on
  // the model with the others (the builder already merges). Every worn piece that is an NPC-only garment with a buildable
  // render-cache entry (the engine's `offer`) is mirrored into a per-character 'npcWear' save edit, so Save places each
  // into its own empty second-zone render-cache slot and the game can DRAW it, not just hold the worn record. The engine
  // keeps every guard: holes-only placement, read-back and round-trip verify, and 'no_cache_room' at the per-character
  // slot budget (CACHE_B). Experimental, and whether the game draws a placed piece is NOT tested on a console yet.
  const NAME_OF = {lucia: 'Lucia', jason: 'Jason'};
  function npcInfo() { try { return typeof host.npcWearInfo === 'function' ? host.npcWearInfo() : null; } catch { return null; } }
  function expOn() { try { return typeof host.experimental === 'function' ? !!host.experimental() : false; } catch { return false; } }
  function wornKits(who) { try { return (ctx.builder && typeof ctx.builder.target === 'function' ? ctx.builder.target(who)?.kits : null) || []; } catch { return []; } }
  const kitKey = kits => (kits || []).map(k => k[0] + ':' + k[1]).sort().join(',');
  // a worn piece's friendly name (the catalogue's, so a dropped piece is named, not a bare hash), falling back to the hash
  function nameOf(id, who) {
    try { const hit = catalogue(who).find(e => e.id === id); if (hit && hit.name) return hit.name; } catch { /* hash then */ }
    return id;
  }
  // a short, named list of pieces (up to 3, then "and N more"); the names are raw catalogue names, so data-no-i18n
  function nameList(ids, who) {
    const shown = ids.slice(0, 3).map(h => nameOf(h, who));
    return esc(shown.join(', ')) + (ids.length > 3 ? esc(tr(' and {0} more', ids.length - 3)) : '');
  }
  // Classify each piece the user has picked here into: PLACED (written with render data, within the slot budget), over
  // the slot budget (has render data but no free slot left), and NO render data (can never draw on a retail console).
  // Stage only the placed set (so the engine never has to refuse the whole write), and report every class to the tray.
  function syncWear() {
    const info = npcInfo();
    if (!info || typeof host.npcWearStage !== 'function') { drawWear(null); return; }
    const exp = expOn(), view = {};
    for (const who of ['lucia', 'jason']) {
      const w = info[who] || {};
      const offer = new Set((w.offer || []).map(x => x.hash));
      const already = new Set(w.worn || []);                 // pieces already on in the save keep their own cache entry
      const stateOf = {}; for (const k of wornKits(who)) if (HEX8.test(k[0] || '')) stateOf[k[0]] = k[1];
      const set = picked[who] || (picked[who] = new Set());
      for (const h of [...set]) if (!(h in stateOf)) set.delete(h);   // reconcile: drop any the builder no longer has on
      const requested = [...set].filter(h => !already.has(h));        // the NPC pieces this picker is asking to wear
      const withData = requested.filter(h => offer.has(h));           // has a render-cache entry
      const noData = requested.filter(h => !offer.has(h));            // no entry: can never draw on a retail console
      const cap = Number.isInteger(w.cap) ? w.cap : 0;
      const free = Number.isInteger(w.free) ? Math.max(0, w.free) : cap;
      const canWrite = exp && w.on === true;
      const placed = canWrite ? withData.slice(0, free) : [];
      const overBudget = canWrite ? withData.slice(free) : (canWrite ? [] : withData);   // has data, no free slot left
      const kits = placed.map(h => [h, stateOf[h]]).filter(k => HEX8.test(k[1] || ''));
      try { if (kitKey(host.npcWearGet ? host.npcWearGet(who) : []) !== kitKey(kits)) host.npcWearStage(who, kits.length ? kits : null); } catch { /* stays */ }
      view[who] = {on: w.on === true, exp, free, cap, placed, overBudget, noData};
    }
    drawWear(view);
  }
  // the tray: exactly what will be written with render data, and for every piece that won't, the reason: no drawing data
  // (can never draw on a console) vs the per-character render-cache slot budget being full. Never a silent drop.
  function drawWear(view) {
    const tray = box && box.querySelector('[data-wdx-oc-wear]');
    if (!tray) return;
    if (!view) { tray.hidden = true; tray.innerHTML = ''; return; }
    const who = charFilter === 'both' ? curWho() : (charFilter || curWho());
    const v = view[who] || {}, name = NAME_OF[who] || tr('This character');
    const other = who === 'lucia' ? 'jason' : 'lucia', ov = view[other] || {};
    const plural = (n, one, many) => tr(n === 1 ? one : many, n);
    const placed = v.placed || [], over = v.overBudget || [], noData = v.noData || [];
    let head, body = '', tone = 'info';
    if (!v.exp) {
      head = tr('Wear NPC pieces for real');
      body = `<p class="wdx-oc-wear-line">${esc(tr('Turn on Experimental options to write worn NPC pieces with their render data, so the game can draw them.'))}</p>`;
    } else if (!v.on) {
      head = tr('Wear NPC pieces for real');
      body = `<p class="wdx-oc-wear-line">${esc(tr('{0} is wearing a saved outfit. NPC pieces can be written with render data only onto the outfit the character has on.', name))}</p>`;
    } else {
      const freeAfter = Math.max(0, v.free - placed.length);
      head = placed.length ? plural(placed.length, '{0} NPC piece will be written with its render data', '{0} NPC pieces will be written with their render data')
        : tr('Tap NPC pieces to wear them on {0} for real', name);
      if (placed.length) body += `<p class="wdx-oc-wear-list" data-no-i18n>${nameList(placed, who)}</p>`;
      body += `<p class="wdx-oc-wear-budget" data-no-i18n>${esc(tr('{0} can hold about {1} more.', name, freeAfter))}</p>`;
      // Class B: has render data but the per-character render-cache budget is full
      if (over.length) { tone = 'warn';
        body += `<p class="wdx-oc-wear-warn">${icon('sign-caution')}<span>${esc(plural(over.length,
          'The render cache is full, so this one is not written (take one off to fit it):', 'The render cache is full, so these are not written (take some off to fit them):'))} <span data-no-i18n>${nameList(over, who)}</span></span></p>`; }
      // Class A: no render-cache data at all, so it can never draw on a retail console
      if (noData.length) { if (tone !== 'warn') tone = 'warn';
        body += `<p class="wdx-oc-wear-warn">${icon('eyeoff')}<span>${esc(plural(noData.length,
          'This one has no drawing data, so it shows here but can’t draw in the game on a console:', 'These have no drawing data, so they show here but can’t draw in the game on a console:'))} <span data-no-i18n>${nameList(noData, who)}</span></span></p>`; }
      body += `<p class="wdx-oc-wear-note">${esc(tr('Experimental: placement is not tested on a console yet, so a piece may not show in game.'))}</p>`;
      if (ov.placed && ov.placed.length) body += `<p class="wdx-oc-wear-other" data-no-i18n>${esc(tr('{0}: {1} also set.', NAME_OF[other], ov.placed.length))}</p>`;
    }
    tray.hidden = false;
    tray.dataset.wdxTone = tone;
    tray.innerHTML = `<p class="wdx-oc-wear-h">${icon('user')}<span>${esc(head)}</span></p>${body}`;
  }

  async function ensureWho(w) {
    if (w === 'both' || w === curWho()) return;
    if (typeof ctx.setWho === 'function') { try { await ctx.setWho(w); } catch { /* stays */ } }
  }
  // whether a garment carries its own body skin or dresses the whole ped (skinOrFull), from the live manifest item
  function skinFull(id, who) { try { const m = manifest(); return skinOrFull(m && m.items && m.items[who] ? m.items[who][id] : null); } catch { return false; } }
  async function tryOn(id, who) {
    if (!HEX8.test(id || '')) return;
    if (who && who !== 'both') await ensureWho(who);
    const w = who && who !== 'both' ? who : curWho();
    // forceunlock-165: every tile here is an arbitrary garment, other characters' pieces included, so forcing a piece
    // the game hasn't given no longer needs the Experimental switch. force:true tells the builder to write it as an
    // 'unwritten_garment' by default; the engine's own gates (bad_state, not_compatible, not_shown on Xbox,
    // hides_outfit, garment_dropped) still refuse an impossible write, and the red warning carries the risk.
    // forcelocalscope-166: skin tells the builder (and the classic editor's oeAddHash, which re-checks) that this is a
    // body/skin or full-outfit piece, which keeps needing the outfit's Experimental switch (it would reset the face/body).
    // npcwearmerge-168: tapping toggles this piece in the per-character picked set, so the render-cache merge grows and
    // shrinks with the taps; syncWear (on the builder's outfit:change) then stages and reports it.
    const onNow = wornKits(w).some(k => k[0] === id);
    if (!picked[w]) picked[w] = new Set();
    if (onNow) picked[w].delete(id); else picked[w].add(id);
    emit('item:try', {id, who: w, force: true, skin: skinFull(id, w)});
    setTimeout(markWorn, 0);
  }
  function previewOn(id, who) {
    if (!HEX8.test(id || '') || (who && who !== 'both' && who !== curWho())) return;    // the viewer shows one character
    previewId = id;
    emit('item:preview', {id, who: curWho()});
  }
  function previewOff(id) { if (previewId) { emit('item:preview-end', {id: id || previewId}); previewId = null; } }

  // ---- "Add any item": any HEX8, previewed if the manifest has it, applied through the same gated path ----
  function setAdd(v) {
    addHash = String(v || '').trim().toLowerCase().replace(/^0x/, '');
    const ok = HEX8.test(addHash), info = box.querySelector('[data-wdx-oc-addinfo]'), btn = box.querySelector('[data-wdx-oc-addtry]');
    const has = ok && drawable(addHash, curWho());
    if (btn) btn.disabled = !ok;
    if (info) {
      info.hidden = !ok;
      if (ok) info.innerHTML = `<span class="wdx-oc-pic ${has ? '' : 'wdx-is-ph'}">${has ? '' : icon('eyeoff', 'wdx-oc-ic')}</span><span class="wdx-oc-addtxt"><span data-no-i18n>${esc(addHash)}</span><span class="wdx-oc-sub">${esc(has ? tr('Previewed on the model.') : tr('No 3D model'))}</span></span>`;
    }
    if (ok && has) previewOn(addHash, curWho()); else previewOff();
  }

  function onClick(e) {
    const f = e.target.closest && e.target.closest('[data-wdx-oc-filter]');
    if (f) { filter = f.dataset.wdxOcFilter; draw(); toResults(); return; }
    const c = e.target.closest && e.target.closest('[data-wdx-oc-char]');
    if (c) { charFilter = c.dataset.wdxOcChar; const w = charFilter; if (w !== 'both') ensureWho(w).then(() => { cat = {lucia: null, jason: null}; draw(); toResults(); }); else { draw(); toResults(); } return; }
    if (e.target.closest && e.target.closest('[data-wdx-oc-qclear]')) { q = ''; const i = box.querySelector('[data-wdx-oc-q]'); if (i) i.value = ''; box.querySelector('[data-wdx-oc-qx]').hidden = true; draw(); return; }
    if (e.target.closest && e.target.closest('[data-wdx-oc-addtry]')) { if (HEX8.test(addHash)) tryOn(addHash, curWho()); return; }
    const t = e.target.closest && e.target.closest('[data-wdx-oc-try]');
    if (t) { tryOn(t.dataset.wdxId, t.dataset.wdxWho); }
  }
  function onInput(e) {
    if (e.target.matches && e.target.matches('[data-wdx-oc-q]')) { q = e.target.value || ''; box.querySelector('[data-wdx-oc-qx]').hidden = !q; draw(); return; }
    if (e.target.matches && e.target.matches('[data-wdx-oc-add]')) { setAdd(e.target.value); }
  }
  function onOver(e) { const t = e.target.closest && e.target.closest('[data-wdx-oc-try]'); if (t) previewOn(t.dataset.wdxId, t.dataset.wdxWho); }
  function onOut(e) { const t = e.target.closest && e.target.closest('[data-wdx-oc-try]'); if (t && previewId === t.dataset.wdxId) previewOff(t.dataset.wdxId); }

  function mount(hostEl) {
    el = hostEl;
    if (!el || typeof document === 'undefined') return;
    if (ctx.css) ctx.css('browse-other.css');
    // npcpanelredesign-168: match the clean "Your wardrobe" tab. The non-scroll chrome (one short line, the two long
    // intros and the red warning tucked into the app's own "How it works" folds, the character toggle, the search, the
    // category cards and the add-by-code fold) stays on top; the windowed tile grid gets the rest of the panel as one
    // smooth scroll, so there are no nested scroll strips and the clothes are the hero.
    el.insertAdjacentHTML('beforeend', `<div class="wdx-oc" data-wdx-oc-root hidden>
      <div class="wdx-oc-top">
        <p class="wdx-oc-lead">Every clothing item in the game, other characters’ pieces included. Try one on, or add a code.</p>
        <div class="wdx-oc-meta">
          <details class="wd3-fold wdx-oc-fold"><summary>${icon('chevron-down')}<span>How it works</span></summary>
            <div class="wd3-fold-body">
              <p>Every clothing item in the game, other characters’ pieces included. Try one on, or paste any item code below. Some have no 3D model yet. You can force a piece the game did not give you, so please read the warning below.</p>
              <p>These are NPC-only and other non-shop garments, so a piece can be experimental and may not show in the game yet. A forced NPC piece only applies when you turn on Try NPC-only clothes in Wear it now.</p>
            </div>
          </details>
          <details class="wd3-fold wdx-oc-fold wdx-oc-cautionfold"><summary>${icon('sign-caution')}<span>Warning: forcing a piece the game did not give you</span></summary>
            <div class="wd3-fold-body">
              <p>This can make the outfit not show in the game, load a default look or a wrong skin, not carry to a console, or in rare cases stop a save loading. It is best effort from community data, it changes the bytes in your save, and it is not tested on a console. Keep a backup first.</p>
            </div>
          </details>
        </div>
        <div class="wdx-oc-chars" data-wdx-oc-chars role="group" aria-label="Character">${CHARS.map(([k, l]) => `<button type="button" class="wdx-oc-charb" data-wdx-oc-char="${k}" aria-pressed="false">${esc(l)}</button>`).join('')}</div>
        <div class="wdx-oc-search">${icon('search', 'wdx-oc-sicon')}
          <input type="search" class="wdx-oc-q" data-wdx-oc-q placeholder="Search every piece" aria-label="Search every piece" autocomplete="off" spellcheck="false" enterkeyhint="search">
          <button type="button" class="wdx-oc-qx" data-wdx-oc-qx aria-label="Clear the search" hidden>${icon('x')}</button>
        </div>
        <div class="wdx-oc-cats" data-wdx-oc-filters role="group" aria-label="Category"></div>
        <details class="wd3-fold wdx-oc-fold wdx-oc-addfold"><summary>${icon('chevron-down')}<span>Add any item</span></summary>
          <div class="wd3-fold-body">
            <div class="wdx-oc-addrow">
              <input type="text" id="wdx-oc-add" class="wdx-oc-addinput" data-wdx-oc-add placeholder="Type or paste an item code (8 hex)" aria-label="Add any item" autocomplete="off" spellcheck="false" maxlength="10">
              <button type="button" class="btn small primary wdx-oc-addb" data-wdx-oc-addtry disabled>Try on</button>
            </div>
            <div class="wdx-oc-addinfo" data-wdx-oc-addinfo hidden></div>
          </div>
        </details>
        <div class="wdx-oc-wear" data-wdx-oc-wear role="status" hidden></div>
      </div>
      <div class="wdx-oc-grid" data-wdx-oc-scroll>
        <div class="wdx-oc-space" data-wdx-oc-space role="grid" aria-label="NPC clothes"></div>
        <p class="wdx-oc-empty" data-wdx-oc-empty hidden>Nothing matches. Try fewer words, another category or fewer filters.</p>
        <p class="wdx-oc-loading" data-wdx-oc-loading>Loading the wardrobe…</p>
      </div>
    </div>`);
    box = el.querySelector('[data-wdx-oc-root]');
    scroller = box;                                        // onescroll-168: the panel root is the single scroll region
    gridBox = box.querySelector('[data-wdx-oc-scroll]');
    spaceEl = box.querySelector('[data-wdx-oc-space]');
    const sig = ctx.signal ? {signal: ctx.signal} : {};
    const on = (t, n, f, o) => { t.addEventListener(n, f, {...sig, ...(o || {})}); offs.push(() => t.removeEventListener(n, f, o)); };
    on(box, 'click', onClick);
    on(box, 'input', onInput);
    on(scroller, 'scroll', schedule, {passive: true});
    on(spaceEl, 'pointerover', onOver);
    on(spaceEl, 'pointerout', onOut);
    if (typeof ResizeObserver !== 'undefined') { const ro = new ResizeObserver(() => schedule()); ro.observe(scroller); offs.push(() => ro.disconnect()); }
    if (bus) {
      offs.push(bus.on('char:change', () => { if (!charFilter || charFilter !== 'both') { previewOff(); q = ''; const i = box && box.querySelector('[data-wdx-oc-q]'); if (i) i.value = ''; } if (active) draw(); }));
      offs.push(bus.on('host:update', () => { cat = {lucia: null, jason: null}; if (active) draw(); }));
      offs.push(bus.on('check:result', () => { if (active) markWorn(); }));
      offs.push(bus.on('outfit:change', () => { if (active) { markWorn(); syncWear(); } }));
    }
  }
  async function activate() {
    active = true;
    if (box) box.hidden = false;
    charFilter = charFilter || curWho();
    if (!manifest() && typeof host.loadModels3d === 'function') { try { host.loadModels3d(); } catch { /* the page says why */ } }
    // real item names: load the shipped index once, then rebuild the catalogue and redraw so hashes turn into names
    if (!NAMES) { try { loadNames().then(() => { cat = {lucia: null, jason: null}; if (active) draw(); }).catch(() => {}); } catch { /* hashes then */ } }
    try { if (ctx.data && ctx.data.load && !(ctx.data.ready && ctx.data.ready(curWho()))) await ctx.data.load(curWho()); } catch { /* icons then */ }
    draw();
  }
  function deactivate() { active = false; previewOff(); if (box) box.hidden = true; }
  function focusSearch() { try { box && box.querySelector('[data-wdx-oc-q]') && box.querySelector('[data-wdx-oc-q]').focus(); } catch { /* gone */ } }
  function refresh() { if (active) draw(); }
  function dispose() {
    if (raf && typeof cancelAnimationFrame !== 'undefined') cancelAnimationFrame(raf);
    raf = 0;
    for (const f of offs.splice(0)) { try { f(); } catch { /* gone */ } }
    if (box && box.remove) box.remove();
    el = box = scroller = gridBox = spaceEl = null;
    active = false;
  }
  return {NAME, mount, activate, deactivate, refresh, focusSearch, dispose};
}
