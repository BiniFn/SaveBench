const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM, VirtualConsole } = require('jsdom');
const { groupEntries, createTree, createController, createLocalCopyIndicator } = require('../electron/cmp_skin.js');
const sourceRoot = path.join(__dirname, '..');
const tick = () => new Promise((resolve) => setTimeout(resolve, 30));

// Function Test Console
async function discoverConsole(document) {
  document.getElementById('discoverBtn').click(); await tick();
  const ofw = document.querySelector('#consoleLocatorRows input[data-role="ofw"][value="192.168.0.125"]');
  assert.ok(ofw, 'The discovered fixture PS5 was unavailable as an OFW target');
  ofw.click(); await tick();
  assert.equal(document.getElementById('consoleSelect').value, '192.168.0.125');
}

async function app(configure = () => {}) {
  const errors = [];
  const virtualConsole = new VirtualConsole();
  virtualConsole.on('jsdomError', (error) => errors.push(error));
  const dom = new JSDOM(fs.readFileSync(path.join(sourceRoot, 'electron/index.html'), 'utf8'), {
    url: `file://${path.join(sourceRoot, 'electron/index.html')}`, runScripts: 'dangerously', resources: 'usable', virtualConsole,
    beforeParse(window) {
      window.eval(fs.readFileSync(path.join(__dirname, 'fixtures/cmp_bridge.js'), 'utf8'));
      const loader = require('../electron/skins.cjs');
      const bundled = path.join(sourceRoot, 'electron/skins');
      window.saveTransfer.getSkins = async () => loader.loadSkins(bundled, '/nonexistent');
      window.saveTransfer.getSkinMascot = async (id) => loader.getSkinMascot(bundled, '/nonexistent', id);
      window.saveTransfer.openSkinsFolder = async () => '/Skins';
      configure(window);
    },
  });
  await new Promise((resolve) => dom.window.addEventListener('load', resolve, { once: true }));
  await tick();
  assert.deepEqual(errors.map((error) => error.message), []);
  return { dom, window: dom.window, document: dom.window.document, errors };
}

test('local-copy information is reusable, focusable and contains only fixed text', t => {
  const dom = new JSDOM('<div id="info"></div>');
  t.after(() => dom.window.close());
  const { document } = dom.window;
  const indicator = createLocalCopyIndicator(document);
  document.getElementById('info').append(indicator);
  assert.equal(indicator.className, 'console-local-copy');
  assert.equal(indicator.textContent, 'ⓘ');
  assert.equal(indicator.getAttribute('role'), 'img');
  assert.equal(indicator.tabIndex, 0);
  indicator.focus(); assert.equal(document.activeElement, indicator);
  assert.equal(indicator.title, indicator.getAttribute('aria-label'));
  assert.match(indicator.title, /^Local copy exists for this account and game\./);
  assert.match(indicator.title, /Contents may differ from the PS5/);
  assert.equal(indicator.children.length, 0);
  for (const key of ['Enter', ' ']) {
    const event = new dom.window.KeyboardEvent('keydown', { key, bubbles: true, cancelable: true });
    assert.equal(indicator.dispatchEvent(event), false);
  }
});

test('tree keeps same-title saves separated by user and supports partial selection', () => {
  const dom = new JSDOM('<div id="tree"></div>');
  try {
    const root = dom.window.document.getElementById('tree');
    const selected = new Set();
    const entries = [{ id: 1, owner: 'A', title: 'PPSA12345' }, { id: 2, owner: 'A', title: 'PPSA54321' }, { id: 3, owner: 'B', title: 'PPSA12345' }];
    assert.equal(groupEntries(entries).size, 2);
    const tree = createTree(root);
    tree.render({ entries, selected: () => [...selected], onToggle: (ids, value) => ids.forEach((id) => value ? selected.add(id) : selected.delete(id)) });
    const userCheck = root.querySelector('[data-tree-branch="u:a"] > summary input');
    root.querySelector('[data-tree-branch="g:a:PPSA12345"] > summary input').click();
    assert.deepEqual([...selected], ['1']);
    assert.equal(userCheck.indeterminate, true);
    userCheck.click();
    assert.deepEqual([...selected], ['1', '2']);
    assert.equal(userCheck.indeterminate, false);
    tree.setBusy(true);
    assert.ok([...root.querySelectorAll('input')].every((check) => check.disabled));
  } finally { dom.window.close(); }
});

