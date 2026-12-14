"""Convert the stationary KF2 page geometry and visibility keys to LCD regions."""
from io import BytesIO
from pathlib import Path
import struct
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image


def comic_crop(image):
    ink = np.asarray(image).max(axis=2) > 9
    rows = np.flatnonzero(ink.sum(axis=1) >= 2)
    cols = np.flatnonzero(ink.sum(axis=0) >= 2)
    if not len(rows) or not len(cols):
        return (0, 0, *image.size)
    return (max(0, int(cols[0])-2), max(0, int(rows[0])-2),
            min(image.width, int(cols[-1])+3), min(image.height, int(rows[-1])+3))


def _regions(doc):
    tracks = {a.animation.object_name.lower(): a for a in doc.keyframe_animations}

    def vertices(mesh):
        track = tracks[mesh.node.name.lower()]
        if len(track.keyframes) != 1:
            raise ValueError('Moving comic geometry')
        matrix = np.asarray(track.keyframes[0].transform)
        return (np.asarray(mesh.geometry.vertices) @ matrix[:3] + matrix[3])[:, :2]

    background, = (m for m in doc.meshes if m.node.name.lower() == 'background')
    positions = vertices(background)
    uv = np.asarray(background.uv_mapping[0].coordinates)[:, :2] + [0, 1]
    regions = []
    for mesh in doc.meshes:
        if mesh is background:
            continue
        name = mesh.node.name.lower()
        # The black material's own UVs can tile many times. Match its slightly
        # oversized corners to the artwork mesh in the common page plane.
        delta = vertices(mesh)[:, None, :] - positions[None, :, :]
        distance = np.linalg.norm(delta, axis=2)
        corners = uv[distance.argmin(axis=1)]
        if (not name.startswith('black_') or distance.min(axis=1).max() > .005
                or len(np.unique(corners.round(4), axis=0)) != 4
                or any(len(np.unique(axis.round(4))) != 2 for axis in corners.T)):
            raise ValueError('Unsupported comic mask '+name)
        regions.append((np.r_[corners.min(axis=0), corners.max(axis=0)], tracks[name]))
    return tracks['background'], regions


def _split(regions, ink, bounds):
    if len(regions) == 1:
        yield bounds, regions[0][1]
        return
    # Divide in the black gutters. The localized DDS can run several pixels
    # beyond the UVs. Partition the entire crop so hidden captions never leak.
    for axis in (0, 1):
        ordered = sorted(regions, key=lambda pair: pair[0][axis])
        for i in range(1, len(ordered)):
            lo = max(box[axis+2] for box, _ in ordered[:i])
            hi = ordered[i][0][axis]
            if lo >= hi:
                continue
            x, y, r, b = bounds
            line = ink[y:b, x:r].mean(axis=axis)
            center = (lo+hi)*.5 - bounds[axis]
            offsets = np.arange(1, len(line))
            window = offsets[abs(offsets-center) <= .04*ink.shape[1-axis]]
            if not len(window):
                raise ValueError('Comic gutter outside page')
            score = line[window-1] + line[window] + abs(window-center)*.1
            boundary = bounds[axis] + int(window[score.argmin()])
            first, second = list(bounds), list(bounds)
            first[axis+2] = second[axis] = boundary
            yield from _split(ordered[:i], ink, first)
            yield from _split(ordered[i:], ink, second)
            return
    raise ValueError('Overlapping comic regions')


def _visibility(track, mask):
    keys = []
    for key in track.visibility_frames:
        time = round(1000*key.frame_id/track.animation.fps)
        opacity = round(255*key.visibility)
        if not 0 <= opacity <= 255 or not 0 <= time <= 65535 or (keys and time <= keys[-1][0]):
            raise ValueError('Invalid comic key')
        keys.append((time, 255-opacity if mask else opacity))
    if not 1 <= len(keys) <= 8 or keys[0][0] or keys[-1][1] != 255:
        raise ValueError('Incomplete comic fade')
    return struct.pack('<H', len(keys)) + b''.join(struct.pack('<HH', *k) for k in keys)


def encode(doc, image):
    background, regions = _regions(doc)
    if not 1 <= len(regions) <= 5:
        raise ValueError('Unexpected comic panel count')
    crop = comic_crop(image)
    ink = np.asarray(image.crop(crop)).max(axis=2)
    boxes = [(box*(image.size*2) - crop[:2]*2, track) for box, track in regions]
    data = struct.pack('<4sH', b'GNP1', len(boxes)) + _visibility(background, False)
    for bounds, track in _split(boxes, ink, (0, 0, ink.shape[1], ink.shape[0])):
        lcd = [round(v*size/source) for v, size, source in
               zip(bounds, (400, 240)*2, ink.shape[::-1]*2, strict=True)]
        data += struct.pack('<4H', *lcd) + _visibility(track, True)
    return data


def pack(geometry, artwork, destination):
    from max_payne_sdk.max_kf2 import MaxKF2Reader
    with TemporaryDirectory() as temp:
        path = Path(temp)/'page.kf2'
        path.write_bytes(geometry)
        doc = MaxKF2Reader().parse(path)
    data = encode(doc, Image.open(BytesIO(artwork)).convert('RGB'))
    tmp = destination.with_suffix('.partial')
    tmp.write_bytes(data)
    tmp.replace(destination)
