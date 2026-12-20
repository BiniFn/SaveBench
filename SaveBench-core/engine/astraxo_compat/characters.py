# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
"""Characters (Trial, 2026-12-11, the owner: "we need a category only for MPC to switch, like Mandy to switch it to Lucia or
whatever, all his characters"; NPC is meant): Lucia or Jason takes the look of another character of the game, or gets the
own look back. Women on Lucia, men on Jason. 33 looks at first; since 2026-12-14 (the owner: "Yes, add them") every
character look of Save Garage 1.61.0 too, see THE NEW LOOKS below.

WHERE THE LOOKS ARE FROM
  mandy with her clothes    engine/play_as.py, as it is: the bytes the owner loaded on his PS5 (his test: the look shows, and it
                            stays after a save and a load). This module calls it and changes nothing in it.
  the other 32, and Mandy   Save Garage 1.57.0 by NotHGM, "Character looks": engine/sgx/charlooks.py with its data
  without her clothes       charlooksdata.py and charlooksworn.py, copied as they are (NOTICE.md). This module is ours.
  NOT one of them is his picture or his text: names are the game's, ids and marks are ours.

WHAT IS KNOWN, AND WHAT IS NOT ('seen' of each look)
  'ps5'     tested by the owner on his PS5 (2.1.8: the JOH Hostess, 2026-12-19, JOH HOSTESS below. Mandy with her clothes was, 2026-12-11, but on 2026-12-18 he saw her
            body and not her face, and since 2.1.8 she is written by Save Garage's writer, not the block he tested: 'saves', as the
            other three looks of working saves; WHY THE FACE DID NOT CHANGE).
  'saves'   Vicki, Sexyy Red, Valentina: they get exactly the kits that community saves hold which players report working
            on PS5 and Xbox (his charlooksworn.py). Not loaded on a PS5 by us.
  ''        the other 29 (and Mandy without her clothes is not tried either): no working save is known. The pieces are the
            character's own in the game's files and fit the same body, but nobody has seen the game show them.
  The voice, the story and the player model stay Lucia's and Jason's: only the look in PlayerAppearance changes.

WHAT IT WRITES, in the character's one entry of PlayerAppearance (section 9653b39d) and nowhere else
  * the look records that hold a face (3db5f65a, 2750d0b2, 13cbed55, a714bf1a when it is filled): face, hair, body;
  * for Mandy, Vicki, Sexyy Red and Valentina also the outfit she wears (9d26590d: the look's drawn pieces), the render cache
    $0xcabbe057 and the two outfit pointers, as the working saves hold them; with "their clothes" the outfit's kits too.
    Without them she keeps her own outfit: where the pointers name another one, its kits go into 9d26590d first, because
    the look needs the pointers there. An outfit that is on for a while only (a mission's: the Active pointer names it, the
    Preferred one does not) never goes into it (_wear);
  * for the other looks their clothes go into 9d26590d, every kit at BASE, with both pointers on it: the place and the
    state in which all four working saves hold clothes. Save Garage's page puts them into a free saved outfit instead;
    ours was chosen so that the look and the clothes come and go together. Not tried on a PS5 (_dress). The render cache
    stays as the game wrote it, as with every "wear it now" of this editor; only a piece that a working save holds too
    (one: Andrea's 335d8185, from Valentina's) gets its entry from there.
  One look to another: the one that is on comes off first (the kept copy, else the start look), because the four
  looks above keep some of her own pieces (teeth, skin) that the other looks take out.

WHEN IT IS THE OWN LOOK ('now' of read)
  The own head, and no piece of a look anywhere in the records above. A head alone does not say it: where only the head went
  back to her own, the rest of the look is still on her. So every face, hair and body kit that a look puts in counts, less
  what the start look has and what the barber and the salon sell (_MARKS): 'mixed' then, as with two faces.

THE WAY BACK
  own(b, inv) is a copy of the parts above as the save holds them, only while the own look is on; app.py keeps it in the data
  folder before the first look is written (own_looks.py) and hands it to apply(). It names the game it is of (game), and a
  save of another game never gets it. "Back" is one of three; the log says which ('back'):
  'copy'   this save slot's own copy: the same bytes go back, the clothes too. Also while an own look is on that is another
           one by now: then the kept one takes its place.
  'part'   the copy of another slot of the same game ('here': False): her face, hair and body from it. Her clothes stay as
           they are, because that save may have clothes that this one does not own. After Niko Bellic the own tattoos and
           the like come from it too (his recipe takes the place of whole records).
  'start'  no copy (a save that came with a look): the face, hair and body the game starts with (Save Garage's 'own' look),
           and the Hand piece 343c3d48, which his look does not name and Mandy's takes out. The clothes stay. 1.2.7: and one
           build kit (layer 1e047664), the one the game writes for the save's body value (_with_build): his start look has none,
           and every game-written save holds one.
  A copy is only used when it is whole (copy_ok): its checksum, the game's own text form, her own head and no piece of a look
  in it. A record the game filled with the look's face meanwhile gets her own face, hair and body from the copy; a pointer to
  an outfit that is empty now goes to 9d26590d; the times ($0x3d5b2169) go back only while they are still Mandy's.

THE NEW LOOKS (2026-12-14, Save Garage 1.61.0 by NotHGM; since 2.1.8 his 1.64.0: engine/sgx164, nine of his files copied as they
  are, tools/vendor_savegarage.py --beside sgx164, SOURCE.txt there)
  His list has the story's people (one face each, with body and skin) and the people of the streets (kind 'people': face and
  hair only). All but the nudists and the sexual or rude names are here (_more): the ones his older list did not have keep his ids.
  THE BODY SLIDERS: since 1.2.6 they are here too, below.
  THE WRITER is his newer one, for the first 33 too. Players told him that the looks the older one wrote mostly did not show in
  the game: only the look records had them. The newer one also puts the face, hair and skin pieces into the outfit worn, with
  the game's drawing data for them, as the saves that work do; it leaves the character's own skin marks and hair colours, takes
  the own beard and the shop's face piercings off, and the barber's hairstyle row (below). Mandy with her clothes stays the
  block the owner tested (play_as.py).
  'seen' says what is known: 'ps5' the owner's test, 'saves' working saves, 'players' two or more players saw it on a PS5,
  'one' one player did, 'part' players saw it with something wrong (Cal's hair colour, Viper's skin), '' nobody told.
  CLOTHES ('clothes', 'try', 'whole' of looks()): the looks of working saves have clothes that are known to show; Kodak brings
  his chain; Niko Bellic is one recipe, clothes and all ('whole'). The clothes of the other story people are pieces of their own
  that the game may leave out ('try': one such piece showed for a player, six did not), so the page offers them apart. The
  clothes of the people of the streets did not show at all: none are offered.

WHAT ELSE IN THE SAVE (2026-12-14; since 2.1.9 a look with hair of its own gives these rows its own barber hair instead, BARBER
  HAIR below: what follows is still so for a look without hair, the hidden ones, and for a look built from ids)
  * the barber's hairstyle: the game keeps a row for it in the inventory, and while it is there the bought hairstyle comes back
    over the look's hair. A look takes that one row out (barber.cut_style). "Back" puts the same row back where the kept copy
    has it ('more'); when things were bought meanwhile it goes to the nearest place (_put_row). A hairstyle bought while the
    look was on stays instead. A save that came with a look has no copy of its own: what a look of now would take out of it is
    kept alone (rest, own_looks.py) and goes back the same way.
  * Niko Bellic only: three values of Jason's entry (armour, sweat and dirt: CL.RECIPE_FIELDS) and the game's director rows
    (section 20c37cf5), as the recipe players use holds them. "Back" with the copy puts both back.
  * 2026-12-16 the barber's colour rows (colour_rows.py): the game keeps the hair colour, and Jason's beard colour, also as a row
    in the inventory, and the row wins over the look records (Save Garage's issues 400, 488, 498: a look with the player's
    colour). 2.1.3 to 2.1.7 gave that row the barber's colour nearest to the look's. 2.1.8: a look brings its own colour by name
    (new_looks SHADE), and the hair colour's row goes out of the inventory with the hairstyle's (colour_rows.cut), as the
    community's "MANDY OG HAIR" save holds it (made from their MANDY save so that her own hair shows: only Lucia's hairstyle,
    hair colour, nail polish and make-up rows are out of it). Only where "Back" can put that very row back: the copy keeps it
    whole ('colourRow' in 'more', with_rest makes it for a copy of an older version). "Back": this save's copy puts its kept rows
    back exactly ('shades', 'colourRow'); else a row that still has the colour of the look that was on (2.1.3 to 2.1.7:
    'wasRows') goes back to the own one (the kept one, else what the own look's base record says, _own_colours). A colour bought
    while the look was on stays. Mandy with her clothes is no exception any more: since 2.1.8 she is written by Save Garage's
    writer like every look (WHY THE FACE DID NOT CHANGE).

MORE CHARACTERS (2026-12-16, new_looks.py with new_looks_data.py, made by tools/gen_new_looks.py from VIce Studio's list of the
game's story people, by Loomirr, GPL-3.0; NOTICE.md)
  * 26 new looks: 11 monsters (kind 'monster': the alien, four demons, the farm monster, three ghosts, Mr. Mangrove, the merman)
    and 15 of the story's people, among them those Save Garage's players asked for (Kent Paul, Nate, Francisco, Kordell, Raina).
    The face pieces come with the game's drawing data where the game does not know them (DRAW), as his looks do. A monster with
    a body of its own ('ownBody': the alien and three of the demons) keeps the player's clothes; with 'clothes' they come off and its own body shows (_dress with none). Nobody has tried
    that: the game may put its default top and shorts on. One without hair ('hidden') wears the player's own hairstyle in the
    state that is not drawn, and the barber's hairstyle row goes out: else the bought one comes back over it.
  * 261 of his looks put right (FIXED): beards and make-up that were left out (Cal's moustache), Donnie's second head (an older
    look with two still reads as his, _SECOND), and the hair and beard colour of the character instead of the player's: the
    nearest colour the barber sells goes in, as kit and as row. 'was' is what the older version wrote, so such a look still reads
    as that look and comes off again.
  * The beard after the body (_tidy, _beard_last): a player saw a beard vanish in the game when slider kits came after it, and
    keep it with them before (Save Garage's issue 202). Jason's looks from these tables bring face, hair, body in that order, so
    in every look record with a face his beard and its colour move after the last slider kit. A working save's look stays as
    that save holds it.

WHEN THE GAME TAKES A LOOK OFF ('fell' of read, 2026-12-16)
  On the owner's PS5 the game took several looks off again (Vicki, Andrés, Briana, Brittney): every kit it does not know goes out
  of all records and the start pieces come in; the render cache keeps the old entries. Only Mandy stayed, and a save written
  after the game had loaded it once kept another one too. So: load the save by hand, and when the look is not there, load it
  once more before saving (the page's steps). _fell finds the look whose head is still among the cache's first 23 entries while
  no record holds it (7 of the 1,286 characters on this PC, all of them the owner's lost looks, and no save with an own look);
  the page offers to put it on again. A copy of this save that is kept stays the way back (own_looks.with_copies).

CHECKED BEFORE ANYTHING IS RETURNED (apply)
  Only PlayerAppearance differs (and the two parts of WHAT ELSE IN THE SAVE); in it only the parts named above, and only in
  the entry of a character who was asked for:
  everything else is compared as bytes (_check); each character reads as asked; the same edit again changes nothing. A
  refusal writes nothing. A save whose entry is not laid out as play_as knows it, whose kits are not in the game's text
  form, or that does not say which game it is of, offers no look for that character (read: 'problem').

BODY SLIDERS (Trial, editor 1.2.6; Save Garage's "Body sliders" by NotHGM, from expcodes' PR #332 there; the owner: "Make it
better then him and more advanced! And fix every bug it have")
  The game's body-shape table gives each body control (chest volume, weight of the belly, muscle of the biceps ...) one kit per
  amount, on a layer of its own (bodysliders.py, 35 controls). A choice may carry 'shape': {layer: kit, or '' for no kit on that
  layer}, with a look or alone ('look': None), or 'reset'. Only the look records with a face change, and in them only the kits
  of the layers asked for (his body_shape, unchanged): they go in after the record's last body-shape kit, but never after the
  first hair or beard kit of the barber (his 1.60.0 fix: a long beard vanished in the game when sliders came after it). Alone,
  nothing else in the save changes: not the outfit worn, the pointers, the cache, the other character, the look.
  'reset' gives every layer back what the look the character has after the edit brings (look_shape): for the own look no
  slider kit at all, which is what every game-written save on this PC has (637 read on 2026-12-15: only the build layer
  1e047664, which is no slider). So a reset on the own look gives the save back byte for byte. A save with parts of a look
  ('mixed') has no body of its own to go back to: no reset there.
  Read back: read()'s 'shape' {layer: kit} (the base record), 'shapeSame' (every record with a face holds the same),
  'lookShape' (what the look that is on brings), 'wornShape' (slider kits in the outfit worn: three looks of working saves
  keep some there, which the sliders do not change; the page says so).
  What is NOT offered: a skin tone as a number (there is none in the save: the skin is a kit of the look), and wet skin. The
  entry's RPGData has a number from 0 to 1 and two counters that Save Garage calls sweat and dirt (CL.NK.FIELDS); in the 8 test
  saves they go from 0 to 0.93, so they change while one plays, and nothing shows what a written value would do in the game.

WHY THE FACE DID NOT CHANGE (2.1.8; the owner: "even for Vicki and Mandy, always their faces are like Lucia's. No one is changing,
  only the body is changing"). Read on the owner's own saves of his PS5 (the sessions of this PC, 2026-12-11 to 12-18, read only):
  * the face and the hairstyle are drawn from the render cache entries of the pieces in the outfit worn (9d26590d), not from the
    look records (Save Garage 1.62.0, GitHub 442/427: "her skin, hair colour, body and tattoos changed, her face and hairstyle
    didn't"; on the owner's PS5 Bella's face showed, written with the head's entry, 2026-12-18);
  * his slot SARC0000 has held Mandy's look records since 2026-12-11 with NO entry of hers in the cache (that day's write left the
    cache as it was), and the game kept it so in every save since: Lucia's face on Mandy's body;
  * his SARC0001 got Mandy's block with the cache on 2026-12-16, beside his bought hairstyle row (the block never took it out);
    his next save from the game had her head, eyes, hands, feet, lashes and hair out of every record and of the outfit worn, his
    own back in the base record with the row's hairstyle (bd0ee48c Dutch braid) and its colour, and her body shape, skin,
    brows and make-up still there: the body changed, the face did not;
  * Briana on SARC0001 (2026-12-12) was written without any cache entry (an older writer: 1.61.0 skipped the entries on a cache
    the game had left holes in, which 1.62.0's closed() fixed).
  So since 2.1.8: Save Garage 1.64.0's writer for every look (its cache entries on such saves too), Mandy with her clothes
  through it as well (not the block), and both barber rows out with the look's hair. A save written before still reads as that
  look and asks to be written again ('again'): that puts the entries in. Only a load on the PS5 can show that the game keeps
  the face now.

BELLA AND BUILD FROM IDS (Trial, editor 2.1.3; the owner: "build their own like [NPC] ... with the hashes", "not a new editor")
  * Bella, the Jack of Hearts dancer, is a look of new_looks_data.py like the others (tools/gen_new_looks.py MIC: Mic Scripts' reading
    of the game's files). Her head is the base head of many street women, and one look of Save Garage's that this page leaves out has
    it too: _faces tells the two apart by the share of each one's pieces the records hold (_SHARED), as his own reader does.
    2.1.8: every piece of Mic's list by its own name: her hair colour 45225f28 (2.1.3 to 2.1.7 wrote Blonde Bleach 002 in its
    place and left Lucia's brows colour 776b20b8 beside hers), her three tattoos and her make-up (new_looks ONE OF EACH).
  * A look built from ids (look NPC, 'npc' with its pieces: engine/npc_ids.py checks every one again, custom()) is written by the same
    writer as the looks of the cards: _put_on's way for a look whose clothes nobody has seen work, with Save Garage's plan and extras
    called for a look that is not in his table (_write_look: what his apply() does, with his read-back; test_npc_build.py compares
    the two on real saves). Checked as every look (_check), but read as asked by what it holds (_npc_holds): no card says its name,
    so read() names the look whose head it has, or 'mixed'. The way back is the same as for every look (the kept copy, else the
    start look). A barber's hair or beard colour in it goes into the barber's row (npc_ids 'rows'); no sliders with it.

JOH HOSTESS (Trial, editor 2.1.8; the owner, 2026-12-19: the look he tested and liked on his PS5, "BELLA TEST 5"; engine/hostess.py)
  One card, 'ps5', written in four parts in TEST 5's order: the face of Save Garage 1.65.0's 'bella_npc15' (face only, his writer of
  1.64.0), the Barber's hairstyle and colour (rows and kits), 15 body sliders, and every tattoo she wears off (rows and kits). _one
  writes the face, _side the rest. Her head is the one of Save Garage's Tourist Vacation Shopping (F), which leaves the cards (one
  look a head; a save with it reads by the share of each one's pieces, _SHARED, where her sliders do not count). read(): on as the
  game keeps it (hostess.on: the game drops her brows and the face in the outfit worn), so 'again' only where her face or the two
  barber rows are not there. The way back: as for every look, and her inventory rows too (hostess.rows_back, from _side): the card's
  hairstyle row out and the kept one back, the kept colour, and the tattoo rows, which the copy keeps since this card (own() and
  rest() with tattoos, asked for by own_looks.py when this card is picked; 'tattoos' in 'more'). _check_side allows exactly that.

BARBER HAIR (Trial, editor 2.1.9; the owner's PS5, 2026-12-19, BELLA TEST 1-6: a look's own hair kit drew as a bald head with a
  bandana, the barber's rows drew; engine/look_hair.py has the evidence)
  Every look with hair of its own gets the barber's hairstyle and hair colour that come closest to it (engine/look_hair_data.py, by
  tools/gen_look_hair.py), and on Jason the barber's beard and beard colour where the look has a beard: the rows in the inventory and
  the kits in the look records, as the Hair editor writes them (Save Garage's Barber, _barber_on). The look itself goes on without its
  hair (_look_on: every part but 'hair'; on Jason with the barber's beard in the place of its own, a piece of the face that his writer
  then keeps at every write: his plan and extras for that look, _write_look), so the face is written fresh with its drawing data as
  before, and no hair goes into the outfit worn.
  The barber changes a colour, beard or beard colour row only where the character has one (in place: the item and a new number), and
  the hairstyle's row in place too, or adds it where there is none (a story hairstyle). After the Barber put Jason's beard or beard
  colour in, his writer goes over the look once more (_side; not with body sliders in the same edit, which his writer would undo):
  in a record the game's start look wrote, the Barber's beard colour can sit where the writer would not leave it, and the same look
  again must give the same bytes. The way back: the look records as for every
  look; the look's hairstyle row goes and the kept one comes back in its place (_barber_back, then as for every look); the colour rows
  get the kept item and number back (_shades); Jason's beard row too ('beardRow' in 'more', kept since 2.1.9; an older copy gets it
  while a look that did not change it is on, with_rest), else the game's start row. One look to another, and a look written the old
  way (by 2.1.8: its own hair kit) when it is picked again: the one that is on comes off the whole way first (_edit, _off_first), as
  for the JOH Hostess; the look written the old way without this save's own copy only its hair (_hair_back: the own hair of the
  copy of another slot, or the game's start hair, takes the place of the look's, so its face and body stay as they were). Not so: a
  look without hair of its own ('hidden'), Niko Bellic's recipe, Donnie 2 (look_hair_data LEFT: the
  writer cannot leave its hair out), the JOH Hostess (her own barber hair, hostess.py), a look built from ids. looks() gives each
  look's barber hair for its card ('hair', look_hair.line).

Errors are play_as.PlayAsError with its codes ('layout' | 'unknown' | 'verify_failed'): money.patch and the page already know
them, and the rules with saved outfits (playas_with_outfits, playas_look_on) are the same for every look.
"""
import hashlib
import json
import re
import threading

