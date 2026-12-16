"""Convert SM64 Mario (actors/mario) to a MAX4 actor file for MaxPayn3DS.
Rigid skinning: each vertex belongs to one animated part (weight 1).
Row-vector convention, as in scripts/pack_player.py. Output: /workspace/conv/mario.actor"""
import re, sys, math, struct, json
import numpy as np
from PIL import Image
sys.path.insert(0, '/workspace/mp/scripts')
from native_texture import texture as encode_texture

SM = '/workspace/sm64'
MAR = SM + '/actors/mario'
SCALE = 0.012         # SM64 units -> metres (Max ~1.8 tall); applied on top of the 0.25 root GEO_SCALE
MAX_TEX = 12
CLIP_MAP = [         # Max clip (13, in CLIPS order) -> (SM64 Mario anim ID, reverse?)
    ('idle_aim_beretta', 0xC5, False), ('Walk', 0x48, False), ('Run', 0x72, False),
    ('WalkBackward', 0x48, True), ('StrafeLeft', 0x7F, False), ('StrafeRight', 0x80, False),
    ('ShootBeretta', 0x67, False), ('ReloadBeretta', 0xC5, False),
    ('idle_aim_pumpshotgun', 0xC5, False), ('ShootPumpShotgun', 0x69, False),
    ('ReloadPumpShotgun', 0xC5, False), ('death_shotgun_a', 0x03, False), ('JumpUp', 0x4D, False)]

def num(s):
    return int(s.strip(), 0)

# ---------- geo layouts ----------
GEO = open(MAR + '/geo.inc.c').read()
GEO = re.sub(r'//[^\n]*', '', GEO)
def layout_cmds(name):
    m = re.search(r'const GeoLayout %s\[\] = \{(.*?)\n\};' % name, GEO, re.S)
    out = []
    for tok in re.findall(r'(GEO_\w+)\(((?:[^()]|\([^()]*\))*)\)', m.group(1)):
        out.append((tok[0], [a.strip() for a in tok[1].split(',')] if tok[1].strip() else []))
    return out

def build(name):
    root = []; stack = [root]
    for op, a in layout_cmds(name):
        if op == 'GEO_OPEN_NODE':
            stack.append(stack[-1][-1]['children'])
        elif op == 'GEO_CLOSE_NODE':
            stack.pop()
        elif op == 'GEO_BRANCH':
            stack[-1].append({'op': op, 'a': a, 'children': build(a[1])})
        elif op in ('GEO_RETURN', 'GEO_END'):
            pass
        else:
            stack[-1].append({'op': op, 'a': a, 'children': []})
    return root

# ---------- anim ----------
TYPE_T, TYPE_LAT, TYPE_VERT, TYPE_NOT, TYPE_ROT = range(5)
class Anim:
    def __init__(self, st):
        self.flags = st['flags']; self.div = st['div']; self.start = st['start']
        self.loop_start = st['loop_start']; self.loop_end = st['loop_end']
        self.values = st['values']; self.index = st['index']
    def reset(self, frame):
        self.p = 0; self.frame = frame
        f = self.flags
        if f & 8: self.type = TYPE_VERT
        elif f & 0x10: self.type = TYPE_LAT
        elif f & 0x40: self.type = TYPE_NOT
        else: self.type = TYPE_T
    def take(self):
        length, off = self.index[self.p], self.index[self.p + 1]
        self.p += 2
        res = off + self.frame if self.frame < length else off + length - 1
        return self.values[res]
    def translate(self, t):
        if self.type == TYPE_T:
            t = [t[i] + self.take() for i in range(3)]
            t = [t[0], t[1], t[2]]; self.type = TYPE_ROT
        elif self.type == TYPE_LAT:
            t[0] += self.take(); self.p += 2; t[2] += self.take(); self.type = TYPE_ROT
        elif self.type == TYPE_VERT:
            self.p += 2; t[1] += self.take(); self.p += 2; self.type = TYPE_ROT
        elif self.type == TYPE_NOT:
            self.p += 6; self.type = TYPE_ROT
        return t
    def rotate(self):
        return [self.take(), self.take(), self.take()]

