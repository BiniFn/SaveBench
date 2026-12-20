# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
"""Inspect save (2026-12-10; a user on Discord: "can i inspect whats in them?", the owner: "tell us exactly what the
save has"). report(b) -> a JSON-ready report of what save b holds, for anyone who wants to look at a save before it goes
on a PS5 (the saves people share as ZIPs). Read only: it never changes the save, and it writes nothing anywhere.

Every number comes from a reader the editor already has; this module only gathers them:
  basics      story and overall completion (Save Garage's stats reader, sgx/featurelib Stats: totalprogressmade, as
              explore_trials._facts and app.swap_info read it), the game's save time (sgx/collectibles2._save_time), the
              story missions Save Doctor knows (save_doctor.MISSIONS / scan()['missions']), and money.scan's rows:
              relationship, death & arrest record, per character skills, health, armour, Focus and criminal profile
  money       money.scan: bank, savings, cash per character, and its unsorted money rows ('other', which the money page
              lists as "Other item"). No row is $0: the game keeps no row for a zero balance, and the editor's money page
              says so (i18n 'zero': "Zero balances are not stored", 'noJasonCash': "Jason has $0 cash in this save. The
              game keeps no row for $0"). But no bank (savings) row while a last ledger record of that account is above
              0: the balance is not known, so it is None and named in 'missing'. The unsorted rows are listed apart
              (21 early saves here hold one of $100-$200 with every ledger at 0: the bank is $0 there)
  cars        neon_vehicles.my_cars (the player's list, as Your cars and Save Swap show it), its garages (garage_map),
              what the Car Studio reads on a car (own_copies: rim, paint job, tuning parts), Turbo / Transmission /
              Nitrous (money.scan's upgrades row) and Save Doctor's tracker findings
  clothes     per character: neon_outfits.garments (owned, in a locker), money.scan's clothing rows (catalog pieces,
              extras, saved outfits, the game's Saved Outfits list) and neon_outfits.outfits (the outfit worn now)
  weapons     per character: neon_weapons.guns (each gun the character has: owned, or kept in storage; its worn finish;
              the ammo with its cap; its 'tool' rows, 2 per character, and a gun not owned are left out) and
              money.scan's ammo types and parts & finishes rows
  cheats      money.scan's record set "Cheat unlocks" (done of total)
  progress    money.scan: collectibles, map, the record sets (achievements, action awards, challenge sets), shooting
              range gold medals, garages & properties owned
  watch       save_doctor.scan(b, room): its findings (things that can stop a mission, such as Mud Club shop clothes
              owned before Thrillbillies), the save health score and the "Stuck on a mission?" list
A part that does not read is None and named in 'missing'; so is a value inside a part whose reader fails or that is not
known: money.bank, money.savings, basics.story, basics.completion, basics.gameSaved, basics.missions,
clothes.<who>.owned, clothes.<who>.outfits, weapons.<who>.guns and weapons.<who>.ammo. Nothing is guessed. The report
holds no file name, folder, path or account: only what the save holds. A car's tuning parts are what its record holds:
a save does not say which of them the game fitted at the factory, so no "modded" verdict is made.
"""
import hashlib
import struct

from . import money as M

WHO = ('Lucia', 'Jason')
V = 1
HAS = ('owned', 'storage')                    # neon_weapons.SLOT_KIND: the guns a character has ('tool' and 'unowned' are not)
CHEATS = 'Cheat unlocks'                      # money.record_items' name of the 62 cheat records (unlocks.json 'records')
_READ = (M.SaveError, ValueError, KeyError, IndexError, TypeError, AttributeError, struct.error, ImportError, OSError)


def _vm(i):
    return {'v': i.get('value', 0), 'max': i.get('max')} if i else None


def _rows(items, kind, inv=None):
    return [i for i in items if i['kind'] == kind and (inv is None or i.get('inv') == inv)]


