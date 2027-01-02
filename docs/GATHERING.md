# Gathering spots

**Status: built with thirteen kinds, switched off.** All nine for bait (Worm Patch, Minnow Shallows,
Cricket Log, Grasshopper Meadow, Glow Grub Den, Corn Basket, Bread Picnic, Shrimp Trap, Leech Bog)
and four of five for crafting parts (Clay Bank, Beehive, Herb Patch, Berry Bush; the beach to come). While
`Gathering::LIVE` is false only admins and `Gathering::TESTERS` can put one out or use one, and the old
sit-and-wait points (`GatherPoint`, `BaitGatherPoint.lsl`) still work. When it
goes on, those are refused. On that day also set `Fridge::SPOILS_FROM` to two
weeks later and tell players in the change log.

Server: `includes/Gathering.php` (all numbers are at its top), `Fridge.php`,
migration `2027_01_01_02_gathering.php`. Page: `gather`, in the HUD's popup.
Builder's side: on My spots. In-world: `lsl/GatherSpot.lsl`, `GatherTool.lsl`.

## A round

- 12 places, 5 digs, no clock. Each place shows a hint: wriggle, loose soil,
  grey lump, small hole or nothing. Hints lean, never promise.
- The server hides things and sends only hints. What a place holds leaves the
  server when it is dug, or for all places once the round is over.
- An empty dig tells half the time which way the nearest bait still is.
- Worm Patch, per round: digging blind about 1.2 worms, reading hints about
  2.5. Going for lumps doubles the clay. 5 is the most there can be.
- A note (`Lore`) may turn up when a round ends. Gather quests count each bait.

## Energy and shares

- Each **builder** has one pool for all their spots: 60 at level 1, +30 a
  level. It refills 3 an hour at level 1, +1 a level. A fish landed by someone
  else at one of their fishing spots adds 3.
- A round costs 1 (better bait will cost more).
- At zero every spot is empty for everyone. The page suggests fishing.
- A visitor's rounds a day at one builder's spots follow the pool: 40 from 60%
  full, 20 from 30%, 10 from 10%, otherwise 5. The builder can set a lower
  limit (5, 10, 20), never a higher one.
- Sim owners see the bar of every builder on their sim on the land page.

## Adjust

The default seat and grip only have to be close. **Adjust** on the page nudges
the avatar and its tool; each press is sent on to the spot (`gather_fit` push →
`GATHER_FIT` → the tool's `FIT`). Kept per avatar and kind in `gather_fits`, so
it holds at every spot of that kind, and after a HUD update.

## Builders

- 1 point per visitor, per spot, per UTC day, for finishing a round or landing
  a fish. Never from their own account.
- Level n needs 15 x n(n-1)/2 points: 15, 45, 90, 150 ... Level 14 is the top.
- Places = level - 1, plus two that can be bought (150 and 600 fishing
  points), at most 14. Any kind in any place. Separate from fishing spots.
- A spot without a place stands empty. Owners switch spots on and off on My
  spots. Admins have no limit.
- A spot is known by its prim. One silent for 90 min gives up its place; when
  all are used and a new one comes out, the others are asked if they're still
  there.

## The fridge

100 of each gathered bait keep forever. Of what is above that, a tenth spoils
each UTC day. Glow Grubs, handmade bait, bait found in fish and parts never
do. Stall stock keeps, at most 100 of a kind per listing.

## Setting one up in-world

- The ground (`Base`) must be the root: the seat is measured from it. Name the
  pieces by their size, since an upload can change their order.
- Alpha: `Plants` mask 100, the soft-edged ground face blend, all else none.
  Which face of the root is the ground can differ per upload (face 1 here).
- Contents: three animations, three sounds and the tool of its kind (listed at
  the top of `GatherSpot.lsl`; the tool copy and transfer, with `GatherTool` in
  it), and `GatherSpot` last. It works out its kind by itself.

## Adding a kind

Each kind has its own small mini game. Follow `GATHERING_BUILD.md`, step by step.

1. A row in `Gathering::KINDS`.
2. Its game. For a tile game, pictures: a look in `lsl/Meshes/Gather/page_art.py` for every hint, for
   `empty`, `bait` and each part. They share one light and soil, so places
   from different pictures join up.
3. In-world: the scene with its pieces named, and a block for it in
   `GatherSpot.lsl` `setKind()`. Its own tool and animations.
