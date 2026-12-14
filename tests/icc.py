"""Profilo ICC CMYK sintetico (v2, mft2) solo per i test: CMYK naive <-> Lab, A2B0 e B2A0."""
import struct

M = [[0.4360747, 0.3850649, 0.1430804], [0.2225045, 0.7168786, 0.0606169], [0.0139322, 0.0971045, 0.7141733]]
WHITE = (0.9642, 1.0, 0.8249)
INV = [[3.1338561, -1.6168667, -0.4906146], [-0.9787684, 1.9161415, 0.0334540], [0.0719453, -0.2289914, 1.4052427]]


def _lin(v):
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def _gam(v):
    v = max(0.0, min(1.0, v))
    return 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055


def rgb_to_lab(r, g, b):
    xyz = [sum(M[i][j] * _lin(c) for j, c in enumerate((r, g, b))) / WHITE[i] for i in range(3)]
    f = [t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116 for t in xyz]
    return 116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])


def lab_to_rgb(L, a, b):
    fy = (L + 16) / 116
    f = [fy + a / 500, fy, fy - b / 200]
    xyz = [(t ** 3 if t ** 3 > 216 / 24389 else (116 * t - 16) / (24389 / 27)) * WHITE[i] for i, t in enumerate(f)]
    return tuple(_gam(sum(INV[i][j] * xyz[j] for j in range(3))) for i in range(3))


def _enc(L, a, b):
    return (round(max(0, min(65280, L * 652.8))), round(max(0, min(65535, (a + 128) * 256))), round(max(0, min(65535, (b + 128) * 256))))


def _mft2(inch, outch, grid, clut):
    ident = struct.pack(">9i", 65536, 0, 0, 0, 65536, 0, 0, 0, 65536)
    head = b"mft2" + bytes(4) + bytes([inch, outch, grid, 0]) + ident + struct.pack(">HH", 2, 2)
    tab = struct.pack(">HH", 0, 65535) * inch
    out = struct.pack(">HH", 0, 65535) * outch
    return head + tab + b"".join(struct.pack(">H", v) for v in clut) + out


def cmyk_profile() -> bytes:
    n = 9
    a2b = []
    for c in range(n):
        for m in range(n):
            for y in range(n):
                for k in range(n):
                    c_, m_, y_, k_ = (v / (n - 1) for v in (c, m, y, k))
                    a2b += _enc(*rgb_to_lab((1 - c_) * (1 - .9 * k_), (1 - m_) * (1 - .9 * k_), (1 - y_) * (1 - .9 * k_)))
    g = 17
    b2a = []
    for i in range(g):
        for j in range(g):
            for l in range(g):
                L, a, b = i / (g - 1) * 100, j / (g - 1) * 255 - 128, l / (g - 1) * 255 - 128
                r, gr, bl = lab_to_rgb(L, a, b)
                k = min(1.0, (1 - max(r, gr, bl)) / .9)
                d = (1 - .9 * k) or 1
                b2a += [round(max(0, min(1, v)) * 65535) for v in (1 - r / d, 1 - gr / d, 1 - bl / d, k)]

    def text(s):
        return b"desc" + bytes(4) + struct.pack(">I", len(s) + 1) + s.encode() + b"\0" + bytes(4 + 4 + 2 + 1 + 67)

    xyz = b"XYZ " + bytes(4) + struct.pack(">3i", *(round(v * 65536) for v in WHITE))
    tags = [(b"desc", text("Test CMYK")), (b"cprt", b"text" + bytes(4) + b"Test\0"), (b"wtpt", xyz),
            (b"A2B0", _mft2(4, 3, n, a2b)), (b"B2A0", _mft2(3, 4, g, b2a))]
    off, table, body = 128 + 4 + 12 * len(tags), b"", b""
    for sig, data in tags:
        data += bytes(-len(data) % 4)
        table += sig + struct.pack(">II", off + len(body), len(data))
        body += data
    size = off + len(body)
    header = struct.pack(">I4sI4s4s4s", size, b"lcms", 0x02400000, b"prtr", b"CMYK", b"Lab ") + bytes(12) + b"acsp" + bytes(24) \
        + struct.pack(">I3i", 0, *(round(v * 65536) for v in WHITE)) + bytes(48)
    return header + struct.pack(">I", len(tags)) + table + body
