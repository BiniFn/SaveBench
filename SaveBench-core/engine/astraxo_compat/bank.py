# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Modified by Astra XO (JazzBuzz), 2026-12. This is a modified version, not the official Save Garage; NotHGM does not
# make, check or support it. See NOTICE.md.
"""Money that can be spent (Trial, 2026-12-11; the owner, with a picture of Save Garage's Money page: "check save garage
source how it works and make it same exactly").

How the game keeps the money in the bank (Save Garage, engine/sgx/money.py, checked on PS5s; and the 23 different saves of
this PC that have a bank, 2026-12-11). BuckMe's account has boxes of its own, one more for every tier the story gives:

    Standard 15,000   Silver 85,000   Gold 400,000   Premium 1,500,000        (2,000,000 in all)

Shops spend only from the first money row of each of these boxes: that sum, with the pending money, is the game's own
figure for money in the bank (stat 262; so in 11 of the 22 different banks here, in 10 the figure is of an earlier moment,
and one was written by this editor and not yet saved again by the game). Money anywhere else under the account is shown by the
BuckMe app and cannot be spent: in a Family Savings box (400,000 / 500,000 / 1,000,000: up to 0.9.3 this editor put it
there), or in a second, third ... row of a box. So this module fills the account's own boxes first, always.

rows(v, n) are the money rows of one character inventory for money.scan:

    bank     value      what the BuckMe app shows                     safe   what the own boxes hold: the safe maximum
             spend      the part shops can spend                      stuck  value - spend
             tier       standard | silver | gold | premium            boxes  [[capacity, money now or None (not there yet)]]
             wrongBoxes Family Savings boxes under the bank, wrongLimit what they add to the limit the BuckMe app shows
             empty      the account holds $0: no money row yet, one is added
    savings  safe       2,000,000 (its five boxes); extraBoxes: more 1,000,000 boxes than the game has
    pending  safe       BuckMe's pending money: 100 payments of half the BuckMe limit; payment: that half, waiting: how many
                        wait now. The game pays them in one by one while there is room (NexusRisen, PS5, 2026-12-02)
    stash    safe       the cash boxes under the safehouse bed (ten of 20,000), count: how many boxes

`max` is the most that is written at all. Up to `safe` the money can be spent; above it, up to 999,999,999, the game shows
it and shops still spend only `safe` of it (999,999,999 shown on the owner's PS5, 2026-12-01; his word of 2026-12-05: do
not block BuckMe). The page asks before it goes there.

write(b, before, wants) writes every money change of one Prepare on the finished save, all or nothing: the rows are found
again (an edit before it may have moved them), and after writing every money amount and every other inventory row is
checked. Errors: BankError(code), money.patch raises it as SaveError(code).
"""
import json

from . import money as sgm

KINDS = ('bank', 'savings', 'cash', 'pending', 'stash')
SHOW_MAX = 999999999                     # money.ACCOUNT_MAX, sgm.BANK_CEILING
TIERS = ('standard', 'silver', 'gold', 'premium')      # sgm.TIERS; the game calls its 'black' Premium on a PS5
BIGGEST = sgm.BIG_BOXES[2]               # the 1,000,000 box: more copies of it hold what is above the safe maximum


class BankError(Exception):
    def __init__(self, code, detail=''):
        super().__init__(code)
        self.detail = detail


# ---- read ----

def _spend(boxes):
    """What shops can spend: the first row of each of the account's own boxes (and a box no table knows, as it is)."""
    return sum(x['first'] for x in boxes if x['cap'] is not None) + sum(x['qty'] for x in boxes if x['cap'] is None and not x['foreign'])


def _extra_savings(boxes):
    """The 1,000,000 boxes under Family Savings after the first: the game has one, up to 0.9.3 this editor added more."""
    return [x for x in boxes if x['box'] == BIGGEST[0]][1:]


