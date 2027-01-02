# Gathering spot scenes

Fourteen small scenes for gathering bait and crafting parts (`SHEET.jpg` shows
them all). Made of CC0 photo scans from polyhaven.com plus simple shapes, built
by script in Blender 4.0. The built files stay on Matthew's PC, not in git.

Each folder has `<scene>.dae`, its textures (all 1024 or smaller) and `preview/`.
A `-` in front of the folder's name (`-worm_patch`, `-hand_net`) means it has been uploaded,
so those sort to the top. A rebuild goes into that same folder.

## Pieces

| Name | What it is | Shown |
|---|---|---|
| `Base` | ground and props | always |
| `Plants` | grass, flowers, net, wire (cut-out textures) | always |
| `Item` | what the spot gives | hidden when picked clean |
| `Tool` | the tool lying there (worm_patch so far) | hidden while the sitter holds one |
| `Find_*` | an extra part that can turn up here | shown when a script says so |

Grasshopper and cricket spots have no `Item`: no insects are modelled.

| Scene | Item | Finds |
|---|---|---|
| worm_patch | worms | Clay |
| grasshopper_meadow | – | Herbs, Beeswax |
| corn_basket | ears in their husks | Berries, Beeswax |
| bread_picnic | dough | Berries, Beeswax |
| cricket_log | – | Herbs, Beeswax |
| minnow_shallows * | minnows | River Glass |
| shrimp_trap * | shrimp | Clay, Shell. Pieces `Trap` and `Line` take turns; mask `Trap`'s wire face |
| leech_bog * | leeches | Clay. Piece `Jar` stays; its glass blend |
| glow_grubs | grubs (set full bright) | Clay ** |
| clay_bank | clay | Worms. Pieces `Tool` (the wire) and `Fish` (stays) |
| beehive | comb | Herbs. Pieces `Tool` (the smoking grass) and `Candle` (stays) |
| herb_patch | herbs | Beeswax. Piece `Tool` (the snips) |
| berry_bush | berries | Herbs. Piece `Tool` (the basket) |
| beach_pile | shells | Glass, Waterweed ** |

\* stands on the bed of shallow water; has no water of its own.
\** not in the server's find lists yet (`Crafting::GATHER_FINDS`), and part spots need server work.

## Uploading

1. Build > Upload > Mesh Model, pick the `.dae`. It comes in as one linked object.
2. Upload options: tick **Include textures**. Scale 1.0 (each is about 1.8 m wide).
3. Level of detail: small objects drop detail early, so raise Medium and Low.
4. Physics: lowest. Then set every piece but `Base` to physics shape None.
5. Alpha mode on the textures: `Plants` = **Alpha masking** (cutoff about 100).
   `Base` ground = Alpha blending, so its edge fades into the land.
6. Check the piece names survived; the script will look for them.

## Rebuilding

    python fetch_assets.py _assets
    bash build.sh worm_patch corn_basket
    python check.py

`hush_film.py` films `cricket_log` for its game on the page (`web/public/img/gather/hush_*`). Its hand needs
MakeHuman's `base.obj`, `default.mhskel` and `default_weights.mhw` (CC0) in `_assets/makehuman/`.

`meadow_film.py` makes the grasshopper game's pictures (`hat_*`). `hand_hat` is the straw hat alone, to hold.

`corn_film.py` makes the corn game's pictures (`corn_*`). `hand_corn` is the peeled ear alone, to hold by its
stalk: faces 0, 1, 2 the kernels from the tip down, 3 cob and husk.

`dough_film.py` makes the bread game's pictures (`dough_*`; `python dough_film.py sheet` joins the 25 doughs).
`hand_roll` is the bread roll alone, to keep and eat: faces 0, 1, 2 the bites from the tip down, 3 the last bit.
`hand_jar` is the leech jar alone: face 1, the glass, blend. Pictures for the page: `bog_film.py`.
`hand_smoke` is the smouldering grass alone, to hold; `hand_candle` the candle, to keep: face 0 the flame, 1 the wax. Pictures for the page: `hive_film.py`.
`hand_snips` is the garden snips alone, to hold; `hand_sprig` the herb sprig, to keep: its leaves mask 100. Pictures for the page: `herb_film.py`.
`hand_basket` is the berry basket, to hold and to keep (face 0 the berries). Pictures for the page: `berry_film.py`.
`hand_necklace` is the shell necklace, only to keep: worn on the neck. Pictures for the page: `beach_film.py`.
`hand_wire` is the clay wire alone, to hold; `hand_fish` the clay fish, to keep. Pictures for the page: `clay_film.py`.
`hand_shell` is the seashell alone, to keep and listen to. Pictures for the page: `rope_film.py`.

`grub_film.py` makes the glow grub game's pictures (`grub_*`). `hand_lamp` is the brass lantern alone, to hold:
face 0 flame (full bright), 1 glass (alpha blending), 2 brass (give it some shine). The importer sorts a
mesh's faces by material name, not by the order in the file.

`hand_trowel` is the trowel alone, to hold (`GatherTool.lsl`). `hand_net` is the minnow net,
one piece with two faces (wood and hoop; mesh, alpha mode masked), hoop along -Y, handle along +Y.
`page_art.py` draws the game page's pictures into `web/public/img/gather/`.

`kit.py` = tools, `scenes.py` = one function per scene. +X is away from the player.
