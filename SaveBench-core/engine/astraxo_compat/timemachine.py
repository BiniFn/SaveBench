# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Astra XO (JazzBuzz), 2026-12-16. GPL-3.0.
"""Time Machine: play any mission again, and New Game Plus, for PS5 story saves (Testing section, Trial).

THE IDEA
  GTA VI has no mission replay and no New Game Plus. The only way back is an older save, and that one has none of your
  things. So: the story comes from a save THE GAME wrote before the mission (the user's own older save), and the user's
  things (money, skills, guns, clothes, tattoos, cars, garages) come from the main save, added with the writers this
  editor already has. Not one byte of the story changes: carry() refuses a result where any section outside THINGS moved.

WHAT STAYS BEHIND, AND WHY (research 2026-12-16, 629 saves: Desktop\\Astra XO\\research\\killer-feature-2026-12-16\\story)
  guns_gearup     long guns, while Gear Up is not done: that mission asks Jason to buy one, with all of them owned there is
                  nothing to buy (a player's report, Save Garage 1.58.0 storyblock.py)
  clothes_story   clothes a later mission gives (our catalog's 'story' mark, after Save Garage's list): owning them first
                  stopped a mission for players
  garages_ch2 / cars_ch2   before chapter 2 there is no Real Estate app and no garage of yours
  garages_story   the story gives and takes these safehouses itself
  guns_tools      bats, spades, gas cans: our gun list has no kit for them
  guns_parts      guns that come with fewer parts or finishes than in the main save (our catalog lacks one)
  ch2_takes       (a warning) when chapter 2 starts the game empties the checking account and takes Jason's clothes
                  (23 of 23 and 8 of 8 playthroughs): bring them again after it
  shop_steps      (a warning) two missions send you to a shop to buy clothes; nobody knows yet what they do when you own
                  everything there

Nothing here talks to a console, a server or a file: bytes in, bytes out."""
import json

from . import bank
from . import money
from . import neon_outfits
from . import neon_properties
from . import neon_vehicles
from . import neon_weapons
from . import save_doctor
from .money import SaveError
import featurelib, socialposts, tattoos
from .storydata import GEARUP_GUNS, MISSIONS

PARTS = ('money', 'skills', 'tattoos', 'guns', 'cars', 'clothes')      # clothes last: there can be thousands, and Save Garage's
#                                 tattoo writer refuses a save whose item list is that full
WHO = ('lucia', 'jason')
ROWS_MAX = 40                      # the game keeps the first 40 rows of the vehicle table (PS5-proven, neon_vehicles)
SHOP_STEPS = ('com_kbos_colat', 'mtl_cont')      # Unwanted Attention and Afternoon Delight: the mission sends you to buy clothes
NEAR = 8                           # a save this many missions before the one you want still counts as "before it"
# the only sections a carry may change: inventory, vehicles, stats, character, looks, bank book, unlock lists, vehicle tracking
THINGS = frozenset((0xd3f59a5e, neon_vehicles.SEC_VEH, 0x0635cbd9, 0x22a87829, 0x9653b39d, 0x6296c122, 0x6df5d2cf, 0x7f587594,
                    neon_vehicles.SEC_TRACK))
POLICY = {'phone': True, 'phone_rule': 'rows', 'phone_trials': True, 'items_max': None, 'items_max_new': None, 'allow_trial': True,
          'gunkits': True, 'garments': True, 'gunrows': True}
MAIN = [m for m in MISSIONS if not m[3]]
TITLE = {m[0]: m[1] for m in MISSIONS}
# Save Garage's own money module (engine/sgx) has a SaveError of its own
_BAD = (SaveError, featurelib.money.SaveError, featurelib.FeatureError, ValueError, KeyError, IndexError, TypeError, AttributeError)


# ------------------------------------------------------------------------------------------------ where a save stands
def story(b):
    """{'done': set of mission ids, 'chapter': 1-5, 'next': id of the first main mission left or None}; None when the save's
    story does not read."""
    try:
        s = featurelib.Save(b)
        recs = socialposts._records(s)
    except _BAD:
        return None
    if recs is None:
        return None
    done, ask = set(), []
    for mid, _, _, _, parts in MISSIONS:
        left = [own for rs, own in parts if not any(r in recs for r in rs)]
        if not left:
            done.add(mid)
        elif all(own is not None for own in left):
            ask.append((mid, left))
    if ask:                        # a mission without a record (Ambulance Chaser, Daily Driver): its stats row says it was passed
        try:
            st = featurelib.Stats(s.text(featurelib.STATS))
            medal = {o: st.value(base, q, o) for (base, q, o) in st.where if q == 0 and base == _MEDAL}
        except _BAD:
            medal = {}
        for mid, left in ask:
            if all(isinstance(medal.get(o), (int, float)) and medal[o] > 0 for o in left):
                done.add(mid)
    ch = socialposts.chapter(s)
    nxt = next((m for m in MAIN if m[0] not in done), None)
    return {'done': done, 'chapter': (ch[0] or min(5, ch[1] + 1)) if ch else (nxt[2] if nxt else 5), 'next': nxt[0] if nxt else None}


