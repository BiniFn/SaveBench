# SaveBench - Copyright (C) 2026 SaveBench contributors
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage) and
# Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
# GNU GPL v3; see LICENSE, NOTICE, and NOTICE-ASTRAXO.
"""Unified dispatcher exposing ported Astra XO v2.1.14 features under `/api/sb/astraxo/*`."""
from __future__ import annotations

import base64
import binascii
import json
import re
import secrets
import time
from pathlib import Path
from typing import Any

import car_extras

FEATURES: list[dict[str, Any]] = [
    {'id': 'doctor', 'name': 'Save & Vehicle Doctor', 'tier': 'safe', 'needsSave': True,
     'description': 'Scan save health, find missing trunks/trackers/story fixes, and repair in one click.'},
    {'id': 'inspect', 'name': 'Inspect Save', 'tier': 'safe', 'needsSave': True,
     'description': 'Read-only summary of cash, cars, outfits, weapons, cheats, and completion.'},
    {'id': 'mysaves', 'name': 'My Saves Library', 'tier': 'safe', 'needsSave': False,
     'description': 'Keep local snapshots under SaveBench data/mysaves to re-edit without re-downloading.'},
    {'id': 'community', 'name': 'Community Saves', 'tier': 'community', 'needsSave': False,
     'description': 'Browse, inspect, vote on and comment on Astra XO Community Saves, or share a selected GTA save.'},
    {'id': 'explore', 'name': 'Exploration Pack (Whiteshark)', 'tier': 'experimental', 'needsSave': True,
     'description': 'Standout discoveries, stunt completion, Waink scans, activities, and fishing log.'},
    {'id': 'murals', 'name': '1010 Mural Guard', 'tier': 'safe', 'needsSave': True,
     'description': 'Protect scan hashes #099-#103 while the 1010 x Grotti collab post is open.'},
    {'id': 'medals', 'name': 'Shooting Range Gold Medals', 'tier': 'experimental', 'needsSave': True,
     'description': 'Read/apply all 42 shooting range challenge medals and report unopened pools.'},
    {'id': 'complete-more', 'name': 'Complete More', 'tier': 'experimental', 'needsSave': True,
     'description': 'Extra races, challenges, meditation, and target deck completion.'},
    {'id': 'timemachine', 'name': 'Time Machine / NG+', 'tier': 'experimental', 'needsSave': True,
     'description': 'Carry money, cars, weapons, and wardrobe from a donor save onto an earlier story save.'},
    {'id': 'gamemodes', 'name': 'Game Modes', 'tier': 'experimental', 'needsSave': True,
     'description': 'One-tap presets: tank, survivor, godfather, and hunted.'},
    {'id': 'scene', 'name': 'Scene Builder', 'tier': 'experimental', 'needsSave': True,
     'description': 'Out-of-garage vehicles, persistent world props, map pins, and season/date.'},
    {'id': 'learn-vehicle', 'name': 'Learn a Car by Plate', 'tier': 'safe', 'needsSave': True,
     'description': 'Extract a game-written vehicle record by license plate.'},
    {'id': 'maskwheel', 'name': 'Mask Wheel Editor', 'tier': 'experimental', 'needsSave': True,
     'description': 'Edit ScriptOutfits face-cover / mascot slots on the item wheel.'},
    {'id': 'npc-ids', 'name': 'NPC IDs Parser', 'tier': 'safe', 'needsSave': False,
     'description': 'Parse Kerosene saved_npcs.ini or PS5 NPC hash dumps into structured look data.'},
    {'id': 'share', 'name': 'Multi-Code Share Scanner & QR', 'tier': 'safe', 'needsSave': False,
     'description': 'Extract SG/AX share codes from messages and generate pure-Python SVG QR codes.'},
    {'id': 'outfit-room', 'name': 'Outfit Room Headroom', 'tier': 'safe', 'needsSave': True,
     'description': 'Estimate remaining wardrobe item-limit headroom before applying outfit edits.'},
    {'id': 'car-extras', 'name': 'Car Wraps, Stance & Fit Tables', 'tier': 'safe', 'needsSave': False,
     'description': 'Offline lookups for wraps, stance presets, geometry fit-check, and wear proofs.'},
]

