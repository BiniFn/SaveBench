const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const vm = require('node:vm');
const { createRequire } = require('node:module');
const { registerSaveEditor } = require('../electron/save_editor.cjs');

const mainPath = path.join(__dirname, '../electron/main.cjs');
const repo = path.dirname(path.dirname(mainPath));
const python = process.platform === 'win32' ? 'python' : 'python3';
const account = '0102030405060708';

// Function = Storage Fixture
function mainFixture(t) {
  const directory = fs.realpathSync.native(fs.mkdtempSync(path.join(os.tmpdir(), 'garlic-storage-ipc-')));
  t.after(() => fs.rmSync(directory, { recursive: true, force: true }));
  const library = path.join(directory, 'library'), userData = path.join(directory, 'app');
  const root = path.join(library, 'Saves'), game = path.join(root, account, 'PPSA12345');
  fs.mkdirSync(game, { recursive: true }); fs.mkdirSync(userData);
  fs.writeFileSync(path.join(game, 'sdimg_DATA'), 'original-save');
  fs.writeFileSync(path.join(userData, 'local-pc.json'), JSON.stringify({ root: '/old-independent-folder', active: true }));
  let settings = { output: library, uiLanguage: 'en' };
  const handlers = new Map(), actualRequire = createRequire(mainPath);
  const dialog = { showOpenDialog: async () => ({ canceled: false, filePaths: [path.join(directory, 'export')] }) };
  const app = { getPath: () => userData, getPreferredSystemLanguages: () => ['en'], whenReady: () => ({ then() {} }), on() {} };
  const context = vm.createContext({ require(name) {
    if (name === 'electron') return { app, ipcMain: { handle: (name, handler) => handlers.set(name, handler) }, dialog, shell: {} };
    if (name === './config.cjs') return { loadSettings: () => ({ ...settings }), saveSettings: value => { settings = { ...settings, ...value }; } };
    if (name === './titles.cjs') return { titleName: () => 'Demo title' };
    if (name === './paths.cjs') return { resourceRoot: repo, localWorkerElf: '', workDir: repo, pythonBin: () => python };
    return actualRequire(name);
  }, __dirname: path.dirname(mainPath), process, console, Buffer, setTimeout, clearTimeout });
  vm.runInContext(fs.readFileSync(mainPath, 'utf8'), context);
  return { directory, library, userData, root, game, context, handlers, dialog, settings: () => settings };
}

test('shared storage ignores old independent folder settings and exposes only the common root APIs', async t => {
  const f = mainFixture(t), before = fs.readFileSync(path.join(f.userData, 'local-pc.json'), 'utf8');
  const state = await f.handlers.get('storage:state')();
  assert.equal(state.root, f.root); assert.equal(state.libraryRoot, f.library);
  await f.handlers.get('accounts:add')(null, account, 'Saved owner');
  const inventory = await f.handlers.get('storage:inventory')();
  assert.equal(inventory.users[0].name, 'Saved owner');
  assert.equal(inventory.entries[0].name, 'Demo title');
  assert.equal(inventory.entries[0].id, `${account}/PPSA12345`);
  assert.equal(inventory.entries[0].accountId, account);
  assert.equal(inventory.entries[0].storageRoot, f.root);
  for (const name of f.handlers.keys()) assert.ok(!name.startsWith('local-pc:'), name);
  assert.equal(fs.readFileSync(path.join(f.userData, 'local-pc.json'), 'utf8'), before);
});

test('storage inventory shares LocalFolder inspection through the production callback', async t => {
  const f = mainFixture(t), directory = path.join(f.root, 'LocalFolder', 'CUSA12345');
  fs.mkdirSync(directory, { recursive: true });
  const image = Buffer.alloc(0x900); image[0] = 1;
  const key = Buffer.alloc(96); key.write('pfsSKKey');
  for (const name of ['FIRST', 'SECOND']) {
    fs.writeFileSync(path.join(directory, name), image);
    fs.writeFileSync(path.join(directory, `${name}.bin`), key);
  }
  let directoryReads = 0, headerOpens = 0;
  const readdir = fs.promises.readdir, open = fs.promises.open;
  t.mock.method(fs.promises, 'readdir', async (filename, ...options) => {
    if (filename === directory) directoryReads++;
    return readdir(filename, ...options);
  });
  t.mock.method(fs.promises, 'open', async (filename, ...options) => {
    if (String(filename).startsWith(directory + path.sep)) headerOpens++;
    return open(filename, ...options);
  });
  const inventory = await f.handlers.get('storage:inventory')();
  assert.equal(inventory.entries.filter(entry => entry.localSource === 'localfolder').length, 2);
  assert.equal(directoryReads, 1);
  assert.equal(headerOpens, 4);
});

