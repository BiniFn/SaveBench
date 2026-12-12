// Help page: search the questions, and Report a problem (a ZIP without
// personal details, a short summary to paste, a new GitHub issue).
(function (root) {
  const uiText = root.GarlicI18n?.t || ((source, ...values) =>
    (Array.isArray(source) ? source.reduce((text, part, index) => text + part + (index < values.length ? values[index] : ''), '') : source));
  const AREAS = new Set(['download', 'upload', 'pairing', 'library', 'garlicsaves', 'other']);
  const hide = text => (root.GarlicPrivateText ? root.GarlicPrivateText.redact(text) : text);

  // Function = Readable Size
  function readableSize(bytes) {
    const units = ['B', 'KB', 'MB', 'GB'];
    let value = Number(bytes) || 0, unit = 0;
    while (value >= 1024 && unit < units.length - 1) { value /= 1024; unit++; }
    return `${value.toFixed(unit ? 1 : 0)} ${units[unit]}`;
  }

  // Function = Report Details
  function reportDetails(document = root.document) {
    const value = id => document.getElementById(id);
    const area = value('reportArea')?.value;
    // The last lines of the log that report a failure, at the top of report.txt.
    const errors = String(value('log')?.textContent || '').split('\n')
      .filter(line => /\b(?:error|failed|refused|could not|cannot)\b/i.test(line)).slice(-10)
      .map(line => hide(line.replace(/\s+/g, ' ').trim()).slice(0, 400)).filter(Boolean);
    return {
      area: AREAS.has(area) ? area : 'other',
      text: hide(String(value('reportText')?.value || '').trim()).slice(0, 4000),
      includeLog: value('reportIncludeLog') ? value('reportIncludeLog').checked : true,
      errors,
    };
  }

  // Function = Wire Report
  function wireReport(api = root.saveTransfer, document = root.document) {
    const button = document.getElementById('bugReportBtn');
    const status = document.getElementById('bugReportStatus');
    if (!api?.bugReport || !button || !status || button.dataset.wired) return false;
    button.dataset.wired = '1';
    button.addEventListener('click', async () => {
      const details = reportDetails(document);
      const log = details.includeLog ? hide(document.getElementById('log')?.textContent || '') : '';
      button.disabled = true;
      status.textContent = uiText('Preparing the bug report…');
      try {
        const result = await api.bugReport(log, details);
        status.textContent = result ? uiText`Bug report saved: ${result.name} (${readableSize(result.bytes)}). Attach it to an issue on the project page.` : '';
      } catch (error) {
        status.textContent = uiText`Could not save the bug report: ${error?.message || String(error)}`;
      } finally {
        button.disabled = false;
      }
    });
    document.getElementById('bugSummaryBtn')?.addEventListener('click', async () => {
      try {
        const text = await api.bugSummary(reportDetails(document));
        await root.navigator.clipboard.writeText(text);
        status.textContent = uiText('Summary copied. Paste it in the issue.');
      } catch (error) {
        status.textContent = uiText`Could not copy the summary: ${error?.message || String(error)}`;
      }
    });
    document.getElementById('openIssueBtn')?.addEventListener('click', () => { void api.openIssues?.(); });
    return true;
  }

  // Function = Wire Search
  // Filters the questions as you type and opens the ones that match;
  // clearing the search folds them back.
  function wireSearch(document = root.document) {
    const input = document.getElementById('helpSearch');
    const page = document.getElementById('helpPage');
    const empty = document.getElementById('helpNoResult');
    if (!input || !page || input.dataset.wired) return false;
    input.dataset.wired = '1';
    const fold = text => text.toLocaleLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
    const opened = new Map();
    const apply = () => {
      const words = fold(input.value).split(/\s+/).filter(Boolean);
      let shown = 0;
      for (const item of page.querySelectorAll('details.faq')) {
        if (!opened.has(item)) opened.set(item, item.open);
        const match = words.every(word => fold(item.textContent || '').includes(word));
        item.hidden = !match;
        if (match) shown++;
        item.open = words.length ? match : opened.get(item);
      }
      if (!words.length) opened.clear();
      for (const heading of page.querySelectorAll('.help-group')) {
        let next = heading.nextElementSibling, visible = false;
        while (next && !next.classList.contains('help-group') && next.matches('details.faq')) {
          if (!next.hidden) visible = true;
          next = next.nextElementSibling;
        }
        heading.hidden = !visible;
      }
      if (empty) empty.hidden = !words.length || shown > 0;
    };
    input.addEventListener('input', apply);
    input.addEventListener('keydown', event => {
      if (event.key === 'Escape' && input.value) { input.value = ''; apply(); event.stopPropagation(); }
    });
    return true;
  }

  root.GarlicHelp = { wireReport, wireSearch, reportDetails, readableSize };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.GarlicHelp;
  if (root.document && root.saveTransfer) {
    const start = () => { wireSearch(); wireReport(); };
    if (root.document.readyState === 'loading') root.document.addEventListener('DOMContentLoaded', start, { once: true });
    else start();
  }
})(typeof window !== 'undefined' ? window : globalThis);
