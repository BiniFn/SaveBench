# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Astra XO (JazzBuzz), 2026-12-16. GPL-3.0.
"""Game modes: one tap changes how a story save plays (Testing section, Trial).

A mode is a list of steps, each one a writer this editor already has (Save Garage's modules in engine/sgx, our own money,
profile and garage writers), run one after another on the same save; only Hunted writes a place of its own. The steps and
what is known about each on a PS5: research 2026-12-16, Desktop\\Astra XO\\research\\killer-feature-2026-12-16\\modes
(NOTES.md, recipes.json). No mode touches the story: sections outside a mode's own list stay byte for byte (check).

  tank       Unstoppable: four bars 100, top strength / cardio / Focus (Jason's strength 3: 4 is a known PS5 bug), health
             250, full armour, full Focus meter, skills 99, pockets full, six combat cheats unlocked
  survivor   Survivor: $100, the bars a new game starts with, levels 0, no vest, health 50 at 21:30
  godfather  Godfather: bank full, Professional, Hot Together, every garage that can be bought (from chapter 2: the story
             gives its own garages itself), noon
  hunted     Hunted: every gang the save knows wants revenge now (Enterprises.GangsData: EscalationTargets 1-3,
             EscalationTimestamp in game seconds, EscalationSource; 354 of 510 game-written saves have an escalated gang, set
             by a mission, a robbery or a raid on a compound). What the game does with it after loading is NOT known yet

Bytes in, bytes out; nothing here talks to a console, a server or a file."""
import json

from . import money
from . import neon_profile
from . import neon_properties
from . import timemachine
from .money import SaveError
import challenges, consumables, featurelib as fl, gangs, levels, player, world

WHO = ('lucia', 'jason')
TOP = ((100, 100, 100, 100), (100, 100, 100, 100))            # health, stamina, melee, Focus: Lucia, Jason
NEW_GAME = ((65, 65, 75, 50), (85, 60, 75, 55))               # what every game-written new game starts with
POCKETS = ['%08x' % fl.joaat(x) for x in ('consumable_pocket_bullshark_001', 'consumable_pocket_pills_001')]     # Adrenaline, Zombix
CHEATS = ['aa4633e9', '9dee5781', '3adb11e6', '813bb5b8', 'c8ebd173', '19129ec4']      # Body Armor, Max Ammo, Infinite Ammo, No Reload, Unlimited Focus, No Fall Damage
INV, STAT, CHAR, LOOK, LEDGER, PED, PHYS = 0xd3f59a5e, 0x0635cbd9, 0x22a87829, 0x9653b39d, 0x6296c122, 0xe528fe31, 0x46f14889
CLOCK, LISTS, TRACK = {0x765fb4e3, 0x5399d3f4, 0xec2a7ce9}, {0x6df5d2cf, 0x7f587594}, 0x3000010d
GANGS, SPAWN, FOUND, CARDS = 0xdee848ca, 0xec2a7ce9, 0x940e954d, 0xe4fcc5fa
# a compound of each gang: what the game names as the reason when a raid woke the gang (EscalationSource in game-written saves)
REASON = {0x4bb8431d: 0x0199cf00, 0x6ffb4018: 0x2163727e, 0xb94fc338: 0xc41c3def, 0x9386ea4c: 0x8e304ce4, 0x15ec0179: 0x3953cce8,
          0x7f850cc4: 0x96c8a5c5, 0x3a6b47cb: 0x9571600d, 0x0f9c45d3: 0xcbc14f15, 0x0869eb84: 0xdfbba237}


def _money(b, to):
    rows = [x for x in timemachine._purse(b) if x['kind'] in to]
    up = [(x, x['max'] if to[x['kind']] == 'max' else to[x['kind']]) for x in rows]
    up = [(x, v) for x, v in up if v != x['value']]
    return money.patch(b, [timemachine._change(x, v) for x, v in up])[0] if up else b


def _bars(b, to):
    """The four bars of both, with our own skill writer (Save Garage's growth.py cannot read all four in some saves)."""
    up = [(x, to[x['inv']][x['idx']]) for x in timemachine._purse(b) if x['kind'] == 'skill' and x['value'] != to[x['inv']][x['idx']]]
    return money.patch(b, [timemachine._change(x, v) for x, v in up])[0] if up else b


def _vest(b, on):
    edit = {c['key']: {'vest': True} if on else {'removeVest': True} for c in player.read(b).get('characters') or []
            if ((c.get('vest') or {}).get('state') == 'can_add' if on else (c.get('vest') or {}).get('canRemove'))}
    return player.apply(b, edit)[0] if edit else b


def _hot(b):
    rows = [x for x in money.scan(b)['items'] if x['kind'] in ('relationship', 'rellock') and x['value'] < x.get('max', 0)]
    return money.patch(b, [timemachine._change(x, x['max']) for x in rows[:1]])[0] if rows else b


def _pro(b):
    who = [r['inv'] for r in neon_profile.read(b) if not r['done']]
    return neon_profile.apply(b, who)[0] if who else b


def _garages(b):
    # the garages a player buys (or gets as a bonus), from chapter 2 on, as timemachine._garages: the story gives and takes
    # its own safehouses itself, and before chapter 2 there is no Real Estate app (review 2026-12-16)
    at = timemachine.story(b)
    if not at or at['chapter'] < 2:
        return b
    ids = [g['id'] for g in neon_properties.read(b)['garages'] if not g['owned'] and not g.get('wait') and not g.get('notInGame') and g.get('how') in ('buy', 'bonus')]
    return neon_properties.apply(b, ids)[0] if ids else b


