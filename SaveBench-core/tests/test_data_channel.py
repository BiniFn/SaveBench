"""Data channel connection fallback and retry after PS5 Data Transfer approval (vendor/poc/dt_backend.py)."""
import sys
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'vendor'))
from poc import dt_backend
from poc import dt_download


class DataChannel(unittest.TestCase):
    def test_falls_back_to_ipv4_when_ipv6_command_port_refuses(self):
        opened = object()

        def fake_channel(host, port, oracle_host, oracle_port, version):
            if ':' in host:
                raise dt_download.ChannelConnectRefused(61, 'Connection refused')
            return opened

        with patch.object(dt_backend, 'DtChannel', side_effect=fake_channel) as channel, \
                patch.object(dt_backend, 'emit'):
            result = dt_backend.open_command_channel('fe80::1%14', '192.0.2.10', '192.0.2.20', 9022, 0x140)
        self.assertIs(result, opened)
        self.assertEqual([(call.args[0], call.args[1], call.kwargs['version'])
                          for call in channel.call_args_list],
                         [('fe80::1%14', 1004, 0x140), ('192.0.2.10', 1004, 0x140)])

    def test_retries_command_port_refusal_with_a_bounded_window(self):
        opened = object()
        attempts = [dt_download.ChannelConnectRefused(61, 'Connection refused'),
                    dt_download.ChannelConnectRefused(61, 'Connection refused'), opened]

        with patch.object(dt_backend, 'DtChannel', side_effect=attempts) as channel, \
                patch.object(dt_backend, 'emit'), patch.object(dt_backend.time, 'sleep') as sleep:
            result = dt_backend.open_command_channel('fe80::1%14', '192.0.2.10', '192.0.2.20', 9022,
                                                     0x140, wait_seconds=2)
        self.assertIs(result, opened)
        self.assertEqual([call.args[1] for call in channel.call_args_list], [1004, 1004, 1004])
        self.assertEqual([call.kwargs['version'] for call in channel.call_args_list], [0x140, 0x140, 0x140])
        sleep.assert_called_once_with(2)

    def test_command_port_refusal_stops_when_wait_expires(self):
        with patch.object(dt_backend, 'DtChannel', side_effect=dt_download.ChannelConnectRefused(61, 'refused')) as channel, \
                patch.object(dt_backend, 'emit'), patch.object(dt_backend.time, 'sleep') as sleep:
            with self.assertRaisesRegex(ConnectionRefusedError, 'command port 1004 refused'):
                dt_backend.open_command_channel('fe80::1%14', '192.0.2.10', '192.0.2.20', 9022,
                                                0x140, wait_seconds=0)
        self.assertEqual(channel.call_count, 2)
        sleep.assert_not_called()

    def test_refused_command_port_is_not_logged_as_open(self):
        with patch.object(dt_backend, 'DtChannel', side_effect=dt_download.ChannelConnectRefused(61, 'refused')), \
                patch.object(dt_backend, 'emit') as emit:
            with self.assertRaises(ConnectionRefusedError):
                dt_backend.open_command_channel('192.0.2.10', '192.0.2.10', '192.0.2.20', 9022,
                                                0x140, wait_seconds=0)
        messages = [call.kwargs.get('message') for call in emit.call_args_list]
        self.assertNotIn('Command channel (TCP 1004): open.', messages)

    def test_download_command_refusal_keeps_discovery_and_power_values(self):
        response = (b'HTTP/1.1 200 OK\r\nsystem-version:14420001\r\n'
                    b'host-id:5C96661F7C1A\r\n')
        command = type('Command', (), {
            'requests': [],
            'request': lambda self, cmd, body: (self.requests.append((cmd, body)) or 7),
            'response': lambda self, cmd, sub: (0x17, b''),
            'close': lambda self: None,
        })()
        calls = []

        def fake_channel(host, port, oracle_host, oracle_port, version):
            calls.append((host, port, version))
            if ':' in host:
                raise dt_download.ChannelConnectRefused(61, 'Connection refused')
            return command

        with tempfile.TemporaryDirectory() as tmp:
            prefix = Path(tmp) / 'pairing-prefix.bin'
            prefix.write_bytes(bytes(range(32)))
            options = {
                'oracleHost': '127.0.0.1', 'oraclePort': 9022,
                'clientHost': '192.0.2.10', 'interface': 'en0',
                'output': str(Path(tmp) / 'transfer'), 'preferIpv6': True,
                'hostId': '5C96661F7C1A', 'systemVersion': '14420001',
                'approvalPrefixPath': str(prefix),
            }
            with patch.object(dt_backend, 'launch_console', return_value=response), \
                    patch.object(dt_backend, 'channel_host', return_value='fe80::1%14'), \
                    patch.object(dt_backend, 'DtChannel', side_effect=fake_channel), \
                    patch.object(dt_backend, 'emit') as emit:
                with self.assertRaisesRegex(RuntimeError, 'hardware mismatch'):
                    dt_backend.download(options)

        self.assertEqual(calls, [('fe80::1%14', 1004, 0x140), ('192.0.2.10', 1004, 0x140)])
        messages = [call.kwargs.get('message') for call in emit.call_args_list]
        self.assertIn('Opening Data Transfer channel.', messages)
        self.assertIn('Command channel (TCP 1004): open.', messages)
        self.assertNotIn('Encrypted channel: fe80::1%14', messages)
        self.assertEqual(command.requests[0][0], 0x91)
        body = command.requests[0][1]
        self.assertEqual(struct.unpack_from('<I', body, 44)[0], 3)
        self.assertEqual(struct.unpack_from('<I', body, 76)[0], 0x14420001)
        self.assertEqual(struct.unpack_from('<I', body, 84)[0], 0x14420001)

    def test_falls_back_to_ipv4_when_ipv6_data_port_refuses(self):
        opened = object()

        def fake_channel(host, port, oracle_host, oracle_port, version):
            if ':' in host:
                raise dt_download.ChannelConnectRefused(61, 'Connection refused')
            return opened

        with patch.object(dt_backend, 'DtChannel', side_effect=fake_channel) as channel, \
                patch.object(dt_backend, 'emit'):
            result = dt_backend.open_data_channel('fe80::1%14', '192.0.2.10', '192.0.2.20', 9022, 0x140)
        self.assertIs(result, opened)
        self.assertEqual([call.args[0] for call in channel.call_args_list], ['fe80::1%14', '192.0.2.10'])

    def test_retries_until_data_port_opens(self):
        opened = object()
        attempts = [dt_download.ChannelConnectRefused(61, 'Connection refused'), opened]

        with patch.object(dt_backend, 'DtChannel', side_effect=attempts), \
                patch.object(dt_backend, 'emit'), patch.object(dt_backend.time, 'sleep') as sleep:
            result = dt_backend.open_data_channel('192.0.2.10', '192.0.2.10', '192.0.2.20', 9022, 0x140)
        self.assertIs(result, opened)
        sleep.assert_called_once_with(2)

    def test_gives_up_after_wait_expires(self):
        with patch.object(dt_backend, 'DtChannel', side_effect=dt_download.ChannelConnectRefused(61, 'refused')), \
                patch.object(dt_backend, 'emit'), patch.object(dt_backend.time, 'sleep'):
            with self.assertRaises(ConnectionRefusedError):
                dt_backend.open_data_channel('192.0.2.10', '192.0.2.10', '192.0.2.20', 9022, 0x140, wait_seconds=0)

    def test_command_retry_does_not_retry_local_oracle_refusal(self):
        error = ConnectionRefusedError(61, 'local oracle refused')
        with patch.object(dt_backend, 'DtChannel', side_effect=error) as channel, \
                patch.object(dt_backend, 'emit'), patch.object(dt_backend.time, 'sleep') as sleep:
            with self.assertRaisesRegex(ConnectionRefusedError, 'local oracle refused'):
                dt_backend.open_command_channel('192.0.2.10', '192.0.2.10', '127.0.0.1', 9022, 0x140,
                                                wait_seconds=120)
        channel.assert_called_once()
        sleep.assert_not_called()

    def test_dt_channel_closes_console_socket_after_local_oracle_failure(self):
        class Socket:
            closed = False

            def settimeout(self, value):
                pass

            def sendall(self, value):
                pass

            def close(self):
                self.closed = True

        sock = Socket()
        with patch.object(dt_download.socket, 'create_connection', return_value=sock), \
                patch.object(dt_download.os, 'urandom', return_value=bytes(16)), \
                patch.object(dt_download, 'recv_exact', return_value=bytes(64)), \
                patch.object(dt_download, 'derive_with_oracle', side_effect=ConnectionRefusedError(61, 'oracle')):
            with self.assertRaisesRegex(ConnectionRefusedError, 'oracle'):
                dt_download.DtChannel('192.0.2.10', 1004, '127.0.0.1', 9022, version=0x140)
        self.assertTrue(sock.closed)

    def test_dt_channel_marks_only_remote_connect_refusal(self):
        with patch.object(dt_download.socket, 'create_connection', side_effect=ConnectionRefusedError(61, 'console')):
            with self.assertRaises(dt_download.ChannelConnectRefused):
                dt_download.DtChannel('192.0.2.10', 1004, '127.0.0.1', 9022, version=0x140)


if __name__ == '__main__':
    unittest.main()
