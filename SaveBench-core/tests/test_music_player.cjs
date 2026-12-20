const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../ui/savebench-extras.js'), 'utf8');
const player = source.slice(source.indexOf('  const tracks = ['), source.indexOf('  const libraryMessage'));

test('outside pointer and Escape close the panel', () => {
  const handlers = {};
  let focused = false;
  const inside = {};
  const panel = {
    open: true,
    contains: target => target === inside,
    querySelector: () => ({focus: () => { focused = true; }})
  };
  const document = {addEventListener: (type, handler) => { handlers[type] = handler; }};
  const dismissal = source.slice(source.indexOf('  const playerPanel ='), source.indexOf('  const tracks = ['));
  vm.runInNewContext(dismissal, {document, byId: () => panel});
  handlers.pointerdown({target: inside});
  assert.equal(panel.open, true);
  handlers.pointerdown({target: {}});
  assert.equal(panel.open, false);
  panel.open = true;
  handlers.keydown({key: 'Escape'});
  assert.equal(panel.open, false);
  assert.equal(focused, true);
});

function setup() {
  const elements = new Map(), prefs = new Map();
  class Element {
    constructor() {
      this.events = {}; this.attributes = {}; this.children = []; this.value = '0';
      this.style = {setProperty: (key, value) => { this.style[key] = value; }};
      this.classList = {toggle() {}};
    }
    addEventListener(type, fn) { this.events[type] = fn; }
    setAttribute(key, value) { this.attributes[key] = value; }
    removeAttribute(key) { delete this.attributes[key]; }
    append(...items) { this.children.push(...items); }
    appendChild(item) { this.children.push(item); }
    querySelectorAll() { return this.children.map(item => item.children[0]); }
    fire(type) { this.events[type]?.({target: this}); }
  }
  const byId = id => {
    if (!elements.has(id)) elements.set(id, new Element());
    return elements.get(id);
  };
  let audio;
  class Audio extends Element {
    constructor() { super(); audio = this; this.paused = true; this.currentTime = 0; this.duration = 120; }
    getAttribute(key) { return key === 'src' ? this.src : super.getAttribute?.(key); }
    play() { this.paused = false; this.fire('play'); return Promise.resolve(); }
    pause() { this.paused = true; this.fire('pause'); }
  }
  const document = {createElement: () => new Element(), addEventListener() {}, removeEventListener() {}};
  const localStorage = {getItem: key => prefs.get(key) ?? null, setItem: (key, value) => prefs.set(key, value)};
  vm.runInNewContext(player, {byId, Audio, document, localStorage});
  return {byId, audio, prefs};
}

test('play and pause update the accessible control', () => {
  const {byId, audio} = setup();
  assert.equal(audio.paused, false);
  byId('sb-play').fire('click');
  assert.equal(audio.paused, true);
  assert.equal(byId('sb-play').attributes['aria-label'], 'Play');
});

test('seek and volume controls update audio and preferences', () => {
  const {byId, audio, prefs} = setup();
  audio.fire('loadedmetadata');
  byId('sb-seek').value = '45';
  byId('sb-seek').fire('input');
  byId('sb-seek').fire('change');
  assert.equal(audio.currentTime, 45);
  byId('sb-volume').value = '72';
  byId('sb-volume').fire('input');
  assert.equal(audio.volume, .72);
  assert.equal(prefs.get('savebench-music-volume'), '72');
});

test('repeat persists and restarts the current track', () => {
  const {byId, audio, prefs} = setup();
  const original = audio.src;
  byId('sb-repeat').fire('click');
  audio.currentTime = 120;
  audio.fire('ended');
  assert.equal(audio.currentTime, 0);
  assert.equal(audio.src, original);
  assert.equal(prefs.get('savebench-music-repeat'), 'true');
});
