# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
"""2026-12-16 Outfit studio 2 (Trial): the room in a character's list of things (Items) for the clothes an outfit adds, and one
more place rule. Nothing here writes a save by itself.

THE ITEM LIMIT. The Outfit editor (engine/sgx/outfiteditor.py: Save Garage by NotHGM, https://github.com/NotHGM/save-garage,
GPL-3.0 with the terms in NOTICE-SaveGarage, changed) adds every catalogue garment an outfit names that the character does not
own yet, through Save Garage's items.apply. That stops an add at money.ITEM_MAX (5,492, the most its author has seen the game
write) + ITEM_HEADROOM (300), or what the save has already. The owner's PS5 itself loads and saves Lucia with more: ten days of
the game's own autosaves hold 7,163 to 7,217 (app.TATTOO_ITEMS_SEEN; tattoos already go past Save Garage's stop, app._TattooItems).
108 of 629 real saves here had no room for one more Lucia piece, so no new piece could go into any of her outfits, while the
check said "fine" (the save audit of 2026-12-16, bug 1). So for outfits only, the same rule with the newer number:
cap(n) = max(SEEN + HEAD, n). apply() is the Outfit editor's apply with an `items` whose apply is items.apply with that rule;
no global of engine/sgx changes, so every other feature (the Items page, gifts, all clothes, guns, tattoos ...) keeps its own
stop. check() says item_limit BEFORE the write, with the outfit place and the first piece that has no room, so the check of
one place (app.outfit_editor_check) and Prepare (app._oe_write) say the same. lookcodes' room() uses over() too.

TWO EARRINGS (the save audit, bug 2). Save Garage's equip gives a wardrobe slot only to catalogue 'clothing'
(equip._slot_of_kit), so an earring (kind 'piercing') the character does not own is never compared: two earrings at one place
passed, the write added the second to the wardrobe with the catalogue's slot, and from then on the outfit was refused for ever
(slot_clash). places() looks at each changed place as it will be after the write: a piece the write adds gets the catalogue's
slot, as its new wardrobe row will have it; so does an earring not owned that the write does not add (item list 1,
let in only by allowUnwritten): it sits at its catalogue place all the same. A record the save holds exactly so already is
never refused here."""
import types

import equip
import featurelib as fl
import items
from . import money as sgmoney

SEEN = 7217              # the most things one character had in the game's own saves here (app.TATTOO_ITEMS_SEEN)
HEAD = 300               # as far past it as Save Garage lets an add go past its own number (money.ITEM_HEADROOM)


def cap(n):
    """The most things an outfit's write may leave a character with that has n now: never less than it has."""
    return max(SEEN + HEAD, n)


def over(n, add):
    """Whether adding `add` things to a list of n passes cap(n). Adding none never does (money.item_over's rule)."""
    return add > 0 and n + add > cap(n)


def detail(who, n, add):
    """item_limit's detail in Save Garage's words (money.item_detail): 'lucia: 7300 in use, 400 to add, at most 7517'."""
    return '%s: %d in use, %d to add, at most %d' % (who, n, add, cap(n))


def _item_limit(who, n, add):
    return fl.FeatureError('item_limit', detail(who, n, add))


class _Items:
    """Save Garage's items module as the Outfit editor sees it here: everything as it is, but apply stops at cap(), not at
    its own number. apply is items.apply itself (Save Garage by NotHGM, GPL-3.0, changed: only the two names below) run
    with a copy of its module's globals, so items.item_over stays what it is for everybody else."""

    def __init__(self, mod):
        self._mod = mod
        g = dict(vars(mod), item_over=over, item_limit=_item_limit)
        f = mod.apply
        self.apply = types.FunctionType(f.__code__, g, f.__name__, f.__defaults__, f.__closure__)

    def __getattr__(self, name):
        return getattr(self._mod, name)


def _OE():
    import outfiteditor
    return outfiteditor


def apply(b, edit):
    """The Outfit editor's apply (outfiteditor.apply, Save Garage by NotHGM, GPL-3.0, changed: its `items` is _Items) ->
    (new bytes, log). Its own check and every refusal stay; only the item stop is cap()."""
    OE = _OE()
    f = OE.apply
    g = dict(vars(OE), items=_Items(OE.items))      # a fresh copy each time: a later change of OE's globals is seen
    return types.FunctionType(f.__code__, g, f.__name__, f.__defaults__, f.__closure__)(b, edit)


def _texts(b):
    OE = _OE()
    s = fl.Save(b)
    return s.text(OE.SEC), s.text(sgmoney.SEC_INV)


