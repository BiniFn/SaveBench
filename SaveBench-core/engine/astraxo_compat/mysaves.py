# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
# GPL-3.0 with the additional terms in NOTICE.md: whoever copies this keeps these two lines.
r"""My saves (Trial, 2.1.8). Users on Discord (the owner agreed): "how can I edit again without having to download the save
game again and again ... such a waste of time". Every edit was: download from the PS5, edit, upload.

A download always stayed on this PC: DATA\consoles\<PS5>\sessions\<time>\ holds the transfer library (lib\: what Upload
sends), the PS5's own files (orig\), the unlocked saves (dec\) and what a Prepare made (mod\ and its notes). My saves lists
those downloads and opens one again, with no download. It adds no store of its own for saves:

  kept save     a download of one PS5 user (job_download's session folder), with every save that user had then
  working copy  "Edit again", "Send to my PS5" and "Go back" never change a download or an older copy: the version is copied
                into a new session folder <time>-my (WORK_RE; not a download's name, so restore_session, the time-zone guess
                (_tz_sessions), download_old and Save Swap's list leave it alone) and that copy is opened. Its unlocked saves
                (dec\) are what the version holds, an earlier Prepare included, and its transfer library is the version's: the
                next edit starts from the last one (edits stack). Its orig\ is that library as copied, so Restore original
                undoes this round only. mysaves.json there says which download (root) and copy (from) it came from, the
                PS5's save time of that download (ps5Saved0) and the PS5 check.
  versions      the download and every copy made from it that holds a change or went up; Go back copies one of them again
                (nothing is deleted, the newer ones stay)
  profile       Keep as profile: one save under a name ("100% save", "Bella look") in Documents\GTA VI Saves\<date> - <name>\,
                where the library editor writes its saves too; Save Swap lists it (swap_sources), so it goes into any save
  saved file    Save to a file: one ZIP in Documents\GTA VI Saves\Shared saves\ with the game file (never sce_sys: as
                Community and Share with Friends send only the game file) and a card (astraxo-save.json: whose, which save).
                Open a save file takes it back (job_swap_folder, as Save Swap's Add a folder; the card is read too), and
                Use in my save puts it into a save of the user through Save Swap (job_swap: the target keeps its own
                sce_sys and account, the user's own save is kept first, the region converter): never another account's
                encrypted save into a transfer library.

SAFETY: "Send to my PS5". Upload sends every save of the download, and the user deletes the PS5's GTA VI save first, so a
kept copy older than what the PS5 has would replace progress made since. Before an upload of a working copy (gate, the
/api/upload hook) the PS5's save time is read (job_check: the PS5's save list only, as Refresh from PS5 reads it; the power
button, then the PS5 restarts): the PS5's last_modified_time of this user's GTA VI saves (users_savedata_tbl, UTC seconds,
checked on this PC's own downloads: 6 minutes before the download) against the time this copy came from: the download's
PS5 time, or the copy's last Upload when it went up later (the PS5 then held this copy), whichever is later, MARGIN for the
two clocks. Newer: the page says so plainly with the PS5's time and makes the user choose (Download the new one first, or
Send anyway: consent for that very check). The engine refuses the upload otherwise (mysaves_check). A check counts
CHECK_FOR seconds. The existing upload path is not changed: the same job_upload, its account and price checks.

ONE RESTART? (2.1.10; a user: "I still have to restart the PS5", the owner asked for the check and the send in one PS5
session.) PS5 Data Transfer cannot do that, so the check keeps its own restart and the page says it is normal (msCheck3,
msCheckWhy). The PS5's save time is only in its own save list, and the PS5 gives that list only as the console that sends:
after the power-button press (0x91 answers 33 until then; its data port opens only after it, dt_backend.open_data_channel)
it is in Data Transfer mode, and it leaves that mode only by restarting (DisconnectPS5, dt_backend.disconnect_console). An
upload is the other way round: the PS5 receives, asks this PC for its list and its files, and tells nothing of its own (in
the 171 uploads logged on the owner's PC, 2026-11-25 to 12-19, it sent only 0x91 / 0x93 power requests, 0xA0, 0xA1, 0xB0
(one same value in all), 0xB1, 0xB2 requests for this PC's list and files, 0x92 the speed test, 0xB5, 0xB3 and 0x94), and
it restarts between the user's choice and the copying (0xB0, then 0x93 about 65 s later). dt_source only answers. The PS5
never overwrites a save it has, so the user deletes it before the upload: a look from inside the upload would come after
that delete, too late to keep newer progress. Before the power-button press the PS5 tells only its name, ID and firmware
(discovery, pairing), and `skipPower` works only while an earlier press is still active.

SKIP THE CHECK (2.1.10 Trial; the owner said yes, users complain about the two restarts): the check page also offers "Skip
the check, I haven't played since <this copy's time>", with one line under it: progress after that is lost. Pressing it is
the user's own word that the PS5 has nothing newer (skip): no PS5 read, and the Upload goes as after Send anyway, by the
same _cleared rule and for CHECK_FOR (a check record of its own, verdict 'skipped', with Send anyway given for it). Offered
only while no check answer is on the page, and never when this PC knows of newer progress on the PS5 (may_skip,
_newer_known: a newer check of any copy of the kept save with no Upload of it since, also after Send again or Go back; a
newer check of another kept save of the same PS5 user whose PS5 time is unknown or later than this copy's, with no Upload
of that user since; or a download of this PS5 with this user's save time later than the copy's). Refused while a task
runs, and when the page's copy or time is not the copy's now (a second window, an old phone page). It is said in the job
log, kept in the copy's mysaves.json and written on the upload's History line (history_note). Nothing is deleted: every
version stays on this PC, as for Send anyway.

Read only on download folders, never written; every write is in a working copy, a new profile folder, a new ZIP or a
Save Swap folder (job_swap_folder's own). The page's words are in ui/mysaves.locales.js; the page is ui/mysaves.js.
"""
import hashlib, json, os, re, shutil, sqlite3, threading, time, zipfile
from pathlib import Path

V = 1
MARK = 'mysaves.json'                    # in a working copy (see above)
DL_RE = re.compile(r'\d{8}-\d{6}')       # a download's session folder (job_download)
WORK_RE = re.compile(r'\d{8}-\d{6}-my\d{0,3}')     # a working copy's session folder
HOST_RE = re.compile(r'[0-9A-Za-z_-]{1,40}')        # a console folder (12 hex digits for a PS5)
OWNER_RE = re.compile(r'[0-9a-fA-F]{1,16}')
CHECK_FOR = 30 * 60                      # s: a PS5 check (or the Send anyway given for it) counts this long for an Upload
MARGIN = 120                             # s: the PS5's clock and this PC's may differ a little
NAME_MAX = 40
DEEP = 12                                # the newest kept saves read in full (completion, character); older ones: name and time
PROFILE_MARK = 'mysaves-profile.json'    # in a profile's folder in Documents\GTA VI Saves
FROM_MARK = 'mysaves-from.json'          # in a Save Swap folder (swaplib) made from a saved file: whose save it was
CARD = 'astraxo-save.json'               # in a saved file (ZIP): whose save, which one
SHARED = 'Shared saves'                  # Documents\GTA VI Saves\Shared saves\<file>.zip
CARD_MAX = 64 << 10
PC_ONLY = {'/api/mysaves_file', '/api/mysaves_folder'}    # the PC's own file dialog and Explorer: never from the phone
KINDS = ('mysaves_open', 'mysaves_check', 'mysaves_file')
_CHAR, _PS5T = {}, {}
_LOCK = threading.Lock()
LAST = {'open': None, 'file': None}      # the last open and file asked for: the error card's Retry posts an empty body


# ---- small helpers ---------------------------------------------------------------------------------------------------------
def _json(p):
    try:
        v = json.loads(Path(p).read_text('utf-8'))
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_json(p, v):
    p = Path(p)
    tmp = p.with_name(p.name + '.tmp')
    tmp.write_text(json.dumps(v, ensure_ascii=False), 'utf-8')
    os.replace(tmp, p)


