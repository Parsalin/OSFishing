# Fish

All 35 species, rigged (animesh), for holding up a catch and for trophy plaques. `SHEET.jpg` shows them.
Built by script; the built files stay on Matthew's PC, not in git.

| Folder | Length | Skin |
|---|---|---|
| sunfish | 0.24 m | its own painting |
| bluegill | 0.23 m | redear sunfish painting, recoloured |
| bullhead_catfish | 0.32 m | its own |
| koi | 0.51 m | carp painting, recoloured |
| golden_koi | 0.63 m | carp painting, recoloured |
| carp | 0.67 m | its own |
| creek_chub | 0.24 m | its own |
| rainbow_trout | 0.48 m | salmon painting, recoloured |
| brown_trout | 0.50 m | salmon painting, recoloured |
| lake_trout | 0.72 m | salmon painting, recoloured |
| salmon | 0.84 m | its own |
| smallmouth_bass | 0.44 m | its own |
| largemouth_bass | 0.56 m | its own |
| lake_lm_bass | 0.68 m | the largemouth, heavier and darker |
| walleye | 0.56 m | its own, less red |
| perch | 0.29 m | its own |
| crappie | 0.33 m | its own |
| river_sturgeon | 1.36 m | its own |
| channel_catfish | 0.61 m | its own |
| ghost_catfish | 0.55 m | channel catfish, recoloured |
| northern_pike | 0.86 m | its own |
| muskie | 1.03 m | its own |
| albino_muskie | 0.99 m | muskie, recoloured |
| american_eel | 0.90 m | its own photo |
| snapping_turtle | 0.78 m | generated |
| sea_bass | 0.44 m | its own |
| red_snapper | 0.58 m | sea bass painting, recoloured, other tail |
| yellowfin_tuna | 1.16 m | its own photo (NOAA, public domain) |
| barracuda | 0.99 m | its own |
| swordfish | 1.76 m | its own |
| mackerel | 0.42 m | generated |
| summer_flounder | 0.52 m | generated |
| scalloped_hammerhead | 1.50 m | generated |
| blue_marlin | 1.89 m | generated |
| spectral_jellyfish | 0.67 m | generated |

Paintings are by Duane Raver or Timothy Knepp for the US Fish & Wildlife Service, public domain, from
Wikimedia Commons (`fetch_ref.py` has the file names). Triangles: 4,000-5,900 close up (turtle 9,400),
about 1,400 / 530 / 260 further away.

In each folder: `<fish>.dae` (rigged), `<fish>_mount.dae` (no bones, set in a curve with its mouth
open, for a plaque), `_LOD2/1/0` of both, `_skin.png`, `_bumps.png` (normal map), `_swim` / `_flop` /
`_held.anim`, and `preview/` clips made from those same files.

## Uploading the animesh

1. Build > Upload > Mesh Model, `<fish>.dae`. Level of detail: Load from file, `_LOD2` = Medium,
   `_LOD1` = Low, `_LOD0` = Lowest. Physics: lowest.
2. Upload options: tick **Include textures**, **Include skin weight** and **Include joint positions**.
   Without joint positions the fish is pulled out of shape.
3. Rez it. Edit > Features > **Animated Mesh**. Texture tab: face 0 (body) alpha mode **none**,
   face 1 (fins) **masking**, cutoff about 115 (the **jellyfish**: both faces **blending**, and a little glow). Add `_bumps.png`
   as the normal map on both faces, and some shine.
4. Upload the three `.anim` files, drop them and `FishMoves.lsl` in the fish.

The `_mount` needs only Include textures. It can be resized like any prim, so a plaque can scale it by weight.

## In a tank

Put `TankInfo.lsl` in the glass, or in any prim the size of a pond, and `GameFish.lsl` in the fish instead of
`FishMoves.lsl`, with its three animations, then move the fish inside. The fish asks which tank it is in,
gets the inside size, and swims slow circles with a dart across every 15-35 seconds (`DART_MIN`, `DART_MORE`).
Anybody's fish may share a tank. Taken out again, it drops and flops; the region's own sea also counts as water.

Koi also school: one leads for 45-105 seconds, others follow the way it went, each in its own place behind, drop out by
themselves and then stay alone for 20-55 seconds (settings at the top of the script). Other kinds: add to `SCHOOLS`.

**Feeding:** `KoiFood.lsl` goes in the water surface, with a tiny see-through prim named `Food` linked to it. Click the water:
pellets fall there, and the fish of `SCHOOLS` rush in, snatch and whip away for 6-10 seconds (`EAT_MIN`, `EAT_MORE`), then scatter.

## In-world so far (2027-01-02)

WonderVerse, sim Coastal Seashells, uploaded by Matthew, on his own avatar.

- All 35 normal-size fish and their 105 animations are uploaded, under their file names. Not yet: the `sizes/`, the `_mount`
  plaques, the `_bumps.png`.
- One of each is set out on the floor, animesh on: 5 rows of 7 from <726, 170.5, 500.5>, 0.5 m apart, rows 2 m apart.
  These stay plain, as the models to copy; fins (masking), body (no alpha), shine and bumps are still to do on all.
