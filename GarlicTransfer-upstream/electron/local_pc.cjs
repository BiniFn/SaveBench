const fs = require('node:fs');
const fsp = require('node:fs/promises');
const path = require('node:path');
const { randomUUID, createHash } = require('node:crypto');
const { companionNames, ps4Companion } = require('./save_platform.cjs');

const TITLE = /^(?:PPSA|CUSA)[0-9]{5}$/i;
const ACCOUNT = /^[0-9a-f]{16}$/i;
// Save names follow electron/save_names.cjs (same rule as poc/dt_console_manifest.py).
const { saveFileName, strayNote } = require('./save_names.cjs');
const HARD_LINK_UNSUPPORTED = ['ENOTSUP', 'EOPNOTSUPP', 'EPERM', 'EXDEV', 'ENOSYS', 'EISDIR'];
const CLEANUP_RETRY = new Set(['EBUSY', 'EMFILE', 'ENFILE', 'ENOTEMPTY', 'EPERM', 'EACCES']);

// Function = Local File Name
const saveName = saveFileName;

// Function = Local Path Check
function inside(root, selected) {
  const relative = path.relative(root, selected);
  return relative !== '..' && !relative.startsWith(`..${path.sep}`) && !path.isAbsolute(relative);
}

// Function = Folder Choice
function folderChoiceError(reason, message, details = {}) {
  return Object.assign(new Error(message), { folderChoice: { needsLocalFolder: true, reason, ...details } });
}

// Function = File Snapshot
function sameFile(current, expected, changeTime = true) {
  return current?.isFile() && current.dev === expected.dev && current.ino === expected.ino
    && current.mode === expected.mode && current.size === expected.size && current.mtimeNs === expected.mtimeNs
    && (!changeTime || current.ctimeNs === expected.ctimeNs);
}

// Function = File Digest
async function fileDigest(file) {
  const hash = createHash('sha256');
  for await (const chunk of fs.createReadStream(file)) hash.update(chunk);
  return hash.digest('hex');
}

// Function = Same Content
// After a rename, FAT32 and exFAT drives (an external
// D:\ drive, a USB stick) give the file a new index, so dev/ino can no longer
// tell "our file" from "another file". Size and SHA-256 can: the replacement
// and its rollback compare those instead.
async function sameContent(file, expected) {
  const stat = await fsp.lstat(file).catch(error => {
    if (error.code === 'ENOENT') return null;
    throw error;
  });
  if (!stat?.isFile() || stat.isSymbolicLink() || stat.size !== expected.size) return false;
  return await fileDigest(file) === expected.digest;
}

// Function = Content Identity
async function contentIdentity(file) {
  const stat = await fsp.lstat(file);
  return { size: stat.size, digest: await fileDigest(file) };
}

// Function = Local File Copy
async function copySynced(source, destination, exclusive = false, trackIdentity = false) {
  await fsp.copyFile(source, destination, exclusive ? fs.constants.COPYFILE_EXCL : 0);
  let handle;
  try {
    handle = await fsp.open(destination, 'r+');
    await handle.sync();
    const identity = trackIdentity ? await handle.stat({ bigint: true }) : undefined;
    await handle.close();
    handle = null;
    return identity;
  } catch (error) {
    if (handle) await handle.close().catch(() => {});
    if (exclusive) await fsp.rm(destination, { force: true }).catch(() => {});
    throw error;
  }
}

class LocalPcStore {
  constructor({ stateFile, backupRoot, persistState = true, canonicalAccountsOnly = false, onWarning }) {
    this.persistState = persistState;
    this.canonicalAccountsOnly = canonicalAccountsOnly;
    this.stateFile = stateFile ? path.resolve(stateFile) : null;
    this.backupRoot = path.resolve(backupRoot);
    this.state = { root: '', active: false };
    this.stateWarning = '';
    this.pending = Promise.resolve();
    this.onWarning = typeof onWarning === 'function' ? onWarning : null;
    this.ready = this.loadState();
  }

  // Function = Local Settings
  async loadState() {
    if (!this.persistState) return;
    try {
      const value = JSON.parse(await fsp.readFile(this.stateFile, 'utf8'));
      if (typeof value.root !== 'string' || (value.root && !path.isAbsolute(value.root))) throw new Error('invalid folder');
      this.state = { root: value.root, active: value.active === true };
    } catch (error) {
      if (error.code !== 'ENOENT') this.stateWarning = 'The saved Local PC folder could not be read. Choose it again.';
    }
  }

