const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM, VirtualConsole } = require('jsdom');

const root = path.resolve(__dirname, '..');
const ACCOUNT = '0102030405060708';
const plain = value => JSON.parse(JSON.stringify(value));

// Function = Wait For UI
async function until(check, message = 'LocalFolder UI did not settle') {
  const limit = Date.now() + 5000;
  while (!check()) {
    if (Date.now() >= limit) assert.fail(message);
    await new Promise(resolve => setTimeout(resolve, 5));
  }
}

// Function = Local Folder Fixture
async function fixture(t, { layout = 'cmp', unknown = false, empty = false, batch = false } = {}) {
  const errors = [], calls = { inputs: [], jobs: [], publish: [], opened: [], replacements: [], exports: [], outputs: [] };
  const entry = { id: `LocalFolder/${unknown ? 'random.zip' : 'CUSA12345/SAVE'}`, owner: 'localfolder', localSource: 'localfolder',
    title: unknown ? 'random.zip' : 'CUSA12345', name: unknown ? 'random.zip' : 'PS4 Game', storageRoot: '/profiles/Saves',
    ...(unknown ? {} : { platform: 'ps4' }), files: [{ file: unknown ? 'random.zip' : 'SAVE', path: 'LocalFolder/source', size: 1024 }] };
  const canonical = { id: `${ACCOUNT}/PPSA99999`, owner: ACCOUNT, accountId: ACCOUNT, localSource: 'pc', title: 'PPSA99999',
    storageRoot: '/profiles/Saves', files: [{ file: 'sdimg_READY', path: `${ACCOUNT}/PPSA99999/sdimg_READY`, size: 2048 }] };
  const info = { root: '/work/decrypted', titleId: 'CUSA12345', platform: 'ps4', accountId: ACCOUNT,
    files: [{ path: 'save.dat', size: 8, protected: false }], saves: [] };
  if (batch) {
    info.titleId = '';
    info.saves = ['CUSA12345', 'CUSA54321'].map((titleId, index) => ({
      root: `${info.root}/save${index}`, label: `save${index}`, titleId, platform: 'ps4', accountId: ACCOUNT,
      gameName: `PS4 Game ${index}`, encryptedName: `SAVE${index}`,
    }));
    info.files = info.saves.map((save, index) => ({ path: `save${index}/save.dat`, size: 8, protected: false }));
  }
  let published = false, rejectReplace = false;
  const state = { accounts: [{ id: ACCOUNT, name: 'Target owner' }], selectedId: ACCOUNT, displayMode: 'name', useCurrent: false };
  const virtualConsole = new VirtualConsole();
  virtualConsole.on('jsdomError', error => errors.push(error.message));
  const dom = new JSDOM(fs.readFileSync(path.join(root, 'electron/index.html'), 'utf8'), {
    url: `file://${path.join(root, 'electron/index.html')}`, runScripts: 'dangerously', resources: 'usable', virtualConsole,
    beforeParse(window) {
      window.TextEncoder = TextEncoder; window.TextDecoder = TextDecoder;
      window.eval(fs.readFileSync(path.join(__dirname, 'fixtures/cmp_bridge.js'), 'utf8'));
      const skins = require('../electron/skins.cjs'), bundled = path.join(root, 'electron/skins');
      window.saveTransfer.getSkins = async () => skins.loadSkins(bundled, '/not-present');
      window.saveTransfer.getSkinMascot = async id => skins.getSkinMascot(bundled, '/not-present', id);
      window.saveTransfer.checkForUpdates = async () => ({ updateAvailable: false });
      window.saveTransfer.storageInventory = async () => ({ libraryRoot: '/profiles', root: '/profiles/Saves', warnings: [],
        users: [{ id: ACCOUNT, name: 'Owner' }, { id: 'localfolder', name: 'LocalFolder' }],
        entries: [canonical, ...(empty ? [] : [entry]), ...(published ? [{ ...canonical, id: `${ACCOUNT}/CUSA12345`, title: 'CUSA12345',
          files: [{ file: 'SAVE', path: `${ACCOUNT}/CUSA12345/SAVE`, size: 1024 }] }] : [])] });
      window.saveTransfer.exportLocalSave = async options => { calls.exports.push(plain(options)); return { destination: '/exports/SAVE.zip' }; };
      window.saveTransfer.chooseExternalSave = async () => '/replacement/SAVE';
      window.saveTransfer.importLocalSave = async options => {
        calls.replacements.push(plain(options));
        if (rejectReplace) throw new Error('Save storage changed. Refresh the library.');
        return { backup: '/backups/SAVE' };
      };
      window.saveEditor.openLocalFolder = async library => { calls.opened.push(library); return `${library}/Saves/LocalFolder`; };
      window.saveEditor.localFile = async options => { calls.inputs.push(plain(options)); return [`/profiles/Saves/${entry.id}`]; };
      window.saveEditor.run = async options => {
        calls.jobs.push(plain(options));
        return options.operation === 'decrypt' ? { operation: 'decrypt', workspace: info.root, archivePath: '/work/decrypted.zip',
          temporaryId: 'workspace', info: plain(info) } : { output: '/exports/result.zip' };
      };
      window.saveEditor.publishLocalFolder = async options => {
        calls.publish.push(plain(options)); published = true;
        return { saveCount: 1, paths: [`/profiles/Saves/${ACCOUNT}/CUSA12345/SAVE`] };
      };
      window.saveEditor.chooseOutput = async name => { calls.outputs.push(name); return '/exports/result.zip'; };
      window.saveAccounts = {
        getState: async () => plain(state),
        add: async () => plain(state), rename: async () => plain(state), remove: async () => plain(state),
        select: async id => { state.selectedId = id; return plain(state); },
        setDisplayMode: async mode => { state.displayMode = mode; return plain(state); },
        setUseCurrent: async value => { state.useCurrent = value; return plain(state); },
      };
    },
  });
  t.after(() => dom.window.close());
  await new Promise(resolve => dom.window.addEventListener('load', resolve, { once: true }));
  const { window } = dom, { document } = window, el = id => document.getElementById(id);
  await until(() => el('targetAccountSelect').querySelector(`option[value="${ACCOUNT}"]`));
  if (layout === 'classic') {
    el('uiLayout').value = 'classic'; el('uiLayout').dispatchEvent(new window.Event('change'));
    await until(() => document.body.dataset.layout === 'classic');
  }
  document.querySelector('[data-page="library"]').click();
  await until(() => !el('refreshMySavesBtn').disabled && [...el('localUserSelect').options].some(option => option.value === 'localfolder'));
  el('localUserSelect').value = 'localfolder'; el('localUserSelect').dispatchEvent(new window.Event('change'));
  const tree = el(layout === 'classic' ? 'classicLibraryTree' : 'cmpLibraryTree');
  await until(() => !el('refreshMySavesBtn').disabled && (empty || tree.querySelector('.cmp-file-open')));
  return { window, document, el, tree, calls, errors, info, entry, rejectReplacement: () => { rejectReplace = true; },
    idle: () => until(() => !el('refreshMySavesBtn').disabled) };
}

