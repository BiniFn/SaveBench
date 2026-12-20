# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
"""0.8.9 Trial: share codes (the owner, 2026-12-10: "we cant add code format codes like him? someone can share with others
in our tool?"). Save Garage's own two formats (Save Garage by NotHGM, GPL-3.0): SG1 outfit codes (engine/sgx/outfitshare.py,
1.57.0 since 2026-12-11: its encode_sg1, as its encode writes SG2) and SGV1 vehicle codes (engine/vehiclecode.py, a port of
1.56.0's vehicleshare.py), so a code made in Save Garage reads here and a code made here reads in Save Garage.

THE SHORT CODES (2026-12-11 Trial). Save Garage 1.57.0 writes SG2-L-/SG2-J- (outfits) and SGV2- (cars), the same outfit or
car in fewer characters (engine/sgx/sharecode2.py, its file, and vehiclecode.decode2, a port). They read here too: what is
in them goes through exactly the checks an SG1 or SGV1 code goes through, and read() gives the same answer for both, the
long code in 'code'. A code of a later version or table set is share_version. outfit_code and car_code keep making the
long codes (every version of both tools reads them) and give the short one beside it ('short'), where it is shorter. An
SGP1-/SGP2-/SGP3- code (a preset of Save Garage's Car Editor Studio: parts for one model, no car) is told by name,
share_preset_code: it is not read here.

NOTHING HERE WRITES A SAVE. read() says what a pasted code holds and what the page can do with it: an outfit goes to the
Outfit editor as its slot target (outfitshare.target; the Outfit editor's own checks and app._oe_guard decide), a car goes
to the phone list as the pick '<catalog id>|x=<parts>' (neon_vehicles.pick_entry: the car's part words only). That pick
does NOT carry the rows under the shared car, its plate or its app name: read() says how many and which ('notCarried').
outfit_code() and car_code() make the code of one outfit or one car of the open save (read only). picks() lists the
ready builds of engine/rims/shared_builds.json.

Codes come from strangers: the text is capped before any work, every refusal is a featurelib.FeatureError (a SaveError)
with one short code (ERRORS), never a traceback.

A PASTED CAR'S PARTS (2026-12-11, the review of 80edcfd; made tighter after the review of this check). The words of a
car code go into a save as the car's parts, and they are a stranger's. Before a code gets a pick, _parts_check asks two
things. Is a word a body part of another car (Save Garage's own rule, vehiclecode.wrong_parts, on the lists engine/sgx
holds)? Is this a car of that model at all: enough words our lists tie to the model, at least one they know for this
model alone, not too many that no table holds?

WHAT THE CHECK CANNOT DO. It stops mistakes and mix-ups, NOT a code forged on purpose by someone who knows the lists.
It cannot tie every word to the model: of 304 real car records of the owner's saves, 215 hold
words that are in no part list for their model (the custom parts: they differ from car to car), so a rule "every word
must be in a list" would refuse most real codes, and Save Garage's import has no such rule either. So these still get a
pick (measured 2026-12-11 on the owner's saves):
  - a real car of the model with a few made-up words next to its parts, as in Save Garage;
  - a real car of the model with another car's parts ADDED, where Save Garage's lists do not name those parts (344 of
    548 such mixes tried; a real car alone holds up to 24 words our lists know for one other model only, so no limit
    tells the two apart);
  - ANY parts list with one word of this model alone put into it, where Save Garage's lists name none of its words:
    the whole build of another catalog car plus one such word (210 of 385 as a Sanchez), or a tiny list (one such
    word and seven the model shares with other cars: 8 words; the smallest real car there has 43). Some of those
    words are liveries, a slot the game shares between cars, so one of them is weak proof of the model. By chance
    it is rare: 26 of 7,796 whole parts lists of other real cars (before the "this model alone" rule 2,594 of them
    passed, and 5,503 of 10,922 whole catalog builds).
What the game does with such a record is not tested. The other way round a real car can be refused: a much changed car
whose own parts our lists do not know gets share_not_this_car (none of 280 real cars there; 3 of them pass only by a
special catalog build of ours). A refusal writes nothing. A ready build of engine/rims/shared_builds.json keeps its pick
whatever the PARTS rules say (the tracker rule and the writer's own check still count): it is ours, and its note says
what is known.

MERGED CARS (2026-12-12 Trial; the owner, on two players' cars whose codes Save Garage refuses: "one guy said it didnt
work for him maybe we can fix them"). Players "merge" parts of other cars onto a car in the game: a Benefactor Schutzen
with parts of three (a Dominator Buggy's bumper, bonnet, exhaust and more, a Windsor2's splitter and spoiler, a Neon's
roof scoops), a Bravado Gauntlet Hellfire with parts of two (a police Buffalo's bull bar and bonnet, a Dominator Buggy's
bumpers, exhaust and roof lights). Their codes hold body parts Save Garage's lists give to other cars only, and its
import refuses them (share_wrong_part). So did this editor, and a few real cars on the owner's saves hold such a part
too (5 of 219 on his 40 newest saves, 2026-12-12). In the OWNER BUILD a car that
passes every other rule ("a car of this model", not too many words in no table) keeps its pick with up to MERGED_MAX
such words, and at most MERGED_SHARE of its words: partsCheck.merged counts them, and the page says what Save Garage
says about the code (its import refuses it). The two cars hold 9 of 184 and 6 of 195. Written into copies of 6 real
saves on this PC, each came back word for word, Save Doctor found nothing new and Save Garage's reader read the saves.
What the game shows is not tested on a PS5: the owner, 2026-12-12, "i want to test first". So the users' and the free
edition's answers stay as before (merged_on: MERGED_USERS, False until he says) and only his own copy merges. More such
parts, or such parts on what is no car of the model, stay share_wrong_part everywhere. The price, where it is on: a
real car with another car's whole build added (a forged code, the second case above) keeps its pick wherever Save
Garage's lists name a few of its parts too (in the test's mix with the real bike: all 463 builds, 227 where it is off).
1.2.7 (2026-12-16): ON FOR EVERY BUILD (MERGED_USERS True; still a Trial). The players' cars of the owner's saves showed
the game keeps such parts after driving and parking (save-format study: the Schutzen above and the Gauntlet Hellfire,
added by our phone list, kept every word after they were spawned). Save Garage 1.60.0 imports such codes too, leaving
out a part whose slot the model lacks; we keep it (MERGED_USERS says why) and name every such part (partsCheck 'others').
"""
import hashlib
import json
import os
import re
import sys

from . import build_kind
from . import money
from . import neon_outfits
from . import neon_vehicles as nv
from . import partscode
from . import vehiclecode as vc
import featurelib as fl
import garage as g
import garagemods as gm
import garmentnames
import outfiteditor as OE
import outfitshare as osh
import sharecode2 as sc2
import vehiclenames as vn
import vehicleshare_data as vd