import sys

from . import colour_rows as CR
from . import hostess as HO
from . import look_hair as LH
from . import money
from . import new_looks
from . import play_as as PA
from . import worn_marks as WM
from .play_as import PlayAsError
import barberdata as BD, charlooksdata as CD, featurelib as fl, guns, items, jsonedit as je, levels as LV
import barber as BB, charlooks as CL
from . import bodysliders
from . import barber_more
from . import barber_shop

# join-127 review: the barber's beards as the game wears them (barber_shop.py) belong to Save Garage's Barber and look code
# from the start, not only once the Hair page was opened: else a look put on or taken back in a fresh session does not know
# the further pieces of a several-piece beard as beards and leaves them (two beards). extend() runs once (thread-safe).
barber_shop.extend(BB, CL, barber_more)

# His table of the body sliders (a file of his next to charlooks.py; here a module, so that every build has it): which kits are
# a body shape. A slider somebody set with Save Garage goes out with the rest of the body then, as in his own program.
_seen_slider_ids = {s['id'] for s in CL.SLIDERS}
CL.SLIDERS.extend(s for s in bodysliders.DATA['sliders'] if s['id'] not in _seen_slider_ids)
CL.SHAPE_LAYER.update(bodysliders.DATA['layers'])
CL.SLIDER_KITS.update({k: s['id'] for s in CL.SLIDERS for _, k in s['opts']})
for _k in CL.SHAPE_LAYER:
    CL.ROLES.setdefault(_k, 'shape')
# 1.2.6: his charlooks.py makes SLIDER_LAYERS when it is loaded, from a table that is not there yet in this build (bodysliders.json
# is our module bodysliders.py): it stayed empty, and his 1.60.0 beard fix (body_shape: a slider kit an older version put after
# the hair and beard moves ahead of them) never ran. Made again here from the table (module text, BODY SLIDERS).
CL.SLIDER_LAYERS = frozenset(s['id'] for s in CL.SLIDERS)
LAYERS = tuple(s['id'] for s in CL.SLIDERS)                  # the table's order
new_looks.register()                                         # 2026-12-16: the new characters, and his looks put right (module text, MORE CHARACTERS)
HO.register()                                                # 2.1.8: JOH Hostess (blonde, fit), the owner's PS5 test (module text, JOH HOSTESS)
HOSTESS = HO.ID
_ME = sys.modules[__name__]                                  # (hostess.py calls back into this module)

SEC = PA.SEC                                                 # PlayerAppearance
WHO, NAME = PA.WHO, ('Lucia', 'Jason')                       # inv 0 = Lucia, 1 = Jason
FIVE = (PA.BASE, PA.LOOK2, PA.BOTH, PA.LOOK3, PA.MAIN)       # the records play_as and charlooks write
HEX = re.compile(r'[0-9a-f]{8}')
INV, DIRECTOR = money.SEC_INV, CL.DIRECTOR                   # the two other sections (module text, WHAT ELSE IN THE SAVE)
# (inv, our id, Save Garage's preset id, the name on the card, what is known: see the module text)
_TABLE = (
    (0, 'mandy', 'mandy', 'Mandy', 'saves'),                # (2.1.8: 'ps5' before; module text, WHAT IS KNOWN)
    (0, 'vicki', 'vicki', 'Vicki', 'saves'),
    (0, 'sexyy_red', 'tal_sr', 'Sexyy Red', 'saves'),
    (0, 'valentina', 'valentina', 'Valentina', 'saves'),
    (0, 'andrea', 'andrea', 'Andrea', 'players'),
    (0, 'andy', 'andy', 'Andy', ''),
    (0, 'annabelle', 'annabelle', 'Annabelle', ''),
    (0, 'bailey', 'bailey', 'Bailey', ''),
    (0, 'briana', 'briana', 'Lucia Big Booty 🍑', ''),     # 2026-12-12 the owner's name for Briana's look; his picture: ui/characters/briana.webp
    (0, 'celine', 'hotel_widow', 'Celine', ''),
    (0, 'jaylah', 'jaylah', 'Jaylah', ''),
    (0, 'story_face_36', 'story_d5a7889f', 'Story face 36', ''),
    (1, 'andres', 'andres_deleon', 'Andrés', ''),
    (1, 'billy', 'billy', 'Billy', ''),
    (1, 'bledar', 'bledar', 'Bledar', ''),
    (1, 'bush', 'bush', 'Bush', ''),
    (1, 'cal', 'cal', 'Cal', 'part'),
    (1, 'castro', 'castro', 'Castro', ''),
    (1, 'cesar', 'cesar_navarro', 'César', ''),
    (1, 'chester', 'chester', 'Chester', ''),
    (1, 'danny', 'danny', 'Danny', ''),
    (1, 'dj_tipdollaz', 'dj_tipdollaz', 'DJ TipDollaz', ''),
    (1, 'donnie', 'donnie', 'Donnie', ''),
    (1, 'dook', 'dook', 'Dook', ''),
    (1, 'doug', 'doug', 'Doug', ''),
    (1, 'drequan', 'drequan', 'Dre’Quan', 'players'),
    (1, 'dwnply', 'dwnply', 'DWNPLY', ''),
    (1, 'elonzo', 'elonzo', 'Elonzo', ''),
    (1, 'erjon', 'erjon', 'Erjon', ''),
    (1, 'gustavo', 'gustavo_herrera', 'Gustavo', ''),
    (1, 'halifax', 'benedict_halifax', 'Halifax', ''),
    (1, 'older_jason', 'jason_old', 'Older Jason', ''),
    (1, 'story_face_35', 'story_76ecf0d2', 'Story face 35', ''),
)
# What players told of the new looks, by his id (Save Garage 1.61.0's own list, charlooks.PLAYER_CONFIRMED and the text above
# it, and github.com/NotHGM/save-garage/issues/312, 11 to 14 Dec 2026; a PS5, and Cal's on an Xbox): two or more of them, one, or with a fault.
_TOLD = {(0, 'nicole'): 'players', (1, 'hitman'): 'players',
         (1, 'ped_a701323b'): 'one', (1, 'ped_62e3ca83'): 'one', (0, 'nastydimez_roxyrashad'): 'one',
         (1, 'raul'): 'part', (1, 'tal_kb'): 'part', (1, 'bones'): 'part', (0, 'viper'): 'part'}
_FIRST = len(_TABLE)                                         # the looks of before 2026-12-14


# left out: the nudists, and the looks with a sexual name or a swear word for one
_NOT = re.compile(r'nudist|naked|porn|\bdick\b|\bfap\b|douche|sugar (?:baby|daddy)|strip ?club|\bsexy\b', re.I)


def _heads_of(who, p):
    """The heads (kits with the role 'head') of a look of his table."""
    return {k for k, _ in p.get('face') or () if (CD.OWN[who].get(k) or CL.ROLES.get(k)) == 'head'}


def _more():
    """The looks of Save Garage 1.61.0 that the table above does not name: (inv, his id, his id, the name on the card, what is
    known), the story's people first, each kind by name. Those of _NOT are left out. The people of the streets have the game's
    names for them, without its marks for woman, man, age and gay; the second one of a name gets a 2.
    2.1.4 (his data of 1.64.0, engine/sgx164 charlooksnpc.py): also left out, his looks whose head another look of this page has
    (no two cards have the same head: the save says which look is on, _HEADS): the other hairstyles of a model on the same face
    and the PTT Youngin$ looks (his SHARED: "charlooks.now() tells them apart by the share of their kits the records hold").
    Their pieces stay in his table: Build from IDs knows them, and a save one of them was written into reads as it does for his
    looks this page leaves out (_SHARED, by the share of each look's kits). (His Kordell, Francisco, Nate and Raina are out of
    his table already: SAME HEAD above; the rule below would leave them out too.)"""
    have, used, out = {(inv, sg) for inv, _, sg, _, _ in _TABLE}, {}, []
    shared = getattr(CL.NPC, 'SHARED', frozenset())          # his own list (1.62.0): looks whose head another look has
    taken = {(inv, k) for inv, _, sg, _, _ in _TABLE if (WHO[inv], sg) in CL.PRESETS for k in _heads_of(WHO[inv], CL.PRESETS[(WHO[inv], sg)])}
    for (who, sg), p in CL.PRESETS.items():
        inv = WHO.index(who)
        if sg == 'own' or (inv, sg) in have or _NOT.search(p['name']):
            continue
        if sg in shared or {(inv, k) for k in _heads_of(who, p)} & taken or (who, sg) in getattr(CL, 'EXPERIMENTAL_IDS', ()):
            continue                                         # (2.1.8: his hand-built 'Redneck Pool (F)' of 1.64.0 has the head of
                                                             # his Yacht Crew Mid (F): one look a head, as for SHARED)
        name = re.sub(r'\s*\((?:F|M)(?:, \w+)?\)|\s*#\d+(?: \([0-9a-f]{8}\))?$|\bGay\b', '', p['name']).replace('Finalchapter', 'Final Chapter')
        out.append((p.get('kind') == 'people', re.sub(r'\s+', ' ', name).strip().replace("'", '’'), inv, sg))
    rows = []
    for _, name, inv, sg in sorted(out, key=lambda x: (x[0], x[1].lower(), x[2], x[3])):
        n = used[inv, name.lower()] = used.get((inv, name.lower()), 0) + 1
        rows.append((inv, sg, sg, name if n == 1 else '%s %d' % (name, n), _TOLD.get((inv, sg), '')))
    return tuple(rows)


# 2.1.4 SAME HEAD (new_looks.py): his looks whose head a new look of ours has (his Kordell, Francisco, Nate and Raina of 1.62.0) go
# out of his table in memory: one look a head, so every reader (his charlooks.now too) names the look that is on. Not a look this page
# leaves out by name (_NOT: Bella's twin), which the readers tell apart by the share of its pieces (_SHARED)
for _k in new_looks.same_head():
    if not _NOT.search(CL.PRESETS[_k]['name']):
        del CL.PRESETS[_k]
_TABLE += tuple((WHO.index(who), i, i, name, '') for who, i, name, *_ in new_looks.D.NEW)      # 2026-12-16: the alien and the others
# 2.1.8 JOH HOSTESS: tested by the owner on his PS5 ('ps5'). Before _more(): her head is that of Save Garage's Tourist Vacation Shopping
# (F), which leaves the cards then (one look a head), as his own 1.65.0 tells the two apart by their share of kits
_TABLE += ((HO.INV, HO.ID, HO.ID, HO.NAME, 'ps5'),)
_TABLE += _more()
# 2.1.9 (the owner, 2026-12-19, his PS5 photo of it: "This is Hulk ... Name him Hulk"): Jason's look kyle_monster, Save Garage's "Farm
# Monster Man", is Hulk on its card, in the log and in every other line; its old name and "monster" stay words to find it by (_AKA).
# His own photo is its card's picture (app.characters_looks: ui/characters/hulk.webp), with no credit line. Lucia's Farm Monster stays
_RENAME = {(1, 'kyle_monster'): 'Hulk'}
_AKA = {(1, 'kyle_monster'): 'Farm Monster Man monster'}
_TABLE = tuple((inv, i, sg, _RENAME.get((inv, i), name), seen) for inv, i, sg, name, seen in _TABLE)
_SG = {(inv, i): sg for inv, i, sg, _, _ in _TABLE}          # our id -> his preset id
_OURS = {(inv, sg): i for inv, i, sg, _, _ in _TABLE}
# Three kits of the player whose save Mandy's block came from (his charlooks.py: "a tattoo, unknown kits"). The last two are in
# no group, so the start look alone would leave them on Lucia. Other players can have the first one too (it is in 111 of the
# 572 saves with her own look on the development machine; by his table of body sliders it is a body shape), so they go only
# where one of the other two is: those came with the block.
_MANDY_LEFT = frozenset({'4f23a9d1', 'dd500b66', '1da907af'})
_MANDY_ONLY = _MANDY_LEFT - {'4f23a9d1'}
# Her second Hand piece (play_as.py, WHAT A MANDY SAVE HOLDS): Mandy's block takes it out, and it has no role in Save Garage's
# data, so his start look does not name it. Every record with her own face has it (those 572 saves), before her other body kits.
_HAND = '343c3d48'
# 2.1.9 BARBER HAIR: every beard item of the game (a kept 'beardRow' names one), and the beard row Jason starts with ('Shaped Stubble',
# Save Garage's barber.py: "The default rows Jason starts with"), for the way back without a copy
BARBER_BEARDS = frozenset(BD.ALL_BEARDS)
START_BEARD = 'aa57d686'


def _preset(inv, look):
    return CL.PRESETS[(WHO[inv], _SG[(inv, look)])]


def _worn_too(inv, look):
    """The clothes a look can bring, as [[kit, state]] (module text, CLOTHES); [] for none. Four outfits have a piece of the
    face among them (Dre'Quan's and Big Mike's beard, the eyelashes of two women): the writer sees to those with the face."""
    p = _preset(inv, look)
    if p.get('ownBody'):                                     # no clothes: its own body (_dressed)
        return []
    if p.get('pieces'):
        return p['pieces']
    return [] if p.get('kind') == 'people' else [x for x in p['outfit'] if _known(p) or CL.group_of(WHO[inv], x[0]) is None]


def _known(p):
    """Its clothes are known to show in the game: from a working save, or the piece such saves wear."""
    return bool(p.get('cw') or p.get('pieces'))


def _dressed(inv, look, asked):
    """Whether the look goes on with clothes: asked for and it has some, or it always comes with them. A character with a body of
    its own ('ownBody': the alien) has none: there 'with clothes' is that body, without the player's clothes over it."""
    p = _preset(inv, look)
    return bool(asked) if p.get('ownBody') else bool(_worn_too(inv, look)) and bool(asked or p.get('whole'))


_DRAWN = ('head', 'eyes', 'hair', 'hands', 'feet')


# 2.1.8: Vicki's three body kits (1.2.7 VICKI'S OWN BODY below) are in Save Garage 1.64.0's own Vicki look now (his LOOK_BODY_EXTRA),
# so they are in his table before the marks are made. They never count as a sign of a look, as in 1.2.7 (4f23a9d1 is also the game's
# own build for a fitness value of 12): left out here by name.
_NOT_MARKS = frozenset(('4f23a9d1', 'dd500b66', '1da907af'))


def _marks(inv, every=False):
    """The kits that only a look puts on this character (module text, WHEN IT IS THE OWN LOOK): not one of them is in the 608
    saves with Lucia's own look, or in the 632 with Jason's, on the development machine. The two hair colours of Lucia's looks
    and the two beard kits of Jason's that a barber has too are left out: anybody can have those. Of the looks of 2026-12-14
    only the drawn pieces count (four of their skin marks and brows are in saves with the own look), and nothing that the
    character has in the game's own data; a body slider's kit (Save Garage sells them to the own look too) never does. The same
    for what a look has got or lost since 2026-12-16 (new_looks: 'was' is how an older version wrote it). every: all the kits of
    all looks, for what has to come off (_start, look_kits)."""
    who = WHO[inv]
    start = {x for g in CL.GROUPS for x in CL.OWN_LOOK[who][g]}
    sold = CL._HAIR | CL._FACE | CL._BEARD
    out = set()
    for k, (n, i, *_) in enumerate(_TABLE):
        if n != inv:
            continue
        p = _preset(inv, i)
        first = {x for g in CL.GROUPS for x, _ in p.get('was', p)[g]} if k < _FIRST else set()
        for x in first | {x for q in (p, p.get('was', p)) for g in CL.GROUPS for x, _ in q[g]}:
            if x not in start and x not in _NOT_MARKS and int(x, 16) not in sold and (every or x not in CL.SLIDER_KITS) \
                    and (x in first or x not in CD.OWN[who] and (every or CL.ROLES.get(x) in _DRAWN)):
                out.add(x)
    return frozenset(out)


_MARKS = (_marks(0), _marks(1))
_LOOK_KITS = (_marks(0, True), _marks(1, True))

# 1.2.7 VICKI'S OWN BODY (Trial; Save Garage 1.63.1 by NotHGM, commit 85e840ed, LOOK_BODY_EXTRA and VICKI_BODY_ROLES, his note:
# "experimental", not A/B tested on a console). Players saw Vicki with "the previous, fuller body": her look took Lucia's build kit
# out (layer 1e047664) and wrote none. The confirmed full-body Vicki save he has holds three more body kits in Lucia's base record:
# the build kit 4f23a9d1 and the shape kits dd500b66, 1da907af. On this PC 4 of the 5 Mandy saves of the owner's PS5 tests hold the very
# same three in the base record (and in every other record with her face). The fifth (session 20261211-105543, SARC0005) holds the two
# shape kits there but the build e3213548, the game's own build for that save's body value 4 (4f23a9d1 is still in its other three
# records): so the game may write the build from the body value again, and Vicki's 4f23a9d1 may not stay. To check on the owner's
# PS5 test of Vicki (Trial). They go into Vicki's body group here; the two shape kits get the role 'shape' (body group), so a
# second Vicki changes nothing and any look's body takes them out again. Added AFTER _MARKS and _LOOK_KITS on purpose: 4f23a9d1 is
# also the game's own build for a fitness value of 12 (47 own-look saves here), so it must never count as a sign of a look. The way
# back is as before: _as_own takes all three out where dd500b66 or 1da907af is (_MANDY_LEFT), the kept copy brings the own build back,
# and without a copy the build of the save's body value goes in (_with_build).
_VICKI_BODY = ('4f23a9d1', 'dd500b66', '1da907af')
for _k in _VICKI_BODY[1:]:
    CL.ROLES.setdefault(_k, 'shape')