def _mtime(p):
    try:
        return int(Path(p).stat().st_mtime)
    except OSError:
        return None


def _name_time(name):
    try:
        return int(time.mktime(time.strptime(str(name)[:15], '%Y%m%d-%H%M%S')))
    except (ValueError, OverflowError):
        return None


def _inner(slot_file):
    return 'memory.dat' if slot_file == 'sdimg_sce_sdmemory' else slot_file.replace('sdimg_SAVEDATA', '')


def _text(v, n=80):
    return re.sub(r'[\x00-\x1f\x7f]', '', str(v or '')).strip()[:n]


def _ok_time(A, v):
    return v if isinstance(v, int) and not isinstance(v, bool) and A.MENU_EARLIEST <= v < A.MENU_LATEST else None


def _differs(A, a, b, exact=True):
    """True when the files a and b differ (by size, then sha256, cached by A._file_sha), None when one is missing. Not exact
    (the listing): a library file last written before orig was made (load_account and a working copy make orig from the
    library) counts as the same without reading it; any later import writes it anew."""
    try:
        sa, sb = Path(a).stat(), Path(b).stat()
    except OSError:
        return None
    if sa.st_size != sb.st_size:
        return True
    if not exact and sa.st_mtime_ns <= sb.st_mtime_ns:
        return False
    return A._file_sha(Path(a)) != A._file_sha(Path(b))


def _ps5_time(A, db, owner, title):
    """The PS5's save time (users_savedata_tbl.last_modified_time, UTC seconds) of this user's GTA VI saves in a save list
    (metadata.db), or None. Read only, cached by the file's path, size and time."""
    db = Path(db)
    try:
        st = db.stat()
    except OSError:
        return None
    key = (str(db), st.st_size, st.st_mtime_ns, owner.lower(), title)
    if key not in _PS5T:
        v = None
        try:
            con = sqlite3.connect(db.absolute().as_uri() + '?mode=ro', uri=True)
            try:
                r = con.execute('SELECT last_modified_time FROM users_savedata_tbl WHERE user_id = ? AND title_id = ?',
                                (int(owner, 16), title)).fetchone()
            finally:
                con.close()
            v = _ok_time(A, r[0]) if r else None
        except (sqlite3.Error, ValueError, OSError):
            v = None
        if len(_PS5T) > 500:
            _PS5T.clear()
        _PS5T[key] = v
    return _PS5T[key]


def _character(f):
    """'lucia' or 'jason': whom the save is played as (Save Garage's teleport reader, read only), or None."""
    try:
        st = Path(f).stat()
    except OSError:
        return None
    key = (str(f), st.st_size, st.st_mtime_ns)
    if key not in _CHAR:
        who = None
        try:
            import featurelib as fl, teleport
            who = teleport._state(fl.Save(Path(f).read_bytes()))['character']
        except Exception:                # noqa: BLE001 - a line of the list, never a reason to fail it
            who = None
        if len(_CHAR) > 400:
            _CHAR.clear()
        _CHAR[key] = who if who in ('lucia', 'jason') else None
    return _CHAR[key]


def _ps5_names(A):
    """{hostId: the PS5's name}: the PS5 in use now is remembered here (DATA\\mysaves\\consoles.json), so a kept save from
    another PS5 still says which one."""
    f = Path(A.DATA) / 'mysaves' / 'consoles.json'
    names = _json(f)
    c = A.STATE.get('console') or {}
    hid, name = str(c.get('hostId') or ''), _text(c.get('name'), 64)
    if hid and name and names.get(hid) != name:
        names[hid] = name
        try:
            f.parent.mkdir(parents=True, exist_ok=True)
            _write_json(f, names)
        except OSError:
            pass
    return {str(k): _text(v, 64) for k, v in names.items() if isinstance(v, str)}


# ---- what a session folder holds ---------------------------------------------------------------------------------------------
def _content(A, sess, owner, title, exact=True):
    """{slot file: {'dir': the save's folder (sce_sys, chives.dat ...), 'file': its game file, 'changed', 'edited', 'kinds'}}
    of what the session's transfer library holds for each unlocked save: where the library's file is not the one orig\\
    holds (a finished Prepare), the file that Prepare wrote (mod\\, or the copy kept beside its note when its sha256 says
    so), else the unlocked download (dec\\). 'file' None: the library changed with no finished Prepare to match it."""
    out = {}
    lib = Path(sess) / 'lib' / 'Saves' / owner / title
    dec = Path(sess) / 'dec'
    for d in sorted(dec.glob('sdimg_*')) if dec.is_dir() else []:
        if not d.is_dir() or not A.SLOT_RE.fullmatch(d.name):
            continue
        inner = _inner(d.name)
        g, img, orig = d / inner, lib / d.name, Path(sess) / 'orig' / d.name
        if not g.is_file() or not img.is_file():
            continue
        if not _differs(A, img, orig, exact):
            out[d.name] = {'dir': d, 'file': g, 'changed': False, 'edited': None, 'kinds': []}
            continue
        note = A._prepared(Path(sess), d.name)
        sha, f = note.get('sha'), None
        mod = Path(sess) / 'mod' / d.name
        for c in (mod / inner, Path(sess) / 'mod' / (d.name + '.dat')):
            try:
                if sha and c.is_file() and A._file_sha(c) == sha:
                    f = c
                    break
            except OSError:
                continue
        edited = note.get('editedAt') if isinstance(note.get('editedAt'), (int, float)) and f is not None else None
        out[d.name] = {'dir': mod if f is not None and (mod / 'sce_sys').is_dir() else d, 'file': f, 'changed': True,
                       'edited': int(edited) if edited else None,
                       'kinds': [str(k) for k in note.get('kinds') or [] if isinstance(k, str)][:20] if f is not None else []}
    return out


def _read(A, sess, exact=False):
    """A session folder of this PC as a version of a kept save, or None (not a finished download of a GTA VI user)."""
    sess = Path(sess)
    work = WORK_RE.fullmatch(sess.name) is not None
    if not work and not DL_RE.fullmatch(sess.name):
        return None
    acc = _json(sess / 'account.json')
    owner, title = str(acc.get('owner') or ''), str(acc.get('title') or '')
    if not OWNER_RE.fullmatch(owner) or title not in A.GTA_TITLES:
        return None
    if not (sess / 'decrypted').is_file() or (sess / 'bridge.json').exists():
        return None                                      # not unlocked yet, or a download the Free key made (2.1.2: gone)
    db = sess / 'lib' / 'Transfer-Metadata' / 'metadata.db'
    if not db.is_file() or not (sess / 'lib' / 'Saves' / owner / title).is_dir():
        return None
    mark = _json(sess / MARK) if work else {}
    if work and not (isinstance(mark.get('root'), str) and DL_RE.fullmatch(mark['root'])):
        return None
    content = _content(A, sess, owner, title, exact)
    if not content:
        return None
    eds = [c['edited'] for c in content.values() if c['edited']]
    return {'sess': sess, 'host': sess.parent.parent.name, 'name': sess.name, 'kind': 'edit' if work else 'download',
            'root': mark['root'] if work else sess.name, 'from': mark.get('from') if work else None, 'mark': mark,
            'acc': acc, 'owner': owner, 'title': title, 'made': _name_time(sess.name), 'sent': _mtime(sess / 'uploaded'),
            'edited': max(eds) if eds else None, 'changed': any(c['changed'] for c in content.values()),
            'kinds': sorted({k for c in content.values() for k in c['kinds']}), 'content': content,
            'ps5Saved0': _ok_time(A, mark.get('ps5Saved0')) if work else _ps5_time(A, db, owner, title)}


