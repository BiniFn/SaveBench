const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { LocalPcStore } = require('../electron/local_pc.cjs');

// Function = Test Store
async function fixture(t) {
  const root = await fs.realpath(await fs.mkdtemp(path.join(os.tmpdir(), 'garlic-import-pairs-')));
  t.after(() => fs.rm(root, { recursive: true, force: true }));
  const saves = path.join(root, 'Saves'); await fs.mkdir(saves);
  const source = path.join(root, 'input'); await fs.mkdir(source);
  const store = new LocalPcStore({ backupRoot: path.join(root, 'backups'), persistState: false, canonicalAccountsOnly: true });
  await store.setRoot(saves, { inventory: false });
  return { root, saves, source, store };
}

for (const filename of ['SAVE', 'sdimg_SAVE']) test(`canonical import publishes ${filename} and its declared companion together`, async t => {
  const f = await fixture(t), main = path.join(f.source, filename), companion = path.join(f.source, 'SAVE.bin');
  await fs.writeFile(main, 'encrypted-image'); await fs.writeFile(companion, 'sealed-key');
  const descriptor = { accountId: '0102030405060708', titleId: 'CUSA12345', filename, source: main,
    companion: { source: companion, filename: 'SAVE.bin' } };
  assert.equal(await f.store.checkImportFolder(f.saves, [descriptor]), null);
  const paths = await f.store.importEncrypted(f.saves, [descriptor]);
  assert.deepEqual(paths.map(file => path.basename(file)), [filename, 'SAVE.bin']);
  assert.equal(await fs.readFile(paths[0], 'utf8'), 'encrypted-image');
  assert.equal(await fs.readFile(paths[1], 'utf8'), 'sealed-key');
  const { entries } = await f.store.inventory();
  assert.equal(entries.length, 1); assert.equal(entries[0].files.length, 1); assert.equal(entries[0].files[0].file, filename);
  assert.deepEqual(await f.store.inputs(entries[0].id, filename), paths);
  // The same pair again is already in place; a different one needs the replace option.
  assert.deepEqual(await f.store.importEncrypted(f.saves, [descriptor]), paths);
  await fs.writeFile(main, 'another image');
  await assert.rejects(f.store.importEncrypted(f.saves, [descriptor]), /already exists/);
  const replaced = await f.store.importEncrypted(f.saves, [descriptor], undefined, { replace: true });
  assert.deepEqual(replaced, paths);
  assert.equal(await fs.readFile(paths[0], 'utf8'), 'another image');
  const backups = await fs.readdir(f.store.backupRoot);
  assert.equal(backups.length, 1);
  assert.equal(await fs.readFile(path.join(f.store.backupRoot, backups[0], filename), 'utf8'), 'encrypted-image');
});

test('companion validation prevents unrelated names and a missing key leaves no partial image', async t => {
  const f = await fixture(t), main = path.join(f.source, 'SAVE'); await fs.writeFile(main, 'image');
  const base = { accountId: '0102030405060708', titleId: 'CUSA12345', filename: 'SAVE', source: main };
  await assert.rejects(f.store.importEncrypted(f.saves, [{ ...base, companion: { source: main, filename: 'OTHER.bin' } }]), /matching/);
  await assert.rejects(f.store.importEncrypted(f.saves, [{ ...base, companion: { source: `${main}.bin`, filename: 'SAVE.bin' } }]), { code: 'ENOENT' });
  assert.deepEqual(await fs.readdir(f.saves), []);
});

test('PS5 bin image names remain separate from other PS5 saves', async t => {
  const f = await fixture(t), directory = path.join(f.saves, '0102030405060708', 'PPSA12345');
  await fs.mkdir(directory, { recursive: true });
  await fs.writeFile(path.join(directory, 'SAVE'), 'ps5-image');
  await fs.writeFile(path.join(directory, 'SAVE.bin'), 'another-ps5-image');
  const result = await f.store.inventory();
  assert.deepEqual(result.entries[0].files.map(file => file.file), ['SAVE', 'SAVE.bin']);
  assert.deepEqual(await f.store.inputs(result.entries[0].id, 'SAVE'), [path.join(directory, 'SAVE')]);
});

test('a failed companion commit rolls back the paired image without changing the inputs', { concurrency: false }, async t => {
  const f = await fixture(t), main = path.join(f.source, 'sdimg_SAVE'), companion = path.join(f.source, 'SAVE.bin');
  await fs.writeFile(main, 'image'); await fs.writeFile(companion, 'key');
  const link = fs.link;
  fs.link = async (from, target) => {
    if (target.endsWith(`${path.sep}SAVE.bin`)) throw Object.assign(new Error('Companion commit failed'), { code: 'EACCES' });
    return link(from, target);
  };
  try {
    await assert.rejects(f.store.importEncrypted(f.saves, [{ accountId: '0102030405060708', titleId: 'CUSA12345',
      filename: 'sdimg_SAVE', source: main, companion: { filename: 'SAVE.bin', source: companion } }]), /Companion commit failed/);
  } finally { fs.link = link; }
  assert.deepEqual(await fs.readdir(f.saves), []);
  assert.equal(await fs.readFile(main, 'utf8'), 'image');
  assert.equal(await fs.readFile(companion, 'utf8'), 'key');
});

test('independent PS5 images with and without a bin extension can be imported together', async t => {
  const f = await fixture(t), main = path.join(f.source, 'SAVE'), binImage = path.join(f.source, 'SAVE.bin');
  await fs.writeFile(main, 'ps5-image'); await fs.writeFile(binImage, 'second-ps5-image');
  const common = { accountId: '0102030405060708', titleId: 'PPSA12345' };
  const output = await f.store.importEncrypted(f.saves, [{ ...common, filename: 'SAVE', source: main },
    { ...common, filename: 'SAVE.bin', source: binImage }]);
  assert.equal(output.length, 2);
  assert.deepEqual((await f.store.inventory()).entries[0].files.map(file => file.file), ['SAVE', 'SAVE.bin']);
});
