const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const vm = require('node:vm');
const { EventEmitter } = require('node:events');
const { createRequire } = require('node:module');

const mainPath = path.join(__dirname, '../electron/main.cjs');
const requireMain = createRequire(mainPath), accountId = '0102030405060708';
const pause = () => new Promise(resolve => setTimeout(resolve, 5));

// Function = Wait For Child
async function until(condition) {
  const end = Date.now() + 3000;
  while (!condition()) { if (Date.now() > end) assert.fail('Storage child did not settle'); await pause(); }
}

// Function = Upload Fixture
function fixture(t) {
  const directory = fs.realpathSync.native(fs.mkdtempSync(path.join(os.tmpdir(), 'garlic-storage-upload-')));
  t.after(() => fs.rmSync(directory, { recursive: true, force: true }));
  const libraryRoot = path.join(directory, 'library'), root = path.join(libraryRoot, 'Saves');
  const userData = path.join(directory, 'app'), handle = path.join(libraryRoot, 'Transfer-Metadata', 'AABBCCDDEEFF');
  fs.mkdirSync(userData); fs.mkdirSync(handle, { recursive: true });
  for (const title of ['PPSA12345', 'CUSA54321']) {
    const folder = path.join(root, accountId, title); fs.mkdirSync(folder, { recursive: true });
    fs.writeFileSync(path.join(folder, 'sdimg_DATA'), title);
    if (title.startsWith('CUSA')) fs.writeFileSync(path.join(folder, 'DATA.bin'), 'sealed-key');
  }
  const metadata = path.join(handle, 'manifest.json');
  fs.writeFileSync(metadata, JSON.stringify({ format: 'garlic-console-manifest', version: 1, consoleId: 'AABBCCDDEEFF',
    users: {}, saves: {}, deviceInfo: [] }));
  let settings = { output: libraryRoot, uiLanguage: 'en' };
  const children = [], handlers = new Map(), events = [];
  const context = vm.createContext({ require(name) {
    if (name === 'electron') return { app: { getPath: () => userData, getPreferredSystemLanguages: () => ['en'], whenReady: () => ({ then() {} }), on() {} },
      ipcMain: { handle: (channel, handler) => handlers.set(channel, handler) }, dialog: {}, shell: {} };
    if (name === './config.cjs') return { loadSettings: () => ({ ...settings }), saveSettings: value => { settings = { ...settings, ...value }; } };
    if (name === './paths.cjs') return { resourceRoot: directory, localWorkerElf: '/worker', workDir: directory, pythonBin: () => 'fixture-python' };
    if (name === './titles.cjs') return { titleName: title => title };
    if (name === './local_helper.cjs') return { LocalHelper: class { ensureTransfer() {} ensure() {} shutdown() {} } };
    if (name === 'node:child_process') return { spawn(_command, args) {
      const child = new EventEmitter(); child.args = args; child.stdout = new EventEmitter(); child.stderr = new EventEmitter();
      child.stdin = { write() {}, end() {}, writable: true }; child.kill = () => { child.killed = true; };
      children.push(child); return child;
    } };
    return requireMain(name);
  }, __dirname: path.dirname(mainPath), process, console, Buffer, setTimeout, clearTimeout });
  vm.runInContext(fs.readFileSync(mainPath, 'utf8'), context);
  context.appWindow = { isDestroyed: () => false, webContents: { isDestroyed: () => false, send: (_channel, event) => events.push(event) } };
  vm.runInContext('window = appWindow', context);
  const options = { storage: true, consoleManifest: true, hostId: 'AABBCCDDEEFF', libraryRoot, profileRoot: libraryRoot,
    storageRoot: root, assets: root, output: handle, metadata, userId: '22aabbcc', userName: 'Owner',
    entryIds: [`${accountId}/PPSA12345`, `${accountId}/CUSA54321`], uploadKind: 'save', useRemoteOracle: false, oracleHost: '192.0.2.42' };
  return { directory, libraryRoot, root, userData, metadata, context, handlers, events, children, options };
}

test('shared upload stages a string-ID selection file instead of a long numeric command line', async t => {
  const f = fixture(t);
  f.context.startUpload({ ...f.options });
  assert.equal(f.children.length, 1);
  const args = f.children[0].args;
  assert.equal(args[args.indexOf('--storage-root') + 1], f.libraryRoot);
  const selection = args[args.indexOf('--storage-selection') + 1];
  assert.deepEqual(JSON.parse(fs.readFileSync(selection, 'utf8')), f.options.entryIds);
  assert.equal(args.includes('--entry-id'), false);
  assert.equal(args[args.indexOf('--assets') + 1], f.root);
  f.context.stopActive();
  assert.equal(fs.existsSync(selection), true);
  f.children[0].emit('close', 0);
  await until(() => !fs.existsSync(selection));
  assert.equal(fs.readFileSync(path.join(f.root, accountId, 'PPSA12345', 'sdimg_DATA'), 'utf8'), 'PPSA12345');
});

