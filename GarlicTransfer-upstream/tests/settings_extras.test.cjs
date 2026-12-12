// Settings → Support the project and Console → Clear remembered pairings.
const test = require('node:test');
const assert = require('node:assert/strict');
const { JSDOM } = require('jsdom');
const { publicSupportLinks, supportLink, SUPPORT_LINKS } = require('../electron/support_links.cjs');

test('support links keep their URLs in the main process and have no priority queue link', () => {
  for (const link of publicSupportLinks()) assert.equal(link.url, undefined);
  assert.deepEqual(publicSupportLinks().map(link => link.id), ['earthonion', 'rival960', 'repository']);
  assert.equal(supportLink('earthonion').url, 'https://ko-fi.com/earthonion');
  assert.equal(supportLink('https://evil.example'), null);
  assert.ok(SUPPORT_LINKS.every(link => link.url.startsWith('https://') && !link.url.includes('donate/priority')));
});

async function page(api) {
  const dom = new JSDOM(`<div id="supportLinks"></div><p id="supportStatus"></p>
    <button id="clearPairingsBtn"></button><p id="clearPairingsStatus"></p>`, { runScripts: 'outside-only' });
  dom.window.saveTransfer = api;
  dom.window.refreshLocatorPairing = async () => { api.calls.push('refresh'); };
  dom.window.eval(require('node:fs').readFileSync(require.resolve('../electron/settings_extras.js'), 'utf8'));
  await new Promise(resolve => setTimeout(resolve, 0));
  return dom.window.document;
}

test('the support card lists the links and opens them by id', async () => {
  const api = { calls: [], supportLinks: async () => publicSupportLinks(), openSupport: async id => { api.calls.push(id); if (id === 'rival960') throw new Error('blocked'); } };
  const document = await page(api);
  const buttons = [...document.querySelectorAll('.support-link')];
  assert.deepEqual(buttons.map(button => button.querySelector('strong').textContent), ['earthonion on Ko-fi', 'Rival960 on Ko-fi', 'Source code and releases']);
  buttons[0].click();
  buttons[1].click();
  await new Promise(resolve => setTimeout(resolve, 0));
  assert.deepEqual(api.calls, ['earthonion', 'rival960']);
  assert.equal(document.getElementById('supportStatus').textContent, 'Could not open the link: blocked');
});

test('Clear remembered pairings asks first, then refreshes the Pairing column', async () => {
  let answer = false;
  const api = { calls: [], confirm: async question => { api.calls.push(question.startsWith('Clear every remembered') ? 'ask' : question); return answer; },
    clearPairings: async () => { api.calls.push('clear'); return { cleared: 2 }; } };
  const document = await page(api);
  const button = document.getElementById('clearPairingsBtn');
  button.click();
  await new Promise(resolve => setTimeout(resolve, 0));
  assert.deepEqual(api.calls, ['ask'], 'nothing cleared without a yes');
  answer = true;
  button.click();
  await new Promise(resolve => setTimeout(resolve, 0));
  assert.deepEqual(api.calls, ['ask', 'ask', 'clear', 'refresh']);
  assert.equal(document.getElementById('clearPairingsStatus').textContent, 'Remembered pairings cleared: 2 PS5.');
  api.clearPairings = async () => { throw new Error('Finish the current transfer first.'); };
  button.click();
  await new Promise(resolve => setTimeout(resolve, 0));
  assert.equal(document.getElementById('clearPairingsStatus').textContent, 'Could not clear the remembered pairings: Finish the current transfer first.');
});