MAX_TEXT = vc.MAX_CODE * 4             # a pasted text, before anything else is done with it (32,000 characters)
MAX_TRIES = 400                        # readings of a vehicle code wrapped over lines in a chat (shortest first)
MAX_SG2 = 1500                         # characters of an SG2 outfit code: Save Garage 1.57.0's own cap (the longest is 1,331)
MAX_READ = 10                          # codes tried in a text with more than one
MIN_CUT = 10                           # characters after a head that make it a (cut) code there, not a word about codes
WHO = ('lucia', 'jason')               # character index 0 and 1 (neon_outfits' nth, outfiteditor.WHO)
WORN = 'worn'                          # outfit_code's slot for what the character has on
M32 = 0xffffffff
ERRORS = tuple(vc.ERRORS) + ('share_preset_code', 'share_bad_file', 'share_empty_outfit', 'stale_item', 'record_shared',
                             'share_no_record', 'share_unsupported', 'share_edition_car', 'model_held_back', 'garage_layout',
                             'bad_request', 'not_offered')
# a vehicle code in a pasted chat text, found the way outfitshare.candidates finds an outfit code (its spaces, invisible
# characters and phone dashes): SGV<n>- not inside a link or a word, then its pieces over spaces and line breaks
HEAD_V = re.compile('(?<![A-Za-z0-9_/-])SGV' + osh.SPACE + '*(\\d{1,3})' + osh.SPACE + '*-', re.I)
PIECE = re.compile(osh.SPACE + '*([A-Za-z0-9_-]+)')
# a car preset code of Save Garage's Car Editor Studio (1.57.0: SGP1-, SGP2-, SGP3-), told by its head only
HEAD_P = re.compile('(?<![A-Za-z0-9_/-])SGP' + osh.SPACE + '*(\\d{1,3})' + osh.SPACE + '*-', re.I)
# a code set in chat markup: _italic_, __underline__ and ___both___ put underscores right before the head, where the head's
# own rule lets no character of a code stand ('_' is one). Taken out only when the text has no head as it is, and only
# there. What stood before them then stands before the head, so after a letter, a digit, '/' or '-' (a word, a link) the
# head's own rule still makes the text no code. (?<!_): a run of underscores is tried from its first one only. From
# any other one it could never match (the head would have to start with '_'), and trying them all made a pasted run of
# 32,000 underscores take seconds, with the whole editor waiting (second review 2026-12-11).
LEAD = re.compile('(?<!_)_+(?=SG[VP]?' + osh.SPACE + '*\\d{1,3}' + osh.SPACE + '*-)', re.I)
STEM = re.compile(r'[a-z0-9_]{1,48}')


def _err(code, detail=None):
    return fl.FeatureError(code, detail)


def _h(v):
    return '%08x' % (v & M32)


# ---------------------------------------------------------------- reading a pasted code
def _pieces(t, at, cap):
    """The pieces of a code from place `at` of a text on (the runs of its characters over spaces and line breaks): up to
    MAX_TRIES, and none more once they are longer than `cap` together."""
    out, size = [], 0
    while len(out) < MAX_TRIES:
        p = PIECE.match(t, at)
        if not p:
            break
        out.append(p.group(1))
        at, size = p.end(), size + len(p.group(1))
        if size > cap:
            break
    return out


def _vehicle_candidates(text):
    """The ways of reading a vehicle code in a pasted text, shortest first (as outfitshare.candidates for outfit codes):
    from SGV<n>- on, its pieces joined over spaces and line breaks (and without the underscores markdown's __bold__ puts
    after it). None when the text has no SGV head. Of an SGV2 code only the one reading whose checksum adds up, or all
    of it when none does (vehiclecode.first_reading: its checksum costs more to try than SGV1's)."""
    t = osh.DASHES.sub('-', osh.INVISIBLE.sub('', text))
    m = HEAD_V.search(t)
    if not m:
        return None
    head = 'SGV%s-' % m.group(1)
    pieces = _pieces(t, m.end(), vc.MAX_CODE)
    if int(m.group(1)) == vc.VERSION2:
        if sum(map(len, pieces)) > vc.MAX_CODE:
            pieces.pop()                                # _pieces stops at the one that goes past the cap
            if not pieces:
                raise _err('share_too_long')
        return [head + (vc.first_reading(pieces) or ''.join(pieces))]
    out = []
    for k in range(1, len(pieces) + 1):
        c = head + ''.join(pieces[:k])
        for x in (c, c.rstrip('_')):
            if len(x) <= vc.MAX_CODE + len(head) and x not in out:
                out.append(x)
    return out or [head]


def _decode_vehicle(cands):
    """The first reading whose checksum adds up, else the error of the longest (outfitshare.decode's rule). SGV2 since
    2026-12-11; a version after it is vehiclecode.decode's share_version."""
    err = None
    for t in cands:
        m = re.match(r'(?i)SGV(\d{1,3})-', t)
        try:
            return vc.decode2(t) if m and int(m.group(1)) == vc.VERSION2 else vc.decode(t)
        except fl.FeatureError as e:
            if str(e) != 'share_checksum':
                raise
            err = e
    raise err


def _decode_outfit2(flat, m):
    """The outfit of an SG2 code in a text (m: its head there, outfitshare.HEAD): outfitshare.decode's result, read as
    Save Garage 1.57.0's outfitshare reads it. The first reading whose checksum adds up, its pieces joined one after the
    other; nothing can follow a character that is in no SG2 code (a chat's markup)."""
    letter = m.group(2).upper()
    if letter not in osh.WHO:
        raise _err('share_bad_code', 'character')
    data = ''
    for p in _pieces(flat, m.end(), MAX_SG2):
        x = p.rstrip('_')
        if not data and len(x) > MAX_SG2:
            raise _err('share_too_long')
        data += x
        if len(data) > MAX_SG2 or '_' in x:
            break
        try:
            label, flag, kits = sc2.decode_outfit(letter, data)
        except fl.FeatureError as e:
            if str(e) != 'share_checksum':
                raise
            if x != p:
                break
            continue
        osh._check_outfit(kits, label, flag, 'share_bad_code')
        return {'character': osh.WHO[letter], 'label': _h(label), 'flag': flag, 'kits': [[_h(a), _h(b)] for a, b in kits]}
    raise _err('share_checksum')


