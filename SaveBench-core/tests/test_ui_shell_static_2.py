"""The React bundle uses the existing Python HTTP server and an isolated legacy feature document."""
import email.message
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
import app
import pagecheck


def get(path):
    h = app.H.__new__(app.H)
    h.client_address, h.path, h.command, h.request_version = ('127.0.0.1', 50000), path, 'GET', 'HTTP/1.1'
    h.requestline = 'GET %s HTTP/1.1' % path
    h.headers = email.message.Message()
    h.headers['Host'] = 'localhost'
    h.rfile, h.wfile = io.BytesIO(b''), io.BytesIO()
    h.do_GET()
    head, _, body = h.wfile.getvalue().partition(b'\r\n\r\n')
    lines = head.decode('latin-1').split('\r\n')
    headers = dict(line.split(': ', 1) for line in lines[1:] if ': ' in line)
    return int(lines[0].split()[1]), headers, body


class StaticShell(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ui = Path(self.temp.name) / 'ui'
        self.dist = self.ui / 'dist'
        assets = self.dist / 'assets'
        assets.mkdir(parents=True)
        (self.ui / 'index.html').write_text('<!doctype html><script src="legacy.js"></script>', 'utf-8')
        (self.ui / 'legacy.js').write_bytes(b'legacy')
        (self.ui / 'legacy.html').write_text('<!doctype html><script src="shell-bridge.js"></script>', 'utf-8')
        (self.ui / 'shell-bridge.js').write_bytes(b'bridge')
        (self.ui / 'savebench-workspace.css').write_bytes(b'body{}')
        (self.dist / 'index.html').write_text(
            '<!doctype html><link rel="stylesheet" href="/app/assets/index-a1.css">'
            '<script type="module" src="/app/assets/index-b2.js"></script>', 'utf-8')
        (assets / 'index-a1.css').write_bytes(b'body{}')
        (assets / 'index-b2.js').write_bytes(b'export {};')
        self.patch = patch.object(app, 'UI', self.ui)
        self.patch.start()
        pagecheck._last.update(at=0, root=None, problems=[], said=None)

    def tearDown(self):
        self.patch.stop()
        self.temp.cleanup()

    def test_root_and_app_assets_are_served_from_the_built_bundle(self):
        status, headers, body = get('/')
        self.assertEqual(status, 200)
        self.assertEqual(headers.get('Cache-Control'), 'no-store')
        self.assertIn(b'/app/assets/index-b2.js', body)
        self.assertNotIn(b'legacy.js', body)
        self.assertEqual(get('/index.html')[2], body)
        self.assertEqual(get('/app/')[2], body)
        status, _, js = get('/app/assets/index-b2.js')
        self.assertEqual((status, js), (200, b'export {};'))

    def test_legacy_feature_document_remains_served_and_frameable_only_by_this_origin(self):
        status, headers, body = get('/legacy.html')
        self.assertEqual(status, 200)
        self.assertIn(b'shell-bridge.js', body)
        self.assertIn("frame-ancestors 'self'", headers['Content-Security-Policy'])
        status, headers, _ = get('/index.html')
        self.assertEqual(status, 200)
        self.assertNotIn("frame-ancestors 'self'", headers.get('Content-Security-Policy', ''))

    def test_missing_build_assets_return_the_existing_static_page_diagnostic(self):
        (self.dist / 'assets' / 'index-b2.js').unlink()
        status, _, body = get('/')
        self.assertEqual(status, 200)
        self.assertIn(b'index-b2.js (missing)', body)

    def test_missing_shell_theme_is_part_of_the_existing_update_page_check(self):
        (self.ui / 'savebench-workspace.css').unlink()
        self.assertIn('savebench-workspace.css (missing)', app._ui_extra_problems(self.ui, fresh=True))
        status, _, body = get('/legacy.html')
        self.assertEqual(status, 200)
        self.assertIn(b'savebench-workspace.css (missing)', body)

    def test_shell_bridge_validates_parent_origin_and_keeps_route_payload_small(self):
        bridge = (ROOT / 'ui' / 'shell-bridge.js').read_text('utf-8')
        self.assertIn('event.source !== window.parent', bridge)
        self.assertIn('event.origin !== location.origin', bridge)
        self.assertIn("type: 'savebench:route', view, hash: location.hash", bridge)
        self.assertIn("message.type !== 'savebench:navigate'", bridge)

    def test_api_state_is_still_served_by_the_python_handler(self):
        with patch.object(app, 'public_state', return_value={'version': '1.67.0', 'savebenchVersion': '2.0.0'}):
            status, _, body = get('/api/state')
        self.assertEqual(status, 200)
        self.assertIn(b'"savebenchVersion": "2.0.0"', body)


if __name__ == '__main__':
    unittest.main()
