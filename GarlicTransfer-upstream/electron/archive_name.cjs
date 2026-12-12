(function expose(root, build) {
  const api = build();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.ArchiveName = api;
})(typeof window === 'object' ? window : globalThis, function build() {
  function archiveFileName(gameName, titleId, operation) {
    const title = String(gameName || '').replace(/[^\w\s-]/g, '').trim().replace(/ /g, '_') || 'save';
    const id = String(titleId || '').trim() || 'save';
    const suffix = operation === 'decrypt' ? 'dec' : 'enc';
    return `${title}_${id}_${suffix}.zip`;
  }
  return { archiveFileName };
});
