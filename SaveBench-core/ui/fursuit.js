// Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
// The Wardrobe's Fursuit part (engine/fursuit.py, experimental): Jason's Mascot suit in any colours, with the Wardrobe's
// 3D view (ui/wardrobe/viewer.js) wearing it as it is coloured. The page (app.js, fsHost) hands over the save's reading
// and the draft; nothing here writes a save. Colours are rows of one 256-colour palette (ui/fursuit-data.js).
import {SWATCH, SHADE, LIGHT as PALE, ZONES, HEADS as PAINT} from './fursuit-data.js';

export const BASE = '44e21c90';
export const ZONED = '86d1eaad';                       // the head made for three tints; its eyeballs are one flat colour
export const CHASE = 'c69879c5';                       // his head; his suit, paws and tail don't show on a console (engine/fursuit.py)
export const KIT = {head: 'b6f2da7a', body: '6df7e091', hands: 'ecd49679', feet: '37d14207', tail: '918a3c27'};
export const PARTS = ['head', 'body', 'hands', 'tail', 'feet'];
const NAME = {head: 'Head', body: 'Body', hands: 'Handpaws', feet: 'Footpaws', tail: 'Tail'};
export const BASES = {head: [[KIT.head, 'Mascot'], [CHASE, 'Chase'], [ZONED, 'Three colours (no iris)']]};
// what each tint colours, and what that is (engine/fursuit.py, COLOUR ZONES)
const PLACES = {
  [KIT.head]: [['Whole-head tint', 'Tints the whole head in one colour, eyes too.']],
  [ZONED]: [['Crown, muzzle and eyeballs', 'Colours the top of the head, the muzzle, the ears and the eyeballs.'], ['Cheeks and neck', 'Colours the cheeks, jaw and neck.'], ['Face patches and eyelids', 'Colours the patches around the eyes and the eyelids.']],
  [KIT.body]: [['Main fur', 'Colours most of the body fur.'], ['Arms and legs', 'Colours the fur on the arms and legs.'], ['Belly', 'Colours the belly.']],
  [KIT.hands]: [['Glove fur', 'Colours the fur on the back of the handpaws.'], ['Palm pads', 'Colours the pads on the palms.'], ['Fingertips', 'Colours the tips of the fingers.']],
  [KIT.feet]: [['Foot fur', 'Colours the fur on the footpaws.'], ['Toe pads', 'Colours the pads under the toes.'], ['Soles', 'Colours the soles.']],
  [KIT.tail]: [['Tail fur', 'Colours most of the tail.'], ['Tail stripe', 'Colours the stripe and tip of the tail.']]};
PLACES[CHASE] = PLACES[KIT.head];
export const kitOf = (p, v) => (BASES[p]?.some(b => b[0] === v?.kit) ? v.kit : KIT[p]);
export const placesOf = kit => PLACES[kit];
export const painted = kit => kit === KIT.head || kit === CHASE;
export const FACES = [[BASE, 'Neutral'], ['6d70155c', 'Unimpressed'], ['773228e0', 'Surprised'], ['c7ed4a55', 'Worried'], ['d9e5ee46', 'Angry'],
  ['56b0e7de', 'Smug'], ['4020babe', 'Sleepy'], ['910fdc9b', 'Focused'], ['04400361', 'No ears']];
const NO_EARS = '04400361';
// the head's model holds every brow (parts 11 to 16) and eyelid (21 to 28) at once; each expression hides all but its own
// (the state's 275822c4 mask in the render cache, bit n - 1 for part n)
const HIDDEN = {[BASE]: 0x00f0b400, '6d70155c': 0x0f006c00, '773228e0': 0x00f0d800, 'c7ed4a55': 0x0a507800, 'd9e5ee46': 0x00f06c00, '56b0e7de': 0x05a0cc00, '4020babe': 0x0f00d800,
  '910fdc9b': 0x0a50b400, [NO_EARS]: 0x00f0b400};
const CAMERA = {head: 'face', body: 'three-quarter', hands: 'hands', feet: 'feet', tail: 'back'};
const NAMED = {0: 'Black', 2: 'Grey', 6: 'White', 8: 'Cream', 233: 'Sand', 49: 'Brown', 57: 'Fox orange', 42: 'Gold', 85: 'Red', 89: 'Dark red', 96: 'Pink', 101: 'Berry', 112: 'Lilac', 115: 'Purple',
  128: 'Indigo', 144: 'Blue', 154: 'Sky blue', 172: 'Teal', 182: 'Green', 198: 'Lime'};

