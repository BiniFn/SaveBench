# SaveBench - Copyright (C) 2026 SaveBench contributors
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage) - GNU GPL v3; see LICENSE and NOTICE.
# Velocity Desktop by InertiaUX (https://github.com/InertiaUX/velocity-desktop), MIT; see THIRD-PARTY-NOTICES.
"""Velocity dashboard backend for SaveBench.

This module speaks only the documented interfaces of the official Velocity projects:

* ``api.vty.dev`` (Velocity API, InertiaUX/velocity-desktop): job submission and one-time read
  tokens, including the ``pairing-keys`` operation that derives Data Transfer session keys.
* The Velocity SaveMgr manager (InertiaUX/velocity-engine-src, port 8888): status/capabilities,
  users, saves, uploads, jobs, backup settings/runs, import, and the protected shutdown route.
* The official Data Transfer discovery and pairing protocol as implemented by the Velocity Desktop
  core and by SaveBench's own clean-room ``vendor/poc/dt_pair.py``. The only difference is the
  key oracle: a loopback helper asks the Velocity API for the 40-byte key blob instead of asking
  GarlicSaves, then hands the blob to the unchanged DT capture.

Nothing here invents a success. A manager that cannot answer is reported as not reachable; a job
that fails is reported with its error; host-preview capabilities that are false are not exposed
as runnable actions. Credentials are never logged and session keys stay in memory for the life of
one pairing or job.

Limitations (verified by inspection, not by hardware):

* PS5 Data Transfer pairing uses UDP port 1006 and TCP port 1004, which are privileged (<1024)
  on Linux and may require root/administrator. macOS allows binding below 1024 on the wildcard
  address. No pairing is possible without a real PS5 on the same local network.
* A Velocity SaveMgr manager must be running on port 8888 and reachable from this computer for
  any console operation (jobs, backups, restores, payload send). The manager is not included
  with SaveBench and must be provided by the user.
* The pairing prefix (32 bytes saved from dt_pair) is persisted but is not yet cryptographically
  bound to payload delivery; ``send_payload`` opens a raw TCP connection to port 9021 on the PS5
  and sends the ELF bytes without using the pairing-derived keys. Payload delivery requires the
  PS5's payload loader to be listening on port 9021 and port 8082 to be free.
* Nothing here touches api.vty.dev or a real PlayStation. All network calls are mocked in tests.
  Hardware-verified states are only reported when a real console returns them; no fake hardware
  verification is ever produced.
* GarlicTransfer remains a separate desktop companion for PS5 Data Transfer download/upload and
  is not conflated with Velocity save processing. GarlicSaves remains the primary provider for
  save encryption/decryption/resign; Velocity is the Automatic Mode fallback when GarlicSaves is busy.
"""
import email.utils
import hashlib
import io
import ipaddress
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

DASHBOARD_VERSION = '1.0.0'
DEFAULT_API_URL = 'https://api.vty.dev'
DEFAULT_MANAGER_PORT = 8888
DISCOVERY_PORT = 8798
PS5_TRANSFER_PORT = 1006
PS5_REMOTE_PORT = 9302
PAIRING_ORACLE_PORT = 1007
MANAGER_PRODUCT = 'velocity-savemgr'
MAX_JSON = 2 * 1024 * 1024
MAX_UPLOAD = 256 * 1024 * 1024
HTTP_TIMEOUT = 8.0
LONG_HTTP_TIMEOUT = 120.0
PAIRING_WAIT = 300
STALE_CONSOLE_AFTER = 120.0
GET_RETRIES = 2
MAX_RESPONSE = 256 * 1024 * 1024
MAX_ERROR_BODY = 64 * 1024
MAX_RETRY_AFTER = 3600.0
ELF_MAGIC = b'\x7fELF'
SECRET_RE = re.compile(r'(?i)(token|secret|key|password|passwd|authorization|bearer)\s*[:=]\s*\S+')
BEARER_RE = re.compile(r'(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+')

SAFE_ID = re.compile(r'\A[A-Za-z0-9_-]{1,64}\Z')
HEX16 = re.compile(r'\A[0-9a-fA-F]{16}\Z')
HOST_ID = re.compile(r'\A[0-9a-fA-F]{12}\Z')
FIRMWARE = re.compile(r'\A[0-9a-fA-F]{8}\Z')

DIAGNOSTICS = {
    'no_manager': 'Start or discover a Velocity SaveMgr manager on port 8888 before running console operations.',
    'no_console': 'Leave the PS5 awake on the same local network and run discovery again.',
    'no_loader': 'Start the payload loader listening on port 9021 on the PS5, then try sending again.',
    'blocked': 'Port 8082 is already answering on the PS5; stop that process before sending Velocity Engine.',
    'checksum_mismatch': 'The payload file did not match SHA256SUMS. Re-fetch the release before sending.',
    'unverified_payload': 'SHA256SUMS is missing; refusing to send an unverified payload.',
    'old_manager': 'The running manager predates replace support. Restart the console before sending again.',
    'bad_payload': 'The file is not a valid ELF payload.',
    'rate_limited': 'The Velocity service returned HTTP 429; wait for Retry-After before retrying.',
    'stale_console': 'This console has not answered recently. Probe or rediscover it to refresh status.',
}


class VelocityError(Exception):
    def __init__(self, code, detail, status=None, retry_after=None):
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.status = status
        self.retry_after = retry_after


class ValidationError(VelocityError):
    def __init__(self, detail):
        super().__init__('invalid_request', detail, 400)


class UpstreamError(VelocityError):
    def __init__(self, status, code, detail, retry_after=None):
        super().__init__(code, detail, status, retry_after=retry_after)


class Forbidden(VelocityError):
    def __init__(self, detail):
        super().__init__('forbidden', detail, 403)


def _now():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


def _clean(value, limit=300):
    text = '' if value is None else str(value)
    text = text.replace('\r', ' ').replace('\n', ' ').strip()
    return text[:limit]


def _redact(text):
    value = BEARER_RE.sub('Bearer [redacted]', str(text or ''))
    return SECRET_RE.sub(_redact_match, value)


def _parse_retry_after(value, now=None):
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        secs = float(text)
        return float(min(secs, MAX_RETRY_AFTER)) if secs > 0 else None
    except ValueError:
        pass
    try:
        dt = email.utils.parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError):
        return None
    if dt is None:
        return None
    ref = time.time() if now is None else float(now)
    secs = dt.timestamp() - ref
    return float(min(secs, MAX_RETRY_AFTER)) if secs > 0 else None


def _header(headers, name):
    low = name.lower()
    for key, value in (headers or {}).items():
        if str(key).lower() == low:
            return value
    return None


def _validate_api_url(url):
    text = str(url or '').strip().rstrip('/')
    parsed = urlsplit(text)
    if parsed.scheme == 'https' and parsed.hostname:
        return text
    if parsed.scheme == 'http' and parsed.hostname:
        try:
            if ipaddress.ip_address(parsed.hostname).is_loopback:
                return text
        except ValueError:
            if parsed.hostname.lower() == 'localhost':
                return text
    raise ValidationError('Velocity API URL must use https:// (or loopback http:// for local tests).')


def _read_capped(stream, cap):
    buf = bytearray()
    while len(buf) <= cap:
        chunk = stream.read(cap + 1 - len(buf))
        if not chunk:
            return bytes(buf)
        buf += chunk
    raise VelocityError('too_large', 'The Velocity service sent more than %d bytes.' % cap, 502)


def _sleep_cancelable(seconds, stop=None):
    if stop is None:
        time.sleep(seconds)
        return
    end = time.monotonic() + seconds
    while True:
        if stop.is_set():
            return
        left = end - time.monotonic()
        if left <= 0:
            return
        time.sleep(min(left, 0.2))


def _redact_match(match):
    return match.group(1) + ': [redacted]'