def _garment(nth, item, names, listed):
    """{item, name, src, listed, known, pic} of one garment: the game's name (garment_names.json), else our list's, else
    Save Garage's garmentnames label, else six.mics.dev's id list (neon_outfits.known_ids). pic: our picture's stem, as the
    Outfits page finds it (neon_outfits.look_of), or None; for the card only (2026-12-11)."""
    h = _h(item)
    name, src = names.get(h), 'game' if names.get(h) else None
    if not name and listed.get(item):
        name, src = listed[item], 'list'
    if not name:
        try:
            lab = garmentnames.label(item)
        except Exception:                        # noqa: BLE001 - display only
            lab = None
        if lab:
            name, src = lab, 'savegarage'
    if not name:
        try:
            k = neon_outfits.known_ids().get(item)
        except Exception:                        # noqa: BLE001 - display only
            k = None
        if k:
            name, src = k[2], 'sixmics'
    try:
        pic = neon_outfits.look_of(nth, [(item, 0)])[0][2]
    except Exception:                            # noqa: BLE001 - display only
        pic = None
    return {'item': h, 'name': name, 'src': src, 'listed': item in listed, 'known': bool(name), 'pic': pic}


def _label_name(label):
    try:
        return OE.BUNDLED_LABELS.get(label) or OE.O.label_name(label)
    except Exception:                            # noqa: BLE001 - display only
        return None


def _outfit_info(o, code):
    nth = WHO.index(o['character'])
    names = money.garment_names()
    try:
        listed = {x['item']: x['name'] for x in neon_outfits.garment_catalog(nth)}
    except Exception:                            # noqa: BLE001 - display only: no list, no names from it
        listed = {}
    kits = []
    for gh, sh in o['kits']:
        x = _garment(nth, int(gh, 16), names, listed)
        x['state'] = sh
        kits.append(x)
    return {'kind': 'outfit', 'trial': True, 'code': code, 'who': o['character'], 'nth': nth, 'label': o['label'],
            'labelName': _label_name(int(o['label'], 16)),
            'flag': o['flag'], 'kits': kits, 'unknown': sum(1 for k in kits if not k['known']),
            'target': osh.target(o)}


_SG = []                                         # [Save Garage's vehicleshare, or None], looked up once


def _sg_module():
    """Save Garage's own vehicleshare when this engine/sgx carries it (its 1.56.0 and later), else None (the 1.52.0
    copy has none; engine/vehiclecode.py is our port of its code format alone). A module that is there but does not
    load (any error) counts as not there, asked once: its verdict is an extra, and read() must not fail for it."""
    if not _SG:
        try:
            import vehicleshare as vs
        except Exception:  # noqa: BLE001 - see the docstring
            vs = None
        _SG.append(vs)
    return _SG[0]


def _sg_verdict(car, vs=None):
    """What Save Garage's own import says about this car (vehicleshare.catalogue_check: an edition or held-back model, a
    tracker, a body part of another model, a row under the car that is no car's): {'refused': its code or None,
    'detail'}. None when it is not known: this engine/sgx has no vehicleshare, or its check itself fails on this car.
    Then nothing is said. Never raises: the car is a stranger's."""
    vs = vs or _sg_module()
    if vs is None:
        return None
    try:
        vs.catalogue_check({k: v for k, v in car.items() if k != 'spec'})   # 1.2.7: 1.57.0's check knows no 'spec' (1.58.0)
    except fl.FeatureError as e:
        d = getattr(e, 'detail', None)
        if str(e) == 'share_edition_car' and not _edition_copy(int(car['model'], 16), items=[int(x[0], 16) for x in car['rows']]):
            return {'refused': None, 'detail': None}     # 1.2.7: Save Garage 1.61.0 (a3a4db66) takes the '90 Elegy
        return {'refused': str(e)[:40], 'detail': str(d)[:60] if d is not None else None}
    except Exception:                            # noqa: BLE001 - their check on a stranger's car: unknown, never a traceback
        return None
    return {'refused': None, 'detail': None}


# ------------------------------------------------------------------------------------------ the parts of a pasted car
# The limits are measured (2026-12-11: 273 real cars of a plain catalog model on the owner's saves, with these lists).
# The fewest words tied to the model: 29 of 141 (21%). The most words in no table at all: 31 of 148 (21%). The smallest
# car: 43 words. The limits sit at about half and double of that, so no real car there comes near them.
TIED_MIN, TIED_SHARE, UNKNOWN_SHARE = 8, 0.10, 0.40
# ONLY_MIN (the review of the check, the same day): the words tied to a model are mostly words many models share, so
# another car's whole parts list passed the two limits above for one model in three. A car of the model holds at least
# one word our lists know for that model ALONE: every one of 280 real cars there does (25 of them exactly one, so the
# limit cannot be 2), and so do the two cars the owner got from strangers (2 and 9). Every plain catalog model has 7 or
# more such words. 0 turns the rule off.
ONLY_MIN = 1
# MERGED CARS (the docstring): the most body parts of other cars a car of the model may hold and keep its pick, in words
# and as a share of its words. The two players' merged cars hold 9 (4.9%) and 6 (3.1%), real cars on the owner's saves 0
# to 2 (5 of 219 on his 40 newest saves hold any); the limits sit at about twice and four times the most seen, so a code stuffed with parts of
# many cars stays refused. They do NOT tell a merge from a forged mix: a real car with another car's whole build added
# holds 0 to 8 such words (engine/test_share_codes.py, the KNOWN LIMIT of part B), and looks just like a merged car
MERGED_MAX, MERGED_SHARE = 16, 0.20
# Who gets merged cars: the owner's own copy (tools\build_editor.ps1 -Kind owner writes OWNER_BUILD = True into its
# build_kind.py; the tree and the users' and free builds say False). MERGED_USERS True gives them to every build.
# 1.2.7 (2026-12-16, the lead: Save Garage's rule since 1.60.0 "for all users, not only the owner build"; still a Trial):
# True. Save Garage 1.60.0 (truckcode-160, vehicleshare.other_parts) keeps such a part where the model has that slot and
# leaves the rest out. We keep every one of them, and name each (partsCheck 'others', with 'noSlot' where Save Garage
# leaves it out): on the 629 real saves of this PC the game KEPT 11 parts of other cars whose slot the model has in no
# list of Save Garage's or ours (a Benefactor Schutzen's bonnet, bumper, exhaust, spoiler, splitter, roof scoops, side
# steps; a Gauntlet Hellfire's bonnet), also after the car was spawned and parked (save-format study, seen_kept.json), so
# "no slot" does not tell which parts the game drops. The limits MERGED_MAX and MERGED_SHARE stay.
MERGED_USERS = True


def merged_on():
    """True where a merged car keeps its pick (MERGED CARS): the owner build, or every build once MERGED_USERS is True.
    Asked at each read, as engine/sgpics.py asks build_kind, so a test can switch it."""
    return MERGED_USERS is True or getattr(build_kind, 'OWNER_BUILD', False) is True


_PARTS = {}


