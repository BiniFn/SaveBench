const test = require('node:test');
const assert = require('node:assert/strict');
const { JSDOM } = require('jsdom');
const { createTree } = require('../electron/cmp_skin.js');

const MIB = 0x100000;

// Function = Test Tree
function fixture(t) {
  const dom = new JSDOM('<div id="tree"></div>');
  t.after(() => dom.window.close());
  const container = dom.window.document.getElementById('tree');
  return { container, tree: createTree(container) };
}

// Function = Test File
function file(name, size) {
  return { file: name, path: `/saves/${name}`, size };
}

// Function = Game Total
function gameTotal(container, owner = 'owner', title = 'PPSA12345') {
  const key = `g:${owner}:${title}`;
  const group = [...container.querySelectorAll('[data-tree-branch]')].find(node => node.dataset.treeBranch === key);
  assert.ok(group, `Missing game branch ${key}`);
  return group.querySelector(':scope > summary .cmp-tree-meta').textContent;
}

test('game heading totals child-only saves matching the eighty MiB example', t => {
  const { container, tree } = fixture(t);
  const sizes = [6, 8, 8, 8, 8, 8, 8, 6, 20];
  tree.render({ entries: [{ id: 'game', owner: 'owner', title: 'PPSA12345',
    files: sizes.map((size, index) => file(`sdimg_SLOT${index}`, size * MIB)) }] });
  assert.equal(container.querySelectorAll('.cmp-file').length, 9);
  assert.equal(gameTotal(container), '80.0 MiB');
});

test('current child sizes override a stale or zero catalogue total without double counting', t => {
  const { container, tree } = fixture(t);
  const entry = { id: 1, owner: 'owner', title: 'PPSA12345', size: 999 * MIB,
    files: [file('sdimg_PLAYER', 6 * MIB), file('sdimg_MEMORY', 20 * MIB)] };
  tree.render({ entries: [entry] });
  assert.equal(gameTotal(container), '26.0 MiB');
  entry.size = 0;
  tree.render({ entries: [entry] });
  assert.equal(gameTotal(container), '26.0 MiB');
});

test('remote catalogue placeholders retain their advertised sizes before files are available', t => {
  const { container, tree } = fixture(t);
  tree.render({ entries: [
    { id: 1, owner: 'owner', title: 'PPSA12345', size: 20 * MIB },
    { id: 2, owner: 'owner', title: 'PPSA12345', size: 6 * MIB, files: [] },
  ] });
  assert.equal(container.querySelectorAll('.cmp-file-placeholder').length, 2);
  assert.equal(gameTotal(container), '26.0 MiB');
});

test('resolved search files determine the total and duplicate rows are counted once', t => {
  const { container, tree } = fixture(t);
  const matching = file('sdimg_MEMORY', 20 * MIB);
  const entry = { id: 1, owner: 'owner', title: 'PPSA12345', size: 999 * MIB,
    files: [file('not-in-search', 128 * MIB), matching] };
  tree.render({ entries: [entry], files: () => [matching, { ...matching }] });
  assert.equal(container.querySelectorAll('.cmp-file').length, 1);
  assert.equal(container.querySelector('.cmp-file-open').textContent, matching.file);
  assert.equal(gameTotal(container), '20.0 MiB');
});

test('refresh updates game totals when child sizes change or files are removed in place', t => {
  const { container, tree } = fixture(t);
  const entry = { id: 1, owner: 'owner', title: 'PPSA12345',
    files: [file('sdimg_PLAYER', 6 * MIB), file('sdimg_MEMORY', 20 * MIB)] };
  const options = { entries: [entry] };
  tree.render(options);
  assert.equal(gameTotal(container), '26.0 MiB');
  entry.files[0].size = 10 * MIB;
  tree.render(options);
  assert.equal(gameTotal(container), '30.0 MiB');
  entry.files.splice(1, 1);
  tree.render(options);
  assert.equal(gameTotal(container), '10.0 MiB');
  entry.files.length = 0;
  tree.render(options);
  assert.equal(gameTotal(container), '0.0 MiB');
});

test('same-title entries add together while other users and games remain separate', t => {
  const { container, tree } = fixture(t);
  tree.render({ entries: [
    { id: 1, owner: 'owner', title: 'PPSA12345', files: [file('slot-a', MIB), file('slot-b', 2 * MIB)] },
    { id: 2, owner: 'owner', title: 'PPSA12345', files: [file('slot-c', 3 * MIB)] },
    { id: 3, owner: 'owner', title: 'CUSA54321', files: [file('ps4-save', 8 * MIB)] },
    { id: 4, owner: 'another', title: 'PPSA12345', files: [file('other-account', 20 * MIB)] },
  ] });
  assert.equal(gameTotal(container), '6.0 MiB');
  assert.equal(gameTotal(container, 'owner', 'CUSA54321'), '8.0 MiB');
  assert.equal(gameTotal(container, 'another'), '20.0 MiB');
});

test('game totals support file sizes above four GiB without integer truncation', t => {
  const { container, tree } = fixture(t);
  tree.render({ entries: [{ id: 1, owner: 'owner', title: 'PPSA12345',
    files: [file('app.pkg', 5 * 0x40000000), file('second.pkg', 512 * MIB)] }] });
  assert.equal(gameTotal(container), '5.50 GiB');
});
