const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { LocalPcStore } = require('../electron/local_pc.cjs');
const { LocalFolderStore } = require('../electron/local_folder.cjs');
const { inspectInputs } = require('../electron/save_platform.cjs');

const ACCOUNT = '0102030405060708';

// Function = Save Headers
function headers(marker = 1) {
  const image = Buffer.alloc(0x900, marker); image[0] = 1;
  const key = Buffer.alloc(96); key.write('pfsSKKey'); key.writeUInt16LE(11, 8);
  return { image, key };
}

// Function = Action Fixture
async function fixture(t, kind, main = 'sdimg_SAVE', companion = 'SAVE.bin') {
  const root = await fs.realpath(await fs.mkdtemp(path.join(os.tmpdir(), 'garlic-action-pairs-')));
  t.after(() => fs.rm(root, { recursive: true, force: true }));
  const library = path.join(root, 'library'), backupRoot = path.join(root, 'backups');
  const store = kind === 'canonical'
    ? new LocalPcStore({ backupRoot, persistState: false, canonicalAccountsOnly: true })
    : new LocalFolderStore({ backupRoot, inspectInputs });
  let game, id;
  if (kind === 'canonical') {
    const saves = path.join(library, 'Saves');
    game = path.join(saves, ACCOUNT, 'CUSA12345');
    await fs.mkdir(game, { recursive: true });
    await store.setRoot(saves, { inventory: false });
    id = `${ACCOUNT}/CUSA12345`;
  } else {
    game = path.join(await store.folder(library), 'CUSA12345');
    await fs.mkdir(game);
    id = `LocalFolder/CUSA12345/${main}`;
  }
  const bytes = headers();
  const selected = path.join(game, main), sealed = path.join(game, companion);
  await fs.writeFile(selected, bytes.image); await fs.writeFile(sealed, bytes.key);
  if (kind === 'canonical') await store.inventory();
  else await store.inventory(library);
  const replacement = path.join(root, 'replacement'); await fs.mkdir(replacement);
  const source = path.join(replacement, 'REPLACEMENT'), replacementKey = path.join(replacement, 'REPLACEMENT.bin');
  const changed = headers(7);
  await fs.writeFile(source, changed.image); await fs.writeFile(replacementKey, changed.key);
  return { root, store, game, id, main, companion, selected, sealed, backupRoot, bytes, source, replacement, changed };
}

for (const kind of ['canonical', 'localfolder']) {
  for (const [main, companion] of [['SAVE', 'SAVE.bin'], ['sdimg_SAVE', 'SAVE.bin'],
    ['sdimg_SAVE', 'sdimg_SAVE.bin'], ['SdImG_SaVe', 'SaVe.BIN'], ['SAVE.bin', 'SAVE.bin.bin']]) {
    test(`${kind} fresh actions preserve the ${main}/${companion} naming style`, async t => {
      const f = await fixture(t, kind, main, companion);
      assert.deepEqual(await f.store.inputs(f.id, main), [f.selected, f.sealed]);
      const backup = await f.store.backup(f.id, main);
      assert.deepEqual(await fs.readFile(backup), f.bytes.image);
      assert.deepEqual(await fs.readFile(path.join(path.dirname(backup), companion)), f.bytes.key);
      const output = path.join(f.root, 'export'); await fs.mkdir(output);
      const exported = await f.store.export(f.id, main, output);
      assert.deepEqual(exported.files.map(file => path.basename(file)), [main, companion]);
      const replaced = await f.store.replace(f.id, main, f.source);
      assert.deepEqual(replaced.files, [f.selected, f.sealed]);
      assert.deepEqual(await fs.readFile(f.selected), f.changed.image);
      assert.deepEqual(await fs.readFile(f.sealed), f.changed.key);
      assert.deepEqual((await fs.readdir(f.game)).sort(), [main, companion].sort());
    });
  }

  for (const mutation of ['second companion', 'shared companion', 'missing companion']) {
    test(`${kind} actions recheck a ${mutation} introduced after refresh`, async t => {
      const f = await fixture(t, kind);
      if (mutation === 'second companion') await fs.writeFile(path.join(f.game, 'sdimg_SAVE.bin'), f.bytes.key);
      if (mutation === 'shared companion') await fs.writeFile(path.join(f.game, 'SAVE'), f.bytes.image);
      if (mutation === 'missing companion') await fs.unlink(f.sealed);
      const before = new Map();
      for (const name of await fs.readdir(f.game)) before.set(name, await fs.readFile(path.join(f.game, name)));
      const output = path.join(f.root, 'export'); await fs.mkdir(output);
      const failure = /matching \.bin companion|share a matching/;
      await assert.rejects(f.store.export(f.id, f.main, output), failure);
      await assert.rejects(f.store.backup(f.id, f.main), failure);
      await assert.rejects(f.store.replace(f.id, f.main, f.source), failure);
      assert.deepEqual(await fs.readdir(output), []);
      await assert.rejects(fs.stat(f.backupRoot), { code: 'ENOENT' });
      assert.deepEqual((await fs.readdir(f.game)).sort(), [...before.keys()].sort());
      for (const [name, bytes] of before) assert.deepEqual(await fs.readFile(path.join(f.game, name)), bytes);
    });
  }

  test(`${kind} replacement rejects a source pair with shared ownership before backup`, async t => {
    const f = await fixture(t, kind);
    await fs.writeFile(path.join(f.replacement, 'sdimg_REPLACEMENT'), f.changed.image);
    await assert.rejects(f.store.replace(f.id, f.main, f.source), /share a matching \.bin companion/);
    await assert.rejects(fs.stat(f.backupRoot), { code: 'ENOENT' });
    assert.deepEqual(await fs.readFile(f.selected), f.bytes.image);
    assert.deepEqual(await fs.readFile(f.sealed), f.bytes.key);
  });

  test(`${kind} directory names do not claim ownership of an unrelated PS4 companion`, async t => {
    const f = await fixture(t, kind);
    await fs.mkdir(path.join(f.game, 'SAVE'));
    assert.deepEqual(await f.store.inputs(f.id, f.main), [f.selected, f.sealed]);
    assert.equal((await inspectInputs([f.selected])).platform, 'ps4');
    const output = path.join(f.root, 'export'); await fs.mkdir(output);
    assert.equal((await f.store.export(f.id, f.main, output)).files.length, 2);
    await fs.mkdir(path.join(f.replacement, 'sdimg_REPLACEMENT'));
    assert.equal((await f.store.replace(f.id, f.main, f.source)).files.length, 2);
    assert.equal((await fs.stat(path.join(f.game, 'SAVE'))).isDirectory(), true);
  });
}

