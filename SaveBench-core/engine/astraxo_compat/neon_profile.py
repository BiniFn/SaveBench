# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-11 to 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
# Criminal Profile field and values from Save Garage's player.py.
"""Criminal profile: Professional (Trial, 2026-12-05). The Jason & Lucia menu's Criminal Profile (Professional,
Hardened, Violent, Psycho, Irredeemable) is one float per character in PlayerCharacter (section 22a87829):
attributeSet $0xdad204f6, entry found by Name $0xacec22be (joaat 'lucia' / 'jason'), value $0x177caa16, written with six
decimals ('-25.000000'). Field first described by Save Garage (NotHGM, GPL-3.0, player.py); our own code.

Measured here (263 distinct saves, 2026-12-05): -100 .. +10; a new game starts at -25; violent play lowers it. The entry's
$0x5a5b3473 is 0, except 3 in saves where the value sits at -100: the profile's level (its "breaking points"); at 3 the
game holds the character at Irredeemable for good and a new score alone does not change it.

0.6.9 (a Discord user: "reset their criminal profiles back to Professional" did not work): TARGET was 100, a guess far
above anything a game writes. Now 4.0: Save Garage (NotHGM, GPL-3.0; facts only) read +4 as Professional on a PS5
(someasshole's tests) and its own write of +4 turned Jason Professional on a PS5 (5 Dec 2026). A character held at
Irredeemable (level != 0) is now offered too: its level goes back to 0, as in every save that never broke, and its score
to TARGET. That hold reset is NOT PS5-tested anywhere yet (Save Garage's "Override the hold" is experimental too), so the
Trial label stays. Raise only: a free (level 0) value at or above TARGET is kept."""
import json
import re

from . import money

SEC = 0x22a87829
CODE = '$0x7a47cb05'
K_SETS, K_NAME, K_VALUE, K_LOCK = '$0xdad204f6', '$0xacec22be', '$0x177caa16', '$0x5a5b3473'
WHO = ('lucia', 'jason')                    # inv 0 = Lucia, 1 = Jason (as the page's WHO)
TARGET = 4.0                                # 0.6.9: was 100.0 (a guess); +4 = Professional on a PS5
_NUM = re.compile(rb'-?\d+(\.\d+)?')


class ProfileError(money.SaveError):
    pass


def _entries(txt):
    """{who: (value, lock)} from the section text; ProfileError('layout') when not shaped as expected."""
    try:
        sets = json.loads(txt)[CODE]['$0x%08x' % SEC][K_SETS]
        out = {}
        for s in sets:
            n = s[K_NAME]
            n = int(n['$data'], 16) if isinstance(n, dict) else n
            for w in WHO:
                if n == money.joaat(w):
                    if w in out:
                        raise ProfileError('layout')
                    v, lk = s.get(K_VALUE), s.get(K_LOCK, 0)
                    if not isinstance(v, (int, float)) or isinstance(v, bool) or not isinstance(lk, int):
                        raise ProfileError('layout')
                    out[w] = (float(v), lk)
        return out
    except (KeyError, ValueError, TypeError, AttributeError):
        raise ProfileError('layout')


def read(b):
    """[{'inv': 0|1, 'who', 'value', 'locked', 'done'}] for each character the save has; [] when the layout differs."""
    try:
        ents, secs, *_ = money._load(b)
        got = _entries(secs[money._sec(ents, SEC)])
    except money.SaveError:
        return []
    return [{'inv': i, 'who': w, 'value': got[w][0], 'locked': got[w][1] != 0,
             'done': got[w][0] >= TARGET and got[w][1] == 0}
            for i, w in enumerate(WHO) if w in got]


def _span(t, who, k=K_VALUE):
    """(start, end) of the number token of key `k` (the value, or 0.6.9 the level K_LOCK) in `who`'s entry in t
    (exactly one entry and one such key inside it)."""
    pat = b'"%s":{"$data":"0x%08x"}' % (K_NAME.encode(), money.joaat(who))
    if t.count(pat) != 1:
        raise ProfileError('layout')
    a = t.index(pat)
    nxt = t.find(b'"%s":' % K_NAME.encode(), a + len(pat))
    end = nxt if nxt >= 0 else len(t)
    key = b'"%s":' % k.encode()
    body = t[a:end]
    if body.count(key) != 1:
        raise ProfileError('layout')
    va = a + body.index(key) + len(key)
    m = _NUM.match(t, va)
    if not m:
        raise ProfileError('layout')
    return va, m.end()


def apply(b, invs):
    """b, characters to raise (inv numbers) -> (new bytes, log). A free value already at TARGET is left as it is; a
    character held at Irredeemable (level != 0) gets level 0 and TARGET (0.6.9). Everything else in the save keeps its
    bytes; checked before returning."""
    ents, secs, gaps, head, tail = money._load(b)
    i = money._sec(ents, SEC)
    old_txt, t = secs[i], secs[i]
    got = _entries(t)
    log, want = [], {}
    for n in sorted(set(invs)):
        if n not in (0, 1) or WHO[n] not in got:
            raise ProfileError('layout')
        w = WHO[n]
        v, lk = got[w]
        if lk == 0 and v >= TARGET:
            continue
        if lk != 0:                         # 0.6.9: the Irredeemable hold back to 0 (its own token, same entry)
            a, z = _span(t, w, K_LOCK)
            if t[a:z] != b'%d' % lk:
                raise ProfileError('layout')
            t = t[:a] + b'0' + t[z:]
        nv = max(v, TARGET)
        a, z = _span(t, w)
        if float(t[a:z]) != v:
            raise ProfileError('layout')
        if nv != v:
            t = t[:a] + b'%.6f' % nv + t[z:]
        want[w] = (nv, 0)
        log.append({'what': 'profile', 'who': w, 'from': v, 'to': nv, 'trial': True,
                    **({'levelFrom': lk, 'levelTo': 0} if lk != 0 else {})})
    if not log:
        return b, []
    secs[i] = t
    out = money._rebuild(head, [list(e) for e in ents], secs, gaps, tail)
    # verify: only this section changed; parsed, it is the old one with exactly these values
    e2, s2, *_ = money._load(out)
    if len(s2) != len(secs) or any(s2[k] != secs[k] for k in range(len(secs)) if k != i):
        raise ProfileError('verify_failed')
    exp = json.loads(old_txt)
    for s in exp[CODE]['$0x%08x' % SEC][K_SETS]:
        n = s[K_NAME]
        n = int(n['$data'], 16) if isinstance(n, dict) else n
        for w, (v, lk) in want.items():
            if n == money.joaat(w):
                s[K_VALUE] = v
                if K_LOCK in s:
                    s[K_LOCK] = lk
    if json.loads(s2[i]) != exp:
        raise ProfileError('verify_failed')
    return out, log