GAME_MODES: list[dict[str, str]] = [
    {'id': 'tank', 'name': 'Unstoppable (Tank)', 'description': 'Max toughness, armor, ammo, and survival boosts.'},
    {'id': 'survivor', 'name': 'Survivor', 'description': 'Balanced healing, stamina, and resource readiness.'},
    {'id': 'godfather', 'name': 'Godfather', 'description': 'Wealth, influence, weapons, and empire upgrades.'},
    {'id': 'hunted', 'name': 'Hunted', 'description': 'Escalates every known gang against the player.'},
]

_SAFE_ID_RE = re.compile(r'^[A-Za-z0-9_-]{1,64}$')
_MAX_SAVE_SNAPSHOT = 32 * 1024 * 1024


def _q(query: dict[str, Any] | None, key: str, default: str = '') -> str:
    if not query:
        return default
    val = query.get(key, default)
    if isinstance(val, list):
        val = val[0] if val else default
    return str(val or default).strip()


def _body_dict(body: Any) -> dict[str, Any]:
    if isinstance(body, dict):
        return body
    if isinstance(body, (bytes, bytearray)) and body:
        try:
            parsed = json.loads(body.decode('utf-8'))
            return parsed if isinstance(parsed, dict) else {}
        except (UnicodeDecodeError, ValueError):
            return {}
    return {}


def _json_safe(value: Any) -> Any:
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, (bytes, bytearray)):
        return f'<{len(value)} bytes>'
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(v) for v in value]
    return str(value)


def _data_dir(ctx: dict[str, Any]) -> Path:
    raw = ctx.get('data_dir') or ctx.get('dataDir')
    if raw:
        return Path(raw)
    return Path(__file__).resolve().parent.parent / 'data'


def _mysaves_dir(ctx: dict[str, Any]) -> Path:
    path = _data_dir(ctx) / 'mysaves'
    path.mkdir(parents=True, exist_ok=True)
    return path


def _get_save_bytes(body: dict[str, Any], ctx: dict[str, Any]) -> bytes | None:
    if body.get('saveBase64'):
        try:
            raw = base64.b64decode(str(body['saveBase64']), validate=True)
            if len(raw) > _MAX_SAVE_SNAPSHOT:
                raise ValueError('Save snapshot exceeds 32 MiB limit.')
            return raw
        except binascii.Error as exc:
            raise ValueError(f'Invalid saveBase64: {exc}') from exc
    if body.get('mysaveId'):
        sid = str(body['mysaveId']).strip()
        if _SAFE_ID_RE.fullmatch(sid):
            p = _mysaves_dir(ctx) / f'{sid}.bin'
            if p.is_file() and not p.is_symlink():
                return p.read_bytes()
        return None
    if 'slot' in body:
        slot = body['slot']
        slots = ctx.get('listSlots', lambda: [])()
        if not isinstance(slot, str) or not any(s.get('file') == slot and s.get('ready') for s in slots):
            raise ValueError('Selected save slot is unavailable.')
        reader = ctx.get('readSlotBytes')
        return reader(slot) if callable(reader) else None
    raw_ctx = ctx.get('save_bytes')
    if isinstance(raw_ctx, (bytes, bytearray)) and raw_ctx:
        return bytes(raw_ctx)
    getter = ctx.get('get_save_bytes')
    if callable(getter):
        got = getter()
        if isinstance(got, (bytes, bytearray)) and got:
            return bytes(got)
    return None


def _need_save(body: dict[str, Any], ctx: dict[str, Any]) -> tuple[bytes | None, tuple[int, dict[str, Any]] | None]:
    data = _get_save_bytes(body, ctx)
    if not data:
        return None, (409, {
            'ok': False,
            'error': 'no_save_loaded',
            'detail': 'Load a decrypted GTA VI save first (or pass saveBase64 / mysaveId).',
        })
    return data, None


