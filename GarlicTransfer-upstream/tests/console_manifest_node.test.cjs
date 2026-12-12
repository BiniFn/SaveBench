const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const vm = require('node:vm');
const { EventEmitter } = require('node:events');
const { createRequire } = require('node:module');
const { spawnSync } = require('node:child_process');
const { createHash } = require('node:crypto');
const layout = require('../electron/download_layout.cjs');
const folders = require('../electron/folder_paths.js');
const mainPath = path.join(__dirname, '../electron/main.cjs');
const originalRequire = createRequire(mainPath);
const tick = () => new Promise(resolve => setImmediate(resolve));

// Function = Wait For Cleanup
async function removed(filename) {
  const deadline = Date.now() + 3000;
  while (fs.existsSync(filename)) {
    if (Date.now() > deadline) assert.fail('Upload staging was not removed.');
    await tick();
  }
}

// Function = Manifest Fixture
function fixture(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'garlic-manifest-node-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const handle = folders.consoleProfilePath(root, 'AABBCCDDEEFF');
  fs.mkdirSync(handle, { recursive: true });
  const relativePath = 'Saves/0102030405060708/PPSA12345/sdimg_DATA';
  const save = path.join(root, ...relativePath.split('/'));
  fs.mkdirSync(path.dirname(save), { recursive: true }); fs.writeFileSync(save, 'encrypted-save');
  const id = (createHash('sha256').update('0102030405060708:PPSA12345:savedata_prospero', 'ascii').digest().readUInt32LE(0) & 0x7fffffff) || 1;
  const document = { format: 'garlic-console-manifest', version: 2, consoleId: 'AABBCCDDEEFF', deviceInfo: [],
    users: { aabbccdd: { userId: 'aabbccdd', accountId: '0102030405060708', userInfo: {}, registry: {} } } };
  const manifest = path.join(handle, 'manifest.json');
  const write = () => fs.writeFileSync(manifest, JSON.stringify(document)); write();
  return { root, handle, save, manifest, document, write, id };
}

// Function = Python Inventory
function pythonInventory(handle) {
  const result = spawnSync(process.platform === 'win32' ? 'python' : 'python3', ['-c',
    'import json,sys; from poc.dt_console_manifest import manifest_inventory; print(json.dumps(manifest_inventory(sys.argv[1])))', handle],
  { cwd: path.join(__dirname, '..'), encoding: 'utf8', timeout: 10000 });
  assert.equal(result.status, 0, result.stderr || result.stdout);
  return JSON.parse(result.stdout.trim());
}

test('console manifests resolve account save files without per-entry metadata', t => {
  const f = fixture(t);
  assert.equal(layout.profileMetadata(f.handle), f.manifest);
  assert.equal(layout.localSaveFile(f.handle, f.id, 'sdimg_DATA'), f.save);
  assert.equal(layout.localSaveFile(f.manifest, f.id, 'sdimg_DATA'), f.save);
  assert.equal(layout.readManifestEntry(f.handle, f.id).files[0].path,
    '/user/home/aabbccdd/savedata_prospero/PPSA12345/sdimg_DATA');
  assert.deepEqual(fs.readdirSync(f.handle), ['manifest.json']);
  assert.deepEqual(fs.readdirSync(path.dirname(f.save)), ['sdimg_DATA']);
  assert.equal(folders.otherDataPath(f.handle, 'Backups'), path.join(f.root, 'Other Needed Data', 'Backups'));
  assert.equal(folders.consoleManifestPath('D:\\', 'aabbccddeeff'), 'D:\\Transfer-Metadata\\AABBCCDDEEFF\\manifest.json');
  assert.equal(folders.otherDataPath('D:\\Transfer-Metadata\\AABBCCDDEEFF', 'Backups'), 'D:\\Other Needed Data\\Backups');
  assert.throws(() => folders.consoleProfilePath(f.root, '../bad'), /console ID/);
});

