// Support links shown in Settings → Support the project. The renderer only
// gets ids, labels and details; the URLs stay in the main process.
const SUPPORT_LINKS = Object.freeze([
  Object.freeze({ id: 'earthonion', label: 'earthonion on Ko-fi', detail: 'GarlicTransfer and GarlicSaves hosting', url: 'https://ko-fi.com/earthonion' }),
  Object.freeze({ id: 'rival960', label: 'Rival960 on Ko-fi', detail: 'GarlicTransfer contributor', url: 'https://ko-fi.com/rival960' }),
  Object.freeze({ id: 'repository', label: 'Source code and releases', detail: 'earthonion/GarlicTransfer', url: 'https://github.com/earthonion/GarlicTransfer' }),
]);

// Function = Support Link
function supportLink(id) {
  return SUPPORT_LINKS.find(link => link.id === id) || null;
}

// Function = Public Support Links
function publicSupportLinks() {
  return SUPPORT_LINKS.map(({ id, label, detail }) => ({ id, label, detail }));
}

module.exports = { SUPPORT_LINKS, supportLink, publicSupportLinks };
