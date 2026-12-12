const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { readEncryptedResult } = require('../electron/save_editor.cjs');

// Function = Result Fixture
async function fixture(t, files) {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'garlic-encrypted-result-'));
  t.after(() => fs.rm(root, { recursive: true, force: true }));
  for (const [name, bytes] of Object.entries(files)) await fs.writeFile(path.join(root, name), bytes);
  return root;
}

// Function = PS4 Headers
function ps4Files(name = 'sdimg_DATA', companion = 'DATA.bin') {
  const image = Buffer.alloc(128);
  image[0] = 1;
  const key = Buffer.alloc(96);
  key.write('pfsSKKey');
  key.writeUInt16LE(11, 8);
  return { [name]: image, [companion]: key };
}

for (const [main, companion] of [['DATA', 'DATA.bin'], ['sdimg_DATA', 'DATA.bin'],
  ['sdimg_DATA', 'sdimg_DATA.bin'], ['sdimg_DATA', 'data.BIN']]) {
  test(`PS4 result ${main}/${companion} returns both unchanged files`, async t => {
    const files = ps4Files(main, companion), root = await fixture(t, files);
    assert.deepEqual(await readEncryptedResult(root, 'ps4'), {
      image: path.join(root, main), companion: path.join(root, companion),
    });
    for (const [name, bytes] of Object.entries(files)) assert.deepEqual(await fs.readFile(path.join(root, name)), bytes);
  });
}

test('PS4 result rejects missing, unrelated and extra companions', async t => {
  for (const files of [{ DATA: Buffer.from([1]) }, ps4Files('DATA', 'OTHER.bin'),
    { ...ps4Files(), 'sdimg_DATA.bin': ps4Files()['DATA.bin'] },
    { ...ps4Files(), unexpected: Buffer.from('extra') }]) {
    const root = await fixture(t, files);
    await assert.rejects(readEncryptedResult(root, 'ps4'), /one save image and its matching \.bin/);
  }
});

test('PS4 result rejects invalid sealed keys and image headers', async t => {
  const invalids = [
    { ...ps4Files(), 'DATA.bin': Buffer.alloc(95) },
    { ...ps4Files(), 'DATA.bin': Buffer.alloc(96) },
    { ...ps4Files(), sdimg_DATA: Buffer.alloc(128) },
  ];
  for (const files of invalids) {
    const root = await fixture(t, files);
    await assert.rejects(readEncryptedResult(root, 'ps4'), /PS4|encrypted save image/);
  }
});

test('PS5 result returns its single image without adding a companion', async t => {
  const bytes = Buffer.from('opaque worker image'), root = await fixture(t, { sdimg_DATA: bytes });
  assert.deepEqual(await readEncryptedResult(root, 'ps5'), {
    image: path.join(root, 'sdimg_DATA'), companion: null,
  });
  assert.deepEqual(await fs.readFile(path.join(root, 'sdimg_DATA')), bytes);
});

test('PS5 result rejects empty and multiple-image results', async t => {
  for (const files of [{}, { first: Buffer.from('first'), second: Buffer.from('second') }]) {
    const root = await fixture(t, files);
    await assert.rejects(readEncryptedResult(root, 'ps5'), /one PS5 encrypted save image/);
  }
});

test('both platforms reject result directories', async t => {
  for (const platform of ['ps4', 'ps5']) {
    const root = await fixture(t, platform === 'ps4' ? { 'DATA.bin': ps4Files()['DATA.bin'] } : {});
    await fs.mkdir(path.join(root, 'DATA'));
    await assert.rejects(readEncryptedResult(root, platform), /linked files, folders or special paths/);
  }
});

test('both platforms reject linked result files', async t => {
  for (const platform of ['ps4', 'ps5']) {
    const root = await fixture(t, platform === 'ps4' ? ps4Files() : { sdimg_DATA: Buffer.from('image') });
    const image = path.join(root, 'sdimg_DATA'), original = path.join(root, '..', `${path.basename(root)}-outside`);
    await fs.rename(image, original);
    t.after(() => fs.rm(original, { force: true }));
    try { await fs.symlink(original, image); }
    catch (error) {
      if (['EPERM', 'EACCES', 'ENOSYS'].includes(error.code)) { t.skip('File links are unavailable.'); return; }
      throw error;
    }
    await assert.rejects(readEncryptedResult(root, platform), /linked files, folders or special paths/);
  }
});

test('canceled result processing returns no image', async t => {
  const root = await fixture(t, ps4Files()), controller = new AbortController();
  controller.abort();
  await assert.rejects(readEncryptedResult(root, 'ps4', controller.signal), { name: 'AbortError', code: 'ABORT_ERR' });
});