test('profile-only manifests ignore obsolete save catalogues and reject invalid profiles', t => {
  const f = fixture(t), before = fs.readFileSync(f.manifest, 'utf8');
  assert.equal(layout.consoleManifest(f.handle).document.version, 2);
  assert.equal(Object.hasOwn(layout.consoleManifest(f.handle).document, 'saves'), false);
  assert.equal(fs.readFileSync(f.manifest, 'utf8'), before);
  f.document.version = 1;
  f.document.saves = { [f.id]: { id: f.id, complete: false, files: [
    { file: 'sdimg_MISSING', relativePath: 'Saves/9999999999999999/PPSA12345/../../outside' },
  ] } }; f.write();
  assert.equal(layout.localSaveFile(f.handle, f.id, 'sdimg_DATA'), f.save);
  assert.equal(Object.hasOwn(layout.consoleManifest(f.handle).document, 'saves'), false);
  f.document.saves = 'obsolete'; f.write();
  assert.equal(layout.localSaveFile(f.handle, f.id, 'sdimg_DATA'), f.save);
  f.document.version = 3; f.write();
  assert.throws(() => layout.localSaveFile(f.handle, f.id, 'sdimg_DATA'), /Unsupported/);
  f.document.version = 2; f.document.users = []; f.write();
  assert.throws(() => layout.localSaveFile(f.handle, f.id, 'sdimg_DATA'), /Invalid/);
});

test('manifest lookup does not follow save or manifest links', { skip: process.platform === 'win32' }, t => {
  const f = fixture(t), outside = path.join(f.root, 'outside'); fs.writeFileSync(outside, 'outside');
  fs.unlinkSync(f.save); fs.symlinkSync(outside, f.save);
  assert.throws(() => layout.localSaveFile(f.handle, f.id, 'sdimg_DATA'), /missing|links/);
  fs.unlinkSync(f.manifest); fs.symlinkSync(outside, f.manifest);
  assert.throws(() => layout.localSaveFile(f.handle, f.id, 'sdimg_DATA'), /links/);
});

test('the save editor discovers current companion files without a saved catalogue', async t => {
  const f = fixture(t), handlers = new Map();
  require('../electron/save_editor.cjs').registerSaveEditor({
    ipcMain: { handle: (name, fn) => handlers.set(name, fn) }, app: { getPath: () => f.root }, dialog: {}, shell: {},
    python: 'python3', resourceRoot: f.root, workDir: f.root,
  });
  const options = { assets: f.handle, entryId: f.id, filename: 'sdimg_DATA' };
  const files = handlers.get('save-editor:local-file');
  assert.deepEqual(await files(null, options), [f.save]);
  const companion = `${f.save}.bin`; fs.writeFileSync(companion, 'key');
  assert.deepEqual(await files(null, options), [f.save, companion]);
  if (process.platform !== 'win32') {
    fs.unlinkSync(companion); fs.symlinkSync(path.join(f.root, 'outside-key'), companion);
    fs.writeFileSync(path.join(f.root, 'outside-key'), 'outside-key');
    assert.deepEqual(await files(null, options), [f.save]);
  }
});

test('ready account folders use the same IDs and file selection in Python and the editor', t => {
  const f = fixture(t); f.document.saves = {}; f.write();
  for (const name of ['notes.txt', 'sdimg_DATA.part', 'sdimg_DATA.backup-old']) fs.writeFileSync(path.join(path.dirname(f.save), name), 'ignored');
  const ps4 = path.join(f.root, 'Saves', '0102030405060708', 'CUSA12345'); fs.mkdirSync(ps4);
  fs.writeFileSync(path.join(ps4, 'SAVE'), 'ps4-save'); fs.writeFileSync(path.join(ps4, 'SAVE.bin'), 'sealed-key');
  const inbox = path.join(f.root, 'Saves', 'Resign', 'PPSA99999'); fs.mkdirSync(inbox, { recursive: true });
  fs.writeFileSync(path.join(inbox, 'sdimg_PENDING'), 'pending');
  const unknown = path.join(f.root, 'Saves', '9999999999999999', 'PPSA99999'); fs.mkdirSync(unknown, { recursive: true });
  fs.writeFileSync(path.join(unknown, 'sdimg_UNKNOWN'), 'unknown');
  const inventory = pythonInventory(f.handle);
  assert.equal(inventory.entries.length, 2);
  for (const entry of inventory.entries) {
    const files = layout.readManifestEntry(f.handle, entry.id).files;
    assert.deepEqual(files.map(file => file.file).sort(), entry.files.map(file => file.file).sort());
    for (const file of files) assert.equal(layout.localSaveFile(f.handle, entry.id, file.file), path.join(f.root, ...file.relativePath.split('/')));
  }
  assert.deepEqual(fs.readdirSync(f.handle), ['manifest.json']);
});

