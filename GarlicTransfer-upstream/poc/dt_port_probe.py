"""Port probe for an upload without root on Android.

Android lets an app listen only on ports from 1024 up without root, but the PS5
reaches the transfer source on UDP 1006 (search), TCP 1004 (commands) and TCP
1005 (data). The DDP reply carries ``host-request-port``, so the PS5 might
connect to a higher port if we advertise one (earthonion tried once without
success, so the result is unknown). Run this on a PC on the same network as
the PS5, then open Data Transfer on the PS5:

    python -m poc.dt_port_probe                       # step 1: learn what the PS5 does
    python -m poc.dt_port_probe --unsolicited 192.168.1.50:PORT
                                                      # step 2: answer like a phone without root

Step 1 listens on UDP 1006 like the real source, advertises a high command
port (41004 by default) and listens on 1004, 1005, 41004 and 41005. It logs the
UDP port each PS5 search comes from and every TCP connection, then says what
that means. Step 2 does not use UDP 1006 at all: it sends the reply from a high
port to the PS5 search port found in step 1, as an app without root could.
Nothing is uploaded: connections are closed after their first bytes.
"""

import argparse
import ipaddress
import socket
import sys
import threading
import time
from collections import defaultdict

HOST_ID = b"020000000003"
DEFAULT_ADVERTISE = 41004


def local_ipv4_toward(peer):
    """The local IPv4 the OS would use to reach `peer` ('' if it cannot tell)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect((peer, 9))
            return probe.getsockname()[0]
    except OSError:
        return ""


def ddp_reply(command, request_port, host_name, system_version, address_ip):
    """The source console's answer to a PS5 search (same fields as dt_source)."""
    if command == b"SRCH":
        return (
            b"HTTP/1.1 200 Ok\n"
            b"host-id:" + HOST_ID + b"\n"
            b"host-request-port:" + str(request_port).encode() + b"\n"
            b"device-discovery-protocol-version:00030010\n"
            b"host-type:PS5\n"
            b"host-name:" + host_name + b"\n"
            b"system-version:" + system_version + b"\n"
        )
    if command == b"LAUNCH4":
        mapped = ipaddress.IPv6Address(f"::ffff:{address_ip}").packed if address_ip else bytes(16)
        return (
            b"HTTP/1.1 200 Ok\n"
            b"host-id:" + HOST_ID + b"\n"
            b"host-request-port:" + str(request_port).encode() + b"\n"
            b"device-discovery-protocol-version:00030010\n"
            b"host-network:0\n"
            b"host-address:" + mapped.hex().encode() + b"\n"
        )
    return None


def summarize(events, advertised, unsolicited=False):
    """Plain sentences about what the PS5 did during the probe."""
    lines = []
    searches = [event for event in events if event[0] == "udp"]
    connections = [event for event in events if event[0] == "tcp"]
    if not unsolicited:
        if not searches:
            lines.append("The PS5 never searched. Open Data Transfer on the PS5 while the probe runs "
                         "(Settings > System > System software > Data Transfer).")
        else:
            ports = defaultdict(set)
            for _, ip, port, _command in searches:
                ports[ip].add(port)
            for ip, seen in sorted(ports.items()):
                if len(seen) == 1:
                    port = next(iter(seen))
                    lines.append(f"The PS5 {ip} always searches from UDP port {port}. Next step: "
                                 f"python -m poc.dt_port_probe --unsolicited {ip}:{port}")
                else:
                    lines.append(f"The PS5 {ip} searches from changing UDP ports ({', '.join(map(str, sorted(seen)))}): "
                                 "a phone without root cannot answer it unless it can receive on UDP 1006.")
    hit = {port for _, port, *_ in connections}
    if advertised in hit:
        lines.append(f"The PS5 connected to the advertised port {advertised}: the command port can move above 1024.")
        if advertised + 1 in hit:
            lines.append(f"It also used {advertised + 1} for data.")
    elif 1004 in hit:
        lines.append(f"The PS5 ignored host-request-port {advertised} and connected to 1004.")
    elif connections:
        lines.append("The PS5 connected to: " + ", ".join(str(port) for port in sorted(hit)) + ".")
    else:
        lines.append("The PS5 did not connect. Select \"GarlicTransfer Probe\" in its Data Transfer list "
                     "(if it shows), then run the probe again.")
    return lines


