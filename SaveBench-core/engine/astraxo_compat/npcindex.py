# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
"""Other characters' clothes by item code, and by who wears them (2026-12-16, display only: nothing here reads or writes a save).

The users' case: they typed the code of a piece only another character wears (Dook's jeans C3EEC7E4) into Clothing's search,
got "Add code", and the game deleted the wardrobe row or swapped the piece in an outfit for a default one. So such a code
gets an honest answer instead (neon_outfits.lookup state 'npc'), and a character's name finds that character's pieces.

Data: engine/npcindexdata.py, made by tools/gen_npc_index.py from Save Garage 1.63.1's NPC pieces (by NotHGM, GPL-3.0,
engine/sgx163) and Kerosene's NPC kit pieces (MIT, ACDevkit and the Kerosene contributors), with the notices there. What a
console showed for one piece: Save Garage's own lists (sgx163.npcpieces CONFIRMED, NOT_SHOWN; GitHub #312, PS5).

What is known of such pieces (scratchpad notes "saves" and "proofs", 2026-12-16):
  * As a wardrobe row: the game deletes it at its next save. On the owner's PS5 138 of 138 wardrobe rows of codes outside the
    game's item list were gone at the next save, and none of 464 game saves here holds one (neon_outfits: npc_not_kept).
  * In a saved outfit: the game takes the piece out and the default piece of that place shows (players on PS5, Xbox and PC);
    an outfit made only of such pieces came out empty on a PS5 (GitHub #312, 1.59.3; app._oe_guard: npc_only_outfit).
    One piece did show, mixed with Jason's own clothes: the Delights Bouncer's gilet 9300B144 (PS5, #312). Six other
    colours of that gilet showed nothing.
  * The body: a piece is made for one body (fr1 Lucia's, mr1 Jason's, others neither): lookcodes.body_of reads it here too.
  * Costume pieces of other characters that the Outfit editor offers to try on (Save Garage's items.TRY_ON: mascot heads and
    suits ...; 147 of them are in the index): players' reports differ (the orange mascot head C69879C5 showed in a saved
    outfit on Xbox, #297, and works from the mask wheel on PS5, #495; the eagle head 764295AB was kept but never drawn, #495;
    the orange suit 408405AA never showed). So their card says that ('tryon'), and they do not count for npc_only_outfit:
    they keep the Outfit editor's own try-on path (with Allow, Trial), as before.
  * Seven pieces are in Lucia's or Jason's saved outfits in real saves of the owner's PC (npcindexdata.OUTFIT_SEEN): their
    card says so ('outfit_seen') instead of "the game usually swaps it for a default piece".
"""
import re

try:
    from . import npcindexdata as D
except ImportError:                      # a build without the data: no piece is known as an NPC piece
    D = None

SHOW = 6                                 # wearers named on a card, then "+N"
FIND_MAX = 12                            # wearers a search returns
PIECES_MAX = 240                         # pieces a search returns in all
_NOT_SHOWN = None
_TRY_ON = None


def _hex(code):
    if isinstance(code, int) and not isinstance(code, bool):
        return '%08x' % (code & 0xffffffff)
    m = re.fullmatch(r'\s*(?:0[xX])?([0-9a-fA-F]{8})\s*', code) if isinstance(code, str) else None
    return m.group(1).lower() if m else None


def _reports():
    """(CONFIRMED, NOT_SHOWN) of Save Garage's npcpieces: {code: (platform, where)}; empty without the module."""
    global _NOT_SHOWN
    if _NOT_SHOWN is None:
        try:
            import npcpieces
            _NOT_SHOWN = (dict(npcpieces.CONFIRMED), dict(npcpieces.NOT_SHOWN))
        except ImportError:
            _NOT_SHOWN = ({}, {})
    return _NOT_SHOWN


def _try_on():
    """Save Garage's try-on pieces (items.TRY_ON: hex codes), empty without the module."""
    global _TRY_ON
    if _TRY_ON is None:
        try:
            import items
            _TRY_ON = frozenset(str(k).lower() for k in items.TRY_ON)
        except ImportError:
            _TRY_ON = frozenset()
    return _TRY_ON