test('a committed import reports cleanup warnings in the activity log', async t => {
  const f = mainFixture(t), events = [];
  await f.handlers.get('storage:state')();
  const source = path.join(f.directory, 'encrypted-result');
  fs.writeFileSync(source, 'new encrypted save');
  f.context.importRoot = f.root;
  f.context.importFiles = [{ source, accountId: account, titleId: 'PPSA54321', filename: 'sdimg_NEW' }];
  f.context.recordEvent = (channel, event) => events.push({ channel, ...event });
  vm.runInContext('window = { isDestroyed: () => false, webContents: { isDestroyed: () => false, send: recordEvent } }', f.context);
  const remove = fs.promises.rm;
  t.mock.method(fs.promises, 'rm', async (folder, ...options) => {
    if (path.basename(String(folder)).startsWith('.garlic-import-')) {
      throw Object.assign(new Error('temporary folder is locked'), { code: 'EPERM' });
    }
    return remove(folder, ...options);
  });
  const result = await vm.runInContext('pcStore.importEncrypted(importRoot, importFiles)', f.context);
  assert.equal(result.length, 1);
  assert.equal(fs.readFileSync(result[0], 'utf8'), 'new encrypted save');
  assert.equal(events.length, 1);
  assert.equal(events[0].channel, 'transfer:event');
  assert.equal(events[0].type, 'log');
  assert.match(events[0].message, /\[storage\].*temporary folder is locked/);
});

test('LocalFolder replacement keeps a newer file and logs its retained backup', async t => {
  const f = mainFixture(t), events = [];
  const folder = path.join(f.root, 'LocalFolder', 'CUSA54321');
  const sourceFolder = path.join(f.directory, 'replacement');
  fs.mkdirSync(folder, { recursive: true }); fs.mkdirSync(sourceFolder);
  const image = Buffer.alloc(128, 0x41); image[0] = 1;
  const key = Buffer.alloc(96); key.write('pfsSKKey');
  const target = path.join(folder, 'DATA'), companion = path.join(folder, 'DATA.bin');
  fs.writeFileSync(target, image); fs.writeFileSync(companion, key);
  const source = path.join(sourceFolder, 'NEW');
  fs.writeFileSync(source, Buffer.from([1, 2, 3])); fs.writeFileSync(`${source}.bin`, key);
  const foreign = path.join(f.directory, 'newer-file'); fs.writeFileSync(foreign, 'newer file from another program');
  f.context.recordEvent = (channel, event) => events.push({ channel, ...event });
  vm.runInContext('window = { isDestroyed: () => false, webContents: { isDestroyed: () => false, send: recordEvent } }', f.context);
  const rename = fs.promises.rename;
  let changed = false;
  const failure = Object.assign(new Error('companion installation failed'), { code: 'EIO' });
  t.mock.method(fs.promises, 'rename', async (from, to) => {
    if (to === companion) { changed = true; await rename(foreign, target); throw failure; }
    await rename(from, to);
  });
  await assert.rejects(f.handlers.get('local:import')(null, { localSource: 'localfolder', storageRoot: f.root,
    entryId: 'LocalFolder/CUSA54321/DATA', filename: 'DATA', source }), error => error === failure);
  assert.equal(changed, true);
  assert.equal(fs.readFileSync(target, 'utf8'), 'newer file from another program');
  assert.deepEqual(fs.readFileSync(companion), key);
  assert.ok(events.some(event => event.channel === 'transfer:event' && event.type === 'log'
    && /\[storage\].*backup/i.test(event.message)));
  const backups = path.join(f.userData, 'local-pc', 'local-folder-backups');
  const backup = fs.readdirSync(backups)[0];
  assert.deepEqual(fs.readFileSync(path.join(backups, backup, 'DATA')), image);
});