_p = CL.PRESETS[('lucia', 'vicki')]
_p['body'] = list(_p['body']) + [[_k, CL.BASE] for _k in _VICKI_BODY if _k not in {x for x, _ in _p['body']}]
del _p


# Pieces of the looks of 2026-12-14 that saves with the own look have too, in some outfit (609 of Lucia's and 633 of Jason's,
# every save of the development machine): the story's costumes, brows, skin, a T-shirt. They are no sign of a look. Read again on
# 2026-12-16 with the looks of that day (612 and 638): the last line of each.
_OWN_TOO = (frozenset('''bc6fec64 e6c064f9 814ac328 11a1bdcf 5981b546 375af2f1 f612b169 e5690c42 17a43eea 4c8626cc e3f0b72f e6756d72
                         a9de4911 ad9d1171 8820ed70 50b58792 56d51673 c616dc84 bad36614 0ce3804e bc212d39 07cca3dd 7ea5ddb2 021504f5
                         33355c07
                         70dae552 6fc9c623'''.split()),
            frozenset('''c8c73da0 b2024167 404d9e19 4efa7dce fffc9516 afec22c6 7714ce5e 82c4094b 89174c8c 54c397b0 53a416ea 2a7b538b
                         a2a8f72c 03b49e0f 37936b80 6ce0ddaa ec49906c 6ae6ac93 54c2f03c eac6dd23 7b5b5658 d4d4a60c ca49803a 3d087751
                         6527af78 01f714f7 09561c2f ac6b0b9b b7c5501d 7b3dc03d a2793f3a 32d06f51 de72c037 bd527351 1aca4373 95abba1e
                         1193fb76 2219dcc4 343ab304 c016cb2f 29cc4614 24844eac 181537d9 4c847c9e aaf13f8a 32502521 9ce0fb76 1106ef81
                         aea95cf0 e3570f00
                         3023c5cd b03c9257 be0ca13f 2d02589d bb2786a7 ec4bd2de da27df92 25d1568e'''.split()))


def look_kits(inv, now=None):
    """Every kit that only another character's look puts on this character, its clothes too, as ints (app.py's Outfit editor).
    now: the look that is on: its own pieces count also where own looks have them too (_OWN_TOO); 'mixed': every such piece."""
    who = WHO[inv]
    start = {x for g in CL.GROUPS for x in CL.OWN_LOOK[who][g]}
    worn = {k for (w, i), p in CL.PRESETS.items() if w == who and i != 'own' for part in ('outfit', 'worn') for k, _ in p.get(part) or ()}
    out = _OWN_TOO[inv] if now != 'mixed' else frozenset()
    if (inv, now) in _SG:
        p = _preset(inv, now)
        out = out - {k for q in (p, p.get('was', {})) for part in (*CL.GROUPS, 'outfit', 'worn') for k, _ in q.get(part) or ()}
    return frozenset(int(x, 16) for x in (_LOOK_KITS[inv] | (worn - start)) - out)


SEEN = ('ps5', 'saves', 'players', 'one', 'part', '')        # what is known of a look, the best first
NPC = 'npc'                                                  # 2.1.3: the look id of a look built from ids (module text, BUILD FROM IDS)


# ---- BODY SLIDERS (module text) ----

def look_shape(inv, look):
    """{layer: kit} of the slider kits the look puts into the records with a face ({} for the own look: no game-written save
    has one). Only kits at the base state, one per layer: a look with two on one layer, or another state, has None here."""
    if look == 'own':
        return {}
    p = _preset(inv, look)
    got = [(x, st) for g in CL.GROUPS for x, st in p[g] if x in CL.SHAPE_LAYER and CL.SHAPE_LAYER[x] in CL.SLIDER_LAYERS]
    out = {CL.SHAPE_LAYER[x]: x for x, _ in got}
    return out if len(out) == len(got) and all(st == CL.BASE for _, st in got) else None


def look_shape_read(inv, look):
    """1.2.7 (Body Editor): ({layer: kit} that read() says after the look, {layer: [kits]} of the layers where the look puts two or
    more kits). For the 15 looks with two kits on one control look_shape is None, and the page showed every slider "not set" while 7
    to 27 controls were written (radar body report, item 1; Save Garage #506). read() takes the last kit of a layer in the record:
    the writer puts the look's kits in its own order, so that is the last one of the look's list (test_body_editor.py checks it on
    real saves for every one of them)."""
    if look == 'own':
        return {}, {}
    p, read, twice = _preset(inv, look), {}, {}
    for g in CL.GROUPS:
        for x, _ in p[g]:
            if x in CL.SLIDER_KITS:
                layer = CL.SLIDER_KITS[x]
                twice.setdefault(layer, []).append(x)
                read[layer] = x
    return read, {k: v for k, v in twice.items() if len(v) > 1}


def sliders():
    """The table for the page: [{'id' (the layer), 'name' (his, English: the page says it in every language), 'opts' [[amount,
    kit]]}], in the table's order."""
    return [{'id': s['id'], 'name': s['name'], 'opts': [[a, k] for a, k in s['opts']]} for s in CL.SLIDERS]


# Body presets: only bodies a working save, the owner or players have seen in the game (a look's 'seen'), never made up
_PRESET_SEEN = ('ps5', 'saves', 'players', 'one', 'part')


def body_presets():
    """[{'id' (the look's), 'inv', 'name', 'seen', 'shape' {layer: kit}, 'tried', 'kind', and 'sameAs' (the id of an earlier
    preset of the same character with exactly this body) where there is one}]: the slider values of the game's own bodies, to put on
    a character's own body (or another look's) in one go. Every value is one a look of the game has; nothing is made up.
    1.2.7 (Body Editor): every look with one slider kit per control (about 130; the 15 with two kits on one control are no preset:
    sliders write one kit per control, so their body cannot be given). The ones known to show in the game come first, as before
    (the first 9); 'tried' False: game data, never tried in the game."""
    out, bodies = [], {}
    for inv, i, _, name, seen in sorted(_TABLE, key=lambda x: SEEN.index(x[4])):
        sh = look_shape(inv, i)
        if sh:
            p = {'id': i, 'inv': inv, 'name': name, 'seen': seen, 'shape': sh, 'tried': seen in _PRESET_SEEN,
                 'kind': 'people' if _preset(inv, i).get('kind') == 'people' else 'story'}
            key = (inv, tuple(sorted(sh.items())))
            if key in bodies:
                p['sameAs'] = bodies[key]
            bodies.setdefault(key, i)
            out.append(p)
    return out


def _shape_of(kits):
    return {CL.SLIDER_KITS[k]: k for k, _ in kits if k in CL.SLIDER_KITS}


# 1.2.7 (Body Editor) THE BUILD: the layer 1e047664 of the table is no slider. Every game-written own-look save holds one kit of it, and
# that kit follows the game's fitness value (Save Garage's physique value $0x98a91935 = 4 x strength level + weight level): read on the
# 385 different saves of this PC on 2026-12-16 (radar body report, section 3; 1 to 220 saves per kit, a few edited saves aside).
# {kit: (lowest value, highest value)}. Read only, to say it on the page; the sliders never write this layer (CL._sliders refuses it).
BUILD_LAYER = '1e047664'
BUILD = {'9d40f390': (0, 0), '0493f95d': (1, 1), '22a15897': (2, 2), 'e3213548': (4, 4), '595dfcfc': (8, 8), '4f23a9d1': (12, 12),
         '7a9cf563': (13, 14), '60b2aa8f': (16, 16), '4eec8703': (16, 16),                                         # Lucia's
         '3d95302f': (0, 0), 'be8672b5': (1, 1), 'ac77002e': (2, 2), '154286cd': (4, 4), '8595c4c1': (8, 8), '01b58f25': (12, 12),
         'd6304f1e': (14, 14)}                                                                                        # Jason's


BUILD_OF = tuple(tuple(list(BUILD)[a:z]) for a, z in ((0, 9), (9, len(BUILD))))         # Lucia's kits, Jason's kits, in the table's order


def fitness(b, inv):
    """The character's body value in the save: $0x98a91935 of ScriptCharacterPhysique (sgx/levels.py: 4 x strength + weight), or
    None where the save has none that can be read."""
    try:
        return LV._token(fl.Save(b).text(LV.SEC), WHO[inv], LV.PROGRESS)[1]
    except (fl.FeatureError, fl.money.SaveError, money.SaveError, KeyError, ValueError, IndexError, TypeError, AttributeError):
        return None


def build_for(inv, value, had=None):
    """The build kit the game writes for that body value (the table above, read on 385 saves), or None for a value no save here
    shows. Lucia's value 16 has two kits (60b2aa8f in 25 saves, 4eec8703 in 6; why is not known): `had` where it is one of them,
    else the first."""
    got = [k for k in BUILD_OF[inv] if value is not None and BUILD[k][0] <= value <= BUILD[k][1]]
    return had if had in got else got[0] if got else None


def _build_of(kits, value=None, inv=None):
    """1.2.7 the row's 'build': {'kit' (the record's build kit), 'kitValue', 'top' (the body values that kit stands for; None for a kit
    not in BUILD), 'value' (the save's own body value, fitness(); where it cannot be read, the kit's), 'match' (the kit is the one the
    game writes for that value; None where that is not known)}; None without a kit and without a value. A look can bring a build kit
    of its own (Mandy's and Vicki's 4f23a9d1): then 'value' is still the save's, not the look's."""
    got = [k for k, _ in kits if CL.SHAPE_LAYER.get(k) == BUILD_LAYER]
    if not got and value is None:
        return None
    kit = got[-1] if got else None
    lo, hi = BUILD.get(kit, (None, None))
    want = build_for(inv, value, kit) if inv is not None else None
    return {'kit': kit, 'kitValue': lo, 'top': hi, 'value': value if value is not None else lo,
            'match': None if want is None or kit is None else kit == want}


def _with_build(inv, old, new, value):
    """1.2.7 THE WAY BACK without a copy ('start'): the record `new` after the start look, with one build kit again. The start look
    (Save Garage's 'own') has none, so the build went out with the look's body, and no game-written save is without one (radar body
    report, section 3). The kit is the one the game writes for the save's body value (build_for); for a value with no known kit,
    the one the record had (old), if it is one of this character's. It goes where the old one was: after the nearest kit before it
    that is still there; a record that had none gets it after its last body kit."""
    if any(CL.SHAPE_LAYER.get(k) == BUILD_LAYER for k, _ in new):
        return new
    at = [n for n, (k, _) in enumerate(old) if CL.SHAPE_LAYER.get(k) == BUILD_LAYER]
    had = old[at[-1]][0] if at else None
    kit = build_for(inv, value, had) or (had if had in BUILD_OF[inv] else None)
    if kit is None:
        return new
    if at:
        prev = next((x for x in reversed(old[:at[-1]]) if x in new), None)
        pos = new.index(prev) + 1 if prev else 0
    else:
        body = [n for n, (k, _) in enumerate(new) if CL.group_of(WHO[inv], k) == 'body']
        pos = body[-1] + 1 if body else len(new)
    return new[:pos] + [(kit, CL.BASE)] + new[pos:]


def kept_shape(c, inv):
    """1.2.7: the body sliders {layer: kit} that "Back" brings with the kept copy c (own()): those of its base record, which always
    holds the own head (copy_ok) and is what both ways back use (_restore, _mine). {} for None or a copy that is not whole."""
    if not c or not copy_ok(c, inv):
        return {}
    return _shape_of(_kits({PA.K_KITS: json.loads(c['records']['%08x' % PA.BASE])}))


def _shape_read(s):
    """(shape of the base record, or of the first record with a face; every record with a face holds the same; the slider kits
    of the outfit worn)"""
    faces = [k for k in dict.fromkeys((PA.BASE, *s['faces'])) if k in s['faces']]
    shapes = [_shape_of(s['kits'][k]) for k in faces]
    return (shapes[0] if shapes else {}), all(x == shapes[0] for x in shapes), _shape_of(s['kits'].get(PA.MAIN, []))


def _pick(inv, look, shape):
    """The layers to write, {layer: kit or ''}, for a checked 'shape' and the look the character has after the edit."""
    if shape == 'reset':
        mine = look_shape(inv, look)
        if mine is None:
            raise PlayAsError('unknown')
        return {x: mine.get(x, '') for x in LAYERS}
    return shape


def _shape(t, inv, pick):
    """The section t with the pick in every look record with a face (his body_shape). 1.2.7 (Body Editor): in a record only the layers
    that do not hold the asked kit already are written; the others keep their place (before, every layer asked for went out and in
    again after the body: a "Reset body" with a look, or the whole body sent again by the page, moved kits that were right). A record
    with a slider kit after the hair or beard (an older version's write, or a look with its body after the hair: Mandy's block, Bones)
    still gets the whole pick, so that kit moves ahead (his 1.60.0 fix)."""
    s = _state(t, inv)
    todo = []
    for k in s['faces']:
        kits = s['kits'][k]
        late = any(CL.SHAPE_LAYER.get(x) in CL.SLIDER_LAYERS for x, _ in kits[_groom_at(WHO[inv], kits):])
        p = pick if late else {x: v for x, v in pick.items() if [y for y in kits if CL.SHAPE_LAYER.get(y[0]) == x] != ([(v, CL.BASE)] if v else [])}
        new = CL.body_shape(WHO[inv], kits, p)
        if new != kits:
            todo.append(_set(s, k, new))
    return _write(t, s['li'], todo) if todo else t


def _groom_at(who, kits):
    return next((n for n, (k, _) in enumerate(kits) if CL._bkind(who, k) in CL.GROOM_FIRST), len(kits))


def _shape_ok(who, old, new, pick):
    """A record after the sliders, checked on its own (not with body_shape): the kits of the other layers are all there, in the same
    order but for slider kits that move ahead of the hair; each layer asked for holds exactly the kit asked for; no slider kit after
    the first hair or beard kit of the barber; the hair and beard kits as they were, in their order."""
    def other(kits):
        return [x for x in kits if CL.SHAPE_LAYER.get(x[0]) not in pick]
    a, z = other(old), other(new)
    plain = lambda ks: [x for x in ks if CL.SHAPE_LAYER.get(x[0]) not in CL.SLIDER_LAYERS]      # noqa: E731
    if sorted(a) != sorted(z) or plain(a) != plain(z):
        return False
    for layer, kit in pick.items():
        if [x for x in new if CL.SHAPE_LAYER.get(x[0]) == layer] != ([(kit, CL.BASE)] if kit else []):
            return False
    if any(CL.SHAPE_LAYER.get(k) in CL.SLIDER_LAYERS for k, _ in new[_groom_at(who, new):]):
        return False
    return [x for x in old if CL._bkind(who, x[0])] == [x for x in new if CL._bkind(who, x[0])]


def looks():
    """Every look: [{'id', 'inv' (0 on Lucia, 1 on Jason), 'name', 'seen' (one of SEEN), 'clothes' (it can bring clothes),
    'body' (False: face and hair only), 'kind' ('story' | 'people' | 'monster'), and where it is so 'try': True (its clothes are
    not known to show), 'whole': True (the clothes always come with it), 'ownBody': True (its 'clothes' are none: the player's
    come off and its own body shows), 'aka' (other words to find it by), 'shape' (look_shape, where it has some), 'noShape' with
    'shapeRead' and 'shapeTwice' (1.2.7, look_shape_read) where it has two kits on one control, 'hair' (2.1.9, the barber's hair
    it gets: {'hair': 'Straight Classic, Bleach Blonde', 'beard': ...}, look_hair.line)}], the best known first."""
    out = []
    for inv, i, sg, name, seen in sorted(_TABLE, key=lambda x: SEEN.index(x[4])):        # (the order of the table within one)
        p = _preset(inv, i)
        clothes = bool(_worn_too(inv, i)) or bool(p.get('ownBody'))
        lk = {'id': i, 'inv': inv, 'name': name, 'seen': seen, 'clothes': clothes, 'body': bool(p['body']),
              'kind': p['kind'] if p.get('kind') in ('people', 'monster') else 'story'}
        if clothes and not _known(p):
            lk['try'] = True
        if p.get('whole'):
            lk['whole'] = True
        if p.get('ownBody'):
            lk['ownBody'] = True
        if p.get('hostess'):
            lk['hostess'] = True                             # 2.1.8: the page shows it as a card of its own (module text, JOH HOSTESS)
        hair = LH.line(inv, i)
        if hair:
            lk['hair'] = hair                                # 2.1.9: the barber's hair it gets, one line on its card (BARBER HAIR)
        sh = look_shape(inv, i)
        if sh:
            lk['shape'] = sh                                 # 1.2.6: the body sliders the look brings (look_shape)
        elif sh is None:
            lk['noShape'] = True                             # ... two kits on one layer: no reset to its body (look_shape)
            lk['shapeRead'], lk['shapeTwice'] = look_shape_read(inv, i)     # 1.2.7: what the save shows after it, and where two are
        aka = ' '.join(x for x in (CL.LOOK_NOTES.get((WHO[inv], sg), {}).get('aka') or p.get('aka'), _AKA.get((inv, i))) if x)
        out.append(dict(lk, aka=aka) if aka else lk)
    return out


# ---- reading ----

def _section(b):
    ents, secs, *_ = money._load(b)
    return secs[money._sec(ents, SEC)]


def _dump(v):
    """The compact text the game writes for the look records (no float in them, no name twice; the cache and the times have
    both, so those two are only ever moved as the save's own text)."""
    return json.dumps(v, separators=(',', ':'), ensure_ascii=False).encode()


def _kits(rec):
    """[(kit, state)] of a look record, as hex; 'layout' when one is not in the form the game writes."""
    try:
        got = [(k[PA.K_KIT]['$data'][2:], k[PA.K_STATE]['$data'][2:]) for k in rec[PA.K_KITS]]
        if all(HEX.fullmatch(k) and HEX.fullmatch(s) for k, s in got) and CL._text(got) == _dump(rec[PA.K_KITS]):
            return got
    except (KeyError, TypeError, AttributeError):
        pass
    raise PlayAsError('layout')


def _role(who, kit):
    return CD.OWN[who].get(kit) or CL.ROLES.get(kit)


_HEADS = tuple({x: i for n, i in _SG if n == inv for x, _ in _preset(inv, i)['face'] if _role(WHO[inv], x) == 'head'}
               for inv in (0, 1))                            # no two looks have the same head (engine/test_characters.py)
# The second head that three looks of Save Garage's had (Donnie's is another character's look by now): beside the first one it is
# that look as an older version wrote it
_SECOND = ({}, {x: _OURS[(1, sg)] for x, sg in new_looks.D.OLD_HEADS.items()})


