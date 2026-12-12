/* CMP presentation; Garlic owns every operation. */
(function expose(root, build) {
  const api = build();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.CmpSkin = api;
})(typeof window === 'object' ? window : globalThis, function buildSkin() {
  const { t: uiText } = typeof module === 'object' && module.exports ? require('./i18n.js') : globalThis.GarlicI18n;
  let menuSequence = 0;
  // Function = Local Copy Info
  function createLocalCopyIndicator(document) {
    const indicator = document.createElement('span');
    const text = uiText('Local copy exists for this account and game. Contents may differ from the PS5. Downloading replaces matching local files and adds new saves; other local files are kept.');
    indicator.className = 'console-local-copy';
    indicator.tabIndex = 0;
    indicator.textContent = 'ⓘ';
    indicator.title = text;
    indicator.setAttribute('role', 'img');
    indicator.setAttribute('aria-label', text);
    indicator.addEventListener('click', event => { event.preventDefault(); event.stopPropagation(); });
    indicator.addEventListener('keydown', event => {
      if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); event.stopPropagation(); }
    });
    return indicator;
  }

  // Function File Size
  function sizeText(value) {
    const bytes = Number(value) || 0;
    return bytes >= 0x40000000 ? `${(bytes / 0x40000000).toFixed(2)} GiB` : `${(bytes / 0x100000).toFixed(1)} MiB`;
  }

  // Function Save Groups
  function groupEntries(entries) {
    const users = new Map();
    for (const entry of entries) {
      const owner = String(entry.owner || 'console').toLowerCase();
      if (!users.has(owner)) users.set(owner, new Map());
      const title = entry.title || 'Other content';
      const games = users.get(owner);
      if (!games.has(title)) games.set(title, []);
      games.get(title).push(entry);
    }
    return users;
  }

  // Function = Save Platform
  function savePlatform(entry) {
    if (entry.kind && entry.kind !== 'save') return 'other';
    const platform = String(entry.platform || '').toLowerCase();
    if (platform === 'ps5' || platform === 'ps4') return platform;
    const title = String(entry.title || '').trim().toUpperCase();
    return /^PPSA\d{5}$/.test(title) ? 'ps5' : /^CUSA\d{5}$/.test(title) ? 'ps4' : 'other';
  }

  // Function = Platform Groups
  function platformGroups(games) {
    const platforms = new Map([['ps5', new Map()], ['ps4', new Map()], ['other', new Map()]]);
    for (const [title, entries] of games) {
      for (const entry of entries) {
        const group = platforms.get(savePlatform(entry));
        if (!group.has(title)) group.set(title, []);
        group.get(title).push(entry);
      }
    }
    return [...platforms].filter(([, titles]) => titles.size);
  }

  // Function Save Identity
  function saveKey(entry) {
    const id = String(entry.id ?? '').trim();
    const normalized = /^\d+$/.test(id) && Number.isSafeInteger(Number(id)) ? String(Number(id)) : id;
    return JSON.stringify([String(entry.owner || 'console').trim().toLowerCase(), String(entry.title || '').trim().toUpperCase(), normalized]);
  }

  // Function Save Tree
  function createTree(container) {
    const document = container.ownerDocument;
    const expanded = new Map();
    let checks = [], buttons = [], selectedRows = [], current = {}, menu = null, menuTrigger = null, signature = null, stateVersion = 0;
    let entryMap = new Map(), fileMap = new Map(), menuAvailability = new Map();
    container.classList.add('cmp-tree');

    // Function Tree Element
    function node(tag, className, text) {
      const element = document.createElement(tag);
      if (className) element.className = className;
      if (text !== undefined) element.textContent = text;
      return element;
    }

    // Function File Identity
    function fileKey(file) { return JSON.stringify([file.file, file.path || '']); }

    // Function = File Date
    function fileDate(file) {
      const date = typeof file.modifiedAt === 'number' && Number.isFinite(file.modifiedAt) ? new Date(file.modifiedAt) : null;
      const valid = date && Number.isFinite(date.getTime());
      const label = file.archive ? uiText('Archive modified (local file)') : uiText('Date modified (local file)');
      const text = valid ? date.toLocaleString() : '—';
      const element = node('time', 'cmp-tree-meta cmp-file-date', text);
      element.title = valid ? `${label}: ${text}. ${uiText('Downloaded files may show the download time.')}` : uiText('Date modified is unavailable.');
      element.setAttribute('aria-label', `${label}: ${text}`);
      if (valid) element.dateTime = date.toISOString();
      return element;
    }

    // Function = Entry Size
    function entrySize(entry) {
      const files = fileMap.get(saveKey(entry));
      if (!files.size) return Number(entry.size) || 0;
      let total = 0;
      for (const file of files.values()) total += Number(file.size) || 0;
      return total;
    }

    // Function Branch Memory
    function rememberBranch(key, open) {
      expanded.delete(key);
      if (!open) expanded.set(key, false);
      while (expanded.size > 4096) expanded.delete(expanded.keys().next().value);
    }

    // Function Menu Focus
    function focusTrigger(trigger) {
      if (!trigger?.isConnected || trigger.disabled) return;
      for (let parent = trigger; parent; parent = parent.parentElement) {
        if (parent.hidden) return;
        if (parent.tagName === 'DETAILS' && !parent.open) {
          const summary = [...parent.children].find((child) => child.tagName === 'SUMMARY');
          if (!summary?.contains(trigger)) return;
        }
      }
      trigger.focus({ preventScroll: true });
    }

    // Function Menu Closing
    function closeMenu(restoreFocus = false) {
      const trigger = menuTrigger, ownedFocus = menu?.contains(document.activeElement);
      if (trigger?.getAttribute('aria-haspopup') === 'menu') {
        trigger.setAttribute('aria-expanded', 'false'); trigger.removeAttribute('aria-controls');
      }
      if (menu) menu.remove(); menu = null; menuTrigger = null;
      if (restoreFocus && ownedFocus) focusTrigger(trigger);
    }
    document.addEventListener('pointerdown', (event) => {
      if (menu && !menu.contains(event.target) && !menuTrigger?.contains(event.target)) closeMenu();
    });
    document.addEventListener('keydown', (event) => {
      if (menu && event.key === 'Escape') { event.preventDefault(); closeMenu(true); }
    });

    // Function = Menu Actions
    function openMenu(event, getActions, trigger) {
      if (current.busy) return;
      const actions = getActions();
      if (!actions.length) return;
      event.preventDefault(); closeMenu();
      menu = node('div', 'cmp-context'); menu.id = `cmp-tree-menu-${++menuSequence}`;
      menu.setAttribute('role', 'menu'); menuTrigger = trigger;
      const openedMenu = menu;
      if (trigger?.getAttribute('aria-haspopup') === 'menu') {
        trigger.setAttribute('aria-expanded', 'true'); trigger.setAttribute('aria-controls', menu.id);
      }
      actions.forEach((action) => {
        const button = node('button', '', uiText(action.label));
        button.type = 'button'; button.setAttribute('role', 'menuitem');
        button.disabled = Boolean(current.busy || action.disabled);
        if (action.title) button.title = uiText(action.title);
        button.addEventListener('click', () => {
          if (menu !== openedMenu || !openedMenu.isConnected) return;
          const selected = getActions().find(item => action.id !== undefined ? item.id === action.id : item.label === action.label);
          closeMenu(true);
          if (!current.busy && selected && !selected.disabled) selected.run();
        });
        menu.appendChild(button);
      });
      menu.addEventListener('keydown', event => {
        if (menu !== openedMenu || !openedMenu.isConnected) return;
        if (event.key === 'Tab') { closeMenu(true); return; }
        if (!['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)) return;
        event.preventDefault(); event.stopPropagation();
        const items = [...menu.querySelectorAll('button:not(:disabled)')];
        const at = items.indexOf(document.activeElement);
        const next = event.key === 'Home' ? 0 : event.key === 'End' ? items.length - 1
          : (at + (event.key === 'ArrowUp' ? -1 : 1) + items.length) % items.length;
        items[next]?.focus();
      });
      document.body.appendChild(menu);
      const bounds = menu.getBoundingClientRect(), view = document.defaultView;
      menu.style.left = `${Math.max(8, Math.min(event.clientX || 8, view.innerWidth - bounds.width - 8))}px`;
      menu.style.top = `${Math.max(8, Math.min(event.clientY || 8, view.innerHeight - bounds.height - 8))}px`;
      menu.querySelector('button:not(:disabled)')?.focus();
    }

    // Function Menu Controls
    function context(element, getActions) {
      const trigger = (event) => {
        const target = event.target.closest?.('[data-tree-focus]');
        return target && element.contains(target) ? target
          : element.matches('[data-tree-focus]') ? element : element.querySelector('[data-tree-focus]');
      };
      element.addEventListener('contextmenu', (event) => { event.stopPropagation(); openMenu(event, getActions, trigger(event)); });
      element.addEventListener('keydown', (event) => {
        if (event.key === 'ContextMenu' || (event.shiftKey && event.key === 'F10')) {
          event.stopPropagation();
          const box = element.getBoundingClientRect();
          openMenu({ preventDefault: () => event.preventDefault(), clientX: box.left + 20, clientY: box.bottom }, getActions, trigger(event));
        }
      });
    }

    // Function Save Selection
    function syncSelection() {
      const selected = new Set((current.selected?.() || []).map(String));
      for (const { check, ids } of checks) {
        const count = ids.filter((id) => selected.has(id)).length;
        check.checked = Boolean(ids.length && count === ids.length);
        check.indeterminate = count > 0 && count < ids.length;
        check.disabled = Boolean(current.busy || !ids.length);
      }
      for (const { button, action, available, label } of buttons) {
        if (current.busy) { button.disabled = true; continue; }
        if (available) { button.disabled = !available(); continue; }
        const value = action();
        button.disabled = Boolean(!value || value.disabled);
        if (label) button.textContent = value?.label || label;
      }
      for (const { line, selected } of selectedRows) line.classList.toggle('cmp-file-selected', Boolean(selected()));
      if (current.busy) closeMenu();
    }

    // Function Group Checkbox
    function checkbox(ids, label, key) {
      ids = [...new Set(ids.map(String))];
      const check = node('input', 'cmp-check'); check.type = 'checkbox';
      check.dataset.treeFocus = key; check.setAttribute('aria-label', uiText`Select ${label}`);
      check.addEventListener('click', (event) => event.stopPropagation());
      check.addEventListener('change', () => {
        if (current.busy) return;
        current.onToggle?.(ids, check.checked); syncSelection();
      });
      checks.push({ check, ids }); return check;
    }

    // Function Tree Branch
    function branch(key, label, hint, ids) {
      const version = stateVersion;
      const details = node('details', 'cmp-branch'); details.dataset.treeBranch = key;
      details.open = expanded.has(key) ? expanded.get(key) : true;
      details.addEventListener('toggle', () => { if (version === stateVersion && container.contains(details)) rememberBranch(key, details.open); });
      const summary = node('summary', 'cmp-tree-row'); summary.dataset.treeFocus = `${key}:summary`;
      if (current.onToggle) summary.appendChild(checkbox(ids, label, `${key}:check`));
      summary.append(node('span', 'cmp-tree-label', label), node('span', 'cmp-tree-meta', hint));
      details.appendChild(summary); return { details, summary };
    }

    // Function Action Button
    function actionButton(getAction, key) {
      const value = getAction();
      const button = node('button', 'cmp-tree-action', value?.label || uiText('Action')); button.type = 'button';
      button.dataset.treeFocus = key;
      button.addEventListener('click', (event) => {
        event.stopPropagation(); const action = getAction();
        if (!current.busy && action && !action.disabled) action.run();
      });
      buttons.push({ button, action: getAction, label: value?.label || uiText('Action') }); return button;
    }

    // Function = Actions Menu
    function menuButton(getActions, key) {
      const button = node('button', 'cmp-tree-action cmp-tree-actions', `${uiText('Actions')} ▾`);
      button.type = 'button'; button.dataset.treeFocus = `${key}:actions`;
      button.setAttribute('aria-haspopup', 'menu'); button.setAttribute('aria-expanded', 'false');
      const open = event => {
        event.stopPropagation();
        const box = button.getBoundingClientRect();
        openMenu({ preventDefault: () => event.preventDefault(), clientX: box.left, clientY: box.bottom }, getActions, button);
      };
      button.addEventListener('click', event => {
        if (menuTrigger === button) { event.stopPropagation(); closeMenu(true); }
        else open(event);
      });
      button.addEventListener('keydown', event => {
        if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
          open(event);
          if (event.key === 'ArrowUp') [...(menu?.querySelectorAll('button:not(:disabled)') || [])].at(-1)?.focus();
        }
      });
      buttons.push({ button, available: () => {
        if (!menuAvailability.has(key)) menuAvailability.set(key, getActions().length > 0);
        return menuAvailability.get(key);
      } });
      return button;
    }

    // Function = Inline Actions
    function appendInlineActions(parent, getActions, key) {
      const count = Math.min(getActions().length, current.inlineActionCount || 1);
      for (let index = 0; index < count; index++) {
        parent.appendChild(actionButton(() => getActions()[index], `${key}:action${index ? `:${index}` : ''}`));
      }
    }

    // Function Tree Refresh
    function render(options) {
      const scrollTop = container.scrollTop, scrollLeft = container.scrollLeft;
      const focused = container.contains(document.activeElement) ? document.activeElement.dataset.treeFocus : null;
      for (const details of container.querySelectorAll('[data-tree-branch]')) rememberBranch(details.dataset.treeBranch, details.open);
      current = options;
      menuAvailability.clear();
      const entries = options.entries || [];
      entryMap = new Map(entries.map((entry) => [saveKey(entry), entry]));
      fileMap = new Map();
      const rows = entries.map((entry) => {
        const files = options.catalogueOnly ? [] : options.files?.(entry) || entry.files || [];
        const key = saveKey(entry);
        fileMap.set(key, new Map(files.map((file) => [fileKey(file), file])));
        return { entry, key, files };
      });
      const nextSignature = JSON.stringify({
        rows: rows.map(({ entry, files }) => [saveKey(entry), entry.owner, entry.title, entry.name, entry.size, entry.external, entry.downloaded, entry.platform, entry.kind,
          files.map((file) => [file.file, file.path, file.size, file.modifiedAt, file.archive])]),
        users: options.users || [], toggles: Boolean(options.onToggle), empty: options.emptyText, inlineActions: options.inlineActionCount || 1,
        fileActionMenu: Boolean(options.fileActionMenu),
        gameActionMenu: Boolean(options.gameActions),
        catalogueOnly: Boolean(options.catalogueOnly),
        actions: rows.map(({ entry, files }) => [(options.actions?.(entry) || []).length,
          files.map((file) => (options.fileActions?.(entry, file) || options.actions?.(entry) || []).length)]),
      });
      if (signature === nextSignature) { closeMenu(); syncSelection(); return; }
      signature = nextSignature; closeMenu(); stateVersion++; checks = []; buttons = []; selectedRows = [];
      container.replaceChildren();
      if (!entries.length) container.appendChild(node('p', 'cmp-empty', options.emptyText || uiText('No saves in this view.')));
      else {
        const names = new Map((options.users || []).map((user) => [String(user.id).toLowerCase(), user.name]));
        const tree = node('div', 'cmp-tree-content');
        for (const [owner, games] of groupEntries(entries)) {
          const userEntries = [...games.values()].flat();
          const platforms = platformGroups(games);
          const gameCount = platforms.reduce((count, [, titles]) => count + titles.size, 0);
          const label = owner === 'localfolder' ? 'LocalFolder' : names.get(owner) ? `${names.get(owner)} · ${owner}` : owner === 'external' ? uiText('External upload') : uiText`User ${owner}`;
          const user = branch(`u:${owner}`, label, uiText`${gameCount} game${gameCount === 1 ? '' : 's'}`, userEntries.map((entry) => entry.id));
          for (const [platform, titles] of platforms) {
            const platformEntries = [...titles.values()].flat(), totals = new Map();
            let platformTotal = 0;
            for (const [title, items] of titles) {
              const total = items.reduce((sum, entry) => sum + entrySize(entry), 0);
              totals.set(title, total); platformTotal += total;
            }
            const platformBranch = branch(`p:${owner}:${platform}`, platform === 'other' ? uiText('Other content') : platform.toUpperCase(), sizeText(platformTotal), platformEntries.map(entry => entry.id));
            for (const [title, items] of titles) {
              const first = items[0];
              const name = first.name && first.name !== 'Unknown title' && first.name !== title ? `${first.name} · ${title}` : title;
              const sharedTitle = new Set(games.get(title).map(savePlatform)).size > 1;
              const game = branch(`g:${owner}:${title}${sharedTitle ? `:${platform}` : ''}`, name, sizeText(totals.get(title)), items.map((entry) => entry.id));
              if (current.catalogueOnly && items.some(entry => entry.downloaded)) {
                const indicator = createLocalCopyIndicator(document);
                indicator.dataset.treeFocus = `g:${owner}:${platform}:${title}:local-copy`;
                game.summary.appendChild(indicator);
              }
              if (current.gameActions) {
                const keys = items.map(saveKey);
                const gameActions = () => {
                  const latest = keys.map(key => entryMap.get(key));
                  return latest.every(Boolean) ? current.gameActions(latest) || [] : [];
                };
                const button = menuButton(gameActions, `game:${owner}:${platform}:${title}`);
                button.classList.add('cmp-game-actions');
                game.summary.appendChild(button);
                context(game.summary, gameActions);
              }
              for (const entry of items) {
                const key = saveKey(entry);
                const getEntry = () => entryMap.get(key);
                const getActions = () => getEntry() ? current.actions?.(getEntry()) || [] : [];
                if (!current.gameActions && items.length === 1 && getActions().length) {
                  context(game.summary, getActions);
                  appendInlineActions(game.summary, getActions, key);
                }
                const files = [...fileMap.get(key).values()];
                if (!files.length) {
                  const line = node('div', 'cmp-tree-row cmp-file-placeholder');
                  const hint = current.catalogueOnly ? uiText('Download this game to get its current save files.')
                    : uiText(entry.downloaded ? 'Downloaded' : 'Download to view files');
                  line.appendChild(node('span', 'cmp-tree-label', entry.external ? entry.external : current.catalogueOnly && items.length === 1 ? hint : uiText`Save entry ${entry.id} · ${hint}`));
                  if (current.catalogueOnly && items.length > 1 && entry.downloaded) {
                    const indicator = createLocalCopyIndicator(document);
                    indicator.dataset.treeFocus = `${key}:local-copy`;
                    line.appendChild(indicator);
                  }
                  if (items.length > 1 && options.onToggle) line.prepend(checkbox([entry.id], `save entry ${entry.id}`, `${key}:check`));
                  if (getActions().length && items.length > 1) appendInlineActions(line, getActions, key);
                  context(line, getActions); game.details.appendChild(line);
                }
                for (const file of files) {
                  const identity = fileKey(file), getFile = () => fileMap.get(key)?.get(identity);
                  const fileActions = () => getEntry() && getFile() ? current.fileActions?.(getEntry(), getFile()) || getActions() : [];
                  const open = () => !getEntry() || !getFile() ? null
                    : current.onOpen ? { run: () => current.onOpen(getEntry(), getFile()) } : fileActions()[0];
                  const line = node('div', 'cmp-tree-row cmp-file');
                  const label = node('button', 'cmp-file-open', file.file); label.type = 'button';
                  label.dataset.treeFocus = `${key}:${identity}:file`; label.title = file.path || file.file;
                  label.addEventListener('click', () => { const action = open(); if (!current.busy && action && !action.disabled) action.run(); });
                  buttons.push({ button: label, action: open });
                  selectedRows.push({ line, selected: () => current.selectedFile?.(getEntry(), getFile()) });
                  line.append(label, fileDate(file), node('span', 'cmp-tree-meta cmp-file-size', sizeText(file.size)));
                  if (items.length > 1 && current.inlineActionCount > 1 && file === files[0]) appendInlineActions(line, getActions, key);
                  if (current.fileActionMenu) {
                    const button = menuButton(fileActions, `${key}:${identity}`);
                    button.classList.add('cmp-file-actions');
                    line.appendChild(button);
                  }
                  else for (const action of fileActions().filter((item) => item.id === 'mySaveExportBtn' || item.id === 'mySaveImportBtn')) {
                      line.appendChild(actionButton(() => fileActions().find(item => item.id === action.id), `${key}:${identity}:${action.id}`));
                    }
                  context(label, fileActions); context(line, fileActions); game.details.appendChild(line);
                }
              }
              platformBranch.details.appendChild(game.details);
            }
            user.details.appendChild(platformBranch.details);
          }
          tree.appendChild(user.details);
        }
        container.appendChild(tree);
      }
      syncSelection();
      if (focused) [...container.querySelectorAll('[data-tree-focus]')].find((element) => element.dataset.treeFocus === focused)?.focus({ preventScroll: true });
      container.scrollTop = scrollTop; container.scrollLeft = scrollLeft;
    }

    // Function Tree Reset
    function clearState() {
      closeMenu(); stateVersion++; expanded.clear(); signature = null;
      checks = []; buttons = []; selectedRows = []; current = {};
      entryMap.clear(); fileMap.clear(); menuAvailability.clear(); container.replaceChildren();
      container.scrollTop = 0; container.scrollLeft = 0;
    }

    // Function = Tree Busy
    function setBusy(value) {
      const busy = Boolean(value);
      if (Boolean(current.busy) === busy) return;
      current.busy = busy;
      syncSelection();
    }

    return { render, syncSelection, setBusy, closeMenu, clearState };
  }

  // Function Tree Controls
  function createController(document, callbacks) {
    const byId = (id) => document.getElementById(id);
    const remote = createTree(byId('cmpRemoteTree'));
    const upload = createTree(byId('cmpUploadTree'));
    const library = createTree(byId('cmpLibraryTree'));
    let active = false, page = 'console', remoteEntries = [], users = [], localFiles = new Map(), libraryData = null;
    let remoteFilter = '', uploadFilter = '', localFilter = '', busy = false, libraryBusy = false, uploadData = null;
    const filter = byId('cmpUserSelect');
    const originalLabels = new Map([...document.querySelectorAll('.nav-item')].map((button) => [button, button.textContent]));
    const labels = { console: 'Locate PS5', download: 'PS5 to PC', upload: 'PC to PS5', library: 'Local files', settings: 'Settings' };

    // Function = Save Files
    function files(entry) {
      return Array.isArray(entry.files) ? entry.files : localFiles.get(saveKey(entry)) || [];
    }

    // Function User Filter
    function visible(entries, owner) { return entries.filter((entry) => !owner || String(entry.owner).toLowerCase() === owner || entry.owner === 'external'); }

    // Function User List
    function renderUsers() {
      const local = page === 'library', uploading = page === 'upload';
      const entries = local ? (libraryData?.entries || []) : uploading ? (uploadData?.entries || []) : remoteEntries;
      const candidates = local ? (libraryData?.users || []) : uploading ? (uploadData?.users || []) : users;
      const owners = new Map(candidates.map((user) => [String(user.id).toLowerCase(), user.name]));
      for (const entry of entries) if (entry.owner && entry.owner !== 'external') owners.set(String(entry.owner).toLowerCase(), owners.get(String(entry.owner).toLowerCase()) || entry.owner);
      const all = document.createElement('option'); all.value = ''; all.textContent = uiText('All users');
      filter.replaceChildren(all);
      for (const [id, name] of owners) {
        const option = document.createElement('option'); option.value = id; option.textContent = id === 'localfolder' ? 'LocalFolder' : name && name !== id ? `${name} · ${id}` : id;
        filter.appendChild(option);
      }
      const value = local ? localFilter : uploading ? uploadFilter : remoteFilter;
      filter.value = owners.has(value) ? value : '';
      if (local) localFilter = filter.value;
      else if (uploading) uploadFilter = filter.value;
      else remoteFilter = filter.value;
      updateBusy();
    }

    // Function Busy Controls
    function updateBusy() {
      const localBusy = busy || libraryBusy;
      filter.disabled = Boolean(busy || (page === 'library' && localBusy) || filter.options.length <= 1);
      remote.setBusy(busy); upload.setBusy(busy); library.setBusy(localBusy);
    }

    // Function Console Tree
    function renderRemote() {
      remote.render({ entries: visible(remoteEntries, remoteFilter), users, catalogueOnly: true, busy,
        selected: callbacks.remoteSelection, onToggle: callbacks.toggleRemote,
        inlineActionCount: 2,
        actions: (entry) => [
          { label: entry.downloaded ? uiText('Download again') : uiText('Download'), run: () => callbacks.download(entry.id) },
          ...(entry.downloaded && callbacks.openLocation ? [{ label: uiText('Open file location'), run: () => callbacks.openLocation(entry.id) }] : []),
        ],
        emptyText: remoteEntries.length ? uiText('No saves for this user.') : uiText('Browse the console to load its users and saves.') });
    }

    // Function Upload Tree
    function renderUpload() {
      if (!uploadData) return;
      upload.render({ ...uploadData, entries: visible(uploadData.entries, uploadFilter), users: uploadData.users || [], files, busy,
        emptyText: uiText('No ready saves in Save storage. Prepare a LocalFolder save for an account first.') });
    }

    // Function Local Tree
    function renderLibrary() {
      if (!libraryData) return;
      library.render({ ...libraryData, entries: visible(libraryData.entries, localFilter), busy: busy || libraryBusy,
        emptyText: libraryData.emptyText || uiText('No downloaded saves for this user. Refresh local files or download from the console.') });
    }

    filter.addEventListener('change', () => {
      if (page === 'library') { localFilter = filter.value; callbacks.localUser?.(localFilter); renderLibrary(); }
      else if (page === 'upload') { uploadFilter = filter.value; renderUpload(); }
      else { remoteFilter = filter.value; renderRemote(); callbacks.filterChanged?.(); }
    });

    // Function Tree Layout
    function applyLayout(enabled) {
      const next = Boolean(enabled);
      if (document.body.dataset.layout === (next ? 'cmp' : 'classic') && active === next) return false;
      active = next;
      document.body.dataset.layout = active ? 'cmp' : 'classic';
      for (const [button, label] of originalLabels) button.textContent = active ? uiText(labels[button.dataset.page] || label) : label;
      byId('cmpConnection').hidden = !active;
      for (const tree of [remote, upload, library]) tree.closeMenu();
      return true;
    }

    return {
      get active() { return active; }, applyLayout,
      setPage: (value) => { if (page !== value) { page = value; renderUsers(); } },
      setRemote: (entries, names) => { remoteEntries = entries; users = names; renderUsers(); renderRemote(); renderUpload(); },
      setFiles: (entries) => { localFiles = new Map(entries.map((entry) => [saveKey(entry), entry.files || []])); renderRemote(); renderUpload(); },
      setUpload: (value) => { uploadData = value; if (page === 'upload') renderUsers(); renderUpload(); },
      setLibrary: (value) => { libraryData = value; libraryBusy = Boolean(value.busy); localFilter = value.filter || ''; if (page === 'library') renderUsers(); renderLibrary(); },
      setLibraryBusy: (value) => { libraryBusy = Boolean(value); updateBusy(); },
      setBusy: (value) => { busy = value; updateBusy(); },
      syncSelection: () => { remote.syncSelection(); upload.syncSelection(); },
      visibleRemoteEntries: () => visible(remoteEntries, remoteFilter),
      resetRemote: () => { remote.clearState(); remoteEntries = []; users = []; localFiles.clear(); remoteFilter = ''; renderUsers(); renderRemote(); },
      resetLibrary: () => { library.clearState(); libraryData = null; localFilter = ''; libraryBusy = false; },
      reset: () => { remote.clearState(); upload.clearState(); remoteEntries = []; users = []; localFiles.clear(); remoteFilter = ''; uploadFilter = ''; uploadData = null; renderUsers(); renderRemote(); upload.render({ entries: [] }); },
    };
  }

  return { sizeText, saveKey, savePlatform, groupEntries, createLocalCopyIndicator, createTree, createController };
});
