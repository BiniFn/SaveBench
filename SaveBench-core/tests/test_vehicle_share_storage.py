"""Share only the stored configuration of personal and phone-list vehicles. Synthetic saves only."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_vehicle_share as tv
import test_garage_remove as tr
import test_sharelivery_158 as liv
import featurelib as fl
import garage as g
import vehicleshare as vs
import synth


def outside(**changes):
    return dict({'model': 'comet7', 'storage': 'pool', 'key': 0x2001, 'serial': 0x7001,
                 'plate': b'GT3  RSS', 'street': True, 'kids': [tr.TRUNK]}, **changes)


class StorageShare(unittest.TestCase):
    def test_api_download_code_and_import_into_another_save(self):
        original = tr._make_phone_save([outside(), outside(model='volatus', storage='personal',
                                       key=0x2002, serial=0x7002, kids=[], plate=b'BOB  RU ')],
                                       tracked_serials=(0x7002,))
        phone, active = g.read(original)['vehicles'][1:]
        self.assertTrue(phone['shareable'] and active['shareable'] and active['tracked'])
        self.assertFalse(phone['plateEdit'] or active['plateEdit'])
        api = tv.Api('test_share_then_import')
        api.setUp()
        self.addCleanup(api.tearDown)
        path = pathlib.Path(api.tmp.name) / 'SARC0001'
        path.write_bytes(original)
        status, result = api.post('/api/garage/share', {'keys': ['00001001', '00002001', '00002002']})
        self.assertEqual(status, 200)
        self.assertFalse(result['tested'])
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(len(result['cars']), 3)
        self.assertEqual(result['cars'][0]['code'], vs.export(original, '00001001')['code'])
        parsed = vs.parse_file(result['file'])
        target = tv.car_save()
        for i in (1, 2):
            c = result['cars'][i]
            self.assertIsNone(c['spot'])
            self.assertEqual(c['car'], vs.decode(c['code']))
            self.assertEqual(c['car'], {k: v for k, v in parsed[i].items() if k != 'label'})
            self.assertFalse({'guid', 'key', 'serial', 'owner', 'condition', 'tracked'} & c['car'].keys())
            out, log = g.apply(target, {'shared': [{'code': c['code'], 'spot': liv.free_spot(target)}],
                                        'experimental': True})
            key = next(x['key'] for x in log if x.get('step') == 'shared')
            self.assertEqual(vs.export(out, key)['car'], liv.with_trunk(c['car']))
        self.assertEqual(path.read_bytes(), original)

    def test_ambiguous_missing_mismatched_and_restricted(self):
        for cars, reason in [
            ([outside(missing_record=True)], 'share_no_record'),
            ([outside(), outside(serial=0x7003, storage='personal')], 'record_shared'),
            ([outside(rec_model='volatus')], 'share_unsupported'),
            ([outside(model='dominatorbuggy')], 'share_edition_car'),
            ([outside(model='crane')], 'model_held_back'),
            ([outside(kids=[(g.S_TRUNK, 0x0badf00e)])], 'share_foreign_row'),
            ([outside(kids=[(g.J('slotid_vmod_chavosxs_base_bumper_f') & g.M32, 0x77)])], 'share_wrong_part'),
        ]:
            with self.subTest(reason=reason):
                b = tr._make_phone_save(cars)
                car = g.read(b)['vehicles'][1]
                self.assertFalse(car['shareable'])
                self.assertEqual(car['shareWhy'], reason)
                self.assertEqual(tv.err(vs.share, b, ['00002001']), reason)

    def test_bad_checksum_and_active_garage_row(self):
        s = fl.Save(tr._make_phone_save([outside()], tracked_serials=(0x5000,)))
        records = fl.payload(s.text(g.SEC_VEH), g.SEC_VEH)
        records[g.K_RECORDS][-1][g.K_REC_CRC] ^= 1
        s.set_text(g.SEC_VEH, synth.code_section(g.SEC_VEH, records))
        b = s.build()
        self.assertFalse(g.read(b)['vehicles'][1]['shareable'])
        self.assertEqual(tv.err(vs.share, b, ['00002001']), 'share_no_record')
        self.assertEqual(tv.err(vs.share, b, ['00001001']), 'vehicle_active')