def _tied_words(mh):
    """The words our lists tie to a model: Save Garage's (its mod slots and builds, vehiclecode.own_words) and the parts
    of our own catalog builds of that model."""
    if ('tied', mh) not in _PARTS:
        ws = set(vc.own_words(mh))
        for m in nv.catalog_data()['offer'].values():
            if m.get('hash') == mh:
                ws.update(p & M32 for p in (m.get('build') or {}).get('parts') or ())
        _PARTS[('tied', mh)] = frozenset(ws)
    return _PARTS[('tied', mh)]


def _only_words(mh):
    """The words our lists tie to this model and to no other catalog model."""
    if 'models' not in _PARTS:
        hs = frozenset(h for h in (m.get('hash') for m in nv.catalog_data()['offer'].values()) if isinstance(h, int))
        count = {}
        for h in hs:
            for w in _tied_words(h):
                count[w] = count.get(w, 0) + 1
        _PARTS['count'], _PARTS['models'] = count, hs
    if ('only', mh) not in _PARTS:
        count, here = _PARTS['count'], 1 if mh in _PARTS['models'] else 0
        _PARTS[('only', mh)] = frozenset(w for w in _tied_words(mh) if count.get(w, 0) == here)
    return _PARTS[('only', mh)]


def _known_words():
    """Every word some table of ours holds, for any model: Save Garage's frozen word table of the code format (the
    words of the real cars it was made from), every part of its mod slots and its loose parts, and for every catalog
    model its builds and ours."""
    if 'known' not in _PARTS:
        ws = set(vd.WORDS) | set(gm.LOOSE_SLOT)
        for slots in gm.MODS.values():
            for opts, stock, _ in slots.values():
                ws.update(gm.words(opts))
                ws.update(gm.words(stock))
        for h in {m.get('hash') for m in nv.catalog_data()['offer'].values()}:
            if isinstance(h, int):
                ws.update(_tied_words(h))
        _PARTS['known'] = frozenset(ws)
    return _PARTS['known']


def _ready_parts():
    """{(model, words)} of the ready vehicle builds of engine/rims/shared_builds.json. A code with exactly these parts
    is ours, not a stranger's: it keeps its pick whatever the parts rules say."""
    out = set()
    for x in _builds():
        try:
            if isinstance(x, dict) and x.get('kind') == 'vehicle':
                car = vc.decode(x['code'])
                out.add((car['model'], tuple(car['words'])))
        except (fl.FeatureError, KeyError, TypeError):
            continue
    return out


def _parts_check(car):
    """What the lists say about the part words of a car dict whose model is in the catalog: {'n': its words (plate text
    words left out), 'tied': those our lists tie to the model, 'only': the different ones among them that our lists
    know for this model alone, 'unknown': those in no table at all, 'wrongSg': body parts of other models only by Save
    Garage's lists (what its import refuses, share_wrong_part), 'wrong': those of them that no catalog build of ours
    has on this model either ('detail' is the first), 'merged': how many of those a merged car keeps (MERGED CARS in
    the docstring: 'wrong' when merged_on(), the car passes the other parts rules here and they are no more than
    MERGED_MAX and MERGED_SHARE of the words, else 0; read() may still refuse the code for a reason of its own, a tracker
    word or an edition model, so merged > 0 is no pick by itself), 'refused': None, or why a pasted code gets no pick (share_wrong_part: wrong parts that are
    not a merged car's; share_not_this_car: under TIED_MIN tied words, under TIED_SHARE of the words, or under ONLY_MIN
    of this model alone; share_unknown_parts: over UNKNOWN_SHARE in no table), 'ready': a ready build of ours}."""
    mh = int(car['model'], 16)
    words = [int(w, 16) for w in car['words']]
    ws = [w for w in words if w not in nv.PLATE_TEXT_WORDS]
    tied, known = _tied_words(mh), _known_words()
    # Save Garage's rule on its own lists. A word that a catalog build of ours has on this very model is no wrong part
    # here: our Walton build holds one (609e6d36), so Save Garage's import refuses a code of that Walton, this editor not
    theirs = vc.wrong_parts(mh, words)
    wrong = [w for w in theirs if w not in tied]
    n, k = len(ws), sum(1 for w in ws if w in tied)
    o = len(set(ws) & _only_words(mh))
    u = sum(1 for w in ws if w not in tied and w not in known)
    body = None
    if n:
        body = 'share_not_this_car' if k < TIED_MIN or k < TIED_SHARE * n or o < ONLY_MIN \
            else 'share_unknown_parts' if u > UNKNOWN_SHARE * n else None
    # a merged car: a car of this model with a few body parts of other cars (2026-12-12; the owner build only until he has
    # tried one, merged_on). The reason stays share_wrong_part for any other code with such parts, as before and in Save
    # Garage's order
    merged = len(wrong) if wrong and body is None and len(wrong) <= MERGED_MAX and len(wrong) <= MERGED_SHARE * n \
        and merged_on() else 0
    refused = 'share_wrong_part' if wrong and not merged else body
    # 1.2.7: each part of another car by name (MERGED_USERS): its slot, up to three models it is a part of, and noSlot
    # where Save Garage 1.60.0 leaves it out (vehiclecode.other_parts: no slot of that name on this model)
    kept_, skipped = vc.other_parts(mh, wrong)
    slot_of, no_slot, owners = dict(kept_ + skipped), {w for w, _ in skipped}, vc.body_owners()
    others = [{'word': _h(w), 'slot': slot_of.get(w), 'noSlot': w in no_slot,
               'from': sorted({g.model_label(x) for x in owners.get(w, ()) if x in g.MODELS})[:3]}
              for w in wrong[:MERGED_MAX + 1]]
    return {'n': n, 'tied': k, 'only': o, 'unknown': u, 'wrong': len(wrong), 'wrongSg': len(theirs), 'merged': merged,
            'refused': refused, 'detail': _h(wrong[0]) if wrong else None,
            'ready': (car['model'], tuple(car['words'])) in _ready_parts(), 'others': others}


def _edition_copy(mh, serial=None, slot=None, rec_model=None, items=()):
    """1.2.7, Save Garage a3a4db66 EDITION COPIES (#425; Based on Save Garage by NotHGM, garage.edition_copy): True for an
    edition car Share refuses. The GTA+ Elegy's record names a variant model of its own (0x88093e1b) and shares its
    catalogue model with the normal '90 Elegy Yago gives in the story, so only the copy is refused: by that record model,
    its fixed serial, its slot in the exclusive storage, or (a code, which holds none of these) the edition's kit among its
    rows. The Dominator Buggy and the '55 Stanier name their own model: refused by model, as before. 1.2.6 refused every
    '90 Elegy (83 records on this PC, none of them the GTA+ one)."""
    variant = {m: e['donor']['model'] & M32 for m, e in g.EDITIONS.items() if e.get('donor') and e['donor']['model'] != m}
    if rec_model is not None and rec_model & M32 in variant.values():
        return True
    if mh not in g.EDITIONS:
        return False
    if mh not in variant:
        return True
    e = g.EDITIONS[mh]
    if (serial is not None and serial & M32 == e['serial'] & M32) or (slot is not None and slot & M32 == e['slot'] & M32):
        return True
    return e['kit'] & M32 in {x & M32 for x in items}