test('shared upload titles display their own files and keep their string selection IDs', t => {
  const dom = new JSDOM('<select id="cmpUserSelect"></select><div id="cmpConnection"></div><div id="cmpRemoteTree"></div><div id="cmpUploadTree"></div><div id="cmpLibraryTree"></div><select id="uploads" multiple></select><input id="title"><span id="summary"></span>');
  t.after(() => dom.window.close());
  const { document } = dom.window, owner = '0102030405060708';
  const entries = [
    { id: `${owner}/PPSA12345`, owner, title: 'PPSA12345', files: [
      { file: 'sdimg_PLAYER', path: `${owner}/PPSA12345/sdimg_PLAYER`, size: 4096 },
      { file: 'sdimg_MEMORY', path: `${owner}/PPSA12345/sdimg_MEMORY`, size: 1024 },
    ] },
    { id: `${owner}/CUSA54321`, owner, title: 'CUSA54321', files: [
      { file: 'PS4DATA', path: `${owner}/CUSA54321/PS4DATA`, size: 2048 },
    ] },
  ];
  const layout = createController(document, { remoteSelection: () => [], toggleRemote() {}, download() {} });
  layout.applyLayout(true); layout.setPage('upload');
  layout.setFiles([{ ...entries[0], files: [{ file: 'stale-cache', path: '/old', size: 1 }] }]);
  const select = document.getElementById('uploads');
  for (const entry of entries) {
    const option = document.createElement('option'); option.value = entry.id; select.append(option);
  }
  const adapter = require('../electron/tree_bridge.js').upload({ layout, select,
    title: document.getElementById('title'), summary: document.getElementById('summary'), getEntries: () => entries });
  adapter.render();
  const tree = document.getElementById('cmpUploadTree');
  assert.deepEqual([...tree.querySelectorAll('.cmp-file-open')].map(file => file.textContent), ['sdimg_PLAYER', 'sdimg_MEMORY', 'PS4DATA']);
  assert.equal(tree.querySelector('.cmp-file-placeholder'), null);
  assert.ok(!tree.textContent.includes('stale-cache'));
  tree.querySelector(`[data-tree-branch="u:${owner}"] > summary .cmp-check`).click();
  assert.deepEqual([...select.selectedOptions].map(option => option.value), entries.map(entry => entry.id));
  tree.querySelector(`[data-tree-branch="g:${owner}:PPSA12345"] > summary .cmp-check`).click();
  assert.deepEqual([...select.selectedOptions].map(option => option.value), [entries[1].id]);
});

test('layout switches persist and Classic remains available', async () => {
  const { dom, window, document, errors } = await app();
  try {
    assert.equal(document.body.dataset.layout, 'cmp');
    assert.equal(document.querySelector('[data-page="download"]').textContent, 'PS5 to PC');
    const select = document.getElementById('uiLayout');
    select.value = 'classic'; select.dispatchEvent(new window.Event('change')); await tick();
    assert.equal(document.body.dataset.layout, 'classic');
    assert.equal(document.querySelector('[data-page="download"]').textContent, 'Download');
    assert.equal(window.cmpFixture.settings.uiLayout, 'classic');
    select.value = 'cmp'; select.dispatchEvent(new window.Event('change')); await tick();
    assert.equal(window.cmpFixture.settings.uiLayout, 'cmp');
    select.value = 'evil'; select.dispatchEvent(new window.Event('change')); await tick();
    assert.equal(window.cmpFixture.settings.uiLayout, 'evil');
    assert.equal(document.body.dataset.skin, 'evil');
    assert.equal(document.body.dataset.layout, 'cmp');
    assert.ok(document.querySelector('.cmp-brand img').getAttribute('src').startsWith('data:image/png;base64,'));
    select.value = 'green'; select.dispatchEvent(new window.Event('change')); await tick();
    assert.equal(window.cmpFixture.settings.uiLayout, 'green');
    assert.equal(document.body.dataset.skin, 'green');
    assert.equal(document.body.dataset.layout, 'cmp');
    assert.ok(document.querySelector('.cmp-brand img').getAttribute('src').startsWith('data:image/png;base64,'));
    select.value = 'halo'; select.dispatchEvent(new window.Event('change')); await tick();
    assert.equal(window.cmpFixture.settings.uiLayout, 'halo');
    assert.equal(document.body.dataset.skin, 'halo');
    assert.equal(document.body.dataset.layout, 'cmp');
    assert.ok(document.querySelector('.cmp-brand img').getAttribute('src').startsWith('data:image/png;base64,'));
    select.value = 'chill'; select.dispatchEvent(new window.Event('change')); await tick();
    assert.equal(window.cmpFixture.settings.uiLayout, 'chill');
    assert.equal(document.body.dataset.layout, 'cmp');
    assert.equal(document.body.dataset.skin, 'chill');
    assert.ok(document.querySelector('.cmp-brand img').getAttribute('src').startsWith('data:image/png;base64,'));
    assert.ok(document.querySelector('.cmp-brand').textContent.includes('Onion'));
    select.value = 'cmp'; select.dispatchEvent(new window.Event('change')); await tick();
    assert.equal(document.body.dataset.skin, 'cmp');
    assert.ok(document.querySelector('.cmp-brand img').getAttribute('src').startsWith('data:image/png;base64,'));
    assert.equal(errors.length, 0);
  } finally { dom.window.close(); }
});

