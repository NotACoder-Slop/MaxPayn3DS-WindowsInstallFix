"""Build Mario's limb skeleton (normal, non-metal, non-vanish, high-poly) from geo.inc.c.
Each GEO_ANIMATED_PART is one rigid bone. Parent = the animated part whose node is open.
Switch cases use case 0 (the default). Output: /workspace/conv/mario_skeleton.json"""
import re, json
src = open('/workspace/sm64/actors/mario/geo.inc.c').read()
def layout(name):
    m = re.search(r'const GeoLayout %s\[\] = \{(.*?)\n\};' % name, src, re.S)
    return m.group(1).split('\n')
TOKEN = re.compile(r'^(GEO_\w+)\((.*)\)\s*,?\s*(//.*)?$')
bones = []          # {name, parent, offset, dl}
def walk(name, parent_stack, out_bones, depth_limit=20):
    cur_parent = parent_stack[-1] if parent_stack else -1
    stack = list(parent_stack)
    last_part = None
    for raw in layout(name):
        line = raw.strip()
        if not line or line.startswith('//'): continue
        m = TOKEN.match(line)
        if not m: continue
        op, args = m.group(1), m.group(2)
        if op == 'GEO_ANIMATED_PART':
            a = [x.strip() for x in args.split(',')]
            bone = {'name': a[3], 'parent': stack[-1] if stack else -1,
                    'offset': [int(a[0]), int(a[1]), int(a[2])], 'dl': []}
            out_bones.append(bone)
            last_part = len(out_bones) - 1
        elif op == 'GEO_OPEN_NODE':
            if last_part is not None: stack.append(last_part)
        elif op == 'GEO_CLOSE_NODE':
            if len(stack) > 0: stack.pop()
        elif op == 'GEO_DISPLAY_LIST' and last_part is not None:
            out_bones[last_part]['dl'].append(args.split(',')[1].strip())
        elif op == 'GEO_BRANCH' or op == 'GEO_SWITCH_CASE':
            pass
    return out_bones
# Mario's body: the body layout contains GEO_BRANCH to the hand and face layouts
bones = []
def expand(name, stack, bones_out, seen=()):
    lines = layout(name)
    for raw in lines:
        line = raw.strip()
        if line.startswith('GEO_BRANCH'):
            # GEO_BRANCH(0, sub_layout) or GEO_BRANCH_AND_LINK
            sub = re.search(r'GEO_BRANCH\w*\(\s*[^,]*,\s*(\w+)\s*\)', line)
            if sub and sub.group(1).startswith('mario_geo'):
                expand(sub.group(1), stack, bones_out, seen + (name,))
    return bones_out
# Simpler and exact: walk one layout at a time, with the parent stack carried across branches
def walk_layout(name, stack, out):
    lines = layout(name)
    last = None
    for raw in lines:
        line = raw.strip().rstrip(',')
        if not line or line.startswith('//'): continue
        m = re.match(r'(GEO_\w+)\((.*)\)\s*(//.*)?$', line)
        if not m: continue
        op, args = m.group(1), m.group(2)
        if op == 'GEO_ANIMATED_PART':
            a = [x.strip() for x in args.split(',')]
            # GEO_ANIMATED_PART(layer, x, y, z, displayList)
            out.append({'name': a[4] if len(a) > 4 else '', 'parent': stack[-1] if stack else -1,
                        'offset': [int(a[1]), int(a[2]), int(a[3])], 'dl': [a[4]] if len(a) > 4 and a[4] != 'NULL' else []})
            last = len(out) - 1
        elif op == 'GEO_OPEN_NODE':
            if last is not None: stack.append(last)
        elif op == 'GEO_CLOSE_NODE':
            if stack: stack.pop()
        elif op == 'GEO_DISPLAY_LIST' and last is not None:
            d = args.split(',')[1].strip()
            if d != 'NULL': out[last]['dl'].append(d)
        elif op == 'GEO_BRANCH':
            sub = re.search(r',\s*(\w+)\s*$', args)
            if sub: walk_layout(sub.group(1), stack, out)
    return out
out = walk_layout('mario_geo', [], [])
json.dump({'bones': out}, open('/workspace/conv/mario_skeleton.json', 'w'), indent=1)
print('bones:', len(out))
for i, b in enumerate(out[:60]): print(i, b['parent'], b['name'], b['offset'], len(b['dl']))
