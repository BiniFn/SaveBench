const test = require('node:test');
const assert = require('node:assert/strict');
const { JSDOM } = require('jsdom');
const { create } = require('../electron/accounts_ui.js');

const CURRENT = '0011223344556677';
const TARGET = '8899aabbccddeeff';
const OTHER = '1122334455667788';
const copy = value => JSON.parse(JSON.stringify(value));
const tick = () => new Promise(resolve => setImmediate(resolve));

// Function = Account Event Fixture
function fixture(t, initial = {}) {
  const dom = new JSDOM(`<span id="workspaceAccountId"></span>
    <input id="useCurrentAccountId" type="checkbox"><select id="targetAccountSelect"></select><button id="addCurrentAccountBtn"></button>
    <select id="savedAccountDisplay"><option value="name">Display name</option><option value="id">Account ID</option></select>
    <table><tbody id="savedAccountRows"></tbody></table><p id="savedAccountEmpty"></p><p id="savedAccountStatus"></p>
    <dialog id="accountNameDialog"><form id="accountNameForm"><h2 id="accountNameHeading"></h2><p id="accountNameDescription"></p>
    <span id="accountNameId"></span><input id="accountNameInput" maxlength="64"><p id="accountNameError"></p>
    <button id="accountNameSaveBtn" type="submit">Save</button><button id="accountNameCancelBtn" type="button">Cancel</button></form></dialog>`);
  t.after(() => dom.window.close());
  let state = { accounts: [{ id: TARGET, name: 'Target account' }], selectedId: TARGET, displayMode: 'name', useCurrent: false, ...copy(initial) };
  const removed = [], targets = [], errors = [];
  const respond = () => copy(state);
  const bridge = {
    getState: async () => respond(),
    add: async (id, name) => { if (!state.accounts.some(item => item.id === id)) state.accounts.push({ id, name }); return respond(); },
    rename: async (id, name) => { state.accounts.find(item => item.id === id).name = name.trim(); return respond(); },
    remove: async id => {
      state.accounts = state.accounts.filter(item => item.id !== id);
      if (state.selectedId === id) { state.selectedId = ''; state.useCurrent = true; }
      return respond();
    },
    select: async id => { state.selectedId = id; state.useCurrent = false; return respond(); },
    setDisplayMode: async mode => { state.displayMode = mode; return respond(); },
    setUseCurrent: async enabled => { state.useCurrent = enabled; return respond(); },
  };
  const document = dom.window.document;
  const ui = create(document, bridge, {
    onTargetChange: id => targets.push(id), onStatus: message => errors.push(message),
    onAccountsRemoved: ids => {
      for (const id of ids) assert.equal(document.querySelector(`#savedAccountRows input[data-account-id="${id}"]`), null);
      removed.push([...ids]);
    },
  });
  const el = id => document.getElementById(id);
  const submit = name => {
    el('accountNameInput').value = name;
    el('accountNameForm').dispatchEvent(new dom.window.Event('submit', { bubbles: true, cancelable: true }));
  };
  const close = () => { el('accountNameDialog').removeAttribute('open'); el('accountNameDialog').dispatchEvent(new dom.window.Event('close')); };
  return { ui, bridge, document, window: dom.window, el, submit, close, removed, targets, errors, getState: respond,
    setState: value => { state = copy(value); } };
}

