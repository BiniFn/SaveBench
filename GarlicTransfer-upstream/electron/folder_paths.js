/* Shared browser and main-process paths. */
(function expose(root, build) {
  const helpers = build();
  if (typeof module === 'object' && module.exports) module.exports = helpers;
  else root.transferFolders = helpers;
})(typeof window === 'object' ? window : globalThis, function buildPaths() {
  const FOLDERS = Object.freeze({ metadata: 'Transfer-Metadata', saves: 'Saves', other: 'Other Needed Data' });

  // Find profile folder.
  function profileRootPath(directory) {
    let clean = directory.replace(/[\\/]+$/, '');
    if (clean.endsWith(`/${FOLDERS.metadata}`) || clean.endsWith(`\\${FOLDERS.metadata}`)) {
      clean = clean.slice(0, -FOLDERS.metadata.length - 1);
    }
    if (/^[A-Za-z]:$/.test(clean)) return `${clean}${directory.includes('\\') ? '\\' : '/'}`;
    return clean || (directory.startsWith('/') ? '/' : '\\');
  }

  // Join profile path.
  function joinProfilePath(directory, ...parts) {
    const separator = directory.includes('\\') ? '\\' : '/';
    return [directory.replace(/[\\/]+$/, ''), ...parts].join(separator);
  }

  // Build metadata path.
  function metadataPath(directory, ...parts) {
    return joinProfilePath(profileRootPath(directory), FOLDERS.metadata, ...parts);
  }

  // Function = Console Folder
  function consoleProfilePath(directory, consoleId) {
    if (typeof consoleId !== 'string' || !/^[0-9a-fA-F]{12}$/.test(consoleId)) throw new Error('Choose a discovered PS5 console ID.');
    return metadataPath(directory, consoleId.toUpperCase());
  }

  // Function = Console Manifest
  function consoleManifestPath(directory, consoleId) {
    return joinProfilePath(consoleProfilePath(directory, consoleId), 'manifest.json');
  }

  // Function = Console Library
  function consoleLibraryRootPath(directory) {
    const clean = directory.replace(/[\\/]+$/, '');
    const match = /^(.*)[\\/]Transfer-Metadata[\\/][0-9a-fA-F]{12}$/.exec(clean);
    if (!match) return profileRootPath(directory);
    if (/^[A-Za-z]:$/.test(match[1])) return `${match[1]}${directory.includes('\\') ? '\\' : '/'}`;
    return profileRootPath(match[1] || '/');
  }

  // Build auxiliary path.
  function otherDataPath(directory, ...parts) {
    return joinProfilePath(consoleLibraryRootPath(directory), FOLDERS.other, ...parts);
  }

  return Object.freeze({ FOLDERS, profileRootPath, joinProfilePath, metadataPath, otherDataPath,
    consoleProfilePath, consoleManifestPath, consoleLibraryRootPath });
});
