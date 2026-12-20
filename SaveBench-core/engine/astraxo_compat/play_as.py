# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
"""Play as an NPC (Trial, 2026-12-10): Lucia takes the look of "Mandy".

WHERE THE IDEA IS FROM
  Saves shared in the community in December 2026, listed where they are shared as "MANDY MODDED SAVE SLOTS": two saves that
  are "the same as" two others "with Mandy". The owner sent the folder on 2026-12-10. No author is known to us; the
  owner decided on 2026-12-11 that no one is credited ("It's everywhere on the internet"; NOTICE.md says where the data
  is from). The method is not ours; the code here is our own.

WHAT A MANDY SAVE HOLDS (their SARC0012 against its twin SARC0002, SARC0005 against SARC0003, read on 2026-12-10)
  The character the save is played as does not change: PlayerPed $0x4e97df33 and ScriptInitialSpawn's
  LastPlayerCharacter still say player_jason / player_lucia, and every record's KitPedDefinitions is empty, as in all
  583 distinct saves on the development machine. What changes is Lucia's look, in PlayerAppearance (section 9653b39d),
  her entry of PlayerSavedOutfits only, and the two Mandy saves agree on it byte for byte:
    record 3db5f65a (her base look)     48 kits. Her own body kits are gone (07d27af3 Feet, 343c3d48 and 492eee75 Hand,
                                        144e6ee3, 5ba5864b, 9b098d4e: in every one of the 582 other saves) and 27 kits no
                                        normal save here holds came in (806b7d17 Hand and 2d338191 Feet among them, both
                                        of the female rig fr1 in six.mics.dev's clothes list). 17 kits her base look
                                        normally holds stay; the other four are three eye kits (adb206b7, 9a20772d,
                                        72c83830) and a hair colour (18661102).
    record 2750d0b2                     the base look again, kit for kit
    record 13cbed55                     53 kits: the base look, then the outfit's own kits less one (ec487e52)
    record 9d26590d (the main outfit)   14 kits, none of them hers: 8 of the base look again (the fr1 Hand and Feet
                                        among them) and 6 of its own
    ActiveOutfitSlot, PreferredActiveOutfitSlot    9d26590d
    $0xcabbe057 (27 entries, 37,679 bytes; "head" in this code. Save Garage reads it as the entry's render cache,
    which the game rebuilds at a wardrobe, and it holds the head props: sgx/player.py, sgx/equip.py) and
    $0x3d5b2169 (4 entries that hold times; "timers" is our name, we do not know what they stand for)
  Every kit is at StateName BASE. No other section names one of these kits: no wardrobe row, nothing in the inventory.
  So "Mandy" is a set of body pieces and clothes for Lucia's skeleton, held where her own look is held.
  The two saves are one source, not two confirmations: they are different game states (64 of their 82 sections differ)
  that carry the very same block, down to the times in $0x3d5b2169 (1567323769 in both; their twins hold 1570495986
  and 1565189784). So the block was put into both, from a state we do not have.
  A Mandy save differs from its twin in other fields of PlayerSavedOutfits too ($0x86a96822 in both characters'
  entries, $0x80f2b967 in Jason's in one pair). Those are not the same in the two Mandy saves, so they are game state
  and not part of the block: this module writes none of them.

WHAT THIS WRITES (apply; the look's data is engine/play_as_looks.py, made by tools/gen_play_as.py from their two saves)
  In the character's entry: the IncludedKits of 3db5f65a, 2750d0b2, 13cbed55 and 9d26590d, the two outfit slots, and
  $0xcabbe057 and $0x3d5b2169, each as the Mandy saves hold them (the same bytes). One step is our own reading and not
  something their saves show: their third look record a714bf1a is empty, in the twins too. Where a save has it filled
  (a whole set of 30-60 kits with her own body kits: the game fills it for Lucia in 8 of the 149 saves of
  neon_outfits' survey, and this editor's saved outfits can go there; engine/test_play_as.py prints how many saves on
  this PC have it), it gets the base look's kits as well, so that every look record with her body says Mandy, as
  2750d0b2 does in theirs. What 2750d0b2, 13cbed55 and a filled a714bf1a held before is replaced:
  these are also the slots this editor puts saved outfit sets in (neon_outfits.SET_SLOTS).
  Nothing else changes: not the other character, not her other look records (the game's Saved Outfits list, the
  activity slots), not the wardrobe's worn flags in the inventory (they still name what she wore), not the character
  the save is played as.
  A save is offered the look only when its entry is laid out as theirs was (read: the same checks as apply). Checked
  before returning: only PlayerAppearance differs, parsed it is the old one with exactly these values, and the same
  edit again changes nothing.

NOT KNOWN (why it is a Trial)
  * Not loaded on a PS5 by us yet. That it works is the sharer's word (their list calls the two saves "with Mandy").
    The files do not show the game kept the look through a save: each Mandy save differs from its twin in 20 or 21
    sections, which may be the game saving after the change or the twin being another state; we cannot tell.
  * The head data and the times are one other save's values, and this writes the same ones into every save.
  * Whether the kits alone are enough, without $0xcabbe057 (which only the game can write for another character). If
    the game rebuilds that cache from the kits when it loads, they are; the owner's test save "Mandy test B" asks this.
  * How the game treats the wardrobe's worn flags that still name her old clothes.
  * There is no way back here: to be Lucia again, load a save from before.

Errors: PlayAsError('layout' | 'unknown' | 'verify_failed'); money.patch raises SaveError('playas_<code>'), and its own
'playas_with_outfits' (the look and a saved outfit / "wear it now" for the same character in one edit) and
'playas_look_on' (a saved outfit / "wear it now" for a character who has a look on: it would put her own look next to it).
Both only where the policy has 'playas' on (the build that has the card). The game's outfit list and clothes for the
wardrobe are not refused: they write none of the records above.
"""
import json

