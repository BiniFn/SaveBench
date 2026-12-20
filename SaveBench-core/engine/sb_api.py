# SaveBench - Copyright (C) 2026 SaveBench contributors
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage) - GNU GPL v3; see LICENSE and NOTICE.
"""Unified dispatcher for SaveBench's `/api/sb/*` endpoints."""
import importlib
import ipaddress
import json
from urllib.parse import urlsplit

SAVEBENCH_VERSION = '2.0.0'
ASTRAXO_PORT_VERSION = '2.1.14'
GARLIC_TRANSFER_VERSION = '0.4.30'
MAX_TRANSFER_BODY = 64 * 1024 * 1024
MAX_JSON_BODY = 4 * 1024 * 1024
DIAGNOSTICS_FILENAME = 'savebench-diagnostics.zip'


def is_loopback_same_origin(client_ip, headers, *, require_origin=True):
    """Validate that a request comes from loopback and, when required, an exact same-Host http:// Origin."""
    try:
        if not ipaddress.ip_address(client_ip).is_loopback:
            return False
    except ValueError:
        return False
    raw_origin = headers.get('Origin') or ''
    if not raw_origin:
        return not require_origin
    origin = urlsplit(raw_origin)
    host = headers.get('Host') or ''
    return (
        origin.scheme == 'http'
        and origin.netloc.lower() == host.lower()
        and origin.path in ('', '/')
        and not origin.query
        and not origin.fragment
    )


def _content_type(headers):
    if hasattr(headers, 'get_content_type'):
        return headers.get_content_type()
    return (headers.get('Content-Type') or '').split(';', 1)[0].strip().lower()


def _read_body(handler, length, path):
    if length <= 0:
        return None
    ctype = _content_type(handler.headers)
    is_transfer_raw = path == '/api/sb/transfer/preflight' or ctype == 'application/octet-stream'
    if is_transfer_raw:
        if length > MAX_TRANSFER_BODY:
            return ('error', 400, {'ok': False, 'error': 'bad_request', 'detail': 'Body exceeds 64 MiB limit.'})
        data = handler.rfile.read(length) if hasattr(handler, 'rfile') else handler._octets(length, limit=MAX_TRANSFER_BODY)
        if len(data) != length:
            return ('error', 400, {'ok': False, 'error': 'bad_request', 'detail': 'Request body ended early.'})
        return ('raw', data)
    if length > MAX_JSON_BODY:
        return ('error', 400, {'ok': False, 'error': 'bad_request', 'detail': 'JSON body exceeds 4 MiB limit.'})
    raw = handler.rfile.read(length) if hasattr(handler, 'rfile') else handler._octets(length, limit=MAX_JSON_BODY)
    if len(raw) != length:
        return ('error', 400, {'ok': False, 'error': 'bad_request', 'detail': 'Request body ended early.'})
    if ctype in ('', 'application/json') or raw[:1] in (b'{', b'['):
        try:
            return ('json', json.loads(raw.decode('utf-8')))
        except (UnicodeDecodeError, ValueError):
            return ('error', 400, {'ok': False, 'error': 'bad_request', 'detail': 'Invalid JSON payload.'})
    return ('raw', raw)


def info_payload(ctx):
    """Return SaveBench runtime, component versions, and capability metadata."""
    core_version = ctx.get('coreVersion') or '1.66.0'
    sb_version = ctx.get('savebenchVersion') or SAVEBENCH_VERSION
    return {
        'ok': True,
        'brand': 'SaveBench',
        'coreVersion': core_version,
        'savebenchVersion': sb_version,
        'astraxoPort': ASTRAXO_PORT_VERSION,
        'garlicTransferVersion': GARLIC_TRANSFER_VERSION,
        'attribution': {
            'saveGarage': 'Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)',
            'astraXo': 'Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN',
        },
        'features': {
            'transferHub': True,
            'diagnosticsExport': True,
            'astraxoWorkbench': True,
            'bodyCodes': True,
            'garlicTransferLaunch': True,
            'dtExpectSha256Guard': True,
            'pairingDeadlineFix': True,
            'v166Features': True,
            'velocityDashboard': True,
            'dualProviders': True,
            'providersDashboard': True,
        },
    }


