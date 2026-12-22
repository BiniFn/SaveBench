"""Hash input: an optional leading 0x/0X is accepted everywhere a user types or pastes a hash, and a pasted
0x-prefixed code parses to the same value as the bare code (GitHub #312, 1.67.0, hash0x-167).

Before this, equip.parse_hash (Equip item by hash / the Outfit editor's "Add any item" by code) and
charlooksadd._model (the Kerosene "Add a character" box) matched a lower-case "0x" literal only, so a pasted
"0XE7A05F8B" was refused while "0xE7A05F8B" and "E7A05F8B" worked. The custom-hash parser (charlookshash.parse)
and itemcode.parse already lower-cased first and are checked here too, so every typed-hash field stays in step.
A field that also takes a NAME (equip never; itemcode and the Kerosene model) still reads a non-hex name as a
name: the 0x handling never turns a bare name into a hash."""
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import unittest

import synth  # noqa: F401  (puts engine/ on the path)
import charlooksadd as CA
import charlookshash as AH
import equip
import featurelib as fl
import itemcode


# the same eight-hex code spelled four ways: bare, bare upper, 0x, 0X (and mixed case after the prefix)
CODE = 0xe7a05f8b
SPELLINGS = ('e7a05f8b', 'E7A05F8B', '0xe7a05f8b', '0xE7A05F8B', '0Xe7a05f8b', '0XE7A05F8B')


class ZeroX(unittest.TestCase):
    def test_charlookshash_parse(self):
        """Custom hash field (NPC swap): every spelling is the same hex value; 0x/0X never read as a name."""
        for t in SPELLINGS:
            self.assertEqual(AH.parse(t), (CODE, 'hex'), t)

    def test_equip_parse_hash(self):
        """Equip item by hash / Add any item by code: every spelling is the same int (0X used to be bad_hash)."""
        for t in SPELLINGS:
            self.assertEqual(equip.parse_hash(t), CODE, t)
        # whitespace around a 0X-prefixed code is still trimmed
        self.assertEqual(equip.parse_hash('  0XE7A05F8B  '), CODE)

    def test_itemcode_parse(self):
        """Add by item code: every spelling is the same hash and reads as a hash (no internal name)."""
        for t in SPELLINGS:
            self.assertEqual(itemcode.parse(t), (CODE, None), t)

    def test_kerosene_model_hash(self):
        """Add a character (Kerosene) model: a 0x/0X 64-bit model hash is stored the same, the prefix normalised."""
        self.assertEqual(CA._model('0x1a2b3c4d5e6f7a8b'), '0x1a2b3c4d5e6f7a8b')
        self.assertEqual(CA._model('0X1a2b3c4d5e6f7a8b'), '0x1a2b3c4d5e6f7a8b')   # 0X now accepted, same as 0x
        self.assertEqual(CA._model('0x1A2B3C4D'), CA._model('0X1A2B3C4D'))

    def test_kerosene_kit_hex(self):
        """Add a character (Kerosene) kit code: an item's 0x/0X prefix is stripped to the bare eight hex digits."""
        for t in SPELLINGS:
            self.assertEqual(CA._hex8(t), 'e7a05f8b', t)

    def test_name_input_unaffected(self):
        """A non-hex NAME is still read as a name, never 0x-stripped into a hash (no regression)."""
        # charlookshash: a name is joaat'd (how == 'name'), not treated as hex
        self.assertEqual(AH.parse('base'), (fl.joaat('base'), 'name'))
        self.assertEqual(AH.parse('garment_s01_x')[1], 'name')
        # itemcode: an internal name is returned as the name, hashed with joaat
        h, n = itemcode.parse('garment_s01_x')
        self.assertEqual((h, n), (fl.joaat('garment_s01_x'), 'garment_s01_x'))
        # the Kerosene model field legitimately takes a model name (cs_*/s_*/...): left as the name, not a hash
        self.assertEqual(CA._model('cs_mandy'), 'cs_mandy')
        # a bare non-eight-hex token is a name, not a short hash (a bare hash is exactly eight hex digits: unchanged)
        self.assertEqual(AH.parse('abcd')[1], 'name')             # 4 hex bare: a name, not a hash
        self.assertEqual(AH.parse('abcdef12'), (0xabcdef12, 'hex'))
        # equip takes a hash only: a name is bad_hash, with or without an accidental 0x
        for bad in ('base', 'cs_mandy', '0xZZ', '0Xghijklmn'):
            with self.assertRaises(fl.FeatureError):
                equip.parse_hash(bad)


if __name__ == '__main__':
    unittest.main()
