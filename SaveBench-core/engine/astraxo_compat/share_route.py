# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
# GPL-3.0 with the additional terms in NOTICE.md: whoever copies this keeps these two lines.
"""2.1.8 Trial, "Paste a code" and "Share" (the owner, 2026-12-18: sharing codes must be easy and premium; ONE paste box from
everywhere: the user pastes anyone's code, the app says what it is and ONE button puts it where it belongs). This module is the
"what is it, and where does it go" of that box. It reads; NOTHING HERE WRITES A SAVE. Every code is read by the reader that
reads it today (nothing new reads a share code), and every answer names the existing, tested writer the page hands it to:

  kind      what was pasted                                go (and 'also')        the writer (page side)
  outfit    an outfit code (SG2-/SG1- of Save Garage)     outfits (also wear)    Share codes' Add: a free outfit place through the
                                                                                 Outfit editor (/api/share_apply), or "Wear it now"
  pieces    a list of clothing ids (2 or more, the same   outfits (also wear)    the same, with the long code lookcodes.kits_code
            character)                                                           makes of them ('read': sharecodes.read's answer)
  piece     one clothing id (six.mics.dev's "Item ids")   wardrobe (also wear)   the Clothes page's own pick, or "Wear it now"
  car       a car code (SGV2-/SGV1-)                      cars                   Share codes' Add: the Scooter Bros list
  parts     a car parts code (SGP3-/SGP2-/SGP1-)          parts                  the car open in the Car Editor, else the Share
                                                                                 codes page's "Put on this car"
  look      a look: our AXNPC1- code, or a list of ids    characters             Characters: the card it IS (npc_ids.match
            that holds a face, hair or body                                      'same'), else the look from ids (characters.apply)
  body      a body code (SGBODY1-, our AXBODY1-)          body                   the Body Editor's "Use a body code"
  item      one id that is no clothing (a weapon, a car,  weapons / vehicles /   that page (it shows; the user adds)
            hair, make-up, a tattoo)                      styles / tattoos / ''
  unknown   ids no list here knows                        create / lookbuilder   Create's "Add clothing by item ID" or Build from
                                                                                 IDs: both have Use anyway (Trial)
  bad       nothing we can read                           ''                     none: 'problem' says why

detect(b, text, who=None, looks=True) -> {'kind': 'paste', 'trial': True, 'n', 'more', 'items': [item, ...]}
  b      the open save's bytes (the id lookups ask it what the character owns, as Create does); None: no save (then one
         clothing id is looked up without it: its kind and body only)
  who    0 / 1: the character the page shows now, the first choice when an id fits both
  looks  whether the Characters category is on in this build (app.money_policy 'characters'); off: a look is told, never offered
  item   {'kind', 'who' (0, 1 or None), 'name' (the text's own name for it, else the code's), 'n' (pieces or parts), 'go', 'also',
          'code' (what the writer takes: the long outfit code, the car, parts or body code, the AXNPC1 code), 'read' (the reader's
          own answer: sharecodes.read, item_id.lookup, npc_ids.read ...), 'problem' ('' or why it cannot go in), 'detail'}
  The text is a stranger's: it is capped before any work (sharecodes.MAX_TEXT), and every refusal is a code, never a traceback.

AXNPC1, OUR LOOK CODE (made in the Look builder, ui/look-builder.js npcMake / npcRead; ported here so the engine can tell a pasted
look and check it): after 'AXNPC1-' bits, highest first, 5 a letter in Crockford's base 32 (no I, L, O, U; small letters and
I/L/O read as 1/1/0), groups of 4 with '-':  2 for whom (1 Lucia, 2 Jason), 1 a name follows, 1 with its clothes; then for face,
hair, body and clothes: 7 how many, then per piece 32 its id, 1 a state follows (else base), 32 the state; the name: 5 its length
in UTF-8 bytes less one (1..32), the bytes; zeros to a whole letter; 15 a check sum (CRC-15, 0x4599, start 0x7fff).
card_code(who, look) gives a Characters card as such a code: pasted, npc_ids.match says it IS that card, and the card goes in.

car_parts(b, key=None, pick=None): the parts of one car (an own car by its record key, or a Car Editor build by its pick), each
with a parts code of its own (one part), and the code of them all: "each piece its own code, and Copy all" for cars.
"""
import re