from . import money
import jsonedit as je

SEC = 0x9653b39d                            # PlayerAppearance (money.SEC_LOOKS)
CODE = '$0x7a47cb05'
K_ENTS, K_RECS, K_KITS, K_KIT, K_STATE = '$0x32fe6867', '$0x05d6ce7c', '$0xfb5bb20d', '$0x65121749', '$0x3eaddcd7'
K_X, K_LABEL, K_FLAG = '$0x890aca98', '$0xce95106e', '$0xd690d968'
K_ACTIVE, K_PREF, K_HEAD, K_TIMERS = '$0x6a7e136d', '$0x8272bc03', '$0xcabbe057', '$0x3d5b2169'
PEDS = (0xd058819f, 0x072b3ff4)             # inv 0 = Lucia, 1 = Jason (joaat player_lucia / player_jason; money.PEDS)
WHO = ('lucia', 'jason')
BASE, MAIN, LOOK2, BOTH, LOOK3 = 0x3db5f65a, 0x9d26590d, 0x2750d0b2, 0x13cbed55, 0xa714bf1a
STATE_BASE = 0x44e21c90                     # joaat('base')
ON_SHARE = 0.9                              # the base look holds this share of the look's kits: the save has the look on
_PATH = [CODE, '$0x%08x' % SEC, K_ENTS]
_EMPTY = {K_X: [], K_LABEL: {'$data': '0x00000000'}, K_FLAG: 0}      # what the four records hold beside their kits
_DATA = {}


class PlayAsError(money.SaveError):
    pass


def looks():
    """The looks of engine/play_as_looks.py (data as Python, so it is inside every build): [{'id', 'name', 'who' (0 Lucia,
    1 Jason), 'base', 'worn', 'both' (lists of kit ints), 'head', 'timers' (the game's own text, bytes)}]. [] when the
    module is missing or does not hold what this reads."""
    if 'looks' not in _DATA:
        try:
            from . import play_as_looks
            got = [dict(x, base=list(x['base']), worn=list(x['worn']), both=list(x['both'])) for x in play_as_looks.LOOKS]
            ok = all(isinstance(x['id'], str) and isinstance(x['name'], str) and x['who'] in (0, 1)
                     and isinstance(x['head'], bytes) and isinstance(x['timers'], bytes)
                     and all(type(k) is int for part in ('base', 'worn', 'both') for k in x[part]) for x in got)
            _DATA['looks'] = got if ok else []
        except (ImportError, AttributeError, KeyError, TypeError):
            _DATA['looks'] = []
    return _DATA['looks']


