const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const fsp = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { JSDOM, VirtualConsole } = require('jsdom');
const { AccountStore } = require('../electron/account_store.cjs');

const root = path.resolve(__dirname, '..');
const FIRST = '1122334455667788', SECOND = '8877665544332211', TARGET = '0011223344556677';
const users = [
  { id: '11223344', name: 'Downloaded player', accountId: FIRST },
  { id: '22aabbcc', name: 'Second player', accountId: SECOND },
];
const entries = [
  { id: 122, owner: users[0].id, title: 'PPSA12345', name: 'First game', kind: 'save', size: 4096 },
  { id: 123, owner: users[0].id, title: 'PPSA54321', name: 'Second game', kind: 'save', size: 4096 },
  { id: 124, owner: users[1].id, title: 'CUSA12345', name: 'Third game', kind: 'save', size: 4096 },
  { id: 125, owner: 'console', title: 'capture', name: 'Media', kind: 'media', size: 4096 },
];
const pause = () => new Promise(resolve => setTimeout(resolve, 10));
const plain = value => JSON.parse(JSON.stringify(value));

// Function = Wait For Account
async function until(condition, message = 'The download account prompt did not settle') {
  const end = Date.now() + 4000;
  while (!condition()) {
    if (Date.now() >= end) assert.fail(message);
    await pause();
  }
}

// Function = Account Prompt Fixture
async function fixture(t, { layout = 'cmp', known = [], name = users[0].name } = {}) {
  const directory = await fsp.mkdtemp(path.join(os.tmpdir(), 'garlic-download-account-'));
  const accountFile = path.join(directory, 'accounts.json');
  await fsp.writeFile(accountFile, JSON.stringify({ version: 1, accounts: [{ id: TARGET, name: 'Resign target' }, ...known],
    selectedId: TARGET, useCurrent: false, displayMode: 'name' }));
  const store = new AccountStore(accountFile);
  const profileUsers = plain(users); profileUsers[0].name = name;
  const errors = [], calls = { adds: [], reads: 0 };
  const virtualConsole = new VirtualConsole();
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
      window.saveAccounts = {
        getState: async () => { calls.reads++; return store.getState(); },
        add: async (id, label) => { calls.adds.push({ id, name: label }); return store.add(id, label); },
        rename: (id, label) => store.rename(id, label), remove: id => store.remove(id),
        select: id => store.select(id), setUseCurrent: value => store.setUseCurrent(value),
        setDisplayMode: value => store.setDisplayMode(value), onBeforeClose: () => () => {},
      };
      window.saveTransfer.download = async value => {
        window.cmpFixture.calls.downloads.push(value);
        window.cmpFixture.emit({ type: 'entries', entries: plain(entries), users: plain(profileUsers) });
        window.cmpFixture.emit({ type: 'ready', users: plain(profileUsers), message: 'Choose saves' });
      };
    },
  });
  t.after(async () => { dom.window.close(); await store.pending; await fsp.rm(directory, { recursive: true, force: true }); });
  await new Promise(resolve => dom.window.addEventListener('load', resolve, { once: true }));
  const { window } = dom, { document } = window, el = id => document.getElementById(id);
  await until(() => el('appVersion').textContent && el('targetAccountSelect').value === TARGET);
  if (layout === 'classic') {
    el('uiLayout').value = 'classic'; el('uiLayout').dispatchEvent(new window.Event('change'));
    await until(() => document.body.dataset.layout === 'classic');
  }
  el('discoverBtn').click();
  await until(() => document.querySelector('#consoleLocatorRows input[data-role="ofw"]'));
  document.querySelector('#consoleLocatorRows input[data-role="ofw"]').click();
  await until(() => el('consoleSelect').value);
  document.querySelector('[data-page="download"]').click();
  const f = { window, document, el, errors, calls, store, accountFile, profileUsers,
    emit: event => window.cmpFixture.emit(event),
    async open() { el('downloadBtn').click(); await until(() => !el('finishBtn').hidden); },
    async batch(ids) {
      await window.startDownload(ids);
      window.cmpFixture.emit({ type: 'downloaded', entryIds: ids, users: plain(profileUsers), destination: '/profiles/Saves' });
      window.cmpFixture.emit({ type: 'entries', entries: plain(entries), users: plain(profileUsers) });
      window.cmpFixture.emit({ type: 'ready', users: plain(profileUsers), message: 'Choose more saves or Finish' });
    },
    async finish() { el('finishBtn').click(); await until(() => el('finishBtn').hidden); await pause(); },
    async dismiss() { el('accountNameCancelBtn').click(); await until(() => !el('accountNameDialog').open); },
    async remove(id) {
      document.querySelector('[data-page="settings"]').click();
      const rows = el('savedAccountRows');
      rows.closest('details').open = true;
      const selector = `button[data-action="remove"][data-account-id="${id}"]`;
      await until(() => rows.querySelector(selector) && !rows.querySelector(selector).disabled);
      rows.querySelector(selector).click();
      await until(() => !rows.querySelector(selector));
    },
    submit(label) {
      el('accountNameInput').value = label;
      el('accountNameForm').dispatchEvent(new window.Event('submit', { bubbles: true, cancelable: true }));
    },
    async noPrompt() { await pause(); await pause(); assert.equal(el('accountNameDialog').open, false); },
  };
  return f;
}

