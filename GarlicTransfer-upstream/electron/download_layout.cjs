const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');
const { FOLDERS, profileRootPath, metadataPath, otherDataPath } = require('./folder_paths.js');
const { saveFileName, strayNote } = require('./save_names.cjs');

// Function = Console Profile
function consoleManifest(directory) {
  if (typeof directory !== 'string' || !directory) return null;
  const input = path.resolve(directory);
  const manifest = path.basename(input) === 'manifest.json' ? input : path.join(input, 'manifest.json');
  if (!fs.existsSync(manifest)) return null;
  if (fs.lstatSync(manifest).isSymbolicLink()) throw new Error('Library links are not supported.');
  let document;
  try { document = JSON.parse(fs.readFileSync(manifest, 'utf8')); }
  catch (error) {
    if (path.basename(path.dirname(path.dirname(manifest))) === FOLDERS.metadata
        && /^[0-9a-fA-F]{12}$/.test(path.basename(path.dirname(manifest)))) {
      throw new Error(`Could not read console manifest: ${error.message}`);
    }
    return null;
  }
  if (document?.format !== 'garlic-console-manifest') return null;
  if (![1, 2].includes(document.version) || !/^[0-9a-fA-F]{12}$/.test(document.consoleId || '')) throw new Error('Unsupported console manifest.');
  const handle = path.dirname(manifest);
  if (path.basename(path.dirname(handle)) !== FOLDERS.metadata
      || path.basename(handle).toUpperCase() !== document.consoleId.toUpperCase()) throw new Error('Console manifest folder does not match its console ID.');
  const root = path.dirname(path.dirname(handle));
  if (!document.users || typeof document.users !== 'object' || Array.isArray(document.users)
      || !Array.isArray(document.deviceInfo)) throw new Error('Invalid console manifest.');
  safeLibraryPath(root, manifest, false);
  return { root, handle, path: manifest, document: { format: document.format, version: 2,
    consoleId: document.consoleId, deviceInfo: document.deviceInfo, users: document.users } };
}

// Function = Library File
function safeLibraryPath(root, filename, requireFile = true) {
  const relative = path.relative(root, filename);
  if (!relative || relative.startsWith(`..${path.sep}`) || relative === '..' || path.isAbsolute(relative)) throw new Error('Invalid library file path.');
  let selected = root;
  if (fs.lstatSync(selected).isSymbolicLink()) throw new Error('Library links are not supported.');
  const parts = relative.split(path.sep);
  for (let index = 0; index < parts.length; index++) {
    selected = path.join(selected, parts[index]);
    const stat = fs.lstatSync(selected);
    if (stat.isSymbolicLink() || (index < parts.length - 1 && !stat.isDirectory())) throw new Error('Library links are not supported.');
    if (index === parts.length - 1 && (requireFile || selected.endsWith('manifest.json')) && !stat.isFile()) throw new Error('The library file is missing.');
  }
  return selected;
}

// Function = Ready File Name
// Same rule as ready_file_name in poc/dt_console_manifest.py (save_names.cjs).
const readyFileName = saveFileName;

// Function = Ready Folder
function readyFolder(filename) {
  try { const stat = fs.lstatSync(filename); return stat.isDirectory() && !stat.isSymbolicLink(); }
  catch (error) { if (error.code === 'ENOENT' || error.code === 'ENOTDIR') return false; throw error; }
}

// Function = Save Companions
function readyCompanions(files) {
  const names = new Set(files.map(file => file.file.toLowerCase()));
  const images = files.filter(file => !file.file.toLowerCase().endsWith('.bin'));
  return images.length > 0 && files.every(file => {
    const name = file.file.toLowerCase();
    if (!name.endsWith('.bin')) return names.has(`${name}.bin`) || names.has(`${name.replace(/^sdimg_/, '')}.bin`);
    const stem = name.slice(0, -4);
    return names.has(stem) || names.has(`sdimg_${stem}`);
  });
}

