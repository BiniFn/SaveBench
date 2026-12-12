/* Shared save-tree adapters. */
(function expose(root, build) {
  const api = build(root.CmpSkin || (typeof require === 'function' ? require('./cmp_skin.js') : null));
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.SaveTreeBridge = api;
})(typeof window === 'object' ? window : globalThis, function build(tree) {
  const { t: uiText } = typeof module === 'object' && module.exports ? require('./i18n.js') : globalThis.GarlicI18n;
  // Function Save File Key
  function fileKey(entry, file) { return `${tree.saveKey(entry)}:${JSON.stringify([file.file, file.path || ''])}`; }

  // Function = Game Key
  function gameKey(entry) {
    return JSON.stringify([String(entry.owner || 'console').trim().toLowerCase(),
      String(entry.title || 'Other content').trim().toUpperCase(), tree.savePlatform(entry), entry.localSource || 'pc']);
  }

  const gameIndexes = new WeakMap();

  // Function = Game Membership
  function gameSignature(saves) {
    return JSON.stringify(saves.map(save => [fileKey(save.entry, save.file), save.file.size, save.file.modifiedAt, save.file.sha256]));
  }

  // Function = Game Index
  function gameIndex(saves) {
    if (gameIndexes.has(saves)) return gameIndexes.get(saves);
    const members = new Map(), groups = new Map();
    for (const save of saves) {
      const key = gameKey(save.entry);
      if (!members.has(key)) members.set(key, new Map());
      members.get(key).set(fileKey(save.entry, save.file), save);
    }
    for (const [key, files] of members) {
      const group = [...files.values()];
      groups.set(key, { key, saves: group, signature: gameSignature(group) });
    }
    gameIndexes.set(saves, groups);
    return groups;
  }

  // Function Upload Tree Controls
  function upload({ layout, select, title, summary, getEntries, externalInfo = () => null }) {
    let previousEntries, entriesById = new Map(), optionsById = new Map();

    // Function Upload Selection
    function updateSelection() {
      summary.textContent = uiText`${select.selectedOptions.length} save entries selected across source users.`;
      layout.syncSelection();
    }

    // Function Upload Choice
    function toggle(ids, checked) {
      const selected = new Set(ids.map(String));
      for (const option of select.options) if (selected.has(option.value)) option.selected = checked;
      updateSelection();
    }

    // Function Upload Tree
    function render() {
      const inventory = getEntries();
      if (inventory !== previousEntries) {
        previousEntries = inventory;
        entriesById = new Map(inventory.map((entry) => [String(entry.id), entry]));
      }
      optionsById = new Map([...select.options].map((option) => [option.value, option]));
      // The external save with its files and size (main.cjs upload:external-info).
      const externalEntry = (option) => {
        const info = externalInfo();
        return { id: 'external', owner: 'external', title: title.value.trim().toUpperCase() || 'External save', name: uiText('External upload'),
          external: option.textContent, ...(info ? { size: info.bytes, files: info.files } : {}) };
      };
      const entries = [...select.options].map((option) => option.value === 'external'
        ? externalEntry(option)
        : entriesById.get(option.value) || { id: option.value, owner: 'console', title: option.textContent });
      layout.setUpload({ entries,
        selected: () => [...select.selectedOptions].map((option) => option.value),
        onToggle: toggle,
        actions: (entry) => {
          const option = optionsById.get(String(entry.id));
          return [{ label: option?.selected ? uiText('Unselect save') : uiText('Select save'), run: () => toggle([entry.id], !option?.selected) }];
        },
      });
      updateSelection();
    }
    return { render, updateSelection };
  }

  // Function Local Tree Controls
  function library({ layout, onOpen, getActions = () => [], getGameActions, isBusy }) {
    let previousSaves, entries = [], filesByEntry = new Map(), savesByFile = new Map();
    let previousAllSaves, games = new Map();

    // Function Local Tree Index
    function index(saves, allSaves) {
      if (previousAllSaves !== allSaves) {
        previousAllSaves = allSaves;
        games = gameIndex(allSaves);
      }
      if (previousSaves === saves) return;
      previousSaves = saves;
      const unique = new Map(); filesByEntry = new Map(); savesByFile = new Map();
      for (const save of saves) {
        const key = tree.saveKey(save.entry); unique.set(key, save.entry);
        if (!filesByEntry.has(key)) filesByEntry.set(key, []);
        filesByEntry.get(key).push(save.file);
        savesByFile.set(fileKey(save.entry, save.file), save);
      }
      entries = [...unique.values()];
    }

    // Function Save Opening
    function openSave(save) {
      const opened = onOpen(save);
      if (opened && typeof opened.then === 'function') return Promise.resolve(opened).catch(() => {});
      return opened;
    }

    // Function = Local Actions
    function fileActions(entry, file) {
      if (!entry || !file) return [];
      const key = fileKey(entry, file), save = savesByFile.get(key);
      if (!save) return [];
      const busy = isBusy();
      return getActions(save).map(action => ({ ...action, label: uiText(action.label), disabled: busy || action.disabled, run: () => {
        const latest = savesByFile.get(key);
        if (!latest || isBusy()) return;
        const selected = getActions(latest).find(item => action.id !== undefined ? item.id === action.id : item.label === action.label);
        if (!selected || selected.disabled) return;
        const result = selected.run();
        if (result && typeof result.then === 'function') return Promise.resolve(result).catch(() => {});
        return result;
      } }));
    }

    // Function = Game Actions
    function gameActions(items) {
      if (!getGameActions || !items.length) return [];
      const key = gameKey(items[0]);
      const group = games.get(key);
      if (!group || !items.every(item => gameKey(item) === key)) return [];
      const captured = group.signature;
      return getGameActions(group.saves).map(action => ({ ...action, label: uiText(action.label), disabled: isBusy() || action.disabled, run: () => {
        const latest = games.get(key);
        if (isBusy() || !latest || latest.signature !== captured) return;
        const selected = getGameActions(latest.saves).find(item => action.id !== undefined ? item.id === action.id : item.label === action.label);
        if (!selected || selected.disabled) return;
        const result = selected.run();
        if (result && typeof result.then === 'function') return Promise.resolve(result).catch(() => {});
        return result;
      } }));
    }

    // Function Local Tree
    function render({ saves, allSaves = saves, users, filter, busy, selected, emptyText }) {
      index(saves, allSaves);
      const selectedKey = selected ? fileKey(selected.entry, selected.file) : null;
      layout.setLibrary({ entries, users, filter, busy, emptyText, fileActionMenu: true,
        files: (entry) => filesByEntry.get(tree.saveKey(entry)) || [],
        selectedFile: (entry, file) => selectedKey === fileKey(entry, file),
        onOpen: (entry, file) => {
          const save = savesByFile.get(fileKey(entry, file)); if (save && !isBusy()) return openSave(save);
        },
        fileActions,
        ...(getGameActions ? { gameActions } : {}),
      });
    }
    return { render };
  }
  return { upload, library, fileKey, gameKey, gameIndex };
});
