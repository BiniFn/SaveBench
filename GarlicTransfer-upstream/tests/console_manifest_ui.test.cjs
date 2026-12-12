const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM, VirtualConsole } = require('jsdom');

const root = path.resolve(__dirname, '..');
const source = '/profiles/Saves';
const receiver = '/profiles/Transfer-Metadata/112233445566';
const accountId = '0102030405060708';
const save = { id: `${accountId}/PPSA12345`, owner: accountId, accountId, title: 'PPSA12345', name: 'Adventure',
  kind: 'save', localSource: 'pc', storage: true, storageRoot: source, downloaded: true,
  files: [{ file: 'sdimg_DATA', path: `${accountId}/PPSA12345/sdimg_DATA`, size: 4096 }] };

// Function = Wait For UI
async function until(condition) {
  const deadline = Date.now() + 5000;
  while (!condition()) {
    if (Date.now() > deadline) assert.fail('Console manifest UI did not settle');
    await new Promise(resolve => setTimeout(resolve, 10));
  }
}

// Function = Manifest Fixture
async function fixture(t, { mismatch = false, fetch = false, upload = true, multiple = false } = {}) {
  const errors = [], calls = { inventory: [], downloads: [], uploads: [], opened: [] };
  const virtualConsole = new VirtualConsole();
  virtualConsole.on('jsdomError', error => errors.push(error.message));
  const dom = new JSDOM(fs.readFileSync(path.join(root, 'electron/index.html'), 'utf8'), {
    url: `file://${path.join(root, 'electron/index.html')}`, runScripts: 'dangerously', resources: 'usable', virtualConsole,
    beforeParse(window) {
      window.TextEncoder = TextEncoder; window.TextDecoder = TextDecoder;
      window.eval(fs.readFileSync(path.join(__dirname, 'fixtures/cmp_bridge.js'), 'utf8'));
      window.saveTransfer.getSkins = async () => ({ skins: [{ id: 'cmp', name: 'Spicy Garlic', colors: {} }], warnings: [] });
      window.saveTransfer.getSkinMascot = async () => ({ mascot: 'data:image/png;base64,AA==' });
      window.saveTransfer.checkForUpdates = async () => ({ updateAvailable: false });
      window.saveTransfer.discover = async () => [{ type: 'PS5', host: '192.168.0.125', hostId: '112233445566', firmware: '14230000', name: 'Receiver' }];
      window.saveTransfer.localProfiles = async () => ({ profiles: [{ id: 'AABBCCDDEEFF', name: 'Source', path: '/profiles/Transfer-Metadata/AABBCCDDEEFF',
        users: ['11223344'], userDetails: [{ id: '11223344', accountId, name: 'Owner' }], save_count: 1, format: 'garlic-console-manifest' }] });
      window.saveTransfer.localSaves = async () => ({ entries: [save], warnings: [] });
      const entries = multiple ? [save, { ...save, id: `${accountId}/CUSA54321`, title: 'CUSA54321', name: 'PS4 Adventure',
        files: [{ file: 'sdimg_DATA', path: `${accountId}/CUSA54321/sdimg_DATA`, size: 4096 },
          { file: 'DATA.bin', path: `${accountId}/CUSA54321/DATA.bin`, size: 96 }] }] : [save];
      const storage = () => ({ libraryRoot: window.cmpFixture.settings.output, root: `${window.cmpFixture.settings.output}/Saves`,
        users: [{ id: accountId, name: 'Owner' }, { id: 'localfolder', name: 'LocalFolder' }], entries, warnings: [] });
      window.saveTransfer.storageState = async () => storage();
      window.saveTransfer.storageInventory = async () => storage();
      const users = [{ id: '22aabbcc', name: 'Owner', accountId: mismatch ? '1111111111111111' : accountId }];
      let ready = !fetch;
      window.saveTransfer.inventory = async value => {
        calls.inventory.push(JSON.parse(JSON.stringify(value)));
        if (!ready) throw new Error('Manifest not found');
        return { entries, users, root: source };
      };
      window.saveTransfer.download = async value => {
        calls.downloads.push(JSON.parse(JSON.stringify(value)));
        ready = true;
        window.cmpFixture.emit({ type: 'done', metadataOnly: true, users });
      };
      window.saveTransfer.upload = async value => { calls.uploads.push(JSON.parse(JSON.stringify(value))); };
      window.saveTransfer.chooseOutput = async () => '/other-library';
      window.saveAccounts = { getState: async () => ({ accounts: [{ id: accountId, name: 'Saved Owner' }], displayMode: 'name' }) };
      window.saveEditor.openLocalFolder = async library => calls.opened.push(library);
    },
  });
  t.after(() => dom.window.close());
  await new Promise(resolve => dom.window.addEventListener('load', resolve, { once: true }));
  const { window } = dom, { document } = window;
  const el = id => document.getElementById(id);
  await until(() => document.body.dataset.layout === 'cmp');
  el('discoverBtn').click();
  await until(() => document.querySelector('#consoleLocatorRows input[data-role="ofw"]'));
  document.querySelector('#consoleLocatorRows input[data-role="ofw"]').click();
  document.querySelector('[data-page="library"]').click();
  await until(() => document.querySelector('#cmpLibraryTree .cmp-file-open') && !el('refreshMySavesBtn').disabled);
  if (upload) {
    document.querySelector('#cmpLibraryTree .cmp-file-open').click();
    el('uploadSaveBtn').click();
    await until(() => calls.inventory.length);
  }
  return { document, window, el, calls, errors };
}