test('remote tree filters owners and forwards original download entry IDs', async () => {
  const { dom, window, document, errors } = await app();
  try {
    await discoverConsole(document);
    document.querySelector('[data-page="download"]').click();
    document.getElementById('downloadBtn').click(); await tick();
    const remote = document.getElementById('cmpRemoteTree');
    assert.ok(remote.textContent.includes('Alex'));
    assert.ok(remote.textContent.includes('Taylor'));
    assert.equal(remote.querySelectorAll('.cmp-file,.cmp-file-open,time').length, 0);
    assert.equal(remote.querySelectorAll('.console-local-copy').length, 3);
    assert.equal(remote.querySelector('[data-tree-branch="g:11223344:PPSA12345"] > summary .cmp-tree-meta').textContent, '24.0 MiB');
    assert.ok(remote.textContent.includes('Download this game to get its current save files.'));
    const filter = document.getElementById('cmpUserSelect');
    filter.value = '22aabbcc'; filter.dispatchEvent(new window.Event('change'));
    assert.ok(remote.textContent.includes('Taylor'));
    assert.ok(!remote.textContent.includes('Alex'));
    remote.querySelector('.cmp-check').click();
    document.getElementById('downloadSelectedBtn').click(); await tick();
    assert.deepEqual(Array.from(window.cmpFixture.calls.downloads.at(-1)), [124]);
    assert.equal(errors.length, 0);
  } finally { dom.window.close(); }
});

test('upload tree selects source entries without changing destination user', async () => {
  const { dom, window, document, errors } = await app();
  try {
    await discoverConsole(document);
    document.querySelector('[data-page="upload"]').click();
    document.getElementById('uploadBtn').click(); await tick();
    const destination = document.getElementById('userSelect');
    destination.value = '11223344';
    const filter = document.getElementById('cmpUserSelect');
    filter.value = '22aabbcc'; filter.dispatchEvent(new window.Event('change'));
    document.getElementById('cmpUploadTree').querySelector('.cmp-check').click();
    assert.equal(destination.value, '11223344');
    assert.deepEqual([...document.getElementById('uploadSaveSelect').selectedOptions].map((option) => option.value), ['124']);
    document.getElementById('confirmUploadBtn').click(); await tick();
    const upload = window.cmpFixture.calls.uploads[0];
    assert.deepEqual(Array.from(upload.entryIds), [124]);
    assert.equal(upload.userId, '11223344');
    assert.equal(errors.length, 0);
  } finally { dom.window.close(); }
});

test('local tree opens Garlic actions and external-folder upload stays supported', async () => {
  const { dom, window, document, errors } = await app();
  try {
    document.querySelector('[data-page="library"]').click(); await tick(); await tick();
    const local = document.getElementById('cmpLibraryTree');
    assert.equal(local.querySelectorAll('.cmp-file').length, 6);
    const file = local.querySelector('.cmp-file-open');
    file.dispatchEvent(new window.MouseEvent('contextmenu', { bubbles: true, clientX: 30, clientY: 30 }));
    const exportAction = [...document.querySelectorAll('.cmp-context button')].find((button) => button.textContent === 'Export');
    assert.ok(exportAction); exportAction.click(); await tick();
    assert.equal(window.cmpFixture.calls.exports[0].filename, 'sdimg_DATA');
    await discoverConsole(document);
    document.querySelector('[data-page="upload"]').click();
    document.getElementById('uploadBtn').click(); await tick();
    document.getElementById('addExternalFolderBtn').click(); await tick();
    assert.ok(document.getElementById('cmpUploadTree').textContent.includes('PPSA99999'));
    document.getElementById('confirmUploadBtn').click(); await tick();
    const upload = window.cmpFixture.calls.uploads[0];
    assert.equal(upload.uploadKind, 'external'); assert.equal(upload.externalImage, '/external/PPSA99999');
    assert.equal(errors.length, 0);
  } finally { dom.window.close(); }
});

