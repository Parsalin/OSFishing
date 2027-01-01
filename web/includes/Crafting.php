<?php
/**
 * Crafting.php - the prep table (rules and recipes: docs/CRAFTING.md)
 *
 * Fish are chopped into parts, players find other parts while fishing and
 * gathering, and three parts (base, binder, kick) make something. Nobody
 * picks a recipe: you put parts in and find out. A new recipe is learned by
 * making it once.
 *
 * All of it happens on the portal page in the player's own HUD; the table
 * only says who is sitting at it. RECIPES never leaves the server except the
 * ones this player knows.
 */

require_once __DIR__ . '/bootstrap.php';
require_once __DIR__ . '/Butcher.php';
require_once __DIR__ . '/Fishing.php';
require_once __DIR__ . '/Lore.php';

class Crafting
{
    /**
     * On since 2026-12-30. Off = only admins can craft or find parts, and the
     * old prep tables work again.
     */
    const LIVE = true;

    const VISIT_SEC   = 90;    // at the table for this long unless the HUD renews it (every 30 s)
    const FIND_PCT    = 25;    // chance of a found part per catch / per gather
    const MAX_CHOP    = 50;    // fish per request
    const MAX_STACK   = 999;
    const BIG_FISH    = 0.75;  // this far up its species' weight range = one grade better
    const MUSH_AMOUNT = 3;
    const OIL_CHUNKS  = 12;    // Fish Chunks that render down to one Plain Fish Oil

    const GRADES = [1 => 'Plain', 2 => 'Fine', 3 => 'Prime'];

    /** What can go in which slot. bait = held as bait (bait_types.name), otherwise a craft_parts.pkey. */
    const ITEMS = [
        'chunks' => ['slot' => 'base',   'bait' => 'Fish Chunks', 'need' => 5],
        'dough'  => ['slot' => 'base',   'bait' => 'Bread Dough', 'need' => 5],
        'clay'   => ['slot' => 'base'],
        'oil'    => ['slot' => 'binder', 'graded' => true],
        'wax'    => ['slot' => 'binder'],
        'weed'   => ['slot' => 'binder'],
        'scales' => ['slot' => 'kick',   'graded' => true],
        'bones'  => ['slot' => 'kick',   'graded' => true],
        'roe'    => ['slot' => 'kick',   'graded' => true],
        'shell'  => ['slot' => 'kick'],
        'glass'  => ['slot' => 'kick'],
        'herbs'  => ['slot' => 'kick'],
        'berries' => ['slot' => 'kick'],
        'minnow' => ['slot' => 'kick',   'bait' => 'Shimmering Minnow'],
        'pearl'  => ['slot' => 'kick',   'bait' => 'River Pearl'],
        'grub'   => ['slot' => 'kick',   'bait' => 'Deep Lake Grub'],
        'eye'    => ['slot' => 'kick',   'bait' => 'Abyssal Eye'],
    ];
    const SLOTS = ['base', 'binder', 'kick'];