const bytes = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
const LIGHT = bytes(SWATCH), DARK = bytes(SHADE), TOP = bytes(PALE);
export const rgbOf = (n, from = LIGHT) => [from[n * 3], from[n * 3 + 1], from[n * 3 + 2]];
export const hexOf = n => '#' + rgbOf(n).map(x => x.toString(16).padStart(2, '0')).join('');

// a palette colour at a depth of 0 (dark end) to 1 (light end), as a painted head's own light and dark picks it
export function depthOf(n, g) {
  const x = g * 63, d = rgbOf(n, DARK), m = rgbOf(n), t = rgbOf(n, TOP), at = (a, b, f) => a.map((v, i) => v + (b[i] - v) * f);
  return x < 8 ? at(d.map(v => v * 0.66), d, x / 8) : x < 29 ? at(d, m, (x - 8) / 21) : at(m, t, Math.min(1, (x - 29) / 26));
}
const unlin = v => 255 * (v <= 0.0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - 0.055);

// the palette in groups a person looks for, each from light to dark
export const GROUPS = ['Greys', 'Browns', 'Reds', 'Oranges', 'Yellows', 'Greens', 'Teals', 'Blues', 'Purples', 'Pinks'];
const groupOf = n => groupRgb(rgbOf(n));
export function groupRgb([r, g, b]) {
  const hi = Math.max(r, g, b), lo = Math.min(r, g, b), c = hi - lo;
  if (c < 18 || c / hi < 0.13) return 'Greys';
  const h = (hi === r ? ((g - b) / c + 6) % 6 : hi === g ? (b - r) / c + 2 : (r - g) / c + 4) * 60;
  if (h >= 12 && h < 50 && (hi < 150 || c / hi < 0.5)) return 'Browns';
  return h < 12 || h >= 345 ? 'Reds' : h < 40 ? 'Oranges' : h < 68 ? 'Yellows' : h < 160 ? 'Greens' : h < 195 ? 'Teals' : h < 255 ? 'Blues' : h < 295 ? 'Purples' : 'Pinks';
}
const lumRgb = ([r, g, b]) => r * 0.3 + g * 0.59 + b * 0.11, lum = n => lumRgb(rgbOf(n));
// (255 is no colour: the game reads it as off)
const SORTED = Object.fromEntries(GROUPS.map(g => [g, []]));
for (let n = 0; n < 255; n++) SORTED[groupOf(n)].push(n);
for (const g of GROUPS) SORTED[g].sort((a, b) => lum(b) - lum(a));

// the colours the game has each piece in; a painted head has its paint instead
const STOCK = {[KIT.body]: [0, 0, 0], [KIT.hands]: [0, 0, 0], [KIT.feet]: [0, 0, 0], [KIT.tail]: [0, 0], [ZONED]: [0, 0, 0]};
const shown = (parts, p) => parts[p]?.rows || STOCK[kitOf(p, parts[p])] || null;
const bodyOf = parts => shown(parts, 'body');                      // main, limbs, belly
// what a part takes from the body's main, limb and belly colours
export function matched([main, limbs, belly], kit) {
  return {[KIT.head]: [main], [CHASE]: [main], [ZONED]: [main, belly, limbs], [KIT.body]: [main, limbs, belly], [KIT.hands]: [limbs, belly, belly],
    [KIT.feet]: [limbs, belly, belly], [KIT.tail]: [main, belly]}[kit];
}
const own = (c, head) => ({head: head || {kit: KIT.head, state: BASE, rows: matched(c, KIT.head)}, ...Object.fromEntries(['body', 'hands', 'feet', 'tail'].map(p => [p, {rows: matched(c, KIT[p])}]))});
export const PRESETS = [['Mascot', {head: {kit: KIT.head, state: BASE}, body: {}, hands: {}, feet: {}, tail: {}}],
  ['Fox', own([57, 0, 6], {kit: CHASE, state: BASE})], ['Arctic', own([6, 5, 8])], ['Midnight', own([144, 0, 172])], ['Bubblegum', own([112, 101, 6])]];

