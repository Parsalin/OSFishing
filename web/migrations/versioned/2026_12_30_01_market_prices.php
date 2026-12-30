<?php
/**
 * Set market prices for player Markets (design + reasoning: docs/MARKET.md).
 *
 * market_price is points for ONE LOT of market_lot items; NULL = players
 * can't trade it. It is separate from shop_price, which the web shop reads
 * per bundle and the old in-world vendors read per single item.
 * Fish have no column: their market value is FishInventory::calculatePointValue.
 *
 * Nothing reads these columns yet, so running this changes nothing in play.
 */
return function (PDO $pdo): void {
    foreach (['bait_types', 'buff_items'] as $table) {
        $cols = $pdo->query("SHOW COLUMNS FROM $table")->fetchAll(PDO::FETCH_COLUMN);
        if (!in_array('market_price', $cols, true)) {
            $pdo->exec("ALTER TABLE $table ADD COLUMN market_price INT UNSIGNED NULL DEFAULT NULL");
        }
        if (!in_array('market_lot', $cols, true)) {
            $pdo->exec("ALTER TABLE $table ADD COLUMN market_lot INT UNSIGNED NOT NULL DEFAULT 1");
        }
    }

    // name => [lot, price per lot]
    $bait = [
        'Earthworms'        => [20, 10],
        'Bread Dough'       => [20, 10],
        'Corn Kernels'      => [20, 10],
        'Crickets'          => [10, 10],
        'Grasshoppers'      => [10, 10],
        'Fish Chunks'       => [10, 10],
        'Minnows'           => [10, 12],
        'Shrimp'            => [10, 14],
        'Leeches'           => [10, 16],
        'Cut Bait'          => [10, 16],
        'Glow Grubs'        => [1, 25],
        'Shimmering Minnow' => [1, 60],
        'River Pearl'       => [1, 80],
        'Deep Lake Grub'    => [1, 110],
        'Abyssal Eye'       => [1, 150],
    ];
    // Admin-only buffs (Double Hook, Golden Hour) stay NULL: not tradable.
    $buffs = [
        'Treasure Scent'    => [1, 60],
        'Bait Saver'        => [1, 80],
        'Calm Waters'       => [1, 100],
        'Growth Tonic'      => [1, 100],
        "Angler's Blessing" => [1, 100],
        'Chum Bucket'       => [1, 120],
        'Lucky Lure Oil'    => [1, 450],
    ];

    foreach (['bait_types' => $bait, 'buff_items' => $buffs] as $table => $prices) {
        // Only fills blanks, so a re-run never overwrites a tuned price.
        $stmt = $pdo->prepare("UPDATE $table SET market_lot = :l, market_price = :p WHERE name = :n AND market_price IS NULL");
        foreach ($prices as $name => [$lot, $price]) {
            $stmt->execute([':l' => $lot, ':p' => $price, ':n' => $name]);
        }
    }
};