    /**
     * mix = [base, binder, kick]. The weakest graded part sets the grade.
     * buff: item per grade [Plain, Fine, Prime]; bait: amount per grade.
     * null = that grade isn't good enough. No graded part = Plain, so those
     * recipes give the same whatever goes in.
     */
    const RECIPES = [
        'chum'        => ['mix' => ['chunks', 'oil', 'roe'],     'starter' => true, 'buff' => ['Plain Chum Bucket', 'Chum Bucket', 'Prime Chum Bucket']],
        'calm'        => ['mix' => ['clay', 'oil', 'herbs'],     'starter' => true, 'buff' => ['Plain Calm Waters', 'Calm Waters', 'Prime Calm Waters']],
        'cut_bait'    => ['mix' => ['chunks', 'oil', 'scales'],  'starter' => true, 'bait' => 'Cut Bait', 'amount' => [5, 10, 20]],
        'sweet_dough' => ['mix' => ['dough', 'wax', 'berries'],  'starter' => true, 'bait' => 'Sweet Dough', 'amount' => [10, 10, 10]],
        'growth'      => ['mix' => ['chunks', 'weed', 'bones'],  'buff' => ['Plain Growth Tonic', 'Growth Tonic', 'Prime Growth Tonic']],
        'bait_saver'  => ['mix' => ['clay', 'wax', 'scales'],    'buff' => ['Plain Bait Saver', 'Bait Saver', 'Prime Bait Saver']],
        'blessing'    => ['mix' => ['dough', 'wax', 'roe'],      'buff' => ["Plain Angler's Blessing", "Angler's Blessing", "Prime Angler's Blessing"]],
        'treasure'    => ['mix' => ['clay', 'oil', 'glass'],     'buff' => ['Plain Treasure Scent', 'Treasure Scent', 'Prime Treasure Scent']],
        'lure_oil'    => ['mix' => ['clay', 'oil', 'scales'],    'buff' => [null, 'Small Lucky Lure Oil', 'Lucky Lure Oil']],
        'stink_bait'  => ['mix' => ['dough', 'oil', 'bones'],    'bait' => 'Stink Bait', 'amount' => [5, 10, 20]],
        'shell_mash'  => ['mix' => ['chunks', 'weed', 'shell'],  'bait' => 'Shell Mash', 'amount' => [10, 10, 10]],
        'pond_king'   => ['mix' => ['chunks', 'oil', 'minnow'],  'bait' => 'Pond King Bait',  'amount' => [null, 2, 4]],
        'river_king'  => ['mix' => ['chunks', 'oil', 'pearl'],   'bait' => 'River King Bait', 'amount' => [null, 2, 4]],
        'lake_king'   => ['mix' => ['chunks', 'oil', 'grub'],    'bait' => 'Lake King Bait',  'amount' => [null, 2, 4]],
        'ocean_king'  => ['mix' => ['chunks', 'oil', 'eye'],     'bait' => 'Ocean King Bait', 'amount' => [null, 2, 4]],
    ];

    /** Parts that can come up with a catch, by water type id. */
    const WATER_FINDS = [1 => ['weed'], 2 => ['weed', 'glass'], 3 => ['weed', 'shell'], 4 => ['weed', 'glass', 'shell']];

    /** Parts that can turn up while gathering, by the bait the point gives. */
    const GATHER_FINDS = [
        'Earthworms' => ['clay'], 'Leeches' => ['clay'], 'Minnows' => ['glass'], 'Shrimp' => ['clay'],
        'Grasshoppers' => ['herbs', 'wax'], 'Crickets' => ['herbs', 'wax'],
        'Glow Grubs' => ['clay'],
        'Corn Kernels' => ['berries', 'wax'], 'Bread Dough' => ['berries', 'wax'],
    ];

    // ═══════════════════════════════════════
    // ACCESS AND PRESENCE
    // ═══════════════════════════════════════

    public static function live(): bool {
        return defined('CRAFTING_LIVE') ? (bool)CRAFTING_LIVE : self::LIVE;   // tests define CRAFTING_LIVE
    }

    public static function availableTo(array $player): bool {
        return self::live() || (int)($player['is_admin'] ?? 0) === 1;
    }

    public static function requireAccess(array $player): void {
        if (!self::availableTo($player)) json_error('Crafting is not open yet.', 403);
    }

    /**
     * Old prep tables act for a uuid nobody can verify, and make buffs without
     * any parts. They stop working the moment crafting opens.
     */
    public static function refuseOldTable(): void {
        if (self::live()) json_error('This prep table is an old one. Its owner needs to put out the new version.', 410);
    }

    /** The player's own HUD (signed) says they are sitting at a prep table; it repeats while they are. */
    public static function visit(array $player): array {
        self::requireAccess($player);
        db()->prepare('INSERT INTO craft_visits (player_id) VALUES (:p) ON DUPLICATE KEY UPDATE visited_at = UTC_TIMESTAMP()')
            ->execute([':p' => $player['id']]);
        return ['at_table' => true];
    }

    /** The HUD says they got up. */
    public static function leave(array $player): array {
        db()->prepare('DELETE FROM craft_visits WHERE player_id = :p')->execute([':p' => $player['id']]);
        return ['at_table' => false];
    }

    private static function atTable(int $playerId): bool {
        $s = db()->prepare('SELECT 1 FROM craft_visits WHERE player_id = :p AND visited_at > UTC_TIMESTAMP() - INTERVAL ' . self::VISIT_SEC . ' SECOND');
        $s->execute([':p' => $playerId]);
        return (bool)$s->fetchColumn();
    }

    private static function requireTable(int $playerId): void {
        if (!self::atTable($playerId)) json_error('Sit at a prep table to do that.', 403);
    }

    // ═══════════════════════════════════════
    // THE BENCH
    // ═══════════════════════════════════════

