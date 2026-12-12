(function expose(root, build) {
  const api = build();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.SavedAccounts = api;
})(typeof window === 'object' ? window : globalThis, function build() {
  const { t: uiText } = typeof module === 'object' && module.exports ? require('./i18n.js') : globalThis.GarlicI18n;
  const MANUAL = '__garlic_new_account__';

  // Function Parse Account ID
  // GarlicTransfer Enhanced: an Account ID typed by hand. Accepts the 16
  // hexadecimal characters (with or without 0x) and the decimal PSN account
  // ID shown by account ID lookup sites (any other length of digits),
  // converted exactly with BigInt.
  // Returns the 16 lowercase hexadecimal characters, or '' when invalid.
  function parseAccountId(value) {
    const text = String(value ?? '').trim().replace(/[\s_]/g, '');
    let number;
    if (/^0x[0-9a-f]{1,16}$/i.test(text)) number = BigInt(text);
    // Exactly 16 characters is the hexadecimal form the app shows everywhere,
    // even when it holds only digits; decimal PSN IDs are longer.
    else if (/^[0-9a-f]{16}$/i.test(text)) number = BigInt(`0x${text}`);
    else if (/^[0-9]{1,20}$/.test(text)) number = BigInt(text);
    else return '';
    if (number <= 0n || number > 0xffffffffffffffffn) return '';
    return number.toString(16).padStart(16, '0');
  }

  // Function Account Controls
  function create(document, bridge, { onTargetChange = () => {}, onAccountsRemoved = () => {}, isBusy = () => false, onStatus = () => {} } = {}) {
    const byId = id => document.getElementById(id);
    const current = byId('workspaceAccountId');
    const target = byId('targetAccountSelect');
    const useCurrent = byId('useCurrentAccountId');
    const add = byId('addCurrentAccountBtn');
    const rows = byId('savedAccountRows');
    const display = byId('savedAccountDisplay');
    const status = byId('savedAccountStatus');
    const empty = byId('savedAccountEmpty');
    const nameDialog = byId('accountNameDialog');
    const nameForm = byId('accountNameForm');
    const nameInput = byId('accountNameInput');
    const nameId = byId('accountNameId');
    const nameError = byId('accountNameError');
    const nameSave = byId('accountNameSaveBtn');
    const nameCancel = byId('accountNameCancelBtn');
    const nameHeading = byId('accountNameHeading');
    const nameDescription = byId('accountNameDescription');
    const nameIdField = byId('accountNameIdField');
    const nameIdInput = byId('accountNameIdInput');
    const nameIdLine = nameId?.closest('.account-name-current');
    const addManual = byId('addAccountIdBtn');
    let state = { accounts: [], selectedId: '', displayMode: 'name', useCurrent: true };
    let currentId = '', loaded = false, pending = false, busy = false;
    let pendingChange = null, loadError = null;
    let stateRevision = 0;
    let naming = null;
    const accountRows = new Map();
    let nameTimer = null, nameRun = null;
    const timers = document.defaultView || globalThis;
    const available = Boolean(bridge && ['getState', 'add', 'rename', 'remove', 'select', 'setDisplayMode', 'setUseCurrent']
      .every(method => typeof bridge[method] === 'function'));
    if (!available) state.useCurrent = false;
    const accountId = value => /^[0-9a-f]{16}$/i.test(String(value || '').trim()) ? String(value).trim().toLowerCase() : '';
    const activeId = () => state.useCurrent ? currentId : state.selectedId;

    // Function Account Label
    function currentLabel() {
      if (!currentId) return uiText('Not available');
      const name = state.accounts.find(account => account.id === currentId)?.name.trim();
      return name || currentId;
    }

    // Function Current Account
    function renderCurrentAccount() {
      if (!current) return;
      const label = currentLabel();
      current.textContent = label;
      current.title = currentId;
      current.setAttribute('aria-label', currentId ? uiText`${label}, Account ID ${currentId}` : label);
    }

    // Function Account Status
    function report(message, failed = false) {
      if (status) status.textContent = message;
      if (failed) onStatus(message);
    }

    // Function Account Busy
    function blocked() { return !loaded || pending || busy || isBusy(); }
    function updateBusy() {
      const disabled = blocked();
      if (target) target.disabled = disabled || state.useCurrent;
      if (useCurrent) useCurrent.disabled = disabled;
      if (display) display.disabled = disabled;
      if (add) {
        const duplicate = state.accounts.some(account => account.id === currentId);
        add.hidden = !loaded || Boolean(loadError) || !currentId || duplicate;
        add.disabled = disabled || !currentId || duplicate;
        add.title = duplicate ? uiText('This account is already saved.') : uiText('Add the current save account to the list.');
      }
      if (rows) for (const control of rows.querySelectorAll('input, button')) {
        control.disabled = control.tagName === 'INPUT' ? !loaded || busy || isBusy() : disabled;
      }
      if (nameInput) nameInput.disabled = disabled;
      if (nameIdInput) nameIdInput.disabled = disabled;
      if (addManual) addManual.disabled = disabled || !available;
      if (nameSave) nameSave.disabled = disabled;
      if (nameCancel) nameCancel.disabled = pending;
    }

    // Function Account Naming
    function openNameDialog(id, opener, offer = null) {
      if (blocked() || naming) return false;
      const manual = offer?.manual === true;
      const account = state.accounts.find(item => item.id === id);
      if (!manual && (!accountId(id) || account)) return false;
      if (!nameDialog || !nameForm || !nameInput) {
        report(uiText('Account naming is unavailable. Restart GarlicTransfer and try again.'), true);
        return false;
      }
      naming = { id: manual ? '' : id, opener, resolve: offer?.resolve, manual, select: offer?.select === true };
      if (nameId) nameId.textContent = manual ? '' : id;
      if (nameIdLine) nameIdLine.hidden = manual;
      if (nameIdField) nameIdField.hidden = !manual;
      if (nameIdInput) nameIdInput.value = '';
      if (nameError) nameError.textContent = '';
      if (nameHeading) nameHeading.textContent = uiText(manual ? 'Add an Account ID' : offer ? offer.kind === 'resign' ? 'Save account' : 'Save downloaded account' : 'Add account');
      if (nameDescription) nameDescription.textContent = uiText(manual ? 'Enter the Account ID of the PSN account to encrypt or resign saves for.' : offer
        ? offer.kind === 'resign' ? 'Save this Account ID for later use?' : 'Save this downloaded account for resigning?'
        : 'Choose a display name for this account.');
      if (nameCancel) nameCancel.textContent = uiText(offer && !manual ? 'Not now' : 'Cancel');
      nameInput.value = typeof offer?.name === 'string' ? offer.name.trim().slice(0, nameInput.maxLength > 0 ? nameInput.maxLength : 64) : '';
      updateBusy();
      if (!nameDialog.open) {
        if (typeof nameDialog.showModal === 'function') nameDialog.showModal();
        else nameDialog.setAttribute('open', '');
      }
      if (manual && nameIdInput) nameIdInput.focus();
      else {
        nameInput.focus();
        nameInput.select();
      }
      return true;
    }

    // Function Name Dialog Closing
    function closeNameDialog(result = 'dismissed') {
      if (!naming || pending) return;
      const previous = naming;
      naming = null;
      if (nameDialog?.open) {
        if (typeof nameDialog.close === 'function') nameDialog.close();
        else nameDialog.removeAttribute('open');
      }
      if (nameHeading) nameHeading.textContent = uiText('Add account');
      if (nameDescription) nameDescription.textContent = uiText('Choose a display name for this account.');
      if (nameCancel) nameCancel.textContent = uiText('Cancel');
      if (nameIdLine) nameIdLine.hidden = false;
      if (nameIdField) nameIdField.hidden = true;
      let opener = previous.opener;
      if (!opener?.isConnected || opener.disabled || opener.hidden) opener = add;
      if (!opener || opener.disabled || opener.hidden) opener = [useCurrent, target, display].find(control => control && !control.disabled && !control.hidden);
      opener?.focus();
      previous.resolve?.(result);
    }

    // Function Name Saving
    function flushNames() {
      timers.clearTimeout(nameTimer); nameTimer = null;
      if (nameRun) return nameRun;
      if (!loaded || ![...accountRows.values()].some(item => item.dirty && !item.composing && !item.failure)) return;
      const saving = mutate(async () => {
        let failure;
        for (;;) {
          const item = [...accountRows.values()].find(row => row.dirty && !row.composing && !row.failure);
          if (!item) return failure ? { warning: failure.message || 'Could not save an account name.' } : state;
          const value = item.input.value;
          item.saving = true;
          try {
            const result = await bridge.rename(item.id, value);
            item.dirty = item.input.value !== value;
            setNameFailure(item, null);
            item.saving = false;
            apply(result);
          } catch (error) {
            item.saving = false;
            if (item.input.value !== value) {
              item.dirty = item.input.value.trim() !== item.savedName;
              setNameFailure(item, null);
              continue;
            }
            item.dirty = true;
            const errorValue = error || new Error('Could not save the account name.');
            setNameFailure(item, errorValue);
            failure ||= errorValue;
            report(errorValue.message || uiText('Could not save the account name.'), true);
          }
        }
      }, 'Account name saved.', true, false);
      nameRun = saving;
      const clear = () => { if (nameRun === saving) nameRun = null; };
      saving.then(clear, clear);
      return saving;
    }

    // Function Name Error
    function setNameFailure(item, error) {
      item.failure = error;
      item.error.hidden = !error;
      item.error.textContent = error ? uiText(error.message || 'Could not save the account name.') : '';
      if (error) item.input.setAttribute('aria-invalid', 'true');
      else item.input.removeAttribute('aria-invalid');
    }

    // Function Name Changes
    function editName(item, immediate = false) {
      item.dirty = item.saving || item.input.value.trim() !== item.savedName;
      setNameFailure(item, null);
      if (!item.dirty || item.composing) return;
      timers.clearTimeout(nameTimer);
      if (immediate) flushNames();
      else nameTimer = timers.setTimeout(flushNames, 300);
    }

    // Function Account Row
    function createRow(account) {
      const row = document.createElement('tr');
      const idCell = document.createElement('td');
      const id = document.createElement('code'); id.textContent = account.id; idCell.appendChild(id);
      const nameCell = document.createElement('td');
      const input = document.createElement('input');
      input.type = 'text'; input.maxLength = 64; input.value = account.name;
      input.placeholder = 'Display name'; input.dataset.accountId = account.id;
      input.autocomplete = 'off'; input.spellcheck = false;
      input.setAttribute('aria-label', uiText`Name for ${account.id}`);
      const error = document.createElement('small');
      error.id = `account-name-error-${account.id}`; error.dataset.accountError = account.id;
      error.className = 'hint account-name-error'; error.hidden = true;
      error.setAttribute('role', 'status'); input.setAttribute('aria-describedby', error.id);
      const item = { id: account.id, row, input, error, savedName: account.name, dirty: false,
        saving: false, composing: false, failure: null };
      input.addEventListener('input', () => editName(item));
      input.addEventListener('change', () => editName(item, true));
      input.addEventListener('blur', () => editName(item, true));
      input.addEventListener('compositionstart', () => { item.composing = true; });
      input.addEventListener('compositionend', () => { item.composing = false; editName(item); });
      input.addEventListener('keydown', event => {
        if (event.key !== 'Enter' || event.isComposing || item.composing) return;
        event.preventDefault(); editName(item, true);
      });
      nameCell.append(input, error);
      const removeCell = document.createElement('td');
      const remove = document.createElement('button');
      remove.type = 'button'; remove.textContent = uiText('Remove'); remove.dataset.accountId = account.id;
      remove.dataset.action = 'remove';
      remove.setAttribute('aria-label', uiText`Remove ${account.id}`);
      remove.addEventListener('click', () => mutate(() => bridge.remove(account.id), 'Account removed.'));
      removeCell.appendChild(remove);
      row.append(idCell, nameCell, removeCell);
      return item;
    }

    // Function Account List
    function render() {
      renderCurrentAccount();
      if (target) {
        target.replaceChildren();
        const original = document.createElement('option');
        original.value = ''; original.textContent = uiText('Choose account…');
        target.appendChild(original);
        for (const account of state.accounts) {
          const option = document.createElement('option');
          option.value = account.id;
          option.textContent = state.displayMode === 'id' ? account.id : account.name || account.id;
          option.title = account.name ? `${account.name} · ${account.id}` : account.id;
          target.appendChild(option);
        }
        if (available) {
          const manualOption = document.createElement('option');
          manualOption.value = MANUAL;
          manualOption.textContent = uiText('Enter another Account ID…');
          target.appendChild(manualOption);
        }
        target.value = state.selectedId;
      }
      if (display) display.value = state.displayMode;
      if (useCurrent) useCurrent.checked = state.useCurrent;
      if (empty) empty.hidden = state.accounts.length > 0;
      if (rows) {
        for (const [id, item] of accountRows) {
          if (!state.accounts.some(account => account.id === id)) { item.row.remove(); accountRows.delete(id); }
        }
        for (const [index, account] of state.accounts.entries()) {
          let item = accountRows.get(account.id);
          if (!item) { item = createRow(account); accountRows.set(account.id, item); }
          item.savedName = account.name;
          if (!item.dirty && document.activeElement !== item.input && item.input.value !== account.name) item.input.value = account.name;
          if (rows.children[index] !== item.row) rows.insertBefore(item.row, rows.children[index] || null);
        }
      }
      updateBusy();
    }

    // Function Account State
    function apply(value, notify = false) {
      stateRevision++;
      const previous = activeId();
      const previousIds = state.accounts.map(account => account.id);
      const seen = new Set();
      const accounts = [];
      for (const item of Array.isArray(value?.accounts) ? value.accounts : []) {
        const id = accountId(item?.id);
        if (!id || seen.has(id)) continue;
        seen.add(id);
        accounts.push({ id, name: typeof item.name === 'string' ? item.name : '' });
      }
      const selected = accountId(value?.selectedId);
      state = { accounts, selectedId: seen.has(selected) ? selected : '', displayMode: value?.displayMode === 'id' ? 'id' : 'name', useCurrent: value?.useCurrent !== false };
      render();
      if (notify || previous !== activeId()) onTargetChange(activeId());
      const removed = previousIds.filter(id => !seen.has(id));
      if (removed.length && !value?.warning) onAccountsRemoved(removed);
      if (value?.warning) report(String(value.warning), true);
    }

    // Function Account Saving
    function mutate(action, message, queued = false, applyResult = true) {
      if (!queued && blocked()) { render(); return; }
      stateRevision++;
      const previous = pendingChange;
      pending = true; updateBusy();
      let resolveChange, rejectChange;
      const change = new Promise((resolve, reject) => { resolveChange = resolve; rejectChange = reject; });
      pendingChange = change;
      change.catch(() => {});
      (async () => {
        try {
          if (previous) await previous;
          const result = await action();
          if (applyResult) apply(result);
          if (!result?.warning) report(message);
        } catch (error) {
          render();
          report(error?.message || uiText('Could not save the account list.'), true);
          throw error;
        } finally {
          if (pendingChange === change) { pendingChange = null; pending = false; }
          updateBusy();
        }
      })().then(resolveChange, rejectChange);
      return change;
    }

    // Function Account Name Saving
    async function saveDialogName(event) {
      event.preventDefault();
      if (blocked() || !naming) return;
      if (nameError) nameError.textContent = '';
      if (naming.manual) {
        const typed = parseAccountId(nameIdInput?.value);
        if (!typed) {
          if (nameError) nameError.textContent = uiText('Enter 16 hexadecimal characters or a decimal PSN account ID.');
          nameIdInput?.focus();
          return;
        }
        if (state.accounts.some(account => account.id === typed)) {
          if (nameError) nameError.textContent = uiText('This account is already saved.');
          nameIdInput?.focus();
          return;
        }
        naming.id = typed;
      }
      const { id, select } = naming;
      const value = nameInput.value;
      try {
        await mutate(() => bridge.add(id, value), 'Account name saved.');
        // From the Library target list: use the new account right away.
        if (select && !state.useCurrent) await mutate(() => bridge.select(id), 'Target account selected.');
        closeNameDialog('saved');
      } catch (error) {
        if (nameError) nameError.textContent = uiText(error?.message || 'Could not save the account name.');
        nameInput.focus();
      }
    }
    nameForm?.addEventListener('submit', saveDialogName);
    nameCancel?.addEventListener('click', () => closeNameDialog());
    nameInput?.addEventListener('keydown', event => {
      if (event.key === 'Enter' && !event.isComposing) saveDialogName(event);
    });
    nameDialog?.addEventListener('keydown', event => {
      if (event.key === 'Escape') { event.preventDefault(); closeNameDialog(); }
    });
    nameDialog?.addEventListener('cancel', event => { event.preventDefault(); closeNameDialog(); });
    // Function = Closed Account Dialog
    nameDialog?.addEventListener('close', async () => {
      const previous = naming;
      if (!previous || nameDialog.open) return;
      while (pendingChange) {
        try { await pendingChange; } catch {}
        if (naming !== previous || nameDialog.open) return;
      }
      if (naming === previous && !nameDialog.open) {
        closeNameDialog(state.accounts.some(account => account.id === previous.id) ? 'saved' : 'dismissed');
      }
    });

    target?.addEventListener('change', () => {
      if (state.useCurrent) { render(); return; }
      if (target.value === MANUAL) {
        target.value = state.selectedId;
        openNameDialog('', target, { manual: true, select: true });
        return;
      }
      const selected = target.value;
      mutate(() => bridge.select(selected), selected ? 'Target account selected.' : 'Enter the target account ID in the save action.');
    });
    useCurrent?.addEventListener('change', () => {
      const enabled = useCurrent.checked;
      mutate(() => bridge.setUseCurrent(enabled), enabled ? 'Using each save’s current account.' : 'Choose the target account.');
    });
    addManual?.addEventListener('click', () => openNameDialog('', addManual, { manual: true }));
    // Function Add Account
    function addCurrentAccount(opener = add) {
      if (currentId && !state.accounts.some(account => account.id === currentId)) {
        openNameDialog(currentId, opener);
      }
    }

    // Function = Offer Account
    async function offerAccount(value, { name = '', opener = document.activeElement, kind = 'download' } = {}) {
      const id = accountId(value);
      if (!id || /^0+$/.test(id)) return false;
      for (;;) {
        await waitForChanges();
        if (blocked() || naming || document.querySelector('dialog[open]')) return false;
        const revision = stateRevision;
        const latest = await bridge.getState();
        if (revision !== stateRevision) continue;
        if (blocked() || naming || document.querySelector('dialog[open]')) return false;
        apply(latest);
        break;
      }
      if (state.accounts.some(account => account.id === id)) return 'known';
      return new Promise(resolve => {
        if (!openNameDialog(id, opener, { name, resolve, kind })) resolve(false);
      });
    }
    add?.addEventListener('click', () => addCurrentAccount());
    display?.addEventListener('change', () => {
      const mode = display.value;
      mutate(() => bridge.setDisplayMode(mode), 'Account display updated.');
    });
    render();
    const ready = available ? Promise.resolve().then(() => bridge.getState()).then(value => {
      loaded = true; apply(value, true); return true;
    }).catch(error => {
      loadError = error;
      report(error?.message || uiText('Could not load saved accounts.'), true);
      updateBusy(); return false;
    }) : Promise.resolve(false);

    // Function Account Waiting
    async function waitForChanges() {
      const captured = pendingChange;
      await ready;
      if (loadError) throw loadError;
      let change = captured || flushNames() || pendingChange;
      while (change) {
        await change;
        const next = flushNames() || pendingChange;
        if (!next || next === change) break;
        change = next;
      }
      const failed = [...accountRows.values()].find(item => item.dirty && item.failure);
      if (failed) throw failed.failure;
      if ([...accountRows.values()].some(item => item.dirty && item.composing)) {
        throw new Error('Finish editing the account name before continuing.');
      }
    }

    // Function Account Exit
    async function prepareClose() {
      await waitForChanges();
      if (naming && nameInput.value.trim() && !state.accounts.some(account => account.id === naming.id)) {
        throw new Error('Finish adding the account or cancel its name dialog before closing.');
      }
    }

    return {
      ready,
      addCurrentAccount,
      addAccountId: (opener = document.activeElement, select = false) => openNameDialog('', opener, { manual: true, select }),
      offerAccount,
      waitForChanges,
      prepareClose,
      setCurrentAccount(value) {
        const previous = activeId();
        currentId = accountId(value);
        renderCurrentAccount();
        updateBusy();
        if (loaded && previous !== activeId()) onTargetChange(activeId());
      },
      getSelectedId: () => state.selectedId,
      getTargetId: (fallback = '') => state.useCurrent ? currentId : state.selectedId || String(fallback || '').trim(),
      isUsingCurrent: () => state.useCurrent,
      setBusy(value) { busy = Boolean(value); updateBusy(); },
    };
  }
  return { create, parseAccountId };
});
