# SaveBench adaptation: ported from Astra XO v2.1.14 for SaveBench.
"""Only programs of the user who runs the editor may use its page and its GarlicSaves relay (2026-12-12).

Without Astra XO's token (the free edition from GitHub, a source run) the page and its API on 127.0.0.1 answered every
program on the computer, those of other user accounts too. On a shared PC another user could start GarlicSaves jobs
with this user's key, PS5 transfers, or Community as this user (the key itself is never sent out). The GarlicSaves relay
(garlic.OracleRelay: a 127.0.0.1 port of its own, which the PS5 transfer asks for keys made with this user's GarlicSaves
key) answered anyone too, also in Astra XO's copy. Found while reviewing GitHub pull request #5 (Linux support).
app.H._local_only() (when there is no token) and garlic.OracleRelay now ask this module:

  Linux    the owner of the program's end of the connection, from /proc/net/tcp and /proc/net/tcp6 (every user may read
           them): this user (and, when this runs as root under sudo or pkexec, the user who started it). An end that no
           program holds any more never counts: a closed socket (inode 0; most kernels then name root as its owner, so a
           program could otherwise send a request, close at once and pass as root) and a TIME_WAIT left-over.
  Windows  the process that created the program's end (GetExtendedTcpTable, as netstat -ano shows it; measured: while
           the connection lives, that process id is not given to another process) gets in when it is
           - this user's (its token names this user; any session, e.g. the user's own SSH login), or
           - on this user's own desktop (this desktop session, never session 0).
           Anything else is out: another user's desktop (fast user switching, Remote Desktop), and in session 0 another
           user's programs (an SSH or remote PowerShell login, a scheduled task) and Windows' services. Without admin
           rights Windows names the user only of this user's own processes (checked on Windows 11, 2026-12-12), so the
           token can only say "this user"; the rest goes by session.
  macOS    not checked yet (allowed, as before): its table (sysctl net.inet.tcp.pcblist_n, as netstat -anv shows it)
           names the owner too, but there is no Mac here to build and test that on.

Root and Windows services are out on purpose: any user can ask some of them to fetch an address (e.g. BITS, the WebDAV
client, the print spooler); a POST of the page needs no body (an empty one starts an upload), and a GET shows the PS5's
address, the job log and a GarlicSaves sign-in code.
Nothing is checked only where this system has no such table at all, or lets no program read it (no /proc/net, or a
locked one; a Windows without the function): nothing another user can bring about. Any other error refuses: a table
that cannot be opened because the editor's open files were used up (another user can open that many connections), or
one that kept growing faster than it could be read.
GSE_ANY_USER=1 turns the page's check off (never the relay's: only the editor's own helpers use it): for a browser on
another system that it refuses (e.g. WSL with a Windows browser), or a security program that passes the page on.

The ports: Python's HTTP server sets SO_REUSEADDR, and on Windows that lets any program, of any user, bind the same
address and port as well: one that was there first got every connection, while the editor started as if all was well
(measured on Windows 11, 2026-12-12: 20 of 20). Server (the page's and the phone door's server) binds with
SO_EXCLUSIVEADDRUSE on Windows instead: no second program binds that address and port while the editor has it (a
program on 0.0.0.0 gets none of the connections to 127.0.0.1: measured too). On Linux and macOS SO_REUSEADDR never
shares a port that is listening. A program of another user account can still listen on the editor's port before the
editor starts, and answer like it: server_ok() tells app.already_running() whether the program on the port is this
user's, so the editor never opens such a page.
"""
import os
import socket
import struct
import sys
import time
from http.server import ThreadingHTTPServer

OFF = os.environ.get('GSE_ANY_USER') == '1'
LINUX = sys.platform.startswith('linux')
WINDOWS = os.name == 'nt'
TIME_WAIT = 6                   # the /proc/net/tcp state of a closed socket's left-over: it has no owner


def allowed(conn, client):
    """May the program at `client` ((ip, port), as accept() named it) use the page through `conn`, this server's socket of
    that connection? True for this user's own programs, and where nothing can be checked; always with GSE_ANY_USER=1."""
    if OFF or conn is None:     # no socket: a test's stand-in request, not a connection
        return True
    return owner_ok(conn, client)