    /** Everything the page shows. Undiscovered recipes are only a number. */
    public static function bench(array $player): array {
        $pid = (int)$player['id'];
        $known = self::knownRecipes($pid);

        $recipes = [];
        foreach (self::RECIPES as $id => $r) {
            if (isset($known[$id])) $recipes[] = ['id' => $id, 'mix' => $r['mix'], 'results' => self::results($r)];
        }
        return [
            'at_table' => self::atTable($pid),
            'items'    => self::items($pid),
            'parts'    => db()->query('SELECT pkey, name, description FROM craft_parts WHERE is_active = 1 ORDER BY id')->fetchAll(),
            'fish'     => self::fish($pid),
            'recipes'  => $recipes,
            'hidden'   => count(self::RECIPES) - count($recipes),
            'oil_chunks' => self::OIL_CHUNKS,
        ];
    }

    /** What the player can put in a slot: one row per item and grade they hold. */
    private static function items(int $pid): array {
        $held = [];
        $s = db()->prepare('SELECT p.pkey, p.name, pp.grade, pp.quantity FROM player_parts pp JOIN craft_parts p ON p.id = pp.part_id WHERE pp.player_id = :p AND pp.quantity > 0');
        $s->execute([':p' => $pid]);
        foreach ($s->fetchAll() as $r) $held[$r['pkey']][(int)$r['grade']] = [$r['name'], (int)$r['quantity']];
        $s = db()->prepare('SELECT b.name, pb.quantity FROM player_bait pb JOIN bait_types b ON b.id = pb.bait_id WHERE pb.player_id = :p AND pb.quantity > 0');
        $s->execute([':p' => $pid]);
        $bait = $s->fetchAll(PDO::FETCH_KEY_PAIR);

        $out = [];
        foreach (self::ITEMS as $key => $i) {
            if (isset($i['bait'])) $held[$key] = isset($bait[$i['bait']]) ? [0 => [$i['bait'], (int)$bait[$i['bait']]]] : [];
            $rows = $held[$key] ?? [];
            krsort($rows);
            foreach ($rows as $grade => [$name, $qty]) {
                $out[] = ['key' => $key, 'slot' => $i['slot'], 'name' => $name, 'grade' => $grade,
                          'have' => $qty, 'need' => $i['need'] ?? 1];
            }
        }
        return $out;
    }