from . import lookcodes
from . import npc_ids
from . import partscode
from . import sharecodes
from . import sharescan
import featurelib as fl

WHO = ('lucia', 'jason')
BASE = '44e21c90'
MAX_ITEMS = 12                         # cards of one paste (Share codes' own list takes more: Add all)
ABC = '0123456789ABCDEFGHJKMNPQRSTVWXYZ'
NPC_GROUPS = ('face', 'hair', 'body', 'outfit')
NPC_MAX = {'face': 64, 'hair': 64, 'body': 64, 'outfit': 24}       # ui/look-builder.js NPC_MAX
CODE_MAX = 4000                        # characters of an AXNPC code read (ui/look-builder.js CODE_MAX)
NAME_MAX = 40
AX_HEAD = re.compile(r'(?<![A-Za-z0-9_/-])AXNPC(\d{1,3})-', re.I)
AX_CODE = re.compile(r'AXNPC(\d{1,3})-([0-9A-Za-z-]+)', re.I)
HEX8 = re.compile(r'[0-9a-f]{8}')
# where the page opens an id that is no clothing (item_id.not_clothing's kinds)
ITEM_GO = {'weapon': 'weapons', 'vehicle': 'vehicles', 'hair': 'styles', 'makeup': 'styles', 'tattoo': 'tattoos'}
ERRORS = ('share_empty', 'share_too_long', 'share_not_code', 'share_checksum', 'share_bad_code', 'share_version', 'bad_request',
          'looks_off', 'npc_refused', 'other_body', 'not_clothing', 'unknown_id', 'ids_none', 'share_no_parts')


def _err(code, detail=None):
    return fl.FeatureError(code, detail)


# ---------------------------------------------------------------- AXNPC1, our look code
def _crc15(bits):
    c = 0x7fff
    for x in bits:
        t = ((c >> 14) & 1) ^ x
        c = (c << 1) & 0x7fff
        if t:
            c ^= 0x4599
    return c


def _clean_name(s):
    """The name as the Look builder keeps it (cleanNpc): no control characters or angle brackets, one space, 40 characters."""
    s = re.sub(r'[\x00-\x1f\x7f<>]', ' ', s if isinstance(s, str) else '')
    return re.sub(r'\s+', ' ', s).strip()[:NAME_MAX]


def _utf8(name):
    """At most 32 bytes of the name, never half a character (ui/look-builder.js utf8)."""
    out = b''
    for ch in name:
        e = ch.encode('utf-8')
        if len(out) + len(e) > 32:
            break
        out += e
    return out


def npc_encode(who, npc, dressed=False):
    """The AXNPC1 code of a look {'face', 'hair', 'body', 'outfit': [[id, state]], 'name'} for who ('lucia' / 'jason'), exactly
    as the Look builder writes it (npcMake). Raises bad_request for a look of another shape."""
    if who not in WHO or not isinstance(npc, dict):
        raise _err('bad_request', 'who')
    bits = []

    def put(x, k):
        bits.extend((x >> i) & 1 for i in range(k - 1, -1, -1))

    name = _utf8(_clean_name(npc.get('name')))
    put(WHO.index(who) + 1, 2)
    put(1 if name else 0, 1)
    put(1 if dressed else 0, 1)
    for g in NPC_GROUPS:
        lst = npc.get(g) or []
        if not isinstance(lst, (list, tuple)) or len(lst) > NPC_MAX[g]:
            raise _err('bad_request', g)
        put(len(lst), 7)
        for x in lst:
            if not (isinstance(x, (list, tuple)) and len(x) == 2 and all(isinstance(y, str) and HEX8.fullmatch(y) for y in x)):
                raise _err('bad_request', g)
            put(int(x[0], 16), 32)
            put(0 if x[1] == BASE else 1, 1)
            if x[1] != BASE:
                put(int(x[1], 16), 32)
    if name:
        put(len(name) - 1, 5)
        for x in name:
            put(x, 8)
    while len(bits) % 5:
        bits.append(0)
    put(_crc15(bits), 15)
    t = ''.join(ABC[int(''.join(map(str, bits[i:i + 5])), 2)] for i in range(0, len(bits), 5))
    return 'AXNPC1-' + '-'.join(t[i:i + 4] for i in range(0, len(t), 4))


