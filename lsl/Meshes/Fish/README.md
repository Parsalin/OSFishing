# Fish

Five rigged fish (animesh), for holding up a catch and for trophy plaques. `SHEET.jpg` shows them.
Built by script; the built files stay on Matthew's PC, not in git.

| Fish | Length | Triangles (near to far) | Skin |
|---|---|---|---|
| largemouth_bass | 0.56 m | 5494 / 1568 / 534 / 258 | US Fish & Wildlife painting, public domain |
| american_eel | 0.90 m | 5862 / 1428 / 526 / 238 | US Fish & Wildlife photo, public domain |
| summer_flounder | 0.52 m | 4094 / 1456 / 538 / 254 | generated |
| scalloped_hammerhead | 1.50 m | 5316 / 1286 / 540 / 272 | generated |
| blue_marlin | 1.89 m | 5814 / 1680 / 690 / 310 | generated |

In each folder: `<fish>.dae` (rigged), `<fish>_mount.dae` (no bones, set in a curve with its mouth
open, for a plaque), `_LOD2/1/0` of both, `_skin.png`, `_bumps.png` (normal map), `_swim` / `_flop` /
`_held.anim`, and `preview/` clips made from those same files.

## Uploading the animesh

1. Build > Upload > Mesh Model, `<fish>.dae`. Level of detail: Load from file, `_LOD2` = Medium,
   `_LOD1` = Low, `_LOD0` = Lowest. Physics: lowest.
2. Upload options: tick **Include textures**, **Include skin weight** and **Include joint positions**.
   Without joint positions the fish is pulled out of shape.
3. Rez it. Edit > Features > **Animated Mesh**. Texture tab: face 1 (fins) alpha mode **masking**,
   cutoff about 115; add `_bumps.png` as the normal map on both faces, and some shine.
4. Upload the three `.anim` files, drop them and `FishMoves.lsl` in the fish.

The `_mount` needs only Include textures. It can be resized like any prim, so a plaque can scale it by weight.

## Good to know

- **An animesh is always drawn at the size it was built**, whatever size the prim is. Another held size
  is another build: change `length` in the fish's file.
- The object's own position is where the hand goes: lower jaw (bass), behind the head (eel), mouth
  (flounder), throat (shark), bill (marlin). Attached to a hand, that point sits in the palm.
- The fish faces +X, up is +Z. `_flop` is for a fish lying on its **right** side (+Y up).
  The flounder is modelled upright like the rest; its eyes are on the left side, so right side down.
- Bones: `mPelvis` head, `mTail1`-`mTail6` body and tail, `mGroin` lower jaw, `mHipLeft/Right`
  pectoral fins. All hang directly off mPelvis, so no bone is left without weights.
  The shark's mouth is painted; its jaw bone moves the throat.

## Building

    python -m venv v ; v/Scripts/pip install numpy scipy pillow
    python fetch_ref.py
    python build.py bass eel flounder hammerhead marlin
    python check.py largemouth_bass american_eel ...

`fishkit.py` = tools, one file per fish, `moves.py` = animations, `view.py` = renders (Blender 4.0).
`check.py` reads the finished files on its own, bends the mesh with them and looks for holes in the rig,
jumps in the loops and faces inside out. A new fish: copy the nearest one, measure its outline from a
side-on picture, add it to `STYLE` in `moves.py` and `JAW` in `build.py`.
