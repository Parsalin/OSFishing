# Building the next gathering spot, step by step

How the Worm Patch was made (2026-12-31 to 2027-01-01), put in the order it
should have gone. What a spot *is* and its numbers: `GATHERING.md`. Each kind
gets **its own small mini game**; everything else is shared.

## Already there, don't build it again

- Seats, sitting, energy, shares, builder levels, places, the fridge, notes.
- Adjust (seat and tool, per avatar), tool in the hand, popup, page fit, the
  HUD asleep when not worn. A new kind normally needs **no HUD change**.
- `GatherSpot.lsl` and `GatherTool.lsl`: one script for all kinds (see "For the
  next kind" at the end).

## Every game keeps to this

- About 15 seconds, no clock, calm. Noticing, not speed. Again with one tap.
- Hints lean, never promise. Aiming for the part or the bait is a choice.
- Most 5 bait a round, usually 1 or 2; the part now and then.
- Playable blind, better when you look. It must be clear at first glance what
  to press (the tiles needed a visible grid).
- The server decides everything and never sends what is hidden while a round
  is open.

## The order

**1. Talk.** Agree the game, the tool, the pose and the three animations and
sounds with Matthew. No building, no mock-up.

**2. Scene.** In `scenes.py`:
- The tool is its own piece, `Tool`, never part of `Base` or `Plants`. Build
  the tool alone as a second model to hold.
- No water, no insects.
- `python check.py` must say 0 problems.

- **Tools are one-handed.** A tool attaches to one hand only, and the other can
  only pretend, so a two-handed pole never looks right.

**3. Game.** Server rules, then a test that plays thousands of rounds, blind
and with the hints, and checks nothing hidden leaks. Then page pictures
(`page_art.py`: lit materials, one light, so pieces join up).

**4. Page.** Look at it at 700x592 (popup), 640x724 (panel), 1024x1024 (a
viewer that draws it square) and on a desktop. Check the longest closing line.

**5. Animations and sounds.** Three each: a looping idle, the action, the rare
find. Names unique across everything in the object (an animation and a sound
can't share one). Run the rule check and `check_twist.py`. Hands a fist if a
tool is held. Note the second at which the action "lands" (`DIG_SEC`).

**6. Commit, then ask to deploy.** The in-world test needs the live server.
Only admins see it while `Gathering::LIVE` is false.

**7. One upload list** for Matthew: both models with textures, animations (say
which one loops), sounds, and any new HUD frame.

**8. In-world, in this order:**
1. Scan, then identify the pieces **by size**, never by order.
2. Name all links. If `Base` isn't the root, relink with it first.
3. Alpha: plants mask 100; the soft-edged ground face blend; the rest none.
   If the edge of the ground is jagged, it's the other face. Nets and wire
   need a look of their own.
4. Children to no physics shape.
5. Animations and sounds in. Script into the tool, name it, take a copy, put
   that in the spot. `GatherSpot` **last**.
6. Select and deselect, or the grid doesn't save.
7. Check the server has the spot, then look at the script errors in chat.

**9. Fit.** Sit, daylight (local to the viewer), close-ups. Handle across the
palm, blade or net ahead of the thumb. Turn it around the palm, not around its
middle. **Close is enough**: people do the rest with Adjust. Matthew's own
Adjust numbers are a good hint for the default height.

**10. Matthew plays.** He checks: the action, the find, sounds, particles, the
count on the HUD, standing up puts the tool away.

**11. Write down** what was new here, and commit.

## Traps we fell into

| What happened | What to do |
|---|---|
| The clay became the root | The exporter now lists `Base` first; still check |
| Claude can't click the page on a HUD | Matthew plays; Claude watches and reads the server |
| Claude's viewer can't read a worn HUD's contents | Take it off, rez it, update, rename, take, wear |
| "Take" reports a timeout but worked | Look in the inventory before trying again |
| A self-deleting script reports a timeout | Read its answer in chat |
| A stopped script keeps control of the viewer for 3 minutes | Always release; wait, don't force |
| Digs weren't acted out | The server had the HUD's old address; the HUD now retries |
| Updating `GatherSpot` while someone sits loses them | Stand up first |
| Matthew was playing while Claude worked | Look for an open round on the server before making him stand up |
| The tool was only placed once | `GatherTool` keeps checking its grip |

- **Try every pose on a real body before asking for an upload.** The viewer's
  `poser_set_bones` shows a pose on the avatar for us only, from `pose_quats` (x, y, z = its
  z, x, y); `poser_reset` after. Mesh bodies are broader and kneel 5-8 cm lower than our
  skeleton: bread's hands went through the board until the seat was raised 8 cm.
  `lsl/Animations/body_check.py` prints both bodies side by side (`poser_inspect` gives the file).
- **Scene positions are not link positions.** The root's middle is the middle of its
  box. Read `PRIM_POS_LOCAL` of the thing the hands work on and aim the seat at that.

## Checklist to copy

- [ ] Game agreed
- [ ] `Tool` piece and hand model, `check.py` 0
- [ ] Rules and simulation
- [ ] Page art, four sizes looked at
- [ ] 3 animations, 3 sounds, checks pass
- [ ] Docs, changelog, commit, deploy
- [ ] Uploads
- [ ] Links, alpha, contents, scripts
- [ ] Fit, Matthew plays a round and a find
- [ ] Notes
- [ ] Put a `-` in front of its folder in `lsl/Meshes/Gather/` (and its `hand_*` folder) as soon as it is uploaded (Matthew's mark)

## Minnows, "the slow sweep" (built 2027-01-01)

- Three sweeps of a net through fish shadows, standing, a short one-handed net.
  Nothing in rows or tiles. Each shadow passed is one chance (`NetSweep::CHANCE`).
  Too fast scatters them, too slow and they drift aside; the fish show it, never
  a meter. The right pace differs a little each round.
- A glint on the bottom is River Glass or a wet pebble.
- Rules: `web/includes/NetSweep.php`. Water and net: `web/public/hud/sweep.js`.
  **The fish rules are in both**: the page shows them, the server works the same
  sweep out again from the path it is sent, and only that counts. Change both,
  then compare them over thousands of sweeps.
- The page does get the fish and the pace (they are on the screen anyway). It
  never gets which shadows are caught or what the glint is.
- Measured: blind 0.3 minnows a round, through the middle 1.3, following the
  fish well 2.1. Never more than 5.
- Time is real: a sweep can't start before the last one ended or run ahead of
  the server's clock.

## Crickets, "Hush" (built 2027-01-01)

- Three crickets, one after the other, kneeling with bare hands (no tool). The
  log seen from the ground at dusk: hold to creep closer while it sings, let go
  when it stops. Its last two chirps are softer. Waiting is always safe. Rings
  show the singing, so it works without sound; the page's own song can be
  switched off (remembered in the browser).
- Rules: `web/includes/Hush.php`. Picture and hands: `web/public/hud/hush.js`.
  The page sends when the hands moved (run lengths of 0.05 s ticks); the server
  plays it again. Only the cricket they are on is sent.
- The picture is a film of the real scene (`lsl/Meshes/Gather/hush_film.py`):
  three walks of 16 pictures, each step growing the same amount, so the page
  zooms from one into the next. About 1 MB in all, loaded a walk at a time.
- Measured over 63,000 crickets, page against server, 0 disagree: calm 2.2 a
  round in about 25 s, slow to react 1.7, never letting go 0.5. A find lies in
  44% of rounds; picking it up makes the cricket nervous.
- The log sings by itself now and then while nobody sits there, never while
  someone plays (it would mislead them).
- Find pieces: `Find_Beeswax` (the part is `wax`, the script maps it), `Find_Herbs`.
- In-world: the root was right, faces as expected (log 0 none, ground 1 blend),
  and the seat fitted first time because its height was measured in the `.dae`.
- To see the movements without playing: a small script in another object of the
  sitter's says `GATHER_ACT|bait|` and `GATHER_ACT|find|wax` on -7710005, then
  removes itself. Film it at two pictures a second.
- A find looks purple for half a second the first time (its texture loading).

## Grasshoppers, "Hat Trick" (built 2027-01-01)

- Three drops of a straw hat on three grasshoppers, each with its own way of
  jumping (even hops, zigzag, long waits and far leaps). One that sits alert
  springs off when the hat comes; one just landing doesn't, so you aim ahead.
  That is guessing, not reflexes: a HUD 0.3 s late catches just as many.
- The result is told when the hat is lifted, not when it lands. It twitches if
  something is under it. A find shows in the grass in 44% of rounds.
- Rules: `web/includes/HatTrick.php`. Meadow and hat: `web/public/hud/hat.js`.
  The whole dance is sent, since the page shows it; each drop is sent with its
  tick and replayed with all earlier drops in it.
- Pictures: `lsl/Meshes/Gather/meadow_film.py`, one camera for everything. The
  grass clumps are pieces of their own, so they sway and part.
- Measured over 8,400 drops, page against server, 0 disagree: aiming ahead about
  2 a round in 17 s, clicking on sitting ones 0.5, blind 0.2.
- **Keep the hat** (`'keep'` in `KINDS`, `web_gather_keep`): the spot gives the
  sitter a copy of its tool (`GATHER_ACT|keep|`). Any kind can offer it. The tool
  must be copy and transfer for the next owner.
- In-world: parts and faces were as expected. The hat first hung on edge:
  `llEuler2Rot` combines the angles as Rx*Ry*Rz, and `grip_angle.py` had it the other
  way round (now right). Small tilts, like the trowel's, hide that.
  The seat height ended at 0.29: standing poses need more than kneeling ones. Judge it
  by the shoes, and film the pounce from the side.
- The hat is `hand_hat`; its grip was worked out so it lies flat at 0.72 s of
  `hat_drop`. A held thing turns around its box's middle, so add that to the sum.

## Glow grubs, "Lights Out" (built 2027-01-01)

- Cover the lantern and grubs start to glow, creep and go out again. Uncover it:
  those glowing at that moment stay put for three reaches from memory. Moss glows
  too but doesn't breathe; clay only shows in the light. No clock.
- Rare on purpose: 2 in a round at most (the others then hide), 2 energy a round.
  Careful play about 1.1 a round, any glow 0.5, blind 0.06.
- A round is told by the length of each darkness, nothing else (`LightsOut.php`,
  page `web/public/hud/grub.js`, 48,000 places compared, 0 disagree).
- **Only at night** (`'night'` in `KINDS`, any kind can use it): the spot looks at
  `llGetSunDirection()` once a minute and checks in with `night=0/1` when it
  changes (`gather_spots.is_night`). That is the region's own sun, so an owner who
  likes permanent night has grubs all day. Fine with Matthew. A round that has
  begun goes on when day breaks.
- Each click on the lantern goes to the spot too (`web_gather_lamp`,
  `GATHER_ACT|dark|`): the real light goes out and the grubs in the scene glow.
- The lantern (`hand_lamp`) has three faces: 0 flame, 1 glass, 2 brass (importers sort by name). A kept one goes
  on and off at its owner's touch (`GatherTool.lsl`, no channel = kept).
- Pictures: `grub_film.py`. `hangs()` in `make_animations.py` turns the wrist so a
  thing on a ring hangs straight in every pose.
- Glass is the first see-through face that isn't a cut-out: blend, not mask.

## Corn, "Shuck" (built 2027-01-01)

- Six ears in a bucket, eight pulls, no clock. Each pull (drag down, or a click)
  takes one of an ear's three strips off and shows that third of the cob. All three
  off gives its kernels: full 1 or 2, patchy now and then, a dud none. Put it back
  at any time. Plumpness, dark silk and each strip lean the right way.
- Berries or beeswax lie under an ear in 60% of rounds; they show once that ear has
  been pulled at, and cost two pulls.
- A little more generous than the others, as corn is cheap: 3 at most. Measured over
  30,000 rounds each: blind 1.0, judging only the outside 1.4, with care 1.7.
- Rules: `web/includes/Shuck.php`; page `web/public/hud/shuck.js`; pictures
  `corn_film.py` (one ear in layers that the page stacks, so any mix is possible).
  The strip's colour is asked for the moment it starts to tear; the page holds the
  tear at the bare tip until the answer is there. Afterwards all six lie open.
- A round ends by itself when too few pulls are left to open any ear, judged only
  by what the page knows.
- In-world the ear is in the **left** hand (`GatherTool` attaches it there) and the
  right one peels. `points()` in `make_animations.py` turns a fist so that what it
  holds points a given way: then the grip is simply 90 degrees about Y, in either hand.
- New for the scripts: `ANIM_BAIT` (after a catch), `ANIM_PICK` (instead of the
  action, for a find), `part` = `swap` (an ear went back: `SND_SWAP`).
- **Keep the corn:** put `corn_munch` and `corn_crunch` inside the ear itself. A touch
  takes a bite; the kernels are three faces (`kern_a` to `kern_c`), hidden from the tip
  down; the fourth touch is a fresh ear. The arm only moves in the right hand.

## Bread, "Just Right" (built 2027-01-01)

- One lump of dough, eight moves, no clock. A fold (drag down, or a click) works it
  and shows how wet and how smooth it seems; flour or water changes it, which only
  shows at the next fold. "Roll it into balls" is free and ends the round, also with
  no moves left. Every batch differs: how wet, how thirsty its flour, how much folding.
- The further from right (wetness steps plus folds too few or too many), the fewer
  balls. A sign is one step off 12% of the time. Afterwards the page says what it was.
- Berries or beeswax lie beside the board in 44% of rounds, seen from the start; two moves.
- Measured over 30,000 rounds each: with care 1.7 balls, only folding 0.6, at random 0.2.
  3 at most.
- Rules: `web/includes/Dough.php`; page `web/public/hud/dough.js`; pictures
  `dough_film.py`: 25 doughs in one sheet (5 wetnesses by 5 smoothnesses), then
  `python dough_film.py sheet`. The fold is that picture turned over itself on a canvas.
- **One press, one move:** a press is spent when its fold starts. Corn first missed
  that: holding on after a strip was off tore it again and again, each time refused.
- No tool, but something to keep (`KEEP` in `setKind()`): a bread roll, eaten like the
  corn, three bites (faces 0 to 2) and then a fresh one. `roll_eat` and `roll_bite` go
  inside the roll.
- New for the scripts: `part` = `flour`, `water` (`ANIM_ADD`) and `roll` (goes straight
  to `ANIM_BAIT`).
- The scene got a kneading board, a cup and flour in the bowl. The hands were worked
  out from the dough's height in the `.dae`: 5.4 inches above the scene's floor.

- The bread roll is 1.67 times its model in-world (18.7 cm long): Matthew's size and grip.
  `roll_eat` is aimed for that size. Uploading the model again means resizing it again.

## Shrimp, "Feel the Line" (built 2027-01-01)

- A trap out of sight, only its rope to go by. Eight waits, no clock: each one the server
  lets one thing happen (in, out, heavy, nothing) and the rope shows it, wrong 8% of the
  time. Hauling is free and ends the round, also with no waits left. 3 at most.
- **Something must warn ahead.** Counting shrimp alone was no better than always waiting four
  times. Now the rope also trembles with nibbling that fades as the bait goes (it lasts 1 to 8
  waits, differently each round), and with the bait gone they leave fast.
- Measured over 30,000 rounds each: reading the rope 1.7, always four waits 1.5, at random
  1.0, to the end 0.7. Clay or a shell gets in if it is out long enough: 23% for a careful player.
- Rules: `web/includes/RopeTrap.php`; page `web/public/hud/rope.js` (water and rope are drawn,
  the bank, trap and catch are pictures: `rope_film.py`).
- Pieces `Trap` (frame, wire, its end of the rope) and `Line` (the rope out to the water) take
  turns (`setTrap()`), and `Item` goes with the trap. `part` = `out`, `rope`, `haul`.
- `Line` runs below the ground at the water's edge, so that is the bottom the seat is measured from.
- To keep: a seashell (`hand_shell`), lifted to the ear: `shell_listen` and `shell_sea` go inside it.
- Uploaded and set up 2027-01-01. Links in upload order: Base, Item, Trap (face 1, the wire, mask 100),
  Line, Find_Shell, Find_Clay. Seat and grips were right the first time.
- Trap: `llGetTime()` starts again when something is worn, but its script variables are saved with it.
  A "busy until" time must be cleared in `attach` and `on_rez`, or the thing ignores touches for hours.

## Leeches, "Hold Still" (built 2027-01-01)

- A bare foot in the bog. A moment (2.1 s) only goes by while the pointer rests still on it
  (or the space bar is held). Shadows come a step nearer each moment, 14% turn away, one that
  arrives settles and swells, and lets go after 3 to 6 moments. Lifting out is free and ends it.
- Moving the foot uses up a moment and frightens the shadows off. Going off the foot only
  pauses: a hand on its way to the button must not be punished.
- Unlike the shrimp, it is all seen: how near they are, how fat the settled ones are. Hidden:
  when one lets go, which shadow turns away, and what is under the mud.
- Measured: reading it 1.7, always two 1.5, to the end 1.25, at random 0.8, fidgeting 0.8. Most 3.
- Rules `web/includes/HoldStill.php`; page `web/public/hud/bog.js`; pictures `bog_film.py` (the
  foot is cut from the same body model as the cricket hand). Water and leeches are drawn.
- Scene: it stands in 20 to 35 cm of water. So: a boulder with its seat 60 cm up, a lower one at
  34 cm for the dry foot, and the jar and the clay up on the boulder, not on the bed. **Any spot
  meant for water: work out what is under it at 30 cm deep before modelling.** `Jar` is never
  hidden; its first face, the glass, is blend. The seat is measured from 6 cm below the mud.
- `part` = `dip`, `tickle` (`bog_shiver`), `lift`. `perch()` in `make_animations.py` sits on
  anything low and puts each foot where it should be.
- To keep: a leech jar (`hand_jar`) to hold up to the light: `jar_look` and `jar_clink` inside.
- In-world 2027-01-01 (Coastal Seashells): links by size 2 `Plants` (mask 100), 3 `Item`, 4 `Jar` (face 0
  blend), 5 `Find_Clay`; all moves, the clay and the jar seen. Boulder version set up the
  same day: the model's middle moved 7 cm, so `STAND` did too (it is measured from the middle).
- A preview script that stops in its own cleanup leaves the avatar posed and the viewer held for
  up to a minute: test the cleanup line first.

## Clay, "A Clean Cut" (built 2027-01-01)

- The first spot for a **crafting part**. Its kind has `part` => `clay` in `Gathering::KINDS`: what
  is gathered goes to `player_parts`, not the fridge. The worms it may turn up are ordinary bait.
- A cut bank seen from the front. The clay shows only where earth has fallen away; a dark layer
  runs above it and a pale one below, and both wander. Draw one line across. Three cuts, no clock,
  and each cut uncovers more.
- A cut needs clay along 460 of 700, in runs of 150 or more, for a lump. Earth crumbles; a stone
  stops the wire there, costs the cut and is then gone. One lump a cut, so **3 is the most**.
- Measured: reading it well 1.95, layers only 1.36, joining up what shows 1.21, blind 0. First it
  gave 4.6: with several lumps a cut, one good line emptied the bank.
- Hidden until uncovered: the course of the clay (`band` in the layout) and the worm.
- Rules `web/includes/CleanCut.php` (`web_gather_cut`: the drawn path, checked before it costs
  anything); page `web/public/hud/clay.js`; pictures `clay_film.py` (`cut_*`).
- `part` = `cut`, `snag` (scrape and no slab), `worms`. Moves `wire_idle`, `wire_cut`, `wire_press`.
- Scene: pieces `Tool` (the wire, hidden while someone holds it) and `Fish` (never hidden).
- To keep: a clay fish (`hand_fish`): `fish_show` and `fish_pat` inside. Its scales, eyes and
  thumbprints are drawn on (`fish_skin()`): pressed into the mesh, they could not be seen.
- In-world 2027-01-01 (Coastal Seashells): links by size 2 `Plants` (mask 100), 3 `Item`, 4 `Tool`, 5 `Fish`,
  6 `Find_Worms`; root face 1 blend. Seat and wire right the first time. The fish is held by the
  tail: round the belly, a palm turned down hides it. The worms came up under the knees, so that
  link was moved to <-0.02, -0.34, -0.360>. `scenes.py` has the new place, the uploaded `.dae`
  not: build again before any re-upload. **Keep finds clear of where the sitter's knees go.**
- Claude's viewer can't accept a tool's "attach" question: that needs Matthew's click on screen.

## Beeswax, "A Little Smoke" (built 2027-01-01)

- A comb in the hive, pale new wax along its edge, bees on it. A click blows smoke: bees near it
  go away from it. Pulling a pale piece away takes it. Bees on it: a sting, and that try is gone.
  Three tries; smoke uses none, but makes them cross. No clock: they only move after you do.
- After everything they drift back to between their honey and the wax beside it. Pushed nearer
  to another store of honey, they stay there.
- All is seen except how much they will stand (`limit`). "Getting cross" means one more puff ends
  the round; that warning always comes first. Bees within 66 px of a piece's middle are on it.
- Measured: reading it 2.3, puffs straight at the wax 1.5, smoke anywhere 1.3, blind 0.1. Most 3.
  With the honey further in, the bees wandered off the wax by themselves and everyone got 3.
- Herbs 12% with each clean piece. Rules `web/includes/SmokeHive.php` (`web_gather_smoke`: `piece`,
  or `x`, `y`); page `web/public/hud/hive.js`; pictures `hive_film.py`. One sheet of comb in three
  states; the page cuts it cell by cell, so `warp()` and the cell size must match in both files.
- `part` = `puff`, `snap` (or `herbs`), `sting`. Each has its own move from the start
  (`hive_puff`, `hive_snap`, `hive_sting`). `hive_hum` is heard while nobody sits there.
- Held: a bundle of smouldering grass (`hand_smoke`), modelled upright because particles leave
  along +Z. `PUFF` on the tool's channel makes a cloud.
- To keep: a candle (`hand_candle`; face 0 flame, 1 wax). A touch lights it, the next blows it out.
- Scene: pieces `Tool`, `Candle` (never hidden), `Find_Herbs`; combs and herbs clear of the knees.
- In-world (2027-01-01): the seat and both grips were right as guessed. The smoke
  leaves the tip of the bundle and was made a little thicker, and the herbs show
  clear of the knees.
- A worn object's contents read as empty through the viewer. To see what a copy
  holds, rez it on the ground, list it and take it back.

## For the next kind

- `Gathering::KINDS`: `game`, `digs`, `finds`. A new game gets a class like
  `NetSweep`, its own action, and a branch in `start()`, `shown()` and the page.
- `GatherSpot.lsl` `setKind()`: one block with the animations, sounds, tool and
  seat. It knows its kind from its idle animation. `GatherTool.lsl` `useGrip()`:
  one block per tool, by the object's name.
- Faces come in alphabetical order of the texture name: the net (`_net`) is
  face 0, its handle (`_tool`) face 1; stones 0, soft-edged ground 1. Net: mask 80.
- Work the grip out instead of guessing: `lsl/Animations/grip_angle.py` tells
  which way a tool points in a pose. The net was right the second time.
- Claude's viewer asks for approval on screen before it removes anything from an
  object, so settle the tool before putting a copy in the spot.

## Herbs, "The Look-Alike" (built 2027-01-02)

- A cut sprig on a cloth, and ten sprigs in a patch. Hold to turn a leaf over
  (five turns), click to snip (three snips). Nothing moves and nothing is timed.
- Leaf edge, stem and how the leaves sit can be seen. The underside can't: three
  look-alikes differ only there. One to three are right; the round ends when none are left.
- Rules: `web/includes/LookAlike.php`. View: `web/public/hud/herb.js`. Leaves drawn by
  `herb_film.py`; the page joins them into sprigs, so every patch is different.
- The page never gets which ones are right, or an underside before it is turned.
  When the round is over the right ones are lit up.
- Measured: blind 0.6 a round, looking only 1.2, looking and turning 2.0.
- `GatherSpot` knows it by `herb_idle`. Parts: `turn`, `snip`, `nettle`.
- To keep: a sprig for behind the ear. `GatherTool` puts it there the first time it is
  worn on the skull (`EAR_POS`, `EAR_ROT`).
- Kneeling, a hand that goes up to the face needs its elbow to hang: `lpole=FACE`.
- In-world (2027-01-02): seat and grip were right as guessed; the sprig came out of the
  hair by 2 cm. Links: 2 Plants, 3 Item (mask 100 too), 4 Tool, 5 Find_Beeswax.
- Scissors: the sharp edge of each blade is inside. Mirrored, they look swung past each other.

## Berries, "Shake and Catch" (built 2027-01-02)

- Seven bunches in a bush, a basket in the grass. Move over a bunch and it swings; drag the
  basket; click a bunch to shake it (three shakes). Nothing is timed.
- Two or three are ripe: redder, and they swing more. Both only lean. The leaf below and the
  lean of the branch say where they land, give or take `STRAY`.
- Rules: `web/includes/BerryShake.php`. View: `web/public/hud/berry.js`. Pictures: `berry_film.py`.
  The page never gets `ripe` or `land` before a branch is shaken. The bird is only for show.
- Measured: blind 0.1 a round, basket straight below 0.9, looking at everything 2.0.
- `GatherSpot` knows it by `berry_idle`. Parts: `catch` (or `herbs`), `miss`, `green`.
- One mesh is both the lent basket and the one to keep. Face 0 is the berries: a lent one
  starts empty, and `FULL` shows them from the first catch on.
- To keep: `berry_toss`. The berry is one particle, aimed by the tilt of the basket at 0.85 s.
- In-world (2027-01-02): held straight ahead the basket hung inside the knee, so it goes out to the
  right of it. Lifted in front of the body it tipped over: it stays at the side and the head turns to it.
- A particle aimed by a worn object swings with the body: `berry_toss` holds all of it.
- Testers (`Gathering::TESTERS`) have no daily limit and use no energy until it opens.

## Shells, "What the Wave Left" (built 2027-01-02)

- Wet sand from above. A wave runs out and parts around five of twelve buried things: each
  leaves a V. Hold and rub there to brush an edge free, click it to lift it (three lifts). Two
  more waves show other trails and smooth over what was uncovered. Nothing is timed.
- Three are whole shells, five broken, four stones. An even edge, full ridges and a wide trail
  speak for a whole one; all three only lean (`LOOKS`, `TRAIL`).
- Rules: `web/includes/WaveLeft.php`. View: `web/public/hud/beach.js`. Pictures: `beach_film.py`.
  The page never gets what a thing is before it is lifted, its edge before it is brushed, or
  that something lies where no trail shows. Shells and stones share their colours on purpose.
- Measured: lifting anything uncovered 0.75 a round, one clue 1.1, looking and using the waves 1.9.
- The crab is only for show. Brushing does not redraw the page, or the hand would let go.
- `GatherSpot` knows it by `beach_idle`. Parts: `wave`, `brush`, `shell`, `dud`, or `glass` / `weed`.
  `wave_wash` is also what it does alone.
- To keep: a necklace (`hand_necklace`). `GatherTool` lays it round the neck the first time it is
  worn there (`NECK_POS`, `NECK_ROT`).
- In-world (2027-01-02, spot 289): links 2 `Plants` (mask 100), 3 `Item`, 4 `Find_Glass`, 5 `Find_Waterweed`;
  root face 0 none, 1 blend. The seat was right as guessed. The necklace had to come down 6 cm and tip
  20 degrees to lie on a broad chest; level, its shells were inside it.
- Fixed for every kind here: a check-in after a go that found nothing hid the `Item` of a full
  patch. Only the trap may come up empty. Spots already out get it when their script is renewed.