// a pick as the engine takes it, or null when it isn't one
export function clean(x) {
  if (!x || typeof x !== 'object' || !x.parts?.body) return null;
  const parts = {};
  for (const p of PARTS) {
    const v = x.parts[p];
    if (!v || typeof v !== 'object') continue;
    const o = parts[p] = {};
    const kit = kitOf(p, v);
    if (BASES[p]) o.kit = kit;
    if (p === 'head') o.state = FACES.some(f => f[0] === v.state) ? v.state : BASE;
    if (Array.isArray(v.rows) && v.rows.length === PLACES[kit].length && v.rows.every(n => Number.isInteger(n) && n >= 0 && n <= 254)) o.rows = [...v.rows];
  }
  return {parts, ...(/^[0-9a-f]{8}$/.test(x.slot || '') ? {slot: x.slot} : {})};
}

// ---- painting the 3D pieces: each piece's picture made again from its zones and the picked colours
const zoneMaps = new Map();
async function zoneMap(part) {
  if (zoneMaps.has(part)) return zoneMaps.get(part);
  const img = new Image();
  img.src = 'data:image/png;base64,' + ZONES[part];
  await img.decode();
  const w = img.width, h = img.height, W = w * (w > 128 ? 2 : 4), H = h * (w > 128 ? 2 : 4);
  const draw = (cw, ch, f) => { const c = document.createElement('canvas'); c.width = cw; c.height = ch; const g = c.getContext('2d', {willReadFrequently: true}); f(g); return [c, g]; };
  const [, g0] = draw(w, h, g => g.drawImage(img, 0, 0)), src = g0.getImageData(0, 0, w, h).data;
  // the PNG's four colours are the four zones: black 0, red 1, blue 2, green 3
  const zone = i => (src[i] > 127 ? 1 : src[i + 2] > 127 ? 2 : src[i + 1] > 30 ? 3 : 0);
  const share = [1, 2, 3].map(z => {                    // how much of each spot is zone 1, 2 and 3, with smooth edges
    const [c] = draw(w, h, g => { const d = g.createImageData(w, h); for (let i = 0; i < d.data.length; i += 4) { d.data[i] = d.data[i + 1] = d.data[i + 2] = zone(i) === z ? 255 : 0; d.data[i + 3] = 255; } g.putImageData(d, 0, 0); });
    const [, g] = draw(W, H, x => { x.imageSmoothingQuality = 'high'; x.drawImage(c, 0, 0, W, H); });
    const px = g.getImageData(0, 0, W, H).data, out = new Uint8Array(W * H);
    for (let i = 0; i < out.length; i++) out[i] = px[i * 4];
    return out;
  });
  const m = {W, H, share};
  zoneMaps.set(part, m);
  return m;
}
// the folds and fur strokes of the piece's own picture, as a factor around 1; null when it can't be read
function detailOf(image, W, H) {
  try {
    const c = document.createElement('canvas');
    c.width = W; c.height = H;
    const g = c.getContext('2d', {willReadFrequently: true});
    g.drawImage(image, 0, 0, W, H);
    const px = g.getImageData(0, 0, W, H).data, l = new Float32Array(W * H), some = [];
    for (let i = 0; i < l.length; i++) { l[i] = (px[i * 4] * 0.3 + px[i * 4 + 1] * 0.59 + px[i * 4 + 2] * 0.11) || 1; if (i % 37 === 0) some.push(l[i]); }
    const mid = some.sort((a, b) => a - b)[some.length >> 1];
    for (let i = 0; i < l.length; i++) l[i] = Math.min(1.35, Math.max(0.45, l[i] / mid));
    return l;
  } catch { return null; }
}
function colourInto(g, m, rows, detail) {
  const d = g.createImageData(m.W, m.H), px = d.data, c = rows.map(n => rgbOf(n)), dark = rgbOf(rows[0], DARK), [a1, a2, a3] = m.share;
  const c1 = c[1] || c[0], c2 = c[2] || c[0];
  for (let i = 0, j = 0; i < a1.length; i++, j += 4) {
    const s1 = a1[i], s2 = a2[i], s3 = a3[i], s0 = Math.max(0, 255 - s1 - s2 - s3), k = (detail ? detail[i] : 1) / 255;
    for (let h = 0; h < 3; h++) px[j + h] = (c[0][h] * s0 + c1[h] * s1 + c2[h] * s2 + dark[h] * s3) * k;
    px[j + 3] = 255;
  }
  g.putImageData(d, 0, 0);
}
// a painted head: its groups of colour under its one tint, each as light or dark as its paint, or in the game's own paint
const paintMaps = new Map();
async function paintMap(kit) {
  if (paintMaps.has(kit)) return paintMaps.get(kit);
  const img = new Image();
  img.src = 'data:image/png;base64,' + PAINT[kit].png;
  await img.decode();
  const W = img.width, H = img.height, c = document.createElement('canvas');
  c.width = W; c.height = H;
  const g = c.getContext('2d', {willReadFrequently: true});
  g.drawImage(img, 0, 0);
  const px = g.getImageData(0, 0, W, H).data, at = new Uint8Array(W * H);
  for (let i = 0; i < at.length; i++) at[i] = Math.round(px[i * 4] / 17);
  const m = {W: W * 2, H: H * 2, w: W, h: H, at, mix: PAINT[kit].mix};
  paintMaps.set(kit, m);
  return m;
}
function paintInto(g, m, rows, detail) {
  const c = m.mix.map(x => (rows ? depthOf(rows[0], x[1]) : x.map(unlin))), s = document.createElement('canvas');
  s.width = m.w; s.height = m.h;
  const sg = s.getContext('2d'), d = sg.createImageData(m.w, m.h), px = d.data;
  for (let i = 0, j = 0; i < m.at.length; i++, j += 4) { const v = c[m.at[i]]; px[j] = v[0]; px[j + 1] = v[1]; px[j + 2] = v[2]; px[j + 3] = 255; }
  sg.putImageData(d, 0, 0);
  g.imageSmoothingQuality = 'high'; g.filter = 'blur(1.2px)'; g.drawImage(s, 0, 0, m.W, m.H); g.filter = 'none';
  if (!detail) return;
  const f = g.getImageData(0, 0, m.W, m.H);
  for (let i = 0; i < detail.length; i++) { const k = Math.min(1, detail[i]); if (k < 1) for (let h = 0; h < 3; h++) f.data[i * 4 + h] *= k; }
  g.putImageData(f, 0, 0);
}
const KEEP = 'sg-fursuit-presets';