test('current folder files replace obsolete completion and required-file records', t => {
  const f = fixture(t), id = f.id;
  f.document.version = 1;
  f.document.saves = { [id]: { id, userId: 'aabbccdd', accountId: '0102030405060708', titleId: 'PPSA12345',
    saveType: 'savedata_prospero', complete: false,
    files: [{ file: 'sdimg_REQUIRED', relativePath: 'Saves/0102030405060708/PPSA12345/sdimg_REQUIRED' }] } }; f.write();
  const before = fs.readFileSync(f.manifest, 'utf8');
  assert.equal(layout.localSaveFile(f.handle, id, 'sdimg_DATA'), f.save);
  assert.equal(pythonInventory(f.handle).entries.length, 1);
  const added = path.join(path.dirname(f.save), 'sdimg_NEW'); fs.writeFileSync(added, 'newly-resigned');
  assert.equal(pythonInventory(f.handle).entries[0].files.length, 2);
  assert.equal(layout.localSaveFile(f.handle, id, 'sdimg_NEW'), added);
  fs.unlinkSync(f.save);
  assert.deepEqual(layout.readManifestEntry(f.handle, id).files.map(file => file.file), ['sdimg_NEW']);
  assert.equal(fs.readFileSync(f.manifest, 'utf8'), before);
});

test('numeric profile views match canonical mixed-case folders and reject missing PS4 companions', t => {
  const f = fixture(t), account = path.dirname(path.dirname(f.save));
  const accountId = '0a1b2c3d4e5f6071';
  f.document.users.aabbccdd.accountId = accountId; f.write();
  const id = (createHash('sha256').update(`${accountId}:PPSA12345:savedata_prospero`, 'ascii').digest().readUInt32LE(0) & 0x7fffffff) || 1;
  const upper = path.join(path.dirname(account), accountId.toUpperCase());
  fs.renameSync(account, upper);
  const game = path.join(upper, 'ppsa12345'), intermediate = path.join(upper, 'renaming');
  fs.renameSync(path.join(upper, 'PPSA12345'), intermediate); fs.renameSync(intermediate, game);
  assert.equal(layout.localSaveFile(f.handle, id, 'sdimg_DATA'), path.join(game, 'sdimg_DATA'));
  const ps4 = path.join(upper, 'cusa12345'); fs.mkdirSync(ps4);
  fs.writeFileSync(path.join(ps4, 'sdimg_DATA'), 'image'); fs.writeFileSync(path.join(ps4, 'DATA.bin'), 'key');
  const inventory = pythonInventory(f.handle);
  assert.equal(inventory.entries.length, 2);
  const entry = inventory.entries.find(item => item.title === 'CUSA12345');
  assert.ok(entry);
  assert.deepEqual(new Set(layout.readManifestEntry(f.handle, entry.id).files.map(file => file.file)), new Set(['sdimg_DATA', 'DATA.bin']));
  fs.unlinkSync(path.join(ps4, 'DATA.bin'));
  assert.equal(pythonInventory(f.handle).entries.length, 1);
  assert.throws(() => layout.readManifestEntry(f.handle, entry.id), /incomplete|missing/);
});