test('a save folder or ZIP dropped on the Upload page becomes the external upload', async () => {
  const { dom, window, document, errors } = await app();
  try {
    const dropped = [];
    window.saveTransfer.useDroppedUploadItem = async (droppedPath) => {
      dropped.push(droppedPath);
      return droppedPath.endsWith('.zip') ? { kind: 'zip', folder: '/saves/external-zip-1', titleId: 'PPSA77777' }
        : { kind: 'folder', path: droppedPath };
    };
    const drop = (name, filePath) => {
      const event = new window.Event('drop', { bubbles: true, cancelable: true });
      event.dataTransfer = { types: ['Files'], files: [{ name, path: filePath }] };
      document.getElementById('uploadPage').dispatchEvent(event);
      return event;
    };
    await discoverConsole(document);
    document.querySelector('[data-page="upload"]').click();
    // The document refuses file drops elsewhere: the Upload page must win
    // (copy cursor, not the crossed-out one).
    let refused = 0;
    document.addEventListener('dragover', () => { refused++; });
    const over = new window.Event('dragover', { bubbles: true, cancelable: true });
    over.dataTransfer = { types: ['Files'], dropEffect: 'none' };
    document.getElementById('uploadPage').dispatchEvent(over);
    assert.equal(over.dataTransfer.dropEffect, 'copy');
    assert.equal(refused, 0, 'the page handler stops the document handler');
    // Before Prepare Upload: the drop prepares the upload with this save.
    const early = drop('PPSA99999', '/external/PPSA99999'); await tick(); await tick(); await tick();
    assert.equal(early.defaultPrevented, true);
    assert.deepEqual(dropped, ['/external/PPSA99999']);
    assert.ok(document.getElementById('cmpUploadTree').textContent.includes('PPSA99999'));
    assert.equal(document.getElementById('externalTitleId').value, 'PPSA99999');
    drop('backup.zip', '/downloads/backup.zip'); await tick(); await tick();
    assert.equal(document.getElementById('externalTitleId').value, 'PPSA77777');
    document.getElementById('confirmUploadBtn').click(); await tick();
    const upload = window.cmpFixture.calls.uploads[0];
    assert.equal(upload.uploadKind, 'external'); assert.equal(upload.externalImage, '/saves/external-zip-1');
    assert.deepEqual(dropped, ['/external/PPSA99999', '/downloads/backup.zip']);
    assert.equal(errors.length, 0);
  } finally { dom.window.close(); }
});

test('external skins reload, persist and render names as plain text', async () => {
  const { dom, window, document, errors } = await app();
  try {
    const original = await window.saveTransfer.getSkins();
    const custom = { ...original.skins[0], id: 'ext-custom', name: '<b>Custom Onion</b>', colors: { ...original.skins[0].colors, gold: '#aa9900' } };
    window.saveTransfer.getSkins = async () => ({ ...original, skins: [...original.skins, custom] });
    document.getElementById('reloadSkins').click(); await tick();
    const select = document.getElementById('uiLayout');
    select.value = custom.id; select.dispatchEvent(new window.Event('change')); await tick();
    assert.equal(window.cmpFixture.settings.uiLayout, custom.id);
    assert.equal(document.body.style.getPropertyValue('--gold'), '#aa9900');
    assert.ok(document.querySelector('.cmp-brand').textContent.includes(custom.name));
    assert.equal(document.querySelector('.cmp-brand b'), null);
    document.getElementById('reloadSkins').click(); await tick();
    assert.equal(select.value, custom.id);
    window.saveTransfer.getSkins = async () => original;
    document.getElementById('reloadSkins').click(); await tick();
    assert.equal(select.value, 'classic');
    assert.equal(document.body.dataset.layout, 'classic');
    assert.equal(document.body.style.getPropertyValue('--gold'), '');
    assert.equal(errors.length, 0);
  } finally { dom.window.close(); }
});

test('latest reload wins and older failures cannot overwrite its status', async () => {
  const { dom, window, document } = await app();
  try {
    const catalog = await window.saveTransfer.getSkins();
    const pending = [];
    window.saveTransfer.getSkins = () => new Promise((resolve, reject) => pending.push({ resolve, reject }));
    const button = document.getElementById('reloadSkins');
    button.click(); button.click();
    pending[1].resolve({ ...catalog, skins: [{ ...catalog.skins[0], id: 'ext-latest', name: 'Latest' }] }); await tick();
    pending[0].reject(new Error('Old failure')); await tick();
    assert.ok([...document.getElementById('uiLayout').options].some((o) => o.value === 'ext-latest'));
    assert.ok(!document.getElementById('layoutStatus').textContent.includes('Old failure'));
    button.click(); button.click();
    pending[3].resolve(catalog); await tick();
    pending[2].resolve({ skins: [], warnings: [] }); await tick();
    assert.equal(document.getElementById('uiLayout').options.length, 6);
  } finally { dom.window.close(); }
});

test('changing skins during a reload keeps the latest user choice', async () => {
  const { dom, window, document } = await app();
  try {
    const catalog = await window.saveTransfer.getSkins();
    let finish;
    window.saveTransfer.getSkins = () => new Promise((resolve) => { finish = resolve; });
    document.getElementById('reloadSkins').click();
    const select = document.getElementById('uiLayout');
    select.value = 'chill'; select.dispatchEvent(new window.Event('change')); await tick();
    finish(catalog); await tick();
    assert.equal(select.value, 'chill');
    assert.equal(document.body.dataset.skin, 'chill');
    assert.equal(window.cmpFixture.settings.uiLayout, 'chill');
  } finally { dom.window.close(); }
});

