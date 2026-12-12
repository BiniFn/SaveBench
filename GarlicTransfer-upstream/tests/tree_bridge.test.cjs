const test = require('node:test');
const assert = require('node:assert/strict');
const { JSDOM } = require('jsdom');
const { upload, library } = require('../electron/tree_bridge.js');

// Function = Local Action Fixture
function localAdapter(options) {
  const actions = [['Select save', null], ['Decrypt & edit', 'mySaveDecryptBtn'], ['Upload to PS5', 'uploadSaveBtn'],
    ['Decrypt and export', 'decryptExportBtn'], ['Export', 'mySaveExportBtn'], ['Replace', 'mySaveImportBtn'], ['Resign', 'mySaveResignBtn']];
  return library({ ...options, getActions: save => actions.map(([label, id]) => ({ id, label, run: () => {
    const complete = accepted => {
      if (accepted !== false && accepted !== null && !options.isBusy()) return id ? options.onAction(id) : undefined;
    };
    const opened = options.onOpen(save);
    return opened && typeof opened.then === 'function' ? Promise.resolve(opened).then(complete) : complete(opened);
  } })) });
}

test('upload choices synchronize without rebuilding either tree', () => {
  const dom = new JSDOM('<select multiple><option value="11">First</option><option value="12">Second</option></select><input><p></p>');
  try {
    const document = dom.window.document, select = document.querySelector('select');
    const summary = document.querySelector('p'), title = document.querySelector('input');
    let options, uploadRenders = 0, syncs = 0;
    const entries = [{ id: 11, owner: 'a', title: 'PPSA11111' }, { id: 12, owner: 'b', title: 'PPSA22222' }];
    const adapter = upload({ select, title, summary, getEntries: () => entries, layout: {
      setUpload: (value) => { options = value; uploadRenders++; },
      syncSelection: () => syncs++,
      setRemote: () => assert.fail('Upload selection must not rebuild the remote tree'),
    } });
    adapter.render();
    assert.equal(uploadRenders, 1);
    options.onToggle([11], true);
    assert.deepEqual(options.selected(), ['11']);
    assert.equal(summary.textContent, '1 save entries selected across source users.');
    assert.equal(options.actions(entries[0])[0].label, 'Unselect save');
    options.actions(entries[0])[0].run();
    assert.deepEqual(options.selected(), []);
    assert.equal(options.actions(entries[0])[0].label, 'Select save');
    options.onToggle(['11', '12'], true);
    assert.deepEqual(options.selected(), ['11', '12']);
    assert.equal(summary.textContent, '2 save entries selected across source users.');
    assert.equal(uploadRenders, 1);
    assert.equal(syncs, 4);
  } finally { dom.window.close(); }
});

test('upload refresh adds external choices and refreshes its inventory index', () => {
  const dom = new JSDOM('<select multiple><option value="11">First</option></select><input><p></p>');
  try {
    const document = dom.window.document, select = document.querySelector('select'), title = document.querySelector('input');
    let options, entries = [{ id: 11, owner: 'a', title: 'PPSA11111', name: 'Old' }];
    const adapter = upload({ select, title, summary: document.querySelector('p'), getEntries: () => entries,
      layout: { setUpload: (value) => { options = value; }, syncSelection: () => {} } });
    adapter.render();
    assert.equal(options.entries[0].name, 'Old');
    const option = document.createElement('option'); option.value = 'external'; option.textContent = 'External: Folder'; select.appendChild(option);
    title.value = ' ppsa99999 ';
    entries = [{ ...entries[0], name: 'Updated' }];
    adapter.render();
    assert.equal(options.entries[0].name, 'Updated');
    assert.equal(options.entries[1].title, 'PPSA99999');
    assert.equal(options.entries[1].external, 'External: Folder');
    options.actions(options.entries[1])[0].run();
    assert.deepEqual(options.selected(), ['external']);
  } finally { dom.window.close(); }
});

test('local indexing keeps identical IDs, game titles and filenames separated', () => {
  const base = { id: 11, owner: 'a', title: 'PPSA11111' };
  const saves = [
    { entry: base, file: { file: 'DATA', path: '/one/DATA' } },
    { entry: base, file: { file: 'DATA', path: '/two/DATA' } },
    { entry: { ...base, owner: 'b' }, file: { file: 'DATA', path: '/one/DATA' } },
    { entry: { ...base, title: 'PPSA22222' }, file: { file: 'DATA', path: '/one/DATA' } },
  ];
  let options;
  const opened = [], actions = [];
  const adapter = localAdapter({ layout: { setLibrary: (value) => { options = value; } }, onOpen: (save) => opened.push(save), onAction: (action) => actions.push(action), isBusy: () => false });
  adapter.render({ saves, users: [], filter: '', busy: false, selected: saves[1] });
  assert.equal(options.entries.length, 3);
  const normalized = { ...base, id: '0011', owner: 'A', title: 'ppsa11111' };
  assert.equal(options.files(normalized).length, 2);
  assert.equal(options.files({ ...base, id: 12 }).length, 0);
  assert.equal(options.selectedFile(normalized, saves[0].file), false);
  assert.equal(options.selectedFile(normalized, saves[1].file), true);
  options.onOpen(normalized, saves[1].file);
  options.onOpen(saves[2].entry, saves[2].file);
  options.fileActions(saves[3].entry, saves[3].file).find((action) => action.label === 'Export').run();
  assert.deepEqual(opened, [saves[1], saves[2], saves[3]]);
  assert.deepEqual(actions, ['mySaveExportBtn']);
});