// Function = Ready Save
function readyConsoleSave(context, entryId) {
  const saves = path.join(context.root, FOLDERS.saves);
  if (!readyFolder(saves)) return null;
  const accounts = new Map();
  for (const [userId, profile] of Object.entries(context.document.users)) {
    const accountId = profile?.accountId;
    if (!/^[0-9a-f]{8}$/.test(userId) || typeof accountId !== 'string'
        || !/^[0-9a-f]{16}$/.test(accountId) || /^0+$/.test(accountId)) continue;
    if (!accounts.has(accountId)) accounts.set(accountId, []);
    accounts.get(accountId).push(userId);
  }
  let selected = null;
  const accountFolders = fs.readdirSync(saves, { withFileTypes: true });
  for (const [accountId, users] of accounts) {
    const matching = accountFolders.filter(folder => folder.name.toLowerCase() === accountId);
    if (matching.length !== 1 || !matching[0].isDirectory() || matching[0].isSymbolicLink()) continue;
    const account = path.join(saves, matching[0].name);
    if (users.length !== 1 || !readyFolder(account)) continue;
    const titles = fs.readdirSync(account, { withFileTypes: true }), counts = new Map();
    for (const title of titles) counts.set(title.name.toLowerCase(), (counts.get(title.name.toLowerCase()) || 0) + 1);
    for (const title of titles) {
      if (!/^(?:PPSA|CUSA)[0-9]{5}$/i.test(title.name) || !title.isDirectory() || title.isSymbolicLink()
          || counts.get(title.name.toLowerCase()) !== 1) continue;
      const titleId = title.name.toUpperCase(), saveType = titleId.startsWith('PPSA') ? 'savedata_prospero' : 'savedata';
      const id = (createHash('sha256').update(`${accountId}:${titleId}:${saveType}`, 'ascii').digest().readUInt32LE(0) & 0x7fffffff) || 1;
      if (id !== Number(entryId)) continue;
      const folder = path.join(account, title.name), files = [], names = new Set();
      if (!readyFolder(folder)) continue;
      let conflict = false;
      const listed = fs.readdirSync(folder, { withFileTypes: true });
      const siblings = listed.map(file => file.name);
      for (const file of listed) {
        if (!readyFileName(file.name) || strayNote(file.name, siblings) || file.isSymbolicLink() || !file.isFile()) continue;
        const folded = file.name.toLowerCase();
        if (names.has(folded)) { conflict = true; break; }
        names.add(folded);
        const source = path.join(folder, file.name), stat = fs.lstatSync(source);
        if (stat.isSymbolicLink() || !stat.isFile() || stat.size <= 0) continue;
        files.push({ file: file.name, relativePath: `${FOLDERS.saves}/${matching[0].name}/${title.name}/${file.name}`, size: stat.size, sha256: '' });
      }
      if (conflict || !files.length || (saveType === 'savedata' && !readyCompanions(files))) continue;
      if (selected) throw new Error('Ready saves have a conflicting library ID.');
      selected = { id, userId: users[0], accountId, titleId, saveType, complete: true, files };
    }
  }
  return selected;
}

// Function = Console Save
function consoleSaveEntry(context, entryId) {
  const entry = readyConsoleSave(context, entryId);
  if (!entry || entry.complete !== true || !Array.isArray(entry.files) || !entry.files.length) throw new Error('The selected save is incomplete or missing.');
  if (!/^[0-9a-fA-F]{16}$/.test(entry.accountId || '') || !/^[0-9a-fA-F]{8}$/.test(entry.userId || '')
      || !/^(?:PPSA|CUSA)[0-9]{5}$/.test(entry.titleId || '')
      || !['savedata', 'savedata_prospero'].includes(entry.saveType)) throw new Error('Invalid console save identity.');
  const files = entry.files.map(item => {
    if (!item || typeof item.file !== 'string' || !item.file || item.file === '.' || item.file === '..' || /[\\/:\0]/.test(item.file)
        || typeof item.relativePath !== 'string' || /[\\:\0]/.test(item.relativePath)) throw new Error('Invalid console save filename.');
    const parts = item.relativePath.split('/');
    if (parts.some(part => !part || part === '.' || part === '..') || parts[0] !== FOLDERS.saves
        || parts[1]?.toLowerCase() !== entry.accountId.toLowerCase() || parts[2]?.toUpperCase() !== entry.titleId
        || parts.at(-1) !== item.file || parts.length < 4) throw new Error('Invalid console save placement.');
    const selected = safeLibraryPath(context.root, path.join(context.root, ...parts));
    if (fs.statSync(selected).size <= 0) throw new Error('The save payload is empty.');
    return { ...item, path: `/user/home/${entry.userId}/${entry.saveType}/${entry.titleId}/${parts.slice(3).join('/')}` };
  });
  if (new Set(files.map(item => item.file.toLowerCase())).size !== files.length) throw new Error('Ambiguous console save filenames.');
  return { ...entry, files };
}

// Find profile folder.
function profileRoot(directory) {
  return profileRootPath(path.resolve(directory));
}

