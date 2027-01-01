# Prep table crafting — design and numbers

**Status: live since 2026-12-30, for testers.** Setting `Crafting::LIVE` to
false puts it back to admins only and makes old prep tables work again.

Server: `web/includes/Crafting.php` (`web_craft_*`, `prep_visit`, `prep_leave`),
tables from migration `2026_12_30_04_crafting.php`. Portal page: `craft`.
In-world: `lsl/PrepTable.lsl` + the HUD.

## Rules

- Nobody picks a recipe and there is no progress bar. Three slots (base,
  binder, kick); each part fits one slot. Make is instant, and the avatar acts
  it out at the table.
- No crafting level. What you can make depends on recipes found and parts held.
- Four recipes are known from the start (★). The rest are learned by making
  them once. The API never sends an undiscovered recipe, only how many are left.
- A wrong mix uses up the parts and gives 3 Mush and a clue. The right mix with
  parts that aren't good enough is refused and uses nothing.
- **Nothing out of a fish can be sold:** not the parts, not Fish Chunks, not
  the four special baits. Whole fish, found parts and finished items can. That
  puts the value of a Prime part on the fish itself.
- Chopping and making need the player to sit at a table. Their HUD says so
  (signed) every 30 s; the server forgets after 90 s.
- Crafting has no level, but *using* a buff still needs the buff's own level.

## Grades

Plain (common, uncommon), Fine (rare), Prime (epic, legendary). A fish in the
top quarter of its species' weight range goes up one. The weakest fish part in
a mix sets the grade of the result.

Every fish gives chunks (1, + 1 per 2 lb up to 10 lb, + 1 per 20 lb after that,
at most 20) and its own part (`fish_species.craft_part`): 1, or 2 from epic and
legendary; + 1 at 1.5x its kind's usual weight (+ 2 at 2.5x); + 1 from 50 lb
(+ 2 from 200 lb). 12 chunks render into 1 Plain Fish Oil (`Crafting::render`). The special bait
chance is unchanged (1 / 3 / 8 / 15 / 25 %).

## Found parts (25% per catch or gather)

| Part | From |
|---|---|
| Waterweed | any water |
| River Glass | river, ocean, minnow points |
| Shell | lake, ocean |
| Clay | worm, leech, shrimp points |
| Herbs | grasshopper, cricket points |
| Berries | corn, bread dough points |
| Beeswax | grasshopper, cricket, corn, bread dough points |

## Recipes

Base amounts: 5 Fish Chunks, 5 Bread Dough or 1 Clay. Everything else is 1.

| Makes | Base | Binder | Kick | Plain / Fine / Prime |
|---|---|---|---|---|
| Chum Bucket ★ | Chunks | Fish Oil | Roe | 15 / 30 / 60 min |
| Calm Waters ★ | Clay | Fish Oil | Herbs | 10 / 20 / 40 min |
| Growth Tonic | Chunks | Waterweed | Bones | 15 / 30 / 60 min |
| Bait Saver | Clay | Beeswax | Scales | 15 / 30 / 60 min |
| Angler's Blessing | Dough | Beeswax | Roe | 15 / 30 / 60 min |
| Treasure Scent | Clay | Fish Oil | River Glass | 10 / 20 / 40 min |
| Lucky Lure Oil | Clay | Fish Oil | Scales | – / 10 / 20 min |
| Cut Bait ★ | Chunks | Fish Oil | Scales | 5 / 10 / 20 |
| Sweet Dough ★ | Dough | Beeswax | Berries | 10 |
| Stink Bait | Dough | Fish Oil | Bones | 5 / 10 / 20 |
| Shell Mash | Chunks | Waterweed | Shell | 10 |
| Pond / River / Lake / Ocean King Bait | Chunks | Fish Oil | that water's special bait | – / 2 / 4 |

A buff's strength never changes, only how long it lasts. The other lengths are
their own `buff_items` rows (`variant_of` = the normal one).

## Still to do

1. Test in-world with the new HUD and PrepTable.
2. Place gather points: herbs, berries and beeswax need grasshopper or cricket
   and corn or bread dough points. On 2026-12-30 the live game had one point
   (earthworms), so 5 recipes, 2 of them starters, could not be made.
3. Give the new PrepTable out: old ones are refused.
4. Selling found parts and crafted items waits for Markets (`Market::LIVE`).

Later: lures, their own system, made at the same table.