for (const layout of ['cmp', 'classic']) {
  test(`${layout} offers only the successful downloaded owner after Finish and stores it without changing the resign target`, async t => {
    const f = await fixture(t, { layout });
    const current = f.el('workspaceAccountId').textContent, currentTitle = f.el('workspaceAccountId').title;
    await f.open(); await f.batch([122, 123]);
    await f.noPrompt();
    await f.finish();
    await until(() => f.el('accountNameDialog').open);
    assert.equal(f.el('accountNameId').textContent, FIRST);
    assert.equal(f.el('accountNameInput').value, users[0].name);
    assert.equal(f.el('accountNameCancelBtn').textContent, 'Not now');
    assert.match(f.el('accountNameDescription').textContent, /resign/i);
    f.submit('My downloaded account');
    await until(() => !f.el('accountNameDialog').open);
    const persisted = await new AccountStore(f.accountFile).getState();
    assert.ok(persisted.accounts.some(account => account.id === FIRST && account.name === 'My downloaded account'));
    assert.ok(!persisted.accounts.some(account => account.id === SECOND));
    assert.equal(persisted.selectedId, TARGET); assert.equal(persisted.useCurrent, false);
    assert.equal(f.el('targetAccountSelect').value, TARGET); assert.equal(f.el('useCurrentAccountId').checked, false);
    assert.equal(f.el('workspaceAccountId').textContent, current); assert.equal(f.el('workspaceAccountId').title, currentTitle);
    assert.ok([...f.el('targetAccountSelect').options].some(option => option.value === FIRST));
    assert.deepEqual(f.calls.adds, [{ id: FIRST, name: 'My downloaded account' }]);
    assert.equal(f.el('accountNameCancelBtn').textContent, 'Cancel');
    assert.deepEqual(f.errors, []);
  });
}

test('multiple downloaded owners are offered sequentially and Not now or Escape suppress repeated offers for this app session', async t => {
  const f = await fixture(t);
  await f.open(); await f.batch([122, 124]); await f.finish();
  await until(() => f.el('accountNameDialog').open);
  const first = f.el('accountNameId').textContent;
  assert.ok([FIRST, SECOND].includes(first));
  f.el('accountNameCancelBtn').click();
  await until(() => f.el('accountNameDialog').open && f.el('accountNameId').textContent !== first);
  const second = f.el('accountNameId').textContent;
  assert.deepEqual(new Set([first, second]), new Set([FIRST, SECOND]));
  f.el('accountNameDialog').dispatchEvent(new f.window.KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }));
  await until(() => !f.el('accountNameDialog').open);
  await f.open(); await f.batch([122, 124]); await f.finish(); await f.noPrompt();
  assert.deepEqual(f.calls.adds, []); assert.deepEqual(f.errors, []);
});

