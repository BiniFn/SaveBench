# SaveBench - Copyright (C) 2026 SaveBench contributors
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage) - GNU GPL v3; see LICENSE and NOTICE.
# Velocity Desktop by InertiaUX (https://github.com/InertiaUX/velocity-desktop), MIT; see THIRD-PARTY-NOTICES.
"""Dual-provider orchestration engine for GarlicSaves and Velocity in SaveBench.

Manages:
* Three user-selectable provider modes: ``garlic_only``, ``velocity_only``, and ``auto``.
* Preferred primary provider selection (``garlic`` or ``velocity``) when in ``auto`` mode.
* Explicit capability matrix and save-format/sidecar compatibility checks.
* Health, queue, latency, Retry-After, and exponential-backoff cooldown tracking.
* Pre-acceptance-only automatic failover with automatic recovery back to preferred primary.
* Strict refusal to retry permanent failures, invalid credentials, or unsupported operations
  through another provider.
* Idempotency / duplicate-job prevention, mid-job provider locking, cooperative cancellation,
  local queueing when both providers are unavailable, and crash/restart recovery.
* Provider-specific sidecar metadata preservation and SHA-256 save integrity verification.
* Redacted activity log, recent failures, and failover history persisted with mode 0600.

GarlicTransfer remains a separate PS5 transfer companion and is not conflated with either
save-processing provider. No fake success or fake hardware-verified states are ever produced.
"""
from concurrent.futures import ThreadPoolExecutor
import email.utils
import hashlib
import io
import json
import os
import re
import threading
import time
import uuid
import zipfile
from pathlib import Path

MODES = ('garlic_only', 'velocity_only', 'auto')
PROVIDERS = ('garlic', 'velocity')
MODE_LABELS = {
    'garlic_only': 'GarlicSaves Only',
    'velocity_only': 'Velocity Only',
    'auto': 'Automatic Mode',
}
PROVIDER_LABELS = {
    'garlic': 'GarlicSaves',
    'velocity': 'Velocity',
}

DEFAULT_RATE_LIMIT_SECONDS = 60.0
MAX_RETRY_AFTER_SECONDS = 3600.0
COOLDOWN_BASE_SECONDS = 15.0
COOLDOWN_MAX_SECONDS = 300.0
MAX_LOG_ENTRIES = 200
MAX_FAILURES = 100
MAX_FAILOVER_HISTORY = 150
MAX_JOBS = 300
MAX_LOG_FILE_BYTES = 1024 * 1024
META_FILENAME = 'savebench-provider-meta.json'

ACTIVE_JOB_STATES = ('requested', 'queued_local', 'accepted', 'running')
LOCKED_JOB_STATES = ('accepted', 'running')
TERMINAL_JOB_STATES = ('completed', 'failed', 'cancelled')

SECRET_RE = re.compile(
    r'(?i)(token|secret|worker[_-]?key|api[_-]?key|password|passwd|authorization|bearer|x-worker-key)\s*[:=]\s*\S+'
)
BEARER_RE = re.compile(r'(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+')
SAFE_ID_RE = re.compile(r'\A[A-Za-z0-9._:-]{1,96}\Z')

# Explicit capability matrix for both save-processing providers.
# Local editor/inspector/validator operations remain available inside SaveBench regardless of provider state.
CAPABILITIES = {
    'encrypt': {
        'label': 'Encryption',
        'description': 'Pack and seal an edited save workspace into a PS5 save image.',
        'garlic': {
            'supported': True,
            'via': 'garlic_api',
            'notes': 'Uses GarlicSaves workspace with chives.dat template and chives.json layout.',
        },
        'velocity': {
            'supported': True,
            'via': 'velocity_api',
            'fallback': True,
            'notes': 'Automatic mode uses Velocity after GarlicSaves is busy or unavailable. Requires ZIP_STORED (method 0) workspace, 16-hex account_id, and PS5IMAGE/chives.json.',
        },
    },
    'decrypt': {
        'label': 'Decryption',
        'description': 'Decrypt an encrypted PS5 save image into an editable save tree.',
        'garlic': {
            'supported': True,
            'via': 'garlic_api',
            'notes': 'Returns save file, sce_sys/, chives.dat, and chives.json.',
        },
        'velocity': {
            'supported': True,
            'via': 'velocity_api',
            'fallback': True,
            'notes': 'Automatic mode uses Velocity after GarlicSaves is busy or unavailable. Returns save file, sce_sys/, PS5IMAGE, chives.json, and chives.dat when present.',
        },
    },
    'resign': {
        'label': 'Resigning',
        'description': 'Re-sign an encrypted PS5 save image for another 16-hex PSN account ID.',
        'garlic': {
            'supported': True,
            'via': 'garlic_api',
            'notes': 'Requires valid GarlicSaves sign-in.',
        },
        'velocity': {
            'supported': True,
            'via': 'velocity_api',
            'fallback': True,
            'notes': 'Automatic mode uses Velocity after GarlicSaves is busy or unavailable. Uses resign op with options.account_id and output_image=true.',
        },
    },
    'reregion': {
        'label': 'Reregioning',
        'description': 'Change save title region through a compatible backend.',
        'garlic': {
            'supported': False,
            'via': None,
            'notes': 'Not exposed as a native GarlicSaves API operation.',
        },
        'velocity': {
            'supported': True,
            'via': 'velocity_manager',
            'notes': 'Requires a reachable local Velocity SaveMgr manager with reregion capability.',
        },
    },
    'validate': {
        'label': 'Save Validation',
        'description': 'Verify save structure and integrity remotely.',
        'garlic': {
            'supported': False,
            'via': None,
            'notes': 'Use SaveBench local integrity checks / Save Doctor instead.',
        },
        'velocity': {
            'supported': True,
            'via': 'velocity_manager',
            'notes': 'Requires a reachable local Velocity SaveMgr manager.',
        },
    },
    'inspect': {
        'label': 'Save Inspection',
        'description': 'Inspect save metadata and contents through the provider.',
        'garlic': {
            'supported': False,
            'via': None,
            'notes': 'Use SaveBench local Astra XO / Save Doctor inspector instead.',
        },
        'velocity': {
            'supported': True,
            'via': 'velocity_manager',
            'notes': 'Requires a reachable local Velocity SaveMgr manager.',
        },
    },
    'prepare_save': {
        'label': 'Save Preparation',
        'description': 'Build a provider-ready save workspace preserving sidecar metadata.',
        'garlic': {
            'supported': True,
            'via': 'local_workspace',
            'notes': 'Preserves chives.dat, chives.json, param.sfo, and keystone.',
        },
        'velocity': {
            'supported': True,
            'via': 'local_workspace',
            'notes': 'Re-packs as ZIP_STORED (method 0) and preserves PS5IMAGE and chives.json.',
        },
    },
    'pairing_keys': {
        'label': 'Data Transfer Pairing Keys',
        'description': 'Derive the 40-byte PS5 Data Transfer pairing key blob.',
        'garlic': {
            'supported': True,
            'via': 'garlic_api',
            'notes': 'Requires a signed-in GarlicSaves account.',
        },
        'velocity': {
            'supported': True,
            'via': 'velocity_api',
            'primaryRole': True,
            'notes': 'Primary (on by default, Astra XO model). Sends only PS5 handshake, local IP, and host ID; never save files.',
        },
    },
    'backup': {
        'label': 'Console Backup',
        'description': 'Trigger and archive a save backup from a Velocity SaveMgr console.',
        'garlic': {
            'supported': False,
            'via': None,
            'notes': 'Not provided by GarlicSaves API (use GarlicTransfer companion for Data Transfer).',
        },
        'velocity': {
            'supported': True,
            'via': 'velocity_manager',
            'notes': 'Requires reachable Velocity manager and explicit confirmation.',
        },
    },
    'restore': {
        'label': 'Console Restore',
        'description': 'Import/restore a save onto a Velocity SaveMgr console.',
        'garlic': {
            'supported': False,
            'via': None,
            'notes': 'Not provided by GarlicSaves API (use GarlicTransfer companion for Data Transfer).',
        },
        'velocity': {
            'supported': True,
            'via': 'velocity_manager',
            'notes': 'Requires reachable Velocity manager and explicit confirmation.',
        },
    },
    'account_sync': {
        'label': 'Account Sync & Lookup',
        'description': 'Read signed-in or console-discovered PSN account IDs.',
        'garlic': {
            'supported': True,
            'via': 'garlic_api',
            'notes': 'Returns signed-in GarlicSaves account username and Priority state.',
        },
        'velocity': {
            'supported': True,
            'via': 'velocity_manager_and_api',
            'notes': 'Syncs console users from reachable Velocity managers and resolves PSN IDs.',
        },
    },
}

PROVIDER_SIDECARS = {
    'garlic': {
        'requiredForEncrypt': ['sce_sys/param.sfo', 'sce_sys/keystone', 'chives.dat', 'chives.json'],
        'preserved': ['chives.dat', 'chives.json', 'sce_sys/param.sfo', 'sce_sys/keystone'],
        'zipMethod': 'deflated_or_stored',
    },
    'velocity': {
        'requiredForEncrypt': ['sce_sys/param.sfo', 'sce_sys/keystone', 'chives.json'],
        'preserved': ['PS5IMAGE', 'chives.json', 'chives.dat', 'sce_sys/param.sfo', 'sce_sys/keystone'],
        'zipMethod': 'stored_only',
    },
}


class ProviderError(Exception):
    """Structured dual-provider error."""

    def __init__(self, code, detail, status=400, category='permanent', retry_after=None):
        super().__init__(detail)
        self.code = code
        self.detail = _redact(detail)
        self.status = status
        self.category = category
        self.retry_after = retry_after


def _now_iso(ts=None):
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(time.time() if ts is None else ts))


def _clean(value, limit=320):
    text = '' if value is None else str(value)
    return text.replace('\r', ' ').replace('\n', ' ').strip()[:limit]


def _redact(text):
    value = _clean(text, 600)
    value = BEARER_RE.sub('Bearer [redacted]', value)
    value = SECRET_RE.sub(lambda m: m.group(1) + ': [redacted]', value)
    return value


def _write_private(path, raw):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_name(f'{path.name}.tmp-{os.getpid()}-{uuid.uuid4().hex[:6]}')
    with open(tmp, 'wb') as handle:
        handle.write(raw)
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, path)


def _read_json(path, default):
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else default
    except (OSError, ValueError):
        return default