def _sessions(A):
    """Every download and working copy on this PC, of every PS5: [(host folder name, session folder)]."""
    root = Path(A.DATA) / 'consoles'
    out = []
    for hd in sorted(root.iterdir()) if root.is_dir() else []:
        sd = hd / 'sessions'
        if not HOST_RE.fullmatch(hd.name) or not sd.is_dir():
            continue
        for s in sorted(sd.iterdir()):
            if s.is_dir() and (DL_RE.fullmatch(s.name) or WORK_RE.fullmatch(s.name)):
                out.append((hd.name, s))
    return out


def _resolve(A, vid):
    """The session folder a version id names ('<console folder>/<session folder>'), only inside DATA\\consoles."""
    host, _, name = str(vid or '').partition('/')
    root = Path(A.DATA) / 'consoles'
    p = root / host / 'sessions' / name
    if not HOST_RE.fullmatch(host) or not (DL_RE.fullmatch(name) or WORK_RE.fullmatch(name)) or not A._inside(p, root) \
            or not p.is_dir():
        raise A.Fail('save_stale_item', 'that save is no longer on this PC')
    return p


def _save_row(A, slot, c, deep):
    """One save of a version for the page: its name as the game's Load menu lists it, the time there, what a Prepare did."""
    folder, f = Path(c['dir']), c['file']
    menu_t, menu_title = A.menu_info(folder)
    try:
        sub = A.sfo_fields(folder / 'sce_sys' / 'param.sfo').get('SUBTITLE', '')
    except Exception:                    # noqa: BLE001 - no param.sfo, or a damaged one
        sub = ''
    swapped = 'swap' in (c.get('kinds') or [])          # a Save Swap names the save by what came in (its param.sfo)
    row = {'file': slot, 'name': _text((sub or menu_title) if swapped else (menu_title or sub)), 'saved': _ok_time(A, menu_t),
           'edited': c.get('edited'), 'changed': bool(c.get('changed'))}
    if deep and f is not None:
        progress, game_saved = A.swap_info(Path(f))
        row.update(progress=progress, gameSaved=_ok_time(A, game_saved), character=_character(f))
    return row


def _main(rows):
    """The save the game's Continue would load: the newest one by the time its Load menu shows."""
    return max(rows, key=lambda r: (r.get('saved') or r.get('gameSaved') or 0, r['file'] == 'sdimg_sce_sdmemory')) if rows else None


def _vid(info):
    return '%s/%s' % (info['host'], info['name'])


def _chains(A, exact=False):
    """{(host, download name): [versions oldest first]} of every kept save on this PC."""
    chains = {}
    for host, s in _sessions(A):
        try:
            info = _read(A, s, exact)
        except Exception as e:           # noqa: BLE001 - one odd folder never hides the others
            A.log('My saves: %s left out (%s)' % (s.name, type(e).__name__))
            continue
        if info:
            chains.setdefault((host, info['root']), []).append(info)
    for vs in chains.values():
        vs.sort(key=lambda r: r['name'])
    return chains


def _sent_of(vs):
    sent = [v['sent'] for v in vs if v['sent']]
    return max(sent) if sent else None


# ---- the list -----------------------------------------------------------------------------------------------------------------
def listing(A):
    """POST /api/mysaves: {'kept': [...], 'profiles': [...], 'files': [...], 'here': hostId or None, 'open': version id or None}."""
    cur = str(A.STATE.get('session') or '')
    c = A.STATE.get('console') or {}
    here = str(c.get('hostId') or '') or None
    names = _ps5_names(A)
    chains = _chains(A)
    newest = {}                          # (host, owner, title) -> the newest download of that user
    for (host, root), vs in chains.items():
        k = (host, vs[0]['owner'].lower(), vs[0]['title'])
        newest[k] = max(newest.get(k, ''), root)
    kept = []
    order = sorted(chains.items(), key=lambda kv: kv[1][-1]['name'], reverse=True)
    for n, ((host, root), vs) in enumerate(order):
        latest = vs[-1]
        rows = [_save_row(A, slot, c2, False) for slot, c2 in latest['content'].items()]
        main = _main(rows)
        if main is not None and n < DEEP:
            full = _save_row(A, main['file'], latest['content'][main['file']], True)
            main.update(full)
        acc = latest['acc']
        is_open = any(str(v['sess']) == cur for v in vs)
        versions = [{'id': _vid(v), 'kind': v['kind'], 'made': v['made'], 'edited': v['edited'], 'sent': v['sent'],
                     'kinds': v['kinds'], 'open': str(v['sess']) == cur}
                    for v in vs if v['kind'] == 'download' or v['changed'] or v['sent'] or str(v['sess']) == cur]
        dl = next((v for v in vs if v['kind'] == 'download'), None)
        eds = [v['edited'] for v in vs if v['edited']]
        k = (host, latest['owner'].lower(), latest['title'])
        kept.append({'id': '%s/%s' % (host, root), 'latest': _vid(latest), 'host': host, 'ps5': names.get(host, ''),
                     'here': host == here, 'account': _text(acc.get('name')), 'region': A.REGIONS.get(latest['title']),
                     'downloaded': dl['made'] if dl else _name_time(root), 'edited': max(eds) if eds else None,
                     'sent': _sent_of(vs), 'saves': sorted(rows, key=lambda r: r['file']), 'main': main,
                     'versions': versions, 'open': is_open, 'newest': newest.get(k) == root,
                     'newer': None if newest.get(k) == root else _name_time(newest.get(k))})
    profiles, files = _swap_lists(A)
    opened = next((v['id'] for x in kept for v in x['versions'] if v['open']), None)
    return {'kept': kept, 'profiles': profiles, 'files': files, 'here': here, 'open': opened}


def _swap_lists(A):
    """Profiles and opened files, as Save Swap lists them (its ids: Use in my save swaps exactly that one)."""
    try:
        items = A.swap_sources()
    except Exception as e:               # noqa: BLE001 - the kept saves still show
        A.log('My saves: Save Swap list not read (%s)' % type(e).__name__)
        return [], []
    docs = Path(A.documents_dir()) / 'GTA VI Saves'
    lib = Path(A.SWAP_LIB)
    profiles, files = [], []
    for i in items:
        p = Path(i['path'])
        top = p.parent.parent
        row = {'source': i['id'], 'user': i.get('user') or '', 'name': _text(i.get('subtitle')) or i.get('file'), 'file': i.get('file'),
               'progress': i.get('progress'), 'saved': _ok_time(A, i.get('menuSaved')) or _ok_time(A, i.get('gameSaved')), 'region': i.get('region')}
        if top.parent == docs and (top / PROFILE_MARK).is_file():
            m = _json(top / PROFILE_MARK)
            profiles.append(dict(row, id=top.name, label=_text(m.get('name'), NAME_MAX) or top.name, made=m.get('made'),
                                 account=_text((m.get('from') or {}).get('account')) if isinstance(m.get('from'), dict) else '',
                                 character=_character(p)))
        elif A._inside(p, lib) and top.parent == lib:
            meta = _json(top / 'source.json')
            if meta.get('kind') == 'community':
                continue                                 # Community saves keep their own page
            card = _json(top / FROM_MARK)
            files.append(dict(row, id=top.name, label=_text(meta.get('label')) or top.name, kind=meta.get('kind') or 'folder',
                              added=meta.get('added') if isinstance(meta.get('added'), int) else None,
                              who=_text(card.get('from')) if card.get('ok') else '', character=_character(p)))
    profiles.sort(key=lambda r: -(r.get('made') or 0))
    files.sort(key=lambda r: -(r.get('added') or 0))
    return profiles, files


# ---- a working copy ---------------------------------------------------------------------------------------------------------
def _new_name(sessions):
    base = time.strftime('%Y%m%d-%H%M%S') + '-my'
    name, n = base, 1
    while (sessions / name).exists():
        name, n = '%s%d' % (base, n), n + 1
        if n > 999:
            raise OSError('no free name')
    return name


