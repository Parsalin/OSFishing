<?php
/**
 * What a player knows about each fish (the Fish journal and one fish's page).
 *
 * RULE: nothing about an undiscovered fish ever leaves the server. The page
 * gets a count of "???" cards per water, never a name, id or rarity.
 *
 *   ???       never had one
 *   Rumor     still ???, but a fish you know hints at it (HINTS)
 *   Known     STARTERS: common fish everybody knows about from the start
 *   Bought    had one from a market: name, rarity and its weight. Never the
 *             water it came from or the bait that worked
 *   Caught    what your own catches showed you: where, when, on what bait
 *   Studied   caught STUDY_CATCHES times: the rest of what there is to know
 *
 * Lore notes (Lore.php) add single facts, or more rumors, on top of this.
 */

require_once __DIR__ . '/bootstrap.php';
require_once __DIR__ . '/Lore.php';

class FishJournal
{
    /** Known to everyone from the start, one or two per water. */
    const STARTERS = ['Sunfish', 'Bluegill', 'Creek Chub', 'Perch', 'Mackerel'];

    /** Catches it takes to study a fish, by rarity id (common..legendary). */
    const STUDY_CATCHES = [1 => 5, 2 => 5, 3 => 3, 4 => 2, 5 => 1];

    /**
     * fish => [the fish it hints at, the rumor]. Never name the other fish,
     * and keep each one true: it matches that fish's hours, season or fight.
     */
    const HINTS = [
        'Sunfish'          => ['Bullhead Catfish', 'Something whiskered feeds along the bottom of the pond once it gets dark.'],
        'Bluegill'         => ['Koi', 'A bright shape cruises the pond. It has a taste for bread.'],
        'Bullhead Catfish' => ['Snapping Turtle', 'Not everything in the pond has fins. This one is slow, and pulls like a tree stump.'],
        'Creek Chub'       => ['Brown Trout', 'A wary trout moves up the river when the light is low, at dawn and at dusk.'],
        'Rainbow Trout'    => ['Salmon', 'Come back to the river in autumn. Something big makes its run then.'],
        'Smallmouth Bass'  => ['Walleye', 'Glassy eyes watch from the river at first and last light.'],
        'Perch'            => ['Eel', 'Something long and slippery comes out after dark, in the lake and in the river.'],
        'Crappie'          => ['Channel Catfish', 'The lake bed wakes up at night.'],
        'Northern Pike'    => ['Muskie', 'Lake anglers talk about a bigger cousin of the pike. Few have landed one.'],
        'Mackerel'         => ['Flounder', 'Something flat lies on the seabed. It hardly runs. It just leans on the line.'],
        'Sea Bass'         => ['Barracuda', 'Long, silver and all teeth. Nothing near the shore runs faster.'],
    ];

    /** The hours of Fishing::buildPool (UTC). Change them there and here together. */
    const HOURS = [
        'night'     => ['name' => 'night', 'utc' => [[21, 5]]],
        'dawn'      => ['name' => 'dawn', 'utc' => [[5, 8]]],
        'day'       => ['name' => 'day', 'utc' => [[8, 18]]],
        'dusk'      => ['name' => 'dusk', 'utc' => [[18, 21]]],
        'dawn_dusk' => ['name' => 'dawn and dusk', 'utc' => [[5, 8], [18, 21]]],
    ];
    const SEASONS = ['spring' => 'spring', 'summer' => 'summer', 'fall' => 'autumn', 'winter' => 'winter'];

