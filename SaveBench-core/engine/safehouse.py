# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Restore Jason's Key Lento house as an owned safehouse, standing again, once the story is finished (Save Garage feature
module; GitHub #499 and #673, heavily requested on Discord). EXPERIMENTAL, not tested on a console here.

WHAT THE STORY DOES
  Jason's first home is the Key Lento house. After Chapter 1 the story burns it down and it stops being a safehouse: the
  save no longer owns the property and its estate entry is switched off, so there is no map icon, no bed, no wardrobe and
  no shower there, and the game's real-estate systems treat it as gone.

WHAT THIS RESTORES (and how it was worked out)
  Parts 1 and 2 make the save own the house, part 3 makes the game draw it whole. The technique of 1 and 2 (confirmed from a third-party GPL tool that credits Save Garage, and from Save Garage's own decrypted
  saves on the development machine) makes the save look like a Chapter 1 save FOR THAT HOUSE. Comparing the owner's
  clean game-written Chapter 1 saves (house owned, estate on) with post-Chapter-1 / burnt saves, two things decide
  whether the house is owned:

  1. OWNERSHIP. A Chapter 1 save owns property 0x85e736e9 "Jason's safehouse" (garagedata.PROPERTIES) with its parking
     container 0x29a5f3a0 (slot 0xbbaa729f) and garage 0xb614395b, exactly as that row describes. This is added with
     Save Garage's existing property-give machinery (garage.apply, properties.give with giveStory, the per-item confirm
     for a story safehouse out of order, under "experimental"): the property, its ambient-parking container and its
     garage_0N at the GUID offsets every save that has the property shows, no propertiesowned bump and no Vice City Real
     Estate ledger entry (a story safehouse is counted and sold by neither), which is what a Chapter 1 save holds. The
     give verifies and reads itself back and refuses cleanly on any mismatch, and it is a no-op when the property is
     already owned.

  2. ESTATE ON. Section e576e2f2 (the contact-and-place list, CodeSaveBlock, key 0xb75e2e50) holds one row per place:
     {"$key":"0x........","$0x67d26872":flag,"$0x8c060170":owner}. The row for 0x4fdf20e8 ("Jason's Keys House",
     textlabels.py; owner 1) has flag 0x67d26872 = 1 in every clean game-written Chapter 1 owner save and 0 in every
     post-Chapter-1 / burnt save (and in every save where the property was only given out of order without this fix).
     The row always exists, even in a burnt save, so the estate is switched on by flipping that one flag 0 -> 1 in
     place; the owner field is left as it is. The byte length does not change.

  3. THE HOUSE STANDING (1.69.0, #673). Which version of the house and its yard the game loads follows from content
     tags, not from the property. The recipe is theofficialrhett's and FrvrRoyals' (#673), worked out on their own
     consoles; a second player, ouhoud_, followed it and reported the house back. On a finished chapter 5 save:
       * ContentTags 8496351d / ActiveContentTags 87fcfc4b: the chapter in progress and the "after the fire" tags come out
         (TAGS_OUT), the tags of the house before the fire and of its yard go in (TAGS_IN). 292a4d8a and d93496ca stay.
       * ScriptFlow d9851844: the step b1392fe7 goes from the active list to the finished one. While it is active the
         game puts the chapter 5 tag back on the next load, which burns the house again.
       * ScriptEntityInteraction d7bab5ff: the entity 56c6f22d (Dolores) comes off the blocked list 8bd0696d.
     In the 174 distinct decrypted saves on the development machine (read only) every Chapter 1 save has b580be59 and none
     of the after-the-fire tags; every Chapter 2 to 5 save has b09393b7 and f09324e6 and none has b580be59; b1392fe7 is
     active, with the values 1 and 0, in all 123 Chapter 5 saves and in no other; every tag here is written with 0 and 0.

  ONLY AFTER THE STORY. The chapter tag is what the missions run on, so part 3 is refused until the three completion
  records of The End of the Road are there (STORY_END: all of them in 122 of the 123 Chapter 5 saves; the other one is
  halfway through the chapter). A Chapter 1 save still has the house and needs nothing.

  Section 940e954d (Discovery) also names 0x4fdf20e8, as a per-location FlagState entry (value 128) that a Chapter 1
  save instead carries in its Discovered list. That is map-discovery / fog-of-war state (discovery.py), nobody has shown
  the house needs it, and it is left alone.

THE OTHER STORY HOMES (1.69.0; sloth_00787 on Discord, "Cracked it! All safe houses post game", an Xbox save past the end
of the story: all four could be entered and slept in, on the same save)
  'homes' in the edit: the Starlet Motel in Port Gellhorn, the Bayside Apartment and the Y Hotel, only together with
  Jason's house (or once it is back), as that is the state he tested: the chapter tags out and the chapter 5 step
  finished. For each: the property owned and its estate row on, as above; its place in Discovery's Discovered list; the
  tags that shut it out (HOMES 'out') and those that go with it in (HOMES 'in').
  Checked on the 129 distinct decrypted story saves on the development machine (24 December 2026, read only), which agree
  with every one of them: a home is owned, its estate row 1 and its place in Discovered in the same saves, the chapter
  the story gives it in (the motel in Chapter 2, Bayside in 3, the Y Hotel in 4; the FlagState entry stays after it);
  4ab0cc3b and bcffdae5 are in no Chapter 2 save and in every later one; 623a5515, 8f7df0dd, acae497f and bd58c8d0 in no
  Chapter 3 save and in every later one, 3ea0bcf4 in every Chapter 3 save and no other; 6438779e in every save but the
  Chapter 4 ones. No game-written save owns two homes at once. 35c1167e, the Chapter 3 tag, shuts the motel and burns
  Jason's house: it is one of TAGS_OUT. The seven Chapter 3 tags that made Bayside messy in his test aren't written.
  Known: the valet of the Y Hotel is missing with these.

HONESTY (what players still saw after it)
  Holes in the roof seen from above, Dolores' enclosure missing, and Lucia can't sleep in the bed. One player met an empty
  room after switching to Lucia, and one lost money left in the bedroom stash when switching characters. Finishing the
  chapter 5 step may keep story content a later game update adds from starting: nobody knows. The way back is the
  download from before the edit. Not verified on a PS5 or Xbox here.

EDIT SHAPE (savedit 'restoreSafehouse'): {'experimental': True, 'homes': ['motel', 'bayside', 'yhotel']} ('homes' only when
  one is picked). -> (new bytes, log).
  Refused, nothing written: experimental_only (without "experimental": true), bad_request (a malformed choice),
  safehouse_not_restorable (the save has no property_storage, or no "Jason's Keys House" estate row - a wrong-shaped or
  not-a-story save), safehouse_story_not_finished (Chapter 2 to 5 before the end of the story), safehouse_layout (a list
  part 3 edits isn't as the game writes it), and whatever garage.apply refuses the give with. Nothing is written and no
  error is raised when the house is already owned, on and standing (the same edit twice does nothing).
"""
import json

import featurelib as fl
import money
import socialposts as sp
import storyfixes as sf

FEATURE = 'safehouse'

# The Key Lento house (garagedata.PROPERTIES row 0x85e736e9: 'safehouse', 'property_jason_safehouse', "Jason's safehouse"
# with container 0x29a5f3a0 / slot 0xbbaa729f and garage 0xb614395b).
PROPERTY = 0x85e736e9

SEC_INV = 0xd3f59a5e                              # the inventory section (property_storage lives here)
PROPERTY_STORAGE = money.joaat('property_storage')   # 0xbad2e902

SEC_ESTATE = 0xe576e2f2                            # the contact-and-place list (phonecontacts.py SEC_E)
K_ELIST = '$0xb75e2e50'                            # the list of place rows
K_EKEY, K_EFLAG, K_EOWNER = '$key', '$0x67d26872', '$0x8c060170'
ESTATE = 0x4fdf20e8                                # "Jason's Keys House" (textlabels.py)

# part 3, the house standing (module docstring)
TAG_CH1 = 0x01612dbb
TAGS_OUT = (0x98175b29, TAG_CH1, 0x63f7f2eb, 0x35c1167e, 0x47b03a5c,   # the chapter in progress, 5 and 1 to 4
            0xb09393b7, 0xf09324e6)                # Chapter 1 complete, and the tag that comes with it
TAG_HOUSE = 0xb580be59                             # the house as it was before the fire
TAGS_IN = (TAG_HOUSE, 0x8ebfa702, 0x3aa9d384)      # and its yard: boat, kayak, jet ski and Enduro; Building a Life
K_TAG_V1, K_TAG_V2 = '$0xc4a17a2d', '$0x75ccd129'  # a tag's other two values, 0 and 0 on every tag above
FLOW_CH5 = 0xb1392fe7                              # the ScriptFlow step that puts the chapter 5 tag back
SEC_BLOCK = 0xd7bab5ff                             # ScriptEntityInteraction
K_BLOCKED, K_BLOCK_ID = '$0x8bd0696d', '$0xe30a73b2'   # its blocked list: [{id, 7b3860a4}]
DOLORES = 0x56c6f22d
SEC_DISC = 0x940e954d                             # Discovery (discovery.py)
K_DISCOVERED = fl.key('Discovered')
# the other story homes (module docstring): property, its place (estate row and Discovery name), and the tags
HOMES = {
    'motel': {'name': 'Starlet Motel', 'property': 0x2bfc1c7d, 'place': 0x25dab739,
              'out': (0x4ab0cc3b, 0xbcffdae5), 'in': (0xcea793f5,)},
    'bayside': {'name': 'Bayside Apartment', 'property': 0x3bbf01dd, 'place': 0x33d5374f,
                'out': (0x623a5515, 0x8f7df0dd, 0xacae497f, 0xbd58c8d0), 'in': (0x3ea0bcf4, 0xa78e2e2a, 0xad3e3f7c)},
    'yhotel': {'name': 'Y Hotel', 'property': 0x5c9c70e7, 'place': 0x23901020, 'out': (0x6438779e,), 'in': ()},
}
STORY_END = {0x9530ab91, 0x96f9a142, 0x9fd04b65}   # the completion records of The End of the Road


def _owns_property(b, prop=PROPERTY):
    """True when the save owns this property (Jason's house, 0x85e736e9). The property's ItemId appears in the inventory section only as its
    own property-storage item (checked across 251 decrypted saves: present in every owner, absent in every non-owner);
    it is read as a signed or an unsigned 32-bit int depending on the writer, so both forms are looked for."""
    try:
        inv = fl.Save(b).text(SEC_INV)
    except Exception:
        return False
    return any(form in inv for form in {b'%d' % prop, b'%d' % (prop - (1 << 32) if prop >> 31 else prop)})


def _has_property_storage(b):
    """True when the inventory section has a property_storage container row. Its ItemId (0xbad2e902) is written as a
    row value, read as a signed or an unsigned 32-bit int (as the property ItemId is), so both forms are looked for."""
    try:
        inv = fl.Save(b).text(SEC_INV)
    except Exception:
        return False
    return any(form in inv for form in (b'%d' % PROPERTY_STORAGE, b'%d' % (PROPERTY_STORAGE - (1 << 32))))


def _estate_row(t, place=ESTATE):
    """(flag value, (flag value start, end)) of a place's row ("Jason's Keys House") in the estate section text, or
    (None, None) when there is no such row. Raises layout_changed on an unexpected row shape."""
    try:
        lst, _ = fl.walk(t, fl.CODE, fl.key(SEC_ESTATE), K_ELIST)
    except Exception:
        return None, None
    want = b'"0x%08x"' % place
    for es, _ee in fl.elements(t, lst):
        members = {k: (vs, ve) for k, vs, ve in fl.members(t, es)}
        if K_EKEY not in members:
            continue
        ks, ke = members[K_EKEY]
        if t[ks:ke] != want:
            continue
        if K_EFLAG not in members:
            raise fl.FeatureError('layout_changed')
        vs, ve = members[K_EFLAG]
        tok = t[vs:ve]
        if tok not in (b'0', b'1'):
            raise fl.FeatureError('layout_changed')
        return int(tok), (vs, ve)
    return None, None


def estate_on(b, place=ESTATE):
    """True when the place's estate row flag ("Jason's Keys House") is 1 (the estate is on)."""
    try:
        flag, _ = _estate_row(fl.Save(b).text(SEC_ESTATE), *(() if place == ESTATE else (place,)))
    except Exception:
        return False
    return flag == 1


def _tag_list(t, once=TAGS_OUT + TAGS_IN):
    """((start, end) of ActiveContentTags, [(element start, end)], [tag id]) of the ContentTags text. Raises
    safehouse_layout when it isn't the compact list of tags the game writes, or one of the tags `once`, those to
    write, is there twice."""
    try:
        span = fl.walk(t, fl.CODE, fl.key(sp.SEC_TAGS), sp.K_ACTIVE_TAGS)
        els = fl.elements(t, span[0])
        ids = [sp._id(json.loads(t[x:y]).get(sp.K_TAG_ID)) for x, y in els]
    except (money.SaveError, ValueError, KeyError, IndexError, AttributeError, TypeError) as e:
        raise fl.FeatureError('safehouse_layout') from e
    if not els or None in ids or not sp._compact(t, span, els) or any(ids.count(h) > 1 for h in once):
        raise fl.FeatureError('safehouse_layout')
    return span, els, ids


def _blocked_list(t):
    """The same for the blocked list of ScriptEntityInteraction."""
    try:
        span = fl.walk(t, sp.SCRIPT, fl.key(SEC_BLOCK), sp.INNER, K_BLOCKED)
        els = fl.elements(t, span[0])
        ids = [sp._id(json.loads(t[x:y]).get(K_BLOCK_ID)) for x, y in els]
    except (money.SaveError, ValueError, KeyError, IndexError, AttributeError, TypeError) as e:
        raise fl.FeatureError('safehouse_layout') from e
    if None in ids or not sp._compact(t, span, els) or ids.count(DOLORES) > 1:
        raise fl.FeatureError('safehouse_layout')
    return span, els, ids


def _step5(t):
    """Where the chapter 5 step b1392fe7 is in the ScriptFlow text: 'active', 'finished' or 'absent'."""
    try:
        cmds_s, nodes_s, cmds, nodes = sf._lists(t)
    except (money.SaveError, ValueError, KeyError, IndexError) as e:
        raise fl.FeatureError('safehouse_layout') from e
    fid = sp._signed(FLOW_CH5)
    c, n = [x[0] for x in cmds].count(fid), [x[0] for x in nodes].count(fid)
    if c + n > 1 or nodes_s < cmds_s:
        raise fl.FeatureError('safehouse_layout')
    return 'active' if c else 'finished' if n else 'absent'


def _plan(s):
    """What part 3 still has to change in this parsed save, only what is there to change."""
    tags = _tag_list(s.text(sp.SEC_TAGS))[2]
    return {'tagsOut': [h for h in TAGS_OUT if h in tags], 'tagsIn': [h for h in TAGS_IN if h not in tags],
            'step': _step5(s.text(sp.SEC_FLOW)) == 'active',
            'dolores': DOLORES in _blocked_list(s.text(SEC_BLOCK))[2]}


def house_state(b):
    """The house in the game's world: 'chapter1' (the story hasn't burnt it), 'standing' (part 3 is in), 'burnt' (part 3
    can be written), 'story' (the story isn't finished yet) or 'unknown' (a section can't be read)."""
    try:
        s = fl.Save(b)
        tags = _tag_list(s.text(sp.SEC_TAGS))[2]
        if TAG_CH1 in tags:
            return 'chapter1'
        records = sp._records(s)
        if records is None:
            return 'unknown'
        if not STORY_END <= records:
            return 'story'
        return 'burnt' if any(_plan(s).values()) else 'standing'
    except Exception:
        return 'unknown'


def read(b):
    """{'owned': bool, 'estateOn': bool, 'house': house_state(), 'restorable': bool, 'alreadyRestored': bool, 'homes':
    homes()}. restorable
    is whether apply() can bring the house back: False for a save of the wrong shape (no property_storage, or no estate
    row for the house: not a story save) and while the story isn't finished."""
    owned = _owns_property(b)
    on = estate_on(b)
    try:
        has_row = _estate_row(fl.Save(b).text(SEC_ESTATE))[1] is not None
    except Exception:
        has_row = False
    house = house_state(b)
    there = house in ('chapter1', 'standing')
    return {'owned': owned, 'estateOn': on, 'house': house,
            'restorable': _has_property_storage(b) and has_row and (there or house == 'burnt'),
            'alreadyRestored': owned and on and there, 'homes': homes(b)}


def _switch_estate_on(b, place=ESTATE):
    """Flip a place's estate flag ("Jason's Keys House") 0 -> 1 in section e576e2f2, in place (the byte length is unchanged).
    Returns (new bytes, changed). Verifies the read-back: the flag is 1, no other byte of any section moved, and the
    same edit again changes nothing. Raises safehouse_not_restorable when the row is absent, verify_failed on any
    mismatch."""
    s = fl.Save(b)
    try:
        t0 = s.text(SEC_ESTATE)
    except Exception as e:
        raise fl.FeatureError('safehouse_not_restorable') from e
    flag, span = _estate_row(t0, place)
    if span is None:
        raise fl.FeatureError('safehouse_not_restorable')
    if flag == 1:
        return b, False
    vs, ve = span
    t = t0[:vs] + b'1' + t0[ve:]
    # read-back: the flag is now 1, and nothing else in the section changed (every other place row is untouched)
    flag2, span2 = _estate_row(t, place)
    if flag2 != 1 or span2 != span:
        raise fl.FeatureError('verify_failed')
    d0, d1 = fl.payload(t0, SEC_ESTATE), fl.payload(t, SEC_ESTATE)
    rows0, rows1 = d0.get(K_ELIST), d1.get(K_ELIST)
    if not isinstance(rows0, list) or len(rows0) != len(rows1):
        raise fl.FeatureError('verify_failed')
    changed_rows = [i for i, (a, c) in enumerate(zip(rows0, rows1)) if a != c]
    if len(changed_rows) != 1:
        raise fl.FeatureError('verify_failed')
    r0, r1 = rows0[changed_rows[0]], rows1[changed_rows[0]]
    if r0.get(K_EKEY) != '0x%08x' % place or r0.get(K_EFLAG) != 0 or r1.get(K_EFLAG) != 1 \
            or r0.get(K_EOWNER) != r1.get(K_EOWNER):
        raise fl.FeatureError('verify_failed')
    d0.pop(K_ELIST), d1.pop(K_ELIST)
    if d0 != d1:
        raise fl.FeatureError('verify_failed')
    s.set_text(SEC_ESTATE, t)
    out = s.build()
    # round-trip: re-parse and compare every section byte for byte; only the estate section's text differs
    s0, s2 = fl.Save(b), fl.Save(out)
    if [e[0] for e in s2.ents] != [e[0] for e in s0.ents]:
        raise fl.FeatureError('verify_failed')
    ei = s0.index(SEC_ESTATE)
    for i, (x, y) in enumerate(zip(s0.secs, s2.secs)):
        if (y != t) if i == ei else (x != y):
            raise fl.FeatureError('verify_failed')
    if _estate_row(fl.Save(out).text(SEC_ESTATE), place)[0] != 1:   # the same edit again changes nothing
        raise fl.FeatureError('verify_failed')
    return out, True


def _tags_text(t, plan):
    """ContentTags with the planned tags out and in. The others stay byte for byte and in order; new ones go last (the
    game keeps the list in no order of its own that a reader could rely on)."""
    span, els, ids = _tag_list(t, plan['tagsOut'] + plan['tagsIn'])
    gone = set(plan['tagsOut'])
    row = b'{"%s":{"$data":"0x%%08x"},"%s":0,"%s":0}' % tuple(k.encode() for k in (sp.K_TAG_ID, K_TAG_V1, K_TAG_V2))
    out = sp._rewrite(t, [(span, [t[x:y] for (x, y), h in zip(els, ids) if h not in gone] + [row % h for h in plan['tagsIn']])])
    exp = json.loads(t)
    d = exp[fl.CODE][fl.key(sp.SEC_TAGS)]
    if any(set(e) != {sp.K_TAG_ID, K_TAG_V1, K_TAG_V2} for e in d[sp.K_ACTIVE_TAGS]):
        raise fl.FeatureError('safehouse_layout')             # a tag row of another shape: ours would not match it
    d[sp.K_ACTIVE_TAGS] = [e for e in d[sp.K_ACTIVE_TAGS] if sp._id(e[sp.K_TAG_ID]) not in gone] \
        + [{sp.K_TAG_ID: {'$data': '0x%08x' % h}, K_TAG_V1: 0, K_TAG_V2: 0} for h in plan['tagsIn']]
    if json.loads(out) != exp:
        raise fl.FeatureError('verify_failed')
    return out


def _step_text(t):
    """ScriptFlow with the chapter 5 step moved from the active list to the finished one, at its sorted place."""
    fid = sp._signed(FLOW_CH5)
    cmds_s, nodes_s, cmds, nodes = sf._lists(t)
    if not sf._sorted_unique([c[0] for c in cmds]) or not sf._sorted_unique([n[0] for n in nodes]):
        raise fl.FeatureError('safehouse_layout')
    # the finished list comes after the active one in the text (_step5): insert there first, so the active spans hold
    at = sum(1 for n in nodes if n[0] < fid)
    out = sf._array_insert(t, nodes_s, at, b'{"%s":%d}' % (sf.K_ID.encode(), fid))
    out = sf._array_without(out, cmds_s, next(c[3] for c in cmds if c[0] == fid))
    exp = json.loads(t)
    f = exp[sf.SCRIPT][fl.key(sf.SEC)][sf.INNER][sf.K_FLOW]
    f[sf.K_CMDS] = [e for e in f[sf.K_CMDS] if e[sf.K_ID] != fid]
    f[sf.K_NODES] = f[sf.K_NODES][:at] + [{sf.K_ID: fid}] + f[sf.K_NODES][at:]
    if json.loads(out) != exp or not sf._sorted_unique([n[0] for n in sf._lists(out)[3]]):
        raise fl.FeatureError('verify_failed')
    return out


def _unblock_text(t):
    """ScriptEntityInteraction with Dolores off the blocked list."""
    span, els, ids = _blocked_list(t)
    out = sp._rewrite(t, [(span, [t[x:y] for (x, y), h in zip(els, ids) if h != DOLORES])])
    exp = json.loads(t)
    d = exp[sp.SCRIPT][fl.key(SEC_BLOCK)][sp.INNER]
    d[K_BLOCKED] = [e for e in d[K_BLOCKED] if sp._id(e[K_BLOCK_ID]) != DOLORES]
    if json.loads(out) != exp:
        raise fl.FeatureError('verify_failed')
    return out


def _discovered(t):
    """((start, end) of Discovery's Discovered list, [(element start, end)], [name])."""
    try:
        span = fl.walk(t, fl.CODE, fl.key(SEC_DISC), K_DISCOVERED)
        els = fl.elements(t, span[0])
        ids = [sp._id(json.loads(t[x:y])) for x, y in els]
    except (money.SaveError, ValueError, KeyError, IndexError, AttributeError, TypeError) as e:
        raise fl.FeatureError('safehouse_layout') from e
    if None in ids or not sp._compact(t, span, els):
        raise fl.FeatureError('safehouse_layout')
    return span, els, ids


def _home_plan(s, home):
    """What a home of HOMES still needs in this parsed save, besides its property and its estate row."""
    h = HOMES[home]
    tags = _tag_list(s.text(sp.SEC_TAGS), h['out'] + h['in'])[2]
    return {'tagsOut': [x for x in h['out'] if x in tags], 'tagsIn': [x for x in h['in'] if x not in tags],
            'place': h['place'] not in _discovered(s.text(SEC_DISC))[2]}


def _write(b, new):
    """The save with these sections' new texts ({section: text}), every other section read back byte for byte the same."""
    s = fl.Save(b)
    for sec, t in new.items():
        s.set_text(sec, t)
    out = s.build()
    s0, s2 = fl.Save(b), fl.Save(out)
    if [e[0] for e in s2.ents] != [e[0] for e in s0.ents]:
        raise fl.FeatureError('verify_failed')
    at = {s0.index(sec): t for sec, t in new.items()}
    for i, (x, y) in enumerate(zip(s0.secs, s2.secs)):
        if y != at.get(i, x):
            raise fl.FeatureError('verify_failed')
    return out


def _open_home(b, home):
    """A home's tags and its place in Discovery. -> (new bytes, the plan that was written)."""
    s = fl.Save(b)
    try:
        plan = _home_plan(s, home)
    except fl.FeatureError:
        raise
    except Exception as e:                                   # a section that isn't there
        raise fl.FeatureError('safehouse_layout') from e
    if not any(plan.values()):
        return b, plan
    new = {}
    if plan['tagsOut'] or plan['tagsIn']:
        new[sp.SEC_TAGS] = _tags_text(s.text(sp.SEC_TAGS), plan)
    if plan['place']:
        t, name = s.text(SEC_DISC), '0x%08x' % HOMES[home]['place']
        span, els, _ids = _discovered(t)
        new[SEC_DISC] = sp._rewrite(t, [(span, [t[x:y] for x, y in els] + [b'{"$data":"%s"}' % name.encode()])])
        exp = json.loads(t)
        exp[fl.CODE][fl.key(SEC_DISC)][K_DISCOVERED].append({'$data': name})
        if json.loads(new[SEC_DISC]) != exp:
            raise fl.FeatureError('verify_failed')
    out = _write(b, new)
    if any(_home_plan(fl.Save(out), home).values()):
        raise fl.FeatureError('verify_failed')
    return out, plan


def homes(b):
    """{home: 'open' (all of it is in the save already), 'shut' or 'unknown' (it can't be written into this save)}."""
    out = {}
    for home, h in HOMES.items():
        try:
            s = fl.Save(b)
            row = _estate_row(s.text(SEC_ESTATE), h['place'])[0]
            done = row == 1 and _owns_property(b, h['property']) and not any(_home_plan(s, home).values())
            out[home] = 'unknown' if row is None else 'open' if done else 'shut'
        except Exception:
            out[home] = 'unknown'
    return out


def _rebuild(b):
    """Part 3: make the game draw the house standing. -> (new bytes, the plan that was written). Read back: each edited
    section is the old one with exactly the planned changes, every other section is byte for byte the same, and nothing
    is left to change on the result."""
    s = fl.Save(b)
    try:
        plan = _plan(s)
    except fl.FeatureError:
        raise
    except Exception as e:                                   # a section that isn't there
        raise fl.FeatureError('safehouse_layout') from e
    if not any(plan.values()):
        return b, plan
    new = {}
    if plan['tagsOut'] or plan['tagsIn']:
        new[sp.SEC_TAGS] = _tags_text(s.text(sp.SEC_TAGS), plan)
    if plan['step']:
        new[sp.SEC_FLOW] = _step_text(s.text(sp.SEC_FLOW))
    if plan['dolores']:
        new[SEC_BLOCK] = _unblock_text(s.text(SEC_BLOCK))
    out = _write(b, new)
    if any(_plan(fl.Save(out)).values()):
        raise fl.FeatureError('verify_failed')
    return out, plan


def apply(b, choice):
    """-> (bytes, log). Restore Jason's Key Lento house (module docstring). Nothing is written and no error is raised
    when the house is already owned, on and standing (the same edit twice does nothing)."""
    if not isinstance(choice, dict) or set(choice) - {'experimental', 'homes'}:
        raise fl.FeatureError('bad_request')
    more = choice.get('homes', [])
    if not isinstance(more, list) or any(not isinstance(x, str) or x not in HOMES for x in more) or len(set(more)) != len(more):
        raise fl.FeatureError('bad_request')
    if choice.get('experimental') is not True:
        raise fl.FeatureError('experimental_only')
    # refuse cleanly on a save that cannot hold this: no property_storage, or no estate row for the house (not a story save)
    if not _has_property_storage(b):
        raise fl.FeatureError('safehouse_not_restorable')
    try:
        has_row = _estate_row(fl.Save(b).text(SEC_ESTATE))[1] is not None
    except Exception:
        has_row = False
    if not has_row:
        raise fl.FeatureError('safehouse_not_restorable')

    house = house_state(b)
    if house == 'story':
        raise fl.FeatureError('safehouse_story_not_finished')
    if house == 'unknown':
        raise fl.FeatureError('safehouse_layout')
    if more and house == 'chapter1':                       # the other homes are for a finished story only
        raise fl.FeatureError('safehouse_story_not_finished')

    log = []
    out = b
    # 1) own the property (idempotent): reuse the property-give machinery, with its verify / read-back / round-trip.
    if not _owns_property(out):
        import garage
        out, glog = garage.apply(out, {'properties': {'give': [PROPERTY], 'giveStory': [PROPERTY], 'ledger': False},
                                       'experimental': True})
        log += glog
    # 2) switch the estate on.
    out, changed = _switch_estate_on(out)
    if changed:
        log.append({'what': FEATURE, 'feature': FEATURE, 'step': 'estate', 'experimental': True,
                    'label': "Jason's Key Lento house: the estate switched on, so the game's real-estate systems treat "
                             'it as a home again.', 'property': fl.hexid(PROPERTY), 'from': 0, 'to': 1})
    # 3) the house standing (a Chapter 1 save has it as the story made it).
    if house == 'burnt':
        out, plan = _rebuild(out)
        log.append({'what': FEATURE, 'feature': FEATURE, 'step': 'house', 'experimental': True,
                    'label': "Jason's Key Lento house: standing again, as it was before the fire.",
                    'tagsRemoved': [fl.hexid(h) for h in plan['tagsOut']], 'tagsAdded': [fl.hexid(h) for h in plan['tagsIn']],
                    'chapter5StepFinished': plan['step'], 'doloresUnblocked': plan['dolores']})
    if log:
        log.append({'what': FEATURE, 'feature': FEATURE, 'step': 'note', 'experimental': True,
                    'label': "Jason's Key Lento house restored as a safehouse. Experimental: players had it working on "
                             'their consoles, Save Garage has not tested it on one. The roof can show holes from above, '
                             "Dolores' enclosure is missing and Lucia can't sleep there."})
    # 4) the other story homes that were picked, in the story's order
    for home in (x for x in HOMES if x in more):
        h, done = HOMES[home], []
        if not _owns_property(out, h['property']):
            import garage
            out, glog = garage.apply(out, {'properties': {'give': [h['property']], 'giveStory': [h['property']], 'ledger': False},
                                           'experimental': True})
            done += glog
        out, changed = _switch_estate_on(out, h['place'])
        out, plan = _open_home(out, home)
        if done or changed or any(plan.values()):
            log += done + [{'what': FEATURE, 'feature': FEATURE, 'step': 'home', 'experimental': True, 'home': home,
                            'label': '%s: open again. Experimental: one player had it working on an Xbox.' % h['name'],
                            'property': fl.hexid(h['property']), 'estateSwitchedOn': changed,
                            'tagsRemoved': [fl.hexid(x) for x in plan['tagsOut']],
                            'tagsAdded': [fl.hexid(x) for x in plan['tagsIn']], 'discovered': plan['place']}]
    return out, log