test('color changes and reloads preserve remote, upload and local tree nodes and position', async () => {
  const { dom, window, document } = await app();
  try {
    await discoverConsole(document);
    document.querySelector('[data-page="download"]').click();
    document.getElementById('downloadBtn').click(); await tick();
    const liveRemote = document.getElementById('cmpRemoteTree');
    const liveContent = liveRemote.firstElementChild, liveBranch = liveRemote.querySelector('details');
    liveBranch.open = false; liveRemote.scrollTop = 75;
    const select = document.getElementById('uiLayout');
    select.value = 'chill'; select.dispatchEvent(new window.Event('change')); await tick();
    document.getElementById('reloadSkins').click(); await tick();
    assert.equal(liveRemote.firstElementChild, liveContent);
    assert.equal(liveRemote.querySelector('details'), liveBranch);
    assert.equal(liveBranch.open, false);
    assert.equal(liveRemote.scrollTop, 75);
    document.getElementById('finishBtn').click(); await tick();
    document.querySelector('[data-page="upload"]').click();
    document.getElementById('uploadBtn').click(); await tick();
    document.getElementById('uploadModalCloseBtn').click();
    document.querySelector('[data-page="library"]').click(); await tick(); await tick();
    const trees = ['cmpRemoteTree', 'cmpUploadTree', 'cmpLibraryTree'].map((id) => document.getElementById(id));
    const snapshots = trees.map((tree) => {
      const branch = tree.querySelector('details');
      if (tree.id === 'cmpRemoteTree') assert.equal(branch, null);
      else { assert.ok(branch, tree.id); branch.open = false; }
      tree.scrollTop = 75;
      return { content: tree.firstElementChild, branch, scroll: tree.scrollTop };
    });
    const focused = document.getElementById('cmpLibraryTree').querySelector('summary'); focused.focus();
    select.value = 'chill'; select.dispatchEvent(new window.Event('change')); await tick();
    document.getElementById('reloadSkins').click(); await tick();
    trees.forEach((tree, index) => {
      assert.equal(tree.firstElementChild, snapshots[index].content);
      assert.equal(tree.querySelector('details'), snapshots[index].branch);
      if (snapshots[index].branch) assert.equal(tree.querySelector('details').open, false);
      assert.equal(tree.scrollTop, snapshots[index].scroll);
    });
    assert.equal(document.activeElement, focused);
    document.querySelector('[data-page="settings"]').click();
    select.value = 'evil'; select.dispatchEvent(new window.Event('change')); await tick();
    trees.forEach((tree, index) => assert.equal(tree.firstElementChild, snapshots[index].content));
  } finally { dom.window.close(); }
});

test('skin warnings remain visible after saving and options sort by display name', async () => {
  const { dom, window, document } = await app();
  try {
    const original = await window.saveTransfer.getSkins();
    window.saveTransfer.getSkins = async () => ({ ...original, skins: original.skins.slice().reverse(), warnings: ['Example invalid color warning'] });
    document.getElementById('reloadSkins').click(); await tick();
    const select = document.getElementById('uiLayout');
    const names = [...select.options].slice(1).map((option) => option.textContent);
    assert.deepEqual(names, names.slice().sort(new Intl.Collator(undefined, { sensitivity: 'base', numeric: true }).compare));
    select.value = 'chill'; select.dispatchEvent(new window.Event('change')); await tick();
    assert.equal(document.getElementById('layoutStatus').textContent, 'Skin saved.');
    assert.equal(document.getElementById('skinWarnings').hidden, false);
    assert.ok(document.getElementById('skinWarningList').textContent.includes('Example invalid color warning'));
    window.saveTransfer.getSkins = async () => original;
    document.getElementById('reloadSkins').click(); await tick();
    assert.equal(document.getElementById('skinWarnings').hidden, true);
  } finally { dom.window.close(); }
});

test('mascots load only on selection and stale artwork cannot replace a newer skin', async () => {
  const { dom, window, document } = await app();
  try {
    const select = document.getElementById('uiLayout');
    const calls = [];
    window.saveTransfer.getSkinMascot = (id) => new Promise((resolve) => calls.push({ id, resolve }));
    const original = await window.saveTransfer.getSkins();
    assert.ok(original.skins.every((skin) => !skin.mascot));
    select.value = 'classic'; select.dispatchEvent(new window.Event('change')); await tick();
    document.getElementById('reloadSkins').click(); await tick();
    assert.equal(calls.length, 0);
    select.value = 'evil'; select.dispatchEvent(new window.Event('change'));
    select.value = 'chill'; select.dispatchEvent(new window.Event('change'));
    assert.deepEqual(calls.map((call) => call.id), ['evil', 'chill']);
    calls[1].resolve({ mascot: 'data:image/png;base64,bmV3', warnings: [] }); await tick();
    calls[0].resolve({ mascot: 'data:image/png;base64,b2xk', warnings: ['Obsolete mascot warning'] }); await tick();
    assert.equal(document.querySelector('.cmp-brand img').getAttribute('src'), 'data:image/png;base64,bmV3');
    assert.ok(!document.getElementById('skinWarningList').textContent.includes('Obsolete mascot warning'));
  } finally { dom.window.close(); }
});