def _changed(OE, t, plan):
    """{who: [slot]} of the places whose record the edit changes (OE.apply writes only those)."""
    spans = OE.O._layout(t)
    out = {}
    for who, (slots, _ack, _unt) in plan.items():
        for si, (kits, label, flag) in slots.items():
            if t[spans[who][si][0]:spans[who][si][1]] != OE.O.record_text(si, kits, label, flag):
                out.setdefault(who, []).append(si)
    return out


def adds(b, edit):
    """{who: [(garment, place)]}: the garments the edit's write adds to each character's wardrobe first, in OE.apply's order
    (catalogue clothes of that character it does not own, never the body armour: items.OWNER_ONLY), each with the first
    place that names it. {} when nothing is added. Shapes and layout raise as OE.apply raises them."""
    OE = _OE()
    plan = OE._norm(edit)
    if not plan:
        return {}
    t, inv = _texts(b)
    writes = _changed(OE, t, plan)
    out = {}
    for who in OE.WHO:
        if who not in writes:
            continue
        ev = OE._Evidence(t, inv, who)
        want = []
        for si in writes[who]:
            for g, _ in plan[who][0][si][0]:
                if ev.catalog(g) == 'mine' and g not in [x for x, _ in want] and g not in items.OWNER_ONLY:
                    want.append((g, si))
        if want and not ev.inv_ok:
            raise fl.FeatureError('items_layout')
        new = [(g, si) for g, si in want if g not in ev.owned]
        if new:
            out[who] = new
    return out


def _rows(b, who, new):
    """How many things items.apply writes for those garments (its own plan; one a garment as far as seen). len(new) when
    its plan can't be made here: apply then refuses for its own reason."""
    try:
        t = fl.Save(b).text(items.SEC)
        plans, _ = items._plans(t, items._choice({'add': [{'owner': who, 'item': '%08x' % g} for g, _ in new]}))
        return len(plans[who].rows) if who in plans else 0
    except (fl.FeatureError, KeyError, ValueError, TypeError, IndexError):
        return len(new)


def check(b, edit):
    """Raises item_limit (a FeatureError, as OE's refusals: .part 'outfitEditor', .field '<who>:<place>', detail '<piece hex>
    (<counts>)') when the edit's write would pass cap() for a character: the place and the first piece that has no room."""
    OE = _OE()
    add = adds(b, edit)
    if not add:
        return
    have = sgmoney.item_counts(b)
    for who, new in add.items():
        n = have.get(OE.WHO.index(who))
        if n is None:
            continue                                  # the list can't be counted: items.apply refuses for its own reason
        k = _rows(b, who, new)
        if over(n, k):
            g, si = new[min(max(cap(n) - n, 0), len(new) - 1)]
            e = fl.FeatureError('item_limit', '%08x (%s)' % (g & 0xffffffff, detail(who, n, k)))
            raise OE._where(e, who, si)


def places(b, edit):
    """Raises slot_clash (as OE's, with the piece: the later of two, detail its 8 hex) for a changed place where two pieces
    will sit at one wardrobe slot after the write (TWO EARRINGS in the docstring), unless the save holds that record exactly
    so already. Save Garage's own rule decides (outfiteditor.slot_clash: tights may go under underwear)."""
    OE = _OE()
    plan = OE._norm(edit)
    if not plan:
        return
    t, inv = _texts(b)
    writes = _changed(OE, t, plan)
    for who, sis in writes.items():
        ev = None
        for si in sis:
            kits, label, flag = plan[who][0][si]
            if len(kits) < 2:
                continue
            if ev is None:
                ev = OE._Evidence(t, inv, who)
            if ev.recs.get(si) is not None and (tuple(ev.recs[si][0]), ev.recs[si][1], ev.recs[si][2]) == (tuple(kits), label, flag):
                continue
            at = []
            for g, _ in kits:
                sl = equip._kit_slot(g, ev.rowmap)
                it = items.ITEMS.get(g) or {}
                # the slot its new wardrobe row gets (items.apply writes the catalogue's); a piercing not owned too, also one
                # of item list 1 that only allowUnwritten lets in (no row is added, yet it sits at its catalogue place)
                if sl is None and ev.inv_ok and g not in ev.owned and (it.get('k') == 'piercing' or (
                        ev.catalog(g) == 'mine' and g not in items.OWNER_ONLY)):
                    s = it.get('s')
                    sl = int(s, 16) if s else None
                if OE.slot_clash(at + [(g, sl)]):
                    raise OE._where(fl.FeatureError('slot_clash', '%08x' % (g & 0xffffffff)), who, si)
                at.append((g, sl))
