// Items dropped on the Upload page.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { classifyDroppedItem } = require('../electron/dropped_item.cjs');

test('folders, ZIPs and save images are told apart; anything else is refused', t => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'gte-drop-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const folder = path.join(root, 'PPSA12345');
  fs.mkdirSync(folder);
  fs.writeFileSync(path.join(root, 'save.ZIP'), 'zip');
  fs.writeFileSync(path.join(root, 'sdimg_DATA'), 'image');
  assert.deepEqual(classifyDroppedItem(folder), { kind: 'folder', path: folder });
  assert.equal(classifyDroppedItem(path.join(root, 'save.ZIP')).kind, 'zip');
  assert.equal(classifyDroppedItem(path.join(root, 'sdimg_DATA')).kind, 'save');
  assert.throws(() => classifyDroppedItem('relative/PPSA12345'), /file manager/);
  assert.throws(() => classifyDroppedItem(''), /file manager/);
  assert.throws(() => classifyDroppedItem(path.join(root, 'missing')), /no longer exists/);
  const odd = { isDirectory: () => false, isFile: () => false };
  assert.throws(() => classifyDroppedItem(path.join(root, 'pipe'), { stat: () => odd }), /file manager/);
});
