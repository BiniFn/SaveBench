"""Opt out of Mandy's two face decals on a synthetic save. No console data."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_mandysave_157 as M
import charlooks as L
import featurelib as fl
import savedit

MARKS = {'a28df068', 'bdee046e'}


class MandyNoDecals(unittest.TestCase):
    def test_only_two_face_decals_removed(self):
        b = M.save()
        for parts in (['face'], ['face', 'body'], ['face', 'hair', 'body'], list(L.PARTS)):
            with self.subTest(parts=parts):
                pick = dict(preset='mandy', parts=parts)
                normal, _ = M.go(b, **pick)
                clean, log = M.go(b, **pick, omitMandyDecals=True)
                self.assertTrue(log[0]['omitMandyDecals'])
                for slot in (M.LOOK, M.LOOK2, M.WORN, M.SAVED):
                    self.assertEqual(M.kits(clean, slot), [k for k in M.kits(normal, slot) if k not in MARKS])
                self.assertEqual(M.cache_ids(normal), M.cache_ids(clean))
                self.assertEqual(M.kits(normal, M.WORN), M.kits(clean, M.WORN))
                if 'body' in parts:
                    self.assertIn('d7ecebfc', M.kits(clean, M.LOOK))
                self.assertFalse(MARKS.intersection(L.read(clean, lazy=True)['characters']['lucia']['lookTattoos']))
                self.assertEqual(M.ent(normal, 'jason'), M.ent(clean, 'jason'))
                # Re-editing retains the longer input file's trailing zero padding.
                edited = M.go(normal, **pick, omitMandyDecals=True)[0]
                self.assertEqual(edited, clean.ljust(len(normal), b'\0'))
                self.assertEqual(M.go(clean, **pick, omitMandyDecals=True), (clean, []))
                self.assertEqual(M.go(clean, **pick)[0], normal)
                self.assertEqual(M.go(b, **pick, omitMandyDecals=False)[0], normal)

    def test_preserves_adjusted_sliders(self):
        b = M.save()
        kit, layer = next(iter(L.SLIDER_KITS.items()))
        pick = dict(preset='mandy', shape={layer: kit})
        normal, _ = M.go(b, **pick)
        clean, _ = M.go(b, **pick, omitMandyDecals=True)
        before, after = [L.read(x, lazy=True)['characters']['lucia']['shape'] for x in (normal, clean)]
        self.assertEqual(before[layer], kit)
        self.assertEqual(after, before)

    def test_save_and_restore(self):
        b = M.save(ptr=M.SAVED)
        own = L.read(b)['characters']['lucia']['own']

        def edit(data, **pick):
            return savedit.apply(data, {'charLooks': {'experimental': True, 'lucia': pick}})[0]

        out = edit(b, preset='mandy', omitMandyDecals=True)
        self.assertEqual(L.read(out, lazy=True)['characters']['lucia']['now'], 'mandy')
        self.assertEqual(edit(out, restore=own), b)

    def test_only_mandy_with_face(self):
        for who, pick in [('jason', {'preset': 'mandy'}), ('lucia', {'preset': 'vicki'}),
                          ('lucia', {'preset': 'mandy', 'parts': ['hair']}),
                          ('lucia', {'preset': 'own'}), ('lucia', {})]:
            with self.assertRaises(fl.FeatureError):
                L._choice(who, dict(pick, omitMandyDecals=True))
        with self.assertRaises(fl.FeatureError):
            L._choice('lucia', dict(preset='mandy', omitMandyDecals=1))
