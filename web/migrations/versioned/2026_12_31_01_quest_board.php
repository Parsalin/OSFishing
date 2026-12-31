<?php
/**
 * Quests like Fertility's: a shared board, dailies and a weekly picked per
 * player, and chains (Quest.php). Also repairs two old quests that counted
 * the wrong thing (Worm Farmer counted fish, Species Sampler counted any
 * fish) and turns lists of named species into "different kinds", so a quest
 * no longer names fish the player hasn't found.
 *
 * Runs while the old code is live: it only adds columns, a table and quests.
 * Progress on running quests is kept.
 */
return function (PDO $pdo): void {
    $has = static fn(string $t, string $c): bool =>
        in_array($c, $pdo->query("SHOW COLUMNS FROM $t")->fetchAll(PDO::FETCH_COLUMN), true);

    if (!$has('quests', 'kind')) {
        $pdo->exec("ALTER TABLE quests ADD COLUMN kind ENUM('chain','daily','weekly','board') NOT NULL DEFAULT 'chain'");
    }
    if (!$has('player_quests', 'period_key')) {
        $pdo->exec('ALTER TABLE player_quests ADD COLUMN period_key VARCHAR(12) NULL DEFAULT NULL');
    }
    if (!$has('quest_requirements', 'distinct_species')) {
        $pdo->exec('ALTER TABLE quest_requirements ADD COLUMN distinct_species TINYINT(1) NOT NULL DEFAULT 0');
    }
    $pdo->exec("ALTER TABLE quest_requirements MODIFY track_type ENUM('catch','gather','manual','chop','make') NOT NULL DEFAULT 'catch'");
    $pdo->exec('
        CREATE TABLE IF NOT EXISTS quest_board (
            slot        TINYINT UNSIGNED NOT NULL PRIMARY KEY,
            quest_id    INT UNSIGNED NULL,
            assigned_at DATETIME NOT NULL DEFAULT UTC_TIMESTAMP()
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    ');

    $pdo->exec("UPDATE quests SET kind = repeat_type WHERE repeat_type IN ('daily','weekly')");
    $pdo->exec("UPDATE quests SET kind = 'board' WHERE id = 5");
    // "3 legendary fish today" can't be done in a day; with two dailies each they'd waste one.
    $pdo->exec("UPDATE quests SET is_active = 0 WHERE quest_group = 'rare_haul' AND quest_tier >= 3");

    // ── Chains: [chain, step], and words that hint instead of tell ──
    $text = $pdo->prepare('UPDATE quests SET chain_id = :c, chain_order = :o, description = :d WHERE id = :id');
    foreach ([
        [1, 1, 1, 'Catch your very first fish. Any kind, any size.'],
        [2, 1, 2, 'Catch 3 different kinds of fish from a pond. Not every fish wants the same bait.'],
        [3, 1, 3, 'Catch 5 fish on Bread Dough. Word is, it draws something bright.'],
        [4, 1, 4, 'Land a fish over 3 pounds. A bigger bait can bring a bigger fish.'],
        [6, 2, 1, 'Catch 5 fish from a river. Grasshoppers do well there.'],
        [7, 2, 2, 'They say two kinds of trout run in the river. One jumps at grasshoppers. The other waits until the light is low.'],
        [9, 3, 1, 'Something heavy noses along the lake bed. It is stubborn, and it has a taste for corn.'],
        [8, 3, 2, 'A hunter lies in wait at the edge of the lake weeds. Minnows or cut bait might draw it out.'],
        [10, 4, 1, 'Catch 3 fish from the ocean. Bring shrimp or cut bait, and a strong line.'],
        [11, 4, 2, 'Land a fish over 20 pounds. Deep water, heavy tackle.'],
        [12, 5, 1, 'Catch 10 different kinds of fish, with at least one from every water. The prize is a rod to show off.'],
    ] as [$id, $chain, $step, $d]) {
        $text->execute([':c' => $chain, ':o' => $step, ':d' => $d, ':id' => $id]);
    }
    $pdo->exec("UPDATE quests SET description = 'Gather 50 pieces of bait. Sit at a bait point and dig.' WHERE id = 5");

    // ── Requirements that counted the wrong thing ──
    $pdo->exec("UPDATE quest_requirements SET track_type = 'gather' WHERE quest_id = 5");
    $pdo->exec("UPDATE quest_requirements SET distinct_species = 1, description = 'Catch 5 different kinds of fish' WHERE quest_id = 18");

    // Lists of named fish become a count. $into = [requirement kept => [columns, old ones it sums up]].
    $merge = static function (int $questId, array $into) use ($pdo): void {
        $done = $pdo->prepare("SELECT COUNT(*) FROM quest_requirements WHERE quest_id = :q AND distinct_species = 1");
        $done->execute([':q' => $questId]);
        if ((int)$done->fetchColumn() > 0) return;   // already merged
        $pdo->beginTransaction();
        try {
            $rows = $pdo->prepare('
                SELECT pqp.player_quest_id AS pq, pqp.requirement_id AS r, pqp.is_complete AS ok
                  FROM player_quest_progress pqp JOIN quest_requirements qr ON qr.id = pqp.requirement_id
                 WHERE qr.quest_id = :q');
            $rows->execute([':q' => $questId]);
            $was = [];
            foreach ($rows->fetchAll(PDO::FETCH_ASSOC) as $r) $was[(int)$r['pq']][(int)$r['r']] = (int)$r['ok'];
            foreach ($into as $reqId => [$qty, $water, $distinct, $desc, $from]) {
                $pdo->prepare('UPDATE quest_requirements SET fish_species_id = NULL, water_type_id = :w, quantity = :n, distinct_species = :x, description = :d WHERE id = :id')
                    ->execute([':w' => $water, ':n' => $qty, ':x' => $distinct, ':d' => $desc, ':id' => $reqId]);
                foreach ($was as $pq => $ok) {
                    $n = min($qty, array_sum(array_intersect_key($ok, array_flip($from))));
                    $pdo->prepare('UPDATE player_quest_progress SET current_count = :c, is_complete = :k WHERE player_quest_id = :pq AND requirement_id = :r')
                        ->execute([':c' => $n, ':k' => $n >= $qty ? 1 : 0, ':pq' => $pq, ':r' => $reqId]);
                }
            }
            $gone = $pdo->prepare('SELECT id FROM quest_requirements WHERE quest_id = :q');
            $gone->execute([':q' => $questId]);
            foreach (array_diff(array_map('intval', $gone->fetchAll(PDO::FETCH_COLUMN)), array_keys($into)) as $id) {
                $pdo->exec("DELETE FROM player_quest_progress WHERE requirement_id = $id");
                $pdo->exec("DELETE FROM quest_requirements WHERE id = $id");
            }
            $pdo->commit();
        } catch (\Throwable $e) {
            $pdo->rollBack();
            throw $e;
        }
    };
    $merge(2, [2 => [3, 1, 1, 'Catch 3 different kinds of pond fish', [2, 3, 4]]]);
    $merge(12, [
        15 => [10, null, 1, 'Catch 10 different kinds of fish', range(15, 24)],
        16 => [1, 1, 0, 'One from a pond', [15, 16]],
        17 => [1, 2, 0, 'One from a river', [17, 18, 19]],
        20 => [1, 3, 0, 'One from a lake', [20, 21, 22]],
        23 => [1, 4, 0, 'One from the ocean', [23, 24]],
    ]);

    // ── The board ──
    $bait = static function (string $name) use ($pdo): ?int {
        $s = $pdo->prepare('SELECT id FROM bait_types WHERE name = :n');
        $s->execute([':n' => $name]);
        return ((int)$s->fetchColumn()) ?: null;
    };
    // title, text, level, requirement text, [requirement columns], points, [reward bait, amount]
    $board = [
        ['Fish for Breakfast', 'Bring in 4 fish from a pond.', 1, 'Catch 4 pond fish', ['water_type_id' => 1, 'quantity' => 4], 40, null],
        ['Digging Around', 'Gather 15 pieces of bait.', 1, 'Gather 15 bait', ['track_type' => 'gather', 'quantity' => 15], 25, ['Crickets', 5]],
        ['Mixed Bag', 'Catch 3 different kinds of fish.', 1, 'Catch 3 different kinds of fish', ['distinct_species' => 1, 'quantity' => 3], 60, null],
        ['Old Reliable', 'Catch 5 fish on Earthworms.', 1, 'Catch 5 fish on Earthworms', ['bait_required_id' => $bait('Earthworms'), 'quantity' => 5], 50, null],
        ['Full Basket', 'Catch 10 fish, any kind.', 1, 'Catch 10 fish', ['quantity' => 10], 80, null],
        ['Kitchen Help', 'Chop 5 fish at a prep table.', 1, 'Chop 5 fish', ['track_type' => 'chop', 'quantity' => 5], 50, null],
        ['Something Cooking', 'Make 3 things that work at a prep table. Mush doesn\'t count.', 1, 'Make 3 things', ['track_type' => 'make', 'quantity' => 3], 60, null],
        ['A Cut Above', 'Catch 2 fish that are uncommon or better.', 2, 'Catch 2 uncommon or better', ['min_rarity_id' => 2, 'quantity' => 2], 60, null],
        ['River Stones', 'Catch 4 fish from a river.', 3, 'Catch 4 river fish', ['water_type_id' => 2, 'quantity' => 4], 70, null],
        ['Hopper Hatch', 'Catch 3 river fish on Grasshoppers.', 3, 'Catch 3 river fish on Grasshoppers', ['water_type_id' => 2, 'bait_required_id' => $bait('Grasshoppers'), 'quantity' => 3], 70, ['Grasshoppers', 10]],
        ['A Keeper', 'Land a fish over 5 pounds.', 3, 'Catch a fish over 5 lbs', ['min_weight' => 5, 'quantity' => 1], 70, null],
        ['Rare Find', 'Catch a fish that is rare or better.', 4, 'Catch 1 rare or better', ['min_rarity_id' => 3, 'quantity' => 1], 100, null],
        ['Lake Day', 'Catch 5 fish from a lake.', 5, 'Catch 5 lake fish', ['water_type_id' => 3, 'quantity' => 5], 110, null],
        ['Heavy Lifting', 'Land 3 fish over 8 pounds.', 5, 'Catch 3 fish over 8 lbs', ['min_weight' => 8, 'quantity' => 3], 140, null],
        ['Salt Air', 'Catch 4 fish from the ocean.', 10, 'Catch 4 ocean fish', ['water_type_id' => 4, 'quantity' => 4], 200, null],
    ];
    $find = $pdo->prepare("SELECT id FROM quests WHERE title = :t AND kind = 'board'");
    foreach ($board as [$title, $d, $lvl, $need, $cols, $points, $extra]) {
        $find->execute([':t' => $title]);
        if ($find->fetchColumn()) continue;
        $pdo->beginTransaction();
        try {
            $pdo->prepare("INSERT INTO quests (title, description, quest_type, min_level, kind, created_at) VALUES (:t, :d, 'collection', :l, 'board', UTC_TIMESTAMP())")
                ->execute([':t' => $title, ':d' => $d, ':l' => $lvl]);
            $id = (int)$pdo->lastInsertId();
            $cols += ['quest_id' => $id, 'description' => $need];
            $pdo->prepare('INSERT INTO quest_requirements (' . implode(',', array_keys($cols)) . ') VALUES (' . implode(',', array_fill(0, count($cols), '?')) . ')')
                ->execute(array_values($cols));
            $pdo->prepare("INSERT INTO quest_rewards (quest_id, reward_type, reward_value, description) VALUES (?, 'points', ?, ?)")
                ->execute([$id, $points, "$points Fishing Points"]);
            if ($extra && ($b = $bait($extra[0]))) {
                $pdo->prepare("INSERT INTO quest_rewards (quest_id, reward_type, reward_value, reward_ref_id, description) VALUES (?, 'bait', ?, ?, ?)")
                    ->execute([$id, $extra[1], $b, "$extra[1] $extra[0]"]);
            }
            $pdo->commit();
        } catch (\Throwable $e) {
            $pdo->rollBack();
            throw $e;
        }
    }

    // Dailies and weeklies taken before now never ran out. A last week to finish them.
    $pdo->exec("
        UPDATE player_quests pq JOIN quests q ON q.id = pq.quest_id
           SET pq.expires_at = UTC_TIMESTAMP() + INTERVAL 7 DAY
         WHERE pq.status = 'active' AND pq.expires_at IS NULL AND q.kind IN ('daily','weekly')
    ");
};
