const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const vm = require('node:vm');
const { EventEmitter } = require('node:events');
const { createRequire } = require('node:module');
const { spawn } = require('node:child_process');

const mainPath = path.join(__dirname, '../electron/main.cjs');
const actualRequire = createRequire(mainPath);

// Function = Wait For Cleanup
async function until(ready) {
  const deadline = Date.now() + 5000;
  while (!ready()) {
    if (Date.now() > deadline) assert.fail('Download cleanup did not finish.');
    await new Promise(resolve => setTimeout(resolve, 5));
  }
}

// Function = Download Fixture
function fixture(t, { writeError = false, realChild = false } = {}) {
  const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'garlic-download-node-')));
  const temporary = path.join(root, 'temp'), userData = path.join(root, 'app');
  fs.mkdirSync(temporary); fs.mkdirSync(userData);
  const library = path.join(root, 'library'); fs.mkdirSync(library);
  const original = path.join(library, 'metadata.db'); fs.writeFileSync(original, 'user-legacy-database');
  const children = [], handlers = new Map(), events = [];
  const context = vm.createContext({ require(name) {
    if (name === 'electron') return { app: { getPath: name => name === 'temp' ? temporary : userData,
      getPreferredSystemLanguages: () => ['en'], whenReady: () => ({ then() {} }), on() {} },
    ipcMain: { handle: (name, handler) => handlers.set(name, handler) }, dialog: {}, shell: {} };
    if (name === './config.cjs') return { loadSettings: () => ({ output: library }), saveSettings() {} };
    if (name === './paths.cjs') return { resourceRoot: root, workDir: root, localWorkerElf: '/worker', pythonBin: () => 'fixture-python' };
    if (name === './local_helper.cjs') return { LocalHelper: class { async ensureTransfer() {} async shutdown() {} } };
    if (name === './titles.cjs') return { titleName: title => title };
    if (name === 'node:child_process') return { spawn(command, args, options) {
      let child;
      if (realChild) {
        const script = 'import json,os,tempfile,time\nfrom pathlib import Path\nwith tempfile.TemporaryDirectory(prefix="garlic-download-",dir=os.environ["DT_DOWNLOAD_SESSION_ROOT"]) as stage:\n Path(stage,"metadata.db").write_text("original-console-db")\n print(json.dumps({"type":"ready","users":[]}),flush=True)\n time.sleep(120)\n';
        child = spawn(process.platform === 'win32' ? 'python' : 'python3', ['-u', '-c', script], options);
      } else {
        child = new EventEmitter(); child.stdout = new EventEmitter(); child.stderr = new EventEmitter();
        child.stdin = new EventEmitter(); child.stdin.writes = [];
        child.stdin.write = data => { if (writeError) throw new Error('download input closed'); child.stdin.writes.push(data); };
        child.stdin.end = () => {}; child.exitCode = null;
        child.kill = () => { child.killed = true; };
      }
      child.settings = options; children.push(child); return child;
    } };
    return actualRequire(name);
  }, __dirname: path.dirname(mainPath), process, Buffer, console, setTimeout, clearTimeout });
  vm.runInContext(fs.readFileSync(mainPath, 'utf8'), context, { filename: mainPath });
  context.appWindow = { isDestroyed: () => false,
    webContents: { isDestroyed: () => false, send: (_channel, event) => events.push(event) } };
  vm.runInContext('window = appWindow', context);
  t.after(async () => {
    for (const child of children) if (child.pid && child.exitCode === null && !child.signalCode) {
      const closed = new Promise(resolve => child.once('close', resolve));
      child.kill(); await closed;
    }
    fs.rmSync(root, { recursive: true, force: true });
  });
  const options = { consoleManifest: true, profileRoot: library, libraryRoot: library, hostId: 'AABBCCDDEEFF',
    systemVersion: '13600000', accountId: '0102030405060708', useRemoteOracle: false, oracleHost: '192.0.2.42',
    _downloadSessionRoot: library };
  return { root, temporary, library, original, context, children, handlers, events, options };
}

