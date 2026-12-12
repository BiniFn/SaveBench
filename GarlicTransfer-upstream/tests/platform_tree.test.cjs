const test = require('node:test');
const assert = require('node:assert/strict');
const { JSDOM } = require('jsdom');
const { createTree, createController } = require('../electron/cmp_skin.js');

const MIB = 0x100000;

// Function = Test Tree
function fixture(t) {
  const dom = new JSDOM('<div id="tree"></div>');
  t.after(() => dom.window.close());
  const container = dom.window.document.getElementById('tree');
  return { dom, container, tree: createTree(container) };
}

// Function = Find Branch
function branch(container, key) {
  const result = [...container.querySelectorAll('[data-tree-branch]')].find(node => node.dataset.treeBranch === key);
  assert.ok(result, `Missing tree branch ${key}`);
  return result;
}

// Function = Test Entry
function entry(id, owner, title, size) {
  return { id, owner, title, files: [{ file: `sdimg_${id}`, path: `/saves/${owner}/${title}/${id}`, size }] };
}

test('platform branches stay beneath their own user and keep game branch identities', t => {
  const { tree, container } = fixture(t);
  tree.render({ entries: [
    entry(1, 'alice', 'PPSA12345', 6 * MIB),
    entry(2, 'alice', 'CUSA54321', 8 * MIB),
    entry(3, 'bob', 'PPSA12345', 20 * MIB),
    entry(4, 'bob', 'CUSA54321', 12 * MIB),
  ] });
  for (const owner of ['alice', 'bob']) {
    const user = branch(container, `u:${owner}`);
    const ps5 = branch(container, `p:${owner}:ps5`);
    const ps4 = branch(container, `p:${owner}:ps4`);
    assert.equal(ps5.parentElement, user);
    assert.equal(ps4.parentElement, user);
    assert.equal(ps5.querySelector(':scope > summary .cmp-tree-label').textContent, 'PS5');
    assert.equal(ps4.querySelector(':scope > summary .cmp-tree-label').textContent, 'PS4');
    assert.equal(branch(container, `g:${owner}:PPSA12345`).parentElement, ps5);
    assert.equal(branch(container, `g:${owner}:CUSA54321`).parentElement, ps4);
  }
});

test('platform group checkboxes select only descendants and preserve parent partial selection', t => {
  const { tree, container } = fixture(t), selected = new Set();
  tree.render({ entries: [
    entry(1, 'alice', 'PPSA12345', MIB),
    entry(2, 'alice', 'PPSA54321', MIB),
    entry(3, 'alice', 'CUSA54321', MIB),
    entry(4, 'bob', 'PPSA12345', MIB),
  ], selected: () => [...selected], onToggle: (ids, checked) => {
    for (const id of ids) checked ? selected.add(id) : selected.delete(id);
  } });
  const user = branch(container, 'u:alice').querySelector(':scope > summary .cmp-check');
  const ps5 = branch(container, 'p:alice:ps5').querySelector(':scope > summary .cmp-check');
  const ps4 = branch(container, 'p:alice:ps4').querySelector(':scope > summary .cmp-check');
  ps5.click();
  assert.deepEqual([...selected], ['1', '2']);
  assert.equal(ps5.checked, true);
  assert.equal(ps4.checked, false);
  assert.equal(user.indeterminate, true);
  branch(container, 'g:alice:PPSA12345').querySelector(':scope > summary .cmp-check').click();
  assert.deepEqual([...selected], ['2']);
  assert.equal(ps5.indeterminate, true);
  ps4.click();
  assert.deepEqual([...selected], ['2', '3']);
  assert.equal(branch(container, 'u:bob').querySelector(':scope > summary .cmp-check').checked, false);
  tree.setBusy(true);
  assert.ok([...container.querySelectorAll('.cmp-check')].every(node => node.disabled));
});

test('platform totals use visible child sizes plus unexpanded catalogue entries', t => {
  const { tree, container } = fixture(t);
  tree.render({ entries: [
    { ...entry(1, 'alice', 'PPSA12345', 6 * MIB), size: 999 * MIB },
    { id: 2, owner: 'alice', title: 'PPSA54321', size: 20 * MIB },
    entry(3, 'alice', 'CUSA54321', 8 * MIB),
  ] });
  assert.match(branch(container, 'p:alice:ps5').querySelector(':scope > summary .cmp-tree-meta').textContent, /26\.0 MiB/);
  assert.match(branch(container, 'p:alice:ps4').querySelector(':scope > summary .cmp-tree-meta').textContent, /8\.0 MiB/);
});

test('explicit platform is respected and non-save or unidentified entries use Other content', t => {
  const { tree, container } = fixture(t);
  tree.render({ entries: [
    { ...entry(1, 'alice', 'Unknown save', MIB), platform: 'ps4' },
    { ...entry(2, 'alice', 'ppsa12345', MIB), platform: 'PS5' },
    { ...entry(3, 'alice', 'PPSA54321', MIB), kind: 'app' },
    entry(4, 'alice', 'Unidentified', MIB),
  ] });
  assert.equal(branch(container, 'g:alice:Unknown save').parentElement, branch(container, 'p:alice:ps4'));
  assert.equal(branch(container, 'g:alice:ppsa12345').parentElement, branch(container, 'p:alice:ps5'));
  const other = branch(container, 'p:alice:other');
  assert.equal(other.querySelector(':scope > summary .cmp-tree-label').textContent, 'Other content');
  assert.equal(branch(container, 'g:alice:PPSA54321').parentElement, other);
  assert.equal(branch(container, 'g:alice:Unidentified').parentElement, other);
});