test('unchanged reload keeps the current mascot and changed artwork revision reloads it', async () => {
  const { dom, window, document } = await app();
  try {
    const original = await window.saveTransfer.getSkins();
    const realMascot = window.saveTransfer.getSkinMascot;
    const calls = [];
    window.saveTransfer.getSkinMascot = async (id) => { calls.push(id); return realMascot(id); };
    const image = document.querySelector('.cmp-brand img');
    const initial = image.getAttribute('src');
    document.getElementById('reloadSkins').click(); await tick();
    assert.deepEqual(calls, []);
    assert.equal(image.getAttribute('src'), initial);
    window.saveTransfer.getSkins = async () => ({ ...original, skins: original.skins.map((skin) => skin.id === 'cmp' ? { ...skin, mascotRevision: skin.mascotRevision + '-edited' } : skin) });
    document.getElementById('reloadSkins').click(); await tick();
    assert.deepEqual(calls, ['cmp']);
  } finally { dom.window.close(); }
});

test('sidebar skin selector sits below source users and saves each selection once', async () => {
  const { dom, window, document, errors } = await app();
  try {
    const sidebar = document.getElementById('uiLayout');
    const panel = document.getElementById('sidebarSkinPanel');
    const source = document.getElementById('cmpUserPanel');
    assert.ok(sidebar.closest('.sidebar'));
    assert.equal(document.getElementById('settingsPage').querySelector('#uiLayout'), null);
    assert.equal(document.querySelectorAll('#uiLayout').length, 1);
    assert.equal(panel.previousElementSibling, source);
    const before = window.cmpFixture.calls.settings.length;
    sidebar.value = 'chill'; sidebar.dispatchEvent(new window.Event('change')); await tick();
    assert.equal(document.body.dataset.skin, 'chill');
    assert.equal(window.cmpFixture.settings.uiLayout, 'chill');
    assert.equal(window.cmpFixture.calls.settings.length, before + 1);
    assert.equal(document.getElementById('layoutStatus').textContent, 'Skin saved.');
    sidebar.value = 'green'; sidebar.dispatchEvent(new window.Event('change')); await tick();
    assert.equal(document.body.dataset.skin, 'green');
    assert.equal(window.cmpFixture.calls.settings.length, before + 2);
    assert.deepEqual(errors, []);
  } finally { dom.window.close(); }
});

test('sidebar Open and Reload use one folder action and preserve sorted skin choices', async () => {
  const { dom, window, document } = await app();
  try {
    const sidebar = document.getElementById('uiLayout');
    sidebar.value = 'evil'; sidebar.dispatchEvent(new window.Event('change')); await tick();
    let opens = 0, reloads = 0;
    const original = await window.saveTransfer.getSkins();
    window.saveTransfer.openSkinsFolder = async () => { opens++; return '/GarlicTransfer/Skins'; };
    window.saveTransfer.getSkins = async () => { reloads++; return original; };
    document.getElementById('openSkinsFolder').click(); await tick();
    assert.equal(opens, 1);
    document.getElementById('reloadSkins').click(); await tick();
    assert.equal(reloads, 1);
    assert.equal(sidebar.value, 'evil');
    const custom = { ...original.skins[0], id: 'ext-added', name: 'Added Onion' };
    window.saveTransfer.getSkins = async () => ({ ...original, skins: [...original.skins.slice().reverse(), custom] });
    document.getElementById('reloadSkins').click(); await tick();
    assert.ok([...sidebar.options].some((option) => option.value === 'ext-added'));
    const names = [...sidebar.options].slice(1).map((option) => option.textContent);
    assert.deepEqual(names, names.slice().sort(new Intl.Collator(undefined, { sensitivity: 'base', numeric: true }).compare));
    assert.equal(sidebar.value, 'evil');
    window.saveTransfer.openSkinsFolder = async () => { throw new Error('Example folder error'); };
    document.getElementById('openSkinsFolder').click(); await tick();
    assert.ok(document.getElementById('layoutStatus').textContent.includes('Example folder error'));
  } finally { dom.window.close(); }
});

