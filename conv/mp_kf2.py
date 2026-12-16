"""KF2 reader per max_payne_ldb_importer docs (DATA_TYPES.MD tags, KF2.MD KeyframeAnimation layout)."""
import struct

class Rd:
    def __init__(s, b, p, e): s.b, s.p, s.e = b, p, e
    def take(s, n):
        if s.p + n > s.e: raise ValueError('read past end')
        v = s.b[s.p:s.p+n]; s.p += n; return v
    def tag(s): return s.take(1)[0]
    def val(s):
        t = s.tag()
        if t in (0x02, 0x03, 0x12, 0x13, 0x14, 0x0f, 0x10, 0x11, 0x00, 0x01, 0x04, 0x05, 0x07, 0x08):
            n = {0x02:4,0x03:4,0x00:4,0x01:4,0x12:3,0x0f:3,0x13:2,0x10:2,0x14:1,0x11:1,0x04:2,0x05:2,0x07:1,0x08:1}[t]
            raw = s.take(n)
            signed = t in (0x02,0x12,0x13,0x14,0x00,0x04,0x07)
            return int.from_bytes(raw, 'little', signed=signed)
        if t == 0x09: return struct.unpack('<f', s.take(4))[0]
        if t == 0x0e: return bool(s.take(1)[0])
        if t == 0x0d:
            n = s.val(); return s.take(n).decode('latin1')
        if t == 0x1a: return list(struct.unpack('<12f', s.take(48)))
        if t == 0x16: return list(struct.unpack('<3f', s.take(12)))
        raise ValueError(f'unhandled tag {t:#x} at {s.p-1}')

def chunks(b, p, e):
    while p < e:
        if b[p] != 0x0c: raise ValueError(f'chunk tag {b[p]:#x} at {p}')
        cid, ver, size = struct.unpack_from('<III', b, p+1)
        yield cid, ver, p+13, p+size
        p += size

def read_kf2(path):
    b = open(path,'rb').read()
    anims = []
    for cid, ver, a, z in chunks(b, 0, len(b)):
        assert cid == 0x10012, hex(cid)
        r = Rd(b, a, z)
        # inner Animation chunk
        _, iv, ia, iz = next(chunks(b, r.p, z))
        ir = Rd(b, ia, iz)
        obj = ir.val(); fps = ir.val(); loop = ir.val()
        r.p = iz
        parent = r.val(); loop_interp = r.val()
        stored_total = r.val(); count = r.val()
        keys = []
        for _ in range(count):
            fid = r.val(); m = r.val(); keys.append((fid, m))
        vis = []
        if ver >= 1:
            vc = r.val()
            for _ in range(vc): vis.append((r.val(), r.val()))
        if ver >= 2: r.val()          # loopToFrame
        if ver >= 3: r.val()          # normalizationMode
        if ver >= 4: r.val()          # scalingFlag
        assert r.p == z, f'{obj}: consumed {r.p-a} of {z-a} bytes'
        anims.append(dict(name=obj, fps=fps, loop=loop, parent=parent, keys=keys, total=stored_total, ver=ver))
    return anims