def _shared(inv):
    """2.1.3: the heads of our looks that a look of Save Garage's which this page leaves out (_NOT) has too (Bella's is the base head
    of many street women, and his "Local Beach Pop Sexy" has it: tools/gen_new_looks.py SHARED): {head: [(that look's kits that are
    not the character's own, our look's id or None for his)], ours first}. _faces tells them apart by the share of each one's kits
    that the records hold, as his own reader does (charlooks.now): a save his look was written into still reads as another look."""
    who, heads = WHO[inv], {}
    for (w, sg), p in CL.PRESETS.items():
        if w == who and sg != 'own' and (inv, sg) not in _OURS:
            for x, _ in p['face']:
                if x in _HEADS[inv] and _role(who, x) == 'head':
                    heads.setdefault(x, []).append(p)
    # (2.1.8 JOH HOSTESS: her body sliders are no sign of her look, as in _marks: a save her face is in without them is hers)
    kits = lambda p, groups=CL.GROUPS: frozenset(k for g in groups for k, _ in p[g] if k not in CD.OWN[who] and not (p.get('hostess') and k in CL.SLIDER_KITS))     # noqa: E731
    # 2.1.9 BARBER HAIR: a look with the barber's hair holds none of its own hair (and on Jason not its own beard), so its kits are
    # counted without them too (and with them, as an older version wrote it); the barber's kits are anybody's and never count
    def mine(i):
        p, bh = _preset(inv, i), LH.of(inv, i)
        if not bh:
            return [(kits(p), i)]
        beard = {k for k, _ in p['face'] if LH.is_beard(who, k)} if bh.get('beard') else set()
        return [(kits(p), i), (kits(p, ('face', 'body')) - beard - LH.kits(inv, i), i)]
    return {x: mine(_HEADS[inv][x]) + [(kits(p), None) for p in ps] for x, ps in heads.items()}


_SHARED = (_shared(0), _shared(1))


def _theirs(inv, x, kits):
    """A head of _SHARED: whether the records (kits) hold more of a look of his (one our page leaves out) than of ours. 2.1.8: as his
    1.65.0 now() decides it (7f67a85, nowshare-160, ported into engine/sgx164): the look that accounts for the most of the kits first,
    the share of its own kits only where that ties (a share alone favours the smaller look: a save with part of a big look read as
    a small one it only shares a head and eyes with)."""
    share = [((len(ks & kits), len(ks & kits) / len(ks)) if ks else (0, 0.0), mine) for ks, mine in _SHARED[inv][x]]
    top = max(s for s, _ in share)
    return not any(mine for s, mine in share if s == top)


def _faces(inv, kits):
    """(the looks whose head is among the kits, whether a head of her own is, whether another one is). Her own: from the
    character's own data in the game and no look's here (the heads of the two story faces are in that data too). A head that
    a look of ours shares with one of Save Garage's that this page leaves out is the one of which the records hold more (_SHARED)."""
    heads = {x for x in kits if _role(WHO[inv], x) == 'head'}
    heads -= {x for x in heads if x in _SECOND[inv] and _SECOND[inv][x] in {_HEADS[inv].get(y) for y in heads - {x}}}
    rest = heads - set(_HEADS[inv])
    rest |= {x for x in heads - rest if x in _SHARED[inv] and _theirs(inv, x, set(kits))}
    own = {x for x in rest if CD.OWN[WHO[inv]].get(x) == 'head'}
    return {_HEADS[inv][x] for x in heads - rest}, bool(own), bool(rest - own)


def _state(t, inv):
    """What the looks need of the character's entry: {'li' (its index), 'ent', 'recs' {record: index}, 'kits' {record:
    [(kit, state)]}, 'faces' (the records that hold a face; the game's saved outfits are never one of them), 'now'
    ('own' | a look's id | 'mixed'), 'clothes' (that look's clothes are on; for a look with a body of its own: no clothes are),
    'fell' (_fell)}. PlayAsError('layout') for anything the module text does not describe."""
    who = WHO[inv]
    li, ent, recs = PA._where(t, inv)                        # play_as's own strict gate; it holds for Jason's entry too
    if _dump(ent[PA.K_RECS]) not in t or len(ent[PA.K_HEAD]) < CL.CACHE_N:
        raise PlayAsError('layout')                          # not the game's own text form: the writers could not be exact
    kits = {k: _kits(ent[PA.K_RECS][i]) for k, i in recs.items()}
    faces = [k for k in recs if k not in CL.OUTFIT_SLOTS and k != PA.MAIN and any(CL.is_head(who, x) for x, _ in kits[k])]
    if not any(_role(who, x) == 'head' for x, _ in kits[PA.BASE]):
        raise PlayAsError('layout')                          # a base look without a head this knows: nothing to change
    have = {x for r in dict.fromkeys(FIVE + tuple(faces)) for x, _ in kits[r]}
    found, mine, other = _faces(inv, have)
    if found or other:
        now = next(iter(found)) if len(found) == 1 and not mine and not other else 'mixed'
    else:
        now = 'mixed' if have & _MARKS[inv] else 'own'       # her own head, but pieces of a look are left
    clothes = False
    if now not in ('own', 'mixed'):
        out, worn = {x for x, _ in _worn_too(inv, now)}, {x for x, _ in kits[PA.MAIN]}
        clothes = (all(CL.group_of(who, x) for x in worn) if _preset(inv, now).get('ownBody') else bool(out) and out <= worn) \
            and PA._hash(ent[PA.K_ACTIVE]) == PA.MAIN
    return {'li': li, 'ent': ent, 'recs': recs, 'kits': kits, 'faces': faces, 'now': now, 'clothes': clothes,
            'fell': _fell(inv, ent) if now in ('own', 'mixed') else None}


def _fell(inv, ent):
    """The look that was on and that the game has put the character's own face in the place of (module text, WHEN THE GAME TAKES A
    LOOK OFF), or None: the save still has the drawing data of that look's head, and no record holds it."""
    try:
        heads = [_HEADS[inv].get(x['$0x65121749']['$data'][2:]) for x in ent[PA.K_HEAD][:CL.CACHE_N]]
    except (KeyError, TypeError):
        return None
    return next((x for x in heads if x), None)


def fell(b, inv):
    """The same of a save."""
    try:
        return _state(_section(b), inv)['fell']
    except money.SaveError:
        return None