def _send_result(send, result, *, default_zip=False):
    if isinstance(result, bytes):
        if default_zip:
            return send(
                200,
                raw=result,
                ctype='application/zip',
                headers={
                    'Content-Disposition': f'attachment; filename="{DIAGNOSTICS_FILENAME}"',
                    'Cache-Control': 'no-store',
                },
            )
        return send(200, raw=result, ctype='application/octet-stream', headers={'Cache-Control': 'no-store'})
    if isinstance(result, tuple):
        if len(result) == 2:
            status, payload = result
            if isinstance(payload, (bytes, bytearray)):
                if default_zip:
                    return send(
                        int(status),
                        raw=bytes(payload),
                        ctype='application/zip',
                        headers={
                            'Content-Disposition': f'attachment; filename="{DIAGNOSTICS_FILENAME}"',
                            'Cache-Control': 'no-store',
                        },
                    )
                return send(int(status), raw=bytes(payload), ctype='application/octet-stream',
                            headers={'Cache-Control': 'no-store'})
            return send(int(status), payload)
        if len(result) == 3:
            status, payload, ctype_or_headers = result
            if isinstance(payload, (bytes, bytearray)):
                hdrs = {'Cache-Control': 'no-store'}
                if default_zip and ctype_or_headers == 'application/zip':
                    hdrs['Content-Disposition'] = f'attachment; filename="{DIAGNOSTICS_FILENAME}"'
                return send(int(status), raw=bytes(payload), ctype=str(ctype_or_headers), headers=hdrs)
            hdrs = dict(ctype_or_headers) if isinstance(ctype_or_headers, dict) else {}
            hdrs.setdefault('Cache-Control', 'no-store')
            return send(int(status), payload, headers=hdrs)
        if len(result) == 4:
            status, payload, ctype, headers = result
            hdrs = dict(headers) if isinstance(headers, dict) else {}
            hdrs.setdefault('Cache-Control', 'no-store')
            if isinstance(payload, (bytes, bytearray)):
                return send(int(status), raw=bytes(payload), ctype=str(ctype), headers=hdrs)
            return send(int(status), payload, ctype=str(ctype), headers=hdrs)
    if isinstance(result, dict) and result.get('__raw__') is True:
        hdrs = dict(result.get('headers') or {})
        hdrs.setdefault('Cache-Control', 'no-store')
        return send(
            int(result.get('status', 200)),
            raw=bytes(result.get('body') or b''),
            ctype=str(result.get('ctype') or 'application/octet-stream'),
            headers=hdrs,
        )
    return send(200, result)


def _dispatch_module(module_name, method, subpath, query, body, ctx, send, *, default_zip=False):
    try:
        mod = importlib.import_module(module_name)
    except ModuleNotFoundError as exc:
        if exc.name == module_name:
            return send(503, {'ok': False, 'error': 'module_unavailable', 'module': module_name,
                              'detail': f'{module_name} is not available in this build.'})
        return send(500, {'ok': False, 'error': 'module_import_error', 'module': module_name,
                          'detail': str(exc)[:300]})
    except Exception as exc:
        return send(500, {'ok': False, 'error': 'module_import_error', 'module': module_name,
                          'detail': f'{type(exc).__name__}: {str(exc)[:240]}'})
    fn = getattr(mod, 'handle_request', None)
    if not callable(fn):
        return send(501, {'ok': False, 'error': 'not_implemented', 'module': module_name})
    try:
        result = fn(method, subpath, query, body, ctx)
    except KeyError as exc:
        return send(404, {'ok': False, 'error': 'not_found', 'detail': str(exc)[:200]})
    except ValueError as exc:
        return send(400, {'ok': False, 'error': 'bad_request', 'detail': str(exc)[:300]})
    except PermissionError as exc:
        return send(403, {'ok': False, 'error': 'forbidden', 'detail': str(exc)[:200]})
    except Exception as exc:
        if type(exc).__name__ == 'Fail':
            return send(400, {'ok': False, 'error': getattr(exc, 'code', 'failed'),
                              'detail': getattr(exc, 'detail', str(exc))[:300]})
        return send(500, {'ok': False, 'error': 'internal', 'detail': f'{type(exc).__name__}: {str(exc)[:240]}'})
    return _send_result(send, result, default_zip=default_zip)


def handle_request(method, path, query, handler, ctx, content_length=0):
    """Handle GET/POST/DELETE requests under `/api/sb/*`."""
    send = handler._send
    method = method.upper()
    if method in ('POST', 'DELETE'):
        if not is_loopback_same_origin(handler.client_address[0], handler.headers, require_origin=True):
            return send(403, {'ok': False, 'error': 'forbidden'})
    else:
        if not is_loopback_same_origin(handler.client_address[0], handler.headers, require_origin=False):
            return send(403, {'ok': False, 'error': 'forbidden'})

    if path == '/api/sb/info' and method == 'GET':
        return send(200, info_payload(ctx))

    body = None
    if method == 'POST':
        parsed = _read_body(handler, content_length, path)
        if parsed is not None:
            if parsed[0] == 'error':
                return send(parsed[1], parsed[2])
            body = parsed[1]

    if path == '/api/sb/diagnostics/export' and method in ('GET', 'POST'):
        return _dispatch_module('sb_transfer', method, 'diagnostics/export', query, body, ctx, send, default_zip=True)

    if path.startswith('/api/sb/transfer/'):
        subpath = path[len('/api/sb/transfer/'):].strip('/')
        if not subpath:
            return send(404, {'ok': False, 'error': 'not_found'})
        return _dispatch_module(
            'sb_transfer', method, subpath, query, body, ctx, send,
            default_zip=(subpath == 'diagnostics/export'),
        )

    if path.startswith('/api/sb/astraxo/'):
        subpath = path[len('/api/sb/astraxo/'):].strip('/')
        if not subpath:
            return send(404, {'ok': False, 'error': 'not_found'})
        return _dispatch_module('sb_astraxo', method, subpath, query, body, ctx, send)

    if path.startswith('/api/sb/velocity/'):
        subpath = path[len('/api/sb/velocity/'):].strip('/')
        if not subpath:
            return send(404, {'ok': False, 'error': 'not_found'})
        return _dispatch_module('sb_velocity', method, subpath, query, body, ctx, send)

    if path == '/api/sb/providers' or path.startswith('/api/sb/providers/'):
        subpath = '' if path == '/api/sb/providers' else path[len('/api/sb/providers/'):].strip('/')
        return _dispatch_module('sb_providers', method, subpath, query, body, ctx, send)

    return send(404, {'ok': False, 'error': 'not_found'})
