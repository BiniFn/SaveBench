const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { LocalPcStore } = require('../electron/local_pc.cjs');

const ACCOUNT = '0102030405060708';
const OLD_IMAGE = Buffer.from('old image bytes!');
const NEW_IMAGE = Buffer.from('new image bytes!');
const EXTERNAL_IMAGE = Buffer.from('external change!');

// Function = Replacement Fixture
async function fixture(t, onWarning) {
  const root = await fs.realpath(await fs.mkdtemp(path.join(os.tmpdir(), 'garlic-replace-guard-')));
  t.after(() => fs.rm(root, { recursive: true, force: true }));
  const saves = path.join(root, 'Saves'), game = path.join(saves, ACCOUNT, 'CUSA12345');
  const input = path.join(root, 'input'), backups = path.join(root, 'backups');
  await fs.mkdir(game, { recursive: true });
  await fs.mkdir(input);
  const main = path.join(game, 'DATA'), key = path.join(game, 'DATA.bin');
  const replacement = path.join(input, 'DATA'), external = path.join(root, 'external');
  await fs.writeFile(main, OLD_IMAGE);
  await fs.writeFile(key, 'old key');
  await fs.writeFile(replacement, NEW_IMAGE);
  await fs.writeFile(path.join(input, 'DATA.bin'), 'new key');
  await fs.writeFile(external, EXTERNAL_IMAGE);
  const warnings = [];
  const store = new LocalPcStore({ backupRoot: backups, persistState: false, canonicalAccountsOnly: true,
    onWarning: onWarning || (message => warnings.push(message)) });
  await store.setRoot(saves, { inventory: false });
  return { root, saves, game, input, backups, main, key, replacement, external, warnings, store,
    entryId: `${ACCOUNT}/CUSA12345` };
}

// Function = Failed Companion
function failCompanion(t, f, { change = async () => {}, failRollback = false } = {}) {
  const rename = fs.rename;
  const failure = Object.assign(new Error('companion installation failed'), { code: 'EACCES' });
  let failed = false;
  t.mock.method(fs, 'rename', async (source, target) => {
    if (!failed && target === f.key) {
      failed = true;
      assert.deepEqual(await fs.readFile(f.main), NEW_IMAGE);
      await change(rename);
      throw failure;
    }
    if (failed && failRollback && target === f.main) {
      throw Object.assign(new Error('backup restoration failed'), { code: 'EACCES' });
    }
    return rename(source, target);
  });
  return { failure, failed: () => failed };
}

// Function = Check Backup
async function checkBackup(f, warning = true) {
  const folders = await fs.readdir(f.backups);
  assert.equal(folders.length, 1);
  const directory = path.join(f.backups, folders[0]);
  assert.deepEqual(await fs.readFile(path.join(directory, 'DATA')), OLD_IMAGE);
  assert.equal(await fs.readFile(path.join(directory, 'DATA.bin'), 'utf8'), 'old key');
  if (warning) assert.ok(f.warnings.some(message => message.includes(directory)), 'the warning must identify the retained backup');
  assert.equal(await fs.readFile(f.key, 'utf8'), 'old key');
  return directory;
}

test('a failed companion restores an unchanged image without a conflict warning', async t => {
  const f = await fixture(t), problem = failCompanion(t, f);
  await assert.rejects(f.store.replace(f.entryId, 'DATA', f.replacement), error => error === problem.failure);
  assert.equal(problem.failed(), true);
  assert.deepEqual(await fs.readFile(f.main), OLD_IMAGE);
  assert.deepEqual(f.warnings, []);
  await checkBackup(f, false);
  assert.deepEqual((await fs.readdir(f.game)).sort(), ['DATA', 'DATA.bin']);
});

test('replacement rollback preserves a different file installed by another writer', async t => {
  const f = await fixture(t);
  const problem = failCompanion(t, f, { change: rename => rename(f.external, f.main) });
  await assert.rejects(f.store.replace(f.entryId, 'DATA', f.replacement), error => error === problem.failure);
  assert.deepEqual(await fs.readFile(f.main), EXTERNAL_IMAGE);
  await checkBackup(f);
});