def _commit_save(new_bytes: bytes, label: str, body: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {'sizeBytes': len(new_bytes), 'applied': False, 'label': label}
    applier = ctx.get('apply_save_bytes')
    if body.get('targetSlot'):
        slot = body['targetSlot']
        slots = ctx.get('listSlots', lambda: [])()
        if not any(s.get('file') == slot and s.get('ready') for s in slots):
            raise ValueError('Target save slot is unavailable.')
        state = ctx.get('getState', lambda: {})()
        if not body.get('selectionId') or body['selectionId'] != state.get('selectionId'):
            raise ValueError('The open save session has changed. Refresh and try again.')
        writer = ctx.get('writeSlotBytes')
        if not callable(writer):
            raise ValueError('Save slot writing is unavailable.')
        writer(slot, new_bytes, [label])
        out['applied'] = True
    elif callable(applier):
        applier(new_bytes, label)
        out['applied'] = True
    if body.get('returnBytes'):
        out['saveBase64'] = base64.b64encode(new_bytes).decode('ascii')
    return out


def _qr_svg(text: str, ecl: str = 'M', scale: int = 5, margin: int = 3) -> str:
    from astraxo_compat import qr as ax_qr
    grid = ax_qr.matrix(text, ecl=ecl)
    n = len(grid)
    size = (n + margin * 2) * scale
    rects = [
        f'<rect x="{(x + margin) * scale}" y="{(y + margin) * scale}" width="{scale}" height="{scale}"/>'
        for y, row in enumerate(grid)
        for x, cell in enumerate(row)
        if cell in (True, 1, '1', '#')
    ]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" '
        f'width="{size}" height="{size}" role="img" aria-label="QR code">'
        f'<rect width="{size}" height="{size}" fill="#ffffff"/>'
        f'<g fill="#11140e">{"".join(rects)}</g></svg>'
    )


def _mysaves_list(ctx: dict[str, Any]) -> dict[str, Any]:
    root = _mysaves_dir(ctx)
    items = []
    for meta_path in sorted(root.glob('*.json')):
        if meta_path.is_symlink():
            continue
        try:
            meta = json.loads(meta_path.read_text(encoding='utf-8'))
            sid = str(meta.get('id') or meta_path.stem)
            bin_path = root / f'{sid}.bin'
            if not bin_path.is_file() or bin_path.is_symlink():
                continue
            items.append({
                'id': sid,
                'name': str(meta.get('name') or sid),
                'sizeBytes': bin_path.stat().st_size,
                'createdAt': meta.get('createdAt'),
                'updatedAt': meta.get('updatedAt'),
                'note': str(meta.get('note') or ''),
            })
        except (OSError, ValueError):
            continue
    items.sort(key=lambda r: float(r.get('updatedAt') or 0), reverse=True)
    return {'ok': True, 'count': len(items), 'items': items}


