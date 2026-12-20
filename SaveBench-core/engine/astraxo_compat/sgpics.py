# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
"""Pictures of clothes for the Clothing and Outfits pages (2026-12-10): a read-only pass-through to Save Garage's renders.

Save Garage by NotHGM (https://github.com/NotHGM/save-garage) keeps one picture a garment at
https://savegarage.dev/assets3d/thumbs/<lucia|jason>/<item hash, 8 hex>.webp. They are NOT under the GPL and not ours:
none is in this source, none goes into a build and nothing here downloads the set. The page asks for a picture when its
card is seen (as Save Garage's own app does), this module fetches that one file, checks it and keeps it in the app's
cache folder on this computer. About & credits names where they come from (no label on the pictures: the owner).

GET /pic/sg/<who>/<hash>.webp    only a hash that is in this editor's own lists of that character (the Clothing list and
                                 the pieces of the outfits it offers)

THE SWITCH is SWITCH below: on in the owner build, off in a users' build and in the free one until the owner decides.
Off: nothing is fetched, the route says 404 and the page shows our own picture or the category's icon.

The rules are those of engine/stage3d.py: one https GET to that address and no other, no redirect followed, a size limit
while reading, a short timeout, nothing about the user or the save in the request (a generic client name, no cookies, no
referrer), at most 4 at a time.
"""
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import build_kind
from . import neon_outfits

SWITCH = {'owner': True, 'user': False, 'free': False}      # <- the one place: which build shows these pictures

THUMBS = 'https://savegarage.dev/assets3d/thumbs/'
WHO = ('lucia', 'jason')
AGENT = 'clothes-pictures/1.0'         # a plain generic client name: nothing personal, no version of ours
TIMEOUT = 6                            # one socket read
DEADLINE = 10                          # one whole picture, from the first connect to the last byte, however slowly it drips
FILE_MAX = 64 << 10                    # one picture (about 5 to 25 KB today)
PARALLEL = 4
WAIT = 2                               # how long a request waits for its turn; then 'busy', and the page asks again later
TYPES = ('image/webp', 'application/octet-stream')
BREAK_AFTER, BREAK_FOR = 3, 60         # after 3 failures in a row (no internet): ask again in a minute, not for every card
ROUTE = re.compile(r'/pic/sg/(lucia|jason)/([0-9a-f]{8})\.webp')


class Refused(Exception):
    """A picture this module does not give the page. code: a short word, status: the answer's."""
    def __init__(self, code, status=404):
        super().__init__(code)
        self.code, self.status = code, status


def kind():
    return 'owner' if getattr(build_kind, 'OWNER_BUILD', False) is True else 'free' if getattr(build_kind, 'FREE_BUILD', False) is True else 'user'


def on():
    """True when this build shows Save Garage's pictures."""
    return SWITCH.get(kind()) is True


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise Refused('redirect')


_OPENER = urllib.request.build_opener(_NoRedirect())


def _open(url, headers, timeout):
    return _OPENER.open(urllib.request.Request(url, headers=headers, method='GET'), timeout=timeout)


OPEN = _open                           # engine/test_sgpics.py sends it to a loopback server instead
_GATE = threading.BoundedSemaphore(PARALLEL)
_LOCK = threading.Lock()
_MISSING = set()                       # (who, hash) the site does not have: not asked again while the app runs
_FAILS = {'n': 0, 'until': 0.0}
_ALLOWED = {}


def allowed(who):
    """The item hashes of character `who` a picture may be asked for: the Clothing list, the offered outfits' pieces and the
    Outfit editor's clothes."""
    if who not in _ALLOWED:
        n = WHO.index(who)
        own = {'%08x' % g['item'] for g in neon_outfits.garment_catalog(n)}
        for o in list(neon_outfits.preset_offer(n, True)) + list(neon_outfits.named_offer(n)):
            own.update('%08x' % (k[0] & 0xffffffff) for k in o['kits'])
        from . import outfit_builder# 2026-12-11: and the Outfit editor's clothes (costume pieces, try-on pieces)
        own.update(outfit_builder.ids(who))
        _ALLOWED[who] = frozenset(own)
    return _ALLOWED[who]


def is_webp(b):
    return isinstance(b, bytes) and len(b) >= 20 and b[:4] == b'RIFF' and b[8:12] == b'WEBP' and b[12:16] in (b'VP8 ', b'VP8L', b'VP8X') \
        and int.from_bytes(b[4:8], 'little') + 8 == len(b)


