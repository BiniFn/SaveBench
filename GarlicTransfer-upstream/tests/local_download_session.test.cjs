const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM, VirtualConsole } = require('jsdom');

const root = path.resolve(__dirname, '..');

// Function = Wait For UI
async function until(check) {
  const deadline = Date.now() + 5000;
  while (!check()) {
    if (Date.now() >= deadline) assert.fail('Local download session did not settle');
    await new Promise(resolve => setTimeout(resolve, 5));
  }
}

// Function = Session Fixture
async function fixture(t, layout = 'cmp') {
  const errors = [], calls = { confirmations: [], finishes: 0 }, handlers = {};
  const virtualConsole = new VirtualConsole();
  virtualConsole.on('jsdomError', error => errors.push(error.message));
  const dom = new JSDOM(fs.readFileSync(path.join(root, 'electron/index.html'), 'utf8'), {
    url: `file://${path.join(root, 'electron/index.html')}`, runScripts: 'dangerously', resources: 'usable', virtualConsole,
    beforeParse(window) {
      window.TextEncoder = TextEncoder; window.TextDecoder = TextDecoder;
      window.eval(fs.readFileSync(path.join(__dirname, 'fixtures/cmp_bridge.js'), 'utf8'));
      const inventory = window.saveTransfer.storageInventory;
      window.saveTransfer.storageInventory = async () => {
        const result = await inventory();
        return { ...result, users: [...result.users, { id: 'localfolder', name: 'LocalFolder' }] };
      };
      const skins = require('../electron/skins.cjs'), bundled = path.join(root, 'electron/skins');
      window.saveTransfer.getSkins = async () => skins.loadSkins(bundled, '/not-present');
      window.saveTransfer.getSkinMascot = async id => skins.getSkinMascot(bundled, '/not-present', id);
      window.saveTransfer.checkForUpdates = async () => ({ updateAvailable: false });
      window.saveTransfer.confirm = async message => {
        calls.confirmations.push(message);
        return handlers.confirm ? handlers.confirm() : true;
      };
      window.saveTransfer.finish = async () => {
        calls.finishes++;
        if (handlers.finish) return handlers.finish();
        window.cmpFixture.emit({ type: 'done', message: 'Disconnect sent. The console is rebooting.' });
      };
    },
  });
  t.after(() => dom.window.close());
  await new Promise(resolve => dom.window.addEventListener('load', resolve, { once: true }));
  const { window } = dom, { document } = window, el = id => document.getElementById(id);
  await until(() => el('appVersion').textContent);
  if (layout === 'classic') {
    el('uiLayout').value = 'classic'; el('uiLayout').dispatchEvent(new window.Event('change'));
    await until(() => document.body.dataset.layout === 'classic');
  }
  document.querySelector('[data-page="library"]').click();
  await until(() => document.querySelector(`#${layout === 'classic' ? 'classicLibraryTree' : 'cmpLibraryTree'} .cmp-file-open`) && !el('refreshMySavesBtn').disabled);
  const emit = event => window.cmpFixture.emit(event);
  const ready = () => {
    emit({ type: 'entries', entries: window.cmpFixture.entries, users: window.cmpFixture.users });
    emit({ type: 'ready', users: window.cmpFixture.users, message: 'Select saves or close the download session' });
  };
  return { window, document, el, errors, calls, handlers, emit, ready };
}

for (const layout of ['cmp', 'classic']) test(`${layout} can finish an open download session from Local Files without restarting`, async t => {
  const f = await fixture(t, layout);
  assert.equal(f.el('localDownloadSession').hidden, true);
  f.ready();
  assert.equal(f.el('localDownloadSession').hidden, false);
  assert.equal(f.el('localFinishDownloadBtn').disabled, false);
  const controls = ['localUserSelect', 'refreshMySavesBtn', 'decryptExternalBtn', 'encryptExternalBtn', 'chooseSaveStorageBtn', 'openLocalFolderBtn'];
  for (const id of controls) assert.equal(f.el(id).disabled, true, `${id} must reflect the open session`);
  assert.match(f.el('localDownloadSessionStatus').textContent, /session is still open.*console will reboot/);
  f.el('localFinishDownloadBtn').click();
  await until(() => f.el('localDownloadSession').hidden && !f.el('openLocalFolderBtn').disabled);
  assert.equal(f.calls.finishes, 1);
  assert.deepEqual(f.calls.confirmations, ['Close Data Transfer and reboot the console now?']);
  assert.equal(f.el('finishBtn').hidden, true);
  for (const id of controls) assert.equal(f.el(id).disabled, false, `${id} must recover after Finish`);
  assert.ok(f.document.querySelector(`#${layout === 'classic' ? 'classicLibraryTree' : 'cmpLibraryTree'} .cmp-file-open`));
  assert.deepEqual(f.errors, []);
});