def npc_decode(text):
    """An AXNPC code in a text -> {'who': 'lucia' | 'jason', 'dressed', 'npc': {'name', 'face', 'hair', 'body', 'outfit'}}, read
    as strictly as the Look builder reads it (npcRead). Refusals: share_not_code (none in the text), share_version (not 1),
    share_checksum (a letter typed wrong), share_bad_code."""
    if not isinstance(text, str):
        raise _err('share_not_code')
    m = AX_CODE.search(text[:CODE_MAX])
    if not m:
        raise _err('share_not_code')
    if m.group(1) != '1':
        raise _err('share_version', 'AXNPC%s' % m.group(1))
    s = m.group(2).upper().replace('-', '').replace('O', '0').replace('I', '1').replace('L', '1')
    bits = []
    for ch in s:
        v = ABC.find(ch)
        if v < 0:
            raise _err('share_bad_code', 'letter')
        bits.extend((v >> i) & 1 for i in range(4, -1, -1))
    if len(bits) < 45:
        raise _err('share_bad_code', 'short')
    body = bits[:-15]
    if int(''.join(map(str, bits[-15:])), 2) != _crc15(body):
        raise _err('share_checksum')
    at = [0]

    def get(k):
        if at[0] + k > len(body):
            raise _err('share_bad_code', 'short')
        v = int(''.join(map(str, body[at[0]:at[0] + k])), 2) if k else 0
        at[0] += k
        return v

    who, named, dressed = get(2), get(1), get(1)
    if who not in (1, 2):
        raise _err('share_bad_code', 'who')
    npc = {'name': ''}
    for g in NPC_GROUPS:
        k, lst = get(7), []
        if k > NPC_MAX[g]:
            raise _err('share_bad_code', g)
        for _ in range(k):
            kid = '%08x' % get(32)
            lst.append([kid, '%08x' % get(32) if get(1) else BASE])
        npc[g] = lst
    if named:
        raw = bytes(get(8) for _ in range(get(5) + 1))
        try:
            npc['name'] = _clean_name(raw.decode('utf-8'))
        except UnicodeDecodeError:
            raise _err('share_bad_code', 'name')
    while at[0] < len(body):
        if len(body) - at[0] >= 5 or get(1):
            raise _err('share_bad_code', 'left')
    return {'who': WHO[who - 1], 'dressed': bool(dressed), 'npc': npc}


