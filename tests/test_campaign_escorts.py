"""Exercise authored escorts against actual map collision, without rendering.

Requires locally converted campaign assets. These tests complement the script
transition sweep: they must wait for the escort, never sweep unrelated triggers.
Combat, poses and native locomotion still require emulator/console checks.
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def verify(assets):
    project = Path(__file__).resolve().parents[1]
    native = project / 'source/native'
    host = project / 'tests/world_host'
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        runner = folder / 'escorts'
        flags = ['-std=c11', '-O2', '-ffunction-sections', '-fdata-sections', '-fshort-enums']
        world = folder / 'world.o'
        support = folder / 'support.o'
        cc = os.environ.get('CC', 'cc')
        includes = ['-I'+str(host), '-I'+str(native)]
        subprocess.run([cc, *flags, *includes, '-c', host/'world.c', '-o', world], check=True)
        subprocess.run([cc, *flags, *includes, '-D__3DS__', '-c', host/'support.c', '-o', support], check=True)
        link = '-Wl,-dead_strip' if sys.platform == 'darwin' else '-Wl,--gc-sections'
        subprocess.run([cc, *flags, '-I'+str(native), project/'tests/native_campaign_escort.c', world, support,
                        *(native/(n+'.c') for n in ('director', 'campaign_nav', 'campaign_bounds', 'pose_bank',
                                                   'camera_path', 'save', 'scene', 'touch', 'portal')),
                        link, '-lm', '-o', runner], check=True)
        cases = [('p1_l1-2', '::r01::helper'), ('p1_l3b-1', '::helper::helper'),
                 ('p3_l3-3', '::storage::scientist')]
        for fps in (20, 60):
            for stage, actor in cases:
                result = subprocess.run([runner, assets.resolve(), stage, actor, str(fps)], cwd=folder,
                                        capture_output=True, text=True, timeout=90)
                if result.returncode:
                    raise RuntimeError(f'{stage} at {fps} Hz failed:\n{result.stdout}\n{result.stderr[-6000:]}')
                print(f'{stage}: {actor}, physical route at {fps} Hz passed', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('assets', type=Path)
    verify(parser.parse_args().assets)