def _vehicle_info(car, code):
    mh = int(car['model'], 16)
    mid = nv._model_id(mh)
    m = nv.catalog_data()['offer'].get(mid) if mid else None
    if m is None or m['hash'] != mh:
        raise _err('share_unknown_model', 'this model is not in the editor\'s list')
    words = [int(w, 16) for w in car['words']]
    # 2026-12-18 (Save Garage 1.64.0 by NotHGM, 0173ad7; neon_vehicles BOOST CRASH): a nitrous or KERS boost on the MTL
    # Pumper or the wheelchair crashes the game when it is called. Save Garage refuses such a code; here the car comes
    # without the boost, and notCarried.boost says so
    kept, boost = nv.boost_free(mh, words)
    parts = nv.look_hex(kept)
    pick = '%s|x=%s' % (mid, parts)
    # tracker words and Save Garage's non-spawnable marker word: never into a car (Save Garage's import refuses both,
    # share_tracker; since 2026-12-11 neon_vehicles.look_parts refuses the marker too, and this line gives the reason)
    tracked = any(w in g.TRACKER_WORDS or w == vc.MARKER for w in words)
    # a held-back model or an edition car: Save Garage's import refuses both (model_held_back, share_edition_car), and
    # car_code() below never makes such a code, so one that arrives is hand-made: no pick. In its order, so the reason
    # here is the one Save Garage gives
    # 1.2.7: an edition car by _edition_copy (the GTA+ Elegy only, not the '90 Elegy of the story)
    why = 'model_held_back' if mh in g.HELD_BACK else 'share_edition_car' if _edition_copy(mh, items=[int(x[0], 16) for x in car['rows']]) \
        else 'share_tracker' if tracked else None
    n1, n2 = (int(x, 16) for x in car['name'])
    placeholder = car['plate'] in vc.PLACEHOLDERS
    # a plate text word among the parts stands for a fixed plate the game shows instead of the plate bytes. Every record
    # neon_vehicles writes goes without those words and gets a plate of its own, so that plate is not carried over either
    plate_words = sum(1 for w in words if w in nv.PLATE_TEXT_WORDS)
    # the writer leaves every plate text word out, so a code made of nothing else would give a car with no parts at all (no
    # other pick can do that: builds and saved looks come from real cars): no pick, look_refused (review 2026-12-11)
    entry = nv.pick_entry(pick)
    ok = why is None and len(words) > plate_words and nv.look_parts(parts) is not None and entry is not None \
        and not nv.air_foreign(mh, words)         # 1.1.0: an aircraft in another colour never comes (look_refused)
    twice = ok and entry.get('refused') == 'place_twice'   # 1.2.7: two words of one place (neon_vehicles ONE WORD PER PLACE)
    # the parts of a pasted car (the docstring, _parts_check): body parts of other cars that are not a merged car's, or no
    # car of this model at all -> no pick. Not for a ready build of ours (the lead, 2026-12-11, on the N.O.O.S.E Comet: "leave it as it is
    # for now")
    check = _parts_check(car)
    parts_why = None if check['ready'] else check['refused']
    preset = int(car['preset'], 16)
    # 2.1.13: the preset the writer gives this very pick (a look takes its model's plain preset, the one-off's only with its
    # very part list: neon_vehicles.pick_entry)
    build_preset = (((entry or m).get('build') or {}).get('preset') or 0) & M32
    # 1.2.7 POLICE SPEC (Save Garage 1.58.0): a car shared on its model's police spec. The phone-list writer adds it on the
    # base spec (we never write the police build), so the spec is not carried over; the words are the same either way
    police = car.get('spec') == 'police'
    plain = {k: v for k, v in car.items() if k != 'spec'}
    if police:
        code_v1 = vc.encode(plain)                        # base and baseKey read the SGV1 layout
    else:
        code_v1 = code
    kind, key, fp = vc.base_key(code_v1)
    return {'kind': 'vehicle', 'trial': True, 'code': code, 'model': car['model'], 'id': mid, 'name': nv._name(m),
            'game': nv.game_name(m), 'class': nv._cls(m), 'n': len(words), 'parts': parts,
            'pick': pick if ok and parts_why is None and not twice else None,
            'pickWhy': (parts_why or ('place_twice' if twice else None)) if ok else why or 'look_refused',
            'partsCheck': check, 'saveGarage': _sg_verdict(plain), **({'spec': 'police'} if police else {}),
            'plate': None if placeholder else car['plate'].rstrip(), 'placeholder': placeholder,
            'appName': vn.text(n1, n2), 'preset': car['preset'], 'rows': len(car['rows']),
            'base': vc.code_base(code_v1), 'baseKey': _h(key) if key else None,
            # what the phone-list writer does not carry over from the code (it writes the parts only)
            'notCarried': {'rows': len(car['rows']), 'plate': not placeholder or bool(plate_words), 'plateWords': plate_words,
                           'name': bool(n1 or n2), 'preset': preset != build_preset,
                           # 1.2.7: a Save Garage 1.58+ code of a car on its police spec: the car comes on its normal spec
                           **({'spec': True} if car.get('spec') == 'police' else {}),
                           **({'boost': True} if boost else {})}}     # 2026-12-18: the boost left off (BOOST CRASH)