def game(b, inv):
    """Which game a save is of: a short hash of the number the game gave this character's own place in the inventory
    (money._character_root). Read on the 577 saves of the development machine: 82 numbers, each the same through one game (up
    to 62 downloads of it, in up to 8 slots, edited or not) and another one in every other game; Lucia's, Jason's and their
    two wardrobes' numbers always change together. None when the save has none."""
    try:
        ents, secs, *_ = money._load(b)
        root = money._character_root(money._invs(secs[money._sec(ents, money.SEC_INV)])[inv], inv)
    except (money.SaveError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        return None
    return hashlib.sha256(b'%d' % root).hexdigest()[:16] if type(root) is int else None


def read(b):
    """[{'inv', 'who', 'now' ('own' | a look's id | 'mixed' | None), 'clothes' (the look's clothes are on), 'problem' (None
    | 'layout'), 'game' (game() or None), 'own' (mark() of the own look that is on, else None), 'again' (another look is on,
    and putting the same one on once more would change something: an older version wrote it, or the game changed it since), 'fell'
    (a look's id, with 'own' or 'mixed': the game took that one off, _fell)}] for Lucia and Jason. A character with a problem can take no look in this save. [] when the save has no readable
    PlayerAppearance at all. 1.2.6, the body sliders (module text, BODY SLIDERS): 'shape', 'shapeSame', 'wornShape', 'lookShape'
    (None for 'mixed', or a look whose slider kits are not one per layer); 1.2.7 'build' (_build_of: the build kit of the base record,
    no slider, and the save's own body value beside it); 2.1.9 'hairRows' (_hair_rows: the barber's rows beside the hairstyle's
    that a look with the barber's hair changes in this save; the card names only what goes in)."""
    try:
        t = _section(b)
    except money.SaveError:
        return []
    out, t_inv = [], _text_of(b, INV)
    for inv, who in enumerate(WHO):
        g = game(b, inv)
        try:
            if not g:
                raise PlayAsError('layout')                  # its own look could not be told from another game's: no look
            s = _state(t, inv)
            shape, same, worn = _shape_read(s)
            out.append({'inv': inv, 'who': who, 'now': s['now'], 'clothes': s['clothes'], 'problem': None, 'game': g,
                        'own': mark(_look(s)) if s['now'] == 'own' else None, 'again': _again(b, inv, s), 'fell': s['fell'],
                        'shape': shape, 'shapeSame': same, 'wornShape': worn,
                        'lookShape': None if s['now'] == 'mixed' else look_shape(inv, s['now']),
                        'build': _build_of(s['kits'][PA.BASE], fitness(b, inv), inv), 'hairRows': _hair_rows(t_inv, inv)})
        except PlayAsError:
            out.append({'inv': inv, 'who': who, 'now': None, 'clothes': False, 'problem': 'layout', 'game': g, 'own': None, 'again': False, 'fell': None,
                        'shape': {}, 'shapeSame': True, 'wornShape': {}, 'lookShape': None, 'build': None, 'hairRows': []})
    return out


_AGAIN = {}                                                  # (checksum of a save, character) -> _again(): it takes most of a second,
                                                             # and one save is read many times
_AGAIN_LOCK = threading.Lock()


def _again(b, inv, s):
    if s['now'] in ('own', 'mixed'):
        return False
    if s['now'] == HOSTESS:                                  # 2.1.8: on as the game keeps it (hostess.py, WHAT THE GAME DID)
        return not HO.on(_ME, b, s)
    if _preset(inv, s['now']).get('whole'):                  # his recipe is the only way he was ever written; other clothes, or
        return any(not _has(s['kits'].get(k, []), CL.NK.RECORDS['%08x' % k]) for k in (PA.BASE, PA.LOOK2))     # a new tattoo: no fault
    key = hashlib.sha256(b).digest(), inv
    with _AGAIN_LOCK:
        got = _AGAIN.get(key)
    if got is None:
        # 1.2.6: body sliders set on the look are no fault: the look is checked with its own body sliders back (as "Reset body"
        # puts them), and slider kits count in any order (_sorted). The look's writer does not keep the order of a record that has
        # other slider kits, so it is never run on one here.
        mine, cur = look_shape(inv, s['now']), _shape_read(s)[0]
        if mine is None and _slid(inv, s):
            return False                                     # two kits of the look on one layer, and other sliders: not to be told
        if mine is not None and any(cur.get(x, '') != mine.get(x, '') for x in LAYERS) and _shape_read(s)[1]:
            b = _file(b, _shape(_section(b), inv, {x: mine.get(x, '') for x in LAYERS}))
        try:
            txt, log, _ = _edit(b, _wants(b, [{'inv': inv, 'look': s['now'], 'clothes': s['clothes']}]))
            drop = mine is None                              # 1.2.7: two kits of the look on one layer, some taken out by sliders:
            got = bool(log) and (any(k != SEC and v != _text_of(b, k) for k, v in txt.items())       # the look is the rest
                                 or _sorted(txt[SEC], inv, drop) != _sorted(_section(b), inv, drop))
        except PlayAsError:
            got = False
        with _AGAIN_LOCK:
            while len(_AGAIN) >= 64:
                del _AGAIN[next(iter(_AGAIN))]
            _AGAIN[key] = got
    return got


def _slid(inv, s):
    """Slider kits in the records with a face that the look that is on does not bring."""
    p = _preset(inv, s['now'])
    theirs = {x for g in CL.GROUPS for x, _ in p[g]}
    return any(x in CL.SLIDER_KITS and x not in theirs for k in s['faces'] for x, _ in s['kits'][k])


def _sorted(t, inv, drop=False):
    """The character's entry with the slider kits of each look record in one order: where a look's body sliders sit among its
    body kits does not make it another look (a reset on a look puts them together, after the body). 1.2.7: and the other kits of
    the body group (hands, feet, build, skin ...) after the rest, in their own order: some looks (Bones, Bush, Shane and about 25
    more) have their body after the hair; sliders put on them go ahead of the hair (his 1.60.0 rule), and the look's writer then
    puts the whole body group where its first kit is. That is the same look; before, read() said "again" and apply() refused
    the look with sliders (verify_failed). drop: without any slider kit (a look with two kits on one layer: _again)."""
    who = WHO[inv]
    ent = json.loads(je.get(t, PA._PATH + [_state(t, inv)['li']]))
    for r in ent[PA.K_RECS]:
        if isinstance(r, dict) and isinstance(r.get(PA.K_KITS), list):
            kits = r[PA.K_KITS]
            slid = lambda k: k[PA.K_KIT]['$data'][2:] in CL.SLIDER_KITS     # noqa: E731
            body = lambda k: not slid(k) and CL.group_of(who, k[PA.K_KIT]['$data'][2:]) == 'body'      # noqa: E731
            r[PA.K_KITS] = [k for k in kits if not slid(k) and not body(k)] + [k for k in kits if body(k)] \
                + ([] if drop else sorted((k for k in kits if slid(k)), key=lambda k: json.dumps(k, sort_keys=True)))
    return ent


def _has(kits, ids):
    return set(ids) <= {k for k, _ in kits}


# ---- the copy of the own look ----

def _sum(c):
    return hashlib.sha256(json.dumps({k: v for k, v in c.items() if k != 'sum'}, sort_keys=True).encode()).hexdigest()


def _look(s):
    """The look itself in a copy, from _state(), which has checked that the kits are in the save as this text."""
    return {'active': '%08x' % PA._hash(s['ent'][PA.K_ACTIVE]), 'last': '%08x' % PA._hash(s['ent'][PA.K_PREF]),
            'records': {'%08x' % k: CL._text(s['kits'][k]).decode() for k in dict.fromkeys(FIVE + tuple(s['faces']))}}


def mark(c):
    """A short checksum of the look itself in a copy: its records and the two pointers, not the cache and the times, which the
    game keeps up to date by itself. Equal marks, the same look: so a kept copy can be compared with what a save has on."""
    return hashlib.sha256(json.dumps([c['active'], c['last'], c['records']], sort_keys=True).encode()).hexdigest()[:16]


def own(b, inv, tattoos=False):
    """The character's own look as this save holds it, for the way back: {'who', 'game' (game()), 'records' {record: its kits,
    the save's own text}, 'active', 'last' (the two outfit pointers), 'cache', 'times' (the save's own text), 'sum', and since
    2026-12-14 'more' (_rest_of_it)}; None while another look (or a part of one) is on, or when the entry is not laid out as
    known. tattoos (2.1.8, the JOH Hostess card): 'more' has Lucia's tattoo rows too."""
    g = game(b, inv)
    try:
        t = _section(b)
        s = _state(t, inv)
    except money.SaveError:
        return None
    if s['now'] != 'own' or not g:
        return None

    def raw(key):
        return je.get(t, PA._PATH + [s['li'], key]).decode()

    c = dict(_look(s), who=WHO[inv], game=g, cache=raw(PA.K_HEAD), times=raw(PA.K_TIMERS), more=_rest_of_it(b, t, inv, tattoos))
    c['sum'] = _sum(c)
    return c


def with_tattoos(c, b, inv):
    """2.1.8 (JOH Hostess): the kept copy c (this save slot's own, whole) with the character's tattoo rows of the save b, where it has
    none yet and b has them (no look but that card takes them out, and it is not on in b); else None. While another look is on they
    are read in the inventory that look leaves when it comes off with c, the one the card then goes on in (_edit): that look may
    have taken the hairstyle and colour rows out, and their places count."""
    if inv != HO.INV or 'tattoos' in c.get('more', {}) or not copy_ok(c, inv):
        return None
    try:
        now = _state(_section(b), inv)['now']
        if now == HOSTESS:
            return None
        if now != 'own':
            b = apply(b, [{'inv': inv, 'look': 'own', 'own': c}])[0]
    except (money.SaveError, PlayAsError):
        return None
    tc = HO.tattoo_copy(_text_of(b, INV) or b'')
    if not tc:
        return None
    c = dict({k: v for k, v in c.items() if k != 'sum'}, more=dict(c.get('more', {}), tattoos=tc))
    return dict(c, sum=_sum(c))


def _text_of(b, sec):
    """The text of another section of the save, or None without one."""
    ents, secs, *_ = money._load(b)
    return next((bytes(x) for e, x in zip(ents, secs) if e[0] == sec), None)


def _row(b, who):
    """The barber's hairstyle row of the character (barber.style_row), or None: none, several, or an inventory laid out
    another way."""
    t = _text_of(b, INV)
    return _style(t, who) if t else None


def _style(t, who):
    """The same from the inventory's text."""
    try:
        return BB.style_row(t, who)[0]
    except (fl.FeatureError, money.SaveError, KeyError, ValueError, IndexError, TypeError):
        return None


def _barber_of(inv, look):
    """2.1.9 BARBER HAIR (module text): {kind: the barber's item} that the look gets, or None (a look written the old way, the own
    look, parts of a look, a look built from ids, the JOH Hostess)."""
    return LH.of(inv, look) if (inv, look) in _SG else None


def _beard_row(t):
    """2.1.9: Jason's one barber beard row of the inventory text t, {'item', 'guid'} as colour_rows reads a colour row, or None
    (none, several, rows under it, or laid out another way)."""
    try:
        got = CR._read(t, 'jason', ('beard',))[2].get('beard')
    except CR._BAD:
        return None
    return {'item': '%08x' % (int(got[1]) & fl.M32), 'guid': got[2]} if got else None


def _hair_rows(t, inv):
    """2.1.9 BARBER HAIR: the barber's rows a look with the barber's hair changes in this save beside the hairstyle's ('colour',
    and for Jason 'beard' and 'beardColour'): those the character has one row of (_barber_on); [] without an inventory to read."""
    if not t:
        return []
    try:
        have = set(CR.rows(t, WHO[inv]))
    except (fl.FeatureError, money.SaveError, KeyError, ValueError, IndexError, TypeError):
        return []
    if inv == 1 and _beard_row(t):
        have.add('beard')
    return [k for k in ('colour', 'beard', 'beardColour') if k in have]


def _old_hair(inv, look):
    """2.1.9 BARBER HAIR: the look's own hair kits that only an older version wrote (its hairstyles, and on Jason its own beard kits
    where the barber gives one), never a look written now, less what the Barber writes itself."""
    bh = _barber_of(inv, look)
    if not bh:
        return frozenset()
    p, who = _preset(inv, look), WHO[inv]
    old = {k for k, _ in p['hair'] if CL.is_style_kit(who, k)} | ({k for k, _ in p['face'] if LH.is_beard(who, k)} if bh.get('beard') else set())
    return frozenset(old - LH.kits(inv, look))


def _written_old(inv, look, s):
    """The look (on, or parts of it) was written the old way: one of its _old_hair kits is in a look record with a face or worn."""
    old = _old_hair(inv, look)
    return bool(old) and any(x in old for k in set(s['faces']) | {PA.MAIN} for x, _ in s['kits'].get(k, []))


def _parts_of(inv, s):
    """2.1.9: the one look with the barber's hair whose pieces a save with parts of a look ('mixed') holds most of (more than half
    of the face and body kits that tell it, more than of any other), or None."""
    who = WHO[inv]
    have = {x for k in set(s['faces']) | {PA.MAIN} for x, _ in s['kits'].get(k, [])}
    best = []
    for (n, i) in _SG:
        if n != inv or not LH.of(inv, i):
            continue
        tell = {k for g in ('face', 'body') for k, _ in _preset(inv, i)[g] if (k in _MARKS[inv] or k not in CD.OWN[who]) and k not in CL.SLIDER_KITS}
        if tell and len(tell & have) * 2 > len(tell):
            best.append((len(tell & have) / len(tell), i))
    best.sort(reverse=True)
    return best[0][1] if best and (len(best) == 1 or best[0][0] > best[1][0]) else None


def _gave(inv, s, t_inv):
    """2.1.9 BARBER HAIR: {kind: item} of the barber's rows that a look put in, as far as the save proves it, else {}: the look on, the
    one the game took off (_fell), or the one whose parts are left ('mixed', _parts_of). Only a look written the new way put any (an
    older version took the hairstyle row out and left the beard row as it was): none of its own hair in the records (_written_old),
    and its hairstyle in that row (for the look on also: in the base record). A row with the same item is the player's own otherwise:
    bought, kept with the copy, and given back as it is. t_inv: the inventory's text of the same save."""
    look = s['fell'] or s['now']
    if look == 'mixed':
        look = _parts_of(inv, s)
    bh = _barber_of(inv, look) if look not in (None, 'own') else None
    if not bh or _written_old(inv, look, s):
        return {}
    style = (_style(t_inv, WHO[inv]) or {}).get('item') if t_inv else None
    if style == bh['style'] or s['now'] == look and bh['style'] in {x for x, _ in s['kits'][PA.BASE]}:
        return bh
    return {}


def _rest_of_it(b, t, inv, tattoos=False):
    """The copy's 'more' (module text, WHAT ELSE IN THE SAVE): 'row', 'shades' (colour_rows.rows), and for Jason 'fields' and
    'director', each where the save has it in a form that can be put back. A colour that the look that is on (or the one that fell
    off) gave a row is not the player's, and is not kept. tattoos (2.1.8, JOH HOSTESS): Lucia's tattoo rows too, where she has any
    and that card is not on (hostess.tattoo_copy). 2.1.9 (BARBER HAIR): for Jason 'beardRow' too; a hairstyle or beard row that the
    look on gave (_gave: only one written the new way gave any) is not kept either."""
    who, more = WHO[inv], {}
    if tattoos and inv == HO.INV and _state(t, inv)['now'] != HOSTESS:
        tc = HO.tattoo_copy(_text_of(b, INV) or b'')
        if tc:
            more['tattoos'] = tc
    s = _state(t, inv)
    gave = _gave(inv, s, _text_of(b, INV))
    row = _row(b, who)
    if row and row['item'] != gave.get('style'):
        more['row'] = row
    beard = _beard_row(_text_of(b, INV) or b'') if inv == 1 else None
    if beard and beard['item'] != gave.get('beard'):
        more['beardRow'] = beard
    theirs = _their_rows(inv, s, _text_of(b, INV))
    shades = {k: v for k, v in CR.rows(_text_of(b, INV) or b'', who).items() if v['item'] != theirs.get(k)}
    if shades and CR.ok(shades, who):
        more['shades'] = shades
    if 'colour' in shades:                                   # 2.1.8: the whole row, so that "Back" puts it back (CR.cut)
        c, _ = CR.row_copy(_text_of(b, INV) or b'', who)
        if c and c['item'] == shades['colour']['item'] and c['guid'] == shades['colour']['guid'] and CR.copy_ok(c, who):
            more['colourRow'] = c
    marks = WM.kept(_text_of(b, INV) or b'', who)         # 2026-12-16: the wardrobe's worn marks, for an exact way back
    if marks and s['now'] in ('own', 'mixed'):
        more['marks'] = marks
    try:
        whole = CL.recipe_copy(t, who, b, []) or {}          # None for Lucia: no recipe of hers
    except (fl.FeatureError, KeyError, ValueError, IndexError, TypeError):
        whole = {}
    return dict(more, **{k: whole[k] for k in ('fields', 'director') if whole.get(k)})


def rest(b, inv, had=None, tattoos=False):
    """The same of a save that has another look on: what a look written by an older version, or by another program, left as it
    was; for Jason also 'records' {record: its kits, the save's own text}, the ones that Niko Bellic's recipe replaces whole:
    tattoos and the like are in them (_before_him). had: what was kept of this save before; what the save has now comes over
    it, but while Niko is on, or a part of him, those parts of the save are his. tattoos: as for own()."""
    had = had or {}
    try:
        t = _section(b)
        s = _state(t, inv)
    except money.SaveError:
        return had
    if _niko(inv, s['now']):
        return had
    got = {}
    if inv == 1:
        got['records'] = {'%08x' % k: CL._text(s['kits'][k]).decode() for k in s['recs'] if k in _HIS_RECS or k in s['faces']}
        if _part_of_him(inv, s):
            return dict(got, **had)
    new = _rest_of_it(b, t, inv, tattoos)
    if 'shades' in had:                                      # kind by kind; what is kept already wins while a part of a look is on
        a, z = (new.get('shades', {}), had['shades']) if s['now'] == 'mixed' else (had['shades'], new.get('shades', {}))
        new['shades'] = {**a, **z}
    return dict(had, **new, **got)


def _part_of_him(inv, s):
    """Niko Bellic's look is on, or a part of it (only his head gone, say)."""
    return _niko(inv, s['now']) or inv == 1 and s['now'] == 'mixed' and any(x in _HIS_ONLY for k in _HIS_RECS for x, _ in s['kits'][k])


_HIS_RECS = {int(k, 16) for k in CL.NK.RECORDS} - {PA.MAIN}  # the look records his recipe writes whole
_HIS = {x for v in CL.NK.RECORDS.values() for x in v}
_HIS_ONLY = {x for x in CL.NK.RECORDS[CL.NK.COPY] if x in _LOOK_KITS[1]} - {
    x for n, i in _SG if n == 1 and not _preset(n, i).get('whole') for g in CL.GROUPS for x, _ in _preset(n, i)[g]}


def rest_ok(more, inv):
    """A kept rest() is whole: it comes from a file, and what it holds goes into a save."""
    if not isinstance(more, dict) or not more:
        return False
    recs = more.get('records', {})
    try:
        if 'records' in more and (inv != 1 or not recs or any(not HEX.fullmatch(k) or int(k, 16) == PA.MAIN
                                                              or CL._text(_kits({PA.K_KITS: json.loads(v)})) != v.encode() for k, v in recs.items())):
            return False
    except (TypeError, ValueError, AttributeError, PlayAsError):
        return False
    return _more_ok({k: v for k, v in more.items() if k != 'records'}, WHO[inv])


def with_rest(c, b, inv):
    """A copy kept before 2026-12-14 has no 'more'. While a look of an older version is on, the save still has all of it (those
    looks changed nothing but PlayerAppearance): the copy with it; else None. The same for the barber's colour rows ('shades'),
    which no copy had before 2026-12-16 and no look changed: only where they say the colours of the copy itself. 2.1.9 (BARBER
    HAIR): and Jason's beard row ('beardRow'), which no copy had before and no look changed before: while the look on did not give
    it its beard."""
    got = _with_rest(c, b, inv)
    return _with_beard_row(got or c, b, inv) or got


def _with_beard_row(c, b, inv):
    """The copy c with Jason's beard row of the save b (with_rest), or None: not Jason, the copy has one, the look on gave the row
    its beard (_gave: a look an older version wrote gave none), Niko Bellic is on (or a part of him), or the save has no one row of it."""
    if inv != 1 or 'beardRow' in c.get('more', {}):
        return None
    try:
        s = _state(_section(b), inv)
    except money.SaveError:
        return None
    row = _beard_row(_text_of(b, INV) or b'')
    if not row or row['item'] == _gave(inv, s, _text_of(b, INV)).get('beard') or not _beard_row_ok(row) or _part_of_him(inv, s):
        return None                                          # (while Niko Bellic is on, or a part of him, nothing is taken: as rest())
    c = dict({k: v for k, v in c.items() if k != 'sum'}, more=dict(c.get('more', {}), beardRow=row))
    return dict(c, sum=_sum(c))


def _with_rest(c, b, inv):
    old = c.get('more', {})
    if 'more' in c and 'shades' in old:
        row = _old_colour_row(c, b, inv)                     # 2.1.8: a copy of 2.1.3 to 2.1.7 has the colours, not the whole row
        if not row:
            return None
        c = dict({k: v for k, v in c.items() if k != 'sum'}, more=dict(old, colourRow=row))
        return dict(c, sum=_sum(c))
    new = {k: v for k, v in rest(b, inv).items() if k != 'records'}
    if 'shades' in new:
        mine = _own_colours(inv, {int(k, 16): _kits({PA.K_KITS: json.loads(v)}) for k, v in c['records'].items()})
        new['shades'] = {k: v for k, v in new['shades'].items() if mine.get(k) == v['item']}
        if not new['shades']:
            del new['shades']
    more = dict(new, **old) if 'more' not in c else dict(old, **{k: v for k, v in new.items() if k == 'shades'})
    if 'colourRow' in more and more['colourRow']['item'] != more.get('shades', {}).get('colour', {}).get('item'):
        del more['colourRow']                                # (only the row of the colour the copy has)
    if 'colourRow' not in more:
        row = _old_colour_row(dict(c, more=more), b, inv)
        if row:
            more['colourRow'] = row
    if more == old:
        return None
    c = dict({k: v for k, v in c.items() if k != 'sum'}, more=more)
    return dict(c, sum=_sum(c))


def _old_colour_row(c, b, inv):
    """2.1.8 (module text, WHAT ELSE IN THE SAVE): the colour row for the kept copy c of an older version, which has the colour and
    number of the row only ('shades'), or not even those (a copy of before 2026-12-16): the save's own row with the kept two numbers
    (2.1.3 to 2.1.7 changed only these two of it); without them, and while a look of 2.1.3 to 2.1.7 is on that gave the row its
    colour, the row with the colour that the copy's look records say (as their own way back put it, _own_colours) and the number
    it has now. None when it cannot be told."""
    more = c.get('more', {})
    if 'colourRow' in more:
        return None
    t = _text_of(b, INV)
    now, _ = CR.row_copy(t or b'', WHO[inv])
    if not now:
        return None
    kept = more.get('shades', {}).get('colour')
    if kept:
        row = now if (now['item'], now['guid']) == (kept['item'], kept['guid']) else CR.with_item(t, WHO[inv], now, kept['item'], kept['guid'])
    else:
        try:
            s = _state(_section(b), inv)
        except money.SaveError:
            return None
        if s['now'] in ('own', 'mixed') or _old_shade(_their_rows(inv, s, t).get('colour'), _preset(inv, s['now'])) != now['item']:
            return None
        mine = _own_colours(inv, {int(k, 16): _kits({PA.K_KITS: json.loads(v)}) for k, v in c['records'].items()}).get('colour')
        row = CR.with_item(t, WHO[inv], now, mine, now['guid']) if mine else None
    return row if row and CR.copy_ok(row, WHO[inv]) else None


def _old_shade(colour, p):
    """2.1.8: the colour a look of 2.1.3 to 2.1.7 gave the barber's row ('wasRows', its kit still in the records), or None when the
    look brings that very kit itself now (a working save's look keeps its colour kit, Vicki's Light Blonde 18661102): then a row
    with it may be the player's own, and nothing tells it from a row that look wrote."""
    return None if not colour or colour in {k for g in CL.GROUPS for k, _ in p.get(g) or ()} else colour


def _beard_row_ok(x):
    """2.1.9: a kept 'beardRow' as it comes from a file: {'item' (a beard the barber has, or any of the game's beard items), 'guid'}."""
    try:
        return isinstance(x, dict) and set(x) == {'item', 'guid'} and isinstance(x['item'], str) and HEX.fullmatch(x['item']) is not None \
            and (x['item'] in BB.BY_ID['jason']['beard'] or x['item'] in BARBER_BEARDS) and isinstance(x['guid'], str) \
            and re.fullmatch(r'-?\d{1,20}', x['guid']) is not None and -1 << 63 <= int(x['guid']) < 1 << 63
    except (TypeError, KeyError, AttributeError):
        return False


def _more_ok(more, who):
    if not isinstance(more, dict) or set(more) - {'row', 'fields', 'director', 'shades', 'marks', 'colourRow', 'tattoos', 'beardRow'} \
            or 'row' in more and not CL._row_copy_ok(who, more['row']) \
            or 'shades' in more and not CR.ok(more['shades'], who) or 'marks' in more and not WM.kept_ok(more['marks']) \
            or 'colourRow' in more and not CR.copy_ok(more['colourRow'], who) \
            or 'tattoos' in more and (who != HO.WHO or not HO.tattoo_copy_ok(more['tattoos'])) \
            or 'beardRow' in more and (who != 'jason' or not _beard_row_ok(more['beardRow'])):
        return False
    rest = {k: v for k, v in more.items() if k not in ('row', 'shades', 'marks', 'colourRow', 'tattoos', 'beardRow')}
    try:
        return not rest or bool(CL._whole_copy(who, rest))
    except fl.FeatureError:
        return False


def copy_ok(c, inv):
    """The copy is whole and holds only what own() writes: it comes from a file, and what it holds goes into a save."""
    try:
        who = WHO[inv]
        if set(c) - {'more'} != {'who', 'game', 'active', 'last', 'records', 'cache', 'times', 'sum'} or c['who'] != who or c['sum'] != _sum(c) \
                or not _more_ok(c.get('more', {}), who):
            return False
        if not re.fullmatch(r'[0-9a-f]{16}', c['game']):
            return False
        if not all(HEX.fullmatch(k) for k in (c['active'], c['last'], *c['records'])) or {'%08x' % k for k in FIVE} - set(c['records']):
            return False
        recs = {k: _kits({PA.K_KITS: json.loads(v)}) for k, v in c['records'].items()}
        if any(CL._text(recs[k]) != v.encode() for k, v in c['records'].items()):
            return False
        have = {x for kits in recs.values() for x, _ in kits}
        if _faces(inv, have) != (set(), True, False) or have & _MARKS[inv] or not any(_role(who, x) == 'head' for x, _ in recs['%08x' % PA.BASE]):
            return False
        cache, times = json.loads(c['cache']), json.loads(c['times'])    # one whole value each, or this raises
        return isinstance(cache, list) and len(cache) >= CL.CACHE_N and isinstance(times, list)
    except (KeyError, TypeError, ValueError, AttributeError, PlayAsError):
        return False


# ---- writing: every step takes the section's text and gives the new text ----

def _file(b, t):
    """The save b with the section text t (or {section: its text} for more than one)."""
    ents, secs, gaps, head, tail = money._load(b)
    new = False
    for sec, x in (t.items() if isinstance(t, dict) else ((SEC, t),)):
        i = money._sec(ents, sec)
        if secs[i] != x:
            secs[i], new = x, True
    return money._rebuild(head, [list(e) for e in ents], secs, gaps, tail) if new else b


def _write(t, li, todo):
    """t with each (path in the entry, new text) written; parsed it is the old section with exactly these values."""
    exp = json.loads(t)
    try:
        for path, token in todo:
            t = je.put(t, PA._PATH + [li] + path, token)
            node = exp[PA.CODE]['$0x%08x' % SEC][PA.K_ENTS][li]
            for step in path[:-1]:
                node = node[step]
            node[path[-1]] = json.loads(token)
    except (je.PathError, ValueError):
        raise PlayAsError('layout')
    if json.loads(t) != exp:
        raise PlayAsError('verify_failed')
    return t


def _set(s, key, kits):
    return [PA.K_RECS, s['recs'][key], PA.K_KITS], CL._text(kits)


def _charlooks(b, t, inv, preset, parts=None):
    """Save Garage's writer on the section t: it checks what it wrote itself. Only its section text is taken, so the file
    keeps the size the game gives it (money._rebuild)."""
    try:
        out, _ = CL.apply(_file(b, t), {'experimental': True, WHO[inv]: dict({'preset': preset}, **({'parts': parts} if parts else {}))})
    except fl.FeatureError as e:
        raise PlayAsError({'looks_layout': 'layout', 'no_look': 'layout', 'verify_failed': 'verify_failed'}.get(str(e), 'unknown'))
    return _section(out)


def _mine(c, inv, rec=PA.BASE):
    """{group: its kits} of the copy's record rec (her base look where that one has no face): the own face, hair and body. With
    the id 'own' CL.reskin puts all of it back; for another character's look it leaves the own skin marks that are there."""
    base = _kits({PA.K_KITS: json.loads(c['records'].get('%08x' % rec, '[]'))})
    if not any(CL.is_head(WHO[inv], x) for x, _ in base):
        base = _kits({PA.K_KITS: json.loads(c['records']['%08x' % PA.BASE])})
    return dict({g: [x for x in base if CL.group_of(WHO[inv], x[0]) == g] for g in CL.GROUPS}, id='own')


def _as_own(inv, kits, mine):
    """The kits of a record with a face, with the face, hair and body of `mine` in place of the ones there. What else Mandy's
    block brought goes out, and the Hand piece it took comes back (_MANDY_LEFT, _HAND)."""
    who = WHO[inv]
    if any(x in _MANDY_ONLY for x, _ in kits):
        kits = [x for x in kits if x[0] not in _MANDY_LEFT]
    kits = CL.reskin(who, kits, mine, CL.GROUPS)
    if who == 'lucia' and _HAND not in {x for x, _ in kits}:
        at = next((n for n, (x, _) in enumerate(kits) if CL.group_of(who, x) == 'body'), len(kits))
        kits.insert(at, (_HAND, CL.BASE))
    return kits


def _restore(t, inv, s, c):
    """This save's own copy back into the entry (module text, THE WAY BACK)."""
    back = {int(k, 16): v for k, v in c['records'].items() if int(k, 16) in s['recs']}
    todo = [([PA.K_RECS, s['recs'][k], PA.K_KITS], v.encode()) for k, v in back.items()]
    todo += [_set(s, k, _as_own(inv, s['kits'][k], _mine(c, inv))) for k in s['faces'] if k not in back]
    full = {k for k in s['recs'] if (back[k] != '[]' if k in back else s['kits'][k])}
    for field, at in ((PA.K_ACTIVE, int(c['active'], 16)), (PA.K_PREF, int(c['last'], 16))):
        todo.append(([field], b'{"$data":"0x%08x"}' % (at if at in full else PA.MAIN)))
    todo.append(([PA.K_HEAD], c['cache'].encode()))
    if je.get(t, PA._PATH + [s['li'], PA.K_TIMERS]) in {x['timers'] for x in PA.looks()}:
        todo.append(([PA.K_TIMERS], c['times'].encode()))
    return _write(t, s['li'], todo + _values(t, inv, s['now'], c.get('more', {})))


def _from_copy(inv, c, k, kits, worn):
    """The look record k after Niko Bellic's look, from the copy c of another slot: its own kits there (its base look where it has
    no face there), less the clothes of that slot, and what is in the record now and not his (clothes, a new tattoo). worn: a
    pointer names the record."""
    def of(rec):
        return _kits({PA.K_KITS: json.loads(c['records'].get('%08x' % rec, '[]'))})
    own_ = of(k)
    if not own_ and '%08x' % k in CL.NK.RECORDS and not worn:
        return []                                            # the game keeps it empty there
    if not any(CL.is_head(WHO[inv], x) for x, _ in own_):
        own_ = of(PA.BASE)
    own_ = [x for x in own_ if items.ITEMS.get(int(x[0], 16), {}).get('k') != 'clothing']
    his = {x for x, _ in own_} | set(CL.NK.RECORDS[CL.NK.COPY])
    return own_ + [x for x in kits if x[0] not in his and CL.group_of(WHO[inv], x[0]) is None]


def _values(t, inv, was, more):
    """Niko Bellic's three values back to the kept ones, where the save still has his: the writes for _write."""
    out = []
    for k, (_, tok) in CL.field_spans(t, WHO[inv]).items() if _niko(inv, was) else ():
        v = more.get('fields', {}).get(k)
        if v is not None and tok == CL.RECIPE_FIELDS[k].encode() and tok != v.encode():
            out.append(([k] if k == CL.NK.ARMOUR[0] else [CL.K_RPG, k], v.encode()))
    return out


def _before_him(t, inv, s, recs):
    """Niko Bellic is on, and the look records of this very save from before him were kept (rest): they go back as they were,
    with the look they had, and what was put on since (a tattoo). What comes off then is that look, not his. Clothes put
    into a record since stay, in the place of the kept ones of that kind (a top for a top, a cap for a cap): never two of one."""
    def kind(x):
        x = items.ITEMS.get(int(x[0], 16), {})
        return x.get('cat', '') if x.get('k') == 'clothing' else None
    todo = []
    for k in sorted(_HIS_RECS | set(s['faces'])):
        kits = _kits({PA.K_KITS: json.loads(recs.get('%08x' % k, '[]'))})
        worn = k in (PA._hash(s['ent'][PA.K_ACTIVE]), PA._hash(s['ent'][PA.K_PREF]))
        if k in s['recs'] and k != PA.MAIN and (kits or '%08x' % k in recs and not worn):
            since = [x for x in s['kits'][k] if x[0] not in _HIS and CL.group_of(WHO[inv], x[0]) is None]
            new = {kind(x) for x in since} - {None}
            rest_ = [x for x in kits if kind(x) not in new or x in since]
            have = {x for x, _ in rest_}
            todo.append(_set(s, k, kits and rest_ + [x for x in since if x[0] not in have]))
    return _write(t, s['li'], todo)


def _start(b, t, inv, c=None, more=None):
    """No copy of this save: the face, hair and body the game starts with (Save Garage's 'own' look), or the ones of c, the copy
    of another save of the same game. Her clothes stay. A piece of a look in a record without a face goes out. Niko Bellic's
    recipe took the place of whole records: there the kept ones of this save (_before_him), else c, give the own tattoos and
    the like too. more: the kept rest (_kept)."""
    was = _state(t, inv)
    niko, recs = _part_of_him(inv, was), (more or {}).get('records')
    if niko and recs:
        t = _before_him(t, inv, was, recs)
    ref = _state(t, inv)['kits'] if not c else {}           # 1.2.7: the records before the start look (after Niko, the kept ones)
    t = _charlooks(b, t, inv, 'own')                         # it also puts the outfit worn and the cache right after a look
    s, mine = _state(t, inv), _mine(c, inv) if c else CL.PRESETS[(WHO[inv], 'own')]
    whole = c and niko and not recs
    value = fitness(b, inv) if not c else None               # 1.2.7: the start look has no build kit (_with_build)
    todo = []
    for k in dict.fromkeys(FIVE + tuple(s['faces'])):
        kits = s['kits'][k]
        if not any(CL.is_head(WHO[inv], x) for x, _ in kits):
            new = [x for x in kits if x[0] not in _LOOK_KITS[inv]]
        elif whole and k != PA.MAIN:
            new = _from_copy(inv, c, k, kits, k in (PA._hash(s['ent'][PA.K_ACTIVE]), PA._hash(s['ent'][PA.K_PREF])))
        else:
            new = _as_own(inv, kits, mine)
            if not c:
                new = _with_build(inv, ref.get(k, kits), new, value)
        if new != kits:
            todo.append(_set(s, k, new))
    return _write(t, s['li'], todo + _values(t, inv, was['now'], more or {}))


def _wear(t, s):
    """Before a look that needs both pointers on 9d26590d and leaves the clothes: her own outfit, a record of her own that the
    Preferred pointer names, goes into it, so she keeps it. Nothing to do when 9d26590d is her own outfit already or is what
    she has on (the Active pointer names what is on now; where the two differ that is an outfit for a while, a mission's),
    or when the pointer names an empty record or one with a face (a whole look, no outfit)."""
    at = PA._hash(s['ent'][PA.K_PREF])
    if PA.MAIN in (at, PA._hash(s['ent'][PA.K_ACTIVE])) or not s['kits'].get(at) or at in s['faces']:
        return t
    return _write(t, s['li'], [_set(s, PA.MAIN, s['kits'][at])])


def _dress(t, inv, s, outfit):
    """The clothes of a look that no working save shows: into the outfit she wears, every kit at BASE as in the four working
    saves; a piece of the look itself that is in there (one game save has the face in it) stays, her clothes go out."""
    out = [k for k, _ in outfit]
    kits = [(k, st) for k, st in s['kits'][PA.MAIN] if CL.group_of(WHO[inv], k) and k not in out] + [(k, CL.BASE) for k in out]
    slot = b'{"$data":"0x%08x"}' % PA.MAIN
    return _write(t, s['li'], [_set(s, PA.MAIN, kits), ([PA.K_ACTIVE], slot), ([PA.K_PREF], slot)])


def _put_on(b, t, inv, look, clothes):
    """The look on the section t, whose character has the own look or this one."""
    p = _preset(inv, look)
    # 2.1.8: Mandy with her clothes goes through Save Garage's writer too (his confirmed look of the community's Mandy save, with
    # the part 'outfit'), not play_as.py's block: that block also put the first render-cache entries of another player's save into
    # hers (7e57da41, bc3515b9: the groups of her own hats and glasses there), and its face did not show on the owner's PS5 (module
    # text, WHY THE FACE DID NOT CHANGE). play_as.py still reads a save it wrote.
    if p.get('whole'):
        s = _state(t, inv)                                   # his recipe names four records; a fifth with Jason's face (filled in a
        also = [k for k in s['faces'] if '%08x' % k not in CL.NK.RECORDS]      # mission) gets the list of the look records too
        t, look_, todo = _charlooks(b, t, inv, p['id']), CL.NK.RECORDS[CL.NK.COPY], []
        for k in [PA.BASE, PA.LOOK2] + also:                 # he is on already: what was put on him since (a tattoo) stays
            more = [x for x in s['kits'][k] if x[0] not in look_ and CL.group_of(WHO[inv], x[0]) is None
                    and (_has(s['kits'][k], look_) or items.ITEMS.get(int(x[0], 16), {}).get('k') == 'tattoo')] if s['now'] == look else []
            if k in also or more:
                todo.append(_set(s, k, [(x, CL.NK.STATE) for x in look_] + more))
        return _write(t, s['li'], todo) if todo else t
    if _known(p):
        if not clothes or not p.get('cw'):
            t = _wear(t, _state(t, inv))
        t = _look_on(b, t, inv, look, list(CL.GROUPS) + (['outfit'] if clothes else []))
        return t if p.get('cw') else _tidy(t, inv, p)        # (a working save's look stays as that save holds it)
    if clothes:                                              # first: charlooks then also writes the cache entry of a piece that
        t = _dress(t, inv, _state(t, inv), _worn_too(inv, look))     # one of the four working saves holds too (Andrea's 335d8185)
    elif p.get('worn'):
        t = _wear(t, _state(t, inv))                         # the look's drawn pieces go into 9d26590d, and that one is worn then
    return _tidy(_look_on(b, t, inv, look, list(CL.GROUPS)), inv, p)


def _look_on(b, t, inv, look, parts):
    """Save Garage's writer for the look of the table with these parts (_charlooks). 2.1.9 BARBER HAIR (module text): a look with
    the barber's hair goes on without its own hair (the part 'hair' left out), and on Jason with the barber's beard in the place of its
    own where the barber gives one: his plan and extras for that look (_write_look), with the parts he would write for it."""
    p, bh = _preset(inv, look), _barber_of(inv, look)
    if bh:
        parts = [g for g in parts if g != 'hair']
        q = LH.with_barber_beard(p, bh['beard']) if bh.get('beard') else p
        if q is not p:
            CL._brings(WHO[inv], p)                          # (cached by the look's id: the look's own, as his writer has it)
            new_looks._brings_kinds(WHO[inv], p)
            return _write_look(t, inv, q, [g for g in CL.PARTS if g in parts and q.get(g) and (g != 'outfit' or q.get('cw') or q.get('pieces'))])
    return _charlooks(b, t, inv, p['id'], parts)


def _tidy(t, inv, p):
    """What his writer leaves to us (module text, MORE CHARACTERS): the beard after the body's shape, and no hair in the outfit worn
    for a character without any."""
    s, who = _state(t, inv), WHO[inv]
    new = {k: _beard_last(who, s['kits'][k]) for k in s['faces']}
    if p.get('hidden'):
        worn = new.get(PA.MAIN, s['kits'][PA.MAIN])
        new[PA.MAIN] = [x for x in worn if not CL.is_style_kit(who, x[0]) or tuple(x) == new_looks.HIDDEN[who]]
    todo = [_set(s, k, v) for k, v in new.items() if v != s['kits'][k]]
    return _write(t, s['li'], todo) if todo else t


def _write_look(t, inv, p, parts=CL.GROUPS):
    """2.1.3 BUILD FROM IDS: Save Garage's writer for a look that is not in his table, on the section t: what his apply() does with a
    look of his table (charlooks.plan and charlooks.extras, his, unchanged: the records with a face, the outfit worn, the render
    cache, the two pointers), and his read-back (the section parses to the old one with exactly the planned kit lists, worn record,
    cache and pointers; the same plan again changes nothing). The barber's hairstyle row is _side's, as for every look (_charlooks
    never takes his apply's own row either). test_npc_build.py compares it with his apply() for the looks of his table."""
    who, ch = WHO[inv], ('preset', (p, list(parts)), None, None, None)
    try:
        found = CL.plan(t, who, ch)
        more, info = CL.extras(t, who, ch)
    except fl.FeatureError as e:
        raise PlayAsError({'looks_layout': 'layout', 'no_look': 'layout', 'verify_failed': 'verify_failed'}.get(str(e), 'unknown'))
    if not found and not more:
        return t
    t2 = t
    for x, y, new in sorted([(x, y, CL._text(new)) for _sl, (x, y), _old, new in found] + more, key=lambda c: -c[0]):
        t2 = t2[:x] + new + t2[y:]
    try:
        exp, got = json.loads(t), json.loads(t2)
        want = {sl: new for sl, _, _, new in found}
        if 'worn' in info:
            want[CL.WORN] = info['worn']
        e = next(x for x in exp[fl.CODE][fl.key(CL.LOOKS)][CL.K_OUTFITS] if x.get('$key') == '0x%08x' % CL.P.OUTFIT_KEY[who])
        for r in e[CL.K_SAVED]:
            if isinstance(r, dict) and r.get('$key') and int(r['$key'], 16) in want:
                r[CL.K_KITS] = [{CL.K_KIT: {'$data': '0x' + k}, CL.K_STATE: {'$data': '0x' + st}} for k, st in want[int(r['$key'], 16)]]
        if 'cache' in info:
            e[CL.K_CACHE] = [json.loads(x) for x in info['cache']]
        for k, v in info.get('ptr', {}).items():
            e[k] = {'$data': '0x' + v}
        if exp != got or CL.plan(t2, who, ch) or CL.extras(t2, who, ch)[0]:
            raise PlayAsError('verify_failed')
    except (ValueError, KeyError, StopIteration, TypeError, fl.FeatureError):
        raise PlayAsError('verify_failed')
    return t2


def _npc_on(b, t, inv, p, clothes):
    """A look built from ids on the section t, the way _put_on writes a look of the cards whose clothes nobody has seen work: its
    clothes (when asked) into the outfit she wears, else her own outfit kept there; the look; the beard after the sliders."""
    if clothes:
        t = _dress(t, inv, _state(t, inv), p['outfit'])
    elif p.get('worn'):
        t = _wear(t, _state(t, inv))
    return _tidy(_write_look(t, inv, p), inv, p)


def _npc_one(b, t, w, s, line, off):
    """_one for a look built from ids: on already as asked (the same write changes nothing), or the look that is on comes off first
    (the kept copy, else the start look), then this one goes on."""
    inv, p = w['inv'], w['p']
    clothes = w['clothes'] = bool(w['clothes']) and bool(p['outfit'])
    if _npc_on(b, t, inv, p, clothes) == t:
        return t, None
    new = off() if s['now'] != 'own' else t
    out = _npc_on(b, new, inv, p, clothes)
    return out, dict(line, name=p['name'], npc=p['id'], clothes=clothes,
                     pieces=sum(len(p[g]) for g in CL.GROUPS) + (len(p['outfit']) if clothes else 0))


def _npc_holds(s, w):
    """The section's state s holds the look built from ids as asked (_check's "reads as asked" for it): every record with a face
    holds each of its pieces with its state and no head but its own; with its clothes, the outfit worn holds them and is worn."""
    p, who = w['p'], WHO[w['inv']]
    mine = {(k, st) for g in CL.GROUPS for k, st in p[g]}
    head = next(k for k, _ in p['face'] if _role(who, k) == 'head')
    for k in s['faces']:
        kits = set(map(tuple, s['kits'][k]))
        if not mine <= kits or {x for x, _ in kits if _role(who, x) == 'head'} != {head}:
            return False
    if w['clothes']:
        worn = {x for x, _ in s['kits'].get(PA.MAIN, [])}
        if not {x for x, _ in p['outfit']} <= worn or PA._hash(s['ent'][PA.K_ACTIVE]) != PA.MAIN:
            return False
    return bool(s['faces'])


def _beard_last(who, kits):
    """Jason's beard and its colour after the last kit of the body sliders in a look record. A player saw a beard vanish in the game
    when sliders came after it, and it stayed with them before it (Save Garage's issue 202); his looks bring face, hair and body in
    that order, so a look with a beard and a shape of its own had it the wrong way round. Nothing else moves."""
    end = max((n for n, (k, _) in enumerate(kits, 1) if CL.SHAPE_LAYER.get(k) in CL.SLIDER_LAYERS), default=0)
    late = [x for x in kits[:end] if who == 'jason' and (x[0] in new_looks.BEARDS or CL._bkind(who, x[0]) in ('beard', 'beardColour', 'shade'))]
    return [x for x in kits[:end] if x not in late] + late + kits[end:] if late else kits


def _put_row(t, who, row):
    """The inventory text with the kept hairstyle row back, or t: where another hairstyle is there now it stays."""
    try:
        return BB.put_style(t, who, row)                     # the very same place: nothing was bought since
    except fl.FeatureError:
        pass
    try:
        invs = guns._inventories(t)[1]
        inv, home = invs[guns.NTH[who]], BB._state(invs, who).wardrobe
        size = lambda v: len(v if isinstance(v, list) else v['$data'])                   # noqa: E731
        n, n_items = size(next(iter(inv[guns.LISTS[0]].values()))), size(inv[money.K_ITEMS])
        pos, toks = min(row['pos'], n), list(row['row'])
        # the row names the wardrobe by its place in the list of parents, and the game moves that one between two saves
        toks[list(inv[guns.LISTS[0]]).index(money.K_PARENT)] = str(money._inventory(t, guns.NTH[who])['parents'].index(home))
        return BB.put_style(t, who, dict(row, row=toks, n=n + 1, items=n_items + 1, pos=pos, at=min(row['at'], n_items), entry='%d' % (pos << 4 | 1)))
    except (fl.FeatureError, KeyError, ValueError, IndexError, TypeError, StopIteration):
        return t


def _kept(w):
    """What was kept of the other parts (rest): the copy's, and over another slot's copy what was kept of this very save."""
    more = (w['own'] or {}).get('more', {})
    return dict(w['rest'], **more) if w['here'] else dict(more, **w['rest'])


def _rows_of(inv, look, clothes=False, p=None):
    """{kind: item} of the barber's colour rows that a look brings (new_looks 'rows'); Mandy with her clothes is the block that the
    owner tested and brings none. p: a look built from ids (npc_ids.custom 'rows': a barber colour it holds)."""
    if look == NPC:
        return dict((p or {}).get('rows') or {})
    if _barber_of(inv, look):                                # 2.1.9 BARBER HAIR: the barber's colours it gets (Mandy's too)
        return LH.rows(inv, look)
    return {} if (inv, look) not in _SG or look == 'mandy' and clothes else _preset(inv, look).get('rows', {})


def _their_rows(inv, s, t_inv=None):
    """{kind: item} that the look on (or the one the game took off, _fell) gave the barber's rows. A look's colour counts only where
    its records hold that colour's kit: a look an older version wrote changed no row, so a row with the same colour is the player's.
    2.1.9 BARBER HAIR: the barber's colours of a look count only where it was written the new way (_gave, with t_inv, the inventory's
    text); a look written by 2.1.8 brought what it brought then (_old_rows)."""
    new = bool(_gave(inv, s, t_inv)) if t_inv else False
    if s['fell']:
        return LH.rows(inv, s['fell']) if new else _old_rows(inv, s['fell'])
    if s['now'] in ('own', 'mixed'):
        return {}
    base = {x for x, _ in s['kits'][PA.BASE]}
    old = _preset(inv, s['now']).get('wasRows', {}) if (inv, s['now']) in _SG else {}     # 2.1.8: what 2.1.3 to 2.1.7 gave the rows
    now = LH.rows(inv, s['now']) if new else _old_rows(inv, s['now'], s['clothes'])
    return {k: v for k, v in dict(old, **now).items() if v in base}


def _old_rows(inv, look, clothes=False):
    """The barber's colour rows a look brought before 2.1.9 (new_looks 'rows'; Mandy with her clothes brings none): _rows_of as 2.1.8
    had it, for a look an older version wrote."""
    return {} if (inv, look) not in _SG or look == 'mandy' and clothes else _preset(inv, look).get('rows', {})


def _own_colours(inv, kits):
    """{kind: item} that the barber's rows say beside these records of an own look, {record: its kits}: what the base look's colour
    kits say (colour_rows.beside), else the game's start colours. Read on 2026-12-16 in the saves of this PC with the own look on: so
    in all of Jason's (619 with the hair row, 635 with the beard row) and in 587 of Lucia's 600. In 10 of hers the row has the colour
    of her fourth look record (a714bf1a), in 3 another one than her story colour in the base record; a copy kept since 2026-12-16
    has the rows themselves ('shades'), so only an older one gives those the base record's colour back."""
    return dict(CR.START[WHO[inv]], **CR.beside(WHO[inv], kits.get(PA.BASE, [])))


def _shades(txt, w, was, fell, kept, their=None):
    """What the barber's colour rows have to say after the edit, for colour_rows.put (module text, WHAT ELSE IN THE SAVE): the look's
    colours; with the own look those of this save's copy; and where a look's colour is still there that no look brings any more,
    the own one again: from what was kept, else as the own look's records say. Any other colour is the player's and stays."""
    inv, look = w['inv'], w['look']
    want, mine = _rows_of(inv, look, w['clothes'], w.get('p')), kept.get('shades', {})
    theirs = {} if (fell or was) == look else their or {}    # the colours of the look that was on (_their_rows), not when it stays
    own_, out = None, {}
    for kind, now in CR.rows(txt[INV], WHO[inv]).items():
        if kind in want:
            out[kind] = {'item': want[kind], 'guid': None}
        elif look == 'own' and kind in mine and (w['here'] and w['own'] or 'shades' in w['rest']):     # this save's own rows
            out[kind] = mine[kind]
        elif now['item'] == theirs.get(kind):
            if own_ is None:
                recs = _state(txt[SEC], inv)['kits'] if look == 'own' else {
                    int(k, 16): _kits({PA.K_KITS: json.loads(v)}) for k, v in (w['own'] or {'records': {}})['records'].items()}
                own_ = _own_colours(inv, recs)
            item = own_[kind]
            out[kind] = mine[kind] if kind in mine and (look != 'own' or mine[kind]['item'] == item) else {'item': item, 'guid': None}
    return out


def _barber_on(b, txt, w, bh):
    """2.1.9 BARBER HAIR (module text): the barber's hair of the look into txt ({section: text}, PlayerAppearance with the look on, its
    own hair left out): Save Garage's Barber as the Hair editor writes it (hostess.py's item_over wrapper), the hairstyle always, a
    colour, beard or beard colour only where the character has one row of it (the barber changes that row in place, and "Back" gives
    it its kept item and number again; a row it would add could not go back so). Several hairstyle rows (an edited save) go out
    first, as a look took them out before. Then Jason's beard after the body sliders (_tidy). PlayerAppearance and the inventory change;
    each write of the Barber is checked by the Barber itself."""
    inv, who = w['inv'], WHO[w['inv']]
    t = txt[INV]
    have = CR.rows(t, who)
    pick = {'style': bh['style']}
    pick.update({k: bh[k] for k in ('colour', 'beardColour') if bh.get(k) and k in have})
    if bh.get('beard') and _beard_row(t):
        pick['beard'] = bh['beard']
    BB_, _ = HO._mods()
    try:
        if BB.style_row(t, who)[1] == 'several':
            t = BB_.cut_style(t, who)[0]
        cur = _file(b, {k: v for k, v in {**txt, INV: t}.items() if v is not None})
        # the beard colour in a write of its own: into a look record without a beard and without a beard colour, his Barber puts both
        # at one place in one write, and its own check then refuses it (the colour's kits go in before the beard's)
        for part in ({k: v for k, v in pick.items() if k != 'beardColour'}, {k: v for k, v in pick.items() if k == 'beardColour'}):
            if part:
                cur, _ = barber_shop.apply(BB_, cur, {who: part})
    except fl.FeatureError as e:
        raise PlayAsError('verify_failed' if str(e) == 'verify_failed' else 'layout')
    txt[SEC], txt[INV] = _section(cur), _text_of(cur, INV)
    if pick.get('beard') or pick.get('beardColour'):
        txt[SEC] = _tidy(txt[SEC], inv, {})
    return pick


def _barber_back(txt, w, gone, kept):
    """2.1.9 BARBER HAIR, the way back of a look with the barber's hair (gone: {kind: item} it gave) to the own look: its hairstyle row
    goes, where it is still the look's (the kept one comes back after this, as for every look: _put_row; without a row kept of this
    save it gets the hairstyle the records have now where the barber sells that one, else none); Jason's beard row gets the
    kept item and number back ('beardRow'; the copy of another slot: its item with a new number), else the game's start one. The colour
    rows get theirs back in _shades. -> the kinds that could not go back ('style', 'beard'): the log says so (_side, _step)."""
    inv, who = w['inv'], WHO[w['inv']]
    mine = w['here'] and w['own']                            # this save's own copy: its rows are this save's own
    t, bad, failed = txt[INV], (fl.FeatureError, KeyError, ValueError, IndexError, TypeError), set()
    row = _style(t, who)
    krow = kept.get('row') if mine or 'row' in w['rest'] else None
    if row and row['item'] == gone.get('style') and not (krow and (krow['item'], krow['guid']) == (row['item'], row['guid'])):
        own = [x for x, _ in _state(txt[SEC], inv)['kits'][PA.BASE] if CL.is_style_kit(who, x)]
        try:                                                 # no row kept of this save: the hairstyle its records have now (the start
            if not mine and not krow and own and (BB.BY_ID[who]['style'].get(own[0]) or {}).get('row'):    # look's, another slot's), in
                t = CR.put(t, who, {'style': {'item': own[0], 'guid': None}})       # place, where the barber sells it (Jason's Induction
            else:                                                                    # Cut); else none, as a story hairstyle has none
                t = BB.cut_style(t, who)[0]
        except bad:
            failed.add('style')
    now = _beard_row(t) if gone.get('beard') else None
    if now and now['item'] == gone['beard']:
        want = kept.get('beardRow') if mine or 'beardRow' in w['rest'] else None
        if not want and kept.get('beardRow'):                # the copy of another slot: its beard, with a number of this save's
            want = {'item': kept['beardRow']['item'], 'guid': None}
        try:
            t = CR.put(t, who, {'beard': want or {'item': START_BEARD, 'guid': None}})
        except bad:
            failed.add('beard')
    txt[INV] = t
    return failed


def _off_first(w, was, s, t_inv=None):
    """2.1.9 BARBER HAIR (module text): whether the look that is on comes off the whole way (its rows too) before this choice goes on:
    a look with the barber's hair from another look, to another look, or onto itself written the old way (its own hair kit in a look
    record with a face or in the outfit worn: by 2.1.8; then 'hair': _edit takes only its hair off where it has no copy of this save,
    _hair_back); and, as before, the JOH Hostess from another look. A look built from ids after a look with the barber's hair: only
    where the hairstyle row is still that look's (t_inv, the inventory's text; a look built from ids with the same head reads as that
    card, and its own way takes the rows out)."""
    inv, look = w['inv'], w['look']
    if look == NPC and was not in ('own', HOSTESS):
        gone = _barber_of(inv, was)
        return bool(gone) and bool(t_inv) and (_style(t_inv, WHO[inv]) or {}).get('item') == gone['style']
    if look in ('own', None) or was == 'own':
        return False
    if look == HOSTESS:
        return was != HOSTESS
    if was == look:
        return 'hair' if _written_old(inv, look, s) else False
    return bool(_barber_of(inv, look) if look != NPC else None) or bool(_barber_of(inv, was))


def _hair_back(t, inv, look, c):
    """2.1.9 BARBER HAIR: a look written the old way (its own hair kit in the look records: _off_first 'hair') that is picked again
    without this save's own copy: only its hair comes off first. Every look record with a face gets the own hair in the place of the
    look's (Save Garage's reskin of the group 'hair'): the copy of another slot's (its base look), else the hair the game starts with
    (his 'own' look); the outfit worn loses the look's drawn hair. Then the look goes on as over the own look (its face and body take
    the place of the rest; on Jason its own beard is a piece of the face), and the Barber finds a hairstyle to change. The copy of
    this save brings the whole own look back first instead (_edit)."""
    who, s = WHO[inv], _state(t, inv)
    mine = _mine(c, inv) if c else CL.PRESETS[(who, 'own')]
    hair = {x for x, _ in _preset(inv, look)['hair']} - set(CD.OWN[who]) - LH.kits(inv, look)
    todo = []
    for k in dict.fromkeys(tuple(s['faces']) + (PA.MAIN,)):
        kits = s['kits'].get(k)
        if kits is None:
            continue
        if k != PA.MAIN and any(CL.is_head(who, x) for x, _ in kits):
            new = CL.reskin(who, kits, mine, ('hair',))
        else:
            new = [x for x in kits if x[0] not in hair]
        if new != kits:
            todo.append(_set(s, k, new))
    return _write(t, s['li'], todo) if todo else t


def _side(b, txt, w, was, fell=None, their=None, gone=None):
    """The other sections (module text, WHAT ELSE IN THE SAVE) after the look of one character went into txt[SEC]: into txt.
    was: what the save had on before; fell: the look that the game had taken off then (_fell); gone (2.1.9 BARBER HAIR): the
    barber's rows that the look coming off put in, read on the save before the edit (_gave). -> whether a kept hairstyle row could
    not go back: False, True, or 'other' (1.2.7: another bought hairstyle row holds its place and stays); w['_beardLost'] when
    Jason's beard row could not."""
    inv, look, who = w['inv'], w['look'], WHO[w['inv']]
    if look is None:                                         # the body sliders alone: PlayerAppearance only
        return False
    kept, lost = _kept(w), False
    if look == HOSTESS:                                      # 2.1.8 JOH HOSTESS: the hair, the body, the tattoos (hostess.py); nothing of
        pick = dict(HO.SHAPE, **(w['shape'] if isinstance(w.get('shape'), dict) else {}))     # the rest below is hers
        ink = kept.get('tattoos') if w['here'] and w['own'] or 'tattoos' in w['rest'] else None
        keep = HO.bought_since(was, ink, _file(b, {k: v for k, v in txt.items() if v is not None}))    # (tattoos bought while it was on stay)
        new, info = HO.rest_on(_ME, b, txt, pick, keep)
        txt.update(new)
        if w.get('shape') is not None:
            info.update(body=sum(1 for v in pick.values() if v), sliders=len(pick), reset=w['shape'] == 'reset')
        w['_info'] = info
        return False
    if was == HOSTESS:                                       # 2.1.8: it comes off: its rows go and the kept ones come back, the tattoos too
        w['_info'] = HO.rows_back(_ME, b, txt, w, kept)

    def text(sec):
        if txt.get(sec) is None:
            txt[sec] = _text_of(b, sec)
        return txt[sec]

    failed = set()
    if gone and look == 'own' and text(INV):                 # 2.1.9 BARBER HAIR: the rows of the look that comes off, where it put them
        failed = _barber_back(txt, w, gone, kept)
    bh = _barber_of(inv, look) if look not in ('own', NPC) else None
    if bh and text(INV):                                     # 2.1.9 BARBER HAIR: the look's own barber hair, rows and kits
        pick = _barber_on(b, txt, w, bh)
        if (pick.get('beard') or pick.get('beardColour')) and w.get('shape') is None:    # Jason: his look once more over the beard
            txt[SEC] = _put_on(b, txt[SEC], inv, look, w['clothes'])    # colour the Barber put in, so that its kits sit where the same
        #                                                      look again leaves them (not with sliders in the same edit: his writer
        #                                                      would put the look's own body back over them)
    elif look != 'own':
        p = w.get('p') or _preset(inv, look)                 # (2.1.3: a look built from ids is not in the table)
        # every look of Jason's with hair: his bald ones wear Jason's own shaved hair, and the bought hairstyle came back over it
        # (players; Save Garage 1.61.0 leaves the row for those and for the story face). A character without any hair wears one that
        # is not drawn ('hidden'): the barber's row of that very hairstyle goes out too, or it would be drawn
        if (CL.cuts_style(who, p, list(CL.GROUPS)) or inv == 1 and p['hair']) and text(INV):
            try:                                             # only the one row that "Back" can put back (no save here has two)
                if BB.style_row(txt[INV], who)[0]:
                    txt[INV] = BB.cut_style(txt[INV], who, frozenset() if p.get('hidden') else CL.look_styles(who, p))[0]
            except (fl.FeatureError, KeyError, ValueError, IndexError, TypeError):
                pass                                         # an inventory laid out another way keeps its row
            # 2.1.8: and the hair colour's row (module text, WHAT ELSE IN THE SAVE), where "Back" can put that very row back
            row = kept.get('colourRow') if w['here'] or 'colourRow' in w['rest'] else None
            now, _ = CR.row_copy(txt[INV], who)
            theirs_ = _old_shade((their or {}).get('colour'), p)
            if row and now and (now['item'], now['guid']) in ((row['item'], row['guid']), (theirs_, now['guid'])):
                try:
                    txt[INV] = CR.cut(txt[INV], who)[0]
                except (fl.FeatureError, KeyError, ValueError, IndexError, TypeError):
                    pass
    elif (was != 'own' or fell) and (kept.get('row') or kept.get('colourRow')) and text(INV):
        # 2.1.8: the colour row first, the row a look took out last (CR.put_back counts its places without the hairstyle's row
        # when that one is out too and goes back next)
        if kept.get('colourRow') and (w['here'] or 'colourRow' in w['rest']) and CR.row_copy(txt[INV], who)[1] == 'none':
            style_out = kept.get('row') and BB.style_row(txt[INV], who)[1] == 'none' and kept['row'].get('n') == kept['colourRow'].get('n')
            try:                                             # (both rows of one copy: else the colour row's was taken without the other)
                txt[INV] = CR.put_back(txt[INV], who, kept['colourRow'], [kept['row']] if style_out else [])
            except (fl.FeatureError, KeyError, ValueError, IndexError, TypeError):
                pass                                         # (a list changed meanwhile: the game adds a row when one is bought)
    if look == 'own' and (was != 'own' or fell) and kept.get('row') and text(INV):
        s = _state(txt[SEC], inv)                            # this save's own row: as it was, also beside other hair (3 of 635 real
        if w['here'] or 'row' in w['rest'] or CL.wears_row(who, {k: s['kits'][k] for k in s['faces']}, kept['row']['item']):     # saves are so)
            new = _put_row(txt[INV], who, kept['row'])
            if new == txt[INV] and fell and w['here']:       # the hairstyle there now is the one the game filled in, nobody's choice
                new = CR.put(new, who, {'style': {'item': kept['row']['item'], 'guid': kept['row']['guid']}})
            # 1.2.7: also said when the row stayed out because a hairstyle bought while the look was on holds its place: the
            # records get the own hair, but the bought style may show over it in the game (Save Garage's hairfix). That row is
            # the user's purchase, so it is not taken out here; the page says so ('lost').
            now_row = _style(new, who)
            if new == txt[INV] and (not now_row or now_row.get('item') != kept['row'].get('item')):
                lost = 'other' if now_row else True
            txt[INV] = new
    if 'style' in failed:                                    # 2.1.9: the look's own hairstyle row could not go out: that is said,
        lost = True                                          # never that a bought one stays
    if 'beard' in failed:
        w['_beardLost'] = True
    if text(INV):
        shades = _shades(txt, w, was, fell, kept, their)
        if shades:
            txt[INV] = CR.put(txt[INV], who, shades)
    nk = CL.recipe_of(_preset(inv, look)) if look not in ('own', NPC) else None
    old = CL.recipe_of(_preset(inv, was)) if was not in ('own', 'mixed', look) else None
    if (nk or old and kept.get('director')) and text(DIRECTOR):
        owner = PA.PEDS[inv]
        try:
            if nk:
                rows = [r.encode() for r in nk.DIRECTOR_ROWS]
                new = CL.director_put(txt[DIRECTOR], owner, rows)
            else:
                d = CL._whole_copy(who, {'director': kept['director']})['director']
                rows, new = [r for _, r in d['rows']], CL.director_back(txt[DIRECTOR], owner, d, old)[0]
        except fl.FeatureError:
            new = txt[DIRECTOR]                              # laid out another way: the rows stay, the look is written
        if new != txt[DIRECTOR] and not CL.director_check(txt[DIRECTOR], new, owner, rows):
            raise PlayAsError('verify_failed')
        txt[DIRECTOR] = new
    for sec in [k for k, v in txt.items() if v is None]:
        del txt[sec]
    return lost


def _one(b, t, w):
    """(new section text, log line or None) for one character's choice. A look's line is there also when the section is as it
    was: the other sections may differ (_edit)."""
    inv, look, copy = w['inv'], w['look'], w['own']
    mine = copy if w['here'] else None                       # this save's own copy: only that one brings everything back
    s = _state(t, inv)
    line = {'what': 'characters', 'who': WHO[inv], 'look': look, 'was': s['now'], 'trial': True}
    if look == HOSTESS:                                      # 2.1.8 JOH HOSTESS: another look comes off first; the face here, the hair,
        w['clothes'] = False                                 # the body (with the sliders asked for) and the tattoos in _side
        new = t if s['now'] in ('own', HOSTESS) else ((lambda: _restore(t, inv, s, mine)) if mine else (lambda: _start(b, t, inv, copy, _kept(w))))()
        return HO.face(_ME, b, new), dict(line, name=HO.NAME, clothes=False)
    if w.get('shape') is not None:                           # 1.2.6 BODY SLIDERS: the look first (or none), then the sliders on it
        shape, w['shape'] = w['shape'], None
        if look is not None and look == s['now'] and look != 'own' and s['clothes'] == _dressed(inv, look, w['clothes']) \
                and not _again(_file(b, t), inv, s):
            look = None                                      # that very look is on as it should be: only the sliders (the look's writer
        try:                                                 # would put the record's kits in another order around other sliders)
            new, got = _one(b, t, w) if look is not None else (t, None)
        finally:
            w['shape'] = shape
        now = _state(new, inv)
        if now['now'] == 'mixed' and w['shape'] == 'reset':
            raise PlayAsError('unknown')                     # parts of a look: no body of its own to go back to
        pick = _pick(inv, now['now'], w['shape'])
        out = _shape(new, inv, pick)
        if got is None and out == t:
            return t, None
        base = got or dict(line, look=None, name=NAME[inv], clothes=now['clothes'])
        return out, dict(base, body=sum(1 for v in pick.values() if v), sliders=len(pick), reset=w['shape'] == 'reset')
    off = ((lambda: _restore(t, inv, s, mine)) if mine else (lambda: _start(b, t, inv, copy, _kept(w))))
    if look == NPC:                                          # 2.1.3 BUILD FROM IDS (module text)
        return _npc_one(b, t, w, s, line, off)
    if look == 'own':
        if s['now'] == 'own' and (not mine or mark(mine) == mark(_look(s))):
            return t, None                                   # it is on already
        new = off()
        return new, dict(line, name=NAME[inv], clothes=bool(mine), back='copy' if mine else 'part' if copy else 'start') if new != t else None
    clothes = w['clothes'] = _dressed(inv, look, w['clothes'])
    if s['now'] == look and s['clothes'] and not clothes and not mine:
        clothes = w['clothes'] = True                        # her own clothes are not known here (a wardrobe in the game has them):
    new = t                                                  # the look's stay on, and a look of an older version is still repaired
    if s['now'] != 'own' and not (s['now'] == look and clothes >= s['clothes']):
        new = off()                                          # another look (or this one's clothes) comes off first
    out = _put_on(b, new, inv, look, clothes)
    if s['now'] == look and new == t != out and copy:        # written by an older version, which took the own skin marks out: they
        new = _write(t, s['li'], [_set(s, k, _as_own(inv, s['kits'][k], _mine(copy, inv, k))) for k in s['faces']])     # come back first
        out = _put_on(b, new, inv, look, clothes)
    return out, dict(line, name=_NAMES[(inv, look)], clothes=clothes)


_NAMES = {x[:2]: x[3] for x in _TABLE}


def _edit(b, todo):
    """({section: its text}, the log lines, {character: the look before}) with every choice of todo (_wants) written."""
    txt, log, before = {SEC: _section(b)}, [], {}
    for w in todo:
        w, had, s = dict(w), dict(txt), _state(txt[SEC], w['inv'])
        was = before[w['inv']] = s['now']
        before[('gave', w['inv'])] = _gave(w['inv'], s, txt.get(INV) or _text_of(b, INV))     # (2.1.9: _check_side, the barber's rows
        #                                                      the look on put in)
        off = _off_first(w, was, s, txt.get(INV) or _text_of(b, INV))
        if off == 'hair' and not (w['here'] and w['own']):  # 2.1.9 BARBER HAIR: the same look, written the old way, without this save's
            txt[SEC] = _hair_back(txt[SEC], w['inv'], w['look'], w['own'])        # copy: only its hair off first (_hair_back)
        elif off:                                            # 2.1.8 JOH HOSTESS, 2.1.9 BARBER HAIR: another look comes off the whole way
            _step(b, txt, dict(w, look='own', shape=None, clothes=True), s)      # first (its rows too), so that the Barber finds the own
            #                                                  rows in place
        line = _step(b, txt, w, _state(txt[SEC], w['inv']))
        if line and any((had[k] if k in had else _text_of(b, k)) != v for k, v in txt.items()):
            log.append(dict(line, was=was))
    return txt, log, before


def _step(b, txt, w, s):
    """One choice w into txt ({section: its text}), from the state s of its character: the log line, or None."""
    t_inv = txt.get(INV) or _text_of(b, INV)                # (the inventory before this step: what the look coming off put in)
    txt[SEC], line = _one(b, txt[SEC], w)
    lost = _side(b, txt, w, s['now'], s['fell'], _their_rows(w['inv'], s, t_inv),
                 _gave(w['inv'], s, t_inv) if w['look'] == 'own' and t_inv else None) if line else False
    if line and w.get('_info'):                              # 2.1.8 JOH HOSTESS: what its hair, body and tattoos did (hostess.py)
        line.update(w['_info'])
    if lost:
        line['lost'] = 'hairstyle'
        if lost == 'other':
            line['stays'] = 'hairstyle'                      # 1.2.7: a hairstyle bought while the look was on is still there
    if line and w.pop('_beardLost', None):
        line['lostBeard'] = True                             # 2.1.9: Jason's kept beard row could not go back (app.py says so)
    if line:                                                 # 2026-12-16: the worn marks follow the clothes (worn_marks.py), also
        t_inv = txt.get(INV) or _text_of(b, INV)             # with Mandy's tested block, whose PlayerAppearance keeps its bytes
        new = WM.follow(t_inv, WHO[w['inv']], _worn(s), _worn(_state(txt[SEC], w['inv']))) if t_inv else t_inv
        k = _kept(w).get('marks') if w['look'] == 'own' and (w['here'] and w['own'] or 'marks' in w['rest']) else None
        if k and new:                                        # this save's own marks, kept with its copy: exactly those back
            new = WM.put(new, WHO[w['inv']], k)
        if new != t_inv:
            txt[INV] = new
    return line


def _worn(s):
    """[kit] of the outfit the character has on (the record the Active pointer names)."""
    return [k for k, _ in s['kits'].get(PA._hash(s['ent'][PA.K_ACTIVE]), [])]


def _wants(b, wants):
    """The choices, checked: [{'inv', 'look', 'clothes', 'own' (a whole copy of this very game, or None), 'here'}], one per
    character; 'rest': what was kept of the other parts of this very save (rest), {} without."""
    out = []
    for w in wants:
        if not isinstance(w, dict) or w.get('inv') not in (0, 1) or type(w['inv']) is not int \
                or any(type(w.get(k, True)) is not bool for k in ('clothes', 'here')) or w.get('rest') and not rest_ok(w['rest'], w['inv']):
            raise PlayAsError('unknown')
        look, shape, p = w.get('look'), w.get('shape'), None
        if look == NPC:                                      # 2.1.3 BUILD FROM IDS: a look of the pieces sent, checked again there
            from . import npc_ids
            try:
                p = npc_ids.custom(WHO[w['inv']], w.get('npc'))
            except npc_ids.NpcError:
                raise PlayAsError('unknown')
            if shape is not None:                            # (the sliders go with a look of the cards, or alone)
                raise PlayAsError('unknown')
        elif w.get('npc') is not None:
            raise PlayAsError('unknown')
        if shape is not None:                                # 1.2.6 BODY SLIDERS: his own check of a pick (_sliders), or 'reset'
            try:
                shape = shape if shape == 'reset' else CL._sliders(WHO[w['inv']], shape)
            except fl.FeatureError:
                raise PlayAsError('unknown')
            if not isinstance(shape, (dict, str)) or isinstance(shape, dict) and not all(type(k) is str and type(v) is str for k, v in shape.items()):
                raise PlayAsError('unknown')
        if look is None and shape is None or look is not None and not isinstance(look, str) \
                or isinstance(look, str) and look not in ('own', NPC) and (w['inv'], look) not in _SG or any(x['inv'] == w['inv'] for x in out):
            raise PlayAsError('unknown')
        g, copy = game(b, w['inv']), w.get('own')
        if not g:
            raise PlayAsError('layout')
        if not copy_ok(copy, w['inv']) or copy['game'] != g:
            copy = None
        if p and p.get('anyway') and not (copy and w.get('here', True) or own(b, w['inv']) is not None):
            raise PlayAsError('unknown')                     # 2.1.4 Use anyway (npc_ids USE ANYWAY): never-seen pieces only where "back"
            # gives the save back byte for byte: this save's own copy is kept, or the own look is on now (app.py keeps it first)
        out.append({'inv': w['inv'], 'look': look, 'clothes': w.get('clothes', True), 'own': copy, 'here': w.get('here', True),
                    'rest': w.get('rest') or {}, 'shape': shape, **({'p': p} if p else {})})
    return out


_MAY = (PA.K_RECS, PA.K_ACTIVE, PA.K_PREF, PA.K_HEAD, PA.K_TIMERS)       # the parts of an entry a look may change
_NIKO = (CL.NK.ARMOUR[0], CL.K_RPG)                          # ... and the two with Niko Bellic's three values


def _rest(x, y, may=()):
    """Two JSON texts, objects or lists: the same names or places in the same order, and every value outside `may` the same
    bytes, with the same bytes around them."""
    mx, my = je.members(x), je.members(y)
    return [k for k, _ in mx] == [k for k, _ in my] and all(p == q for (k, p), (_, q) in zip(mx, my) if k not in may) \
        and len(x) - sum(len(v) for _, v in mx) == len(y) - sum(len(v) for _, v in my)


def _niko(inv, *looks_):
    return any(x not in ('own', 'mixed', None, NPC) and CL.recipe_of(_preset(inv, x)) for x in looks_)


def _main_rows(invs, inv, tattoos=False, beard=False):
    """(a character's main inventory list as rows, without the hairstyles and without the item and the number of the colour rows;
    how many hairstyle rows it has; {kind: the items of the colour rows}). tattoos (2.1.8, JOH HOSTESS): without the tattoo rows too.
    beard (2.1.9, BARBER HAIR): without the item and the number of Jason's beard row too."""
    main, st = invs[guns.NTH[WHO[inv]]][guns.LISTS[0]], BB._state(invs, WHO[inv])
    cols = {k: v if isinstance(v, list) else v['$data'] for k, v in main.items()}
    style = {r['pos'] for r in BB._rows(st, CL.STYLE_SLOT)}
    shade = {kind: BB._rows(st, BB.SLOT[kind]) for kind in CR.KINDS[WHO[inv]]}
    free = {r['pos'] for rows in shade.values() for r in rows} | ({r['pos'] for r in BB._rows(st, BB.SLOT['beard'])} if beard else set())
    hair = {r['pos'] for r in shade['colour']}              # 2.1.8: the hair colour's row may go out with a look, as the hairstyle's
    ink = {r['pos'] for r in BB._rows(st, HO.TATTOO_SLOT)} if tattoos else set()
    return [[None if n in free and k in (items.I, items.G) else c[n] for k, c in cols.items()] for n in range(len(cols[items.I])) if n not in style | hair | ink], \
        (len(style), len(hair)), {kind: ['%08x' % (r['item'] & fl.M32) for r in rows] for kind, rows in shade.items()}


def _inks(invs, inv):
    """2.1.8: the GUIDs of the character's tattoo rows (JOH HOSTESS)."""
    return {r['guid'] for r in BB._rows(BB._state(invs, WHO[inv]), HO.TATTOO_SLOT)}


def _check_side(old, new, sec, wants, before):
    """The other sections: only a hairstyle row gone (or back, with the own look), only the barber's colour rows with the colour the look
    brings (or another one, with no such look), only the director rows of Niko Bellic's look. What the code that wrote them checks
    itself (every column, every number of the list) is not done again here."""
    if sec == DIRECTOR:
        return any(w['look'] is not None and _niko(w['inv'], w['look'], before[w['inv']]) for w in wants)
    if sec != INV:
        return False
    a, z = guns._inventories(old)[1], guns._inventories(new)[1]
    mine = {guns.NTH[WHO[w['inv']]] for w in wants}
    if len(a) != len(z) or any(x != y for n, (x, y) in enumerate(zip(a, z)) if n not in mine):
        return False
    for w in wants:
        inv = w['inv']
        ho = w['look'] is not None and HOSTESS in (w['look'], before[inv])   # 2.1.8 JOH HOSTESS: its two barber rows, its tattoos
        bh = w['look'] is not None and bool((_barber_of(inv, w['look']) if w['look'] not in ('own', NPC) else None)    # 2.1.9 BARBER HAIR:
                                            or before.get(('gave', inv)))        # the rows of the look that goes on, or that comes off
        #                                                      where it put them in (_gave)
        (r0, n0, c0), (r1, n1, c1) = _main_rows(a, inv, ho, bh), _main_rows(z, inv, ho, bh)
        if r0 != r1 or not all(y <= 1 if ho or bh else y == x if w['look'] is None else y <= x if w['look'] != 'own' else y == x or (x, y) == (0, 1)
                               for x, y in zip(n0, n1)):
            return False                                     # (the hairstyle's rows, then the hair colour's: 2.1.8)
        if ho and not (_inks(z, w['inv']) <= _inks(a, w['inv']) if w['look'] == HOSTESS else _inks(a, w['inv']) <= _inks(z, w['inv'])):
            return False                                     # tattoo rows only go with it, and only come back without it
        wa, wz = WM.rows(old, WHO[w['inv']]), WM.rows(new, WHO[w['inv']])
        if (wa is None) != (wz is None) or wa and [x[:2] for x in wa[1]] != [x[:2] for x in wz[1]] or w['look'] is None and wa != wz:
            return False                                     # the wardrobe: only worn marks, and only with a look
        want = _rows_of(w['inv'], w['look'], w['clothes'], w.get('p'))
        if w['look'] is None and c0 != c1 or any(len(x) == 1 and k in want and x != [want[k]] for k, x in c1.items()):
            return False
    return True


def _check(b, out, wants, before):
    """The module text's checks on the finished save."""
    e1, s1, *_ = money._load(b)
    e2, s2, *_ = money._load(out)
    i = money._sec(e1, SEC)
    if [e[0] for e in e1] != [e[0] for e in e2] or any(
            x != y and not _check_side(x, y, e1[k][0], wants, before) for k, (x, y) in enumerate(zip(s1, s2)) if k != i):
        raise PlayAsError('verify_failed')
    old, new = s1[i], s2[i]
    (a0, a1), (z0, z1) = je.find(old, PA._PATH), je.find(new, PA._PATH)
    ents, now = dict(je.members(old[a0:a1])), dict(je.members(new[z0:z1]))
    mine = {}
    for w in wants:
        was, s = _state(old, w['inv']), _state(new, w['inv'])
        if w['look'] is None:                                # 1.2.6 the body sliders alone: the look and its clothes as they were,
            pick = _pick(w['inv'], s['now'], w['shape'])     # and only the records with a face, each checked on its own
            if (s['now'], s['clothes'], s['faces'], was['li'], was['recs']) != (was['now'], was['clothes'], was['faces'], s['li'], s['recs']) \
                    or not all(_shape_ok(WHO[w['inv']], was['kits'][k], s['kits'][k], pick) for k in s['faces']):
                raise PlayAsError('verify_failed')
            free = {was['recs'][k] for k in was['faces']}
            for n, (r, q) in enumerate(zip(was['ent'][PA.K_RECS], s['ent'][PA.K_RECS])):
                if {k: v for k, v in r.items() if k != PA.K_KITS or n not in free} != {k: v for k, v in q.items() if k != PA.K_KITS or n not in free}:
                    raise PlayAsError('verify_failed')
            mine[was['li']] = (PA.K_RECS,)                   # not the outfit worn's pointers, the cache or the times
            continue
        if w['look'] == NPC:                                 # 2.1.3: no card to read it as: it must hold what was asked (_npc_holds)
            if not _npc_holds(s, w) or (was['li'], was['recs']) != (s['li'], s['recs']):
                raise PlayAsError('verify_failed')
        else:
            dressed = w['look'] != 'own' and _dressed(w['inv'], w['look'], w['clothes'])
            if s['now'] != w['look'] or dressed and not s['clothes'] or (was['li'], was['recs']) != (s['li'], s['recs']):
                raise PlayAsError('verify_failed')           # it must read as asked
        if w.get('shape') is not None:                       # 1.2.6: the sliders asked for, in every record with a face
            pick = _pick(w['inv'], s['now'], w['shape'])
            if any(_shape_of(s['kits'][k]).get(x, '') != v for k in s['faces'] for x, v in pick.items()) \
                    or any(CL.SHAPE_LAYER.get(x) in CL.SLIDER_LAYERS for k in s['faces'] for x, _ in s['kits'][k][_groom_at(WHO[w['inv']], s['kits'][k]):]):
                raise PlayAsError('verify_failed')
        # the look records are in the game's compact text in both (_state), so equal values are equal bytes there
        free = {was['recs'][k] for k in {*FIVE, *was['faces'], *s['faces']}}
        for n, (r, q) in enumerate(zip(was['ent'][PA.K_RECS], s['ent'][PA.K_RECS])):
            if {k: v for k, v in r.items() if k != PA.K_KITS or n not in free} != {k: v for k, v in q.items() if k != PA.K_KITS or n not in free}:
                raise PlayAsError('verify_failed')
        mine[was['li']] = _MAY
        if _niko(w['inv'], w['look'], before[w['inv']]):
            mine[was['li']] += _NIKO
            rpg0, rpg1 = (dict(je.members(x[was['li']])).get(CL.K_RPG) for x in (ents, now))
            if rpg0 != rpg1 and not _rest(rpg0, rpg1, CL.NK.FIELDS):
                raise PlayAsError('verify_failed')
    if old[:a0] != new[:z0] or old[a1:] != new[z1:] or not _rest(old[a0:a1], new[z0:z1], mine) \
            or not all(_rest(ents[li], now[li], may) for li, may in mine.items()):
        raise PlayAsError('verify_failed')                   # the rest of the section keeps its bytes, the other character too


def apply(b, wants):
    """b, [{'inv' (0 Lucia, 1 Jason), 'look' (a look's id, or 'own': the own look back, or NPC with 'npc': {'face', 'hair', 'body',
    'outfit': [[id, state]], 'name'}: 2.1.3, a look built from ids, module text BUILD FROM IDS), 'clothes' (with the look's clothes;
    default True), 'own' (the kept copy, own(), or None), 'here' (it is this save slot's own copy; default True. False: of
    another slot, then only its face, hair and body are used), 'rest' (what own_looks.py kept of the other parts of this very
    save, where it has no own copy: rest()), 'shape' (1.2.6, module text BODY SLIDERS: {layer: kit or ''} or 'reset', with the
    look or with 'look': None for the sliders alone)}] -> (new bytes, log). One choice per character. A choice that
    is in the save already changes nothing and has no log line; with no line at all the save comes back as it is. A copy that
    is not whole, or of another game, counts as none.
    A log line: {'what': 'characters', 'who', 'look', 'name', 'was', 'clothes', 'trial', and for the own look 'back':
    'copy' | 'part' | 'start' (module text, THE WAY BACK), and 'lost': 'hairstyle' when the kept row could not go back (1.2.7: with
    'stays': 'hairstyle' when that is because a hairstyle bought while the look was on holds its place); with
    sliders 'body' (how many layers get a kit), 'sliders' (how many were asked for), 'reset'; 'look' None: the sliders alone}."""
    todo = _wants(b, wants)
    txt, log, before = _edit(b, todo)
    if not log:
        return b, []
    out = _file(b, txt)
    done = {x['who']: x['clothes'] for x in log}             # a repair can leave the look's clothes on (_one): then they must be
    _check(b, out, [dict(w, clothes=done[WHO[w['inv']]]) for w in todo if WHO[w['inv']] in done], before)
    if _edit(out, todo)[1]:                                  # settled: the same choices again change nothing
        raise PlayAsError('verify_failed')
    return out, log