def card_code(who, look):
    """/api/share_card_code {who, look}: a look of our Characters page as an AXNPC1 code (no save is read): {'code', 'who',
    'look', 'name', 'n', 'dressed', 'pieces': [{'id', 'group'}], 'trial'}. Its face, hair and body are the card's, its clothes
    the card's outfit (when there are 24 or fewer: an AXNPC1 code holds no more). Pasted, npc_ids.match says it is that very card
    ('same'), so the card goes in, through the Characters writer. Refusals: bad_request (who), not_in_catalog (no such card)."""
    from . import characters as CH
    if who not in WHO:
        raise _err('bad_request', 'who')
    inv = WHO.index(who)
    if not isinstance(look, str) or not any(x['id'] == look and x['inv'] == inv for x in CH.looks()):
        raise _err('not_in_catalog', 'look')
    p = CH._preset(inv, look)
    npc = {g: [[k, s] for k, s in p.get(g) or ()] for g in ('face', 'hair', 'body')}
    out = [[k, s] for k, s in p.get('outfit') or ()]
    dressed = 0 < len(out) <= NPC_MAX['outfit']
    npc['outfit'] = out if dressed else []
    npc['name'] = CH._NAMES.get((inv, look)) or look
    code = npc_encode(who, npc, dressed)
    pieces = [{'id': k, 'group': g, 'name': npc_ids.piece(who, k).get('name') or ''} for g in NPC_GROUPS for k, _ in npc[g]]
    return {'code': code, 'who': who, 'look': look, 'name': npc['name'], 'n': len(pieces), 'dressed': dressed,
            'pieces': pieces, 'trial': True}


# ---------------------------------------------------------------- what a pasted text is
def _item(kind, **x):
    out = {'kind': kind, 'who': None, 'name': '', 'n': 0, 'go': '', 'also': '', 'code': '', 'read': None, 'problem': '',
           'detail': ''}
    out.update(x)
    return out


def _nth(who):
    return who if who in (0, 1) else None


def _from_scan(x, looks):
    """One item of sharescan.scan -> a paste item."""
    r, title, kind = x.get('read') or {}, (x.get('title') or '').strip(), x.get('kind')
    if kind == 'outfit':
        n = 1 if r.get('nth') == 1 or r.get('who') == 'jason' else 0
        own = r.get('labelName') if r.get('label') and r.get('label') != lookcodes.GENERIC else ''
        return _item('outfit', who=n, name=title or own or '', n=len(r.get('kits') or ()), go='outfits', also='wear',
                     code=r.get('code') or x.get('code'), read=r)
    if kind == 'vehicle':
        return _item('car', name=title or r.get('game') or r.get('name') or '', n=int(r.get('n') or 0), go='cars' if r.get('pick') else '',
                     code=r.get('code') or x.get('code'), read=r, problem='' if r.get('pick') else str(r.get('pickWhy') or 'share_unsupported'))
    if kind == 'parts':
        return _item('parts', name=title or r.get('name') or '', n=int(r.get('n') or 0), go='parts', code=r.get('code') or x.get('code'), read=r)
    if kind == 'body':                                   # the Body Editor reads and checks it (ui/body-share.js)
        return _item('body', name=title, go='body', code=x.get('code') or '', read={'format': x.get('format')})
    return _item('bad', name=title, code=x.get('code') or '', problem=str(x.get('problem') or 'share_bad_code'), detail=str(x.get('detail') or ''))


def _look(who, npc, dressed, name, code, looks):
    """A look (from an AXNPC1 code or a list of ids) for who: the card it is, or the look from ids, or why it cannot go in."""
    look = {g: [tuple(y) for y in npc.get(g) or ()] for g in NPC_GROUPS}
    m = npc_ids.match(who, look)
    same = m['id'] if m and m.get('same') else None
    n = sum(len(look[g]) for g in NPC_GROUPS)
    read = {'match': m, 'npc': {g: [list(y) for y in look[g]] for g in NPC_GROUPS}, 'card': same, 'dressed': bool(dressed)}
    it = _item('look', who=WHO.index(who), name=name or (m['name'] if same else ''), n=n, go='characters', code=code, read=read)
    if not looks:
        return dict(it, go='', problem='looks_off')
    if same:
        return it
    try:
        npc_ids.custom(who, dict(read['npc'], name=name or 'NPC'))
    except npc_ids.NpcError as e:
        return dict(it, go='lookbuilder', problem='npc_refused', detail=str(e.detail or e.code)[:120])
    return it


def _axnpc(text, title, looks):
    try:
        d = npc_decode(text)
    except fl.FeatureError as e:
        return _item('bad', name=title, problem=str(e), detail=str(getattr(e, 'detail', '') or ''))
    code = npc_encode(d['who'], d['npc'], d['dressed'])            # the clean code (the same one, read back)
    return _look(d['who'], d['npc'], d['dressed'], title or d['npc'].get('name') or '', code, looks)


