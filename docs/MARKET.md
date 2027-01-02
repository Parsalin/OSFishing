# Markets — design and prices

Player shops, replacing the drawn BaitVendor / ShopRegister. **Status: built,
switched off.** While `Market::LIVE` is false only admins see the Market page
and fish still sell for full value.

Server: `web/includes/Market.php`, `web_market_*` / `market_*` actions, tables
from migration `2026_12_30_02_markets.php`. Portal page: `market`.

- **You must be there.** The shopper's HUD and the market must be in the same
  region of the same grid. Touching the market makes the HUD send a signed
  `market_visit` (checked against the sim's region header and the grid). It
  renews every 30 s while the market page is open. The visit ends at once when
  the HUD reports from another region, or after 90 s of silence. Without one, a
  market link shows no stock and can't buy.
- The screen's address has a key that changes at every check-in (30 min), so a
  copied one stops working within about an hour.
- Trades don't add to `total_points_earned`, so players can't raise it by
  trading back and forth.

## Rules

- One market per player, stocked from their inventory (on the website or in the
  HUD popup), sorted into categories. Placing the first stall opens it, named
  "<owner>'s Market"; the owner can rename it. Listed items leave the inventory.
- Sellable: what players catch, gather or make (whole fish, bait, found parts,
  buffs, later lore items). Never rods, lines, trophies, Magnets, or the
  admin-only buffs (Double Hook, Golden Hour).
- Prices are set here. The owner only picks −10%, normal or +10%.
- A bought fish is tagged for good: never a trophy, never a quest turn-in.
- The in-world prim registers its location and shows the market. It never
  trades. A touch opens the market in a popup on the toucher's own logged-in
  HUD, in front of the normal panel. The owner gets their management page there.
- The system shop is the last resort: Earthworms and Bread Dough at market
  price, other bait plus Calm Waters and Bait Saver at **+50%, labelled as such**.
  Otherwise it sells upgrades.
- The system buys fish at **half** their value. The full value stays recorded
  and is the market price.

## Fish

Market price = `FishInventory::calculatePointValue` (base points + 0.5 per lb
over the minimum), which already rises with water type and rarity:

| Water (level) | Common | Uncommon | Rare | Epic | Legendary |
|---|---|---|---|---|---|
| Pond (1) | 3–6 | 15–18 | 45 | – | 400 |
| River (3) | 4–8 | 18–20 | 40–60 | 150 | 450 |
| Lake (5) | 5–6 | 14–22 | 40–55 | 180 | 500 |
| Ocean (10) | 7–10 | 20–25 | 65–75 | 200–250 | 350–600 |

(Base points; weight adds to these.)

## Everything else

Cheap bait sells in lots, because ±10% of a 1-point item rounds away.

| Item | Lot | Market | System shop |
|---|---|---|---|
| Earthworms, Bread Dough | 20 | 10 | 10 (starter) |
| Corn Kernels | 20 | 10 | 15 |
| Crickets, Grasshoppers | 10 | 10 | 15 |
| Minnows | 10 | 12 | 18 |
| Shrimp | 10 | 14 | 21 |
| Leeches, Cut Bait | 10 | 16 | 24 * |
| Glow Grubs | 1 | 25 | – |
| Treasure Scent | 1 | 60 | – |
| Bait Saver | 1 | 80 | 120 |
| Calm Waters | 1 | 100 | 150 |
| Growth Tonic, Angler's Blessing | 1 | 100 | – |
| Chum Bucket | 1 | 120 | – |
| Lucky Lure Oil | 1 | 450 | – |

\* Better bait that should become market-only once it can be gathered or made.

Found crafting parts sell in lots of 5: Waterweed and Clay 10, Shell, Herbs and
Berries 12, River Glass and Beeswax 15. Plain buffs cost half the normal one,
Prime double (Small Lucky Lure Oil 225). New baits: Sweet Dough 20, Stink Bait
and Shell Mash 25 per 10; King baits 60 / 80 / 110 / 150 each.

Nothing that comes out of a fish can be sold (`docs/CRAFTING.md`): no fish
parts, Fish Chunks or special baits.

## Why there is no money loop

1. Trades only move points between players. Points are created only by quests
   and by the system buying fish, and fish only come from casting.
2. The system pays 50% for a fish; the cheapest market price is 90%.
3. The system never buys bait, parts or buffs. Its marked-up goods cost 150%;
   the highest market price is 110%.
4. Bought fish can't be turned in for quest rewards.
5. What a fish is chopped into can't be sold. Crafted items can be worth more
   than the fish in them; that is the crafter's pay, and it comes from the
   buyer, because the system buys neither bait nor buffs.

`Bait::cutFishIntoBait` (1.5 Cut Bait per lb, no caller) stops working when
crafting is switched on.

## Ship together

Halving fish payouts, the +50% shop prices, the recipes and the market itself
go live in one release, so players don't lose income before they can sell to
each other. That release needs a changelog entry.
