# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
# GPL-3.0 with the additional terms in NOTICE.md: whoever copies this keeps these two lines.
"""1.2.7 Trial, "Easy sharing": every share code in a pasted text (the owner, 2026-12-16: "easily share outfit codes to my
Discord ... so people can copy it and they can use it as well"). A player copies a whole Discord message, several
messages, a pack of codes or a share file's text and pastes it once; scan() finds every code in it, reads each one with
sharecodes.read (nothing new reads a code: every check of today counts for each one) and gives each the name the text
gives it. NOTHING HERE WRITES, nothing is sent anywhere. The text is a stranger's: it is only matched and counted.

scan(text) -> {'kind': 'many', 'trial': True, 'n', 'more', 'items': [...]} in the order of the text. An item:
  {'title': the name the text gives it ('' when none), 'kind': 'outfit' | 'vehicle' | 'parts' | 'body' | 'bad',
   'code': the code (the long code read() gives; a body code as found; a bad one: the start of what was found),
   'at': where its head stands in the text, 'read': sharecodes.read's answer (outfit, vehicle, parts) or None,
   'problem': None or the refusal (a sharecodes error code), 'detail', and for a body code 'format' ('SGBODY1' or
   'AXBODY1'; the Body Editor reads and checks it, not this file)}.
A share file's text (JSON, Save Garage's .sgoutfit.json / .sgvehicle.json) gives its items the same way, 'file': True.
At most MAX_CODES codes are read (a code that comes again counts); 'more' says how many more heads of codes stand in
the text after them.
Refusals of the whole text: share_empty, share_too_long (more than sharecodes.MAX_TEXT, 32,000 characters).

FINDING THE CODES. The heads of every code we know (SG<n>-L-/-J- outfits, SGV<n>- cars, SGP<n>- car parts, SGBODY<n>- and
AXBODY<n>- bodies) are found the way sharecodes finds them: phone dashes are dashes, invisible characters do not count,
underscores of chat markup right before a head are no part of the text (only where no letter, digit, '/' or '-' stands
before them, as read() keeps it). Each code's text runs from its head to the next head; read() takes from that the
shortest reading whose checksum adds up, so a name or words behind a code never become part of it. A head with fewer
than sharecodes.MIN_CUT characters behind it ("SGV2- is new") is a word about codes and no item. The same outfit or car
twice (also its long and its short code) is one item: the first, with the first name found for it.

NAMES (all rules; a name is cleaned of markdown **, __, ~~, ||, backticks, '#' and '>' at the start, "(edited)", emoji
codes :fire: and <:x:123>, @names and <@123>, quotes and separators at its ends; 60 characters at most):
  1. The words on the code's own line before it, from the end of a code before it on that line: "Street King (Jason):
     SG2-J-...". "Outfit Name: X" or "Name - X" gives X. A label at its end goes ("Noir (Female) Code:" gives "Noir
     (Female)"); a label alone ("Code:", "Outfit code", "BODY CODE :", "here is outfit code") is no name. Words before
     it that are no name (a sentence of chat) mean no line above names it either (rule 3 is not asked).
  2. Else the words behind it on its own line, when they start with '<-', '←', '-', '–', '—' or '(' ("SG2-J-... <- Biker",
     "SGV2-... (Black Cat)": inside the brackets).
  3. Else the nearest line above it that is a name: blank lines, lines of markup only (```), a bare time, labels alone
     and file names ("x.json", "shot.png 2.1 MB") are skipped. The search stops, and the code has no name, at a Discord
     header ("User — Today at 6:26 PM", "User OP Original Poster — 12/14/26, 11:45 PM": the message starts there, the
     lines above are another message's), at a line with a code head
     (that line's name belongs to that code), at a line that is one long run of code characters (a wrapped code), at a
     sentence (more than MAX_WORDS words, more than 2 x MAX_NAME characters, or ending in '...' or '?'), at a link, and
     after MAX_UP lines. Links are never part of a name.
  A name is never taken from a line that holds another code, so one line names one code: never two by mistake. Rule 1
  and 2 read only the code's own line; rule 3 never passes a line with a code. A text with nothing that is a name gives
  '' and the page shows what it shows today.
"""
import json
import re

from . import partscode
from . import sharecodes
from . import sharefiles
import featurelib as fl
import outfitshare as osh