def parse_retry_after(value, now=None):
    """Parse HTTP Retry-After header (seconds or HTTP-date) into clamped float seconds, or None."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        if value <= 0:
            return None
        return float(min(value, MAX_RETRY_AFTER_SECONDS))
    text = str(value).strip()
    if not text:
        return None
    try:
        secs = float(text)
        if secs <= 0:
            return None
        return float(min(secs, MAX_RETRY_AFTER_SECONDS))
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
    if secs <= 0:
        return None
    return float(min(secs, MAX_RETRY_AFTER_SECONDS))


def sha256_bytes(data):
    return hashlib.sha256(bytes(data)).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as handle:
        for chunk in iter(lambda: handle.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def inspect_save_tree(top_dir, origin_provider=None):
    """Inspect a decrypted save tree directory and report present sidecars and SHA-256 digests."""
    top = Path(top_dir)
    if not top.is_dir():
        raise ProviderError('missing_save_tree', 'Save folder does not exist.', 400, 'bad_request')
    param_sfo = top / 'sce_sys' / 'param.sfo'
    keystone = top / 'sce_sys' / 'keystone'
    chives_dat = top / 'chives.dat'
    chives_json = top / 'chives.json'
    ps5_image = top / 'PS5IMAGE'
    sidecars = []
    file_hashes = {}
    for item in sorted(top.rglob('*')):
        if not item.is_file():
            continue
        rel = item.relative_to(top).as_posix()
        if rel == META_FILENAME:
            continue
        file_hashes[rel] = sha256_file(item)
        if rel in ('chives.dat', 'chives.json', 'PS5IMAGE', 'sce_sys/param.sfo', 'sce_sys/keystone'):
            sidecars.append(rel)
    chives_meta = _read_json(chives_json, {}) if chives_json.is_file() else {}
    inferred = origin_provider
    if inferred is None:
        if ps5_image.is_file() and not chives_dat.is_file():
            inferred = 'velocity'
        elif chives_dat.is_file() and not ps5_image.is_file():
            inferred = 'garlic'
        else:
            existing_meta = read_provider_meta(top)
            inferred = existing_meta.get('originProvider') if existing_meta else None
    return {
        'originProvider': inferred,
        'format': 'ps5_save_tree',
        'hasParamSfo': param_sfo.is_file(),
        'hasKeystone': keystone.is_file(),
        'chivesDatPresent': chives_dat.is_file(),
        'chivesJsonPresent': chives_json.is_file(),
        'ps5ImagePresent': ps5_image.is_file(),
        'sidecars': sidecars,
        'fileCount': len(file_hashes),
        'originalImageSizeBytes': chives_meta.get('original_image_size_bytes'),
        'treeSha256': sha256_bytes(json.dumps(file_hashes, sort_keys=True).encode('utf-8')),
    }


def write_provider_meta(target_dir, meta):
    """Write redacted provider-specific sidecar metadata into target_dir."""
    target = Path(target_dir)
    if not target.is_dir():
        raise ProviderError('missing_dir', 'Metadata target directory does not exist.', 400, 'bad_request')
    clean = {
        'originProvider': meta.get('originProvider'),
        'operation': meta.get('operation'),
        'format': meta.get('format') or 'ps5_save_tree',
        'createdAt': meta.get('createdAt') or _now_iso(),
        'chivesDatPresent': bool(meta.get('chivesDatPresent')),
        'chivesJsonPresent': bool(meta.get('chivesJsonPresent')),
        'ps5ImagePresent': bool(meta.get('ps5ImagePresent')),
        'sidecars': list(meta.get('sidecars') or []),
        'sha256': meta.get('sha256') or meta.get('treeSha256'),
        'hardwareVerified': bool(meta.get('hardwareVerified')),
        'notes': _clean(meta.get('notes') or '', 240) or None,
    }
    _write_private(target / META_FILENAME, json.dumps(clean, indent=2, sort_keys=True).encode('utf-8'))
    return clean


def read_provider_meta(target_dir):
    path = Path(target_dir) / META_FILENAME
    if not path.is_file():
        return None
    return _read_json(path, None)


def verify_output_integrity(target, expected_sha256=None, kind='any'):
    """Verify save artifact integrity without mutating it. Raises ProviderError on mismatch/corruption."""
    if isinstance(target, (bytes, bytearray)):
        raw = bytes(target)
        actual_sha = sha256_bytes(raw)
        size = len(raw)
        head = raw[:4]
        is_bytes = True
    else:
        path = Path(target)
        if not path.is_file():
            return {'ok': False, 'error': 'Output file is missing.', 'sha256': None, 'size': 0}
        size = path.stat().st_size
        actual_sha = sha256_file(path)
        with open(path, 'rb') as handle:
            head = handle.read(4)
        is_bytes = False
    if size == 0:
        return {'ok': False, 'error': 'Output payload is empty.', 'sha256': actual_sha, 'size': 0}
    if expected_sha256 and actual_sha.lower() != str(expected_sha256).strip().lower():
        return {
            'ok': False,
            'error': 'SHA-256 checksum mismatch between expected and produced output.',
            'sha256': actual_sha,
            'expectedSha256': str(expected_sha256).strip().lower(),
            'size': size,
        }
    if kind == 'save_image':
        if size < 0x1000 or head[:2] == b'PK':
            return {
                'ok': False,
                'error': 'Output is not a valid sealed PS5 save image.',
                'sha256': actual_sha,
                'size': size,
            }
    elif kind == 'zip':
        try:
            source = io.BytesIO(raw) if is_bytes else str(target)
            with zipfile.ZipFile(source, 'r') as zf:
                bad = zf.testzip()
                if bad is not None:
                    return {
                        'ok': False,
                        'error': f'ZIP archive failed CRC verification at {bad}.',
                        'sha256': actual_sha,
                        'size': size,
                    }
                if not zf.namelist():
                    return {'ok': False, 'error': 'ZIP archive is empty.', 'sha256': actual_sha, 'size': size}
        except (zipfile.BadZipFile, OSError) as exc:
            return {'ok': False, 'error': f'Invalid ZIP archive: {_clean(exc, 160)}', 'sha256': actual_sha, 'size': size}
    return {'ok': True, 'error': None, 'sha256': actual_sha, 'size': size}


def capability_matrix():
    """Return the full provider capability matrix and sidecar metadata rules."""
    rows = []
    for op, entry in CAPABILITIES.items():
        rows.append({
            'operation': op,
            'label': entry['label'],
            'description': entry['description'],
            'garlic': dict(entry['garlic']),
            'velocity': dict(entry['velocity']),
        })
    return {
        'operations': rows,
        'sidecars': {k: dict(v) for k, v in PROVIDER_SIDECARS.items()},
        'companion': {
            'name': 'GarlicTransfer',
            'separateCompanion': True,
            'role': 'Separate desktop companion for PS5 Data Transfer download/upload.',
        },
    }


def check_compatibility(provider, operation, save_meta=None):
    """Determine whether ``provider`` supports ``operation`` for ``save_meta`` format/sidecars.

    Returns ``(compatible: bool, reason: str)``.
    """
    if provider not in PROVIDERS:
        return False, f'Unknown provider {provider!r}.'
    op = str(operation or '').strip().lower()
    cap = CAPABILITIES.get(op)
    if cap is None:
        return False, f'Unknown operation {op!r}.'
    info = cap.get(provider) or {}
    if not info.get('supported'):
        return False, info.get('notes') or f'{PROVIDER_LABELS[provider]} does not support {op}.'
    meta = save_meta if isinstance(save_meta, dict) else {}
    fmt = str(meta.get('format') or '').strip().lower()
    if fmt and fmt not in ('ps5_save_tree', 'ps5_save_image', 'ps5_zip', 'any'):
        if op in ('encrypt', 'decrypt', 'resign', 'prepare_save'):
            return False, f'Save format {fmt!r} is not compatible with {PROVIDER_LABELS[provider]} {op}.'
    if meta.get('strictProvider') and meta.get('originProvider') in PROVIDERS:
        if meta['originProvider'] != provider:
            return (
                False,
                f"Save metadata requires {PROVIDER_LABELS[meta['originProvider']]} sidecars; refusing cross-provider {op}.",
            )
    if op == 'encrypt':
        if provider == 'garlic' and meta.get('chivesDatPresent') is False:
            return (
                False,
                'GarlicSaves encrypt requires chives.dat, which is absent from this save tree '
                '(Velocity-only sidecars are not interchangeable with GarlicSaves templates).',
            )
        if provider == 'velocity':
            if meta.get('chivesJsonPresent') is False and meta.get('ps5ImagePresent') is False:
                return (
                    False,
                    'Velocity encrypt requires chives.json / PS5IMAGE sidecars, which are absent from this save tree.',
                )
            if meta.get('zipMethod') == 'deflated' and meta.get('canRepackStored') is False:
                return (
                    False,
                    'Velocity encrypt requires a STORED (method 0) ZIP workspace.',
                )
    if op == 'prepare_save':
        if provider == 'garlic' and meta.get('chivesDatPresent') is False:
            return False, 'GarlicSaves workspace preparation requires chives.dat.'
        if provider == 'velocity' and meta.get('chivesJsonPresent') is False:
            return False, 'Velocity workspace preparation requires chives.json.'
    return True, 'Compatible'


def classify_error(error=None, *, code=None, status=None, message=None):
    """Classify an error into ``(category, failover_allowed, retry_after_seconds)``.

    Permanent errors, invalid credentials, bad requests, integrity mismatches, cancellations,
    and unsupported operations MUST NEVER fail over to another provider.
    """
    err_name = type(error).__name__ if error is not None else ''
    err_code = str(code or getattr(error, 'code', '') or '').strip().lower()
    err_status = status if status is not None else getattr(error, 'status', None)
    err_msg = str(message if message is not None else (error or '')).strip()
    err_low = err_msg.lower()
    retry_after = parse_retry_after(getattr(error, 'retry_after', None))

    if err_code in ('cancelled', 'canceled') or 'cancelled' in err_low or 'canceled' in err_low:
        return 'cancelled', False, None
    if err_code in ('unsupported', 'incompatible', 'not_supported', 'enc_no_template'):
        return 'unsupported', False, None
    if err_code in ('integrity_mismatch', 'checksum_mismatch', 'bad_result', 'result_refused'):
        return 'integrity_mismatch', False, None
    if isinstance(error, ProviderError):
        return error.category, error.category in (
            'rate_limited', 'busy', 'unavailable', 'timeout', 'network', 'server_error'
        ), retry_after

    # Credential / auth / permission errors: never switch provider automatically
    if (
        err_name in ('VelocityAuthError', 'KeyDisabled', 'NotSignedIn', 'SignInError', 'Forbidden', 'PermissionError')
        or err_status in (401, 403)
        or err_code in ('auth_error', 'invalid_credentials', 'key_disabled', 'not_signed_in', 'forbidden', 'unauthorized')
    ):
        return 'invalid_credentials', False, None

    # Bad input / client request errors: never switch provider automatically
    if (
        err_name in ('VelocityBadRequest', 'BadRequest', 'ValidationError', 'ValueError')
        or err_status in (400, 404, 405, 422)
        or err_code in ('invalid_request', 'bad_request', 'not_found')
    ):
        return 'bad_request', False, None

    # Rate limit: respect Retry-After and fail over pre-acceptance
    if (
        err_name == 'VelocityRateLimited'
        or err_status == 429
        or err_code in ('rate_limited', 'http_429', 'key_rate_limited', 'garlic_rate_limited')
        or 'rate limit' in err_low
    ):
        return 'rate_limited', True, retry_after or DEFAULT_RATE_LIMIT_SECONDS

    # Busy / queue closed
    if (
        err_name in ('QueueBusy', 'FreeWait', 'FreeWaitOver')
        or err_code in ('busy', 'queue_busy', 'queue_closed', 'queued', 'queue_full')
        or 'queue closed' in err_low
        or 'free queue' in err_low
        or 'is busy' in err_low
    ):
        return 'busy', True, retry_after

    # Timeout
    if (
        err_name in ('VelocityTimeout', 'JobTimedOut', 'TimeoutError')
        or err_status in (408, 504)
        or err_code in ('timeout', 'http_408', 'http_504')
        or 'timed out' in err_low
        or 'timeout' in err_low
    ):
        return 'timeout', True, retry_after

    # Network / unreachable
    if (
        err_name in ('NetworkError', 'ConnectionError', 'OSError')
        or err_code in ('unreachable', 'network', 'network_error', 'no_manager')
        or 'could not reach' in err_low
        or 'connection refused' in err_low
        or 'connection reset' in err_low
    ):
        return 'network', True, retry_after

    # Upstream 5xx / unavailable
    if (
        err_name in ('Unavailable', 'FrontDown')
        or (isinstance(err_status, int) and 500 <= err_status <= 599)
        or err_code in ('unavailable', 'server_error')
    ):
        return 'server_error', True, retry_after

    # Job failed on the save itself or unknown permanent failure: do not retry elsewhere
    if err_name == 'VelocityJobFailed' or err_code in ('job_failed', 'permanent'):
        return 'permanent', False, None

    return 'permanent', False, None


def _default_provider_state(name):
    return {
        'id': name,
        'label': PROVIDER_LABELS[name],
        'connectionStatus': 'unknown',
        'available': None,
        'configured': name == 'velocity',
        'queueDepth': None,
        'queueClosed': None,
        'workersOnline': None,
        'activeJobs': 0,
        'successCount': 0,
        'failureCount': 0,
        'consecutiveFailures': 0,
        'rateLimitedUntil': 0.0,
        'cooldownUntil': 0.0,
        'retryAfterSeconds': None,
        'lastLatencyMs': None,
        'avgLatencyMs': None,
        'latencySamples': 0,
        'lastSuccessAt': None,
        'lastFailureAt': None,
        'lastCheckedAt': None,
        'lastError': None,
        'lastErrorCategory': None,
        'detail': None,
    }


def _default_settings():
    return {
        'mode': 'auto',
        'primary': 'garlic',
        # Automatic mode keeps GarlicSaves primary and uses Velocity for PS5 transfer keys and as the save-crypt
        # fallback when GarlicSaves is busy or unavailable. Confirmed Priority accounts stay on GarlicSaves.
        # The user can still choose GarlicSaves Only, Velocity Only, or turn off Velocity save crypt in Providers.
        'velocityTransferKeys': True,
        'velocityCryptEnabled': True,
        'queueWhenUnavailable': True,
        'respectPriorityGuard': True,
        'velocityBeta': True,
        'updatedAt': _now_iso(),
    }


def _compute_idempotency_key(operation, input_sha256=None, account_id=None, target_id=None):
    parts = [
        str(operation or '').strip().lower(),
        str(input_sha256 or '').strip().lower(),
        str(account_id or '').strip().lower(),
        str(target_id or '').strip(),
    ]
    return sha256_bytes('|'.join(parts).encode('utf-8'))[:24]


class ProviderManager:
    """Thread-safe persistent coordinator for GarlicSaves + Velocity dual-provider operation."""

    def __init__(self, data_dir, *, clock=time.time, config_sink=None, on_settings_change=None,
                 on_clear_cooldowns=None,
                 garlic_probe=None, velocity_probe=None, executor_fn=None, cancel_fn=None,
                 status_fn=None, priority_fn=None, env=None, max_workers=4, jitter=False):
        self.data_dir = Path(data_dir) / 'providers'
        self.data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            os.chmod(self.data_dir, 0o700)
        except OSError:
            pass
        self.state_path = self.data_dir / 'state.json'
        self.activity_path = self.data_dir / 'activity.log'
        self._clock = clock
        self._config_sink = config_sink
        self._on_settings_change = on_settings_change
        self._on_clear_cooldowns = on_clear_cooldowns
        self._garlic_probe = garlic_probe
        self._velocity_probe = velocity_probe
        self._executor_fn = executor_fn
        self._cancel_fn = cancel_fn
        self._status_fn = status_fn
        self._priority_fn = priority_fn
        self._env = os.environ if env is None else env
        self._jitter = bool(jitter)
        self._lock = threading.RLock()
        self._stops = {}
        self._executor = ThreadPoolExecutor(max_workers=max(1, int(max_workers)), thread_name_prefix='sb-provider')
        self._closed = False
        self._active_provider = None
        self._load_state()
        self.recover_on_start()

    # ------------------------------------------------------------------ Persistence
    def _load_state(self):
        raw = _read_json(self.state_path, {})
        settings = _default_settings()
        saved_settings = raw.get('settings') if isinstance(raw.get('settings'), dict) else {}
        if saved_settings.get('mode') in MODES:
            settings['mode'] = saved_settings['mode']
        if saved_settings.get('primary') in PROVIDERS:
            settings['primary'] = saved_settings['primary']
        if isinstance(saved_settings.get('queueWhenUnavailable'), bool):
            settings['queueWhenUnavailable'] = saved_settings['queueWhenUnavailable']
        if isinstance(saved_settings.get('respectPriorityGuard'), bool):
            settings['respectPriorityGuard'] = saved_settings['respectPriorityGuard']
        if isinstance(saved_settings.get('velocityTransferKeys'), bool):
            settings['velocityTransferKeys'] = saved_settings['velocityTransferKeys']
        if isinstance(saved_settings.get('velocityCryptEnabled'), bool):
            settings['velocityCryptEnabled'] = saved_settings['velocityCryptEnabled']
        if saved_settings.get('updatedAt'):
            settings['updatedAt'] = saved_settings['updatedAt']
        self.settings = settings
        self.providers = {}
        saved_providers = raw.get('providers') if isinstance(raw.get('providers'), dict) else {}
        for name in PROVIDERS:
            st = _default_provider_state(name)
            loaded = saved_providers.get(name) if isinstance(saved_providers.get(name), dict) else {}
            for key in st:
                if key in loaded and loaded[key] is not None:
                    st[key] = loaded[key]
            # Active worker threads do not survive restart; reset runtime counter cleanly.
            st['activeJobs'] = 0
            self.providers[name] = st
        self.jobs = list(raw.get('jobs') or [])[-MAX_JOBS:] if isinstance(raw.get('jobs'), list) else []
        self.failover_history = (
            list(raw.get('failoverHistory') or [])[-MAX_FAILOVER_HISTORY:]
            if isinstance(raw.get('failoverHistory'), list) else []
        )
        self.recent_failures = (
            list(raw.get('recentFailures') or [])[-MAX_FAILURES:]
            if isinstance(raw.get('recentFailures'), list) else []
        )
        self.activity_log = (
            list(raw.get('activityLog') or [])[-MAX_LOG_ENTRIES:]
            if isinstance(raw.get('activityLog'), list) else []
        )
        self._active_provider = raw.get('activeProvider') if raw.get('activeProvider') in PROVIDERS else None

    def _save_state_locked(self):
        payload = {
            'version': 1,
            'settings': dict(self.settings),
            'activeProvider': self._active_provider,
            'providers': {k: dict(v) for k, v in self.providers.items()},
            'jobs': self.jobs[-MAX_JOBS:],
            'failoverHistory': self.failover_history[-MAX_FAILOVER_HISTORY:],
            'recentFailures': self.recent_failures[-MAX_FAILURES:],
            'activityLog': self.activity_log[-MAX_LOG_ENTRIES:],
        }
        _write_private(self.state_path, json.dumps(payload, indent=2, sort_keys=True).encode('utf-8'))

    def _log_locked(self, level, event, message, **extra):
        entry = {
            'at': _now_iso(self._clock()),
            'level': str(level or 'info'),
            'event': str(event or 'info'),
            'message': _redact(message),
        }
        for key, value in extra.items():
            if value is not None:
                entry[key] = _redact(value) if isinstance(value, str) else value
        self.activity_log.insert(0, entry)
        self.activity_log = self.activity_log[:MAX_LOG_ENTRIES]
        try:
            if self.activity_path.is_file() and self.activity_path.stat().st_size > MAX_LOG_FILE_BYTES:
                rotated = self.data_dir / 'activity.log.1'
                os.replace(self.activity_path, rotated)
            line = json.dumps(entry, sort_keys=True) + '\n'
            fd = os.open(str(self.activity_path), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            try:
                os.write(fd, line.encode('utf-8'))
            finally:
                os.close(fd)
        except OSError:
            pass

    # ------------------------------------------------------------------ Restart recovery
    def recover_on_start(self):
        """Reconcile in-flight jobs after an application restart without duplicating accepted jobs."""
        with self._lock:
            changed = False
            pending_count = 0
            requeued_count = 0
            for job in self.jobs:
                state = job.get('state')
                if state in LOCKED_JOB_STATES:
                    job['providerLocked'] = True
                    if not job.get('recoveryPending'):
                        job['recoveryPending'] = True
                        job['statusNote'] = (
                            'Application restarted while this job was accepted by '
                            f"{PROVIDER_LABELS.get(job.get('provider'), job.get('provider') or 'a provider')}. "
                            'SaveBench will NOT re-submit it automatically to avoid duplicates.'
                        )
                        job['updatedAt'] = _now_iso(self._clock())
                        changed = True
                    pending_count += 1
                elif state == 'requested':
                    job['state'] = 'queued_local'
                    job['provider'] = None
                    job['providerLocked'] = False
                    job['queueReason'] = 'Interrupted before any provider accepted this job; safe to dispatch.'
                    job['statusNote'] = 'Moved to local queue during restart recovery.'
                    job['updatedAt'] = _now_iso(self._clock())
                    changed = True
                    requeued_count += 1
            if pending_count or requeued_count:
                self._log_locked(
                    'warn',
                    'restart_recovery',
                    f'Recovered {pending_count} accepted job(s) awaiting reconciliation and '
                    f'{requeued_count} unaccepted request(s) moved to the local queue.',
                    pending=pending_count,
                    requeued=requeued_count,
                )
            if changed:
                self._save_state_locked()
            return {'pending': pending_count, 'requeued': requeued_count}

    # ------------------------------------------------------------------ Settings & modes
    def get_settings(self):
        with self._lock:
            return dict(self.settings)

    def update_settings(self, *, mode=None, primary=None, queue_when_unavailable=None,
                        respect_priority_guard=None, velocity_transfer_keys=None,
                        velocity_crypt_enabled=None):
        with self._lock:
            if mode is not None:
                mode_val = str(mode).strip().lower()
                if mode_val not in MODES:
                    raise ProviderError(
                        'invalid_mode',
                        f'mode must be one of {", ".join(MODES)}.',
                        400,
                        'bad_request',
                    )
                old_mode = self.settings['mode']
                self.settings['mode'] = mode_val
                if mode_val != old_mode:
                    self._log_locked(
                        'info',
                        'mode_changed',
                        f'Provider mode changed from {MODE_LABELS[old_mode]} to {MODE_LABELS[mode_val]}.',
                        fromMode=old_mode,
                        toMode=mode_val,
                    )
            if primary is not None:
                prim_val = str(primary).strip().lower()
                if prim_val not in PROVIDERS:
                    raise ProviderError(
                        'invalid_primary',
                        f'primary must be one of {", ".join(PROVIDERS)}.',
                        400,
                        'bad_request',
                    )
                old_prim = self.settings['primary']
                self.settings['primary'] = prim_val
                if prim_val != old_prim:
                    self._log_locked(
                        'info',
                        'primary_changed',
                        f'Preferred primary provider changed from {PROVIDER_LABELS[old_prim]} '
                        f'to {PROVIDER_LABELS[prim_val]}.',
                        fromPrimary=old_prim,
                        toPrimary=prim_val,
                    )
            if queue_when_unavailable is not None:
                self.settings['queueWhenUnavailable'] = bool(queue_when_unavailable)
            if respect_priority_guard is not None:
                self.settings['respectPriorityGuard'] = bool(respect_priority_guard)
            if velocity_transfer_keys is not None:
                old_vk = bool(self.settings.get('velocityTransferKeys', True))
                new_vk = bool(velocity_transfer_keys)
                self.settings['velocityTransferKeys'] = new_vk
                if new_vk != old_vk:
                    self._log_locked(
                        'info',
                        'velocity_keys_toggled',
                        f'Velocity PS5 transfer keys {"enabled" if new_vk else "disabled"}.',
                        velocityTransferKeys=new_vk,
                    )
            if velocity_crypt_enabled is not None:
                old_vc = bool(self.settings.get('velocityCryptEnabled', False))
                new_vc = bool(velocity_crypt_enabled)
                self.settings['velocityCryptEnabled'] = new_vc
                if new_vc != old_vc:
                    self._log_locked(
                        'info',
                        'velocity_crypt_toggled',
                        f'Optional Velocity save encrypt/decrypt failover {"enabled" if new_vc else "disabled"}.',
                        velocityCryptEnabled=new_vc,
                    )
            self.settings['updatedAt'] = _now_iso(self._clock())
            self._save_state_locked()
            snapshot = dict(self.settings)
        if self._config_sink is not None:
            try:
                self._config_sink(snapshot)
            except Exception:
                pass
        if self._on_settings_change is not None:
            try:
                self._on_settings_change(snapshot)
            except Exception:
                pass
        return snapshot

    def apply_env_override_view(self):
        """Return effective mode/env flags without mutating persisted user preference."""
        env_crypt = str(self._env.get('SAVEGARAGE_CRYPT') or '').strip().lower()
        env_velo = str(self._env.get('SAVEGARAGE_VELOCITY') or '').strip().lower()
        velocity_env_off = env_velo in ('off', '0', 'false', 'no', 'disable', 'disabled')
        velocity_env_only = env_crypt == 'velocity'
        return {
            'velocityEnvOff': velocity_env_off,
            'velocityEnvOnly': velocity_env_only,
        }

    def effective_mode(self):
        env_info = self.apply_env_override_view()
        if env_info['velocityEnvOnly']:
            return 'velocity_only'
        mode = self.settings.get('mode') or 'auto'
        if mode == 'auto' and env_info['velocityEnvOff']:
            return 'garlic_only'
        return mode

    def provider_order(self, operation=None):
        """Return ordered candidate providers for the current mode, operation, and Astra XO role split."""
        mode = self.effective_mode()
        if mode == 'garlic_only':
            return ['garlic']
        if mode == 'velocity_only':
            return ['velocity']
        op = str(operation or '').strip().lower()
        if op == 'pairing_keys':
            if self.settings.get('velocityTransferKeys', True) and not self.apply_env_override_view()['velocityEnvOff']:
                return ['velocity', 'garlic']
            return ['garlic']
        if op in ('decrypt', 'encrypt', 'resign'):
            if not self.settings.get('velocityCryptEnabled', True) or self.apply_env_override_view()['velocityEnvOff']:
                return ['garlic']
        primary = self.settings.get('primary') or 'garlic'
        secondary = 'velocity' if primary == 'garlic' else 'garlic'
        return [primary, secondary]

    def allows_velocity_keys(self):
        """Whether Velocity may derive PS5 Data Transfer keys (pairing, download/refresh, upload).
        Handshake metadata, IP, and host ID only — never save files."""
        mode = self.effective_mode()
        if mode == 'garlic_only':
            return False
        if mode == 'velocity_only':
            return self.is_eligible('velocity')
        if self.apply_env_override_view()['velocityEnvOff']:
            return False
        if not self.settings.get('velocityTransferKeys', True):
            return False
        return self.is_eligible('velocity')

    def allows_velocity_crypt(self, priority=None):
        """Gate for engine/app.py CryptChain / FailoverGarlic save encryption/decryption.
        Automatic Mode allows Velocity after GarlicSaves fails, except for a confirmed Priority account. An unknown
        Priority state is allowed through, matching Save Garage 1.67.0's closed-queue fallback."""
        mode = self.effective_mode()
        if mode == 'garlic_only':
            return False
        if mode == 'velocity_only':
            return True
        if self.apply_env_override_view()['velocityEnvOff']:
            return False
        if not self.settings.get('velocityCryptEnabled', True):
            return False
        if self.settings.get('respectPriorityGuard', True):
            prio = priority
            if prio is None and self._priority_fn is not None:
                try:
                    prio = self._priority_fn()
                except Exception:
                    return False
            if prio is True:
                return False
        return self.is_eligible('velocity')

    # ------------------------------------------------------------------ Health & cooldowns
    def _effective_status_locked(self, name, now=None):
        now = self._clock() if now is None else float(now)
        st = self.providers[name]
        rate_left = max(0.0, float(st.get('rateLimitedUntil') or 0.0) - now)
        cool_left = max(0.0, float(st.get('cooldownUntil') or 0.0) - now)
        mode = self.effective_mode()
        disabled = (mode == 'garlic_only' and name == 'velocity') or (mode == 'velocity_only' and name == 'garlic')
        if rate_left > 0:
            conn = 'rate_limited'
        elif cool_left > 0:
            conn = 'cooldown'
        else:
            conn = st.get('connectionStatus') or 'unknown'
        return {
            **st,
            'connectionStatus': conn,
            'disabledByMode': disabled,
            'rateLimitRemainingSeconds': round(rate_left, 1) if rate_left > 0 else 0.0,
            'cooldownRemainingSeconds': round(cool_left, 1) if cool_left > 0 else 0.0,
            'eligible': (
                not disabled
                and rate_left <= 0
                and cool_left <= 0
                and conn not in ('unavailable', 'unconfigured', 'rate_limited', 'cooldown', 'busy', 'queue_closed')
            ),
        }

    def is_eligible(self, provider, now=None):
        with self._lock:
            if provider not in PROVIDERS:
                return False
            return bool(self._effective_status_locked(provider, now=now)['eligible'])

    def record_latency(self, provider, latency_ms):
        if latency_ms is None or latency_ms < 0:
            return
        with self._lock:
            st = self.providers.get(provider)
            if not st:
                return
            val = round(float(latency_ms), 2)
            samples = int(st.get('latencySamples') or 0)
            prev_avg = st.get('avgLatencyMs')
            if prev_avg is None or samples <= 0:
                st['avgLatencyMs'] = val
            else:
                alpha = 0.25
                st['avgLatencyMs'] = round(prev_avg * (1.0 - alpha) + val * alpha, 2)
            st['lastLatencyMs'] = val
            st['latencySamples'] = samples + 1

    def record_success(self, provider, operation=None, latency_ms=None, detail=None):
        with self._lock:
            st = self.providers.get(provider)
            if not st:
                return
            now = self._clock()
            was_down = (
                st.get('connectionStatus') in ('unavailable', 'degraded', 'busy', 'queue_closed', 'rate_limited', 'cooldown')
                or float(st.get('cooldownUntil') or 0.0) > now
                or float(st.get('rateLimitedUntil') or 0.0) > now
            )
            st['successCount'] = int(st.get('successCount') or 0) + 1
            st['consecutiveFailures'] = 0
            st['cooldownUntil'] = 0.0
            if float(st.get('rateLimitedUntil') or 0.0) <= now:
                st['rateLimitedUntil'] = 0.0
                st['retryAfterSeconds'] = None
            st['connectionStatus'] = 'available'
            st['available'] = True
            st['lastSuccessAt'] = _now_iso(now)
            st['lastCheckedAt'] = _now_iso(now)
            st['lastError'] = None
            st['lastErrorCategory'] = None
            if detail:
                st['detail'] = _clean(detail, 240)
            self._active_provider = provider
            if latency_ms is not None:
                self.record_latency(provider, latency_ms)
            if was_down:
                msg = f'{PROVIDER_LABELS[provider]} recovered and is available again.'
                if self.effective_mode() == 'auto' and self.settings.get('primary') == provider:
                    msg += ' Automatic Mode will prefer it for new jobs.'
                self._log_locked('info', 'provider_recovered', msg, provider=provider, operation=operation)
            self._save_state_locked()

    def record_failure(self, provider, operation=None, error=None, *, code=None, status=None,
                       latency_ms=None, category=None, retry_after=None, record_metric=True):
        with self._lock:
            st = self.providers.get(provider)
            if not st:
                return 'permanent', False, None
            now = self._clock()
            cls_cat, cls_failover, cls_retry = classify_error(error, code=code, status=status)
            cat = category or cls_cat
            failover_ok = cls_failover if category is None else cat in (
                'rate_limited', 'busy', 'unavailable', 'timeout', 'network', 'server_error'
            )
            wait = parse_retry_after(retry_after) if retry_after is not None else cls_retry
            detail = _redact(getattr(error, 'detail', None) or error or code or cat)
            if record_metric and cat != 'cancelled':
                st['failureCount'] = int(st.get('failureCount') or 0) + 1
            st['lastFailureAt'] = _now_iso(now)
            st['lastCheckedAt'] = _now_iso(now)
            st['lastError'] = detail
            st['lastErrorCategory'] = cat
            if latency_ms is not None:
                self.record_latency(provider, latency_ms)

            if cat == 'rate_limited':
                delay = wait if wait is not None else DEFAULT_RATE_LIMIT_SECONDS
                st['rateLimitedUntil'] = max(float(st.get('rateLimitedUntil') or 0.0), now + delay)
                st['retryAfterSeconds'] = round(delay, 1)
                st['connectionStatus'] = 'rate_limited'
                st['available'] = False
                st['consecutiveFailures'] = int(st.get('consecutiveFailures') or 0) + 1
            elif cat == 'busy':
                delay = wait if wait is not None else COOLDOWN_BASE_SECONDS
                st['cooldownUntil'] = max(float(st.get('cooldownUntil') or 0.0), now + delay)
                st['connectionStatus'] = 'busy'
                st['available'] = False
                st['consecutiveFailures'] = int(st.get('consecutiveFailures') or 0) + 1
            elif cat in ('unavailable', 'timeout', 'network', 'server_error'):
                consec = int(st.get('consecutiveFailures') or 0) + 1
                st['consecutiveFailures'] = consec
                exp_delay = min(COOLDOWN_MAX_SECONDS, COOLDOWN_BASE_SECONDS * (2 ** min(consec - 1, 5)))
                if self._jitter:
                    # deterministic light spread based on timestamp fraction
                    exp_delay = exp_delay * (0.9 + 0.2 * ((now * 1000.0) % 1.0))
                delay = wait if wait is not None else exp_delay
                st['cooldownUntil'] = max(float(st.get('cooldownUntil') or 0.0), now + delay)
                st['connectionStatus'] = 'unavailable'
                st['available'] = False
            elif cat == 'invalid_credentials':
                st['connectionStatus'] = 'auth_error'
                st['available'] = False
            elif cat == 'cancelled':
                pass

            if cat != 'cancelled':
                self.recent_failures.insert(0, {
                    'at': _now_iso(now),
                    'provider': provider,
                    'operation': operation or 'unknown',
                    'category': cat,
                    'failoverEligible': failover_ok,
                    'retryAfter': round(wait, 1) if wait is not None else None,
                    'detail': detail,
                })
                self.recent_failures = self.recent_failures[:MAX_FAILURES]
                self._log_locked(
                    'warn' if failover_ok else 'error',
                    'provider_failure',
                    f'{PROVIDER_LABELS[provider]} {operation or "operation"} failed ({cat}): {detail}',
                    provider=provider,
                    operation=operation,
                    category=cat,
                )
            self._save_state_locked()
            return cat, failover_ok, wait

    def record_failover(self, operation, from_provider, to_provider, reason, phase='pre_accept'):
        """Record an automatic failover event (never records secrets or save data)."""
        with self._lock:
            now = self._clock()
            entry = {
                'at': _now_iso(now),
                'operation': str(operation or 'unknown'),
                'fromProvider': from_provider,
                'toProvider': to_provider,
                'reason': _redact(reason),
                'phase': phase,
            }
            self.failover_history.insert(0, entry)
            self.failover_history = self.failover_history[:MAX_FAILOVER_HISTORY]
            if to_provider in PROVIDERS:
                self._active_provider = to_provider
            self._log_locked(
                'info',
                'failover',
                f"Failed over {operation} from {PROVIDER_LABELS.get(from_provider, from_provider)} "
                f"to {PROVIDER_LABELS.get(to_provider, to_provider)}: {_redact(reason)}",
                operation=operation,
                fromProvider=from_provider,
                toProvider=to_provider,
                phase=phase,
            )
            self._save_state_locked()
            return entry

    def clear_cooldowns(self, provider=None):
        with self._lock:
            targets = [provider] if provider in PROVIDERS else list(PROVIDERS)
            for name in targets:
                st = self.providers[name]
                st['cooldownUntil'] = 0.0
                st['rateLimitedUntil'] = 0.0
                st['retryAfterSeconds'] = None
                st['consecutiveFailures'] = 0
                if st.get('connectionStatus') in ('cooldown', 'rate_limited', 'busy', 'queue_closed', 'unavailable'):
                    st['connectionStatus'] = 'unknown'
                    st['available'] = None
                    st['lastError'] = None
                    st['lastErrorCategory'] = None
            self._log_locked('info', 'cooldowns_cleared', f"Cleared cooldowns for {', '.join(targets)}.")
            self._save_state_locked()
        if self._on_clear_cooldowns is not None:
            try:
                self._on_clear_cooldowns(provider if provider in PROVIDERS else None)
            except Exception:
                pass
        return self.snapshot()

    def reset_metrics(self):
        with self._lock:
            for name in PROVIDERS:
                st = self.providers[name]
                st['successCount'] = 0
                st['failureCount'] = 0
                st['latencySamples'] = 0
                st['avgLatencyMs'] = None
                st['lastLatencyMs'] = None
            self.recent_failures = []
            self.failover_history = []
            self._log_locked('info', 'metrics_reset', 'Reset provider counters and failure/failover history.')
            self._save_state_locked()
        return self.snapshot()

    # ------------------------------------------------------------------ Probing
    def probe_provider(self, provider):
        if provider not in PROVIDERS:
            raise ProviderError('invalid_provider', f'Unknown provider {provider!r}.', 400, 'bad_request')
        probe_fn = self._garlic_probe if provider == 'garlic' else self._velocity_probe
        now = self._clock()
        if probe_fn is None:
            with self._lock:
                self.providers[provider]['lastCheckedAt'] = _now_iso(now)
                self._save_state_locked()
                return self._effective_status_locked(provider, now=now)
        started = time.monotonic()
        try:
            result = probe_fn() or {}
        except Exception as exc:
            elapsed_ms = (time.monotonic() - started) * 1000.0
            self.record_failure(provider, 'health_probe', exc, latency_ms=elapsed_ms, record_metric=False)
            with self._lock:
                return self._effective_status_locked(provider)
        elapsed_ms = (time.monotonic() - started) * 1000.0
        with self._lock:
            st = self.providers[provider]
            now = self._clock()
            st['lastCheckedAt'] = _now_iso(now)
            latency = result.get('latencyMs')
            self.record_latency(provider, latency if latency is not None else elapsed_ms)
            if 'configured' in result:
                st['configured'] = bool(result['configured'])
            if 'queueDepth' in result:
                st['queueDepth'] = result['queueDepth']
            if 'queueClosed' in result:
                st['queueClosed'] = result['queueClosed']
            if 'workersOnline' in result:
                st['workersOnline'] = result['workersOnline']
            if 'detail' in result and result['detail'] is not None:
                st['detail'] = _clean(result['detail'], 260)
            reported = str(result.get('connectionStatus') or '').strip().lower()
            available = result.get('available')
            if result.get('retryAfter') is not None:
                ra = parse_retry_after(result.get('retryAfter'), now=now)
                if ra:
                    st['rateLimitedUntil'] = max(float(st.get('rateLimitedUntil') or 0.0), now + ra)
                    st['retryAfterSeconds'] = round(ra, 1)
                    reported = 'rate_limited'
                    available = False
            if available is True and float(st.get('rateLimitedUntil') or 0.0) <= now:
                was_down = st.get('connectionStatus') in ('unavailable', 'busy', 'queue_closed', 'cooldown', 'rate_limited')
                st['connectionStatus'] = reported or 'available'
                st['available'] = True
                st['cooldownUntil'] = 0.0
                st['rateLimitedUntil'] = 0.0
                st['retryAfterSeconds'] = None
                st['consecutiveFailures'] = 0
                st['lastError'] = None
                st['lastErrorCategory'] = None
                if was_down:
                    self._log_locked(
                        'info',
                        'provider_recovered',
                        f'{PROVIDER_LABELS[provider]} probe succeeded; provider is eligible again.',
                        provider=provider,
                    )
            else:
                st['available'] = bool(available) if available is not None else False
                st['connectionStatus'] = reported or ('available' if st['available'] else 'unavailable')
                if result.get('error'):
                    st['lastError'] = _redact(result['error'])
            self._save_state_locked()
            return self._effective_status_locked(provider, now=now)

    def probe_all(self):
        results = {}
        for name in PROVIDERS:
            results[name] = self.probe_provider(name)
        return results

    # ------------------------------------------------------------------ Selection
    def select_provider(self, operation, save_meta=None, *, exclude=(), now=None):
        """Select the best compatible eligible provider for ``operation``.

        Returns ``(provider_or_none, explanation, rejected_reasons)``.
        """
        with self._lock:
            now = self._clock() if now is None else float(now)
            mode = self.effective_mode()
            order = self.provider_order(operation)
            reasons = []
            any_compatible = False
            for name in order:
                if name in exclude:
                    reasons.append({'provider': name, 'reason': 'already_attempted'})
                    continue
                ok, compat_reason = check_compatibility(name, operation, save_meta)
                if not ok:
                    reasons.append({'provider': name, 'reason': compat_reason, 'code': 'incompatible'})
                    continue
                any_compatible = True
                eff = self._effective_status_locked(name, now=now)
                if not eff['eligible']:
                    why = eff['connectionStatus']
                    if eff['rateLimitRemainingSeconds'] > 0:
                        why = f"rate_limited (retry in {int(eff['rateLimitRemainingSeconds'])}s)"
                    elif eff['cooldownRemainingSeconds'] > 0:
                        why = f"cooldown ({int(eff['cooldownRemainingSeconds'])}s left)"
                    reasons.append({'provider': name, 'reason': why, 'code': eff['connectionStatus']})
                    continue
                return name, f'Selected {PROVIDER_LABELS[name]} ({MODE_LABELS[mode]}).', reasons
            if not any_compatible:
                msg = '; '.join(r['reason'] for r in reasons) or f'No provider in {MODE_LABELS[mode]} supports {operation}.'
                return None, msg, reasons
            msg = f'No compatible provider is currently available in {MODE_LABELS[mode]}: ' + '; '.join(
                f"{PROVIDER_LABELS.get(r['provider'], r['provider'])}={r['reason']}" for r in reasons
            )
            return None, msg, reasons

    # ------------------------------------------------------------------ Jobs & Execution
    def submit_job(self, payload, *, async_run=True):
        """Submit a dual-provider operation with duplicate prevention, failover, and local queueing."""
        if not isinstance(payload, dict):
            raise ProviderError('bad_request', 'Job payload must be a JSON object.', 400, 'bad_request')
        operation = str(payload.get('operation') or '').strip().lower()
        if operation not in CAPABILITIES:
            raise ProviderError(
                'unsupported',
                f'Unsupported operation {operation!r}.',
                400,
                'unsupported',
            )
        save_meta = payload.get('saveMeta') if isinstance(payload.get('saveMeta'), dict) else None
        input_sha = payload.get('inputSha256') or (save_meta or {}).get('sha256') or (save_meta or {}).get('treeSha256')
        account_id = payload.get('accountId')
        target_id = payload.get('targetId') or payload.get('saveId') or ''
        idem = _clean(payload.get('idempotencyKey') or '', 96) or _compute_idempotency_key(
            operation, input_sha, account_id, target_id
        )
        queue_if_unavail = payload.get('queueWhenUnavailable')
        if queue_if_unavail is None:
            queue_if_unavail = self.settings.get('queueWhenUnavailable', True)

        with self._lock:
            # Duplicate-job prevention: return existing active job instead of creating a duplicate.
            for existing in self.jobs:
                if existing.get('idempotencyKey') == idem and existing.get('state') in ACTIVE_JOB_STATES:
                    out = dict(existing)
                    out['duplicatePrevented'] = True
                    return out

            mode = self.effective_mode()
            primary = self.settings.get('primary') or 'garlic'
            chosen, reason, rejected = self.select_provider(operation, save_meta)

            # Distinguish unsupported/incompatible from temporarily unavailable.
            if chosen is None and rejected and all(r.get('code') == 'incompatible' for r in rejected):
                raise ProviderError('unsupported', reason, 400, 'unsupported')

            now = self._clock()
            job_id = f'sbj-{int(now * 1000)}-{uuid.uuid4().hex[:8]}'
            job = {
                'id': job_id,
                'idempotencyKey': idem,
                'operation': operation,
                'targetId': _clean(target_id, 120) or None,
                'accountId': _clean(account_id, 32) or None,
                'inputSha256': _clean(input_sha, 64) or None,
                'saveMeta': dict(save_meta) if save_meta else None,
                'requestedMode': mode,
                'preferredPrimary': primary,
                'provider': chosen,
                'providerLocked': False,
                'state': 'requested' if chosen else 'queued_local',
                'hardwareVerified': False,
                'remoteJobId': None,
                'progress': 0 if chosen else None,
                'stage': 'requested' if chosen else 'queued_local',
                'statusNote': reason,
                'queueReason': None if chosen else reason,
                'nextRetryAt': None if chosen else self._earliest_retry_iso_locked(operation, save_meta, now),
                'attempts': [],
                'resultMeta': None,
                'error': None,
                'errorCategory': None,
                'retryAfter': None,
                'recoveryPending': False,
                'cancelRequested': False,
                'createdAt': _now_iso(now),
                'updatedAt': _now_iso(now),
                'acceptedAt': None,
                'completedAt': None,
                'latencyMs': None,
            }
            if chosen is None and not queue_if_unavail:
                job['state'] = 'failed'
                job['stage'] = 'unavailable'
                job['error'] = reason
                job['errorCategory'] = 'unavailable'
                job['completedAt'] = _now_iso(now)
                self.jobs.insert(0, job)
                self.jobs = self.jobs[:MAX_JOBS]
                self._log_locked('warn', 'job_unavailable', f'{operation} rejected (no provider available): {reason}', jobId=job_id)
                self._save_state_locked()
                raise ProviderError('unavailable', reason, 503, 'unavailable')

            self.jobs.insert(0, job)
            self.jobs = self.jobs[:MAX_JOBS]
            stop_event = threading.Event()
            self._stops[job_id] = stop_event
            if chosen is None:
                self._log_locked(
                    'warn',
                    'job_queued_local',
                    f'Queued {operation} locally because no compatible provider is currently available.',
                    jobId=job_id,
                    reason=reason,
                )
                self._save_state_locked()
                return dict(job)
            self._log_locked(
                'info',
                'job_requested',
                f'Requested {operation} via {PROVIDER_LABELS[chosen]} ({MODE_LABELS[mode]}).',
                jobId=job_id,
                provider=chosen,
            )
            self._save_state_locked()

        if self._executor_fn is None:
            return self.get_job(job_id)

        if async_run:
            if not self._closed:
                self._executor.submit(self._execute_job, job_id, dict(payload))
            return self.get_job(job_id)
        self._execute_job(job_id, dict(payload))
        return self.get_job(job_id)

    def _earliest_retry_iso_locked(self, operation, save_meta, now):
        soonest = None
        for name in self.provider_order(operation):
            ok, _ = check_compatibility(name, operation, save_meta)
            if not ok:
                continue
            st = self.providers[name]
            cand = max(float(st.get('rateLimitedUntil') or 0.0), float(st.get('cooldownUntil') or 0.0))
            if cand > now and (soonest is None or cand < soonest):
                soonest = cand
        return _now_iso(soonest) if soonest else None

    def mark_accepted(self, job_id, provider, remote_job_id=None, stage='accepted'):
        """Lock a job to ``provider`` once accepted. Never switch providers after this call."""
        with self._lock:
            job = self._find_job_locked(job_id)
            if job is None:
                return None
            if job.get('providerLocked') and job.get('provider') != provider:
                raise ProviderError(
                    'provider_locked',
                    f"Job {job_id} is already accepted by {job.get('provider')}; refusing switch to {provider}.",
                    409,
                    'permanent',
                )
            now = self._clock()
            job['provider'] = provider
            job['providerLocked'] = True
            job['remoteJobId'] = _clean(remote_job_id, 128) or job.get('remoteJobId')
            job['state'] = 'accepted'
            job['stage'] = stage
            job['acceptedAt'] = job.get('acceptedAt') or _now_iso(now)
            job['updatedAt'] = _now_iso(now)
            job['statusNote'] = f'Accepted by {PROVIDER_LABELS[provider]}. Provider is locked for this job.'
            self._active_provider = provider
            self.providers[provider]['activeJobs'] = int(self.providers[provider].get('activeJobs') or 0) + 1
            self._log_locked(
                'info',
                'job_accepted',
                f"Job {job_id} accepted by {PROVIDER_LABELS[provider]}"
                + (f' (remote {remote_job_id})' if remote_job_id else ''),
                jobId=job_id,
                provider=provider,
            )
            self._save_state_locked()
            return dict(job)

    def _decrement_active_locked(self, provider):
        if provider in self.providers:
            cur = int(self.providers[provider].get('activeJobs') or 0)
            self.providers[provider]['activeJobs'] = max(0, cur - 1)

    def _execute_job(self, job_id, payload):
        with self._lock:
            job = self._find_job_locked(job_id)
            if job is None or job.get('state') in TERMINAL_JOB_STATES:
                return
            stop_event = self._stops.setdefault(job_id, threading.Event())
            operation = job['operation']
            save_meta = job.get('saveMeta')
            if stop_event.is_set() or job.get('cancelRequested'):
                job['state'] = 'cancelled'
                job['stage'] = 'cancelled'
                job['completedAt'] = _now_iso(self._clock())
                job['updatedAt'] = _now_iso(self._clock())
                job['statusNote'] = 'Cancelled before provider execution.'
                self._save_state_locked()
                return
            attempted = []
            current_provider = job.get('provider')

        while True:
            if current_provider is None:
                with self._lock:
                    next_p, reason, rejected = self.select_provider(operation, save_meta, exclude=attempted)
                    job = self._find_job_locked(job_id)
                    if job is None:
                        return
                    if next_p is None:
                        queue_ok = payload.get('queueWhenUnavailable', self.settings.get('queueWhenUnavailable', True))
                        if queue_ok and attempted and not all(r.get('code') == 'incompatible' for r in rejected):
                            now = self._clock()
                            attempt_summary = '; '.join(
                                f"{PROVIDER_LABELS.get(a.get('provider'), a.get('provider'))}={a.get('errorCategory') or a.get('outcome')}: {a.get('error') or ''}"
                                for a in job.get('attempts', [])
                                if a.get('outcome') == 'failed'
                            )
                            queue_reason = (
                                f'All compatible providers are unavailable ({attempt_summary}).'
                                if attempt_summary else reason
                            )
                            job['state'] = 'queued_local'
                            job['provider'] = None
                            job['stage'] = 'queued_local'
                            job['queueReason'] = _redact(queue_reason)
                            job['nextRetryAt'] = self._earliest_retry_iso_locked(operation, save_meta, now)
                            job['statusNote'] = 'All compatible providers unavailable; queued locally.'
                            job['updatedAt'] = _now_iso(now)
                            self._save_state_locked()
                        else:
                            now = self._clock()
                            job['state'] = 'failed'
                            job['stage'] = 'failed'
                            job['error'] = job.get('error') or reason
                            job['completedAt'] = _now_iso(now)
                            job['updatedAt'] = _now_iso(now)
                            self._save_state_locked()
                        return
                    if attempted:
                        self.record_failover(
                            operation,
                            attempted[-1],
                            next_p,
                            job.get('error') or f'{PROVIDER_LABELS[attempted[-1]]} unavailable',
                            phase='pre_accept',
                        )
                    current_provider = next_p
                    job['provider'] = current_provider
                    job['state'] = 'requested'
                    job['stage'] = 'requested'
                    job['updatedAt'] = _now_iso(self._clock())
                    self._save_state_locked()

            attempted.append(current_provider)
            started = time.monotonic()
            accepted_for_attempt = False

            def on_accepted(remote_job_id=None, _prov=current_provider):
                nonlocal accepted_for_attempt
                if accepted_for_attempt:
                    return
                accepted_for_attempt = True
                self.mark_accepted(job_id, _prov, remote_job_id=remote_job_id)

            def on_progress(progress=None, stage=None, note=None):
                with self._lock:
                    rec = self._find_job_locked(job_id)
                    if rec is None or rec.get('state') in TERMINAL_JOB_STATES:
                        return
                    if progress is not None:
                        rec['progress'] = max(0, min(100, int(progress)))
                    if stage:
                        rec['stage'] = _clean(stage, 60)
                    if rec.get('providerLocked') and rec.get('state') == 'accepted':
                        rec['state'] = 'running'
                    if note:
                        rec['statusNote'] = _clean(note, 260)
                    rec['updatedAt'] = _now_iso(self._clock())
                    self._save_state_locked()

            try:
                result = self._executor_fn(
                    current_provider,
                    operation,
                    payload,
                    stop=stop_event,
                    on_accepted=on_accepted,
                    on_progress=on_progress,
                )
            except Exception as exc:
                elapsed_ms = (time.monotonic() - started) * 1000.0
                cat, failover_ok, wait = self.record_failure(
                    current_provider, operation, exc, latency_ms=elapsed_ms
                )
                with self._lock:
                    job = self._find_job_locked(job_id)
                    if job is None:
                        return
                    if accepted_for_attempt:
                        self._decrement_active_locked(current_provider)
                    job['attempts'].append({
                        'provider': current_provider,
                        'at': _now_iso(self._clock()),
                        'phase': 'post_accept' if accepted_for_attempt else 'pre_accept',
                        'outcome': 'cancelled' if cat == 'cancelled' else 'failed',
                        'errorCategory': cat,
                        'error': _redact(exc),
                        'latencyMs': round(elapsed_ms, 2),
                    })
                    job['error'] = _redact(exc)
                    job['errorCategory'] = cat
                    job['retryAfter'] = round(wait, 1) if wait is not None else None
                    job['updatedAt'] = _now_iso(self._clock())

                    # STRICT INVARIANT:
                    # Never switch providers if cancelled, if job was already accepted/locked,
                    # if error is permanent/auth/unsupported/bad_request/integrity_mismatch,
                    # or if mode forbids failover.
                    can_switch = (
                        not accepted_for_attempt
                        and not job.get('providerLocked')
                        and not stop_event.is_set()
                        and not job.get('cancelRequested')
                        and failover_ok
                        and self.effective_mode() == 'auto'
                    )
                    if not can_switch:
                        if cat == 'cancelled' or job.get('cancelRequested') or stop_event.is_set():
                            job['state'] = 'cancelled'
                            job['stage'] = 'cancelled'
                            job['statusNote'] = 'Job cancelled.'
                        else:
                            job['state'] = 'failed'
                            job['stage'] = 'failed'
                            if accepted_for_attempt or job.get('providerLocked'):
                                job['statusNote'] = (
                                    f'Failed after {PROVIDER_LABELS[current_provider]} accepted the job; '
                                    'not switched midway to prevent duplicate processing.'
                                )
                            elif not failover_ok:
                                job['statusNote'] = f'Permanent/{cat} failure; not retried on another provider.'
                        job['completedAt'] = _now_iso(self._clock())
                        job['latencyMs'] = round(elapsed_ms, 2)
                        self._save_state_locked()
                        return
                    self._save_state_locked()
                current_provider = None
                continue

            # Provider returned a result. Verify integrity when requested.
            elapsed_ms = (time.monotonic() - started) * 1000.0
            result_dict = result if isinstance(result, dict) else {'value': result}
            if result_dict.get('outputPath') or result_dict.get('outputBytes') is not None:
                check = verify_output_integrity(
                    result_dict.get('outputPath') if result_dict.get('outputPath') else result_dict.get('outputBytes'),
                    expected_sha256=result_dict.get('expectedSha256'),
                    kind=result_dict.get('outputKind') or 'any',
                )
                if not check['ok']:
                    self.record_failure(
                        current_provider, operation, check['error'],
                        code='integrity_mismatch', latency_ms=elapsed_ms
                    )
                    with self._lock:
                        job = self._find_job_locked(job_id)
                        if job is None:
                            return
                        if accepted_for_attempt:
                            self._decrement_active_locked(current_provider)
                        job['state'] = 'failed'
                        job['stage'] = 'integrity_failed'
                        job['error'] = check['error']
                        job['errorCategory'] = 'integrity_mismatch'
                        job['statusNote'] = 'Output failed integrity verification; not retried elsewhere.'
                        job['completedAt'] = _now_iso(self._clock())
                        job['updatedAt'] = _now_iso(self._clock())
                        self._save_state_locked()
                    return
                result_dict['outputSha256'] = check['sha256']
                result_dict['outputSize'] = check['size']

            self.record_success(current_provider, operation, latency_ms=elapsed_ms)
            with self._lock:
                job = self._find_job_locked(job_id)
                if job is None:
                    return
                if accepted_for_attempt:
                    self._decrement_active_locked(current_provider)
                if not job.get('providerLocked'):
                    job['provider'] = current_provider
                    job['providerLocked'] = True
                    job['acceptedAt'] = job.get('acceptedAt') or _now_iso(self._clock())
                job['remoteJobId'] = result_dict.get('remoteJobId') or job.get('remoteJobId')
                # Honor hardwareVerified ONLY when explicitly confirmed True by caller/hardware.
                job['hardwareVerified'] = result_dict.get('hardwareVerified') is True
                job['state'] = 'completed'
                job['stage'] = 'completed'
                job['progress'] = 100
                job['error'] = None
                job['errorCategory'] = None
                job['recoveryPending'] = False
                job['latencyMs'] = round(elapsed_ms, 2)
                job['completedAt'] = _now_iso(self._clock())
                job['updatedAt'] = _now_iso(self._clock())
                job['statusNote'] = (
                    f'Completed via {PROVIDER_LABELS[current_provider]}'
                    + (' (hardware-verified).' if job['hardwareVerified'] else ' (not hardware-verified).')
                )
                job['resultMeta'] = {
                    'originProvider': current_provider,
                    'outputSha256': result_dict.get('outputSha256'),
                    'outputSize': result_dict.get('outputSize'),
                    'sidecars': list(result_dict.get('sidecars') or []),
                    'hardwareVerified': job['hardwareVerified'],
                    'remoteJobId': job['remoteJobId'],
                }
                job['attempts'].append({
                    'provider': current_provider,
                    'at': _now_iso(self._clock()),
                    'phase': 'completed',
                    'outcome': 'completed',
                    'latencyMs': round(elapsed_ms, 2),
                })
                self._save_state_locked()
            return

    def process_local_queue(self, *, async_run=False):
        """Dispatch locally queued jobs if a compatible provider is now eligible."""
        dispatched = []
        with self._lock:
            queued = [dict(j) for j in reversed(self.jobs) if j.get('state') == 'queued_local']
        for item in queued:
            job_id = item['id']
            chosen, reason, _ = self.select_provider(item['operation'], item.get('saveMeta'))
            if chosen is None:
                continue
            with self._lock:
                job = self._find_job_locked(job_id)
                if job is None or job.get('state') != 'queued_local' or job.get('cancelRequested'):
                    continue
                job['provider'] = chosen
                job['state'] = 'requested'
                job['stage'] = 'requested'
                job['queueReason'] = None
                job['statusNote'] = f'Dequeued for {PROVIDER_LABELS[chosen]}: {reason}'
                job['updatedAt'] = _now_iso(self._clock())
                self._stops.setdefault(job_id, threading.Event())
                self._log_locked('info', 'job_dequeued', f'Dequeued {job["operation"]} to {PROVIDER_LABELS[chosen]}.', jobId=job_id)
                self._save_state_locked()
                payload = {
                    'operation': job['operation'],
                    'targetId': job.get('targetId'),
                    'accountId': job.get('accountId'),
                    'inputSha256': job.get('inputSha256'),
                    'saveMeta': job.get('saveMeta'),
                    'idempotencyKey': job.get('idempotencyKey'),
                }
            dispatched.append(job_id)
            if self._executor_fn is not None:
                if async_run and not self._closed:
                    self._executor.submit(self._execute_job, job_id, payload)
                else:
                    self._execute_job(job_id, payload)
        return dispatched

    def cancel_job(self, job_id):
        """Cooperatively cancel a queued or active job; never overwrites a completed/failed state."""
        remote_info = None
        with self._lock:
            job = self._find_job_locked(job_id)
            if job is None:
                raise ProviderError('not_found', f'Job {job_id!r} was not found.', 404, 'bad_request')
            if job.get('state') in TERMINAL_JOB_STATES:
                return dict(job)
            job['cancelRequested'] = True
            stop_ev = self._stops.setdefault(job_id, threading.Event())
            stop_ev.set()
            now = self._clock()
            if job.get('state') in ('queued_local', 'requested') and not job.get('providerLocked'):
                job['state'] = 'cancelled'
                job['stage'] = 'cancelled'
                job['completedAt'] = _now_iso(now)
                job['statusNote'] = 'Cancelled before provider acceptance.'
            else:
                job['statusNote'] = 'Cancellation requested; signaling provider.'
                remote_info = (job.get('provider'), job.get('remoteJobId'))
            job['updatedAt'] = _now_iso(now)
            self._log_locked('info', 'job_cancel_requested', f'Cancellation requested for job {job_id}.', jobId=job_id)
            self._save_state_locked()
            snapshot = dict(job)

        if remote_info and remote_info[0] and remote_info[1] and self._cancel_fn is not None:
            try:
                self._cancel_fn(remote_info[0], remote_info[1])
            except Exception as exc:
                with self._lock:
                    job = self._find_job_locked(job_id)
                    if job is not None and job.get('state') not in TERMINAL_JOB_STATES:
                        job['statusNote'] = f'Local cancel signalled; remote cancel reported: {_redact(exc)}'
                        job['updatedAt'] = _now_iso(self._clock())
                        self._save_state_locked()
                        snapshot = dict(job)
        return snapshot

    def reconcile_job(self, job_id):
        """Query remote status for a restart-interrupted accepted job without re-submitting it."""
        with self._lock:
            job = self._find_job_locked(job_id)
            if job is None:
                raise ProviderError('not_found', f'Job {job_id!r} was not found.', 404, 'bad_request')
            provider = job.get('provider')
            remote_id = job.get('remoteJobId')
            if not provider or not remote_id:
                return dict(job)
        if self._status_fn is None:
            return self.get_job(job_id)
        try:
            reply = self._status_fn(provider, remote_id) or {}
        except Exception as exc:
            with self._lock:
                job = self._find_job_locked(job_id)
                if job is not None:
                    job['statusNote'] = f'Could not reconcile remote job {remote_id}: {_redact(exc)}'
                    job['updatedAt'] = _now_iso(self._clock())
                    self._save_state_locked()
                return dict(job) if job else None
        with self._lock:
            job = self._find_job_locked(job_id)
            if job is None:
                return None
            remote_state = str(reply.get('state') or '').strip().lower()
            now = self._clock()
            if remote_state == 'completed':
                job['state'] = 'completed'
                job['stage'] = 'completed'
                job['progress'] = 100
                job['recoveryPending'] = False
                job['hardwareVerified'] = reply.get('hardwareVerified') is True
                job['completedAt'] = _now_iso(now)
                job['statusNote'] = f'Reconciled as completed on {PROVIDER_LABELS[provider]}.'
            elif remote_state in ('failed', 'cancelled'):
                job['state'] = remote_state
                job['stage'] = remote_state
                job['recoveryPending'] = False
                job['error'] = _redact(reply.get('error') or '') or None
                job['completedAt'] = _now_iso(now)
                job['statusNote'] = f'Reconciled as {remote_state} on {PROVIDER_LABELS[provider]}.'
            elif remote_state in ('queued', 'running', 'claimed', 'holding', 'accepted'):
                job['state'] = 'running' if remote_state in ('running', 'claimed') else 'accepted'
                job['stage'] = remote_state
                job['recoveryPending'] = False
                job['statusNote'] = f'Remote job {remote_id} is still {remote_state} on {PROVIDER_LABELS[provider]}.'
            job['updatedAt'] = _now_iso(now)
            self._save_state_locked()
            return dict(job)

    def remove_queued_job(self, job_id):
        """Remove a cancelled/terminal or queued_local job entry from the queue."""
        with self._lock:
            job = self._find_job_locked(job_id)
            if job is None:
                raise ProviderError('not_found', f'Job {job_id!r} was not found.', 404, 'bad_request')
            if job.get('state') in LOCKED_JOB_STATES:
                raise ProviderError(
                    'job_locked',
                    'Cannot delete an accepted or running job; cancel or reconcile it first.',
                    409,
                    'permanent',
                )
            self.jobs = [j for j in self.jobs if j.get('id') != job_id]
            self._stops.pop(job_id, None)
            self._save_state_locked()
            return {'ok': True, 'removed': job_id}

    def _find_job_locked(self, job_id):
        for job in self.jobs:
            if job.get('id') == job_id:
                return job
        return None

    def get_job(self, job_id):
        with self._lock:
            job = self._find_job_locked(job_id)
            return dict(job) if job else None

    def list_jobs(self):
        with self._lock:
            return [dict(j) for j in self.jobs]

    # ------------------------------------------------------------------ Dashboard snapshot
    def snapshot(self):
        with self._lock:
            now = self._clock()
            eff_mode = self.effective_mode()
            providers_out = {name: self._effective_status_locked(name, now=now) for name in PROVIDERS}
            order = self.provider_order()
            active = self._active_provider
            if eff_mode == 'garlic_only':
                active = 'garlic'
            elif eff_mode == 'velocity_only':
                active = 'velocity'
            elif active not in order or not providers_out.get(active, {}).get('eligible'):
                active = next((n for n in order if providers_out[n]['eligible']), order[0])
            local_queue = [dict(j) for j in self.jobs if j.get('state') == 'queued_local']
            recovery_pending = [dict(j) for j in self.jobs if j.get('recoveryPending')]
            return {
                'ok': True,
                'settings': dict(self.settings),
                'effectiveMode': eff_mode,
                'modeLabel': MODE_LABELS[eff_mode],
                'preferredProvider': self.settings.get('primary'),
                'activeProvider': active,
                'activeProviderLabel': PROVIDER_LABELS.get(active, active),
                'providerOrder': order,
                'envOverrides': self.apply_env_override_view(),
                'providers': providers_out,
                'capabilities': capability_matrix(),
                'jobs': [dict(j) for j in self.jobs[:40]],
                'localQueueCount': len(local_queue),
                'recoveryPendingCount': len(recovery_pending),
                'recentFailures': list(self.recent_failures[:30]),
                'failoverHistory': list(self.failover_history[:30]),
                'activityLog': list(self.activity_log[:40]),
                'counts': {
                    'garlicSuccess': int(self.providers['garlic'].get('successCount') or 0),
                    'velocitySuccess': int(self.providers['velocity'].get('successCount') or 0),
                    'garlicFailures': int(self.providers['garlic'].get('failureCount') or 0),
                    'velocityFailures': int(self.providers['velocity'].get('failureCount') or 0),
                    'failovers': len(self.failover_history),
                    'queuedLocal': len(local_queue),
                    'recoveryPending': len(recovery_pending),
                },
            }

    def close(self):
        with self._lock:
            if self._closed:
                return
            self._closed = True
            for ev in self._stops.values():
                ev.set()
        self._executor.shutdown(wait=False)