def load_anims():
    anims = {}
    for path in __import__('glob').glob(SM + '/assets/anims/*.inc.c'):
        src = open(path).read()
        arrays = {}
        for m in re.finditer(r'static const (u16|s16) (\w+)\[\] = \{(.*?)\};', src, re.S):
            vals = [num(x) for x in re.findall(r'-?(?:0x[0-9A-Fa-f]+|\d+)', m.group(3))]
            if m.group(1) == 's16':   # hex literals such as 0xFFDC are two's complement
                vals = [v - 0x10000 if v >= 0x8000 else v for v in vals]
            arrays[m.group(2)] = vals
        for m in re.finditer(r'static const struct Animation (\w+)\[\] = \{(.*?)\};', src, re.S):
            toks = [t.strip() for t in m.group(2).split(',') if t.strip()]
            nums = [num(t) for t in toks[:5]]
            vals = [t for t in toks if t.endswith('_values')][0]
            idx = [t for t in toks if t.endswith('_indices')][0]
            anims[m.group(1)] = dict(flags=nums[0], div=nums[1], start=nums[2],
                                     loop_start=nums[3], loop_end=nums[4],
                                     values=arrays[vals], index=arrays[idx])
    return anims

def hexid_map():
    txt = open(SM + '/include/mario_animation_ids.h').read()
    return {int(h, 16): n for h, n in re.findall(r'/\*\s*0x([0-9A-Fa-f]+)\s*\*/\s*(MARIO_ANIM_\w+)', txt)}

# ---------- transforms (row-vector, SM64 layout) ----------
def rt_matrix(t, r):
    def ang(c): return math.sin(c * 2 * math.pi / 65536), math.cos(c * 2 * math.pi / 65536)
    sx, cx = ang(r[0]); sy, cy = ang(r[1]); sz, cz = ang(r[2])
    m = np.eye(4)
    m[0, :3] = [cy*cz, cy*sz, -sy]
    m[1, :3] = [sx*sy*cz - cx*sz, sx*sy*sz + cx*cz, sx*cy]
    m[2, :3] = [cx*sy*cz + sx*sz, cx*sy*sz - sx*cz, cx*cy]
    m[3, :3] = t
    return m

# ---------- skeleton walk ----------
class Ctx:
    def __init__(self, anim=None, frame=0):
        self.bones = []; self.bone_w = []; self.draws = []; self.parents = []
        self.anim = anim; self.frame = frame
        if anim: anim.reset(frame)

def walk(nodes, pw, bone, ctx, emit):
    for n in nodes:
        op, a = n['op'], n['a']
        if op == 'GEO_ANIMATED_PART':
            x, y, z = (num(v) for v in a[1:4])
            name = a[4] if len(a) > 4 else 'NULL'
            b = len(ctx.bones)
            ctx.bones.append(name); ctx.bone_w.append(None); ctx.parents.append(bone)
            t, r = [x, y, z], [0, 0, 0]
            if ctx.anim:
                t = ctx.anim.translate([float(x), float(y), float(z)])
                r = ctx.anim.rotate()
            w = rt_matrix(t, r) @ pw
            ctx.bone_w[b] = w
            if name != 'NULL' and emit: ctx.draws.append((name, w, b))
            walk(n['children'], w, b, ctx, emit)
        elif op in ('GEO_ROTATION_NODE', 'GEO_TRANSLATE_ROTATE', 'GEO_TRANSLATE_NODE',
                    'GEO_TRANSLATE_ROTATE_WITH_DL'):
            if op == 'GEO_ROTATION_NODE':
                w = rt_matrix([0, 0, 0], [num(v) for v in a[0:3]]) @ pw
            elif op == 'GEO_TRANSLATE_NODE':
                w = rt_matrix([num(v) for v in a[1:4]], [0, 0, 0]) @ pw
            else:
                w = rt_matrix([num(v) for v in a[1:4]], [num(v) for v in a[4:7]]) @ pw
            walk(n['children'], w, bone, ctx, emit)
        elif op == 'GEO_SCALE':
            s = num(a[1]) / 65536.0
            m = np.eye(4); m[0, 0] = m[1, 1] = m[2, 2] = s
            walk(n['children'], m @ pw, bone, ctx, emit)
        elif op == 'GEO_DISPLAY_LIST':
            if emit and a[1] != 'NULL': ctx.draws.append((a[1], pw, bone))
        elif op == 'GEO_SWITCH_CASE':
            # default case = 0; unselected cases are not traversed (the animation
            # stream only has entries for the default-selected parts: 20 here)
            if n['children']:
                walk([n['children'][0]], pw, bone, ctx, emit)
        else:
            walk(n['children'], pw, bone, ctx, emit)

# ---------- display lists and vertices ----------
MODEL = open(MAR + '/model.inc.c').read()
MODEL = re.sub(r'//[^\n]*', '', MODEL)
VTX = {}
for m in re.finditer(r'Vtx\s+(\w+)\[\]\s*=\s*\{(.*?)\};', MODEL, re.S):
    ents = re.findall(r'\{\{\{\s*(-?\d+),\s*(-?\d+),\s*(-?\d+)\s*\},\s*-?\d+,\s*\{\s*(-?\d+),\s*(-?\d+)\s*\}', m.group(2))
    VTX[m.group(1)] = [tuple(int(x) for x in e) for e in ents]