  // Function = Local Settings Save
  async saveState() {
    if (!this.persistState) return;
    await fsp.mkdir(path.dirname(this.stateFile), { recursive: true, mode: 0o700 });
    const temporary = `${this.stateFile}.${randomUUID()}.tmp`;
    try {
      await fsp.writeFile(temporary, JSON.stringify(this.state) + '\n', { mode: 0o600, flag: 'wx' });
      await fsp.rename(temporary, this.stateFile);
    } finally { await fsp.rm(temporary, { force: true }); }
  }

  // Function = Local Operation
  serial(action) {
    const result = this.pending.then(async () => { await this.ready; return action(); });
    this.pending = result.catch(() => {});
    return result;
  }

  // Function = Local Folder
  async setRoot(folder, { inventory = true } = {}) {
    return this.serial(async () => {
      const root = await fsp.realpath(path.resolve(folder));
      if (!(await fsp.stat(root)).isDirectory()) throw new Error('Choose a folder containing PS5 saves.');
      const previous = this.state;
      this.state = { root, active: true };
      try { await this.saveState(); }
      catch (error) { this.state = previous; throw error; }
      this.stateWarning = '';
      return inventory ? (await this.scan()).result : this.status();
    });
  }

  // Function = Local Selection
  async setActive(active) {
    return this.serial(async () => {
      const previous = this.state.active;
      this.state.active = active === true;
      try { await this.saveState(); }
      catch (error) { this.state.active = previous; throw error; }
      return this.state.active;
    });
  }

  // Function = Local State
  async status() {
    await this.ready;
    return { root: this.state.root, active: this.state.active,
      warnings: this.stateWarning ? [this.stateWarning] : [] };
  }

  // Function = Local Children
  async children(folder) {
    return (await fsp.readdir(folder, { withFileTypes: true })).sort((a, b) => a.name.localeCompare(b.name));
  }

  // Function = Local Path Info
  async checkedInfo(root, selected, directory = false, allowEmpty = false) {
    if (!inside(root, selected)) throw new Error('The selected save is outside the Local PC folder.');
    let current = selected;
    let selectedStat;
    while (inside(root, current)) {
      const stat = await fsp.lstat(current);
      if (stat.isSymbolicLink()) throw new Error('Linked save paths are not supported.');
      if (current === selected) {
        selectedStat = stat;
        if (directory ? !stat.isDirectory() : !stat.isFile() || (!allowEmpty && !stat.size)) {
          throw new Error(directory ? 'The save folder is unavailable.' : 'The save file is missing or empty.');
        }
      }
      if (current === root) break;
      current = path.dirname(current);
    }
    const real = await fsp.realpath(selected);
    if (!inside(root, real)) throw new Error('The selected save leaves the Local PC folder.');
    return { path: real, stat: selectedStat };
  }

  // Function = Local Path
  async checked(root, selected, directory = false) {
    return (await this.checkedInfo(root, selected, directory)).path;
  }

  // Function = Local Layout
  async layout(selectedRoot) {
    await this.ready;
    const root = selectedRoot === undefined ? this.state.root : selectedRoot;
    if (!root || (await fsp.realpath(root)) !== root || !(await fsp.lstat(root)).isDirectory()) {
      throw folderChoiceError('unavailable', 'The Local PC folder is unavailable. Choose it again.');
    }
    if (this.canonicalAccountsOnly) return { root, base: root, children: await this.children(root), single: false, userRoot: false };
    let base = root;
    let children = [];
    if (!TITLE.test(path.basename(root))) {
      children = await this.children(root);
      const candidates = children.filter(entry => entry.name.toLowerCase() === 'saves');
      if (candidates.length === 1 && candidates[0].isDirectory()) {
        base = await this.checked(root, path.join(root, candidates[0].name), true);
        children = await this.children(base);
      }
    }
    const single = TITLE.test(path.basename(base));
    const userRoot = !single && path.basename(path.dirname(base)).toLowerCase() === 'saves'
      && path.basename(base).toLowerCase() !== 'saves';
    return { root, base, children, single, userRoot };
  }

