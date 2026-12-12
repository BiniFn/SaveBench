import argparse
import io
import socket
import time
import unittest
from contextlib import redirect_stdout

from poc import dt_port_probe as probe


def free_port(kind=socket.SOCK_STREAM):
    with socket.socket(socket.AF_INET, kind) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class PortProbeTest(unittest.TestCase):
    def test_replies_advertise_the_chosen_command_port(self):
        search = probe.ddp_reply(b"SRCH", 41004, b"GarlicTransfer Probe", b"14200007", "192.0.2.5")
        self.assertIn(b"host-request-port:41004\n", search)
        self.assertIn(b"host-name:GarlicTransfer Probe\n", search)
        launch = probe.ddp_reply(b"LAUNCH4", 41004, b"x", b"14200007", "192.0.2.5")
        self.assertIn(b"host-address:00000000000000000000ffffc0000205\n", launch)
        self.assertIsNone(probe.ddp_reply(b"OTHER", 41004, b"x", b"1", ""))

    def test_summary_explains_each_outcome(self):
        self.assertIn("never searched", probe.summarize([], 41004)[0])
        fixed = [("udp", "192.0.2.9", 50123, b"SRCH"), ("udp", "192.0.2.9", 50123, b"SRCH"), ("tcp", 41004, "192.0.2.9", 6000, "")]
        lines = probe.summarize(fixed, 41004)
        self.assertIn("always searches from UDP port 50123", lines[0])
        self.assertIn("--unsolicited 192.0.2.9:50123", lines[0])
        self.assertIn("connected to the advertised port 41004", lines[1])
        moving = [("udp", "192.0.2.9", 1, b"SRCH"), ("udp", "192.0.2.9", 2, b"SRCH"), ("tcp", 1004, "192.0.2.9", 6000, "")]
        lines = probe.summarize(moving, 41004)
        self.assertIn("changing UDP ports", lines[0])
        self.assertIn("ignored host-request-port 41004", lines[1])
        self.assertIn("did not connect", probe.summarize([], 41004, unsolicited=True)[0])

    def test_a_search_gets_the_reply_and_a_connection_is_logged(self):
        args = argparse.Namespace(advertise_port=free_port(), discovery_port=free_port(socket.SOCK_DGRAM),
                                  host_name="GarlicTransfer Probe", system_version="14200007")
        run = probe.Probe(args)
        with redirect_stdout(io.StringIO()):
            server = run.listen(args.advertise_port)
            udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            udp.bind(("127.0.0.1", args.discovery_port))
            import threading
            threading.Thread(target=run.discovery, args=(udp,), daemon=True).start()
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as ps5:
                ps5.settimeout(3)
                ps5.sendto(b"SRCH * HTTP/1.1\n", ("127.0.0.1", args.discovery_port))
                reply, _ = ps5.recvfrom(4096)
            with socket.create_connection(("127.0.0.1", args.advertise_port), timeout=3) as command:
                command.sendall(b"\x01\x02")
            deadline = time.time() + 3
            while time.time() < deadline and not any(event[0] == "tcp" for event in run.events):
                time.sleep(0.05)
            run.stop.set()
            server.close()
            udp.close()
        self.assertIn(f"host-request-port:{args.advertise_port}".encode(), reply)
        self.assertEqual([event[0] for event in run.events], ["udp", "tcp"])
        self.assertEqual(run.events[1][4], "0102")


if __name__ == "__main__":
    unittest.main()