GFX = {}
for m in re.finditer(r'Gfx\s+(\w+)\[\]\s*=\s*\{(.*?)\};', MODEL, re.S):
    cmds = []
    for op, a in re.findall(r'(gs\w+)\(((?:[^()]|\([^()]*\))*)\)', m.group(2)):
        cmds.append((op, [x.strip() for x in a.split(',')] if a.strip() else []))
    GFX[m.group(1)] = cmds
LIGHTS = {}
for m in re.finditer(r'(\w+)\s*=\s*gdSPDefLights1\(([^)]*)\)', MODEL):
    v = [int(x.strip(), 0) for x in m.group(2).split(',')]
    LIGHTS[m.group(1)] = tuple(v[3:6])
TEXFILE = {}
for m in re.finditer(r'Texture\s+(\w+)\[\]\s*=\s*\{\s*#include\s*"([^"]+)"', MODEL):
    TEXFILE[m.group(1)] = SM + '/' + m.group(2).replace('.inc.c', '.png')

class Draw:
    """Flatten one geo DL instance into triangles: (vtx key, uv) with texture name."""
    def __init__(self):
        self.tris = []
def flatten(dlname, state, tris):
    for op, a in GFX[dlname]:
        if op == 'gsSPVertex':
            arr, n, start = a[0], int(a[1], 0), int(a[2], 0)
            for i in range(n):
                state['buf'][start + i] = (arr, i)
        elif op == 'gsSP1Triangle':
            tri(state, [int(x, 0) for x in a[:3]], tris)
        elif op == 'gsSP2Triangles':
            tri(state, [int(x, 0) for x in a[0:3]], tris)
            tri(state, [int(x, 0) for x in a[4:7]], tris)
        elif op == 'gsSPTexture':
            state['texon'] = (a[-1] == 'G_ON')
        elif op == 'gsSPLight' and a[1] == '1':
            state['light'] = a[0].replace('&', '').split('.')[0]
        elif op in ('gsDPSetTextureImage',):
            state['tex'] = a[3]
        elif op == 'gsDPLoadTextureBlock':
            state['tex'] = a[0]
        elif op == 'gsSPDisplayList' or op == 'gsSPBranchList':
            flatten(a[0], state, tris)
            if op == 'gsSPBranchList': return
        elif op == 'gsSPEndDisplayList':
            return

def tri(state, ids, tris):
    keys = [state['buf'][i] for i in ids]
    if state.get('texon') and state['tex'] in TEXFILE:
        key = state['tex']
    else:
        key = 'solid:' + state.get('light', 'none')   # untextured: lit diffuse colour
    tris.append((keys, key))