test('canonical inventory excludes pending items but ignores obsolete completion records', async t => {
  const f = mainFixture(t);
  for (const relative of ['Resign/PPSA22222', 'PPSA33333', '00000000/PPSA44444']) {
    const folder = path.join(f.root, relative); fs.mkdirSync(folder, { recursive: true }); fs.writeFileSync(path.join(folder, 'sdimg_DATA'), 'inbox');
  }
  const handle = path.join(f.library, 'Transfer-Metadata', 'AABBCCDDEEFF');
  fs.mkdirSync(handle, { recursive: true });
  fs.writeFileSync(path.join(handle, 'manifest.json'), JSON.stringify({ format: 'garlic-console-manifest', version: 1, consoleId: 'AABBCCDDEEFF',
    deviceInfo: [], users: {}, saves: { '123': { id: 123, accountId: account, titleId: 'PPSA12345', complete: false } } }));
  const inventory = await f.handlers.get('storage:inventory')();
  assert.deepEqual(Array.from(inventory.entries, entry => entry.id), [`${account}/PPSA12345`]);
  assert.ok(!inventory.warnings.join('\n').includes('incomplete'));
  assert.deepEqual(await f.handlers.get('save-editor:local-file')(null, { localSource: 'pc', storageRoot: f.root,
    entryId: `${account}/PPSA12345`, filename: 'sdimg_DATA' }), [path.join(f.game, 'sdimg_DATA')]);
});

test('ready and finished resigned folders list despite unreadable or malformed console metadata', async t => {
  const f = mainFixture(t), second = '1122334455667788';
  const resigned = path.join(f.root, second, 'PPSA54321'); fs.mkdirSync(resigned, { recursive: true });
  fs.writeFileSync(path.join(resigned, 'sdimg_RESIGNED'), 'completed-resigned-save');
  const metadata = path.join(f.library, 'Transfer-Metadata'); fs.mkdirSync(metadata);
  fs.writeFileSync(path.join(metadata, 'ignored-note'), 'not-a-profile');
  const handle = path.join(metadata, 'AABBCCDDEEFF'); fs.mkdirSync(handle);
  fs.writeFileSync(path.join(handle, 'manifest.json'), '{not valid JSON');
  const before = fs.readFileSync(path.join(handle, 'manifest.json'), 'utf8');
  const inventory = await f.handlers.get('storage:inventory')();
  assert.deepEqual(new Set(inventory.entries.map(entry => entry.id)), new Set([`${account}/PPSA12345`, `${second}/PPSA54321`]));
  assert.equal(fs.readFileSync(path.join(handle, 'manifest.json'), 'utf8'), before);
  assert.deepEqual(await f.handlers.get('save-editor:local-file')(null, { localSource: 'pc', storageRoot: f.root,
    entryId: `${second}/PPSA54321`, filename: 'sdimg_RESIGNED' }), [path.join(resigned, 'sdimg_RESIGNED')]);
});

test('shared storage preserves CUSA companion files and excludes their separate action rows', async t => {
  const f = mainFixture(t), game = path.join(f.root, account, 'CUSA54321');
  fs.mkdirSync(game);
  fs.writeFileSync(path.join(game, 'sdimg_DATA'), 'ps4-image');
  fs.writeFileSync(path.join(game, 'DATA.bin'), 'ps4-key');
  const inventory = await f.handlers.get('storage:inventory')();
  const entry = inventory.entries.find(item => item.title === 'CUSA54321');
  assert.deepEqual(entry.files.map(file => file.file), ['sdimg_DATA']);
  assert.deepEqual(await f.handlers.get('save-editor:local-file')(null, { localSource: 'pc', storageRoot: f.root,
    entryId: entry.id, filename: 'sdimg_DATA' }), [path.join(game, 'sdimg_DATA'), path.join(game, 'DATA.bin')]);
});

test('storage export and replacement revalidate the selected entry and retain backups', async t => {
  const f = mainFixture(t), exported = path.join(f.directory, 'export');
  fs.mkdirSync(exported);
  const options = { localSource: 'pc', storageRoot: f.root, entryId: `${account}/PPSA12345`, filename: 'sdimg_DATA' };
  const result = await f.handlers.get('local:export')(null, options);
  assert.equal(fs.readFileSync(result.destination, 'utf8'), 'original-save');
  const replacement = path.join(f.directory, 'replacement'); fs.writeFileSync(replacement, 'changed-save');
  const changed = await f.handlers.get('local:import')(null, { ...options, source: replacement });
  assert.equal(fs.readFileSync(path.join(f.game, 'sdimg_DATA'), 'utf8'), 'changed-save');
  assert.equal(fs.readFileSync(changed.backup, 'utf8'), 'original-save');
});