  // Function = Local Title
  title(folder, owner) {
    return { folder, owner: owner.toLowerCase(), title: path.basename(folder).toUpperCase() };
  }

  // Function = Local Title Files
  async readTitle(root, candidate, warnings) {
    const folder = await this.checked(root, candidate.folder, true);
    const all = [];
    const paths = new Map();
    let ignored = 0;
    const children = await this.children(folder);
    const siblings = children.map(entry => entry.name);
    for (const entry of children) {
      const file = path.join(folder, entry.name);
      if (!entry.isFile() || !saveName(entry.name) || strayNote(entry.name, siblings)) { ignored++; continue; }
      const selected = await this.checkedInfo(root, file, false, true);
      if (!selected.stat.size) { ignored++; continue; }
      paths.set(entry.name, selected.path);
      all.push({ file: entry.name, path: path.relative(root, selected.path).split(path.sep).join('/'),
        size: selected.stat.size, modifiedAt: selected.stat.mtimeMs, sha256: '' });
    }
    const counts = new Map();
    for (const file of all) counts.set(file.file.toLowerCase(), (counts.get(file.file.toLowerCase()) || 0) + 1);
    const conflicts = new Set([...counts].filter(([, count]) => count > 1).map(([name]) => name));
    const unique = all.filter(file => !conflicts.has(file.file.toLowerCase()));
    if (unique.length !== all.length) warnings.push(`Skipped case-conflicting save names in ${path.relative(root, folder) || candidate.title}.`);
    const names = new Set(unique.map(file => file.file.toLowerCase()));
    const files = unique.filter(file => {
      const lower = file.file.toLowerCase();
      if (!/^CUSA/i.test(candidate.title) || !lower.endsWith('.bin')) return true;
      const stem = lower.slice(0, -4);
      return !names.has(stem) && !names.has(`sdimg_${stem}`);
    });
    if (ignored) warnings.push(`Skipped ${ignored} unsupported file(s) or subfolder(s) in ${path.relative(root, folder) || candidate.title}.`);
    if (!files.length) return null;
    const id = path.relative(root, folder).split(path.sep).join('/') || candidate.title;
    const entry = { id, title: candidate.title, owner: candidate.owner, localSource: 'pc', files };
    return { entry, folder, files: unique, paths, conflicts };
  }

  // Function = Local Scan
  async scan() {
    const result = { ...await this.status(), entries: [], users: [] };
    if (!result.root) return { result };
    try {
      const { root, base, children, single, userRoot } = await this.layout(result.root);
      const warnings = result.warnings;
      const titles = [];
      if (single) {
        const parent = path.dirname(base);
        titles.push(this.title(base, path.basename(path.dirname(parent)).toLowerCase() === 'saves' ? path.basename(parent) : 'unassigned'));
      } else {
        for (const entry of children) {
          const selected = path.join(base, entry.name);
          if (entry.isSymbolicLink()) { warnings.push(`Skipped linked folder or file: ${entry.name}`); continue; }
          if (!entry.isDirectory()) continue;
          if (this.canonicalAccountsOnly && (!ACCOUNT.test(entry.name) || /^0+$/.test(entry.name))) continue;
          if (TITLE.test(entry.name)) { titles.push(this.title(selected, userRoot ? path.basename(base) : 'unassigned')); continue; }
          if (userRoot || entry.name.startsWith('.') || /[\\/:\x00-\x1f]/.test(entry.name)) continue;
          let nested;
          try { nested = await this.children(selected); }
          catch (error) { warnings.push(`Skipped ${entry.name}: ${error.message}`); continue; }
          for (const title of nested) {
            if (title.isSymbolicLink()) { warnings.push(`Skipped linked path: ${entry.name}/${title.name}`); continue; }
            if (title.isDirectory() && TITLE.test(title.name)) titles.push(this.title(path.join(selected, title.name), entry.name));
          }
        }
      }
      for (const candidate of titles) {
        try {
          const record = await this.readTitle(root, candidate, warnings);
          if (!record) continue;
          result.entries.push(record.entry);
        } catch (error) { warnings.push(`Skipped ${candidate.title}: ${error.message}`); }
      }
      const owners = [...new Set(result.entries.map(entry => entry.owner))].sort();
      result.users = owners.map(id => ({ id, name: id === 'unassigned' ? 'Unassigned' : id }));
      result.entries.sort((a, b) => a.owner.localeCompare(b.owner) || a.title.localeCompare(b.title) || a.id.localeCompare(b.id));
    } catch (error) { result.warnings.push(`The Local PC folder is unavailable: ${error.message}`); }
    return { result };
  }