def owner_ok(conn, client):
    """allowed() without GSE_ANY_USER: the GarlicSaves relay asks this (its only callers are the editor's own helpers)."""
    try:
        server = tuple(conn.getsockname()[:2])
    except OSError:
        return False            # the connection is gone already
    client = tuple(client[:2])
    if LINUX:
        return linux_allowed(client, server)
    if WINDOWS:
        return windows_allowed(client, server)
    return True


def server_ok(sock, wait=1.0):
    """Is the program at the other end of `sock` (this program's socket, just connected to a server of this computer,
    nothing sent yet) this user's? The same rules as for a program that asks the page, for the server's end of the
    connection. Linux names its owner only once the server has taken the connection, so this waits up to `wait`
    seconds for a yes. True where nothing can be checked (macOS), and with GSE_ANY_USER=1."""
    if OFF:
        return True
    try:
        me, srv = tuple(sock.getsockname()[:2]), tuple(sock.getpeername()[:2])
    except OSError:
        return False            # the connection is gone already
    if not (LINUX or WINDOWS):
        return True
    end = time.monotonic() + wait
    while True:
        if (linux_allowed if LINUX else windows_allowed)(srv, me):     # the server's end: there srv, the other end me
            return True
        if time.monotonic() >= end:
            return False
        time.sleep(0.02)


class Server(ThreadingHTTPServer):
    """The page's and the phone door's HTTP server: on Windows its address and port are the editor's alone
    (SO_EXCLUSIVEADDRUSE instead of SO_REUSEADDR; see the top of this file). Elsewhere Python's own server."""
    allow_reuse_address = not WINDOWS   # Linux, macOS: a restart may bind while old connections still wait (TIME_WAIT)
    # 2026-12-16: how many connections may wait until the server gets to them. Python's own 5 is too few: the page asks for
    # some 40 files when it opens, and on a busy PC Windows then refused the rest, so the page opened without its Outfits,
    # Share codes and Community cars, and said nothing
    request_queue_size = 128

    def server_bind(self):
        if WINDOWS:
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


# ---------------- Linux ----------------
def linux_allowed(client, server, proc='/proc', uids=None):
    """The socket at `client` connected to `server` is held by a program of one of `uids` (default: my_uids()). The
    tables are read from `proc` (tests give a folder of their own)."""
    try:
        rows = proc_rows(proc)
    except OSError:
        return False            # there, but not readable now (e.g. EMFILE: the editor's open files used up): refuse
    if rows is None:
        return True             # no /proc/net to read at all: nothing to check, as before
    uids = my_uids() if uids is None else uids
    for local, remote, state, uid, inode in rows:
        if local == client and remote == server and state != TIME_WAIT and inode:
            return uid in uids
    return False


def my_uids():
    """This user (the effective one); when this runs as root under sudo or pkexec, also the user who started it."""
    me = {os.geteuid()}
    if os.geteuid() == 0:
        for k in ('SUDO_UID', 'PKEXEC_UID'):
            try:
                me.add(int(os.environ[k]))
            except (KeyError, ValueError):
                pass
    return me


def proc_rows(proc='/proc'):
    """(local, remote, state, uid, inode) of every TCP socket in <proc>/net/tcp and tcp6, each address as (ip, port).
    None when neither file is there, or this system lets no program read them; any other error raises OSError (the
    caller refuses). Inode 0: no program holds the socket any more."""
    rows, found = [], False
    for name in ('tcp', 'tcp6'):
        try:
            f = open(os.path.join(proc, 'net', name), encoding='ascii', errors='replace')
        except (FileNotFoundError, PermissionError):
            continue            # no IPv6 here (no tcp6), no /proc, or a locked /proc/net: the same for every program
        with f:
            lines = f.read().splitlines()[1:]
        found = True
        for line in lines:
            p = line.split()
            try:
                rows.append((proc_addr(p[1]), proc_addr(p[2]), int(p[3], 16), int(p[7]), int(p[9])))
            except (IndexError, ValueError, struct.error, OSError):
                continue
    return rows if found else None


