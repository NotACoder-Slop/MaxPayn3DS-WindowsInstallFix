"""SKD version 0 reader (MP1), per max_payne_ldb_importer docs/specification/SKD.MD."""
import struct
from mp_kf2 import Rd

def read_skd(path):
    b = open(path,'rb').read()
    assert b[0] == 0x0c
    cid, ver, total = struct.unpack_from('<III', b, 1)
    assert cid == 0x00010014 and total == len(b), (hex(cid), total, len(b))
    r = Rd(b, 13, len(b))
    lists = []
    for _ in range(3):
        n = r.val(); lists.append([(r.val(), r.val(), r.val()) for _ in range(n)])
    skin_names = [r.val() for _ in range(r.val())]
    bones = [r.val() for _ in range(r.val())]
    vcount = r.val(); vecs = [tuple(r.val()) for _ in range(vcount)]
    assert r.p == len(b), f'{len(b)-r.p} trailing bytes'
    return dict(version=ver, influence_lists=lists, skin_objects=skin_names, bones=bones, legacy_vectors=vecs)