test('removing a saved non-target account reports the committed ID after rendering', async t => {
  const f = fixture(t, { accounts: [{ id: TARGET, name: 'Target account' }, { id: CURRENT, name: 'Current account' }] });
  await f.ui.ready;
  f.ui.setCurrentAccount(CURRENT);
  assert.deepEqual(f.removed, []);
  assert.equal(f.el('workspaceAccountId').textContent, 'Current account');
  f.document.querySelector(`#savedAccountRows button[data-action="remove"][data-account-id="${CURRENT}"]`).click();
  await tick();
  assert.deepEqual(f.removed, [[CURRENT]]);
  assert.deepEqual(f.targets, [TARGET]);
  assert.equal(f.ui.getSelectedId(), TARGET);
  assert.equal(f.el('workspaceAccountId').textContent, CURRENT);
  assert.equal(f.el('workspaceAccountId').title, CURRENT);
  assert.equal(f.el('addCurrentAccountBtn').hidden, false);
  let result;
  const offering = f.ui.offerAccount(CURRENT).then(value => { result = value; });
  await tick();
  assert.equal(f.el('accountNameDialog').open, true);
  f.el('accountNameCancelBtn').click();
  await offering;
  assert.equal(result, 'dismissed');
});

test('add, rename and preferences do not emit removals and failed deletions do not rearm them', async t => {
  const f = fixture(t);
  await f.ui.ready;
  f.ui.setCurrentAccount(CURRENT);
  f.el('addCurrentAccountBtn').click(); f.submit('New current account'); await tick();
  const input = f.document.querySelector(`#savedAccountRows input[data-account-id="${CURRENT}"]`);
  input.value = 'Renamed current account'; input.dispatchEvent(new f.window.Event('change', { bubbles: true }));
  await f.ui.waitForChanges();
  f.el('savedAccountDisplay').value = 'id'; f.el('savedAccountDisplay').dispatchEvent(new f.window.Event('change')); await tick();
  assert.deepEqual(f.removed, []);
  const remove = f.bridge.remove;
  f.bridge.remove = async () => { throw new Error('Could not remove this account'); };
  f.document.querySelector(`#savedAccountRows button[data-action="remove"][data-account-id="${CURRENT}"]`).click(); await tick();
  assert.deepEqual(f.removed, []);
  assert.ok(f.document.querySelector(`#savedAccountRows input[data-account-id="${CURRENT}"]`));
  f.bridge.remove = remove;
  f.document.querySelector(`#savedAccountRows button[data-action="remove"][data-account-id="${CURRENT}"]`).click(); await tick();
  assert.deepEqual(f.removed, [[CURRENT]]);
  assert.equal(f.ui.getSelectedId(), TARGET);
});

test('fresh snapshots report actual removals once and unreadable snapshots do not report deletions', async t => {
  const f = fixture(t, { accounts: [{ id: TARGET, name: 'Target account' }, { id: CURRENT, name: 'Current account' }] });
  await f.ui.ready;
  const original = f.getState();
  f.setState({ ...original, accounts: [original.accounts[0]], warning: 'Saved accounts could not be loaded' });
  assert.equal(await f.ui.offerAccount(TARGET), 'known');
  assert.deepEqual(f.removed, []);
  f.setState(original);
  assert.equal(await f.ui.offerAccount(TARGET), 'known');
  f.setState({ ...original, accounts: [original.accounts[0]] });
  assert.equal(await f.ui.offerAccount(TARGET), 'known');
  assert.equal(await f.ui.offerAccount(TARGET), 'known');
  assert.deepEqual(f.removed, [[CURRENT]]);
});

