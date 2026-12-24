# Save Garage - Copyright (C) 2026 CoreyLyu76 (gta6-save-editor) and NotHGM - GNU GPL v3; NotHGM's parts also carry
# the additional terms in NOTICE. See LICENSE.
"""Native macOS window for the packaged (frozen) app only.

main.py calls run() only when the build is a frozen darwin app (see the gate there); the Windows and Linux apps, the
macOS web zip and the source checkout never reach this file and keep their existing browser behaviour. We start the
engine HTTP server on a background thread with SAVEGARAGE_NO_BROWSER=1 (so it never opens a browser) and, on the main
thread, show the UI in a native WKWebView window via pywebview. Milestones are written to the engine log and to
~/Library/Logs/SaveGarage/native-window.log so a headless build check can read them without a screenshot."""
import json, os, sys, time, threading, urllib.request


def _open_logfile():
    try:
        d = os.path.join(os.path.expanduser('~'), 'Library', 'Logs', 'SaveGarage')
        os.makedirs(d, exist_ok=True)
        return open(os.path.join(d, 'native-window.log'), 'a', encoding='utf-8')
    except Exception:
        return None


_LOG = _open_logfile()


def _say(msg):
    """One milestone line, to stdout (the engine log) and to the native-window log file."""
    line = 'native window: ' + msg
    try:
        print(line, flush=True)
    except Exception:
        pass
    if _LOG is not None:
        try:
            _LOG.write(time.strftime('%Y-%m-%d %H:%M:%S ') + line + '\n')
            _LOG.flush()
        except Exception:
            pass


def _answers(port, timeout=3):
    """Whether a Save Garage answers GET /api/state on this port. Never through a system proxy: one that doesn't leave
    out 127.0.0.1 made this fail until the time was up."""
    try:
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with op.open('http://127.0.0.1:%d/api/state' % port, timeout=timeout) as r:
            return 'titles' in json.loads(r.read().decode('utf-8'))
    except Exception:
        return False


def _wait_for_server(port, timeout=60, engine=None):
    """True once a Save Garage answers on port, or False after timeout seconds or once the engine's thread has ended
    without one."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        alive = engine is None or engine.is_alive()     # read first: an engine that opened the port and ended is asked once more
        if _answers(port):
            return True
        if not alive:
            return False
        time.sleep(0.3)
    return False


SLOW_COPY = 15      # seconds a Save Garage that already has the port gets to answer (app.SLOW_COPY)


def _pick_port(port):
    """The port to use: `port`, or when something that doesn't answer has it (a Save Garage that hangs, another program)
    and nobody chose it, one near it: a Save Garage already there, else a free one (hungcopy-169, as app.main does it)."""
    import bootstrap
    if os.environ.get('SAVEGARAGE_PORT') or bootstrap.port_free('127.0.0.1', port) or _wait_for_server(port, SLOW_COPY):
        return port
    near = range(port + 1, port + 17)
    busy = [p for p in near if not bootstrap.port_free('127.0.0.1', p)]
    got = next((p for p in busy if _answers(p)), None) or next((p for p in near if p not in busy), None)
    if not got:
        return port
    _say('port %d is taken and does not answer; using port %d' % (port, got))
    os.environ['SAVEGARAGE_PORT'] = str(got)       # app reads it when it is imported below
    return got


def run(port):
    """Start the engine in the background and show the native window. Returns only when the window is closed.

    Raises (so main.py can fall back to the browser) if pywebview is not available or the engine doesn't start."""
    import webview                                 # fail fast, before we touch the environment or start the engine
    port = _pick_port(port)
    os.environ['SAVEGARAGE_NO_BROWSER'] = '1'      # the engine must not open a browser: we show the window ourselves
    import app
    engine = threading.Thread(target=app.main, name='engine', daemon=True)
    engine.start()
    url = 'http://127.0.0.1:%d/' % port
    if _wait_for_server(port, engine=engine):
        _say('server up')
    elif not engine.is_alive():                    # it never got going: main.py opens the page in the browser instead
        os.environ.pop('SAVEGARAGE_NO_BROWSER', None)
        raise RuntimeError('the engine stopped before it answered')
    else:
        _say('server did not answer /api/state in time; opening the window anyway')
    window = webview.create_window('Save Garage', url, width=1180, height=820, min_size=(900, 640))
    _say('created')

    def _loaded():
        _say('page loaded')
    try:
        window.events.loaded += _loaded
    except Exception:
        pass
    webview.start()                                # blocks on the main thread until the window is closed
    _say('window closed')
    os._exit(0)                                    # take the engine thread and any workers down with the window
