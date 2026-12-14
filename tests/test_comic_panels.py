"""Synthetic KF2 pages with translated masks and out-of-order visibility keys."""
from pathlib import Path
import struct
import sys
from types import SimpleNamespace as Record
import unittest

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import comic_panels


def mesh(name, x0, x1):
    vertices = [(x, y, 0) for x in (x0, x1) for y in (0, 1)]
    return Record(node=Record(name=name), geometry=Record(vertices=vertices))


def track(name, start, offset=0):
    transform = [(1, 0, 0), (0, 1, 0), (0, 0, 1), (offset, 0, 0)]
    frames = [(0, 1)] if not start else [(0, 1), (start, 1), (start+10, 0)]
    return Record(animation=Record(object_name=name, fps=10),
                  keyframes=[Record(transform=transform)],
                  visibility_frames=[Record(frame_id=t, visibility=v) for t, v in frames])


class Panels(unittest.TestCase):
    def setUp(self):
        left, right = mesh('Black_02', 0, .48), mesh('Black_01', 0, .48)
        bg = mesh('Background', 0, .48)
        bg.geometry.vertices += mesh('', .52, 1).geometry.vertices
        bg.uv_mapping = [Record(coordinates=[(x, y-1, 0) for x, y, z in bg.geometry.vertices])]
        self.doc = Record(meshes=[right, bg, left], keyframe_animations=[
            track('Background', 0), track('Black_02', 28), track('Black_01', 10, .52)])
        self.image = Image.new('RGB', (100, 50), 'white')
        self.image.paste('black', (47, 0, 49, 50))

    def test_artwork_gutter_and_mask_order(self):
        data = comic_panels.encode(self.doc, self.image)
        self.assertEqual(struct.unpack_from('<4s4H', data), (b'GNP1', 2, 1, 0, 255))
        self.assertEqual(struct.unpack_from('<11H', data, 12),
                         (0, 0, 192, 240, 3, 0, 0, 2800, 0, 3800, 255))
        self.assertEqual(struct.unpack_from('<11H', data, 34),
                         (192, 0, 400, 240, 3, 0, 0, 1000, 0, 2000, 255))

    def test_invalid_key_or_geometry(self):
        self.doc.keyframe_animations[1].visibility_frames[1].frame_id = 60
        with self.assertRaises(ValueError):
            comic_panels.encode(self.doc, self.image)
        self.doc.keyframe_animations[1] = track('Black_02', 10, .52)
        with self.assertRaises(ValueError):
            comic_panels.encode(self.doc, self.image)


if __name__ == '__main__':
    unittest.main()