test('changing storage cannot reuse a stale save selection from a previous library', async t => {
  const f = mainFixture(t);
  await f.handlers.get('storage:state')();
  const other = path.join(f.directory, 'other-library'), otherGame = path.join(other, 'Saves', account, 'PPSA12345');
  fs.mkdirSync(otherGame, { recursive: true }); fs.writeFileSync(path.join(otherGame, 'sdimg_DATA'), 'other-save');
  f.handlers.get('settings:set')(null, { output: other });
  const state = await f.handlers.get('storage:state')();
  assert.equal(state.root, path.join(other, 'Saves'));
  await assert.rejects(f.handlers.get('save-editor:local-file')(null, { localSource: 'pc', storageRoot: f.root,
    entryId: `${account}/PPSA12345`, filename: 'sdimg_DATA' }), /Save storage changed/);
  assert.equal(fs.readFileSync(path.join(f.game, 'sdimg_DATA'), 'utf8'), 'original-save');
  assert.equal(fs.readFileSync(path.join(otherGame, 'sdimg_DATA'), 'utf8'), 'other-save');
});

test('queued storage access and active jobs prevent location changes but allow unrelated settings', async t => {
  const f = mainFixture(t);
  let finish;
  f.context.holdStorage = () => new Promise(resolve => { finish = resolve; });
  const pending = vm.runInContext('withStorage(holdStorage)', f.context);
  while (!finish) await new Promise(resolve => setTimeout(resolve, 5));
  assert.throws(() => f.handlers.get('settings:set')(null, { output: path.join(f.directory, 'new') }), /Finish the current/);
  f.handlers.get('settings:set')(null, { output: f.library, uiLanguage: 'ja' });
  assert.equal(f.settings().uiLanguage, 'ja');
  finish(); await pending;
  vm.runInContext("active = { kind: 'download' }", f.context);
  assert.throws(() => f.handlers.get('settings:set')(null, { output: path.join(f.directory, 'new') }), /Finish the current/);
  assert.throws(() => f.handlers.get('local:import')(null, { localSource: 'pc' }), /stop the active transfer/);
  vm.runInContext('active = null', f.context);
});

test('save editor uses shared storage validation for decryption inputs and backups', async () => {
  const handlers = new Map(), calls = [];
  registerSaveEditor({ ipcMain: { handle: (name, handler) => handlers.set(name, handler) }, app: { getPath: () => '/private' }, dialog: {}, shell: {},
    storageAccess: async (action, id, root) => { calls.push(['validate', id, root]); return action(); },
    pcStore: { inputs: async (...args) => { calls.push(['inputs', ...args]); return ['/shared/save', '/shared/save.bin']; },
      backup: async (...args) => { calls.push(['backup', ...args]); return '/private/backup'; } },
  });
  const selected = { localSource: 'pc', storageRoot: '/shared', entryId: `${account}/PPSA12345`, filename: 'save' };
  assert.deepEqual(await handlers.get('save-editor:local-file')(null, selected), ['/shared/save', '/shared/save.bin']);
  assert.equal(await handlers.get('save-editor:backup-local')(null, selected), '/private/backup');
  assert.deepEqual(calls.map(call => call[0]), ['validate', 'inputs', 'validate', 'backup']);
});

test('preload exposes one storage source and no independent PC folder controls', async () => {
  const exposed = {}, calls = [];
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../electron/preload.cjs'), 'utf8'), {
    require: () => ({ contextBridge: { exposeInMainWorld: (name, api) => { exposed[name] = api; } }, ipcRenderer: { invoke: async (...args) => { calls.push(args); } } }), process,
  });
  await exposed.saveTransfer.storageState(); await exposed.saveTransfer.storageInventory();
  await exposed.saveTransfer.exportEntryZip('/shared/Saves', `${account}/PPSA12345`, 'save.zip', true);
  assert.deepEqual(JSON.parse(JSON.stringify(calls)), [['storage:state'], ['storage:inventory'], ['dialog:export-zip', { output: '/shared/Saves', entryId: `${account}/PPSA12345`, suggestedName: 'save.zip', storage: true }]]);
  for (const key of ['localPcState', 'localPcInventory', 'chooseLocalPcFolder', 'setLocalPcActive', 'prepareLocalPcUpload', 'releaseLocalPcUpload']) assert.equal(exposed.saveTransfer[key], undefined);
});
