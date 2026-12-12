const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { LocalFolderStore } = require('../electron/local_folder.cjs');
const { inspectInputs } = require('../electron/save_platform.cjs');

// Function = Test Folder
async function fixture(t, extra = {}) {
  const root = await fs.realpath(await fs.mkdtemp(path.join(os.tmpdir(), 'garlic-local-folder-')));
  t.after(() => fs.rm(root, { recursive: true, force: true }));
  const store = new LocalFolderStore({ backupRoot: path.join(root, 'backups'), inspectInputs, ...extra });
  const folder = await store.folder(path.join(root, 'library'));
  const write = async (relative, bytes) => {
    const selected = path.join(folder, relative);
    await fs.mkdir(path.dirname(selected), { recursive: true });
    await fs.writeFile(selected, bytes);
    return selected;
  };
  return { root, folder, store, write, library: path.join(root, 'library') };
}

// Function = Test Image
function image(platform, marker = 0) {
  const bytes = Buffer.alloc(0x900, marker);
  bytes[0] = platform === 'ps4' ? 1 : 0xff;
  if (platform === 'ps5') bytes.write('pfsSKKey', 0x800);
  return bytes;
}

// Function = Test Key
function key(value = 10) {
  const bytes = Buffer.alloc(96);
  bytes.write('pfsSKKey'); bytes.writeUInt16LE(value, 8);
  return bytes;
}

test('LocalFolder is created directly and remains selectable when empty', async t => {
  const f = await fixture(t);
  const inventory = await f.store.inventory(f.library);
  assert.equal(inventory.root, path.join(f.library, 'Saves', 'LocalFolder'));
  assert.deepEqual(inventory.users, [{ id: 'localfolder', name: 'LocalFolder' }]);
  assert.deepEqual(inventory.entries, []);
  await assert.rejects(fs.stat(path.join(f.library, 'Saves', 'Resign')), { code: 'ENOENT' });
});

test('mixed loose and game-named saves have one LocalFolder owner without a fabricated account', async t => {
  const f = await fixture(t);
  await f.write('PPSA12345/sdimg_MAIN', image('ps5'));
  await f.write('CUSA54321/SAVE', image('ps4')); await f.write('CUSA54321/SAVE.bin', key(0x1234));
  await f.write('Loose/sdimg_RANDOM', image('ps5'));
  const result = await f.store.inventory(f.library);
  assert.equal(result.entries.length, 3);
  assert.deepEqual(new Set(result.entries.map(entry => entry.platform)), new Set(['ps4', 'ps5']));
  assert.ok(result.entries.every(entry => entry.owner === 'localfolder' && entry.localSource === 'localfolder' && !entry.accountId && !entry.storage));
  assert.equal(result.entries.find(entry => entry.titleId === 'CUSA54321').files[0].file, 'SAVE');
  assert.deepEqual(result.warnings, []);
});

for (const prefix of ['', 'sdimg_']) test(`PS4 ${prefix || 'unprefixed'} mains hide and retain their companions through file actions`, async t => {
  const f = await fixture(t), name = `${prefix}BedrockStorage`, relative = `CUSA12345/${name}`;
  const main = await f.write(relative, image('ps4')), sealed = await f.write('CUSA12345/BedrockStorage.bin', key());
  const result = await f.store.inventory(f.library), entry = result.entries[0];
  assert.equal(result.entries.length, 1);
  assert.equal(entry.files[0].file, name);
  assert.deepEqual(await f.store.inputs(entry.id, name), [main, sealed]);
  const backup = await f.store.backup(entry.id, name);
  assert.deepEqual(await fs.readFile(path.join(path.dirname(backup), 'BedrockStorage.bin')), key());
  const exported = path.join(f.root, 'export'); await fs.mkdir(exported);
  const output = await f.store.export(entry.id, name, exported);
  assert.deepEqual(output.files.map(file => path.basename(file)), [name, 'BedrockStorage.bin']);
  const replacement = path.join(f.root, 'replacement'); await fs.mkdir(replacement);
  const replacementName = prefix ? 'NewStorage' : 'sdimg_NewStorage';
  await fs.writeFile(path.join(replacement, replacementName), image('ps4', 7));
  await fs.writeFile(path.join(replacement, 'NewStorage.bin'), key(11));
  const replaced = await f.store.replace(entry.id, name, path.join(replacement, replacementName));
  assert.equal(replaced.destination, main);
  assert.deepEqual(await fs.readFile(main), image('ps4', 7));
  assert.deepEqual(await fs.readFile(sealed), key(11));
  assert.equal((await f.store.inventory(f.library)).entries[0].files[0].file, name);
});