MAX_CODES = 60                         # codes read in one text; the rest is counted ('more')
MAX_NAME = 60                          # characters of a name
MAX_WORDS = 8                          # more words than this on a line: a sentence of chat, not a name
MAX_UP = 6                             # lines looked at above a code for its name (rule 3)
MAX_BAD = 120                          # characters of a code that cannot be read, shown on its row
LONG_RUN = 16                          # one run of code characters at least this long, alone on a line: a piece of a wrapped code
SP = osh.SPACE
# a body code (ui/characters.js and the Body Editor read it): Save Garage's SGBODY1- and our AXBODY1-
HEAD_B = re.compile('(?<![A-Za-z0-9_/-])(SG|AX)BODY(\\d{1,2})-', re.I)
BODY_RUN = re.compile('[0-9A-Za-z.-]+')
SG_BODY = re.compile(r'SGBODY1-[0-9a-f]{8}(?:\.[0-9a-f]{8}){0,63}', re.I)
AX_BODY = re.compile(r'AXBODY1-[0-9A-HJKMNP-TV-Za-hjkmnp-tv-z-]{2,400}')
HEADS = ((sharecodes.HEAD_V, 'vehicle'), (osh.HEAD, 'outfit'), (partscode.HEAD, 'parts'), (HEAD_B, 'body'))
RUN = re.compile('[A-Za-z0-9_-]+')
# a head anywhere, for "does this line hold a code" (rule 3)
ANY_HEAD = re.compile('(?<![A-Za-z0-9_/-])_*(?:SG[VP]?' + SP + '*\\d{1,3}' + SP + '*-|(?:SG|AX)BODY\\d{1,2}-)', re.I)

# ---- the cleaning of a name
MD = re.compile(r'```[A-Za-z]*|`+|\*\*+|(?<![A-Za-z0-9])__+|__+(?![A-Za-z0-9])|~~|\|\|')
EMOJI = re.compile(r'<a?:[A-Za-z0-9_~]{1,40}:\d{5,25}>|:[A-Za-z0-9_+~-]{2,40}:')
URL = re.compile(r'(?:https?://|www\.)\S+', re.I)
MENTION = re.compile(r'<[@#][!&]?\d{5,25}>|(?<![\w.])@[\w.]{2,32}')
EDITED = re.compile(r'\((?:edited|bearbeitet|modifié|editado|modificato|изменено|已编辑|編集済み|수정됨)\)', re.I)
LEADING = re.compile(r'^\s*(?:>>>|>|#{1,6}(?=\s)|[-*+•·](?=\s)|\d{1,2}[.)](?=\s))\s*')
ENDS = ' \t\'"“”‘’«»:;,.=|>~*_-–—'
LABEL_WORDS = r'(?:(?:my|the|his|her|our|this|new)\s+)?(?:(?:outfit|fit|car|vehicle|body|share|parts?|build|look|sg|sgv|sg2|sgv2|lucia|jason)\s+)*codes?'
LABEL = re.compile(r'^(?:(?:here(?:\s*(?:\'s|is|are))?|this\s+is|use|try|paste)\s+)?' + LABEL_WORDS + r'(?:\s+(?:here|below|is|for))?\s*[:=\-–—>]*$', re.I)
LABEL_END = re.compile(r'[\s:;,=|-]*\b' + LABEL_WORDS + r'\s*[:=\-–—>]*\s*$', re.I)
NAME_IS = re.compile(r'^(?:(?:outfit|fit|car|vehicle|body|build|look)\s+)?name\s*[:=\-–—]\s*(.+)$', re.I)
HEADER = re.compile(r'^.{1,64}?[—–-]\s*(?:today|yesterday|\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4})\b.{0,24}?\d{1,2}[:.]\d{2}\s*(?:[ap]\.?m\.?)?\s*$', re.I)
TIME = re.compile(r'^\[?\s*(?:(?:today|yesterday)\s+at\s+)?\d{1,2}[:.]\d{2}\s*(?:[ap]\.?m\.?)?\s*\]?$', re.I)
FILE = re.compile(r'^[^\\/:*?"<>|]{1,80}\.(?:json|txt|png|jpe?g|webp|gif|bmp|mp4|mov|zip)(?:\s+\d+(?:[.,]\d+)?\s*[kmg]?i?b)?$', re.I)
BEHIND = re.compile(r'^\s*(?:<-+|←|[-–—]+|\()\s*(.*)$')


def _err(code, detail=None):
    return fl.FeatureError(code, detail)


