const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM, VirtualConsole } = require('jsdom');

const root = path.resolve(__dirname, '..');
const pause = () => new Promise(resolve => setTimeout(resolve, 5));

// Function = Wait For Mode
async function until(condition, message = 'Worker mode did not settle') {
  const deadline = Date.now() + 4000;
  while (!condition()) {
    if (Date.now() >= deadline) assert.fail(message);
    await pause();
  }
}

// Function = Worker Settings Fixture
async function fixture(t, stored = { useRemoteOracle: true }, save) {
  const errors = [], calls = { modes: [], settings: [], close: null };
  const virtualConsole = new VirtualConsole();
  virtualConsole.on('jsdomError', error => errors.push(error.message));
  const dom = new JSDOM(fs.readFileSync(path.join(root, 'electron/index.html'), 'utf8'), {
    url: `file://${path.join(root, 'electron/index.html')}`, runScripts: 'dangerously', resources: 'usable', virtualConsole,
    beforeParse(window) {
      window.eval(fs.readFileSync(path.join(__dirname, 'fixtures/cmp_bridge.js'), 'utf8'));
      const initial = window.saveTransfer.getSettings;
      window.saveTransfer.getSettings = async () => ({ ...await initial(), ...stored });
      window.saveTransfer.saveSettings = async value => { calls.settings.push(value); Object.assign(stored, value); };
      window.saveTransfer.setWorkerMode = async enabled => {
        calls.modes.push(enabled);
        if (save) return save(enabled, stored);
        stored.useRemoteOracle = enabled;
        return enabled;
      };
      const loader = require('../electron/skins.cjs'), skins = path.join(root, 'electron/skins');
      window.saveTransfer.getSkins = async () => loader.loadSkins(skins, '/nonexistent');
      window.saveTransfer.getSkinMascot = async id => loader.getSkinMascot(skins, '/nonexistent', id);
      window.saveTransfer.checkForUpdates = async () => ({ updateAvailable: false });
      const accounts = { accounts: [], selectedId: '', useCurrent: true, displayMode: 'name' };
      window.saveAccounts = Object.fromEntries(['getState', 'add', 'rename', 'remove', 'select', 'setDisplayMode', 'setUseCurrent']
        .map(method => [method, async () => accounts]));
      window.saveAccounts.onBeforeClose = (flush, resume) => { calls.close = flush; calls.resume = resume; };
    },
  });
  t.after(() => dom.window.close());
  await new Promise(resolve => dom.window.addEventListener('load', resolve, { once: true }));
  const { window } = dom, { document } = window, el = id => document.getElementById(id);
  await until(() => el('appVersion').textContent);
  return { window, document, el, stored, calls, errors,
    change(id, enabled) { el(id).checked = enabled; el(id).dispatchEvent(new window.Event('change')); },
  };
}

test('unchecking GarlicWorker persists immediately and a fresh startup restores local mode', async t => {
  const stored = { useRemoteOracle: true, serverUrl: 'https://saved.invalid', oracleHost: '192.168.0.42' };
  const f = await fixture(t, stored);
  f.el('serverUrl').value = 'https://unsaved-draft.invalid';
  f.el('interface').value = 'unsaved-interface';
  f.change('cmpWorker', false);
  assert.equal(f.el('useRemoteOracle').checked, false);
  assert.equal(f.el('oracleHost').disabled, false);
  await until(() => stored.useRemoteOracle === false);
  assert.equal(stored.serverUrl, 'https://saved.invalid');
  assert.equal(stored.interface, undefined);
  assert.equal(f.el('serverUrl').value, 'https://unsaved-draft.invalid');
  assert.equal(f.el('interface').value, 'unsaved-interface');
  assert.deepEqual(f.calls.settings, []);
  const fresh = await fixture(t, stored);
  assert.equal(fresh.el('cmpWorker').checked, false);
  assert.equal(fresh.el('useRemoteOracle').checked, false);
  assert.equal(fresh.el('oracleHost').disabled, false);
  assert.deepEqual(f.errors, []); assert.deepEqual(fresh.errors, []);
});

test('both worker controls share one persisted choice and rapid changes retain user order', async t => {
  const pending = [];
  const f = await fixture(t, { useRemoteOracle: true }, (enabled, stored) => new Promise(resolve => {
    pending.push(() => { stored.useRemoteOracle = enabled; resolve(enabled); });
  }));
  f.change('cmpWorker', false);
  await until(() => pending.length === 1);
  f.change('useRemoteOracle', true);
  f.change('cmpWorker', false);
  assert.equal(f.el('useRemoteOracle').checked, false);
  assert.equal(f.el('cmpWorker').checked, false);
  assert.deepEqual(f.calls.modes, [false]);
  pending.shift()(); await until(() => f.calls.modes.length === 2);
  assert.match(f.el('settingsStatus').textContent, /Saving worker mode/);
  assert.equal(f.el('cmpWorker').checked, false);
  pending.shift()(); await until(() => f.calls.modes.length === 3);
  assert.equal(f.el('useRemoteOracle').checked, false);
  pending.shift()(); await until(() => f.el('settingsStatus').textContent === 'Worker mode saved.');
  assert.deepEqual(f.calls.modes, [false, true, false]);
  assert.equal(f.stored.useRemoteOracle, false);
  assert.deepEqual(f.errors, []);
});