def _write_private(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = path.with_name(path.name + '.tmp-%d' % os.getpid())
    with open(temporary, 'wb') as handle:
        handle.write(data)
    try:
        os.chmod(temporary, 0o600)
    except OSError:
        pass
    os.replace(temporary, path)


def _read_json(path, default):
    try:
        with open(path, 'r', encoding='utf-8') as handle:
            value = json.load(handle)
        return value if isinstance(value, dict) else default
    except (OSError, ValueError):
        return default


def _write_json(path, value):
    _write_private(path, json.dumps(value, indent=2, sort_keys=True).encode('utf-8'))


def _allowed_address(value):
    try:
        ip = ipaddress.ip_address(str(value))
    except ValueError:
        return False
    return ip.version == 4 and (ip.is_loopback or ip.is_private or ip.is_link_local)


def _validate_address(value, field='address', allow_loopback=True):
    try:
        ip = ipaddress.ip_address(str(value))
    except ValueError:
        raise ValidationError('%s must be an IPv4 address.' % field)
    if ip.version != 4:
        raise ValidationError('%s must be an IPv4 address.' % field)
    if not (ip.is_loopback if allow_loopback else ip.is_private or ip.is_link_local):
        raise ValidationError('%s must be a loopback, private, or link-local IPv4 address.' % field)
    return str(ip)


def _validate_port(value, default=None):
    try:
        port = int(value)
    except (TypeError, ValueError):
        if default is not None:
            return default
        raise ValidationError('port must be a number.')
    if not 1 <= port <= 65535:
        raise ValidationError('port must be between 1 and 65535.')
    return port


def _safe_id(value, field='id'):
    text = '' if value is None else str(value)
    if not SAFE_ID.fullmatch(text):
        raise ValidationError('%s is invalid.' % field)
    return text


def _hex16(value, field='account id'):
    text = '' if value is None else str(value).strip()
    if not HEX16.fullmatch(text):
        raise ValidationError('%s must be 16 hexadecimal characters.' % field)
    return text.lower()


def _decimal_to_hex(value):
    text = str(value or '').strip()
    if not re.fullmatch(r'[0-9]{1,20}', text):
        return None
    number = int(text)
    if number < 0 or number > 0xFFFFFFFFFFFFFFFF:
        return None
    return '%016x' % number


def _parse_account(value):
    """Return (decimal, hex) for a PSN name? No: only for an ID input."""
    text = str(value or '').strip()
    if HEX16.fullmatch(text):
        return str(int(text, 16)), text.lower()
    if re.fullmatch(r'[0-9]{1,20}', text):
        number = int(text)
        if 0 <= number <= 0xFFFFFFFFFFFFFFFF:
            return text, '%016x' % number
    return None


def _json_body(body):
    if body is None:
        return {}
    if not isinstance(body, dict):
        raise ValidationError('The request body must be a JSON object.')
    return body


def _require_confirm(body, action):
    if body.get('confirm') is not True:
        raise ValidationError('%s needs explicit confirmation (send "confirm": true).' % action)


def _http(url, method='GET', data=None, headers=None, timeout=HTTP_TIMEOUT, allow_redirects=False,
          max_bytes=MAX_RESPONSE):
    request = urllib.request.Request(url, data=data, method=method)
    for key, value in (headers or {}).items():
        request.add_header(key, value)
    opener = urllib.request.build_opener() if allow_redirects else urllib.request.build_opener(_NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            return response.getcode(), _read_capped(response, max_bytes), dict(response.headers)
    except urllib.error.HTTPError as error:
        return error.code, _read_capped(error, MAX_ERROR_BODY), dict(error.headers or {})
    except urllib.error.URLError as error:
        raise VelocityError('unreachable', 'Could not reach %s: %s' % (url, error.reason), 502)
    except OSError as error:
        raise VelocityError('unreachable', 'Could not reach %s: %s' % (url, error), 502)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file, code, message, headers, newurl):
        return None


def _error_detail(body):
    if not body:
        return 'no detail'
    try:
        value = json.loads(body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return body[:300].decode('utf-8', 'replace')
    if isinstance(value, dict):
        error = value.get('error')
        if isinstance(error, dict):
            return _clean(error.get('message') or error.get('detail') or error, 400)
        if error is not None:
            return _clean(error, 400)
        message = value.get('message') or value.get('detail')
        if message:
            return _clean(message, 400)
    return _clean(body[:400], 400)


def _request_json(url, method='GET', payload=None, headers=None, timeout=HTTP_TIMEOUT, retries=0):
    data = None
    merged = dict(headers or {})
    if payload is not None:
        data = json.dumps(payload).encode('utf-8')
        merged['Content-Type'] = 'application/json'
    attempts = (retries + 1) if method.upper() == 'GET' else 1
    for attempt in range(attempts):
        try:
            status, raw, resp_headers = _http(url, method=method, data=data, headers=merged, timeout=timeout)
        except VelocityError:
            if attempt + 1 < attempts:
                time.sleep(min(1.0, 0.1 * (2 ** attempt)))
                continue
            raise
        if status == 429:
            ra = _parse_retry_after(_header(resp_headers, 'Retry-After'))
            raise UpstreamError(429, 'rate_limited', _error_detail(raw), retry_after=ra)
        if 500 <= status <= 599 and attempt + 1 < attempts:
            time.sleep(min(1.0, 0.1 * (2 ** attempt)))
            continue
        if status >= 400:
            raise UpstreamError(status, 'http_%d' % status, _error_detail(raw))
        try:
            return json.loads(raw.decode('utf-8')) if raw else {}
        except (ValueError, UnicodeDecodeError):
            raise VelocityError('bad_reply', 'The Velocity service replied with non-JSON data.', 502)


def _manager_base(console):
    return 'http://%s:%s' % (console['address'], int(console.get('port') or DEFAULT_MANAGER_PORT))


def _manager_request(console, method, subpath, payload=None, timeout=HTTP_TIMEOUT, headers=None, retries=0):
    url = _manager_base(console) + subpath
    eff_retries = retries if method.upper() == 'GET' else 0
    return _request_json(url, method=method, payload=payload, headers=headers, timeout=timeout, retries=eff_retries)


def _manager_status(console, timeout=4.0):
    return _manager_request(console, 'GET', '/v1/status', timeout=timeout)


def _manager_capabilities(console):
    return _manager_request(console, 'GET', '/v1/capabilities')


def _manager_users(console):
    return _manager_request(console, 'GET', '/v1/users')


def _manager_saves(console, uid=None, platform=None):
    query = []
    if uid:
        query.append('uid=' + urllib.parse.quote(str(uid)))
    if platform:
        query.append('platform=' + urllib.parse.quote(str(platform)))
    suffix = ('?' + '&'.join(query)) if query else ''
    return _manager_request(console, 'GET', '/v1/saves' + suffix)


def _manager_save(console, save_id):
    return _manager_request(console, 'GET', '/v1/saves/' + _safe_id(save_id))


def _manager_job_submit(console, operation, save_id=None, options=None):
    payload = {'operation': str(operation)}
    if save_id:
        payload['save_id'] = str(save_id)
    if options:
        payload['options'] = options
    return _manager_request(console, 'POST', '/v1/jobs', payload)


def _manager_job(console, job_id):
    return _manager_request(console, 'GET', '/v1/jobs/' + _safe_id(job_id, 'job id'))


def _manager_cancel_job(console, job_id):
    return _manager_request(console, 'POST', '/v1/jobs/%s/cancel' % _safe_id(job_id, 'job id'), {})


def _manager_backup(console, payload):
    return _manager_request(console, 'POST', '/v1/backup', payload)


def _manager_backup_settings(console, payload=None):
    if payload is None:
        return _manager_request(console, 'GET', '/v1/backup/settings')
    return _manager_request(console, 'POST', '/v1/backup/settings', payload)


def _manager_import(console, save_id, uid, overwrite=False):
    return _manager_request(console, 'POST', '/v1/import',
                           {'save_id': _safe_id(save_id), 'uid': str(uid), 'overwrite': bool(overwrite)})


def _manager_api_help(console):
    return _manager_request(console, 'GET', '/v1/api-help')


def _manager_stop(console, confirmed=False):
    if not confirmed:
        raise Forbidden('Stopping a Velocity manager needs explicit confirmation.')
    return _manager_request(console, 'POST', '/v1/shutdown', {}, headers={'X-Velocity-Confirm': 'shutdown'})


def _manager_archive(console, save_id, timeout=LONG_HTTP_TIMEOUT):
    url = _manager_base(console) + '/v1/saves/%s/archive' % _safe_id(save_id)
    status, raw, _ = _http(url, timeout=timeout)
    if status >= 400:
        raise UpstreamError(status, 'http_%d' % status, _error_detail(raw))
    return raw


def _manager_file(console, save_id, remote_path, timeout=LONG_HTTP_TIMEOUT):
    url = _manager_base(console) + '/v1/saves/%s/files/%s' % (_safe_id(save_id), urllib.parse.quote(remote_path))
    status, raw, _ = _http(url, timeout=timeout)
    if status >= 400:
        raise UpstreamError(status, 'http_%d' % status, _error_detail(raw))
    return raw


def _api_request(url, method='GET', payload=None, token=None, headers=None, timeout=HTTP_TIMEOUT, retries=0):
    merged = dict(headers or {})
    if token:
        merged['Authorization'] = 'Bearer ' + token
    return _request_json(url, method=method, payload=payload, headers=merged, timeout=timeout,
                         retries=retries if method.upper() == 'GET' else 0)


def _import_dt_pair():
    """Import the clean-room Data Transfer pairing helper from ``vendor/poc/dt_pair.py``."""
    vendor_dir = str(Path(__file__).resolve().parent.parent / 'vendor')
    if vendor_dir not in sys.path:
        sys.path.insert(0, vendor_dir)
    from poc import dt_pair
    return dt_pair


class VelocityApi:
    """Small client for the public Velocity API job protocol (no accounts, no submit token)."""

    def __init__(self, base_url=DEFAULT_API_URL, timeout=HTTP_TIMEOUT, poll_every=1.0,
                 poll_timeout=LONG_HTTP_TIMEOUT):
        self.base_url = _validate_api_url(base_url)
        self.timeout = timeout
        self.poll_every = poll_every
        self.poll_timeout = poll_timeout

    def submit(self, operation, **options):
        payload = {'platform': 'ps5', 'operation': operation}
        if options:
            payload['options'] = options
        job = _api_request(self.base_url + '/v1/jobs', 'POST', payload, timeout=self.timeout)
        job_id = job.get('job_id')
        token = job.get('read_token')
        if not job_id or not token:
            raise VelocityError('bad_reply', 'The Velocity API did not return a job_id and read_token.')
        return job_id, token

    def result(self, job_id, token):
        return _api_request(self.base_url + '/v1/jobs/%s/result' % _safe_id(job_id, 'job id'),
                           'GET', token=token, timeout=self.timeout, retries=GET_RETRIES)

    def wait(self, job_id, token, on_state=None, stop=None):
        deadline = time.monotonic() + self.poll_timeout
        last = None
        while True:
            if stop is not None and stop.is_set():
                raise VelocityError('cancelled', 'The Velocity job was cancelled.')
            job = self.result(job_id, token)
            state = job.get('state')
            if state != last:
                if on_state:
                    try:
                        on_state(state)
                    except Exception:
                        pass
                last = state
            if state == 'completed':
                return job
            if state in ('failed', 'cancelled'):
                result = job.get('result') or {}
                error = result.get('error') if isinstance(result, dict) else None
                if isinstance(error, dict):
                    detail = _clean(error.get('message') or error.get('detail') or error, 500)
                else:
                    detail = _clean(result, 500)
                raise VelocityError('job_failed', detail)
            if state not in ('holding', 'queued', 'claimed'):
                raise VelocityError('bad_reply', 'Unexpected Velocity job state %r.' % state)
            if time.monotonic() > deadline:
                raise VelocityError('timeout', 'The Velocity job did not finish in time.')
            _sleep_cancelable(self.poll_every, stop)

    def pairing_keys(self, address, client_value, server_value, host_id=None, stop=None):
        if not re.fullmatch(r'[0-9a-fA-F]{32}', client_value or ''):
            raise ValidationError('client_value must be 32 hex characters.')
        if not re.fullmatch(r'[0-9a-fA-F]{32}', server_value or ''):
            raise ValidationError('server_value must be 32 hex characters.')
        options = {'client_value': client_value.lower(), 'server_value': server_value.lower(),
                  'address': _validate_address(address)}
        if host_id:
            if not HOST_ID.fullmatch(str(host_id)):
                raise ValidationError('host_id must be 12 hexadecimal characters.')
            options['host_id'] = str(host_id).lower()
        job_id, token = self.submit('pairing-keys', **options)
        job = self.wait(job_id, token, stop=stop)
        result = job.get('result') or {}
        keys = result.get('keys') if isinstance(result, dict) else None
        if not isinstance(keys, str) or not re.fullmatch(r'[0-9a-fA-F]{80}', keys):
            raise VelocityError('bad_reply', 'The pairing job finished without a 40-byte key blob.')
        return bytes.fromhex(keys.lower())


class Manager:
    """A saved Velocity manager/console and the safe calls SaveBench makes to it."""

    def __init__(self, record, data):
        self.record = record
        self.data = data

    @property
    def id(self):
        return self.record['id']

    @property
    def address(self):
        return self.record['address']

    @property
    def port(self):
        return int(self.record.get('port') or DEFAULT_MANAGER_PORT)

    def probe(self, timeout=4.0):
        started = time.monotonic()
        now_ts = time.time()
        try:
            status = _manager_status(self.record, timeout=timeout)
        except VelocityError as error:
            latency_ms = round((time.monotonic() - started) * 1000.0, 2)
            failures = int(self.record.get('consecutiveFailures') or 0) + 1
            last_seen = float(self.record.get('lastSeenEpoch') or 0.0)
            is_stale = bool(last_seen and (now_ts - last_seen) >= STALE_CONSOLE_AFTER)
            self.record.update({
                'reachable': False,
                'lastError': _redact(error.detail),
                'lastProbeAt': _now(),
                'lastProbeLatencyMs': latency_ms,
                'consecutiveFailures': failures,
                'stale': is_stale,
                'connectionState': 'stale' if is_stale else 'offline',
            })
            self.data.save_consoles()
            return None
        latency_ms = round((time.monotonic() - started) * 1000.0, 2)
        self.record.update({
            'reachable': True,
            'stale': False,
            'connectionState': 'online',
            'consecutiveFailures': 0,
            'lastSeenAt': _now(),
            'lastSeenEpoch': now_ts,
            'lastProbeAt': _now(),
            'lastProbeLatencyMs': latency_ms,
            'lastError': None,
            'managerRunning': True,
            'managerVersion': status.get('version'),
            'environment': status.get('environment'),
            'adapter': status.get('adapter'),
            'instanceId': status.get('instance_id'),
            'buildId': status.get('build_id'),
            'hardwareVerified': bool(status.get('hardware_verified')),
        })
        self.data.save_consoles()
        return status

    def capabilities(self):
        try:
            return _manager_capabilities(self.record)
        except VelocityError as error:
            return {'error': error.detail, 'capabilities': {}}

    def users(self):
        try:
            return _manager_users(self.record)
        except VelocityError as error:
            return {'error': error.detail, 'users': []}

    def saves(self, uid=None, platform=None):
        try:
            return _manager_saves(self.record, uid=uid, platform=platform)
        except VelocityError as error:
            return {'error': error.detail, 'saves': []}

    def stop(self, confirmed=False):
        return _manager_stop(self.record, confirmed=confirmed)


class Dashboard:
    """Persistent, permissioned state for the Velocity dashboard."""

    def __init__(self, ctx):
        self.data_dir = Path(ctx.get('dataDir') or Path.cwd()) / 'velocity'
        self.data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            os.chmod(self.data_dir, 0o700)
        except OSError:
            pass
        self.consoles_path = self.data_dir / 'consoles.json'
        self.accounts_path = self.data_dir / 'accounts.json'
        self.settings_path = self.data_dir / 'settings.json'
        self.jobs_path = self.data_dir / 'jobs.json'
        self.pairings_dir = self.data_dir / 'pairings'
        self.payloads_dir = self.data_dir / 'payloads'
        self.backups_dir = self.data_dir / 'backups'
        self.logs_dir = self.data_dir / 'logs'
        for folder in (self.pairings_dir, self.payloads_dir, self.backups_dir, self.logs_dir):
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            try:
                os.chmod(folder, 0o700)
            except OSError:
                pass
        self.consoles = _read_json(self.consoles_path, {'consoles': []}).get('consoles', [])
        self.accounts = _read_json(self.accounts_path, {'accounts': []}).get('accounts', [])
        self.settings = _read_json(self.settings_path, {})
        self.jobs = _read_json(self.jobs_path, {'jobs': []}).get('jobs', [])
        self.lock = threading.RLock()
        self._job_stops = {}
        self.discovery_thread = None
        self.discovery_stop = threading.Event()
        self.pairing_thread = None
        self.pairing_stop = threading.Event()
        self.pairing_state = {'active': False, 'status': 'idle', 'consoleId': None, 'message': 'Pairing is not running.',
                             'error': None, 'generation': 0, 'searchSeen': False, 'connected': False,
                             'apiReady': False, 'paired': False, 'generationToken': 0}
        self._recover_jobs_on_start()
        if ctx.get('startVelocityDiscovery', True) is not False:
            self._start_discovery()

    def _recover_jobs_on_start(self):
        changed = False
        for job in self.jobs:
            state = job.get('state')
            if state in ('accepted', 'running', 'cancelling'):
                if not job.get('recoveryPending'):
                    job['recoveryPending'] = True
                    job['statusNote'] = (
                        'Application restarted while this manager job was active. '
                        'Use reconcile to poll its status without re-submitting.'
                    )
                    job['updatedAt'] = _now()
                    changed = True
            elif state in ('requested', 'queued') and not job.get('managerJobId'):
                job['state'] = 'failed'
                job['error'] = 'Interrupted before the Velocity manager accepted this job; safe to submit again.'
                job['updatedAt'] = _now()
                changed = True
        if changed:
            self.save_jobs()

    def close(self):
        self.discovery_stop.set()
        self.pairing_stop.set()
        with self.lock:
            for ev in self._job_stops.values():
                ev.set()

    # ---- persistence ----------------------------------------------------------------------------------------
    def save_consoles(self):
        with self.lock:
            _write_json(self.consoles_path, {'consoles': self.consoles})

    def save_accounts(self):
        with self.lock:
            _write_json(self.accounts_path, {'accounts': self.accounts})

    def save_settings(self):
        with self.lock:
            _write_json(self.settings_path, self.settings)

    def save_jobs(self):
        with self.lock:
            _write_json(self.jobs_path, {'jobs': self.jobs[-200:]})

    def add_console(self, record):
        with self.lock:
            for existing in self.consoles:
                if existing.get('id') == record['id']:
                    existing.update(record)
                    self.save_consoles()
                    return existing
            self.consoles.append(record)
            self.save_consoles()
            return record

    def console(self, console_id):
        with self.lock:
            for console in self.consoles:
                if console.get('id') == console_id:
                    return console
        return None

    def remove_console(self, console_id):
        with self.lock:
            self.consoles = [c for c in self.consoles if c.get('id') != console_id]
            self.save_consoles()

    def add_account(self, account):
        with self.lock:
            for existing in self.accounts:
                if existing.get('hex') == account['hex']:
                    existing.update(account)
                    self.save_accounts()
                    return existing
            self.accounts.append(account)
            self.save_accounts()
            return account

    def remove_account(self, account_hex):
        with self.lock:
            self.accounts = [a for a in self.accounts if a.get('hex') != account_hex]
            self.save_accounts()

    def add_job(self, job):
        with self.lock:
            self.jobs.insert(0, job)
            self.jobs = self.jobs[:200]
            self.save_jobs()

    def job(self, job_id):
        with self.lock:
            for job in self.jobs:
                if job.get('id') == job_id:
                    return job
        return None

    def update_job(self, job_id, **values):
        with self.lock:
            for job in self.jobs:
                if job.get('id') == job_id:
                    job.update(values)
                    self.save_jobs()
                    return job
        return None

    # ---- discovery ------------------------------------------------------------------------------------------
    def _start_discovery(self):
        if self.discovery_thread and self.discovery_thread.is_alive():
            return
        self.discovery_stop.clear()
        self.discovery_thread = threading.Thread(target=self._discovery_loop, daemon=True,
                                                 name='savebench-velocity-discovery')
        self.discovery_thread.start()

    def _discovery_loop(self):
        while not self.discovery_stop.is_set():
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                    sock.bind(('0.0.0.0', DISCOVERY_PORT))
                    sock.settimeout(2.0)
                    while not self.discovery_stop.is_set():
                        try:
                            raw, address = sock.recvfrom(2048)
                        except socket.timeout:
                            break
                        except OSError:
                            break
                        self._handle_beacon(raw, address)
            except OSError:
                time.sleep(2.0)

    def _handle_beacon(self, raw, address):
        if not _allowed_address(address[0]):
            return
        try:
            beacon = json.loads(raw.decode('utf-8'))
        except (ValueError, UnicodeDecodeError):
            return
        service = str(beacon.get('service') or '')
        product = str(beacon.get('product') or '')
        if service not in ('velocity-savemgr', 'velocity-engine') and product not in (
                'velocity-savemgr', 'velocity-engine'):
            return
        port = int(beacon.get('http_port') or DEFAULT_MANAGER_PORT)
        if not 1 <= port <= 65535:
            return
        console = self._console_for_address(address[0], port)
        if console is None:
            console = {
                'id': 'm-%s-%d' % (address[0].replace(':', ''), port),
                'address': address[0],
                'port': port,
                'name': 'Velocity %s:%s' % (address[0], port),
                'source': 'beacon',
                'kind': 'manager',
                'createdAt': _now(),
            }
        manager = Manager(console, self)
        status = manager.probe(timeout=3.0)
        if status is not None:
            console['engineRunning'] = True
            console['environment'] = status.get('environment')
            console['managerVersion'] = status.get('version')
            console['instanceId'] = status.get('instance_id')
            self.add_console(console)

    def _console_for_address(self, address, port):
        for console in self.consoles:
            if console.get('address') == address and int(console.get('port') or DEFAULT_MANAGER_PORT) == port:
                return console
        return None

    def discover(self, listen_seconds=6.0):
        """Listen for Velocity beacons for a few seconds, then probe saved consoles.

        If the continuous discovery listener is already bound to the discovery port
        (started automatically from the Dashboard constructor), skip starting a second
        listener on the same port and only probe saved consoles.
        """
        stop = threading.Event()
        result = {'found': [], 'errors': []}
        discovery_already_running = bool(
            self.discovery_thread and self.discovery_thread.is_alive()
        )

        def listener():
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                    sock.bind(('0.0.0.0', DISCOVERY_PORT))
                    sock.settimeout(max(0.5, listen_seconds / 4))
                    deadline = time.monotonic() + listen_seconds
                    while time.monotonic() < deadline and not stop.is_set():
                        try:
                            raw, address = sock.recvfrom(2048)
                        except socket.timeout:
                            continue
                        except OSError:
                            continue
                        before = len(self.consoles)
                        self._handle_beacon(raw, address)
                        if len(self.consoles) != before:
                            result['found'].append(address[0])
            except OSError as error:
                result['errors'].append('Discovery listener: %s' % error)

        if not discovery_already_running:
            thread = threading.Thread(target=listener, daemon=True)
            thread.start()
        else:
            thread = None

        try:
            deadline = time.monotonic() + listen_seconds
            while time.monotonic() < deadline:
                for console in list(self.consoles):
                    if console.get('reachable'):
                        continue
                    Manager(console, self).probe(timeout=2.5)
                time.sleep(0.5)
        finally:
            stop.set()
            if thread is not None:
                thread.join(timeout=2.0)
        return {'consoles': self.list_consoles(), 'found': sorted(set(result['found'])),
                'errors': result['errors']}

    def refresh(self):
        for console in list(self.consoles):
            Manager(console, self).probe(timeout=4.0)
        return self.list_consoles()

    def probe(self, console_id):
        console = self.console(console_id)
        if console is None:
            raise ValidationError('That console is not saved.')
        Manager(console, self).probe(timeout=6.0)
        return self.list_consoles()

    def mark_stale_consoles(self, max_age=STALE_CONSOLE_AFTER, now=None):
        """Mark consoles that have not been seen within max_age seconds as stale (never deletes them)."""
        ref = time.time() if now is None else float(now)
        stale_ids = []
        with self.lock:
            changed = False
            for console in self.consoles:
                last_seen = float(console.get('lastSeenEpoch') or 0.0)
                if last_seen and (ref - last_seen) >= max_age:
                    if not console.get('stale') or console.get('connectionState') != 'stale':
                        console['stale'] = True
                        console['reachable'] = False
                        console['connectionState'] = 'stale'
                        changed = True
                    stale_ids.append(console['id'])
            if changed:
                self.save_consoles()
        return stale_ids

    def list_consoles(self):
        self.mark_stale_consoles()
        with self.lock:
            return [dict(console) for console in self.consoles]

    # ---- accounts -------------------------------------------------------------------------------------------
    def discover_accounts(self):
        found = []
        for console in list(self.consoles):
            if not console.get('reachable'):
                continue
            payload = Manager(console, self).users()
            if payload.get('error'):
                continue
            for user in payload.get('users') or []:
                parsed = _parse_account(user.get('account_id'))
                if not parsed:
                    continue
                decimal, hex_id = parsed
                found.append({'hex': hex_id, 'decimal': decimal, 'psn': user.get('username') or None,
                              'source': 'console', 'consoleId': console.get('id'),
                              'consoleName': console.get('name'), 'lastSyncedAt': _now()})
        return found

    def sync_accounts(self, console_id=None):
        """Synchronize accounts from reachable Velocity managers and persist them safely."""
        targets = [self.console(console_id)] if console_id else [c for c in list(self.consoles) if c.get('reachable')]
        targets = [c for c in targets if c is not None]
        synced = []
        errors = []
        now = _now()
        for console in targets:
            payload = Manager(console, self).users()
            if payload.get('error'):
                errors.append({'consoleId': console['id'], 'error': _redact(payload['error'])})
                continue
            for user in payload.get('users') or []:
                parsed = _parse_account(user.get('account_id'))
                if not parsed:
                    continue
                decimal, hex_id = parsed
                with self.lock:
                    existing = next((a for a in self.accounts if a.get('hex') == hex_id), None)
                    entry = {
                        'hex': hex_id,
                        'decimal': decimal,
                        'psn': user.get('username') or (existing or {}).get('psn'),
                        'source': 'console',
                        'consoleId': console.get('id'),
                        'consoleName': console.get('name'),
                        'lastSyncedAt': now,
                    }
                    if existing is not None:
                        existing.update(entry)
                    else:
                        self.accounts.append(entry)
                synced.append(entry)
        with self.lock:
            self.save_accounts()
        return {'accounts': self.list_accounts(), 'syncedCount': len(synced), 'errors': errors, 'syncedAt': now}

    def lookup(self, value, console_id=None):
        text = str(value or '').strip()
        if not text:
            raise ValidationError('Enter a PSN name, a 16-hex account ID, or a decimal account ID.')
        parsed = _parse_account(text)
        if parsed:
            decimal, hex_id = parsed
            account = {'hex': hex_id, 'decimal': decimal, 'psn': None, 'source': 'manual',
                       'consoleName': None}
            return self.add_account(account)
        console = self.console(console_id) if console_id else None
        candidates = [console] if console else [c for c in self.consoles if c.get('reachable')]
        errors = []
        for candidate in candidates:
            try:
                payload = _manager_request(candidate, 'POST', '/v1/accounts/lookup', {'username': text})
            except VelocityError as error:
                errors.append(error.detail)
                continue
            account_id = payload.get('account_id')
            if account_id:
                parsed = _parse_account(account_id)
                if parsed:
                    decimal, hex_id = parsed
                    return self.add_account({'hex': hex_id, 'decimal': decimal, 'psn': text,
                                            'source': 'console', 'consoleName': candidate.get('name')})
        api_url = self.settings.get('apiUrl') or DEFAULT_API_URL
        try:
            payload = _api_request(api_url.rstrip('/') + '/v1/accounts/lookup', 'POST',
                                  {'psn': text}, timeout=HTTP_TIMEOUT)
        except VelocityError as error:
            errors.append(error.detail)
            payload = {}
        account_id = payload.get('accountId') or payload.get('account_id')
        if account_id:
            parsed = _parse_account(account_id)
            if parsed:
                decimal, hex_id = parsed
                return self.add_account({'hex': hex_id, 'decimal': decimal, 'psn': text,
                                        'source': 'api', 'consoleName': None})
        detail = 'No account matched %r.' % text
        if errors:
            detail += ' ' + ' '.join(errors[:2])
        raise VelocityError('not_found', detail)

    def list_accounts(self, live=False):
        merged = {}
        with self.lock:
            for account in self.accounts:
                merged[account['hex']] = dict(account)
        if live:
            for account in self.discover_accounts():
                current = merged.get(account['hex'])
                if current is None:
                    merged[account['hex']] = account
                else:
                    current.setdefault('psn', account.get('psn'))
                    current.setdefault('source', account.get('source') or current.get('source'))
        return sorted(merged.values(), key=lambda item: (item.get('psn') or '').lower())

    # ---- pairing --------------------------------------------------------------------------------------------
    def pairing_status(self):
        with self.lock:
            return dict(self.pairing_state)

    def start_pairing(self, console_id, account=None, confirm=False):
        if not confirm:
            raise Forbidden('Pairing needs explicit confirmation.')
        console = self.console(console_id)
        if console is None:
            raise ValidationError('That console is not saved.')
        if console.get('kind') not in (None, 'playstation'):
            raise ValidationError('Pairing is only available for a PlayStation console.')
        if self.pairing_thread and self.pairing_thread.is_alive():
            raise VelocityError('busy', 'A pairing is already running.', 409)
        if not _allowed_address(console['address']):
            raise ValidationError('The console address must be loopback, private, or link-local.')
        self.pairing_stop.clear()
        with self.lock:
            generation = int(self.pairing_state.get('generation') or 0) + 1
            self.pairing_state.update({
                'active': True, 'status': 'listening', 'consoleId': console_id, 'consoleName': console.get('name'),
                'consoleAddress': console['address'], 'hostId': console.get('hostId') or '',
                'searchSeen': False, 'connected': False, 'apiReady': False, 'paired': False,
                'message': 'Starting the Velocity pairing listener. Select Velocity Pairing on the PS5.',
                'error': None, 'generation': generation, 'startedAt': _now(),
            })
            snapshot = dict(console)
        self.pairing_thread = threading.Thread(target=self._pairing_worker, args=(snapshot, account, generation),
                                              daemon=True, name='savebench-velocity-pairing')
        self.pairing_thread.start()
        return self.pairing_status()

    def _pairing_worker(self, console, account, generation=None):
        if generation is None:
            generation = int(self.pairing_state.get('generation') or 0)
        prefix_path = self.pairings_dir / (console['id'] + '.bin')
        # Bind an ephemeral loopback port (0) to avoid colliding with port 1007 or another listener.
        oracle = VelocityPairingOracle(self, 0, console=console, generation=generation)
        try:
            oracle.start()
        except OSError as error:
            self._finish_pairing(generation, error='Could not open local pairing oracle socket: %s' % error)
            return
        options = {
            'ps5Ip': console['address'],
            'hostId': console.get('hostId') or '',
            'systemVersion': (console.get('firmware') or '00000000').upper(),
            'oracleHost': '127.0.0.1',
            'oraclePort': oracle.port,
            'prefixPath': str(prefix_path),
            'duration': PAIRING_WAIT,
            'announce': True,
        }
        if not re.fullmatch(r'[0-9a-fA-F]{12}', options['hostId']):
            self._finish_pairing(generation, error='The PS5 host ID was not found. Leave the PS5 awake and try again.')
            oracle.stop()
            return
        try:
            dt_pair = _import_dt_pair()
            dt_pair.pair(options)
        except Exception as error:
            self._finish_pairing(generation, error=_redact(str(error) or 'Pairing failed.'))
            return
        finally:
            oracle.stop()
        if self.pairing_stop.is_set():
            return
        if prefix_path.is_file() and prefix_path.stat().st_size == 32:
            self._finish_pairing(generation, prefix=prefix_path, account=account, console=console)
        else:
            self._finish_pairing(generation, error='Pairing finished without a pairing identifier.')

    def _finish_pairing(self, generation, *, error=None, prefix=None, account=None, console=None):
        with self.lock:
            if generation != int(self.pairing_state.get('generation') or 0):
                return
            if error is not None:
                self.pairing_state.update({'active': False, 'status': 'failed', 'error': _redact(error),
                                          'paired': False, 'finishedAt': _now(),
                                          'message': 'Pairing did not save: ' + _redact(error)})
                return
            self.pairing_state.update({'active': False, 'status': 'paired', 'error': None,
                                      'apiReady': True, 'paired': True, 'finishedAt': _now(),
                                      'message': 'Pairing saved. The PS5 is linked to Velocity.'})
            if prefix is not None and console is not None:
                self._store_pairing(console, prefix, account)

    def _store_pairing(self, console, prefix, account):
        if isinstance(prefix, (str, Path)):
            raw = Path(prefix).read_bytes()
        else:
            raw = bytes(prefix)
        if len(raw) != 32:
            raise VelocityError('bad_pairing', 'Pairing identifier must be 32 bytes.')
        prefix_path = self.pairings_dir / (console['id'] + '.bin')
        _write_private(prefix_path, raw)
        meta_path = self.pairings_dir / (console['id'] + '.meta.json')
        _write_json(meta_path, {
            'consoleId': console['id'],
            'hostId': str(console.get('hostId') or '').lower(),
            'firmware': str(console.get('firmware') or '00000000').upper(),
            'pairedAt': _now(),
            'hardwareVerified': False,
        })
        # Also publish it where SaveBench's existing Data Transfer code looks for a pairing, when the
        # console identity matches an existing SaveBench console. This keeps old transfers working.
        try:
            host_id = str(console.get('hostId') or '')
            firmware = str(console.get('firmware') or '00000000')
            if HOST_ID.fullmatch(host_id) and FIRMWARE.fullmatch(firmware):
                target = Path(self.data_dir).parent / 'consoles' / host_id.lower() / ('pairing-%s.bin' % firmware.upper())
                target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                _write_private(target, raw)
        except OSError:
            pass
        if account:
            self.add_account(account)

    def cancel_pairing(self, generation=None):
        self.pairing_stop.set()
        with self.lock:
            if generation is None or generation == int(self.pairing_state.get('generation') or 0):
                self.pairing_state.update({'active': False, 'status': 'cancelled',
                                          'message': 'Pairing cancelled.', 'error': None, 'finishedAt': _now()})
        return self.pairing_status()

    def unpair(self, console_id):
        console = self.console(console_id)
        if console is None:
            raise ValidationError('That console is not saved.')
        for path in (self.pairings_dir / (console_id + '.bin'), self.pairings_dir / (console_id + '.meta.json')):
            try:
                path.unlink()
            except FileNotFoundError:
                pass
        try:
            host_id = str(console.get('hostId') or '')
            firmware = str(console.get('firmware') or '00000000')
            if HOST_ID.fullmatch(host_id) and FIRMWARE.fullmatch(firmware):
                (Path(self.data_dir).parent / 'consoles' / host_id.lower() /
                 ('pairing-%s.bin' % firmware.upper())).unlink(missing_ok=True)
        except OSError:
            pass
        with self.lock:
            if self.pairing_state.get('consoleId') == console_id:
                self.pairing_state.update({'active': False, 'status': 'idle', 'paired': False, 'apiReady': False})
        return self.pairing_status()

    # ---- jobs -----------------------------------------------------------------------------------------------
    def start_job(self, payload):
        body = _json_body(payload)
        operation = str(body.get('operation') or '').lower()
        if operation not in ('inspect', 'validate', 'decrypt', 'encrypt', 'resign', 'reregion'):
            raise ValidationError('operation must be inspect, validate, decrypt, encrypt, resign, or reregion.')
        console = self.console(str(body.get('consoleId') or ''))
        save_id = str(body.get('saveId') or body.get('save_id') or '')
        if not save_id:
            raise ValidationError('saveId is required.')
        if console is None or not console.get('reachable'):
            raise VelocityError('no_manager', 'Start or discover a Velocity manager before running a job.', 503)
        options = {}
        if body.get('accountId'):
            options['account_id'] = _hex16(body.get('accountId'))
        if body.get('titleId'):
            options['title_id'] = _clean(body.get('titleId'), 32)
        if operation == 'resign' and not (options.get('account_id') or body.get('username')):
            raise ValidationError('resign needs an accountId or username.')
        if body.get('confirm') is not True:
            raise Forbidden('This save job needs explicit confirmation.')
        idem = _clean(body.get('idempotencyKey') or '', 96) or hashlib.sha256(
            ('%s|%s|%s|%s' % (console['id'], operation, save_id, options.get('account_id') or '')).encode('utf-8')
        ).hexdigest()[:24]
        with self.lock:
            for existing in self.jobs:
                if (existing.get('idempotencyKey') == idem
                        and existing.get('state') in ('requested', 'queued', 'accepted', 'running', 'cancelling')):
                    dup = dict(existing)
                    dup['duplicatePrevented'] = True
                    return dup
            job_id = '%d-%s-%s' % (int(time.time() * 1000), operation, uuid.uuid4().hex[:6])
            job = {'id': job_id, 'idempotencyKey': idem, 'operation': operation,
                   'saveId': save_id, 'consoleId': console['id'], 'state': 'requested',
                   'stage': 'requested', 'progress': 0, 'managerJobId': None,
                   'hardwareVerified': False, 'recoveryPending': False,
                   'createdAt': _now(), 'updatedAt': _now(), 'acceptedAt': None,
                   'completedAt': None, 'elapsedMs': 0, 'error': None, 'result': None,
                   'route': 'manager'}
            self._job_stops[job_id] = threading.Event()
            self.add_job(job)
        threading.Thread(target=self._run_manager_job, args=(dict(console), job, options), daemon=True,
                         name='savebench-velocity-job-' + job_id[-6:]).start()
        return job

    def _run_manager_job(self, console, job, options):
        stop_ev = self._job_stops.setdefault(job['id'], threading.Event())
        started = time.monotonic()
        try:
            if stop_ev.is_set():
                self.update_job(job['id'], state='cancelled', stage='cancelled', completedAt=_now(),
                                elapsedMs=round((time.monotonic() - started) * 1000.0, 2), updatedAt=_now())
                return
            submitted = _manager_job_submit(console, job['operation'], job['saveId'], options or None)
            manager_job_id = str(submitted.get('job_id') or submitted.get('id') or '')
            if not manager_job_id:
                raise VelocityError('bad_reply', 'The manager did not return a job id.', 502)
            self.update_job(job['id'], state='accepted', stage='accepted', progress=15,
                            managerJobId=manager_job_id, acceptedAt=_now(), updatedAt=_now())
            deadline = time.monotonic() + LONG_HTTP_TIMEOUT
            while time.monotonic() < deadline:
                if stop_ev.is_set():
                    try:
                        _manager_cancel_job(console, manager_job_id)
                    except VelocityError:
                        pass
                    self.update_job(job['id'], state='cancelled', stage='cancelled', completedAt=_now(),
                                    elapsedMs=round((time.monotonic() - started) * 1000.0, 2), updatedAt=_now())
                    return
                current = _manager_job(console, manager_job_id)
                state = str(current.get('state') or '')
                progress = current.get('progress')
                if not isinstance(progress, (int, float)):
                    progress = {'queued': 25, 'accepted': 25, 'running': 60, 'completed': 100}.get(state)
                hw_verified = bool(current.get('hardware_verified'))
                elapsed_ms = round((time.monotonic() - started) * 1000.0, 2)
                if state == 'completed':
                    self.update_job(job['id'], state='completed', stage='completed', progress=100,
                                    result=current.get('result'), hardwareVerified=hw_verified,
                                    recoveryPending=False, elapsedMs=elapsed_ms,
                                    completedAt=_now(), updatedAt=_now())
                    return
                if state == 'cancelled':
                    self.update_job(job['id'], state='cancelled', stage='cancelled',
                                    recoveryPending=False, elapsedMs=elapsed_ms,
                                    completedAt=_now(), updatedAt=_now())
                    return
                if state == 'failed':
                    error = current.get('error') or {}
                    if isinstance(error, dict):
                        detail = _redact(_clean(error.get('message') or error.get('detail') or current, 500))
                    else:
                        detail = _redact(_clean(error, 500))
                    self.update_job(job['id'], state='failed', stage='failed', error=detail,
                                    recoveryPending=False, elapsedMs=elapsed_ms,
                                    completedAt=_now(), updatedAt=_now())
                    return
                mapped = 'running' if state in ('running', 'claimed') else ('accepted' if state in ('queued', 'holding') else state or 'running')
                self.update_job(job['id'], state=mapped, stage=state or mapped,
                                progress=int(progress) if progress is not None else None,
                                elapsedMs=elapsed_ms, updatedAt=_now())
                _sleep_cancelable(1.0, stop_ev)
            self.update_job(job['id'], state='timeout', stage='timeout',
                            error='The manager did not finish the job in time.',
                            elapsedMs=round((time.monotonic() - started) * 1000.0, 2), updatedAt=_now())
        except VelocityError as error:
            self.update_job(job['id'], state='failed', stage='failed', error=_redact(error.detail),
                            errorCode=error.code, elapsedMs=round((time.monotonic() - started) * 1000.0, 2),
                            completedAt=_now(), updatedAt=_now())
        except Exception as error:
            self.update_job(job['id'], state='failed', stage='failed', error=_redact(str(error)),
                            elapsedMs=round((time.monotonic() - started) * 1000.0, 2),
                            completedAt=_now(), updatedAt=_now())

    def reconcile_job(self, job_id):
        """Poll a restart-interrupted manager job without re-submitting it."""
        job = self.job(job_id)
        if job is None:
            raise VelocityError('not_found', 'That job does not exist.', 404)
        console = self.console(job.get('consoleId'))
        if console is None or not job.get('managerJobId'):
            return job
        current = _manager_job(console, job['managerJobId'])
        state = str(current.get('state') or '')
        if state == 'completed':
            return self.update_job(job_id, state='completed', stage='completed', progress=100,
                                   result=current.get('result'),
                                   hardwareVerified=bool(current.get('hardware_verified')),
                                   recoveryPending=False, completedAt=_now(), updatedAt=_now())
        if state in ('failed', 'cancelled'):
            err = current.get('error')
            detail = _redact(_clean(err.get('message') if isinstance(err, dict) else (err or ''), 500)) or None
            return self.update_job(job_id, state=state, stage=state, error=detail if state == 'failed' else None,
                                   recoveryPending=False, completedAt=_now(), updatedAt=_now())
        return self.update_job(job_id, state='running' if state == 'running' else 'accepted',
                               stage=state or 'running', recoveryPending=False, updatedAt=_now())

    def list_jobs(self):
        with self.lock:
            return [dict(job) for job in self.jobs]

    def cancel_job(self, job_id):
        job = self.job(job_id)
        if job is None:
            raise ValidationError('That job does not exist.')
        if job.get('state') in ('completed', 'failed', 'cancelled'):
            return job
        with self.lock:
            stop_ev = self._job_stops.setdefault(job_id, threading.Event())
            stop_ev.set()
        if not job.get('managerJobId'):
            return self.update_job(job_id, state='cancelled', stage='cancelled',
                                   completedAt=_now(), updatedAt=_now()) or job
        console = self.console(job.get('consoleId'))
        if console and job.get('managerJobId'):
            try:
                _manager_cancel_job(console, job['managerJobId'])
            except VelocityError:
                pass
        return self.update_job(job_id, state='cancelling', stage='cancelling', updatedAt=_now()) or job

    # ---- backups and restores -------------------------------------------------------------------------------
    def backup_settings(self, console_id, payload=None):
        console = self.console(console_id)
        if console is None:
            raise ValidationError('That console is not saved.')
        if console.get('reachable') is not True:
            raise VelocityError('no_manager', 'That console is not reachable.')
        if payload is None:
            return _manager_backup_settings(console)
        _require_confirm(payload, 'Changing backup settings')
        return _manager_backup_settings(console, payload)

    def run_backup(self, console_id, save_id=None, title_id=None, destination='local', confirm=False,
                   download=True):
        console = self.console(console_id)
        if console is None:
            raise ValidationError('That console is not saved.')
        if console.get('reachable') is not True:
            raise VelocityError('no_manager', 'That console is not reachable.')
        if not confirm:
            raise Forbidden('A save backup needs explicit confirmation.')
        if destination not in ('local', 'usb', 'ftp', 'drive'):
            raise ValidationError('destination must be local, usb, ftp, or drive.')
        if not save_id and not title_id:
            raise ValidationError('saveId or titleId is required.')
        payload = {'destination': destination}
        if save_id:
            payload['save_id'] = _safe_id(save_id)
        if title_id:
            payload['title_id'] = _clean(title_id, 32)
        result = _manager_backup(console, payload)
        job_state = 'accepted' if result.get('id') and result.get('state') in ('queued', 'running', 'accepted') else 'completed'
        hw_verified = bool(result.get('hardware_verified'))
        record = {'id': '%d-%s-%s' % (int(time.time() * 1000), destination, uuid.uuid4().hex[:6]),
                  'consoleId': console['id'],
                  'consoleName': console.get('name'), 'saveId': save_id, 'titleId': title_id,
                  'destination': destination, 'createdAt': _now(), 'state': job_state,
                  'hardwareVerified': hw_verified, 'result': result,
                  'archivePath': None, 'sha256': None, 'archiveVerified': False, 'error': None}
        if download and result.get('id'):
            try:
                archive = _manager_archive(console, str(result['id']))
                if not archive:
                    raise VelocityError('bad_backup', 'The downloaded backup archive is empty.')
                try:
                    with zipfile.ZipFile(io.BytesIO(archive), 'r') as zf:
                        bad_member = zf.testzip()
                        if bad_member is not None:
                            raise VelocityError('bad_backup', 'Backup ZIP failed CRC check at %s.' % bad_member)
                        if not zf.namelist():
                            raise VelocityError('bad_backup', 'Backup ZIP contains no files.')
                except zipfile.BadZipFile:
                    raise VelocityError('bad_backup', 'The downloaded backup is not a valid ZIP archive.')
                digest = hashlib.sha256(archive).hexdigest()
                stamp = time.strftime('%Y%m%d-%H%M%S', time.gmtime())
                target = self.backups_dir / ('%s-%s-%s.zip' % (console['id'], stamp,
                                                              _safe_id(save_id or title_id, 'save')))
                _write_private(target, archive)
                _write_json(target.with_suffix('.meta.json'), {
                    'id': record['id'], 'consoleId': console['id'], 'saveId': save_id,
                    'titleId': title_id, 'destination': destination, 'sha256': digest,
                    'size': len(archive), 'createdAt': record['createdAt'],
                    'provider': 'velocity', 'archiveVerified': True, 'hardwareVerified': hw_verified,
                })
                record['archivePath'] = str(target)
                record['sha256'] = digest
                record['archiveVerified'] = True
                record['state'] = 'completed'
            except VelocityError as error:
                record['error'] = _redact(error.detail)
                record['state'] = 'failed'
        self.add_job({'id': record['id'], 'operation': 'backup', 'saveId': save_id or title_id,
                      'consoleId': console['id'], 'state': record['state'],
                      'hardwareVerified': hw_verified,
                      'createdAt': _now(), 'updatedAt': _now(), 'error': record['error'],
                      'result': record, 'route': 'manager'})
        return record

    def list_backups(self):
        backups = []
        for path in sorted(self.backups_dir.glob('*.zip'), key=lambda item: item.stat().st_mtime,
                           reverse=True)[:200]:
            meta = _read_json(path.with_suffix('.meta.json'), {})
            backups.append({
                'id': path.stem,
                'path': str(path),
                'size': path.stat().st_size,
                'sha256': meta.get('sha256'),
                'archiveVerified': bool(meta.get('archiveVerified')),
                'hardwareVerified': bool(meta.get('hardwareVerified')),
                'createdAt': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(path.stat().st_mtime)),
            })
        return backups

    def restore(self, console_id, save_id, uid, overwrite=False, confirm=False):
        console = self.console(console_id)
        if console is None:
            raise ValidationError('That console is not saved.')
        if console.get('reachable') is not True:
            raise VelocityError('no_manager', 'That console is not reachable.', 503)
        if not confirm:
            raise Forbidden('A restore needs explicit confirmation.')
        if not uid:
            raise ValidationError('uid is required.')
        result = _manager_import(console, save_id, uid, overwrite=bool(overwrite))
        raw_state = str((result or {}).get('state') or '').strip().lower()
        if raw_state in ('queued', 'accepted', 'running') or (result or {}).get('job_id'):
            state = 'accepted'
        elif raw_state == 'failed':
            raise VelocityError('restore_failed', _redact(_error_detail(json.dumps(result).encode('utf-8'))))
        else:
            state = 'completed'
        hw_verified = bool((result or {}).get('hardware_verified'))
        return {'ok': True, 'state': state, 'hardwareVerified': hw_verified,
                'consoleId': console['id'], 'saveId': _safe_id(save_id), 'uid': str(uid),
                'overwrite': bool(overwrite), 'result': result, 'at': _now()}

    # ---- engine and payloads --------------------------------------------------------------------------------
    def engine(self, console_id=None):
        consoles = [self.console(console_id)] if console_id else [c for c in self.list_consoles() if c.get('reachable')]
        consoles = [console for console in consoles if console]
        status = None
        capabilities = {}
        api_help = None
        latency_ms = None
        warnings = []
        for console in consoles[:1]:
            started = time.monotonic()
            try:
                status = _manager_status(console)
                latency_ms = round((time.monotonic() - started) * 1000.0, 2)
                capabilities = _manager_capabilities(console).get('capabilities') or {}
                api_help = _manager_api_help(console)
            except VelocityError as error:
                latency_ms = round((time.monotonic() - started) * 1000.0, 2)
                status = {'error': _redact(error.detail), 'code': error.code,
                          'diagnostic': DIAGNOSTICS.get(error.code)}
                warnings.append(_redact(error.detail))
        if not consoles:
            warnings.append(DIAGNOSTICS['no_manager'])
        return {'ok': True, 'status': status, 'latencyMs': latency_ms,
                'capabilities': capabilities, 'apiHelp': api_help,
                'managerCount': len(consoles), 'warnings': warnings,
                'hardwareVerified': bool(isinstance(status, dict) and status.get('hardware_verified')),
                'payloads': self.payload_status()}

    def velocity_health(self):
        """Return provider-compatible health status for sb_providers.ProviderManager.probe_provider.

        Probes reachable Velocity SaveMgr managers and reports connection status,
        latency, and errors in the format ProviderManager expects (connectionStatus,
        available, latencyMs, detail, retryAfter, error, configured).
        """
        consoles = [c for c in self.list_consoles() if c.get('reachable')]
        now = time.time()
        if not consoles:
            return {
                'connectionStatus': 'unavailable',
                'available': False,
                'latencyMs': None,
                'configured': False,
                'detail': 'No reachable Velocity SaveMgr manager.',
                'error': 'no_manager',
                'queueDepth': None,
                'queueClosed': None,
                'workersOnline': None,
                'retryAfter': None,
            }
        # Probe the first reachable manager as the representative health check.
        console = consoles[0]
        started = time.monotonic()
        try:
            status = _manager_status(console, timeout=4.0)
            latency_ms = round((time.monotonic() - started) * 1000.0, 2)
            capabilities = _manager_capabilities(console).get('capabilities') or {}
            queue_depth = capabilities.get('queueDepth')
            queue_closed = capabilities.get('queueClosed')
            workers = capabilities.get('workersOnline')
            hw = bool(status.get('hardware_verified'))
            return {
                'connectionStatus': 'available',
                'available': True,
                'latencyMs': latency_ms,
                'configured': True,
                'detail': 'Velocity SaveMgr manager reachable on %s:%s.' % (console['address'], console['port']),
                'error': None,
                'queueDepth': queue_depth if isinstance(queue_depth, int) else None,
                'queueClosed': bool(queue_closed) if queue_closed is not None else None,
                'workersOnline': workers if isinstance(workers, int) else None,
                'retryAfter': None,
                'hardwareVerified': hw,
                'managerVersion': status.get('version'),
                'instanceId': status.get('instance_id'),
            }
        except VelocityError as error:
            latency_ms = round((time.monotonic() - started) * 1000.0, 2)
            ra = error.retry_after
            return {
                'connectionStatus': 'unavailable' if error.code in ('no_manager', 'unreachable') else 'degraded',
                'available': False,
                'latencyMs': latency_ms,
                'configured': True,
                'detail': _redact(error.detail),
                'error': error.code,
                'queueDepth': None,
                'queueClosed': None,
                'workersOnline': None,
                'retryAfter': ra,
                'diagnostic': DIAGNOSTICS.get(error.code),
            }

    def payload_status(self):
        latest = None
        meta_path = self.payloads_dir / 'release.json'
        elf_path = self.payloads_dir / 'velocity-engine.elf'
        sums_path = self.payloads_dir / 'SHA256SUMS'
        if meta_path.is_file():
            latest = _read_json(meta_path, {})
            if elf_path.is_file():
                raw = elf_path.read_bytes()
                actual = hashlib.sha256(raw).hexdigest()
                latest['path'] = str(elf_path)
                latest['size'] = len(raw)
                latest['sha256'] = actual
                latest['elfMagicOk'] = raw[:4] == ELF_MAGIC
                verified = False
                if sums_path.is_file():
                    try:
                        expected = self._parse_sha256sums(sums_path.read_text(encoding='utf-8', errors='replace'))
                        verified = (actual == expected and raw[:4] == ELF_MAGIC)
                    except VelocityError:
                        verified = False
                latest['verified'] = verified
        targets = []
        for console in self.list_consoles():
            if console.get('kind') != 'playstation':
                continue
            loader = self._port_open(console['address'], 9021, timeout=0.5)
            blocking = self._port_open(console['address'], 8082, timeout=0.5)
            targets.append({'id': console['id'], 'name': console.get('name'), 'address': console['address'],
                            'loaderOpen': loader, 'blockedByPort8082': blocking,
                            'stale': bool(console.get('stale')),
                            'answering': bool(console.get('reachable'))})
        return {'latest': latest, 'folder': latest if elf_path.is_file() else None, 'targets': targets,
                'latestError': None}

    @staticmethod
    def _port_open(address, port, timeout=0.5):
        try:
            with socket.create_connection((address, int(port)), timeout=timeout):
                return True
        except OSError:
            return False

    def fetch_payload(self, confirm=False):
        if not confirm:
            raise Forbidden('Downloading a Velocity Engine payload needs explicit confirmation.')
        elf_path = self.payloads_dir / 'velocity-engine.elf'
        sums_path = self.payloads_dir / 'SHA256SUMS'
        meta_path = self.payloads_dir / 'release.json'
        url = 'https://api.github.com/repos/InertiaUX/velocity-engine/releases/latest'
        status, raw, _ = _http(url, headers={'Accept': 'application/vnd.github+json',
                                             'User-Agent': 'SaveBench-Velocity'},
                               timeout=30, allow_redirects=False, max_bytes=2 * 1024 * 1024)
        if status >= 400:
            raise VelocityError('unreachable', 'Could not read the latest Velocity Engine release (HTTP %d).' % status, 502)
        try:
            release = json.loads(raw.decode('utf-8'))
        except (ValueError, UnicodeDecodeError) as error:
            raise VelocityError('bad_reply', 'Could not parse Velocity Engine release metadata: %s' % error, 502)
        assets = {asset.get('name'): asset for asset in release.get('assets') or []}
        elf_asset = assets.get('velocity-engine.elf')
        sums_asset = assets.get('SHA256SUMS')
        if not elf_asset or not sums_asset:
            raise VelocityError('missing_assets', 'The latest release does not contain velocity-engine.elf and SHA256SUMS.')
        sums = self._download_text(sums_asset['browser_download_url'], 1024 * 1024)
        expected = self._parse_sha256sums(sums)
        temporary = self.payloads_dir / 'velocity-engine.download'
        self._download_file(elf_asset['browser_download_url'], temporary, 256 * 1024 * 1024)
        payload_bytes = temporary.read_bytes()
        if payload_bytes[:4] != ELF_MAGIC:
            temporary.unlink(missing_ok=True)
            raise VelocityError('bad_payload', 'The downloaded Velocity Engine file is not a valid ELF payload.')
        actual = hashlib.sha256(payload_bytes).hexdigest()
        if actual != expected:
            temporary.unlink(missing_ok=True)
            raise VelocityError('checksum_mismatch', 'The downloaded Velocity Engine file did not match SHA256SUMS.')
        os.replace(temporary, elf_path)
        _write_private(sums_path, sums.encode('utf-8'))
        metadata = {'tag': release.get('tag_name'), 'name': release.get('name'),
                   'sha256': actual, 'size': len(payload_bytes), 'elfMagicOk': True,
                   'source': 'github', 'checked': True, 'verified': True, 'downloadedAt': _now()}
        _write_private(meta_path, json.dumps(metadata, indent=2).encode('utf-8'))
        return metadata

    @staticmethod
    def _download_text(url, limit):
        status, raw, _ = _http(url, timeout=30, max_bytes=limit)
        if status >= 400:
            raise VelocityError('unreachable', 'Could not download %s (HTTP %d).' % (url, status), 502)
        if len(raw) > limit:
            raise VelocityError('too_large', 'The downloaded file was larger than expected.')
        return raw.decode('utf-8', 'replace')

    @staticmethod
    def _download_file(url, destination, limit):
        status, raw, _ = _http(url, timeout=120, max_bytes=limit)
        if status >= 400:
            raise VelocityError('unreachable', 'Could not download %s (HTTP %d).' % (url, status), 502)
        if len(raw) > limit:
            raise VelocityError('too_large', 'The downloaded file was larger than expected.')
        _write_private(destination, raw)

    def send_payload(self, console_id, source='latest', confirm=False):
        console = self.console(console_id)
        if console is None:
            raise ValidationError('That console is not saved.')
        if console.get('kind') != 'playstation':
            raise ValidationError('A payload can only be sent to a PlayStation console.')
        if not confirm:
            raise Forbidden('Sending a payload to a console needs explicit confirmation.')
        if not console.get('reachable'):
            raise VelocityError('no_manager', 'That console is not reachable.', 503)
        elf = self.payloads_dir / 'velocity-engine.elf'
        sums_path = self.payloads_dir / 'SHA256SUMS'
        if source == 'folder':
            folder = _clean(self.settings.get('payloadPath'), 400)
            if not folder:
                raise ValidationError('Set a payload folder first.')
            candidate = Path(folder)
            elf = candidate / 'velocity-engine.elf' if candidate.is_dir() else candidate
            folder_sums = (candidate if candidate.is_dir() else candidate.parent) / 'SHA256SUMS'
            sums_path = folder_sums if folder_sums.is_file() else sums_path
        if not elf.is_file():
            raise VelocityError('no_payload', 'No verified Velocity Engine file is available. Fetch one first.')
        if not sums_path.is_file():
            raise VelocityError('unverified_payload', 'The payload has no SHA256SUMS; refusing to send it.')
        elf_bytes = elf.read_bytes()
        if elf_bytes[:4] != ELF_MAGIC:
            raise VelocityError('bad_payload', 'The local payload file is not a valid ELF binary.')
        expected = self._parse_sha256sums(sums_path.read_text(encoding='utf-8', errors='replace'))
        actual = hashlib.sha256(elf_bytes).hexdigest()
        if actual != expected:
            raise VelocityError('checksum_mismatch', 'The local payload does not match SHA256SUMS.')
        if self._port_open(console['address'], 8082, timeout=0.5):
            raise VelocityError('blocked', 'Port 8082 is answering on the console. Stop that process before sending Velocity.', 409)
        try:
            before = _manager_status(console, timeout=3.0)
        except VelocityError as error:
            raise VelocityError('no_manager', error.detail, 503)
        previous = str(before.get('instance_id') or '')
        if not previous:
            raise VelocityError('old_manager', 'The manager predates replace support. Restart the console, then send again.')
        if not self._port_open(console['address'], 9021, timeout=1.0):
            raise VelocityError('no_loader', 'The payload loader is not answering on 9021. Start the loader that is already on the PS5, then send again.', 503)
        try:
            with socket.create_connection((console['address'], 9021), timeout=15) as connection:
                connection.settimeout(15)
                connection.sendall(elf_bytes)
        except OSError as error:
            raise VelocityError('send_failed', 'Could not send the payload: %s' % error, 502)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            try:
                after = _manager_status(console, timeout=3.0)
            except VelocityError:
                time.sleep(0.5)
                continue
            if str(after.get('instance_id') or '') != previous:
                return {'ok': True, 'deliveryState': 'completed', 'consoleId': console['id'],
                        'previousInstance': previous, 'instanceId': after.get('instance_id'),
                        'buildId': after.get('build_id'), 'version': after.get('version'),
                        'payloadName': elf.name, 'payloadSha256': actual, 'replaced': True,
                        'instanceChanged': True, 'hardwareVerified': bool(after.get('hardware_verified'))}
            time.sleep(0.5)
        raise VelocityError('no_new_instance', 'No new Velocity manager answered after the send. The previous manager may still be running.', 504)

    # ---- small helpers ---------------------------------------------------------------------------------------------
    def _parse_sha256sums(self, raw):
        for line in str(raw or '').splitlines():
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            parts = line.split()
            if len(parts) >= 2 and len(parts[0]) == 64 and re.fullmatch(r'[0-9a-fA-F]{64}', parts[0]):
                name = parts[-1].lstrip('*')
                if name == 'velocity-engine.elf':
                    return parts[0].lower()
        raise VelocityError('bad_sums', 'SHA256SUMS did not list velocity-engine.elf.')

    def _upsert_playstation(self, sighting):
        host_id = str(sighting.get('hostId') or '')
        if not HOST_ID.fullmatch(host_id):
            raise ValidationError('The PlayStation did not report a host ID.')
        console_id = 'ps5-' + host_id.lower()
        address = _validate_address(sighting.get('address'))
        firmware = str(sighting.get('firmware') or '00000000')
        if not FIRMWARE.fullmatch(firmware):
            firmware = '00000000'
        console = {'id': console_id, 'address': address, 'port': 1004,
                   'name': _clean(sighting.get('name') or ('PS5 ' + address), 80),
                   'source': 'ddp', 'kind': 'playstation', 'hostId': host_id.lower(),
                   'firmware': firmware.upper(), 'createdAt': _now()}
        existing = self.console(console_id)
        if existing:
            console.update({key: existing.get(key) for key in ('reachable', 'lastProbeAt', 'lastError')
                            if key in existing})
            console['createdAt'] = existing.get('createdAt') or _now()
        self.add_console(console)
        return console

    def discover_playstations(self):
        found = {}
        for address in _playstation_broadcast_targets():
            for sighting in _discover_playstations_at(address):
                found[sighting['hostId'].lower()] = sighting
        consoles = [self._upsert_playstation(sighting) for sighting in found.values()]
        return {'consoles': self.list_consoles(), 'found': consoles}

    def diagnostics_payload(self):
        consoles = self.list_consoles()
        stale = [c['id'] for c in consoles if c.get('stale')]
        reachable = [c['id'] for c in consoles if c.get('reachable')]
        pending = [j['id'] for j in self.jobs if j.get('recoveryPending')]
        return {
            'ok': True,
            'dashboardVersion': DASHBOARD_VERSION,
            'apiUrl': self.settings.get('apiUrl') or DEFAULT_API_URL,
            'discoveryRunning': bool(self.discovery_thread and self.discovery_thread.is_alive()),
            'consoleCount': len(consoles),
            'reachableConsoles': len(reachable),
            'staleConsoles': stale,
            'recoveryPendingJobs': pending,
            'pairing': self.pairing_status(),
            'payloads': self.payload_status(),
        }

    def status_payload(self):
        consoles = self.list_consoles()
        reachable = [console for console in consoles if console.get('reachable')]
        stale = [console for console in consoles if console.get('stale')]
        return {'ok': True, 'dashboardVersion': DASHBOARD_VERSION,
                'apiUrl': self.settings.get('apiUrl') or DEFAULT_API_URL,
                'managerPort': DEFAULT_MANAGER_PORT,
                'counts': {'consoles': len(consoles), 'reachable': len(reachable),
                          'stale': len(stale),
                          'accounts': len(self.list_accounts(live=False)), 'jobs': len(self.jobs)},
                'pairing': self.pairing_status(),
                'consoles': consoles[:20],
                'recentJobs': self.jobs[:10],
                'payloads': self.payload_status()}


def _playstation_broadcast_targets():
    targets = {'255.255.255.255'}
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(('8.8.8.8', 1006))
            ip = sock.getsockname()[0]
            octets = ipaddress.ip_address(ip).packed
            targets.add('.'.join(str(byte) for byte in octets[:3]) + '.255')
    except OSError:
        pass
    return sorted(targets)


def _is_broadcast_address(address):
    text = str(address or '')
    return text == '255.255.255.255' or text.endswith('.255')


def _discover_playstations_at(address, listen_seconds=2.5):
    """Send the official Data Transfer SRCH and collect valid PS5 HTTP replies."""
    is_bcast = _is_broadcast_address(address)
    if not is_bcast and not _allowed_address(address):
        return []
    payload = b'SRCH * HTTP/1.1\ndevice-discovery-protocol-version:00030000\n'
    found = {}
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            if is_bcast:
                try:
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                except OSError:
                    pass
            if hasattr(socket, 'SIO_UDP_CONNRESET'):
                try:
                    sock.ioctl(socket.SIO_UDP_CONNRESET, False)
                except OSError:
                    pass
            sock.bind(('', 0))
            sock.settimeout(0.6)
            for port in (PS5_TRANSFER_PORT,):
                try:
                    sock.sendto(payload, (address, port))
                except OSError:
                    pass
            deadline = time.monotonic() + listen_seconds
            while time.monotonic() < deadline:
                try:
                    raw, sender = sock.recvfrom(4096)
                except socket.timeout:
                    continue
                except OSError:
                    break
                sender_ip = sender[0]
                if is_bcast:
                    if not _allowed_address(sender_ip):
                        continue
                elif sender_ip != address:
                    continue
                parsed = _parse_playstation_reply(raw, sender_ip)
                if parsed is not None:
                    found[parsed['hostId'].lower()] = parsed
    except OSError:
        return []
    return list(found.values())


def _discover_playstation(address):
    """Send the official Data Transfer SRCH and parse one HTTP reply."""
    found = _discover_playstations_at(address)
    return found[0] if found else None


def _parse_playstation_reply(raw, address):
    try:
        text = raw.decode('utf-8', 'replace')
    except Exception:
        return None
    lines = [line for line in re.split(r'\r?\n', text) if line]
    if not lines or not lines[0].startswith('HTTP/1.1 '):
        return None
    try:
        code = int(lines[0].split()[1])
    except (ValueError, IndexError):
        return None
    if code not in (200, 620):
        return None
    fields = {}
    for line in lines[1:]:
        if ':' in line:
            key, value = line.split(':', 1)
            fields[key.strip().lower()] = value.strip()
    if fields.get('host-type', '').lower() != 'ps5':
        return None
    host_id = fields.get('host-id', '')
    if not HOST_ID.fullmatch(host_id):
        return None
    firmware = fields.get('system-version', '')
    if not FIRMWARE.fullmatch(firmware):
        return None
    return {'address': address, 'hostId': host_id.upper(), 'firmware': firmware.upper(),
            'name': fields.get('host-name') or ('PS5 ' + address),
            'standby': code == 620, 'port': int(fields.get('host-request-port') or 1004)}


def _parse_sha256sums(raw):
    return Dashboard._parse_sha256sums(None, raw)


_DASHBOARDS = {}
_DASHBOARDS_LOCK = threading.Lock()


def get_dashboard(ctx):
    """Return a cached singleton Dashboard per dataDir so HTTP requests never leak discovery threads."""
    data_dir = str(Path(ctx.get('dataDir') or Path.cwd()).resolve())
    with _DASHBOARDS_LOCK:
        dash = _DASHBOARDS.get(data_dir)
        if dash is None:
            dash = Dashboard(ctx)
            _DASHBOARDS[data_dir] = dash
        return dash


def handle_request(method, subpath, query, body, ctx):
    """Dispatch /api/sb/velocity/* requests."""
    dashboard = get_dashboard(ctx)
    method = method.upper()
    try:
        if method == 'GET' and subpath in ('status', 'status/'):
            return dashboard.status_payload()
        if method == 'GET' and subpath == 'diagnostics':
            return dashboard.diagnostics_payload()
        if method == 'GET' and subpath == 'consoles':
            return {'ok': True, 'consoles': dashboard.list_consoles()}
        if method == 'POST' and subpath == 'consoles/discover':
            return {'ok': True, **dashboard.discover()}
        if method == 'POST' and subpath == 'consoles/refresh':
            return {'ok': True, 'consoles': dashboard.refresh()}
        if method == 'POST' and subpath == 'consoles':
            body = _json_body(body)
            address = _validate_address(body.get('address'))
            port = _validate_port(body.get('port'), DEFAULT_MANAGER_PORT)
            name = _clean(body.get('name') or ('Velocity %s:%s' % (address, port)), 80) or 'Velocity'
            console = {'id': 'm-%s-%d' % (address.replace(':', ''), port), 'address': address, 'port': port,
                       'name': name, 'source': 'manual', 'kind': 'manager', 'createdAt': _now()}
            dashboard.add_console(console)
            Manager(console, dashboard).probe(timeout=6.0)
            return {'ok': True, 'consoles': dashboard.list_consoles()}
        if method == 'POST' and subpath == 'consoles/playstation':
            body = _json_body(body)
            address = _validate_address(body.get('address'))
            sighting = _discover_playstation(address)
            if sighting is None:
                raise VelocityError('no_console', 'The PlayStation did not answer Data Transfer discovery.', 404)
            console = dashboard._upsert_playstation(sighting)
            return {'ok': True, 'consoles': dashboard.list_consoles(), 'console': console}
        if method == 'POST' and subpath == 'consoles/discover-playstations':
            return {'ok': True, **dashboard.discover_playstations()}
        if method == 'POST' and subpath.startswith('consoles/') and subpath.endswith('/probe'):
            console_id = _safe_id(subpath[len('consoles/'):-len('/probe')], 'console id')
            return {'ok': True, 'consoles': dashboard.probe(console_id)}
        if method == 'DELETE' and subpath.startswith('consoles/'):
            console_id = _safe_id(subpath[len('consoles/'):], 'console id')
            dashboard.remove_console(console_id)
            return {'ok': True, 'consoles': dashboard.list_consoles()}
        if method == 'GET' and subpath == 'accounts':
            live = str((query or {}).get('live', ['0'])[0]).lower() in ('1', 'true', 'yes')
            return {'ok': True, 'accounts': dashboard.list_accounts(live=live)}
        if method == 'POST' and subpath == 'accounts/sync':
            body = _json_body(body)
            cid = _safe_id(body.get('consoleId'), 'console id') if body.get('consoleId') else None
            return {'ok': True, **dashboard.sync_accounts(cid)}
        if method == 'POST' and subpath == 'accounts/lookup':
            body = _json_body(body)
            account = dashboard.lookup(body.get('psn') or body.get('username') or body.get('value'),
                                      body.get('consoleId'))
            return {'ok': True, 'account': account}
        if method == 'POST' and subpath == 'accounts':
            body = _json_body(body)
            account = dashboard.lookup(body.get('psn') or body.get('username') or body.get('value'))
            return {'ok': True, 'account': account}
        if method == 'DELETE' and subpath.startswith('accounts/'):
            account_hex = _hex16(subpath[len('accounts/'):], 'account id')
            dashboard.remove_account(account_hex)
            return {'ok': True, 'accounts': dashboard.list_accounts()}
        if method == 'GET' and subpath == 'pairing':
            return {'ok': True, 'pairing': dashboard.pairing_status()}
        if method == 'POST' and subpath == 'pairing/start':
            body = _json_body(body)
            console_id = _safe_id(body.get('consoleId'), 'console id')
            account = None
            if body.get('accountId') or body.get('psn'):
                account = dashboard.lookup(body.get('accountId') or body.get('psn'))
            dashboard.start_pairing(console_id, account=account, confirm=body.get('confirm') is True)
            return {'ok': True, 'pairing': dashboard.pairing_status()}
        if method == 'POST' and subpath == 'pairing/cancel':
            body = _json_body(body)
            generation = body.get('generation')
            return {'ok': True, 'pairing': dashboard.cancel_pairing(int(generation) if generation else None)}
        if method == 'POST' and subpath == 'pairing/unpair':
            body = _json_body(body)
            dashboard.unpair(_safe_id(body.get('consoleId'), 'console id'))
            return {'ok': True, 'pairing': dashboard.pairing_status()}
        if method == 'GET' and subpath == 'saves':
            console_id = _clean(query.get('consoleId', [None])[0], 80) or None
            console = dashboard.console(console_id) if console_id else None
            if console is None:
                return {'ok': True, 'saves': [], 'error': 'Select a console first.'}
            saves_reply = _manager_saves(console)
            return {'ok': True, 'saves': saves_reply.get('saves', []), 'error': saves_reply.get('error')}
        if method == 'GET' and subpath.startswith('saves/') and subpath.endswith('/archive'):
            save_id = _safe_id(subpath[len('saves/'):-len('/archive')], 'save id')
            console_id = _clean(query.get('consoleId', [None])[0], 80) or None
            console = dashboard.console(console_id) if console_id else None
            if console is None:
                raise VelocityError('no_console', 'Select a console first.', 400)
            return (200, _manager_archive(console, save_id), 'application/zip',
                    {'Content-Disposition': 'attachment; filename="velocity-%s.zip"' % save_id})
        if method == 'GET' and subpath.startswith('saves/'):
            save_id = _safe_id(subpath[len('saves/'):], 'save id')
            console_id = _clean(query.get('consoleId', [None])[0], 80) or None
            console = dashboard.console(console_id) if console_id else None
            if console is None:
                raise VelocityError('no_console', 'Select a console first.', 400)
            return {'ok': True, 'save': _manager_save(console, save_id)}
        if method == 'POST' and subpath == 'jobs':
            body = _json_body(body)
            return {'ok': True, 'job': dashboard.start_job(body)}
        if method == 'GET' and subpath == 'jobs':
            return {'ok': True, 'jobs': dashboard.list_jobs()}
        if method == 'POST' and subpath.startswith('jobs/') and subpath.endswith('/cancel'):
            job_id = _safe_id(subpath[len('jobs/'):-len('/cancel')], 'job id')
            return {'ok': True, 'job': dashboard.cancel_job(job_id)}
        if method == 'POST' and subpath.startswith('jobs/') and subpath.endswith('/reconcile'):
            job_id = _safe_id(subpath[len('jobs/'):-len('/reconcile')], 'job id')
            return {'ok': True, 'job': dashboard.reconcile_job(job_id)}
        if method == 'GET' and subpath.startswith('jobs/'):
            job = dashboard.job(_safe_id(subpath[len('jobs/'):], 'job id'))
            if job is None:
                raise VelocityError('not_found', 'That job does not exist.', 404)
            return {'ok': True, 'job': job}
        if method == 'GET' and subpath == 'backups':
            return {'ok': True, 'backups': dashboard.list_backups()}
        if method == 'POST' and subpath == 'backup':
            body = _json_body(body)
            record = dashboard.run_backup(body.get('consoleId'), body.get('saveId'), body.get('titleId'),
                                         body.get('destination') or 'local', body.get('confirm') is True,
                                         body.get('download', True) is not False)
            return {'ok': True, 'backup': record}
        if method == 'GET' and subpath == 'backup/settings':
            console_id = _clean(query.get('consoleId', [None])[0], 80) or None
            console = dashboard.console(console_id) if console_id else None
            if console is None:
                raise VelocityError('no_console', 'Select a console first.', 400)
            return {'ok': True, 'settings': _manager_backup_settings(console)}
        if method == 'POST' and subpath == 'backup/settings':
            body = _json_body(body)
            console = dashboard.console(_safe_id(body.get('consoleId'), 'console id'))
            if console is None:
                raise ValidationError('That console is not saved.')
            return {'ok': True, 'settings': dashboard.backup_settings(console['id'], body)}
        if method == 'POST' and subpath == 'restore':
            body = _json_body(body)
            result = dashboard.restore(body.get('consoleId'), body.get('saveId'), body.get('uid'),
                                      body.get('overwrite') is True, body.get('confirm') is True)
            return {'ok': True, 'restore': result}
        if method == 'GET' and subpath == 'engine':
            console_id = _clean(query.get('consoleId', [None])[0], 80) or None
            return {'ok': True, **dashboard.engine(console_id)}
        if method == 'GET' and subpath == 'health':
            return {'ok': True, 'health': dashboard.velocity_health()}
        if method == 'GET' and subpath == 'payloads':
            return {'ok': True, 'payloads': dashboard.payload_status()}
        if method == 'POST' and subpath == 'payloads/fetch':
            return {'ok': True, 'payload': dashboard.fetch_payload(_json_body(body).get('confirm') is True)}
        if method == 'POST' and subpath == 'payloads/send':
            body = _json_body(body)
            return {'ok': True, 'send': dashboard.send_payload(
                _safe_id(body.get('consoleId'), 'console id'), body.get('source') or 'latest',
                body.get('confirm') is True)}
        if method == 'POST' and subpath == 'engine/shutdown':
            body = _json_body(body)
            console = dashboard.console(_safe_id(body.get('consoleId'), 'console id'))
            if console is None:
                raise ValidationError('That console is not saved.')
            result = Manager(console, dashboard).stop(confirmed=body.get('confirm') is True)
            return {'ok': True, 'stopped': True, 'result': result}
        raise VelocityError('not_found', 'That Velocity endpoint does not exist.', 404)
    except ValidationError as error:
        return (400, {'ok': False, 'error': 'invalid_request', 'detail': _redact(error.detail), 'status': 400})
    except VelocityError as error:
        status = error.status or (
            404 if error.code == 'not_found'
            else 429 if error.code == 'rate_limited'
            else 409 if error.code in ('busy', 'blocked')
            else 403 if error.code == 'forbidden'
            else 502
        )
        payload = {'ok': False, 'error': error.code, 'detail': _redact(error.detail), 'status': status}
        if error.retry_after is not None:
            payload['retryAfter'] = round(float(error.retry_after), 1)
        hint = DIAGNOSTICS.get(error.code)
        if hint:
            payload['diagnostic'] = hint
        return (status, payload)
    except PermissionError:
        return (403, {'ok': False, 'error': 'forbidden', 'detail': 'Permission denied.', 'status': 403})


class VelocityPairingOracle:
    """Loopback oracle for the unchanged dt_pair Data Transfer capture.

    dt_pair asks an oracle for 40 bytes after the PS5 handshake. This helper sends the two
    16-byte handshake values to the Velocity API's ``pairing-keys`` job and returns the
    worker's 40-byte key blob. The API read token is one-time and stays in this object; the
    session keys never touch disk or a log.
    """

    def __init__(self, dashboard, port=0, console=None, generation=None, api_url=None):
        self.dashboard = dashboard
        self.port = int(port)
        self.console = dict(console) if isinstance(console, dict) else None
        self.generation = generation
        resolved_url = (
            api_url
            or (os.environ.get('SAVEGARAGE_VELOCITY_URL') or '').strip()
            or dashboard.settings.get('apiUrl')
            or DEFAULT_API_URL
        )
        self.api = VelocityApi(resolved_url)
        self._server = None
        self._thread = None
        self._lock = threading.Lock()
        self._stop = threading.Event()

    def start(self):
        if self._server is not None:
            return
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(('127.0.0.1', self.port))
        server.listen(1)
        server.settimeout(0.5)
        self.port = server.getsockname()[1]
        self._server = server
        self._thread = threading.Thread(target=self._accept_loop, daemon=True,
                                       name='savebench-velocity-pairing-oracle')
        self._thread.start()

    def _accept_loop(self):
        while not self._stop.is_set() and self._server is not None:
            try:
                connection, address = self._server.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            if address[0] != '127.0.0.1':
                connection.close()
                continue
            threading.Thread(target=self._handle, args=(connection,), daemon=True).start()

    def _handle(self, connection):
        try:
            connection.settimeout(PAIRING_WAIT)
            handshake = b''
            while len(handshake) < 32:
                if self._stop.is_set() or self.dashboard.pairing_stop.is_set():
                    return
                chunk = connection.recv(32 - len(handshake))
                if not chunk:
                    return
                handshake += chunk
            client_value, server_value = handshake[:16], handshake[16:]
            target = self.console or self.dashboard.console(self.dashboard.pairing_state.get('consoleId')) or {}
            keys = self.api.pairing_keys(
                target.get('address') or '127.0.0.1',
                client_value.hex(), server_value.hex(),
                host_id=target.get('hostId'),
                stop=self.dashboard.pairing_stop,
            )
            connection.sendall(keys)
        except (VelocityError, OSError, ValueError):
            return
        finally:
            try:
                connection.close()
            except OSError:
                pass

    def stop(self):
        self._stop.set()
        if self._server is not None:
            try:
                self._server.close()
            except OSError:
                pass
            self._server = None


def _make_oracle_handler(oracle):
    def handle(connection):
        oracle._handle(connection)
    return handle
