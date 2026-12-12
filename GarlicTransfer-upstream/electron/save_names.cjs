'use strict';

// Which file names in a save folder are encrypted
// saves. Same rules as poc/dt_console_manifest.py (ready_file_name and
// stray_note), so the Library, Upload and the Python backend agree.
//
// Games name their saves as they like: "sdimg_<name>" on PS5, "<name>" with a
// "<name>.bin" sealed key on PS4, and the name can end in any suffix (".txt",
// ".json", ".settings"...). Only files that are clearly not saves stay out.

const path = require('path');

const EXTENSIONS = new Set(['', '.bin', '.img', '.save', '.dat']);
// A name is a save unless it is clearly something else (pictures, documents,
// archives, programs, backup or temporary copies, system files).
const NOT_SAVE = new Set(['.md', '.html', '.htm', '.pdf', '.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.ico',
  '.zip', '.7z', '.rar', '.gz', '.tar', '.exe', '.dll', '.lnk', '.url', '.ds_store', '.py', '.js', '.bat', '.ps1', '.sh']);
// Files the system or GarlicTransfer itself keep next to the saves.
const SYSTEM_FILES = new Set(['desktop.ini', 'thumbs.db', '.ds_store', 'manifest.json',
  'metadata.db', 'metadata.db-journal', 'metadata.db-wal', 'metadata.db-shm']);

// Function = Safe Save Name
// No folder separators, control or Windows-reserved characters, no name made
// of dots, no trailing dot or space (same as safe_save_name in Python).
function safeSaveName(name) {
  return typeof name === 'string' && name.length > 0 && name.length <= 200 && name !== '.' && name !== '..'
    && !/[\\/:*?"<>|\x00-\x1f]/.test(name) && !/[. ]$/.test(name);
}

// Function = Save File Name
function saveFileName(name) {
  if (!safeSaveName(name)) return false;
  const lower = name.toLowerCase();
  if (lower.startsWith('.') || SYSTEM_FILES.has(lower)) return false;
  if (/(?:\.backup(?:[-.]|$)|\.bak(?:[-.]|$)|\.(?:part|tmp|temp)(?:[-.]|$))/.test(lower)) return false;
  return lower.startsWith('sdimg_') || EXTENSIONS.has(path.extname(lower)) || !NOT_SAVE.has(path.extname(lower));
}

// Function = Stray Note
// A ".txt" file is a save only when it looks like one: a PS5 image
// ("sdimg_….txt") or a PS4 save with its "<name>.bin" sealed key next to it.
// Any other text file in the folder (notes, read-me) is left alone.
function strayNote(name, siblings) {
  const lower = String(name).toLowerCase();
  if (!lower.endsWith('.txt') || lower.startsWith('sdimg_')) return false;
  const names = new Set([...siblings].map(item => String(item).toLowerCase()));
  return !names.has(`${lower}.bin`);
}

// Function = Save Files In Folder
// The names among `names` (one folder) that are saves.
function saveFilesIn(names) {
  const list = [...names];
  return list.filter(name => saveFileName(name) && !strayNote(name, list));
}

module.exports = { saveFileName, safeSaveName, strayNote, saveFilesIn };