def _clone(A, info, mode):
    """Copy a version into a new working copy (see the top of this file) and return its folder. Built beside the sessions
    (DATA\\consoles\\<PS5>\\mysaves-new) and moved in whole, so no half copy is ever among them."""
    src, owner, title, acc = info['sess'], info['owner'], info['title'], info['acc']
    content = _content(A, src, owner, title, exact=True)
    bad = sorted(k for k, c in content.items() if c['file'] is None)
    if bad:
        raise A.Fail('mysaves_unfinished', 'A change to %s was not finished on this PC, so this version cannot be opened. '
                                           'Pick another version.' % ', '.join(bad))
    sessions = src.parent
    name = _new_name(sessions)
    tmp = sessions.parent / 'mysaves-new' / name
    side = A.velocity.SIDE_DIR
    try:
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        shutil.copytree(src / 'lib', tmp / 'lib')                 # what Upload sends: the version's own transfer library
        for slot, c in content.items():
            d = tmp / 'dec' / slot
            shutil.copytree(c['dir'], d, ignore=shutil.ignore_patterns(side))
            shutil.copyfile(c['file'], d / _inner(slot))         # the version's game file (now: never a twin of another copy)
            v = src / 'dec' / slot / side
            if v.is_dir():                                       # Velocity unlocked it: lock_save needs its files again
                shutil.copytree(v, d / side)
        (tmp / 'orig').mkdir()
        lib = tmp / 'lib' / 'Saves' / owner / title
        for f in sorted(lib.glob('sdimg_*')):
            shutil.copyfile(f, tmp / 'orig' / f.name)            # Restore original: this version again
        _write_json(tmp / 'account.json', acc)
        _write_json(tmp / 'accounts.json', [acc])                # this user only: another user is a download of its own
        (tmp / 'decrypted').write_text(owner, 'utf-8')
        if (src / 'originals.json').is_file():                   # the PS5's own files of the download: Upload's price check
            shutil.copyfile(src / 'originals.json', tmp / 'originals.json')
        elif not A.NO_LIMITS and A.AXO_TOKEN:
            _write_json(tmp / 'originals.json', {'files': {'%s/%s' % (owner.lower(), title.upper()): {}}})
        _write_json(tmp / MARK, {'v': V, 'root': info['root'], 'from': src.name, 'host': info['host'], 'made': int(time.time()),
                                 'mode': mode, 'ps5Saved0': info['ps5Saved0'], 'owner': owner, 'title': title})
        os.rename(tmp, sessions / name)
    except OSError as e:
        shutil.rmtree(tmp, ignore_errors=True)
        if getattr(e, 'errno', None) == 28 or getattr(e, 'winerror', None) == 112:
            raise A.Fail('mysaves_disk', 'This PC has no room to copy the save. Free some disk space, then try again.')
        raise A.Fail('mysaves_copy', 'The copy could not be made (%s).' % type(e).__name__)
    finally:
        try:
            tmp.parent.rmdir()
        except OSError:
            pass
    return sessions / name


def _load(A, sess, mode):
    """Make the working copy `sess` the session of the page (as restore_session does for a download)."""
    sess = Path(sess)
    acc, m = _json(sess / 'account.json'), _json(sess / MARK)
    owner, title = str(acc.get('owner') or ''), str(acc.get('title') or '')
    lib = sess / 'lib' / 'Saves' / owner / title
    root_orig = sess.parent / str(m.get('root') or '') / 'orig'
    slots = []
    for f in sorted(lib.glob('sdimg_*')):
        top = sess / 'dec' / f.name
        if not A.SLOT_RE.fullmatch(f.name) or not top.is_dir():
            continue
        try:
            s = A.read_slot(f.name, top)
        except A.Fail:
            continue
        s['modified'] = bool(_differs(A, sess / 'orig' / f.name, f, True))
        note = A._prepared(sess, f.name)
        if s['modified'] and note.get('editedAt'):
            s['editedAt'] = note['editedAt']
        if mode == 'send' and not s['modified']:
            # what goes up: every save this kept save changed since the PS5 gave it (its download's orig\), named so
            o0 = root_orig / f.name
            if not o0.is_file() or _differs(A, o0, f, True):
                s['modified'], s['changes'] = True, [{'kind': 'mysaves', 'from': 0, 'to': 1}]
        slots.append(s)
    if not slots:
        raise A.Fail('no_story_slot')
    slots.sort(key=lambda s: s['file'])
    A.mark_took(slots, owner, title)
    with A.LOCK:
        A.STATE.update(session=str(sess), user={'id': owner, 'name': str(acc.get('name') or 'user')}, entryId=acc.get('entryId'),
                       title=title, slots=slots, accounts=[acc], exportDir=None,
                       readyToUpload=mode == 'send' or any(s['modified'] for s in slots))


def _target(A, chain=None, version=None):
    """The version to open: `version` itself, or the newest version of the kept save `chain` ('<console>/<download>')."""
    if version:
        info = _read(A, _resolve(A, version), exact=True)
    else:
        host, _, root = str(chain or '').partition('/')
        sessions = Path(A.DATA) / 'consoles' / host / 'sessions'
        if not HOST_RE.fullmatch(host) or not DL_RE.fullmatch(root) or not A._inside(sessions, Path(A.DATA) / 'consoles'):
            raise A.Fail('save_stale_item', 'that save is no longer on this PC')
        names = [s for s in sorted(sessions.iterdir()) if s.is_dir() and (s.name == root or (WORK_RE.fullmatch(s.name)
                 and _json(s / MARK).get('root') == root))] if sessions.is_dir() else []
        info = None
        for s in reversed(names):                    # the newest one that is a whole version
            info = _read(A, s, exact=True)
            if info:
                break
    if not info:
        raise A.Fail('save_stale_item', 'that save is no longer on this PC')
    return info


def job_open(A, chain=None, version=None, mode='edit'):
    """/api/mysaves_open {chain | version, mode}: Edit again (mode 'edit'), Send to my PS5 ('send') or Go back (a version)."""
    if mode not in ('edit', 'send'):
        raise A.Fail('bad_request')
    A.stage('mysaves_copy')
    info = _target(A, chain, version)
    # 2.1.11 (the owner: "edit your save without needing to download it from the PlayStation"): Edit again and Go back need no
    # PS5 (they write only on this PC); Send to my PS5 needs the PS5 the save came from, and so do the check, Skip and Upload
    if mode == 'send' and not _here(A, info['host']):
        raise A.Fail('mysaves_ps5', 'Connect the PS5 this save came from first (%s).' % (_ps5_names(A).get(info['host']) or 'PS5'))
    if not version and info['kind'] == 'edit' and not info['changed'] and not info['sent']:
        sess = info['sess']                          # the newest version is a copy with nothing in it yet: open that one again
        m = dict(info['mark'])
        m.pop('check', None)
        m.pop('anyway', None)
        m['mode'] = mode
        _write_json(sess / MARK, m)
        A.log('My saves (Trial): your copy %s is open again (no download)' % sess.name)
    else:
        sess = _clone(A, info, mode)
        A.log('My saves (Trial): %s %s copied into %s (no download)' % (info['kind'], info['name'], sess.name))
    A.stage('mysaves_read')
    _load(A, sess, mode)
    A.stage('ready_to_upload' if mode == 'send' else 'ready')