class Probe:
    def __init__(self, args):
        self.args = args
        self.events = []
        self.lock = threading.Lock()
        self.stop = threading.Event()

    def log(self, text):
        print(f"[probe {time.strftime('%H:%M:%S')}] {text}", flush=True)

    def record(self, event):
        with self.lock:
            self.events.append(event)

    def discovery(self, sock):
        name = self.args.host_name.encode()
        version = self.args.system_version.encode()
        sock.settimeout(0.5)
        while not self.stop.is_set():
            try:
                data, (ip, port) = sock.recvfrom(4096)
            except socket.timeout:
                continue
            except OSError:
                return
            command = data.split(b" ", 1)[0]
            self.log(f"UDP {self.args.discovery_port} <- {ip}:{port} {command.decode(errors='replace')}")
            self.record(("udp", ip, port, command))
            reply = ddp_reply(command, self.args.advertise_port, name, version, local_ipv4_toward(ip))
            if reply:
                sock.sendto(reply, (ip, port))

    def unsolicited(self, target):
        ip, port = target
        name = self.args.host_name.encode()
        version = self.args.system_version.encode()
        local = local_ipv4_toward(ip)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind(("0.0.0.0", 0))
            self.log(f"answering {ip}:{port} from UDP {sock.getsockname()[1]} without listening on 1006")
            while not self.stop.is_set():
                for command in (b"SRCH", b"LAUNCH4"):
                    sock.sendto(ddp_reply(command, self.args.advertise_port, name, version, local), (ip, port))
                self.stop.wait(0.5)

    def listen(self, port):
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            server.bind(("0.0.0.0", port))
        except OSError as exc:
            self.log(f"TCP {port}: cannot listen ({exc})")
            server.close()
            return None
        server.listen(4)
        server.settimeout(0.5)
        threading.Thread(target=self.accept, args=(server, port), daemon=True).start()
        self.log(f"TCP {port}: listening")
        return server

    def accept(self, server, port):
        while not self.stop.is_set():
            try:
                client, (ip, peer_port) = server.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            with client:
                client.settimeout(3)
                try:
                    first = client.recv(64)
                except OSError:
                    first = b""
            self.log(f"TCP {port} <- {ip}:{peer_port} first bytes {first.hex() or '(none)'}")
            self.record(("tcp", port, ip, peer_port, first.hex()))


def parse_target(text):
    host, _, port = text.rpartition(":")
    ipaddress.IPv4Address(host)
    number = int(port)
    if not 1 <= number <= 65535:
        raise ValueError("port out of range")
    return host, number


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check which ports the PS5 uses to reach a Data Transfer source.")
    parser.add_argument("--advertise-port", type=int, default=DEFAULT_ADVERTISE,
                        help="command port written in host-request-port (default 41004; data = +1)")
    parser.add_argument("--discovery-port", type=int, default=1006)
    parser.add_argument("--duration", type=int, default=180, help="seconds to listen (default 180)")
    parser.add_argument("--unsolicited", metavar="PS5_IP:PORT",
                        help="do not listen on UDP 1006; send the reply to the PS5 search port found in step 1")
    parser.add_argument("--no-default-ports", action="store_true", help="do not listen on TCP 1004 and 1005")
    parser.add_argument("--host-name", default="GarlicTransfer Probe")
    parser.add_argument("--system-version", default="14200007")
    args = parser.parse_args(argv)
    if not 1024 <= args.advertise_port <= 65534:
        parser.error("--advertise-port must be between 1024 and 65534")
    target = None
    if args.unsolicited:
        try:
            target = parse_target(args.unsolicited)
        except ValueError as exc:
            parser.error(f"--unsolicited needs PS5_IP:PORT ({exc})")

    probe = Probe(args)
    sockets = []
    ports = [args.advertise_port, args.advertise_port + 1]
    if not args.no_default_ports and not target:
        ports = [1004, 1005] + ports
    for port in ports:
        server = probe.listen(port)
        if server:
            sockets.append(server)
    if target:
        threading.Thread(target=probe.unsolicited, args=(target,), daemon=True).start()
    else:
        udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        udp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            udp.bind(("0.0.0.0", args.discovery_port))
        except OSError as exc:
            probe.log(f"UDP {args.discovery_port}: cannot listen ({exc}). Close GarlicTransfer and run again.")
            return 2
        sockets.append(udp)
        threading.Thread(target=probe.discovery, args=(udp,), daemon=True).start()
        probe.log(f"UDP {args.discovery_port}: listening; advertising command port {args.advertise_port}")
    probe.log(f"Open Data Transfer on the PS5 now. Listening for {args.duration} s (Ctrl+C to stop early).")
    try:
        probe.stop.wait(args.duration)
    except KeyboardInterrupt:
        pass
    probe.stop.set()
    for sock in sockets:
        sock.close()
    print("\nResult:")
    for line in summarize(probe.events, args.advertise_port, unsolicited=bool(target)):
        print(f"- {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