def kits_text(kits):
    """A record's IncludedKits as the game writes it, every kit at BASE."""
    return b'[' + b','.join(b'{"$0x65121749":{"$data":"0x%08x"},"$0x3eaddcd7":{"$data":"0x%08x"}}' % (k, STATE_BASE)
                            for k in kits) + b']'


def _hash(v):
    try:
        return int(v['$data'], 16) if isinstance(v, dict) else int(v, 16)
    except (KeyError, TypeError, ValueError):
        raise PlayAsError('layout')


def _where(txt, who):
    """(index of the character's entry, the parsed entry, {record key: index}); PlayAsError('layout') when the section is
    not laid out as the Mandy saves' was: one entry for the character with the fields this writes, look records with
    their own keys, and the five records this may fill holding nothing but kits (no label, no flag, no ped
    definitions)."""
    try:
        ents = json.loads(txt)[CODE]['$0x%08x' % SEC][K_ENTS]
        hit = [i for i, e in enumerate(ents) if _hash(e['$key']) == PEDS[who]]
        if len(hit) != 1:
            raise PlayAsError('layout')
        ent = ents[hit[0]]
        recs = {}
        for i, r in enumerate(ent[K_RECS]):
            recs[_hash(r['$key'])] = i
            if not isinstance(r[K_KITS], list):
                raise PlayAsError('layout')
        if len(recs) != len(ent[K_RECS]) or any(k not in recs for k in (BASE, MAIN, LOOK2, BOTH, LOOK3)):
            raise PlayAsError('layout')
        for k in (BASE, MAIN, LOOK2, BOTH, LOOK3):
            r = ent[K_RECS][recs[k]]
            if {m: v for m, v in r.items() if m not in ('$key', K_KITS)} != _EMPTY:
                raise PlayAsError('layout')
        _hash(ent[K_ACTIVE]), _hash(ent[K_PREF])
        if not isinstance(ent[K_HEAD], list) or not isinstance(ent[K_TIMERS], list):
            raise PlayAsError('layout')
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        raise PlayAsError('layout')
    return hit[0], ent, recs


def _base_kits(ent, recs):
    try:
        return [_hash(k[K_KIT]) for k in ent[K_RECS][recs[BASE]][K_KITS]]
    except (KeyError, TypeError):
        raise PlayAsError('layout')


def read(b):
    """One row per look the save can take: [{'look', 'name', 'inv', 'who', 'on' (the save has the look on already),
    'have' (how many of the look's base kits her base look holds), 'all'}]. [] when the save cannot be read; a look
    whose character's entry is not laid out as this knows has no row."""
    try:
        ents, secs, *_ = money._load(b)
        txt = secs[money._sec(ents, SEC)]
    except money.SaveError:
        return []
    out = []
    for lk in looks():
        try:
            _, ent, recs = _where(txt, lk['who'])
            cur = set(_base_kits(ent, recs))
        except PlayAsError:
            continue
        have = len(cur & set(lk['base']))
        out.append({'look': lk['id'], 'name': lk['name'], 'inv': lk['who'], 'who': WHO[lk['who']],
                    'on': have >= ON_SHARE * len(lk['base']), 'have': have, 'all': len(lk['base'])})
    return out