for (const layout of ['cmp', 'classic']) {
  test(`${layout} browses LocalFolder as a source and uses normal PS4 decrypt/encrypt actions`, async t => {
    const f = await fixture(t, { layout });
    assert.equal(f.el('resignInboxPanel'), null);
    assert.equal(f.el('localUserSelect').selectedOptions[0].textContent, 'LocalFolder');
    assert.ok(!f.tree.textContent.includes('sdimg_READY'));
    assert.equal(f.tree.querySelectorAll('.cmp-file').length, 1);
    f.tree.querySelector('.cmp-file-open').click();
    assert.equal(f.el('uploadSaveBtn').disabled, true);
    f.el('mySaveDecryptBtn').click();
    await until(() => f.calls.jobs.length === 1 && !f.el('encryptSaveBtn').disabled);
    assert.equal(f.calls.inputs[0].localSource, 'localfolder');
    assert.equal(f.calls.inputs[0].storageRoot, '/profiles/Saves');
    assert.equal(f.calls.jobs[0].platform, 'ps4');
    assert.equal(f.el('reRegionBtn').disabled, true);
    f.el('encryptSaveBtn').click();
    await until(() => f.calls.publish.length === 1 && !f.el('encryptSaveBtn').disabled);
    const saved = f.calls.publish[0];
    assert.equal(saved.operation, 'encrypt');
    assert.equal(saved.platform, 'ps4');
    assert.equal(saved.accountId, ACCOUNT);
    assert.equal(saved.workspace, f.info.root);
    assert.equal(saved.localSource, 'localfolder');
    assert.equal(saved.storageRoot, '/profiles/Saves');
    assert.deepEqual(f.calls.outputs, []);
    assert.ok(f.tree.textContent.includes('SAVE'));
    assert.match(f.el('mySavesStatus').textContent, /LocalFolder originals were kept/);
    assert.deepEqual(f.errors, []);
  });
}