def _one(items, kind, inv=None):
    r = _rows(items, kind, inv)
    return r[0] if r else None


def _basics(b, items, doc):
    out = {'story': None, 'completion': None, 'gameSaved': None}
    try:
        import collectibles2 as c2, featurelib as fl
        s = fl.Save(b)
        st = fl.Stats(s.text(fl.STATS))
        story, total = st.value(c2.TP, 'story'), st.value(c2.TP)
        out['story'] = round(min(float(story), 100.0), 1) if isinstance(story, (int, float)) else None
        out['completion'] = round(min(float(total), 100.0), 1) if isinstance(total, (int, float)) else None
        try:
            t = c2._save_time(s)
            out['gameSaved'] = t if isinstance(t, int) and t > 1000000000 else None
        except _READ:
            pass
    except _READ:
        pass
    from . import save_doctor as sd
    if doc and doc.get('ok') and doc.get('missionsKnown'):
        ms = [{'key': k, 'name': name, 'done': doc['missions'].get(k)} for k, h, name in sd.MISSIONS if h is not None]
        out['missions'] = ms
        out['missionsDone'] = sum(1 for m in ms if m['done'] is True)
    else:
        out['missions'], out['missionsDone'] = None, None
    rel, rec = _one(items, 'relationship'), _one(items, 'record')
    out['relationship'] = dict(_vm(rel), level=rel.get('level')) if rel else None
    out['record'] = {'deaths': rec.get('deaths'), 'arrests': rec.get('arrests')} if rec else None
    chars = []
    for n in (0, 1):
        prof = _one(items, 'profile', n)
        chars.append({'who': WHO[n],
                      'skills': [{'name': i['name'], 'v': i['value'], 'max': i.get('max')} for i in _rows(items, 'skill', n)],
                      'health': _vm(_one(items, 'health', n)), 'armour': _vm(_one(items, 'armour', n)),
                      'focus': _vm(_one(items, 'focus', n)), 'profile': prof.get('profile') if prof else None})
    out['chars'] = chars
    return out


def _bal(led):
    return led.get('balance') if isinstance(led, dict) and isinstance(led.get('balance'), (int, float)) else 0


MONEY_ROWS = {'pending': 'BuckMe pending', 'stash': 'Bed stash'}


def _money(items, info=None):
    """No row: $0 (the game stores no zero balance; see the docstring), unless a last ledger record says there is money:
    then None (not known). The unsorted money rows are listed in 'other', as the money page lists them."""
    info = info or {}
    # 2026-12-11: a bank with no money row has a row of its own now (engine/bank.py, 'empty': True, $0), so that money can be
    # put in. For this report it is still no row: when the last ledger record says there is money, the bank is not known
    one = lambda k: (lambda r: None if r and k == 'bank' and r.get('empty') else r)(_one(items, k))
    # 2026-12-11: BuckMe's pending money and the cash under the safehouse bed have rows of their own (engine/bank.py); they
    # were among the unnamed ones before. An account with nothing in it is not listed.
    other = [dict({'who': WHO[i['inv']] if i.get('inv') in (0, 1) else str(i.get('inv')), 'v': i['value']},
                  **({'name': MONEY_ROWS[i['kind']]} if i['kind'] in MONEY_ROWS else {}))
             for i in items if not i.get('src') and (i['kind'] == 'other' or (i['kind'] in MONEY_ROWS and i['value']))]
    bank_left = any(_bal(x) > 0 for x in (info.get('ledgers') or {}).values()) or _bal(info.get('ledger')) > 0
    return {'bank': one('bank')['value'] if one('bank') else (None if bank_left else 0),
            'savings': one('savings')['value'] if one('savings') else (None if _bal(info.get('savings')) > 0 else 0),
            'cash': [{'who': WHO[n], 'v': sum(i['value'] for i in _rows(items, 'cash', n))} for n in (0, 1)],
            'other': other}