for (const layout of ['cmp', 'classic']) test(`${layout} rejects a blocked user-filter change without leaving a stale tree`, async t => {
  const f = await fixture(t, layout);
  const tree = f.el(layout === 'classic' ? 'classicLibraryTree' : 'cmpLibraryTree');
  const selector = f.el('localUserSelect'), previous = selector.value, before = tree.textContent;
  assert.ok([...selector.options].some(option => option.value === 'localfolder'));
  f.ready();
  selector.value = 'localfolder'; selector.dispatchEvent(new f.window.Event('change'));
  assert.equal(selector.value, previous);
  assert.equal(tree.textContent, before);
  f.el('localFinishDownloadBtn').click();
  await until(() => f.el('localDownloadSession').hidden && !selector.disabled);
  selector.value = 'localfolder'; selector.dispatchEvent(new f.window.Event('change'));
  await until(() => !selector.disabled && selector.value === 'localfolder');
  assert.equal(tree.querySelectorAll('.cmp-file-open').length, 0);
  assert.deepEqual(f.errors, []);
});

test('canceling the Finish confirmation leaves the live session and recovery button available', async t => {
  const f = await fixture(t); f.ready(); f.handlers.confirm = async () => false;
  f.el('localFinishDownloadBtn').click();
  await until(() => f.calls.confirmations.length === 1 && !f.el('localFinishDownloadBtn').disabled);
  assert.equal(f.calls.finishes, 0); assert.equal(f.el('localDownloadSession').hidden, false);
  assert.equal(f.el('openLocalFolderBtn').disabled, true); assert.deepEqual(f.errors, []);
});

test('an active download keeps Finish disabled until the next ready event', async t => {
  const f = await fixture(t); f.ready();
  f.el('selectAllEntries').checked = true; f.el('selectAllEntries').dispatchEvent(new f.window.Event('change'));
  f.el('downloadSelectedBtn').click();
  await until(() => f.window.cmpFixture.calls.downloads.some(Array.isArray));
  assert.equal(f.calls.confirmations.length, 1);
  assert.match(f.calls.confirmations[0], /local copies.*replace matching local files/);
  assert.equal(f.el('localDownloadSession').hidden, false); assert.equal(f.el('localFinishDownloadBtn').disabled, true);
  assert.match(f.el('localDownloadSessionStatus').textContent, /transfer is still running/);
  f.el('localFinishDownloadBtn').click(); assert.equal(f.calls.finishes, 0); assert.equal(f.calls.confirmations.length, 1);
  f.emit({ type: 'downloaded', entryIds: [122], destination: '/profiles/Saves' }); f.ready();
  assert.equal(f.el('localFinishDownloadBtn').disabled, false);
  f.el('localFinishDownloadBtn').click(); await until(() => f.el('localDownloadSession').hidden);
  assert.equal(f.calls.finishes, 1); assert.deepEqual(f.errors, []);
});

test('both Finish buttons share pending confirmation and reject a stale approval', async t => {
  const f = await fixture(t); f.ready(); let approve;
  f.handlers.confirm = () => new Promise(resolve => { approve = resolve; });
  f.el('localFinishDownloadBtn').click();
  assert.equal(f.el('localFinishDownloadBtn').disabled, true); assert.equal(f.el('finishBtn').disabled, true);
  f.el('localFinishDownloadBtn').click(); f.el('finishBtn').click(); assert.equal(f.calls.confirmations.length, 1);
  f.ready(); approve(true);
  await until(() => !f.el('localFinishDownloadBtn').disabled);
  assert.equal(f.calls.finishes, 0); assert.equal(f.el('localDownloadSession').hidden, false); assert.deepEqual(f.errors, []);
});

