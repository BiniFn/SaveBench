# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
r"""A small QR code maker for "Use on phone" (2026-12-02): byte mode, error correction L or M, versions 1-10 (up to 271
bytes at L), the mask with the lowest penalty. Pure Python, no package to install. matrix(text) gives the rows as
strings of '1' (dark) and '0'. Follows ISO/IEC 18004 the way Project Nayuki's public QR generator lays it out
(the tables, the block split, the zig-zag placement, the format and version bits); written fresh here.
engine\test_phone.py decodes the result with OpenCV when it is installed."""

# error correction codewords per block, and blocks, for versions 1-10 (index 0 unused)
ECC = {'L': [None, 7, 10, 15, 20, 26, 18, 20, 24, 30, 18], 'M': [None, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26]}
BLOCKS = {'L': [None, 1, 1, 1, 1, 1, 2, 2, 2, 2, 4], 'M': [None, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5]}
FORMAT_BITS = {'L': 1, 'M': 0}
MAX_VERSION = 10


def _mul(x, y):
    """Multiply in GF(2^8) with the QR polynomial 0x11D."""
    z = 0
    for i in range(7, -1, -1):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z & 0xFF


def _divisor(degree):
    r = [0] * (degree - 1) + [1]
    root = 1
    for _ in range(degree):
        for j in range(degree):
            r[j] = _mul(r[j], root)
            if j + 1 < degree:
                r[j] ^= r[j + 1]
        root = _mul(root, 0x02)
    return r


def _remainder(data, div):
    r = [0] * len(div)
    for b in data:
        f = b ^ r.pop(0)
        r.append(0)
        for i, c in enumerate(div):
            r[i] ^= _mul(c, f)
    return r


def _raw_modules(ver):
    n = (16 * ver + 128) * ver + 64
    if ver >= 2:
        a = ver // 7 + 2
        n -= (25 * a - 10) * a - 55
        if ver >= 7:
            n -= 36
    return n


def _data_capacity(ver, ecl):
    return _raw_modules(ver) // 8 - ECC[ecl][ver] * BLOCKS[ecl][ver]


def _align_positions(ver):
    if ver == 1:
        return []
    n = ver // 7 + 2
    step = (ver * 8 + n * 3 + 5) // (n * 4 - 4) * 2
    size = ver * 4 + 17
    out, pos = [6], size - 7
    for _ in range(n - 1):
        out.insert(1, pos)
        pos -= step
    return out


