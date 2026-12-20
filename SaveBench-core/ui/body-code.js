'use strict';
// SaveBench body codes: AXBODY1- <-> SGBODY1- converter.
// Ported from Astra XO (JazzBuzz, https://github.com/jazzbuzz/astraxo-gta6-save-editor, GPL-3.0).
// SGBODY1 format from Save Garage by NotHGM (https://github.com/NotHGM/save-garage, GPL-3.0).
// Zero external dependencies; zero lookbehind regexes (Safari-safe).
//
//   AXBODY1-...   Compact Crockford base32 format with CRC-15 checksum.
//                 Encodes optional character (Lucia/Jason), hair, tattoos, and UTF-8 name.
//   SGBODY1-...   Save Garage's 8-hex-digit slider kit list joined by '.'.
(() => {
  const ORDER = (
    'c3f0ff7d e740422f 7bea1930 e52a2d00 fc5db08d fabd7980 8b6ed8a8 3cb669d0 127bfc6a 3d021a99 f40f8855 209f6d73 19e080d1 '
    + '0d1e1e17 fec9c3cd 4267dd15 90dcc65a 1a1d2a69 89082bae 1bf7abf8 472d14af 79e3b7fc 767601ee b9cb66e9 a0247e2d 06ace83b 6dd0c267 '
    + '455c2057 af401fa6 bd8b3095 5cd3731a 6a110f78 e6ddd8d7 7adb761f 1f4b44fb'
  ).split(' ');
  const KINDS = ['style', 'colour', 'beard', 'beardColour', 'brows', 'lashes'];
  const ABC = '0123456789ABCDEFGHJKMNPQRSTVWXYZ';
  const HEX8 = /^[0-9a-f]{8}$/;
  const MAX = 4000;
  const NAME = 32;
  const INK = 64;
  const CTRL = /[\u0000-\u001f\u007f-\u009f\u200b-\u200f\u2028-\u202e\u2066-\u2069\ufeff]/g;

  const sliders = table => (Array.isArray(table) ? table : [])
    .filter(s => s && HEX8.test(s.id) && Array.isArray(s.opts))
    .map(s => ({
      id: s.id,
      opts: s.opts.filter(o => Array.isArray(o) && typeof o[0] === 'number' && o[0] >= -1 && o[0] <= 1 && HEX8.test(o[1]))
    }));

  class Out {
    constructor() { this.b = []; }
    put(v, n) {
      for (let i = n - 1; i >= 0; i--) this.b.push(Math.floor(v / (2 ** i)) % 2);
    }
  }

  class In {
    constructor(b) { this.b = b; this.at = 0; }
    get(n) {
      if (this.at + n > this.b.length) throw new RangeError('short');
      let v = 0;
      while (n--) v = v * 2 + this.b[this.at++];
      return v;
    }
  }

  function sum(bits) {
    let c = 0x7fff;
    for (const x of bits) {
      const t = ((c >> 14) & 1) ^ x;
      c = (c << 1) & 0x7fff;
      if (t) c ^= 0x4599;
    }
    return c;
  }

  const cleanName = s => String(s ?? '').replace(CTRL, ' ').replace(/\s+/g, ' ').trim();

  function nameBytes(s) {
    let out = new Uint8Array(0);
    const enc = new TextEncoder();
    for (const ch of cleanName(s)) {
      const n = enc.encode(ch);
      const j = new Uint8Array(out.length + n.length);
      if (j.length > NAME) break;
      j.set(out);
      j.set(n, out.length);
      out = j;
    }
    return enc.encode(new TextDecoder().decode(out).trim());
  }

  function make(body, table) {
    const shape = body?.shape || {};
    const T = new Map(sliders(table).map(s => [s.id, s]));
    const o = new Out();
    const set = [];
    for (const [layer, kit] of Object.entries(shape)) {
      if (!kit) continue;
      const i = ORDER.indexOf(layer);
      const hit = T.get(layer)?.opts.find(x => x[1] === kit);
      const a = hit ? Math.round(hit[0] * 10) + 10 : -1;
      if (i < 0 || a < 0 || Math.abs(hit[0] * 10 + 10 - a) > 1e-6) return '';
      set[i] = a;
    }
    const hair = KINDS.filter(k => HEX8.test(body?.hair?.[k] || ''));
    const name = nameBytes(body?.name);
    const ink = [...new Set(Array.isArray(body?.tattoos) ? body.tattoos : [])]
      .filter(x => HEX8.test(x))
      .slice(0, INK);
    if (!set.some(x => x !== undefined) && !hair.length && !ink.length) return '';

    o.put(body?.who === 0 ? 1 : body?.who === 1 ? 2 : 0, 2);
    o.put(name.length ? 1 : 0, 1);
    o.put(hair.length ? 1 : 0, 1);
    o.put(ink.length ? 1 : 0, 1);
    for (let i = 0; i < ORDER.length; i++) o.put(set[i] === undefined ? 0 : 1, 1);
    for (let i = 0; i < ORDER.length; i++) {
      if (set[i] !== undefined) o.put(set[i], 5);
    }
    if (hair.length) {
      for (const k of KINDS) o.put(hair.includes(k) ? 1 : 0, 1);
      for (const k of hair) o.put(parseInt(body.hair[k], 16), 32);
    }
    if (ink.length) {
      o.put(ink.length - 1, 6);
      for (const x of ink) o.put(parseInt(x, 16), 32);
    }
    if (name.length) {
      o.put(name.length - 1, 5);
      for (const x of name) o.put(x, 8);
    }
    while (o.b.length % 5) o.b.push(0);
    o.put(sum(o.b), 15);

    let t = '';
    for (let i = 0; i < o.b.length; i += 5) {
      t += ABC[o.b[i] * 16 + o.b[i + 1] * 8 + o.b[i + 2] * 4 + o.b[i + 3] * 2 + o.b[i + 4]];
    }
    return 'AXBODY1-' + t.match(/.{1,4}/g).join('-');
  }

  function readOwn(text, table) {
    const t = text.toUpperCase().replace(/[\s-]/g, '').replace(/O/g, '0').replace(/[IL]/g, '1');
    const bits = [];
    for (const ch of t) {
      const v = ABC.indexOf(ch);
      if (v < 0) return {error: 'bad'};
      for (let i = 4; i >= 0; i--) bits.push((v >> i) & 1);
    }
    if (bits.length < 15 + 40) return {error: 'bad'};
    const body = bits.slice(0, -15);
    const n = new In(body);
    const out = {kind: 'ax', who: null, shape: {}, hair: null, tattoos: [], name: ''};
    const id = () => n.get(32).toString(16).padStart(8, '0');
    if (new In(bits.slice(-15)).get(15) !== sum(body)) return {error: 'typo'};
    try {
      const who = n.get(2);
      const named = n.get(1);
      const haired = n.get(1);
      const inked = n.get(1);
      const on = ORDER.map(() => n.get(1));
      const hasTable = Array.isArray(table) && table.length > 0;
      const T = new Map(sliders(table).map(s => [s.id, s]));
      if (who === 3) return {error: 'newer'};
      out.who = who ? who - 1 : null;
      out.sliderSteps = {};
      for (let i = 0; i < ORDER.length; i++) {
        if (!on[i]) continue;
        const a = n.get(5);
        out.sliderSteps[ORDER[i]] = Number(((a - 10) / 10).toFixed(1));
        if (hasTable) {
          const hit = T.get(ORDER[i])?.opts.find(x => Math.round(x[0] * 10) + 10 === a);
          if (!hit) return {error: 'newer'};
          out.shape[ORDER[i]] = hit[1];
        }
      }
      if (haired) {
        const has = KINDS.filter(() => n.get(1));
        if (!has.length) return {error: 'bad'};
        out.hair = {};
        for (const k of has) out.hair[k] = id();
      }
      if (inked) {
        const many = n.get(6) + 1;
        for (let i = 0; i < many; i++) out.tattoos.push(id());
        if (new Set(out.tattoos).size !== many) return {error: 'bad'};
      }
      if (named) {
        const u = new Uint8Array(n.get(5) + 1);
        for (let i = 0; i < u.length; i++) u[i] = n.get(8);
        out.name = cleanName(new TextDecoder('utf-8', {fatal: true}).decode(u));
      }
      while (n.at < body.length) {
        if (body.length - n.at >= 5 || n.get(1)) return {error: 'bad'};
      }
    } catch {
      return {error: 'bad'};
    }
    return out;
  }

  const count = shape => Object.values(shape || {}).filter(Boolean).length;

  function makeSG(shape, table) {
    const k = sliders(table).map(s => shape?.[s.id]).filter(x => HEX8.test(x || ''));
    return k.length ? 'SGBODY1-' + k.join('.') : '';
  }

  function readSG(text, table) {
    const kits = text.toLowerCase().split('.');
    const hasTable = Array.isArray(table) && table.length > 0;
    if (!hasTable) {
      if (kits.some(k => !HEX8.test(k))) return {error: 'bad'};
      return {kind: 'sg', who: null, kits, shape: {}, hair: null, tattoos: [], name: ''};
    }
    const T = sliders(table);
    const layer = new Map(T.flatMap(s => s.opts.map(o => [o[1], s.id])));
    const shape = {};
    if (kits.length > T.length) return {error: 'bad'};
    for (const k of kits) {
      const l = layer.get(k);
      if (!l) return {error: HEX8.test(k) ? 'newer' : 'bad'};
      if (Object.hasOwn(shape, l)) return {error: 'bad'};
      shape[l] = k;
    }
    return {kind: 'sg', who: null, kits, shape, hair: null, tattoos: [], name: ''};
  }

  function read(text, table) {
    if (typeof text !== 'string') return {error: 'none'};
    const t = text.slice(0, MAX);
    const m = /(AX|SG)BODY(\d{1,3})-/i.exec(t);
    if (!m) return {error: /(?:AX|SG)BODY\d/i.test(t) ? 'bad' : 'none'};
    if (m[2] !== '1') return {error: 'newer'};
    const rest = t.slice(m.index + m[0].length);
    if (m[1].toUpperCase() === 'SG') {
      const k = /^([0-9a-f]{8}(?:\.[0-9a-f]{8})*)(?![0-9a-z])(?![.,;:_-]\S)/i.exec(rest);
      return k ? readSG(k[1], table) : {error: 'bad'};
    }
    let sofar = '';
    let said = {error: 'bad'};
    for (const part of rest.trim().split(/\s+/, 80)) {
      const word = /^[0-9a-z-]*/i.exec(part)[0];
      if (!word) break;
      sofar += word;
      const got = readOwn(sofar, table);
      if (got.error !== 'typo' && got.error !== 'bad') return got;
      if (sofar === word || got.error === 'typo') said = got;
      if (word !== part) break;
    }
    return said;
  }

  // Convert between AXBODY1- and SGBODY1- when a slider table is supplied;
  // without a table, decodes and returns structured metadata + lossless inspection info.
  function convert(text, table) {
    const parsed = read(text, table);
    if (parsed.error) return parsed;
    const hasTable = Array.isArray(table) && table.length > 0;
    const result = {
      kind: parsed.kind,
      who: parsed.who,
      name: parsed.name || '',
      hair: parsed.hair || null,
      tattoos: parsed.tattoos || [],
      shape: parsed.shape || {},
      kits: parsed.kits || Object.values(parsed.shape || {}),
      sliderSteps: parsed.sliderSteps || null,
      axCode: '',
      sgCode: '',
      tableRequired: false
    };
    if (parsed.kind === 'ax') {
      result.axCode = hasTable ? make(parsed, table) : String(text).trim().toUpperCase();
      if (hasTable) result.sgCode = makeSG(parsed.shape, table);
      else result.tableRequired = true;
    } else {
      result.sgCode = hasTable ? makeSG(parsed.shape, table) : 'SGBODY1-' + result.kits.join('.');
      if (hasTable) result.axCode = make(parsed, table);
      else result.tableRequired = true;
    }
    return result;
  }

  // Extract all AXBODY1- / SGBODY1- tokens found anywhere inside a message.
  function scanAll(text) {
    if (typeof text !== 'string') return [];
    const src = text.slice(0, 12000);
    const out = [];
    const seen = new Set();
    const sgRe = /\bSGBODY1-[0-9a-f]{8}(?:\.[0-9a-f]{8})*/gi;
    const axRe = /\bAXBODY1-[0-9A-HJ-NP-TV-Z]{1,4}(?:-[0-9A-HJ-NP-TV-Z]{1,4})*/gi;
    let m;
    while ((m = sgRe.exec(src)) !== null) {
      const code = m[0];
      if (!seen.has(code)) { seen.add(code); out.push({kind: 'sg', code}); }
    }
    while ((m = axRe.exec(src)) !== null) {
      const code = m[0].toUpperCase();
      if (!seen.has(code)) { seen.add(code); out.push({kind: 'ax', code}); }
    }
    return out;
  }

  const takes = text => typeof text === 'string' && /(?:AX|SG)BODY\d+-/i.test(text.slice(0, MAX));

  const api = Object.freeze({
    make,
    makeSG,
    read,
    convert,
    scanAll,
    takes,
    count,
    ORDER: Object.freeze(ORDER.slice()),
    KINDS: Object.freeze(KINDS.slice()),
    NAME
  });

  if (typeof window !== 'undefined') {
    window.SaveBenchBodyCode = api;
    window.BodyCode = api;
  }
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