test('known account IDs are skipped without offering unrelated users from the console profile', async t => {
  const f = await fixture(t, { known: [{ id: FIRST, name: 'Already saved' }] });
  await f.open(); await f.batch([122]); await f.finish(); await f.noPrompt();
  assert.deepEqual(f.calls.adds, []); assert.deepEqual(f.errors, []);
});

for (const layout of ['cmp', 'classic']) test(`${layout} reoffers a deleted known account after another download without restarting`, async t => {
  const f = await fixture(t, { layout, known: [{ id: FIRST, name: 'Saved source' }] });
  await f.open(); await f.batch([122]); await f.finish(); await f.noPrompt();
  await f.remove(FIRST);
  assert.equal((await f.store.getState()).accounts.some(account => account.id === FIRST), false);
  await f.open(); await f.batch([122]); await f.finish();
  await until(() => f.el('accountNameDialog').open);
  assert.equal(f.el('accountNameId').textContent, FIRST);
  f.submit('Source restored');
  await until(() => !f.el('accountNameDialog').open);
  const state = await f.store.getState();
  assert.ok(state.accounts.some(account => account.id === FIRST && account.name === 'Source restored'));
  assert.equal(state.selectedId, TARGET); assert.equal(state.useCurrent, false);
  assert.deepEqual(f.errors, []);
});

test('an account saved from a download can be removed and offered again in the same app', async t => {
  const f = await fixture(t);
  await f.open(); await f.batch([122]); await f.finish();
  await until(() => f.el('accountNameDialog').open);
  f.submit('Saved download'); await until(() => !f.el('accountNameDialog').open);
  await f.remove(FIRST);
  await f.open(); await f.batch([122]); await f.finish();
  await until(() => f.el('accountNameDialog').open);
  assert.equal(f.el('accountNameId').textContent, FIRST);
  await f.dismiss(); assert.deepEqual(f.errors, []);
});

test('removing another account preserves Not now suppression for an unsaved account', async t => {
  const f = await fixture(t, { known: [{ id: SECOND, name: 'Other saved account' }] });
  await f.open(); await f.batch([122]); await f.finish();
  await until(() => f.el('accountNameDialog').open); await f.dismiss();
  await f.remove(SECOND);
  await f.open(); await f.batch([122]); await f.finish(); await f.noPrompt();
  assert.deepEqual(f.calls.adds, []); assert.deepEqual(f.errors, []);
});

test('deleting a later-saved account clears its earlier Not now suppression only for that ID', async t => {
  const f = await fixture(t);
  await f.open(); await f.batch([122]); await f.finish();
  await until(() => f.el('accountNameDialog').open); await f.dismiss();
  await f.store.add(FIRST, 'Saved elsewhere');
  await f.open(); await f.batch([124]); await f.finish();
  await until(() => f.el('accountNameDialog').open && f.el('accountNameId').textContent === SECOND);
  await f.dismiss();
  await f.remove(FIRST);
  await f.open(); await f.batch([122]); await f.finish();
  await until(() => f.el('accountNameDialog').open && f.el('accountNameId').textContent === FIRST);
  await f.dismiss();
  await f.open(); await f.batch([124]); await f.finish(); await f.noPrompt();
  assert.deepEqual(f.errors, []);
});