_MEDAL = featurelib.joaat('highestmedal')


def points(saves):
    """The mission list for the page. `saves`: [{id, done: [ids], when, ...}] (story() of every save on this PC).
    [{id, title, chapter, n, save: the id of the best save to start from or None, before: how many main missions come before
    it from there}]. The best save: the mission not done in it, the fewest missions missing before it, then the fewest later
    ones done (strands run side by side), then the newest."""
    out, n = [], {}
    sets = [(s, set(s['done'])) for s in saves]
    ids = [m[0] for m in MAIN]
    for i, (mid, title, chapter, _, _) in enumerate(MAIN):
        n[chapter] = n.get(chapter, 0) + 1
        best = None
        for s, d in sets:
            if mid in d:
                continue
            gap = sum(1 for x in ids[:i] if x not in d)
            if gap > NEAR:
                continue
            key = (gap, sum(1 for x in ids[i + 1:] if x in d), -s.get('when', 0))
            if best is None or key < best[0]:
                best = (key, s)
        out.append({'id': mid, 'title': title, 'chapter': chapter, 'n': n[chapter], 'save': best[1]['id'] if best else None,
                    'before': best[0][0] if best else None})
    return out


# ---------------------------------------------------------------------------------------------------- what can come
def _veh_state(b):
    ents, secs = money._load(b)[:2]
    return neon_vehicles._state(secs[money._sec(ents, money.SEC_INV)], secs[money._sec(ents, neon_vehicles.SEC_VEH)])


def _purse(b):
    """The bank, savings, cash and skill rows of money.scan, and only those (its own readers: a full scan of a big save
    takes many seconds)."""
    ents, secs = money._load(b)[:2]
    txt, out = secs[money._sec(ents, money.SEC_INV)], []
    for n in (0, 1):
        v = money._inventory(txt, n)
        if not v['qty']:
            continue
        got, seen = bank.rows(v, n)
        out += [x for x in got if x['kind'] in ('bank', 'savings')]
        out += [{'inv': n, 'idx': k, 'kind': 'cash', 'value': q, 'max': money.CASH_MAX} for k, q in enumerate(v['qty'])
                if v['item'][k] == money.MONEY_CAT and v['slot'][k] == money.CASH_SLOT and k not in seen]
    chars = json.loads(secs[money._sec(ents, money.SEC_SKILL)])['$0x7a47cb05']['$0x22a87829'][money.K_SKILL_LIST]
    for c, ch in enumerate(chars[:2]):
        out += [{'src': 'skill', 'inv': c, 'idx': k, 'kind': 'skill', 'value': v, 'max': money.SKILL_MAX}
                for k, v in enumerate(ch[money.K_SKILL_VALS]['$data'][:4])]
    return out


def contents(b):
    """{part: count} of the main save, for the page: money in dollars, skills as bars filled, the rest as numbers."""
    purse = _purse(b)
    sk = [x['value'] for x in purse if x['kind'] == 'skill']
    out = {'money': sum(x['value'] for x in purse if x['kind'] != 'skill'), 'skills': round(sum(sk) / len(sk)) if sk else 0}
    out['guns'] = sum(1 for n in (0, 1) for g in neon_weapons.guns(b, n)['guns'] if g['slot'] in ('owned', 'storage'))
    out['clothes'] = sum(1 for n in (0, 1) for x in neon_outfits.garments(b, n)['rows'] if x['where'] == 'wardrobe')
    try:
        out['tattoos'] = sum(1 for c in tattoos.read(b)['characters'].values() for h in c.get('have', {}).values() if h.get('owned'))
    except _BAD:
        out['tattoos'] = 0
    st = _veh_state(b)
    out['cars'] = len([c for c in neon_vehicles.my_cars(st) if c.get('id')]) if st and not st.get('why') else 0
    return out


