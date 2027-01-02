<?php
/**
 * Player-facing change log, shown on the portal's Change Log page.
 *
 * RULE: every commit that changes something a player can see or do adds an
 * entry here IN THE SAME COMMIT. Skip only admin-only, internal, refactor or
 * docs-only commits (and say so in the commit report).
 *
 * Writing entries:
 *  - Plain player language: what they see or can now do, not how it works.
 *  - Never spoil a discovery (hidden fish, secret baits, drop rates).
 *  - Merge related commits from the same day into one entry.
 *  - Newest first. `id` is the publish key: never rename or reuse a shipped id.
 *  - type: new | changed | fixed
 *
 * Entries start HIDDEN. Players only see an entry once an admin ticks
 * "Published" on the Change Log page (changelog_published).
 */

require_once __DIR__ . '/bootstrap.php';

class Changelog
{
    const ENTRIES = [
        ['id' => '2027-01-02-live-fish', 'date' => '2027-01-02', 'type' => 'new',
         'text' => 'Your fish are real now. The fish you hook fights under your bobber, and when you land it you hold it up for everyone to see. In My catch, "Put in world" sets a copy of any fish in front of you, and you keep the fish. On the ground it flops about, in water it swims, and on your trophy board it hangs as a trophy. One at a time. This needs the newest HUD.'],
        ['id' => '2027-01-02-gathering-page', 'date' => '2027-01-02', 'type' => 'new',
         'text' => 'Gathering has a page of its own, with pictures of all fourteen places and the little game at each one: osfishing.flamesfall.net/gathering.html'],
        ['id' => '2027-01-01-leaderboard-look', 'date' => '2027-01-01', 'type' => 'changed',
         'text' => 'The in-world leaderboard has a new look in OSFishing blue: bigger names, whole fish names, and a coloured edge that shows how rare each fish is.'],
        ['id' => '2027-01-01-hud-lets-go', 'date' => '2027-01-01', 'type' => 'fixed',
         'text' => 'The HUD no longer holds on to your walking keys. If you press FISH and don\'t cast for 30 seconds, it puts the rod away by itself, and FISH brings it back. This needs the newest HUD.'],
        ['id' => '2027-01-01-beach', 'date' => '2027-01-01', 'type' => 'new',
         'text' => 'Shells for the prep table have a gathering spot of their own. Watch a wave run out, brush the sand away where it left a trail, and decide from the edge whether it is a whole shell. You can keep a shell necklace to wear.'],
        ['id' => '2027-01-01-berry-bush', 'date' => '2027-01-01', 'type' => 'new',
         'text' => 'Berries for the prep table have a gathering spot of their own. Work out which bunches are ripe and where they will land, put your basket there and shake the branch. You can keep a little basket full of berries.'],
        ['id' => '2027-01-01-herb-patch', 'date' => '2027-01-01', 'type' => 'new',
         'text' => 'Herbs for the prep table have a gathering spot of their own. Compare leaves, stems and undersides with a cut sprig, and snip the right ones. Mind the nettles. You can keep a sprig to wear behind your ear.'],
        ['id' => '2027-01-01-beehive', 'date' => '2027-01-01', 'type' => 'new',
         'text' => 'Beeswax has a gathering spot of its own. Herd the bees off the new wax with a little smoke, and take it before they wander back. You can keep a beeswax candle.'],
        ['id' => '2027-01-01-clay-bank', 'date' => '2027-01-01', 'type' => 'new',
         'text' => 'Clay for the prep table has a gathering spot of its own. Work out where the clay runs through the bank, and draw a wire along it for a clean slab. You can keep a clay fish you made yourself.'],
        ['id' => '2027-01-01-leech-bog', 'date' => '2027-01-01', 'type' => 'new',
         'text' => 'Leeches have a gathering spot of their own, and the bait is your bare foot. Keep it still, and lift it out before the first one has had enough. You can keep an old leech jar.'],
        ['id' => '2027-01-01-shrimp-trap', 'date' => '2027-01-01', 'type' => 'new',
         'text' => 'Shrimp have a gathering spot of their own. The trap is down where you can\'t see it: feel what the rope does, and choose when to haul it in. You can keep a seashell to listen to.'],
        ['id' => '2027-01-01-bread-picnic', 'date' => '2027-01-01', 'type' => 'new',
         'text' => 'Bread Dough has a picnic blanket of its own. Every batch is different: fold it, feel whether it wants flour or water, and roll it into balls when it is just right. You can keep a bread roll to eat.'],
        ['id' => '2027-01-01-corn-basket', 'date' => '2027-01-01', 'type' => 'new',
         'text' => 'Corn has a basket of its own. Pick an ear, peel it strip by strip, and decide whether it is worth finishing. You can keep an ear of corn to munch on.'],
        ['id' => '2027-01-01-glow-grub-den', 'date' => '2027-01-01', 'type' => 'new',
         'text' => 'Glow Grubs have a den of their own. Cover your lantern, see what glows in the dark, and remember where it was before you reach. They are rare, and they only come out when it is night in that region. You can keep the lantern.'],
        ['id' => '2027-01-01-grasshopper-meadow', 'date' => '2027-01-01', 'type' => 'new',
         'text' => 'Grasshoppers have a gathering spot of their own, with its own game. Take the straw hat and drop it where one is about to land. Each grasshopper has its own way of jumping, so watch for a moment first. If you like the hat, you can keep it.'],
        ['id' => '2027-01-01-cricket-log', 'date' => '2027-01-01', 'type' => 'new',
         'text' => 'Crickets have a gathering spot of their own, with its own game. Kneel by an old log at dusk and creep closer while the cricket sings. When it goes quiet, keep still. There is no hurry, and it plays just as well without sound.'],
        ['id' => '2027-01-01-minnow-shallows', 'date' => '2027-01-01', 'type' => 'new',
         'text' => 'Minnows have a gathering spot of their own, with its own game. Stand in the shallows and draw a net slowly through the fish shadows. Too fast and they scatter, too slow and they drift aside. Watch for something shining on the bottom.'],
        ['id' => '2027-01-01-gathering-spots', 'date' => '2027-01-01', 'type' => 'new',
         'text' => 'Gathering is a little game now. Sit at a gathering spot and the patch opens on your HUD: look for signs in the soil and pick where to dig. There is no hurry. You can put out gathering spots of your own, too. The more people gather and fish at your places, the more spots you can have. (Needs the updated HUD.)'],
        ['id' => '2027-01-01-hud-page-fits', 'date' => '2027-01-01', 'type' => 'fixed',
         'text' => 'Pages on the HUD now fill their window in every viewer. In some they were small and stretched.'],
        ['id' => '2027-01-01-bait-fridge', 'date' => '2027-01-01', 'type' => 'changed',
         'text' => 'Gathered bait will only keep up to 100 of each kind. What you have above that slowly spoils, so use it or sell it. Handmade and rare bait keeps for good.'],
        ['id' => '2027-01-01-spot-new', 'date' => '2027-01-01', 'type' => 'new',
         'text' => 'Copy a fishing spot, or rez one again, and it asks on your HUD: take over the old spot, or make a new one? A spot given to someone else starts out blank. (Needs the updated fishing spot.)'],
        ['id' => '2026-12-31-spot-page-names', 'date' => '2026-12-31', 'type' => 'changed',
         'text' => 'A fishing spot\'s page no longer gives away fish you haven\'t met. Other people\'s catches there show as ??? until you know that fish.'],
        ['id' => '2026-12-31-land-page', 'date' => '2026-12-31', 'type' => 'new',
         'text' => 'Own a sim, or a parcel with fishing spots on it? Your land now has its own page under My spots. It shows every spot there, how many people came to fish, the busiest time, the top fish and the buffs running. (Needs the updated HUD for sim owners, and the updated fishing spot for parcel owners.)'],
        ['id' => '2026-12-31-spot-levels', 'date' => '2026-12-31', 'type' => 'changed',
         'text' => 'Fishing spots now have two levels. One is the level you need to fish there, and it sets how big the fish are: small at level 1, normal at 10, and giants from 20 up. The other is how far the spot has grown from people fishing it. A grown spot gives rare fish more often, and growing never locks anyone out any more. Owners choose the first one on the spot\'s page, up to what the spot has grown to. Any water can be placed at any level.'],
        ['id' => '2026-12-31-real-fights', 'date' => '2026-12-31', 'type' => 'changed',
         'text' => 'A fish that is big for its kind now puts up a real fight: it pulls harder, tires later and takes longer to bring in. In return, lines no longer snap in the blink of an eye. You always have a moment to react, and a stronger line always helps.'],
        ['id' => '2026-12-31-spot-setup-page', 'date' => '2026-12-31', 'type' => 'new',
         'text' => 'Setting up a fishing spot now happens on your HUD\'s panel, with no more pop-up menus. You also choose where visitors arrive: stand there and press the button, and every teleport link to your spot lands them in that place. Adding junk loot works from the same page. (Needs the updated fishing spot.)'],
        ['id' => '2026-12-31-show-on-map', 'date' => '2026-12-31', 'type' => 'changed',
         'text' => 'Public and private spots are now one plain question: show it on the public map, yes or no.'],
        ['id' => '2026-12-31-render-oil', 'date' => '2026-12-31', 'type' => 'new',
         'text' => 'At a prep table you can render spare Fish Chunks into Fish Oil. Big and heavy fish now give more parts, and giants no longer bury you in chunks.'],
        ['id' => '2026-12-31-daily-tip', 'date' => '2026-12-31', 'type' => 'new',
         'text' => 'Take someone fishing! Once a day you can share a tip about a fish with a lower-level player fishing at the same spot as you. Look for Pass it on on the Home page, or on the spot\'s page. Their HUD tells them, and the tip goes in their journal with your name on it.'],
        ['id' => '2026-12-31-lore-notes', 'date' => '2026-12-31', 'type' => 'new',
         'text' => 'Old notes now turn up while you fish, gather bait or chop fish. Each one tells you something true about a fish: one you know, or one you still have to find. They are kept in your journal, and on the page of the fish they are about.'],
        ['id' => '2026-12-31-first-catch-guide', 'date' => '2026-12-31', 'type' => 'new',
         'text' => 'New to fishing? Your HUD now walks you through your first catch. It puts a yellow ring on the button to press, tells you what to do as you do it, and helps when a cast misses or the line snaps. Say /skip in chat to hide it, or /tutorial to see it again. (Needs the updated HUD.)'],
        ['id' => '2026-12-31-first-fish', 'date' => '2026-12-31', 'type' => 'changed',
         'text' => 'The very first fish you catch now bites sooner and fights gently, so you can learn the ropes.'],
        ['id' => '2026-12-31-missed-cast', 'date' => '2026-12-31', 'type' => 'changed',
         'text' => 'When a cast misses the fishing area, your HUD tells you why: too far, too short, or standing in the wrong place. (Needs the updated HUD.)'],
        ['id' => '2026-12-31-hud-bait-refresh', 'date' => '2026-12-31', 'type' => 'fixed',
         'text' => 'On grids where the website can\'t reach your HUD, bait you picked or bought on its panel didn\'t show until you put the HUD on again. It now shows once you close the panel. (Needs the updated HUD.)'],
        ['id' => '2026-12-31-events', 'date' => '2026-12-31', 'type' => 'new',
         'text' => 'You can host fishing events. Hold a click on your fishing spot, or on a system spot, and choose Host an event here: give it a name, a time and a few words. It goes on the new Events page with a link to get there, and shows the buffs that are running once it starts. Events can repeat every week.'],
        ['id' => '2026-12-31-news', 'date' => '2026-12-31', 'type' => 'new',
         'text' => 'The website has a News page, for bigger stories and new features with pictures.'],
        ['id' => '2026-12-31-new-grids-open', 'date' => '2026-12-31', 'type' => 'new',
         'text' => 'You can now fish on any grid right away: put on your HUD, pair it and cast, or set up your own fishing spot there. Once we have approved the grid, its spots show on Where to fish and its catches count on the leaderboards, including the ones from before.'],
        ['id' => '2026-12-31-quest-board', 'date' => '2026-12-31', 'type' => 'new',
         'text' => 'Quests work in a new way. Two daily quests and one weekly are picked for you, and there is a board everyone shares: take a quest and a new one goes up in its place. The older quests are now stories, told step by step, and finishing one starts the next. Rewards are paid the moment you finish, with nothing to claim. Some quests now count bait you gather, fish you chop or things you make. Any daily or weekly you had already started has one more week.'],
        ['id' => '2026-12-31-quest-counting', 'date' => '2026-12-31', 'type' => 'fixed',
         'text' => 'Two quests counted the wrong thing: Worm Farmer counted fish instead of bait, and Species Sampler counted the same fish twice.'],
        ['id' => '2026-12-31-where-to-fish-grids', 'date' => '2026-12-31', 'type' => 'fixed',
         'text' => 'WonderVerse was listed twice on Where to fish. It is one entry now, with all its spots.'],
        ['id' => '2026-12-31-new-website', 'date' => '2026-12-31', 'type' => 'new',
         'text' => 'The website has a new look: water blue, with less on each page and more when you open things up. The menu is down to six: Home, Fish, Quests, Gear, Community and Guide, and the panel on your HUD uses the same ones. Home shows one thing to do next and has a search box. The Guide is short now, and right again. The dark theme is gone for the time being.'],
        ['id' => '2026-12-31-fish-journal', 'date' => '2026-12-31', 'type' => 'new',
         'text' => 'Your journal now sorts fish by water, and every fish you have caught has a page of its own with what you found out: the baits it took, where you caught it and how it fights. Catch the same fish a few times and you learn more about it. Some fish you know even have a rumor about another one.'],
        ['id' => '2026-12-31-level-bar', 'date' => '2026-12-31', 'type' => 'fixed',
         'text' => 'The level bar on the website now shows how far along you really are.'],
        ['id' => '2026-12-30-panel-blue', 'date' => '2026-12-30', 'type' => 'changed',
         'text' => 'The menu panel on your HUD is now blue too, matching its frame. Buttons you can\'t use yet are easy to read there. The light and dark themes are still there on the website.'],
        ['id' => '2026-12-30-popup-blue', 'date' => '2026-12-30', 'type' => 'changed',
         'text' => 'The prep table and market window on your HUD is now blue all the way through, matching its frame.'],
        ['id' => '2026-12-30-prep-table-idle', 'date' => '2026-12-30', 'type' => 'new',
         'text' => 'At a prep table you now stand behind it, ready at the board, instead of sitting on top of it. Its window says Prep Table instead of Market too. (Needs the updated HUD and prep table.)'],
        ['id' => '2026-12-30-prep-table-sounds', 'date' => '2026-12-30', 'type' => 'new',
         'text' => 'The prep table has sound: the knife on the board, a chime when what you mixed works, and a sad splat when it turns to Mush. People near you hear it too. (Needs the updated HUD and prep table.)'],
        ['id' => '2026-12-30-prep-table-crafting', 'date' => '2026-12-30', 'type' => 'new',
         'text' => 'Crafting is all new. Sit at a prep table and it opens on your HUD: chop as many fish as you like at once, then put parts in three slots and see what they make. Fish now come apart into oil, scales, bones and roe as well as chunks, and rarer or bigger fish give better parts. Other parts turn up while you fish and gather bait. You know a few recipes to start with; the rest are yours to discover. A wrong mix uses up the parts! There is no level needed to craft any more. Old prep tables have stopped working and need replacing. (Needs the updated HUD and prep table.)'],
        ['id' => '2026-12-30-hud-text-position', 'date' => '2026-12-30', 'type' => 'fixed',
         'text' => 'If your HUD restarted while its panel was open, its messages stayed off to the left of the bar. They now go back above it. (Needs the updated HUD.)'],
        ['id' => '2026-12-30-fishing-sounds', 'date' => '2026-12-30', 'type' => 'new',
         'text' => 'Fishing has sound: casting, the splash of the bobber, nibbles, a bell when a fish bites, the reel, the fish running and jumping, the line straining or snapping, and a chime when you land one. People near you hear it too. (Needs the updated HUD.)'],
        ['id' => '2026-12-30-hud-name-version', 'date' => '2026-12-30', 'type' => 'changed',
         'text' => 'Your HUD now shows its version in its name, so you can tell at a glance which one you are wearing. (Needs the updated HUD.)'],
        ['id' => '2026-12-30-fishing-view-address', 'date' => '2026-12-30', 'type' => 'fixed',
         'text' => 'On some grids the live fishing view in your HUD\'s panel stayed blank. It now loads there, and where a grid can\'t show it, the fight stays on the bar instead. (Needs the updated HUD.)'],
        ['id' => '2026-11-22-reel-anim-stuck', 'date' => '2026-11-22', 'type' => 'fixed',
         'text' => 'Your avatar could keep cranking the reel after the fight was over (after landing a fish or snapping the line) until you fished again. It now stops when the fight ends. (Needs the updated HUD.)'],
        ['id' => '2026-11-21-change-log-page', 'date' => '2026-11-21', 'type' => 'changed',
         'text' => 'The What\'s New page is now called Change Log, with updates grouped by day.'],
        ['id' => '2026-11-21-board-sim-grid', 'date' => '2026-11-21', 'type' => 'fixed',
         'text' => 'Leaderboard boards set to "Sim" no longer mix in catches from a region with the same name on another grid. (Needs the updated leaderboard board.)'],
        ['id' => '2026-11-21-quest-ready-repeat', 'date' => '2026-11-21', 'type' => 'fixed',
         'text' => 'After a catch, your HUD could repeat "Quest ready" for quests it had already told you about. It now only tells you about the quest that just became ready.'],
        ['id' => '2026-11-21-catch-rules', 'date' => '2026-11-21', 'type' => 'fixed',
         'text' => 'Several fishing rules didn\'t take effect until now. Your choice of bait now changes how often fish bite, and some baits bring up rare fish more often. Some fish keep to certain hours or seasons (by server time, UTC). Levelling up a fishing spot makes rare fish more likely there. Lucky Lure Oil and Golden Hour now raise your chance of rare fish, as they say they do. Buffs that run out now disappear from every spot right away, not just the one someone was fishing at.'],
        ['id' => '2026-11-21-spot-push', 'date' => '2026-11-21', 'type' => 'fixed',
         'text' => 'Fishing spots in-world now really do update the moment something changes: a buff used on the spot, or settings changed on the spot page (name, on/off, public/private, level, junk). Before, the spot only caught up when it next checked in, up to several minutes later.'],
        ['id' => '2026-11-21-shops-fair', 'date' => '2026-11-21', 'type' => 'fixed',
         'text' => 'Website shop: Grasshoppers, Crickets, Minnows, Cut Bait, Leeches and Shrimp took your points but gave no bait. Each bundle now gives 10, and a purchase that fails no longer uses up your daily limit. Bait vendors no longer show "A database error occurred" after you buy or sell, and Shop → History now lists your vendor trades. Player-run shops: the owner stocks them from their own bait (Deposit / Withdraw), pays for bait sold back to the shop, and can\'t buy from their own shop. Crafting a Chum Bucket now uses only rare fish, never your epic or legendary ones.'],
        ['id' => '2026-11-21-cast-record', 'date' => '2026-11-21', 'type' => 'fixed',
         'text' => 'Casting distance now matters: a full-power cast reaches fish up to 10% heavier. Double Hook now gives you the XP for both fish, not just one. A snapped line with a Magnet on costs one Magnet, not two. If you walk away with your line still in the water, your bait now follows the same rules as reeling in after a minute.'],
        ['id' => '2026-11-21-gather-sit', 'date' => '2026-11-21', 'type' => 'fixed',
         'text' => 'Gathering bait looks right now: you kneel and dig in the dirt, and hold up each find to look at it. You are no longer stuck in the normal sitting pose, and it fits avatars of any height. (Needs updated gather points.)'],
        ['id' => '2026-11-21-animations', 'date' => '2026-11-21', 'type' => 'new',
         'text' => 'Your avatar now acts out the fishing: winding up and casting, waiting with the rod, leaning in at a nibble, setting the hook, cranking the reel, and fighting the fish (leaning the way it runs, straining when it pulls hard). Then you hold up your catch, or shake your head when one gets away. Gathering bait has you digging in the ground, and the prep table has you chopping. (Needs the updated HUD, gather points and prep tables.)'],
        ['id' => '2026-11-20-inventory-tab', 'date' => '2026-11-20', 'type' => 'changed',
         'text' => 'Your fish, tackle, rods, trophies and fishing spots are now together under one Inventory tab, with a button for each along the top. My Spots is now in the panel on your HUD too, so you can open and edit your spots from there.'],
        ['id' => '2026-11-19-bigger-text', 'date' => '2026-11-19', 'type' => 'changed',
         'text' => 'All text on the website, and in the panel on your HUD, is 10% bigger and easier to read.'],
        ['id' => '2026-11-19-spot-page', 'date' => '2026-11-19', 'type' => 'new',
         'text' => 'Fishing spots: click one to pick it as the spot you fish at, or hold the click for a second to open its page on your HUD: where it is (with a teleport link), its level and XP, active buffs, catch stats, recent catches and junk loot, plus every fish that lives there. The ones you have caught at that spot show your best weight; the rest stay ?? until you catch them. You can use your buff items on the spot right from that page. If the spot is yours, the same page lets you rename it, turn it on or off, make it public or private, level it up, add or remove junk items or delete it, and the spot in-world updates straight away. My Spots has an Open button for the same page. (Needs the new HUD and updated fishing spots.)'],
        ['id' => '2026-11-19-spot-buff-show', 'date' => '2026-11-19', 'type' => 'fixed',
         'text' => 'A buff used on a fishing spot now shows on the spot right away, instead of up to five minutes later. (Needs updated fishing spots.)'],
        ['id' => '2026-11-19-hud-version', 'date' => '2026-11-19', 'type' => 'new',
         'text' => 'Your paired HUDs under Settings now show which HUD version each one is running, so you can tell whether you have the latest. (Needs the new HUD.)'],
        ['id' => '2026-11-19-new-hud-bar', 'date' => '2026-11-19', 'type' => 'new',
         'text' => 'A new, smaller HUD: one blue bar with your bait and how much is left, a FISH / STOP button, and the OSFishing logo in the middle. Tap the logo for everything else (fish, quests, shop, ranks and more) in a panel that opens above the bar. The fight now has its own strip on the bar: a meter for line tension and a fish that shows which way it\'s running. Open the panel while fishing to watch the whole cast and fight in a bigger, livelier view. That part is optional; the bar alone is enough to fish. (Needs the new HUD.)'],
        ['id' => '2026-11-19-gather-stock-fix', 'date' => '2026-11-19', 'type' => 'fixed',
         'text' => 'Bait gather points could show the stock of a different gather point in the same region after someone gathered there. (Needs the updated HUD.)'],
        ['id' => '2026-11-19-vendor-text-fallback', 'date' => '2026-11-19', 'type' => 'fixed',
         'text' => 'Bait vendors on grids that don\'t allow their drawn screen stopped working. After a reset they now show their prices and stock as floating text instead. (Needs the updated vendor.)'],
        ['id' => '2026-11-19-signup-from-hud', 'date' => '2026-11-19', 'type' => 'changed',
         'text' => 'New accounts are created from the link your HUD gives you, and your HUD pairs as soon as the account is made. This stops anyone from signing up with someone else\'s avatar.'],
        ['id' => '2026-11-19-linked-avatars', 'date' => '2026-11-19', 'type' => 'new',
         'text' => 'Play one account from more than one avatar, for example your avatar on another grid. Wear the HUD on the new avatar, open its pairing link while logged in, and confirm. Manage them under Settings → Linked Avatars.'],
        ['id' => '2026-11-19-local-times', 'date' => '2026-11-19', 'type' => 'changed',
         'text' => 'Times on the website (catches, quests, pairing activity) now show in your own time zone.'],
        ['id' => '2026-11-19-pairing-fixes', 'date' => '2026-11-19', 'type' => 'fixed',
         'text' => 'The one-click pairing link from the HUD works when you are already logged in, the website remembers your login when you reload the page, and new regions on an approved grid no longer have to wait for approval before you can fish or pair there.'],
    ];

