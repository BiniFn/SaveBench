const fs = require('node:fs/promises');
const { constants } = require('node:fs');
const path = require('node:path');
const { execFile } = require('node:child_process');

const MAGIC = Buffer.from('pfsSKKey');

// Function = Title Platform
function titlePlatform(value) {
  return /^CUSA\d{5}$/i.test(value || '') ? 'ps4' : /^PPSA\d{5}$/i.test(value || '') ? 'ps5' : null;
}

// Function = Save Header
async function readHeader(filename, signal) {
  signal?.throwIfAborted();
  const before = await fs.lstat(filename);
  if (!before.isFile() || before.isSymbolicLink()) throw new Error(`Choose a regular save file: ${filename}`);
  const handle = await fs.open(filename, constants.O_RDONLY | (constants.O_NOFOLLOW || 0) | (constants.O_NONBLOCK || 0));
  try {
    const after = await handle.stat();
    if (!after.isFile() || after.ino !== before.ino || after.dev !== before.dev || after.size !== before.size) throw new Error('The selected save changed. Refresh and try again.');
    const bytes = Buffer.alloc(Math.min(after.size, 0x860));
    let bytesRead = 0;
    while (bytesRead < bytes.length) {
      const value = await handle.read(bytes, bytesRead, bytes.length - bytesRead, bytesRead);
      if (!value.bytesRead) break;
      bytesRead += value.bytesRead;
    }
    if ((await handle.stat()).size !== after.size) throw new Error('The selected save changed. Refresh and try again.');
    signal?.throwIfAborted();
    return { filename, size: after.size, bytes: bytes.subarray(0, bytesRead) };
  } finally { await handle.close(); }
}

// Function = Sealed Key
function sealedKey(header) {
  return header.size === 96 && header.bytes.subarray(0, 8).equals(MAGIC);
}

// Function = Companion Names
function companionNames(filename) {
  const name = path.basename(filename);
  return [...new Set([`${name}.bin`, `${name.replace(/^sdimg_/i, '')}.bin`].map(item => item.toLowerCase()))];
}

// Function = File Names
function fileNames(names) {
  const index = new Map();
  for (const value of names) {
    const entry = typeof value === 'string' ? { name: value, directory: false }
      : { name: value.name, directory: value.isDirectory() };
    const key = entry.name.toLowerCase();
    if (!index.has(key)) index.set(key, []);
    index.get(key).push(entry);
  }
  return index;
}

// Function = PS4 Companion
function ps4Companion(filename, siblings) {
  const names = siblings instanceof Map ? siblings : fileNames(siblings);
  const main = path.basename(filename).toLowerCase();
  if ((names.get(main) || []).length !== 1) throw new Error('The selected save has conflicting filenames.');
  const matches = companionNames(filename).flatMap(name => names.get(name) || []);
  if (matches.length !== 1) throw new Error(`The PS4 save needs one matching .bin companion: ${path.basename(filename)}`);
  const stem = matches[0].name.slice(0, -4).toLowerCase();
  const owners = [stem, `sdimg_${stem}`].flatMap(name => names.get(name) || []).filter(entry => !entry.directory);
  if (owners.length !== 1 || owners[0].name.toLowerCase() !== main) {
    throw new Error('PS4 save images cannot share a matching .bin companion.');
  }
  return matches[0].name;
}

// Function = Inspection Context
function createInspectionContext({ signal } = {}) {
  const headers = new Map(), directories = new Map(), archives = new Map();
  const changed = () => new Error('The selected save changed. Refresh and try again.');
  const same = (left, right) => left.dev === right.dev && left.ino === right.ino && left.size === right.size
    && left.mtimeNs === right.mtimeNs && left.ctimeNs === right.ctimeNs;
  const identity = async filename => {
    signal?.throwIfAborted();
    const value = await fs.lstat(filename, { bigint: true });
    signal?.throwIfAborted();
    if (!value.isFile() || value.isSymbolicLink()) throw new Error(`Choose a regular save file: ${filename}`);
    return value;
  };
  return {
    async header(filename) {
      const selected = path.resolve(filename);
      const before = await identity(selected), previous = headers.get(selected);
      if (previous && !same(previous.identity, before)) throw changed();
      if (!previous) headers.set(selected, { identity: before, result: (async () => {
        const value = await readHeader(selected, signal);
        if (!same(before, await identity(selected))) throw changed();
        return value;
      })() });
      return headers.get(selected).result;
    },
    async archives(filenames, inspect) {
      const selected = filenames.map(filename => path.resolve(filename)), missing = [];
      for (const filename of [...new Set(selected)]) {
        const before = await identity(filename), previous = archives.get(filename);
        if (previous && !same(previous.identity, before)) throw changed();
        if (!previous) missing.push({ filename, identity: before });
      }
      if (missing.length) {
        const result = (async () => {
          const values = await inspect(missing.map(item => item.filename));
          signal?.throwIfAborted();
          if (!Array.isArray(values) || values.length !== missing.length) throw new Error('Could not inspect the selected save ZIPs.');
          for (const [index, item] of missing.entries()) {
            if (values[index]?.filename && path.resolve(values[index].filename) !== item.filename) throw new Error('Could not inspect the selected save ZIPs.');
            if (!same(item.identity, await identity(item.filename))) throw changed();
          }
          return values;
        })();
        for (const [index, item] of missing.entries()) archives.set(item.filename, {
          identity: item.identity, result: result.then(values => values[index]),
        });
      }
      return Promise.all(selected.map(filename => archives.get(filename).result));
    },
    directory(filename, names) {
      directories.set(path.resolve(filename), Promise.resolve(fileNames(names)));
    },
    async companion(filename) {
      signal?.throwIfAborted();
      const directory = path.dirname(path.resolve(filename));
      if (!directories.has(directory)) directories.set(directory, fs.readdir(directory, { withFileTypes: true }).then(fileNames));
      return ps4Companion(filename, await directories.get(directory));
    },
  };
}

