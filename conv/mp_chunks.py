"""Minimal reader for Max Payne KF2 / SKD chunk files (per docs/specification in max_payne_ldb_importer)."""
import struct

SIZES = {0x00:(4,'i'),0x01:(4,'I'),0x02:(4,'i'),0x12:(3,'i'),0x13:(2,'i'),0x14:(1,'i'),
         0x03:(4,'I'),0x0f:(3,'I'),0x10:(2,'I'),0x11:(1,'I'),0x04:(2,'h'),0x05:(2,'H'),
         0x06:(1,'c'),0x07:(1,'b'),0x08:(1,'B'),0x09:(4,'f'),0x0a:(8,'d'),0x0e:(1,'?')}

class R:
    def __init__(s, buf, pos=0, end=None):
        s.b = buf; s.p = pos; s.end = len(buf) if end is None else end
    def take(s, n):
        if s.p + n > s.end: raise ValueError('read past end')
        v = s.b[s.p:s.p+n]; s.p += n; return v
    def u32(s): return struct.unpack('<I', s.take(4))[0]
    def tag(s):
        t = s.take(1)[0]
        return t
    def val(s, expect=None):
        t = s.tag()
        if expect is not None and t not in (expect if isinstance(expect, tuple) else (expect,)):
            raise ValueError(f'tag {t:#x} at {s.p-1}, expected {expect}')
        if t == 0x0d:
            n = s.int_any(); return s.take(n).decode('latin1')
        if t in (0x15,0x16,0x17,0x18,0x19,0x1a,0x1b):
            cnt = {0x15:2,0x16:3,0x17:4,0x18:4,0x19:9,0x1a:12,0x1b:16}[t]
            return list(struct.unpack('<%df' % cnt, s.take(4*cnt)))
        if t == 0x26:
            return struct.unpack('<e', s.take(2))[0]
        if t not in SIZES: raise ValueError(f'unknown tag {t:#x} at {s.p-1}')
        n, f = SIZES[t]
        raw = s.take(n)
        if f == 'c': return raw
        if n == 3: raw = raw + (b'\xff' if f == 'i' and raw[2] & 0x80 else b'\x00')
        if n == 3 and f == 'I': raw = raw + b'\x00'
        if n == 1 and f == 'I': return raw[0]
        if n == 2 and f == 'I': return struct.unpack('<H', raw)[0]
        if n == 4 and f == 'I': return struct.unpack('<I', raw)[0]
        if n == 3 and f == 'i': return struct.unpack('<i', raw)[0]
        if n == 2 and f == 'i': return struct.unpack('<h', raw)[0]
        if n == 1 and f == 'i': return struct.unpack('<b', raw)[0]
        return struct.unpack('<' + f, raw)[0]
    def int_any(s):
        v = s.val(); return int(v)
    def marker(s, m):
        t = s.take(1)[0]
        if t != m: raise ValueError(f'marker {t:#x}, expected {m:#x} at {s.p-1}')

def chunks(buf, start=0, end=None):
    """Yield (id, version, payload_start, payload_end) for consecutive chunks."""
    p = start; end = len(buf) if end is None else end
    while p < end:
        if buf[p] != 0x0c: raise ValueError(f'chunk tag {buf[p]:#x} at {p}')
        cid, ver, size = struct.unpack_from('<III', buf, p+1)
        if size < 13 or p + size > end: raise ValueError(f'bad chunk size {size} at {p}')
        yield cid, ver, p+13, p+size
        p += size
