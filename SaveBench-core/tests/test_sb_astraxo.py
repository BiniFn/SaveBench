"""Unit tests for SaveBench's ported Astra XO v2.1.14 backend modules and unified dispatcher."""
import base64
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))

import sb_astraxo  # noqa: E402
import sb_astraxo_community  # noqa: E402
import car_extras  # noqa: E402


class AstraxoPortTests(unittest.TestCase):
    def test_features_and_gamemodes_catalog(self):
        code, data = sb_astraxo.handle_request('GET', 'features')
        self.assertEqual(code, 200)
        self.assertTrue(data['ok'])
        ids = {f['id'] for f in data['features']}
        for required in ('doctor', 'inspect', 'mysaves', 'explore', 'murals', 'medals',
                         'complete-more', 'timemachine', 'gamemodes', 'scene',
                         'learn-vehicle', 'maskwheel', 'npc-ids', 'share', 'outfit-room', 'car-extras'):
            self.assertIn(required, ids)
        code, gm = sb_astraxo.handle_request('GET', 'gamemodes/list')
        self.assertEqual(code, 200)
        self.assertEqual({m['id'] for m in gm['modes']}, {'tank', 'survivor', 'godfather', 'hunted'})

    def test_all_astraxo_compat_modules_import_without_sgx_errors(self):
        for name in (
            'money', 'save_doctor', 'vehicle_doctor', 'timemachine', 'gamemodes',
            'inspect_save', 'npc_ids', 'sharescan', 'share_route', 'neon_learn',
            'neon_medals', 'murals1010', 'scene', 'mysaves', 'maskwheel',
            'complete_more', 'outfit_room', 'qr', 'storydata', 'explore_trials',
            'characters', 'hostess',
        ):
            mod = __import__(f'astraxo_compat.{name}', fromlist=['*'])
            self.assertIsNotNone(mod)

    def test_no_forbidden_endpoints_or_image_paths(self):
        compat_dir = ROOT / 'engine' / 'astraxo_compat'
        for p in compat_dir.glob('*.py'):
            txt = p.read_text(encoding='utf-8')
            for bad in ('astraxo-api', 'workers.dev', 'sginstall', 'sgbridge', 'CryptProtectData'):
                self.assertNotIn(bad, txt, f'{p.name} should not contain {bad}')
        self.assertFalse((compat_dir / 'neon' / 'pictures').exists())
        self.assertEqual(list(compat_dir.rglob('*.png')), [])
        self.assertEqual(list(compat_dir.rglob('*.webp')), [])
        self.assertEqual(list(compat_dir.rglob('*.jpg')), [])

    def test_car_extras_offline_tables(self):
        for route in ('car-extras/wraps', 'car-extras/stance', 'car-extras/geometry', 'car-extras/wear-proof'):
            code, res = sb_astraxo.handle_request('GET', route, {'limit': ['5']})
            self.assertEqual(code, 200, route)
            self.assertTrue(res['ok'], route)
            self.assertGreater(res['count'], 0, route)
        self.assertTrue(car_extras.get_wraps({'q': 'a', 'limit': '3'})['ok'])

    def test_qr_svg_and_share_scan(self):
        code, res = sb_astraxo.handle_request('POST', 'share/qr', {}, {'text': 'SG2-L-TEST123'})
        self.assertEqual(code, 200)
        self.assertTrue(res['ok'])
        self.assertIn('<svg', res['svg'])
        self.assertIn('</svg>', res['svg'])

        code, scan = sb_astraxo.handle_request('POST', 'share/scan', {}, {'text': 'Check this out: SG2-L-ABC123 and SGBODY1-XYZ'})
        self.assertEqual(code, 200)
        self.assertTrue(scan['ok'])

    def test_mysaves_round_trip_and_path_traversal_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            ctx = {'data_dir': pathlib.Path(tmp)}
            sample = b'JSAV-SYNTHETIC-TEST-SAVE'
            code, created = sb_astraxo.handle_request(
                'POST', 'mysaves/save', {},
                {'name': 'Chapter 1 Test', 'saveBase64': base64.b64encode(sample).decode('ascii')},
                ctx,
            )
            self.assertEqual(code, 200)
            sid = created['item']['id']

            code, listed = sb_astraxo.handle_request('GET', 'mysaves/list', {}, None, ctx)
            self.assertEqual(code, 200)
            self.assertEqual(listed['count'], 1)

            code, renamed = sb_astraxo.handle_request('POST', 'mysaves/rename', {}, {'id': sid, 'name': 'Renamed'}, ctx)
            self.assertEqual(code, 200)
            self.assertEqual(renamed['item']['name'], 'Renamed')

            loaded_holder = {}
            load_ctx = {**ctx, 'apply_save_bytes': lambda b, label: loaded_holder.update(bytes=b, label=label)}
            code, loaded = sb_astraxo.handle_request('POST', 'mysaves/load', {}, {'id': sid}, load_ctx)
            self.assertEqual(code, 200)
            self.assertTrue(loaded['applied'])
            self.assertEqual(loaded_holder['bytes'], sample)

            code, bad = sb_astraxo.handle_request('POST', 'mysaves/delete', {}, {'id': '../escape'}, ctx)
            self.assertEqual(code, 400)
            self.assertFalse(bad['ok'])

            code, deleted = sb_astraxo.handle_request('POST', 'mysaves/delete', {}, {'id': sid}, ctx)
            self.assertEqual(code, 200)
            self.assertEqual(deleted['deleted'], sid)

    def test_mysaves_can_snapshot_and_restore_a_selected_slot(self):
        with tempfile.TemporaryDirectory() as tmp:
            sample = b'JSAV-SELECTED-SLOT-TEST'
            writes = []
            ctx = {
                'data_dir': pathlib.Path(tmp),
                'listSlots': lambda: [{'file': 'slot-a', 'ready': True}],
                'readSlotBytes': lambda slot: sample if slot == 'slot-a' else None,
                'getState': lambda: {'selectionId': 'session-a'},
                'writeSlotBytes': lambda slot, data, summary: writes.append((slot, data, summary)),
            }
            code, created = sb_astraxo.handle_request(
                'POST', 'mysaves/save', {}, {'name': 'Selected slot', 'slot': 'slot-a'}, ctx,
            )
            self.assertEqual(code, 200)
            sid = created['item']['id']

            code, loaded = sb_astraxo.handle_request(
                'POST', 'mysaves/load', {},
                {'id': sid, 'targetSlot': 'slot-a', 'selectionId': 'session-a'}, ctx,
            )
            self.assertEqual(code, 200)
            self.assertTrue(loaded['applied'])
            self.assertEqual(writes[0][0:2], ('slot-a', sample))

            code, rejected = sb_astraxo.handle_request(
                'POST', 'mysaves/load', {},
                {'id': sid, 'targetSlot': 'slot-a', 'selectionId': 'old-session'}, ctx,
            )
            self.assertEqual(code, 400)
            self.assertFalse(rejected['ok'])
            self.assertEqual(len(writes), 1)

    def test_community_login_is_kept_in_memory_and_cleared_on_signout(self):
        sb_astraxo_community.reset()
        answer = {'pass': 'cp1.123.1234567890.' + ('a' * 64), 'exp': 123, 'name': 'TestPlayer', 'user_id': 7}
        with patch.object(sb_astraxo_community, '_server_signin', return_value=answer):
            result = sb_astraxo_community.signin('TestPlayer', 'not-on-disk', True)
        self.assertEqual(result, {'name': 'TestPlayer', 'made': False})
        self.assertEqual(sb_astraxo_community.signed_in(), 'TestPlayer')
        self.assertEqual(sb_astraxo_community._LOGIN['password'], 'not-on-disk')
        sb_astraxo_community.signout()
        self.assertIsNone(sb_astraxo_community.signed_in())
        self.assertIsNone(sb_astraxo_community._LOGIN['password'])

    def test_community_share_and_load_are_scoped_to_the_selected_save_slot(self):
        sample = b'JSAV-SELECTED-COMMUNITY-SLOT'
        writes = []
        ctx = {
            'listSlots': lambda: [{'file': 'slot-a', 'ready': True}],
            'readSlotBytes': lambda slot: sample if slot == 'slot-a' else None,
            'getState': lambda: {'selectionId': 'session-a'},
            'writeSlotBytes': lambda slot, data, summary: writes.append((slot, data, summary)),
        }
        with patch.object(sb_astraxo_community, 'share', return_value='abcdef123456') as shared, \
             patch('astraxo_compat.inspect_save.report', return_value={
                 'basics': {'completion': 45}, 'cars': {'count': 3},
                 'watch': {'ok': True, 'score': 92, 'count': 10, 'problems': []},
             }):
            code, result = sb_astraxo.handle_request(
                'POST', 'community/share', {}, {'slot': 'slot-a', 'title': 'My save'}, ctx,
            )
        self.assertEqual(code, 200)
        self.assertEqual(result['id'], 'abcdef123456')
        self.assertEqual(shared.call_args.args[:4], (sample, 'My save', '', []))
        self.assertEqual(shared.call_args.args[4], {'completion': 45, 'cars': 3, 'doctorScore': 92, 'doctorCount': 10, 'doctorProblems': 0})
        self.assertTrue(shared.call_args.args[5])

        with patch.object(sb_astraxo_community, 'fetch', return_value=sample) as fetched:
            code, result = sb_astraxo.handle_request(
                'POST', 'community/load', {},
                {'id': 'abcdef123456', 'targetSlot': 'slot-a', 'selectionId': 'session-a'}, ctx,
            )
        self.assertEqual(code, 200)
        self.assertTrue(result['applied'])
        fetched.assert_called_once_with('abcdef123456', None, None)
        self.assertEqual(writes[0][0:2], ('slot-a', sample))

        with patch.object(sb_astraxo_community, 'friend_fetch', return_value=(sample, 'Friend')) as friend_fetched:
            code, result = sb_astraxo.handle_request(
                'POST', 'community/friend/load', {},
                {'code': 'ABCD-EFGH', 'targetSlot': 'slot-a', 'selectionId': 'session-a'}, ctx,
            )
        self.assertEqual(code, 200)
        self.assertTrue(result['applied'])
        friend_fetched.assert_called_once_with('ABCDEFGH')
        self.assertEqual(writes[1][0:2], ('slot-a', sample))

    def test_save_required_routes_return_clean_409_without_save(self):
        for route, method in (
            ('doctor/scan', 'POST'), ('inspect', 'GET'), ('explore/info', 'GET'),
            ('murals/check', 'GET'), ('medals/info', 'GET'), ('complete-more/info', 'GET'),
            ('timemachine/info', 'GET'), ('scene/info', 'GET'), ('maskwheel/info', 'GET'),
            ('outfit-room', 'GET'),
        ):
            code, res = sb_astraxo.handle_request(method, route, {}, {}, {})
            self.assertEqual(code, 409, route)
            self.assertEqual(res['error'], 'no_save_loaded', route)

    def test_npc_ids_parse_smoke(self):
        code, res = sb_astraxo.handle_request('POST', 'npc-ids/parse', {}, {'text': '[npc.0]\nname=Test\n'})
        self.assertIn(code, (200, 400))
        self.assertIn('ok', res)


if __name__ == '__main__':
    unittest.main()