def info(code):
    """What is known of an NPC piece (8 hex, 0x optional, or int), or None when it is not one: {'id', 'model', 'group', 'kind'
    (plain words), 'body' ('lucia' / 'jason' / 'other' / None), 'by' (at most SHOW names), 'more' (other wearers),
    'console' ({'seen': 'shown' | 'not_shown', 'platform', 'ref'} or None: nobody reported it in the game), 'tryon' (a costume
    piece the Outfit editor offers to try on: players' reports differ), 'outfit_seen' ('lucia' / 'jason': real saves hold it
    in that character's saved outfits, else None), 'shop': False, 'kept': False (the game deletes it as a wardrobe row)}."""
    h = _hex(code)
    p = D.PIECES.get(h) if D is not None and h else None
    if p is None:
        return None
    model, group, kind, body, ix, more, _src = p
    by = [D.PEOPLE[i] for i in ix]
    yes, no = _reports()
    seen = ('shown', yes[h]) if h in yes else ('not_shown', no[h]) if h in no else None
    return {'id': h, 'model': model or None, 'group': group, 'kind': kind, 'body': body or None, 'by': by[:SHOW],
            'more': len(by) - min(len(by), SHOW) + more, 'console': {'seen': seen[0], 'platform': seen[1][0], 'ref': seen[1][1]} if seen else None,
            'tryon': h in _try_on(), 'outfit_seen': getattr(D, 'OUTFIT_SEEN', {}).get(h), 'shop': False, 'kept': False}


def is_npc(code):
    """Whether a code (int or hex) is a piece only other characters wear (in the index)."""
    h = _hex(code)
    return bool(D is not None and h and h in D.PIECES)


def outfit_npc(code):
    """Whether a code counts for npc_only_outfit: a piece of the index that is not one of the try-on costume pieces."""
    h = _hex(code)
    return is_npc(h) and h not in _try_on()


def body(code):
    """'lucia' / 'jason' for an NPC piece made for that player's body, else None."""
    h = _hex(code)
    p = D.PIECES.get(h) if D is not None and h else None
    return p[3] if p and p[3] in ('lucia', 'jason') else None


def _fold(s):
    return re.sub(r'\s+', ' ', (s or '').casefold()).strip()


def find(q, limit=FIND_MAX):
    """The wearers whose name has the words q (at least 3 letters; each word found at a word start), each with its pieces:
    {'q', 'people': [{'name', 'pieces': [info...]}], 'more': wearers not returned, 'cut': pieces left out}. Whole-name and
    name-start matches first, then the named people before the people of the streets. None for a q of fewer than 3 letters
    or a clothing code (that is the code card's)."""
    if D is None or not isinstance(q, str):
        return None
    words = _fold(q).split()
    if not words or len(''.join(words)) < 3 or len(q) > 60 or _hex(q):
        return None
    hit = []
    for i, n in enumerate(D.PEOPLE):
        f = _fold(n)
        if all(re.search(r'(?:^|[\s(\-’\'])' + re.escape(w), f) for w in words):
            hit.append((f != ' '.join(words), not f.startswith(words[0]), '(' in n, f, i))
    hit.sort()
    if not hit:
        return {'q': q, 'people': [], 'more': 0, 'cut': 0}
    want = {i for *_, i in hit[:limit]}
    pieces = {i: [] for i in want}
    for code, p in D.PIECES.items():
        for i in p[4]:
            if i in want:
                pieces[i].append(code)
    out, total, cut = [], 0, 0
    for *_, i in hit[:limit]:
        codes = sorted(pieces[i], key=lambda c: (_GROUP_ORDER.get(D.PIECES[c][1], 9), D.PIECES[c][2], c))
        room = max(0, PIECES_MAX - total)
        cut += max(0, len(codes) - room)
        rows = [info(c) for c in codes[:room]]
        total += len(rows)
        out.append({'name': D.PEOPLE[i], 'pieces': rows, 'count': len(codes)})
    return {'q': q, 'people': out, 'more': max(0, len(hit) - limit), 'cut': cut}


_GROUP_ORDER = {'tops': 0, 'full': 1, 'bottoms': 2, 'feet': 3, 'under': 4, 'acc': 5, 'other': 6}