test('PS4 input inspection uses the same fresh shared-key check', async t => {
  const f = await fixture(t, 'localfolder');
  await fs.writeFile(path.join(f.game, 'SAVE'), f.bytes.image);
  await assert.rejects(inspectInputs([f.selected]), /share a matching \.bin companion/);
});

for (const kind of ['canonical', 'localfolder']) test(`${kind} orphan keys remain available for raw file actions`, async t => {
  const f = await fixture(t, kind);
  const orphan = path.join(f.game, 'ORPHAN.bin'); await fs.writeFile(orphan, f.bytes.key);
  const id = kind === 'localfolder' ? 'LocalFolder/CUSA12345/ORPHAN.bin' : f.id;
  assert.deepEqual(await f.store.inputs(id, 'ORPHAN.bin'), [orphan]);
  const output = path.join(f.root, 'orphan-export'); await fs.mkdir(output);
  assert.deepEqual((await f.store.export(id, 'ORPHAN.bin', output)).files, [path.join(output, 'ORPHAN.bin')]);
  assert.deepEqual(await fs.readFile(await f.store.backup(id, 'ORPHAN.bin')), f.bytes.key);
  const source = path.join(f.root, 'replacement-orphan.bin'), changed = Buffer.from(f.bytes.key);
  changed[20] = 7; await fs.writeFile(source, changed);
  assert.deepEqual((await f.store.replace(id, 'ORPHAN.bin', source)).files, [orphan]);
  assert.deepEqual(await fs.readFile(orphan), changed);
});

test('LocalFolder ZIPs in CUSA folders keep raw export, backup and replacement actions', async t => {
  const f = await fixture(t, 'localfolder');
  const archive = Buffer.alloc(22); archive.writeUInt32LE(0x06054b50);
  const selected = path.join(f.game, 'archive.zip'); await fs.writeFile(selected, archive);
  const id = 'LocalFolder/CUSA12345/archive.zip';
  assert.deepEqual(await f.store.inputs(id, 'archive.zip'), [selected]);
  const output = path.join(f.root, 'zip-export'); await fs.mkdir(output);
  assert.deepEqual((await f.store.export(id, 'archive.zip', output)).files, [path.join(output, 'archive.zip')]);
  assert.deepEqual(await fs.readFile(await f.store.backup(id, 'archive.zip')), archive);
  const changed = Buffer.concat([archive, Buffer.from('new')]); changed.writeUInt16LE(3, 20);
  const source = path.join(f.root, 'replacement.zip'); await fs.writeFile(source, changed);
  assert.deepEqual((await f.store.replace(id, 'archive.zip', source)).files, [selected]);
  assert.deepEqual(await fs.readFile(selected), changed);
  assert.deepEqual(await fs.readFile(f.selected), f.bytes.image);
  assert.deepEqual(await fs.readFile(f.sealed), f.bytes.key);
});
