// Offline rendering tests. All fetch responses are local fixtures.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../ui/app.js'), 'utf8');
const start = source.indexOf('  function mountVelocity(root) {');
const end = source.indexOf('\n  function viewHelp()', start);
assert.ok(start >= 0 && end > start);
const mount = source.slice(start, end);

async function render(fail) {
  const body = {innerHTML: ''};
  const root = {dataset: {}, querySelector: () => body, addEventListener() {}};
  const fetch = async url => {
    if (fail(url)) throw new Error('Fixture unavailable');
    return {ok: true, json: async () => url.endsWith('/status') ? {counts: {consoles: 2}} : {}};
  };
  vm.runInNewContext(mount + '\nmountVelocity(root);', {root, fetch});
  await new Promise(resolve => setImmediate(resolve));
  return body.innerHTML;
}

test('renders available sections when one section fails', async () => {
  const html = await render(url => url.endsWith('/accounts'));
  assert.match(html, /Unavailable sections: Accounts/);
  assert.match(html, /Overview &amp; Engine Monitor/);
  assert.match(html, /Saved Consoles<\/span><strong>2/);
});

test('shows an error when every section fails', async () => {
  const html = await render(() => true);
  assert.match(html, /dashboard data is unavailable/);
});

test('does not show a warning when all sections load', async () => {
  const html = await render(() => false);
  assert.match(html, /Overview &amp; Engine Monitor/);
  assert.doesNotMatch(html, /Unavailable sections/);
});