def _cars(b, items, doc):
    from . import neon_vehicles as nv
    _, secs, _, _, _, i_inv, i_veh = nv._sections(b)
    st = nv._state(secs[i_inv], secs[i_veh])
    if not st or st.get('why') == 'layout' or not st.get('cols'):
        return None
    offer = nv.catalog_data()['offer']
    tuned = {}
    for mid in {c['id'] for c in nv.my_cars(st) if c.get('id')}:
        m = offer.get(mid) or nv.plain_of_id(mid)       # 2.1.13: '<id>_plain' (neon_vehicles._plain_entries)
        if m:
            for x in nv.own_copies(st, m):
                tuned[x['k']] = x
    up = _one(items, 'upgrades')
    upgrades = {c['key']: list(c.get('installed') or []) for c in (up or {}).get('cars') or []}
    trackers = {p['id'].split(':', 1)[1] for p in (doc or {}).get('problems') or [] if p['kind'] == 'tracker'}
    # the game's own name of a rim first (2026-12-11), ours behind it: "Sakiyama Cup Hero Rims (Race 008)"
    rims = {m: '%s (%s)' % (r['name'], r['label']) if r.get('name') else r['label'] for m, r in (nv.rims_data().get('by_m') or {}).items()}
    cars = []
    for c in nv.my_cars(st):
        key = st['row_keys'][c['row']]
        k = '%08x' % key if key else None
        t = tuned.get(k) if k else None
        tid = k if key else 'g%s' % c['g']                      # save_doctor._cars' finding id: tracker:<key> or tracker:g<guid>
        cars.append({'name': c.get('app') or c['name'], 'model': c.get('game') or c['name'], 'where': c['where'],
                     'garage': c.get('propName'), 'plate': c.get('plate'), 'pending': c['pending'], 'cut': c['cut'],
                     'rim': (rims.get(t['rim']) or t['rim']) if t and t['rim'] else None, 'paintJob': bool(t and t['paint']),
                     'parts': sorted(t['mods']) if t else [], 'upgrades': upgrades.get(k, []) if k else [],
                     'tracker': tid in trackers})
    gm = nv.garage_map(st)
    spots = sum(g['spots'] for g in gm)
    props = _one(items, 'properties')
    return {'count': len(cars), 'garages': len(gm), 'spots': spots, 'free': spots - sum(len(g['cars']) for g in gm),
            'limit': nv.LIMIT, 'cut': sum(1 for c in cars if c['cut']), 'properties': _vm(props),
            'tuned': sum(1 for c in cars if c['parts'] or c['paintJob'] or c['upgrades']), 'list': cars}


def _clothes(b, items):
    from . import neon_outfits as no
    out = []
    for n in (0, 1):
        c = {'who': WHO[n], 'owned': None, 'locker': None, 'catalog': _vm(_one(items, 'wardrobe', n)),
             'extras': _vm(_one(items, 'garments', n)), 'outfits': None, 'named': _vm(_one(items, 'named', n)), 'worn': None}
        try:
            g = no.garments(b, n)
            if g.get('ok'):
                c.update(owned=g['owned'], locker=g['locker'])
        except _READ:
            pass
        try:
            o = no.outfits(b, n)
            if o.get('ok'):
                c['outfits'] = {'v': o['filled'], 'free': o['room']}
                a = next((s for s in o['slots'] if s['active']), None)
                c['worn'] = {'name': a['name'], 'pieces': a['pieces']} if a else None
        except _READ:
            pass
        out.append(c)
    return out


def _weapons(b, items):
    from . import neon_weapons as nw
    out = []
    for n in (0, 1):
        c = {'who': WHO[n], 'guns': None, 'ammo': None, 'ammoTypes': _vm(_one(items, 'ammotypes', n)),
             'kits': _vm(_one(items, 'gunkits', n))}
        try:
            g = nw.guns(b, n)
            c['guns'] = [{'name': x['name'] or 'Weapon %s' % x['hash'], 'where': x['slot'], 'finish': x['worn']} for x in g['guns']
                         if x['slot'] in HAS]
            c['ammo'] = [{'name': a['name'] or 'Ammo %s' % a['hash'], 'v': a['qty'], 'max': a['cap']} for a in g['ammo']]
        except _READ:
            pass
        out.append(c)
    return out


