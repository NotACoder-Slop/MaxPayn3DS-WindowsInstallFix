# HANDOFF — where the work stands (16 Dec 2026)

## Done
1. Max skin parsed: `skel/data/database/skins/max_payne/Payne_Max_L0.skd` (SKD v0, 874 verts, 28 bones, 648 single-bone + 226 two-bone). Parser: `conv/mp_skd.py`.
2. Max rest skeleton: `conv/max_rest_skeleton.json` (28 bones, parent links, frame-0 4x3 from Widepose.kf2). Parser: `conv/mp_kf2.py`. Orthonormal check passed; limb lengths plausible (upper arm ≈0.30, forearm ≈0.31).
3. Mario mesh converter: `conv/build_mario_actor.py` → `conv/mario.actor` (944 pts, 12 textures, 20 bones + socket). Bind = idle `anim_C5` frame 0. Scale 0.012 on top of root 0.25.
4. Bone map (17/21 mapped): `conv/mario_to_max_bones.json`. Unmapped: Mario 8, 12, 16, 20 (clavicles/hips/socket).

## Not done / blocking
- **mario.actor is on Mario's own 20-bone rig.** The engine rejects it: it needs 28 bones (Max rig) and the socket on `Hand-R`. Next step: re-skin Mario onto Max's 28 bones (Mario bones 0–19 → Max names via the map; unmapped Max bones get the nearest parent's transform), then rewrite the MAX4 header bone count to 28 + socket.
- **Companion files not built:** `bones.rest` (RST1), `bones.tree` (MPT1), `hit_bones.bind` (AHB2), `bones.bind` (metadata + pivots), `torso.bind`, `aim.bind`, `moves.anim` (MOV2), `rifle.anim` (RFA1), `poses.norm` (MPN2), `transitions` file. Structs are in `source/native/actor.c` (`actor_campaign_moves`, `read_local_skeleton`, `actor_rifle`). Max's clips and `moves.anim` come from the game's `.ras` archives, which are NOT in Files — ask the user for them or extract from their own copy.
- **Animations:** `conv/mario_anim_data.c` holds the SM64 anim tables. Per-clip palettes are written by `build_mario_actor.py` `main()` (already done for the 13 base clips in the old format); they must be rewritten as local transforms for the Max rig.
- `verify_actor.py` and `pose_check.py` are from the old 21-row check; update them to the 28+socket rig before trusting them.
- No device test yet. Needs a real 3DS run.

## Reproduce
    cd conv && python3 mp_skd.py   # (needs skel path)
    python3 build_mario_actor.py    # writes mario.actor (needs /workspace/sm64 decomp + baserom)
Paths are hard-coded to /workspace/...; update them after unzipping.

## Next steps, in order
1. Re-skin Mario onto Max's 28-bone rig; regenerate mario.actor.
2. Write bones.rest / bones.tree / hit_bones.bind / bones.bind / torso.bind from `max_rest_skeleton.json`.
3. Get the `.ras` archives from the user; run `scripts/pack_player.py` (repo) for aim.bind and the Max clips.
4. Convert Mario anims to Max-rig palettes; write MAX4 + companions; run verify.
5. Render a pose preview; then device test on a real 3DS.
