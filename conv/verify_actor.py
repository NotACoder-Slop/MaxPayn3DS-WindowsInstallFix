"""Re-read mario.actor with the checks of read_actor() in source/native/actor.c; render a bind-pose preview."""
import struct, json, sys
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
exec(open('/workspace/conv/build_mario_actor.py').read().split('def main():')[0])
data = open('/workspace/conv/mario.actor', 'rb').read()
tag, P, C, I, T, B, CL, SOCK = struct.unpack_from('<4s7I', data, 0)
assert tag == b'MAX4' and 0 < P <= 4096 and 0 < C <= 8192 and 0 < I <= 24000
assert 0 < B <= 40 and SOCK < B and CL == 13 and 0 < T <= 12
o = 32
ends = [struct.unpack_from('<II', data, o + 8 * i) for i in range(4)]; o += 32
assert ends[-1] == (P, C) and all(ends[i][0] <= ends[i+1][0] for i in range(3))
mask = data[o:o + B]; o += B
parts = data[o:o + T]; o += T
assert len(mask) == B and all(x in (0, 1) for x in mask) and all(p in (0, 1) for p in parts), 'mask/parts layout'
print('mask rows', B, 'parts', list(parts))
info = json.load(open('/workspace/conv/mario_actor_info.json'))
from native_texture import texture as enc
blobs = []
for n in info['textures']:
    if n.startswith('solid:'):
        r, g, b = LIGHTS.get(n[6:], (255, 255, 255)); im = Image.new('RGBA', (8, 8), (r, g, b, 255))
    else: im = Image.open(TEXFILE[n])
    blobs.append(bytes(enc(im, max_size=128, full_color=False)))
for bl in blobs:
    assert data[o:o + len(bl)] == bl, 'texture blob mismatch'; o += len(bl)
pts = [struct.unpack_from('<3f4B3f', data, o + 28 * i) for i in range(P)]; o += 28 * P
cor = [struct.unpack_from('<I2f', data, o + 12 * i) for i in range(C)]; o += 12 * C
counts = []; batches = []
for t in range(T):
    k = struct.unpack_from('<I', data, o)[0]; o += 4
    assert k % 3 == 0; counts.append(k)
    batches.append(np.frombuffer(data, '<u2', k, o)); o += 2 * k
assert sum(counts) == I and all(b.max() < C for b in batches if len(b))
for p in pts: assert p[3] < B - 1 and p[4:6] == (0, 0) and p[6] == 1 and abs(p[7] - 1.0) < 1e-6
palette_sz = 0
clips = []
for i in range(CL):
    fr, dur = struct.unpack_from('<If', data, o); o += 8
    assert 2 <= fr <= 120 and 0 < dur < 10
    n = fr * B * 48; clips.append((fr, round(dur, 3))); o += n
assert o == len(data), (o, len(data))
print('verified: all checks pass')
print('points', P, 'corners', C, 'triangles', I // 3, 'textures', T, 'bones', B, 'socket row', SOCK)
print('clips (frames, seconds):', clips)
print('upper-body mask:', list(mask))
X = np.array([p[:3] for p in pts])
print('bbox min', X.min(0).round(2), 'max', X.max(0).round(2), 'height', round(float(X[:, 1].max() - X[:, 1].min()), 2))
fig, ax = plt.subplots(1, 2, figsize=(9, 6))
ax[0].scatter(X[:, 0], X[:, 1], s=2, c=X[:, 2]); ax[0].set_aspect('equal'); ax[0].set_title('front (x, y)')
ax[1].scatter(X[:, 2], X[:, 1], s=2); ax[1].set_aspect('equal'); ax[1].set_title('side (z, y)')
plt.savefig('/workspace/conv/mario_bind_preview.png', dpi=90)
print('preview saved')
