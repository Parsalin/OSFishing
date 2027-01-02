# Avatar animations

Every animation the in-world scripts call, as SL/OpenSim binary `.anim` files
(KeyframeMotion 1.0). Priority, loop, ease and hand pose are **baked into each
file**, so uploading needs no settings: Build → Upload → Animation, pick the
file, upload. Made by `make_animations.py` (pure Python, no installs), except
the two gather animations (see below):

```
python lsl/Animations/make_animations.py          # .anim files, then the twist check
python lsl/Animations/check_twist.py              # twist check alone (any .anim)
```

Edit the poses or the `SETTINGS` table in that script and re-run it. Never
hand-edit the `.anim` files. Ship `.anim` only: it carries the priority,
loop, ease and hand pose, where a `.bvh` takes them from the upload window.
`--bvh` still writes `.bvh` files, but only when Matthew asks for them;
they're never committed.

`check_twist.py` measures each joint's twist (rotation about its own bone)
on every keyframe of every `.anim` here and compares it with the Avastar
rig's twist range for that joint, the joint's natural range. `OVER` stops
the generator: fix it, or if it's meant, say so to Matthew (BEST_PRACTICES
60e).

## Format

- Built on the standard SL skeleton. Each animation is a few hand-set poses
  (keyframes) joined by a smooth curve that keeps moving through each pose, so
  motion doesn't stop dead at every keyframe. The `.anim` gets a key every
  0.1 s plus one at every pose; the viewer fills in between.
- **Loops join cleanly:** a loop restarts at a keyframe whose pose is the same
  as the last one, and the curve's speed carries across the seam. The script
  refuses to build a loop whose ends differ. `fishing_charge` and
  `fishing_landed` play their start once, then loop the held pose.
- **Not too fast:** no joint turns faster than 400°/s. The script prints each
  animation's fastest joint turn.
- **The script enforces these rules** (and BEST_PRACTICES 60a–60d): it stops
  with an error if an animation doesn't hold every bone it owns, has a loop
  with no matching restart keyframe, turns a joint faster than 400°/s, or has
  keyframes out of order or closer than one frame.
- **A bone you don't move is free.** A bone left at the T-pose is left out of
  the animation, so other animations (AO, stands) can still move it. Every
  full-body animation here therefore holds all 19 bones: any bone that would
  rest at T-pose is set 1° off it (`NUDGE`). Only layered animations leave
  bones out, on purpose: `fishing_reel` holds just the left arm (collar,
  shoulder, elbow, wrist) so it plays on top of the fight poses. (This is about animations and
  poses, not morphs.)
- The rod is held in the **right hand** (FishingRod attaches to Right Hand).
  The left hand rests on the reel. If the rod points the wrong way in the
  `fishing_wait` pose, fix the rod's attachment rotation, not the animation.
- Feet are grounded automatically: bending the knees lowers the hips.

## Priorities

**4 = base animation**: the avatar's whole pose for that moment.
**5 = plays over a base animation** that is still running underneath.

Upload each file under its own name (the file name without `.anim`) and put it
in the inventory of the object in the **Goes in** column. Each script skips any
animation that's missing.