test('local callbacks use refreshed records and block actions while busy', () => {
  const entry = { id: 11, owner: 'a', title: 'PPSA11111' };
  const old = { entry, file: { file: 'DATA', path: '/DATA', size: 1 } };
  const updated = { entry: { ...entry }, file: { ...old.file, size: 2 } };
  let options, busy = false;
  const opened = [], actions = [];
  const adapter = localAdapter({ layout: { setLibrary: (value) => { options = value; } }, onOpen: (save) => opened.push(save), onAction: (action) => actions.push(action), isBusy: () => busy });
  adapter.render({ saves: [old], users: [], filter: '', busy, selected: null });
  const originalOptions = options;
  const oldAction = options.fileActions(entry, old.file).find((action) => action.label === 'Replace');
  adapter.render({ saves: [updated], users: [], filter: '', busy, selected: updated });
  assert.equal(options.files(entry)[0], updated.file);
  originalOptions.onOpen(entry, old.file);
  oldAction.run();
  assert.deepEqual(opened, [updated, updated]);
  assert.deepEqual(actions, ['mySaveImportBtn']);
  busy = true;
  options.onOpen(entry, updated.file); oldAction.run();
  assert.equal(opened.length, 2);
  assert.equal(actions.length, 1);
  assert.ok(options.fileActions(entry, updated.file).every((action) => action.disabled));
  adapter.render({ saves: [], users: [], filter: '', busy: false, selected: null });
  busy = false; oldAction.run();
  assert.equal(options.entries.length, 0);
  assert.equal(opened.length, 2);
});

for (const accepted of [true, false, null]) {
  test(`local actions await asynchronous selection (${accepted})`, async () => {
    const save = { entry: { id: 11, owner: 'a', title: 'PPSA11111' }, file: { file: 'DATA', path: '/DATA' } };
    let options, complete;
    const actions = [];
    const adapter = localAdapter({ layout: { setLibrary: value => { options = value; } },
      onOpen: () => new Promise(resolve => { complete = resolve; }),
      onAction: action => actions.push(action), isBusy: () => false });
    adapter.render({ saves: [save], users: [], filter: '', busy: false, selected: null });
    const running = options.fileActions(save.entry, save.file).find(action => action.label === 'Export').run();
    assert.deepEqual(actions, []);
    complete(accepted);
    await running;
    assert.deepEqual(actions, accepted === true ? ['mySaveExportBtn'] : []);
  });
}

test('local asynchronous selection failures are handled for open and context actions', async () => {
  const save = { entry: { id: 11, owner: 'a', title: 'PPSA11111' }, file: { file: 'DATA', path: '/DATA' } };
  let options;
  const actions = [];
  const adapter = localAdapter({ layout: { setLibrary: value => { options = value; } },
    onOpen: async () => { throw new Error('selection failed'); },
    onAction: action => actions.push(action), isBusy: () => false });
  adapter.render({ saves: [save], users: [], filter: '', busy: false, selected: null });
  await assert.doesNotReject(options.onOpen(save.entry, save.file));
  await assert.doesNotReject(options.fileActions(save.entry, save.file).find(action => action.label === 'Export').run());
  assert.deepEqual(actions, []);
});

test('local asynchronous selection rechecks busy state before dispatching the action', async () => {
  const save = { entry: { id: 11, owner: 'a', title: 'PPSA11111' }, file: { file: 'DATA', path: '/DATA' } };
  let options, complete, busy = false;
  const actions = [];
  const adapter = localAdapter({ layout: { setLibrary: value => { options = value; } },
    onOpen: () => new Promise(resolve => { complete = resolve; }),
    onAction: action => actions.push(action), isBusy: () => busy });
  adapter.render({ saves: [save], users: [], filter: '', busy: false, selected: null });
  const running = options.fileActions(save.entry, save.file).find(action => action.label === 'Export').run();
  busy = true; complete(true);
  await running;
  assert.deepEqual(actions, []);
});

