const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { LocalPcStore } = require('../electron/local_pc.cjs');

const accountId = '0102030405060708';

for (const [title, saveType, payloads] of [
  ['PPSA12345', 'savedata_prospero', { sdimg_DATA: 'encrypted-data', sdimg_sce_sdmemory: 'encrypted-memory' }],
  ['CUSA12345', 'savedata', { sdimg_DATA: 'encrypted-ps4-data', 'DATA.bin': 'sealed-key' }],
]) {
  test(`shared ${title} inventory builds a complete upload for the receiving account`, async () => {
    const root = await fs.realpath(await fs.mkdtemp(path.join(os.tmpdir(), 'garlic-storage-transfer-')));
    try {
      const library = path.join(root, 'library'), saves = path.join(library, 'Saves');
      const game = path.join(saves, accountId, title);
      await fs.mkdir(game, { recursive: true });
      for (const [name, data] of Object.entries(payloads)) await fs.writeFile(path.join(game, name), data);
      await fs.writeFile(path.join(game, 'notes.txt'), 'do not upload this');
      const store = new LocalPcStore({ persistState: false, canonicalAccountsOnly: true,
        backupRoot: path.join(root, 'app/backups') });
      const inventory = await store.setRoot(saves);
      assert.equal(inventory.entries[0].owner, accountId);
      const entryId = inventory.entries[0].id;
      assert.equal(entryId, `${accountId}/${title}`);
      const output = path.join(root, 'transfer.db'), manifest = path.join(root, 'transfer.json'), assets = path.join(root, 'assets');
      const result = spawnSync(process.platform === 'win32' ? 'python' : 'python3', ['-c', `
import json, shutil, sqlite3, sys
from contextlib import closing
from pathlib import Path
from poc.dt_console_manifest import capture_console_manifest
from poc.dt_console_upload import create_console_metadata
from poc.dt_metadata import TEMPLATE
output, library, assets, manifest = map(Path, sys.argv[1:5])
account, entry = sys.argv[5:7]
profile = library / 'Transfer-Metadata/AABBCCDDEEFF'
database = output.with_name('receiver.db')
shutil.copyfile(TEMPLATE, database)
with closing(sqlite3.connect(database)) as db, db:
    db.execute('UPDATE user_info_tbl SET user_id=?,uuid=?,account_id=?', (int('11223344',16), account, int(account,16)))
capture_console_manifest(profile, database, {'11223344': {'0x8c0': '4a5000'}})
database.unlink()
create_console_metadata(output, '11223344', library / 'Saves', profile,
                        storage_root=library, storage_entries=[entry],
                        manifest_output=manifest, payload_output=assets)
with closing(sqlite3.connect(output)) as db:
    directory = db.execute('SELECT path, actual_size FROM dir_entry_info_tbl').fetchone()
    user = db.execute('SELECT user_id,uuid FROM user_info_tbl').fetchone()
print(json.dumps({'directory':directory,'user':user,'manifest':json.loads(manifest.read_text())}))
`, output, library, assets, manifest, accountId, entryId], { cwd: path.join(__dirname, '..'), encoding: 'utf8', timeout: 20000 });
      assert.equal(result.status, 0, result.stderr || result.stdout);
      const data = JSON.parse(result.stdout.trim().split(/\r?\n/).at(-1));
      const prefix = `/user/home/11223344/${saveType}/${title}/`;
      assert.deepEqual(data.directory, [prefix, Object.values(payloads).reduce((sum, bytes) => sum + Buffer.byteLength(bytes), 0)]);
      assert.deepEqual(data.user, [parseInt('11223344', 16), accountId]);
      const entry = Object.values(data.manifest)[0];
      assert.deepEqual(entry.files.map(file => file.file).sort(), Object.keys(payloads).sort());
      for (const file of entry.files) {
        assert.equal(file.path, prefix + file.file);
        assert.equal(Buffer.from(file.header, 'hex').readUInt32LE(0), 0x35504647);
        assert.equal(await fs.readFile(path.join(assets, 'Saves', '11223344', title, file.file), 'utf8'), payloads[file.file]);
        assert.equal(await fs.readFile(path.join(game, file.file), 'utf8'), payloads[file.file]);
      }
      assert.equal(Buffer.from(entry.final_header, 'hex')[274], 1);
      assert.deepEqual((await fs.readdir(game)).sort(), [...Object.keys(payloads), 'notes.txt'].sort());
    } finally { await fs.rm(root, { recursive: true, force: true }); }
  });
}