    /** Entries the viewer may see, with published / unseen flags. */
    public static function forViewer(?array $player): array {
        $pdo = db();
        $isAdmin = $player && (int)$player['is_admin'] === 1;
        $published = [];
        foreach ($pdo->query('SELECT entry_id, published_at FROM changelog_published') as $r) {
            $published[$r['entry_id']] = $r['published_at'];
        }
        $seenAt = null;
        if ($player) {
            $s = $pdo->prepare('SELECT seen_at FROM changelog_seen WHERE player_id = :p');
            $s->execute([':p' => $player['id']]);
            $seenAt = $s->fetchColumn() ?: null;
        }
        $out = [];
        foreach (self::ENTRIES as $e) {
            $pub = $published[$e['id']] ?? null;
            if (!$pub && !$isAdmin) continue;
            $e['published']    = $pub !== null;
            $e['published_at'] = $pub;
            // "New since your last visit" for logged-in players; logged-out
            // visitors compare published_at in their browser.
            $e['unseen'] = $pub !== null && $player && ($seenAt === null || $pub > $seenAt);
            $out[] = $e;
        }
        if ($player) {
            $pdo->prepare('INSERT INTO changelog_seen (player_id, seen_at) VALUES (:p, UTC_TIMESTAMP())
                           ON DUPLICATE KEY UPDATE seen_at = UTC_TIMESTAMP()')->execute([':p' => $player['id']]);
        }
        return ['entries' => $out, 'is_admin' => $isAdmin];
    }

    /** Count of published entries newer than the player's last visit (sidebar dot). */
    public static function unseenCount(int $playerId): int {
        $s = db()->prepare('SELECT COUNT(*) FROM changelog_published cp
                             WHERE cp.published_at > COALESCE((SELECT seen_at FROM changelog_seen WHERE player_id = :p), "1970-01-01")');
        $s->execute([':p' => $playerId]);
        return (int)$s->fetchColumn();
    }

    public static function setPublished(string $entryId, bool $on, int $adminId): array {
        $known = array_column(self::ENTRIES, 'id');
        if (!in_array($entryId, $known, true)) json_error('Unknown changelog entry', 404);
        if ($on) {
            db()->prepare('INSERT IGNORE INTO changelog_published (entry_id, published_by) VALUES (:e, :a)')
                ->execute([':e' => $entryId, ':a' => $adminId]);
        } else {
            db()->prepare('DELETE FROM changelog_published WHERE entry_id = :e')->execute([':e' => $entryId]);
        }
        return ['message' => $on ? 'Published' : 'Hidden'];
    }
}
