import errno
import ipaddress
import itertools
import socket
import threading
import unittest
from unittest.mock import Mock, patch

from poc.dt_backend import channel_host
from poc.dt_discovery import SRCH, discover_routes


def discovery_address(address):
    return b"host-address:" + ipaddress.IPv6Address(address).packed.hex().encode() + b"\n"


class ChannelHostTests(unittest.TestCase):
    def test_unavailable_interface_falls_back_to_ipv4(self):
        with patch("socket.if_nametoindex", side_effect=OSError("no such interface")):
            self.assertEqual(
                channel_host("192.168.1.20", "wlp4s0", discovery_address("fe80::1234"), True),
                "192.168.1.20",
            )

    def test_interface_name_is_converted_to_a_numeric_scope(self):
        with patch("socket.if_nametoindex", return_value=12):
            self.assertEqual(
                channel_host("192.168.1.20", "Ethernet", discovery_address("fe80::1234"), True),
                "fe80::1234%12",
            )

    def test_ipv4_mapped_response_uses_the_ipv4_channel(self):
        self.assertEqual(
            channel_host("192.168.1.20", "wlp4s0", discovery_address("::ffff:192.168.1.25"), True),
            "192.168.1.20",
        )

    def test_global_ipv6_does_not_need_a_scope(self):
        self.assertEqual(
            channel_host("192.168.1.20", "", discovery_address("2001:db8::1234"), True),
            "2001:db8::1234",
        )


class DiscoveryRouteTests(unittest.TestCase):
    def setUp(self):
        self.servers = []

    def add_server(self, address, port=0):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.bind((address, port))
        except OSError as exc:
            sock.close()
            if exc.errno == errno.EADDRNOTAVAIL:
                self.skipTest(f"loopback address {address} is not configured")
            raise
        sock.settimeout(0.1)
        self.servers.append(sock)

        def serve():
            while True:
                try:
                    request, peer = sock.recvfrom(4096)
                except socket.timeout:
                    continue
                except OSError:
                    return
                if not request.startswith(b"SRCH"):
                    continue
                response = (
                    b"HTTP/1.1 200 Ok\n"
                    + b"host-id:5C843CC6D727\n"
                    + b"host-type:PS5\n"
                    + b"host-name:" + address.encode() + b"\n"
                    + b"host-request-port:1004\n"
                    + b"device-discovery-protocol-version:00030010\n"
                    + b"system-version:13600007\n"
                )
                sock.sendto(response, peer)

        threading.Thread(target=serve, daemon=True).start()
        return sock.getsockname()[1]

    def tearDown(self):
        for sock in self.servers:
            sock.close()

    def test_multiple_bound_routes_collect_every_response(self):
        port = self.add_server("127.0.0.1")
        self.assertEqual(self.add_server("127.0.0.2", port), port)
        consoles = discover_routes([
            ("127.0.0.1", "127.0.0.1"),
            ("127.0.0.1", "127.0.0.2"),
        ], 0.5, port)
        self.assertEqual({item["host"] for item in consoles}, {"127.0.0.1", "127.0.0.2"})

    def test_unbound_directed_route_uses_unicast(self):
        port = self.add_server("127.0.0.1")
        consoles = discover_routes([("", "127.0.0.1")], 0.5, port)
        self.assertEqual(len(consoles), 1)
        self.assertEqual(consoles[0]["host"], "127.0.0.1")
        self.assertEqual(consoles[0]["firmware"], "13600007")


# Function = Console Reply
def console_reply(host="192.0.2.10"):
    return (b"HTTP/1.1 200 Ok\nhost-name:Demo Console\nhost-type:PS5\n"
            b"host-id:AABBCCDDEEFF\nsystem-version:13600007\n", (host, 1006))