// Find new or legacy database.
function profileMetadata(directory) {
  const manifest = consoleManifest(directory);
  if (manifest) return manifest.path;
  const root = profileRoot(directory);
  const organized = metadataPath(root, 'metadata.db');
  const legacy = path.join(root, 'metadata.db');
  return fs.existsSync(organized) || !fs.existsSync(legacy) ? organized : legacy;
}

// Resolve selected database.
function resolveMetadata(selected, output) {
  if (selected && fs.existsSync(selected)) return selected;
  if (selected && path.basename(selected) !== 'metadata.db') return selected;
  return profileMetadata(selected ? path.dirname(selected) : output);
}

// Order new and legacy manifests.
function manifestCandidates(directory, entryId) {
  const root = profileRoot(directory);
  const id = String(Number(entryId));
  return [metadataPath(root, 'manifest.json'), metadataPath(root, id, 'manifest.json'),
    path.join(root, 'manifest.json'), path.join(root, id, 'manifest.json')];
}

// Find entry with index fallback.
function readManifestEntry(directory, entryId) {
  const manifest = consoleManifest(directory);
  if (manifest) return consoleSaveEntry(manifest, entryId);
  const id = String(Number(entryId));
  const errors = [];
  for (const manifestPath of manifestCandidates(directory, entryId)) {
    if (!fs.existsSync(manifestPath)) continue;
    try {
      const document = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
      if (!document || Array.isArray(document) || typeof document !== 'object') throw new Error('manifest must be an object');
      const entry = document[id] ?? (String(document.entry_id ?? '') === id ? document : null);
      if (entry && Array.isArray(entry.files) && entry.files.length) return entry;
    } catch (error) { errors.push(error.message); }
  }
  throw new Error(`save manifest for entry ${id} contains no files${errors.length ? ` (${errors[0]})` : ''}`);
}

// Build payload folder.
function payloadDirectory(directory, entryId, sourcePath) {
  const root = profileRoot(directory);
  const match = /^\/user\/home\/([0-9a-fA-F]{8})\/(?:savedata_prospero|savedata)\/(PPSA[0-9]{5}|CUSA[0-9]{5})(?:\/|$)/.exec(sourcePath || '');
  if (!match) return otherDataPath(root, String(Number(entryId)));
  const relative = sourcePath.slice(match[0].length);
  if (relative.startsWith('/')) throw new Error('invalid save subdirectory');
  const suffix = path.posix.dirname(relative);
  const parts = suffix === '.' ? [] : suffix.split('/');
  if (parts.some((part) => part === '..' || /[\\:]/.test(part))) throw new Error('invalid save subdirectory');
  return path.join(root, FOLDERS.saves, match[1], match[2], ...parts);
}

// Find new or legacy payloads.
function payloadCandidates(directory, entryId, item) {
  const manifest = consoleManifest(directory);
  if (manifest && typeof item.relativePath === 'string') return [path.join(manifest.root, ...item.relativePath.split('/'))];
  const root = profileRoot(directory);
  return [path.join(payloadDirectory(root, entryId, item.path), item.file),
    path.join(root, String(Number(entryId)), item.file), path.join(root, item.file)];
}

// Find selected save file.
function localSaveFile(directory, entryId, filename) {
  const root = profileRoot(directory);
  if (!Number.isSafeInteger(Number(entryId)) || Number(entryId) < 0 || !filename
      || filename === '.' || filename === '..' || /[\\/:]/.test(filename)) {
    throw new Error('invalid save entry or filename');
  }
  const manifest = consoleManifest(directory);
  if (manifest) {
    const item = consoleSaveEntry(manifest, entryId).files.find(file => file.file === filename);
    if (!item) throw new Error('The selected file is not listed in the console manifest.');
    return safeLibraryPath(manifest.root, path.join(manifest.root, ...item.relativePath.split('/')));
  }
  let item;
  try {
    item = readManifestEntry(root, entryId).files.find((file) => file && file.file === filename);
  } catch (error) {
    // Keep old captures without manifests readable.
    if (manifestCandidates(root, entryId).some((candidate) => fs.existsSync(candidate))) throw error;
    item = { file: filename, path: '' };
  }
  if (!item) throw new Error('the selected file is not listed in the save manifest');
  const selected = payloadCandidates(root, entryId, item).find((candidate) => fs.existsSync(candidate) && fs.statSync(candidate).isFile());
  if (!selected) throw new Error('the downloaded save file no longer exists');
  return selected;
}

module.exports = { profileRoot, profileMetadata, resolveMetadata, localSaveFile,
  manifestCandidates, readManifestEntry, payloadDirectory, payloadCandidates, consoleManifest };