- **Koi pond**: Matthew packed it as "OsFishing - Koi Pond" (inventory, # Os Fishing): a 13 x 13 x 1.3 m stone wall, his water prim,
  gravel bed, rocks and 10 koi. Those koi still hold the older `FishSwimInTank` script, which talks to the same tank and food.
- **Finished fish** are in the inventory as `fish_<species id>` (`fish_ids.py`): mesh, three animations, `GameFish`.
  `inworld_prepare.py` makes them from the plain ones on the floor, `inworld_rezzer.py` fills the HUD's FishRezzer prim,
  `inworld_board.py` builds and fills the trophy board. After a change in `GameFish.lsl` all 35 must be made again, and the
  rezzer prim and the board filled again.
- Tested 2027-01-02: bluegill, turtle, jellyfish and flounder swim nose first and flop; carried out of the tank they drop, put
  back they swim. Under a bobber, pull, thrash, held up (bluegill, marlin), one at a time, and onto the trophy board all work
  with a test script in place of the HUD. The hand position is for an avatar playing `fishing_landed`, scaled by its height.
- Moving a swimming fish with `prim_transform` alone makes it jump back: select it first, then move, then deselect, as a person does.
- The viewer's `prim_transform` with a turn in degrees next to position and size does nothing and still answers "transformed":
  send position and size first, then `rotation_quat`, and check.
- Nose up or down goes through `facing()` in the script, never through one `llEuler2Rot(<0, pitch, yaw>)`: that tilts towards
  the east whatever the heading, so the koi climbed nose down when swimming west. Measured right since 2027-01-02.
- `_flop` is made for a fish on its right side: `GameFish.lsl` lays it down first.
- `inworld_load.py` fills the viewer's import list, `inworld_track.py` follows a fish. Uploading needs Matthew's Allow on screen.
- A script that compiles with a wrong function name gives no error on this grid: it just never runs (`llNormRot` is not a
  real function). Read every warning of the viewer's `lsl_syntax_check`.

## Good to know

- **Files built before 2027-01-02, 07:00 are inside out** (every body but the jellyfish's, and the turtle's head and
  tail): upload those `.dae` again. Their skins, bumps and animations are still good. `check.py` now looks for
  this, and `view.py` leaves out the backs of faces as a viewer does.
- **An animesh is always drawn at the size it was built**, whatever size the prim is, so each fish has a set
  of sizes in `<fish>/sizes/`: `<fish>_050.dae` is half as long as normal, `_175` is 1.75 times (100% is the
  normal file). Each size has its own three `.anim`: a bigger fish moves slower. Skin and bumps are the same for
  all. Plaque versions just resize. `SIZES.jpg` shows five of the sets.
- **Which sizes:** 25% steps, from the smallest to the biggest that fish can be in the game. 100% is the game's
  usual weight, and size = cube root of (weight / usual weight). `python sizes.py` prints the table and holds the
  weights. Run `build.py <fish>... --sizes auto` after changing weights, or `--sizes 50-300/25` for any range.
- The object's own position is where the hand goes: lower jaw (bass), behind the head (eel), mouth
  (flounder), throat (shark), bill (marlin). Attached to a hand, that point sits in the palm.
- The fish faces +X, up is +Z. `_flop` is for a fish lying on its **right** side (+Y up).
  The flounder is modelled upright like the rest; its eyes are on the left side, so right side down.
- The **turtle** and the **jellyfish** flop belly down (up is +Z). Both have more bones: legs and neck,
  or rim and tentacles.
- Bones of the fish: `mPelvis` head, `mTail1`-`mTail6` body and tail, `mGroin` lower jaw, `mHipLeft/Right`
  pectoral fins. All hang directly off mPelvis, so no bone is left without weights.
  The shark's mouth is painted; its jaw bone moves the throat.

## Building

    python -m venv v ; v/Scripts/pip install numpy scipy pillow
    python fetch_ref.py
    python prep.py sunfish bluegill bullhead carp chub smallmouth walleye salmon sturgeon perch crappie channelcat pike muskie seabass barracuda swordfish tuna
    python build.py <folder name>...
    python check.py <folder name>...

`fishkit.py` = tools, one file per fish, `moves.py` = animations, `view.py` = renders (Blender 4.0).
`check.py` reads the finished files on its own, bends the mesh with them and looks for holes in the rig,
jumps in the loops and faces inside out. The swordfish's `_LOD2` is reported for
0.7% faces inside out: slivers under the bill and a fold in the top fin, from a distance only.

**A new fish from a side-on picture** takes one entry in `paintings.py`: put the picture in `_ref`, run
`prep.py <name> --grid <folder>` (cuts it out, head to the right, and draws a ruler over it), read the
outline points of mouth, eye and fins off the ruler, build. `HOW` in `prep.py` holds which pictures face left.
`like` reuses another fish's shape with new colours. Fish without a picture have their own file
(`mackerel.py`, `turtle.py`, `jellyfish.py`, ...). Ways of swimming are in `STYLE` in `moves.py`.

**Rare colours:** `python morphs.py piebald <fish>... [--seed n]` makes a white-patched skin for any built fish, in
`<fish>/morphs/`. Only the skin changes, so it fits every size. Another seed gives another pattern; a new kind of
colour is one function in `MORPHS`. Koi kinds `kohaku` (seed 5), `showa`, `asagi`, `tancho`, `utsuri` (seed 3) are made from
`golden_koi` and fit `koi` too. Tried on the swordfish and jellyfish; not used in the game yet.