test('a stale upload confirmation cannot retarget identical save keys in a different storage folder', async t => {
  const f = fixture(t);
  const other = path.join(f.directory, 'other'); fs.mkdirSync(path.join(other, 'Saves'), { recursive: true });
  f.handlers.get('settings:set')(null, { output: other, uiLanguage: 'en' });
  f.context.startUpload({ ...f.options });
  await until(() => f.events.some(event => event.type === 'error'));
  assert.equal(f.children.length, 0);
  assert.match(f.events.find(event => event.type === 'error').message, /Save storage changed/);
  assert.equal(vm.runInContext('active', f.context), null);
});

test('receiving profile inventory preserves shared string IDs and the matching account ID', async t => {
  const f = fixture(t);
  const pending = f.handlers.get('transfer:inventory')(null, { metadata: f.metadata, storage: true });
  await until(() => f.children.length === 2);
  const users = f.children.find(child => child.args.includes('poc.dt_console_manifest'));
  const validation = f.children.find(child => child.args.includes('poc.dt_storage'));
  users.stdout.emit('data', JSON.stringify({ users: [{ id: '22aabbcc', accountId, name: 'Owner' }] })); users.emit('close', 0);
  validation.stdout.emit('data', JSON.stringify({ entryIds: f.options.entryIds, warnings: [] })); validation.emit('close', 0);
  const inventory = await pending;
  assert.equal(inventory.root, f.root);
  assert.deepEqual(inventory.entries.map(entry => entry.id).sort(), [...f.options.entryIds].sort());
  assert.ok(inventory.entries.every(entry => entry.storage && entry.accountId === accountId && entry.downloaded));
  assert.equal(inventory.users[0].id, '22aabbcc');
});

// Function = Local Image
function localImage(marker = 0) {
  const image = Buffer.alloc(0x900, marker); image[0] = 0xff; image.write('pfsSKKey', 0x800);
  return image;
}

test('storage inventory exposes LocalFolder as a separate source and validates its file actions without account metadata', async t => {
  const f = fixture(t), folder = path.join(f.root, 'LocalFolder', 'PPSA99999');
  fs.mkdirSync(folder, { recursive: true }); fs.writeFileSync(path.join(folder, 'sdimg_LOCAL'), localImage());
  const pending = f.handlers.get('storage:inventory')();
  await until(() => f.children.length === 1);
  f.children[0].stdout.emit('data', JSON.stringify({ entryIds: f.options.entryIds, warnings: [] }));
  f.children[0].emit('close', 0);
  const inventory = await pending, local = inventory.entries.find(entry => entry.localSource === 'localfolder');
  assert.ok(inventory.users.some(user => user.id === 'localfolder' && user.name === 'LocalFolder'));
  assert.equal(local.owner, 'localfolder'); assert.equal(local.accountId, undefined); assert.equal(local.storage, false);
  f.context.localId = local.id; f.context.expectedRoot = f.root;
  const inputs = await vm.runInContext('withStorage(() => localFolder.inputs(localId, "sdimg_LOCAL"), localId, expectedRoot)', f.context);
  assert.deepEqual([...inputs], [path.join(folder, 'sdimg_LOCAL')]);
  assert.equal(f.children.length, 1);
  f.context.localId = 'LocalFolder/../../outside';
  await assert.rejects(vm.runInContext('withStorage(() => localFolder.inputs(localId, "outside"), localId, expectedRoot)', f.context), /unavailable/);
  assert.equal(f.children.length, 1);
});

test('LocalFolder IDs cannot be used directly to generate upload ownership metadata', async t => {
  const f = fixture(t);
  f.context.startUpload({ ...f.options, entryIds: ['LocalFolder/random.zip'] });
  await until(() => f.events.some(event => event.type === 'error'));
  assert.equal(f.children.length, 0);
  assert.match(f.events.find(event => event.type === 'error').message, /Decrypt and resign LocalFolder/);
});

test('an invalid LocalFolder reports a warning without hiding readable account saves', async t => {
  const f = fixture(t);
  fs.writeFileSync(path.join(f.root, 'LocalFolder'), 'not a directory');
  const pending = f.handlers.get('storage:inventory')();
  await until(() => f.children.length === 1);
  f.children[0].stdout.emit('data', JSON.stringify({ entryIds: f.options.entryIds, warnings: [] }));
  f.children[0].emit('close', 0);
  const inventory = await pending;
  assert.equal(inventory.entries.length, 2);
  assert.ok(inventory.users.some(user => user.id === 'localfolder'));
  assert.match(inventory.warnings.join('\n'), /Could not read LocalFolder/);
});