| Animation | Goes in | Priority | Loop | What it shows |
|---|---|---|---|---|
| `fishing_wait` | FishingHUD | 4 | yes | Idle with the rod held at the waist, breathing sway |
| `fishing_charge` | FishingHUD | 4 | wind-up once, then loops the hold | Rod wound back over the right shoulder, held (slight tremble) |
| `fishing_fight_steady` | FishingHUD | 4 | yes | Rod up, leaning back, staggered stance, rhythmic tugs |
| `fishing_fight_lean_left` | FishingHUD | 4 | yes | Fight pose turned and leaning to the avatar's left |
| `fishing_fight_lean_right` | FishingHUD | 4 | yes | Mirror of lean left |
| `fishing_fight_strain` | FishingHUD | 4 | yes | Heavy lean back, deep knees, shaking |
| `gather_search` | BaitGatherPoint | 4 | yes | Kneeling, digging in the dirt with alternating hands (Blender: DigForWorms) |
| `prep_idle` | PrepTable | 4 | yes | Ready to craft: standing over the board, hands low above it, breathing, small glances. Plays the whole time someone is at the table |
| `prep_chop` | PrepTable | 4 | no | Standing at the table, left hand on the fish, right hand chopping |
| `prep_done` | PrepTable | 4 | no | Holds the result up and nods (follows `prep_chop`, which is stopped first) |
| `fishing_cast` | FishingHUD | 5 | no | Forward snap to release, then settle into the hold (over `fishing_wait`) |
| `fishing_nibble` | FishingHUD | 5 | no | Small rod twitch and a lean in to look (over `fishing_wait`) |
| `fishing_yank` | FishingHUD | 5 | no | Hook set: rod jerked up and back (over the fight poses) |
| `fishing_reel` | FishingHUD | 5 | yes | Left hand cranking the reel. **Left arm only** (all 4 bones); it plays over the fight poses |
| `fishing_landed` | FishingHUD | 5 | raise once, then loops the hold | Rod lowered, fish raised up in the left hand (over the fight poses) |
| `fishing_disappointed` | FishingHUD | 5 | no | Shoulders slump, head shake (over `fishing_wait`) |
| `cheer` | FishingHUD | 5 | no | Left-hand fist pump twice. The HUD only *stops* this one today; nothing plays it yet |
| `gather_found` | BaitGatherPoint | 5 | no | Pinches at the dirt, sits up, holds the worm up and turns it to look, back to digging (over `gather_search`; Blender: DigFound) |
| `dig_idle` | GatherSpot | 4 | yes | Kneeling at a patch, looking the soil over, a trowel low in the right hand |
| `dig_scoop` | GatherSpot | 5 | no | Leans in, pushes the trowel down, draws the soil back (over `dig_idle`). The soil is up at 1.1 s |
| `dig_find` | GatherSpot | 5 | no | Picks something up with the left hand, sits back and holds it to the light (over `dig_idle`) |
| `net_idle` | GatherSpot (minnows) | 4 | yes | Standing bent over the water, short net in the right hand, left hand on the knee |
| `net_sweep` | GatherSpot (minnows) | 5 | no | Dips the net (0.95 s), draws it slowly across to 2.15 s, lifts it and looks in (over `net_idle`) |
| `net_find` | GatherSpot (minnows) | 5 | no | Takes something from the net with the left hand, straightens up and holds it to the light (over `net_idle`) |
| `cricket_idle` | GatherSpot (crickets) | 4 | yes | Kneeling low, both bare hands over the leaves, listening to one side and the other |
| `cricket_cup` | GatherSpot (crickets) | 5 | no | Creeps in, waits, closes both hands together at 1.75 s (over `cricket_idle`) |
| `corn_idle` | GatherSpot (corn) | 4 | yes | On the heels, an ear of corn upright in the left hand, tipped this way and that |
| `corn_pull` | GatherSpot (corn) | 5 | no | Right hand up to the tip, and one strip of husk down at 0.6 to 1.05 s (over `corn_idle`) |
| `corn_rub` | GatherSpot (corn) | 5 | no | Ear tipped to the bucket, kernels rubbed loose, a nod (over `corn_idle`) |
| `corn_pick` | GatherSpot (corn) | 5 | no | Right hand picks something up and lifts it to look (over `corn_idle`) |
| `corn_munch` | GatherTool (a kept ear) | 5 | no | Right arm and head only: three bites at 0.8, 1.26 and 1.7 s |
| `dough_idle` | GatherSpot (bread) | 4 | yes | Kneeling over a board, both hands on the dough, pressing slowly |
| `dough_fold` | GatherSpot (bread) | 5 | no | Far edge up and over, and both palms lean in at 1.0 s (over `dough_idle`) |
| `dough_dust` | GatherSpot (bread) | 5 | no | Left hand to the bowl, and a shake over the dough from 1.25 s (over `dough_idle`) |
| `dough_ball` | GatherSpot (bread) | 5 | no | Sits up, rolls a ball between the palms, a nod (over `dough_idle`) |
| `dough_pick` | GatherSpot (bread) | 5 | no | Right hand picks something up and lifts it to look (over `dough_idle`) |
| `roll_eat` | GatherTool (a kept bread roll) | 5 | no | Right arm and head only: one bite at 0.75 s |
| `rope_idle` | GatherSpot (shrimp) | 4 | yes | Kneeling upright, a rope through both hands, drawn in and let out a little |
| `rope_haul` | GatherSpot (shrimp) | 5 | no | Hand over hand, three pulls; the trap is up at 1.7 s and in at 2.5 s (over `rope_idle`) |
| `rope_take` | GatherSpot (shrimp) | 5 | no | Right hand down into the trap at 0.8 s, and up to the light (over `rope_idle`) |
| `shell_listen` | GatherTool (a kept seashell) | 5 | no | Right arm and head only: up to the ear at 0.9 s, listening until 4.8 s |
| `bog_idle` | GatherSpot (leeches) | 4 | yes | Sitting on a boulder (seat 60 cm up, left foot on a ledge at 34 cm), right foot hanging into the bog, quite still |
| `bog_shiver` | GatherSpot (leeches) | 5 | no | One has settled: shoulders up, a shudder, the foot stays put (over `bog_idle`) |
| `bog_lift` | GatherSpot (leeches) | 5 | no | The foot out at 0.55 s, the right hand pulls one off at 1.9 s (over `bog_idle`) |
| `jar_look` | GatherTool (a kept leech jar) | 5 | no | Right arm and head only: up against the light at 0.9 s, until 3.9 s |
| `wire_idle` | GatherSpot (clay) | 4 | yes | Kneeling at the bank, a clay wire ready in the right hand |
| `wire_cut` | GatherSpot (clay) | 5 | no | The wire goes in at 0.5 s and is drawn through, the slab comes off at 1.9 s (over `wire_idle`) |
| `wire_press` | GatherSpot (clay) | 5 | no | Lifts what came off in the left hand and presses it with the thumb (over `wire_idle`) |
| `fish_show` | GatherTool (a kept clay fish) | 5 | no | Right arm and head only: held out at arm's length, proud |
| `hive_idle` | GatherSpot (beehive) | 4 | yes | Kneeling before the hive, smouldering grass wafted slowly in the right hand |
| `hive_puff` | GatherSpot (beehive) | 5 | no | The grass up before the chin at 0.6 s, a breath across it until 1.5 s (over `hive_idle`) |
| `hive_snap` | GatherSpot (beehive) | 5 | no | The left hand breaks a piece off at 1.2 s and holds it up to look (over `hive_idle`) |
| `hive_sting` | GatherSpot (beehive) | 5 | no | The left hand snatched back at 0.9 s and shaken (over `hive_idle`) |
| `candle_blow` | GatherTool (a kept candle) | 5 | no | Right arm and head only: up before the lips, blown out at 1.25 s |
| `herb_idle` | GatherSpot (herbs) | 4 | yes | Kneeling over the herbs, snips low in the right hand, the left drifting over the leaves |
| `herb_turn` | GatherSpot (herbs) | 5 | no | The left hand turns a leaf over at 0.9 s and looks at it (over `herb_idle`) |
| `herb_snip` | GatherSpot (herbs) | 5 | no | Snipped at 0.9 s, and up to the nose at 1.8 s (over `herb_idle`) |
| `nettle_ouch` | GatherSpot (herbs) | 5 | no | Stung at 0.9 s, shaken, blown on at 2.4 s (over `herb_idle`) |
| `berry_idle` | GatherSpot (berries) | 4 | yes | Kneeling at the bush, the basket held out by its handle in the right hand |
| `berry_shake` | GatherSpot (berries) | 5 | no | The left hand shakes a branch from 0.5 s, the eyes follow what falls (over `berry_idle`) |
| `berry_peek` | GatherSpot (berries) | 5 | no | Looks into the basket, takes one and eats it at 2 s (over `berry_idle`) |
| `berry_pick` | GatherSpot (berries) | 5 | no | Something picked at 1 s, and up to the nose (over `berry_idle`) |
| `berry_toss` | GatherTool (kept basket) | 5 | no | Whole body: a flick at 0.85 s, caught in the mouth at 2 s |
| `beach_idle` | GatherSpot (shells) | 4 | yes | Kneeling over the sand, bare hands, the right one wandering |
| `beach_brush` | GatherSpot (shells) | 5 | no | Four soft strokes over the sand from 0.45 s (over `beach_idle`) |
| `beach_lift` | GatherSpot (shells) | 5 | no | Lifted at 0.7 s, sand blown off it at 1.65 s, a good look (over `beach_idle`) |
| `beach_toss` | GatherSpot (shells) | 5 | no | Lifted, one look, over the right shoulder at 1.6 s (over `beach_idle`) |
| `grub_idle` | GatherSpot (glow grubs) | 4 | yes | Half crouch over the stones, a lantern by its ring in the right hand, moved slowly along them |
| `grub_dark` | GatherSpot (glow grubs) | 5 | yes | Leans in and covers the lantern with the left hand, only the head moves (over `grub_idle`, while it is dark) |
| `grub_reach` | GatherSpot (glow grubs) | 5 | no | Left hand between the stones at 0.9 s, feels about, and up to the light to look at 2.6 s (over `grub_idle`) |
| `hat_idle` | GatherSpot (grasshoppers) | 4 | yes | Springy half crouch, left foot ahead, a straw hat level in the right hand, looking from one to the next |
| `hat_drop` | GatherSpot (grasshoppers) | 5 | no | Winds up and pounces: the hat is flat on the grass at 0.72 s, held with both hands to 1.95 s (over `hat_idle`) |
| `hat_peek` | GatherSpot (grasshoppers) | 5 | no | Starts where the hat is held: lifts the brim, looks under, takes something out and looks at it (over `hat_idle`) |
| `cricket_peek` | GatherSpot (crickets) | 5 | no | Starts where the cup closes: sits back and peeks in between the thumbs (over `cricket_idle`) |