test('an account offer waits for a preference write that starts during its state refresh', async t => {
  const f = fixture(t); await f.ui.ready;
  const getState = f.bridge.getState, setDisplayMode = f.bridge.setDisplayMode;
  const stale = f.getState();
  let reads = 0, finishRead, finishWrite, result;
  f.bridge.getState = () => ++reads === 1
    ? new Promise(resolve => { finishRead = () => resolve(stale); })
    : getState();
  f.bridge.setDisplayMode = mode => new Promise(resolve => {
    finishWrite = async () => resolve(await setDisplayMode(mode));
  });
  const offered = f.ui.offerAccount(CURRENT).then(value => { result = value; });
  await tick();
  assert.equal(typeof finishRead, 'function');
  f.el('savedAccountDisplay').value = 'id';
  f.el('savedAccountDisplay').dispatchEvent(new f.window.Event('change'));
  await tick();
  assert.equal(typeof finishWrite, 'function');
  assert.equal(f.el('savedAccountDisplay').disabled, true);
  finishRead(); await tick();
  assert.equal(result, undefined, 'The offer must wait for the account write instead of returning false');
  assert.equal(f.el('accountNameDialog').open, false);
  assert.equal(reads, 1, 'The offer must not refresh again until the pending write finishes');
  await finishWrite(); await tick();
  assert.equal(reads, 2);
  assert.equal(f.el('savedAccountDisplay').value, 'id');
  assert.equal(f.ui.getSelectedId(), TARGET);
  assert.equal(f.el('accountNameDialog').open, true, 'The pending offer must open without another event');
  assert.equal(f.el('accountNameId').textContent, CURRENT);
  assert.deepEqual(f.removed, []);
  f.el('accountNameCancelBtn').click();
  await offered;
  assert.equal(result, 'dismissed');
});

for (const guard of ['busy', 'dialog']) {
  test(`an account offer remains blocked when an external ${guard} starts during its state refresh`, async t => {
    const f = fixture(t); await f.ui.ready;
    let finishRead;
    f.bridge.getState = () => new Promise(resolve => { finishRead = () => resolve(f.getState()); });
    const offered = f.ui.offerAccount(CURRENT);
    await tick();
    if (guard === 'busy') f.ui.setBusy(true);
    else {
      const other = f.document.createElement('dialog');
      other.open = true;
      f.document.body.appendChild(other);
    }
    finishRead();
    assert.equal(await offered, false);
    assert.equal(f.el('accountNameDialog').open, false);
  });
}

test('a programmatic dialog close settles an offer and permits the next account', async t => {
  const f = fixture(t); await f.ui.ready;
  let first;
  const offering = f.ui.offerAccount(CURRENT).then(value => { first = value; });
  await tick(); assert.equal(f.el('accountNameDialog').open, true);
  f.close(); await tick();
  assert.equal(first, 'dismissed'); await offering;
  let second;
  const next = f.ui.offerAccount(OTHER).then(value => { second = value; });
  await tick(); assert.equal(f.el('accountNameDialog').open, true);
  assert.equal(f.el('accountNameId').textContent, OTHER);
  f.el('accountNameDialog').dispatchEvent(new f.window.Event('close'));
  await tick(); assert.equal(second, undefined, 'A stale close event must not dismiss an open replacement dialog');
  f.el('accountNameCancelBtn').click(); await next;
  assert.equal(second, 'dismissed');
});

for (const succeeds of [true, false]) {
  test(`a closed offer waits for its pending account write (${succeeds ? 'success' : 'failure'})`, async t => {
    const f = fixture(t); await f.ui.ready;
    const add = f.bridge.add;
    let finish;
    f.bridge.add = (id, name) => new Promise((resolve, reject) => {
      finish = async () => {
        if (succeeds) resolve(await add(id, name));
        else reject(new Error('Account storage is locked'));
      };
    });
    let result;
    const offered = f.ui.offerAccount(CURRENT).then(value => { result = value; });
    await tick(); f.submit('Current account'); await tick();
    f.close(); await tick();
    assert.equal(result, undefined, 'The pending save must settle before the offer is released');
    await finish(); await tick();
    assert.equal(result, succeeds ? 'saved' : 'dismissed'); await offered;
    assert.equal(f.el('accountNameDialog').open, false);
    assert.equal(f.el('useCurrentAccountId').disabled, false);
    assert.equal(f.ui.getSelectedId(), TARGET);
    if (succeeds) assert.equal(await f.ui.offerAccount(CURRENT), 'known');
    const next = f.ui.offerAccount(OTHER);
    await tick(); assert.equal(f.el('accountNameDialog').open, true);
    f.el('accountNameCancelBtn').click(); assert.equal(await next, 'dismissed');
  });
}
