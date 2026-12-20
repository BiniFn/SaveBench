# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Data only: no imports, no file access. Written by tools/gen_new_looks.py: do not change it by hand.
# Contains material from VIce Studio by Loomirr, GPL-3.0 (https://github.com/Loomirr/VIceStudio), an unofficial modified
# version of Save Garage: assets/native-story-npcs.json (which pieces a character has, what each piece is, and the drawing
# records, made by VIce from the game's files). The looks that are put right here are the ones of Save Garage 1.64.0 by NotHGM
# (https://github.com/NotHGM/save-garage). Both GPL-3.0; see NOTICE.md and NOTICE-SaveGarage. Which characters, the names on the
# cards and the search words are Astra XO's own. The pieces of Bella (the last row of NEW) are Mic Scripts' reading of the game's
# files (GTA VI Explorer, https://six.mics.dev), used with their permission (MIC_SOURCE).
"""The data of engine/new_looks.py (Characters, Trial). A list of pieces is a text: 'kit' or 'kit.state', one space between.
NEW: the new looks, (who, id, name, search words, kind, the game's model, a body of its own, face, hair, body, clothes), each
piece by its own name (2.1.8: no barber colour in the place of the character's own); the last ones are Mic Scripts' (MIC_SOURCE),
the others VIce Studio's.
FIXED: {'who/id' of a look of Save Garage's: (pieces that go out, pieces that come in)}; which of the three groups a piece is in
comes from its role. What 2.1.3 to 2.1.7 wrote and 2.1.8 no longer writes, kept so that such a look still comes off: SHADE
{'who/id': the barber's hair colour that took the place of the character's own}, OWN_SHADES (the characters' own hair colour kits
it took the place of), ROW (the colour the barber's row got, for looks of working saves), BEARD_SHADE {the barber's beard colour
added to Jason's looks with a beard}. BEARDS: beards that no barber sells. STORY: looks that get the kind 'cast' and a body.
MONSTER: the looks with that kind. ROLES: what the new pieces are. DRAW_Z: drawing records, each the exact text of VIce's file,
joined by a newline, zlib-compressed and base64; DRAW_SHA: sha256 of each, by kit, in the order of the text. OLD_HEADS: {second
head that a look had before: that look}. COLOURS (2.1.8): {colour kind: the colour kits of every look and of the players' own
looks of that kind, by the game's own names of them and Mic Scripts' categories}."""
SOURCE = 'VIce Studio by Loomirr, GPL-3.0, assets/native-story-npcs.json (2026-12-16)'
SOURCE_SHA = 'fdaa33cd9910d430053f18ca31133fbf9eb3dcc8797bdec171ad60b8a9411e11'
MIC_SOURCE = 'Mic Scripts, GTA VI Explorer (https://six.mics.dev), their Discord #six-questions (2026-12-18): bella'
NEW = (
    ('jason', 'alien', 'Alien', 'UFO ET extraterrestrial extraterrestre alienígena Außerirdischer инопланетянин 外星人 宇宙人 エイリアン 외계인', 'monster', 'css_ufoara_m_00', True, '7e7874b5 fa69cb5e 09bb6d05 bf43d9dd', '8e45b3e6.612d31ea', '3c8adc48 e204425c', ''),
    ('jason', 'demon_boss', 'Demon Boss', 'devil hell monster zombie demonio demônio démon Dämon демон 恶魔 惡魔 悪魔 악마', 'monster', 'npc_d692374c', True, 'c0563895 8441b308', '8e45b3e6.612d31ea', '4c7d69cb 14a61829', ''),
    ('jason', 'demon_slow', 'Slow Demon', 'devil hell monster zombie demonio demônio démon Dämon демон 恶魔 惡魔 悪魔 악마', 'monster', 'npc_c9571cd6', True, '7ad74ac5 4489cea8', '8e45b3e6.612d31ea', '8d18710e 0bbc1d89', ''),
    ('jason', 'demon_exploder', 'Exploding Demon', 'devil hell monster zombie demonio demônio démon Dämon демон 恶魔 惡魔 悪魔 악마', 'monster', 'npc_fa07fe37', True, '9088bfe8 90355d25', '8e45b3e6.612d31ea', '810ae21c a2423246 8335c310', ''),
    ('lucia', 'demon_fast', 'Fast Demon', 'devil hell monster zombie demonio demônio démon Dämon демон 恶魔 惡魔 悪魔 악마', 'monster', 'npc_8ce923f7', False, 'd1f89b0b 5ef19adc', 'ab69479f 2e16be43', 'f16efb35 d82f469a', ''),
    ('lucia', 'farm_monster', 'Farm Monster', 'hulk green pulpecik', 'monster', 'u_f_m_pulpecik', False, '01cf8d8c 647fada3 1e7699ab', 'c3705dc9.612d31ea', 'fb235731 47c590ab', ''),
    ('jason', 'ghost', 'Ghost', 'spirit haunted fantasma fantôme Geist призрак 幽灵 幽靈 鬼 幽霊 유령', 'monster', 'npc_91c7f229', False, '96462438 90355d25', '8e45b3e6.612d31ea', '', '876a5be5 a6c62ea5'),
    ('jason', 'ghost_2', 'Ghost 2', 'spirit haunted fantasma fantôme Geist призрак 幽灵 幽靈 鬼 幽霊 유령', 'monster', 'npc_ed4bfd28', False, '8ea403e8 90355d25', '8e45b3e6.612d31ea', '', '83281b06 eab8d996 03faa7c4'),
    ('jason', 'ghost_3', 'Ghost 3', 'spirit haunted fantasma fantôme Geist призрак 幽灵 幽靈 鬼 幽霊 유령', 'monster', 'npc_ed4bfd28', False, 'fa731f2a 90355d25', '8e45b3e6.612d31ea', '', '83281b06 eab8d996 03faa7c4'),
    ('jason', 'mister_mangrove', 'Mr. Mangrove', 'swamp tree plant', 'monster', 'cs_mister_mangrove', False, '1199b365 08ffa2ad bf43d9dd 36b6a071 ff9e767f 4c6328d1', 'b6081ff9 cc88212f 776b20b8 79c17acd 1c5c7524', '866e8e2e 196e5d31 81a970bc ccc2359f 4ef9a073 81bc2ed9 25c1121d fc5e3fda 1d7862a3 59d3f793 3b5365db bec15f6b 128a6180 41255628 ab0ce5d8 2de666db 4db43c13 2b7db278 946df4df e2cf81e3 0f29664d a5ae809c e0b949c9 3fb179c9 9adb4624 49683ef3 da8a2fc7 265a4aba 6c15d080 c4ae7c26 bb53d042 f10db4ee 62fd5f28 44c4dc7c', '048030be'),
    ('jason', 'merman', 'Merman', 'fish mermaid sea', 'monster', 'cs_merman', False, 'be9c5c71 9bb292b4 bf43d9dd 13c0ccc2 8c39328b 87fb33a1 4c6328d1 4a5de794', '74aa0218 a28c33ff f2c5af7f 72c83830 993de1f4 5eaa442e', '5fa94a74 733367a8 9dc8b1b3 25789079', 'cb57c2bc bdcaa98b 9c4c037e'),
    ('jason', 'mangrove_hunter', 'Mangrove Hunter', 'swamp', 'story', 'cs_mangrove_hunter', False, '1da1d2dc 650087e2 bf43d9dd 9bb292b4 6e06857a cae6f4d1', '8e45b3e6.612d31ea a7469c61', '77cb8151 b471ebf7 810ae21c', '1118932f.1e2f0834 026bcb9f 73fdffd9.a03cdd16'),
    ('jason', 'cal_2', 'Cal 2', 'Cal Hampton', 'story', 'cs_cal', False, 'ead1ed64 7e86de08 d161fe12 73c1edb8 95ca904f efd56aed 7591a980 55c776ed e7a02faa 06633054', '776b20b8 72c83830 87d44a2f 8514baa2 a9c3587e 30126b6f 4fd42898', '733367a8 53a75c53 a6373898 da044454 a17d42f0 0ff1d707 1eb1d72e 01d67bf7 900f9e51 c411ae2b e11dcb82 58157bcd 4cb3cefc 1f79cdae 778859ce 37bd1cac 722ca710 5fa94a74 6681da2c d101d677 03266a09 c5c3ad9c', '33b4c362.1e2f0834 d0c1668a e0484b18.f75298dc b984d559 a09bee15.1465a09b'),
    ('jason', 'donnie_2', 'Donnie 2', '', 'story', 'cs_donnie', False, '4c78aa5b 5e6de086 bf43d9dd 9bb292b4 73c1edb8 95ca904f ff0f235d b5b78ecc 74585868 001bd63b 2a727f1b 574bef4a 2c683f6c f4a0f509 04575e64', '776b20b8 72c83830 f2be73b4 6450ef5d 28ebd56c 050f3a99 a05d215a', '47cafaad d865f7f2 041a18ff eff80fdd eb86be41 ebd5c74c 8a20f7ef acea30cd be9ff163 28cadf0c cef84f6f 39eafc9b 4f4dfe20 50e95bc9 5bd25f27 ed696a27 55e755a9 8b938886 25386d04 1283a1ae b0360bc4 f40ad0f6 a9024134 6fbbbde7 d1812c67', 'ad2a5a9c d67b5a9f 17123a52.cf0f312f 5a5dabec.695ddcbe ce34983d 0dfc4319 a968ceb0 2b4f1bc3 d2960a0a d2b5c51f 22353b42'),
    ('jason', 'kyle_2', 'Kyle 2', '', 'story', 'cs_kyle', False, 'eb26c6d8 9bb292b4 bf43d9dd fe28ca9f 73c1edb8 95ca904f 98b6310a e7a02faa', '776b20b8 72c83830 6fb62f8b 236e0164 6b376f70 35aa3c2d', '8c352341 6326fdcb 6624cb13 ef691e9f 946df4df 84e79dec eb20cc79 a1264612 d39ea025 1d70a417 e9c38bc1 4ad6ac1f ef2513c3 614a7a97 a5ae809c 2484bc76 25386d04 0b4b4c93 11c8cc14 c16b785b 52e888ed a3c60b08', '8afa1842 b0413688 93bad7e7.1e2f0834 be26785d.6fa34840 8e7d90e6 a40e9906'),
    ('jason', 'raul_2', 'Raul 2', 'Raul Bautista', 'story', 'cs_raul', False, '444c127a 1d94ca9b bf43d9dd 9bb292b4 73c1edb8 0e9a1f67 d9d374c7 95ca904f 0721e081', '103632d5 72c83830 87ffd12c c0b9c835 f1eabab8', '021208c8 74b2ebcc 75d96b01', 'f4c6da2d 198988e7 e2f00e2c.6fa34840 c35fe471 8820cbf6.8e14aac1 50765e15 0dfc4319'),
    ('jason', 'kai', 'Kai', '', 'story', 'cs_kai', False, 'bf43d9dd 5021a2f8 cfa7d3c1 9bb292b4 73c1edb8 95ca904f b273c8b0 f63fb47b 119d2204', '776b20b8 72c83830 f2be73b4 4b6daa84', '8c352341 6326fdcb 87c37056', ''),
    ('jason', 'papa_audacity', 'Papa Audacity', '', 'story', 'cs_papa_audacity', False, 'f0c84cd6 9bb292b4 bf43d9dd e45e41dd 73c1edb8 95ca904f', '8e45b3e6.612d31ea 72c83830 776b20b8', '', '8c6b9653 be0ca13f da27df92.69d3ee70 7eebf4fe a7601ce3'),
    ('jason', 'kent_paul', 'Kent Paul', 'Vice City', 'story', 'cs_kent_paul', False, 'd9dc5a4d ed1a0b03 bf43d9dd 9bb292b4', '8e45b3e6.612d31ea', '', '123cc9e4.f656c40f 5f795296 3be47aa0.1e2f0834 036ca395'),
    ('jason', 'kent_paul_2', 'Kent Paul 2', 'Vice City', 'story', 'cs_kent_paul', False, 'f74cf496 90355d25', '8e45b3e6.612d31ea', '', '123cc9e4.f656c40f 5f795296 3be47aa0.1e2f0834 036ca395'),
    ('jason', 'abel', 'Abel', '', 'story', 'cs_abel', False, 'bf43d9dd d21b593d f3c2a975 9bb292b4 1d5a87d9 32099cfe 7764a5aa e0932fa0 3da96383', '776b20b8 72c83830 357be307 f9bfc9be 82d92be1', '18cf22e3 316cc30d', ''),
    ('jason', 'francisco', 'Francisco', 'Francisco Delgado', 'story', 'cs_francisco_delgado', False, '46083fcc 2d0e3b60 bf43d9dd 9bb292b4 794dbb4e 73c1edb8 de17cf3f 3ed8608a ba7a7748 3abdf0e7', '8e45b3e6.612d31ea 1359dc9b dcca27f9 72c83830 df818bb1', 'bd301170 566682c8', ''),
    ('jason', 'kordell', 'Kordell', 'Kordell Grant', 'story', 'cs_kordell_grant', False, '0595e3cb 9f25e4c8 bf43d9dd 9bb292b4 73c1edb8 95ca904f f44ab033 c14efe67 fdcb937a 99d990c6 7038e8d9 74733588 8f7da6cd 017dfa7f', '149c94e2 776b20b8 72c83830 df818bb1 ab69479f 2cfab83d', '18cf22e3 316cc30d', ''),
    ('jason', 'nate', 'Nate', 'Nate Bozer', 'story', 'cs_nate_bozer', False, 'bf43d9dd 75cdc97b 5a4101dc 9bb292b4 73c1edb8 95ca904f 9975aab3 b2697397 1b951e9f 7038e8d9 a4933eb8 d25ad695 ff9a373b', '776b20b8 72c83830 20fdbba2 5c92b3ba ea3bc69c 38c92bd2 77fa5683', '2bf65238 2199dbd1', ''),
    ('lucia', 'raina', 'Raina', 'Raina Koleva', 'story', 'cs_raina_koleva', False, 'adb206b7 fc6a578e 3806c28f 9a20772d dc8c5595 ed030e9a 063b68f5 95326503 4d39bc7a', '776b20b8 72c83830 33b76c1a 4f65bc5c', '806b7d17 2d338191', ''),
    ('lucia', 'shanese', 'Shanese', '', 'story', 'cs_shanese', False, 'e872dd1b 057f4685 adb206b7 9a20772d ed030e9a dc8c5595 2d21998a 4f132716', '776b20b8 72c83830 1589d1b8 cb112b33', 'd16402d4 19c25032', ''),
    ('lucia', 'bella', 'Bella, Jack of Hearts dancer', 'Jack of Hearts JoH dancer stripper bailarina danseuse Tänzerin танцовщица 舞者 ダンサー 댄서', 'story', '0xb26357cb', False, 'a392aad2 9489247f 9a20772d adb206b7 59ba7f9e 6fc9c623 f9b17643 e77a427d 83129b21 cbc16c0c', '9e2dd625 45225f28 103632d5 72c83830', '6675a3a8 06bed6f8 3fb179c9 62edb869 0a4780c5 bc186131 55bc168d 53f9a174 8418f394 4f49ac80 01f83d44 78dbdd55 e2cf81e3 3c70ef3c a5ae809c e98904df 39ea9a83 2f1b9ce7 a5c67adc', '7ed2fc44 1b02918e d6744d94 57a36742 932b8c0a.ed8cf9c6 2e08e739.c259c4d2 fd95910d 59ccbec6'),
)
FIXED = {
    'jason/abe_gonzales': ('', '5397e557'),
    'jason/alex': ('', '4a5de794'),
    'jason/amb_race_organizer': ('', '5feee44b'),
    'jason/anchor_bartender': ('', 'aea95cf0 14e0819e'),
    'jason/andres_deleon': ('2a1bb5e6 bd301170 566682c8 c658913f 369f70d3 776b20b8', ''),
    'jason/andrew_node': ('', '77cb8151 b471ebf7'),
    'jason/arlo_williams': ('', '0ac765dd'),
    'jason/artim': ('', '4a5de794 f5c74a48'),
    'jason/aussie': ('', 'd7a7c922'),
    'jason/bar_aviator1': ('', '063b68f5'),
    'jason/bar_aviator2': ('', '95ca904f e0932fa0'),
    'jason/bar_aviator4': ('', 'aa2ca605'),
    'jason/beau_carson': ('', 'a48ea7d8'),
    'jason/beefslap': ('', '6894377c 1767e5a2'),
    'jason/beelzebub': ('', '79d13719 9690ea0f'),
    'jason/benedict_halifax': ('', '350d3a44'),
    'jason/benicio_banda': ('', 'f62e4ddb'),
    'jason/bert': ('', 'd4d4a60c'),
    'jason/big_mike': ('', 'c03ab001 f9b17643 f6da3b55'),
    'jason/billy': ('', '0e44a60a'),
    'jason/bledar': ('', '7c1cedde'),
    'jason/bones': ('', 'c03ab001 2e2ae59f'),
    'jason/boobie_driver': ('', '95ca904f a775dac3'),
    'jason/boobie_ike': ('', 'd151e3d2'),
    'jason/bret_vogel': ('', 'f3f5a5a6'),
    'jason/brian_bradley': ('', '1adac792 0a92ea5f'),
    'jason/brian_heder': ('', 'bfa22839'),
    'jason/bud': ('', 'f79c3c72 d7c4b34f'),
    'jason/buddy_krever': ('', 'd7c4b34f'),
    'jason/burim': ('bd301170 566682c8', '006072ef 23ad16b8'),
    'jason/cal': ('', '06633054'),
    'jason/cal_brother_in_law': ('', 'd4e7cc0f'),
    'jason/cameron': ('', 'a2793f3a'),
    'jason/carter_abbott': ('', 'ab93890a 1f3d58e4'),
    'jason/cass': ('', 'a775dac3'),
    'jason/castro': ('', 'f5c74a48'),
    'jason/catfish': ('', '97901d39'),
    'jason/cellerica_tourguard': ('', '7758edc8 614a7a97 bece486b efc1259f 420a1643 c4ae7c26 e9c38bc1 ef4f4a05 4db43c13 f21716c8 01d67bf7 d760c515 097e9bd8 44c4dc7c 57e6185a cb67e3cd effbd5b5 cd69fc43 46370feb eb20cc79 d5a26b69 6c15d080 c2516e7d 609c31b9 a968f6c6 9adb4624 5bd25f27 e48058f0 cc6eb932 f8467e9f 28cadf0c e98904df 0246007a'),
    'jason/cesar_navarro': ('', '0d89aa50'),
    'jason/charles_ferbrache': ('', '5397e557 664b68fc'),
    'jason/chart_bachelor': ('', '4a5de794'),
    'jason/chart_bestman': ('', '1adac792'),
    'jason/chester': ('', 'f3f5a5a6'),
    'jason/chester_fuller': ('', 'c768ba2d'),
    'jason/chris_cranford': ('', 'f79c3c72 ab93890a'),
    'jason/cisco_billysgang': ('', '3da96383'),
    'jason/cordite_brown': ('', '3da96383'),
    'jason/cryptonut': ('', '6e32d0ba'),
    'jason/cullen': ('', '1767e5a2'),
    'jason/danny': ('', 'f201ec08'),
    'jason/dante_fresh': ('', '0ac765dd'),
    'jason/dardan': ('', '4a5de794'),
    'jason/dave': ('', '5d7e846d 46a98246'),
    'jason/dealergoon_joe': ('', '95ca904f 23ad16b8'),
    'jason/dealergoon_milton': ('', 'ca16960a'),
    'jason/delights_bartender': ('', '1f3d58e4 e7a02faa'),
    'jason/delights_bouncer': ('', '95ca904f e7a02faa'),
    'jason/delights_dj': ('', '9aa1c6e6 95ca904f e50fec1a'),
    'jason/deputy_giordano': ('', '9aa1c6e6 14e0819e'),
    'jason/diego_lamora': ('', 'c03ab001 4c6328d1'),
    'jason/dirtycop_02': ('', '55a08b23 2bf65238 2199dbd1 b49b8869'),
    'jason/dj_pretzel': ('', 'c03ab001 14e0819e 29cc4614'),
    'jason/dj_sj_manager': ('', '2665157e e0932fa0'),
    'jason/dj_tipdollaz': ('8669b4b1 b54c5b99', '3da96383'),
    'jason/dodo_steve': ('', '9690ea0f e7a02faa'),
    'jason/donatello_assistant': ('', '4a5de794 6527af78'),
    'jason/donatello_lambrini': ('', 'a2793f3a'),
    'jason/donnie': ('4c78aa5b 5e6de086 2bf65238 2199dbd1', '04575e64'),
    'jason/dook': ('', '890c09a6'),
    'jason/douche': ('', '95ca904f 6177ca19'),
    'jason/doug': ('', 'f3b1c4c8'),
    'jason/dr_bill': ('', 'a5d7a767'),
    'jason/dr_merle': ('', 'ce2f0e77'),
    'jason/dr_ray_dangelo': ('', '83c31c3e 794dbb4e'),
    'jason/drequan': ('', 'f9130397'),
    'jason/dumpster': ('', '6e32d0ba c03ab001 1f9f4954'),
    'jason/dunk': ('', '54c2f03c'),
    'jason/dwnply': ('', '0ca83c85'),
    'jason/dylan_mac': ('', '3b5f82c5'),
    'jason/ej_billysgang': ('', 'f201ec08'),
    'jason/elonzo': ('', 'a5d7a767'),
    'jason/emilio_rayos': ('', 'f7ca2b30'),
    'jason/enrique_romero': ('', '4a5de794 f7ca2b30 8cb18d39'),
    'jason/erjon': ('', '1f3d58e4'),
    'jason/ernesto': ('', '688a3a96 6bfccada c148fef2'),
    'jason/fabien_larouche': ('', 'c03ab001 d4e7cc0f'),
    'jason/facetat': ('', 'f00b10a5 c52a3cb9 f9b17643'),
    'jason/farmer_ronny': ('', 'e7a02faa'),
    'jason/felixtheten': ('', '4a5de794'),
    'jason/fire_marshal': ('', 'c03ab001 aa2ca605 733367a8 53a75c53 c0177e17'),
    'jason/florencio': ('', '4a5de794'),
    'jason/floyd_martin': ('', '006072ef'),
    'jason/frank': ('', 'a9fd96f8 79d13719'),
    'jason/freddie': ('', '73c1edb8 beaa1b40'),
    'jason/gabriel': ('', '4a5de794 7c1cedde'),
    'jason/gil_reynolds': ('', '95ca904f 14e0819e'),
    'jason/giorgio_gallo': ('', 'c03ab001 a50c87dc'),
    'jason/hank': ('', '96434829 aa2ca605'),
    'jason/hector_bookie': ('', '006072ef'),
    'jason/herbert_watson': ('', '95ca904f'),
    'jason/hollow_earther': ('8c352341 6326fdcb', 'e2732b43 55a08b23'),
    'jason/homeowner': ('', 'd7c4b34f 733367a8 53a75c53 db2f3af2'),
    'jason/hotel_bartender': ('', '6e32d0ba 04837a05'),
    'jason/ian_billysgang': ('', '9690ea0f'),
    'jason/jalen_wang': ('', '4a5de794 0d89aa50'),
    'jason/jason_old': ('', '14e0819e 9690ea0f'),
    'jason/jeff': ('', 'aea95cf0'),
    'jason/jeremy': ('', '8196da4d'),
    'jason/jermaine_dukes': ('', '73c1edb8 a775dac3'),
    'jason/jerry_turner': ('', '3abdf0e7 93d0e322'),
    'jason/jimmy_de_santa': ('', '3abdf0e7 b3356f65 5467cf35'),
    'jason/jimmy_speargunguy': ('', 'c03ab001'),
    'jason/joe_lannuzzi': ('', 'd455a43a c51ade75 73c1edb8 14e0819e'),
    'jason/joey': ('', 'c03ab001 55a08b23 2bf65238 2199dbd1 066f791f f7f3b859 d24cfe8d ebd62fc0 7a8a216c 25386d04 a927382a bc186131 5d4a9ff1 7fab696d 28cadf0c d39ea025 cef84f6f c9d80c77 e180d739 5bd25f27 079147b6 c16b785b 9187134f 178bb5f3 1d70a417 55e755a9 effbd5b5 550f62c7 b9f9b723 5c7c7244 6ea43d5e cec44cd0 5af8cfe8'),
    'jason/jose_bermudez': ('', '6894377c 5d7e846d'),
    'jason/judd_beavan': ('', 'd4d4a60c 608d1929'),
    'jason/justin_tipman': ('', '1f9f4954 304dbed3'),
    'jason/karim': ('', '71fbad18'),
    'jason/kd': ('', '54c2f03c'),
    'jason/kenny_brewster': ('', '934d0ddf d7c4b34f'),
    'jason/kenton_rees': ('', '63c9746f'),
    'jason/kyle': ('', 'e7a02faa 8c352341 6326fdcb 6624cb13 ef691e9f 946df4df 84e79dec eb20cc79 a1264612 d39ea025 1d70a417 e9c38bc1 4ad6ac1f ef2513c3 614a7a97 a5ae809c 2484bc76 25386d04 0b4b4c93 11c8cc14 c16b785b 52e888ed a3c60b08'),
    'jason/lance_the_dancer': ('', 'c2e4d73b'),
    'jason/lavaughn': ('', '4a5de794'),
    'jason/lc_racer_02': ('', '55a08b23 2bf65238 2199dbd1 b49b8869'),
    'jason/lc_racer_contact': ('', 'cc70fd9b 8ffe3be2 c0177e17 f63c6e35'),
    'jason/levi': ('', 'ad47cbfb'),
    'jason/liquid_wilson': ('8669b4b1 b54c5b99', '9d63a2c2 4c937e3f'),
    'jason/little_sal': ('', 'c52a3cb9 664b68fc'),
    'jason/lucias_uncle': ('', '2e2ae59f ec4bd2de'),
    'jason/lucky_the_dancer': ('', '4e81771e'),
    'jason/luis': ('', '6ce0ddaa'),
    'jason/maleek_rivers': ('', '9690ea0f'),
    'jason/manny_muscles': ('', '5f0f249f 2e2ae59f'),
    'jason/manuel': ('', 'c03ab001 282cf3df 683598a5'),
    'jason/marcel': ('', '4a5de794 121e4c56'),
    'jason/marco': ('', '03f525d9 9fbe2ea3'),
    'jason/mario_the_dancer': ('', 'ce2f0e77'),
    'jason/marlon_clay': ('', '934d0ddf'),
    'jason/marv_carpenter': ('', '121e4c56'),
    'jason/mason_hughes': ('', '934d0ddf 69967828 45593dc4 9adb4624 60f504ce 0a1e6220 2de666db 43bf74aa 7ccdbeb2 a1c5ccdd 96f9a79f 0e43ac21 d179e3b2 39eafc9b f8467e9f a17d42f0 abdc539c 55d45e0a 4c57c780 1d70a417 2d02bc5c 537b1373 0959eaa2 0b4b4c93 c2516e7d c5591e92 d19dc1cf 8c15bc00 10ab62cb 66a13844 4cd94fab 1020b55d effbd5b5 25386d04 61e84f1d'),
    'jason/mattia': ('', 'ec60a18c'),
    'jason/mendez': ('', '77eba192'),
    'jason/mike_jimenez': ('', '4a5de794'),
    'jason/moses_watkins': ('', '4a5de794 3b5f82c5'),
    'jason/naked_john': ('f0b420a0 5a0a328b', '95ca904f f3f5a5a6'),
    'jason/noah': ('', 'bb2786a7'),
    'jason/nolan_crockett': ('', '6527af78 e50fec1a'),
    'jason/parole_officer': ('', 'cae6f4d1 14e0819e'),
    'jason/ped_000e021d': ('f0b420a0 5a0a328b', ''),
    'jason/ped_b8ab46c4': ('5a0a328b', ''),
    'jason/ped_c651f417': ('f0b420a0', ''),
    'jason/ped_e8abc696': ('f0b420a0', ''),
    'jason/percy': ('', '29cc4614'),
    'jason/pete_galecki': ('', '1f9f4954'),
    'jason/phil_jr': ('', '4c6328d1'),
    'jason/pilot_pete': ('', '8c39328b'),
    'jason/pisswasser_nein': ('', '4a5de794'),
    'jason/pooch': ('', '860f28c2'),
    'jason/pool_shark': ('', '7c1cedde aa2ca605'),
    'jason/porn_actor': ('', 'a2793f3a'),
    'jason/president_russo': ('', 'aa2ca605'),
    'jason/randy_kozlov': ('', 'a9fd96f8'),
    'jason/raul': ('', '0721e081'),
    'jason/raymond': ('', 'c03ab001 9690ea0f'),
    'jason/ricky_miller': ('', '121e4c56'),
    'jason/rob_car_salesman': ('', '1f9f4954'),
    'jason/rocky_chavez': ('', '2504cb69'),
    'jason/roman_olson': ('', '4a5de794 55a08b23 0ac765dd'),
    'jason/roscoe': ('', '82fb85ba fd01eee1'),
    'jason/royce': ('', 'ce2f0e77'),
    'jason/runthagauntlet': ('', 'ec5416fc 10db4714'),
    'jason/s_m_x_lc_policeboat_00': ('a737b6f9', ''),
    'jason/sam_the_bookie': ('', '3dba822c'),
    'jason/sandy': ('', 'c03ab001 14e0819e'),
    'jason/santino': ('', '1f9f4954 69967828'),
    'jason/savon': ('', '121e4c56'),
    'jason/senators_assistant': ('', '73c1edb8 5d7e846d'),
    'jason/shane': ('', '95ca904f de17cf3f'),
    'jason/skinny': ('', 'e7500cbd f0b341a4'),
    'jason/sparky': ('', '9d63a2c2'),
    'jason/sweat_juicy': ('', '4a5de794 eb824c42'),
    'jason/tal_dj_bd': ('', '83c31c3e 0ca83c85'),
    'jason/tal_dj_sj': ('', '1f9f4954'),
    'jason/tal_kb': ('', '10db4714 6527af78 b654e5b7'),
    'jason/tal_sk': ('', '73c1edb8 d7c4b34f e19c2c7e 8c352341 6326fdcb edec524e'),
    'jason/terro': ('', 'c03ab001'),
    'jason/the_destroyer': ('6b6445d2', 'e0932fa0 18cf22e3 316cc30d 614a7a97 bece486b efc1259f 420a1643 c4ae7c26 e9c38bc1 ef4f4a05 4db43c13 f21716c8 01d67bf7 d760c515 097e9bd8 44c4dc7c 57e6185a cb67e3cd effbd5b5 cd69fc43 46370feb eb20cc79 d5a26b69 6c15d080 c2516e7d 609c31b9 a968f6c6 9adb4624 5bd25f27'),
    'jason/the_president': ('', 'c03ab001 de17cf3f 57dfac1f eba01e6e 11c8cc14 178bb5f3 e8ac2e5d 61e84f1d c16b785b 52e888ed 28cadf0c 507d342c bd7b0612 ef2513c3 3e6c15d6 8d3200df 0a1e6220 07c1795f 7a8a216c 49683ef3 e9c38bc1 946df4df 32d95948 bff1f698 1d70a417 b98321b7 e3a52d1f 46370feb 14d7cb92'),
    'jason/theimmigrator': ('', '69967828 4c6328d1'),
    'jason/theo': ('', '95ca904f f0b341a4'),
    'jason/thiago': ('', '282cf3df'),
    'jason/tub_drummer': ('', '5397e557'),
    'jason/tyler': ('', 'a775dac3 18cf22e3 316cc30d f40ad0f6 079147b6 6dd01854 bc186131 ebd5c74c 8081ee58 f8f84887 8a76a35b fb971e2e 0f29664d 5d4a9ff1 37bd1cac 2295229b 1d70a417 d39ea025 07e4a424 0b4b4c93 1283a1ae 6ea43d5e 22df1f5d'),
    'jason/tyrone_havenall': ('', '933fd304 e8856e5a 8669b4b1 b54c5b99 c8679107'),
    'jason/tyrone_russo': ('', '95ca904f'),
    'jason/vinny_capsik': ('', 'c845a4df'),
    'jason/vypertec': ('', 'c52a3cb9 7b11b8c3'),
    'jason/wade_howard': ('', '29cc4614 e7a02faa'),
    'jason/watchdealer': ('', 'c03ab001'),
    'jason/wesley_simmons': ('', '9aa1c6e6'),
    'jason/wyman': ('', 'c03ab001'),
    'jason/y_valet_svr': ('', '1071ee71'),
    'jason/yago_jimenez': ('', '73c1edb8 95ca904f 4886671d ec3426ec d9d374c7 2df84143 70a73b32 92dca183 2aca29e9 6e322ee4 bd301170 566682c8 472b74da 55b34694 5200b37d 22df1f5d e0621b4c 55bc168d 1020b55d 4ad6ac1f 28f2d850 d39ea025 effbd5b5 25386d04 58157bcd a3c60b08 7a8a216c 14d7cb92 b49b8869 46370feb 2d02bc5c 52e888ed ef4f4a05 e98904df 975690c4 4ccf78c9 8f911918 6b9514fe e9c38bc1 f21716c8 2d29021d 0959eaa2 0b4b4c93 0246007a'),
    'jason/yasmani_cabrera': ('', '1f3d58e4 611a180b'),
    'jason/zach': ('', 'e7500cbd'),
    'jason/zeek': ('', '10db4714 07f31306 70117f90 472b74da 55b34694 5200b37d 22df1f5d e0621b4c 55bc168d 1020b55d 4ad6ac1f 28f2d850 d39ea025 effbd5b5 25386d04 58157bcd a3c60b08 7a8a216c 14d7cb92 b49b8869 46370feb 2d02bc5c 52e888ed ef4f4a05 e98904df 975690c4 4ccf78c9 8f911918 6b9514fe e9c38bc1 f21716c8 2d29021d 0959eaa2 0b4b4c93 0246007a'),
    'lucia/alicia': ('', 'da9a45cf'),
    'lucia/andrea': ('', '58ed26d1'),
    'lucia/annabelle': ('', '4ddc4266'),
    'lucia/arnica': ('', 'c8679107 75d96b01'),
    'lucia/bailey_moore': ('', '4a23093d cd4ec2e1'),
    'lucia/bianca_celestino': ('', '39ea9a83 46a98246'),
    'lucia/briana': ('', '9eddda1c'),
    'lucia/cal_sister': ('', '63cae3f7 d0f69da2'),
    'lucia/camila_fuentes': ('', '699e8f41 39ea9a83 7b8d470f 4a23093d'),
    'lucia/cecilia_richardson': ('', '9eddda1c 4a23093d'),
    'lucia/cellerica_cassie': ('', '6a01a3f8 d63148ca c1f078d6'),
    'lucia/cellerica_lauren': ('', 'f10a850f 69c08029'),
    'lucia/cellerica_natalie': ('', '86397888'),
    'lucia/connie_gardner': ('', '858bbf35 78dbdd55 01f83d44 f2a89be2 bb2f7204 1045854b 11c8cc14 da8a2fc7 969e1dea 304b6df1 9356d783 e2cf81e3 e98904df ca9a0cef ba26c63b e180d739 53f9a174 dd4657eb 1592fccf 649dec00 401aa6e3'),
    'lucia/courtney': ('', 'ab93890a'),
    'lucia/courtney_maypole': ('', '55a08b23'),
    'lucia/debora': ('', '14e0819e 038aa37c'),
    'lucia/deputy_preci': ('', 'e5899b0a'),
    'lucia/erin_henshaw': ('', '14e0819e 4ddc4266'),
    'lucia/farmer_wendy': ('', 'e7bbf61b a3e50731'),
    'lucia/firewitch': ('', '55a08b23 3e3cbbde 6572bfd8 f11308d5'),
    'lucia/guillerma': ('', '5d7e846d 9eddda1c'),
    'lucia/hannah_garcia': ('', 'f9b17643 f177fc87 0182b7aa 31c1e632 917f47d3 e619434a 822a4874 e0ca00f5 609c31b9 0a4780c5 2f1c72b8 3aae85ba e2cf81e3 4b63fc1d 7ccdbeb2 a6373898 88699d38 fa40f036 18ead98c'),
    'lucia/hotel_widow': ('', '038aa37c'),
    'lucia/hotelwoman': ('', 'f25d0121'),
    'lucia/ines_denis': ('', '69967828 4ddc4266 7678a921 4ede6da6'),
    'lucia/iris': ('', '07facf5b f11308d5'),
    'lucia/isabella': ('', 'c1f078d6 39ea9a83 6a01a3f8'),
    'lucia/jacki': ('', '41973f4f 734f5a71'),
    'lucia/janet': ('', '6a1c3404 26ed03a6 2e983408 ca9a0cef ba26c63b c0177e17 715e8f1f 62edb869 53f9a174 78dbdd55 722ca710 10ab62cb 52e888ed 73042db1 dd4657eb f8467e9f 4f49ac80 e180d739 a18db6f1 248de582'),
    'lucia/jaylah': ('', 'b33adb6b'),
    'lucia/jordan': ('', '7758edc8'),
    'lucia/kat': ('', 'f8ae6668'),
    'lucia/keys_lady': ('', '063b68f5 8615fffe f11308d5'),
    'lucia/lexy_campbell': ('', '933fd304 9fe0e615 39ea9a83'),
    'lucia/lorena_caminos': ('', '07facf5b'),
    'lucia/marta_ruiz': ('', 'f9b17643 259646e4 d63148ca 560c7c0e'),
    'lucia/maryam_ansari': ('', '5d7e846d 47d6e07b 218636e4 333f7041'),
    'lucia/mommy': ('', '14e0819e'),
    'lucia/nancy_buchanan': ('', 'e7a02faa'),
    'lucia/out_of_towner': ('', 'f9b17643 f177fc87 0182b7aa 31c1e632 917f47d3 e619434a 822a4874 e0ca00f5 609c31b9 0a4780c5 2f1c72b8 3aae85ba e2cf81e3 4b63fc1d 7ccdbeb2 a6373898 88699d38 fa40f036 18ead98c'),
    'lucia/party_exassist': ('', '699e8f41 39ea9a83 3c8fc909'),
    'lucia/petra_navarro': ('', '401aa6e3 e204002a'),
    'lucia/pricilla_pace': ('', 'e7bbf61b'),
    'lucia/rita': ('', '664b68fc 3937e191 5dd6e37b 9256840d'),
    'lucia/sam_billysgang': ('', 'e204002a a18db6f1'),
    'lucia/scarlet_sun': ('', '87594e1a 6572bfd8 f11308d5'),
    'lucia/selina': ('', 'c132b33b'),
    'lucia/shannon_long': ('', 'f11308d5'),
    'lucia/shirley_baker': ('', '4977cf10'),
    'lucia/swamp_witch': ('a6577e3d 085575a3', 'd7c4b34f'),
    'lucia/tr1_influencer': ('', '23ad16b8 e3acef9d'),
    'lucia/trailer_flipper': ('', '55a08b23'),
    'lucia/vanessa': ('', 'de17cf3f 038aa37c'),
}
SHADE = {
    '02851771': 'jason/g_m_m_cmp_cmush_00 jason/ped_4164f940 jason/ped_8064bada jason/ped_e98c6920 jason/ped_f8c90391 jason/sprunk_worker lucia/alicia lucia/camila_fuentes lucia/cellerica_jenna lucia/g_f_m_san4san_00_hair9 lucia/keys_lady lucia/liliana_saavedra lucia/nancy_buchanan lucia/ped_a4bb6e15 lucia/ped_a8c3595e lucia/ped_b08146d3 lucia/ped_ce3e0b31 lucia/ped_e2273a87 lucia/s_f_x_aa_clubdj_00 lucia/s_f_x_aa_hotelstafffrontdeskhigh_00 lucia/s_f_x_aa_speedwaystaff_00 lucia/s_f_x_ct_crosstowncutz_00 lucia/s_f_x_pg_policedispatch_00 lucia/s_f_x_vd_policeairport_00',
    '02f45b60': 'jason/a_m_o_aa_local_swim_mixed_high_00 jason/a_m_x_aa_tourist_casual_mixed_low_00 jason/a_m_x_aa_tourist_nightlife_mixed_mid_00 jason/a_m_x_aa_vicecityphony_sports_mixed_mid_00 jason/a_m_y_aa_hiphop_casual_mixed_mid_00 jason/andres_deleon jason/bert jason/bledar jason/bradley_watt jason/floyd_martin jason/g_m_m_cmp_narbr_00 jason/g_m_m_fro_exotc_00 jason/g_m_m_san4san_cooks_00_hair2 jason/jimmy_de_santa jason/judd_beavan jason/justin_tipman jason/mason_hughes jason/nolan_crockett jason/ped_050f14d7 jason/ped_06376b54 jason/ped_293f20c5 jason/ped_372a61a9 jason/ped_4f829238 jason/ped_4fa65625 jason/ped_5e4c4972 jason/ped_675e0d91 jason/ped_b90cbcb5 jason/ped_bf3c51c7 jason/ped_c5f15c67 jason/ped_d8f1f85a jason/ped_fcf0b8c7 jason/randy_kozlov jason/s_m_x_aa_airplanepilot_00 jason/s_m_x_aa_alderneyjoes_00 jason/s_m_x_aa_ammunationrural_00 jason/s_m_x_aa_armoredtruckdriver_00 jason/s_m_x_aa_cellericatenders_00 jason/s_m_x_aa_countryclubstaffbar_00 jason/s_m_x_aa_countryclubstaffrestaurant_00 jason/s_m_x_aa_funeralhomestaff_00 jason/s_m_x_aa_gymstaffcasual_00 jason/s_m_x_aa_navypilot_00 jason/s_m_x_aa_pawnshopstaffmid_00 jason/s_m_x_aa_securityguard_00 jason/s_m_x_aa_shootinglodgestaff_00 jason/s_m_x_aa_shootingrangeworker_00 jason/s_m_x_ca_policedispatch_00 jason/s_m_x_kl_navydressuniform_00 jason/s_m_x_pg_policeboat_00 jason/s_m_x_vb_policebike_00 jason/s_m_x_vc_policebike_00 jason/s_m_x_vd_policeairport_00 jason/s_m_x_vd_policebike_00 jason/s_m_x_ws_policedispatch_00 jason/s_m_x_yh_yhotelstafffrontdesk_00 jason/s_m_x_yh_yhotelstaffsecurityinterior_00 jason/sandy jason/sebastian_nunez jason/tal_sk jason/vinny_capsik lucia/a_f_x_aa_activewear_casual_mixed_low_00 lucia/a_f_x_aa_hiphop_nightlife_mixed_mid_00 lucia/a_f_x_aa_rydemedriver_mixed_mixed_mid_00 lucia/a_f_x_aa_urbanredneck_mixed_mixed_mid_00 lucia/cellerica_megan lucia/darianna lucia/dorean lucia/g_f_m_san4san_00_hair6 lucia/ped_003b17a7 lucia/ped_6c336446 lucia/ped_881748f9 lucia/ped_a51325cf lucia/ped_ac3b1e01 lucia/ped_afc52d61 lucia/ped_b759f69b lucia/ped_b93c2086 lucia/ped_be1a3ca9 lucia/ped_db236826 lucia/ped_e86609d4 lucia/rosella_gallo lucia/s_f_x_aa_artmuseumstaff_00 lucia/s_f_x_aa_baristafranchise_00 lucia/s_f_x_aa_concessionstaff_00 lucia/s_f_x_aa_factoryworker_00 lucia/s_f_x_aa_hotelstaffmid_00 lucia/s_f_x_aa_kitchenstaffformal_00 lucia/s_f_x_aa_medicalstaff_00 lucia/s_f_x_aa_officeworkercasual_00 lucia/s_f_x_aa_parkingattendant_00 lucia/s_f_x_aa_restaurantstaffruraldinner_00 lucia/s_f_x_aa_shopkeeperclothingstorefashion_00 lucia/s_f_x_aa_warehouseworker_00 lucia/s_f_x_ha_policedispatch_00 lucia/s_f_x_lc_policedispatch_00 lucia/s_f_x_mc_policedispatch_00 lucia/s_f_x_vd_policedispatch_00 lucia/selina',
    '09002d44': 'jason/a_m_x_aa_rydemedriver_mixed_mixed_mid_00 jason/a_m_y_aa_genpop_casual_mixed_mid_00 jason/abe_gonzales jason/bar_aviator2 jason/beelzebub jason/benicio_banda jason/boobie_driver jason/brian_bradley jason/burim jason/castro jason/chart_friend jason/construction_boss jason/cordite_brown jason/cuban_shopkeeper jason/dave jason/dealergoon_milton jason/diego_lamora jason/dook jason/doug jason/drequan jason/dwnply jason/elonzo jason/emilio_rayos jason/ernesto jason/facetat jason/g_m_m_cmp_ectsy_00 jason/g_m_m_cmp_grlab_00 jason/g_m_m_coa_cartel_00 jason/g_m_m_m7mara_01 jason/g_m_m_penthouse_security_00 jason/g_m_m_penthouse_security_01 jason/g_m_m_san4san_00 jason/g_m_m_san4san_00_hair4 jason/g_m_m_san4san_00_hair8 jason/g_m_m_san4san_cooks_00 jason/g_m_y_pttyoungins_00_hair10 jason/g_m_y_pttyoungins_00_hair18 jason/g_m_y_pttyoungins_00_hair6 jason/g_m_y_pttyoungins_01_hair7 jason/g_m_y_pttyoungins_01_hair8 jason/gabriel jason/gustavo_herrera jason/hector_bookie jason/jerry_turner jason/karim jason/kd jason/kevin_kueh jason/kordell jason/lavaughn jason/lucias_uncle jason/manny_muscles jason/manuel jason/marco jason/marv_carpenter jason/mendez jason/moses_watkins jason/ped_004d9988 jason/ped_01e08696_hair2 jason/ped_01e08696_hair3 jason/ped_01e08696_hair4 jason/ped_1bb2c039 jason/ped_21d43a77 jason/ped_264ce4e4 jason/ped_2de5459a jason/ped_31402f63 jason/ped_31672422 jason/ped_381f4e66 jason/ped_3f877c29 jason/ped_439f1f75 jason/ped_52b8f360 jason/ped_555304ee jason/ped_56d85982 jason/ped_701458ca jason/ped_a18d5168 jason/ped_a53fd03e jason/ped_aca5cb57_hair2 jason/ped_aca5cb57_hair3 jason/ped_aca5cb57_hair7 jason/ped_af350d4e jason/ped_cef235b2 jason/ped_e4661427 jason/ped_f80fe78c jason/ped_ff9878a6 jason/raul jason/raul_2 jason/rolo_cristobal jason/royce jason/s4s_artist_04 jason/s_m_m_guard_prison_00 jason/s_m_x_aa_clubdj_00 jason/s_m_x_aa_deliverydrivercorporate_00 jason/s_m_x_aa_driverbus_00 jason/s_m_x_aa_emt_00 jason/s_m_x_aa_fleecabankteller_00 jason/s_m_x_aa_foodtruckstaff_00 jason/s_m_x_aa_helipadoperator_00 jason/s_m_x_aa_hotelstaffbelllow_00 jason/s_m_x_aa_hotelstafffrontdesklow_00 jason/s_m_x_aa_navycasual_00 jason/s_m_x_aa_operatorferry_00 jason/s_m_x_aa_restaurantstaffbeachclub_00 jason/s_m_x_aa_securityguardwarehouse_00 jason/s_m_x_aa_securityguardzoo_00 jason/s_m_x_aa_shopkeeperclothinghigh_00 jason/s_m_x_aa_shopkeeperconveniencestoremarket_00 jason/s_m_x_aa_shopkeepershoestaffmall_00 jason/s_m_x_aa_valet_00 jason/s_m_x_cellerica_security_01 jason/s_m_x_kl_barnaclebeauties_00 jason/s_m_x_kl_policedispatch_00 jason/s_m_x_lc_policeambient_00 jason/s_m_x_lc_policeboat_00 jason/s_m_x_lc_salonparez_00 jason/s_m_x_lc_salonperez_00 jason/s_m_x_lc_tattoopatron_00 jason/s_m_x_vb_policeambient_00 jason/s_m_x_wb_policedispatch_00 jason/s_m_x_yh_yhotelstaffconcierge_00 jason/savon jason/senators_assistant jason/skinny jason/terro jason/theimmigrator jason/theo jason/vypertec jason/y_valet_svr jason/yago_jimenez jason/yasmani_cabrera lucia/a_f_x_aa_genpoppoorrural_mixed_mixed_low_01 lucia/a_f_x_aa_genpoppoorrural_mixed_mixed_low_02 lucia/a_f_x_kl_genshopkeeper_00 lucia/arnica lucia/bianca_celestino lucia/cerise lucia/g_f_m_fap_02 lucia/g_f_m_m7mara_00 lucia/g_f_m_san4san_00 lucia/g_f_m_san4san_00_hair10 lucia/g_f_m_san4san_00_hair12 lucia/g_f_m_san4san_00_hair13 lucia/g_f_m_san4san_00_hair7 lucia/g_f_m_san4san_00_hair8 lucia/g_f_y_pttyoungins_00 lucia/g_f_y_pttyoungins_00_hair4 lucia/g_f_y_pttyoungins_00_hair8 lucia/g_f_y_pttyoungins_01_hair7 lucia/jada_watts lucia/jaylah lucia/jordan lucia/kiki_turner lucia/lexy_campbell lucia/marta_ruiz lucia/nastydimez_baelux lucia/nastydimez_roxyrashad lucia/party_exassist lucia/ped_111d720c lucia/ped_117facdd lucia/ped_203fc62a lucia/ped_20961757 lucia/ped_3e93c78d lucia/ped_42d300d5 lucia/ped_495cb6f6 lucia/ped_4f9272ef lucia/ped_54005baa lucia/ped_5d31fd1e lucia/ped_618451fc lucia/ped_6b3a63e7 lucia/ped_76137ade lucia/ped_7caebd27 lucia/ped_83749834 lucia/ped_84a05acd lucia/ped_880cb5e1 lucia/ped_a50ae135 lucia/ped_a932c121 lucia/ped_ad6e3c00 lucia/ped_b870c20d lucia/ped_bbd300cd lucia/ped_c7844e1d lucia/rita lucia/s_f_x_aa_airlineattendant_00 lucia/s_f_x_aa_ammunationcity_00 lucia/s_f_x_aa_bartendergeneralsexy_00 lucia/s_f_x_aa_burgershotstaff_00 lucia/s_f_x_aa_carrentalstaff_00 lucia/s_f_x_aa_countryclubstaffrestaurant_00 lucia/s_f_x_aa_delistaffethnic_00 lucia/s_f_x_aa_farmworkermigrant_00 lucia/s_f_x_aa_fastfoodmarbles_00 lucia/s_f_x_aa_foodtruckstaff_00 lucia/s_f_x_aa_frankswaffles_00 lucia/s_f_x_aa_hankswafflesstaff_00 lucia/s_f_x_aa_hotelstafffrontdeskhip_00 lucia/s_f_x_aa_industrialcleaner_00 lucia/s_f_x_aa_mansionstaffhousekeeper_00 lucia/s_f_x_aa_parkranger_00 lucia/s_f_x_aa_peeweesstaff_00 lucia/s_f_x_aa_prisoner_00 lucia/s_f_x_aa_restaurantstafficecream_00 lucia/s_f_x_aa_securityguard_00 lucia/s_f_x_aa_securityguardprison_00 lucia/s_f_x_aa_securityguardwarehouse_00 lucia/s_f_x_aa_shopelectronicshigh_00 lucia/s_f_x_aa_shopkeeperbodega_00 lucia/s_f_x_aa_shopkeepercarsales_00 lucia/s_f_x_aa_shopkeeperconveniencestorefranchise_00 lucia/s_f_x_aa_shopkeepershoestaffmall_00 lucia/s_f_x_di_privatesecurity_00 lucia/s_f_x_kc_policeboat_00 lucia/s_f_x_kc_policedispatch_00 lucia/s_f_x_lc_policeboat_00 lucia/s_f_x_lx_policeambient_00 lucia/s_f_x_lx_policeboat_00 lucia/s_f_x_lx_policedispatch_00 lucia/s_f_x_ob_tattoopatron_00 lucia/s_f_x_vb_policebike_00 lucia/s_f_x_vc_policebike_00 lucia/s_f_x_wb_policeambient_00 lucia/s_f_x_yh_yhotelstafffrontdesk_00 lucia/s_f_x_yh_yhotelstaffhousekeeper_00 lucia/s_f_y_aa_waitingstaffformal_00 lucia/shanika_chong lucia/vanessa lucia/viper',
    '1121b4aa': 'jason/arlo_williams lucia/g_f_m_koltandassoc_00 lucia/ped_d5396df6',
    '1184d696': 'jason/a_m_x_aa_genpop_casual_mixed_low_00 jason/bar_aviator4 jason/bar_dancer jason/chart_bestman jason/dante_fresh jason/dumpster jason/fabien_larouche jason/fire_marshal jason/g_m_m_cmp_indwg_00 jason/g_m_m_fap_01 jason/g_m_m_kingfishers_00 jason/g_m_m_polillanegra_00 jason/hank jason/hollow_earther jason/hotel_squatter jason/joe_lannuzzi jason/jose_bermudez jason/lucia_dad jason/ped_034418c7 jason/ped_072b1f6b jason/ped_1b96132f jason/ped_1d93761d jason/ped_1f9ad7bf jason/ped_243d0ffa jason/ped_371ffc2e jason/ped_3d0ccfc6 jason/ped_4c034b61 jason/ped_55ffcd2b jason/ped_5d821384 jason/ped_60089c03 jason/ped_62912cd9 jason/ped_62e3ca83 jason/ped_630203b1 jason/ped_8de2fccb jason/ped_9611ca79 jason/ped_9b7a711a jason/ped_9ef00961 jason/ped_a0159619 jason/ped_a65343b3 jason/ped_a7d5feff jason/ped_bc33da3d jason/ped_c9124e8b jason/ped_cae84dfd jason/ped_cc7e6c12 jason/ped_e1b5c3b1 jason/ped_e47ec450 jason/ped_f188a014 jason/percy jason/s_m_x_aa_barhipsterstaff_00 jason/s_m_x_aa_constructionsupervisor_00 jason/s_m_x_aa_delistaffethnic_00 jason/s_m_x_aa_genmechanic_00 jason/s_m_x_aa_golfercaddy_00 jason/s_m_x_aa_landscaperlow_00 jason/s_m_x_aa_mutandis_agents_00 jason/s_m_x_aa_officeworkercasual_00 jason/s_m_x_aa_photographer_00 jason/s_m_x_aa_securityguardbank_00 jason/s_m_x_aa_shopelectronicslow_00 jason/s_m_x_aa_shopkeeperartisanal_00 jason/s_m_x_aa_shopkeepercarsaleshigh_00 jason/s_m_x_aa_shopkeeperfleamarket_00 jason/s_m_x_aa_sprunksecurity_00 jason/s_m_x_aa_taxidriver_00 jason/s_m_x_aa_yachtcaptainmid_00 jason/s_m_x_kc_policeboat_00 jason/s_m_x_kc_policedispatch_00 jason/s_m_x_kl_musicianrock_00 jason/s_m_x_mc_policeambient_00 jason/s_m_x_pg_policeambient_00 jason/s_m_x_vb_policebeach_00 jason/s_m_x_vb_policedispatch_00 jason/s_m_x_vb_tacticallight_00 jason/s_m_x_wb_oomph_00 jason/s_m_x_wb_policeambient_00 jason/s_m_x_yh_yhotelstaffvalet_00 jason/sparky jason/wyman lucia/a_f_o_aa_golfer_sport_mixed_mid_00 lucia/a_f_x_aa_genpop_casual_mixed_mid_00 lucia/a_f_x_aa_mudpark_mixed_mixed_mid_00 lucia/a_f_x_aa_tourist_swim_mixed_high_00 lucia/a_f_x_aa_trailerpark_mixed_mixed_low_00 lucia/farmer_wendy lucia/g_f_m_cashcity_00 lucia/g_f_y_pttyoungins_00_hair9 lucia/mommy lucia/ped_04ef6758 lucia/ped_26f83f69 lucia/ped_8883b132 lucia/ped_8d4c013a lucia/ped_979fc93b lucia/ped_a23c20ff lucia/ped_c6b40524 lucia/ped_cc50f63f lucia/ped_ec90b2b5 lucia/s_f_x_aa_shopkeeperclothingmid_00 lucia/s_f_x_kl_bartenderdive_00 lucia/s_f_x_kl_policedispatch_00 lucia/s_f_x_kl_waitstaff_00 lucia/s_f_x_lc_tattoopatron_00 lucia/s_f_x_mc_policeambient_00 lucia/s_f_x_pg_policeambient_00 lucia/s_f_y_aa_attractionsstaff_00 lucia/shirley_baker',
    '12647b3d': 'jason/dimensional_jumper jason/s_m_x_aa_shopkeepereris_00 jason/tyrone_russo',
    '18661102': 'jason/giorgio_gallo jason/lance_the_dancer jason/leif_aland jason/ped_71f32b19 jason/ped_9fbd8f89 jason/s_m_x_aa_barstaffevents_00 jason/s_m_x_aa_carrentalstaff_00 jason/s_m_x_aa_hotelstaffcasual_00 jason/s_m_x_aa_shopelectronicshigh_00 jason/s_m_x_ct_tattoopatron_00 lucia/a_f_o_aa_activewear_casual_mixed_mid_00 lucia/a_f_o_aa_local_swim_mixed_high_00 lucia/a_f_o_aa_tourist_swim_mixed_high_00 lucia/cecilia_richardson lucia/cellerica_cassie lucia/courtney lucia/erin_henshaw lucia/hotel_widow lucia/kat lucia/lc_racer_04 lucia/marissa_tercio lucia/ped_0f1a81b2 lucia/ped_1154cd7a lucia/ped_1e83cd4c lucia/ped_7cce97d2 lucia/ped_8d53d63d lucia/ped_90e5d421 lucia/ped_b1a0dc08 lucia/ped_bb9d9221 lucia/ped_be7b8201 lucia/ped_cec79c60 lucia/ped_e61bc238 lucia/ped_e63a00f7 lucia/ped_ec993ed2 lucia/rhonda lucia/s_f_x_aa_banktellerlow_00 lucia/s_f_x_ab_policeboat_00 lucia/s_f_x_bv_policedispatch_00 lucia/s_f_x_kl_tattoopatron_00 lucia/s_f_x_pg_firefighterstation_00 lucia/s_f_y_aa_bikinicarwash_00',
    '1f0805bf': 'jason/ped_eacfa031 jason/s_m_x_aa_shopkeepershoestafflow_00 lucia/a_f_o_aa_tourist_swim_mixed_mid_00 lucia/a_f_x_aa_tourist_mixed_mixed_mid_00 lucia/a_f_x_aa_vagrant_mixed_mixed_low_00 lucia/firewitch lucia/g_f_y_pttyoungins_00_hair2 lucia/ines_denis lucia/iris lucia/maryam_ansari lucia/ped_2040fb08 lucia/ped_93ef101b lucia/ped_d3979006 lucia/ped_df74db4b',
    '22d3d80e': 'jason/carter_abbott lucia/g_f_m_san4san_00_hair5 lucia/s_f_x_aa_delicafe_00',
    '263707e6': 'jason/bret_vogel',
    '2944b2bf': 'jason/kyle jason/kyle_2 jason/ped_224a9b68 jason/ped_c6951a9f',
    '2e1280d4': 'lucia/g_f_y_pttyoungins_00_hair3 lucia/g_f_y_pttyoungins_01_hair8 lucia/s_f_x_aa_barstaffthevault_00',
    '302259c5': 'jason/bjj_douchebag jason/fabi jason/ian_billysgang jason/ped_e821bbdc',
    '30940296': 'jason/abel jason/amb_race_organizer jason/chart_bachelor jason/chester jason/delights_bartender jason/delights_dj jason/dick_pic jason/dj_pretzel jason/g_m_m_finalchapter_00 jason/g_m_m_koltandassoc_00 jason/kenny_brewster jason/lc_racer_01 jason/lc_racer_03 jason/parole_officer jason/ped_03619f78 jason/ped_4b6ed34e jason/ped_7a64a3cf jason/ped_b8ab46c4 jason/ped_c265cce6 jason/ped_e8abc696 jason/raymond jason/ricky_miller jason/s4s_artist_03 jason/s_m_x_aa_ammunationcity_00 jason/s_m_x_aa_carwashstaff_00 jason/s_m_x_aa_gasstation_00 jason/s_m_x_aa_hotelstaffvalet_00 jason/s_m_x_aa_medicalstaff_00 jason/s_m_x_aa_officeworkermid_00 jason/s_m_x_aa_officeworkersecurityreception_00 jason/s_m_x_aa_parkingattendant_00 jason/s_m_x_aa_sanitationworker_00 jason/s_m_x_aa_securityguardprison_00 jason/s_m_x_rr_salonbelle_00 jason/thiago jason/tyler lucia/a_f_x_aa_local_swim_mixed_high_00 lucia/a_f_x_aa_scubadiving_mixed_mixed_mid_00 lucia/a_f_x_aa_shopping_mixed_mixed_high_00 lucia/a_f_x_aa_tourist_casual_mixed_low_00 lucia/a_f_x_aa_yoga_sport_mixed_mid_00 lucia/bailey_moore lucia/cal_sister lucia/g_f_m_san4san_00_hair3 lucia/g_f_m_san4san_00_hair4 lucia/keys_barber lucia/ped_286c0f8e lucia/ped_603f4055 lucia/ped_61428a5a lucia/ped_9fb07c14 lucia/ped_a7805f2b lucia/ped_bec150ef lucia/ped_c872dd55 lucia/s_f_x_aa_banktellerhigh_00 lucia/s_f_x_aa_banktellermid_00 lucia/s_f_x_aa_barstaffformal_00 lucia/s_f_x_aa_bartenderdive_00 lucia/s_f_x_aa_pawnshopstaffmid_00 lucia/s_f_x_aa_restaurantstaffhostcasual_00 lucia/s_f_x_aa_shopkeeperjewelryhigh_00 lucia/s_f_x_aa_shopkeeperjewelrymid_00 lucia/s_f_x_aa_shopliquor_00 lucia/s_f_x_aa_winerystaff_00 lucia/s_f_x_aa_winerystaffcasual_00 lucia/s_f_x_di_daltonislandhousekeeper_00 lucia/s_f_x_ha_policeambient_00 lucia/s_f_x_rr_salonbelle_00 lucia/s_f_x_vb_policeambient_00 lucia/s_f_x_yh_yhotelstaffrestauranthost_00 lucia/s_f_y_di_waitingstaffformal_00 lucia/tr1_influencer',
    '321a31ce': 'lucia/s_f_x_pg_tattoopatron_00',
    '42a9a6b5': 'jason/cullen jason/g_m_y_pttyoungins_00_hair13 jason/g_m_y_pttyoungins_00_hair8 jason/g_m_y_pttyoungins_01_hair5 jason/ped_0684831b jason/ped_15b2dbc1 jason/ped_e084e771 jason/roscoe jason/s_m_x_aa_barstaffcasual_00 jason/s_m_x_aa_shopkeeperclothingmid_00 jason/s_m_y_aa_attractionsstaff_00 lucia/a_f_x_aa_activewear_casual_mixed_mid_00 lucia/a_f_y_aa_genpop_casual_mixed_mid_00 lucia/g_f_y_pttyoungins_01_hair5 lucia/hotelwoman lucia/ped_f7fac81b lucia/s_f_m_dirtycops_00 lucia/s_f_x_aa_fleecabankteller_00 lucia/s_f_x_ca_policeboat_00 lucia/s_f_y_aa_dancernine1ninecuban_00 lucia/s_f_y_aa_dancernine1ninecuban_00_face2 lucia/s_f_y_aa_dancernine1ninecuban_00_face3 lucia/s_f_y_aa_dancernine1ninecuban_00_face4 lucia/s_f_y_aa_dancernine1ninecuban_00_face5',
    '46d958d3': 'jason/a_m_o_aa_tourist_swim_mixed_high_00 jason/a_m_x_aa_mudpark_casual_heavy_mid_00 jason/a_m_x_kl_genshopkeeper_00 jason/chester_fuller jason/dr_merle jason/dr_ray_dangelo jason/jason_old jason/maleek_rivers jason/ped_08ceed15 jason/ped_18a6a9b5 jason/ped_337207c9 jason/ped_5351367f jason/ped_898f6434 jason/ped_a701323b jason/ped_c18aae40 jason/ped_c651f417 jason/ped_fc242d69 jason/pool_shark jason/s_m_x_aa_airboatdriver_00 jason/s_m_x_aa_drivercoachbus_00 jason/s_m_x_aa_municipalworkerservice_00 jason/s_m_x_aa_scrapyardstaff_00 jason/s_m_x_aa_securityguardgolfmarshal_00 jason/s_m_x_dt_tattoopatron_00 jason/s_m_x_kl_policeboat_00 lucia/g_f_m_san4san_00_hair11 lucia/g_f_y_pttyoungins_00_hair10 lucia/g_f_y_pttyoungins_00_hair11 lucia/g_f_y_pttyoungins_00_hair12 lucia/g_f_y_pttyoungins_00_hair7 lucia/g_f_y_pttyoungins_01 lucia/g_f_y_pttyoungins_01_hair3 lucia/guillerma lucia/ped_0d48d18c lucia/ped_c53491d3 lucia/ped_df6ef5a4 lucia/s_f_x_aa_tollboothattendant_00 lucia/s_f_x_dt_tattoopatron_00 lucia/s_f_x_ha_kurtsbarber_00 lucia/s_f_y_aa_bartendernine1nine_00 lucia/zaria_luckett',
    '474b29d9': 'jason/a_m_x_aa_activewear_casual_mixed_low_00 jason/a_m_x_aa_activewear_sport_mixed_mid_00 jason/a_m_x_aa_hiphop_nightlife_mixed_mid_00 jason/a_m_x_aa_scubadiving_mixed_mixed_mid_00 jason/a_m_y_aa_tourist_casual_mixed_mid_00 jason/arnold_rubio jason/bar_aviator1 jason/bush jason/dealergoon_joe jason/dj_sj_manager jason/dunk jason/dylan_mac jason/felipe jason/g_m_m_cmp_chop_00 jason/g_m_m_cmp_wpnex_00 jason/g_m_m_fap_00 jason/g_m_m_fap_02 jason/g_m_m_italian_mafia_02 jason/g_m_m_m7mara_00 jason/g_m_m_polillanegra_02 jason/g_m_m_san4san_00_hair10 jason/g_m_m_san4san_00_hair11 jason/g_m_m_san4san_00_hair12 jason/g_m_m_san4san_00_hair13 jason/g_m_m_san4san_00_hair14 jason/g_m_m_san4san_00_hair15 jason/g_m_m_san4san_00_hair16 jason/g_m_m_san4san_00_hair2 jason/g_m_m_san4san_00_hair5 jason/g_m_m_san4san_00_hair7 jason/g_m_y_pttyoungins_00 jason/g_m_y_pttyoungins_00_hair12 jason/g_m_y_pttyoungins_00_hair14 jason/g_m_y_pttyoungins_00_hair16 jason/g_m_y_pttyoungins_00_hair2 jason/g_m_y_pttyoungins_00_hair3 jason/g_m_y_pttyoungins_00_hair4 jason/g_m_y_pttyoungins_00_hair7 jason/g_m_y_pttyoungins_00_hair9 jason/geraldo_garcia jason/herbert_watson jason/jalen_wang jason/kamal jason/lucky_the_dancer jason/mario_the_dancer jason/ped_072bee4e jason/ped_13310d7c jason/ped_1be1f4ea jason/ped_22fd0547 jason/ped_4e03822f jason/ped_56f041ac jason/ped_674a72cb jason/ped_6e6450cd jason/ped_710c16ae jason/ped_823fc422 jason/ped_aca5cb57 jason/ped_aca5cb57_hair4 jason/ped_aca5cb57_hair6 jason/ped_ad9f52e4 jason/ped_c5574372 jason/ped_ca72ef1c jason/ped_d3416d17 jason/ped_d727ce2f jason/ped_d740c82f jason/president_russo jason/s4s_artist_01 jason/s4s_artist_02 jason/s_m_x_aa_airlineattendant_00 jason/s_m_x_aa_barstaffformal_00 jason/s_m_x_aa_barstaffmid_00 jason/s_m_x_aa_cattlerancher_00 jason/s_m_x_aa_coastguardtacticallight_00 jason/s_m_x_aa_delistaffhealthy_00 jason/s_m_x_aa_dockworker_00 jason/s_m_x_aa_driverprivate_00 jason/s_m_x_aa_drivertrain_00 jason/s_m_x_aa_equestrianstaff_00 jason/s_m_x_aa_farmworkerdairy_00 jason/s_m_x_aa_homeslice_00 jason/s_m_x_aa_hotelstaffbellhigh_00 jason/s_m_x_aa_hotelstafffrontdeskhip_00 jason/s_m_x_aa_kitchenstaffcasual_00 jason/s_m_x_aa_lightarmoredswat_00 jason/s_m_x_aa_marinaattendantformal_00 jason/s_m_x_aa_marinastaff_00 jason/s_m_x_aa_pollodiablostaff_00 jason/s_m_x_aa_prisoner_00 jason/s_m_x_aa_privatesecurityhigh_00 jason/s_m_x_aa_privatesecurityhighend_00 jason/s_m_x_aa_shopkeeperjewelryhigh_00 jason/s_m_x_aa_shopkeeperseafoodvendor_00 jason/s_m_x_aa_shopliquor_00 jason/s_m_x_aa_shopliquorlow_00 jason/s_m_x_ab_policedispatch_00 jason/s_m_x_ab_tattoopatron_00 jason/s_m_x_di_privatesecurity_00 jason/s_m_x_ha_policeambient_00 jason/s_m_x_ha_tattoopatron_00 jason/s_m_x_kc_policeambient_00 jason/s_m_x_lc_policedispatch_00 jason/s_m_x_lx_policeambient_00 jason/s_m_x_lx_policeboat_00 jason/s_m_x_rr_tattoopatron_00 jason/s_m_x_yh_yhotelstaffhousekeeper_00 jason/sam_the_bookie jason/tub_drummer jason/wax',
    '4df17c18': 'lucia/liz_jackson lucia/out_of_towner lucia/s_f_x_aa_kitchenstaffcasual_00 lucia/s_f_x_sy_clipfade_00 lucia/s_f_x_yh_gymstaffhigh_00',
    '58af07f4': 'jason/alex jason/cass jason/dodo_steve jason/florencio jason/g_m_y_pttyoungins_01_hair3 jason/g_m_y_pttyoungins_01_hair4 jason/g_m_y_pttyoungins_01_hair6 jason/liquid_wilson jason/marcel jason/ped_aca5cb57_hair5 jason/ped_b26c2516 jason/runthagauntlet jason/shane',
    '5a9576b6': 'jason/s_m_x_sy_clipfade_00',
    '5e3fe0ce': 'lucia/a_f_x_aa_junkie_mixed_mixed_low_00 lucia/ped_0036febb lucia/ped_5a39a8a2 lucia/s_f_x_aa_baristahipstaff_00 lucia/s_f_x_ab_tattoopatron_00 lucia/s_f_x_pg_pearlhousesalon_00',
    '69e79daa': 'jason/a_m_x_aa_vagrant_mixed_mixed_low_00 jason/benedict_halifax jason/bj jason/charles_ferbrache jason/deputy_giordano jason/dirtycop_02 jason/dj_tipdollaz jason/donatello_lambrini jason/donnie jason/donnie_2 jason/g_m_m_italian_mafia_01 jason/harvey_adams jason/hotel_playboy jason/ped_32dda6e5 jason/ped_bb4b4314 jason/ped_cda3eeaa jason/ped_d7ddcad3 jason/ped_df61360d jason/phil_jr jason/s_m_x_aa_clothingshoplow_00 jason/s_m_x_aa_genmech_00 jason/s_m_x_aa_oceanariumstaffgeneral_00 jason/s_m_x_aa_parkranger_00 jason/s_m_x_aa_restaurantstaffhostcasual_00 jason/s_m_x_aa_warehouseworker_00 jason/s_m_x_bv_tacticallight_00 jason/s_m_x_ha_policedispatch_00 lucia/a_f_x_aa_golfer_sport_mixed_mid_00 lucia/andy lucia/g_f_m_polillanegra_00 lucia/ped_4388131d lucia/ped_4a6b63cd lucia/ped_76c4fd07 lucia/ped_86430633 lucia/ped_faca9bc2 lucia/petra_navarro lucia/s_f_x_aa_jewelrystorelow_00 lucia/s_f_x_aa_marinastaff_00 lucia/s_f_x_aa_yachtcrewmid_00 lucia/s_f_x_wb_policedispatch_00 lucia/s_f_y_ff_starlet_00 lucia/shanese lucia/shannon_long lucia/stefanie lucia/yvonne',
    '6b5d21de': 'jason/a_m_o_aa_tourist_swim_mixed_mid_00 jason/a_m_x_aa_genpop_casual_mixed_mid_00 jason/buddy_krever jason/marlon_clay jason/ped_079b0686 jason/ped_10306406 jason/ped_3025d62e jason/ped_33335ad2 jason/ped_441cde29 jason/ped_6b3c17eb jason/ped_af809b6f jason/ped_bb2c070c jason/ped_dff37c54 jason/s_m_x_aa_bridgeoperator_00 jason/s_m_x_aa_deliverydriverindependent_00 jason/s_m_x_aa_industrialcleaner_00 jason/s_m_x_aa_postalworker_00 jason/s_m_x_aa_shopkeeperbodega_00 jason/u_m_y_strano_01 lucia/annabelle lucia/jess lucia/ped_6d5e02e0',
    '6e624bb7': 'jason/s_m_x_aa_waitingstaffformal_00',
    '6eb6a199': 'jason/ej_billysgang jason/g_m_m_san4san_00_hair9 jason/lc_racer_06 jason/s_m_x_aa_loggingworker_00 lucia/lorena_caminos lucia/ped_1295b4b2 lucia/ped_3f4434ed lucia/ped_dd5bc00a lucia/ped_e04888e8 lucia/s_f_x_aa_alderneyjoes_00 lucia/s_f_x_aa_genmech_00 lucia/s_f_x_aa_shopkeepereris_00 lucia/s_f_x_yh_yhotelstaffconcierge_00',
    '6fce18c7': 'lucia/monalisa lucia/ped_51f29219 lucia/s_f_x_aa_restaurantstaffhostformal_00',
    '74bfad8b': 'jason/ped_495b706e jason/ped_82596c4c',
    '8f2d6608': 'jason/a_m_m_no_flushers_00 jason/a_m_o_aa_activewear_casual_mixed_mid_00 jason/a_m_o_aa_tourist_mixed_mixed_high_00 jason/a_m_x_aa_genpopredneckrural_00 jason/a_m_x_aa_golfer_sport_mixed_mid_00 jason/a_m_x_aa_trailerpark_mixed_mixed_low_00 jason/andrew_node jason/aussie jason/brian_heder jason/farmer_ronny jason/frank jason/jeff jason/jimmy_speargunguy jason/ped_0876ac55 jason/ped_0b33c9ff jason/ped_1d6fd5e6 jason/ped_4479469d jason/ped_4c7c6ea5 jason/ped_5be93524 jason/ped_b2b9c160 jason/ped_b8a99d7c jason/ped_c0a77272 jason/ped_c3f457bc jason/ped_e72fcb35 jason/pilot_pete jason/s_m_m_driver_truck_00 jason/s_m_m_yacht_staff_00 jason/s_m_x_aa_attractionstaffmaintenance_00 jason/s_m_x_aa_banktellerhigh_00 jason/s_m_x_aa_cemeterycaretaker_00 jason/s_m_x_aa_concessionstaff_00 jason/s_m_x_aa_constructionworker_00 jason/s_m_x_aa_labresearcher_00 jason/s_m_x_aa_speedwaystaffhighvis_00 jason/s_m_x_bv_policeambient_00 jason/s_m_x_kl_bartenderdive_00',
    '9ceefe09': 'jason/felixtheten jason/g_m_m_cashcity_00 jason/lc_racer_contact jason/pete_galecki jason/s_m_m_aa_bouncerhigh_00 jason/s_m_x_pg_policedispatch_00 jason/s_m_x_pg_tattoopatron_00 jason/santino jason/sweat_juicy jason/tal_bu lucia/hannah_garcia lucia/ped_4bd3ec5d lucia/s_f_x_aa_barstaffmid_00 lucia/s_f_x_aa_gymstaffhigh_00 lucia/s_f_x_aa_restaurantstafffancymid_00 lucia/s_f_y_aa_dancernine1nine_00 lucia/s_f_y_aa_dancernine1nine_00_face2 lucia/s_f_y_aa_dancernine1nine_00_face3 lucia/s_f_y_aa_dancernine1nine_00_face4 lucia/s_f_y_aa_dancernine1nine_00_face5 lucia/s_f_y_aa_dancernine1nine_00_face6 lucia/s_f_y_aa_dancernine1nine_00_face7 lucia/s_f_y_aa_dancernine1nine_00_face8',
    'a215192a': 'jason/a_m_x_aa_activewear_casual_mixed_mid_00 jason/beefslap jason/frankie_delight jason/ped_022d5f5b jason/ped_277820e4 jason/ped_27a6d9fc jason/ped_8005092e jason/ped_ce8c0887 jason/ped_e0080cd4 jason/ped_f47a1998 jason/ped_fb58ca6c jason/roman_olson jason/s_m_m_dirtycops_00 jason/s_m_x_aa_artmuseumstaff_00 jason/s_m_x_aa_banktellerlow_00 jason/s_m_x_aa_baristafranchise_00 jason/s_m_x_aa_burgershotstaff_00 jason/s_m_x_aa_chaceysstaff_00 jason/s_m_x_aa_coastguard_00 jason/s_m_x_aa_factoryworker_00 jason/s_m_x_aa_farmworkermigrant_00 jason/s_m_x_aa_hotelstafffrontdeskmid_00 jason/s_m_x_aa_lplsecurity_00 jason/s_m_x_aa_pawnshopstafflow_00 jason/s_m_x_aa_restaurantstafffancymid_00 jason/s_m_x_aa_shopkeeperclothingstorefashion_00 jason/s_m_x_aa_shopkeeperconveniencestorefranchise_00 jason/s_m_x_aa_yachtcrewmid_00 jason/s_m_x_ca_policeboat_00 jason/s_m_x_ca_tacticallight_00 jason/s_m_x_lx_policelighttactical_00 jason/s_m_x_vc_tacticallight_00 jason/s_m_x_yh_yhotelstaffrestauranthost_00 jason/s_m_y_ap_flightschool_00 jason/wade_howard jason/watchdealer lucia/ped_107e9486 lucia/ped_168e4933 lucia/ped_4ff32bad lucia/ped_9e3c6f30 lucia/ped_a09126f1 lucia/s_f_x_aa_cleaner_00 lucia/s_f_x_aa_coastguard_00 lucia/s_f_x_aa_countryclubstaff_00 lucia/s_f_x_aa_pawnshopstafflow_00 lucia/s_f_x_aa_shopkeeperartisanal_00 lucia/s_f_x_aa_shopkeeperconveniencestoremarket_00 lucia/s_f_x_aa_tacobomb_00 lucia/s_f_y_ap_flightschool_00',
    'afa8b4c2': 'lucia/a_f_o_beach_00 lucia/a_f_x_aa_genpop_casual_mixed_low_00 lucia/a_f_x_aa_hiker_casual_mixed_mid_00 lucia/a_f_x_dodos_rising_00 lucia/ali lucia/andrea lucia/belinda_harrington lucia/briana lucia/brittney_billysgang lucia/cellerica_natalie lucia/debora lucia/emelda lucia/evelyn_andrews lucia/g_f_m_kingfishers_00 lucia/g_f_y_pttyoungins_00_hair5 lucia/g_f_y_pttyoungins_01_hair4 lucia/isabella lucia/jacki lucia/janet lucia/julia_pena lucia/lc_racer_05 lucia/linda lucia/lori_heder lucia/mam_matthews lucia/mia_caminos lucia/ped_0aae87cc lucia/ped_10b9c7ce lucia/ped_2a0675b5 lucia/ped_2ce71037 lucia/ped_3ef8cce7 lucia/ped_41eda350 lucia/ped_437dbd91 lucia/ped_4489913e lucia/ped_48d6499a lucia/ped_4a167676 lucia/ped_50753f9d lucia/ped_545027de lucia/ped_55717840 lucia/ped_5dc80f88 lucia/ped_5f92f28a lucia/ped_63f6cc0d lucia/ped_6e3d29c9 lucia/ped_7dbf1ca9 lucia/ped_7e5c4925 lucia/ped_8af82fec lucia/ped_8c2fce63 lucia/ped_916360a9 lucia/ped_97dc48c7 lucia/ped_ab629359 lucia/ped_ec695f5f lucia/ped_f6283db0 lucia/ped_f84e0654 lucia/raina lucia/s_f_m_prison_guard_00 lucia/s_f_x_aa_attractionstaffzookeeper_00 lucia/s_f_x_aa_barhipsterstaff_00 lucia/s_f_x_aa_baristacuban_00 lucia/s_f_x_aa_barstaffcasual_00 lucia/s_f_x_aa_barstaffevents_00 lucia/s_f_x_aa_dockworker_00 lucia/s_f_x_aa_driverbus_00 lucia/s_f_x_aa_equestrianstaff_00 lucia/s_f_x_aa_funeralhomestaff_00 lucia/s_f_x_aa_hotelstafffrontdeskmid_00 lucia/s_f_x_aa_milkking_00 lucia/s_f_x_aa_oceanariumstaffwetsuit_00 lucia/s_f_x_aa_officeworkersecurityreception_00 lucia/s_f_x_aa_postalworker_00 lucia/s_f_x_aa_privatesecurityhighend_00 lucia/s_f_x_aa_sanitationworker_00 lucia/s_f_x_aa_securityguardbank_00 lucia/s_f_x_aa_shopkeeperthrifthip_00 lucia/s_f_x_aa_spastaff_00 lucia/s_f_x_ca_policedispatch_00 lucia/s_f_x_ct_tattoopatron_00 lucia/s_f_x_dl_restaurantstaffbeachclub_00 lucia/s_f_x_kc_policeambient_00 lucia/s_f_x_kl_policeboat_00 lucia/s_f_x_lc_policeambient_00 lucia/s_f_x_mc_policeboat_00 lucia/s_f_x_ob_gabrielwexler_00 lucia/s_f_x_pg_stripclubbarstaff_00 lucia/s_f_x_pg_stripclubdancers_00 lucia/s_f_x_pg_stripclubdancers_00_face10 lucia/s_f_x_pg_stripclubdancers_00_face11 lucia/s_f_x_pg_stripclubdancers_00_face2 lucia/s_f_x_pg_stripclubdancers_00_face3 lucia/s_f_x_pg_stripclubdancers_00_face4 lucia/s_f_x_pg_stripclubdancers_00_face5 lucia/s_f_x_pg_stripclubdancers_00_face6 lucia/s_f_x_pg_stripclubdancers_00_face7 lucia/s_f_x_pg_stripclubdancers_00_face8 lucia/s_f_x_pg_stripclubdancers_00_face9 lucia/s_f_x_rr_tattoopatron_00 lucia/s_f_x_vc_policedispatch_00 lucia/s_f_x_vd_policebike_00 lucia/s_f_x_ws_policedispatch_00 lucia/sam_billysgang lucia/yolanda',
    'afc035f6': 'lucia/g_f_m_guardia_00',
    'b8e9c6d3': 'jason/a_m_x_aa_tourist_swim_mixed_high_00 jason/beau_carson jason/donatello_assistant jason/g_m_m_fro_gasme_00 jason/ped_964be1e6 jason/ped_a91d3abc jason/s_m_x_aa_baristahipstaff_00',
    'c070c50c': 'jason/mx_organizer jason/ped_96655349 jason/ped_bf19e45a jason/s_m_x_aa_hotelstaffbellhip_00 jason/wesley_simmons lucia/a_f_x_aa_tourist_nightlife_mixed_mid_00 lucia/ped_5238feaf lucia/ped_a81f3b1f lucia/s_f_x_aa_ammunationrural_00 lucia/s_f_x_aa_chaceysstaff_00 lucia/s_f_x_aa_clothingshoplow_00 lucia/s_f_x_ha_tattoopatron_00 lucia/statewide_attorney',
    'ca00e972': 'jason/a_m_m_myways_00 jason/a_m_x_aa_hiker_casual_mixed_mid_00 jason/a_m_x_aa_mudpark_mixed_mixed_mid_00 jason/a_m_x_aa_shopping_mixed_mixed_high_00 jason/a_m_x_aa_tourist_mixed_mixed_mid_00 jason/a_m_x_dodos_rising_00 jason/alvan_west jason/anchor_bartender jason/big_mike jason/billy jason/bones jason/boobie_ike jason/cal jason/cal_2 jason/cameron jason/catfish jason/cesar_navarro jason/cisco_billysgang jason/danny jason/dardan jason/dave_ling jason/delights_bouncer jason/douche jason/dr_bill jason/freddie jason/g_m_m_cmp_ccart_00 jason/g_m_m_fro_cigar_00 jason/g_m_m_guardia_00 jason/g_m_m_polillanegra_01 jason/g_m_m_san4san_00_hair6 jason/g_m_y_pttyoungins_00_hair11 jason/g_m_y_pttyoungins_00_hair15 jason/g_m_y_pttyoungins_00_hair17 jason/g_m_y_pttyoungins_01 jason/g_m_y_pttyoungins_01_hair10 jason/g_m_y_pttyoungins_01_hair2 jason/gil_reynolds jason/homeowner jason/hotel_bartender jason/jackson_strap jason/jermaine_dukes jason/joey jason/kai jason/kenton_rees jason/lc_racer_02 jason/levi jason/li_chong jason/little_sal jason/luis jason/mattia jason/mike_jimenez jason/mo_organizer jason/nate jason/noah jason/omar_dawoud jason/ped_00ffe0a6 jason/ped_01e08696_hair5 jason/ped_08de1fab jason/ped_0d5496fe jason/ped_2bd58839 jason/ped_2d087147 jason/ped_495d9098 jason/ped_4c07198d jason/ped_50b334f0 jason/ped_55622e72 jason/ped_7c42cd4f jason/ped_89969262 jason/ped_9f75ab9a jason/ped_a0e94524 jason/ped_b5d7e354 jason/ped_ba4b05ee jason/ped_bbe363bc jason/ped_c52d4038 jason/ped_d5ba20c1 jason/ped_dc17b1f0 jason/ped_ef33320a jason/pisswasser_nein jason/porn_actor jason/rocky_chavez jason/s_m_m_dirtycops_01 jason/s_m_x_aa_airfieldoperator_00 jason/s_m_x_aa_attractionstaffzookeeper_00 jason/s_m_x_aa_banktellermid_00 jason/s_m_x_aa_coastguardboat_00 jason/s_m_x_aa_contractor_00 jason/s_m_x_aa_countryclubstaff_00 jason/s_m_x_aa_countryclubstaffmaintenance_00 jason/s_m_x_aa_deliverydriverfood_00 jason/s_m_x_aa_driverferry_00 jason/s_m_x_aa_factoryworkerskilled_00 jason/s_m_x_aa_frankswaffles_00 jason/s_m_x_aa_hankswafflesstaff_00 jason/s_m_x_aa_hotelstafffrontdeskhigh_00 jason/s_m_x_aa_jewelrystorelow_00 jason/s_m_x_aa_kitchenstaffformal_00 jason/s_m_x_aa_oceanariumstaffwetsuit_00 jason/s_m_x_aa_shopkeepercarsales_00 jason/s_m_x_aa_shopkeepercarsaleslow_00 jason/s_m_x_aa_shopkeeperthrifthip_00 jason/s_m_x_aa_tacobomb_00 jason/s_m_x_aa_utilitiesworker_00 jason/s_m_x_ab_policeboat_00 jason/s_m_x_ca_policeambient_00 jason/s_m_x_ca_tacticalheavy_00 jason/s_m_x_di_waitingstaffformal_00 jason/s_m_x_ha_kurtsbarber_00 jason/s_m_x_ha_sarasunisexsalon_00 jason/s_m_x_kc_tacticalheavy_00 jason/s_m_x_kc_tacticallight_00 jason/s_m_x_lc_tacticallight_00 jason/s_m_x_mc_policeboat_00 jason/s_m_x_mc_tacticallight_00 jason/s_m_x_ob_tattoopatron_00 jason/s_m_x_pg_firefighterstation_00 jason/s_m_x_pg_tacticallight_00 jason/s_m_x_privatesecuritybodyguard_00 jason/s_m_x_vc_policedispatch_00 jason/s_m_x_vd_policeboat_00 jason/s_m_x_vd_policedispatch_00 jason/s_m_x_vd_tacticallight_00 jason/s_m_x_yh_yhotelstaffbell_00 jason/s_m_x_yh_yhotelstaffsecurityexterior_00 jason/s_m_x_yh_yhotelstaffvaletsupervisor_00 jason/tal_dj_bd jason/tyrone_havenall jason/zeek',
    'cbb610ee': 'jason/a_m_x_aa_junkie_mixed_mixed_low_00 jason/ped_b52bf682 lucia/g_f_y_pttyoungins_00_hair6 lucia/g_f_y_pttyoungins_01_hair2 lucia/ped_a3ed903a lucia/s_f_x_ha_sarasunisexsalon_00',
    'd04280bc': 'jason/ped_4ee6e12b jason/ped_7ca26f77 jason/ped_8460fc58 lucia/g_f_m_san4san_00_hair2 lucia/mo_f_organizer lucia/ped_00973aae lucia/s_f_x_aa_hotelstaffcasual_00',
    'de12559e': 'jason/a_m_x_aa_tweaker_mixed_mixed_low_00 lucia/ped_9e7d7f90',
    'e49d6de7': 'jason/ped_e042b5c7',
    'e82dc9f9': 'jason/ped_f339bc9d jason/s_m_x_pg_stripclubdelights_00 lucia/deputy_preci lucia/ped_6b83f5f4 lucia/ped_7c70f358 lucia/ped_972a6409 lucia/s_f_x_bv_policeambient_00 lucia/s_f_x_vb_policedispatch_00 lucia/s_f_x_wb_oomph_00 lucia/scarlet_sun',
    'f1739e53': 'jason/ped_5f736995',
    'f9eb6d74': 'jason/jeremy jason/ped_000e021d jason/ped_0d14e774 jason/ped_1c11564e jason/ped_5f08afb9 jason/ped_6effcb44 jason/ped_c7df1949 jason/ped_ebe266b4 jason/pooch jason/s_m_x_aa_hotelstaffmid_00 jason/s_m_x_aa_junkyardstaffrural_00 jason/tal_dj_sj lucia/bailey lucia/bella lucia/g_f_m_finalchapter_00 lucia/hammerlady lucia/influencer_python lucia/ped_285f1e2b lucia/ped_708499aa lucia/ped_73a079d7 lucia/ped_7f22a59c lucia/ped_9a13ed3b lucia/ped_b070bbb8 lucia/ped_c79f507b lucia/ped_df548b31 lucia/pricilla_pace lucia/s_f_x_aa_pollodiablostaff_00 lucia/s_f_x_kl_barnaclebeauties_00 lucia/swamp_witch',
    'fc48b3fd': 'jason/bud jason/chris_cranford jason/erjon jason/naked_john jason/ped_11f19ca7 jason/ped_69c27d50 jason/ped_d63cb0ec jason/ped_ebb07c89 jason/ped_fcfbab00 jason/phil_cassidy jason/rob_car_salesman jason/s_m_x_aa_bouncerlow_00 jason/s_m_x_aa_delicafe_00 jason/s_m_x_aa_farmworkerrural_00 jason/s_m_x_aa_navycombat_00 jason/s_m_x_aa_wildernessranger_00 jason/s_m_x_ct_crosstowncutz_00 jason/s_m_x_kl_tattoopatron_00 jason/s_m_x_lx_policedispatch_00 jason/s_m_x_vd_policeairporttacticallight_00 jason/s_m_x_yh_gymstaffhigh_00 lucia/a_f_x_aa_activewear_sport_mixed_mid_00 lucia/a_f_x_aa_hiphop_casual_mixed_mid_00 lucia/cellerica_lauren lucia/ped_256ebabd lucia/ped_74481676 lucia/ped_a6f55436 lucia/ped_cea7ed4a lucia/ped_dabe1a27 lucia/s_f_x_aa_countryclubstaffbar_00 lucia/s_f_x_aa_emt_00 lucia/s_f_x_aa_gymstaffcasual_00 lucia/s_f_x_aa_homeslice_00 lucia/s_f_x_aa_marinaattendantformal_00 lucia/s_f_x_aa_shopkeeperfleamarket_00 lucia/s_f_x_aa_yachtcaptainmid_00 lucia/s_f_x_ab_policedispatch_00 lucia/s_f_x_ca_policeambient_00',
    'fc93c855': 'lucia/ped_b01c0fa2',
}
BEARD_SHADE = {
    '458f434e': 'a_m_x_aa_tweaker_mixed_mixed_low_00 a_m_x_aa_vagrant_mixed_mixed_low_00 amb_race_organizer beefslap benedict_halifax bjj_douchebag bret_vogel chart_bachelor chester deputy_giordano dj_pretzel g_m_m_cmp_wpnex_00 g_m_m_finalchapter_00 giorgio_gallo ian_billysgang jimmy_de_santa kenny_brewster kyle kyle_2 lc_racer_01 noah parole_officer ped_000e021d ped_03619f78 ped_1c11564e ped_224a9b68 ped_4b6ed34e ped_4ee6e12b ped_71f32b19 ped_7a64a3cf ped_b52bf682 ped_d7ddcad3 ped_df61360d ped_e8abc696 phil_jr s_m_x_aa_ammunationcity_00 s_m_x_aa_carrentalstaff_00 s_m_x_aa_countryclubstaff_00 s_m_x_aa_countryclubstaffmaintenance_00 s_m_x_aa_deliverydrivercorporate_00 s_m_x_aa_genmech_00 s_m_x_aa_hotelstaffmid_00 s_m_x_aa_hotelstaffvalet_00 s_m_x_aa_junkyardstaffrural_00 s_m_x_aa_oceanariumstaffgeneral_00 s_m_x_aa_officeworkermid_00 s_m_x_aa_parkranger_00 s_m_x_aa_restaurantstaffhostcasual_00 s_m_x_aa_shopelectronicshigh_00 s_m_x_aa_shopkeepereris_00 s_m_x_aa_waitingstaffformal_00 s_m_x_aa_warehouseworker_00 s_m_x_aa_yachtcrewmid_00 s_m_y_aa_attractionsstaff_00 s_m_y_ap_flightschool_00',
    '60f85e8e': 'a_m_m_no_flushers_00 a_m_o_aa_tourist_swim_mixed_high_00 a_m_o_aa_tourist_swim_mixed_mid_00 a_m_x_aa_genpop_casual_mixed_mid_00 a_m_x_aa_genpopredneckrural_00 a_m_x_aa_golfer_sport_mixed_mid_00 a_m_x_aa_mudpark_casual_heavy_mid_00 a_m_x_aa_trailerpark_mixed_mixed_low_00 aussie brian_bradley brian_heder chester_fuller dr_merle dr_ray_dangelo frank g_m_m_kingfishers_00 jason_old jeff jimmy_speargunguy marlon_clay ped_079b0686 ped_0876ac55 ped_10306406 ped_18a6a9b5 ped_1d6fd5e6 ped_33335ad2 ped_337207c9 ped_4479469d ped_4c034b61 ped_62912cd9 ped_62e3ca83 ped_898f6434 ped_a701323b ped_af809b6f ped_bb2c070c ped_c18aae40 ped_c3f457bc ped_d5ba20c1 ped_dff37c54 ped_e72fcb35 ped_eacfa031 ped_fc242d69 pilot_pete pool_shark s_m_x_aa_airboatdriver_00 s_m_x_aa_attractionstaffmaintenance_00 s_m_x_aa_banktellerhigh_00 s_m_x_aa_bridgeoperator_00 s_m_x_aa_carwashstaff_00 s_m_x_aa_concessionstaff_00 s_m_x_aa_constructionworker_00 s_m_x_aa_municipalworkerservice_00 s_m_x_aa_mutandis_agents_00 s_m_x_aa_postalworker_00 s_m_x_aa_scrapyardstaff_00 s_m_x_kl_bartenderdive_00 u_m_y_strano_01',
    '7e926c2d': 'a_m_x_aa_activewear_casual_mixed_mid_00 bud cameron carter_abbott charles_ferbrache chris_cranford donatello_assistant donatello_lambrini donnie donnie_2 douche ej_billysgang fire_marshal g_m_m_cmp_cmush_00 g_m_m_fro_gasme_00 g_m_m_san4san_00_hair9 gil_reynolds joey justin_tipman kai lc_racer_02 lc_racer_06 naked_john ped_022d5f5b ped_15b2dbc1 ped_277820e4 ped_4164f940 ped_69c27d50 ped_6b3c17eb ped_a91d3abc ped_c265cce6 ped_d8f1f85a ped_ebe266b4 ped_f47a1998 ped_f8c90391 pete_galecki roman_olson s_m_x_aa_baristahipstaff_00 s_m_x_aa_bouncerlow_00 s_m_x_aa_burgershotstaff_00 s_m_x_aa_coastguard_00 s_m_x_aa_factoryworker_00 s_m_x_aa_farmworkermigrant_00 s_m_x_aa_farmworkerrural_00 s_m_x_aa_gasstation_00 s_m_x_aa_hotelstaffbellhip_00 s_m_x_aa_loggingworker_00 s_m_x_aa_lplsecurity_00 s_m_x_aa_navycombat_00 s_m_x_aa_pawnshopstafflow_00 s_m_x_aa_restaurantstafffancymid_00 s_m_x_aa_shopkeeperclothingstorefashion_00 s_m_x_ca_policeboat_00 s_m_x_ca_tacticallight_00 s_m_x_ct_crosstowncutz_00 s_m_x_ha_policedispatch_00 s_m_x_kl_policeboat_00 s_m_x_lx_policedispatch_00 s_m_x_lx_policelighttactical_00 s_m_x_vb_tacticallight_00 s_m_x_yh_gymstaffhigh_00 s_m_x_yh_yhotelstafffrontdesk_00 sweat_juicy thiago tyrone_russo',
    '83aa2aea': 'a_m_x_aa_genpop_casual_mixed_low_00 a_m_x_aa_mudpark_mixed_mixed_mid_00 a_m_x_aa_shopping_mixed_mixed_high_00 a_m_x_aa_tourist_casual_mixed_low_00 a_m_x_aa_tourist_nightlife_mixed_mid_00 a_m_y_aa_hiphop_casual_mixed_mid_00 abel andres_deleon arlo_williams bar_dancer bert big_mike billy boobie_ike cal cal_2 catfish cesar_navarro chart_bestman cisco_billysgang dante_fresh dardan delights_bartender delights_bouncer delights_dj dimensional_jumper dirtycop_02 dj_sj_manager dj_tipdollaz dodo_steve doug dr_bill dumpster floyd_martin frankie_delight freddie g_m_m_cmp_indwg_00 g_m_m_cmp_narbr_00 g_m_m_fro_exotc_00 g_m_m_guardia_00 g_m_m_polillanegra_00 g_m_m_san4san_00_hair6 g_m_y_pttyoungins_00_hair15 g_m_y_pttyoungins_00_hair18 g_m_y_pttyoungins_00_hair8 hank hollow_earther hotel_bartender jermaine_dukes joe_lannuzzi jose_bermudez judd_beavan kenton_rees lc_racer_03 lc_racer_contact levi little_sal manny_muscles mason_hughes mattia mo_organizer mx_organizer nate nolan_crockett ped_00ffe0a6 ped_01e08696_hair5 ped_06376b54 ped_072b1f6b ped_08de1fab ped_0d5496fe ped_1b96132f ped_22fd0547 ped_243d0ffa ped_2bd58839 ped_2d087147 ped_371ffc2e ped_372a61a9 ped_3d0ccfc6 ped_495d9098 ped_4c07198d ped_4f829238 ped_4fa65625 ped_50b334f0 ped_52b8f360 ped_5351367f ped_5d821384 ped_5e4c4972 ped_5f736995 ped_630203b1 ped_675e0d91 ped_7c42cd4f ped_82596c4c ped_8de2fccb ped_964be1e6 ped_9f75ab9a ped_a0159619 ped_a0e94524 ped_a7d5feff ped_b90cbcb5 ped_ba4b05ee ped_bbe363bc ped_bc33da3d ped_bf19e45a ped_c52d4038 ped_c9124e8b ped_cc7e6c12 ped_e47ec450 ped_e821bbdc ped_f188a014 ped_f339bc9d ped_fcf0b8c7 ped_fcfbab00 percy porn_actor randy_kozlov rob_car_salesman s_m_x_aa_airplanepilot_00 s_m_x_aa_armoredtruckdriver_00 s_m_x_aa_attractionstaffzookeeper_00 s_m_x_aa_barhipsterstaff_00 s_m_x_aa_cellericatenders_00 s_m_x_aa_constructionsupervisor_00 s_m_x_aa_contractor_00 s_m_x_aa_delicafe_00 s_m_x_aa_deliverydriverindependent_00 s_m_x_aa_driverferry_00 s_m_x_aa_factoryworkerskilled_00 s_m_x_aa_fleecabankteller_00 s_m_x_aa_genmechanic_00 s_m_x_aa_gymstaffcasual_00 s_m_x_aa_oceanariumstaffwetsuit_00 s_m_x_aa_pawnshopstaffmid_00 s_m_x_aa_photographer_00 s_m_x_aa_securityguard_00 s_m_x_aa_shootingrangeworker_00 s_m_x_aa_shopkeeperartisanal_00 s_m_x_aa_shopkeepercarsaleslow_00 s_m_x_aa_shopkeeperthrifthip_00 s_m_x_aa_tacobomb_00 s_m_x_aa_utilitiesworker_00 s_m_x_aa_yachtcaptainmid_00 s_m_x_dt_tattoopatron_00 s_m_x_ha_kurtsbarber_00 s_m_x_kc_policeboat_00 s_m_x_kc_tacticalheavy_00 s_m_x_kc_tacticallight_00 s_m_x_kl_musicianrock_00 s_m_x_lc_tacticallight_00 s_m_x_pg_firefighterstation_00 s_m_x_pg_policeambient_00 s_m_x_pg_tacticallight_00 s_m_x_vb_policebike_00 s_m_x_vc_policebike_00 s_m_x_vd_policebike_00 s_m_x_wb_oomph_00 s_m_x_wb_policedispatch_00 s_m_x_yh_yhotelstaffbell_00 s_m_x_yh_yhotelstaffconcierge_00 s_m_x_yh_yhotelstaffsecurityexterior_00 s_m_x_yh_yhotelstaffvalet_00 sam_the_bookie santino sparky sprunk_worker tal_dj_bd vinny_capsik wade_howard wesley_simmons wyman zeek',
    '922b201d': 'a_m_x_aa_activewear_casual_mixed_low_00 a_m_x_aa_activewear_sport_mixed_mid_00 a_m_x_aa_hiphop_nightlife_mixed_mid_00 a_m_x_aa_vicecityphony_sports_mixed_mid_00 a_m_y_aa_genpop_casual_mixed_mid_00 a_m_y_aa_tourist_casual_mixed_mid_00 abe_gonzales alex anchor_bartender bar_aviator2 beau_carson beelzebub benicio_banda bledar boobie_driver burim bush castro construction_boss cordite_brown cuban_shopkeeper danny dealergoon_joe diego_lamora dook drequan dunk dwnply dylan_mac elonzo emilio_rayos erjon ernesto facetat felipe florencio francisco g_m_m_cashcity_00 g_m_m_cmp_chop_00 g_m_m_cmp_ectsy_00 g_m_m_cmp_grlab_00 g_m_m_coa_cartel_00 g_m_m_fap_02 g_m_m_italian_mafia_02 g_m_m_m7mara_00 g_m_m_m7mara_01 g_m_m_penthouse_security_00 g_m_m_penthouse_security_01 g_m_m_polillanegra_01 g_m_m_san4san_00 g_m_m_san4san_00_hair10 g_m_m_san4san_00_hair11 g_m_m_san4san_00_hair12 g_m_m_san4san_00_hair13 g_m_m_san4san_00_hair14 g_m_m_san4san_00_hair15 g_m_m_san4san_00_hair16 g_m_m_san4san_00_hair2 g_m_m_san4san_00_hair4 g_m_m_san4san_00_hair5 g_m_m_san4san_00_hair7 g_m_m_san4san_00_hair8 g_m_y_pttyoungins_00 g_m_y_pttyoungins_00_hair10 g_m_y_pttyoungins_00_hair12 g_m_y_pttyoungins_00_hair13 g_m_y_pttyoungins_00_hair2 g_m_y_pttyoungins_00_hair3 g_m_y_pttyoungins_00_hair4 g_m_y_pttyoungins_00_hair7 g_m_y_pttyoungins_00_hair9 g_m_y_pttyoungins_01_hair4 g_m_y_pttyoungins_01_hair8 gabriel geraldo_garcia gustavo_herrera hector_bookie herbert_watson homeowner hotel_squatter jalen_wang jeremy jerry_turner kamal karim kd kordell liquid_wilson lucia_dad lucias_uncle luis maleek_rivers manuel marcel marco mario_the_dancer marv_carpenter mendez moses_watkins ped_004d9988 ped_01e08696_hair2 ped_01e08696_hair3 ped_01e08696_hair4 ped_072bee4e ped_0d14e774 ped_1bb2c039 ped_264ce4e4 ped_31402f63 ped_31672422 ped_381f4e66 ped_4e03822f ped_674a72cb ped_6e6450cd ped_701458ca ped_710c16ae ped_823fc422 ped_a18d5168 ped_a53fd03e ped_aca5cb57_hair2 ped_aca5cb57_hair3 ped_aca5cb57_hair4 ped_aca5cb57_hair5 ped_aca5cb57_hair6 ped_aca5cb57_hair7 ped_ad9f52e4 ped_af350d4e ped_b5d7e354 ped_b8ab46c4 ped_c5574372 ped_c6951a9f ped_cef235b2 ped_d727ce2f ped_d740c82f ped_e042b5c7 ped_e4661427 ped_f80fe78c ped_ff9878a6 pooch raul raul_2 raymond ricky_miller roscoe royce runthagauntlet s4s_artist_01 s4s_artist_03 s4s_artist_04 s_m_m_aa_bouncerhigh_00 s_m_m_driver_truck_00 s_m_x_aa_artmuseumstaff_00 s_m_x_aa_barstaffmid_00 s_m_x_aa_cattlerancher_00 s_m_x_aa_cemeterycaretaker_00 s_m_x_aa_clubdj_00 s_m_x_aa_coastguardtacticallight_00 s_m_x_aa_countryclubstaffbar_00 s_m_x_aa_delistaffhealthy_00 s_m_x_aa_dockworker_00 s_m_x_aa_driverbus_00 s_m_x_aa_drivertrain_00 s_m_x_aa_farmworkerdairy_00 s_m_x_aa_foodtruckstaff_00 s_m_x_aa_hankswafflesstaff_00 s_m_x_aa_helipadoperator_00 s_m_x_aa_homeslice_00 s_m_x_aa_hotelstaffcasual_00 s_m_x_aa_hotelstafffrontdesklow_00 s_m_x_aa_kitchenstaffcasual_00 s_m_x_aa_kitchenstaffformal_00 s_m_x_aa_marinastaff_00 s_m_x_aa_operatorferry_00 s_m_x_aa_pollodiablostaff_00 s_m_x_aa_prisoner_00 s_m_x_aa_privatesecurityhigh_00 s_m_x_aa_sanitationworker_00 s_m_x_aa_securityguardzoo_00 s_m_x_aa_shopkeeperclothinghigh_00 s_m_x_aa_shopkeeperclothingmid_00 s_m_x_aa_shopkeeperseafoodvendor_00 s_m_x_aa_shopkeepershoestaffmall_00 s_m_x_aa_shopliquor_00 s_m_x_aa_speedwaystaffhighvis_00 s_m_x_ab_policedispatch_00 s_m_x_ab_tattoopatron_00 s_m_x_bv_policeambient_00 s_m_x_cellerica_security_01 s_m_x_ct_tattoopatron_00 s_m_x_di_privatesecurity_00 s_m_x_ha_policeambient_00 s_m_x_ha_tattoopatron_00 s_m_x_kl_barnaclebeauties_00 s_m_x_lc_policeboat_00 s_m_x_lc_salonparez_00 s_m_x_lc_salonperez_00 s_m_x_lc_tattoopatron_00 s_m_x_lx_policeambient_00 s_m_x_lx_policeboat_00 s_m_x_mc_tacticallight_00 s_m_x_ob_tattoopatron_00 s_m_x_pg_policedispatch_00 s_m_x_privatesecuritybodyguard_00 s_m_x_rr_salonbelle_00 s_m_x_rr_tattoopatron_00 s_m_x_vb_policeambient_00 s_m_x_vd_policeboat_00 s_m_x_vd_policedispatch_00 s_m_x_vd_tacticallight_00 s_m_x_wb_policeambient_00 s_m_x_yh_yhotelstaffhousekeeper_00 savon shane skinny tal_dj_sj theimmigrator theo tub_drummer tyler tyrone_havenall vypertec wax y_valet_svr yago_jimenez yasmani_cabrera',
}
BEARDS = '017dfa7f 0796bbb2 0c731452 1d96924a 2baef245 3dba822c 454c4b0e 4c708afc 4f19ea69 5cba2feb 5f0f249f 646486f0 6e41ce9e 6ee45707 70bd621e 7691e9ba 7865fa98 84306e5f 8591ffc8 96434829 ba503de7 c51ade75 cd7831f0 d7a7c922 e5e6367d e6cde76e eb824c42 ec4bd2de ed24a192 f50e97a8 f859b0c3 ff9a373b'
OWN_SHADES = (
    '0edb6130 0f5a6f23 1589d1b8 1849ac10 1a3985c4 1cc75f67 1da64227 20c79673 223e94e7 25a6a478 2610cc2d 2a47de63 2df8576d 308d35fe '
    '31726cd6 34978b80 36d28c41 38667aa0 38e0f1cd 391fc25f 42f5a770 45225f28 465e2f0d 4ad582bc 4b5696b8 4b7c1460 4b81ed1d 4e3472a2 '
    '51d3c597 52e0faa5 58493b33 58ee7555 5ca9cc17 5cfdba06 5d43dcd8 5d788b10 5e3feadc 5f9c6128 62cf44c4 6450ef5d 65e69be0 663d49e2 '
    '6701f054 6fb62f8b 6fba6947 74aa0218 76463c9f 7cb02d78 7cf7e4d7 7d421a7b 7f1708d2 873b7657 88d51887 8975fffc 94f06db8 9a1ed62c '
    '9a4ebb7a 9a9e055a 9d70208c 9d80c5a5 a660ad78 a8f64e35 ab416126 ab69479f ac1013aa ad5d8095 b0bb1a7c b2ee85d3 b3bfc92f b5256ed9 '
    'b5db584b b698f2b5 c18dbc21 c439a869 c45d0502 c47d7538 c658913f ca713fce cf62d2dc d66b4ccc d7a20425 d8813590 dc2633ca dc928f64 '
    'dca48b1a dd9aa7cd dfc13f8f e45f6f64 e57251c0 e6fd66bd e763a3a8 e9cb5824 eb762d2b ee0c5860 ef374419 f0a2b554 f1b28a0a f34625b2 '
    'f9bfc9be fd11ce32 '
)
ROW = {
    'lucia/mandy': '18661102',
    'lucia/nicole': '09002d44',
    'lucia/tal_sr': '6fce18c7',
    'lucia/valentina': '18661102',
    'lucia/vicki': '18661102',
}
STORY = 'andrew_node dirtycop_02 ernesto fire_marshal hannah_garcia homeowner janet joey kyle lc_racer_02 out_of_towner tal_sk the_destroyer the_president tyler tyrone_havenall yago_jimenez zeek'
MONSTER = ('jason/kyle_monster', 'jason/beelzebub', 'jason/the_destroyer', 'lucia/firewitch', 'lucia/swamp_witch')
ROLES = {
    'brows': '04575e64 06633054 0721e081 0e44a60a 350d3a44 3dba822c 63c9746f 71fbad18 77eba192 97901d39 a48ea7d8 bb2786a7 bfa22839 c768ba2d d151e3d2 e2732b43 eb824c42 ec4bd2de ec5416fc ec60a18c f6da3b55 f7ca2b30 f9130397 ff9e767f',
    'complexion': '1767e5a2 1e7699ab 4c937e3f 4e81771e 6177ca19 6a1c3404 6e06857a 7758edc8 8ffe3be2 933fd304 93d0e322 b3356f65 beaa1b40 c132b33b ca16960a fd01eee1',
    'decal': '1b951e9f 2aca29e9 3ed8608a 4d39bc7a 5467cf35 611a180b 622de3b0 83129b21 99d990c6 b654e5b7 cbc16c0c e8856e5a f00b10a5 f63fb47b',
    'eyes': '057f4685 08ffa2ad 09bb6d05 1d94ca9b 4489cea8 5021a2f8 5ef19adc 650087e2 8441b308 be9c5c71 d21b593d eb26c6d8 ed1a0b03 f0c84cd6',
    'feet': '14a61829 3c8adc48 8335c310 8d18710e d82f469a fc5e3fda',
    'hair': '1c5c7524 2e16be43 4b6daa84 cb112b33',
    'haircolour': '79c17acd b6081ff9 cc88212f f2c5af7f',
    'hands': '0bbc1d89 25c1121d 4c7d69cb a2423246 e204425c f16efb35',
    'head': '1199b365 13c0ccc2 1da1d2dc 444c127a 4c78aa5b 7ad74ac5 7e86de08 8ea403e8 9088bfe8 96462438 c0563895 cfa7d3c1 d1f89b0b d9dc5a4d e45e41dd e872dd1b f3c2a975 f74cf496 fa69cb5e fa731f2a fe28ca9f',
    'lashes': '1d5a87d9 c03ab001',
    'overlay': '2d21998a 4f132716 6e322ee4 74733588 7764a5aa 95326503 a4933eb8 a50c87dc b2697397 b273c8b0 c2e4d73b e19c2c7e fdcb937a',
    'shape': '196e5d31 4ef9a073 81a970bc 81bc2ed9 866e8e2e ccc2359f d179e3b2',
    'tattoo': '038aa37c 07facf5b 10a25d66 18ead98c 218636e4 248de582 2504cb69 259646e4 2f1b9ce7 304dbed3 333f7041 3360e279 3937e191 39ea9a83 3e3cbbde 41973f4f 46a98246 47d6e07b 4977cf10 4a23093d 560c7c0e 58ed26d1 5dd6e37b 608d1929 63cae3f7 649dec00 699e8f41 69c08029 734f5a71 7678a921 7b8d470f 8615fffe 86397888 87594e1a 8cb18d39 9256840d 9dc8b1b3 9eddda1c 9fe0e615 a18db6f1 a3e50731 a5c67adc b33adb6b c1f078d6 d63148ca d86bd72a e3acef9d e5899b0a e7bbf61b ed6a773c f10a850f f25d0121 f8ae6668 fa40f036',
    'teeth': '7e7874b5',
}
OLD_HEADS = {'4c78aa5b': 'donnie', '6b6445d2': 'the_destroyer', 'a737b6f9': 's_m_x_lc_policeboat_00'}
COLOURS = {
    'beard': '00236874 064541a8 09df3d80 09e06c7a 0a6b8cf1 0b0f99bf 0b1f610d 0dd7d3d0 0e871524 17d9d975 18dae6d3 1b8faf37 1c3fb099 1d123324 253b45b4 258cf4db 31b2ff14 357be307 38a56e04 3b586fb0 42770a48 4ade7de9 4e2e16f1 4f842a45 53b24afb 589b1de2 5b204000 5c55e5c7 5c92b3ba 5e39e634 66072461 6ca588c4 728ed22e 74d2eeff 782de874 7cab28cf 80428c99 8674f995 86a7188e 8bbd4049 8e80cc7a 91440f9c 91a82f64 91cc472e 94693412 993de1f4 9cbf4241 9f0d9679 a0f8c74e a147389e aaea8551 ad532c3b aeea6331 b431271b b5617cb0 b5e47121 b99e78ba bf271283 c38d5f6c c421bd5e cffc053e d070f933 d109b648 d68dbb53 d6d0a8e0 dab2c99a dab963cb de14a44f df1cb73a df818bb1 e19e46dd e408d649 e8958cc3 e9d9785f ec706d15 ee6d4508 f0c8e532 f2be73b4 f432f474',
    'brows': '018ec847 01ea0af3 0499ff16 07f67d0d 0a2d00a2 0cd3e9f2 0cd5a0ca 103632d5 10beeacc 11f89115 1c74c008 1d56e8f0 1f161e46 23713406 25931df4 30784b52 349aefe7 465593c9 534012c7 55d37bfc 5ebecc80 6afda650 6d7f2365 75fadfc4 776b20b8 7d4943df 8b8a0134 90fbea5e 9140d9c9 91aa6ca1 920371d7 928cc706 9b3f4a48 9e10814c a5a47d2a a7469c61 a879c4c1 a8faa208 abbca85f afe324f1 b49a5d2b b564389c b67c3648 b76f02a7 bd591c96 bdbfef4d bfe1f9ff c0ac8cfa c817c2d6 c981a6cc cb53c6fb cde06bd3 d8d1b8a2 d9586304 d9d2d589 dba8f0c3 de61ef6a dfbb0f94 e5065dd5 e6c4820c e707d4c2 e75593d5 ea945c27 ee5e63bb ef4eaee8 ef9e8f90 f071da50 f2c5af7f f668d9f2 f81e24bf fd024a4f fdb02bb3',
    'hair': '02f45b60 0edb6130 0f5a6f23 1589d1b8 1849ac10 18661102 1a3985c4 1cc75f67 1da64227 20c79673 223e94e7 22d3d80e 25a6a478 2610cc2d 2a47de63 2df8576d 2e1280d4 308d35fe 31726cd6 34978b80 36d28c41 38667aa0 38e0f1cd 391fc25f 42f5a770 45225f28 465e2f0d 4ad582bc 4b5696b8 4b7c1460 4b81ed1d 4df17c18 4e3472a2 51d3c597 52e0faa5 58493b33 58ee7555 5ca9cc17 5cfdba06 5d43dcd8 5d788b10 5e3feadc 5f9c6128 62cf44c4 6450ef5d 65e69be0 663d49e2 6701f054 69e79daa 6eb6a199 6fb62f8b 6fba6947 6fce18c7 74aa0218 76463c9f 7cb02d78 7cf7e4d7 7d421a7b 7f1708d2 873b7657 88d51887 8975fffc 94f06db8 9a1ed62c 9a4ebb7a 9a9e055a 9ceefe09 9d70208c 9d80c5a5 a660ad78 a8f64e35 ab416126 ab69479f ac1013aa ad5d8095 afa8b4c2 b0bb1a7c b2ee85d3 b3bfc92f b5256ed9 b5db584b b698f2b5 c18dbc21 c439a869 c45d0502 c47d7538 c658913f ca00e972 ca713fce cf62d2dc d04280bc d66b4ccc d7a20425 d8813590 dc2633ca dc928f64 dca48b1a dd9aa7cd dfc13f8f e45f6f64 e57251c0 e6fd66bd e763a3a8 e9cb5824 eb762d2b ee0c5860 ef374419 f0a2b554 f1739e53 f1b28a0a f34625b2 f9bfc9be fc48b3fd fd11ce32',
    'lashes': '076fa456 72c83830',
}
DRAW_SHA = {
    '0014ef91': '70e6c9bb21150cbd509ad25c30f28045af52c39bc90dbcc272dbbc0ef624879d',
    '038aa37c': '25ccdb74f093aa3c9a196e8591c07d1ef1416732b0e3ee021183cfc886928dae',
    '04575e64': 'a0c6e13621e1234a10b5d08fe0fd354e73e664347255b380e5b8e626efb65ff6',
    '053530ba': '8a8ed7590e147a09319283decfda1976665842af6c796799d67df396f7930757',
    '057f4685': '11435f51db7ddbbea73d00350d31ca688ee5ceabc080c47684de48473fa0ab90',
    '06633054': '48aa11a95bd54143e82f3af5171657beee1899ce7b01866f07ab46a6972bd383',
    '0721e081': 'd723ad276b7763df6eeffc5f991e82574bc192541c509f7fde20ca45eeae5150',
    '07facf5b': 'b0f74aa9ea69c00f1787f94d1eb9e86e11282fc2cbd560ed33970b069fb771f5',
    '08ffa2ad': '06378094a23b4c34ac7ce2f0b4e5485dc72f0d4d36f7effccaff32a55be5b80e',
    '097845b9': 'e261bee52df4c6a764bc43a5c954c40e65e1bbcf9f37b77aad6f98c104c061ba',
    '09bb6d05': 'ebe7c36607205dc351f070884b998673a45775b523130f0a5701f8bc29ef1071',
    '09f214a3': '0827582ecc1fef9b4a6bf15f096976e7a9d0a9acc684dbb59a2d69095480d5b1',
    '0bbc1d89': '22bdacbe2a6adf70d58eba4ede44f6df8fc810d93314c7d846ce08455acfe27b',
    '0cd814ef': '3710199b2d049746e6820dbf9d394ded4c15a78c7c8da454e7dca8f4273615c3',
    '0e44a60a': '124b0806d6044c27fd219d40d95ca4217b38df185b287364e560b8560a7443a7',
    '1199b365': '4d690a6c7a886fbe4992c9981bf43eb3ef999c5cf1037a09db7ff78dd0ae8736',
    '139cca0e': 'b1d0a720ec75323d82aadf84dacc80b58325c437f87509a97501572705a2db88',
    '13c0ccc2': 'c91de21603969858f5277996eaa5569652c6c04ce507af66e0534d94dd4bc983',
    '14a61829': 'acb117bf1fc7f588a4e570a1a2748b93f0b3e8cf2d3a326760185597294c8d77',
    '159e61f4': '36a4cbcb16b03b6f5f95a6dc4476da44c338dfc3e65fe8a43c4ebd4d96a0d1ef',
    '170f2941': 'f678f7fa389d7ed585617b68dc60d0c0b35d21a334cc30dd2541de783762ac38',
    '188790af': '4c7ac7ab40d880fb7b44abe14233db3749e6abd1897e2885c50051c7636a9b6c',
    '18ead98c': 'ad54a467021dd89eb121864780419379cdba8665c8d10f5592c6165edf9136fd',
    '1b4cda3d': '98d6dbf793b09e0ded941a47d1c1ec8fde176c3d6e57523de074068893be6f34',
    '1c5c7524': 'f96f0a79874b038a023708ca462499bf9ea11b6848b1124273f6d0eb924b1a9f',
    '1c9d4d0d': '2e6e0540fb969feb0da3aee9eeff35f022da8ae9c36de3930180a11364843277',
    '1d5a87d9': '3fdb685754bacc9fed01334df099e91a8294be64cc3a4cbd6b7de6d038e5c28b',
    '1d94ca9b': '87d8595d685446a53755651191fb6e8fe4be2c890374d5ec3f09b2956bc66429',
    '1da1d2dc': '3d1f47466a1098be969b77e90ab85e5525200da68c8d57988a8efd35a91644b5',
    '218636e4': '073a2f17efeb6ab4b7f0d574a8beddc45a830dc88d0707c4ed17ab8cbe0ec85c',
    '248de582': 'b1877f7ed2d0859fe083c95415ed49c4f2199e83df43fa81a92aacc4d59ab7ca',
    '2504cb69': '277ead4d317a3f9f176e56e0eb0736f1788f19ee10bfea6f95eacc47996d4529',
    '259646e4': 'ddd8b4653d1caa1621d1af83570ddd27b8f19dddc4a672afe5224716a2729dd0',
    '25c1121d': 'a553439ad152f2d31720cb15151db43448d09b93e84ab3804694037e1900d913',
    '2a7e5836': 'a9442edbf814ebfed4039cdead721a64e12425f9b64bd12ad6d0e09adac067e7',
    '2c1038ee': '3fd8f3cd8787e48ec6b58b502f6453bb0a17137944987737cd87090a7816fbec',
    '2e16be43': '7d2dcb8d5ce71f2921dbd1baa7f6902f0d254ac5682e0d5e8c3636de3c288218',
    '303c9d94': '84fdcab3bdd1d9884997efa46b48666982cb4213d13385efc2d2f46aa10b314c',
    '304dbed3': 'a8fd4767f7f2d69c5001c65d1a2fa515ab941a4040a37c3f3a319f00c951156e',
    '333f7041': 'e804bb637e32eca09466593fe50cc7f981f1f362907ee6ec8a0202e876f45e05',
    '350d3a44': '09be7fc269238103cd6dd2c7ba76894d73b795dfc6be1f9499feea1d5c2a8b19',
    '3782daeb': '8d341fa1b41a366a847aaa6b2669817d9805e5678b32365a161db919096e2eab',
    '3937e191': '8170be8c181e95fe2e24bf6dd169ab0ea4b9dc6dfc6ca6c5e2fdfbeda5c1caec',
    '39ea9a83': '8ba089c399d60682340fbca2ed8fcef9d06bc828648906636c0985220da03330',
    '3c8adc48': '87cb2c3ebe9e6d5715f5d045fee64de585295493bd9ce4af9259ef02780ead1b',
    '3dba822c': '2f4b6de655994314dc1e4df4bf50af8c7d79ee5bb8ecf868e2d3e66a85a427bf',
    '3e3cbbde': 'dd97f003e471ac6ca4dd021dcd93e822946215091f9ebe8ae010349b8c69b016',
    '414053b2': '5f7562c5cb2492fb9829a047fe261f3a0bae3a55c8e53f41eee994dbd5295936',
    '41973f4f': 'd052d8f0e2e6440b6f532b5740de18f938fbdec5f73cfdab1109101b8d649a15',
    '444c127a': 'e84a6a0d8d1552cba1b8b51526f820583cd66666a0cc0f7c1698177bb3d4a1e1',
    '4489cea8': 'ecfd6ee99d6663fce8be4566f1a03212faf2dc41d1ef2065b7e7bfb2ab75a0f3',
    '46a98246': '95081382078d33de0e840576963eb62c8b089ac0954fee5b1f6ba36818208552',
    '46bd5fa0': '8d69fdf29036d92e7d963208da6904595c6feb1330b7459cd680f9301268abaa',
    '47d6e07b': '94357b482f205fbded5f78584a4c0fdda0f7f6bafb3b3fbec91ca2c32745ecaa',
    '47fc6399': 'd7a3939d1225bc63d798bc2c33c38564d58f4ac6b4c61eefa4c8381466f79639',
    '48924fce': '9abb256ad370989c222d83eb96251108ca93eaba8ed1bf2d90c27780a58b0701',
    '490f31e7': 'e0d8829e5b970f8f4303441d3d9fe4c78a3570d322a3690386ab5a90dd6162dd',
    '4977cf10': 'dc465bcbd4065d52fc30155cc514dc7ce4e7e794626123632a14454af9967b25',
    '4a23093d': '43be302703eb030df8fd4eb31d99f335822a08fc81d20be7b97cb7709e46b1ad',
    '4b6daa84': '65185770605ce4a34e0e3c1d1bdbfddf6f483db04f0061bfe87b4851f65e37d9',
    '4bc4fc16': '6e0b96a9d3f142a9047d06455a2c77507ae8a50f1fb9c5f131c3cb6ce3ddb5b9',
    '4c78aa5b': '9b94397beebc0c1a77b3f01931d352768cdad7172185dd234e794f0dc7cd267e',
    '4c7d69cb': '9b014cb689d99cb5b949d5b6a4beeabb2030c061f706c6abb21c5ae2586f712f',
    '4ede6da6': '28032f83e5f4c441f175b2e8d0b266c72b0953fddd641b87ea6c4308658c24e2',
    '4ff20872': '6fdb43cd6eda8f59aa153cf71b6fce4c81d03d1ace482830de4d9a94b1ed1986',
    '5021a2f8': 'c9f83a9ff3df8e390b31b8593b391b853cb85293b204c3d3a90edd6978edccae',
    '5047add3': '17631003c2d5c424c886b1b89dd1c9915f2b3907da362a1165b7253450007cc1',
    '560c7c0e': 'c3632fb6ddbd55c846f941d3ba930c8cae96c2eee19457b55fc3196eebd4fc37',
    '57067cb1': '0e64ebb9091a2b3e958babf85585d2c163f8759b4e8f89aeb3899fbe3e9208dd',
    '57e3bfa9': '22511118338a34eac8953e63c0cd37ff50a502b94dc918ebf5ed37619a63debb',
    '58da3599': '49706a12bb17688181cc0c17507752884c02b170e382e439ce6b38fa6ee087b1',
    '5dd6e37b': '0146bed787036fb59579cfec2b703120181faa5b428aca824f41463df16798a5',
    '5ddba06f': '56113342dd13e466626d4551b9498d275188e346af6716930ba8ec6883beb28b',
    '5ef19adc': 'e4f784ef3e95955bd0bd5a233a66df6949ad551e244627c1c0d32bd1932823dd',
    '608d1929': '0595d3397342c7374a7d8a20a9a9a8511f58397793f83fdfb6ba6c910827a08d',
    '63c9746f': 'd3df865c428cca17a836270f478b12afb334dd6eacc407cdc06e0181ba3ecb8c',
    '63cae3f7': '51d051c3bffde3c3965c75e3528cbc09403a6a829d7915378a25f354fd8893f0',
    '649dec00': '64b7cc06f02367711132cd441e12040d3c99c67bab6a2808e2b5696a9458f6ee',
    '650087e2': '09aa762e9c9fbb576c65632fd771542dd932906d99a3afac6e815b05ad5b46c1',
    '699e8f41': '3c2a2658981f3f9d1c50f51b0b987e2d2e33bf7136f9ccb78f1b1b37ca4c1d85',
    '69c08029': 'df29886d1797719adcefe21fc0c75dfcd1aab9e3bfd8c003c100b6790e7ffc77',
    '6a7e83a8': 'e4828e3bff3d70958ca798c9c58753ddc01b01c2d6208ff7d819826f57179dd1',
    '6a98c1cb': '2758526e77e99c434010accac0f2667772865cbb6f9e478c7c1349ea6fe42f58',
    '71dd78b8': 'ba5ba5b89b035ac64fb845e07d37361f198000bed178b65270417d8eeee65508',
    '71fbad18': '843a95b82e46eaf5356af4b0df628d4a494b1eaf6444f29a2ef1047f62b427bd',
    '734f5a71': '04de500d5b960a64dfc5cf01127e7f2d80e16936f2299d7eef6e47e9f6d626e8',
    '7678a921': '25b174b8021bc946cc0e2f79b90b8250f4b49ce74a15e9a67b1f4b01b5d02689',
    '77eba192': '5e0386b372d253477e6345d5b8553f308a684b397cc8e4a5e14671522126c2f2',
    '7ad74ac5': 'b3175c9895f6439d7a0939ec960dbc55064c2ccd21258b651ad162d84d1dfb48',
    '7b8d470f': 'b073d61928e1eba4b6d4f46893e4c2b3b4b73a78caebe4b2aeb41fa304928d8f',
    '7d1df33c': '0891c05ec8dd92bf91e807ebf43e6d0b6fc831767f521278d9c2bb57c616442c',
    '7e7874b5': 'd43d3cb516ae28b6ee4597e175e4f08f9e870a097e8c7b316afbd7827f27494b',
    '7e86de08': 'f8b604a5ce87e90896fbce4ea83646e369b42b214b3bba97e9eff3bc930e30e2',
    '826b65ab': '0c24ab733fe84c64e1f17befd089d041f7734b45c5de3eeb31d2e9a46596c746',
    '8335c310': '0ffed53d4622e7e29adf842d9e43885833d5a6095af3ccf83aee4e5026df79d1',
    '8441b308': '24e0a564e64d97495239c68c078cc9a5ebd1bab9ac81d7c195016f63f97a8704',
    '8615fffe': 'e9d97d144b609feb895c171ac9e077864bf7d70f2167faa46cd9d140db7b0b98',
    '86397888': '997203c0a9736ae2d594e75932117a94c331b427ac6c1ebbcb56ac4f8430e792',
    '86bc17ad': '8b540071b10f53909f5f46bb6797d9a41c302ec636425104f82545606cd9a201',
    '87594e1a': '061ca2194e800e6418325ed3b3b9a67693518a5941ce8764c4769b6d2c3f86fc',
    '8ab0161d': '758e55e10d931ebf4f92b6bccee7a46e5e8e16cd516f8a95c8b25ba65bbae795',
    '8be1d1d7': '40aee8b0d7b3041945793070992025eb73247ccc33d5f8873273665e600d2fb5',
    '8cb18d39': '61165a2c44dfa9720572c31159b991d2a8e7b44d8f414d40b655af14952ecabd',
    '8d18710e': '27af86739bfffa342fc73f9cfb9cec0f13e658ffe236edd82f637fada01f841e',
    '8ea403e8': 'ee45cde5e63eff151987a149d86a1720268f0c0aa26ba78d9cc27ea16a475557',
    '8ef98587': 'dbc7846cbdd5150235c87e0b333728cdb2043b984327e61523d6e0529131e717',
    '9088bfe8': '3b9cb5457e1217fac523555da0fc086a7814090950471c6b59404370ecc6ecd1',
    '9256840d': '2a50e5358cc7781d34b1fbd7f13744b906c94f1325486d33ed8d91e7d24adfcc',
    '93a045c6': '85832e7040c4884c22031dac50174bfd00a0f9cccb9bc29517634c3f4165271d',
    '96462438': 'b79bed9e456f67f0c2d6ee09943c8daaea03d6ef420ec5f3f6a4e4835f70641e',
    '96ea42d9': 'eaf5a6636d501511af4996b093022558bd53bf523be9c8e38e648c0acd9019ed',
    '96f59415': '42655b143da059b44d8b204da31fa4e2505361a90820db4ff208f6e86adb17d1',
    '97901d39': 'd5bd460fcc8477caf03b3f9d0ee8c8bde5ed96b31f5b1d17183e4cb5ad8095e0',
    '9d62bd95': 'c9dbf56f2cbff669d3d024dd5d5ce23c02f2405bd2666797d4e179b685bf85dd',
    '9dc8b1b3': '2e9d9c4a3e83ee64dbf9c673f0e51e0a7019dd4d6143288e52d65dd9cb49ea1d',
    '9eddda1c': '7aaa892379591d1fef918fdfbfbd2834e301bbb6c74a9a98ce18be0935c4decd',
    '9f7a2a40': '3f79937aee4c541f6dc0c470feae2d723c686126c931570a6a1efddd6b5decb2',
    '9fe0e615': '5873540cbfb5edbf2cd0a8ee5ca975d886d08ee5f1aaf4debcdb3902d1546c04',
    'a06a8ec7': '18a4a694e40acc225fda1144f50315d7eb86dba6da5ec6d78c43a6b65d9c3787',
    'a2423246': '101252d1feddeea0d5c8d1d44e7cadc9be443a6caed9420552509719cf716819',
    'a3e50731': 'c60274a8e99c4bbc501c6bc909cab3159b845492350246e2bb3d599ed36fe732',
    'a48ea7d8': 'f91acadf9cdb69b27d586a4170432753b1eacef7bdc3901b91115b0045605f52',
    'a8bab4a1': '9c9dc16dbbe8de9e9239e59eaf1ea0c321f634f6225d71c23b6b60f5afbdbabb',
    'ae329d83': '969afa4cc51ab928479a0a39c52ec223192f10eb02fe9b685204646cb942679b',
    'b053692b': '84cb9f3c1550b44849883cc0d7793c4541b9a2a2ee8e38e92c4ace6899a36bbc',
    'b1a293e6': '3036616fdb244f33341d9298ff606bae257147a304424b35c7bcc43b6e413525',
    'b33adb6b': '9e81b29cf83cc4825ec26535d0242bc426bfc7840b602a92c5a02b6517ffa3cc',
    'b3d2ec8f': '0e5df998967ae8bb32c816cc59b4932f1fba32f2e87516f479e57432d1016ab8',
    'b91f23b0': '8bde381522350d5426d9e584d32a695811340b95846cd66b1df3e9830b883060',
    'ba65372c': '4d84f3f5ade8ab09e94eb938b42c3461117e90ec68cc63116a1f43af681c8ac0',
    'bb2786a7': '3afbe029a9feb40e14103fbb6d47d1011d3317b203d4a13aab921870d9ec5b6b',
    'bcdba8e0': 'bb75d3ad1d01d48d5fbf8de660904b0a714dc3ca4bea4295e3d0cf55369bda34',
    'be9c5c71': '90bf0bd0e6feb79182e4f3ccbe2b6ffaf182e438f5722824b46428b544f9db4b',
    'bf800b35': 'fbcf15c4125ae31c1b59e4baac8437128836ce7964a7f37f1088de299ad8d5b3',
    'bfa22839': '65684f63ce23ec98e30f83d88075021542363c1ce856906d4919ddff7a260c3b',
    'c0563895': '5bb5ff2d68e95f92660dc65a49a69feb447b4e3cfa33bc1f01a3d0c40e2b41a0',
    'c1f078d6': 'e573e89427c727894c62963bc1e35b980f1b920507c74d55a40b32e56a0a1ba4',
    'c475d7f1': 'abfba999f007953c21fed9ea27ec424f13d7708c954197c33c3e0b7b600aef11',
    'c768ba2d': 'ea58930b91b4ac13d98aaad30a30571f6fbccb12b590547227656bcbfc12fdc5',
    'cb112b33': 'b071e1662699b17e9c484f3761c792926bc2e79bebc05dce4c42896569000c32',
    'cbf5d97a': 'e69a84f0d39c88cb27ab51e5d3855175acea713f041c5fa1e56bc10e1f1cdc94',
    'ce11bf9a': 'dfcb6ea48297653061cbc6a175eb37d7a39c8b7cc16ec370af8331985c42c0d5',
    'cfa7d3c1': '7b8f0116b8543ccb79f9e5aabc91ba09fde891fe6d319422e60af86f355b2ea1',
    'd151e3d2': '7f37410c7100faa7da29c3f9c8a992d846ec89db492bb8e2e0f5f824bc48212a',
    'd1f89b0b': 'd35be5b327b2bbe9fbab33055ab9108f5c066091f8b38e04d0f08b8c5b4d7c08',
    'd21b593d': '1092a4d04a01c13cf2581bffa728d6f910943b3c9ebd1f557cf884628df158b0',
    'd33f74d7': 'c508e0c97e5d0e5895bd547c14e95e4c8e7f1094d03837ca64bf7ab4f923d4b7',
    'd58ea2e7': 'f4e43b77e0c35a0e726169f5c3e998be68ebcf9c6dc75aa1aa10a8f6ae0d2511',
    'd63148ca': '62dd6a21e05ebc4996623ba1138a7b76853117eff688f054f3557f56e607c9dd',
    'd722534d': 'f793a8b1096b9ce7eb0233efae6f343354e2d61316ec9c7c9c51377737a90ffd',
    'd82f469a': 'a62bb3c230a37a099e8b25f76e6fc099ed6ef234fc6ac02f2efbfe0bad7dbbe6',
    'd9dc5a4d': '896383167dda9c10c3bbdab11c1ec1af18fb1a80edd154a5618654b63bb8004c',
    'e204425c': 'e2855e5f68044c1f46121a7f118b575c0ba90509df877c2ce3cf1aa40607cb08',
    'e2313dea': 'c1310a1228d3323e1f8d96253a9b3c124d99bfbe6746dcb297ef25418c746ab2',
    'e2732b43': '0b5c939411d6713da80d8d556ab4aad0739c6d14e42bfe2fb971ffd7d159ff6b',
    'e3acef9d': 'cc0104489cac77a4ca6c8a0c93c3b67d0e6852a36d325eb1cae02cde0cfb4caf',
    'e45e41dd': '114b7226ba89c3b8f8c60ca3fc4eb9e458e1a27efe73c3ec5455e154426f0d19',
    'e4a6c7a1': '08e862ab21027f0b32fcdccaad17f08c4798598e0df921bc7afba663364227db',
    'e4a7921e': 'd9edb9bd9fad6a04ea58f62d9bf4acfdcbede8f5ae642198e296fd2eb76de908',
    'e5899b0a': '9dbeef2e9f146445950e99443f56c28480c9ad9ce34ba17fba0cd3a943705bb7',
    'e5d0c50b': '33988229e4ed6f3a8296f1700426d38f7f9a1a26df08522cab05a01e1846a562',
    'e62a7719': '4e5ef9ad03e9190fc552f0ba1b318cafc8cd73cc287ba66faf67c8d187a98809',
    'e7bbf61b': '27b8ddde3dff580baf18cdf8342f9a0968409615b8ab987bea4a54778b9d5010',
    'e872dd1b': 'e345d826d0b1010bfa2ba937f50fb34fb7fc1521d8ddd7817763a4b45ef6c93d',
    'eb26c6d8': 'dae5aed9adbbbefc703e23de0ddc55693d31f040a059d91001a32902624a7f46',
    'eb824c42': 'deb7e6e137da423e6bd9a0eed11eb52a5703a0c24f328d04af3f4cb486ce0f3e',
    'ec4bd2de': '5009a8edbc869bf60adf4f698bf27d33af220e7a8977e852a3454eb4f27a7cdd',
    'ec5416fc': '978ad448b27fc6c996aeb962feb5abe366dc6ae7af51c407a1e3c543d16f2bad',
    'ec60a18c': '0bbfc0a7d06a41bf381eae719b460e5df4df04955e0a412051ff7f8987bd5ff2',
    'ed1a0b03': '3d35e797485e15f2d3e4b13914fbda4e28fb7e60065f3137081840e97389c3f6',
    'eddbb642': 'b42f56c99a792ab25a339f53362912f7fdc3bda3f58b187bed599c89affc80d1',
    'f0c84cd6': '9803bfe1182ac06d5aa7f57b7bfb8f46f4ba81f7ba05aedc58b36b288c22d308',
    'f10a850f': '1b9184b7247763460f4647c744647f578018511347ebea4f1a4f39f1703d6816',
    'f12bcb9e': '35501d1a4596be9fcdfc53cc4a6553de627d4466295be266a112a8a18ba9439f',
    'f16efb35': '424b0e337620cb0d22fb7954af620974d5f11fe3c29a7e3135099852df58a173',
    'f25d0121': '72f4dae518bcc5d7367744ca60479c8591f6ddccb64f5371e99c755ca2ef6124',
    'f3c2a975': '6c092fbacb921c988a06805e19bbd2b531c56fae560b31db65d89bbe3ec0b7b3',
    'f6da3b55': 'ed79e005df056c91fe742a3a51bf398f586575346a3849c77181a3bfa8384bcf',
    'f74cf496': '163b53540fe5b28598d239bb55059bfb5e3e0214c525809d7118ffae7cb13ad5',
    'f7ca2b30': '7c3e1ee1b0790b2197b58bb224f2a223afc9be5dce9e447d7102cc896ba52071',
    'f8ae6668': 'a23ef748b3f2506dc5ba634545a7503d5064e1d9142c730b3f09426e225bfdbc',
    'f9130397': 'c28d65bf901fdc05b9c5b97bc63a7484f1449a931c7a99df6c7545a8296e4fa5',
    'f91f9b3d': 'af15fc247a245264eb0a4ff982da1c0cf977771c643a8af105eeeea356695969',
    'f93dfcb1': 'a229c0c065ca99d89c5e623bd17b8718b5d00ccaa88362df2e9ba5b4dce83464',
    'f9652b3a': '6a13d3563e0f2854bc5f81e6acb4515011d916b362a1be61d7fa7224e20e0ab3',
    'fa40f036': '1ae99aea24e6b16aa1abbd858902cda3fb95a9161e20f4e78f8a539d946e4e4a',
    'fa69cb5e': 'b45eda9c74ab8df0ea10dde60a20b4f7cf9afb66ece93323ff9a1d76e65a78af',
    'fa731f2a': '715f0a3a850162d1c77b370c4715ba7b9d46647516b4cdfcf044e6c35765980f',
    'fc5e3fda': 'b636d6dd88d5a4be9b6a2c1d223395825623da123a7546e106992a0a1b64f78e',
    'fe28ca9f': '42fd166b9a4b4dbe126203d86ccc67dd057b99ba68f147c26f63b842bb7dc687',
    'ff55261e': '5dcbd2eacef764d0bdbd2e95b5dde6ee986ad190182dcf739c0ddb900d2364da',
    'ff9e767f': '02243cec356fe42f33077beee3f778a13174a70138d39f41fbe63ba5d517bcf7',
    'ffe14b5e': '50bdda2c46e7488270b76c2c046a6ec7b34801b0b55fa454d4bc28071092b541',
}
DRAW_Z = (
    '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'
)