# ------------------------------------------------------------------------------------------------------ the carry
class _Book(object):
    """What came, what stayed and why, what to know: codes and numbers, the page has the words."""

    def __init__(self):
        self.brings, self.stays, self.warnings = [], [], []

    def came(self, what, n, of=None):
        if n:
            self.brings.append({'id': what, 'n': n, 'of': of if of and of > n else None})

    def stayed(self, why, n=1):
        if n:
            old = next((x for x in self.stays if x['id'] == why), None)
            if old:
                old['n'] += n
            else:
                self.stays.append({'id': why, 'n': n})

    def warn(self, code):
        if code not in self.warnings:
            self.warnings.append(code)


def _many(b, picks, put):
    """put(b, picks) -> bytes for all picks at once; when one is refused, halves, so only the refused ones stay out.
    -> (bytes, picks that went in, picks refused)"""
    if not picks:
        return b, [], []
    try:
        return put(b, picks), list(picks), []
    except _BAD:
        if len(picks) == 1:
            return b, [], list(picks)
    k = len(picks) // 2
    b, in1, out1 = _many(b, picks[:k], put)
    b, in2, out2 = _many(b, picks[k:], put)
    return b, in1 + in2, out1 + out2


def _purse_in(b, src, want, book):
    """Money and skills in one money.patch; only ever more, never less."""
    have, theirs, up = _purse(b), _purse(src), {'money': [], 'skills': []}
    if 'money' in want:
        for kind, n in (('bank', None), ('savings', None), ('cash', 0), ('cash', 1)):
            mine = lambda x: x['kind'] == kind and (n is None or x['inv'] == n)
            v, row = sum(x['value'] for x in theirs if mine(x)), next((x for x in have if mine(x)), None)
            if row is None:
                book.stayed('money_no_' + kind, 1 if v else 0)
            elif min(v, row.get('max', v)) > row['value']:
                up['money'].append((row, min(v, row.get('max', v))))
    if 'skills' in want:
        bars = {(x['inv'], x['idx']): x['value'] for x in theirs if x['kind'] == 'skill'}
        up['skills'] = [(x, bars[(x['inv'], x['idx'])]) for x in have if x['kind'] == 'skill' and bars.get((x['inv'], x['idx']), 0) > x['value']]
    if up['money'] or up['skills']:
        b, _ = money.patch(b, [_change(r, v) for r, v in up['money'] + up['skills']], POLICY)
    book.came('money', sum(v - r['value'] for r, v in up['money']))
    book.came('skills', len(up['skills']))
    return b


def _change(row, value):
    c = {'inv': row['inv'], 'idx': row['idx'], 'value': row['value'], 'newValue': value}
    if row.get('src') is not None:
        c['src'] = row['src']
    return c


def _gun_pick(g, n):
    """(the pick for neon_weapons.add of gun `g` with every part and finish our catalog offers for it, how many it does not);
    (None, 0) for something without a kit (tools, bats)."""
    w = neon_weapons.weapon(g['hash'])
    if w is None or neon_weapons.kit_for(w, n) is None:
        return None, 0
    opts, offered, parts, slots, less = neon_weapons.part_options(w, n), neon_weapons.finishes_of(w), [], set(), 0
    for k in g['kits']:
        for p in [] if k.get('finish') else k.get('parts', []):
            if p.get('fitted'):
                where = [x for x, ps in opts.items() if int(p['part'], 16) in ps]
                if len(where) == 1 and where[0] not in slots:
                    slots.add(where[0])
                    parts.append(p['part'])
                else:
                    less += 1
    fins = [k['item'] for k in g['kits'] if k.get('finish')]
    good = [f for f in fins if int(str(f), 16) in offered]
    return {'w': g['hash'], 'finishes': good, 'parts': parts}, less + len(fins) - len(good)