test('download staging stays through active batches and is removed after the backend closes', async t => {
  const f = fixture(t); f.context.startDownload(f.options);
  await until(() => f.children.length === 1);
  const child = f.children[0], stage = child.settings.env.DT_DOWNLOAD_SESSION_ROOT;
  assert.equal(path.dirname(stage), f.temporary);
  assert.notEqual(stage, f.library);
  assert.equal(Object.hasOwn(JSON.parse(child.stdin.writes[0]), '_downloadSessionRoot'), false);
  fs.writeFileSync(path.join(stage, 'metadata.db'), 'session-console-database');
  child.stdout.emit('data', JSON.stringify({ type: 'ready', users: [] }) + '\n');
  child.stdout.emit('data', JSON.stringify({ type: 'downloaded', entryIds: [1] }) + '\n');
  child.stdout.emit('data', JSON.stringify({ type: 'ready', users: [] }) + '\n');
  assert.equal(fs.existsSync(stage), true);
  f.handlers.get('transfer:finish')();
  assert.deepEqual(JSON.parse(child.stdin.writes.at(-1)), { action: 'finish' });
  child.stdout.emit('data', JSON.stringify({ type: 'done' }) + '\n');
  assert.equal(fs.existsSync(stage), true);
  child.emit('close', 0);
  await until(() => !fs.existsSync(stage));
  assert.equal(fs.readFileSync(f.original, 'utf8'), 'user-legacy-database');
});

test('cancel and child errors retain owned staging until the child closes', async t => {
  for (const failure of [false, true]) {
    const f = fixture(t); f.context.startDownload(f.options);
    await until(() => f.children.length === 1);
    const child = f.children[0], stage = child.settings.env.DT_DOWNLOAD_SESSION_ROOT;
    if (failure) child.emit('error', new Error('could not launch backend'));
    else f.context.stopActive();
    assert.equal(child.killed, true);
    assert.equal(fs.existsSync(stage), true);
    child.emit('close', 1);
    await until(() => !fs.existsSync(stage));
    assert.equal(fs.readFileSync(f.original, 'utf8'), 'user-legacy-database');
  }
});

test('a failed initial write still has a backend-close cleanup listener', async t => {
  const f = fixture(t, { writeError: true }); f.context.startDownload(f.options);
  await until(() => f.events.some(event => event.type === 'error'));
  const child = f.children[0], stage = child.settings.env.DT_DOWNLOAD_SESSION_ROOT;
  assert.equal(child.killed, true);
  assert.equal(fs.existsSync(stage), true);
  child.emit('close', 1);
  await until(() => !fs.existsSync(stage));
});

test('approved app close waits for the canceled backend and its owned staging cleanup', async t => {
  const f = fixture(t); f.context.startDownload(f.options);
  await until(() => f.children.length === 1);
  const child = f.children[0], stage = child.settings.env.DT_DOWNLOAD_SESSION_ROOT;
  let closed = false;
  const closing = f.context.closeLocalServices().then(() => { closed = true; });
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(child.killed, true);
  assert.equal(closed, false);
  assert.equal(fs.existsSync(stage), true);
  child.emit('close', 1);
  await closing;
  assert.equal(fs.existsSync(stage), false);
  assert.equal(fs.readFileSync(f.original, 'utf8'), 'user-legacy-database');
});

test('a forcibly terminated Python backend cannot leave its original database behind', async t => {
  const f = fixture(t, { realChild: true }); f.context.startDownload(f.options);
  await until(() => f.events.some(event => event.type === 'ready'));
  const child = f.children[0], stage = child.settings.env.DT_DOWNLOAD_SESSION_ROOT;
  assert.equal(fs.readdirSync(stage).length, 1);
  assert.equal(fs.readFileSync(path.join(stage, fs.readdirSync(stage)[0], 'metadata.db'), 'utf8'), 'original-console-db');
  f.context.stopActive();
  await until(() => !fs.existsSync(stage));
  assert.ok(child.exitCode !== null || child.signalCode);
  assert.equal(fs.readFileSync(f.original, 'utf8'), 'user-legacy-database');
});
