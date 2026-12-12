// What was dropped on the Upload page. A folder, a
// save ZIP, or any other single file (an encrypted save image).
const fs = require('node:fs');
const path = require('node:path');

const NOT_LOCAL = 'Drop a save file, save folder or save ZIP from your file manager.';

// Function = Classify Dropped Item
function classifyDroppedItem(droppedPath, { stat = fs.statSync } = {}) {
  if (typeof droppedPath !== 'string' || !droppedPath.trim() || !path.isAbsolute(droppedPath)) throw new Error(NOT_LOCAL);
  let info;
  try { info = stat(droppedPath); } catch { throw new Error('The dropped item no longer exists.'); }
  if (info.isDirectory()) return { kind: 'folder', path: droppedPath };
  if (!info.isFile()) throw new Error(NOT_LOCAL);
  return { kind: /\.zip$/i.test(droppedPath) ? 'zip' : 'save', path: droppedPath };
}

module.exports = { classifyDroppedItem };