export function create(root, host) {
  const {T, esc} = host;
  const ui = {part: 'body', zone: 0};
  let view = null, gone = false, building = null, sig = '';
  const partAt = {};                                   // piece id -> suit part, for the viewer's paint calls
  for (const p of PARTS) for (const k of BASES[p]?.map(b => b[0]) || [KIT[p]]) partAt[k] = p;
  const kept = {};                                     // what each base was coloured in, while the page is open
  const pick = () => clean(host.get());
  const now = () => pick() || {parts: clean({parts: {...(host.read()?.parts || {})}})?.parts || PRESETS[2][1]};
  const set = x => { host.set(x ? clean(x) : null); draw(); };

  // ---- the 3D view
  const jobs = new Map();
  async function paint(id, obj, THREE) {
    const part = partAt[id];
    if (!part) return;
    const parts = now().parts, paint = painted(id), stock = paint && !parts.head?.rows;
    const mine = {};
    const list = [];
    obj.traverse(o => { if (o.isMesh) list.push(o); });
    if (part === 'head') for (const o of list) express(o, parts.head?.state || BASE);
    jobs.set(obj, mine);
    const m = paint ? await paintMap(id) : await zoneMap(ZONES[id] ? id : part);
    if (gone || jobs.get(obj) !== mine) return;         // a newer colour, or gone
    for (const o of list) for (const mat of [].concat(o.material)) {
      const old = mat.map;
      if (!old) continue;
      let k = mat.userData.fsPaint;
      if (stock && id === CHASE) { if (k) mat.map = k.old; continue; }   // its model has the game's own picture
      if (!k) {
        const c = document.createElement('canvas');
        c.width = m.W; c.height = m.H;
        const t = new THREE.CanvasTexture(c);
        for (const x of ['wrapS', 'wrapT', 'flipY', 'channel', 'rotation', 'colorSpace', 'anisotropy']) t[x] = old[x];
        t.offset.copy(old.offset); t.repeat.copy(old.repeat); t.center.copy(old.center);
        k = mat.userData.fsPaint = {c, t, old, detail: detailOf(old.image, m.W, m.H)};
        mat.color.setRGB(1, 1, 1);
        if (mat.userData.sgBase) mat.userData.sgBase.setRGB(1, 1, 1);
      }
      mat.map = k.t;
      const g = k.c.getContext('2d', {willReadFrequently: true});
      if (paint) paintInto(g, m, stock ? null : parts.head.rows, id === CHASE ? null : k.detail);
      else colourInto(g, m, shown(parts, part), part === 'body' || part === 'hands' ? null : k.detail);
      k.t.needsUpdate = true;
    }
    view?.redraw?.();
  }
  // an expression: only its own brows and eyelids are drawn, and "No ears" leaves out the triangles whose picture is the ears'
  function express(o, state) {
    const g = o.geometry, id = g.attributes.color_1, uv = g.attributes.uv, t = [].concat(o.material)[0]?.map, u = o.userData;
    if (!g.index || !uv || !t) return;
    if (!u.fsFaces) u.fsFaces = {full: g.index.array.slice(), now: ''};
    const F = u.fsFaces;
    if (F.now === state) return;
    F.now = state;
    if (!F[state]) {
      const ix = F.full, mask = HIDDEN[state], part = i => { const v = id ? id.getY(i) : 0; return v > 0 && v < 1 ? Math.round(v * 255) : v; };
      const off = i => { const n = part(i); return n > 10 && n < 29 && (mask >>> (n - 1)) & 1; }, ear = state === NO_EARS ? earsOf(g, ix, uv, t) : () => false;
      const keep = [];
      for (let i = 0; i < ix.length; i += 3) if (!off(ix[i]) && !(ear(ix[i]) && ear(ix[i + 1]) && ear(ix[i + 2]))) keep.push(ix[i], ix[i + 1], ix[i + 2]);
      F[state] = ix.slice().fill(ix[0]);                // the left-out triangles shrink to a point, so the count stays
      F[state].set(keep);
    }
    g.index.array.set(F[state]); g.index.needsUpdate = true;
  }
  function earsOf(g, ix, uv, t) {
    const tr = [t.repeat.x, t.offset.x, t.repeat.y, t.offset.y];
    const at = i => [uv.getX(i) * tr[0] + tr[1], uv.getY(i) * tr[2] + tr[3]], low = ([x, y]) => y > 0.79 && (x < 0.47 || x > 0.53);
    // the eye's picture reaches into the ears' part: there only what is joined to an ear counts
    const eye = ([x, y]) => x > 0.8 && y < 0.86, pos = g.attributes.position, up = new Map();
    const spot = i => `${pos.getX(i)},${pos.getY(i)},${pos.getZ(i)}`, root = k => { while (up.get(k) !== k) k = up.get(k); return k; };
    const tris = [];
    for (let i = 0; i < ix.length; i += 3) if ([0, 1, 2].every(k => low(at(ix[i + k])))) tris.push(i);
    for (const i of tris) { const ks = [0, 1, 2].map(k => spot(ix[i + k])); for (const k of ks) if (!up.has(k)) up.set(k, k); for (const k of ks.slice(1)) up.set(root(k), root(ks[0])); }
    const joined = new Set();
    for (const i of tris) for (let k = 0; k < 3; k++) if (!eye(at(ix[i + k]))) joined.add(root(spot(ix[i + k])));
    return i => { const k = spot(i); return low(at(i)) && up.has(k) && joined.has(root(k)); };
  }
  const worn = () => { const p = now().parts; return PARTS.filter(x => p[x]).map(x => ({id: kitOf(x, p[x])})); };
  function show(repaint = '') {
    if (!view) return;
    const w = worn(), s = w.map(x => x.id).join();
    if (s !== sig) { sig = s; view.dress(w); }
    if (repaint) view.repaint(id => partAt[id] === repaint || repaint === 'all');
  }
  // the suit's 3D view
  async function makeView() {
    const m = await import('./wardrobe/viewer.js' + host.ver);
    const bus = {on: () => () => {}, emit(n, d) { if (n === 'error') console.error('Fursuit 3D:', d); }};
    host.css('viewer.css');
    return m.create({bus, host: {...host.models, npcLook: () => null}, t: T, css: host.css, prefs: {get: (k, d) => (k === 'armsOut' ? false : d), set() {}}, paint,
        // the three-colour head is the Mascot's model in another texture
        data: {item: id => { const g = host.models.models3d()?.manifest?.items?.jason?.[id === CHASE ? id : KIT[partAt[id]]];
          return g && partAt[id] ? {part: g.slot || '', m3d: {web: g.src?.web || null, hd: g.src?.hd || null, hdp: g.src?.hdp || null, tint: null, layer: g.layer || '', hides: g.hides || []}} : null; }}});
  }
  async function startView() {
    const stage = root.querySelector('[data-fs-stage]');
    if (!stage || view || building) return;
    building = (async () => {
      const v = await makeView();
      if (gone) { v.dispose(); return; }
      v.mount(stage);
      view = v;
      sig = '';
      show();
      await v.setCharacter('jason');
    })().catch(e => { console.error('Fursuit 3D:', e); stage.insertAdjacentHTML('beforeend', `<p class="fs-3d-fail">${esc(T('The 3D view couldn’t start. The colours still work.'))}</p>`); }).finally(() => { building = null; });
  }

  // ---- the panel
  const chip = c => `<span class="fs-chip" style="--c:${c}" aria-hidden="true"></span>`;
  function panel() {
    const R = host.read(), on = host.exp(), x = now(), p = ui.part, v = x.parts[p], staged = !!pick(), dis = on ? '' : ' disabled';
    if (!R) return `<div class="callout" data-whole>${esc(T('The outfit he has on can’t be read in this save.'))}</div>`;
    const why = {no_active_outfit: 'Jason is wearing one of his saved outfits in this save. In the game, change any one piece of his clothes, save, and open the save again.',
      npc_look_on: 'Jason is dressed as another character in this save. Put his own look back first (NPC swap).', looks_layout: 'The outfit he has on can’t be read in this save.'}[R.problem];
    if (!R.on) return `<div class="callout" role="note" data-whole>${esc(T(why || 'The outfit he has on can’t be read in this save.'))}</div>`;
    const kit = kitOf(p, v), places = placesOf(kit), rows = shown(x.parts, p);
    if (ui.zone >= places.length) ui.zone = 0;
    const at = rows?.[ui.zone], sel = v?.rows ? at : -1;
    const tabs = PARTS.map(k => `<button type="button" class="ga-pill${k === p ? ' is-on' : ''}" data-fs-part="${k}" aria-pressed="${k === p}">${esc(T(NAME[k]))}</button>`).join('');
    const base = !v || !BASES[p] ? '' : `<label class="fs-field"><span>${esc(T('Base'))}</span><select data-fs-base${dis}>${BASES[p].map(([k, n]) => `<option value="${k}"${kit === k ? ' selected' : ''}>${esc(T(n))}</option>`).join('')}</select></label>`;
    const about = !v ? '' : kit === ZONED ? 'This head has never been seen on a console, so it may not show up. It also has no iris: its eyeballs are one flat colour.' : '';
    const face = p !== 'head' || !v ? '' : `<label class="fs-field"><span>${esc(T('Expression'))}</span><select data-fs-face${dis}>${FACES.map(([k, n]) => `<option value="${k}"${v.state === k ? ' selected' : ''}>${esc(T(n))}</option>`).join('')}</select></label>`;
    const zones = !v ? `<p class="note">${esc(T('This part is off.'))}</p>`
      : `<div class="fs-zones" role="group" aria-label="${esc(T('Places to colour'))}">${places.map(([n], i) => `<button type="button" class="fs-zone${i === ui.zone ? ' is-on' : ''}" data-fs-zone="${i}" aria-pressed="${i === ui.zone}">${rows ? chip(hexOf(rows[i])) : ''}<span>${esc(T(n))}</span></button>`).join('')}</div>
        <p class="note">${esc(T(places[ui.zone][1]))}</p>
        <p class="fs-now"><strong>${rows ? `${esc(T(NAMED[at] || groupOf(at)))}</strong> · ${at} · ${hexOf(at).toUpperCase()}` : `${esc(T('The game’s own paint'))}</strong>`}${v.rows ? ` <button type="button" class="btn small quiet" data-fs-stock${dis}>${esc(T('This colour back to stock'))}</button>` : ''}</p>
        <div class="fs-pal">${GROUPS.map(g => `<div class="fs-grp"><h4>${esc(T(g))}</h4><div class="fs-sws">${SORTED[g].map(n => `<button type="button" class="fs-sw${sel === n ? ' is-on' : ''}" style="--c:${hexOf(n)}" data-fs-row="${n}" aria-pressed="${sel === n}" aria-label="${esc(T(NAMED[n] || g))} ${n}" title="${esc(T(NAMED[n] || g))} ${n}"${dis}></button>`).join('')}</div></div>`).join('')}</div>`;
    const mine = presets();
    const saved = `<details class="fs-saved"${ui.saved ? ' open' : ''}><summary>${esc(T('Saved presets'))}</summary>${mine.map((m, i) => `<div class="fs-slot"><input type="text" maxlength="20" data-fs-name="${i}" value="${esc(m?.name || '')}" placeholder="${esc(T('Preset'))} ${i + 1}" aria-label="${esc(T('Name of preset'))} ${i + 1}">
        <button type="button" class="btn small" data-fs-load="${i}"${m ? dis : ' disabled'}>${esc(T('Wear'))}</button><button type="button" class="btn small quiet" data-fs-keep="${i}">${esc(T(m ? 'Replace' : 'Save'))}</button></div>`).join('')}</details>`;
    const slots = (host.slots() || []).filter(s => s.listed);
    return `${on ? '' : `<p class="note fs-exp">${esc(T(host.expText))}</p>`}
      <label class="toggle fs-wear"><input type="checkbox" role="switch" data-fs-wear ${staged ? 'checked' : ''}${dis}><span class="track" aria-hidden="true"></span> <strong>${esc(T('Put this fursuit on Jason'))}</strong></label>
      <div class="fs-presets" role="group" aria-label="${esc(T('Ready-made colours'))}">${PRESETS.map(([n], i) => `<button type="button" class="btn small" data-fs-preset="${i}"${dis}>${esc(T(n))}</button>`).join('')}</div>
      <div class="fs-tabs" role="group" aria-label="${esc(T('Parts of the suit'))}">${tabs}</div>
      ${p === 'body' ? `<button type="button" class="btn small" data-fs-match${dis}>${esc(T('Match every part to the body'))}</button>`
        : `<label class="toggle"><input type="checkbox" role="switch" data-fs-has ${v ? 'checked' : ''}${dis}><span class="track" aria-hidden="true"></span> ${esc(T('Wear this part'))}</label>`}
      ${base}${about ? `<p class="note">${esc(T(about))}</p>` : ''}${face}${zones}
      ${v?.rows ? `<button type="button" class="btn small quiet" data-fs-reset>${esc(T('Reset this part’s colours to stock'))}</button>` : ''}
      ${saved}
      ${slots.length ? `<label class="fs-field"><span>${esc(T('Also keep the suit as a saved outfit'))}</span><select data-fs-slot${staged ? dis : ' disabled'}><option value="">${esc(T('No'))}</option>${slots.map(s => `<option value="${esc(s.slot)}"${x.slot === s.slot ? ' selected' : ''}>${esc(T('Outfit {0}').replace('{0}', s.number))}${s.empty ? ' · ' + esc(T('Empty')) : s.name ? ' · ' + esc(s.name) : ''}</option>`).join('')}</select></label>
      <p class="note">${esc(T('A saved outfit keeps the suit and the expression, but in the game’s own colours: the game has no place for custom colours there.'))}</p>` : ''}`;
  }
  // four presets kept in this browser, as many as the game's menu has
  function presets() {
    let a = null;
    try { a = JSON.parse(localStorage.getItem(KEEP)); } catch { /* none */ }
    return [0, 1, 2, 3].map(i => { const m = Array.isArray(a) ? a[i] : null, c = m && clean(m); return c ? {name: String(m.name || '').slice(0, 20), parts: c.parts} : null; });
  }
  function keepPreset(i, m) { const a = presets(); a[i] = m; try { localStorage.setItem(KEEP, JSON.stringify(a)); } catch { /* not kept */ } }
  function draw() {
    if (gone) return;
    if (!root.querySelector('[data-fs-stage]')) {
      root.innerHTML = `<div class="fs-grid"><div class="wdx fs-stage" data-fs-stage></div><div class="fs-panel" data-fs-panel></div></div>`;
      startView();
    }
    const el = root.querySelector('[data-fs-panel]'), pal = el.querySelector('.fs-pal')?.scrollTop || 0;
    const a = document.activeElement, at = el.contains(a) ? [...a.attributes].find(x => x.name.startsWith('data-fs-')) : null;
    el.innerHTML = panel();
    const p2 = el.querySelector('.fs-pal');
    if (p2) p2.scrollTop = pal;
    if (at) el.querySelector(`[${at.name}="${CSS.escape(at.value)}"]`)?.focus({preventScroll: true});
    if (!host.slots()) host.loadSlots?.().then(() => { if (!gone && host.slots()?.length) draw(); }, () => {});
  }
  const change = f => { const x = now(); f(x); set(x); };
  function onClick(e) {
    const b = e.target.closest?.('button');
    if (!b || !root.contains(b)) return;
    const d = b.dataset;
    if (d.fsPart) { ui.part = d.fsPart; ui.zone = 0; view?.camera(CAMERA[ui.part]); draw(); }
    else if (d.fsZone !== undefined) { ui.zone = Number(d.fsZone); draw(); }
    else if (d.fsRow !== undefined) { change(x => { const r = [...(shown(x.parts, ui.part) || [0])]; r[ui.zone] = Number(d.fsRow); x.parts[ui.part].rows = r; }); show(ui.part); }
    else if (d.fsPreset !== undefined) { const slot = pick()?.slot; set({parts: JSON.parse(JSON.stringify(PRESETS[Number(d.fsPreset)][1])), slot}); show('all'); }
    else if ('fsMatch' in d) {                          // a head in its own paint keeps it
      change(x => { const c = bodyOf(x.parts); for (const k of PARTS) if (x.parts[k] && !(k === 'head' && painted(x.parts.head.kit) && !x.parts.head.rows)) x.parts[k].rows = matched(c, kitOf(k, x.parts[k])); });
      show('all');
    }
    else if ('fsStock' in d) { change(x => { const v = x.parts[ui.part], s = STOCK[kitOf(ui.part, v)]; if (s) v.rows[ui.zone] = s[ui.zone]; if (!s || v.rows.every((n, i) => n === s[i])) delete v.rows; }); show(ui.part); }
    else if ('fsReset' in d) { change(x => { delete x.parts[ui.part].rows; }); show(ui.part); }
    else if (d.fsLoad !== undefined) { const m = presets()[Number(d.fsLoad)], slot = pick()?.slot; if (m) { ui.saved = true; set({parts: m.parts, slot}); show('all'); } }
    else if (d.fsKeep !== undefined) { const i = Number(d.fsKeep); ui.saved = true; keepPreset(i, {name: root.querySelector(`[data-fs-name="${i}"]`)?.value.trim() || `${T('Preset')} ${i + 1}`, parts: now().parts}); draw(); }
  }
  function onChange(e) {
    const el = e.target, d = el.dataset;
    if ('fsWear' in d) { set(el.checked ? now() : null); show('all'); }
    else if ('fsHas' in d) { change(x => { if (el.checked) x.parts[ui.part] = {...(ui.part === 'head' ? {kit: KIT.head, state: BASE} : {}), rows: matched(bodyOf(x.parts), KIT[ui.part])}; else delete x.parts[ui.part]; }); show(ui.part); }
    else if ('fsBase' in d) {                           // each base keeps the colours it was given
      change(x => {
        const v = x.parts[ui.part], was = kitOf(ui.part, v), next = el.value;
        kept[was] = {rows: v.rows};
        v.kit = next;
        const r = next in kept ? kept[next].rows : painted(next) ? null : matched(bodyOf(x.parts), next);
        if (r) v.rows = r; else delete v.rows;
      });
      show(ui.part);
    }
    else if ('fsFace' in d) { change(x => { x.parts.head.state = el.value; }); show('head'); }
    else if ('fsSlot' in d) change(x => { if (el.value) x.slot = el.value; else delete x.slot; });
  }
  root.addEventListener('click', onClick);
  root.addEventListener('change', onChange);
  draw();
  return {
    update() { draw(); show('all'); },
    stats: () => view?.stats() || null,
    close() { gone = true; root.removeEventListener('click', onClick); root.removeEventListener('change', onChange); view?.dispose(); view = null; },
  };
}