test('PS5 images ending in bin and orphan companions remain visible', async t => {
  const f = await fixture(t);
  await f.write('PPSA12345/DATA', image('ps5'));
  await f.write('PPSA12345/DATA.bin', image('ps5'));
  await f.write('orphan.bin', key());
  const result = await f.store.inventory(f.library);
  assert.deepEqual(result.entries.map(entry => entry.files[0].file).sort(), ['DATA', 'DATA.bin', 'orphan.bin']);
  assert.equal(result.entries.find(entry => entry.files[0].file === 'orphan.bin').orphanCompanion, true);
  const bin = result.entries.find(entry => entry.files[0].file === 'DATA.bin');
  assert.deepEqual(await f.store.inputs(bin.id, 'DATA.bin'), [path.join(f.folder, 'PPSA12345', 'DATA.bin')]);
});

test('ZIP inspection is batched and a bad archive does not hide other saves', async t => {
  let calls = 0, inspected;
  const f = await fixture(t, { inspectArchives: async filenames => {
    calls++; inspected = filenames;
    return filenames.map(filename => ({ filename, platform: /bad/.test(filename) ? null : /ps4/.test(filename) ? 'ps4' : 'ps5',
      ...(/bad/.test(filename) ? { error: 'Invalid archive header' } : {}) }));
  } });
  for (const name of ['ps4.zip', 'ps5.zip', 'bad.zip']) await f.write(name, 'zip fixture');
  await f.write('PPSA12345/MAIN', image('ps5'));
  const result = await f.store.inventory(f.library);
  assert.equal(calls, 1); assert.equal(inspected.length, 3);
  assert.equal(result.entries.length, 3);
  assert.ok(result.entries.every(entry => entry.kind === 'save'));
  assert.match(result.warnings.join('\n'), /bad.zip.*Invalid archive header/);
});

test('LocalFolder rejects traversal, changed names and linked files', async t => {
  const f = await fixture(t);
  await f.write('PPSA12345/MAIN', image('ps5'));
  const [entry] = (await f.store.inventory(f.library)).entries;
  await assert.rejects(f.store.inputs('LocalFolder/../../outside', 'outside'), /unavailable/);
  await assert.rejects(f.store.inputs(entry.id, 'OTHER'), /unavailable/);
  const source = path.join(f.folder, 'PPSA12345', 'MAIN');
  await fs.rename(source, `${source}.moved`);
  await assert.rejects(f.store.inputs(entry.id, 'MAIN'), { code: 'ENOENT' });
});

test('one LocalFolder refresh reads each PS4 header once and refreshes before later jobs', async t => {
  const f = await fixture(t, { inspectInputs: (inputs, options) => inspectInputs(inputs, { ...options }) });
  const directory = path.join(f.folder, 'CUSA12345');
  const count = 100;
  for (let index = 0; index < count; index++) {
    await f.write(`CUSA12345/SAVE${index}`, image('ps4'));
    await f.write(`CUSA12345/SAVE${index}.bin`, key());
  }
  let directoryReads = 0, headerOpens = 0;
  const readdir = fs.readdir, open = fs.open;
  const readMock = t.mock.method(fs, 'readdir', async (filename, ...options) => {
    if (filename === directory) directoryReads++;
    return readdir(filename, ...options);
  });
  const openMock = t.mock.method(fs, 'open', async (filename, ...options) => {
    if (String(filename).startsWith(directory + path.sep)) headerOpens++;
    return open(filename, ...options);
  });
  let result;
  try { result = await f.store.inventory(f.library); }
  finally { readMock.mock.restore(); openMock.mock.restore(); }
  assert.equal(result.entries.length, count);
  assert.deepEqual(result.warnings, []);
  assert.equal(directoryReads, 1);
  assert.equal(headerOpens, count * 2);

  const selected = result.entries.find(entry => entry.files[0].file === 'SAVE0');
  await fs.writeFile(path.join(directory, 'SAVE0.bin'), Buffer.alloc(96));
  await assert.rejects(inspectInputs(await f.store.inputs(selected.id, 'SAVE0')), /pfsSKKey/);
  const refreshed = await f.store.inventory(f.library);
  assert.ok(!refreshed.entries.some(entry => entry.id === selected.id));
  assert.match(refreshed.warnings.join('\n'), /SAVE0.*pfsSKKey/);
  await fs.writeFile(path.join(directory, 'SAVE0.bin'), key(11));
  const restored = await f.store.inventory(f.library);
  assert.equal(restored.entries.length, count);
  assert.deepEqual(restored.warnings, []);
});