def _ax_codes(flat, pos):
    """[(where in the pasted text, title, code text)] of the AXNPC codes in a text (flat: as sharescan looks at it, pos: where
    each of its characters stands in the pasted text), each with the name on its line before it (as sharescan names a code)."""
    out = []
    for m in AX_HEAD.finditer(flat):
        line_start = flat.rfind('\n', 0, m.start()) + 1
        title = sharescan.clean(flat[line_start:m.start()]) if m.start() > line_start else ''
        out.append((pos[m.start()] if m.start() < len(pos) else m.start(), title, flat[m.start():m.start() + CODE_MAX]))
    return out


def _one_id(b, kit, who):
    """One id: a clothing piece (for the character whose body it fits), or what else it is."""
    from . import item_id
    if b is None:
        return _item('unknown', name='', code='0x' + kit.upper(), go='create', problem='unknown_id', read={'id': kit})
    tries = [who] if who in (0, 1) else []
    tries += [n for n in (0, 1) if n not in tries]
    got = [(n, item_id.lookup(b, n, kit)) for n in tries]
    ok = [(n, r) for n, r in got if r['ok']]
    if ok:
        n, r = ok[0]
        return _item('piece', who=n, name=r.get('name') or '', n=1, go='wardrobe', also='wear', code='0x' + kit.upper(), read=r)
    n, r = got[0]
    if r['why'] == 'not_clothing':
        return _item('item', name=r.get('name') or '', code='0x' + kit.upper(), go=ITEM_GO.get(r.get('kind'), ''), read=r,
                     problem='not_clothing', detail=str(r.get('kind') or ''))
    if r['why'] == 'other_body':                         # made for the other character: told by that character's answer
        made = WHO.index(r['made']) if r.get('made') in WHO else 1 - n
        r2 = dict(got)[made]
        return _item('piece', who=made, name=r2.get('name') or r.get('name') or '', n=1, go='', code='0x' + kit.upper(), read=r2,
                     problem=str(r2.get('why') or 'other_body'))
    if r['why'] == 'unknown_id':                         # nobody knows it: Create's ID box has Use anyway (Trial)
        part = npc_ids.piece(WHO[n], kit)
        if part.get('cat') in ('face', 'hair', 'body') and part.get('ok'):
            return _item('item', who=n, name=part.get('name') or '', code='0x' + kit.upper(), go='lookbuilder', read=part,
                         problem='look_part', detail=part.get('cat'))
        return _item('unknown', who=n, code='0x' + kit.upper(), go='create', read=r, problem='unknown_id')
    return _item('piece', who=n, name=r.get('name') or '', n=1, go='create', code='0x' + kit.upper(), read=r,
                 problem=str(r.get('why') or 'not_offered'))


def _id_list(b, text, ids, who, looks, title):
    """Two or more ids: a look (a face, hair or body among them) or clothes, for the character they fit better."""
    order = [who] if who in (0, 1) else []
    order += [n for n in (0, 1) if n not in order]
    best = None
    for n in order:
        r = npc_ids.read(WHO[n], text)
        ok = [x for x in r['pieces'] if x['ok']]
        score = (len(ok), -sum(1 for x in r['pieces'] if x.get('why') == 'other'))
        if best is None or score > best[0]:
            best = (score, n, r)
    _, n, r = best
    ok = [x for x in r['pieces'] if x['ok']]
    if not ok:
        unknown = sum(1 for x in r['pieces'] if x.get('why') == 'unknown')
        return _item('unknown', who=n, name=title, n=len(ids), go='lookbuilder' if looks else 'create', code=text.strip()[:2000],
                     read={'pieces': r['pieces']}, problem='ids_none', detail=str(unknown))
    if any(x['cat'] in ('face', 'hair', 'body') for x in ok):
        it = _look(WHO[n], r['npc'], bool(r['npc'].get('outfit')), title, '', looks)
        it['read'] = dict(it['read'], pieces=r['pieces'], problems=r['problems'])
        it['code'] = text.strip()[:2000]
        if r['problems'] and not it['read'].get('card'):
            it.update(go='lookbuilder', problem='npc_refused', detail=','.join(r['problems'])[:120])
        return it
    kits = [[x['id'], x.get('state') or BASE] for x in ok][:60]
    try:
        long = lookcodes.kits_code(WHO[n], kits)['code']
        rd = sharecodes.read(long)
    except fl.FeatureError as e:
        return _item('pieces', who=n, name=title, n=len(kits), go='', code=text.strip()[:2000], problem=str(e))
    return _item('pieces', who=n, name=title, n=len(kits), go='outfits', also='wear', code=rd['code'], read=dict(rd, left=len(ids) - len(kits)))