test('sidebar selector remains available in Garlic Classic and can restore a tree skin', async () => {
  const { dom, window, document } = await app();
  try {
    const sidebar = document.getElementById('uiLayout');
    sidebar.value = 'classic'; sidebar.dispatchEvent(new window.Event('change')); await tick();
    assert.equal(document.body.dataset.layout, 'classic');
    assert.equal(sidebar.closest('[hidden], .cmp-only'), null);
    sidebar.value = 'halo'; sidebar.dispatchEvent(new window.Event('change')); await tick();
    assert.equal(document.body.dataset.skin, 'halo');
    assert.equal(document.body.dataset.layout, 'cmp');
    assert.equal(window.cmpFixture.settings.uiLayout, 'halo');
  } finally { dom.window.close(); }
});

test('upload checkbox changes keep console and upload tree nodes in place', async () => {
  const { dom, window, document } = await app();
  try {
    await discoverConsole(document);
    document.querySelector('[data-page="upload"]').click();
    document.getElementById('uploadBtn').click(); await tick();
    const remote = document.getElementById('cmpRemoteTree'), upload = document.getElementById('cmpUploadTree');
    const remoteNode = remote.firstElementChild, uploadNode = upload.firstElementChild;
    const checkbox = upload.querySelector('.cmp-check');
    checkbox.click();
    assert.equal(remote.firstElementChild, remoteNode);
    assert.equal(upload.firstElementChild, uploadNode);
    assert.ok(document.getElementById('cmpUploadSummary').textContent.startsWith('2 save entries'));
    checkbox.click();
    assert.equal(upload.firstElementChild, uploadNode);
    assert.ok(document.getElementById('cmpUploadSummary').textContent.startsWith('0 save entries'));
  } finally { dom.window.close(); }
});

test('refreshing the same local profile preserves the selected save', async () => {
  const { dom, document } = await app();
  try {
    document.querySelector('[data-page="library"]').click(); await tick(); await tick();
    document.querySelector('#cmpLibraryTree .cmp-file-open').click();
    const name = document.getElementById('selectedSaveName').textContent;
    assert.equal(document.getElementById('selectedSavePanel').hidden, false);
    document.getElementById('refreshMySavesBtn').click(); await tick(); await tick();
    assert.equal(document.getElementById('selectedSavePanel').hidden, false);
    assert.equal(document.getElementById('selectedSaveName').textContent, name);
    assert.equal(document.querySelectorAll('#cmpLibraryTree .cmp-file-selected').length, 1);
  } finally { dom.window.close(); }
});

test('an older local inventory cannot replace the newest refresh', async () => {
  const { dom, window, document } = await app();
  try {
    document.querySelector('[data-page="library"]').click(); await tick(); await tick();
    const pending = [];
    window.saveTransfer.storageInventory = () => new Promise((resolve) => pending.push(resolve));
    document.dispatchEvent(new window.Event('local-save-replaced'));
    document.dispatchEvent(new window.Event('local-save-replaced'));
    assert.equal(pending.length, 2);
    const entry = window.cmpFixture.local[0];
    const state = await window.saveTransfer.storageState();
    pending[1]({ ...state, users: window.cmpFixture.users, entries: [{ ...entry, files: [{ ...entry.files[0], file: 'newest-save' }] }], warnings: [] }); await tick();
    pending[0]({ ...state, users: window.cmpFixture.users, entries: [{ ...entry, files: [{ ...entry.files[0], file: 'older-save' }] }], warnings: [] }); await tick();
    assert.ok(document.getElementById('cmpLibraryTree').textContent.includes('newest-save'));
    assert.ok(!document.getElementById('cmpLibraryTree').textContent.includes('older-save'));
  } finally { dom.window.close(); }
});

test('tree mode skips Classic rows and switching keeps ended console lists empty', async () => {
  const { dom, window, document } = await app();
  try {
    const classicEntries = document.getElementById('entries');
    await discoverConsole(document);
    document.querySelector('[data-page="download"]').click();
    document.getElementById('downloadBtn').click(); await tick();
    assert.equal(classicEntries.querySelectorAll('.entry-check').length, 0);
    document.getElementById('finishBtn').click(); await tick();
    document.querySelector('[data-page="library"]').click(); await tick(); await tick();
    assert.equal(document.getElementById('myTitleEntries'), null);
    const select = document.getElementById('uiLayout');
    select.value = 'classic'; select.dispatchEvent(new window.Event('change')); await tick();
    assert.equal(classicEntries.querySelectorAll('.entry-check').length, 0);
    assert.ok(document.getElementById('classicLibraryTree').textContent.includes('Adventure Game'));
    const entry = window.cmpFixture.local[0];
    window.saveTransfer.localSaves = async () => ({ entries: [{ ...entry, files: [{ ...entry.files[0], file: 'classic-refresh-save' }] }], warnings: [] });
    document.getElementById('refreshMySavesBtn').click(); await tick(); await tick();
    select.value = 'cmp'; select.dispatchEvent(new window.Event('change')); await tick();
    assert.ok(document.getElementById('cmpLibraryTree').textContent.includes('classic-refresh-save'));
    const classicTitles = document.getElementById('classicLibraryTree').firstElementChild;
    document.getElementById('refreshMySavesBtn').click(); await tick(); await tick();
    assert.equal(document.getElementById('classicLibraryTree').firstElementChild, classicTitles);
  } finally { dom.window.close(); }
});