// Function = Inspect Save Inputs
async function inspectInputs(inputs, { inspectZip, python, resourceRoot, workDir, signal, inspection = createInspectionContext({ signal }) } = {}) {
  if (!inspectZip && python) inspectZip = async filename => {
    const [result] = await inspectArchives([filename], { python, resourceRoot, workDir, signal });
    if (result.error) throw new Error(result.error);
    return result;
  };
  const selected = [...new Set(inputs.map(filename => path.resolve(filename)))];
  const platforms = new Set(), headers = new Map(), keysets = [], saveNames = [];
  const header = async filename => {
    signal?.throwIfAborted();
    if (!headers.has(filename)) headers.set(filename, await inspection.header(filename));
    return headers.get(filename);
  };
  for (const filename of [...selected]) {
    const value = await header(filename);
    if (/\.zip$/i.test(filename) && inspectZip) {
      const [result] = await inspection.archives([filename], filenames => Promise.all(filenames.map(inspectZip)));
      if (result.error) throw new Error(result.error);
      if (result.platform) platforms.add(result.platform);
      if (Array.isArray(result.saveNames)) saveNames.push(...result.saveNames);
      continue;
    }
    if (sealedKey(value)) continue;
    if (value.bytes[0] === 1) {
      const directory = path.dirname(filename), name = await inspection.companion(filename);
      const companion = path.join(directory, name), key = await header(companion);
      if (!sealedKey(key)) throw new Error(`The PS4 companion must be a 96-byte pfsSKKey file: ${name}`);
      if (!selected.includes(companion)) selected.push(companion);
      keysets.push(key.bytes.readUInt16LE(8));
      platforms.add('ps4');
      saveNames.push(path.basename(filename));
    } else if (value.bytes.subarray(0x800, 0x808).equals(MAGIC)) {
      platforms.add('ps5');
      saveNames.push(path.basename(filename));
    }
  }
  if (platforms.size > 1) throw new Error('This selection mixes PS4 and PS5 saves. Process each platform separately.');
  if (selected.length && selected.every(filename => sealedKey(headers.get(filename) || {}))) throw new Error('Choose the encrypted save image together with its .bin companion.');
  return { platform: [...platforms][0] || null, inputs: selected, keysets, saveCount: saveNames.length, saveNames };
}

// Function = Inspect ZIP Batch
async function inspectArchives(filenames, { python, resourceRoot, workDir, signal } = {}) {
  signal?.throwIfAborted();
  if (!filenames.length) return Promise.resolve([]);
  return new Promise((resolve, reject) => {
    const child = execFile(python, ['-m', 'poc.dt_save_editor', 'inspect-inputs', '--batch'], {
      cwd: workDir, env: { ...process.env, PYTHONPATH: resourceRoot }, signal, maxBuffer: 8 * 1024 * 1024,
    }, (error, stdout, stderr) => {
      if (signal?.aborted) return reject(signal.reason);
      if (error) return reject(Object.assign(new Error((stderr || error.message).trim()), { name: error.name, code: error.code }));
      try {
        const value = JSON.parse(stdout);
        if (!Array.isArray(value.results) || value.results.length !== filenames.length) throw new Error('Could not inspect the selected save ZIPs.');
        resolve(value.results);
      } catch (error) { reject(error); }
    });
    child.stdin.on('error', () => {});
    child.stdin.end(JSON.stringify(filenames));
  });
}

module.exports = { titlePlatform, inspectInputs, inspectArchives, readHeader, sealedKey, createInspectionContext, companionNames, ps4Companion };