    private static function fish(int $pid): array {
        $s = db()->prepare("
            SELECT pf.id, pf.weight, pf.rarity_id, pf.traded, fs.name, fs.min_weight, fs.max_weight, fs.craft_part,
                   rt.name AS rarity, cp.name AS part_name
            FROM player_fish pf
            JOIN fish_species fs ON fs.id = pf.fish_species_id
            JOIN rarity_tiers rt ON rt.id = pf.rarity_id
            LEFT JOIN craft_parts cp ON cp.pkey = fs.craft_part
            WHERE pf.player_id = :p AND pf.status = 'held'
            ORDER BY pf.rarity_id, fs.name, pf.weight DESC
        ");
        $s->execute([':p' => $pid]);
        $out = [];
        foreach ($s->fetchAll() as $f) {
            $out[] = [
                'id' => (int)$f['id'], 'name' => $f['name'], 'rarity' => $f['rarity'], 'weight' => round((float)$f['weight'], 2),
                'chunks' => self::chunksFrom($f), 'part' => $f['part_name'],
                'part_qty' => self::partCount($f), 'grade' => self::gradeOf($f), 'big' => self::isBig($f),
            ];
        }
        return $out;
    }

    // ═══════════════════════════════════════
    // CHOPPING
    // ═══════════════════════════════════════

    /** One per 2 lb up to 10 lb, then one per 20 lb, at most 20: giants give parts instead. */
    private static function chunksFrom(array $f): int {
        $w = (float)$f['weight'];
        return max(1, min(20, 1 + (int)floor(min($w, 10.0) / 2) + (int)floor(max(0.0, $w - 10.0) / 20)));
    }

    /** One part, two from epics up; more from a fish that is big for its kind, and from a heavy one. */
    private static function partCount(array $f): int {
        if (!$f['craft_part']) return 0;
        $w = (float)$f['weight'];
        $r = $w / max(0.01, Fishing::usualWeight($f));
        return ((int)$f['rarity_id'] >= 4 ? 2 : 1)
             + ($r >= 2.5 ? 2 : ($r >= 1.5 ? 1 : 0))
             + ($w >= 200 ? 2 : ($w >= 50 ? 1 : 0));
    }

    private static function isBig(array $f): bool {
        $min = (float)$f['min_weight'];
        return (float)$f['weight'] >= $min + self::BIG_FISH * ((float)$f['max_weight'] - $min);
    }

    /** 1 Plain, 2 Fine, 3 Prime. */
    private static function gradeOf(array $f): int {
        $rarity = (int)$f['rarity_id'];
        $grade = $rarity >= 4 ? 3 : ($rarity === 3 ? 2 : 1);
        return min(3, $grade + (self::isBig($f) ? 1 : 0));
    }

    /** Render Fish Chunks down to Plain Fish Oil. */
    public static function render(array $player, int $times): array {
        $pid = (int)$player['id'];
        self::requireTable($pid);
        if ($times < 1 || $times > 50) json_error('Choose how much to render first.');
        return self::transact(function (\PDO $pdo) use ($pid, $times) {
            $s = $pdo->prepare("UPDATE player_bait SET quantity = quantity - :q
                                WHERE player_id = :p AND quantity >= :q2 AND bait_id = (SELECT id FROM bait_types WHERE name = 'Fish Chunks' LIMIT 1)");
            $s->execute([':q' => $times * self::OIL_CHUNKS, ':q2' => $times * self::OIL_CHUNKS, ':p' => $pid]);
            if ($s->rowCount() !== 1) self::fail($pdo, 'You need ' . $times * self::OIL_CHUNKS . ' Fish Chunks for that.', 409);
            $name = self::givePart($pdo, $pid, 'oil', 1, $times);
            if ($name === null) self::fail($pdo, 'You can\'t carry any more Plain Fish Oil. Use some up first.');
            return ['got' => [['name' => $name, 'qty' => $times, 'grade' => 1, 'special' => false]],
                    'message' => 'Rendered ' . $times * self::OIL_CHUNKS . ' Fish Chunks'];
        });
    }

    /** Chop fish into chunks, their part, and now and then a special bait. All of them or none. */
    public static function chop(array $player, array $fishIds): array {
        $pid = (int)$player['id'];
        self::requireTable($pid);
        $ids = array_values(array_unique(array_filter(array_map('intval', $fishIds), fn($i) => $i > 0)));
        if (!$ids) json_error('Choose a fish first.');
        if (count($ids) > self::MAX_CHOP) json_error('Chop at most ' . self::MAX_CHOP . ' fish at once.');

        $res = self::withQuests($pid, 'chop', self::transact(function (\PDO $pdo) use ($pid, $ids) {
            $in = implode(',', $ids);
            $s = $pdo->prepare("
                SELECT pf.id, pf.fish_species_id, pf.weight, pf.rarity_id, fs.min_weight, fs.max_weight, fs.craft_part, sp.water_type_id
                FROM player_fish pf
                JOIN fish_species fs ON fs.id = pf.fish_species_id
                LEFT JOIN fishing_spots sp ON sp.id = pf.spot_id
                WHERE pf.id IN ($in) AND pf.player_id = :p AND pf.status = 'held'
            ");
            $s->execute([':p' => $pid]);
            $fish = $s->fetchAll();
            // Claimed before anything is given, so two requests can't both be paid.
            $s = $pdo->prepare("UPDATE player_fish SET status = 'sold' WHERE id IN ($in) AND player_id = :p AND status = 'held'");
            $s->execute([':p' => $pid]);
            if (count($fish) !== count($ids) || $s->rowCount() !== count($ids)) {
                self::fail($pdo, 'Some of those fish are no longer in your inventory.', 409);
            }

            $bait = [];
            $parts = [];
            foreach ($fish as $f) {
                $bait['Fish Chunks'] = ($bait['Fish Chunks'] ?? 0) + self::chunksFrom($f);
                if ($n = self::partCount($f)) {
                    $k = $f['craft_part'] . ':' . self::gradeOf($f);
                    $parts[$k] = ($parts[$k] ?? 0) + $n;
                }
                $special = Butcher::rollSpecial((int)$f['rarity_id'], $f['water_type_id'] ? (int)$f['water_type_id'] : null);
                if ($special) $bait[$special] = ($bait[$special] ?? 0) + 1;
            }

            $got = [];
            foreach ($bait as $name => $qty) {
                if (!self::giveBait($pdo, $pid, $name, $qty)) self::fail($pdo, 'You can carry at most ' . MAX_BAIT_STACK . " {$name}. Use some up first.");
                $got[] = ['name' => $name, 'qty' => $qty, 'grade' => 0, 'special' => $name !== 'Fish Chunks'];
            }
            foreach ($parts as $k => $qty) {
                [$key, $grade] = explode(':', $k);
                $name = self::givePart($pdo, $pid, $key, (int)$grade, $qty);
                if ($name === null) self::fail($pdo, "You can't carry any more of the parts from these fish. Use some up first.");
                $got[] = ['name' => $name, 'qty' => $qty, 'grade' => (int)$grade, 'special' => false];
            }
            return ['got' => $got, 'species' => array_column($fish, 'fish_species_id'),
                    'message' => count($fish) === 1 ? 'Chopped 1 fish' : 'Chopped ' . count($fish) . ' fish'];
        }), count($ids));
        $res['note'] = Lore::onChop($pid, $res['species']);
        unset($res['species']);
        return $res;
    }

    // ═══════════════════════════════════════
    // MAKING
    // ═══════════════════════════════════════

    /**
     * Mix three parts. $mix = ['base' => 'chunks', 'binder' => 'oil:2', ...]
     * (the number is the grade). A recipe that needs better parts is refused
     * and uses nothing; any other mix that isn't a recipe becomes Mush.
     */
    public static function make(array $player, array $mix): array {
        $pid = (int)$player['id'];
        self::requireTable($pid);

        $keys = [];
        $grades = [];
        foreach (self::SLOTS as $slot) {
            [$key, $grade] = array_pad(explode(':', (string)($mix[$slot] ?? ''), 2), 2, '0');
            $item = self::ITEMS[$key] ?? null;
            if (!$item || $item['slot'] !== $slot) json_error('Fill all three slots first.');
            $grade = (int)$grade;
            if (!empty($item['graded']) ? !isset(self::GRADES[$grade]) : $grade !== 0) json_error('Fill all three slots first.');
            $keys[] = $key;
            $grades[] = $grade;
        }
        $graded = array_filter($grades);
        $grade  = $graded ? min($graded) : 1;

        $recipeId = null;
        foreach (self::RECIPES as $id => $r) if ($r['mix'] === $keys) $recipeId = $id;
        $recipe = $recipeId ? self::RECIPES[$recipeId] : null;
        $result = $recipe ? self::result($recipe, $grade) : ['type' => 'bait', 'name' => 'Mush', 'qty' => self::MUSH_AMOUNT];

        return self::withQuests($pid, 'make', self::transact(function (\PDO $pdo) use ($pid, $keys, $grades, $recipeId, $recipe, $result) {
            // Taken first: "needs better parts" is only for someone holding them.
            foreach ($keys as $n => $key) self::take($pdo, $pid, $key, $grades[$n]);
            if (!$result) self::fail($pdo, 'These belong together, but the parts aren\'t good enough. Try better ones. Nothing was used up.', 409);

            if ($result['type'] === 'bait') {
                if (!self::giveBait($pdo, $pid, $result['name'], $result['qty'])) {
                    self::fail($pdo, 'You can carry at most ' . MAX_BAIT_STACK . " {$result['name']}. Use some up first.");
                }
            } else {
                $s = $pdo->prepare('
                    INSERT INTO player_buff_items (player_id, buff_item_id, quantity)
                    SELECT :p, id, 1 FROM buff_items WHERE name = :n
                    ON DUPLICATE KEY UPDATE quantity = player_buff_items.quantity + 1
                ');
                $s->execute([':p' => $pid, ':n' => $result['name']]);
                if ($s->rowCount() < 1) throw new \RuntimeException("Buff item missing: {$result['name']}");
            }

            $new = false;
            if ($recipe && empty($recipe['starter'])) {
                $s = $pdo->prepare('INSERT IGNORE INTO player_recipes (player_id, recipe) VALUES (:p, :r)');
                $s->execute([':p' => $pid, ':r' => $recipeId]);
                $new = $s->rowCount() === 1;
            }
            $what = ($result['qty'] > 1 ? $result['qty'] . ' ' : '') . $result['name'];
            return [
                'made' => $what, 'worked' => (bool)$recipe, 'discovered' => $new,
                'clue' => $recipe ? '' : self::clue($pid, $keys),
                'message' => $recipe ? ($new ? "New recipe! You made {$what}." : "Made {$what}") : "That turned into {$what}.",
            ];
        }), $recipe ? 1 : 0);
    }

    /** Count this for quests; a finished one is told in the same message. */
    private static function withQuests(int $pid, string $type, array $res, int $n): array {
        if ($n < 1) return $res;
        try {
            foreach (Quest::trackCraft($pid, $type, $n) as $msg) $res['message'] .= '. ' . trim($msg);
        } catch (\Throwable $e) { error_log('Quest craft error: ' . $e->getMessage()); }
        return $res;
    }

    /** A hint after a wrong mix. Recipes they already know don't count: that would send them round in circles. */
    private static function clue(int $pid, array $keys): string {
        $known = self::knownRecipes($pid);
        foreach (self::RECIPES as $id => $r) {
            if (!isset($known[$id]) && count(array_intersect_assoc($r['mix'], $keys)) === 2) {
                return 'Two of those belong together in a recipe you haven\'t found.';
            }
        }
        return 'No two of those lead to anything new.';
    }

    // ═══════════════════════════════════════
    // FINDING PARTS
    // ═══════════════════════════════════════

    /** Maybe a part came up with this catch. Returns its name, or null. */
    public static function rollCatchFind(array $player, ?int $waterTypeId): ?string {
        return self::rollFind($player, self::WATER_FINDS[$waterTypeId ?? 0] ?? []);
    }

    /** Maybe a part turned up while gathering this bait. Returns its name, or null. */
    public static function rollGatherFind(int $playerId, string $baitName): ?string {
        $s = db()->prepare('SELECT id, is_admin FROM players WHERE id = :p');
        $s->execute([':p' => $playerId]);
        $player = $s->fetch();
        return $player ? self::rollFind($player, self::GATHER_FINDS[$baitName] ?? []) : null;
    }

    /** A part dug up at a gathering spot, inside the caller's transaction. Returns its name, or null when they can't carry more. */
    public static function giveFoundPart(\PDO $pdo, int $pid, string $key): ?string {
        return self::givePart($pdo, $pid, $key, 0, 1);
    }

    /** How many of a found part this player has. */
    public static function partHave(int $pid, string $key): int {
        $s = db()->prepare('SELECT COALESCE(SUM(pp.quantity), 0) FROM player_parts pp JOIN craft_parts p ON p.id = pp.part_id WHERE pp.player_id = :p AND p.pkey = :k AND pp.grade = 0');
        $s->execute([':p' => $pid, ':k' => $key]);
        return (int)$s->fetchColumn();
    }

    private static function rollFind(array $player, array $options): ?string {
        if (!$options || !self::availableTo($player) || random_int(1, 100) > self::FIND_PCT) return null;
        return self::givePart(db(), (int)$player['id'], $options[array_rand($options)], 0, 1);
    }

    // ═══════════════════════════════════════
    // HELPERS
    // ═══════════════════════════════════════

    /** Recipe ids this player knows, as keys. */
    private static function knownRecipes(int $pid): array {
        $s = db()->prepare('SELECT recipe FROM player_recipes WHERE player_id = :p');
        $s->execute([':p' => $pid]);
        $known = array_flip($s->fetchAll(PDO::FETCH_COLUMN));
        foreach (self::RECIPES as $id => $r) if (!empty($r['starter'])) $known[$id] = true;
        return $known;
    }

    /** What a recipe gives at a grade, or null if that grade isn't good enough. */
    private static function result(array $recipe, int $grade): ?array {
        $v = $recipe[isset($recipe['buff']) ? 'buff' : 'amount'][$grade - 1];
        if ($v === null) return null;
        return isset($recipe['buff']) ? ['type' => 'buff', 'name' => $v, 'qty' => 1]
                                      : ['type' => 'bait', 'name' => $recipe['bait'], 'qty' => $v];
    }

    /** For the page: what a known recipe gives at each grade. */
    private static function results(array $recipe): array {
        static $about = null;
        if ($about === null) {
            $about = [];
            foreach (db()->query('SELECT name, description, duration_mins FROM buff_items')->fetchAll() as $b) {
                $about[$b['name']] = ['about' => strtok((string)$b['description'], '.') . '.', 'mins' => (int)$b['duration_mins']];
            }
            foreach (db()->query('SELECT name, description FROM bait_types')->fetchAll() as $b) {
                $about[$b['name']] = ['about' => (string)$b['description'], 'mins' => null];
            }
        }
        $out = [];
        foreach (self::GRADES as $g => $_) {
            $r = self::result($recipe, $g);
            $out[$g] = $r ? $r + ($about[$r['name']] ?? ['about' => '', 'mins' => null]) : null;
        }
        return $out;
    }

    /** Use up one slot's worth of an item, or stop with a message. */
    private static function take(\PDO $pdo, int $pid, string $key, int $grade): void {
        $item = self::ITEMS[$key];
        $need = $item['need'] ?? 1;
        if (isset($item['bait'])) {
            $s = $pdo->prepare('
                UPDATE player_bait SET quantity = quantity - :q
                WHERE player_id = :p AND quantity >= :q2 AND bait_id = (SELECT id FROM bait_types WHERE name = :n LIMIT 1)
            ');
            $s->execute([':q' => $need, ':q2' => $need, ':p' => $pid, ':n' => $item['bait']]);
        } else {
            $s = $pdo->prepare('
                UPDATE player_parts SET quantity = quantity - :q
                WHERE player_id = :p AND grade = :g AND quantity >= :q2 AND part_id = (SELECT id FROM craft_parts WHERE pkey = :k)
            ');
            $s->execute([':q' => $need, ':q2' => $need, ':p' => $pid, ':g' => $grade, ':k' => $key]);
        }
        if ($s->rowCount() !== 1) self::fail($pdo, 'You don\'t have all of those parts any more.', 409);
    }

    /** False if it would pass the carrying limit. */
    private static function giveBait(\PDO $pdo, int $pid, string $name, int $qty): bool {
        $s = $pdo->prepare('SELECT id FROM bait_types WHERE name = :n');
        $s->execute([':n' => $name]);
        $baitId = $s->fetchColumn();
        if (!$baitId) throw new \RuntimeException("Bait missing: {$name}");
        $s = $pdo->prepare('SELECT quantity FROM player_bait WHERE player_id = :p AND bait_id = :b FOR UPDATE');
        $s->execute([':p' => $pid, ':b' => $baitId]);
        if ((int)$s->fetchColumn() + $qty > MAX_BAIT_STACK) return false;
        $pdo->prepare('INSERT INTO player_bait (player_id, bait_id, quantity) VALUES (:p, :b, :q) ON DUPLICATE KEY UPDATE quantity = quantity + VALUES(quantity)')
            ->execute([':p' => $pid, ':b' => $baitId, ':q' => $qty]);
        return true;
    }

    /** The part's name, or null if they can't carry more. */
    private static function givePart(\PDO $pdo, int $pid, string $key, int $grade, int $qty): ?string {
        $s = $pdo->prepare('
            SELECT p.id, p.name, COALESCE(pp.quantity, 0) AS have
            FROM craft_parts p LEFT JOIN player_parts pp ON pp.part_id = p.id AND pp.player_id = :p AND pp.grade = :g
            WHERE p.pkey = :k
        ');
        $s->execute([':p' => $pid, ':g' => $grade, ':k' => $key]);
        $part = $s->fetch();
        if (!$part) throw new \RuntimeException("Part missing: {$key}");
        if ((int)$part['have'] + $qty > self::MAX_STACK) return null;
        $pdo->prepare('INSERT INTO player_parts (player_id, part_id, grade, quantity) VALUES (:p, :i, :g, :q) ON DUPLICATE KEY UPDATE quantity = quantity + VALUES(quantity)')
            ->execute([':p' => $pid, ':i' => $part['id'], ':g' => $grade, ':q' => $qty]);
        return $part['name'];
    }

    /** All or nothing; runs again when another request got in the way (as in Market). */
    private static function transact(callable $fn): array {
        $pdo = db();
        for ($try = 1; ; $try++) {
            $pdo->beginTransaction();
            try {
                $result = $fn($pdo);
                $pdo->commit();
                return $result;
            } catch (\Throwable $e) {
                if ($pdo->inTransaction()) $pdo->rollBack();
                $code = $e instanceof \PDOException ? (int)($e->errorInfo[1] ?? 0) : 0;
                if ($try >= 4 || !in_array($code, [1020, 1205, 1213], true)) throw $e;
                usleep(random_int(5000, 40000));
            }
        }
    }

    private static function fail(\PDO $pdo, string $msg, int $status = 400): void {
        if ($pdo->inTransaction()) $pdo->rollBack();
        json_error($msg, $status);
    }
}