    /** The journal: one group per water, plus fish only ever bought. */
    public static function overview(int $playerId): array
    {
        $pdo     = db();
        $species = self::species($pdo);
        $caught  = self::caught($pdo, $playerId);
        $bought  = self::bought($pdo, $playerId);
        $clues   = [];   // fish id => what they have heard about it, still ???
        foreach (self::rumors($species, $caught, $bought) as $id => $text) $clues[$id][] = ['text' => $text, 'utc' => null, 'source' => null];
        $notes = Lore::notes($playerId, 0, true);
        foreach ($notes as &$n) {
            if (!$n['fish']) $clues[$n['_fish_id']][] = ['text' => $n['text'], 'utc' => $n['utc'], 'source' => $n['source']];
            unset($n['_fish_id']);
        }
        unset($n);

        $waters = [];
        foreach ($pdo->query('SELECT id, name, min_level FROM water_types ORDER BY id') as $w) {
            $waters[(int)$w['id']] = [
                'name' => $w['name'], 'min_level' => (int)$w['min_level'],
                'total' => 0, 'caught' => 0, 'fish' => [], 'clues' => [], 'unknown' => 0,
            ];
        }

        $had = [];
        foreach ($species as $id => $f) {
            $mine  = $caught[$id] ?? null;
            // A fish of two waters sits where you first caught it.
            $water = $mine && $mine['water_id'] ? $mine['water_id'] : $f['water_id'];
            if (!isset($waters[$water])) continue;
            $g = &$waters[$water];
            $g['total']++;
            if ($mine) {
                $g['caught']++;
                $need = self::studyAt($f);
                $g['fish'][] = [
                    'id' => $id, 'name' => $f['name'], 'rarity_name' => $f['rarity_name'],
                    'state' => $mine['times'] >= $need ? 'studied' : 'caught',
                    'times' => $mine['times'], 'best' => $mine['best'], 'study_at' => $need,
                ];
            } elseif (in_array($f['name'], self::STARTERS, true)) {
                $g['fish'][] = [
                    'id' => $id, 'name' => $f['name'], 'rarity_name' => $f['rarity_name'],
                    'state' => 'known', 'times' => 0, 'best' => $bought[$id] ?? null, 'study_at' => 0,
                ];
            } elseif (isset($clues[$id])) {
                $g['clues'][] = $clues[$id];
            } else {
                $g['unknown']++;
            }
            unset($g);
            if (!$mine && isset($bought[$id]) && !in_array($f['name'], self::STARTERS, true)) {
                $had[] = ['id' => $id, 'name' => $f['name'], 'rarity_name' => $f['rarity_name'], 'best' => $bought[$id]];
            }
        }
        return ['waters' => array_values($waters), 'bought' => $had, 'notes' => $notes];
    }