def read(text):
    """A pasted text -> what it holds (nothing written), the same for the long code (SG1, SGV1) and the short one (SG2, SGV2)
    of one outfit or car: 'code' is always the long one. {'kind': 'outfit', 'who', 'nth', 'label', 'labelName', 'flag',
    'kits': [{item, state, name, src, listed, known}], 'unknown', 'target', 'code', 'trial'} or {'kind': 'vehicle', 'id',
    'name', 'game', 'class', 'model', 'n', 'parts', 'pick', 'pickWhy', 'plate', 'placeholder', 'appName', 'preset',
    'rows', 'base', 'baseKey', 'notCarried': {rows, plate, plateWords, name, preset}, 'partsCheck', 'saveGarage', 'code',
    'trial'}.
    Raises FeatureError. The text may be a whole chat message of up to MAX_TEXT (32,000) characters, the code in chat
    markup (_italic_, __underline__); an outfit code is read from its head on (4,000 characters, outfitshare's own cap).
    pick is None when the car is not added: pickWhy 'model_held_back', 'share_edition_car', 'share_tracker' (a tracker
    word or the non-spawnable marker 41c9fac3), as Save Garage's import refuses them and in its order, 'look_refused'
    (the phone-list writer's own check, or no part would be left: every word is a plate text word), or the parts of the
    car (partsCheck, _parts_check: 'share_wrong_part', 'share_not_this_car', 'share_unknown_parts'; not for a ready
    build of ours). saveGarage: Save Garage's own verdict on the car (_sg_verdict), None when it is not known. A car it
    refuses and this editor still adds (a ready build of ours: the N.O.O.S.E Comet; a word that is on our own catalog
    build of that model: the Walton; a merged car, partsCheck.merged, in the owner build since 2026-12-12) keeps its pick,
    and the page says so.
    A text with more codes than one (review 2026-12-11: a car code won over an outfit code without a word, and a cut code
    stopped the right one after it): the first that can be read, and 'others' (only there when there are any): how many
    other codes stand in the text, a cut one too, but not this same outfit or car again (its long and its short code)."""
    if not isinstance(text, str) or not text.strip():
        raise _err('share_empty')
    if len(text) > MAX_TEXT:
        raise _err('share_too_long')
    hit = partscode.find(text, (HEAD_V, osh.HEAD))             # 2026-12-11: car parts (SGP1, SGP2, SGP3) and no other code:
    if hit is not None:                                        # {'kind': 'parts', ...}, see partscode.info; its own errors
        return partscode.read_at(hit)
    flat = osh.DASHES.sub('-', osh.INVISIBLE.sub('', text))    # as both readers look at it
    if not HEAD_V.search(flat) and not osh.HEAD.search(flat):
        text = flat = LEAD.sub('', flat)         # chat markup before the head; a text with a head is never touched
    heads = sorted((*HEAD_V.finditer(flat), *osh.HEAD.finditer(flat)), key=lambda m: m.start())
    if len(heads) < 2:
        return _read_one(text, flat)
    got, err, others = None, None, 0
    for i, m in enumerate(heads):                # each code ends where the next one starts
        one = flat[m.start():heads[i + 1].start() if i + 1 < len(heads) else len(flat)]
        r = None
        try:
            r = _read_one(one, one) if i < MAX_READ else None
        except fl.FeatureError as e:
            err = err or e
        if r and not got:
            got = r
        elif r:
            others += r['code'] != got['code']
        else:                                    # "SGV2- is new" is a word about codes
            p = PIECE.match(one, m.end() - m.start())
            others += p is not None and len(p.group(1)) >= MIN_CUT
    if not got:
        raise err
    return dict(got, others=others) if others else got


def _read_one(text, flat):
    """read() for a text with one code, or none: its outfit or car. flat: the text as both readers look at it."""
    try:
        cands = _vehicle_candidates(text)
        if cands is not None:                    # an SGV head: a vehicle code (its own errors, never the outfit reader's)
            car = _decode_vehicle(cands)
            return _vehicle_info(car, vc.encode_any(car))      # 1.2.7: a police-spec car's code is SGV2
    except fl.FeatureError as e:
        raise _err(str(e) if str(e) in ERRORS else 'share_bad_code', getattr(e, 'detail', None)) from e
    except Exception as e:                       # noqa: BLE001 - untrusted input: never a traceback
        raise _err('share_bad_code', type(e).__name__) from e
    m = osh.HEAD.search(flat)
    if m is None:
        pre = HEAD_P.search(flat)                # no outfit or car in the text, but a car preset: said by name
        if pre:
            raise _err('share_preset_code', 'SGP%s' % pre.group(1))
    t = text
    if len(t) > osh.MAX_CODE * 4:                # a long chat message: outfitshare.candidates stops at 6,000 (1.57.0) characters,
        t = flat[m.start():m.start() + osh.MAX_CODE * 4] if m else text     # so it gets the text from SG<n>-<letter>- on
    try:
        o = _decode_outfit2(flat, m) if m and int(m.group(1)) == sc2.OUTFIT_VERSION else osh.decode(t)
    except fl.FeatureError as e:
        raise _err(str(e) if str(e) in ERRORS else 'share_bad_code', getattr(e, 'detail', None)) from e
    except Exception as e:                       # noqa: BLE001 - untrusted input: never a traceback
        raise _err('share_bad_code', type(e).__name__) from e
    return _outfit_info(o, osh.encode_sg1(o['character'], o['kits'], o['label'], o['flag']))   # the long code, SG1


# ---------------------------------------------------------------- codes of the open save
def _who(who):
    if isinstance(who, int) and not isinstance(who, bool) and who in (0, 1):
        return WHO[who]
    if isinstance(who, str) and who.strip().lower() in WHO:
        return who.strip().lower()
    if isinstance(who, str) and who.strip() in ('0', '1'):
        return WHO[int(who)]
    raise _err('bad_request', 'character')


def short_outfit(code):
    """The short SG2 code of an SG1 code (2026-12-11), or None. Never one that does not read back to the same outfit."""
    try:
        o = osh.decode(code)
        c = sc2.encode_outfit(osh.LETTER[o['character']], [(int(a, 16), int(b, 16)) for a, b in o['kits']], int(o['label'], 16), o['flag'])
        return c if _decode_outfit2(c, osh.HEAD.search(c)) == o else None
    except Exception:                            # noqa: BLE001 - an extra beside the long code, which is there either way
        return None


def short_car(car):
    """The short SGV2 code of a car dict (2026-12-11), or None. Never one that does not read back to the same car."""
    try:
        c = vc.encode2(car)
        return c if vc.decode2(c) == car else None
    except Exception:                            # noqa: BLE001 - an extra beside the long code, which is there either way
        return None


def _shorter(short, code):
    """`short` when it saves characters, else None (2026-12-11). Letters and digits alone hold a little less per character
    than SGV1's text, so a car with many parts in no table comes out longer: 3 of the 74 cars of 8 real saves, by 5."""
    return short if short and len(short) < len(code) else None


def _worn(b, w):
    """What character w has on in save b, in the shape of outfiteditor.export (2026-12-11). A saved outfit that is worn is
    that outfit place, with its name. Most players wear a look that is in none of the 11 outfit places (12 of the 16
    characters of 8 real saves): it has no name in the save, and a code needs one, so it gets the game's own "Outfit"."""
    c = next(x for x in OE.read(b)['characters'] if x['key'] == w)
    cur = c['current']
    if not cur:
        raise _err('not_offered', 'this outfit cannot be read')
    if any(x['slot'] == cur['slot'] for x in c['slots']):
        return OE.export(b, w, cur['slot'])
    return {'slot': cur['slot'], 'label': '%08x' % OE.GENERIC, 'labelName': 'Outfit', 'flag': 0, 'kits': [[k['id'], k['state']] for k in cur['kits']]}


