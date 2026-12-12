const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const vm = require('node:vm');
const { createRequire } = require('node:module');

// Function = Privacy Settings Fixture
function fixture(t) {
  const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'garlic-youtube-settings-')));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const source = path.resolve(__dirname, '..'), configPath = path.join(source, 'electron/config.cjs');
  const configRequire = createRequire(configPath);
  const load = () => {
    const module = { exports: {} };
    vm.runInNewContext(fs.readFileSync(configPath, 'utf8'), { module, __dirname: path.dirname(configPath), require(name) {
      if (name === 'electron') return { app: { isPackaged: true, getPath: () => root } };
      if (name === './paths.cjs') return { defaultDownloads: path.join(root, 'Saves') };
      return configRequire(name);
    } }, { filename: configPath });
    return module.exports;
  };
  const config = load(), mainPath = path.join(source, 'electron/main.cjs'), mainRequire = createRequire(mainPath);
  const handlers = new Map(), loads = [];
  const context = vm.createContext({ __dirname: path.dirname(mainPath), process, console, Buffer, setTimeout, clearTimeout,
    fakeWindow: { loadFile: async (file, options) => loads.push({ file, options }) }, require(name) {
      if (name === 'electron') return { app: { getPath: () => root, getPreferredSystemLanguages: () => ['en'], whenReady: () => ({ then() {} }), on() {} },
        ipcMain: { handle: (name, handler) => handlers.set(name, handler) }, dialog: {}, shell: {} };
      if (name === './config.cjs') return config;
      if (name === './paths.cjs') return { resourceRoot: source, workDir: source, localWorkerElf: '', pythonBin: () => 'python3' };
      if (name === './titles.cjs') return { titleName: title => title };
      return mainRequire(name);
    } });
  vm.runInContext(fs.readFileSync(mainPath, 'utf8'), context, { filename: mainPath });
  vm.runInContext('window = fakeWindow', context);
  return { root, file: path.join(root, 'config.ini'), config, load, handlers, context, loads };
}

test('Privacy mode persists immediately and older settings forms cannot turn it off', t => {
  const f = fixture(t);
  assert.equal(f.config.loadSettings().youtubeMode, false);
  f.config.saveSettings({ ...f.config.loadSettings(), oracleHost: '192.0.2.42', serverUrl: 'https://example.invalid' });
  const stale = f.config.loadSettings();
  const set = f.handlers.get('settings:youtube-mode');
  assert.equal(set(null, true), true);
  assert.equal(f.load().loadSettings().youtubeMode, true);
  f.handlers.get('settings:set')(null, { ...stale, uiLayout: 'classic' });
  let restored = f.load().loadSettings();
  assert.equal(restored.youtubeMode, true);
  assert.equal(restored.uiLayout, 'classic');
  assert.equal(restored.oracleHost, '192.0.2.42');
  assert.equal(restored.serverUrl, 'https://example.invalid');
  const omitted = { ...restored }; delete omitted.youtubeMode;
  f.config.saveSettings(omitted);
  assert.equal(f.load().loadSettings().youtubeMode, true);
  assert.equal(set(null, false), false);
  restored = f.load().loadSettings();
  assert.equal(restored.youtubeMode, false);
  assert.match(fs.readFileSync(f.file, 'utf8'), /^youtubeMode=false$/m);
});

test('privacy patches reject non-booleans without changing configuration or job routing', t => {
  const f = fixture(t); f.config.saveSettings(f.config.loadSettings());
  const before = fs.readFileSync(f.file);
  for (const value of [undefined, null, 0, 1, 'true', 'false', {}, []]) {
    assert.throws(() => f.handlers.get('settings:youtube-mode')(null, value), /Privacy/);
    assert.deepEqual(fs.readFileSync(f.file), before);
  }
  assert.throws(() => f.config.saveSettings({ ...f.config.loadSettings(), youtubeMode: 'false' }), /Privacy/);
  assert.deepEqual(fs.readFileSync(f.file), before);
  f.context.runningJob = { kind: 'download', useRemoteOracle: false, oracleHost: '192.0.2.42' };
  vm.runInContext('active = runningJob', f.context);
  f.handlers.get('settings:youtube-mode')(null, true);
  assert.equal(vm.runInContext('active === runningJob && active.oracleHost', f.context), '192.0.2.42');
  assert.equal(vm.runInContext('active.useRemoteOracle', f.context), false);
});

test('every interface load carries the saved privacy flag before the page renders', async t => {
  const f = fixture(t), set = f.handlers.get('settings:youtube-mode');
  for (const enabled of [false, true, false]) {
    set(null, enabled);
    await vm.runInContext('loadInterface("en", "library")', f.context);
    const request = f.loads.at(-1);
    assert.equal(request.file, path.join(__dirname, '../electron/index.html'));
    assert.equal(request.options.query.youtubeMode, enabled ? '1' : '0');
    assert.equal(request.options.query.language, 'en');
    assert.equal(request.options.query.page, 'library');
  }
});