`fishing_wait` and the fight poses share priority 4, so the HUD stops
`fishing_wait` at hook set and the fight poses take over cleanly.

## Sit-based objects

`gather_search` / `gather_found` kneel, knees on the ground, and the prep
animations stand. BaitGatherPoint stops the default sit and places the
sitter's feet on the object's bottom for their height (the third description
field fine-tunes it); PrepTable
puts them on a spot the owner sets from a menu (sit, then hold a click on the
table), or on the floor behind it until then.

## Gather animations (Blender)

`gather_search` and `gather_found` are made in Blender with Avastar, on the
Avatar rig in `C:/Users/Matthew/Blender/animations/DigForWorms.blend`
(not in the repo, 12 MB). Pose them on a rig with standard SL proportions
(no joint offsets): the hand reach and kneel are solved by position, so a
rig with long bones puts the hands above the dirt on a normal avatar. Leg
IK must be on (`IKSwitchesProp.legs_ik_enabled`): the legs are posed with
the heel controls. Their scripts are in `blender/`:

- `DigForWorms_pose.py` builds the action **DigForWorms** (the dig loop).
- `DigFound_pose.py` builds **DigFound** from the same kneel, reusing those
  helpers.

Both keep every bone inside the rig's Limit Rotation constraints, the
natural range of each joint (the export doesn't clamp; going outside a limit
is a deliberate choice, flagged to Matthew; BEST_PRACTICES 60e). The only
excess today is the chest, 2-3° in the dig. `aim_rel` turns a bone from where
its parent leaves it (plain `aim` turns it from rest and loses the parent's
roll, which twists collars and elbows past their limits), and `arm_hinge`
rolls the upper arm so the elbow bends on its hinge. The neck sits on the
bisector of chest and head so the look-up isn't folded into the neck base.

Export each action with Avastar (`bpy.ops.avastar.export_single_anim`).
DigFound exports as `gather_found.anim` (priority 5). DigForWorms is exported
at priority 5; `gather_search.anim` is that file with the priority set to 4
in the header and every joint, so `gather_found` plays over it.

PrepTable used to borrow `gather_search` / `gather_found`, which would have put
the avatar in a squat at the table. It now uses `prep_idle` / `prep_chop` /
`prep_done`. All three are priority 4, so the script starts the next one and
then stops the last one, which also keeps the avatar from dropping back into a
sit in between.
