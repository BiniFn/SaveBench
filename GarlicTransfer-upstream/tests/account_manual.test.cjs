// GarlicTransfer Enhanced: an Account ID typed by hand, from Settings or from
// the Library target list.
const test = require('node:test');
const assert = require('node:assert/strict');
const { JSDOM } = require('jsdom');
const { create, parseAccountId } = require('../electron/accounts_ui.js');

const tick = () => new Promise(resolve => setImmediate(resolve));

test('hexadecimal and decimal PSN Account IDs are converted exactly', () => {
  assert.equal(parseAccountId('62AB595A5643CA0B'), '62ab595a5643ca0b');
  assert.equal(parseAccountId(' 0x62ab595a5643ca0b '), '62ab595a5643ca0b');
  assert.equal(parseAccountId('0x1f'), '000000000000001f');
  assert.equal(parseAccountId('7110289404124461579'), BigInt('7110289404124461579').toString(16).padStart(16, '0'));
  assert.equal(parseAccountId('18446744073709551615'), 'ffffffffffffffff');
  for (const bad of ['', '0', '0x0', '18446744073709551616', '62ab595a5643ca0', 'hello', '62ab595a5643ca0bz', '-5']) {
    assert.equal(parseAccountId(bad), '', bad);
  }
});

function fixture(t) {
  const dom = new JSDOM(`<span id="workspaceAccountId"></span>
    <input id="useCurrentAccountId" type="checkbox">
    <select id="targetAccountSelect"></select><button id="addCurrentAccountBtn"></button>
    <button id="addAccountIdBtn">Add an Account ID…</button>
    <select id="savedAccountDisplay"><option value="name">Display name</option><option value="id">Account ID</option></select>
    <table><tbody id="savedAccountRows"></tbody></table><p id="savedAccountEmpty"></p><p id="savedAccountStatus"></p>
    <dialog id="accountNameDialog"><form id="accountNameForm"><h2 id="accountNameHeading"></h2><p id="accountNameDescription"></p>
    <p class="account-name-current"><span id="accountNameId"></span></p>
    <label id="accountNameIdField" hidden><input id="accountNameIdInput"></label>
    <input id="accountNameInput" maxlength="64"><p id="accountNameError"></p>
    <button id="accountNameSaveBtn" type="submit">Save</button><button id="accountNameCancelBtn" type="button">Cancel</button></form></dialog>`);
  t.after(() => dom.window.close());
  let state = { accounts: [{ id: '1122334455667788', name: 'Friend' }], selectedId: '', displayMode: 'name', useCurrent: false };
  const calls = [];
  const copy = () => JSON.parse(JSON.stringify(state));
  const bridge = {
    async getState() { return copy(); },
    async add(id, name = '') { calls.push(['add', id, name]); state.accounts.push({ id, name }); return copy(); },
    async rename() { return copy(); },
    async remove() { return copy(); },
    async select(id) { calls.push(['select', id]); state.selectedId = id; return copy(); },
    async setDisplayMode() { return copy(); },
    async setUseCurrent(value) { state.useCurrent = value; return copy(); },
  };
  const ui = create(dom.window.document, bridge);
  const byId = id => dom.window.document.getElementById(id);
  const submit = async (idText, name) => {
    byId('accountNameIdInput').value = idText;
    byId('accountNameInput').value = name;
    byId('accountNameForm').dispatchEvent(new dom.window.Event('submit', { bubbles: true, cancelable: true }));
    await tick(); await tick();
  };
  return { ui, calls, byId, submit, window: dom.window };
}

test('Settings: Add an Account ID checks the ID, then saves it with its name', async t => {
  const f = fixture(t);
  await f.ui.ready;
  f.byId('addAccountIdBtn').click();
  assert.equal(f.byId('accountNameIdField').hidden, false);
  assert.equal(f.byId('accountNameId').closest('p').hidden, true);
  await f.submit('not an id', 'Brother');
  assert.match(f.byId('accountNameError').textContent, /16 hexadecimal characters or a decimal PSN account ID/);
  await f.submit('1122334455667788', 'Again');
  assert.match(f.byId('accountNameError').textContent, /already saved/);
  await f.submit('0x62AB595A5643CA0B', 'Brother');
  assert.deepEqual(f.calls, [['add', '62ab595a5643ca0b', 'Brother']]);
  assert.equal(f.byId('accountNameIdField').hidden, true);
  assert.equal(f.byId('savedAccountRows').children.length, 2);
});

test('Library: "Enter another Account ID…" adds the account and selects it as the target', async t => {
  const f = fixture(t);
  await f.ui.ready;
  const select = f.byId('targetAccountSelect');
  assert.equal(select.options[select.options.length - 1].textContent, 'Enter another Account ID…');
  select.value = select.options[select.options.length - 1].value;
  select.dispatchEvent(new f.window.Event('change', { bubbles: true }));
  await tick();
  assert.equal(select.value, '');
  assert.equal(f.byId('accountNameIdField').hidden, false);
  await f.submit('7110289404124461579', 'Cousin');
  const id = BigInt('7110289404124461579').toString(16).padStart(16, '0');
  assert.deepEqual(f.calls, [['add', id, 'Cousin'], ['select', id]]);
  assert.equal(select.value, id);
});