def _guns(b, src, done, book):
    n_in = n_all = 0
    for n in (0, 1):
        have, theirs = {g['hash'] for g in neon_weapons.guns(b, n)['guns']}, neon_weapons.guns(src, n)
        picks = []
        for g in theirs['guns']:
            if g['slot'] not in ('owned', 'storage') or g['hash'] in have:
                continue
            if n == 1 and 'ft_amuco' not in done and int(g['hash'], 16) in GEARUP_GUNS:
                book.stayed('guns_gearup')
                continue
            pick, less = _gun_pick(g, n)
            if pick is None:                # a bat, a spade, a gas can: our gun list has no kit to build it with
                book.stayed('guns_tools')
                continue
            picks.append(pick)
            book.stayed('guns_parts', 1 if less else 0)
        put = lambda x, ps, n=n: neon_weapons.add(x, n, ps, None, items_max=None, allow_trial=True)[0]
        b, ok, bad = _many(b, picks, put)
        b, plain, lost = _many(b, [{'w': p['w']} for p in bad], put)      # refused as a whole: the gun comes plain
        book.stayed('guns_parts', len(plain))
        book.stayed('guns_unknown', len(lost))
        n_in, n_all = n_in + len(ok) + len(plain), n_all + len(picks)
        ammo = {a['hash']: a['qty'] for a in theirs['ammo'] if a.get('qty')}
        if ammo:
            b = _many(b, [ammo], lambda x, p, n=n: neon_weapons.add(x, n, [], p[0], items_max=None, allow_trial=True)[0])[0]
    book.came('guns', n_in, n_all)
    return b


def _clothes(b, src, chapter, done, book):
    n_in = n_all = 0
    for n in (0, 1):
        have = {x['item'] for x in neon_outfits.garments(b, n)['rows'] if x['where'] == 'wardrobe'}
        cat, want = {g['item']: g for g in neon_outfits.garment_catalog(n)}, []
        for x in neon_outfits.garments(src, n)['rows']:
            g = cat.get(x['item'])
            if x['where'] != 'wardrobe' or x['item'] in have or x['item'] in want:
                continue
            if g is None or g['watch'] or g['dropped']:
                book.stayed('clothes_unknown')
            elif g['story']:
                book.stayed('clothes_story')
            else:
                want.append(x['item'])
        b, ok, bad = _many(b, want, lambda x, items, n=n: neon_outfits.apply(x, n, garments=items)[0])
        book.stayed('clothes_unknown', len(bad))
        n_in, n_all = n_in + len(ok), n_all + len(want)
    book.came('clothes', n_in, n_all)
    if chapter < 2 and n_in:
        book.warn('ch2_takes')
    if n_in and any(m not in done for m in SHOP_STEPS):
        book.warn('shop_steps')
    return b


def _tattoos(b, src, book):
    theirs, mine, adds = tattoos.read(src)['characters'], tattoos.read(b)['characters'], []
    for who in WHO:
        have = mine.get(who, {}).get('have', {})
        adds += [{'owner': who, 'item': t} for t, v in theirs.get(who, {}).get('have', {}).items() if v.get('owned') and t not in have]
    b, ok, bad = _many(b, adds, lambda x, a: tattoos.apply(x, {'add': a})[0])
    book.came('tattoos', len(ok), len(adds))
    book.stayed('tattoos_unknown', len(bad))
    return b


def _garages(b, src, chapter, book):
    theirs, mine = neon_properties.read(src)['garages'], neon_properties.read(b)['garages']
    have = {g['id'] for g in mine if g['owned']}
    left = [g for g in theirs if g['owned'] and g['id'] not in have and not g.get('notInGame')]
    give = [g['id'] for g in left if g['how'] in ('buy', 'reward', 'bonus')]
    book.stayed('garages_story', len(left) - len(give))
    if chapter < 2:
        book.stayed('garages_ch2', len(give))
        return b
    b, ok, bad = _many(b, give, lambda x, ids: neon_properties.apply(x, ids)[0])
    book.came('garages', len(ok), len(give))
    return b


def _cars(b, src, chapter, book):
    """The cars with the look they have in the main save (neon_vehicles.car_look: every part), on the phone list."""
    st = _veh_state(src)
    picks = []
    for c in neon_vehicles.my_cars(st) if st and not st.get('why') else []:
        if not c.get('id'):
            book.stayed('cars_unknown')
            continue
        look = neon_vehicles.car_look(src, c['k']) if c.get('k') else None
        p = '%s|x=%s' % (look['id'], look['parts']) if look else c['id']
        # 2.1.13: the car keeps its row's own preset (OriginalPresets: a one-off stays that one-off, a plain car stays plain;
        # neon_vehicles.pick_entry o=). Without it a look takes its model's plain preset
        pr = neon_vehicles._row_preset(st, c['row']) if look and isinstance(c.get('row'), int) else None
        if pr:
            q = '%s|o=%08x' % (p, pr)
            e = neon_vehicles.pick_entry(q)
            if e is not None and not e.get('refused'):
                p = q
        if neon_vehicles.pick_entry(p) is None or neon_vehicles.pick_entry(p).get('refused'):
            p = c['id']
        if p not in picks:
            picks.append(p)
    if chapter < 2:
        book.stayed('cars_ch2', len(picks))
        return b
    room = max(0, ROWS_MAX - _veh_state(b)['rows'])
    b, ok, bad = _many(b, picks[:room], lambda x, ids: neon_vehicles.add_phone_cars(x, ids, skip_owned=True)[0])
    plain = [p.split('|')[0] for p in bad if '|' in p]
    b, ok2, lost = _many(b, plain, lambda x, ids: neon_vehicles.add_phone_cars(x, ids, skip_owned=True)[0])
    book.came('cars', len(ok) + len(ok2), len(picks))
    book.stayed('cars_room', len(picks) - min(room, len(picks)))
    book.stayed('cars_unknown', len(lost) + len(bad) - len(plain))
    return b


