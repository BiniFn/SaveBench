const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const vm = require('node:vm');
const { createRequire } = require('node:module');

const source = path.join(__dirname, '..');

// Function = Worker Settings Fixture
function fixture(t) {
  const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'garlic-worker-mode-')));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const configPath = path.join(source, 'electron/config.cjs'), configRequire = createRequire(configPath);
  const loadConfig = () => {
    const module = { exports: {} };
    vm.runInNewContext(fs.readFileSync(configPath, 'utf8'), { module, __dirname: path.dirname(configPath),
      require(name) {
        if (name === 'electron') return { app: { isPackaged: true, getPath: () => root } };
        if (name === './paths.cjs') return { defaultDownloads: path.join(root, 'default-library') };
        return configRequire(name);
      },
    }, { filename: configPath });
    return module.exports;
  };
  const config = loadConfig(), mainPath = path.join(source, 'electron/main.cjs'), mainRequire = createRequire(mainPath);
  const handlers = new Map(), context = vm.createContext({ require(name) {
    if (name === 'electron') return { app: { getPath: () => root, getPreferredSystemLanguages: () => ['en'], whenReady: () => ({ then() {} }), on() {} },
      ipcMain: { handle: (name, handler) => handlers.set(name, handler) }, dialog: {}, shell: {} };
    if (name === './config.cjs') return config;
    if (name === './paths.cjs') return { resourceRoot: root, workDir: root, localWorkerElf: '/worker', pythonBin: () => 'python3' };
    if (name === './local_helper.cjs') return { LocalHelper: class {} };
    if (name === './titles.cjs') return { titleName: title => title };
    return mainRequire(name);
  }, __dirname: path.dirname(mainPath), process, console, Buffer, setTimeout, clearTimeout });
  vm.runInContext(fs.readFileSync(mainPath, 'utf8'), context, { filename: mainPath });
  return { root, config, loadConfig, context, handlers, file: path.join(root, 'config.ini') };
}

test('worker mode persists immediately across fresh config loads without replacing other settings', t => {
  const f = fixture(t);
  f.config.saveSettings({ ...f.config.loadSettings(), output: path.join(f.root, 'GT-SAVES'),
    oracleHost: '192.0.2.42', uiLayout: 'evil', workerKey: 'valid-worker-key', workerKeyRevision: 2,
    installationId: 'saved-installation', authorizedUser: 'Saved user', serverUrl: 'https://example.invalid',
    interface: '12', rememberPairing: false });
  const previous = JSON.parse(JSON.stringify(f.loadConfig().loadSettings()));
  const save = f.handlers.get('settings:worker-mode');
  for (const enabled of [false, true, false]) {
    assert.equal(save(null, enabled), enabled);
    const reloaded = JSON.parse(JSON.stringify(f.loadConfig().loadSettings()));
    assert.deepEqual(reloaded, { ...previous, useRemoteOracle: enabled });
    assert.match(fs.readFileSync(f.file, 'utf8'), new RegExp(`^useRemoteOracle=${enabled}$`, 'm'));
  }
  const newer = { ...f.config.loadSettings(), oracleHost: '192.0.2.99', uiLayout: 'chill' };
  f.config.saveSettings(newer);
  save(null, true);
  assert.equal(f.loadConfig().loadSettings().oracleHost, '192.0.2.99');
  assert.equal(f.loadConfig().loadSettings().uiLayout, 'chill');
});

test('worker mode rejects invalid values and leaves active job routing unchanged', t => {
  const f = fixture(t); f.config.saveSettings(f.config.loadSettings());
  const original = fs.readFileSync(f.file), save = f.handlers.get('settings:worker-mode');
  for (const value of [undefined, null, 'false', 'true', 0, 1, {}, []]) {
    assert.throws(() => save(null, value), /local or GarlicWorker/);
    assert.deepEqual(fs.readFileSync(f.file), original);
  }
  f.context.runningJob = { kind: 'download', useRemoteOracle: true, oracleHost: 'already-resolved-route' };
  vm.runInContext('active = runningJob', f.context);
  assert.equal(save(null, false), false);
  assert.equal(vm.runInContext('active === runningJob && active.useRemoteOracle', f.context), true);
  assert.equal(vm.runInContext('active.oracleHost', f.context), 'already-resolved-route');
  assert.equal(f.loadConfig().loadSettings().useRemoteOracle, false);
});

test('older full settings snapshots cannot overwrite the dedicated worker-mode preference', t => {
  const f = fixture(t); f.config.saveSettings(f.config.loadSettings());
  const stale = f.config.loadSettings(), saveMode = f.handlers.get('settings:worker-mode');
  assert.equal(stale.useRemoteOracle, true);
  saveMode(null, false);
  f.handlers.get('settings:set')(null, { ...stale, uiLayout: 'evil', oracleHost: '192.0.2.99' });
  let restored = f.loadConfig().loadSettings();
  assert.equal(restored.useRemoteOracle, false);
  assert.equal(restored.uiLayout, 'evil');
  assert.equal(restored.oracleHost, '192.0.2.99');
  const other = f.config.loadSettings();
  saveMode(null, true);
  f.handlers.get('settings:set')(null, { ...other, output: path.join(f.root, 'new-library') });
  restored = f.loadConfig().loadSettings();
  assert.equal(restored.useRemoteOracle, true);
  assert.equal(restored.output, path.join(f.root, 'new-library'));
});

test('worker-mode preload exposes only the dedicated boolean patch', async () => {
  const exposed = {}, calls = [];
  vm.runInNewContext(fs.readFileSync(path.join(source, 'electron/preload.cjs'), 'utf8'), {
    require: () => ({ contextBridge: { exposeInMainWorld: (name, api) => { exposed[name] = api; } },
      ipcRenderer: { invoke: async (...args) => { calls.push(args); return args[1]; } } }), process,
  });
  assert.equal(await exposed.saveTransfer.setWorkerMode(false), false);
  assert.equal(await exposed.saveTransfer.setWorkerMode(true), true);
  assert.deepEqual(calls, [['settings:worker-mode', false], ['settings:worker-mode', true]]);
});