# ---- the PS5 check ------------------------------------------------------------------------------------------------------------
def _read_ps5(A, owner, title):
    """(the PS5's save time of this user's GTA VI saves or None, whether the PS5 lists such a save): the PS5's save list only
    (dl_worker metadataOnly, as job_refresh_users reads it: the power button, then the PS5 restarts). No save is read."""
    if A.bridge_on():
        raise A.Fail('sg_not_here')
    A.need_key(keys_only=True)
    c = A.STATE['console']
    if not A.STATE.get('paired'):
        raise A.Fail('not_paired')
    if not A.svc().reachable():
        raise A.garlic_fail()
    out = A.console_dir() / 'refresh' / ('my-' + time.strftime('%Y%m%d-%H%M%S'))
    out.mkdir(parents=True, exist_ok=True)
    opts = {'oracleHost': '127.0.0.1', 'oraclePort': A.relay().port, 'clientHost': c['host'], 'output': str(out), 'interface': '',
            'hostId': c['hostId'], 'systemVersion': c['firmware'], 'hardware': 0, 'approvalPrefixPath': str(A.prefix_path()),
            'metadataOnly': True, 'titles': A.GTA_TITLES, 'owner': '', 'ask': False, 'known': A.known_users()}
    A.stage('connecting')
    try:
        for attempt in range(1, 4):              # the PS5 sometimes drops the first connection while it is busy
            p = A.spawn(['dl_worker', json.dumps(opts)])
            reached_power, entries, err = False, None, None
            for line in p.stdout:
                line = line.rstrip()
                try:
                    ev = json.loads(line)
                except ValueError:
                    if line and not line.startswith(('[ddp]', 'host-', 'device-', 'system-')):
                        A.log(line)
                    continue
                t = ev.get('type') if isinstance(ev, dict) else None
                if t == 'powerRequired':
                    reached_power = True
                    A.stage('need_power', needPower=True)
                elif t == 'status' and ev.get('step') == 3:
                    A.stage('reading_list', needPower=False)
                elif t == 'entries':
                    entries = ev.get('entries') if isinstance(ev.get('entries'), list) else []
                elif t == 'error':
                    err = ev.get('message')
                elif t == 'log':
                    A.log(ev.get('message'))
            p.wait()
            if err and entries is None and not reached_power and A.EARLY_RESET.search(err) and attempt < 3:
                A.log('the PS5 was not ready (%s); trying again in 4 s (%d of 3)' % (err.split(':')[0][:40], attempt + 1))
                A.time.sleep(4)
                continue
            break
        if entries is None:                      # as job_refresh_users says it
            m = (err or '').lower()
            if err and not reached_power and A.garlic_limited(300):
                raise A.Fail('garlic_busy', A.LIMIT_DETAIL)
            if err and A.KEY_NONE.search(err):
                raise A.Fail('garlic_unreachable', A.KEY_NONE_MSG)
            if err and A.KEY_SLOW.search(err) and not reached_power:
                raise A.Fail('download_failed', A.KEY_SLOW_MSG)
            if err and A.EARLY_RESET.search(err):
                raise A.Fail('download_failed', 'The PS5 did not accept the transfer (it was busy). Close GTA VI, go to the PS5 home '
                                                'screen, then press Retry. If it keeps happening, restart the PS5.')
            raise A.Fail('power_timeout' if 'timed out' in m or 'timeout' in m or 'result 0x12' in m else
                         'console_rejected' if 'rejected' in m else 'download_failed', err or 'no save list from the PS5')
        if err:
            A.log('after the save list: ' + err)
        db = next((x for x in (out / 'Transfer-Metadata' / 'metadata.db', out / 'metadata.db') if x.is_file()), None)
        saved = _ps5_time(A, db, owner, title) if db else None
        here = any(isinstance(e, dict) and str(e.get('owner') or '').lower() == owner.lower() and e.get('title') == title
                   and e.get('kind', 'save') == 'save' for e in entries)
    finally:
        shutil.rmtree(out, ignore_errors=True)
    return saved, here


def _base(A, sess, m):
    """(the time this copy came from on the PS5's side, the last Upload of its kept save): the download's PS5 save time, or
    the last Upload of the download or of a copy made from it when that is later (the PS5 then held what was sent)."""
    t0 = _ok_time(A, m.get('ps5Saved0'))
    sessions = Path(sess).parent
    root = str(m.get('root') or '')
    sent = [_mtime(sessions / root / 'uploaded')] if DL_RE.fullmatch(root) else []
    for s in sessions.iterdir() if sessions.is_dir() else []:
        if WORK_RE.fullmatch(s.name) and (s / 'uploaded').exists() and _json(s / MARK).get('root') == root:
            sent.append(_mtime(s / 'uploaded'))
    sent = max((x for x in sent if x), default=None)
    return max(t0 or 0, sent or 0) or None, sent


def verdict(ps5, here, base):
    """'none': the PS5 has no GTA VI save of this user now; 'same': it has nothing newer than this copy came from (MARGIN);
    'newer': it has (or that cannot be told: no time to compare with)."""
    if not here and ps5 is None:
        return 'none'
    if ps5 is not None and base and ps5 <= base + MARGIN:
        return 'same'
    return 'newer'


def _cur(A):
    s = A.STATE.get('session')
    if not s:
        return None, {}
    return Path(s), _json(Path(s) / MARK)


def job_check(A):
    """/api/mysaves_check: read the PS5's save time for the working copy on the page (see the top of this file)."""
    sess, m = _cur(A)
    if not m:
        raise A.Fail('bad_request', 'Open a save from My saves first.')
    c = A.STATE.get('console') or {}
    if str(c.get('hostId') or '') != str(m.get('host') or ''):
        raise A.Fail('mysaves_ps5', 'Connect the PS5 this save came from first.')
    try:
        ps5, here = _read_ps5(A, str(m.get('owner') or ''), str(m.get('title') or ''))
    except BaseException:
        m = _json(sess / MARK)
        m['check'] = {'at': int(time.time()), 'verdict': 'failed'}
        m.pop('anyway', None)
        try:
            _write_json(sess / MARK, m)
        except OSError:
            pass
        raise
    base, sent = _base(A, sess, m)
    v = verdict(ps5, here, base)
    m = _json(sess / MARK)
    m['check'] = {'at': int(time.time()), 'verdict': v, 'ps5Saved': ps5, 'base': base, 'sent': sent}
    if v == 'newer':            # 2.1.10: kept when Send again reopens this copy without its check (job_open): see _newer_known
        m['newer'] = {'at': m['check']['at'], 'ps5Saved': ps5}
    m.pop('anyway', None)
    _write_json(sess / MARK, m)
    A.log({'none': 'My saves: your PS5 has no GTA VI save of this user now',
           'same': 'My saves: your PS5 has no newer progress than this copy',
           'newer': 'My saves: your PS5 has NEWER progress than this copy: sending it replaces that (the page asks first)'}[v])
    A.stage('mysaves_checked', needPower=False)


def _cleared(m, now=None):
    """True when an Upload of the working copy may go: a check within CHECK_FOR that found nothing newer, or Send anyway
    chosen for that very check (it found newer progress, or could not read the PS5)."""
    now = time.time() if now is None else now
    c = m.get('check') if isinstance(m.get('check'), dict) else None
    if not c or not isinstance(c.get('at'), (int, float)) or not 0 <= now - c['at'] < CHECK_FOR:
        return False
    if c.get('verdict') in ('same', 'none'):
        return True
    a = m.get('anyway') if isinstance(m.get('anyway'), dict) else None
    return bool(a) and a.get('for') == c.get('at') and isinstance(a.get('at'), (int, float)) and 0 <= now - a['at'] < CHECK_FOR


CHECK_FIRST = 'Check your PS5 first, so newer progress on it is never replaced without asking.'


def _here(A, host):
    """True when the PS5 in use now is the one `host` (a console folder) names."""
    c = A.STATE.get('console') or {}
    return bool(host) and str(c.get('hostId') or '') == str(host)


def gate(A):
    """The /api/upload hook: a working copy of My saves goes up only to the PS5 it came from (2.1.11: a copy may be opened
    for editing with no PS5, or another one), and only when _cleared. Any other download: as before."""
    sess, m = _cur(A)
    if m and not _here(A, m.get('host')):
        raise A.Fail('mysaves_ps5', 'Connect the PS5 this save came from first.')
    if m and not _cleared(m):
        raise A.Fail('mysaves_check', CHECK_FIRST)


