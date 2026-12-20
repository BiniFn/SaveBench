"""Start and stop a source installation on Windows or Linux."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parent
IDENTITY = hashlib.sha256(str(ROOT).encode()).hexdigest()[:16]
STATE = Path.home() / '.savebench' / ('launcher-' + IDENTITY)
ACTIVE = STATE / 'active'
STOP = STATE / 'stop'


class Stopped(Exception):
    pass


def run_managed(command, cwd, token):
    child = subprocess.Popen(command, cwd=cwd)
    try:
        while child.poll() is None:
            os.utime(ACTIVE, None)
            if STOP.exists() and STOP.read_text() == token:
                raise Stopped()
            time.sleep(0.5)
        return child.returncode
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


def start(platform):
    STATE.mkdir(parents=True, exist_ok=True)
    try:
        with ACTIVE.open('x') as marker:
            token = uuid.uuid4().hex
            marker.write(token)
    except FileExistsError:
        raise SystemExit('SaveBench is already starting or running. Use the stop launcher first.')
    try:
        if platform == 'windows':
            core = ROOT / 'SaveBench-core'
            python = core / '.venv' / 'Scripts' / 'python.exe'
            if not python.exists():
                if run_managed([sys.executable, '-m', 'venv', str(core / '.venv')], core, token):
                    return 1
            if run_managed([str(python), '-m', 'pip', 'install', '-r', 'requirements.txt'], core, token):
                return 1
            return run_managed([str(python), 'engine/main.py', '--open'], core, token)
        elif platform == 'linux':
            return run_managed([str(ROOT / 'run-savebench.sh')], ROOT, token)
        else:
            raise SystemExit('Choose windows or linux.')
    except Stopped:
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        ACTIVE.unlink(missing_ok=True)
        STOP.unlink(missing_ok=True)


def stop():
    if not ACTIVE.exists():
        raise SystemExit('No SaveBench server started by this launcher is running.')
    token = ACTIVE.read_text()
    if time.time() - ACTIVE.stat().st_mtime > 120:
        ACTIVE.unlink(missing_ok=True)
        STOP.unlink(missing_ok=True)
        raise SystemExit('A stale launcher record was cleared. Start SaveBench again.')
    STOP.write_text(token)
    for _ in range(40):
        if not ACTIVE.exists():
            print('SaveBench stopped.')
            return
        time.sleep(0.5)
    raise SystemExit('SaveBench is still stopping. Check the start terminal.')


if __name__ == '__main__':
    try:
        if sys.argv[1] == 'start':
            sys.exit(start(sys.argv[2]))
        elif sys.argv[1] == 'stop':
            stop()
        else:
            raise SystemExit('Use start or stop.')
    except (OSError, subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        sys.exit(1)