def _flat(text):
    """(the text as the readers look at it, where each of its characters stands in the pasted text): invisible characters
    taken out, phone dashes '-', underscores of markup right before a head a space (only where no letter, digit, '/' or '-'
    stands before them)."""
    pos = [i for i, ch in enumerate(text) if not osh.INVISIBLE.match(ch)]
    t = osh.DASHES.sub('-', osh.INVISIBLE.sub('', text))
    keep = re.compile('[A-Za-z0-9/-]')
    t = sharecodes.LEAD.sub(lambda m: m.group(0) if m.start() and keep.match(t, m.start() - 1) else ' ' * len(m.group(0)), t)
    return t, pos


def clean(s):
    """A piece of chat text -> a name, or '' (markdown, emoji codes, @names, "(edited)", separators at the ends gone;
    MAX_NAME characters)."""
    s = EDITED.sub(' ', URL.sub(' ', s))
    s = EMOJI.sub(' ', MENTION.sub(' ', s))
    s = MD.sub(' ', s)
    s = LEADING.sub('', s)
    s = partscode.plain(' '.join(s.split()), 4 * MAX_NAME)
    s = s.strip(ENDS)
    if s.startswith('(') and s.endswith(')') and s.count('(') == 1:
        s = s[1:-1].strip(ENDS)
    m = NAME_IS.match(s)
    if m:
        s = m.group(1).strip(ENDS)
    return s


def _name(s, label_end=False):
    """clean(s) when it is a name: not a label alone, not a header, a time or a file name, not a sentence; else ''."""
    s = clean(s)
    if label_end and s and not LABEL.match(s):
        s = LABEL_END.sub('', s).strip(ENDS)
        m = NAME_IS.match(s)
        s = m.group(1).strip(ENDS) if m else s
    if not s or LABEL.match(s) or HEADER.match(s) or TIME.match(s) or FILE.match(s):
        return ''
    if len(s.split()) > MAX_WORDS or len(s) > MAX_NAME * 2 or s.endswith(('...', '…', '?')):
        return ''
    return s[:MAX_NAME].rstrip(ENDS) if len(s) > MAX_NAME else s


def _skip_above(line):
    """Rule 3: True for a line that is passed over on the way up (nothing that names a code)."""
    c = clean(line)
    return not c or bool(LABEL.match(c) or HEADER.match(c) or TIME.match(c) or FILE.match(c))


def _lines(t):
    """[(start, end)] of every line of t ('\\n', '\\r\\n', '\\r' and the Unicode line breaks end one)."""
    out, at = [], 0
    for m in re.finditer('\r\n|[\n\r  \x0b\x0c\x85]', t):
        out.append((at, m.start()))
        at = m.end()
    out.append((at, len(t)))
    return out


def _heads(t):
    """[(start, end of the head, kind)] of every code head in t, in order; a run of characters right behind a head that is
    too short makes it a word about codes, not a code."""
    found = []
    for rx, kind in HEADS:
        for m in rx.finditer(t):
            if kind == 'body':
                r = BODY_RUN.match(t, m.end())
                if r is None or len(r.group(0)) < 8:
                    continue
            else:
                p = sharecodes.PIECE.match(t, m.end())
                if p is None or len(p.group(1)) < sharecodes.MIN_CUT:
                    continue
            found.append((m.start(), m.end(), kind))
    found.sort()
    out = []
    for h in found:                               # one place, one head (no two of our heads can start at one place)
        if not out or h[0] >= out[-1][1]:
            out.append(h)
    return out


def _line_of(lines, at):
    lo, hi = 0, len(lines) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if lines[mid][0] <= at:
            lo = mid
        else:
            hi = mid - 1
    return lo


def _run_end(t, h, line_end):
    """Where the code of head h stops on its own line: the end of the run of code characters right behind the head."""
    rx = BODY_RUN if h[2] == 'body' else RUN
    r = rx.match(t, h[1])
    return min(r.end() if r else h[1], line_end)


def _title(t, lines, heads, i):
    """The name of code i (the rules at the top)."""
    s, _, _ = heads[i]
    li = _line_of(lines, s)
    a, b = lines[li]
    prev = [h for h in heads[:i] if h[0] >= a]                    # codes before it on its own line
    start = _run_end(t, prev[-1], b) if prev else a
    name = _name(t[start:s], label_end=True)                     # rule 1
    if name:
        return name
    nxt = next((h[0] for h in heads[i + 1:] if h[0] < b), b)       # rule 2: up to a next code on the same line
    behind = EDITED.sub(' ', t[_run_end(t, heads[i], b):nxt])
    m = BEHIND.match(behind)
    if m:
        rest = m.group(1)
        if behind.lstrip().startswith('('):
            rest = rest.split(')', 1)[0]
        name = _name(rest)
        if name:
            return name
    said = clean(t[start:s])
    if prev or said and not LABEL.match(said) and not LABEL.match(LABEL_END.sub('', said).strip(ENDS) or 'code'):
        return ''                                # a code after another code, or inside a sentence: no line above names it
    for k in range(li - 1, max(-1, li - 1 - MAX_UP), -1):         # rule 3
        x = t[lines[k][0]:lines[k][1]]
        if ANY_HEAD.search(x):
            return ''
        c = clean(x)
        if RUN.fullmatch(c or '-') and len(c) >= LONG_RUN and re.search('[0-9_-]', c) or URL.search(x):
            return ''                            # a piece of a wrapped code, or a link: chat, no name
        if HEADER.match(clean(x)):              # a new message starts here: what stands above is another message's
            return ''
        if _skip_above(x):
            continue
        name = _name(x)
        return name                              # a name, or a sentence: either way the search ends here
    return ''


