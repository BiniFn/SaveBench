# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
"""The five murals of the '1010 x Grotti Collab' mission (2026-12-14; Whiteshark: bringing the post back "is fine but NOT
if you already unlocked all scans").

They are #099 to #103 of the 146 scan family: 108 WAiNK locations + 33 underwater + these 5 = 146. Whiteshark found which hash
is which picture (2026-12-14), and one save on this PC has exactly these five marked as a group of their own.
"Mark all scans" marks them too, and the mission then has nothing left to photograph. So:
  * offering the mission again sets them back to not found, (0, 0), the way the game has them before (reset_keys);
  * while the mission is open (its post opened, not done) no "mark all" marks them (held)."""

MURALS = (0x59818da8,       # 099 Loophole Architecture
          0x9c16f4d0,       # 100 Extraction Service
          0x8ac4522b,       # 101 Compliance Theater
          0xc18ebfbf,       # 102 Privatized Pains Socialized Gains
          0xae5f1960)       # 103 You Signed the Terms and Conditions


def collab(events):
    """The mission's entry of socialposts.read (Save Garage's missed events), or None."""
    return next((e for e in (events or {}).get('events', ()) if e.get('key') == 'collab1010'), None)


def state(b):
    """'done' | 'opened' | 'unopened' | 'missed' | 'not_reached', or None when the save does not tell."""
    try:
        import socialposts
        return (collab(socialposts.read(b)) or {}).get('state')
    except Exception:
        return None


class _Text:
    """The sections of a loaded save, the way Save Garage's readers ask for them."""
    def __init__(self, ents, secs):
        self.by = {e[0] & 0xffffffff: s for e, s in zip(ents, secs)}

    def text(self, h):
        return self.by[h & 0xffffffff]


def held(ents, secs):
    """The murals "mark all" leaves alone now: the five while the mission is open, else none. The same state as state(),
    from sections already loaded."""
    try:
        import socialposts as sp
        s = _Text(ents, secs)
        t = s.text(sp.SEC)
        ev = sp.BY_KEY['collab1010']
        els = sp._posts(t)[1]
        idx, _, flags = sp._state(t, els, ev)
        done = ev.get('donePost') in {sp._post_id(t, x) for x in els}
        return frozenset(MURALS) if sp._post_state(sp.chapter(s), idx is not None, flags or 0, done=done) == 'opened' else frozenset()
    except Exception:
        return frozenset()


def marked(tabs):
    """The murals that are marked found, in collectibles2's tables."""
    import collectibles2 as c2
    return [k for k in MURALS if any(c2._entry(tabs, 'U', i) != (0, 0) for i in tabs['U']['pos'].get(k, ()))]


def bulk(tabs):
    """True when all five are marked with one and the same time, as this editor and Save Garage write them: never a player's
    own photos, which are taken one by one."""
    import collectibles2 as c2
    if len(marked(tabs)) != len(MURALS):
        return False
    at = [c2._entry(tabs, 'U', i)[0] for k in MURALS for i in tabs['U']['pos'][k]]
    return len(set(at)) == 1


def reset_keys(tabs, st):
    """The murals that go back to not found when the mission is offered again on a save whose mission is in state st: every
    marked one when it was missed or never opened; on an open mission only a tool's five, never a player's own photos."""
    if st in ('missed', 'unopened') or st == 'opened' and bulk(tabs):
        return marked(tabs)
    return []


def offer(ev, tabs):
    """On the mission's event for the page: 'murals' = how many go back when it is offered again; an open mission with a
    tool's five marked can be offered once more."""
    n = len(reset_keys(tabs, ev.get('state')))
    ev['murals'] = n
    if n and ev.get('state') == 'opened':
        ev['canReoffer'] = True