def proc_addr(text):
    """'0100007F:B60E', as the kernel writes it (each 32-bit word of the address in this CPU's byte order, then the
    port), -> ('127.0.0.1', 46606). An IPv4 address in IPv6 form (::ffff:a.b.c.d, a dual-stack socket) comes back as IPv4."""
    hexip, port = text.split(':')
    if len(hexip) not in (8, 32):
        raise ValueError(text)
    raw = b''.join(struct.pack('=I', int(hexip[i:i + 8], 16)) for i in range(0, len(hexip), 8))
    if len(raw) == 16 and raw[:12] == b'\0' * 10 + b'\xff\xff':
        raw = raw[12:]
    return (socket.inet_ntop(socket.AF_INET if len(raw) == 4 else socket.AF_INET6, raw), int(port, 16))


# ---------------- Windows ----------------
def windows_allowed(client, server, rows=None, session_of=None, user_of=None):
    """The process that created the socket at `client` connected to `server` is this user's, or runs on this user's own
    desktop (see the top of this file). `rows` (win_rows()), `session_of` (win_session) and `user_of` (win_user) are for
    tests."""
    session_of, user_of = session_of or win_session, user_of or win_user
    try:
        rows = win_rows(server[1]) if rows is None else rows
        mine = session_of(os.getpid())
    except (OSError, AttributeError):
        return True             # this Windows has no such function (or DLL): nothing to check, as before
    if rows is None or mine is None:
        return True
    for local, remote, pid in rows:
        if local == client and remote == server:
            if not pid:
                return False                            # pid 0: no process holds it any more
            try:
                me = user_of(os.getpid())
                if me is not None and user_of(pid) == me:
                    return True                         # this user's program, in any session
                s = session_of(pid)
                return s is not None and s == mine and s != 0   # a program on this user's own desktop
            except OSError:
                return False
    return False


_WIN = {}


def _win_api():
    """The Windows functions used here, typed once."""
    if not _WIN:
        import ctypes
        from ctypes import wintypes as w
        P = ctypes.POINTER

        def fn(dll, name, res, *args):
            f = getattr(dll, name)
            f.restype, f.argtypes = res, list(args)
            return f
        ip = ctypes.WinDLL('iphlpapi')
        k32 = ctypes.WinDLL('kernel32', use_last_error=True)
        adv = ctypes.WinDLL('advapi32', use_last_error=True)
        wts = ctypes.WinDLL('wtsapi32')
        _WIN.update(
            table=fn(ip, 'GetExtendedTcpTable', w.DWORD, ctypes.c_void_p, P(w.DWORD), w.BOOL, w.ULONG, ctypes.c_int, w.ULONG),
            sid=fn(k32, 'ProcessIdToSessionId', w.BOOL, w.DWORD, P(w.DWORD)),
            procs=fn(wts, 'WTSEnumerateProcessesW', w.BOOL, w.HANDLE, w.DWORD, w.DWORD, P(ctypes.c_void_p), P(w.DWORD)),
            wtsfree=fn(wts, 'WTSFreeMemory', None, ctypes.c_void_p),
            open=fn(k32, 'OpenProcess', w.HANDLE, w.DWORD, w.BOOL, w.DWORD),
            close=fn(k32, 'CloseHandle', w.BOOL, w.HANDLE),
            token=fn(adv, 'OpenProcessToken', w.BOOL, w.HANDLE, w.DWORD, P(w.HANDLE)),
            info=fn(adv, 'GetTokenInformation', w.BOOL, w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD, P(w.DWORD)),
            sidtext=fn(adv, 'ConvertSidToStringSidW', w.BOOL, ctypes.c_void_p, P(ctypes.c_void_p)),
            localfree=fn(k32, 'LocalFree', ctypes.c_void_p, ctypes.c_void_p))
    return _WIN