def _progress(items):
    col = _one(items, 'collect')
    found = {'v': col['value'], 'max': col['max'] + col['held']} if col and isinstance(col.get('held'), int) else _vm(col)
    return {'collectibles': found, 'map': _vm(_one(items, 'fog')), 'medals': _vm(_one(items, 'medals')),
            'records': [{'name': i['name'], 'v': i['done'], 'max': i['total']} for i in _rows(items, 'trophyset') if i['name'] != CHEATS]}


def _watch(doc):
    if not doc or not doc.get('ok'):
        return {'ok': False, 'error': (doc or {}).get('error') or 'layout_changed'}
    keep = lambda p: {k: v for k, v in p.items() if k != 'items'}      # the piece ids: long and of no use to a reader
    return {'ok': True, 'score': doc.get('score'), 'count': doc.get('count'), 'tips': doc.get('tips'),
            'problems': [keep(p) for p in doc.get('problems') or []], 'checks': doc.get('checks') or [],
            'stuck': doc.get('stuck') or [], 'size': doc.get('size'), 'room': doc.get('room')}


def report(b, room=None):
    """What save b (bytes) holds: {'ok': True, 'v', 'size', 'sha1', 'basics', 'money', 'cars', 'clothes', 'weapons',
    'cheats', 'progress', 'watch', 'missing': [parts that did not read]}; {'ok': False, 'error', 'size'} for a save this
    editor cannot read at all. room: the PS5 slot's size limit for Save Doctor's size check (None: not checked).
    Never changes b."""
    b = bytes(b)
    out = {'ok': True, 'v': V, 'size': len(b), 'sha1': hashlib.sha1(b).hexdigest()}
    try:
        info = M.scan(b)
        items = info['items']
    except _READ as e:
        return {'ok': False, 'v': V, 'size': len(b), 'error': (str(e) if isinstance(e, M.SaveError) else '') or 'layout_changed'}
    try:
        from . import save_doctor
        doc = save_doctor.scan(b, room)
    except ImportError:
        doc = None
    missing = []
    for key, fn in (('basics', lambda: _basics(b, items, doc)), ('money', lambda: _money(items, info)),
                    ('cars', lambda: _cars(b, items, doc)), ('clothes', lambda: _clothes(b, items)),
                    ('weapons', lambda: _weapons(b, items)), ('progress', lambda: _progress(items))):
        try:
            out[key] = fn()
        except _READ:
            out[key] = None
        if out[key] is None:
            missing.append(key)
    ch = next((i for i in _rows(items, 'trophyset') if i['name'] == CHEATS), None)
    out['cheats'] = {'v': ch['done'], 'max': ch['total']} if ch else None
    if ch is None:
        missing.append('cheats')
    out['watch'] = _watch(doc)
    if not out['watch']['ok']:
        missing.append('watch')
    out['missing'] = missing + _gaps(out)
    return out


def _gaps(out):
    """The values inside a part that read whose own reader failed (None), by name."""
    gaps = ['money.' + k for k in ('bank', 'savings') if out.get('money') and out['money'][k] is None]
    b = out.get('basics')
    if b:
        gaps += ['basics.' + k for k in ('story', 'completion', 'gameSaved', 'missions') if b.get(k) is None]
    for c in out.get('clothes') or []:
        gaps += ['clothes.%s.%s' % (c['who'], k) for k in ('owned', 'outfits') if c.get(k) is None]
    for c in out.get('weapons') or []:
        gaps += ['weapons.%s.%s' % (c['who'], k) for k in ('guns', 'ammo') if c.get(k) is None]
    return gaps
