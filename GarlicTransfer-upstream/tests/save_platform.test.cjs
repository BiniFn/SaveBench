const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');
const { inspectInputs, inspectArchives, createInspectionContext } = require('../electron/save_platform.cjs');
const { runZip } = require('../electron/save_editor.cjs');

const repository = path.resolve(__dirname, '..');
const python = process.platform === 'win32' ? 'python' : 'python3';
const environment = { python, resourceRoot: repository, workDir: repository };

// Function = Test Headers
async function fixture(t) {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'garlic-platform-'));
  t.after(() => fs.rm(root, { recursive: true, force: true }));
  const image = Buffer.alloc(0x900); image[0] = 1;
  const key = Buffer.alloc(96); key.write('pfsSKKey'); key.writeUInt16LE(0x123, 8);
  const ps5 = Buffer.alloc(0x900); ps5.write('pfsSKKey', 0x800);
  return { root, image, key, ps5 };
}

test('PS4 headers include the unselected companion with either save naming format and future keysets', async t => {
  const f = await fixture(t);
  for (const name of ['SAVE', 'sdimg_SAVE']) {
    const directory = path.join(f.root, name); await fs.mkdir(directory);
    const main = path.join(directory, name), key = path.join(directory, 'SAVE.BIN');
    await fs.writeFile(main, f.image); await fs.writeFile(key, f.key);
    const result = await inspectInputs([main]);
    assert.equal(result.platform, 'ps4');
    assert.deepEqual(result.inputs, [main, key]);
    assert.deepEqual(result.keysets, [0x123]);
    assert.deepEqual(await fs.readFile(main), f.image);
  }
});

test('a PS5 image named .bin is identified by its embedded key rather than treated as a companion', async t => {
  const f = await fixture(t), image = path.join(f.root, 'actual-save.bin');
  await fs.writeFile(image, f.ps5);
  assert.deepEqual(await inspectInputs([image]), { platform: 'ps5', inputs: [image], keysets: [], saveCount: 1, saveNames: ['actual-save.bin'] });
});

test('missing, malformed, ambiguous and standalone PS4 companions stop before job creation', async t => {
  const f = await fixture(t), main = path.join(f.root, 'sdimg_SAVE'), key = path.join(f.root, 'SAVE.bin');
  await fs.writeFile(main, f.image);
  await assert.rejects(inspectInputs([main]), /matching.*bin/);
  await fs.writeFile(key, Buffer.alloc(96));
  await assert.rejects(inspectInputs([main]), /pfsSKKey/);
  await fs.writeFile(key, f.key);
  await assert.rejects(inspectInputs([key]), /encrypted save image/);
  await fs.writeFile(`${main}.bin`, f.key);
  await assert.rejects(inspectInputs([main]), /one matching/);
});

test('selections containing both main-image formats must be split by platform', async t => {
  const f = await fixture(t), main = path.join(f.root, 'SAVE'), other = path.join(f.root, 'PS5');
  await fs.writeFile(main, f.image); await fs.writeFile(`${main}.bin`, f.key); await fs.writeFile(other, f.ps5);
  await assert.rejects(inspectInputs([main, other]), /mixes PS4 and PS5/);
});

test('ZIP inspection reads matching PS4 pairs and reports a bad ZIP separately in a batch', async t => {
  const f = await fixture(t), folder = path.join(f.root, 'files'); await fs.mkdir(folder);
  await fs.writeFile(path.join(folder, 'sdimg_SAVE'), f.image); await fs.writeFile(path.join(folder, 'SAVE.bin'), f.key);
  const archive = path.join(f.root, 'save.zip'), bad = path.join(f.root, 'bad.zip');
  await runZip(python, repository, repository, 'pack', folder, archive);
  await fs.writeFile(bad, 'invalid');
  const results = await inspectArchives([archive, bad], environment);
  assert.equal(results[0].platform, 'ps4'); assert.deepEqual(results[0].keysets, [0x123]);
  assert.match(results[1].error, /zip file/i);
  assert.equal((await inspectInputs([archive], environment)).platform, 'ps4');
  await fs.writeFile(path.join(folder, 'PS5'), f.ps5);
  const mixed = path.join(f.root, 'mixed.zip'); await runZip(python, repository, repository, 'pack', folder, mixed);
  await assert.rejects(inspectInputs([mixed], environment), /mixes PS4 and PS5/);
});

test('one inspection context reuses its archive batch and a later operation inspects again', async t => {
  const f = await fixture(t), files = ['one.zip', 'two.zip'].map(name => path.join(f.root, name));
  await Promise.all(files.map(filename => fs.writeFile(filename, 'synthetic archive')));
  let calls = 0;
  const loader = async filenames => {
    calls++;
    return filenames.map(filename => ({ filename, platform: 'ps5', saveCount: 1, saveNames: ['sdimg_SAVE'] }));
  };
  const context = createInspectionContext(), first = await context.archives(files, loader);
  assert.deepEqual(await context.archives([files[1], files[0], files[1]], loader), [first[1], first[0], first[1]]);
  assert.equal(calls, 1);
  await createInspectionContext().archives(files, loader);
  assert.equal(calls, 2);
});

test('replacing an inspected archive invalidates its cached metadata without another inspection', async t => {
  const f = await fixture(t), filename = path.join(f.root, 'save.zip');
  await fs.writeFile(filename, 'original synthetic archive');
  let calls = 0;
  const loader = async filenames => { calls++; return filenames.map(filename => ({ filename, platform: 'ps4' })); };
  const context = createInspectionContext();
  await context.archives([filename], loader);
  await fs.rename(filename, `${filename}.old`);
  await fs.writeFile(filename, 'original synthetic archive');
  await assert.rejects(context.archives([filename], loader), /selected save changed/i);
  assert.equal(calls, 1);
  assert.equal((await createInspectionContext().archives([filename], loader))[0].platform, 'ps4');
  assert.equal(calls, 2);
});

test('an archive changed during its first inspection never returns cached metadata', async t => {
  const f = await fixture(t), filename = path.join(f.root, 'save.zip');
  await fs.writeFile(filename, 'original synthetic archive');
  let calls = 0;
  const loader = async filenames => {
    calls++;
    await fs.appendFile(filename, 'modified during inspection');
    return filenames.map(filename => ({ filename, platform: 'ps5' }));
  };
  const context = createInspectionContext();
  await assert.rejects(context.archives([filename], loader), /selected save changed/i);
  await assert.rejects(context.archives([filename], loader), /selected save changed/i);
  assert.equal(calls, 1);
});