test('failed writes report unsaved mode, retain the intended controls and permit a later retry', async t => {
  let fail = true;
  const f = await fixture(t, { useRemoteOracle: true }, async (enabled, stored) => {
    if (fail) throw new Error('config.ini is locked');
    stored.useRemoteOracle = enabled; return enabled;
  });
  f.change('useRemoteOracle', false);
  await until(() => f.el('settingsStatus').textContent.includes('config.ini is locked'));
  assert.equal(f.el('cmpWorker').checked, false);
  assert.equal(f.el('useRemoteOracle').checked, false);
  assert.equal(f.stored.useRemoteOracle, true);
  assert.match(f.el('log').textContent, /Could not save worker mode/);
  fail = false; f.change('cmpWorker', false);
  await until(() => f.el('settingsStatus').textContent === 'Worker mode saved.');
  assert.equal(f.stored.useRemoteOracle, false);
  assert.deepEqual(f.errors, []);
});

test('an older failed mode write cannot overwrite a newer successful choice', async t => {
  let rejectFirst;
  const f = await fixture(t, { useRemoteOracle: true }, (enabled, stored) => {
    if (!rejectFirst) return new Promise((_resolve, reject) => { rejectFirst = reject; });
    stored.useRemoteOracle = enabled; return enabled;
  });
  f.change('cmpWorker', false); await until(() => rejectFirst);
  f.change('useRemoteOracle', true);
  rejectFirst(new Error('older write failed'));
  await until(() => f.el('settingsStatus').textContent === 'Worker mode saved.');
  assert.equal(f.el('useRemoteOracle').checked, true);
  assert.equal(f.el('cmpWorker').checked, true);
  assert.equal(f.stored.useRemoteOracle, true);
  assert.ok(!f.el('status').textContent.includes('older write failed'));
  assert.deepEqual(f.errors, []);
});

test('close waits for the queued worker choice before allowing the app to exit', async t => {
  let complete;
  const f = await fixture(t, { useRemoteOracle: true }, (enabled, stored) => new Promise(resolve => {
    complete = () => { stored.useRemoteOracle = enabled; resolve(enabled); };
  }));
  f.change('cmpWorker', false); await until(() => complete);
  let closed = false;
  const closing = f.calls.close().then(() => { closed = true; });
  await pause(); assert.equal(closed, false);
  complete(); await closing;
  assert.equal(f.stored.useRemoteOracle, false);
  assert.equal(f.el('cmpWorker').disabled, true);
  assert.deepEqual(f.errors, []);
});

test('reloading other settings does not replace a mode choice that is still being saved', async t => {
  let complete;
  const f = await fixture(t, { useRemoteOracle: true }, (enabled, stored) => new Promise(resolve => {
    complete = () => { stored.useRemoteOracle = enabled; resolve(enabled); };
  }));
  f.change('cmpWorker', false); await until(() => complete);
  await f.window.loadSettings();
  assert.equal(f.el('cmpWorker').checked, false);
  assert.equal(f.el('useRemoteOracle').checked, false);
  complete(); await until(() => f.stored.useRemoteOracle === false);
  assert.deepEqual(f.errors, []);
});

test('Settings Save retries a failed worker choice before reporting all settings saved', async t => {
  let fail = true;
  const f = await fixture(t, { useRemoteOracle: true }, async (enabled, stored) => {
    if (fail) throw new Error('config.ini is locked');
    stored.useRemoteOracle = enabled; return enabled;
  });
  f.change('cmpWorker', false);
  await until(() => f.el('settingsStatus').textContent.includes('config.ini is locked'));
  fail = false;
  f.el('settingsSave').click();
  await until(() => f.el('settingsStatus').textContent === 'Settings saved to config.ini.');
  assert.deepEqual(f.calls.modes, [false, false]);
  assert.equal(f.calls.settings.length, 1);
  assert.equal(f.stored.useRemoteOracle, false);
  assert.equal(f.el('cmpWorker').checked, false);
  assert.deepEqual(f.errors, []);
});

test('Settings Save does not claim success while the worker choice remains unsaved', async t => {
  const f = await fixture(t, { useRemoteOracle: true }, async () => { throw new Error('config.ini is locked'); });
  f.change('cmpWorker', false);
  await until(() => f.el('settingsStatus').textContent.includes('config.ini is locked'));
  f.el('settingsSave').click();
  await until(() => f.el('settingsStatus').textContent.includes('Worker mode was not saved'));
  assert.deepEqual(f.calls.modes, [false, false]);
  assert.equal(f.calls.settings.length, 0);
  assert.equal(f.stored.useRemoteOracle, true);
  assert.equal(f.el('cmpWorker').checked, false);
  assert.deepEqual(f.errors, []);
});

test('an older Settings Save retry cannot overwrite a newer validation error', async t => {
  let attempt = 0, complete;
  const f = await fixture(t, { useRemoteOracle: true }, (enabled, stored) => {
    if (++attempt === 1) return Promise.reject(new Error('config.ini is locked'));
    return new Promise(resolve => { complete = () => { stored.useRemoteOracle = enabled; resolve(enabled); }; });
  });
  f.change('cmpWorker', false);
  await until(() => f.el('settingsStatus').textContent.includes('config.ini is locked'));
  f.el('settingsSave').click();
  f.el('jbFirmwareLimit').value = '13.6';
  f.el('settingsSave').click();
  const validation = f.el('settingsStatus').textContent;
  assert.match(validation, /maximum JB firmware/);
  await until(() => complete);
  assert.equal(f.el('settingsStatus').textContent, validation);
  complete();
  await until(() => f.calls.settings.length === 1);
  assert.equal(f.el('settingsStatus').textContent, validation);
  assert.equal(f.stored.useRemoteOracle, false);
  assert.deepEqual(f.errors, []);
});