class DiscoveryResetTests(unittest.TestCase):
    # Function = Discovery Fixture
    def scan(self, replies, timeout=1, repeating=None, failed_send=False):
        self.sockets = []
        for values in replies:
            sock = Mock()
            pending = iter(values)

            def receive(_size, pending=pending):
                result = next(pending, repeating)
                if result is None:
                    raise BlockingIOError(errno.EWOULDBLOCK, "No queued reply")
                if isinstance(result, BaseException):
                    raise result
                return result

            sock.recvfrom.side_effect = receive
            self.sockets.append(sock)
        if failed_send:
            self.sockets[0].sendto.side_effect = PermissionError(errno.EACCES, "Route unavailable")
        clock = itertools.count()

        def readable(sockets, _write, _errors, wait):
            self.assertGreaterEqual(wait, 0)
            return sockets, [], []

        with patch("poc.dt_discovery.socket.socket", side_effect=self.sockets), \
                patch("poc.dt_discovery.select.select", side_effect=readable) as selected, \
                patch("poc.dt_discovery.time.monotonic", side_effect=lambda: next(clock) / 100):
            result = discover_routes([("", f"192.0.2.{index + 1}") for index in range(len(replies))], timeout)
        self.selected = selected
        return result

    def test_reset_notification_keeps_the_same_socket_listening(self):
        reset = ConnectionResetError(10054, "UDP probe rejected")
        self.assertEqual(self.scan([[reset, console_reply()]]), [{
            "host": "192.0.2.10", "name": "Demo Console", "type": "PS5",
            "hostId": "AABBCCDDEEFF", "firmware": "13600007", "requestPort": "",
            "network": "", "address": "",
        }])
        self.sockets[0].close.assert_called_once()

    def test_other_reset_error_shapes_are_tolerated(self):
        windows = OSError(0, "UDP probe rejected")
        windows.winerror = 10054
        for reset in (windows, OSError(10054, "UDP probe rejected"),
                      ConnectionResetError(errno.ECONNRESET, "UDP probe rejected")):
            with self.subTest(error=reset):
                self.assertEqual(self.scan([[reset, console_reply()]])[0]["host"], "192.0.2.10")
                self.sockets[0].close.assert_called_once()

    def test_reset_on_one_route_keeps_other_console_replies(self):
        reset = ConnectionResetError(10054, "UDP probe rejected")
        result = self.scan([[reset], [console_reply("192.0.2.20")]], repeating=reset)
        self.assertEqual([console["host"] for console in result], ["192.0.2.20"])
        for sock in self.sockets:
            sock.close.assert_called_once()

    def test_reset_after_a_reply_preserves_found_consoles(self):
        result = self.scan([[console_reply(), ConnectionResetError(10054, "UDP probe rejected"),
                             console_reply("192.0.2.20")]])
        self.assertEqual({console["host"] for console in result}, {"192.0.2.10", "192.0.2.20"})

    def test_unrelated_receive_errors_are_reported_and_every_socket_closes(self):
        with self.assertRaises(PermissionError):
            self.scan([[PermissionError(errno.EACCES, "Access denied")], [console_reply()]])
        for sock in self.sockets:
            sock.close.assert_called_once()

    def test_repeated_resets_and_continuous_replies_respect_the_deadline(self):
        for reply in (ConnectionResetError(10054, "UDP probe rejected"), console_reply()):
            with self.subTest(reply=reply):
                self.scan([[]], repeating=reply)
                self.assertLess(self.sockets[0].recvfrom.call_count, 100)
                self.sockets[0].close.assert_called_once()

    def test_expired_deadline_does_not_call_select(self):
        self.assertEqual(self.scan([[console_reply()]], timeout=0), [])
        self.selected.assert_not_called()
        self.sockets[0].close.assert_called_once()

    def test_failed_send_does_not_hide_a_healthy_route(self):
        self.assertEqual(self.scan([[], [console_reply()]], failed_send=True)[0]["host"], "192.0.2.10")
        for sock in self.sockets:
            sock.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
