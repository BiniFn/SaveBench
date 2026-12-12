const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM, VirtualConsole } = require('jsdom');

const root = path.resolve(__dirname, '..');
const pause = () => new Promise(resolve => setTimeout(resolve, 5));

// Function = Wait For Browser
async function until(condition, message = 'The browser did not settle') {
  const end = Date.now() + 4000;
  while (!condition()) {
    if (Date.now() >= end) assert.fail(message);
    await pause();
  }
}

// Function = Browser Fixture
async function fixture(t, layout = 'cmp', configure = () => {}) {
  const errors = [], virtualConsole = new VirtualConsole();
  virtualConsole.on('jsdomError', error => errors.push(error.message));
  const dom = new JSDOM(fs.readFileSync(path.join(root, 'electron/index.html'), 'utf8'), {
    url: `file://${path.join(root, 'electron/index.html')}`, runScripts: 'dangerously', resources: 'usable', virtualConsole,
    beforeParse(window) {
      window.TextEncoder = TextEncoder; window.TextDecoder = TextDecoder;
      window.eval(fs.readFileSync(path.join(__dirname, 'fixtures/cmp_bridge.js'), 'utf8'));
      const loader = require('../electron/skins.cjs'), bundled = path.join(root, 'electron/skins');
      window.saveTransfer.getSkins = async () => loader.loadSkins(bundled, '/nonexistent');
      window.saveTransfer.getSkinMascot = async id => loader.getSkinMascot(bundled, '/nonexistent', id);
      window.saveTransfer.checkForUpdates = async () => ({ updateAvailable: false });
      configure(window);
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
  el('discoverBtn').click();
  await until(() => document.querySelector('#consoleLocatorRows input[data-role="ofw"]'));
  document.querySelector('#consoleLocatorRows input[data-role="ofw"]').click();
  await until(() => el('consoleSelect').value);
  document.querySelector('[data-page="download"]').click();
  const f = { window, document, el, errors, emit: event => window.cmpFixture.emit(event) };
  f.open = async () => { el('downloadBtn').click(); await until(() => !el('finishBtn').hidden); };
  return f;
}

// Function = Check Cleared Browser
function cleared(f) {
  assert.equal(f.el('saveBrowser').hidden, true);
  assert.equal(f.el('cmpRemoteTree').querySelectorAll('.cmp-check,.cmp-file-open').length, 0);
  assert.equal(f.el('entries').querySelectorAll('.entry-check,.row-download').length, 0);
  assert.equal(f.el('selectAllEntries').checked, false);
  assert.equal(f.el('downloadSelectedBtn').disabled, true);
  assert.equal(f.el('saveSearch').value, '');
  assert.equal(f.el('finishBtn').hidden, true);
  assert.deepEqual(f.errors, []);
}

for (const layout of ['cmp', 'classic']) {
  test(`${layout} keeps completed batches available until Finish, then clears the console catalogue`, async t => {
    const f = await fixture(t, layout);
    await f.open();
    f.el('selectAllEntries').checked = true;
    f.el('selectAllEntries').dispatchEvent(new f.window.Event('change'));
    f.el('downloadSelectedBtn').click();
    await until(() => f.window.cmpFixture.calls.downloads.some(Array.isArray));
    f.emit({ type: 'downloaded', entryIds: [122], destination: '/profiles/Saves' });
    f.emit({ type: 'entries', entries: f.window.cmpFixture.entries, users: f.window.cmpFixture.users });
    f.emit({ type: 'ready', users: f.window.cmpFixture.users, message: 'Select another batch' });
    assert.equal(f.el('saveBrowser').hidden, false);
    assert.equal(f.el('finishBtn').hidden, false);
    assert.equal(f.el('downloadSelectedBtn').disabled, false);
    f.el('downloadSelectedBtn').click();
    await until(() => f.window.cmpFixture.calls.downloads.filter(Array.isArray).length === 2);
    f.emit({ type: 'downloaded', entryIds: [123], destination: '/profiles/Saves' });
    f.emit({ type: 'ready', users: f.window.cmpFixture.users, message: 'Select another batch' });
    f.el('saveSearch').value = 'Adventure'; f.el('saveSearch').dispatchEvent(new f.window.Event('input'));
    f.el('finishBtn').click();
    await until(() => f.el('finishBtn').hidden);
    cleared(f);
    assert.equal(f.el('consoleSelect').value, '192.168.0.125');
    await f.open();
    assert.equal(f.el('saveBrowser').hidden, false);
    assert.equal(f.el('selectAllEntries').checked, false);
    assert.equal(f.el('downloadSelectedBtn').disabled, true);
  });
}

for (const reason of ['cancel', 'error', 'stopped']) {
  test(`${reason} removes the ended console session without erasing ready local saves`, async t => {
    const f = await fixture(t);
    f.document.querySelector('[data-page="library"]').click();
    await until(() => f.document.querySelector('#cmpLibraryTree .cmp-file-open') && !f.el('refreshMySavesBtn').disabled);
    const local = f.el('cmpLibraryTree').firstElementChild;
    f.document.querySelector('[data-page="download"]').click(); await f.open();
    if (reason === 'cancel') {
      f.el('selectAllEntries').checked = true;
      f.el('selectAllEntries').dispatchEvent(new f.window.Event('change'));
      f.el('downloadSelectedBtn').click();
      await until(() => !f.el('cancelBtn').disabled);
      f.el('cancelBtn').click(); await until(() => f.el('cancelBtn').disabled);
    } else if (reason === 'error') f.emit({ type: 'error', message: 'Connection closed' });
    else f.emit({ type: 'status', message: 'Transfer stopped.' });
    cleared(f);
    assert.equal(f.el('cmpLibraryTree').firstElementChild, local);
    assert.ok(f.el('cmpLibraryTree').textContent.includes('sdimg_DATA'));
  });
}

for (const layout of ['cmp', 'classic']) {
  test(`${layout} shows live console games and sizes without reading cached local filenames`, async t => {
    let localScans = 0;
    const f = await fixture(t, layout, window => {
      window.cmpFixture.entries[0].size = 30 * 0x100000;
      window.cmpFixture.entries[1].downloaded = false;
      window.cmpFixture.entries[2].downloaded = false;
      window.saveTransfer.localSaves = async () => {
        localScans++;
        return { entries: window.cmpFixture.local.map(entry => ({ ...entry,
          files: [{ file: 'STALE_LOCAL_ONLY', size: 0x100000 }] })), warnings: [] };
      };
    });
    await f.open(); await pause();
    const browser = layout === 'cmp' ? f.el('cmpRemoteTree') : f.el('entries');
    assert.equal(localScans, 0, 'Console browsing must not load local filenames');
    assert.ok(browser.textContent.includes('Adventure Game'));
    assert.ok(browser.textContent.includes('Racing Game'), 'A console-only game must remain visible');
    assert.ok(browser.textContent.includes(layout === 'cmp' ? '30.0 MiB' : '30.0'));
    assert.ok(!browser.textContent.includes('STALE_LOCAL_ONLY'));
    assert.equal(browser.querySelectorAll('.cmp-file-open').length, 0);
    assert.equal(browser.querySelectorAll('.console-local-copy').length, 1);
    assert.match(browser.querySelector('.console-local-copy').title, /Local copy exists/i);
    f.el('finishBtn').click(); await until(() => f.el('finishBtn').hidden); cleared(f);
    await f.open(); await pause();
    assert.equal(localScans, 0);
    assert.equal(browser.querySelectorAll('.console-local-copy').length, 1);
    assert.ok(!browser.textContent.includes('STALE_LOCAL_ONLY'));
    assert.deepEqual(f.errors, []);
  });

  test(`${layout} asks before downloading a game with a local copy and cancellation keeps the session ready`, async t => {
    const f = await fixture(t, layout);
    await f.open();
    const confirmations = [];
    let allow = false;
    f.window.saveTransfer.confirm = async message => { confirmations.push(message); return allow; };
    const button = layout === 'cmp' ? f.el('cmpRemoteTree').querySelector('.cmp-tree-action')
      : f.el('entries').querySelector('.row-download');
    assert.ok(button);
    button.click(); await until(() => confirmations.length === 1); await pause();
    assert.equal(f.window.cmpFixture.calls.downloads.filter(Array.isArray).length, 0);
    assert.equal(f.el('finishBtn').hidden, false);
    assert.equal(button.disabled, false);
    assert.match(confirmations[0], /local|again|replace/i);
    allow = true;
    button.click();
    await until(() => f.window.cmpFixture.calls.downloads.some(Array.isArray));
    assert.equal(confirmations.length, 2);
    assert.deepEqual(Array.from(f.window.cmpFixture.calls.downloads.find(Array.isArray)), [122]);
    assert.deepEqual(f.errors, []);
  });

  test(`${layout} confirms a mixed batch once and sends the complete selection only after approval`, async t => {
    const f = await fixture(t, layout, window => {
      window.cmpFixture.entries[1].downloaded = false;
      window.cmpFixture.entries[2].downloaded = false;
    });
    await f.open();
    const confirmations = [];
    let answer;
    f.window.saveTransfer.confirm = message => { confirmations.push(message); return new Promise(resolve => { answer = resolve; }); };
    f.el('selectAllEntries').checked = true;
    f.el('selectAllEntries').dispatchEvent(new f.window.Event('change'));
    f.el('downloadSelectedBtn').click();
    await until(() => confirmations.length === 1);
    f.el('downloadSelectedBtn').click(); await pause();
    assert.equal(confirmations.length, 1, 'Repeated clicks must share the pending decision');
    assert.equal(f.window.cmpFixture.calls.downloads.filter(Array.isArray).length, 0);
    answer(false); await pause();
    assert.equal(f.window.cmpFixture.calls.downloads.filter(Array.isArray).length, 0);
    assert.equal(f.el('downloadSelectedBtn').disabled, false);
    f.el('downloadSelectedBtn').click(); await until(() => confirmations.length === 2);
    answer(true);
    await until(() => f.window.cmpFixture.calls.downloads.some(Array.isArray));
    assert.deepEqual(Array.from(f.window.cmpFixture.calls.downloads.find(Array.isArray)), [122, 123, 124]);
    assert.equal(confirmations.length, 2);
    assert.deepEqual(f.errors, []);
  });

  test(`${layout} downloads a console-only game without an overwrite confirmation`, async t => {
    const f = await fixture(t, layout, window => {
      for (const entry of window.cmpFixture.entries) entry.downloaded = false;
    });
    await f.open();
    f.window.saveTransfer.confirm = () => assert.fail('A console-only game does not need overwrite approval');
    const button = layout === 'cmp' ? f.el('cmpRemoteTree').querySelector('.cmp-tree-action')
      : f.el('entries').querySelector('.row-download');
    button.click(); await until(() => f.window.cmpFixture.calls.downloads.some(Array.isArray));
    assert.deepEqual(Array.from(f.window.cmpFixture.calls.downloads.find(Array.isArray)), [122]);
    f.emit({ type: 'downloaded', entryIds: [122], destination: '/profiles/Saves' });
    f.emit({ type: 'ready', users: f.window.cmpFixture.users, message: 'Ready for more' });
    const browser = layout === 'cmp' ? f.el('cmpRemoteTree') : f.el('entries');
    assert.equal(browser.querySelectorAll('.console-local-copy').length, 1);
    assert.equal(browser.querySelectorAll('.cmp-file-open').length, 0);
    assert.deepEqual(f.errors, []);
  });
}

test('an overwrite confirmation from an ended session cannot start a download or strand the next session', async t => {
  const f = await fixture(t);
  await f.open();
  let answer;
  f.window.saveTransfer.confirm = () => new Promise(resolve => { answer = resolve; });
  f.el('cmpRemoteTree').querySelector('.cmp-tree-action').click();
  await until(() => typeof answer === 'function');
  f.emit({ type: 'error', message: 'Console disconnected' });
  answer(true); await pause();
  assert.equal(f.window.cmpFixture.calls.downloads.filter(Array.isArray).length, 0);
  await f.open();
  assert.equal(f.el('finishBtn').hidden, false);
  assert.deepEqual(f.errors, []);
});

test('metadata-only preparation clears the temporary catalogue but keeps receiving-user upload choices', async t => {
  const f = await fixture(t);
  f.window.saveTransfer.inventory = async () => { throw new Error('Fetch the receiving profile'); };
  f.window.saveTransfer.download = async value => {
    f.window.cmpFixture.calls.downloads.push(value);
    f.emit({ type: 'entries', entries: f.window.cmpFixture.entries, users: f.window.cmpFixture.users });
    f.emit({ type: 'done', metadataOnly: true, users: f.window.cmpFixture.users, consoleDisconnected: true });
  };
  f.document.querySelector('[data-page="upload"]').click(); f.el('uploadBtn').click();
  await until(() => !f.el('confirmUploadBtn').hidden);
  assert.equal(f.el('saveBrowser').hidden, true);
  assert.equal(f.el('cmpRemoteTree').querySelectorAll('.cmp-check').length, 0);
  assert.equal(f.el('uploadSaveSelect').options.length, 3);
  assert.deepEqual([...f.el('userSelect').options].map(option => option.value), ['11223344', '22aabbcc']);
  f.el('userSelect').value = '22aabbcc';
  f.el('uploadSaveSelect').options[2].selected = true;
  f.el('confirmUploadBtn').click();
  await until(() => f.window.cmpFixture.calls.uploads.length);
  assert.equal(f.window.cmpFixture.calls.uploads[0].userId, '22aabbcc');
  assert.deepEqual(Array.from(f.window.cmpFixture.calls.uploads[0].entryIds), [124]);
  assert.deepEqual(f.errors, []);
});

test('a published download refreshes the local folder list before the console session closes', async t => {
  const f = await fixture(t);
  const state = await f.window.saveTransfer.storageState();
  const file = { file: 'sdimg_NEW_DOWNLOAD', size: 8, path: '0102030405060708/PPSA77777/sdimg_NEW_DOWNLOAD' };
  let scans = 0;
  f.window.saveTransfer.storageInventory = async () => { scans++; return { ...state, warnings: [], users: [], entries: [
    { id: '0102030405060708/PPSA77777', owner: '0102030405060708', title: 'PPSA77777', name: 'New download', files: [file] },
  ] }; };
  f.document.querySelector('[data-page="download"]').click(); await f.open();
  f.emit({ type: 'downloaded', entryIds: [122], destination: '/profiles/Saves' });
  f.emit({ type: 'ready', users: f.window.cmpFixture.users, message: 'Ready for more' });
  await until(() => f.el('cmpLibraryTree').textContent.includes('sdimg_NEW_DOWNLOAD'));
  assert.equal(scans, 1);
  assert.equal(f.el('finishBtn').hidden, false);
  f.document.querySelector('[data-page="library"]').click();
  await until(() => scans === 2);
  assert.ok(f.el('cmpLibraryTree').textContent.includes('sdimg_NEW_DOWNLOAD'));
  assert.equal(f.el('cmpLibraryTree').querySelector('.cmp-file-open').disabled, true);
  f.document.querySelector('[data-page="download"]').click();
  f.el('finishBtn').click(); await until(() => f.el('finishBtn').hidden);
  f.document.querySelector('[data-page="library"]').click();
  await until(() => !f.el('refreshMySavesBtn').disabled);
  assert.ok(f.el('cmpLibraryTree').textContent.includes('sdimg_NEW_DOWNLOAD'));
  assert.equal(f.el('cmpLibraryTree').querySelector('.cmp-file-open').disabled, false);
  assert.deepEqual(f.errors, []);
});

test('normal LocalFolder resigning publishes a copy visible without restarting', async t => {
  let published = false;
  const account = '0102030405060708', title = 'PPSA77777';
  const original = { id: `LocalFolder/${title}/sdimg_RANDOM`, owner: 'localfolder', title, platform: 'ps5', localSource: 'localfolder',
    files: [{ file: 'sdimg_RANDOM', path: `LocalFolder/${title}/sdimg_RANDOM`, size: 8 }] };
  const f = await fixture(t, 'cmp', window => {
    window.saveEditor.prepareResign = async options => {
      assert.equal(options.localSource, 'localfolder');
      assert.equal(options.accountId, account);
      return { temporaryId: 'resigned-copy', accountId: account, saveCount: 1, platform: 'ps5', defaultName: 'resigned.zip' };
    };
    window.saveEditor.finishResign = async options => {
      assert.equal(options.temporaryId, 'resigned-copy');
      assert.equal(options.action, 'move');
      published = true;
      return { action: 'move', accountId: account, saveCount: 1, paths: [`/profiles/Saves/${account}/${title}/sdimg_RESIGNED`] };
    };
    window.saveTransfer.storageInventory = async () => ({ libraryRoot: '/profiles', root: '/profiles/Saves', warnings: [],
      users: [{ id: 'localfolder', name: 'LocalFolder' }, ...(published ? [{ id: account, name: account }] : [])],
      entries: [original, ...(published ? [{ id: `${account}/${title}`, owner: account, accountId: account, title, kind: 'save', localSource: 'pc',
        files: [{ file: 'sdimg_RESIGNED', path: `${account}/${title}/sdimg_RESIGNED`, size: 8 }] }] : [])],
    });
  });
  f.document.querySelector('[data-page="library"]').click();
  await until(() => f.el('cmpLibraryTree').textContent.includes('sdimg_RANDOM') && !f.el('refreshMySavesBtn').disabled);
  f.el('cmpLibraryTree').querySelector('.cmp-file-open').click();
  f.el('mySaveResignBtn').click();
  await until(() => f.el('resignDialog').open && !f.el('confirmResignBtn').disabled);
  f.el('resignAccountSelect').value = '__other__';
  f.el('resignAccountSelect').dispatchEvent(new f.window.Event('change'));
  f.el('resignAccountId').value = account;
  f.el('confirmResignBtn').click();
  await until(() => f.el('readyResignDialog').open);
  f.el('resignMoveBtn').click();
  await until(() => f.el('cmpLibraryTree').textContent.includes('sdimg_RESIGNED') && !f.el('confirmResignBtn').disabled);
  assert.equal(published, true);
  assert.match(f.el('mySavesStatus').textContent, /Saved 1 resigned save/);
  assert.ok(f.el('cmpLibraryTree').textContent.includes('sdimg_RANDOM'));
  assert.deepEqual(f.errors, []);
});

test('opening Local files during a live session reports a failed read without ending that session', async t => {
  const f = await fixture(t);
  await f.open();
  f.window.saveTransfer.storageInventory = async () => { throw new Error('Permission denied for Saves'); };
  f.document.querySelector('[data-page="library"]').click();
  await until(() => f.el('mySavesStatus').textContent.includes('Permission denied for Saves'));
  assert.equal(f.el('finishBtn').hidden, false);
  assert.match(f.el('mySavesLog').textContent, /Could not refresh Save storage/);
  assert.deepEqual(f.errors, []);
});