def _problems(b):
    r = save_doctor.scan(b)
    return {p['id'] for p in r.get('problems', [])} if r.get('ok') else None


def carry(target, source, want, log=None):
    """The story of `target` (a save the game wrote before the mission), the things `want` (ids of PARTS) of `source` (the
    user's main save). -> (save bytes, {'brings', 'stays', 'warnings', 'story'}). Raises SaveError: bad_request (nothing to
    bring), story_unreadable, story_moved (a writer touched a section outside THINGS: never written), verify_failed."""
    want = [p for p in PARTS if p in (want or ())]
    if not want:
        raise SaveError('bad_request')
    at = story(target)
    if at is None or story(source) is None:
        raise SaveError('story_unreadable')
    before, b, book = _problems(target), target, _Book()
    steps = {'money': lambda x: _purse_in(x, source, want, book), 'guns': lambda x: _guns(x, source, at['done'], book), 'clothes': lambda x: _clothes(x, source, at['chapter'], at['done'], book),
             'tattoos': lambda x: _tattoos(x, source, book),
             'cars': lambda x: _cars(_garages(x, source, at['chapter'], book), source, at['chapter'], book)}
    for p in [x for x in want if x != 'skills'] if 'money' in want else ['money' if x == 'skills' else x for x in want]:
        try:
            b = steps[p](b)
        except _BAD as e:                   # one part that cannot come never stops the others; the page says which one stayed
            book.stayed(p + '_failed')
            if log:
                log('time machine: %s stayed behind (%s: %s)' % (p, type(e).__name__, str(e)[:120]))
    after = _problems(b)
    new = sorted((after or set()) - (before or set()))
    fixes = [i for i in new if i.startswith(('hidden:', 'story:'))]       # added clothes the wardrobe would hide, or a story set
    if fixes:
        b, _ = save_doctor.fix(b, fixes)
        new = sorted((_problems(b) or set()) - (before or set()))
    if any(i.startswith(('story:', 'broken:')) for i in new):
        raise SaveError('verify_failed')
    if 'money' in want and at['chapter'] < 2 and any(x['id'] == 'money' for x in book.brings):
        book.warn('ch2_takes')
    b = settle(b)
    check_story(target, b)
    if not book.brings:
        book.warn('nothing_new')
    return b, {'brings': book.brings, 'stays': book.stays, 'warnings': book.warnings,
               'story': {'chapter': at['chapter'], 'next': at['next'], 'title': TITLE.get(at['next'], '')}}


def settle(b):
    """The same save with the zero bytes the game writes after its JSON (Save Garage's writers keep the old length)."""
    ents, secs, gaps, head, tail = money._load(b)
    return money._rebuild(head, ents, secs, gaps, tail)


def check_story(a, b):
    """Every section outside THINGS is the same, byte for byte, the same sections stand in the same order, and the whole
    document reads."""
    ea, sa = money._load(a)[:2]
    eb, sb = money._load(b)[:2]
    if [e[0] for e in ea] != [e[0] for e in eb]:
        raise SaveError('verify_failed')
    if any(x != y for e, x, y in zip(ea, sa, sb) if e[0] not in THINGS):
        raise SaveError('story_moved')
    for e, x, y in zip(ea, sa, sb):
        if x != y:
            json.loads(y)
    same_story(a, b)


def same_story(a, b):
    # the story as story() reads it (missions done, chapter, next; also from the stats section that THINGS lets writers
    # touch) is the same in b as in a (review 2026-12-16)
    if story(a) != story(b):
        raise SaveError('story_moved', 'story read')