test('Classic selects from a large save tree without rebuilding hidden tables', async () => {
  const { dom, window, document } = await app(window => {
    window.cmpFixture.settings.uiLayout = 'classic';
    window.saveTransfer.localSaves = async () => ({ warnings: [], entries: Array.from({ length: 1000 }, (_, index) => ({
      id: index, owner: '11223344', title: `PPSA${String(index).padStart(5, '0')}`, name: `Game ${index}`,
      files: [{ file: 'sdimg_DATA', path: `/saves/${index}/sdimg_DATA`, size: 1 }],
    })) });
  });
  try {
    document.querySelector('[data-page="library"]').click(); await tick(); await tick();
    const tree = document.getElementById('classicLibraryTree');
    assert.equal(tree.querySelectorAll('.cmp-file-open').length, 1000);
    for (const id of ['myTitleEntries', 'mySaveEntries', 'myTitleList', 'myTitleSaveList', 'browseLocalBtn', 'localBrowser']) {
      assert.equal(document.getElementById(id), null);
    }
    let tableRows = 0;
    const create = document.createElement.bind(document);
    document.createElement = (name, ...args) => { if (name.toLowerCase() === 'tr') tableRows++; return create(name, ...args); };
    const file = tree.querySelector('.cmp-file-open');
    file.click();
    assert.equal(document.getElementById('selectedSavePanel').hidden, false);
    assert.equal(tree.querySelector('.cmp-file-open'), file);
    assert.equal(tableRows, 0);
    assert.equal(window.cmpFixture.calls.exports.length, 0);
  } finally { dom.window.close(); }
});

test('other content stays available in tree mode', async () => {
  const { dom, window, document } = await app();
  try {
    const extra = { id: 900, owner: '11223344', title: 'PPSA99999', name: 'Application Entry', kind: 'app', size: 4096 };
    window.cmpFixture.emit({ type: 'entries', entries: [...window.cmpFixture.entries, extra], users: window.cmpFixture.users }); await tick();
    assert.equal(document.getElementById('otherBlock').hidden, false);
    assert.ok(document.getElementById('appEntries').textContent.includes('Application Entry'));
    assert.equal(document.getElementById('entries').querySelectorAll('.entry-check').length, 0);
  } finally { dom.window.close(); }
});

test('a Library save re-signed for another account asks before it goes to a PS5 user', async () => {
  const { dom, window, document, errors } = await app(window => {
    window.cmpFixture.users[0].accountId = '136217b182100f2c';
    window.saveTransfer.inventory = async () => ({ users: window.cmpFixture.users, entries: [
      { id: 'a1', owner: '136217b182100f2c', accountId: '136217b182100f2c', title: 'PPSA12345', name: 'Adventure Game', kind: 'save', downloaded: true },
      { id: 'b1', owner: '62ab595a5643ca0b', accountId: '62ab595a5643ca0b', title: 'PPSA54321', name: 'Racing Game', kind: 'save', downloaded: true },
    ] });
  });
  try {
    await discoverConsole(document);
    const uploads = [];
    window.saveTransfer.upload = value => { uploads.push(JSON.parse(JSON.stringify(value))); return new Promise(() => {}); };
    const asked = [];
    window.saveTransfer.confirm = async message => { asked.push([message, 'Save for another account']); return false; };
    document.querySelector('[data-page="upload"]').click();
    document.getElementById('uploadBtn').click(); await tick(); await tick();
    const users = document.getElementById('userSelect');
    users.value = [...users.options].find(option => option.dataset.accountId === '136217b182100f2c').value;
    const pick = id => { for (const option of document.getElementById('uploadSaveSelect').options) option.selected = option.value === id; };
    pick('b1');
    document.getElementById('confirmUploadBtn').click(); await tick(); await tick();
    assert.equal(asked.length, 1);
    assert.equal(asked[0][1], 'Save for another account');
    assert.match(asked[0][0], /Racing Game \(PPSA54321\) is re-signed for Account ID 62ab595a5643ca0b, not for Alex \(Account ID 136217b182100f2c\)/);
    assert.deepEqual(uploads, [], 'nothing is sent without a yes');
    assert.match(document.getElementById('status').textContent, /Re-sign the save for the Account ID of this PS5 user/);
    pick('a1');
    document.getElementById('confirmUploadBtn').click(); await tick(); await tick();
    assert.equal(asked.length, 1, 'no question when the accounts match');
    assert.equal(uploads.length, 1);
    assert.equal(errors.length, 0);
  } finally { dom.window.close(); }
});