  // Function = Local Inventory
  async inventory() { return (await this.scan()).result; }

  // Function = Local Title Selection
  async selectedTitle(entryId) {
    const unavailable = () => new Error('The selected Local PC save is no longer available. Refresh the folder.');
    const id = String(entryId);
    const { root, base, children, single, userRoot } = await this.layout();
    let candidate;
    if (single) {
      if (id !== path.basename(base).toUpperCase()) throw unavailable();
      const parent = path.dirname(base);
      candidate = this.title(base, path.basename(path.dirname(parent)).toLowerCase() === 'saves' ? path.basename(parent) : 'unassigned');
    } else {
      const parts = id.split('/');
      if (parts.some(part => !part || part === '.' || part === '..' || /[\\/:\x00-\x1f]/.test(part))) throw unavailable();
      const selected = path.resolve(root, ...parts);
      if (!inside(base, selected)) throw unavailable();
      const relative = path.relative(base, selected).split(path.sep);
      if (this.canonicalAccountsOnly && (relative.length !== 2 || !ACCOUNT.test(relative[0]) || /^0+$/.test(relative[0]))) throw unavailable();
      if (relative.length !== 1 && (relative.length !== 2 || userRoot)) throw unavailable();
      const first = children.find(entry => entry.name === relative[0]);
      if (!first || !first.isDirectory() || first.isSymbolicLink()) throw unavailable();
      if (relative.length === 1) {
        if (!TITLE.test(first.name)) throw unavailable();
        candidate = this.title(path.join(base, first.name), userRoot ? path.basename(base) : 'unassigned');
      } else {
        if (TITLE.test(first.name) || first.name.startsWith('.') || /[\\/:\x00-\x1f]/.test(first.name)) throw unavailable();
        const owner = await this.checked(root, path.join(base, first.name), true);
        const title = (await this.children(owner)).find(entry => entry.name === relative[1]);
        if (!title || !title.isDirectory() || title.isSymbolicLink() || !TITLE.test(title.name)) throw unavailable();
        candidate = this.title(path.join(owner, title.name), first.name);
      }
    }
    const record = await this.readTitle(root, candidate, []);
    if (!record || record.entry.id !== id) throw unavailable();
    return { root, record };
  }

  // Function = Local Save
  async selection(entryId, filename, context) {
    const key = String(entryId);
    let title = context?.titles.get(key);
    if (!title) {
      title = await this.selectedTitle(entryId);
      context?.titles.set(key, title);
    }
    const { root, record } = title;
    const item = record.entry.files.find(file => file.file === filename);
    if (!item || !saveName(filename)) throw new Error('Choose a save file listed in the Local PC folder.');
    if (companionNames(filename).some(name => record.conflicts.has(name))) throw new Error('The selected save has ambiguous sidecar names.');
    const selected = record.paths.get(filename);
    const inputs = [selected];
    let ps4 = false;
    if (/^CUSA/i.test(record.entry.title)) {
      let siblings = context?.children.get(record.folder);
      if (!siblings) {
        siblings = await this.children(record.folder);
        context?.children.set(record.folder, siblings);
        context?.inspection.directory(record.folder, siblings);
      }
      const keys = companionNames(filename);
      ps4 = !/\.bin$/i.test(filename) || siblings.some(entry => !entry.isDirectory() && keys.includes(entry.name.toLowerCase()));
      if (ps4) {
        const name = context ? await context.inspection.companion(selected) : ps4Companion(filename, siblings);
        inputs.push(await this.checked(root, path.join(record.folder, name)));
      }
    }
    return { root, record, selected, inputs, ps4 };
  }

  // Function = Local File
  async file(entryId, filename) { return (await this.selection(entryId, filename)).selected; }

  // Function = Local Inputs
  async inputs(entryId, filename) { return (await this.selection(entryId, filename)).inputs; }

