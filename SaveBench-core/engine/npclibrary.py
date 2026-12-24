# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Whole looks of the game's other people, body and skin included (1.69.0). The generated looks of a model of many
people (charlooksnpc.py) are face and hair only: nothing in the ped data says which skin goes with which face. The game
itself does, for the person it draws: a mod menu's saved NPC line holds that person's own face, hair, body and skin
together. Players collected these lines and shared them as an edited charlooksnpc.py (ixxix212, macaru, paidinfully;
Discord threads 1583128788676378624 and 1582159728044277920). Every update of Save Garage put the program's own file
back, so the looks went (kh3ros., Discord, 23 Dec 2026: "cuban dancer 0 isnt in the list anymore", "the body doesnt
change"). They are kept here as data: no code of the shared files is used.

LOOKS: (id, name, another name to find it by, model, the person's items, ".state" after one that isn't at base). All are
women on Lucia's body. charlooksadd.library() sorts the items by this program's own role data, as it does for a pasted
line: what isn't face, hair or body is left out of the look (its clothes go to NPC swap's outfit list). Left out of the
list: looks already on offer, doubles, and lines without hands and feet (not a whole person). 28 of them have Lucia's own hands
and feet, with a build and body shape of their own.
Reported working by players with the shared files; not tested on a console by Save Garage: the page says so."""
LOOKS = (
    ('cm_k13', 'Baddie (look 0)', '', '0x08b175ef516db719',
     '73de0afc 9a20772d adb206b7 5258c32f 81ba8d7b b233fc57 9b192bf8 25931df4 465e2f0d 72c83830 6675a3a8 '
     '06bed6f8 c8679107 d101d677 c275d7b4 0ff1d707 76dc7729 e0ca00f5 78dbdd55 110cd8f4 a1c5ccdd 1dbc4ba4 '
     'ef24bf13 eb10ff11 263cb2f9 44325839 71cff550 28db7eed 64897ffc cb5ba5db 25326fd9 03397b6e a6e3a5e0'),
    ('cm_k38', 'Baddie (look 5)', '', '0x08b175ef516db719',
     '81ba8d7b 288fdb6b 9a20772d adb206b7 c1edd2fd b233fc57 53342544 25931df4 465e2f0d 72c83830 d1478b4f '
     '88eb74e6 32175688 bc186131 76dc7729 e180d739 0ff1d707 22df1f5d 535c3858 3845e72b 3e6c15d6 e50b1137 '
     '10ab62cb e619434a 1045854b 178bb5f3 b5be17ed 7ad9d1d3 22549e11 0caea199 93347ff9 39ea9a83 2b42a614 '
     'a48cb00d bc948342 44fc393d b488fed9 28db7eed 7f890c3a'),
    ('cm_k31', 'Baddie (look 7)', '', '0x08b175ef516db719',
     'ed030e9a b09601a2 9a20772d adb206b7 79c0d609 da4d2c04 267a02f6 0ccc7c71 776b20b8 e9cb5824 72c83830 '
     'd16402d4 19c25032 c8679107 d101d677 c275d7b4 0ff1d707 76dc7729 e0ca00f5 78dbdd55 110cd8f4 a1c5ccdd '
     '531a7496 95c47023 3a1dc245 23ea97d9 44325839 af95776c c0c1447f c59ef8f3 64897ffc 90281bd7'),
    ('cm_joh_hostess', 'Bella, JOH Hostess (look 11)', 'Jack of Hearts', '0x08df843e0d78a193',
     '3cd8ba84 9a20772d adb206b7 0729c39e 2c95832e 32e6191c ae6a496f 9b192bf8 d7a20425 076fa456 103632d5 '
     '6675a3a8 06bed6f8 c8679107 d101d677 c275d7b4 0ff1d707 76dc7729 e0ca00f5 78dbdd55 110cd8f4 a1c5ccdd '
     '3a1dc245 afbd04f3 b268a796 9eddda1c 1705f724 45de2a16 068fa849 9fe0e615 932b8c0a 2e08e739 883a2724 '
     '28db7eed'),
    ('cm_joh_staff_2', 'Brisina, JOH Hostess (look 2)', 'Jack of Hearts staff', '0x08df843e0d78a193',
     'ed030e9a 3e070a78 9a20772d adb206b7 77fa9034 4d156356 9e2dd625 776b20b8 e45f6f64 72c83830 d16402d4 '
     '19c25032 bc186131 55bc168d 4f49ac80 01f83d44 78dbdd55 e2cf81e3 3c70ef3c a5ae809c e98904df 9cea2dd4 '
     'a968f6c6 03266a09 1283a1ae 890ab71b ad6e8fe2 7758edc8 18b3299a 1705f724 e3acef9d f52b0314 28db7eed '
     'd51fa5d8 64897ffc 2e08e739 932b8c0a'),
    ('cm_k2', 'Bristina, JOH Hostess', 'Jack of Hearts', '0x220511637ce6ab91',
     '67b8bae1 9a20772d adb206b7 f1d12a9f 81ba8d7b ed030e9a 9b192bf8 ab69479f 72c83830 d16402d4 19c25032 '
     '55bc168d 3845e72b 0246007a c16b785b 9187134f 01f83d44 535c3858 4a8df156 1045854b 54ff13d6 217a1fa3 '
     '89bf5094 93d0e322 248de582 ebd8a787 3e0481c2 11a1bdcf'),
    ('cm_ex_discoti_f_00_npc119', 'Disco Girl (F)', '', 'ex_discoti_f_00',
     '9aafe86d 9a20772d adb206b7 85b3e49b ed030e9a 803bab3d 6fb62f8b 72c83830 776b20b8 a6577e3d 085575a3 '
     'bc186131 55bc168d 4f49ac80 01f83d44 78dbdd55 e2cf81e3 3c70ef3c a5ae809c e98904df 9cea2dd4 a968f6c6 '
     '03266a09 1283a1ae e821b675 9eddda1c 20410793 76368fa5 5e295773 655787ba b9d8bd24 58f49a41 7894e498'),
    ('cm_hailee_npc26', 'Hailee', '', 's_f_x_pg_stripclubdancers_00',
     '2c95832e 3e467cac bf800b35 7555f831 9a20772d adb206b7 b2daa974 38667aa0 72c83830 a6577e3d 085575a3 '
     'd2f0c8dc edec524e 560c7c0e f4501057 785d57da 14ec3bb4 00294f01 399b6808 43f120da 66d94456 59fc9528 '
     '46a98246 794bb9ab c9a71074 feaab514 712c4115 daaa9bad fc0a410f 70dae552 932b8c0a 11a1bdcf 624a3d54'),
    ('cm_k5', 'Hiphop Nightlife (look 0)', '', 'a_f_x_aa_hiphop_nightlife_mixed_mid_00',
     'ed030e9a 803bab3d 9b702e87 9a20772d adb206b7 1339cd54 9fbe2ea3 1cb2a969 776b20b8 5d788b10 72c83830 '
     'd16402d4 19c25032 c8679107 e0ca00f5 8418f394 715e8f1f 722ca710 78dbdd55 6f1721d8 76dc7729 29dfdf79 '
     'a0e60af2 f631f239 b1cba4a3 fc326d59 bb779357 2d9b2b20 dade37fb 49fd6d78 130d58ec c87f27cd 45ae597b '
     'fe87aba9 7364c788'),
    ('cm_k54', 'Jewelry Shopkeeper (look 15)', '', 's_f_x_aa_shopkeeperjewelryhigh_00',
     '37695954 9a20772d adb206b7 9e48ea4e 4d156356 ed030e9a de17cf3f 534012c7 5f9c6128 806b7d17 2d338191 '
     'c8679107 78dbdd55 01f83d44 f2a89be2 bb2f7204 1045854b 11c8cc14 da8a2fc7 4de532b1 8a84b0dd ae1aac2d '
     '46deb082 218636e4 e7bbf61b bca47d59 cb00a322 8f29141d 28a40bbe 58a98941 5b8d8098 2a32bc6f 369d39d8 '
     '96a42eda'),
    ('cm_joh_hostess_look10', 'JOH Hostess (look 10)', 'Jack of Hearts', '0x08df843e0d78a193',
     '8668f871 9a20772d adb206b7 85f3bcc8 fb74738b 32e6191c 41193c50 076fa456 103632d5 e45f6f64 9bade3ef '
     '3634aca6 32175688 bc186131 76dc7729 e180d739 0ff1d707 22df1f5d 535c3858 3845e72b 3e6c15d6 e50b1137 '
     '10ab62cb e619434a b5be17ed 1ca109c3 c16b785b 917f47d3 9f6b4ad7 8c02b42b a5c67adc 9fe0e615 932b8c0a '
     '2e08e739 426201ad 11a1bdcf'),
    ('cm_joh_hostess_look12', 'JOH Hostess (look 12)', 'Jack of Hearts', '0x08df843e0d78a193',
     '73de0afc 9a20772d adb206b7 5258c32f 2c95832e a6506f23 2e2ae59f 9e2dd625 8975fffc 076fa456 6675a3a8 '
     '06bed6f8 535c3858 4a8df156 3845e72b 55bc168d 01f83d44 9187134f 9c73231c c16b785b 0a4780c5 f4501057 '
     'a5c67adc 932b8c0a 8cb5bf2a 883a2724 d51fa5d8 11a1bdcf'),
    ('cm_joh_hostess_look17', 'JOH Hostess (look 17)', 'Jack of Hearts', '0x08df843e0d78a193',
     '8292eb12 9a20772d adb206b7 169a4e70 90831591 a6506f23 2e2ae59f 717458a2 9c2908bd 6675a3a8 06bed6f8 '
     '3fb179c9 62edb869 0a4780c5 bc186131 55bc168d 53f9a174 8418f394 4f49ac80 01f83d44 78dbdd55 e2cf81e3 '
     '3c70ef3c a5ae809c e98904df d86bd72a f4501057 3a1dc245 a5c67adc 932b8c0a f55ef5e2 d51fa5d8 335c8927 '
     '81f1144c'),
    ('cm_joh_hostess_look4', 'JOH Hostess (look 4)', 'Jack of Hearts', '0x08df843e0d78a193',
     '73de0afc 9a20772d adb206b7 5258c32f 803bab3d ed030e9a 1b5cb616 a5c56a20 776b20b8 076fa456 6675a3a8 '
     '06bed6f8 c8679107 c275d7b4 0ff1d707 76dc7729 e0ca00f5 78dbdd55 e8ac2e5d 1283a1ae a968f6c6 a5c67adc '
     '9fe0e615 8cb5bf2a 932b8c0a'),
    ('cm_joh_hostess_look5', 'JOH Hostess (look 5)', 'Jack of Hearts', '0x08df843e0d78a193',
     '8292eb12 9a20772d adb206b7 169a4e70 90831591 a6506f23 ae6a496f 9b192bf8 8975fffc 72c83830 6675a3a8 '
     '06bed6f8 535c3858 4a8df156 3845e72b 55bc168d 01f83d44 9187134f 9c73231c c16b785b 0a4780c5 b268a796 '
     'f4501057 44325839 28db7eed 932b8c0a'),
    ('cm_joh_hostess_look8', 'JOH Hostess (look 8)', 'Jack of Hearts', '0x08df843e0d78a193',
     '42f2c536 9a20772d adb206b7 d511dbfd 59ba7f9e b5d23a86 1cb2a969 103632d5 72c83830 0e9aabbe 6675a3a8 '
     '06bed6f8 62edb869 0a4780c5 bc186131 55bc168d 4f49ac80 01f83d44 78dbdd55 e2cf81e3 3c70ef3c a5ae809c '
     'e98904df f944e496 d495c9cc e11dcb82 afbd04f3 e63ef435 18b3299a a5c67adc 932b8c0a a6e3a5e0'),
    ('cm_joh_hostess_look9', 'JOH Hostess (look 9)', 'Jack of Hearts', '0x08df843e0d78a193',
     'b09601a2 9a20772d adb206b7 79c0d609 81ba8d7b a6506f23 d0ca3df5 b698f2b5 076fa456 d16402d4 19c25032 '
     'bc186131 55bc168d 4f49ac80 01f83d44 78dbdd55 e2cf81e3 3c70ef3c a5ae809c e98904df 9cea2dd4 a968f6c6 '
     '03266a09 1283a1ae 9f6b4ad7 a5c67adc 11a1bdcf 932b8c0a'),
    ('cm_k12', 'Local Nightlife Dancer (look 0)', '', 'a_f_y_aa_localnightlife_sexy_mixed_mid_00',
     'ed030e9a b3d2ec8f 24f99d85 9a20772d adb206b7 90831591 244dc378 4f8b73eb 776b20b8 31726cd6 72c83830 '
     '806b7d17 2d338191 bc186131 55bc168d 4f49ac80 01f83d44 78dbdd55 e2cf81e3 3c70ef3c a5ae809c e98904df '
     '9cea2dd4 a968f6c6 03266a09 1283a1ae 00e3c83c 9e575dfd d410d40d e0f628fc b1096129 1705f724 3ae9946c '
     'cb5ba5db a68ac3fb ddd353a7 c87f27cd a822a955'),
    ('cm_k33', 'Local Nightlife Dancer (look 12)', '', 'a_f_y_aa_localnightlife_sexy_mixed_mid_00',
     '31ff4444 9a20772d adb206b7 05dd88f6 2c95832e a6506f23 683598a5 9e2dd625 6450ef5d 72c83830 d1478b4f '
     '88eb74e6 3c8fc909 55bc168d 3845e72b 0246007a c16b785b 9187134f 01f83d44 535c3858 4a8df156 1045854b '
     '980bd05f 364db00a b36e492a 9e71d9b2 dec8fea9 abbcfe26 a6143dde a68ac3fb f340456e a822a955 e6756d72'),
    ('cm_k24', 'Local Nightlife Dancer (look 23)', '', 'a_f_y_aa_localnightlife_sexy_mixed_mid_00',
     '0636227e 9a20772d adb206b7 dd2c4a8d 51f08905 7a55d8ea da9a45cf b2daa974 8b8a0134 2dffdc9b 72c83830 '
     '6675a3a8 06bed6f8 c8679107 715e8f1f 722ca710 78dbdd55 6f1721d8 03ff7512 53f9a174 3fb179c9 839645a6 '
     '1ec13330 30a24f5a a5c67adc a3d72525 9bdf870a ddd353a7'),
    ('cm_k16', 'Local Nightlife Dancer (look 5)', '', 'a_f_y_aa_localnightlife_sexy_mixed_mid_00',
     'ed030e9a e62a7719 f692e241 9a20772d adb206b7 90831591 664b68fc b2daa974 776b20b8 38667aa0 72c83830 '
     'a6577e3d 085575a3 55bc168d 3845e72b 0246007a c16b785b 9187134f 01f83d44 535c3858 4a8df156 1045854b '
     '77987c82 3fdac1a1 6726bdaa 700ab9ce 9e71d9b2 7a0d8a86 a5c67adc 1c2c1b67 6841e847 dde50fbd'),
    ('cm_mandy_bik', 'Mandy (look 1, bikini)', '', 'cs_mandy',
     'da41b1ae 9342c964 adb206b7 9a20772d 7733f39e 8ee41e40 14e0819e 0a2d00a2 72c83830 4f8b73eb 5d788b10 '
     '806b7d17 2d338191 e50b1137 e2cf81e3 78dbdd55 1959e557 a58d2940 e98904df 75d96b01 ca9a0cef ba26c63b '
     'e180d739 03ff7512 53f9a174 4ede6da6 5821a41a b88e9961 191c995c 9690a6d0 662d9bf7 ec487e52 f2399373 '
     'bcb9eef9'),
    ('cm_k14', 'Nightlife Sexy (look 20)', '', 'a_f_y_aa_nightlife_sexy_mixed_mid_00',
     'f7ba7885 9a20772d adb206b7 1a90b060 b5d23a86 b233fc57 ab93890a 5facfc93 25931df4 eb762d2b 72c83830 '
     '806b7d17 2d338191 c8679107 1592fccf 53f9a174 0ff1d707 10ab62cb b5c22e92 580e3a28 1d5194ac 4e85b825 '
     '809a989f 75a3aaaf 865463e2 ba66a862 d937c742'),
    ('cm_k17', 'Nightlife Sexy (look 34)', '', 'a_f_y_aa_nightlife_sexy_mixed_mid_00',
     'b1a293e6 bbea2869 9a20772d adb206b7 81ba8d7b b233fc57 14e0819e 9b192bf8 349aefe7 38e0f1cd 72c83830 '
     'a6577e3d 085575a3 c8679107 c275d7b4 0ff1d707 76dc7729 e0ca00f5 78dbdd55 e8ac2e5d 1283a1ae a968f6c6 '
     '07418718 f9f35f0b 3c148042 122a99cb 12926759 f3e6dba2 a3d72525 95418a20 bdc64207 fb9ba95c e485b3f5'),
    ('cm_k25', 'Nightlife Sugarbaby (look 10)', '', 'a_f_y_aa_sugarbaby_nightlife_mixed_mid_00',
     '4c6c81b8 9a20772d adb206b7 136d1a12 90831591 ed030e9a 14e0819e e064abca 72c83830 806b7d17 2d338191 '
     'bc186131 55bc168d 4f49ac80 01f83d44 78dbdd55 e2cf81e3 3c70ef3c a5ae809c e98904df 9cea2dd4 a968f6c6 '
     '03266a09 1283a1ae 4de532b1 81233244 ac48725a 6c5df3dc e6756d72 42f96292 4cbdb27e 932b8c0a a6e3a5e0 '
     '199f1c70 f2399373 c1b32f0b'),
    ('cm_k19', 'Nightlife Sugarbaby (look 5)', '', 'a_f_y_aa_sugarbaby_nightlife_mixed_mid_00',
     'ed030e9a 81ba8d7b d4af251c 9a20772d adb206b7 61631635 776b20b8 e064abca 72c83830 806b7d17 2d338191 '
     '62edb869 0a4780c5 bc186131 55bc168d e2cf81e3 a5ae809c e619434a 3c70ef3c 10ab62cb f2c26caf c16b785b '
     'e8ac2e5d 0246007a 9787b4fc 263cb2f9 16f03509 6c5df3dc 27057cd0 b7004bb4 88d358fe 42f96292 d51fa5d8 '
     'a6e3a5e0 e5960424'),
    ('cm_k42', 'Nightlife Sugarbaby (look 8)', '', 'a_f_y_aa_sugarbaby_nightlife_mixed_mid_00',
     'ed030e9a 90831591 e62a7719 f692e241 9a20772d adb206b7 9b192bf8 776b20b8 a5c56a20 72c83830 806b7d17 '
     '2d338191 c8679107 d101d677 c275d7b4 0ff1d707 76dc7729 e0ca00f5 78dbdd55 110cd8f4 a1c5ccdd 00e3c83c '
     '993c9c6f e3acef9d 5e295773 d51fa5d8 932b8c0a fe87aba9 88d358fe e5960424 3b1ba268'),
    ('cm_bartender_ninenine_1', 'Nine1Nine Bartender (look 1)', '', 's_f_y_aa_bartendernine1nine_00',
     'b233fc57 0cd814ef f7ba7885 9a20772d adb206b7 2c95832e 14e0819e 1b5cb616 011b0bde 72c83830 a6577e3d '
     '085575a3 32175688 bc186131 76dc7729 e180d739 0ff1d707 22df1f5d 535c3858 3845e72b 3e6c15d6 e50b1137 '
     '10ab62cb e619434a 1045854b 178bb5f3 b5be17ed 7ad9d1d3 d86bd72a 3a1dc245 8c02b42b bb8c2008 c0626033 '
     '82e23c37 eaee968c 693f4ae1 e4c7b80f 85324af2'),
    ('cm_bartender_ninenine_13', 'Nine1Nine Bartender (look 13)', 'Ninenine 13', 's_f_y_aa_bartendernine1nine_00',
     '0cd814ef f7ba7885 9a20772d adb206b7 2c95832e 8e800746 32a035e8 776b20b8 076fa456 213712d7 806b7d17 '
     '2d338191 c8679107 d101d677 c275d7b4 0ff1d707 76dc7729 e0ca00f5 78dbdd55 110cd8f4 a1c5ccdd d86bd72a '
     'cd4ec2e1 7b862df9 b58b33b9 f3f3cc86 8c02b42b ebd8a787 eaee968c 28db7eed fb9163ea a81f31b0 11a1bdcf'),
    ('cm_bartender_ninenine_19', 'Nine1Nine Bartender (look 19)', '', 's_f_y_aa_bartendernine1nine_00',
     '81ba8d7b 73de0afc 9a20772d adb206b7 5258c32f b233fc57 9e2dd625 4b81ed1d 72c83830 6675a3a8 06bed6f8 '
     'c8679107 c275d7b4 0ff1d707 76dc7729 e0ca00f5 78dbdd55 e8ac2e5d 1283a1ae a968f6c6 3a1dc245 e3acef9d '
     'ebd8a787 9fe0e615 7e2d74bd daef40c8 d51fa5d8 7b3d17b9 eaee968c 7364c788'),
    ('cm_k4', 'Nine1Nine Bartender (look 4)', '', 's_f_y_aa_bartendernine1nine_00',
     'ed030e9a 9cfc3e3d 9a20772d adb206b7 35dc7e2b 51f08905 5d7e846d d0ca3df5 776b20b8 dc928f64 72c83830 '
     '6675a3a8 06bed6f8 bc186131 55bc168d 4f49ac80 01f83d44 78dbdd55 e2cf81e3 3c70ef3c a5ae809c e98904df '
     '9cea2dd4 a968f6c6 03266a09 1283a1ae 8c02b42b 18b7c098 d5fa9be3 2b42a614 a5c67adc 8729373f bcb9eef9 '
     '25326fd9 11a1bdcf 7e2d74bd'),
    ('cm_k41', 'Nine1Nine Bartender (look 5)', '', 's_f_y_aa_bartendernine1nine_00',
     '81ba8d7b b233fc57 4393b664 9a20772d adb206b7 be62b43a 14e0819e 25931df4 d7a20425 72c83830 806b7d17 '
     '2d338191 62edb869 0a4780c5 bc186131 55bc168d 4f49ac80 01f83d44 78dbdd55 e2cf81e3 3c70ef3c a5ae809c '
     'e98904df f944e496 d495c9cc e11dcb82 8c02b42b 1dbc4ba4 3a1dc245 e3acef9d 16f03509 a3d72525 c130cba6 '
     '5e295773 9fe0e615 7e2d74bd c1f6739e 6acef2a0 61509e26 eaee968c'),
    ('cm_dancer_ninenine_cuban_00', 'Nine1Nine Cuban Dancer (look 0)', 'Ninenine Cuban 0', 's_f_y_aa_dancernine1ninecuban_00',
     '02396304 9a20772d adb206b7 55680506 2c95832e 7733f39e 5d7e846d e763a3a8 0a2d00a2 72c83830 6675a3a8 '
     '06bed6f8 a0e60af2 c8679107 d101d677 c275d7b4 0ff1d707 76dc7729 e0ca00f5 78dbdd55 110cd8f4 a1c5ccdd '
     '090ee5c4 b0399916 ebfaec96 84453f32 21e21155 8dce80f3 44325839 399b6808 b0ba3357 a4076fc3 6e6ab5a4 '
     'a3d72525 cf600c17 693e4ae2'),
    ('cm_k36', 'Nine1Nine Cuban Dancer (look 14)', '', 's_f_y_aa_dancernine1ninecuban_00',
     'fd36818c a6506f23 9cfc3e3d 9a20772d adb206b7 35dc7e2b 41193c50 6450ef5d 72c83830 6675a3a8 06bed6f8 '
     'edec524e cd4ec2e1 aee419b2 1bc85a8a bcf308c3 6eecc733 93347ff9 90184550 57a36742 ebd8a787 2e08e739 '
     '883a2724 ec487e52 932b8c0a'),
    ('cm_k27', 'Nine1Nine Cuban Dancer (look 16)', '', 's_f_y_aa_dancernine1ninecuban_00',
     'd66ccda3 30e2ddaa 9a20772d adb206b7 8267511a 7a55d8ea 776b20b8 72c83830 d1478b4f 88eb74e6 edec524e '
     'd2f0c8dc b94af440 9eddda1c aee419b2 75e70330 06be2cf8 9a6c4ad0 160b095d 1fd973ac 3c1dbd9b 2e08e739 '
     '614a8cef'),
    ('cm_k11', 'Nine1Nine Cuban Dancer (look 18)', '', 's_f_y_aa_dancernine1ninecuban_00',
     'f1622e88 e5623f63 9a20772d adb206b7 13716771 8e800746 afb9de0c 534012c7 0e9aabbe 72c83830 6675a3a8 '
     '06bed6f8 535c3858 4a8df156 3845e72b 55bc168d 01f83d44 9187134f 9c73231c c16b785b 0a4780c5 e7bbf61b '
     'ee231cc2 aee419b2 6ea53df4 0abbd8cf 130d58ec 1669a3e5 25189006 9e0a9030 c6eda3ce 81ea43ca b1ef2fc6 '
     'a6013ceb 40fce019 68d5df5b b2f511aa 3742462e 2e08e739 c1f6739e a822a955 932b8c0a 70a7fbfe'),
    ('cm_k37', 'Nine1Nine Cuban Dancer (look 20)', '', 's_f_y_aa_dancernine1ninecuban_00',
     'ed030e9a f1622e88 ec8eeab8 9a20772d adb206b7 46ce4f3e 471a21b9 776b20b8 eb762d2b 72c83830 499da9b2 '
     '09a9d095 c8679107 e0ca00f5 8418f394 715e8f1f 722ca710 78dbdd55 6f1721d8 76dc7729 29dfdf79 e86bdc21 '
     'aee419b2 090ee5c4 ebb43da9 6eb86e05 6db0f9fa 18ead98c 15c40ab4 3fcf1dc7 c44cdb3b 883a2724 8369ceeb '
     '2e08e739'),
    ('cm_k44', 'Nine1Nine Cuban Dancer (look 22)', '', 's_f_y_aa_dancernine1ninecuban_00',
     '2c95832e 3cd8ba84 9a20772d adb206b7 0729c39e 32e6191c 683598a5 717458a2 25931df4 e763a3a8 72c83830 '
     '6675a3a8 06bed6f8 b98321b7 53f9a174 1d7862a3 f4c409ac 10ab62cb e619434a 0a287f71 e50b1137 a0e60af2 '
     'b94af440 ebd8a787 5ac62c00 f4501057 2ba8e60e 2b42a614 83c3eaac 2e08e739 76beb746 c5560645 a822a955 '
     '932b8c0a'),
    ('cm_k10', 'Nine1Nine Cuban Dancer (look 55)', '', 's_f_y_aa_dancernine1ninecuban_00',
     '181625de 9a20772d adb206b7 c1d10580 f1622e88 7a55d8ea 4511408f 4ad582bc d1478b4f 88eb74e6 32175688 '
     'bc186131 76dc7729 e180d739 0ff1d707 22df1f5d 535c3858 3845e72b 3e6c15d6 e50b1137 10ab62cb e619434a '
     '1045854b 178bb5f3 b5be17ed 7ad9d1d3 99f2a5c8 aee419b2 6c04ad16 44325839 ae46665d c5af67c2 1f5dc761 '
     'b9d8bd24 af5af05f 0f224c4c 68205455'),
    ('cm_k50', 'Nine1Nine Cuban Dancer (look 73)', '', 's_f_y_aa_dancernine1ninecuban_00',
     '556727d1 9a20772d adb206b7 d563a17f 11d5c4f0 4588be61 683598a5 9b192bf8 6450ef5d 7d4943df 6675a3a8 '
     '06bed6f8 e50b1137 e2cf81e3 78dbdd55 1959e557 a58d2940 e98904df 75d96b01 ca9a0cef ba26c63b e180d739 '
     '03ff7512 53f9a174 dab3698b ee231cc2 122a99cb 37a18395 56c3d85e 3817d577 44325839 69e5a35b d937c742'),
    ('cm_k51', 'Nine1Nine Cuban Dancer (look 77)', '', 's_f_y_aa_dancernine1ninecuban_00',
     '7f96b818 9a20772d adb206b7 d8db12f2 f1622e88 8e800746 d7a20425 6675a3a8 06bed6f8 62edb869 0a4780c5 '
     'bc186131 55bc168d 4f49ac80 01f83d44 78dbdd55 e2cf81e3 3c70ef3c a5ae809c e98904df f944e496 d495c9cc '
     'e11dcb82 43c91c22 5ca888b5 ebfaec96 aee419b2 eea16a0e 5258dd27 6db0f9fa f4501057 25326fd9 b9871841 '
     '426201ad 68205455'),
    ('cm_k32', 'Nine1Nine Cuban Dancer (look 83)', '', 's_f_y_aa_dancernine1ninecuban_00',
     '73de0afc 9a20772d adb206b7 5258c32f da4d2c04 7733f39e 5d7e846d 4fafa803 928cc706 d8813590 d1478b4f '
     '88eb74e6 535c3858 4a8df156 3845e72b 55bc168d 01f83d44 9187134f 9c73231c c16b785b 0a4780c5 35264519 '
     '84724d0c 4de532b1 b94af440 3817d577 fd95910d 130d58ec 18ead98c d4216aac 932b8c0a 2e08e739'),
    ('cm_k43', 'Nine1Nine Cuban Dancer (look 87)', '', 's_f_y_aa_dancernine1ninecuban_00',
     '556727d1 9a20772d adb206b7 d563a17f 11d5c4f0 8e800746 683598a5 717458a2 25931df4 f9bfc9be 6675a3a8 '
     '06bed6f8 c8679107 e0ca00f5 8418f394 715e8f1f 722ca710 78dbdd55 6f1721d8 76dc7729 29dfdf79 cd4ec2e1 '
     '47746600 26b8185e 44548e7d 6ea53df4 403457a2 ee231cc2 3817d577 0a9a9fa2 e074ffcd a5c67adc 3c1dbd9b'),
    ('cm_k1', 'Nine1Nine Cuban Dancer (look 93)', '', 's_f_y_aa_dancernine1ninecuban_00',
     '0247d7bb 9a20772d adb206b7 bc1b0abb 2c95832e a6506f23 5d7e846d 0ccc7c71 f1b28a0a 6675a3a8 06bed6f8 '
     '32175688 bc186131 76dc7729 e180d739 0ff1d707 22df1f5d 535c3858 3845e72b 3e6c15d6 e50b1137 10ab62cb '
     'e619434a 1045854b 178bb5f3 b5be17ed 7ad9d1d3 68c4c52a 3817d577 9eddda1c 40e3577f 6db0f9fa d4216aac '
     '82e23c37 ea9a798e ec487e52 335c8927 81f1144c'),
    ('cm_k9', 'Nine1Nine Dancer (look 10)', '', 's_f_y_aa_dancernine1nine_00',
     '8ec13574 9a20772d adb206b7 8b5334fa fd36818c 59ba7f9e d0ca3df5 103632d5 ab69479f 72c83830 6675a3a8 '
     '06bed6f8 e50b1137 e2cf81e3 78dbdd55 1959e557 a58d2940 e98904df 75d96b01 ca9a0cef ba26c63b e180d739 '
     '03ff7512 53f9a174 0caea199 ab404a14 da7ab63a 263cb2f9 2c8f7fcd c66bfba5 11fe2ca2 693e4ae2 d4eb5470 '
     '87cbd03d a822a955'),
    ('cm_k28', 'Nine1Nine Dancer (look 107)', '', 's_f_y_aa_dancernine1nine_00',
     '9aafe86d 9a20772d adb206b7 aa062d4b b5d23a86 59ba7f9e 69967828 d0ca3df5 391fc25f a6577e3d 085575a3 '
     'c8679107 d101d677 c275d7b4 0ff1d707 76dc7729 e0ca00f5 78dbdd55 110cd8f4 a1c5ccdd ee329e45 c1f078d6 '
     'bcf308c3 ae1aac2d 13eae550 9fe0e615 f4501057 d4216aac 932b8c0a 7f890c3a 9e11d7c6 c5560645 542fccb1'),
    ('cm_k40', 'Nine1Nine Dancer (look 111)', '', 's_f_y_aa_dancernine1nine_00',
     'e5baf2a0 9a20772d adb206b7 f5a1bd79 fd36818c 59ba7f9e 14e0819e 1b5cb616 38e0f1cd 806b7d17 2d338191 '
     'c8679107 d101d677 c275d7b4 0ff1d707 76dc7729 e0ca00f5 78dbdd55 110cd8f4 a1c5ccdd 0c82810a fd95910d '
     'b8511a06 31a0aa03 6c04ad16 ba216314 db45fcc1 f996d881 5e295773 f4501057 766b8d30 222a479c'),
    ('cm_k34', 'Nine1Nine Dancer (look 113)', '', 's_f_y_aa_dancernine1nine_00',
     '73de0afc 9a20772d adb206b7 5258c32f fd36818c 59ba7f9e 5d7e846d 9b192bf8 4ad582bc 6675a3a8 06bed6f8 '
     '535c3858 4a8df156 3845e72b 55bc168d 01f83d44 9187134f 9c73231c c16b785b 0a4780c5 18a149b7 6d38c49d '
     '1fa1a51a c0c1d5d0 f52b0314 b9cadd4b 61509e26 c1f6739e 70a7fbfe a822a955'),
    ('cm_k49', 'Nine1Nine Dancer (look 115)', '', 's_f_y_aa_dancernine1nine_00',
     '0cd814ef f7ba7885 9a20772d adb206b7 90831591 8e800746 14e0819e 794f2505 b607cbc5 806b7d17 2d338191 '
     '3fb179c9 62edb869 0a4780c5 bc186131 55bc168d 53f9a174 8418f394 4f49ac80 01f83d44 78dbdd55 e2cf81e3 '
     '3c70ef3c a5ae809c e98904df 0e3da238 fedc17ff 6c04ad16 5e295773 f4501057 d4eb5470 87cbd03d 41c0cd39 '
     'ecd83aaa 1f5dc761'),
    ('cm_k20', 'Nine1Nine Dancer (look 12)', '', 's_f_y_aa_dancernine1nine_00',
     '90831591 9d785c14 9a20772d adb206b7 4ee96461 ed030e9a 244dc378 1b5cb616 776b20b8 e763a3a8 72c83830 '
     '806b7d17 2d338191 3fb179c9 62edb869 0a4780c5 bc186131 55bc168d 53f9a174 8418f394 4f49ac80 01f83d44 '
     '78dbdd55 e2cf81e3 3c70ef3c a5ae809c e98904df ee231cc2 bcf308c3 9354873d 7a0d8a86 a5712c9d fcd6d91b '
     'f4501057 d51fa5d8 23958ff1 ddd353a7 932b8c0a'),
    ('cm_nine1nine_dancer_look_125', 'Nine1Nine Dancer (look 125)', '', 's_f_y_aa_dancernine1nine_00',
     '9489247f 9a20772d adb206b7 a392aad2 11d5c4f0 59ba7f9e 688a3a96 9e2dd625 5cfdba06 6675a3a8 06bed6f8 '
     '32175688 bc186131 76dc7729 e180d739 0ff1d707 22df1f5d 535c3858 3845e72b 3e6c15d6 e50b1137 10ab62cb '
     'e619434a 1045854b 178bb5f3 b5be17ed 7ad9d1d3 5f656276 b5386ae3 9b06aa3a 6fb1f5f1 daaa9bad 77a82db7 '
     'eb10ff11 82a29691 ebd8a787 1f5dc761 037570c2 d0a2229f'),
    ('cm_k26', 'Nine1Nine Dancer (look 14)', '', 's_f_y_aa_dancernine1nine_00',
     'fd36818c ed030e9a ca2e79c8 9a20772d adb206b7 053afdb1 7a8f5689 9b192bf8 776b20b8 8d081316 72c83830 '
     'd16402d4 19c25032 3fb179c9 62edb869 0a4780c5 bc186131 55bc168d 53f9a174 8418f394 4f49ac80 01f83d44 '
     '78dbdd55 e2cf81e3 3c70ef3c a5ae809c e98904df ee231cc2 f4aaef15 daaa9bad 94818a81 6c04ad16 7b862df9 '
     '239478be 8729373f 61509e26 3023be8e a68ac3fb c5af67c2'),
    ('cm_dancer_ninenine_18', 'Nine1Nine Dancer (look 18)', '', 's_f_y_aa_dancernine1nine_00',
     'b5d23a86 73de0afc 9a20772d adb206b7 5258c32f 8e800746 5d7e846d 95a46945 534012c7 6eb6a199 72c83830 '
     '6675a3a8 06bed6f8 c8679107 d101d677 c275d7b4 0ff1d707 76dc7729 e0ca00f5 78dbdd55 110cd8f4 a1c5ccdd '
     'f4501057 ebd8a787 33960cbd cb5ba5db ddd353a7 1e7f8a0b a822a955 3c1dbd9b 88d358fe'),
    ('cm_k7', 'Nine1Nine Dancer (look 20)', '', 's_f_y_aa_dancernine1nine_00',
     'b233fc57 90831591 e62a7719 f692e241 9a20772d adb206b7 14e0819e 41193c50 391fc25f 72c83830 806b7d17 '
     '2d338191 3fb179c9 62edb869 0a4780c5 bc186131 55bc168d 53f9a174 8418f394 4f49ac80 01f83d44 78dbdd55 '
     'e2cf81e3 3c70ef3c a5ae809c e98904df cd4ec2e1 835662fa f906485a 667f46a8 5258dd27 eea16a0e c0626033 '
     '9fe0e615 03397b6e 4394d42d f3f9c0ed'),
    ('cm_k8', 'Nine1Nine Dancer (look 24)', '', 's_f_y_aa_dancernine1nine_00',
     'b5d23a86 dfca8d6b 9a20772d adb206b7 37643418 b233fc57 14e0819e 53342544 e763a3a8 72c83830 a6577e3d '
     '085575a3 b6eb5ca8 d86bd72a bc186131 55bc168d 4f49ac80 01f83d44 78dbdd55 e2cf81e3 3c70ef3c a5ae809c '
     'e98904df 9cea2dd4 a968f6c6 03266a09 1283a1ae 31a0aa03 319fb192 c82556a1 248de582 e740f31e 8f23bbaa '
     'a9ce2bbe 2e0ee322 5e295773 70a7fbfe a822a955 2c249a1f'),
    ('cm_nine1nine_dancer_look_28', 'Nine1Nine Dancer (look 28)', '', 's_f_y_aa_dancernine1nine_00',
     '2c95832e 32e6191c b7e365bd 9a20772d adb206b7 19baa750 14e0819e 25931df4 d7a20425 72c83830 a6577e3d '
     '085575a3 32175688 bc186131 76dc7729 e180d739 0ff1d707 22df1f5d 535c3858 3845e72b 3e6c15d6 e50b1137 '
     '10ab62cb e619434a 1045854b 178bb5f3 b5be17ed 7ad9d1d3 eb10ff11 dca2df36 6c1579e0 8eb2efd8 ca68f99b '
     '16f03509 5e295773 b4fbab2e d51fa5d8 58f49a41 f3f9c0ed 1be95889 a68ac3fb'),
    ('cm_npc45_look6', 'Nine1Nine Dancer (look 6)', '', '0x08b175ef516db719',
     'ed030e9a 4d156356 a0d33c58 9a20772d adb206b7 1b75a40d 14e0819e 776b20b8 d7a20425 72c83830 806b7d17 '
     '2d338191 c8679107 c275d7b4 0ff1d707 76dc7729 e0ca00f5 78dbdd55 e8ac2e5d 1283a1ae a968f6c6 abbcfe26 '
     'c20c9a12 25326fd9 28db7eed 8d523736 d51fa5d8 23958ff1 cb5ba5db a68ac3fb a822a955'),
    ('cm_k30', 'Nine1Nine Dancer (look 71)', '', 's_f_y_aa_dancernine1nine_00',
     '37695954 9a20772d adb206b7 1dda6967 90831591 59ba7f9e 69967828 0ccc7c71 66246e1c e763a3a8 806b7d17 '
     '2d338191 3fb179c9 62edb869 0a4780c5 bc186131 55bc168d 53f9a174 8418f394 4f49ac80 01f83d44 78dbdd55 '
     'e2cf81e3 3c70ef3c a5ae809c e98904df 37186a06 f1b2d201 532a4594 3817d577 945426cf 72e09c36 5e295773 '
     '8729373f b9cadd4b c3a8e91c c1f6739e'),
    ('cm_k48', 'Nine1Nine Dancer (look 75)', '', 's_f_y_aa_dancernine1nine_00',
     '9489247f 9a20772d adb206b7 a392aad2 90831591 d96dcac6 1b5cb616 103632d5 076fa456 4e3472a2 d1478b4f '
     '88eb74e6 32175688 bc186131 76dc7729 e180d739 0ff1d707 22df1f5d 535c3858 3845e72b 3e6c15d6 e50b1137 '
     '10ab62cb e619434a 1045854b 178bb5f3 b5be17ed 7ad9d1d3 e97ccf51 29943fc5 5f016d1f eb10ff11 2e0ee322 '
     'ebd8a787 b9d8bd24 03ce3aaa 542fccb1 632de874 335c8927 81f1144c'),
    ('cm_k29', 'Nine1Nine Dancer (look 79)', '', 's_f_y_aa_dancernine1nine_00',
     '9b702e87 9a20772d adb206b7 1339cd54 b5d23a86 59ba7f9e d0ca3df5 076fa456 b5256ed9 d16402d4 19c25032 '
     'd86bd72a c8679107 d101d677 c275d7b4 0ff1d707 76dc7729 e0ca00f5 78dbdd55 110cd8f4 a1c5ccdd ee231cc2 '
     'd933d1f4 f1b2d201 c1f078d6 248de582 93d0e322 521f302e 7fee68e3 af1eea53 3419b716 fa9cd76b d51fa5d8 '
     'a822a955'),
    ('cm_dancer_ninenine_92', 'Nine1Nine Dancer (look 92)', 'Ninenine 92', 's_f_y_aa_dancernine1nine_00',
     '0cd814ef f7ba7885 9a20772d adb206b7 b5d23a86 ed030e9a 14e0819e d0ca3df5 e707d4c2 eb762d2b 806b7d17 '
     '2d338191 e50b1137 e2cf81e3 78dbdd55 1959e557 a58d2940 e98904df 75d96b01 ca9a0cef ba26c63b e180d739 '
     '03ff7512 53f9a174 d86bd72a f906485a 26b8185e 6fb1f5f1 ae1aac2d bcf308c3 248de582 768f20fb ba216314 '
     '40e3577f d51fa5d8 23958ff1'),
    ('cm_k6', 'Nine1Nine Dancer (look 95)', '', 's_f_y_aa_dancernine1nine_00',
     'dfca8d6b 9a20772d adb206b7 37643418 2c95832e ed030e9a 244dc378 07f67d0d dfc13f8f a6577e3d 085575a3 '
     '32175688 bc186131 76dc7729 e180d739 0ff1d707 22df1f5d 535c3858 3845e72b 3e6c15d6 e50b1137 10ab62cb '
     'e619434a 1045854b 178bb5f3 b5be17ed 7ad9d1d3 d86bd72a 027d1c6a 18b7c098 6c04ad16 f783098b 16f03509 '
     'fcd6d91b f4501057 33960cbd 2338227f 58f49a41 479f6701'),
    ('cm_nine1nine_stripper_9', 'Nine1Nine Stripper 9', '', 's_f_y_aa_dancernine1ninecuban_00',
     '11d5c4f0 32e6191c c404e035 9a20772d adb206b7 553d138a 683598a5 d0ca3df5 25931df4 72c83830 6675a3a8 '
     '06bed6f8 3fb179c9 62edb869 0a4780c5 bc186131 55bc168d 53f9a174 8418f394 4f49ac80 01f83d44 78dbdd55 '
     'e2cf81e3 3c70ef3c a5ae809c e98904df 70490878 a9ee0cc0 7b862df9 2d9efe37 a5c67adc f4501057 5d9474ef '
     'c9db5eb7 d9116c90 8d109c88 c130cba6 2e08e739 022d003b 70a7fbfe'),
    ('cm_custom_pg_tattoo_artist', 'PG Tattoo Artist', '', 's_f_x_pg_tattooparlour_casual_mixed_low_00',
     '56fa904d 9a20772d adb206b7 6a37d124 ac0ee7d7 11d5c4f0 858bbf35 22db74fa 103632d5 f34625b2 72c83830 '
     'a6577e3d 085575a3 edec524e 401aa6e3 112b02cc 2092cf86 feaab514 781ddbd5 b53b0bae 17a43eea 6f596afb '
     '632de874 335c8927 81f1144c f6941ab7 15a65138 46bbccf1 7f1c2688 b82e35f9 f18296ff 649dec00 25326fd9 '
     '67a63924 99fbb796'),
    ('cm_k15', 'Plum', '', 's_f_y_aa_dancernine1nine_00',
     '9b702e87 9a20772d adb206b7 1339cd54 fd36818c 8e800746 267a02f6 19bf79b3 d8813590 d16402d4 19c25032 '
     '6f1721d8 b5be17ed 55bc168d 0ff1d707 e0ca00f5 d19dc1cf e180d739 53f9a174 78dbdd55 bff1f698 969e1dea '
     'a9024134 9187134f 1592fccf f944e496 c16b785b 32175688 a8cc4e50 89f491a5 0594e995 eb10ff11 ac6b511a '
     'ebd8a787 932b8c0a 03ce3aaa 9e11d7c6 3555572a'),
    ('cm_port_gellhorn_stripper_5', 'Port Gellhorn Stripper 5', '', 's_f_x_pg_stripclubdancers_00',
     '81ba8d7b 4c6c81b8 9a20772d adb206b7 136d1a12 32e6191c 14e0819e e763a3a8 25931df4 72c83830 098bb855 '
     'cd13a1a6 ce4dee0e b98321b7 53f9a174 1d7862a3 f4c409ac 10ab62cb e619434a 0a287f71 e50b1137 76368fa5 '
     'ee231cc2 0f7b832d e6fcbd28 77a82db7 ba216314 34cc1b2d 16ed269b 24698658 18120c59 13170c30 f808199c '
     '59fc9528 b0b84e8b 20150ff9 b21a54b6'),
    ('cm_promoter_look0', 'Promoter Girl (look 0)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     '7733f39e 4393b664 9a20772d adb206b7 be62b43a 11d5c4f0 244dc378 9e2dd625 776b20b8 8d081316 72c83830 '
     '806b7d17 2d338191 d7ecebfc 535c3858 4a8df156 3845e72b 55bc168d 01f83d44 9187134f 9c73231c c16b785b '
     '0a4780c5 531a7496 ab404a14 421348a8 41c0cd39 3023be8e 00e3c83c 521ed5d2 a822a955 bb8c2008 8c21be0f'),
    ('cm_promoter_look1', 'Promoter Girl (look 1)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     'ed030e9a 37695954 9a20772d adb206b7 9e48ea4e da4d2c04 5facfc93 776b20b8 5d788b10 72c83830 a6577e3d '
     '085575a3 edec524e d86bd72a 1ef2e897 b96d78f4 531a7496 f1b2d201 199e87da b6ef9b70 718a584b 8c21be0f '
     '700ab9ce c0626033 eb10ff11'),
    ('cm_promoter_look10', 'Promoter Girl (look 10)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     'e5623f63 9a20772d adb206b7 2da39bd5 81ba8d7b 7a55d8ea 2e2ae59f 9e2dd625 c658913f 72c83830 6675a3a8 '
     '06bed6f8 edec524e d86bd72a ed6a773c e3fb945f 71771adf f2647617 f55ef5e2 0803c704 e30bc3b5 066d22b4 '
     '8e4a7f15 1fd973ac a822a955 263cb2f9 096894da'),
    ('cm_promoter_look11', 'Promoter Girl (look 11)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     '9cfc3e3d 9a20772d adb206b7 35dc7e2b 90831591 11886f47 2e2ae59f 6e3c12fe 2e140e62 72c83830 6675a3a8 '
     '06bed6f8 e50b1137 e2cf81e3 78dbdd55 1959e557 a58d2940 e98904df 75d96b01 ca9a0cef ba26c63b e180d739 '
     '03ff7512 53f9a174 7c533350 6b78e248 8d523736 2e08e739 ffde71a8 88d358fe 23958ff1 d51fa5d8 bcf308c3 '
     'de246f27 eb10ff11'),
    ('cm_promoter_look12', 'Promoter Girl (look 12)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     'b70bb068 9a20772d adb206b7 bc37fa74 11d5c4f0 ed030e9a 244dc378 9b192bf8 5d788b10 72c83830 a6577e3d '
     '085575a3 917f47d3 53f9a174 1283a1ae e619434a e2cf81e3 c06857a9 f6ba0a63 b36e492a 589eceed 2e08e739 '
     'e91f26e9 a822a955 23958ff1 dca87be2 521ed5d2 421348a8 1bf74273 9e141d59 df52a148'),
    ('cm_promoter_look13', 'Promoter Girl (look 13)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     '9aafe86d 9a20772d adb206b7 aa062d4b 90831591 244dc378 5facfc93 6fb62f8b 72c83830 806b7d17 2d338191 '
     '55bc168d 3845e72b 0246007a c16b785b 9187134f 01f83d44 535c3858 4a8df156 1045854b c1317fdf 8d523736 '
     '8369ceeb 2e08e739 dee4e1bf eddb91f7 ffd1cbda 4e85b825 a822a955 c87f27cd 15b04df5 89a0f721 de246f27 '
     'eb10ff11'),
    ('cm_k18', 'Promoter Girl (look 14)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     'b70bb068 9a20772d adb206b7 bc37fa74 11d5c4f0 4588be61 244dc378 09ab6f99 776b20b8 4e3472a2 72c83830 '
     '806b7d17 2d338191 535c3858 4a8df156 3845e72b 55bc168d 01f83d44 9187134f 9c73231c c16b785b 0a4780c5 '
     '91d12ec2 bebf0e1d 7010c858 1ef2e897 df0c85d5 835662fa 3817d577 521ed5d2 f55ef5e2 9e11d7c6'),
    ('cm_promoter_look15', 'Promoter Girl (look 15)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     '4a5d14d7 9a20772d adb206b7 de78ce50 11d5c4f0 7733f39e 7b11b8c3 d0ca3df5 4ad582bc 72c83830 4a597a36 '
     'ab917c53 bc186131 55bc168d 4f49ac80 01f83d44 78dbdd55 e2cf81e3 3c70ef3c a5ae809c e98904df 9cea2dd4 '
     'a968f6c6 03266a09 1283a1ae 9473cf98 f635b5bf dce93d41 275de699 2e08e739 4de532b1 fb9ba95c 1dbc4ba4 '
     'c0626033 a9ce2bbe a822a955 1bf74273 9e141d59 df52a148'),
    ('cm_promoter_look16', 'Promoter Girl (look 16)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     '9b702e87 9a20772d adb206b7 23f46ec9 11d5c4f0 7733f39e a775dac3 4511408f d8813590 72c83830 d16402d4 '
     '19c25032 55bc168d 3845e72b 0246007a c16b785b 9187134f 01f83d44 535c3858 4a8df156 1045854b 810a2b30 '
     'dce93d41 c6c603b3 b9d8bd24 2e08e739 0803c704 1ad825b0 a822a955 1dbc4ba4 44325839 632de874 335c8927 '
     '81f1144c'),
    ('cm_promoter_look17', 'Promoter Girl (look 17)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     'e62a7719 f692e241 9a20772d adb206b7 da4d2c04 11886f47 41193c50 eb762d2b 72c83830 806b7d17 2d338191 '
     'edec524e d86bd72a 89ea2c92 b36e492a cb5ba5db f55ef5e2 531a7496 c4161fb4 d51fa5d8 a822a955 521ed5d2 '
     '00128e05 263cb2f9 eb10ff11 49c5766d f26093a9'),
    ('cm_promoter_look18', 'Promoter Girl (look 18)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     '4393b664 9a20772d adb206b7 be62b43a da4d2c04 ed030e9a 14e0819e 9b192bf8 2e140e62 72c83830 806b7d17 '
     '2d338191 55bc168d 3845e72b 0246007a c16b785b 9187134f 01f83d44 535c3858 4a8df156 1045854b 12d97e60 '
     'c87f27cd 275de699 5b231ddf f55ef5e2 ea9a798e 88d358fe 2244361e 39e7509b d9ba856c 521ed5d2 662b740c'),
    ('cm_promoter_look19', 'Promoter Girl (look 19)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     '4a5d14d7 9a20772d adb206b7 de78ce50 da4d2c04 7733f39e 7b11b8c3 0ccc7c71 c658913f 72c83830 4a597a36 '
     'ab917c53 b98321b7 53f9a174 1d7862a3 f4c409ac 10ab62cb e619434a 0a287f71 e50b1137 d86bd72a a8a66bd5 '
     'a8cc4e50 48f398bc f4352a60 cb5ba5db a6e3a5e0 531a7496 eddb91f7 3023be8e f3baf7da 89a0f721 521ed5d2 '
     'f4501057 6ce03140 a822a955'),
    ('cm_promoter_look2', 'Promoter Girl (look 2)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     'ed030e9a f7ba7885 9a20772d adb206b7 1a90b060 da4d2c04 14e0819e 4511408f 776b20b8 a660ad78 72c83830 '
     'a6577e3d 085575a3 535c3858 4a8df156 3845e72b 55bc168d 01f83d44 9187134f 9c73231c c16b785b 0a4780c5 '
     '88d358fe afbd04f3 a6e3a5e0 8ab147ef 7b862df9 ebd8a787 6c04ad16 f4501057 00128e05 a9ce2bbe 55bf4e04 '
     '781ddbd5 a8befce7'),
    ('cm_promoter_look20', 'Promoter Girl (look 20)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     'f7ba7885 9a20772d adb206b7 1a90b060 11d5c4f0 ed030e9a 14e0819e 09ab6f99 e763a3a8 72c83830 806b7d17 '
     '2d338191 07e4a424 b60e8237 401cacbf a1c5ccdd c275d7b4 84e79dec 5fcb936c 5f8cbaf6 36fad0fe 9187134f '
     '040cf6c4 8e9210e5 00e3c83c 2e08e739 426201ad 1dbc4ba4 066d22b4 8e8b7f92 ebd8a787 a9ce2bbe bb8c2008 '
     'e6756d72'),
    ('cm_promoter_look21', 'Promoter Girl (look 21)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     '4393b664 9a20772d adb206b7 be62b43a da4d2c04 ed030e9a 55a08b23 4511408f 103632d5 72c83830 806b7d17 '
     '2d338191 e50b1137 e2cf81e3 78dbdd55 1959e557 a58d2940 e98904df 75d96b01 ca9a0cef ba26c63b e180d739 '
     '03ff7512 53f9a174 ed6a773c f7fcb5ed c7a63cdd 69e5a35b 8ab147ef 2e08e739 0803c704 1ad825b0 a822a955 '
     'd410d40d 521ed5d2 00128e05 29646dcd 632de874 335c8927 81f1144c'),
    ('cm_promoter_look23', 'Promoter Girl (look 23)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     'e5623f63 9a20772d adb206b7 2da39bd5 fd36818c ed030e9a 2e2ae59f 71602c43 eb762d2b 72c83830 6675a3a8 '
     '06bed6f8 b98321b7 53f9a174 1d7862a3 f4c409ac 10ab62cb e619434a 0a287f71 e50b1137 5b4fba12 bebf0e1d '
     '654c5a8d 7010c858 f55ef5e2 dee4e1bf 997c3319 68205455 521ed5d2 00128e05 77a82db7'),
    ('cm_promoter_look24', 'Promoter Girl (look 24)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     '37695954 9a20772d adb206b7 9e48ea4e da4d2c04 ed030e9a 69967828 0ccc7c71 391fc25f 72c83830 806b7d17 '
     '2d338191 55bc168d 3845e72b 0246007a c16b785b 9187134f 01f83d44 535c3858 4a8df156 1045854b a1d72afe '
     '7c3f4cf7 0a69db36 34dec8c2 2e08e739 e91f26e9 be8d101e a822a955 e503abf3 44325839 2c8f7fcd c1317fdf '
     '89a0f721 8dce80f3'),
    ('cm_promoter_look25', 'Promoter Girl (look 25)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     '4393b664 9a20772d adb206b7 be62b43a 11d5c4f0 7733f39e 69967828 d0ca3df5 2e140e62 72c83830 806b7d17 '
     '2d338191 bc186131 55bc168d 4f49ac80 01f83d44 78dbdd55 e2cf81e3 3c70ef3c a5ae809c e98904df 9cea2dd4 '
     'a968f6c6 03266a09 1283a1ae ed6a773c abf4686f 8d523736 7b862df9 a6e3a5e0 dee4e1bf e30bc3b5 afbd04f3 '
     'a9ce2bbe 6c04ad16 ebd8a787 b9aa3bf5 8565f169'),
    ('cm_promoter_look26', 'Promoter Girl (look 26)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     '9aafe86d 9a20772d adb206b7 aa062d4b 11d5c4f0 59ba7f9e 69967828 6e3c12fe e763a3a8 72c83830 806b7d17 '
     '2d338191 535c3858 4a8df156 3845e72b 55bc168d 01f83d44 9187134f 9c73231c c16b785b 0a4780c5 810a2b30 '
     '0f001e65 66131c88 a6e3a5e0 0803c704 e30bc3b5 542fccb1 8e4a7f15 ebd8a787 00128e05 a822a955 aa68687c '
     'bb8c2008'),
    ('cm_promoter_look27', 'Promoter Girl (look 27)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     'b70bb068 9a20772d adb206b7 bc37fa74 81ba8d7b ed030e9a 14e0819e 9b192bf8 eb762d2b 72c83830 806b7d17 '
     '2d338191 b98321b7 53f9a174 1d7862a3 f4c409ac 10ab62cb e619434a 0a287f71 e50b1137 f7fcb5ed 5b1b4fea '
     '45dabf63 b36e492a 2e08e739 4de532b1 88d358fe d7109a39 835662fa 3817d577 de246f27 632de874 335c8927 '
     '81f1144c'),
    ('cm_promoter_look28', 'Promoter Girl (look 28)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     'f7ba7885 9a20772d adb206b7 1a90b060 11d5c4f0 ed030e9a 69967828 5facfc93 72c83830 806b7d17 2d338191 '
     '55bc168d 3845e72b 0246007a c16b785b 9187134f 01f83d44 535c3858 4a8df156 1045854b d7ecebfc bfc43b52 '
     '8d523736 2e08e739 ffde71a8 e30bc3b5 ec487e52 a822a955 ebd8a787 c586f848 29646dcd eb10ff11 1bf74273 '
     '9e141d59 df52a148'),
    ('cm_promoter_look3', 'Promoter Girl (look 3)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     '59ba7f9e 9b702e87 9a20772d adb206b7 23f46ec9 81ba8d7b 71602c43 ab69479f 103632d5 72c83830 d16402d4 '
     '19c25032 b98321b7 53f9a174 1d7862a3 f4c409ac 10ab62cb e619434a 0a287f71 e50b1137 eddb91f7 f2647617 '
     'd51fa5d8 883a2724 a6e3a5e0 7758edc8 a822a955 44325839 2c39f2a8 84598c00 9ccd4bd2 bb8c2008'),
    ('cm_promoter_look4', 'Promoter Girl (look 4)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     'ed030e9a 9cfc3e3d 9a20772d adb206b7 35dc7e2b 81ba8d7b 2e2ae59f 9b192bf8 776b20b8 8975fffc 72c83830 '
     '6675a3a8 06bed6f8 e50b1137 e2cf81e3 78dbdd55 1959e557 a58d2940 e98904df 75d96b01 ca9a0cef ba26c63b '
     'e180d739 03ff7512 53f9a174 1dbc4ba4 b36e492a e485b3f5 efaf92ce de246f27 2c8f7fcd 8dce80f3 88c2f55e '
     '235c370b bcf308c3 8c21be0f'),
    ('cm_promoter_look5', 'Promoter Girl (look 5)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     'ed030e9a 90831591 e62a7719 f692e241 9a20772d adb206b7 d0ca3df5 776b20b8 2e140e62 72c83830 806b7d17 '
     '2d338191 55bc168d 3845e72b 0246007a c16b785b 9187134f 01f83d44 535c3858 4a8df156 1045854b a6e3a5e0 '
     'c5560645 fa9cd76b 8d523736 8369ceeb 1fd973ac aa68687c 3261c1d3 a822a955 eb10ff11 8c21be0f'),
    ('cm_promoter_look6', 'Promoter Girl (look 6)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     'fd36818c ed030e9a e5623f63 9a20772d adb206b7 2da39bd5 0ccc7c71 776b20b8 8975fffc 72c83830 6675a3a8 '
     '06bed6f8 ed6a773c bc186131 55bc168d 4f49ac80 01f83d44 78dbdd55 e2cf81e3 3c70ef3c a5ae809c e98904df '
     '9cea2dd4 a968f6c6 03266a09 1283a1ae 1dbc4ba4 bc09d20b 23958ff1 485cd2eb ae3c4abb 521ed5d2 8e8b7f92 '
     '8c21be0f'),
    ('cm_promoter_look8', 'Promoter Girl (look 8)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     '9aafe86d 9a20772d adb206b7 aa062d4b 7a55d8ea 90831591 55a08b23 09ab6f99 776b20b8 391fc25f 72c83830 '
     '806b7d17 2d338191 55bc168d 3845e72b 0246007a c16b785b 9187134f 01f83d44 535c3858 4a8df156 1045854b '
     'ab404a14 8d523736 199f1c70 ebd8a787 2e08e739 42e1c9f0 77a82db7 883a2724 8369ceeb f4501057 9e141d59 '
     'df52a148 91d12ec2'),
    ('cm_promoter_look9', 'Promoter Girl (look 9)', '', 'a_f_x_aa_promotergirl_nightlife_mixed_mid_00',
     '32e6191c 4a5d14d7 9a20772d adb206b7 de78ce50 da4d2c04 7b11b8c3 41193c50 25931df4 8975fffc 72c83830 '
     '4a597a36 ab917c53 051385b5 917f47d3 53f9a174 1283a1ae e619434a e2cf81e3 a5c67adc 88d358fe 1dbc4ba4 '
     'a6e3a5e0 d43c001a f3f9c0ed a822a955 c87f27cd 662b740c c1317fdf aaec7c33 4bc22d1f'),
    ('cm_k59', 'Roxy Rashad (look 1)', '', 'cs_nastydimez_roxyrashad',
     'adb206b7 bca6960d 5e77603c 9a20772d 10db4714 81ba8d7b b233fc57 25931df4 72c83830 d16402d4 19c25032 '
     'c0177e17 dd6b31c0 5c398b98 fdc48c88 c441e20c 1ca109c3 96dc8cff 03ff7512 d495c9cc 3e6c15d6 d39ea025 '
     'abdc539c f21716c8 3da66ca2 f8467e9f 830441f3 37bd1cac 778859ce ef2513c3 b323aee6 76dc7729 0ff1d707 '
     '401aa6e3 b224b41c b2d1cedf c3a8131a 098515d3 10591fb9 5131828a a3e9ecd9 3c1dbd9b f4551b5b dfffa234 '
     'e3fd072f'),
    ('cm_k55', 'Roxy Rashad (look 10)', '', 'cs_nastydimez_roxyrashad',
     'adb206b7 bca6960d 5e77603c 9a20772d f1622e88 10db4714 b233fc57 72c83830 14544470 ab69479f 25931df4 '
     'd16402d4 19c25032 c0177e17 dd6b31c0 5c398b98 fdc48c88 c441e20c 1ca109c3 96dc8cff 03ff7512 d495c9cc '
     '3e6c15d6 d39ea025 abdc539c f21716c8 3da66ca2 f8467e9f 830441f3 37bd1cac 778859ce ef2513c3 b323aee6 '
     '76dc7729 0ff1d707 401aa6e3 454daced 7bf8e200 4f166418 10591fb9 b932cb71 e78d82f5 1f1bbeb0 a594966c '
     'e3fd072f'),
    ('cm_k66', 'Roxy Rashad (look 18, fur jacket)', '', 'cs_nastydimez_roxyrashad',
     'adb206b7 bca6960d 5e77603c 9a20772d f1622e88 8e800746 10db4714 72c83830 534012c7 d16402d4 19c25032 '
     'c0177e17 dd6b31c0 5c398b98 fdc48c88 c441e20c 1ca109c3 96dc8cff 03ff7512 d495c9cc 3e6c15d6 d39ea025 '
     'abdc539c f21716c8 3da66ca2 f8467e9f 830441f3 37bd1cac 778859ce ef2513c3 b323aee6 76dc7729 0ff1d707 '
     'b224b41c b2d1cedf c59ef8f3 a3613488 a1f5ca2e cdd9c12d e65f14d3 8319f09b 25e54ed7 e3fd072f'),
    ('cm_k57', 'Roxy Rashad (look 3)', '', 'cs_nastydimez_roxyrashad',
     'adb206b7 bca6960d 5e77603c 9a20772d f1622e88 10db4714 b233fc57 72c83830 25931df4 d16402d4 19c25032 '
     'c0177e17 dd6b31c0 5c398b98 fdc48c88 c441e20c 1ca109c3 96dc8cff 03ff7512 d495c9cc 3e6c15d6 d39ea025 '
     'abdc539c f21716c8 3da66ca2 f8467e9f 830441f3 37bd1cac 778859ce ef2513c3 b323aee6 76dc7729 0ff1d707 '
     '401aa6e3 f9c49714 b2d1cedf 532a4594 10591fb9 b932cb71 e78d82f5 1f1bbeb0 d3907fd4 e3fd072f 9caa9ade '
     'c1f6739e'),
    ('cm_k56', 'Roxy Rashad (look 7)', '', 'cs_nastydimez_roxyrashad',
     'b233fc57 adb206b7 bca6960d 5e77603c 9a20772d 10db4714 dc8c5595 25931df4 72c83830 d16402d4 19c25032 '
     'c0177e17 dd6b31c0 5c398b98 fdc48c88 c441e20c 1ca109c3 96dc8cff 03ff7512 d495c9cc 3e6c15d6 d39ea025 '
     'abdc539c f21716c8 3da66ca2 f8467e9f 830441f3 37bd1cac 778859ce ef2513c3 b323aee6 76dc7729 0ff1d707 '
     '401aa6e3 b224b41c b2d1cedf 10591fb9 5cc34408 6931a198 d032be9b 00f9e728 c1f6739e 6c022a3f f8d03b18 '
     'e3fd072f'),
    ('cm_roxy_look_8', 'Roxy Rashad (look 8)', '', 'cs_nastydimez_roxyrashad',
     'b233fc57 adb206b7 bca6960d 5e77603c 9a20772d f1622e88 10db4714 72c83830 d16402d4 19c25032 c0177e17 '
     'dd6b31c0 5c398b98 fdc48c88 c441e20c 1ca109c3 96dc8cff 03ff7512 d495c9cc 3e6c15d6 d39ea025 abdc539c '
     'f21716c8 3da66ca2 f8467e9f 830441f3 37bd1cac 778859ce ef2513c3 b323aee6 76dc7729 0ff1d707 401aa6e3 '
     'b224b41c b2d1cedf 10591fb9 3c1dbd9b f4551b5b e3fd072f 85407d78 23a82353 f4440918 29a92821'),
    ('cm_dancer_ninenine_3_see_can_be_a_baddie', 'Serena', '', 's_f_y_aa_dancernine1nine_00',
     '2c95832e 5989466c 9a20772d adb206b7 322b1e38 8e800746 69967828 9e2dd625 534012c7 72c83830 8f63638e '
     'a6577e3d 085575a3 32175688 bc186131 76dc7729 e180d739 0ff1d707 22df1f5d 535c3858 3845e72b 3e6c15d6 '
     'e50b1137 10ab62cb e619434a 1045854b 178bb5f3 b5be17ed 7ad9d1d3 cd4ec2e1 18a149b7 bcf308c3 c1f078d6 '
     '7f3ca558 d51fa5d8 8369ceeb ad9d1171 e7055eb5 b348c562'),
    ('cm_k62', 'Vicki (look 0)', '', 'cs_vicki',
     '4d156356 adb206b7 d8e95667 e76ee9cc 9a20772d b233fc57 3f39c350 49ac91c5 103632d5 2ad6cf0d 72c83830 '
     '0e906361 322b75c7 535c3858 4a8df156 3845e72b 55bc168d 01f83d44 9187134f 9c73231c c16b785b 0a4780c5 '
     '4ddc4266 11d8b4d8 112b02cc 614a8cef f55c61e5 25a82663 0505c0fb 222a479c 0f7c9d2b'),
    ('cm_k67', 'Vicki (look 11)', '', 'cs_vicki',
     '4d156356 adb206b7 d8e95667 e76ee9cc 9a20772d b233fc57 3f39c350 49ac91c5 103632d5 2ad6cf0d 72c83830 '
     '0e906361 322b75c7 535c3858 4a8df156 3845e72b 55bc168d 01f83d44 9187134f 9c73231c c16b785b 0a4780c5 '
     '4ddc4266 a18db6f1 035822c8 614a8cef 5981b546 4a3a9b7b 222a479c d4eb5470 fb74931b'),
    ('cm_k68', 'Vicki (look 12)', '', 'cs_vicki',
     '4d156356 adb206b7 d8e95667 e76ee9cc 9a20772d b233fc57 3f39c350 49ac91c5 103632d5 2ad6cf0d 72c83830 '
     '0e906361 322b75c7 535c3858 4a8df156 3845e72b 55bc168d 01f83d44 9187134f 9c73231c c16b785b 0a4780c5 '
     '4ddc4266 ce4dee0e 18b3299a 614a8cef 5981b546 222a479c 54451fcd b9871841 aa0bc8d2 11a1bdcf'),
    ('cm_k60', 'Vicki (look 3)', '', 'cs_vicki',
     '4d156356 adb206b7 d8e95667 e76ee9cc 9a20772d b233fc57 3f39c350 49ac91c5 103632d5 2ad6cf0d 72c83830 '
     '0e906361 322b75c7 535c3858 4a8df156 3845e72b 55bc168d 01f83d44 9187134f 9c73231c c16b785b 0a4780c5 '
     '25f7f467 614a8cef 42df9030 532cd958 2bef8f94 95291f3d 222a479c a617fc3f'),
    ('cm_k65', 'Vicki (look 8)', '', 'cs_vicki',
     '4d156356 adb206b7 d8e95667 e76ee9cc 9a20772d b233fc57 3f39c350 1e21faa6 103632d5 2ad6cf0d 72c83830 '
     '0e906361 322b75c7 535c3858 4a8df156 3845e72b 55bc168d 01f83d44 9187134f 9c73231c c16b785b 0a4780c5 '
     '614a8cef 222a479c 1da8d37c 8927e475 cb81cbef 2bef8f94 7d9f739f'),
)