_NOTHING = {}                          # {who: _nothing's answer}


def _nothing(who):
    """The Outfit editor's own evidence (outfiteditor._Evidence) of a save in which `who` has no piece and has worn none."""
    if who not in _NOTHING:
        t = json.dumps({fl.CODE: {fl.key(OE.SEC): {OE.O.K_PLAYERS: [{'$key': '0x%08x' % OE.ENTRY[who], OE.O.K_OUTFITS: []}]}}}).encode()
        ev = OE._Evidence(t, b'', who)
        ev.inv_ok = True                         # a wardrobe without a row, not one that can't be read
        _NOTHING[who] = ev
    return _NOTHING[who]


def _may_refuse(who, kits):
    """The pieces of an outfit of `who` for which some saves refuse it, so its code does not work for everyone (review
    2026-12-11). By the Outfit editor's own rules on a save where this character has and has worn nothing: a piece it would
    have to have first, or one worn in a way nothing there shows. BASE by the slot rule alone (equip.state_for: every piece
    seen at that slot is BASE) counts too, a save where one is worn another way refuses it. And the pieces this editor never
    adds (app._oe_guard): a story piece, a hideout watch. Measured on the 172 different outfits of 88 real saves, each into
    about 20 others: the 39 without such a piece went into all of them, 132 of the 133 with one were refused by some."""
    ev, never = _nothing(who), money.STORY_GARMENTS | money.LUXURY_WATCHES
    kits = [(int(a, 16), int(b, 16)) for a, b in kits]
    whole, out = OE._whole(ev, 0, kits), []
    for k, st in kits:
        shown = (k, st) in OE.PS5_SEEN[who] or st == ev.family_state(k) \
            or any(st in x for x in (ev.states.get(k, ()), ev.story_states.get(k, ()), ev.game_states(k), ev.kind_states(k)))
        if k in never or not shown or ev.garment(k, st, whole=k in whole):
            out.append(_h(k))
    return out


def outfit_code(b, who, slot):
    """{'code', 'short', 'who', 'nth', 'slot', 'label', 'labelName', 'flag', 'kits', 'mayRefuse'} of outfit slot `slot` (8 hex,
    or WORN: what the character has on) of character `who` ('lucia'/'jason' or 0/1) in save b, read through Save Garage's
    outfiteditor.export. 'code' is the SG1 code, 'short' the SG2 code of the same outfit (None when it is not shorter).
    'mayRefuse': [{item, name}], the pieces for which some saves refuse this outfit (_may_refuse).
    An empty slot: share_empty_outfit."""
    w = _who(who)
    worn = slot == WORN
    if not worn and (not isinstance(slot, str) or not re.fullmatch(r'(?:0x)?[0-9a-fA-F]{8}', slot.strip())):
        raise _err('bad_request', 'slot')
    try:
        x = _worn(b, w) if worn else OE.export(b, w, slot.strip())
    except fl.FeatureError:
        raise
    except money.SaveError as e:
        raise _err('not_offered', str(e)) from e
    except (KeyError, IndexError, TypeError, ValueError, AttributeError) as e:
        raise _err('not_offered', 'this outfit cannot be read') from e
    if not x['kits']:
        raise _err('share_empty_outfit')
    try:
        code = osh.encode_sg1(w, x['kits'], x['label'], x['flag'])   # 1.57.0's encode writes SG2: that one is 'short'
    except fl.FeatureError as e:
        raise _err('share_unsupported', getattr(e, 'detail', None) or 'outfit') from e
    no = _may_refuse(w, x['kits'])
    named = _outfit_info(osh.decode(code), code)['kits'] if no else []
    return {'code': code, 'short': _shorter(short_outfit(code), code), 'who': w, 'nth': WHO.index(w), 'slot': x['slot'],
            'label': x['label'], 'labelName': x.get('labelName'), 'flag': x['flag'], 'kits': x['kits'], 'length': len(code), 'trial': True,
            'mayRefuse': [{'item': k['item'], 'name': k['name']} for k in named if k['item'] in no]}


def _below(st, guid):
    """How many rows (any list) hang under the row with this guid, all levels down."""
    t = nv._tree(st)
    if '_share_at' not in st:
        at = {}
        for i, x in enumerate(t['parents']):
            at.setdefault(x, []).append(i)
        guids = {lk: money._data((st['invs'][0].get(lk) or {}).get(money.K_GUID)) for lk in money.LISTS}
        st['_share_at'] = (at, guids)
    at, guids = st['_share_at']
    n, seen, stack = 0, set(), [guid]
    while stack:
        gu = stack.pop()
        if gu in seen:
            continue
        seen.add(gu)
        for i in at.get(gu, ()):
            for lk, r in t['under'].get(i, ()):
                n += 1
                if 0 <= r < len(guids[lk]):
                    stack.append(guids[lk][r])
    return n