def _get(url, done):
    """The bytes at `url`, or Refused, within DEADLINE seconds: the socket work runs in its own thread, so a site that drips
    its headers or its picture byte by byte cannot hold the answer. `done` runs when that thread really ends."""
    box, end = {}, time.monotonic() + DEADLINE

    def work():
        try:
            box['bytes'] = _fetch(url, end)
        except Refused as e:
            box['refused'] = e
        except BaseException:
            box['refused'] = Refused('offline')
        finally:
            done()
    t = threading.Thread(target=work, name='sgpics', daemon=True)
    try:
        t.start()
    except RuntimeError:
        done()
        raise Refused('offline')
    t.join(DEADLINE)
    if 'bytes' in box:
        return box['bytes']
    raise box.get('refused') or Refused('offline')


def _fetch(url, end):
    try:
        r = OPEN(url, {'User-Agent': AGENT, 'Accept': 'image/webp'}, TIMEOUT)
    except Refused:
        raise
    except urllib.error.HTTPError as e:
        raise Refused('missing' if e.code in (404, 410) else 'redirect' if 300 <= e.code < 400 else 'upstream')
    except Exception:
        raise Refused('offline')
    try:
        if (getattr(r, 'status', None) or r.getcode()) != 200:
            raise Refused('upstream')
        if r.geturl() != url:                                  # a redirect some handler followed anyway
            raise Refused('redirect')
        if (r.headers.get('Content-Type') or '').split(';')[0].strip().lower() not in TYPES:
            raise Refused('type')
        n = r.headers.get('Content-Length')
        if n is not None and (not n.strip().isdigit() or int(n) > FILE_MAX):
            raise Refused('too_large')
        if (r.headers.get('Content-Encoding') or 'identity').strip().lower() != 'identity':
            raise Refused('encoding')
        parts, size = [], 0
        while True:
            if time.monotonic() > end:
                raise Refused('offline')
            chunk = r.read1(1 << 14)                           # what is there now: read() would wait for the whole 16 KB
            if not chunk:
                break
            size += len(chunk)
            if size > FILE_MAX:
                raise Refused('too_large')
            parts.append(chunk)
        return b''.join(parts)
    except Refused:
        raise
    except Exception:
        raise Refused('offline')
    finally:
        try:
            r.close()
        except Exception:
            pass


def picture(who, item, cache):
    """The checked bytes of one garment's picture: from the cache folder, else fetched once and kept there."""
    if not on():
        raise Refused('off')
    if who not in WHO or not re.fullmatch(r'[0-9a-f]{8}', item or '') or item not in allowed(who):
        raise Refused('unknown')
    f = Path(cache) / who / (item + '.webp')
    try:
        b = f.read_bytes() if f.stat().st_size <= FILE_MAX else b''
        if is_webp(b):
            return b
    except OSError:
        pass

    def may_ask():
        with _LOCK:
            if (who, item) in _MISSING:
                raise Refused('missing')
            if time.monotonic() < _FAILS['until']:
                raise Refused('offline', 503)
    may_ask()
    if not _GATE.acquire(timeout=WAIT):
        raise Refused('busy', 503)
    try:
        may_ask()
    except Refused:
        _GATE.release()
        raise
    try:
        b = _get('%s%s/%s.webp' % (THUMBS, who, item), _GATE.release)      # its place is free when its thread ends
        if not is_webp(b):
            raise Refused('bad')
    except Refused as e:
        with _LOCK:
            if e.code == 'missing':
                _MISSING.add((who, item))
                _FAILS['n'] = 0
            else:
                _FAILS['n'] += 1
                if _FAILS['n'] >= BREAK_AFTER:
                    _FAILS.update(n=0, until=time.monotonic() + BREAK_FOR)
        raise
    with _LOCK:
        _FAILS['n'] = 0
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_name('%s.%d.%d.part' % (item, os.getpid(), threading.get_ident()))
        tmp.write_bytes(b)
        tmp.replace(f)
    except OSError:
        pass                                                   # no room or no rights: shown, not kept
    return b


def forget():
    """Tests: ask again for everything."""
    with _LOCK:
        _MISSING.clear()
        _FAILS.update(n=0, until=0.0)


def answer(path, headers, cache):
    """(status, body bytes, content type) for a GET under /pic/sg/. The caller checked already that the request comes from
    this computer's page (app.py _local_only and its key); a page of another site is refused here too."""
    def no(status, code):
        return status, json.dumps({'error': 'sgpics_' + code}).encode('utf-8'), 'application/json; charset=utf-8'
    site = (headers.get('Sec-Fetch-Site') or 'same-origin').strip().lower() if headers is not None else 'same-origin'
    if site not in ('same-origin', 'none'):
        return no(403, 'forbidden')
    m = ROUTE.fullmatch(path or '')
    if not m:
        return no(404, 'not_found')
    try:
        return 200, picture(m.group(1), m.group(2), cache), 'image/webp'
    except Refused as e:
        return no(e.status, e.code)