test('a failed Finish restores the recovery button and the original button can retry', async t => {
  const f = await fixture(t); f.ready();
  f.handlers.finish = async () => { throw new Error('Demo connection failed'); };
  f.el('localFinishDownloadBtn').click();
  await until(() => f.calls.finishes === 1 && !f.el('localFinishDownloadBtn').disabled);
  assert.equal(f.el('localDownloadSession').hidden, false); assert.match(f.el('status').textContent, /Could not finish.*Demo connection failed/);
  f.handlers.finish = null; f.el('finishBtn').click(); await until(() => f.el('localDownloadSession').hidden);
  assert.equal(f.calls.finishes, 2); assert.deepEqual(f.errors, []);
});

test('a late Finish failure cannot unlock or overwrite a newer active download', async t => {
  const f = await fixture(t); f.ready();
  let reject;
  f.handlers.finish = () => new Promise((_resolve, failure) => { reject = failure; });
  f.el('localFinishDownloadBtn').click();
  await until(() => typeof reject === 'function');
  f.emit({ type: 'done', message: 'Previous session closed' });
  f.ready();
  f.el('selectAllEntries').checked = true; f.el('selectAllEntries').dispatchEvent(new f.window.Event('change'));
  f.el('downloadSelectedBtn').click();
  await until(() => f.window.cmpFixture.calls.downloads.some(Array.isArray));
  f.emit({ type: 'status', message: 'New download is running' });
  reject(new Error('Old Finish failure'));
  await new Promise(resolve => setTimeout(resolve, 20));
  assert.equal(f.el('status').textContent, 'New download is running');
  assert.equal(f.el('localFinishDownloadBtn').disabled, true);
  assert.equal(f.el('cancelBtn').disabled, false);
  assert.match(f.el('localDownloadSessionStatus').textContent, /transfer is still running/);
  assert.equal(f.el('localUserSelect').disabled, true);
  assert.deepEqual(f.errors, []);
});

for (const ending of ['cancel', 'error']) test(`${ending} hides the Local Files session notice and restores actions`, async t => {
  const f = await fixture(t); f.ready();
  if (ending === 'cancel') {
    f.el('selectAllEntries').checked = true; f.el('selectAllEntries').dispatchEvent(new f.window.Event('change'));
    f.el('downloadSelectedBtn').click(); await until(() => !f.el('cancelBtn').disabled); f.el('cancelBtn').click();
  } else f.emit({ type: 'error', message: 'Demo backend ended' });
  await until(() => f.el('localDownloadSession').hidden && !f.el('openLocalFolderBtn').disabled);
  assert.equal(f.el('localFinishDownloadBtn').disabled, true); assert.deepEqual(f.errors, []);
});

test('canceling Finish updates only session controls for a large remote catalogue', async t => {
  const f = await fixture(t);
  const entries = Array.from({ length: 1000 }, (_, index) => ({ id: index + 1, owner: '11223344',
    title: 'PPSA12345', name: 'Demo game', kind: 'save', size: 10 }));
  f.emit({ type: 'entries', entries, users: [{ id: '11223344', name: 'Demo owner' }] });
  f.emit({ type: 'ready', users: [], message: 'Select saves or close the session' });
  const remote = f.el('cmpRemoteTree'), layout = f.window.eval('cmpLayout'), sync = layout.syncSelection;
  let treeSyncs = 0, remoteStateWrites = 0, respond;
  t.mock.method(layout, 'syncSelection', () => { treeSyncs++; return sync(); });
  const observer = new f.window.MutationObserver(records => { remoteStateWrites += records.length; });
  observer.observe(remote, { subtree: true, attributes: true, attributeFilter: ['disabled'] });
  t.after(() => observer.disconnect());
  const selectionLabel = f.el('entryCount').textContent, notice = f.el('localDownloadSessionStatus').textContent;
  f.handlers.confirm = () => new Promise(resolve => { respond = resolve; });
  f.el('localFinishDownloadBtn').click();
  assert.equal(f.el('localFinishDownloadBtn').disabled, true); assert.equal(f.el('finishBtn').disabled, true);
  assert.equal(f.el('localDownloadSession').hidden, false);
  respond(false);
  await until(() => !f.el('localFinishDownloadBtn').disabled && !f.el('finishBtn').disabled);
  assert.equal(treeSyncs, 0); assert.equal(remoteStateWrites, 0);
  assert.equal(f.el('entryCount').textContent, selectionLabel);
  assert.equal(f.el('localDownloadSessionStatus').textContent, notice);
  assert.equal(f.el('localDownloadSession').hidden, false); assert.equal(f.el('finishBtn').hidden, false);
  assert.equal(f.calls.finishes, 0); assert.deepEqual(f.errors, []);
});
