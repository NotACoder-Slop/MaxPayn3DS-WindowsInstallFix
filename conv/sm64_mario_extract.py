"""Extract SM64 Mario as rigid limb meshes from the decomp's C sources.
Output: JSON with per-geo-node rest offsets and triangles (vertex positions in model space)."""
import re, json, sys
ROOT = '/workspace/sm64/actors/mario/'
model = open(ROOT + 'model.inc.c').read()
geo = open(ROOT + 'geo.inc.c').read()

# 1. Vertex groups: name -> list of (x,y,z,u,v,rgba) entries
vtx_re = re.compile(r'static const Vtx (\w+)\[\] = \{(.*?)\n\};', re.S)
vgroups = {}
for m in vtx_re.finditer(model):
    name, body = m.group(1), m.group(2)
    ents = re.findall(r'\{\{\{\s*(-?\d+),\s*(-?\d+),\s*(-?\d+)\s*\},\s*\d+,\s*\{\s*(-?\d+),\s*(-?\d+)\s*\},\s*\{([^}]*)\}\}\}', body)
    vgroups[name] = [(int(a), int(b), int(c)) for a, b, c, _, _, _ in ents]

# 2. Display lists: name -> list of ops (verts loaded, triangles) ; gfx arrays
gfx_re = re.compile(r'const Gfx (\w+)\[\] = \{(.*?)\n\};', re.S)
dls = {}
for m in gfx_re.finditer(model):
    name, body = m.group(1), m.group(2)
    ops = []
    cache = {}
    for line in body.split('\n'):
        line = line.strip()
        v = re.match(r'gsSPVertex\((\w+),\s*(\d+),\s*(\d+)\)', line)
        if v:
            ops.append(('vtx', v.group(1), int(v.group(2)), int(v.group(3))))
            continue
        for t in re.finditer(r'gsSP2Triangles\(\s*(\d+),\s*(\d+),\s*(\d+),\s*0x[0-9a-fA-F]+,\s*(\d+),\s*(\d+),\s*(\d+),', line):
            ops.append(('tri', [int(x) for x in t.groups()]))
        t1 = re.match(r'gsSP1Triangle\(\s*(\d+),\s*(\d+),\s*(\d+),', line)
        if t1:
            ops.append(('tri', [int(x) for x in t1.groups()]))
        dl = re.match(r'gsSPDisplayList\((\w+)\)', line)
        if dl:
            ops.append(('dl', dl.group(1)))
    dls[name] = ops

def flatten(name, depth=0):
    """Return list of triangles as tuples of (x,y,z) model-space points, following sub-DLs."""
    out = []
    cache = [None] * 32
    for op in dls.get(name, []):
        if op[0] == 'vtx':
            _, vname, count, start = op
            src = vgroups[vname]
            for i in range(count):
                cache[(start + i) % 32] = src[i]
        elif op[0] == 'tri':
            i0, i1, i2 = op[1][:3]
            j0, j1, j2 = op[1][3:] if len(op[1]) == 6 else (None, None, None)
            for idx in ([(i0, i1, i2)] + ([(j0, j1, j2)] if j0 is not None else [])):
                out.append(tuple(cache[k] for k in idx))
        elif op[0] == 'dl' and depth < 8:
            out += flatten(op[1], depth + 1)
    return out

# 3. Geo tree: walk GEO_ANIMATED_PART / GEO_OPEN_NODE / DISPLAY_LIST per part
parts = []
stack = []
cur = None
for line in geo.split('\n'):
    line = line.strip()
    m = re.match(r'GEO_ANIMATED_PART\(\w+,\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),\s*(\w+)\)', line)
    if m:
        cur = {'offset': [int(m.group(1)), int(m.group(2)), int(m.group(3))], 'dls': [], 'depth': len(stack), 'name': m.group(4)}
        parts.append(cur)
        continue
    if line.startswith('GEO_OPEN_NODE'):
        stack.append(cur)
    elif line.startswith('GEO_CLOSE_NODE'):
        if stack: stack.pop()
    m = re.match(r'GEO_DISPLAY_LIST\(\w+,\s*(\w+)\)', line)
    if m and cur is not None:
        cur['dls'].append(m.group(1))

json.dump({'parts': parts}, open('/workspace/conv/geo_parts.json', 'w'), indent=1)
print('vertex groups', len(vgroups), 'display lists', len(dls), 'animated parts', len(parts))