# ------------------------------------------------------------------ HTTP Dispatcher (/api/sb/providers/*)
_MANAGERS = {}
_MANAGERS_LOCK = threading.Lock()


def get_manager(ctx):
    """Return the shared ProviderManager for ``ctx`` (prefers ``ctx['providers']`` if wired by app.py)."""
    wired = ctx.get('providers') if isinstance(ctx, dict) else None
    if isinstance(wired, ProviderManager):
        return wired
    data_dir = str(Path(ctx.get('dataDir') or Path.cwd()).resolve())
    with _MANAGERS_LOCK:
        mgr = _MANAGERS.get(data_dir)
        if mgr is None or mgr._closed:
            mgr = ProviderManager(data_dir)
            _MANAGERS[data_dir] = mgr
        return mgr


def handle_request(method, subpath, query, body, ctx):
    """Handle `/api/sb/providers/*` HTTP routes via `sb_api`."""
    mgr = get_manager(ctx)
    method = method.upper()
    clean_path = str(subpath or '').strip('/')
    try:
        if method == 'GET' and clean_path in ('', 'status'):
            return mgr.snapshot()
        if method == 'GET' and clean_path == 'capabilities':
            return {'ok': True, **capability_matrix()}
        if method == 'GET' and clean_path == 'settings':
            return {'ok': True, 'settings': mgr.get_settings(), 'effectiveMode': mgr.effective_mode()}
        if method == 'POST' and clean_path == 'settings':
            if body is not None and not isinstance(body, dict):
                raise ProviderError('bad_request', 'Settings body must be a JSON object.', 400, 'bad_request')
            payload = body or {}
            settings = mgr.update_settings(
                mode=payload.get('mode'),
                primary=payload.get('primary'),
                queue_when_unavailable=payload.get('queueWhenUnavailable'),
                respect_priority_guard=payload.get('respectPriorityGuard'),
                velocity_transfer_keys=payload.get('velocityTransferKeys'),
                velocity_crypt_enabled=payload.get('velocityCryptEnabled'),
            )
            return {'ok': True, 'settings': settings, 'status': mgr.snapshot()}
        if method == 'POST' and clean_path == 'probe':
            payload = body if isinstance(body, dict) else {}
            target = payload.get('provider')
            if target:
                res = {target: mgr.probe_provider(str(target).strip().lower())}
            else:
                res = mgr.probe_all()
            return {'ok': True, 'results': res, 'status': mgr.snapshot()}
        if method == 'POST' and clean_path == 'cooldowns/clear':
            payload = body if isinstance(body, dict) else {}
            return {'ok': True, 'status': mgr.clear_cooldowns(payload.get('provider'))}
        if method == 'POST' and clean_path == 'metrics/reset':
            return {'ok': True, 'status': mgr.reset_metrics()}
        if method == 'GET' and clean_path == 'jobs':
            return {'ok': True, 'jobs': mgr.list_jobs()}
        if method == 'POST' and clean_path == 'jobs':
            job = mgr.submit_job(body or {}, async_run=True)
            return {'ok': True, 'job': job}
        if method == 'GET' and clean_path.startswith('jobs/'):
            jid = clean_path[len('jobs/'):]
            if not SAFE_ID_RE.fullmatch(jid):
                raise ProviderError('bad_request', 'Invalid job id.', 400, 'bad_request')
            job = mgr.get_job(jid)
            if job is None:
                raise ProviderError('not_found', 'Job not found.', 404, 'bad_request')
            return {'ok': True, 'job': job}
        if method == 'POST' and clean_path.startswith('jobs/') and clean_path.endswith('/cancel'):
            jid = clean_path[len('jobs/'):-len('/cancel')]
            if not SAFE_ID_RE.fullmatch(jid):
                raise ProviderError('bad_request', 'Invalid job id.', 400, 'bad_request')
            return {'ok': True, 'job': mgr.cancel_job(jid)}
        if method == 'POST' and clean_path.startswith('jobs/') and clean_path.endswith('/reconcile'):
            jid = clean_path[len('jobs/'):-len('/reconcile')]
            if not SAFE_ID_RE.fullmatch(jid):
                raise ProviderError('bad_request', 'Invalid job id.', 400, 'bad_request')
            return {'ok': True, 'job': mgr.reconcile_job(jid)}
        if method == 'DELETE' and clean_path.startswith('queue/'):
            jid = clean_path[len('queue/'):]
            if not SAFE_ID_RE.fullmatch(jid):
                raise ProviderError('bad_request', 'Invalid job id.', 400, 'bad_request')
            return mgr.remove_queued_job(jid)
        if method == 'POST' and clean_path == 'queue/process':
            dispatched = mgr.process_local_queue(async_run=True)
            return {'ok': True, 'dispatched': dispatched, 'status': mgr.snapshot()}
        if method == 'POST' and clean_path == 'compat':
            if not isinstance(body, dict):
                raise ProviderError('bad_request', 'Body must be a JSON object.', 400, 'bad_request')
            provider = str(body.get('provider') or '').strip().lower()
            operation = str(body.get('operation') or '').strip().lower()
            ok, reason = check_compatibility(provider, operation, body.get('saveMeta'))
            return {'ok': True, 'compatible': ok, 'reason': reason, 'provider': provider, 'operation': operation}
        if method == 'GET' and clean_path == 'activity':
            return {'ok': True, 'activity': mgr.snapshot()['activityLog']}
        if method == 'GET' and clean_path == 'failures':
            return {'ok': True, 'failures': mgr.snapshot()['recentFailures']}
        if method == 'GET' and clean_path == 'failovers':
            return {'ok': True, 'failovers': mgr.snapshot()['failoverHistory']}
        return (404, {'ok': False, 'error': 'not_found', 'detail': 'Unknown providers endpoint.'})
    except ProviderError as exc:
        return (exc.status, {'ok': False, 'error': exc.code, 'detail': exc.detail, 'category': exc.category})