def car_code(b, key):
    """The SGV1 code of the car with record key `key` (8 hex) in save b, cleaned as Save Garage's export cleans it
    (vehicleshare.export): tracker words, the non-spawnable marker word, the plate_text words when the record holds its
    own plate, tracker rows and the trunk's cargo left out. {'code', 'short' (the SGV2 code of the same car, None when it is
    not shorter), 'car', 'key', 'model', 'id', 'name', 'plate', 'appName', 'length', 'base', 'dropped': {trackerWords,
    marker, plateWords, trackerRows, cargoRows}, 'pickWhy' and 'saveGarage': what read() says of this very code (review
    2026-12-11: why this editor does not add the car, None when it does; Save Garage's verdict)}. Refuses:
    bad_request, garage_layout, stale_item, record_shared, share_no_record, share_unknown_model, model_held_back,
    share_edition_car, share_unsupported ('record', 'plate', 'rows')."""
    k = nv._hex8(key.strip()) if isinstance(key, str) else None
    if not k:
        raise _err('bad_request', 'key')
    try:
        _, secs, _, _, _, i_inv, i_veh = nv._sections(b)
        st = nv._state(secs[i_inv], secs[i_veh])
    except (money.SaveError, KeyError, IndexError, TypeError, ValueError):
        raise _err('garage_layout')
    if st.get('why') == 'layout' or not st.get('cols'):
        raise _err('garage_layout')
    rows = [r for r in range(st['rows']) if st['row_keys'][r] == k]
    if not rows:
        raise _err('stale_item')
    if len(rows) > 1:
        raise _err('record_shared')
    r = rows[0]
    hits = [x for x in st['recs'] if x['key'] == k]
    if len(hits) > 1:
        raise _err('record_shared')
    if not hits:
        raise _err('share_no_record')
    rec = hits[0]
    raw = rec['blob']
    if not rec['sound']:
        raise _err('share_unsupported', 'record')
    mh = rec['model']
    m = g.MODELS.get(mh)
    mid = nv._model_id(mh)
    if m is None or mid is None:
        raise _err('share_unknown_model')
    if mh in g.HELD_BACK:
        raise _err('model_held_back')
    if _edition_copy(mh, st['cols']['serial'][r], st['cols']['slot'][r], mh):   # 1.2.7: the GTA+ Elegy, not the '90 one
        raise _err('share_edition_car')
    words, plate = g.record_words(raw), g.record_plate(raw)
    if words is None or plate is None:
        raise _err('share_unsupported', 'record')
    p8 = plate[2].decode('latin-1')
    if p8 not in vc.PLACEHOLDERS:
        p8 = p8.rstrip('\x00').ljust(8)
        if not vc._plate_ok(p8):
            raise _err('share_unsupported', 'plate')
    held = p8 not in vc.PLACEHOLDERS                     # the record holds the car's plate: the plate_text word goes
    dropped = {'trackerWords': 0, 'marker': 0, 'plateWords': 0, 'trackerRows': 0, 'cargoRows': 0}
    keep = []
    for w in words:
        if w in g.TRACKER_WORDS:
            dropped['trackerWords'] += 1
        elif w == vc.MARKER:
            dropped['marker'] += 1
        elif held and w in nv.PLATE_TEXT_WORDS:
            dropped['plateWords'] += 1
        else:
            keep.append(w)
    tslot = g.J('slotid_vmod_%s_base_tracker' % m['name']) & M32 if m['name'] else None
    _idx, kids = nv._rows_under(st, r)
    if kids is None:
        raise _err('share_unsupported', 'rows')
    out_rows = []
    for item, slot, qty, flag, guid, _x in sorted(kids, key=lambda c: c[4]):
        below = _below(st, guid)
        if item in g.TRACKER_ITEMS or slot == tslot:
            dropped['trackerRows'] += 1
            if below:
                raise _err('share_unsupported', 'rows')
            continue
        if below:
            if slot != g.S_TRUNK:
                raise _err('share_unsupported', 'rows')
            dropped['cargoRows'] += below               # bags and what is in them: the trunk's cargo, not the car
        if not isinstance(qty, int) or isinstance(qty, bool):
            raise _err('share_unsupported', 'rows')
        out_rows.append([_h(item), _h(slot), bool(flag), int(qty)])
    cols = st['cols']
    car = {'model': _h(mh), 'preset': _h(cols['preset'][r]), 'name': [_h(cols['nick1'][r]), _h(cols['nick2'][r])],
           'plate': p8, 'words': [_h(w) for w in keep], 'rows': out_rows}
    if mh in g.POLICE_SPEC and rec.get('spec') is not None and rec['spec'] & M32 == g.POLICE_SPEC[mh] & M32:
        car['spec'] = 'police'                          # 1.2.7 (Save Garage 1.58.0): the record is on its police spec
    if any(x != '00000000' and int(x, 16) not in vn.BY_HASH for x in car['name']):
        car['name'] = ['00000000', '00000000']          # a name value the game's lists don't have: not shared
    car = vc.check_car(car, 'share_unsupported')
    code = vc.encode_any(car)
    try:
        says = _vehicle_info(car, code)
    except fl.FeatureError as e:                        # a model the car list does not offer: this editor cannot read it
        says = {'pickWhy': str(e), 'saveGarage': _sg_verdict({k: v for k, v in car.items() if k != 'spec'})}
    off = nv.catalog_data()['offer'].get(mid)
    return {'code': code, 'short': _shorter(short_car(car), code), 'car': car, 'key': _h(k), 'model': _h(mh), 'id': mid,
            'name': nv._name(off) if off else mid, 'plate': None if p8 in vc.PLACEHOLDERS else p8.rstrip(),
            'appName': vn.text(cols['nick1'][r], cols['nick2'][r]), 'length': len(code),
            'base': vc.code_base(vc.encode({k: v for k, v in car.items() if k != 'spec'})),     # 1.2.7: SGV1's layout
            'dropped': dropped, 'trial': True, 'pickWhy': says['pickWhy'], 'saveGarage': says['saveGarage'],
            'spec': car.get('spec')}


# ---------------------------------------------------------------- the ready builds (engine/rims/shared_builds.json)
def _engine_dir():
    base = getattr(sys, '_MEIPASS', None)
    return os.path.join(base, 'engine') if base else os.path.dirname(os.path.abspath(__file__))


def _builds():
    try:
        with open(os.path.join(_engine_dir(), 'rims', 'shared_builds.json'), encoding='utf-8') as f:
            rows = json.load(f)['builds']
        return rows if isinstance(rows, list) else []
    except (OSError, ValueError, KeyError, TypeError):
        return []


def pic_sha(stem):
    """The sha256 a shared build's picture must have (GET /pic/share/<stem>.webp), or None."""
    if not isinstance(stem, str) or not STEM.fullmatch(stem):
        return None
    for x in _builds():
        if isinstance(x, dict) and x.get('pic') == stem and isinstance(x.get('pic_sha256'), str) \
                and re.fullmatch(r'[0-9a-f]{64}', x['pic_sha256']):
            return x['pic_sha256']
    return None


def pic_bytes(stem):
    """The picture's bytes when its sha256 is the one shared_builds.json names, else None."""
    h = pic_sha(stem)
    if not h:
        return None
    try:
        with open(os.path.join(_engine_dir(), 'rims', 'shared', stem + '.webp'), 'rb') as f:
            data = f.read()
    except OSError:
        return None
    return data if hashlib.sha256(data).hexdigest() == h else None


def picks():
    """[{id, kind, name, note, trial, pic (stem or None), code, read (read(code)) or problem (its error code)}] of
    engine/rims/shared_builds.json, in the file's order; an entry that is not the known shape is left out."""
    out = []
    for x in _builds():
        try:
            if not isinstance(x, dict) or not STEM.fullmatch(x['id']) or x.get('kind') not in ('vehicle', 'outfit') \
                    or not isinstance(x.get('code'), str) or not isinstance(x.get('name'), str):
                continue
            e = {'id': x['id'], 'kind': x['kind'], 'name': x['name'].strip()[:60], 'note': str(x.get('note') or '')[:400],
                 'trial': bool(x.get('trial', True)), 'pic': x['pic'] if pic_sha(x.get('pic')) else None,
                 'code': x['code'], 'source': x.get('source') if isinstance(x.get('source'), dict) else None}
        except (KeyError, TypeError):
            continue
        try:
            e['read'] = read(x['code'])
            e['problem'] = None
        except fl.FeatureError as err:
            e['read'], e['problem'] = None, str(err)
        out.append(e)
    return out
