"""Finder launcher for the local SaveBench server on macOS."""
import fcntl
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent
STATE = Path.home() / 'Library' / 'Application Support' / 'SaveBench' / 'launcher'
CONTROL = STATE / 'control.sock'
LOG = Path.home() / 'Library' / 'Logs' / 'SaveBench' / 'server.log'
URL = 'http://127.0.0.1:7283/'


def control(command):
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(2)
            client.connect(str(CONTROL))
            client.sendall(command.encode())
            return client.recv(32).decode()
    except OSError:
        return ''


def page_ready():
    try:
        with urllib.request.urlopen(URL, timeout=2) as response:
            return b'SaveBench' in response.read(32768)
    except (OSError, urllib.error.URLError):
        return False


def serve():
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (STATE / 'launcher.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        CONTROL.unlink(missing_ok=True)
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
            server.bind(str(CONTROL))
            os.chmod(CONTROL, 0o600)
            server.listen(4)
            server.settimeout(0.5)
            child = None
            stopping = False

            def request_stop(*_):
                nonlocal stopping
                stopping = True

            signal.signal(signal.SIGTERM, request_stop)
            signal.signal(signal.SIGINT, request_stop)
            try:
                child = subprocess.Popen([str(ROOT / 'run-savebench.sh'), '--no-browser'], cwd=ROOT)
                while child.poll() is None and not stopping:
                    try:
                        client, _ = server.accept()
                    except socket.timeout:
                        continue
                    with client:
                        client.settimeout(2)
                        try:
                            command = client.recv(32).decode()
                            if command == 'STOP':
                                stopping = True
                            client.sendall(b'OK')
                        except OSError:
                            pass
            finally:
                if child is not None and child.poll() is None:
                    child.terminate()
                    try:
                        child.wait(timeout=15)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.wait()
                CONTROL.unlink(missing_ok=True)


def start():
    if control('STATUS') == 'OK' and page_ready():
        subprocess.run(['/usr/bin/open', URL], check=True)
        return
    if page_ready():
        # A server started from Terminal is already serving this address.
        subprocess.run(['/usr/bin/open', URL], check=True)
        return
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open('ab', buffering=0) as log:
        supervisor = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), 'serve'],
                         cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                         start_new_session=True, close_fds=True)
    for _ in range(240):
        if page_ready():
            subprocess.run(['/usr/bin/open', URL], check=True)
            return
        if supervisor.poll() is not None and not CONTROL.exists():
            raise RuntimeError(f'SaveBench stopped during startup. See {LOG}')
        time.sleep(0.5)
    raise RuntimeError(f'SaveBench did not start. See {LOG}')


def stop():
    if control('STOP') != 'OK':
        raise RuntimeError('No server managed by SaveBench Start.app is running. If you started it in Terminal, press Control-C there.')
    for _ in range(40):
        if not CONTROL.exists():
            return
        time.sleep(0.5)
    raise RuntimeError(f'SaveBench is still shutting down. See {LOG}')


if __name__ == '__main__':
    try:
        {'start': start, 'stop': stop, 'serve': serve}[sys.argv[1]]()
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        sys.exit(1)
