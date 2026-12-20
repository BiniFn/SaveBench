# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Contains material adapted from Save Garage 1.57.0: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
"""2026-12-11 Trial: Save Garage's share files, several outfits or cars in one file to send around (the formats are Save
Garage's, docs/outfit-share.md and docs/vehicle-share.md there). Reading only, nothing here writes a save or a file.
  <name>.sgoutfit.json    {"format": "save-garage-outfits", "version": 1, "outfits": [...]}: 1 to 50 outfits, at most 256 KB; also
                          its older file with one outfit ("save-garage-outfit")
  <name>.sgvehicle.json   {"format": "save-garage-vehicles", "version": 1, "vehicles": [...]}: 1 to 40 cars, at most 1 MB

THE SAME CHECKS AS A CODE. A file is a stranger's text, as a code is. Its size comes first, then Save Garage's own strict readers
(engine/sgx outfitshare.parse_file and vehicleshare.parse_file: one wrong field refuses the whole file), and then every outfit
and car is written as its share code and read by sharecodes.read. So an item is on the page what its code would be, goes into a
save the same way, and a file can bring in nothing a code cannot. An item sharecodes refuses is told in its place; the
others stay usable.

REFUSED (featurelib.FeatureError): share_empty, share_too_big (the file, or more outfits or cars than the format allows),
share_bad_file (not such a file, or damaged), share_version (a newer format).
"""
import json

from . import partscode
from . import sharecodes
from . import vehiclecode as vc
import featurelib as fl
import outfitshare as osh
import vehicleshare as vsh

MAX_FILE = max(osh.MAX_FILE, vsh.MAX_FILE)              # bytes, before anything else is done with it; each reader has its own cap too
MAX_TITLE = 100                                         # characters of a file's own name or note for an item (its readers' cap)
ERRORS = ('share_empty', 'share_too_big', 'share_bad_file', 'share_version')


def _err(code, detail=None):
    return fl.FeatureError(code, detail)


def _kind(text):
    """'outfits' or 'vehicles' of a file's text; share_bad_file for anything else."""
    try:
        x = json.loads(text.lstrip('\ufeff'))
        f = x.get('format') if isinstance(x, dict) else None
    except (ValueError, RecursionError) as e:
        raise _err('share_bad_file', 'not JSON') from e
    if f in (osh.FILE_FORMAT, osh.LEGACY_FORMAT):
        return 'outfits'
    if f == vsh.FILE_FORMAT:
        return 'vehicles'
    raise _err('share_bad_file', 'format')


def _item(of, x):
    """One outfit or car of a file as the page gets it: sharecodes.read's answer for its code with 'title' (the name the file
    gives it) and 'note' (a car's), or {'kind': None, 'problem': the refusal, 'detail', 'title', 'note'}."""
    said = {'title': partscode.plain(x.get('name' if of == 'outfits' else 'label') or '', MAX_TITLE) or None,
            'note': partscode.plain(x.get('note') or '', MAX_TITLE) or None}
    try:
        if of == 'outfits':
            code = osh.encode_sg1(x['character'], x['kits'], x['label'], x['flag'])     # SG1, as sharecodes reads it back
        else:
            code = vc.encode_any({k: x[k] for k in vc.ALL_KEYS if k in x})     # 1.2.7: a police-spec car as SGV2
        if len(code) > (osh.MAX_CODE if of == 'outfits' else vc.MAX_CODE):      # a file may hold more than a code can
            raise _err('share_too_long')
        return dict(sharecodes.read(code), **said)
    except fl.FeatureError as e:
        return dict({'kind': None, 'problem': str(e), 'detail': str(getattr(e, 'detail', '') or '')}, **said)
    except Exception as e:                              # noqa: BLE001 - untrusted input: never a traceback
        return dict({'kind': None, 'problem': 'share_bad_code', 'detail': type(e).__name__}, **said)


def _police_specs(text):
    """1.2.7 (Save Garage 1.58.0 f472c372, LIVERIES AND THE POLICE SPEC): a car file of Save Garage 1.58.0 or later may give
    a car "spec": "police". Save Garage 1.57.0's reader here (engine/sgx, kept unchanged) refuses that key, so it is taken
    out first and put back after: (the text for that reader, {car index: 'police'}). Any other value, or the key anywhere
    but on a car, refuses the file as Save Garage does (share_bad_file); the model is checked with the car (vc.check_car)."""
    try:
        x = json.loads(text.lstrip('\ufeff'))
    except (ValueError, RecursionError) as e:
        raise _err('share_bad_file', 'not JSON') from e
    cars = x.get('vehicles') if isinstance(x, dict) else None
    if not isinstance(cars, list) or not any(isinstance(c, dict) and 'spec' in c for c in cars):
        return text, {}
    specs = {}
    for i, c in enumerate(cars):
        if isinstance(c, dict) and 'spec' in c:
            if c['spec'] != 'police':
                raise _err('share_bad_file', 'vehicle %d: spec' % (i + 1))
            specs[i] = c.pop('spec')
    return json.dumps(x, ensure_ascii=False), specs


def read(text):
    """The text of a share file -> {'kind': 'pack', 'trial': True, 'of': 'outfits' or 'vehicles', 'n', 'items': [_item]}."""
    if not isinstance(text, str) or not text.strip():
        raise _err('share_empty')
    if len(text) > MAX_FILE or len(text.encode('utf-8', 'replace')) > MAX_FILE:
        raise _err('share_too_big')
    try:
        of = _kind(text)
        specs = {}
        if of == 'vehicles':
            text, specs = _police_specs(text)
        found = osh.parse_file(text) if of == 'outfits' else vsh.parse_file(text)
        for i, sp in specs.items():                     # 1.2.7: back on its car, checked as a code's (share_bad_file)
            found[i] = dict(found[i], spec=sp)
            vc.check_car({k: found[i][k] for k in vc.ALL_KEYS if k in found[i]}, 'share_bad_file')
    except fl.FeatureError as e:
        raise _err(str(e) if str(e) in ERRORS else 'share_bad_file', getattr(e, 'detail', None)) from e
    except Exception as e:                              # noqa: BLE001 - untrusted input: never a traceback
        raise _err('share_bad_file', type(e).__name__) from e
    items = [_item(of, x) for x in found]
    return {'kind': 'pack', 'trial': True, 'of': of, 'n': len(items), 'items': items}