def anyway(A):
    """/api/mysaves_anyway: Send anyway, for the check on the page (it found newer progress, or could not read the PS5)."""
    sess, m = _cur(A)
    c = m.get('check') if isinstance(m.get('check'), dict) else None
    if not m or not c or c.get('verdict') not in ('newer', 'failed') or not 0 <= time.time() - (c.get('at') or 0) < CHECK_FOR:
        raise A.Fail('mysaves_check', CHECK_FIRST)
    m['anyway'] = {'at': int(time.time()), 'for': c['at']}
    _write_json(sess / MARK, m)
    A.log('My saves: Send anyway chosen (%s)' % ('the PS5 has newer progress' if c['verdict'] == 'newer' else 'the PS5 could not be checked'))
    return state_view(A)


# ---- Skip the check (2.1.10 Trial; see SKIP THE CHECK at the top) ------------------------------------------------------------
def skip_base(A, sess, m):
    """(the time Skip the check is given for, the kept save's last Upload): this copy's base (_base: the download's PS5 save
    time, or the last Upload of its kept save when later), else the time of the download it came from; None: no time known."""
    base, sent = _base(A, sess, m)
    if not base and DL_RE.fullmatch(str(m.get('root') or '')):
        base = _name_time(m['root'])
    return base, sent


def _newer_known(A, sess, m, base, sent):
    """What this PC already knows of newer progress on the PS5 than `base` for the kept save of the copy `sess` (review of
    2.1.10): 'check' when a check of any copy of that kept save found the PS5 newer (with or without its time: its last check,
    or the note job_check keeps, which survives Send again reopening the copy without its check, and Go back making a new
    copy), and no Upload of that kept save came after it (`sent`); also 'check' when a copy of ANOTHER kept save of the same
    PS5 user on this PS5 (another download of them) has such a check whose PS5 time is unknown or later than base + MARGIN,
    and no Upload of that user (any of their kept saves) came after it (re-check of 002dcf8: two downloads at the same PS5
    time); 'download' when a download of this PS5 (each one holds its save list) has this user's save time later than
    base + MARGIN; '' when none."""
    sess, root = Path(sess), str(m.get('root') or '')
    owner, title = str(m.get('owner') or ''), str(m.get('title') or '')
    rows, user_sent = [], 0                          # user_sent: the last Upload of this user on this PS5, any kept save
    for s in sorted(sess.parent.iterdir()) if sess.parent.is_dir() else []:
        work = WORK_RE.fullmatch(s.name) is not None
        if not work and not DL_RE.fullmatch(s.name):
            continue
        k = (m if s == sess else _json(s / MARK)) if work else {}
        who = k if work else _json(s / 'account.json')
        mine = bool(owner) and str(who.get('owner') or '').lower() == owner.lower() and who.get('title') == title
        if mine and (s / 'uploaded').exists():
            user_sent = max(user_sent, _mtime(s / 'uploaded') or 0)
        rows.append((s, work, k, mine))
    for s, work, k, mine in rows:
        if work:
            same = k.get('root') == root
            if not (same or mine):
                continue
            c, n = k.get('check'), k.get('newer')
            for r in (c if isinstance(c, dict) and c.get('verdict') == 'newer' else None, n if isinstance(n, dict) else None):
                at = (r or {}).get('at')
                if not isinstance(at, (int, float)) or isinstance(at, bool):
                    continue
                if same and not (sent and sent >= at):
                    return 'check'
                p = _ok_time(A, r.get('ps5Saved'))
                if not same and (p is None or not base or p > base + MARGIN) and not (user_sent and user_sent >= at):
                    return 'check'
        elif OWNER_RE.fullmatch(owner) and base:
            t = _ps5_time(A, s / 'lib' / 'Transfer-Metadata' / 'metadata.db', owner, title)
            if t and t > base + MARGIN:
                return 'download'
    return ''


def may_skip(A, sess, m, base, sent, now=None):
    """True when Skip the check may be offered and taken: a time to give it for, no check answered within CHECK_FOR (that
    answer keeps its own page: nothing newer; newer or failed, each with its Send anyway), and nothing this PC knows says the
    PS5 has progress newer than that time (_newer_known: a newer check of the kept save, a later download of this user)."""
    now = time.time() if now is None else now
    c = m.get('check') if isinstance(m.get('check'), dict) else None
    if not base or (c and isinstance(c.get('at'), (int, float)) and 0 <= now - c['at'] < CHECK_FOR):
        return False
    return not _newer_known(A, sess, m, base, sent)


STALE = 'This page was not up to date. Look at the save and its time again, then choose.'


def skip(A, body=None):
    """/api/mysaves_skip {copy, base}: Skip the check, for the working copy on the page (the user's own word that the PS5 has
    nothing newer than skip_base). Noted as a check of its own (verdict 'skipped') with Send anyway given for it, so the Upload
    goes by _cleared's one rule. Refused, with nothing written: while a task runs (busy); when the page's copy (state.mySaves
    copy) or the time it showed (base) is not this copy's now (mysaves_stale: a second window, an old phone page); when
    may_skip says no (mysaves_check)."""
    body = body if isinstance(body, dict) else {}
    sess, m = _cur(A)
    if not m:
        raise A.Fail('bad_request', 'Open a save from My saves first.')
    if A.JOB.get('status') == 'running':
        raise A.Fail('busy')
    if not _here(A, m.get('host')):                   # 2.1.11: a copy opened with no PS5, or another one, skips nothing
        raise A.Fail('mysaves_ps5', 'Connect the PS5 this save came from first.')
    now = int(time.time())
    base, sent = skip_base(A, sess, m)
    shown = body.get('base')
    if str(body.get('copy') or '') != '%s/%s' % (sess.parent.parent.name, sess.name) or isinstance(shown, bool) or shown != base:
        raise A.Fail('mysaves_stale', STALE)
    if not may_skip(A, sess, m, base, sent, now):
        raise A.Fail('mysaves_check', CHECK_FIRST)
    m['check'] = {'at': now, 'verdict': 'skipped', 'ps5Saved': None, 'base': base, 'sent': sent}
    m['anyway'] = {'at': now, 'for': now, 'skip': True}
    _write_json(sess / MARK, m)
    A.log('My saves (Trial): Check my PS5 skipped by the user, who says nothing was played on the PS5 since %s. The PS5 was '
          'not read; progress saved after that is replaced by this copy.' % time.strftime('%Y-%m-%d %H:%M', time.localtime(base)))
    return state_view(A)


def history_note(sess):
    """For the History line of an upload (app.record_history): {'mySaves': 'checkSkipped'} when the working copy in `sess`
    went up with its PS5 check skipped by the user, else {}. Never raises."""
    try:
        m = _json(Path(sess) / MARK)
        c, a = m.get('check'), m.get('anyway')
        if isinstance(c, dict) and isinstance(a, dict) and c.get('verdict') == 'skipped' and a.get('skip') is True and a.get('for') == c.get('at'):
            return {'mySaves': 'checkSkipped'}
    except Exception:                    # noqa: BLE001 - a History line, never a reason for it to fail
        pass
    return {}


def state_view(A):
    """state.mySaves (the public_state hook): the working copy on the page and its PS5 check, or None. Never raises.
    2.1.10: 'skipped' (the check skipped by the user, cleared), 'copy' (this copy's id, which Skip the check sends back); while
    the gate is closed also 'base' (the time Skip the check is given for, sent back too) and 'canSkip' (may_skip)."""
    try:
        sess, m = _cur(A)
        if not m:
            return None
        c = m.get('check') if isinstance(m.get('check'), dict) else None
        ok = _cleared(m)
        v = {'work': True, 'chain': '%s/%s' % (m.get('host'), m.get('root')), 'mode': m.get('mode'), 'made': m.get('made'),
             'saved0': _ok_time(A, m.get('ps5Saved0')),
             'check': {k: c.get(k) for k in ('at', 'verdict', 'ps5Saved', 'base')} if c else None, 'cleared': ok,
             'anyway': ok and bool(c) and c.get('verdict') in ('newer', 'failed'),
             'skipped': ok and bool(c) and c.get('verdict') == 'skipped', 'copy': '%s/%s' % (sess.parent.parent.name, sess.name),
             'here': _here(A, m.get('host'))}           # 2.1.11: the PS5 in use is this copy's (sending needs it)
        if not ok:
            try:
                base, sent = skip_base(A, sess, m)
                v.update(base=base, canSkip=v['here'] and may_skip(A, sess, m, base, sent))
            except Exception:            # noqa: BLE001 - no Skip the check then; Check my PS5 as ever
                v.update(base=None, canSkip=False)
        return v
    except Exception:                    # noqa: BLE001
        return None