def win_rows(port=None):
    """(local, remote, pid) of every IPv4 TCP connection (GetExtendedTcpTable, TCP_TABLE_OWNER_PID_CONNECTIONS), only
    those to `port` when one is given. None when this Windows cannot give the table (not supported: nothing to check);
    [] on any other error, and when it kept growing faster than it could be read (connections opened in bulk): both
    refuse. A connection from a dual-stack IPv6 socket to 127.0.0.1 is in it too (checked on Windows 11, 2026-12-12)."""
    import ctypes
    from ctypes import wintypes
    get = _win_api()['table']
    size = wintypes.DWORD(65536)                                     # most PCs' tables fit: one call
    for _ in range(6):
        buf = ctypes.create_string_buffer(size.value + 16384)        # room for connections opened meanwhile
        size = wintypes.DWORD(len(buf))
        rc = get(buf, ctypes.byref(size), False, socket.AF_INET, 4, 0)   # 4: TCP_TABLE_OWNER_PID_CONNECTIONS
        if rc == 0:
            break
        if rc != 122:                                                # 122: ERROR_INSUFFICIENT_BUFFER (size is set)
            return None if rc in (50, 87) else []                    # 50, 87: not supported / no such table here
    else:
        return []
    n = struct.unpack_from('<I', buf, 0)[0]
    if 4 + 24 * n > len(buf):
        return []
    want = None if port is None else socket.htons(port)
    rows = []
    for _state, la, lp, ra, rp, pid in struct.iter_unpack('<6I', memoryview(buf)[4:4 + 24 * n]):   # MIB_TCPROW_OWNER_PID
        if want is not None and (rp & 0xffff) != want:
            continue
        rows.append(((socket.inet_ntoa(struct.pack('<I', la)), socket.ntohs(lp & 0xffff)),
                     (socket.inet_ntoa(struct.pack('<I', ra)), socket.ntohs(rp & 0xffff)), pid))
    return rows


def win_session(pid):
    """The session a process runs in, or None when it is gone (or Windows does not say)."""
    import ctypes
    from ctypes import wintypes
    s = wintypes.DWORD()
    if _win_api()['sid'](pid, ctypes.byref(s)):
        return s.value
    return wts_sessions().get(pid)      # this user may not open it: another user's process, or a service


def wts_sessions():
    """{process id: session} of every process (WTSEnumerateProcessesW, which any user may call); {} when it fails."""
    import ctypes
    from ctypes import wintypes

    class INFO(ctypes.Structure):       # WTS_PROCESS_INFOW
        _fields_ = [('SessionId', wintypes.DWORD), ('ProcessId', wintypes.DWORD), ('pProcessName', wintypes.LPWSTR),
                    ('pUserSid', ctypes.c_void_p)]
    api = _win_api()
    p, n = ctypes.c_void_p(), wintypes.DWORD(0)
    if not api['procs'](None, 0, 1, ctypes.byref(p), ctypes.byref(n)) or not p.value:
        return {}
    try:
        arr = ctypes.cast(p, ctypes.POINTER(INFO))
        return {arr[i].ProcessId: arr[i].SessionId for i in range(n.value)}
    finally:
        api['wtsfree'](p)


def win_user(pid):
    """The user a process runs as (its token's SID, as text), or None when this user may not open it (another user's
    process, a service) or it is gone."""
    import ctypes
    from ctypes import wintypes
    api = _win_api()
    h = api['open'](0x1000, False, pid)                     # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        tok = wintypes.HANDLE()
        if not api['token'](h, 0x8, ctypes.byref(tok)):      # TOKEN_QUERY
            return None
        try:
            n = wintypes.DWORD(0)
            api['info'](tok, 1, None, 0, ctypes.byref(n))   # 1: TokenUser, first its size
            if not n.value:
                return None
            buf = ctypes.create_string_buffer(n.value)
            if not api['info'](tok, 1, buf, n, ctypes.byref(n)):
                return None
            text = ctypes.c_void_p()
            if not api['sidtext'](ctypes.c_void_p.from_buffer(buf).value, ctypes.byref(text)):  # TOKEN_USER starts with the SID
                return None
            try:
                return ctypes.wstring_at(text.value)
            finally:
                api['localfree'](text)
        finally:
            api['close'](tok)
    finally:
        api['close'](h)