def _body(t, h):
    run = BODY_RUN.match(t, h[1]).group(0)
    code = t[h[0]:h[1]] + run
    fmt = code[:7].upper()
    rx = SG_BODY if fmt == 'SGBODY1' else AX_BODY if fmt == 'AXBODY1' else None
    m = rx.match(code) if rx else None
    if m is None or m.end() != len(code.rstrip('.-')) and fmt == 'SGBODY1':
        return {'kind': 'bad', 'code': code[:MAX_BAD], 'read': None, 'problem': 'share_version' if rx is None else 'share_bad_code',
                'detail': 'body', 'format': fmt}
    return {'kind': 'body', 'code': m.group(0), 'read': None, 'problem': None, 'detail': None, 'format': fmt}


def _one(t, h, end):
    """The item of the code at head h (its text runs to `end`)."""
    if h[2] == 'body':
        return _body(t, h)
    seg = t[h[0]:end]
    try:
        r = sharecodes.read(seg)
        return {'kind': r['kind'], 'code': r['code'], 'read': r, 'problem': None, 'detail': None}
    except fl.FeatureError as e:
        problem, detail = str(e), str(getattr(e, 'detail', '') or '') or None
    except Exception as e:                       # noqa: BLE001 - untrusted input: never a traceback
        problem, detail = 'share_bad_code', type(e).__name__
    first = t[h[0]:end].split('\n', 1)[0].split('\r', 1)[0].strip()
    return {'kind': 'bad', 'code': first[:MAX_BAD], 'read': None, 'problem': problem, 'detail': detail}


def _file(text):
    """A share file's text -> the items of scan(), or None when the text is no share file."""
    s = text.lstrip('﻿ \t\r\n')
    if not s.startswith('{'):
        return None
    try:
        json.loads(s)
    except (ValueError, RecursionError):
        return None
    try:
        pack = sharefiles.read(s)
    except fl.FeatureError:
        return None
    items = []
    for x in pack['items']:
        ok = x.get('kind') in ('outfit', 'vehicle')
        items.append({'title': clean(x.get('title') or '')[:MAX_NAME], 'kind': x['kind'] if ok else 'bad',
                      'code': x.get('code') if ok else '', 'at': 0, 'read': {k: v for k, v in x.items() if k not in ('title', 'note')} if ok else None,
                      'problem': None if ok else x.get('problem'), 'detail': None if ok else x.get('detail') or None})
    return items


def scan(text):
    """Every code in a pasted text (the rules at the top of this file); nothing written."""
    if not isinstance(text, str) or not text.strip():
        raise _err('share_empty')
    if len(text) > sharecodes.MAX_TEXT:
        raise _err('share_too_long')
    items = _file(text)
    if items is not None:
        return {'kind': 'many', 'trial': True, 'file': True, 'n': len(items), 'more': 0, 'items': items}
    t, pos = _flat(text)
    lines, heads = _lines(t), _heads(t)
    items, seen, more = [], {}, 0
    for i, h in enumerate(heads):
        if i >= MAX_CODES:                       # read() calls, the same code again too: the work stays bounded
            more = len(heads) - i
            break
        end = heads[i + 1][0] if i + 1 < len(heads) else len(t)
        it = _one(t, h, end)
        title = _title(t, lines, heads, i)
        key = (it['kind'], it['code'].upper() if it['kind'] in ('body', 'bad') else it['code'])
        if key in seen:                          # the same code again (or its long and short form): one card
            first = items[seen[key]]
            if not first['title'] and title:
                first['title'] = title
            continue
        seen[key] = len(items)
        items.append(dict(it, title=title, at=pos[h[0]]))
    return {'kind': 'many', 'trial': True, 'n': len(items), 'more': more, 'items': items}