def _replaced(txt, lk):
    """The look records beside the base and the main outfit that hold kits now and get other kits from the look, as
    ['13cbed55', ...]: 13cbed55, 2750d0b2 and a714bf1a are also where this editor's saved outfits go (neon_outfits
    SET_SLOTS) and where the game keeps whole looks of its own. For the log only: what the look writes does not depend on it."""
    _, ent, recs = _where(txt, lk['who'])
    out = []
    for key, kits in ((BOTH, lk['both']), (LOOK2, lk['base']), (LOOK3, lk['base'])):
        old = ent[K_RECS][recs[key]][K_KITS]
        if old and old != json.loads(kits_text(kits)):
            out.append('%08x' % key)
    return out


def _edit(txt, lk):
    """(the section text with the look written, [(path, parsed value)] of what was set)."""
    li, ent, recs = _where(txt, lk['who'])
    base = kits_text(lk['base'])
    slot = b'{"$data":"0x%08x"}' % MAIN
    todo = [([K_RECS, recs[BASE], K_KITS], base), ([K_RECS, recs[LOOK2], K_KITS], base),
            ([K_RECS, recs[BOTH], K_KITS], kits_text(lk['both'])), ([K_RECS, recs[MAIN], K_KITS], kits_text(lk['worn']))]
    if ent[K_RECS][recs[LOOK3]][K_KITS]:           # a third look of hers, where the game keeps one (see the module text)
        todo.append(([K_RECS, recs[LOOK3], K_KITS], base))
    todo += [([K_ACTIVE], slot), ([K_PREF], slot), ([K_HEAD], lk['head']), ([K_TIMERS], lk['timers'])]
    done = []
    try:
        for path, token in todo:
            txt = je.put(txt, _PATH + [li] + path, token)
            done.append(([li] + path, json.loads(token)))
    except (je.PathError, ValueError):
        raise PlayAsError('layout')
    return txt, done


def apply(b, ids):
    """b, look ids -> (new bytes, log). A look the save has on already, written again, changes nothing: then the save
    comes back as it is with an empty log. Everything else in the save keeps its bytes; checked before returning.
    A log line names the look and, under 'replaced', the other look records that held kits and got the look's (a saved
    outfit this editor put there in an earlier edit is gone with them: the card's question says so)."""
    known = {lk['id']: lk for lk in looks()}
    want = []
    for i in ids:
        if i not in known:
            raise PlayAsError('unknown')
        if known[i] not in want:
            want.append(known[i])
    if len({lk['who'] for lk in want}) != len(want):       # two looks for one character in one go
        raise PlayAsError('unknown')
    ents, secs, gaps, head, tail = money._load(b)
    i = money._sec(ents, SEC)
    old_txt, t = secs[i], secs[i]
    exp = None
    log = []
    for lk in want:
        gone = _replaced(t, lk)
        t2, done = _edit(t, lk)
        if t2 == t:
            continue
        if exp is None:
            exp = json.loads(old_txt)
        for path, val in done:
            node = exp[CODE]['$0x%08x' % SEC][K_ENTS]
            for step in path[:-1]:
                node = node[step]
            node[path[-1]] = val
        t = t2
        log.append({'what': 'playas', 'look': lk['id'], 'name': lk['name'], 'who': WHO[lk['who']],
                    'kits': len(lk['base']), 'trial': True, 'replaced': gone})
    if not log:
        return b, []
    secs[i] = t
    out = money._rebuild(head, [list(e) for e in ents], secs, gaps, tail)
    # verify: only this section changed; parsed, it is the old one with exactly these values; the edit is settled
    e2, s2, *_ = money._load(out)
    if len(s2) != len(secs) or [e[0] for e in e2] != [e[0] for e in ents] \
            or any(s2[k] != secs[k] for k in range(len(secs)) if k != i):
        raise PlayAsError('verify_failed')
    if json.loads(s2[i]) != exp:
        raise PlayAsError('verify_failed')
    for lk in want:
        if _edit(s2[i], lk)[0] != s2[i]:
            raise PlayAsError('verify_failed')
    got = {r['look']: r for r in read(out)}
    if any(lk['id'] not in got or not got[lk['id']]['on'] for lk in want):     # each look written must read as on
        raise PlayAsError('verify_failed')
    return out, log