  // Function = Local Backup
  async backupFiles(selection) {
    await fsp.mkdir(this.backupRoot, { recursive: true, mode: 0o700 });
    const directory = await fsp.mkdtemp(path.join(this.backupRoot, `${selection.record.entry.title}-${Date.now()}-`));
    try {
      for (const selected of selection.inputs) await copySynced(selected, path.join(directory, path.basename(selected)), true);
    } catch (error) { await fsp.rm(directory, { recursive: true, force: true }); throw error; }
    return path.join(directory, path.basename(selection.selected));
  }

  // Function = Save Backup
  async backup(entryId, filename) { return this.serial(async () => this.backupFiles(await this.selection(entryId, filename))); }

  // Function = Local Export
  async export(entryId, filename, destinationDir) {
    return this.serial(async () => {
      const selection = await this.selection(entryId, filename);
      const destination = await fsp.realpath(path.resolve(destinationDir));
      if (!(await fsp.stat(destination)).isDirectory()) throw new Error('Choose an export folder.');
      const targets = selection.inputs.map(file => path.join(destination, path.basename(file)));
      for (const file of targets) {
        try { await fsp.lstat(file); throw new Error(`The export file already exists: ${path.basename(file)}`); }
        catch (error) { if (error.code !== 'ENOENT') throw error; }
      }
      const created = [];
      try {
        for (let index = 0; index < targets.length; index++) {
          await copySynced(selection.inputs[index], targets[index], true); created.push(targets[index]);
        }
      } catch (error) { for (const file of created) await fsp.rm(file, { force: true }); throw error; }
      return { destination: targets[0], files: targets };
    });
  }