test('game actions resolve every save in the owner, platform and title group across search', async () => {
  const entry = { id: 'a/PPSA11111', owner: 'a', title: 'PPSA11111', platform: 'ps5' };
  const saves = ['DATA', 'EXTRA'].map(file => ({ entry, file: { file, size: 10 } }));
  const all = [...saves,
    { entry: { ...entry, owner: 'b' }, file: { file: 'DATA', size: 10 } },
    { entry: { ...entry, title: 'PPSA22222' }, file: { file: 'DATA', size: 10 } },
    { entry: { ...entry, platform: 'ps4' }, file: { file: 'DATA', size: 10 } }];
  let options;
  const calls = [];
  const adapter = library({ layout: { setLibrary: value => { options = value; } }, onOpen: () => {}, isBusy: () => false,
    getGameActions: selected => [{ id: 'export', label: 'Export all', run: () => calls.push(selected) }] });
  adapter.render({ saves: [saves[1]], allSaves: all, users: [], selected: null });
  await options.gameActions([entry])[0].run();
  assert.deepEqual(calls, [saves]);
  assert.equal(options.files(entry).length, 1);
});

test('game action snapshots refuse changed membership, changed files and busy dispatch', async () => {
  const entry = { id: 'a/PPSA11111', owner: 'a', title: 'PPSA11111' };
  const save = { entry, file: { file: 'DATA', size: 10 } };
  let options, busy = false;
  const calls = [];
  const adapter = library({ layout: { setLibrary: value => { options = value; } }, onOpen: () => {}, isBusy: () => busy,
    getGameActions: selected => [{ id: 'export', label: 'Export all', run: () => calls.push(selected) }] });
  adapter.render({ saves: [save], users: [] });
  const stale = options.gameActions([entry])[0];
  adapter.render({ saves: [save, { entry, file: { file: 'EXTRA', size: 1 } }], users: [] });
  await stale.run(); assert.deepEqual(calls, []);
  const changed = options.gameActions([entry])[0];
  adapter.render({ saves: [{ ...save, file: { ...save.file, size: 11 } }], users: [] });
  await changed.run(); assert.deepEqual(calls, []);
  const current = options.gameActions([entry])[0];
  busy = true; await current.run(); assert.deepEqual(calls, []);
  assert.equal(options.gameActions([entry])[0].disabled, true);
  busy = false; await current.run(); assert.equal(calls.length, 1);
});

test('game records are shared by inventory revision and separate source boundaries', () => {
  const { gameIndex, gameKey } = require('../electron/tree_bridge.js');
  const entry = { id: 'demo/PPSA12345', owner: '0102030405060708', title: 'PPSA12345', localSource: 'pc' };
  const original = { entry, file: { file: 'DATA', path: 'demo/DATA', size: 10, modifiedAt: 1, sha256: 'old' } };
  const local = { entry: { ...entry, localSource: 'localfolder' }, file: { ...original.file } };
  const saves = [original, original, local];
  const indexed = gameIndex(saves), group = indexed.get(gameKey(entry));
  assert.equal(gameIndex(saves), indexed);
  assert.equal(gameIndex(saves).get(gameKey(entry)), group);
  assert.equal(group.saves.length, 1, 'Duplicate inventory rows do not duplicate a batch input.');
  assert.equal(indexed.size, 2); assert.notEqual(gameKey(entry), gameKey(local.entry));
  const refreshed = gameIndex([{ ...original, file: { ...original.file, sha256: 'changed' } }, local]);
  assert.notEqual(refreshed.get(gameKey(entry)).signature, group.signature);
  assert.equal(refreshed.get(gameKey(local.entry)).signature, indexed.get(gameKey(local.entry)).signature);
});

test('a mixed-source game header never resolves one source as a different group', () => {
  const entry = { id: 'demo/PPSA12345', owner: '0102030405060708', title: 'PPSA12345', localSource: 'pc' };
  const other = { ...entry, localSource: 'localfolder' };
  let options;
  const adapter = library({ layout: { setLibrary: value => { options = value; } }, onOpen: () => {}, isBusy: () => false,
    getGameActions: () => [{ id: 'all', label: 'Export all', run: () => assert.fail('Mixed source selection was dispatched') }] });
  adapter.render({ saves: [entry, other].map(value => ({ entry: value, file: { file: 'DATA', size: 10 } })), users: [] });
  assert.deepEqual(options.gameActions([entry, other]), []);
});

test('the external save shows its files and size instead of 0.0 MiB', () => {
  const dom = new JSDOM('<select multiple><option value="external" selected>External: sdimg_SAVEDATASARC0004</option></select><input value="ppsa01547"><p></p>');
  try {
    const document = dom.window.document;
    let options;
    let info = null;
    const adapter = upload({ select: document.querySelector('select'), title: document.querySelector('input'), summary: document.querySelector('p'),
      getEntries: () => [], externalInfo: () => info, layout: { setUpload: value => { options = value; }, syncSelection: () => {} } });
    adapter.render();
    assert.equal(options.entries[0].title, 'PPSA01547');
    assert.equal(options.entries[0].files, undefined, 'nothing to show before the sizes are read');
    info = { bytes: 95420416, files: [{ file: 'sdimg_SAVEDATASARC0004', size: 95420416, modifiedAt: 0 }] };
    adapter.render();
    assert.equal(options.entries[0].size, 95420416);
    assert.deepEqual(options.entries[0].files.map(file => file.file), ['sdimg_SAVEDATASARC0004']);
  } finally {
    dom.window.close();
  }
});
