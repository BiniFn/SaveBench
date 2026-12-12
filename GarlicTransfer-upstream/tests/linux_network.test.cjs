const test = require('node:test');
const assert = require('node:assert/strict');
const childProcess = require('node:child_process');
const os = require('node:os');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { createRequire } = require('node:module');

const host = '192.168.0.220';

function freshNetwork() {
  const filename = require.resolve('../electron/windows_network.cjs');
  const module = { exports: {} };
  vm.runInNewContext(fs.readFileSync(filename, 'utf8'), {
    module, require: createRequire(filename), __dirname: path.dirname(filename), process, Buffer,
  }, { filename });
  return module.exports;
}

function linux(t, interfaces, { disabled = false, routeError = null } = {}) {
  const platform = Object.getOwnPropertyDescriptor(process, 'platform');
  Object.defineProperty(process, 'platform', { ...platform, value: 'linux' });
  t.after(() => Object.defineProperty(process, 'platform', platform));
  const commands = [];
  t.mock.method(childProcess, 'execFile', (file, args, options, done) => {
    commands.push(args);
    assert.equal(file, 'ip');
    assert.equal(args.join(' '), `-j route get ${host}`);
    if (routeError) return done(Object.assign(new Error(routeError), { code: 1 }), '', routeError);
    done(null, JSON.stringify([{ dev: 'wlan0' }]), '');
  });
  t.mock.method(os, 'networkInterfaces', () => interfaces);
  const read = fs.readFileSync;
  t.mock.method(fs, 'readFileSync', (file, ...args) => {
    if (String(file).includes('/proc/sys/net/ipv6/conf/') && String(file).endsWith('disable_ipv6')) {
      return disabled ? '1' : '0';
    }
    return read(file, ...args);
  });
  return commands;
}

const linkLocal = { address: 'fe80::1234:5678:abcd:ef01', family: 6, internal: false };

test('Linux reports the selected adapter and automatic IPv6 channel', async t => {
  const commands = linux(t, { wlan0: [linkLocal, { address: '192.168.0.111', family: 4, internal: false }] });
  const status = await freshNetwork().getNetworkStatus(host);
  assert.equal(status.interfaceAlias, 'wlan0');
  assert.equal(status.profile, 'Linux');
  assert.equal(status.ipv6Enabled, true);
  assert.equal(status.ipv6BindingAvailable, true);
  assert.equal(status.ipv6SystemDisabled, false);
  assert.equal(status.linkLocalAddress, linkLocal.address);
  assert.equal(commands.length, 1);
});

test('Linux reports IPv6 unavailable on an adapter without IPv6', async t => {
  await linux(t, { wlan0: [{ address: '192.168.0.111', family: 4, internal: false }] });
  const status = await freshNetwork().getNetworkStatus(host);
  assert.equal(status.ipv6Enabled, false);
  assert.equal(status.ipv6BindingAvailable, false);
  assert.equal(status.linkLocalAddress, '');
});

test('Linux distinguishes an adapter-level IPv6 disable from a missing binding', async t => {
  await linux(t, { wlan0: [linkLocal] }, { disabled: true });
  const status = await freshNetwork().getNetworkStatus(host);
  assert.equal(status.ipv6Enabled, false);
  assert.equal(status.ipv6BindingAvailable, true);
  assert.equal(status.ipv6SystemDisabled, true);
  assert.equal(status.linkLocalAddress, linkLocal.address);
});

test('Linux validates hosts before invoking the route command', async t => {
  const commands = linux(t, { wlan0: [linkLocal] });
  await assert.rejects(freshNetwork().getNetworkStatus('not-an-ip'), /valid IPv4/);
  assert.deepEqual(commands, []);
});

test('Linux surfaces route discovery errors', async t => {
  await linux(t, { wlan0: [linkLocal] }, { routeError: 'Network is unreachable' });
  await assert.rejects(freshNetwork().getNetworkStatus(host), /Network is unreachable/);
});


test('Linux exposes network status without exposing the Windows firewall action', t => {
  const platform = Object.getOwnPropertyDescriptor(process, 'platform');
  Object.defineProperty(process, 'platform', { ...platform, value: 'linux' });
  t.after(() => Object.defineProperty(process, 'platform', platform));
  const exposed = {};
  const context = vm.createContext({ process, require(name) {
    assert.equal(name, 'electron');
    return { contextBridge: { exposeInMainWorld: (name, value) => { exposed[name] = value; } }, ipcRenderer: {} };
  } });
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../electron/preload.cjs'), 'utf8'), context);
  assert.equal(exposed.saveTransfer.networkStatusAvailable, true);
  assert.equal(exposed.saveTransfer.firewallAvailable, false);
});