test('an unknown ZIP leaves detection to the backend and retains its detected PS4 platform for encryption', async t => {
  const f = await fixture(t, { unknown: true });
  f.tree.querySelector('.cmp-file-open').click(); f.el('mySaveDecryptBtn').click();
  await until(() => f.calls.jobs.length === 1 && !f.el('encryptSaveBtn').disabled);
  assert.equal(f.calls.jobs[0].platform, undefined);
  f.el('encryptSaveBtn').click();
  await until(() => f.calls.publish.length === 1 && !f.el('encryptSaveBtn').disabled);
  assert.equal(f.calls.publish[0].platform, 'ps4');
  assert.deepEqual(f.errors, []);
});

test('a multi-CUSA LocalFolder workspace keeps Save & encrypt available and publishes through the normal account workflow', async t => {
  const f = await fixture(t, { unknown: true, batch: true });
  f.tree.querySelector('.cmp-file-open').click(); f.el('mySaveDecryptBtn').click();
  await until(() => f.calls.jobs.length === 1 && !f.el('encryptSaveBtn').disabled);
  assert.equal(f.el('workspaceGameId').textContent, 'Multiple Game IDs');
  assert.equal(f.el('workspaceBatchWarning').hidden, true);
  assert.match(f.el('encryptSaveBtn').textContent, /Encrypt all 2 saves/);
  f.el('encryptSaveBtn').click();
  await until(() => f.calls.publish.length === 1 && !f.el('encryptSaveBtn').disabled);
  assert.equal(f.calls.publish[0].operation, 'encrypt');
  assert.equal(f.calls.publish[0].workspace, f.info.root);
  assert.equal(f.calls.publish[0].platform, 'ps4');
  assert.equal(f.calls.publish[0].accountId, ACCOUNT);
  assert.equal(f.calls.publish[0].useRemoteOracle, true);
  assert.equal(f.calls.jobs.length, 1);
  assert.deepEqual(f.calls.outputs, []);
  assert.deepEqual(f.errors, []);
});

test('LocalFolder export and replace retain the mixed source and root, with stale-root failures reported', async t => {
  const f = await fixture(t);
  f.tree.querySelector('.cmp-file-open').click(); f.el('mySaveExportBtn').click();
  await until(() => f.calls.exports.length === 1 && !f.el('refreshMySavesBtn').disabled);
  assert.equal(f.calls.exports[0].localSource, 'localfolder');
  assert.equal(f.calls.exports[0].storageRoot, '/profiles/Saves');
  f.el('mySaveImportBtn').click(); await until(() => f.el('importModal').open);
  assert.match(f.el('importWarning').textContent, /backup will be kept/i);
  f.el('confirmImportBtn').click();
  await until(() => f.calls.replacements.length === 1 && !f.el('confirmImportBtn').disabled);
  assert.equal(f.calls.replacements[0].localSource, 'localfolder');
  assert.equal(f.calls.replacements[0].storageRoot, '/profiles/Saves');
  await f.idle();
  f.tree.querySelector('.cmp-file-open').click();
  f.rejectReplacement(); f.el('mySaveImportBtn').click(); await until(() => f.el('importModal').open);
  f.el('confirmImportBtn').click();
  await until(() => f.calls.replacements.length === 2 && f.el('status').textContent.includes('Save storage changed'));
  assert.equal(f.calls.replacements[1].storageRoot, '/profiles/Saves');
  assert.deepEqual(f.errors, []);
});

test('an empty LocalFolder remains selectable and opens from the toolbar', async t => {
  const f = await fixture(t, { empty: true });
  assert.equal(f.el('localUserSelect').value, 'localfolder');
  assert.equal(f.tree.querySelector('.cmp-file-open'), null);
  f.el('openLocalFolderBtn').click();
  await until(() => f.calls.opened.length && !f.el('openLocalFolderBtn').disabled);
  assert.deepEqual(f.calls.opened, ['/profiles']);
  assert.equal(f.el('localUserSelect').value, 'localfolder');
  assert.deepEqual(f.errors, []);
});