// Function = Transfer Fixture
function mainFixture(t) {
  const f = fixture(t), children = [], handlers = new Map();
  const context = vm.createContext({
    require(name) {
      if (name === 'electron') return { app: { getPath: () => f.root, whenReady: () => ({ then() {} }), on() {} },
        ipcMain: { handle: (name, fn) => handlers.set(name, fn) }, dialog: {}, shell: {} };
      if (name === 'node:child_process') return { spawn(command, args, options) {
        const child = new EventEmitter(); Object.assign(child, { command, args, options, exitCode: null,
          stdout: new EventEmitter(), stderr: new EventEmitter(), stdin: { writable: true, write() {}, end() {} } });
        child.kill = () => { child.killed = true; }; children.push(child); return child;
      } };
      if (name === './paths.cjs') return { resourceRoot: f.root, workDir: f.root, localWorkerElf: '/worker.elf', pythonBin: () => 'fixture-python' };
      if (name === './local_helper.cjs') return { LocalHelper: class { async ensureTransfer() {} } };
      if (name === './config.cjs') return { loadSettings() {}, saveSettings() {} };
      if (name === './titles.cjs') return { titleName: title => title };
      return originalRequire(name);
    }, __dirname: path.dirname(mainPath), process, Buffer, console, setTimeout, clearTimeout,
  });
  vm.runInContext(fs.readFileSync(mainPath, 'utf8'), context, { filename: mainPath });
  const options = { output: f.handle, assets: f.handle, metadata: f.manifest, consoleManifest: true,
    hostId: 'AABBCCDDEEFF', systemVersion: '13600000', userId: 'aabbccdd', userName: 'Demo', entryIds: [f.id],
    oracleHost: '192.0.2.4', useRemoteOracle: false };
  return { ...f, context, children, handlers, options };
}

test('new uploads stage fresh metadata and release it after the source process closes', async t => {
  const f = mainFixture(t);
  f.context.startUpload({ ...f.options });
  const preparation = f.children[0];
  assert.ok(preparation.args.includes('--console-manifest'));
  const metadata = preparation.args[preparation.args.indexOf('--output') + 1], stage = path.dirname(metadata);
  assert.notEqual(stage, f.handle); assert.ok(fs.existsSync(stage));
  preparation.emit('close', 0); await tick();
  const source = f.children[1];
  const environment = source.command === 'pkexec' ? Object.fromEntries(source.args.filter(arg => /^DT_/.test(arg)).map(arg => {
    const at = arg.indexOf('='); return [arg.slice(0, at), arg.slice(at + 1)];
  })) : source.options.env;
  assert.equal(environment.DT_ASSETS, path.join(stage, 'assets'));
  assert.equal(environment.DT_USER_REGISTRY, path.join(stage, 'user-registry.json'));
  f.context.stopActive(); assert.ok(fs.existsSync(stage));
  source.emit('close', 1); await removed(stage);
  assert.equal(fs.existsSync(stage), false);
  assert.equal(fs.readFileSync(f.save, 'utf8'), 'encrypted-save');
  assert.deepEqual(fs.readdirSync(f.handle), ['manifest.json']);
});

test('canceling preparation keeps the stage until its child closes and wrong console profiles are refused', async t => {
  const f = mainFixture(t);
  f.context.startUpload({ ...f.options });
  const preparation = f.children[0], stage = path.dirname(preparation.args[preparation.args.indexOf('--output') + 1]);
  f.context.stopActive(); assert.ok(fs.existsSync(stage));
  preparation.emit('close', 0); await removed(stage);
  assert.equal(fs.existsSync(stage), false);
  f.context.startUpload({ ...f.options, hostId: '001122334455' }); await tick();
  assert.equal(f.children.length, 1);
  assert.equal(vm.runInContext('active', f.context), null);
});

test('inventory accepts a separate source library and uses receiving-console users', async t => {
  const f = mainFixture(t), result = f.handlers.get('transfer:inventory')({}, { metadata: f.manifest, assets: '/another/source' });
  assert.deepEqual(Array.from(f.children[0].args), ['-m', 'poc.dt_console_manifest', 'inventory', f.manifest, '--assets', '/another/source']);
  f.children[0].stdout.emit('data', JSON.stringify({ users: [{ id: 'aabbccdd', accountId: '0102030405060708' }], entries: [] }));
  f.children[0].emit('close', 0);
  assert.equal((await result).users[0].accountId, '0102030405060708');
});
