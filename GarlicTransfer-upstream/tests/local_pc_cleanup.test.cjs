const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { LocalPcStore } = require('../electron/local_pc.cjs');

const ACCOUNT = '0102030405060708';

// Function = Import Fixture
async function fixture(t, { ps4 = false, onWarning } = {}) {
  const root = await fs.realpath(await fs.mkdtemp(path.join(os.tmpdir(), 'garlic-cleanup-')));
  t.after(() => fs.rm(root, { recursive: true, force: true }));
  await fs.mkdir(path.join(root, 'Saves'));
  const source = path.join(root, 'encrypted-image');
  const bytes = Buffer.alloc(128, 0x42); bytes[0] = ps4 ? 1 : 0;
  await fs.writeFile(source, bytes);
  const file = { source, accountId: ACCOUNT, titleId: ps4 ? 'CUSA12345' : 'PPSA12345', filename: 'sdimg_DATA' };
  const files = new Map([['sdimg_DATA', bytes]]);
  if (ps4) {
    const key = Buffer.alloc(96); key.write('pfsSKKey'); key.writeUInt16LE(11, 8);
    const companion = path.join(root, 'encrypted-key');
    await fs.writeFile(companion, key);
    file.companion = { source: companion, filename: 'DATA.bin' };
    files.set('DATA.bin', key);
  }
  const store = new LocalPcStore({ backupRoot: path.join(root, 'backups'), persistState: false, onWarning });
  await store.setRoot(root, { inventory: false });
  return { root, store, file, files, folder: path.join(root, 'Saves', ACCOUNT, file.titleId) };
}

// Function = Cleanup Lock
function cleanupLock(t, failures = Infinity, code = 'EPERM') {
  const remove = fs.rm;
  let attempts = 0;
  t.mock.method(fs, 'rm', async (folder, ...options) => {
    if (path.basename(String(folder)).startsWith('.garlic-import-')) {
      attempts++;
      if (attempts <= failures) throw Object.assign(new Error('temporary folder is locked'), { code });
    }
    return remove(folder, ...options);
  });
  return () => attempts;
}

test('a locked import temporary folder warns after publishing the complete PS4 pair', async t => {
  const warnings = [], f = await fixture(t, { ps4: true, onWarning: message => warnings.push(message) });
  const attempts = cleanupLock(t);
  const expected = [...f.files.keys()].map(name => path.join(f.folder, name));
  assert.deepEqual(await f.store.importEncrypted(f.root, [f.file]), expected);
  for (const [name, bytes] of f.files) assert.deepEqual(await fs.readFile(path.join(f.folder, name)), bytes);
  assert.equal(attempts(), 4);
  assert.equal(warnings.length, 1);
  assert.match(warnings[0], /Could not remove temporary save folder.*temporary folder is locked/);
  assert.ok((await fs.readdir(f.root)).some(name => name.startsWith('.garlic-import-')));
});

test('a transient import cleanup lock is retried without a warning', async t => {
  const warnings = [], f = await fixture(t, { onWarning: message => warnings.push(message) });
  const attempts = cleanupLock(t, 2, 'EBUSY');
  assert.deepEqual(await f.store.importEncrypted(f.root, [f.file]), [path.join(f.folder, f.file.filename)]);
  assert.equal(attempts(), 3);
  assert.deepEqual(warnings, []);
  assert.ok(!(await fs.readdir(f.root)).some(name => name.startsWith('.garlic-import-')));
});

test('a failed image copy retains its original error despite a cleanup lock', async t => {
  const warnings = [], f = await fixture(t, { onWarning: message => warnings.push(message) });
  const failure = Object.assign(new Error('encrypted image could not be copied'), { code: 'EIO' });
  t.mock.method(fs, 'copyFile', async () => { throw failure; });
  cleanupLock(t);
  await assert.rejects(f.store.importEncrypted(f.root, [f.file]), error => error === failure);
  assert.deepEqual(await fs.readdir(path.join(f.root, 'Saves')), []);
  assert.equal(warnings.length, 1);
  assert.deepEqual(await fs.readFile(f.file.source), f.files.get(f.file.filename));
});

test('a canceled import rolls back its files and retains cancellation despite a cleanup lock', async t => {
  const warnings = [], f = await fixture(t, { ps4: true, onWarning: message => warnings.push(message) });
  const controller = new AbortController(), link = fs.link;
  t.mock.method(fs, 'link', async (from, to) => {
    await link(from, to);
    controller.abort();
  });
  cleanupLock(t);
  await assert.rejects(f.store.importEncrypted(f.root, [f.file], controller.signal), { name: 'AbortError' });
  assert.deepEqual(await fs.readdir(path.join(f.root, 'Saves')), []);
  assert.equal(warnings.length, 1);
});

test('warning observer failures cannot change a committed import result', async t => {
  for (const observer of [() => { throw new Error('observer closed'); }, async () => { throw new Error('observer closed'); }]) {
    const f = await fixture(t, { onWarning: observer });
    const locked = cleanupLock(t);
    const messages = [];
    const warn = t.mock.method(console, 'warn', message => messages.push(message));
    try {
      assert.deepEqual(await f.store.importEncrypted(f.root, [f.file]), [path.join(f.folder, f.file.filename)]);
      assert.equal(locked(), 4);
      assert.equal(messages.length, 1);
      assert.match(messages[0], /temporary folder is locked/);
    } finally { warn.mock.restore(); }
    t.mock.restoreAll();
  }
});

test('a cleanup folder removed by another process is harmless', async t => {
  const warnings = [], f = await fixture(t, { onWarning: message => warnings.push(message) });
  const remove = fs.rm;
  t.mock.method(fs, 'rm', async (folder, ...options) => {
    await remove(folder, ...options);
    if (path.basename(String(folder)).startsWith('.garlic-import-')) throw Object.assign(new Error('already removed'), { code: 'ENOENT' });
  });
  assert.deepEqual(await f.store.importEncrypted(f.root, [f.file]), [path.join(f.folder, f.file.filename)]);
  assert.deepEqual(warnings, []);
  assert.ok(!(await fs.readdir(f.root)).some(name => name.startsWith('.garlic-import-')));
});

test('unexpected cleanup errors warn without a retry after successful publication', async t => {
  const warnings = [], f = await fixture(t, { onWarning: message => warnings.push(message) });
  const attempts = cleanupLock(t, Infinity, 'EIO');
  assert.deepEqual(await f.store.importEncrypted(f.root, [f.file]), [path.join(f.folder, f.file.filename)]);
  assert.equal(attempts(), 1);
  assert.equal(warnings.length, 1);
});