def _bank_row(boxes):
    own = sgm._checking_caps(boxes)
    rows = [x['money_row'] for x in boxes if x['money_row'] is not None]
    if not rows and not own:
        return None
    first = next((x for x in boxes if x['cap'] is not None), None)
    value, spend, wrong = sum(x['qty'] for x in boxes), _spend(boxes), [x for x in boxes if x['foreign']]
    caps = {box: cap for box, _, cap in sgm.ACCOUNTS['savings'][1]}
    have = [i for i, (box, _, _) in enumerate(sgm.CHECKING_BOXES) if box in own]
    held = {x['box']: x['first'] for x in reversed(boxes) if x['cap'] is not None}
    row = {'idx': rows[0] if rows else first['box_row'], 'kind': 'bank', 'value': value, 'max': max(SHOW_MAX, value),
           'safe': sgm._own_limit(boxes), 'spend': spend, 'stuck': value - spend, 'tier': TIERS[max(have)] if have else None,
           'boxes': [[own.get(box, cap), held.get(box)] for box, _, cap in sgm.CHECKING_BOXES],
           'wrongBoxes': len(wrong), 'wrongLimit': sum(caps.get(x['box'], 0) for x in wrong)}
    return dict(row, empty=True) if not rows else row


def rows(v, nth):
    """(money rows, main-list rows they cover) of one character inventory; v: sgm._inventory's reading of it. A pending
    row is only of use in a save whose bank ledger has the pending queue: money.scan takes it out of the others."""
    out, seen = [], set()
    boxes = sgm._account(v, 'bank') or []
    bank = _bank_row(boxes)
    if bank:
        out.append(bank)
        seen |= {r for x in boxes for r in x['rows']}
    boxes = sgm._account(v, 'savings') or []
    got = [x['money_row'] for x in boxes if x['money_row'] is not None]
    if got:
        value = sum(x['qty'] for x in boxes)
        seen |= {r for x in boxes for r in x['rows']}
        out.append({'idx': got[0], 'kind': 'savings', 'value': value, 'max': max(SHOW_MAX, value), 'safe': sgm._limit('savings', boxes),
                    'extraBoxes': len(_extra_savings(boxes))})
    pend = sgm._pending(v)
    if pend is not None:
        seen |= set(pend['rows'])
        if bank:
            pay = max(1, bank['safe'] // 2)
            row = {'idx': pend['root_row'] if pend['money_row'] is None else pend['money_row'], 'kind': 'pending', 'value': pend['qty'],
                   'max': max(SHOW_MAX, pend['qty']), 'safe': min(SHOW_MAX, pay * sgm.PENDING_MAX_ENTRIES), 'payment': pay, 'waiting': 0}
            out.append(dict(row, empty=True) if pend['money_row'] is None else row)
    boxes = sgm._stash(v)
    if boxes:
        seen |= {r for x in boxes for r in x['rows']}
        got, cap = [x['money_row'] for x in boxes if x['money_row'] is not None], sum(x['cap'] for x in boxes)
        row = {'idx': got[0] if got else boxes[0]['box_row'], 'kind': 'stash', 'value': sum(x['qty'] for x in boxes),
               'max': cap, 'safe': cap, 'count': len(boxes)}
        out.append(row if got else dict(row, empty=True))
    for x in out:
        k = x['idx']
        x.update(inv=nth, type=v['slot'][k])
    return out, seen


def with_queue(items, book):
    """The scan's rows once the bank ledger is read (book, or None): the pending rows go when it has no pending queue (the
    game could never pay that money in), else each says how many payments wait in it."""
    queue = (book or {}).get(sgm.LEDGER_PENDING) if isinstance(book, dict) else None
    if not isinstance(queue, list):
        return [x for x in items if x['kind'] != 'pending']
    n = sum(1 for x in queue if sgm._is_pending_active(x))
    for x in items:
        if x['kind'] == 'pending':
            x['waiting'] = n
    return items


# ---- write ----

def _keys(items):
    """{(kind, inv, nth row of that kind there): row}: the name of a money row that stays when rows move."""
    out, n = {}, {}
    for x in sorted((x for x in items if x['kind'] in KINDS and not x.get('src')), key=lambda x: (x['inv'], x['idx'])):
        k = (x['kind'], x['inv'])
        n[k] = n.get(k, -1) + 1
        out[k + (n[k],)] = x
    return out


class _Save:
    """The save taken apart for the bank and Family Savings edits; info: sgm.scan's reading of it."""

    def __init__(self, b):
        self.ents, self.secs, self.gaps, self.head, self.tail = sgm._load(b)
        self.info = sgm.scan(b)
        self.i_inv, self.i_stat = sgm._sec(self.ents, sgm.SEC_INV), sgm._sec(self.ents, sgm.SEC_STAT)
        self.vals, self.text = list(self.info['stats']), self.secs[self.i_inv]

    def stat(self, si, new):
        if self.vals[si] != new:
            self.secs[self.i_stat] = sgm._set(self.secs[self.i_stat], sgm._stat_span(self.secs[self.i_stat]), si, self.vals[si], new)
            self.vals[si] = new

    def stats_of(self, which, inv=None):
        """The rows of one money stat, of one character (the stats' owners 1 and 2 are inventories 0 and 1) or of all."""
        base = self.info['statBases'][which]
        return [] if base is None else [si for si, (sid, o) in enumerate(zip(self.info['statIds'], self.info['statChars']))
                                        if sid == base and (inv is None or o == inv + 1)]

    def ledger(self, key, led, balance):
        """The newest entry of a ledger says the new balance. led None: the save has no such entry (nothing to keep)."""
        if led:
            i = sgm._sec(self.ents, sgm.SEC_LEDGER)
            self.secs[i] = sgm._ledger_set(self.secs[i], key, led['entry'], led['amount'], led['balance'],
                                           led['amount'] + balance - led['balance'], balance)

    def done(self):
        return sgm.repad(sgm._rebuild(self.head, self.ents, self.secs, self.gaps, self.tail, 0))


def _add_boxes(txt, nth, root_row, plan):
    """New money boxes under the account at root_row, each with its money: plan [(box, money slot, amount)]. Every list is
    added to once, in order, as sgm.RowBatch does."""
    batch = sgm.RowBatch(txt, nth)
    root = batch.parent_index(batch.v['guid'][root_row])
    for box, slot, amount in plan:
        _, guid = batch.add_row(root, box, sgm.BOX_SLOT, 1)
        batch.add_row(batch.parent_index(guid), sgm.MONEY_CAT, slot, amount)
    return batch.flush()


def _open(txt, nth, kind, target):
    """A money row, empty for now, in every box `target` fills that has none (the game keeps no row for $0). Save Garage's
    writer adds these rows itself, except in an inventory that holds more than it adds to (5,792 Items; the owner's save
    has 7,210). This editor does not refuse an edit for that, so there they are added here, as that writer adds them."""
    v = sgm._inventory(txt, nth)
    if kind == 'pending':
        p = sgm._pending(v)
        need = [(p['root_row'], sgm.PENDING_SLOT)] if target and p['money_row'] is None else []
    else:
        if kind == 'bank':
            by = {x['box']: x for x in sgm._account(v, 'bank')}
            boxes = [dict(by[box], slot=slot) for box, slot, _ in sgm.CHECKING_BOXES if box in by]
        else:                                    # sgm._set_stash's order: the boxes with money, the one the game uses, the others
            boxes = sorted((dict(x, slot=sgm.CASH_SLOT) for x in sgm._stash(v)),
                           key=lambda x: (x['money_row'] is None, x['box'] != sgm.STASH_PREFERRED_BOX))
        need = []
        for x in boxes:
            amount = min(x['cap'], target)
            target -= amount
            if amount and x['money_row'] is None:
                need.append((x['box_row'], x['slot']))
    if not sgm.item_over(v['items_n'], len(need)):
        return txt
    batch = sgm.RowBatch(txt, nth)
    for row, slot in need:
        batch.add_row(batch.parent_index(batch.v['guid'][row]), sgm.MONEY_CAT, slot, 0)
    return batch.flush()


def _bank(s, nth, target, log):
    """The bank to `target`: its own boxes first, in the game's order. What is above them goes into Family Savings boxes
    under the account, where the game shows it; with nothing above, every such box is taken out."""
    txt = s.secs[s.i_inv]
    v = sgm._inventory(txt, nth)
    boxes = sgm._account(v, 'bank')
    old, spent, safe = sum(x['qty'] for x in boxes), _spend(boxes), sgm._own_limit(boxes)
    good = min(target, safe)
    # the wrong boxes go first: a bank this editor filled to 999,999,999 has about 2,000 rows of them, and such a save is
    # past the most rows Save Garage's writer adds one to
    wrong = {r: (v['qty'][r], 0) for x in boxes if x['foreign'] for r in x['rows'] if v['qty'][r]}
    if wrong:
        txt = sgm._set_many(txt, sgm._qty_span(txt, nth), wrong)
    txt, gone = sgm._remove_foreign(txt, nth)
    txt = sgm._set_account(_open(txt, nth, 'bank', good), nth, 'bank', good)
    over, plan = target - good, []
    for box, slot, cap in sgm.BIG_BOXES:
        if over:
            plan.append((box, slot, min(cap, over)))
            over -= plan[-1][2]
    while over:
        plan.append((BIGGEST[0], BIGGEST[1], min(BIGGEST[2], over)))
        over -= plan[-1][2]
    if plan:
        v = sgm._inventory(txt, nth)
        txt = _add_boxes(txt, nth, v['item'].index(sgm.ACCOUNTS['bank'][0]), plan)
    s.secs[s.i_inv] = txt
    log.append({'what': 'inventory', 'kind': 'bank', 'from': old, 'to': target, 'spend': good})
    if gone and not plan:
        log.append({'what': 'bank_repair', 'boxes': len(gone)})
    _figures(s, nth, old, spent, good, target, log)


def _figures(s, nth, old, spent, good, target, log):
    """The bank's figures after its rows changed from `old` shown (`spent` of it could be spent) to `target` shown
    (`good` of it can be spent): the money stats and the newest checking ledger entry (1.2.7: its own function, so the
    cleanup of unused bank rows, world_127.bankrows_apply, keeps them in step the same way)."""
    # the game's own figures: 262 is what can be spent with the pending money, 274 that and the cash. A figure that was
    # not in step before stays as the game left it (Save Garage's rule)
    pend, basis = s.info['pending_qty'].get(nth, 0), None
    for si in s.stats_of('checking', nth):
        basis = next((x for x, p in ((spent, pend), (old, pend), (spent, 0), (old, 0)) if s.vals[si] == x + p), None)
        if basis is not None:
            s.stat(si, s.vals[si] - basis + good)
            log.append({'what': 'stat_bank'})
    for si in s.stats_of('combined', nth):
        was = basis if basis is not None else old if s.vals[si] >= old + pend else spent
        if s.vals[si] >= was:
            s.stat(si, s.vals[si] - was + good)
            log.append({'what': 'stat_bank'})
    s.ledger(sgm.LEDGER_CHECKING, s.info['ledger_last'], target)
    log.append({'what': 'ledger' if s.info['ledger_last'] else 'ledger_skipped'})


def _savings(s, nth, target, log):
    """Family Savings to `target`: the writer this editor had already (money._set_account). With no more than its five
    boxes hold, the further 1,000,000 boxes earlier versions added are taken out: the game has one."""
    from . import money
    txt = s.secs[s.i_inv]
    boxes = sgm._account(sgm._inventory(txt, nth), 'savings')
    old = sum(x['qty'] for x in boxes)
    try:
        txt = money._set_account(txt, nth, 'savings', target)
    except money.SaveError as e:
        raise BankError(str(e))
    v = sgm._inventory(txt, nth)
    extra = _extra_savings(sgm._account(v, 'savings'))
    if extra and not any(x['qty'] for x in extra):
        if any(set(sgm._children(v, x['box_row'])) - set(x['rows']) for x in extra):
            raise BankError('layout_changed')    # only its money rows may hang under a box
        txt = sgm._remove_rows(txt, nth, [x['box_row'] for x in extra] + [r for x in extra for r in x['rows']])
        log.append({'what': 'savings_repair', 'boxes': len(extra)})
    s.secs[s.i_inv] = txt
    log.append({'what': 'inventory', 'kind': 'savings', 'from': old, 'to': target})
    for si in s.stats_of('savings'):
        if s.vals[si] == old:
            s.stat(si, target)
            log.append({'what': 'stat_savings'})
    if s.info['savings']:
        s.ledger(sgm.LEDGER_SAVINGS, s.info['savings'], target)
        log.append({'what': 'savings_ledger'})


def _others(b):
    """Every main-list row that is not part of a money account, per inventory: what an edit of money must not touch."""
    ents, secs, *_ = sgm._load(b)
    txt, out = secs[sgm._sec(ents, sgm.SEC_INV)], []
    for nth in range(len(json.loads(txt)['$0x7a47cb05']['$0xd3f59a5e']['$0x789bdd41'])):
        v = sgm._inventory(txt, nth)
        if not v['qty']:
            out.append([])
            continue
        mine = {r for kind in ('bank', 'savings') for x in sgm._account(v, kind) or [] for r in x['rows'] + [x['box_row']]}
        mine |= {r for x in sgm._stash(v) or [] for r in x['rows']} | set((sgm._pending(v) or {}).get('rows') or [])
        mine |= {r for r, (i, s) in enumerate(zip(v['item'], v['slot'])) if i == sgm.MONEY_CAT and s == sgm.CASH_SLOT}
        out.append([(v['guid'][r], v['parents'][v['parent'][r]] if 0 <= v['parent'][r] < len(v['parents']) else v['parent'][r],
                     v['item'][r], v['slot'][r], v['qty'][r]) for r in range(len(v['guid'])) if r not in mine])
    return out


def _check(b, out, want):
    """Every money amount is what was asked for or what it was, up to its safe maximum the bank can be spent, and every
    other row of the inventories is there as before."""
    old, new = _keys(_read(b)), _keys(_read(out))
    if set(old) != set(new):
        raise BankError('verify_failed', 'rows')
    for k, x in new.items():
        if x['value'] != want.get(k, old[k]['value']):
            raise BankError('verify_failed', k[0])
        if k in want and k[0] == 'bank' and (x['spend'] != min(want[k], x['safe']) or (want[k] <= x['safe'] and x['wrongBoxes'])):
            raise BankError('verify_failed', 'spend')
    if _others(b) != _others(out):
        raise BankError('verify_failed', 'items')


def _read(b):
    """The money rows of a save as money.scan gives them (bank, savings, pending, stash, cash), without the other rows."""
    ents, secs, *_ = sgm._load(b)
    txt, items = secs[sgm._sec(ents, sgm.SEC_INV)], []
    for nth in range(len(json.loads(txt)['$0x7a47cb05']['$0xd3f59a5e']['$0x789bdd41'])):
        v = sgm._inventory(txt, nth)
        if not v['qty']:
            continue
        got, seen = rows(v, nth)
        items += got + [{'inv': nth, 'idx': r, 'kind': 'cash', 'value': v['qty'][r]} for r, i in enumerate(v['item'])
                        if i == sgm.MONEY_CAT and v['slot'][r] == sgm.CASH_SLOT and r not in seen]
    try:
        book = json.loads(secs[sgm._sec(ents, sgm.SEC_LEDGER)])['$0x24d043f2']['$0x6296c122']['$0x45a134ec']
    except (sgm.SaveError, KeyError, TypeError, ValueError):
        book = None
    return with_queue(items, book)


def write(b, before, wants):
    """(new bytes, log). before: the rows of the scan the changes were made on (money.scan's items); wants: [(row of it,
    new amount)]. An amount that is there already is written too: the bank's money may sit in the wrong boxes."""
    try:
        return _write(b, before, wants)
    except sgm.SaveError as e:
        raise BankError(str(e), getattr(e, 'detail', '') or '')


def _write(b, before, wants):
    names = {id(x): k for k, x in _keys(before).items()}
    now, his, want = _keys(_read(b)), _keys(sgm.scan(b)['items']), {}
    for it, amount in wants:
        k = names.get(id(it))
        if k is None or k not in now or now[k]['value'] != it['value'] or k in want:
            raise BankError('stale_item')
        want[k] = amount
    out, log, plain = b, [], []
    s = _Save(b)
    for k, amount in want.items():
        if k[0] in ('pending', 'stash'):
            s.secs[s.i_inv] = _open(s.secs[s.i_inv], k[1], k[0], amount)
    if s.secs[s.i_inv] != s.text:
        out = s.done()
        his = _keys(sgm.scan(out)['items'])
    for k, amount in want.items():                       # cash, pending and the bed stash: Save Garage's writer as it is
        if k[0] in ('cash', 'pending', 'stash') and amount != now[k]['value']:
            x = his[k]
            plain.append(dict({'inv': x['inv'], 'idx': x['idx'], 'value': x['value'], 'newValue': amount},
                              **({'stacks': True} if k[0] == 'pending' and amount > x['max'] else {})))
    if plain:
        out, got = sgm.patch(out, plain)
        log += got
    if any(k[0] in ('bank', 'savings') for k in want):
        s = _Save(out)
        for k, amount in sorted(want.items()):           # the bank, then Family Savings: both find their boxes themselves
            if k[0] == 'bank':
                _bank(s, k[1], amount, log)
            elif k[0] == 'savings':
                _savings(s, k[1], amount, log)
        out = s.done()
    out = sgm.repad(out)
    _check(b, out, want)
    return out, log
