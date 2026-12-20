"""The SaveBench ZIP handoff stays local and starts the companion with the selected archive."""
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
import app  # noqa: E402


class Headers(dict):
    def get_content_type(self):
        return self.get('Content-Type', '').split(';', 1)[0].strip().lower()


class Request:
    def __init__(self, path, payload, *, origin='http://127.0.0.1:7283'):
        self.path = path
        self.client_address = ('127.0.0.1', 54321)
        self.headers = Headers({
            'Content-Length': str(len(payload)),
            'Content-Type': 'application/octet-stream',
            'Host': '127.0.0.1:7283',
            'Origin': origin,
        })
        self.payload = io.BytesIO(payload)
        self.result = None
        self._local_only = lambda: True
        self._octets = lambda n, limit: self.payload.read(n)
        self._json_body = lambda n: json.loads(self.payload.read(n))
        self._send = lambda code, body=None, **_kw: self._record(code, body)
        self._send_fail = lambda error: self._record(400, {'error': error.code, 'detail': error.detail})
        self._do_post = lambda: app.H._do_post(self)
        self._unexpected = lambda error: self._send_fail(error)

    def _record(self, code, body):
        self.result = (code, body)
        return self.result


def archive_bytes():
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('save/sdimg_SAVEDATASARC0001', b'fixture save image')
    return out.getvalue()


class ZipHandoff(unittest.TestCase):
    def _fake_companion(self, temporary):
        root = Path(temporary) / 'GarlicTransfer-upstream'
        root.mkdir(parents=True, exist_ok=True)
        launcher = Path(temporary) / 'run-garlictransfer.sh'
        launcher.write_text('#!/bin/sh\nexit 0\n', encoding='utf-8')
        return root, launcher

    def test_selected_zip_launches_transfer_with_a_private_local_copy(self):
        with tempfile.TemporaryDirectory() as temporary:
            root, launcher = self._fake_companion(temporary)
            request = Request('/api/garlictransfer/open-zip?filename=my%20save.zip', archive_bytes())
            with patch.object(app, 'DATA', Path(temporary)), \
                 patch.object(app, 'GARLIC_TRANSFER_ROOT', root), \
                 patch.object(app, 'GARLIC_TRANSFER_LAUNCHER', launcher), \
                 patch.object(app, 'GARLIC_TRANSFER_PROCESS', None), \
                 patch.object(app.subprocess, 'Popen') as launch:
                launch.return_value.poll.return_value = None
                app.H.do_POST(request)
            code, body = request.result
            self.assertEqual(code, 200)
            self.assertTrue(body['openedZip'])
            self.assertFalse(body['alreadyRunning'])
            self.assertEqual(launch.call_count, 1)
            env = launch.call_args.kwargs['env']
            saved = Path(env['SAVEBENCH_OPEN_ZIP'])
            self.assertTrue(saved.is_file())
            self.assertEqual(saved.parent, Path(temporary) / 'garlic-transfer-inbox')
            with zipfile.ZipFile(saved) as archive:
                self.assertIn('save/sdimg_SAVEDATASARC0001', archive.namelist())

    def test_rejects_a_non_zip_file_without_launching(self):
        request = Request('/api/garlictransfer/open-zip?filename=bad.zip', b'not a zip')
        with tempfile.TemporaryDirectory() as temporary:
            root, launcher = self._fake_companion(temporary)
            with patch.object(app, 'DATA', Path(temporary)), \
                 patch.object(app, 'GARLIC_TRANSFER_ROOT', root), \
                 patch.object(app, 'GARLIC_TRANSFER_LAUNCHER', launcher), \
                 patch.object(app.subprocess, 'Popen') as launch:
                app.H.do_POST(request)
        self.assertEqual(request.result[0], 400)
        launch.assert_not_called()

    def test_rejects_cross_origin_launches(self):
        request = Request('/api/garlictransfer/open-zip?filename=save.zip', archive_bytes(), origin='http://example.com')
        with tempfile.TemporaryDirectory() as temporary:
            root, launcher = self._fake_companion(temporary)
            with patch.object(app, 'DATA', Path(temporary)), \
                 patch.object(app, 'GARLIC_TRANSFER_ROOT', root), \
                 patch.object(app, 'GARLIC_TRANSFER_LAUNCHER', launcher), \
                 patch.object(app.subprocess, 'Popen') as launch:
                app.H.do_POST(request)
        self.assertEqual(request.result[0], 403)
        launch.assert_not_called()


if __name__ == '__main__':
    unittest.main()
