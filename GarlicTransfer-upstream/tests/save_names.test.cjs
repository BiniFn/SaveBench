const test = require('node:test');
const assert = require('node:assert/strict');
const { saveFileName, strayNote, saveFilesIn } = require('../electron/save_names.cjs');

test('".txt" saves are saves (GarlicTransfer 0.4.19 accepted them), text notes are not', () => {
  assert.equal(saveFileName('GameSave.txt'), true);
  assert.equal(saveFileName('sdimg_Profile.txt'), true);
  assert.equal(saveFileName('save.json'), true, 'games name saves as they like (Phasmophobia, .json...)');
  assert.equal(saveFileName('desktop.ini'), false);
  assert.equal(saveFileName('old.bak'), false);
  assert.deepEqual(saveFilesIn(['GameSave.txt', 'GameSave.txt.bin', 'notes.txt', 'sdimg_Profile.txt', 'readme.md', 'SAVEDATA00']),
    ['GameSave.txt', 'GameSave.txt.bin', 'sdimg_Profile.txt', 'SAVEDATA00']);
  assert.equal(strayNote('NOTES.TXT', ['notes.txt.BIN']), false, 'case does not matter');
});

test('the Library and the PS5 manifest read the same save names', async () => {
  const { execFileSync } = require('node:child_process');
  const path = require('node:path');
  const names = ['GameSave.txt', 'sdimg_Profile.txt', 'SLOT.1', 'save 1.sav', 'notes.md', 'x.verylongsuffix', 'DATA.part', 'save.json',
    'options.ini', 'desktop.ini', 'Thumbs.db', 'manifest.json', 'METADATA.DB', 'metadata.db-wal', 'bad?name', 'trailing.', 'cover.PNG', 'Phasmophobia.settings', '.hidden'];
  const python = process.platform === 'win32' ? 'python' : 'python3';
  const out = execFileSync(python, ['-c', `import json,sys; from poc.dt_console_manifest import ready_file_name; print(json.dumps([ready_file_name(n) for n in json.loads(sys.argv[1])]))`, JSON.stringify(names)],
    { cwd: path.join(__dirname, '..'), encoding: 'utf8' });
  assert.deepEqual(JSON.parse(out), names.map(saveFileName));
});
