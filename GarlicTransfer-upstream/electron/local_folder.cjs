const fs = require('node:fs/promises');
const path = require('node:path');
const { LocalPcStore } = require('./local_pc.cjs');
const { readHeader, sealedKey, createInspectionContext, ps4Companion } = require('./save_platform.cjs');
const { saveFileName, strayNote } = require('./save_names.cjs');

const PREFIX = 'LocalFolder/';
const TITLE = /(?:^|[^a-z0-9])((?:PPSA|CUSA)\d{5})(?=$|[^a-z0-9])/i;
const TEMPORARY = /(?:\.backup(?:[-.]|$)|\.bak(?:[-.]|$)|\.(?:part|tmp|temp)(?:[-.]|$))/i;

// Function = Local Path
function pathName(name) {
  return typeof name === 'string' && name && name !== '.' && name !== '..'
    && !name.startsWith('.') && !/[\\/<>:"|?*\x00-\x1f]|[. ]$/.test(name)
    && !/^(?:aux|con|prn|nul|com[1-9]|lpt[1-9])(?:\.|$)/i.test(name) && !TEMPORARY.test(name);
}

// Function = Local Name
// The same save names as the Library (save_names.cjs), plus save ZIPs. A
// ".txt" next to the saves is checked against its neighbours (strayNote).
function saveName(name) {
  return pathName(name) && (saveFileName(name) || path.extname(name).toLowerCase() === '.zip');
}

// Function = Game ID
function gameId(relative) {
  for (const name of relative.split('/').reverse()) {
    const match = TITLE.exec(name);
    if (match) return match[1].toUpperCase();
  }
  return '';
}

class LocalFolderStore extends LocalPcStore {
  constructor({ backupRoot, inspectInputs, inspectArchives, onWarning } = {}) {
    super({ backupRoot, persistState: false, onWarning });
    this.inspectInputs = inspectInputs;
    this.inspectArchives = inspectArchives;
  }

  // Function = Local Folder
  async folder(libraryRoot, signal) {
    signal?.throwIfAborted();
    if (typeof libraryRoot !== 'string' || !libraryRoot || libraryRoot.includes('\0')) throw new Error('Choose Save storage first.');
    const library = path.resolve(libraryRoot);
    await fs.mkdir(library, { recursive: true });
    if ((await fs.lstat(library)).isSymbolicLink()) throw new Error('Linked save storage is not supported.');
    const real = await fs.realpath(library);
    let selected = real;
    for (const name of ['Saves', 'LocalFolder']) {
      signal?.throwIfAborted();
      selected = path.join(selected, name);
      await fs.mkdir(selected).catch(error => { if (error.code !== 'EEXIST') throw error; });
      const stat = await fs.lstat(selected);
      if (!stat.isDirectory() || stat.isSymbolicLink()) throw new Error('Linked or special LocalFolder paths are not supported.');
    }
    signal?.throwIfAborted();
    this.state = { root: selected, active: true };
    return selected;
  }

  // Function = Local Files
  async listing(root, warnings = [], inspection, signal) {
    const files = [];
    const visit = async (folder, relative = '', depth = 0) => {
      signal?.throwIfAborted();
      if (depth > 16) { warnings.push(`Skipped deeply nested LocalFolder: ${relative}`); return; }
      await this.checked(root, folder, true);
      const children = await this.children(folder), counts = new Map();
      signal?.throwIfAborted();
      inspection?.directory(folder, children);
      for (const entry of children) counts.set(entry.name.toLowerCase(), (counts.get(entry.name.toLowerCase()) || 0) + 1);
      for (const entry of children) {
        signal?.throwIfAborted();
        if (!pathName(entry.name) || (!entry.isDirectory() && (!saveName(entry.name) || strayNote(entry.name, children.map(child => child.name))))) continue;
        const name = relative ? `${relative}/${entry.name}` : entry.name;
        if (counts.get(entry.name.toLowerCase()) > 1) { warnings.push(`Skipped case-conflicting LocalFolder item: ${name}`); continue; }
        try {
          const selected = path.join(folder, entry.name);
          if (entry.isSymbolicLink()) throw new Error('Linked save paths are not supported.');
          if (entry.isDirectory()) await visit(selected, name, depth + 1);
          else if (entry.isFile()) {
            const value = await this.checkedInfo(root, selected);
            files.push({ source: value.path, relative: name, name: entry.name, size: value.stat.size, modifiedAt: value.stat.mtimeMs });
          }
        } catch (error) {
          signal?.throwIfAborted();
          if (error.name === 'AbortError' || error.code === 'ABORT_ERR') throw error;
          warnings.push(`Skipped ${name}: ${error.message}`);
        }
      }
    };
    await visit(root);
    return files;
  }

  // Function = Local Record
  async record(root, item, names, prepared, inspection = createInspectionContext(), signal) {
    signal?.throwIfAborted();
    if (Array.isArray(names)) names = new Map(names.map(file => [file.name.toLowerCase(), file]));
    const lower = item.name.toLowerCase();
    let orphanCompanion = false;
    if (lower.endsWith('.bin') && sealedKey(await inspection.header(item.source))) {
      const main = names.get(lower.slice(0, -4)) || names.get(`sdimg_${lower.slice(0, -4)}`);
      if (main && (await inspection.header(main.source)).bytes[0] === 1) return null;
      orphanCompanion = true;
    }
    const foundTitle = gameId(item.relative);
    const titleId = orphanCompanion && foundTitle.startsWith('PPSA') ? '' : foundTitle;
    if (prepared?.error) throw new Error(prepared.error);
    const detected = prepared || (orphanCompanion ? { platform: 'ps4' } : this.inspectInputs ? await this.inspectInputs([item.source], { inspection, signal }) : {});
    signal?.throwIfAborted();
    const platform = detected.platform || (titleId.startsWith('CUSA') ? 'ps4' : titleId ? 'ps5' : null);
    if (titleId && detected.platform && (titleId.startsWith('CUSA') ? 'ps4' : 'ps5') !== detected.platform) {
      throw new Error('The save header does not match its PPSA/CUSA Game ID.');
    }
    const file = { file: item.name, path: item.relative, size: item.size, modifiedAt: item.modifiedAt, sha256: '', archive: lower.endsWith('.zip') };
    return { id: `${PREFIX}${item.relative}`, owner: 'localfolder', name: titleId || 'Unknown game', orphanCompanion,
      title: titleId || 'Unknown game', titleId, platform, localSource: 'localfolder', storage: false,
      kind: 'save', downloaded: true, files: [file] };
  }

  // Function = Local Inventory
  async inventory(libraryRoot, { signal, inspection = createInspectionContext({ signal }) } = {}) {
    const root = await this.folder(libraryRoot, signal), warnings = [], entries = [];
    const all = await this.listing(root, warnings, inspection, signal);
    const archives = new Map(), zipped = all.filter(item => /\.zip$/i.test(item.name));
    if (zipped.length && this.inspectArchives) {
      try {
        for (const result of await inspection.archives(zipped.map(item => item.source),
          filenames => this.inspectArchives(filenames, { signal }))) archives.set(result.filename, result);
      } catch (error) {
        signal?.throwIfAborted();
        if (error.name === 'AbortError' || error.code === 'ABORT_ERR') throw error;
        for (const item of zipped) archives.set(item.source, { error: error.message });
      }
    }
    const folders = new Map();
    for (const item of all) {
      signal?.throwIfAborted();
      const parent = path.dirname(item.relative);
      if (!folders.has(parent)) folders.set(parent, new Map());
      folders.get(parent).set(item.name.toLowerCase(), item);
    }
    for (const item of all) {
      signal?.throwIfAborted();
      try {
        const entry = await this.record(root, item, folders.get(path.dirname(item.relative)), archives.get(item.source), inspection, signal);
        if (entry) entries.push(entry);
      } catch (error) {
        signal?.throwIfAborted();
        if (error.name === 'AbortError' || error.code === 'ABORT_ERR') throw error;
        warnings.push(`Skipped ${item.relative}: ${error.message}`);
      }
    }
    signal?.throwIfAborted();
    return { root, entries, users: [{ id: 'localfolder', name: 'LocalFolder' }], warnings };
  }

  // Function = Local Selection
  async selection(entryId, filename, context) {
    const root = this.state.root;
    if (!root || typeof entryId !== 'string' || !entryId.startsWith(PREFIX)) throw new Error('Choose a save from LocalFolder.');
    const relative = entryId.slice(PREFIX.length), parts = relative.split('/');
    if (!parts.length || parts.some(part => !pathName(part)) || !saveName(parts.at(-1)) || filename !== parts.at(-1)) throw new Error('The selected LocalFolder save is unavailable. Refresh the library.');
    const selected = (await this.checkedInfo(root, path.join(root, ...parts))).path;
    const parent = path.dirname(selected);
    let children = context?.children.get(parent);
    if (!children) {
      children = await this.children(parent);
      context?.children.set(parent, children);
      context?.inspection.directory(parent, children);
    }
    const matches = children.filter(entry => entry.name.toLowerCase() === filename.toLowerCase());
    if (matches.length !== 1 || matches[0].name !== filename) throw new Error('The selected LocalFolder save has conflicting names.');
    const inputs = [selected];
    const title = gameId(relative) || 'LocalFolder';
    const header = context ? await context.inspection.header(selected) : await readHeader(selected);
    const ps4 = !/\.zip$/i.test(filename) && !sealedKey(header) && (/^CUSA/i.test(title) || header.bytes[0] === 1);
    if (ps4) {
      const name = context ? await context.inspection.companion(selected) : ps4Companion(filename, children);
      inputs.push((await this.checkedInfo(root, path.join(parent, name))).path);
    }
    return { root, selected, inputs, ps4, record: { entry: { title } } };
  }

  // Function = Local Validation
  async validate(entryId) {
    const filename = typeof entryId === 'string' ? entryId.split('/').at(-1) : '';
    return this.selection(entryId, filename);
  }
}

module.exports = { LocalFolderStore };
