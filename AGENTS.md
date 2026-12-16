# AGENTS.md — Mario-for-Max port (MaxPayn3DS)

Goal: replace Max with SM64 Mario in the MaxPayn3DS fan port (native C, 3DS, user's own Xbox data).
Mario keeps bullet time and his moves; guns sit in his hands; he uses Max's world collision.

## Rules
- Target repo: https://github.com/NotACoder-Slop/MaxPayn3DS-WindowsInstallFix (branch `newly-added-features`). Work on a NEW branch; do not push over it.
- Do not ship game data (no baserom.z64, no .ras archives, no extracted Max assets). User supplies their own.
- Max is right-handed: gun socket = `Hand-R`.
- Follow the repo's AGENTS.md (Polish/Russian fix rules): keep the verified Alpha Order, keep campaign fog, hardware 3DS test is decisive.

## Layout of this bundle
- `conv/` — converter and parsers (see HANDOFF.md)
- `skel/data/` — Max skeleton/skin from max_skeleton.zip (Payne_Max_L0.skd, Widepose.kf2)
- `conv/mario.actor` — current Mario build (NOT loadable by the engine yet; see HANDOFF.md)

## Key facts
- Engine: `source/native/actor.c` `read_actor()` requires tag `MAX4`, bone count == Max rig (28), socket < bones.
- `aim.bind` / `bones.rest` / `bones.tree` / `hit_bones.bind` / `moves.anim` / `rifle.anim` must all use the same bone count.
- Palettes are local transforms; skin matrix = local chain × inverse rest (`bone_local_to_skin`).
- Mario mesh: 944 points, 12 textures, 20 SM64 bones + 1 gun socket row.