def _codewords(data, ver, ecl):
    bits = [0, 1, 0, 0]                                   # byte mode
    cc = 8 if ver <= 9 else 16
    bits += [(len(data) >> i) & 1 for i in range(cc - 1, -1, -1)]
    for b in data:
        bits += [(b >> i) & 1 for i in range(7, -1, -1)]
    cap = _data_capacity(ver, ecl) * 8
    bits += [0] * min(4, cap - len(bits))
    bits += [0] * (-len(bits) % 8)
    words = [int(''.join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = 0xEC
    while len(words) < cap // 8:
        words.append(pad)
        pad ^= 0xEC ^ 0x11
    # split into blocks, add the error correction, interleave
    nb, el = BLOCKS[ecl][ver], ECC[ecl][ver]
    raw = _raw_modules(ver) // 8
    short_n = nb - raw % nb
    short_len = raw // nb
    div = _divisor(el)
    blocks, k = [], 0
    for i in range(nb):
        dl = short_len - el + (0 if i < short_n else 1)
        d = words[k:k + dl]
        k += dl
        e = _remainder(d, div)
        if i < short_n:
            d = d + [0]                                   # a gap so every block has the same length
        blocks.append(d + e)
    out = []
    for i in range(len(blocks[0])):
        for j, b in enumerate(blocks):
            if i != short_len - el or j >= short_n:
                out.append(b[i])
    assert len(out) == raw
    return out


class _Grid:
    def __init__(self, ver):
        self.size = ver * 4 + 17
        self.m = [[False] * self.size for _ in range(self.size)]
        self.f = [[False] * self.size for _ in range(self.size)]

    def set(self, x, y, dark):
        self.m[y][x] = dark
        self.f[y][x] = True


def _functions(g, ver):
    n = g.size
    for i in range(n):                                    # timing
        g.set(6, i, i % 2 == 0)
        g.set(i, 6, i % 2 == 0)
    for cx, cy in ((3, 3), (n - 4, 3), (3, n - 4)):       # finders with their separators
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                x, y = cx + dx, cy + dy
                if 0 <= x < n and 0 <= y < n:
                    d = max(abs(dx), abs(dy))
                    g.set(x, y, d not in (2, 4))
    al = _align_positions(ver)
    last = len(al) - 1
    for i, ax in enumerate(al):
        for j, ay in enumerate(al):
            if (i == 0 and j == 0) or (i == 0 and j == last) or (i == last and j == 0):
                continue
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    g.set(ax + dx, ay + dy, max(abs(dx), abs(dy)) != 1)
    _format(g, 'L', 0)                                    # reserved now, written for real after masking
    if ver >= 7:
        rem = ver
        for _ in range(12):
            rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
        bits = ver << 12 | rem
        for i in range(18):
            bit = (bits >> i) & 1 == 1
            a, b = n - 11 + i % 3, i // 3
            g.set(a, b, bit)
            g.set(b, a, bit)


def _format(g, ecl, mask):
    n = g.size
    data = FORMAT_BITS[ecl] << 3 | mask
    rem = data
    for _ in range(10):
        rem = (rem << 1) ^ ((rem >> 9) * 0x537)
    bits = (data << 10 | rem) ^ 0x5412
    bit = lambda i: (bits >> i) & 1 == 1
    for i in range(6):
        g.set(8, i, bit(i))
    g.set(8, 7, bit(6))
    g.set(8, 8, bit(7))
    g.set(7, 8, bit(8))
    for i in range(9, 15):
        g.set(14 - i, 8, bit(i))
    for i in range(8):
        g.set(n - 1 - i, 8, bit(i))
    for i in range(8, 15):
        g.set(8, n - 15 + i, bit(i))
    g.set(8, n - 8, True)                                 # the dark module


def _place(g, words):
    n, i, total = g.size, 0, len(words) * 8
    right = n - 1
    while right >= 1:
        if right == 6:
            right = 5
        for vert in range(n):
            for j in range(2):
                x = right - j
                up = ((right + 1) & 2) == 0
                y = n - 1 - vert if up else vert
                if not g.f[y][x] and i < total:
                    g.m[y][x] = (words[i >> 3] >> (7 - (i & 7))) & 1 == 1
                    i += 1
        right -= 2


MASKS = [lambda x, y: (x + y) % 2 == 0, lambda x, y: y % 2 == 0, lambda x, y: x % 3 == 0,
         lambda x, y: (x + y) % 3 == 0, lambda x, y: (x // 3 + y // 2) % 2 == 0,
         lambda x, y: x * y % 2 + x * y % 3 == 0, lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
         lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0]


def _apply(g, mask):
    fn = MASKS[mask]
    for y in range(g.size):
        for x in range(g.size):
            if not g.f[y][x] and fn(x, y):
                g.m[y][x] = not g.m[y][x]


def _penalty(m):
    n, p = len(m), 0
    for lines in (m, [list(c) for c in zip(*m)]):
        for row in lines:
            run, prev = 0, None
            for v in row:
                run = run + 1 if v == prev else 1
                prev = v
                if run == 5:
                    p += 3
                elif run > 5:
                    p += 1
            s = ''.join('1' if v else '0' for v in row)
            p += 40 * (s.count('10111010000') + s.count('00001011101'))
    for y in range(n - 1):
        for x in range(n - 1):
            if m[y][x] == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]:
                p += 3
    dark = sum(v for row in m for v in row)
    p += abs(dark * 20 - n * n * 10) // (n * n) * 10
    return p


def matrix(text, ecl='M'):
    """The QR code of `text` (str, UTF-8) as rows of '1'/'0', the smallest version 1-10 that fits at `ecl`;
    ValueError when it does not fit."""
    data = text.encode('utf-8')
    ver = next((v for v in range(1, MAX_VERSION + 1)
                if 4 + (8 if v <= 9 else 16) + 8 * len(data) <= _data_capacity(v, ecl) * 8), None)
    if ver is None:
        raise ValueError('qr_too_long')
    words = _codewords(data, ver, ecl)
    best = None
    for mask in range(8):
        g = _Grid(ver)
        _functions(g, ver)
        _place(g, words)
        _apply(g, mask)
        _format(g, ecl, mask)
        score = _penalty(g.m)
        if best is None or score < best[0]:
            best = (score, g)
    return [''.join('1' if v else '0' for v in row) for row in best[1].m]