def detect(b, text, who=None, looks=True):
    """What a pasted text is, and where each thing in it goes (the module text). Nothing written."""
    if not isinstance(text, str) or not text.strip():
        raise _err('share_empty')
    if len(text) > sharecodes.MAX_TEXT:
        raise _err('share_too_long')
    who = _nth(who)
    flat, pos = sharescan._flat(text)
    items, more = [], 0                                  # items: (where in the text, item), in the text's order at the end
    ax = _ax_codes(flat, pos)
    if sharescan.ANY_HEAD.search(flat):
        got = sharescan.scan(text)
        items += [(int(x.get('at') or 0), _from_scan(x, looks)) for x in got['items']]
        more = int(got.get('more') or 0)
    elif not ax:
        try:
            ids = npc_ids.parse(text)
        except npc_ids.NpcError:
            ids = []
        if len(ids) == 1:
            items.append((0, _one_id(b, ids[0][0], who)))
        elif ids:
            title = ''
            first = text.strip().splitlines()[0] if text.strip() else ''
            if first and not HEX8.search(first.lower()):
                title = sharescan.clean(first)
            items.append((0, _id_list(b, text, ids, who, looks, title)))
    for at, title, code in ax:
        items.append((at, _axnpc(code, title, looks)))
    items = [x for _, x in sorted(items, key=lambda y: y[0])]
    if not items:
        items.append(_item('bad', problem='share_not_code'))
    more += max(0, len(items) - MAX_ITEMS)
    return {'kind': 'paste', 'trial': True, 'n': min(len(items), MAX_ITEMS), 'more': more, 'items': items[:MAX_ITEMS]}


# ---------------------------------------------------------------- a car, part by part
def car_parts(b, key=None, pick=None):
    """/api/share_car_parts {slot, key | pick}: the parts of one car that differ from its plain build (partscode.car_code, or
    build_code for a Car Editor pick), each with a parts code of its own (one part: "the rims of my car"), and the code of them
    all. {'code', 'name', 'id', 'model', 'n', 'parts': [{'slot', 'label', 'name', 'code'}], 'trial'}. Refusals: partscode's."""
    r = partscode.build_code(b, pick) if pick is not None else partscode.car_code(b, key)
    parts = []
    for item in r['items']:
        one = partscode.info({'name': r['name'], 'model': r['model'], 'items': [item], 'version': 3})
        row = one['items'][0] if one['items'] else {}
        label = row.get('label') or row.get('slot') or ''
        name = ('%s: %s' % (r['name'], label) if r['name'] and label else r['name'] or label)[:partscode.MAX_NAME]
        parts.append({'slot': row.get('slot'), 'label': label, 'name': row.get('name') or '',
                      'code': partscode.encode(name, r['model'], [item])})
    return {'code': r['code'], 'name': r['name'], 'id': r['id'], 'model': r['model'], 'n': r['n'], 'parts': parts,
            'key': r.get('key'), 'trial': True}