test('refresh preserves collapsed platform branches and updates totals without losing focus', t => {
  const { tree, container, dom } = fixture(t);
  const entries = [entry(1, 'alice', 'PPSA12345', 6 * MIB), entry(2, 'alice', 'CUSA54321', 8 * MIB)];
  const options = { entries };
  tree.render(options);
  const ps5 = branch(container, 'p:alice:ps5');
  ps5.open = false;
  const summary = ps5.querySelector(':scope > summary');
  summary.focus();
  container.scrollTop = 90;
  entries[0].files[0].size = 10 * MIB;
  tree.render(options);
  const refreshed = branch(container, 'p:alice:ps5');
  assert.equal(refreshed.open, false);
  assert.match(refreshed.querySelector(':scope > summary .cmp-tree-meta').textContent, /10\.0 MiB/);
  assert.equal(dom.window.document.activeElement.dataset.treeFocus, summary.dataset.treeFocus);
  assert.equal(container.scrollTop, 90);
  tree.clearState();
  tree.render(options);
  assert.equal(branch(container, 'p:alice:ps5').open, true);
});

test('platform and entry-kind changes regroup an otherwise unchanged tree', t => {
  const { tree, container } = fixture(t);
  const save = { ...entry(1, 'alice', 'PPSA12345', MIB), platform: 'ps5' };
  const options = { entries: [save] };
  tree.render(options);
  assert.equal(branch(container, 'g:alice:PPSA12345').parentElement, branch(container, 'p:alice:ps5'));
  save.platform = 'ps4';
  tree.render(options);
  assert.equal(branch(container, 'g:alice:PPSA12345').parentElement, branch(container, 'p:alice:ps4'));
  delete save.platform;
  save.kind = 'app';
  tree.render(options);
  assert.equal(branch(container, 'g:alice:PPSA12345').parentElement, branch(container, 'p:alice:other'));
});

test('matching unknown game labels in different platforms retain separate branches and selections', t => {
  const { tree, container } = fixture(t), selected = new Set();
  tree.render({ entries: [
    { ...entry(1, 'alice', 'Unknown save', 2 * MIB), name: 'Unknown save', platform: 'ps4' },
    { ...entry(2, 'alice', 'Unknown save', 6 * MIB), name: 'Unknown save', platform: 'ps5' },
  ], selected: () => [...selected], onToggle: (ids, checked) => {
    for (const id of ids) checked ? selected.add(id) : selected.delete(id);
  } });
  const ps4 = branch(container, 'p:alice:ps4'), ps5 = branch(container, 'p:alice:ps5');
  assert.equal(branch(container, 'g:alice:Unknown save:ps4').parentElement, ps4);
  assert.equal(branch(container, 'g:alice:Unknown save:ps5').parentElement, ps5);
  assert.equal(branch(container, 'g:alice:Unknown save:ps4').querySelector(':scope > summary .cmp-tree-label').textContent, 'Unknown save');
  assert.equal(branch(container, 'g:alice:Unknown save:ps5').querySelector(':scope > summary .cmp-tree-label').textContent, 'Unknown save');
  assert.match(ps4.querySelector(':scope > summary .cmp-tree-meta').textContent, /2\.0 MiB/);
  assert.match(ps5.querySelector(':scope > summary .cmp-tree-meta').textContent, /6\.0 MiB/);
  ps4.querySelector(':scope > summary .cmp-check').click();
  assert.deepEqual([...selected], ['1']);
  assert.equal(ps5.querySelector(':scope > summary .cmp-check').checked, false);
});

test('LocalFolder uses a normal user branch with a simple display label', t => {
  const { tree, container } = fixture(t);
  tree.render({ entries: [entry(1, 'localfolder', 'PPSA12345', MIB), entry(2, 'localfolder', 'CUSA54321', 2 * MIB)] });
  const user = branch(container, 'u:localfolder');
  assert.equal(user.querySelector(':scope > summary .cmp-tree-label').textContent, 'LocalFolder');
  assert.equal(branch(container, 'p:localfolder:ps5').parentElement, user);
  assert.equal(branch(container, 'p:localfolder:ps4').parentElement, user);
});

test('the sidebar keeps LocalFolder available by its simple name when it is empty', t => {
  const dom = new JSDOM('<select id="cmpUserSelect"></select><div id="cmpConnection"></div><div id="cmpRemoteTree"></div><div id="cmpUploadTree"></div><div id="cmpLibraryTree"></div>');
  t.after(() => dom.window.close());
  const document = dom.window.document;
  const layout = createController(document, { remoteSelection: () => [], toggleRemote() {}, download() {} });
  layout.setPage('library');
  layout.setLibrary({ entries: [], users: [{ id: 'localfolder', name: 'LocalFolder' }], filter: 'localfolder' });
  const filter = document.getElementById('cmpUserSelect');
  assert.equal(filter.querySelector('option[value="localfolder"]').textContent, 'LocalFolder');
  assert.equal(filter.value, 'localfolder');
  assert.equal(filter.disabled, false);
});