    /** One fish's page. Refused for a fish the player has never had. */
    public static function detail(int $playerId, int $fishId): array
    {
        $pdo     = db();
        $species = self::species($pdo);
        $f       = $species[$fishId] ?? null;
        $caught  = self::caught($pdo, $playerId);
        $bought  = self::bought($pdo, $playerId);
        $mine    = $caught[$fishId] ?? null;
        $starter = $f && in_array($f['name'], self::STARTERS, true);
        if (!$f || (!$mine && !$starter && !isset($bought[$fishId]))) {
            json_error("You don't know this fish yet.", 404);
        }

        $out = [
            'id' => $fishId, 'name' => $f['name'], 'rarity_name' => $f['rarity_name'],
            'state' => $mine ? 'caught' : ($starter ? 'known' : 'bought'),
            'bought_best' => $bought[$fishId] ?? null,
            'hint' => null,
            'notes' => array_values(array_filter(Lore::notes($playerId), static fn($n) => $n['fish'] && $n['fish']['id'] === $fishId)),
        ];
        // Its hint, until you have caught the fish it is about.
        $hint = self::HINTS[$f['name']] ?? null;
        if ($hint && ($mine || $starter)) {
            $target = self::idOf($species, $hint[0]);
            if ($target && !isset($caught[$target]) && !isset($bought[$target])) $out['hint'] = $hint[1];
        }
        if ($starter && !$mine) $out['waters'] = self::waterNames($pdo, $fishId);
        if (!$mine) return $out;

        $need = self::studyAt($f);
        $out['times']    = $mine['times'];
        $out['best']     = $mine['best'];
        $out['study_at'] = $need;
        $out['state']    = $mine['times'] >= $need ? 'studied' : 'caught';

        // The baits you caught it on, and how much it wanted each one.
        $st = $pdo->prepare('
            SELECT bt.name, COUNT(*) AS times, MAX(COALESCE(a.affinity, 0.3)) AS affinity
              FROM catch_log cl
              JOIN bait_types bt ON bt.id = cl.bait_used_id
              LEFT JOIN fish_bait_affinity a ON a.fish_id = cl.fish_species_id AND a.bait_id = cl.bait_used_id
             WHERE cl.player_id = :p AND cl.fish_species_id = :f
             GROUP BY bt.id, bt.name
             ORDER BY affinity DESC, times DESC
        ');
        $st->execute([':p' => $playerId, ':f' => $fishId]);
        $out['baits'] = array_map(static fn($b) => [
            'name'  => $b['name'],
            'times' => (int)$b['times'],
            'taste' => self::taste((float)$b['affinity']),
        ], $st->fetchAll());

        // Where you caught it (older catches have no spot on record).
        $st = $pdo->prepare('
            SELECT s.name, wt.name AS water, COUNT(*) AS times, MAX(cl.weight) AS best
              FROM catch_log cl
              JOIN fishing_spots s ON s.id = cl.spot_id
              JOIN water_types wt ON wt.id = s.water_type_id
             WHERE cl.player_id = :p AND cl.fish_species_id = :f
             GROUP BY s.id, s.name, wt.name
             ORDER BY times DESC LIMIT 6
        ');
        $st->execute([':p' => $playerId, ':f' => $fishId]);
        $out['spots'] = array_map(static fn($s) => [
            'name' => $s['name'], 'water' => $s['water'], 'times' => (int)$s['times'], 'best' => round((float)$s['best'], 2),
        ], $st->fetchAll());

        $st = $pdo->prepare('SELECT MIN(caught_at) AS first_at, MAX(caught_at) AS last_at FROM catch_log WHERE player_id = :p AND fish_species_id = :f');
        $st->execute([':p' => $playerId, ':f' => $fishId]);
        $out += $st->fetch();

        // You have fought it, so you know how it fights.
        $out['fight'] = [
            'speed' => self::level((float)$f['fight_speed'], 0.7, 1.2),
            'power' => self::level((float)$f['fight_power'], 0.7, 1.3),
            'wild'  => self::level((float)$f['fight_unpredictability'], 0.4, 0.7),
        ];

        if ($out['state'] === 'studied') {
            $line = $pdo->prepare('SELECT name FROM line_types WHERE visibility <= :v ORDER BY weight_lb DESC LIMIT 1');
            $line->execute([':v' => (float)$f['line_tolerance']]);
            $out['study'] = [
                'min_weight' => (float)$f['min_weight'],
                'max_weight' => (float)$f['max_weight'],
                'waters'     => self::waterNames($pdo, $fishId),
                'hours'      => self::HOURS[(string)$f['time_modifier']] ?? null,
                'season'     => self::SEASONS[(string)$f['season_modifier']] ?? null,
                'line'       => $line->fetchColumn() ?: null,
            ];
        }
        return $out;
    }

    /** Has this player caught, bought or always known this fish? */
    public static function knows(int $playerId, int $fishId): bool
    {
        static $seen = [];
        if (!isset($seen[$playerId])) {
            $pdo = db();
            $seen[$playerId] = self::caught($pdo, $playerId) + self::bought($pdo, $playerId);
            foreach (self::species($pdo) as $id => $f) if (in_array($f['name'], self::STARTERS, true)) $seen[$playerId][$id] = true;
        }
        return isset($seen[$playerId][$fishId]);
    }

    // ── Helpers ──

    /** Catches it takes to study this fish. */
    public static function studyAt(array $f): int
    {
        return self::STUDY_CATCHES[$f['rarity_id']] ?? 5;
    }

    public static function species(PDO $pdo): array
    {
        $out = [];
        $rows = $pdo->query('
            SELECT fs.*, rt.name AS rarity_name,
                   (SELECT MIN(fwt.water_type_id) FROM fish_water_types fwt WHERE fwt.fish_id = fs.id) AS water_id
              FROM fish_species fs
              JOIN rarity_tiers rt ON rt.id = fs.rarity_id
             WHERE fs.is_active = 1
             ORDER BY fs.rarity_id, fs.id
        ');
        foreach ($rows as $r) {
            $r['rarity_id'] = (int)$r['rarity_id'];
            $r['water_id']  = (int)$r['water_id'];
            $out[(int)$r['id']] = $r;
        }
        return $out;
    }

    public static function caught(PDO $pdo, int $playerId): array
    {
        $st = $pdo->prepare('
            SELECT cl.fish_species_id AS id, COUNT(*) AS times, MAX(cl.weight) AS best, MIN(s.water_type_id) AS water_id
              FROM catch_log cl
              LEFT JOIN fishing_spots s ON s.id = cl.spot_id
             WHERE cl.player_id = :p
             GROUP BY cl.fish_species_id
        ');
        $st->execute([':p' => $playerId]);
        $out = [];
        foreach ($st->fetchAll() as $r) {
            $out[(int)$r['id']] = ['times' => (int)$r['times'], 'best' => round((float)$r['best'], 2), 'water_id' => (int)$r['water_id']];
        }
        return $out;
    }

    /** species id => heaviest one bought. From the sales, so it survives selling the fish. */
    private static function bought(PDO $pdo, int $playerId): array
    {
        $st = $pdo->prepare("
            SELECT pf.fish_species_id AS id, MAX(pf.weight) AS best
              FROM market_sales ms
              JOIN player_fish pf ON pf.id = ms.item_id
             WHERE ms.buyer_id = :p AND ms.item_type = 'fish'
             GROUP BY pf.fish_species_id
        ");
        $st->execute([':p' => $playerId]);
        $out = [];
        foreach ($st->fetchAll() as $r) $out[(int)$r['id']] = round((float)$r['best'], 2);
        return $out;
    }

    /** target species id => rumor, for fish hinted at but not had yet. */
    private static function rumors(array $species, array $caught, array $bought): array
    {
        $out = [];
        foreach (self::HINTS as $from => [$to, $text]) {
            $fromId = self::idOf($species, $from);
            $toId   = self::idOf($species, $to);
            if (!$toId || isset($caught[$toId]) || isset($bought[$toId])) continue;
            if (in_array($from, self::STARTERS, true) || ($fromId && isset($caught[$fromId]))) $out[$toId] = $text;
        }
        return $out;
    }

    private static function idOf(array $species, string $name): ?int
    {
        foreach ($species as $id => $f) if ($f['name'] === $name) return $id;
        return null;
    }

    private static function waterNames(PDO $pdo, int $fishId): array
    {
        $st = $pdo->prepare('
            SELECT wt.name FROM fish_water_types fwt JOIN water_types wt ON wt.id = fwt.water_type_id
             WHERE fwt.fish_id = :f ORDER BY wt.id
        ');
        $st->execute([':f' => $fishId]);
        return $st->fetchAll(PDO::FETCH_COLUMN);
    }

    private static function taste(float $a): string
    {
        return $a >= 2.5 ? 'loves' : ($a >= 1.5 ? 'likes' : ($a >= 0.9 ? 'takes' : 'rarely'));
    }

    /** 1 low, 2 middle, 3 high. */
    private static function level(float $v, float $mid, float $high): int
    {
        return $v >= $high ? 3 : ($v >= $mid ? 2 : 1);
    }
}
