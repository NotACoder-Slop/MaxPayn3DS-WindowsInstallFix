"""Pose the packed mario.actor with each clip's first frame (skinning as in actor.c: rest @ palette) and report size."""
import struct, json, numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
data = open('/workspace/conv/mario.actor', 'rb').read()
tag, P, C, I, T, B, CL, SOCK = struct.unpack_from('<4s7I', data, 0)
info = json.load(open('/workspace/conv/mario_actor_info.json'))
o = 64 + B + T
# texture blob sizes come from the encoder; skip by re-encoding the same way
exec(open('/workspace/conv/build_mario_actor.py').read().split('def main():')[0])
from native_texture import texture as enc
for n in info['textures']:
    im = Image.new('RGBA', (8, 8), (255, 255, 255, 255)) if n.startswith('solid:') else Image.open(TEXFILE[n])
    o += len(bytes(enc(im, max_size=128, full_color=False)))
pts = [struct.unpack_from('<3f4B3f', data, o + 28 * i) for i in range(P)]; o += 28 * P + 12 * C
for t in range(T):
    k = struct.unpack_from('<I', data, o)[0]; o += 4 + 2 * k
clips = []
for i in range(CL):
    fr, dur = struct.unpack_from('<If', data, o); o += 8
    clips.append((fr, o)); o += fr * B * 48
R = np.array([p[:3] for p in pts]); bone = np.array([p[3] for p in pts])
def pose(ci, f):
    fr, off = clips[ci]
    K = np.frombuffer(data, '<f4', fr * B * 12, off).reshape(fr, B, 3, 4)[f]
    out = np.zeros((P, 3))
    for i in range(P):
        M = np.eye(4); M[:, :3] = K[bone[i]].T
        out[i] = (np.append(R[i], 1.0) @ M)[:3]
    return out

for ci, (fr, _) in enumerate(clips):
    X = pose(ci, 0)
    print(ci, 'frames', fr, 'min', X.min(0).round(2), 'max', X.max(0).round(2), 'height y', round(float(np.ptp(X[:, 1])), 2))
X = pose(0, 0)
fig, ax = plt.subplots(1, 2, figsize=(9, 6))
ax[0].scatter(X[:, 0], X[:, 1], s=2, c=X[:, 2]); ax[0].set_aspect('equal'); ax[0].set_title('idle f0 front (x,y)')
ax[1].scatter(X[:, 2], X[:, 1], s=2); ax[1].set_aspect('equal'); ax[1].set_title('idle f0 side (z,y)')
plt.savefig('/workspace/conv/mario_idle_preview.png', dpi=90)
