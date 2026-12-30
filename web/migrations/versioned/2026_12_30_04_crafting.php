<?php
/**
 * Prep table crafting (docs/CRAFTING.md, includes/Crafting.php).
 *
 *   craft_parts                what fish come apart into, and what players find
 *   player_parts               what each player holds; grade 0 = ungraded (found parts)
 *   player_recipes             recipes a player has discovered
 *   craft_visits               who is at a prep table right now (their HUD renews it)
 *   fish_species.craft_part    the part this fish gives (craft_parts.pkey)
 *   buff_items.variant_of      weaker / stronger version of another item. Anything
 *                              that looks an item up by buff_type must use the
 *                              row where this is NULL.
 *
 * New baits and buff strengths are crafted only: no shop price.
 * Nothing out of a fish can be sold, so Fish Chunks and the four special
 * baits lose their market price. Only adds things otherwise.
 */
return function (PDO $pdo): void {
    $has = fn(string $t, string $c): bool =>
        in_array($c, $pdo->query("SHOW COLUMNS FROM $t")->fetchAll(PDO::FETCH_COLUMN), true);
    $opts = 'ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci';

    $pdo->exec("
        CREATE TABLE IF NOT EXISTS craft_parts (
            id           INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
            pkey         VARCHAR(16)  NOT NULL,
            name         VARCHAR(64)  NOT NULL,
            description  VARCHAR(255) NOT NULL,
            graded       TINYINT(1)   NOT NULL DEFAULT 0,
            market_price INT UNSIGNED NULL DEFAULT NULL,
            market_lot   INT UNSIGNED NOT NULL DEFAULT 1,
            is_active    TINYINT(1)   NOT NULL DEFAULT 1,
            UNIQUE KEY uk_pkey (pkey)
        ) $opts
    ");
    $pdo->exec("
        CREATE TABLE IF NOT EXISTS player_parts (
            player_id INT UNSIGNED     NOT NULL,
            part_id   INT UNSIGNED     NOT NULL,
            grade     TINYINT UNSIGNED NOT NULL DEFAULT 0,
            quantity  INT UNSIGNED     NOT NULL DEFAULT 0,
            PRIMARY KEY (player_id, part_id, grade),
            CONSTRAINT fk_ppart_player FOREIGN KEY (player_id) REFERENCES players (id) ON DELETE CASCADE,
            CONSTRAINT fk_ppart_part FOREIGN KEY (part_id) REFERENCES craft_parts (id)
        ) $opts
    ");
    $pdo->exec("
        CREATE TABLE IF NOT EXISTS player_recipes (
            player_id     INT UNSIGNED NOT NULL,
            recipe        VARCHAR(32)  NOT NULL,
            discovered_at DATETIME     NOT NULL DEFAULT UTC_TIMESTAMP(),
            PRIMARY KEY (player_id, recipe),
            CONSTRAINT fk_precipe_player FOREIGN KEY (player_id) REFERENCES players (id) ON DELETE CASCADE
        ) $opts
    ");
    $pdo->exec("
        CREATE TABLE IF NOT EXISTS craft_visits (
            player_id  INT UNSIGNED NOT NULL PRIMARY KEY,
            visited_at DATETIME     NOT NULL DEFAULT UTC_TIMESTAMP(),
            CONSTRAINT fk_cvisit_player FOREIGN KEY (player_id) REFERENCES players (id) ON DELETE CASCADE
        ) $opts
    ");
    if (!$has('fish_species', 'craft_part')) {
        $pdo->exec('ALTER TABLE fish_species ADD COLUMN craft_part VARCHAR(16) NULL DEFAULT NULL');
    }
    if (!$has('buff_items', 'variant_of')) {
        $pdo->exec('ALTER TABLE buff_items ADD COLUMN variant_of INT UNSIGNED NULL DEFAULT NULL');
    }
    foreach (['market_listings', 'market_sales'] as $t) {
        $pdo->exec("ALTER TABLE $t MODIFY item_type ENUM('fish','bait','buff','part') NOT NULL");
    }

    // ── Parts: key, name, where from, graded, lot, price per lot (fish parts: never sold) ──
    $parts = [
        ['oil',     'Fish Oil',    'From oily fish like catfish, mackerel, eel and salmon.',  1, 1, null],
        ['scales',  'Fish Scales', 'From scaly fish like bluegill, koi, bass and barracuda.', 1, 1, null],
        ['bones',   'Fish Bones',  'From bony fish like crappie, pike and flounder.',         1, 1, null],
        ['roe',     'Fish Roe',    'From trout, carp, walleye and sturgeon.',                 1, 1, null],
        ['weed',    'Waterweed',   'Sometimes comes up with a catch, in any water.',          0, 5, 10],
        ['glass',   'River Glass', 'Sometimes comes up with a catch in rivers and the ocean.', 0, 5, 15],
        ['shell',   'Shell',       'Sometimes comes up with a catch in lakes and the ocean.', 0, 5, 12],
        ['clay',    'Clay',        'Sometimes found gathering worms, leeches, minnows or shrimp.', 0, 5, 10],
        ['herbs',   'Herbs',       'Sometimes found gathering grasshoppers or crickets.',     0, 5, 12],
        ['berries', 'Berries',     'Sometimes found gathering corn or bread dough.',          0, 5, 12],
        ['wax',     'Beeswax',     'Sometimes found gathering grasshoppers, crickets, corn or bread dough.', 0, 5, 15],
    ];
    $s = $pdo->prepare('INSERT IGNORE INTO craft_parts (pkey, name, description, graded, market_lot, market_price) VALUES (?, ?, ?, ?, ?, ?)');
    foreach ($parts as $p) $s->execute($p);

    // ── Which part each fish gives (its grade comes from rarity and size) ──
    $fish = [
        'oil'    => ['Bullhead Catfish', 'Channel Catfish', 'Mackerel', 'Eel', 'Salmon', 'Lake Trout', 'Yellowfin Tuna',
                     'Ghost Catfish', 'Hammerhead Shark', 'Spectral Jellyfish'],
        'scales' => ['Bluegill', 'Sunfish', 'Koi', 'Largemouth Bass', 'Perch', 'Lake LM Bass', 'Red Snapper',
                     'Barracuda', 'Golden Koi', 'Albino Muskie'],
        'bones'  => ['Crappie', 'Creek Chub', 'Smallmouth Bass', 'Sea Bass', 'Flounder', 'Northern Pike', 'Snapping Turtle',
                     'Muskie', 'Swordfish', 'Blue Marlin'],
        'roe'    => ['Rainbow Trout', 'Brown Trout', 'Carp', 'Walleye', 'River Sturgeon'],
    ];
    $s = $pdo->prepare('UPDATE fish_species SET craft_part = ? WHERE name = ? AND craft_part IS NULL');
    foreach ($fish as $part => $names) foreach ($names as $n) $s->execute([$part, $n]);

    // ── New baits: name, description, catch rate, lot, price per lot ──
    $baits = [
        ['Mush',            'What is left of a mix that did not work. Fish are not impressed.',  0.7, 1, null],
        ['Sweet Dough',     'Sticky berry dough. Carp and koi can\'t leave it alone.',           1.2, 10, 20],
        ['Stink Bait',      'You can smell it from here. So can every catfish.',                 1.2, 10, 25],
        ['Shell Mash',      'Crushed shell and fish. Made for bottom feeders.',                  1.2, 10, 25],
        ['Pond King Bait',  'Brings up the biggest names in the pond. Only works in ponds.',     1.0, 1, 60],
        ['River King Bait', 'Brings up the biggest names in the river. Only works in rivers.',   1.0, 1, 80],
        ['Lake King Bait',  'Brings up the biggest names in the lake. Only works in lakes.',     1.0, 1, 110],
        ['Ocean King Bait', 'Brings up the biggest names in the sea. Only works in the ocean.',  1.0, 1, 150],
    ];
    $find = $pdo->prepare('SELECT id FROM bait_types WHERE name = ?');
    $ins  = $pdo->prepare('
        INSERT INTO bait_types (name, description, catch_rate_mod, market_lot, market_price, shop_enabled, shop_price)
        VALUES (?, ?, ?, ?, ?, 0, NULL)
    ');
    $baitId = [];
    foreach ($baits as $b) {
        $find->execute([$b[0]]);
        $id = $find->fetchColumn();
        if (!$id) { $ins->execute($b); $id = $pdo->lastInsertId(); }
        $baitId[$b[0]] = (int)$id;
    }

    // How much each fish likes them. A fish not listed gets the usual x0.3.
    $likes = [
        'Sweet Dough' => ['Carp' => 3, 'Koi' => 3, 'Golden Koi' => 2, 'Sunfish' => 1.5, 'Bluegill' => 1.5, 'Creek Chub' => 1.5],
        'Stink Bait'  => ['Bullhead Catfish' => 3, 'Channel Catfish' => 3, 'Ghost Catfish' => 2, 'Eel' => 2,
                          'Snapping Turtle' => 2, 'River Sturgeon' => 1.5],
        'Shell Mash'  => ['Flounder' => 3, 'Red Snapper' => 3, 'Sea Bass' => 2, 'Snapping Turtle' => 2,
                          'River Sturgeon' => 2, 'Carp' => 1.5, 'Channel Catfish' => 1.5, 'Bullhead Catfish' => 1.5],
    ];
    $s = $pdo->prepare('INSERT IGNORE INTO fish_bait_affinity (fish_id, bait_id, affinity) SELECT id, ?, ? FROM fish_species WHERE name = ?');
    foreach ($likes as $bait => $fishes) foreach ($fishes as $n => $a) $s->execute([$baitId[$bait], $a, $n]);
    // King baits pull like the special baits they are made from, but only in their own water.
    $s = $pdo->prepare('
        INSERT IGNORE INTO fish_bait_affinity (fish_id, bait_id, affinity)
        SELECT f.id, ?, CASE WHEN f.rarity_id >= 5 THEN 10 WHEN f.rarity_id = 4 THEN 5 ELSE 2 END
        FROM fish_species f JOIN fish_water_types w ON w.fish_id = f.id WHERE w.water_type_id = ?
    ');
    foreach (['Pond' => 1, 'River' => 2, 'Lake' => 3, 'Ocean' => 4] as $w => $id) $s->execute([$baitId["$w King Bait"], $id]);

    // ── Weaker and stronger buffs: base item, new name, minutes, market price ──
    $variants = [
        ['Chum Bucket',       'Plain Chum Bucket',       15, 60],
        ['Chum Bucket',       'Prime Chum Bucket',       60, 240],
        ['Growth Tonic',      'Plain Growth Tonic',      15, 50],
        ['Growth Tonic',      'Prime Growth Tonic',      60, 200],
        ['Bait Saver',        'Plain Bait Saver',        15, 40],
        ['Bait Saver',        'Prime Bait Saver',        60, 160],
        ["Angler's Blessing", "Plain Angler's Blessing", 15, 50],
        ["Angler's Blessing", "Prime Angler's Blessing", 60, 200],
        ['Calm Waters',       'Plain Calm Waters',       10, 50],
        ['Calm Waters',       'Prime Calm Waters',       40, 200],
        ['Treasure Scent',    'Plain Treasure Scent',    10, 30],
        ['Treasure Scent',    'Prime Treasure Scent',    40, 120],
        ['Lucky Lure Oil',    'Small Lucky Lure Oil',    10, 225],
    ];
    $pdo->exec("UPDATE buff_items SET description = '+25% bite chance.' WHERE name = 'Chum Bucket' AND description LIKE '%butchering table%'");
    $pdo->exec("UPDATE buff_items SET description = '+15% rare fish chance.' WHERE name = 'Lucky Lure Oil' AND description LIKE '%1 legendary fish%'");
    $s = $pdo->prepare("
        INSERT IGNORE INTO buff_items (name, buff_type, effect_value, duration_mins, description, source, shop_price, min_level, market_lot, market_price, variant_of)
        SELECT ?, buff_type, effect_value, ?, CONCAT(SUBSTRING_INDEX(description, '.', 1), '.'), 'craft', NULL, min_level, 1, ?, id
        FROM buff_items WHERE name = ?
    ");
    foreach ($variants as [$base, $name, $mins, $price]) $s->execute([$name, $mins, $price, $base]);

    // ── Nothing out of a fish can be sold ──
    $pdo->exec("UPDATE bait_types SET market_price = NULL
                WHERE name IN ('Fish Chunks', 'Shimmering Minnow', 'River Pearl', 'Deep Lake Grub', 'Abyssal Eye')");
};