for (const fetch of [false, true]) {
  test(`Save storage upload matches the real account on the receiving console${fetch ? ' after fetching its profile' : ''}`, async t => {
    const f = await fixture(t, { fetch });
    await until(() => !f.el('confirmUploadBtn').hidden);
    assert.equal(f.el('userSelect').value, '22aabbcc');
    assert.deepEqual(f.calls.inventory.at(-1), { metadata: `${receiver}/manifest.json`, storage: true });
    f.el('confirmUploadBtn').click();
    await until(() => f.calls.uploads.length);
    const sent = f.calls.uploads[0];
    assert.equal(sent.consoleManifest, true);
    assert.equal(sent.storage, true);
    assert.equal(sent.storageRoot, source);
    assert.equal(sent.userId, '22aabbcc');
    assert.equal(sent.assets, source);
    assert.equal(sent.output, receiver);
    assert.equal(sent.metadata, `${receiver}/manifest.json`);
    assert.deepEqual(sent.entryIds, [save.id]);
    assert.equal(f.calls.downloads.length, fetch ? 1 : 0);
    if (fetch) {
      assert.equal(f.calls.downloads[0].consoleManifest, true);
      assert.equal(f.calls.downloads[0].output, receiver);
    }
    assert.deepEqual(f.errors, []);
  });
}

test('a matching local name cannot substitute for a different PSN account', async t => {
  const f = await fixture(t, { mismatch: true });
  await until(() => f.el('status').textContent.includes('no matching PSN account'));
  assert.equal(f.el('confirmUploadBtn').hidden, true);
  assert.deepEqual(f.calls.uploads, []);
  assert.deepEqual(f.calls.downloads, []);
  assert.deepEqual(f.errors, []);
});

test('LocalFolder replaces the inbox and opens from the normal library toolbar', async t => {
  const f = await fixture(t, { upload: false });
  assert.equal(f.el('resignInboxPanel'), null);
  const option = [...f.el('localUserSelect').options].find(item => item.value === 'localfolder');
  assert.equal(option.textContent, 'LocalFolder');
  f.el('openLocalFolderBtn').click();
  await until(() => f.calls.opened.length && !f.el('openLocalFolderBtn').disabled);
  assert.deepEqual(f.calls.opened, ['/profiles']);
  assert.equal(f.el('localUserSelect').value, 'localfolder');
  assert.equal(f.el('cmpLibraryTree').querySelectorAll('.cmp-file').length, 0);
  assert.deepEqual(f.errors, []);
});

test('changing save storage persists the root used for LocalFolder', async t => {
  const f = await fixture(t, { upload: false });
  f.el('chooseSaveStorageBtn').click();
  await until(() => f.window.cmpFixture.settings.output === '/other-library' && !f.el('chooseSaveStorageBtn').disabled);
  assert.equal(f.el('saveStorageRoot').value, '/other-library');
  assert.equal(f.window.cmpFixture.settings.assets, '/other-library');
  assert.equal(f.window.cmpFixture.settings.metadata, '');
  assert.match(f.el('saveStoragePath').textContent, /other-library/);
  f.el('openLocalFolderBtn').click();
  await until(() => f.calls.opened.length && !f.el('openLocalFolderBtn').disabled);
  assert.equal(f.calls.opened.at(-1), '/other-library');
  assert.deepEqual(f.errors, []);
});