_HOME = {'key': None, 'at': 0.0, 'v': None}
HOME_TTL = 15                            # s: the Download page's card is read again at most this often (or when a session comes)


def open_version(A):
    """state.mySavesOpen (the public_state hook): the version on the page, '<console>/<session folder>' (a download, or a
    working copy of one), or None. 2.1.11 (the owner, on the Done page: "I just edit it, like to add on it. Maybe I forgot
    something"): Edit again opens a new copy of exactly this version, the one just sent (job_open {version, mode 'edit'}),
    with no new download; review: never the newest folder of its kept save by name. A download or a working copy of a GTA VI
    user, unlocked, not of the Free key (as _read; small files only, the page asks this often). Never raises."""
    try:
        s = A.STATE.get('session')
        if not s:
            return None
        sess = Path(s)
        host, work = sess.parent.parent.name, WORK_RE.fullmatch(sess.name) is not None
        if sess.parent.name != 'sessions' or not HOST_RE.fullmatch(host) or not (work or DL_RE.fullmatch(sess.name)):
            return None
        if work and not DL_RE.fullmatch(str(_json(sess / MARK).get('root') or '')):
            return None
        acc = _json(sess / 'account.json')
        if not (sess / 'decrypted').is_file() or (sess / 'bridge.json').exists() or acc.get('title') not in A.GTA_TITLES:
            return None
        return '%s/%s' % (host, sess.name)
    except Exception:                    # noqa: BLE001 - a button's way, never a reason for the state to fail
        return None


def held(A, host):
    """2.1.11 review: the working copy on the page (its folder) when it is a copy of the PS5 `host` (a console folder name),
    else None. use_console keeps such a copy open when its own PS5 is connected (a copy edited with no PS5 stays ready to
    send: the Upload page's line says so), and auto_connect never closes a copy of another PS5. Never raises."""
    try:
        s = A.STATE.get('session')
        if not s or not host:
            return None
        sess = Path(s)
        if not WORK_RE.fullmatch(sess.name) or sess.parent.name != 'sessions' or sess.parent.parent.name != str(host) \
                or not sess.is_dir():
            return None
        m = _json(sess / MARK)
        if str(m.get('host') or '') != str(host):
            return None
        return sess
    except Exception:                    # noqa: BLE001 - then the PS5's own way (restore_session), as before
        return None


def home_view(A):
    """state.mySavesHome (the public_state hook): for the Download page's big card (Edit a save you already downloaded), the
    newest kept save of the PS5 in use: {'n': how many kept saves, 'chain', 'name': its newest save's name, 'account',
    'downloaded'}, or None (no PS5, a session open, none kept). Cheap: folder names and small files, cached HOME_TTL s and by
    the sessions folder's time, so the page asks nothing of its own. Never raises."""
    try:
        c = A.STATE.get('console') or {}
        hid = str(c.get('hostId') or '')
        if not hid or A.STATE.get('session') or not HOST_RE.fullmatch(hid):
            return None
        sd = Path(A.DATA) / 'consoles' / hid / 'sessions'
        try:
            key = (str(sd), sd.stat().st_mtime_ns)
        except OSError:
            return None
        if _HOME['key'] == key and time.monotonic() - _HOME['at'] < HOME_TTL:
            return _HOME['v']
        roots, newest = set(), None
        for s in sorted(sd.iterdir(), reverse=True):
            work = WORK_RE.fullmatch(s.name) is not None
            if not s.is_dir() or not (work or DL_RE.fullmatch(s.name)):
                continue
            root = str(_json(s / MARK).get('root') or '') if work else s.name
            acc = _json(s / 'account.json')
            if not DL_RE.fullmatch(root) or not OWNER_RE.fullmatch(str(acc.get('owner') or '')) or acc.get('title') not in A.GTA_TITLES \
                    or not (s / 'decrypted').is_file() or (s / 'bridge.json').exists():
                continue
            roots.add(root)
            if newest is None:
                newest = (s, root, acc)
        v = None
        if newest:
            s, root, acc = newest
            rows = []
            for d in sorted((s / 'dec').glob('sdimg_*')):
                if d.is_dir() and A.SLOT_RE.fullmatch(d.name) and (d / _inner(d.name)).is_file():
                    t, title = A.menu_info(d)
                    try:
                        sub = A.sfo_fields(d / 'sce_sys' / 'param.sfo').get('SUBTITLE', '')
                    except Exception:            # noqa: BLE001 - no param.sfo
                        sub = ''
                    rows.append((_ok_time(A, t) or 0, d.name, _text(title or sub)))
            if rows:
                t, file, name = max(rows)
                v = {'n': len(roots), 'chain': '%s/%s' % (hid, root), 'name': name, 'file': file, 'account': _text(acc.get('name')),
                     'downloaded': _name_time(root)}
        _HOME.update(key=key, at=time.monotonic(), v=v)
        return v
    except Exception:                    # noqa: BLE001 - a card, never a reason for the state to fail
        return None


# ---- profiles and files -------------------------------------------------------------------------------------------------------
def _pick(A, body):
    """(the game file, its folder, the save's name, whose (account), character) of what the page names: {version, slot}
    (a save of a kept save, as that version holds it) or {source} (a save of Save Swap's list: a profile or an opened file)."""
    if body.get('source'):
        src = next((s for s in A.swap_sources() if s['id'] == str(body['source'])), None)
        if not src:
            raise A.Fail('save_stale_item', 'that save is no longer on this PC')
        f = Path(src['path'])
        top = f.parent.parent
        came = _json(top / PROFILE_MARK).get('from')
        card = _json(top / FROM_MARK)
        who = _text(came.get('account')) if isinstance(came, dict) else _text(card.get('from')) if card.get('ok') else ''
        return f, f.parent, _text(src.get('subtitle')) or f.name, who
    info = _read(A, _resolve(A, body.get('version')), exact=True)
    c = (info or {}).get('content', {}).get(str(body.get('slot') or ''))
    if not info or not c or c['file'] is None:
        raise A.Fail('save_stale_item', 'that save is no longer on this PC')
    row = _save_row(A, str(body['slot']), c, False)
    return Path(c['file']), Path(c['dir']), row['name'] or _inner(str(body['slot'])), _text(info['acc'].get('name'))


def _readable(A, data):
    try:
        A.money.scan(data)
    except Exception as e:               # noqa: BLE001 - money.SaveError and the like: not a GTA VI story save
        raise A.Fail('save_unreadable', 'That save cannot be read: it is damaged or not a GTA VI story save (%s).' % type(e).__name__)