def _mysaves_save(body: dict[str, Any], ctx: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    data, err = _need_save(body, ctx)
    if err:
        return err
    assert data is not None
    raw_name = str(body.get('name') or ctx.get('save_name') or 'Snapshot').strip()[:80]
    name = raw_name or 'Snapshot'
    note = str(body.get('note') or '').strip()[:240]
    sid = str(body.get('id') or secrets.token_hex(8))
    if not _SAFE_ID_RE.fullmatch(sid):
        return 400, {'ok': False, 'error': 'invalid_id', 'detail': 'Snapshot ID contains unsafe characters.'}
    root = _mysaves_dir(ctx)
    now = time.time()
    bin_path = root / f'{sid}.bin'
    meta_path = root / f'{sid}.json'
    tmp_bin = root / f'.{sid}.bin.tmp'
    tmp_meta = root / f'.{sid}.json.tmp'
    tmp_bin.write_bytes(data)
    tmp_bin.replace(bin_path)
    meta = {'id': sid, 'name': name, 'note': note, 'sizeBytes': len(data), 'createdAt': now, 'updatedAt': now}
    tmp_meta.write_text(json.dumps(meta, indent=2), encoding='utf-8')
    tmp_meta.replace(meta_path)
    return 200, {'ok': True, 'item': meta}


def _mysaves_rename(body: dict[str, Any], ctx: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    sid = str(body.get('id') or '').strip()
    name = str(body.get('name') or '').strip()[:80]
    if not _SAFE_ID_RE.fullmatch(sid) or not name:
        return 400, {'ok': False, 'error': 'bad_request', 'detail': 'Provide a valid id and non-empty name.'}
    meta_path = _mysaves_dir(ctx) / f'{sid}.json'
    if not meta_path.is_file() or meta_path.is_symlink():
        return 404, {'ok': False, 'error': 'not_found', 'detail': 'Snapshot not found.'}
    meta = json.loads(meta_path.read_text(encoding='utf-8'))
    meta['name'] = name
    meta['updatedAt'] = time.time()
    meta_path.write_text(json.dumps(meta, indent=2), encoding='utf-8')
    return 200, {'ok': True, 'item': meta}


def _mysaves_delete(body: dict[str, Any], ctx: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    sid = str(body.get('id') or '').strip()
    if not _SAFE_ID_RE.fullmatch(sid):
        return 400, {'ok': False, 'error': 'bad_request', 'detail': 'Provide a valid snapshot id.'}
    root = _mysaves_dir(ctx)
    bin_path = root / f'{sid}.bin'
    meta_path = root / f'{sid}.json'
    existed = bin_path.exists() or meta_path.exists()
    bin_path.unlink(missing_ok=True)
    meta_path.unlink(missing_ok=True)
    if not existed:
        return 404, {'ok': False, 'error': 'not_found', 'detail': 'Snapshot not found.'}
    return 200, {'ok': True, 'deleted': sid}


def _mysaves_load(body: dict[str, Any], ctx: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    sid = str(body.get('id') or '').strip()
    if not _SAFE_ID_RE.fullmatch(sid):
        return 400, {'ok': False, 'error': 'bad_request', 'detail': 'Provide a valid snapshot id.'}
    root = _mysaves_dir(ctx)
    bin_path = root / f'{sid}.bin'
    meta_path = root / f'{sid}.json'
    if not bin_path.is_file() or bin_path.is_symlink():
        return 404, {'ok': False, 'error': 'not_found', 'detail': 'Snapshot not found.'}
    data = bin_path.read_bytes()
    meta = json.loads(meta_path.read_text(encoding='utf-8')) if meta_path.is_file() else {'id': sid, 'name': sid}
    committed = _commit_save(data, f"mysaves:{meta.get('name', sid)}", body, ctx)
    return 200, {'ok': True, 'item': meta, **committed}


def list_features() -> dict[str, Any]:
    return {
        'ok': True,
        'source': 'Astra XO v2.1.14 (GPL-3.0 + Section 7)',
        'count': len(FEATURES),
        'features': FEATURES,
    }


def handle_request(
    method: str,
    subpath: str,
    query: dict[str, Any] | None = None,
    body: Any = None,
    ctx: dict[str, Any] | None = None,
) -> tuple[int, Any]:
    m = (method or 'GET').upper()
    route = (subpath or '').strip('/').lower()
    c = ctx or {}
    payload = _body_dict(body)

    try:
        if route == 'features':
            return 200, list_features()

        # ---- Local My Saves library (works anytime without loaded save)
        if route == 'mysaves/list':
            return 200, _mysaves_list(c)
        if route == 'mysaves/save' and m == 'POST':
            return _mysaves_save(payload, c)
        if route == 'mysaves/rename' and m == 'POST':
            return _mysaves_rename(payload, c)
        if route == 'mysaves/delete' and m == 'POST':
            return _mysaves_delete(payload, c)
        if route == 'mysaves/load' and m == 'POST':
            return _mysaves_load(payload, c)

        # ---- Astra XO hosted Community Saves. Credentials and the short-lived pass are held in memory only.
        if route.startswith('community/'):
            from sb_astraxo_community import CommError, comment, comment_delete, comments, fetch, friend_code, friend_delete, friend_fetch, friend_share, listing, reset, share, signin, signed_in, vote

            try:
                if route == 'community/status' and m == 'GET':
                    return 200, {'ok': True, 'signedIn': signed_in()}
                if route == 'community/signin' and m == 'POST':
                    return 200, {'ok': True, **signin(payload.get('username'), payload.get('password'), payload.get('create') is True)}
                if route == 'community/signout' and m == 'POST':
                    reset()
                    return 200, {'ok': True}
                if route == 'community/list' and m in ('GET', 'POST'):
                    return 200, {'ok': True, **listing(payload.get('sort', 'new'), payload.get('q', ''), payload.get('offset', 0))}
                if route == 'community/preview' and m == 'POST':
                    cid = str(payload.get('id') or '')
                    data = fetch(cid, payload.get('sha256'), payload.get('size'))
                    from astraxo_compat import inspect_save
                    return 200, {'ok': True, 'id': cid, 'report': _json_safe(inspect_save.report(data))}
                if route == 'community/load' and m == 'POST':
                    if not payload.get('targetSlot') or not payload.get('selectionId'):
                        return 400, {'ok': False, 'error': 'bad_request', 'detail': 'Choose a save slot before loading a community save.'}
                    data = fetch(str(payload.get('id') or ''), payload.get('sha256'), payload.get('size'))
                    committed = _commit_save(data, f"community:{str(payload.get('id') or '')}", payload, c)
                    return 200, {'ok': True, **committed}
                if route == 'community/share' and m == 'POST':
                    data, err = _need_save(payload, c)
                    if err:
                        return err
                    tags = payload.get('tags') if isinstance(payload.get('tags'), list) else []
                    from astraxo_compat import inspect_save
                    report = inspect_save.report(data)
                    watch = report.get('watch') if isinstance(report, dict) else {}
                    watch = watch if isinstance(watch, dict) else {}
                    info = {
                        'completion': (report.get('basics') or {}).get('completion') if isinstance(report, dict) else None,
                        'cars': (report.get('cars') or {}).get('count') if isinstance(report, dict) else None,
                        'doctorScore': watch.get('score'),
                        'doctorCount': watch.get('count'),
                        'doctorProblems': len(watch.get('problems') or []),
                    }
                    cid = share(data, payload.get('title') or '', payload.get('body') or '', tags, info, watch.get('ok') is True)
                    return 200, {'ok': True, 'id': cid}
                if route == 'community/vote' and m == 'POST':
                    return 200, {'ok': True, **vote(str(payload.get('id') or ''), str(payload.get('vote') or 'none'))}
                if route == 'community/comments' and m in ('GET', 'POST'):
                    return 200, {'ok': True, **comments(str(payload.get('id') or ''), payload.get('offset', 0))}
                if route == 'community/comment' and m == 'POST':
                    return 200, {'ok': True, **comment(str(payload.get('id') or ''), payload.get('body') or '')}
                if route == 'community/comment-delete' and m == 'POST':
                    return 200, {'ok': True, **comment_delete(str(payload.get('id') or ''), payload.get('n'))}
                if route == 'community/friend/share' and m == 'POST':
                    data, err = _need_save(payload, c)
                    if err:
                        return err
                    return 200, {'ok': True, **friend_share(data)}
                if route == 'community/friend/load' and m == 'POST':
                    code = friend_code(payload.get('code'))
                    if not code or not payload.get('targetSlot') or not payload.get('selectionId'):
                        return 400, {'ok': False, 'error': 'bad_request', 'detail': 'Enter a valid friend code and choose a save slot.'}
                    data, _sender = friend_fetch(code)
                    committed = _commit_save(data, 'community:friend', payload, c)
                    return 200, {'ok': True, **committed}
                if route == 'community/friend/revoke' and m == 'POST':
                    code = friend_code(payload.get('code'))
                    if not code:
                        return 400, {'ok': False, 'error': 'bad_request', 'detail': 'Enter the private friend code to revoke it.'}
                    friend_delete(code)
                    return 200, {'ok': True}
            except CommError as exc:
                status = 502 if exc.code == 'comm_offline' else 401 if exc.code in ('comm_login', 'comm_login_bad', 'saves_signin') else 400
                return status, {'ok': False, 'error': exc.code, 'detail': exc.detail, **_json_safe(exc.extra)}

        # ---- Offline vehicle fact tables
        if route == 'car-extras/wraps':
            return 200, car_extras.get_wraps(query)
        if route == 'car-extras/stance':
            return 200, car_extras.get_stance(query)
        if route == 'car-extras/geometry':
            return 200, car_extras.get_geometry(query)
        if route == 'car-extras/wear-proof':
            return 200, car_extras.get_wear_proof(query)

        # ---- Game modes catalog
        if route == 'gamemodes/list':
            return 200, {'ok': True, 'modes': GAME_MODES}
        if route == 'gamemodes/apply' and m == 'POST':
            data, err = _need_save(payload, c)
            if err:
                return err
            mode = str(payload.get('mode') or payload.get('id') or '').strip().lower()
            valid = {x['id'] for x in GAME_MODES}
            if mode not in valid:
                return 400, {'ok': False, 'error': 'unknown_mode', 'detail': f'Choose one of: {", ".join(sorted(valid))}'}
            from astraxo_compat import gamemodes
            patched = gamemodes.apply(data, mode)
            new_bytes = patched[0] if isinstance(patched, tuple) else patched
            commit = _commit_save(new_bytes, f'gamemode:{mode}', payload, c) if isinstance(new_bytes, (bytes, bytearray)) else {'applied': False}
            return 200, {'ok': True, 'mode': mode, **commit}

        # ---- Pure-Python QR generator
        if route == 'share/qr':
            text = str(payload.get('code') or payload.get('text') or _q(query, 'text') or _q(query, 'code')).strip()
            if not text:
                return 400, {'ok': False, 'error': 'bad_request', 'detail': 'Provide text or code to encode.'}
            if len(text) > 1800:
                return 400, {'ok': False, 'error': 'too_long', 'detail': 'QR text must be 1800 characters or fewer.'}
            ecl = str(payload.get('ecl') or _q(query, 'ecl', 'M')).upper()
            if ecl not in ('L', 'M', 'Q', 'H'):
                ecl = 'M'
            svg = _qr_svg(text, ecl=ecl)
            return 200, {'ok': True, 'text': text, 'ecl': ecl, 'svg': svg}

        # ---- Multi-code scanner & smart paste router
        if route == 'share/scan':
            text = str(payload.get('text') or _q(query, 'text')).strip()
            if not text:
                return 200, {'ok': True, 'codes': [], 'count': 0}
            from astraxo_compat import sharescan, share_route
            scanned = sharescan.scan(text)
            routed = None
            save_data = _get_save_bytes(payload, c)
            if save_data:
                try:
                    routed = share_route.detect(save_data, text)
                except Exception:
                    routed = None
            codes = scanned.get('codes') if isinstance(scanned, dict) else scanned
            return 200, {
                'ok': True,
                'result': _json_safe(scanned),
                'codes': _json_safe(codes if isinstance(codes, list) else []),
                'routed': _json_safe(routed),
            }

        # ---- Kerosene / PS5 NPC IDs parser
        if route == 'npc-ids/parse':
            text = str(payload.get('text') or '').strip()
            if not text:
                return 400, {'ok': False, 'error': 'bad_request', 'detail': 'Paste saved_npcs.ini or NPC hash lines first.'}
            from astraxo_compat import npc_ids
            parsed = npc_ids.parse(text)
            return 200, {'ok': True, 'parsed': _json_safe(parsed)}

        # ---- Save Doctor & Vehicle Doctor
        if route == 'doctor/scan':
            data, err = _need_save(payload, c)
            if err:
                return err
            from astraxo_compat import save_doctor
            report = save_doctor.scan(data)
            return 200, {'ok': True, 'scan': _json_safe(report)}
        if route == 'doctor/fix' and m == 'POST':
            data, err = _need_save(payload, c)
            if err:
                return err
            from astraxo_compat import save_doctor
            ids = payload.get('ids')
            res = save_doctor.fix(data, ids) if isinstance(ids, list) and ids else save_doctor.fix_all(data)
            new_bytes = res[0] if isinstance(res, tuple) else res
            detail = res[1] if isinstance(res, tuple) and len(res) > 1 else None
            commit = _commit_save(new_bytes, 'doctor:fix', payload, c) if isinstance(new_bytes, (bytes, bytearray)) else {'applied': False}
            return 200, {'ok': True, 'detail': _json_safe(detail), **commit}

        # ---- Inspect Save
        if route == 'inspect':
            data, err = _need_save(payload, c)
            if err:
                return err
            from astraxo_compat import inspect_save
            return 200, {'ok': True, 'report': _json_safe(inspect_save.report(data))}

        # ---- Whiteshark Exploration Pack
        if route == 'explore/info':
            data, err = _need_save(payload, c)
            if err:
                return err
            from astraxo_compat import explore_trials
            return 200, {'ok': True, 'explore': _json_safe(explore_trials.read(data))}
        if route == 'explore/apply' and m == 'POST':
            data, err = _need_save(payload, c)
            if err:
                return err
            from astraxo_compat import explore_trials
            ids = payload.get('ids') or ['explore']
            res = explore_trials.apply(data, list(ids))
            new_bytes = res[0] if isinstance(res, tuple) else res
            detail = res[1] if isinstance(res, tuple) and len(res) > 1 else None
            commit = _commit_save(new_bytes, 'explore:apply', payload, c) if isinstance(new_bytes, (bytes, bytearray)) else {'applied': False}
            return 200, {'ok': True, 'detail': _json_safe(detail), **commit}

        # ---- 1010 x Grotti Mural Guard
        if route == 'murals/check':
            data, err = _need_save(payload, c)
            if err:
                return err
            from astraxo_compat import murals1010
            return 200, {'ok': True, 'murals': _json_safe(murals1010.state(data))}
        if route == 'murals/apply' and m == 'POST':
            data, err = _need_save(payload, c)
            if err:
                return err
            from astraxo_compat import murals1010
            return 200, {'ok': True, 'murals': _json_safe(murals1010.state(data)), 'note': 'Mural guard is enforced automatically during scan updates.'}

        # ---- Shooting Range Gold Medals
        if route == 'medals/info':
            data, err = _need_save(payload, c)
            if err:
                return err
            from astraxo_compat import neon_medals
            return 200, {'ok': True, 'medals': _json_safe(neon_medals.status(data))}
        if route == 'medals/apply' and m == 'POST':
            data, err = _need_save(payload, c)
            if err:
                return err
            from astraxo_compat import neon_medals
            res = neon_medals.apply(data, records=bool(payload.get('records', True)))
            new_bytes = res[0] if isinstance(res, tuple) else res
            detail = res[1] if isinstance(res, tuple) and len(res) > 1 else None
            commit = _commit_save(new_bytes, 'medals:apply', payload, c) if isinstance(new_bytes, (bytes, bytearray)) else {'applied': False}
            return 200, {'ok': True, 'detail': _json_safe(detail), **commit}

        # ---- Complete More
        if route == 'complete-more/info':
            data, err = _need_save(payload, c)
            if err:
                return err
            from astraxo_compat import complete_more
            return 200, {'ok': True, 'completeMore': _json_safe(complete_more.read(data))}
        if route == 'complete-more/apply' and m == 'POST':
            data, err = _need_save(payload, c)
            if err:
                return err
            from astraxo_compat import complete_more
            res = complete_more.apply(data, pick=payload.get('pick'), races=payload.get('races'), medals=payload.get('medals'))
            new_bytes = res[0] if isinstance(res, tuple) else res
            detail = res[1] if isinstance(res, tuple) and len(res) > 1 else None
            commit = _commit_save(new_bytes, 'complete-more:apply', payload, c) if isinstance(new_bytes, (bytes, bytearray)) else {'applied': False}
            return 200, {'ok': True, 'detail': _json_safe(detail), **commit}

        # ---- Time Machine / NG+
        if route == 'timemachine/info':
            data, err = _need_save(payload, c)
            if err:
                return err
            from astraxo_compat import timemachine
            return 200, {
                'ok': True,
                'story': _json_safe(timemachine.story(data)),
                'contents': _json_safe(timemachine.contents(data)),
                'snapshots': _mysaves_list(c)['items'],
            }
        if route == 'timemachine/apply' and m == 'POST':
            data, err = _need_save(payload, c)
            if err:
                return err
            target_id = str(payload.get('target') or payload.get('targetId') or '').strip()
            target_bytes = None
            if payload.get('targetBase64'):
                target_bytes = base64.b64decode(str(payload['targetBase64']), validate=True)
            elif target_id and _SAFE_ID_RE.fullmatch(target_id):
                p = _mysaves_dir(c) / f'{target_id}.bin'
                if p.is_file() and not p.is_symlink():
                    target_bytes = p.read_bytes()
            if not target_bytes:
                return 400, {'ok': False, 'error': 'target_required', 'detail': 'Select a target snapshot from My Saves (or pass targetBase64).'}
            from astraxo_compat import timemachine
            want = payload.get('want') or ['money', 'weapons', 'vehicles', 'wardrobe', 'tattoos']
            res = timemachine.carry(target_bytes, data, want)
            new_bytes = res[0] if isinstance(res, tuple) else res
            detail = res[1] if isinstance(res, tuple) and len(res) > 1 else None
            commit = _commit_save(new_bytes, 'timemachine:carry', payload, c) if isinstance(new_bytes, (bytes, bytearray)) else {'applied': False}
            return 200, {'ok': True, 'detail': _json_safe(detail), **commit}

        # ---- Scene Builder
        if route == 'scene/info':
            data, err = _need_save(payload, c)
            if err:
                return err
            from astraxo_compat import scene
            return 200, {'ok': True, 'scene': _json_safe(scene.read(data))}
        if route == 'scene/apply' and m == 'POST':
            data, err = _need_save(payload, c)
            if err:
                return err
            from astraxo_compat import scene
            cur = data
            notes = []
            if payload.get('season'):
                s_res = scene.set_season(cur, str(payload['season']), day=payload.get('day'), month=payload.get('month'))
                cur = s_res[0] if isinstance(s_res, tuple) else s_res
                notes.append('season')
            if isinstance(payload.get('pins'), list):
                p_res = scene.place_pins(cur, payload['pins'], keep=bool(payload.get('keepPins', False)))
                cur = p_res[0] if isinstance(p_res, tuple) else p_res
                notes.append('pins')
            if isinstance(payload.get('objects'), list):
                o_res = scene.place_objects(cur, payload['objects'], keep=bool(payload.get('keepObjects', True)))
                cur = o_res[0] if isinstance(o_res, tuple) else o_res
                notes.append('objects')
            if isinstance(payload.get('cars'), list):
                c_res = scene.place_cars(cur, payload['cars'])
                cur = c_res[0] if isinstance(c_res, tuple) else c_res
                notes.append('cars')
            commit = _commit_save(cur, f"scene:{','.join(notes) or 'noop'}", payload, c) if isinstance(cur, (bytes, bytearray)) else {'applied': False}
            return 200, {'ok': True, 'updated': notes, **commit}

        # ---- Learn a Car by Plate
        if route == 'learn-vehicle' and m == 'POST':
            data, err = _need_save(payload, c)
            if err:
                return err
            plate = str(payload.get('plate') or '').strip()
            from astraxo_compat import neon_learn
            if not plate:
                return 200, {'ok': True, 'records': _json_safe(neon_learn.records(data))}
            found = neon_learn.learn(data, plate)
            return 200, {'ok': True, 'plate': plate, 'vehicle': _json_safe(found)}

        # ---- Mask Wheel
        if route == 'maskwheel/info':
            data, err = _need_save(payload, c)
            if err:
                return err
            from astraxo_compat import maskwheel
            return 200, {'ok': True, 'maskwheel': _json_safe(maskwheel.read(data))}
        if route == 'maskwheel/apply' and m == 'POST':
            data, err = _need_save(payload, c)
            if err:
                return err
            from astraxo_compat import maskwheel
            res = maskwheel.apply(data, payload.get('wants') or payload)
            new_bytes = res[0] if isinstance(res, tuple) else res
            commit = _commit_save(new_bytes, 'maskwheel:apply', payload, c) if isinstance(new_bytes, (bytes, bytearray)) else {'applied': False}
            return 200, {'ok': True, **commit}

        # ---- Outfit Room headroom
        if route == 'outfit-room':
            data, err = _need_save(payload, c)
            if err:
                return err
            from astraxo_compat import outfit_room
            edit = payload.get('edit') if isinstance(payload.get('edit'), dict) else {}
            return 200, {'ok': True, 'outfitRoom': _json_safe(outfit_room.check(data, edit))}

        return 404, {'ok': False, 'error': 'not_found', 'detail': f'Unknown Astraxo endpoint: {route}'}
    except (ValueError, KeyError, binascii.Error) as exc:
        return 400, {'ok': False, 'error': 'bad_request', 'detail': str(exc)[:300]}
    except Exception as exc:
        return 400 if 'Error' in type(exc).__name__ else 500, {
            'ok': False,
            'error': type(exc).__name__,
            'detail': str(exc)[:300],
        }