  // Function = Import Layout
  async importLayout(expectedRoot, files) {
    if (!expectedRoot || this.state.root !== expectedRoot) throw new Error('The Local PC folder changed. Choose the destination again.');
    if (!Array.isArray(files) || !files.length) throw new Error('There are no encrypted saves to import.');
    let layout;
    try { layout = await this.layout(expectedRoot); }
    catch (error) {
      if (!['ENOENT', 'ENOTDIR', 'EACCES', 'EPERM'].includes(error.code)) throw error;
      throw folderChoiceError('unavailable', 'The Local PC folder is unavailable. Choose it again.');
    }
    const { root, base, children, single, userRoot } = layout;
    const selectedOwner = path.basename(single ? path.dirname(base) : base);
    const fixedOwner = ACCOUNT.test(selectedOwner) && (single || base === root);
    const mixed = new Set(files.map(file => String(file.accountId).toLowerCase())).size > 1;
    if (mixed && (single || userRoot || fixedOwner)) {
      throw folderChoiceError('multiple-accounts', 'Choose the parent Local PC saves folder to import multiple accounts.');
    }
    for (const { titleId, accountId, filename, companion } of files) {
      if (typeof accountId !== 'string' || !ACCOUNT.test(accountId) || typeof titleId !== 'string' || !TITLE.test(titleId) || !saveName(filename)
          || /[<>"|?*]|[. ]$/.test(filename) || /^(?:aux|con|prn|nul|com[1-9]|lpt[1-9])(?:\.|$)/i.test(filename)) {
        throw new Error('Invalid encrypted save name, title or account ID.');
      }
      if (companion !== undefined) {
        const expected = [`${filename}.bin`, `${filename.replace(/^sdimg_/i, '')}.bin`].map(name => name.toLowerCase());
        if (!titleId.toUpperCase().startsWith('CUSA') || !companion || typeof companion !== 'object'
            || typeof companion.source !== 'string' || !companion.source || !saveName(companion.filename)
            || !expected.includes(companion.filename.toLowerCase())) {
          throw new Error('Choose the PS4 save with its matching .bin companion.');
        }
      }
      if (fixedOwner && selectedOwner.toLowerCase() !== accountId.toLowerCase()) {
        throw folderChoiceError('account', 'Choose the Local PC folder for the target account or its parent Saves folder.', { targetAccountId: accountId });
      }
      if (single && path.basename(base).toUpperCase() !== titleId.toUpperCase()) {
        throw folderChoiceError('game', 'Choose the Local PC saves folder for the target game or a parent folder.', { targetTitleId: titleId });
      }
    }
    const flat = children.some(entry => entry.isDirectory() && TITLE.test(entry.name))
      && !children.some(entry => ACCOUNT.test(entry.name));
    return { root, base, children, single, groupByAccount: !userRoot && !fixedOwner && (!flat || mixed) };
  }

  // Function = Plan Import
  async planImport(expectedRoot, files, { replace = false } = {}) {
    const { root, base, children, single, groupByAccount } = await this.importLayout(expectedRoot, files);
    const listings = new Map([[base, single ? await this.children(base) : children]]);
    const missing = new Set(), destinations = new Map(), plans = [];
    const directory = async (parent, name) => {
      const entries = listings.get(parent);
      const matches = entries.filter(entry => entry.name.toLowerCase() === name.toLowerCase());
      if (matches.length > 1) throw new Error(`Case-conflicting Local PC folder: ${name}`);
      const folder = path.join(parent, matches[0]?.name ?? name);
      if (!listings.has(folder)) {
        if (matches.length) {
          await this.checked(root, folder, true);
          listings.set(folder, await this.children(folder));
        } else {
          missing.add(folder);
          listings.set(folder, []);
        }
      }
      return folder;
    };
    for (const file of files) {
      let folder = base;
      if (!single) {
        if (groupByAccount) folder = await directory(base, file.accountId.toLowerCase());
        folder = await directory(folder, file.titleId.toUpperCase());
      }
      if (!destinations.has(folder)) {
        destinations.set(folder, new Set(listings.get(folder).map(entry => entry.name.toLowerCase())));
      }
      const names = destinations.get(folder), name = file.filename.toLowerCase();
      const listed = filename => (listings.get(folder) || []).find(entry => entry.name.toLowerCase() === filename.toLowerCase());
      const target = path.join(folder, listed(file.filename)?.name ?? file.filename);
      const companions = [`${name}.bin`, `${name.replace(/^sdimg_/i, '')}.bin`];
      const companionName = file.companion?.filename.toLowerCase();
      const companionTarget = file.companion && path.join(folder, listed(file.companion.filename)?.name ?? file.companion.filename);
      const exists = names.has(name);
      const companionExists = Boolean(companionName && names.has(companionName));
      const exactPair = exists && (!file.companion || companionExists);
      if (exists || companionExists || (/^CUSA/i.test(file.titleId) && (companions.some(companion => names.has(companion))
          || (name.endsWith('.bin') && (names.has(name.slice(0, -4)) || names.has(`sdimg_${name.slice(0, -4)}`)))))) {
        const planned = plans.some(plan => plan.target.toLowerCase() === target.toLowerCase());
        const identical = exactPair && !planned && typeof file.source === 'string' && await sameContent(target, await contentIdentity(file.source))
          && (!file.companion || (typeof file.companion.source === 'string' && await sameContent(companionTarget, await contentIdentity(file.companion.source))));
        if (identical) {
          plans.push({ folder, target, identical: true });
          if (file.companion) plans.push({ folder, target: companionTarget, identical: true });
          continue;
        }
        if (!replace || !exactPair || planned) {
          throw Object.assign(new Error(`An encrypted save with this name already exists: ${target}`),
            { code: 'GARLIC_SAVE_EXISTS', existing: target });
        }
      }
      names.add(name);
      plans.push({ source: file.source, folder, target, replace: exists, titleId: file.titleId });
      if (file.companion) {
        names.add(companionName);
        plans.push({ source: file.companion.source, folder, target: companionTarget, replace: companionExists, titleId: file.titleId });
      }
    }
    return { root, missing, plans };
  }

  // Function = Check Import Folder
  checkImportFolder(expectedRoot, files) {
    return this.serial(async () => {
      try { await this.planImport(expectedRoot, files); }
      catch (error) {
        if (error.folderChoice) return error.folderChoice;
        throw error;
      }
      return null;
    });
  }

  // Function = Import Encrypted Saves
  // Resolves the paths of the imported saves (an identical save already in
  // place counts as imported). options.replace replaces saves with the same
  // name; the replaced files are kept in the backup folder.
  async importEncrypted(expectedRoot, files, signal, options = {}) {
    return this.serial(async () => {
      signal?.throwIfAborted();
      const { root, missing, plans } = await this.planImport(expectedRoot, files, options);
      const copies = plans.filter(plan => !plan.identical);
      const temporary = await fsp.mkdtemp(path.join(root, '.garlic-import-'));
      const created = [], committed = [], replaced = [];
      let backupFolder = null;
      try {
        for (const folder of missing) {
          signal?.throwIfAborted();
          await this.checked(root, path.dirname(folder), true);
          try {
            await fsp.mkdir(folder, { mode: 0o700 });
            created.push(folder);
          } catch (error) { if (error.code !== 'EEXIST') throw error; }
          await this.checked(root, folder, true);
        }
        for (const [index, plan] of copies.entries()) {
          signal?.throwIfAborted();
          const stat = await fsp.lstat(plan.source);
          if (!stat.isFile() || stat.isSymbolicLink() || !stat.size) throw new Error('The encrypted save is missing, linked or empty.');
          plan.staged = path.join(temporary, String(index));
          await copySynced(plan.source, plan.staged, true);
          plan.identity = await contentIdentity(plan.staged);
        }
        for (const plan of copies) {
          signal?.throwIfAborted();
          const { folder, target, staged } = plan;
          await this.checked(root, folder, true);
          if (plan.replace) {
            if (!backupFolder) {
              await fsp.mkdir(this.backupRoot, { recursive: true, mode: 0o700 });
              backupFolder = await fsp.mkdtemp(path.join(this.backupRoot, `${String(plan.titleId || 'save').toUpperCase()}-${Date.now()}-`));
            }
            const kept = path.join(backupFolder, path.basename(target));
            await copySynced(target, kept, true);
            await fsp.unlink(target);
            replaced.push({ target, kept });
          }
          try { await fsp.link(staged, target); }
          catch (error) {
            // FAT32/exFAT volumes have no hard links: Windows answers
            // ERROR_INVALID_FUNCTION, which Node reports as EISDIR. Those and
            // mounted folders take an exclusive copy (it still never overwrites).
            if (!HARD_LINK_UNSUPPORTED.includes(error.code)) throw error;
            await copySynced(staged, target, true);
          }
          committed.push({ target, identity: plan.identity });
        }
        signal?.throwIfAborted();
        if (backupFolder) await this.reportWarning(`Replaced ${replaced.length} file(s). The previous files are kept in ${backupFolder}.`);
        return plans.map(plan => plan.target);
      } catch (error) {
        for (const { target, identity } of committed.reverse()) {
          await this.checked(root, path.dirname(target), true);
          if (await sameContent(target, identity)) await fsp.unlink(target);
        }
        for (const { target, kept } of replaced.reverse()) {
          await fsp.lstat(target).then(() => null, failure => {
            if (failure.code !== 'ENOENT') throw failure;
            return copySynced(kept, target, true);
          }).catch(failure => this.reportWarning(`Could not restore ${target}: ${failure.message} Backup retained at ${backupFolder}.`));
        }
        for (const folder of created.reverse()) {
          await this.checked(root, path.dirname(folder), true);
          await fsp.rmdir(folder).catch(failure => {
            if (!['ENOENT', 'ENOTEMPTY', 'EEXIST'].includes(failure.code)) throw failure;
          });
        }
        throw error;
      } finally {
        await this.cleanupTemporary(temporary);
      }
    });
  }

  // Function = Storage Warning
  async reportWarning(message) {
    if (this.onWarning) {
      try { await this.onWarning(message); return; } catch {}
    }
    try { console.warn(message); } catch {}
  }

  // Function = Temporary Cleanup
  async cleanupTemporary(temporary, directory = true) {
    for (let attempt = 0; attempt < 4; attempt++) {
      try {
        await fsp.rm(temporary, { recursive: directory, force: true });
        return;
      } catch (error) {
        if (error.code === 'ENOENT') return;
        if (attempt < 3 && CLEANUP_RETRY.has(error.code)) {
          await new Promise(resolve => setTimeout(resolve, 25 * (attempt + 1)));
          continue;
        }
        await this.reportWarning(`Could not remove temporary save ${directory ? 'folder' : 'file'} ${temporary}: ${error.message}`);
        return;
      }
    }
  }

  // Function = Replacement Rollback
  async rollbackReplacement(selection, targets, backup, committed) {
    for (const { index, identity, changeTime } of committed.reverse()) {
      const target = targets[index];
      let rollback;
      try {
        await this.checked(selection.root, path.dirname(target), true);
        let current = await fsp.lstat(target, { bigint: true }).catch(error => {
          if (error.code !== 'ENOENT') throw error;
          return null;
        });
        if (!sameFile(current, identity, changeTime)) throw new Error('The save path changed after replacement.');
        if (index >= selection.inputs.length) { await fsp.unlink(target); continue; }
        rollback = path.join(path.dirname(target), `.garlic-pc-${randomUUID()}.tmp`);
        await copySynced(path.join(path.dirname(backup), path.basename(target)), rollback, true);
        await this.checked(selection.root, path.dirname(target), true);
        current = await fsp.lstat(target, { bigint: true });
        if (!sameFile(current, identity, changeTime)) throw new Error('The save path changed during rollback.');
        await fsp.rename(rollback, target);
      } catch (error) {
        await this.reportWarning(`Could not restore ${target}: ${error.message} Backup retained at ${path.dirname(backup)}.`);
      } finally {
        if (rollback) await this.cleanupTemporary(rollback, false);
      }
    }
  }

  // Function = Local Replacement
  async replace(entryId, filename, source) {
    return this.serial(async () => {
      const selection = await this.selection(entryId, filename);
      const sourcePath = path.resolve(source);
      const sourceStat = await fsp.lstat(sourcePath);
      if (!sourceStat.isFile() || sourceStat.isSymbolicLink() || !sourceStat.size) throw new Error('Choose a nonempty encrypted replacement file.');
      if (await fsp.realpath(sourcePath) === selection.selected) throw new Error('The replacement is the same as the selected save.');
      const siblings = await fsp.readdir(path.dirname(sourcePath), { withFileTypes: true });
      const sourceName = path.basename(sourcePath);
      const sourceFiles = [sourcePath];
      if (selection.ps4 ?? (/^CUSA/i.test(selection.record.entry.title) || selection.inputs.length === 2)) {
        const companion = path.join(path.dirname(sourcePath), ps4Companion(sourceName, siblings));
        const stat = await fsp.lstat(companion);
        if (!stat.isFile() || stat.isSymbolicLink() || !stat.size) throw new Error('The replacement sidecar is missing or empty.');
        sourceFiles.push(companion);
      }
      if (selection.inputs.length === 2 && sourceFiles.length !== 2) throw new Error('Choose the replacement with its matching .bin sidecar.');
      const targets = [...selection.inputs];
      if (sourceFiles.length === 2 && targets.length === 1) targets.push(path.join(path.dirname(selection.selected),
        `${path.basename(selection.selected).replace(/^sdimg_/i, '')}.bin`));
      const backup = await this.backupFiles(selection);
      const temporary = targets.map(file => path.join(path.dirname(file), `.garlic-pc-${randomUUID()}.tmp`));
      const committed = [];
      try {
        const identities = [];
        for (let index = 0; index < targets.length; index++) identities.push(await copySynced(sourceFiles[index], temporary[index], true, true));
        for (let index = 0; index < targets.length; index++) {
          await this.checked(selection.root, path.dirname(targets[index]), true);
          const targetStat = await fsp.lstat(targets[index]).catch(error => { if (error.code === 'ENOENT') return null; throw error; });
          if (targetStat?.isSymbolicLink() || (targetStat && !targetStat.isFile())) throw new Error('The selected save path changed. Refresh the folder.');
          if (index >= selection.inputs.length && targetStat) throw new Error('A sidecar appeared while replacing the save. Refresh the folder.');
          await fsp.rename(temporary[index], targets[index]);
          const installed = { index, identity: identities[index], changeTime: false };
          committed.push(installed);
          const current = await fsp.lstat(targets[index], { bigint: true });
          if (!sameFile(current, installed.identity, false)) throw new Error('The selected save changed while replacing. Refresh the folder.');
          installed.identity = current;
          installed.changeTime = true;
        }
      } catch (error) {
        await this.rollbackReplacement(selection, targets, backup, committed);
        throw error;
      } finally { for (const file of temporary) await this.cleanupTemporary(file, false); }
      return { destination: selection.selected, backup, files: targets };
    });
  }


}

module.exports = { LocalPcStore };