def make_profile(A, body):
    """/api/mysaves_profile {version, slot | source, name}: keep one save under a name, as a new folder in Documents\\GTA VI
    Saves (Save Swap lists it from there). Nothing else is changed."""
    name = re.sub(r'\s+', ' ', _text(body.get('name'), 200)).strip()[:NAME_MAX]
    if not name:
        raise A.Fail('mysaves_name', 'Type a name first.')
    f, folder, save, who = _pick(A, body)
    data = f.read_bytes()
    _readable(A, data)
    root = Path(A.documents_dir()) / 'GTA VI Saves'
    base = '%s - %s' % (time.strftime('%Y-%m-%d %H-%M'), A._file_name(name, 'Profile'))
    top, n = root / base, 2
    while top.exists():
        top, n = root / ('%s (%d)' % (base, n)), n + 1
    sub = A._file_name('%s (%s)' % (save, f.name), 'save')
    tmp = root / ('.mysaves-' + os.urandom(4).hex())
    try:
        (tmp / sub).mkdir(parents=True)
        if (folder / 'sce_sys' / 'param.sfo').is_file():          # its name in the game's Load menu goes with it (Save Swap)
            (tmp / sub / 'sce_sys').mkdir()
            shutil.copyfile(folder / 'sce_sys' / 'param.sfo', tmp / sub / 'sce_sys' / 'param.sfo')
        g = tmp / sub / f.name
        g.write_bytes(data)
        t = time.time()
        os.utime(g, (t, t))                                       # its own time: Save Swap lists it as itself
        if g.read_bytes() != data:
            raise OSError('the copy does not match')
        _write_json(tmp / PROFILE_MARK, {'v': V, 'name': name, 'made': int(t), 'sha256': hashlib.sha256(data).hexdigest(),
                                         'from': {'account': who, 'save': save, 'file': f.name,
                                                  'version': str(body.get('version') or ''), 'slot': str(body.get('slot') or '')}})
        os.rename(tmp, top)
    except OSError as e:
        shutil.rmtree(tmp, ignore_errors=True)
        raise A.Fail('mysaves_copy', 'The profile could not be kept (%s).' % type(e).__name__)
    A.log('My saves: "%s" kept as a profile (%s)' % (name, top.name))
    return {'id': top.name, 'name': name}


def export(A, body):
    """/api/mysaves_export {version, slot | source}: one ZIP in Documents\\GTA VI Saves\\Shared saves: the game file (no
    sce_sys) and its card. -> {name, folder}"""
    f, folder, save, who = _pick(A, body)
    data = f.read_bytes()
    _readable(A, data)
    progress, game_saved = A.swap_info(f)
    menu_t, _title = A.menu_info(folder)
    card = {'v': V, 'app': 'GTA VI Save Editor (Astra XO)', 'version': A.VERSION, 'name': save, 'from': who,
            'progress': progress, 'character': _character(f), 'saved': _ok_time(A, menu_t) or _ok_time(A, game_saved),
            'file': f.name, 'sha256': hashlib.sha256(data).hexdigest(), 'made': int(time.time())}
    out = Path(A.documents_dir()) / 'GTA VI Saves' / SHARED
    out.mkdir(parents=True, exist_ok=True)
    base = A._file_name('GTA VI - %s%s' % (save, ' - ' + who if who and '@' not in who else ''), 'GTA VI save') + ' ' + time.strftime('%Y-%m-%d %H-%M')
    z, n = out / (base + '.zip'), 2
    while z.exists():
        z, n = out / ('%s (%d).zip' % (base, n)), n + 1
    tmp = out / ('.mysaves-%s.zip' % os.urandom(4).hex())
    try:
        with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            zf.writestr(CARD, json.dumps(card, ensure_ascii=False, indent=1))
            zf.writestr('save/' + f.name, data)
        with zipfile.ZipFile(tmp) as zf:                         # read back: the very bytes
            if zf.read('save/' + f.name) != data:
                raise OSError('the file does not match')
        os.replace(tmp, z)
    except (OSError, zipfile.BadZipFile) as e:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise A.Fail('mysaves_copy', 'The file could not be saved (%s).' % type(e).__name__)
    A.log('My saves: saved to a file: %s' % z.name)
    return {'name': z.name, 'folder': str(out)}


def read_card(path):
    """The card of a saved file (a ZIP made by export), checked against its game file, or None."""
    try:
        with zipfile.ZipFile(path) as zf:
            info = zf.getinfo(CARD)
            if info.file_size > CARD_MAX:
                return None
            card = json.loads(zf.read(CARD).decode('utf-8'))
            if not isinstance(card, dict) or not re.fullmatch(r'(memory\.dat|SARC\d{4})', str(card.get('file') or '')):
                return None
            g = zf.getinfo('save/' + card['file'])
            if g.file_size > (64 << 20):
                return None
            ok = hashlib.sha256(zf.read(g)).hexdigest() == str(card.get('sha256') or '').lower()
    except (OSError, KeyError, ValueError, zipfile.BadZipFile, RuntimeError, NotImplementedError):
        return None
    out = {'ok': ok, 'from': _text(card.get('from')), 'name': _text(card.get('name')), 'file': card['file']}
    for k in ('progress', 'saved', 'made'):
        v = card.get(k)
        out[k] = v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    if card.get('character') in ('lucia', 'jason'):
        out['character'] = card['character']
    return out


def job_file(A, text):
    """/api/mysaves_file {path}: Open a save file: Save Swap's Add a folder (job_swap_folder: a folder, a ZIP or one file;
    PS5 save images are unlocked, decrypted saves taken as they are), and a saved file's card says whose save it was."""
    path = A._clean_path(text)
    card = read_card(path) if path and path.is_file() and path.suffix.lower() == '.zip' else None
    A.job_swap_folder(text)
    if card and card['ok']:
        lib = Path(A.SWAP_LIB)
        tops = [d for d in lib.glob('*') if d.is_dir() and not d.name.startswith('.') and _json(d / 'source.json').get('path') == str(path)]
        if tops:
            top = max(tops, key=lambda d: d.stat().st_mtime)
            try:
                _write_json(top / FROM_MARK, card)
                A.log('My saves: a saved file of %s (%s)' % (card['from'] or 'someone', card['name'] or card['file']))
            except OSError:
                pass


def open_folder(A, which):
    d = Path(A.documents_dir()) / 'GTA VI Saves'
    if which == 'shared':
        d = d / SHARED
    d.mkdir(parents=True, exist_ok=True)
    A.open_folder(d)
    return {'folder': str(d)}


# ---- the routes ---------------------------------------------------------------------------------------------------------------
def api(A, path, body, handler=None):
    """Every /api/mysaves* route (the H.do_POST hook). Jobs answer {'job': id}; the rest their result."""
    body = body if isinstance(body, dict) else {}
    if path in PC_ONLY and handler is not None and isinstance(handler, getattr(A, 'PH', ())):
        raise A.Fail('phone_pc_only', 'Do this on the PC.')
    if path == '/api/mysaves':
        with _LOCK:
            return listing(A)
    if path == '/api/mysaves_open':
        want = {k: body.get(k) for k in ('chain', 'version', 'mode') if body.get(k)} or LAST['open']
        if not want:
            raise A.Fail('bad_request')
        LAST['open'] = want
        return {'job': A.start_job('mysaves_open', lambda: job_open(A, want.get('chain'), want.get('version'), want.get('mode') or 'edit'))}
    if path == '/api/mysaves_check':
        if not _cur(A)[1]:
            raise A.Fail('bad_request', 'Open a save from My saves first.')
        return {'job': A.start_job('mysaves_check', lambda: job_check(A))}
    if path == '/api/mysaves_anyway':
        return anyway(A)
    if path == '/api/mysaves_skip':                  # 2.1.10 Trial: Skip the check (the user's own word; skip)
        return skip(A, body)
    if path in ('/api/mysaves_profile', '/api/mysaves_export'):
        if A.JOB['status'] == 'running':
            raise A.Fail('busy')
        with _LOCK:
            return make_profile(A, body) if path == '/api/mysaves_profile' else export(A, body)
    if path == '/api/mysaves_file':
        text = str(body.get('path') or '') or LAST['file']
        if not text:
            raise A.Fail('bad_request')
        LAST['file'] = text
        return {'job': A.start_job('mysaves_file', lambda: job_file(A, text))}
    if path == '/api/mysaves_folder':
        return open_folder(A, str(body.get('which') or ''))
    raise A.Fail('bad_request', 'unknown My saves route')