from collections import defaultdict
def main():
    anims = load_anims(); ids = hexid_map()
    tree = build('mario_geo')   # outer layout: root GEO_SCALE 16384 (0.25), then body
    S = np.eye(4); S[0, 0] = S[1, 1] = S[2, 2] = SCALE
    # Bind = the idle pose at its first frame (as pack_player binds to Widepose).
    # The authored geometry lies on its side; the animation stands it up.
    idle_raw = anims['anim_C5']
    assert len(tree) > 0
    bind = Ctx(anim=Anim(idle_raw), frame=idle_raw['start'])
    walk(tree, np.eye(4), -1, bind, True)
    N = len(bind.bones)
    assert N == 20, N
    draws = [d for d in bind.draws if 'wings' not in d[0]]
    points, point_of, corners, corner_of = [], {}, [], {}
    tex_names, tex_idx, batches = [], {}, defaultdict(list)
    missing = 0
    for di, (dl, W, bone) in enumerate(draws):
        state = {'buf': {}, 'tex': None, 'texon': False}
        tris = []
        flatten(dl, state, tris)
        WS = W @ S
        for keys, tex in tris:
            if tex not in tex_idx:
                tex_idx[tex] = len(tex_names); tex_names.append(tex)
            t = tex_idx[tex]
            solid = tex.startswith('solid:')
            tw, th = (8, 8) if solid else Image.open(TEXFILE[tex]).size
            cids = []
            for arr, i in keys:
                pk = (di, arr, i)
                if pk not in point_of:
                    v = VTX[arr][i]
                    rest = np.array([v[0], v[1], v[2], 1.0]) @ WS
                    point_of[pk] = len(points)
                    points.append((rest[:3], bone))
                pid = point_of[pk]
                _, _, _, s_, t_ = VTX[arr][i]
                if solid: s_ = t_ = 0
                ck = (pid, s_, t_)
                if ck not in corner_of:
                    corner_of[ck] = len(corners)
                    corners.append((pid, s_ / 32.0 / tw, t_ / 32.0 / th))
                cids.append(corner_of[ck])
            batches[t].extend(cids)
    print('draws', len(draws), 'points', len(points), 'corners', len(corners),
          'textures', len(tex_names), 'skipped tris (no texture)', missing)
    if len(tex_names) > MAX_TEX:
        raise SystemExit('too many textures: %d' % len(tex_names))
    def image_for(n):
        if n.startswith('solid:'):
            r, g, b = LIGHTS.get(n[6:], (255, 255, 255))
            return Image.new('RGBA', (8, 8), (r, g, b, 255))
        return Image.open(TEXFILE[n])
    tex_blobs = [bytes(encode_texture(image_for(n), max_size=128, full_color=False))
                 for n in tex_names]
    # bones: upper-body mask and right-hand socket
    names = bind.bones
    # Max's rule: the pelvis (root) and the legs are lower body; everything else is upper.
    # Lower = root, pelvis (butt) and the leg subtrees (thigh and below).
    leg = [False] * N
    for b in range(N):
        p = bind.parents[b]
        leg[b] = ('thigh' in names[b]) or (p >= 0 and leg[p] and 'thigh' not in names[b] and False) or \
                 (p >= 0 and leg[p])
    # hip joints (ancestors of a thigh, up to the root) are lower body too
    for b in range(N):
        if 'thigh' in names[b]:
            c = b
            while c != -1:
                leg[c] = True; c = bind.parents[c]
    lower = [leg[b] or bind.parents[b] == -1 or 'butt' in names[b] for b in range(N)]
    mask = [0 if lower[b] else 1 for b in range(N)]
    rh = [b for b in range(N) if 'right_hand' in names[b] or any('right_hand' in d[0] for d in draws if d[2] == b)]
    socket_bone = rh[0]
    # poses per clip
    clips = []
    for max_name, aid, rev in CLIP_MAP:
        raw = anims['anim_%02X' % aid]; anim = Anim(raw)
        start, loop_end = raw['start'], raw['loop_end']
        n_fr = max(1, loop_end - start)
        duration = n_fr / 30.0
        count = max(2, min(120, round(duration * 20)))
        looping = (raw['flags'] & 1) == 0
        frames = []
        for i in range(count):
            if looping:
                t = start + i * n_fr / count
            else:
                t = start + i * (n_fr - 1) / (count - 1)
            f = int(t)
            if rev:
                f = int(start + n_fr - 1 - (t - start))
            frames.append(f)
        blob = bytearray()
        for f in frames:
            c = Ctx(anim=anim, frame=f)
            walk(tree, np.eye(4), -1, c, False)
            assert len(c.bone_w) == N
            keys = [np.linalg.inv(bind.bone_w[b] @ S) @ (c.bone_w[b] @ S) for b in range(N)]
            keys.append(keys[socket_bone])
            for m in keys:
                blob += m[:, :3].T.astype('<f4').tobytes()
        clips.append(struct.pack('<If', count, duration) + bytes(blob))
    # write MAX4
    P, C, I = len(points), len(corners), sum(len(batches[t]) for t in range(len(tex_names)))
    assert P <= 4096 and C <= 8192 and I <= 24000
    out = bytearray()
    out += struct.pack('<4s7I', b'MAX4', P, C, I, len(tex_names), N + 1, len(clips), N)
    for _ in range(4):
        out += struct.pack('<II', P, C)
    out += bytes(mask + [1])            # N+1 rows: the extra row is the gun socket (upper body)
    out += bytes(len(tex_names))        # one part byte per texture (0 = no weapon sharing)
    for tb in tex_blobs: out += tb
    for rest, bone in points:
        out += struct.pack('<3f4B3f', *[float(x) for x in rest], bone, 0, 0, 1, 1.0, 0.0, 0.0)
    for pid, u, v in corners:
        out += struct.pack('<I2f', pid, float(u), float(v))
    for t in range(len(tex_names)):
        b = batches[t]
        assert len(b) % 3 == 0
        out += struct.pack('<I', len(b)) + np.asarray(b, dtype='<u2').tobytes()
    for c in clips: out += c
    open('/workspace/conv/mario.actor', 'wb').write(bytes(out))
    info = dict(points=P, corners=C, indices=I, textures=tex_names, bones=names,
                socket_bone=socket_bone, clips=[c[0] for _, _, _ in CLIP_MAP] and [m for m, _, _ in CLIP_MAP],
                bytes=len(out))
    json.dump(info, open('/workspace/conv/mario_actor_info.json', 'w'), indent=1)
    print('wrote mario.actor', len(out), 'bytes; textures', tex_names, 'socket', names[socket_bone])

if __name__ == '__main__':
    main()