test('a native account dialog close releases the offer queue for the next downloaded owner', async t => {
  const f = await fixture(t);
  await f.open(); await f.batch([122, 124]); await f.finish();
  await until(() => f.el('accountNameDialog').open);
  const first = f.el('accountNameId').textContent;
  f.el('accountNameDialog').close();
  f.el('accountNameDialog').dispatchEvent(new f.window.Event('close'));
  await until(() => f.el('accountNameDialog').open && f.el('accountNameId').textContent !== first);
  await f.dismiss(); await f.noPrompt();
  assert.deepEqual(f.errors, []);
});

test('metadata-only and non-save transfers do not offer account IDs', async t => {
  const f = await fixture(t);
  await f.open();
  f.emit({ type: 'done', metadataOnly: true, entryIds: [122], users: plain(f.profileUsers), message: 'Metadata ready' });
  await f.noPrompt();
  await f.open(); await f.batch([125]); await f.finish(); await f.noPrompt();
  assert.deepEqual(f.calls.adds, []); assert.deepEqual(f.errors, []);
});

test('missing, zero and console-local user IDs are not offered as PSN resign accounts', async t => {
  const f = await fixture(t);
  for (const accountId of [null, '0000000000000000', users[0].id]) {
    f.profileUsers[0].accountId = accountId;
    await f.open(); await f.batch([122]); await f.finish(); await f.noPrompt();
  }
  assert.deepEqual(f.calls.adds, []); assert.deepEqual(f.errors, []);
});

for (const ending of ['error', 'cancel']) {
  test(`a ${ending} download session clears its pending offers before a later successful session`, async t => {
    const f = await fixture(t);
    await f.open(); await f.batch([122]);
    if (ending === 'error') f.emit({ type: 'error', message: 'The console disconnected' });
    else { await f.window.startDownload([123]); f.el('cancelBtn').click(); await until(() => f.el('cancelBtn').disabled); }
    await f.noPrompt();
    await f.open(); await f.batch([124]); await f.finish();
    await until(() => f.el('accountNameDialog').open);
    assert.equal(f.el('accountNameId').textContent, SECOND);
    await f.dismiss(); await f.noPrompt();
    assert.deepEqual(f.calls.adds, []); assert.deepEqual(f.errors, []);
  });
}

test('a one-shot successful done event offers its downloaded account without an earlier downloaded event', async t => {
  const f = await fixture(t);
  await f.open(); await f.window.startDownload([124]);
  f.emit({ type: 'done', entryIds: [124], users: plain(f.profileUsers), destination: '/profiles/Saves', message: 'Downloaded' });
  await until(() => f.el('accountNameDialog').open);
  assert.equal(f.el('accountNameId').textContent, SECOND);
  await f.dismiss(); assert.deepEqual(f.errors, []);
});

test('downloaded account names use existing duplicate-name validation and can be corrected without changing selection', async t => {
  const f = await fixture(t, { name: 'Resign target' });
  await f.open(); await f.batch([122]); await f.finish();
  await until(() => f.el('accountNameDialog').open);
  f.submit('Resign target');
  await until(() => f.el('accountNameError').textContent.includes('Name already in use.'));
  assert.equal(f.el('accountNameDialog').open, true);
  assert.equal((await f.store.getState()).accounts.length, 1);
  f.submit('New downloaded account');
  await until(() => !f.el('accountNameDialog').open);
  const state = await f.store.getState();
  assert.equal(state.selectedId, TARGET); assert.equal(state.useCurrent, false);
  assert.ok(state.accounts.some(account => account.id === FIRST && account.name === 'New downloaded account'));
  assert.deepEqual(f.errors, []);
});

test('an offer waits for another dialog and rechecks the account list before opening', async t => {
  const f = await fixture(t);
  await f.open(); await f.batch([122]);
  const other = f.document.createElement('dialog'); f.document.body.appendChild(other); other.open = true;
  await f.finish(); await f.noPrompt();
  await f.store.add(FIRST, 'Saved elsewhere');
  const reads = f.calls.reads;
  other.open = false; other.dispatchEvent(new f.window.Event('close'));
  await until(() => f.calls.reads > reads);
  await f.noPrompt();
  assert.deepEqual(f.calls.adds, []); assert.equal(f.el('targetAccountSelect').value, TARGET);
  assert.deepEqual(f.errors, []);
});

