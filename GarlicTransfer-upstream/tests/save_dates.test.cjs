const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { JSDOM } = require('jsdom');
const { createTree } = require('../electron/cmp_skin.js');
const { LocalPcStore } = require('../electron/local_pc.cjs');
const { LocalFolderStore } = require('../electron/local_folder.cjs');
const { inspectInputs } = require('../electron/save_platform.cjs');

// Function = Test Tree
function treeFixture(t) {
  const dom = new JSDOM('<div id="tree"></div>');
  t.after(() => dom.window.close());
  const container = dom.window.document.getElementById('tree');
  return { container, tree: createTree(container), document: dom.window.document };
}

// Function = Test Entry
function entry(file) {
  return { id: 1, owner: 'owner', title: 'PPSA12345', files: [{ file: 'SAVE', path: '/SAVE', size: 0x600000, ...file }] };
}

// Function = Test Folder
async function folderFixture(t) {
  const root = await fs.realpath(await fs.mkdtemp(path.join(os.tmpdir(), 'garlic-save-dates-')));
  t.after(() => fs.rm(root, { recursive: true, force: true }));
  return root;
}

test('file dates appear immediately before size with local modified-time labels', t => {
  const { container, tree } = treeFixture(t), modifiedAt = Date.UTC(2026, 5, 17, 14, 25, 36);
  tree.render({ entries: [entry({ modifiedAt })] });
  const row = container.querySelector('.cmp-file'), date = row.querySelector('.cmp-file-date');
  assert.equal(date.tagName, 'TIME');
  assert.equal(date.textContent, new Date(modifiedAt).toLocaleString());
  assert.equal(date.dateTime, '2026-06-17T14:25:36.000Z');
  assert.match(date.title, /Date modified \(local file\)/);
  assert.match(date.title, /download time/i);
  assert.match(date.getAttribute('aria-label'), /Date modified \(local file\)/);
  assert.equal(date.nextElementSibling.className, 'cmp-tree-meta cmp-file-size');
  assert.equal(date.nextElementSibling.textContent, '6.0 MiB');
  assert.equal(date.previousElementSibling.className, 'cmp-file-open');
});

test('missing and invalid file dates remain unknown instead of inventing an epoch', t => {
  const { container, tree } = treeFixture(t);
  for (const modifiedAt of [undefined, null, '', 'invalid', Number.NaN, Infinity, 8.64e15 + 1]) {
    tree.render({ entries: [entry({ modifiedAt })] });
    const date = container.querySelector('.cmp-file-date');
    assert.equal(date.textContent, '—');
    assert.equal(date.getAttribute('datetime'), null);
    assert.match(date.title, /unavailable/i);
  }
});

test('timestamp-only refresh updates the date and preserves branch state and size', t => {
  const { container, tree } = treeFixture(t), save = entry({ modifiedAt: Date.UTC(2024, 0, 1) });
  tree.render({ entries: [save] });
  const game = container.querySelector('[data-tree-branch="g:owner:PPSA12345"]');
  game.open = false;
  container.scrollTop = 95;
  const oldDate = container.querySelector('.cmp-file-date');
  save.files[0].modifiedAt = Date.UTC(2025, 1, 2, 3, 4, 5);
  tree.render({ entries: [save] });
  const date = container.querySelector('.cmp-file-date');
  assert.notEqual(date, oldDate);
  assert.equal(date.dateTime, '2025-02-02T03:04:05.000Z');
  assert.equal(container.querySelector('[data-tree-branch="g:owner:PPSA12345"]').open, false);
  assert.equal(container.scrollTop, 95);
  assert.equal(container.querySelector('.cmp-file-size').textContent, '6.0 MiB');
});

test('ZIP rows describe the archive filesystem date', t => {
  const { container, tree } = treeFixture(t);
  tree.render({ entries: [entry({ file: 'save.zip', archive: true, modifiedAt: Date.UTC(2026, 1, 3) })] });
  assert.match(container.querySelector('.cmp-file-date').title, /Archive modified \(local file\)/);
});

test('canonical inventory exposes and refreshes the existing main-file mtime', async t => {
  const root = await folderFixture(t), saves = path.join(root, 'Saves'), game = path.join(saves, '0102030405060708', 'PPSA12345');
  await fs.mkdir(game, { recursive: true });
  const filename = path.join(game, 'SAVE');
  await fs.writeFile(filename, 'encrypted save');
  const original = Date.UTC(2024, 0, 2, 3, 4, 5), changed = Date.UTC(2025, 1, 3, 4, 5, 6);
  await fs.utimes(filename, original / 1000, original / 1000);
  const store = new LocalPcStore({ persistState: false, canonicalAccountsOnly: true, backupRoot: path.join(root, 'backups') });
  let inventory = await store.setRoot(saves);
  assert.equal(inventory.entries[0].files[0].modifiedAt, (await fs.stat(filename)).mtimeMs);
  assert.ok(Math.abs(inventory.entries[0].files[0].modifiedAt - original) < 1);
  await fs.utimes(filename, changed / 1000, changed / 1000);
  inventory = await store.inventory();
  assert.ok(Math.abs(inventory.entries[0].files[0].modifiedAt - changed) < 1);
  assert.equal(await fs.readFile(filename, 'utf8'), 'encrypted save');
});

test('LocalFolder main rows retain their own timestamps while PS4 keys stay hidden', async t => {
  const root = await folderFixture(t), library = path.join(root, 'library');
  const store = new LocalFolderStore({ backupRoot: path.join(root, 'backups'), inspectInputs,
    inspectArchives: async filenames => filenames.map(filename => ({ filename, platform: 'ps5' })) });
  const folder = await store.folder(library), main = path.join(folder, 'SAVE'), key = path.join(folder, 'SAVE.bin');
  const bytes = Buffer.alloc(0x900); bytes[0] = 1;
  const sealed = Buffer.alloc(96); sealed.write('pfsSKKey');
  await fs.writeFile(main, bytes); await fs.writeFile(key, sealed);
  const archive = path.join(folder, 'archive.zip'); await fs.writeFile(archive, 'archive fixture');
  const mainTime = Date.UTC(2023, 2, 4), keyTime = Date.UTC(2024, 3, 5), archiveTime = Date.UTC(2025, 4, 6);
  for (const [filename, modifiedAt] of [[main, mainTime], [key, keyTime], [archive, archiveTime]]) {
    await fs.utimes(filename, modifiedAt / 1000, modifiedAt / 1000);
  }
  const inventory = await store.inventory(library);
  assert.deepEqual(inventory.entries.map(item => item.files[0].file).sort(), ['SAVE', 'archive.zip']);
  assert.ok(Math.abs(inventory.entries.find(item => item.files[0].file === 'SAVE').files[0].modifiedAt - mainTime) < 1);
  assert.ok(Math.abs(inventory.entries.find(item => item.files[0].file === 'archive.zip').files[0].modifiedAt - archiveTime) < 1);
  assert.deepEqual(await fs.readFile(key), sealed);
});