test('a file swapped before the main rename returns is never adopted as owned output', async t => {
  const f = await fixture(t), rename = fs.rename;
  let swapped = false, companionAttempted = false;
  t.mock.method(fs, 'rename', async (source, target) => {
    if (target === f.key) companionAttempted = true;
    await rename(source, target);
    if (!swapped && target === f.main) {
      swapped = true;
      await rename(f.external, f.main);
    }
  });
  await assert.rejects(f.store.replace(f.entryId, 'DATA', f.replacement), /changed.*replac|replac.*changed/i);
  assert.equal(swapped, true);
  assert.equal(companionAttempted, false);
  assert.deepEqual(await fs.readFile(f.main), EXTERNAL_IMAGE);
  await checkBackup(f);
});

test('replacement rollback preserves same-inode edits even when file size is unchanged', async t => {
  const f = await fixture(t);
  assert.equal(EXTERNAL_IMAGE.length, NEW_IMAGE.length);
  const problem = failCompanion(t, f, { change: async () => {
    const before = await fs.stat(f.main, { bigint: true });
    await fs.writeFile(f.main, EXTERNAL_IMAGE);
    const changedTime = new Date('2023-11-14T22:13:20.000Z');
    await fs.utimes(f.main, changedTime, changedTime);
    const after = await fs.stat(f.main, { bigint: true });
    assert.equal(after.dev, before.dev);
    assert.equal(after.ino, before.ino);
    assert.equal(after.size, before.size);
    assert.notEqual(after.mtimeNs, before.mtimeNs);
  } });
  await assert.rejects(f.store.replace(f.entryId, 'DATA', f.replacement), error => error === problem.failure);
  assert.deepEqual(await fs.readFile(f.main), EXTERNAL_IMAGE);
  await checkBackup(f);
});

test('replacement rollback preserves a foreign symbolic link and its destination', async t => {
  const f = await fixture(t), probe = path.join(f.root, 'link-probe');
  try { await fs.symlink(f.external, probe); }
  catch (error) {
    if (['EPERM', 'EACCES', 'ENOSYS'].includes(error.code)) { t.skip('File links are unavailable.'); return; }
    throw error;
  }
  await fs.unlink(probe);
  const problem = failCompanion(t, f, { change: async () => {
    await fs.unlink(f.main);
    await fs.symlink(f.external, f.main);
  } });
  await assert.rejects(f.store.replace(f.entryId, 'DATA', f.replacement), error => error === problem.failure);
  assert.equal((await fs.lstat(f.main)).isSymbolicLink(), true);
  assert.deepEqual(await fs.readFile(f.external), EXTERNAL_IMAGE);
  await checkBackup(f);
});

test('replacement rollback leaves a path removed by another writer absent', async t => {
  const f = await fixture(t), problem = failCompanion(t, f, { change: () => fs.unlink(f.main) });
  await assert.rejects(f.store.replace(f.entryId, 'DATA', f.replacement), error => error === problem.failure);
  await assert.rejects(fs.lstat(f.main), { code: 'ENOENT' });
  await checkBackup(f);
});

test('an unreadable rollback target retains the original failure and backup', async t => {
  const f = await fixture(t), problem = failCompanion(t, f);
  const lstat = fs.lstat;
  t.mock.method(fs, 'lstat', async (selected, ...options) => {
    if (problem.failed() && selected === f.main) throw Object.assign(new Error('target metadata is locked'), { code: 'EACCES' });
    return lstat(selected, ...options);
  });
  await assert.rejects(f.store.replace(f.entryId, 'DATA', f.replacement), error => error === problem.failure);
  assert.deepEqual(await fs.readFile(f.main), NEW_IMAGE);
  await checkBackup(f);
});

test('failed backup restoration cannot hide the original companion error', async t => {
  const f = await fixture(t), problem = failCompanion(t, f, { failRollback: true });
  await assert.rejects(f.store.replace(f.entryId, 'DATA', f.replacement), error => error === problem.failure);
  assert.deepEqual(await fs.readFile(f.main), NEW_IMAGE);
  await checkBackup(f);
  assert.ok(f.warnings.some(message => /backup restoration failed/.test(message)));
  assert.deepEqual((await fs.readdir(f.game)).sort(), ['DATA', 'DATA.bin']);
});

test('warning failures cannot hide a replacement conflict or its original error', async t => {
  const f = await fixture(t, async () => { throw new Error('warning receiver closed'); });
  t.mock.method(console, 'warn', () => { throw new Error('log receiver closed'); });
  const problem = failCompanion(t, f, { change: rename => rename(f.external, f.main) });
  await assert.rejects(f.store.replace(f.entryId, 'DATA', f.replacement), error => error === problem.failure);
  assert.deepEqual(await fs.readFile(f.main), EXTERNAL_IMAGE);
  await checkBackup(f, false);
});