test('a delayed account snapshot cannot revert a newer target and Use current ID choice', async t => {
  const f = await fixture(t, { known: [{ id: SECOND, name: 'New resign target' }] });
  await f.open(); await f.batch([122]);
  const getState = f.window.saveAccounts.getState;
  let release, reads = 0;
  f.window.saveAccounts.getState = async () => {
    const snapshot = await getState();
    if (++reads === 1) return new Promise(resolve => { release = () => resolve(snapshot); });
    return snapshot;
  };
  await f.finish();
  await until(() => typeof release === 'function', 'The automatic offer did not request a fresh account list');
  f.el('targetAccountSelect').value = SECOND;
  f.el('targetAccountSelect').dispatchEvent(new f.window.Event('change'));
  await until(() => !f.el('targetAccountSelect').disabled && f.el('targetAccountSelect').value === SECOND);
  f.el('useCurrentAccountId').checked = true;
  f.el('useCurrentAccountId').dispatchEvent(new f.window.Event('change'));
  await until(() => !f.el('useCurrentAccountId').disabled && f.el('useCurrentAccountId').checked);
  assert.equal(f.el('accountNameDialog').open, false);
  release();
  await until(() => f.el('accountNameDialog').open);
  assert.ok(reads >= 2, 'An outdated snapshot must be replaced with a fresh account read');
  assert.equal(f.el('accountNameId').textContent, FIRST);
  assert.equal(f.el('targetAccountSelect').value, SECOND);
  assert.equal(f.el('useCurrentAccountId').checked, true);
  f.submit('Source account');
  await until(() => !f.el('accountNameDialog').open);
  const state = await f.store.getState();
  assert.equal(state.selectedId, SECOND); assert.equal(state.useCurrent, true);
  assert.equal(f.el('targetAccountSelect').value, SECOND);
  assert.equal(f.el('useCurrentAccountId').checked, true);
  assert.deepEqual(f.errors, []);
});

test('a downloaded account offer resumes after a preference write overlaps its state refresh', async t => {
  const f = await fixture(t);
  await f.open(); await f.batch([122]);
  const getState = f.window.saveAccounts.getState, setDisplayMode = f.window.saveAccounts.setDisplayMode;
  let releaseRead, releaseWrite, reads = 0;
  f.window.saveAccounts.getState = async () => {
    const snapshot = await getState();
    if (++reads === 1) return new Promise(resolve => { releaseRead = () => resolve(snapshot); });
    return snapshot;
  };
  f.window.saveAccounts.setDisplayMode = value => new Promise(resolve => {
    releaseWrite = async () => resolve(await setDisplayMode(value));
  });
  await f.finish();
  await until(() => typeof releaseRead === 'function');
  f.document.querySelector('[data-page="settings"]').click();
  f.el('savedAccountDisplay').value = 'id';
  f.el('savedAccountDisplay').dispatchEvent(new f.window.Event('change'));
  await until(() => typeof releaseWrite === 'function');
  releaseRead();
  await f.noPrompt();
  assert.equal(f.el('savedAccountDisplay').disabled, true);
  assert.equal(reads, 1, 'The offer must wait for the preference write before refreshing again');
  await releaseWrite();
  await until(() => f.el('accountNameDialog').open, 'The offer did not resume after the preference write finished');
  assert.equal(reads, 2);
  assert.equal(f.el('accountNameId').textContent, FIRST);
  assert.equal(f.el('savedAccountDisplay').value, 'id');
  assert.equal(f.el('targetAccountSelect').value, TARGET);
  assert.equal((await f.store.getState()).displayMode, 'id');
  await f.dismiss();
  assert.deepEqual(f.errors, []);
});