test('encrypting a stored save for another account exports a copy and preserves the original account folder', async t => {
  const f = await fixture(t, { upload: false });
  const jobs = [], replaced = [], backups = [];
  f.window.saveEditor.localFile = async () => ['/encrypted/sdimg_DATA'];
  f.window.saveEditor.chooseOutput = async () => '/exports/new-owner.zip';
  f.window.saveEditor.backupLocal = async value => backups.push(value);
  f.window.saveTransfer.importLocalSave = async value => replaced.push(value);
  f.window.saveEditor.encryptLocal = async value => replaced.push(value);
  f.window.saveEditor.run = async value => {
    jobs.push(value);
    return value.operation === 'decrypt' ? { workspace: '/workspace/decrypted', archivePath: '/workspace/decrypted.zip',
      info: { root: '/workspace/decrypted', files: [{ path: 'game.dat', size: 8 }], titleId: save.title,
        accountId, gameName: 'Adventure', saves: [] } } : { output: value.output };
  };
  f.document.querySelector('#cmpLibraryTree .cmp-file-open').click();
  f.el('mySaveDecryptBtn').click();
  await until(() => !f.el('encryptSaveBtn').disabled && jobs.length === 1);
  f.el('encryptAccountId').value = '1111111111111111';
  f.el('encryptSaveBtn').click();
  await until(() => jobs.length === 2 && !f.el('encryptSaveBtn').disabled);
  assert.equal(jobs[1].operation, 'encrypt');
  assert.equal(jobs[1].accountId, '1111111111111111');
  assert.equal(jobs[1].output, '/exports/new-owner.zip');
  assert.deepEqual(replaced, []);
  assert.deepEqual(backups, []);
  assert.deepEqual(f.errors, []);
});

test('a reused console catalogue ID cannot mark a different game as already downloaded', async t => {
  const f = await fixture(t, { upload: false });
  f.el('uiLayout').value = 'classic'; f.el('uiLayout').dispatchEvent(new f.window.Event('change'));
  await until(() => f.document.body.dataset.layout === 'classic');
  f.window.cmpFixture.emit({ type: 'entries', entries: [{ ...save, id: 122, downloaded: true }], users: [] });
  assert.equal(f.document.querySelector('#entries tr button').textContent, 'Download again');
  f.window.cmpFixture.emit({ type: 'entries', entries: [{ ...save, id: 122, title: 'PPSA54321', downloaded: false }], users: [] });
  assert.equal(f.document.querySelector('#entries tr button').textContent, 'Download');
  assert.deepEqual(f.errors, []);
});

test('PC to PS5 lists the shared library, preserves string selections and leaves the console browser separate', async t => {
  const f = await fixture(t, { upload: false, multiple: true });
  f.window.cmpFixture.emit({ type: 'entries', entries: [{ id: 122, owner: '22aabbcc', title: 'PPSA99999',
    name: 'Console only', kind: 'save', downloaded: false }], users: [{ id: '22aabbcc', name: 'Owner', accountId }] });
  assert.match(f.el('cmpRemoteTree').textContent, /Console only/);
  f.document.querySelector('[data-page="upload"]').click();
  f.el('uploadBtn').click();
  await until(() => !f.el('confirmUploadBtn').hidden);
  assert.deepEqual([...f.el('uploadSaveSelect').options].map(option => option.value),
    [`${accountId}/PPSA12345`, `${accountId}/CUSA54321`]);
  assert.match(f.el('cmpRemoteTree').textContent, /Console only/);
  for (const option of f.el('uploadSaveSelect').options) option.selected = true;
  f.el('confirmUploadBtn').click();
  await until(() => f.calls.uploads.length);
  assert.deepEqual(f.calls.uploads[0].entryIds, [`${accountId}/PPSA12345`, `${accountId}/CUSA54321`]);
  assert.equal(f.calls.uploads[0].storage, true);
  assert.equal(f.calls.uploads[0].storageRoot, source);
  assert.equal(f.calls.uploads[0].userId, '22aabbcc');
  assert.deepEqual(f.errors, []);
});
