const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const zlib = require('node:zlib');
const { JSDOM } = require('jsdom');
const { buildBugReport, summaryText, crc32 } = require('../electron/bug_report.cjs');

// Function = Read Zip
function readZip(buffer) {
  const files = {};
  let offset = 0;
  while (buffer.readUInt32LE(offset) === 0x04034b50) {
    const crc = buffer.readUInt32LE(offset + 14);
    const size = buffer.readUInt32LE(offset + 18);
    const nameLength = buffer.readUInt16LE(offset + 26);
    const name = buffer.toString('utf8', offset + 30, offset + 30 + nameLength);
    const start = offset + 30 + nameLength;
    const data = zlib.inflateRawSync(buffer.subarray(start, start + size));
    assert.equal(crc32(data), crc, `${name} checksum`);
    files[name] = data.toString('utf8');
    offset = start + size;
  }
  assert.equal(buffer.readUInt32LE(buffer.length - 22), 0x06054b50);
  return files;
}

const osModule = {
  type: () => 'Windows_NT', release: () => '10.0.26100', platform: () => 'win32', arch: () => 'x64',
  totalmem: () => 16 * 1024 ** 3, cpus: () => new Array(8).fill({}),
  networkInterfaces: () => ({ 'Wi-Fi': [{ family: 'IPv4', address: '192.168.1.20', internal: false }] }),
};

test('the bug report holds what happened and the log, without personal details or keys', () => {
  const problem = { area: 'upload', text: 'Upload stops\nfrom C:\\Users\\Someone\\Saves', errors: ['Upload failed: 192.168.1.20 closed the connection'] };
  const files = readZip(buildBugReport({
    app: { version: '0.4.23', packaged: true }, settings: { uiLanguage: 'zh-CN', workerKey: 'secret-key', useRemoteOracle: true },
    log: '10:00 using 192.168.1.20:9022\n10:01 Saved to C:\\Users\\Someone\\Saves\\a.zip\n', osModule, problem,
    garlic: { level: 'busy', queued: 12, workersOnline: 4 }, versions: { electron: '28', chrome: '120', node: '18' },
  }));
  assert.deepEqual(Object.keys(files), ['report.txt', 'activity-log.txt']);
  const report = files['report.txt'];
  assert.match(report, /^GarlicTransfer bug report/);
  assert.match(report, /While: Upload\nWhat happened:\n  Upload stops/);
  assert.match(report, /closed the connection/);
  assert.match(report, /busy: 12 job\(s\) waiting, 4 worker\(s\) online/);
  assert.match(report, /Wi-Fi: IPv4/);
  assert.doesNotMatch(report + files['activity-log.txt'], /secret-key|Someone|192\.168\.1\.20/);
  const noLog = readZip(buildBugReport({ app: {}, settings: {}, log: 'x', osModule, problem: { includeLog: false, area: 'nope' } }));
  assert.deepEqual(Object.keys(noLog), ['report.txt']);
  assert.match(noLog['report.txt'], /While: Something else\nWhat happened:\n  \(not described\)/);
  const summary = summaryText({ app: { version: '0.4.23' }, osModule, problem });
  assert.match(summary, /^GarlicTransfer 0\.4\.23\nSystem: Windows_NT 10\.0\.26100 \(x64\)\nWhile: Upload/);
  assert.doesNotMatch(summary, /Someone|192\.168\.1\.20/);
});

// Function = Help Page
function helpPage() {
  const html = fs.readFileSync(path.join(__dirname, '../electron/index.html'), 'utf8');
  const start = html.indexOf('<section id="helpPage"'), end = html.indexOf('</section>', start) + 10;
  const dom = new JSDOM(`${html.slice(start, end)}<div id="log">10:00 Paired with 192.168.1.20\n10:02 Upload failed: refused\n</div>`,
    { url: 'http://localhost/', runScripts: 'outside-only' });
  dom.window.eval(fs.readFileSync(path.join(__dirname, '../electron/private_text.js'), 'utf8'));
  dom.window.eval(fs.readFileSync(path.join(__dirname, '../electron/help.js'), 'utf8'));
  return dom;
}

test('the Help search shows matching questions, hides empty groups and says when nothing matches', () => {
  const dom = helpPage();
  try {
    const { document, Event } = dom.window;
    assert.equal(dom.window.GarlicHelp.wireSearch(document), true);
    const input = document.getElementById('helpSearch');
    const items = [...document.querySelectorAll('details.faq')];
    const before = items.map(item => item.open);
    input.value = 'CUSA'; input.dispatchEvent(new Event('input'));
    const shown = items.filter(item => !item.hidden);
    assert.equal(shown.length, 1);
    assert.match(shown[0].querySelector('summary').textContent, /PS4 save/);
    assert.equal(shown[0].open, true);
    assert.deepEqual([...document.querySelectorAll('.help-group')].filter(group => !group.hidden).map(group => group.textContent), ['Transfers']);
    input.value = 'zzzz'; input.dispatchEvent(new Event('input'));
    assert.equal(document.getElementById('helpNoResult').hidden, false);
    input.value = ''; input.dispatchEvent(new Event('input'));
    assert.deepEqual(items.map(item => item.open), before, 'back as it was');
    assert.ok(items.every(item => !item.hidden));
  } finally {
    dom.window.close();
  }
});

test('Report a problem sends what happened and the failing log lines, hidden, and copies a summary', async () => {
  const dom = helpPage();
  try {
    const { document } = dom.window;
    const sent = [], copied = [], opened = [];
    Object.defineProperty(dom.window.navigator, 'clipboard', { value: { writeText: async text => copied.push(text) } });
    const api = {
      bugReport: async (log, details) => { sent.push([log, details]); return { name: 'r.zip', bytes: 2048 }; },
      bugSummary: async details => `summary ${details.area}`,
      openIssues: async () => opened.push(true),
    };
    assert.equal(dom.window.GarlicHelp.wireReport(api, document), true);
    document.getElementById('reportArea').value = 'pairing';
    document.getElementById('reportText').value = 'Pairing loops at 192.168.1.20';
    document.getElementById('bugReportBtn').click();
    await new Promise(resolve => setTimeout(resolve, 0));
    assert.match(sent[0][0], /Paired with \[hidden\]/);
    assert.deepEqual(JSON.parse(JSON.stringify(sent[0][1])), { area: 'pairing', text: 'Pairing loops at [hidden]', includeLog: true, errors: ['10:02 Upload failed: refused'] });
    assert.match(document.getElementById('bugReportStatus').textContent, /r\.zip \(2\.0 KB\)/);
    document.getElementById('reportIncludeLog').checked = false;
    document.getElementById('bugReportBtn').click();
    await new Promise(resolve => setTimeout(resolve, 0));
    assert.equal(sent[1][0], '', 'no log when unchecked');
    document.getElementById('bugSummaryBtn').click();
    await new Promise(resolve => setTimeout(resolve, 0));
    assert.deepEqual(copied, ['summary pairing']);
    document.getElementById('openIssueBtn').click();
    assert.deepEqual(opened, [true]);
  } finally {
    dom.window.close();
  }
});