test('the refresh directory index keeps ambiguous companion aliases visible to validation', async t => {
  const f = await fixture(t);
  await f.write('CUSA12345/sdimg_SAVE', image('ps4'));
  await f.write('CUSA12345/SAVE.bin', key());
  const extra = await f.write('CUSA12345/sdimg_SAVE.bin', key());
  const ambiguous = await f.store.inventory(f.library);
  assert.deepEqual(ambiguous.entries, []);
  assert.match(ambiguous.warnings.join('\n'), /sdimg_SAVE.*one matching/);
  await fs.unlink(extra);
  const restored = await f.store.inventory(f.library);
  assert.equal(restored.entries.length, 1);
  assert.equal(restored.entries[0].files[0].file, 'sdimg_SAVE');
  assert.deepEqual(restored.warnings, []);
});

test('the refresh directory index rejects linked PS4 companions', { skip: process.platform === 'win32' }, async t => {
  const f = await fixture(t);
  const main = await f.write('CUSA12345/SAVE', image('ps4'));
  const outside = path.join(f.root, 'outside.bin');
  await fs.writeFile(outside, key());
  await fs.symlink(outside, `${main}.bin`);
  const result = await f.store.inventory(f.library);
  assert.deepEqual(result.entries, []);
  assert.match(result.warnings.join('\n'), /regular save file/);
  assert.deepEqual(await fs.readFile(outside), key());
});

test('an already canceled LocalFolder inventory stops before save inspection', async t => {
  let calls = 0;
  const f = await fixture(t, { inspectInputs: async () => { calls++; return { platform: 'ps5' }; } });
  await f.write('PPSA12345/MAIN', image('ps5'));
  const controller = new AbortController(); controller.abort();
  await assert.rejects(f.store.inventory(f.library, { signal: controller.signal }), { name: 'AbortError' });
  assert.equal(calls, 0);
});

test('canceling during LocalFolder directory listing stops inventory before record inspection', async t => {
  let calls = 0;
  const f = await fixture(t, { inspectInputs: async () => { calls++; return { platform: 'ps5' }; } });
  await f.write('PPSA12345/MAIN', image('ps5'));
  const controller = new AbortController(), children = f.store.children.bind(f.store);
  f.store.children = async folder => {
    const result = await children(folder);
    if (folder === f.folder) controller.abort();
    return result;
  };
  await assert.rejects(f.store.inventory(f.library, { signal: controller.signal }), { name: 'AbortError' });
  assert.equal(calls, 0);
});

test('canceled ZIP inspection receives the inventory signal and propagates instead of becoming a warning', async t => {
  const controller = new AbortController();
  let calls = 0, receivedSignal;
  const f = await fixture(t, { inspectArchives: async (filenames, { signal }) => {
    calls++; receivedSignal = signal;
    assert.equal(filenames.length, 2);
    controller.abort();
    signal.throwIfAborted();
  } });
  await f.write('one.zip', 'synthetic archive'); await f.write('two.zip', 'synthetic archive');
  await assert.rejects(f.store.inventory(f.library, { signal: controller.signal }), { name: 'AbortError' });
  assert.equal(calls, 1);
  assert.equal(receivedSignal, controller.signal);
});

test('a save-inspection AbortError propagates even when the inventory signal was not canceled', async t => {
  const controller = new AbortController(), interrupted = Object.assign(new Error('Inspection canceled'), { name: 'AbortError', code: 'ABORT_ERR' });
  let calls = 0, receivedSignal;
  const f = await fixture(t, { inspectInputs: async (filenames, { signal }) => {
    calls++; receivedSignal = signal;
    assert.equal(filenames.length, 1);
    throw interrupted;
  } });
  await f.write('PPSA12345/MAIN', image('ps5'));
  await assert.rejects(f.store.inventory(f.library, { signal: controller.signal }), error => error === interrupted);
  assert.equal(calls, 1);
  assert.equal(receivedSignal, controller.signal);
  assert.equal(controller.signal.aborted, false);
});