def revenge(b):
    """{gang id (8 hex): (targets, at, reason)} of the gangs the save knows, and the save's own game time in seconds."""
    s = fl.Save(b)
    now = json.loads(s.text(SPAWN))['$0x24d043f2']['$0xec2a7ce9']['$0x45a134ec']['$0xdee94c27']['$0x98775f68']
    rows = json.loads(s.text(GANGS))[fl.CODE]['$0xdee848ca'][fl.key('GangsData')]
    return {'%08x' % (g[fl.key('Id')] & 0xffffffff): (g['$0xb3d8cbee'], g['$0xd483411d'], g['$0xac9c1132'] & 0xffffffff)
            for g in rows if g['$0xbbedf3bc'] is True}, now


def _hunted(b):
    s = fl.Save(b)
    known, now = revenge(b)
    if not known:
        raise SaveError('not_in_save')
    t = s.text(GANGS)
    at, _ = fl.walk(t, fl.CODE, '$0xdee848ca', fl.key('GangsData'))
    edits = []
    for es, _ in fl.elements(t, at):
        m = {k: (vs, ve) for k, vs, ve in fl.members(t, es)}
        gid = '%08x' % (int(t[slice(*m[fl.key('Id')])]) & 0xffffffff)
        if gid in known:
            new = {'$0xb3d8cbee': 3, '$0xd483411d': now, '$0xac9c1132': known[gid][2] or REASON.get(int(gid, 16), 0)}
            edits += [(m[k], b'%d' % v) for k, v in new.items()]
    for (vs, ve), new in sorted(edits, reverse=True):
        t = t[:vs] + new + t[ve:]
    s.set_text(GANGS, t)
    out = s.build()
    if any(v[0] != 3 or v[1] != now for v in revenge(out)[0].values()):
        raise SaveError('verify_failed')
    return out


def _lv(muscle_l, muscle_j, rest):
    return {'lucia': {'muscle': muscle_l, 'cardio': rest, 'focus': rest}, 'jason': {'muscle': muscle_j, 'cardio': rest, 'focus': rest}}


# mode: (picture id of the page, sections it may change, [(step code, writer)])
MODES = {
    'tank': ('bolt', {PED, LOOK, CHAR, STAT, PHYS, INV, TRACK} | LISTS, [
        ('tank_health', lambda b: world.apply(b, {'health': 250.0, 'armour': 'full'})[0]),
        ('tank_vest', lambda b: _vest(b, True)),
        ('tank_bars', lambda b: _bars(b, TOP)),
        ('tank_levels', lambda b: levels.apply(b, _lv(4, 3, 3))[0]),
        ('tank_focus', lambda b: player.apply(b, {w: {'meter': 'full', 'skills': 99} for w in WHO})[0]),
        ('tank_pockets', lambda b: consumables.apply(b, {w: POCKETS for w in WHO})[0]),
        ('tank_cheats', lambda b: challenges.apply_cheats(b, {'cheats': CHEATS, 'story_flag': True})[0])]),
    'survivor': ('undo', {PED, LOOK, CHAR, STAT, PHYS, INV, LEDGER} | CLOCK, [
        ('low_money', lambda b: _money(b, {'bank': 100, 'cash': 100, 'savings': 0})),
        ('low_bars', lambda b: _bars(b, NEW_GAME)),
        ('low_levels', lambda b: levels.apply(b, _lv(0, 0, 0))[0]),
        ('low_vest', lambda b: _vest(b, False)),
        ('low_night', lambda b: world.apply(b, {'health': 50.0, 'time': {'hour': 21, 'minute': 30}})[0])]),
    'godfather': ('star', {INV, STAT, CHAR, LEDGER, GANGS, FOUND, CARDS} | LISTS | CLOCK, [
        ('god_money', lambda b: _money(b, {'bank': 'max'})),
        ('god_pro', _pro),
        ('god_hot', _hot),
        ('god_garages', _garages),
        ('god_noon', lambda b: world.apply(b, {'time': {'hour': 12, 'minute': 0}})[0])]),
    'hunted': ('weapon', {GANGS}, [('hunted_all', _hunted)]),
}
WARN = {'tank': ['cheats_stop_saving'], 'survivor': ['mode_lowers'], 'godfather': [], 'hunted': ['mode_unknown']}


def apply(b, mode, log=None):
    """The save with `mode` on. -> (bytes, {'brings', 'stays', 'warnings'}) in codes, as timemachine.carry. A step that this
    save cannot take stays out and is named; one that changes nothing (the save has it already) is named in 'already'.
    SaveError 'nothing_new' when no step changed anything, 'story_moved' when one changed a section outside the mode's
    list (nothing is given back then)."""
    if mode not in MODES:
        raise SaveError('bad_request')
    _, may, steps = MODES[mode]
    out, brings, stays, already = b, [], [], []
    for code, fn in steps:
        try:
            new = fn(out)
        except timemachine._BAD as e:
            stays.append({'id': code, 'n': 1})
            if log:
                log('game mode %s: %s stayed out (%s: %s)' % (mode, code, type(e).__name__, str(e)[:120]))
            continue
        if new != out:
            brings.append({'id': code, 'n': 1, 'of': None})
        else:
            already.append({'id': code})
        out = new
    if not brings:
        raise SaveError('nothing_new')
    out = timemachine.settle(out)
    check(b, out, may)
    return out, {'brings': brings, 'stays': stays, 'already': already, 'warnings': list(WARN[mode])}


def check(a, b, may):
    ea, sa = money._load(a)[:2]
    eb, sb = money._load(b)[:2]
    if [e[0] for e in ea] != [e[0] for e in eb]:
        raise SaveError('verify_failed')
    for e, x, y in zip(ea, sa, sb):
        if x != y:
            if e[0] not in may:
                raise SaveError('story_moved', '%08x' % e[0])
            json.loads(y)
    timemachine.same_story(a, b)
