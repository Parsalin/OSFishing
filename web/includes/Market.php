<?php
/**
 * Market.php - player Markets (rules and prices: docs/MARKET.md)
 *
 * A player stocks one market from their inventory on the website. Listing
 * something takes it out of the inventory: bait and buffs are moved into the
 * listing, a fish gets status 'market'. The in-world prim only marks where the
 * market is; every trade is made from the buyer's own logged-in panel.
 *
 * Prices are the game's. The client never sends one, only the total it showed,
 * so a price that changed meanwhile is refused instead of charged.
 */

require_once __DIR__ . '/bootstrap.php';
require_once __DIR__ . '/Grid.php';
require_once __DIR__ . '/FishInventory.php';

class Market
{
    /**
     * Off: only admins can use markets, and the system still buys fish at
     * full value. Turn on in the release that has the market prim, the HUD
     * that opens it, the shop's +50% prices and the new recipes.
     */
    const LIVE = false;

    const PRICE_MODS   = [-10, 0, 10];
    const MAX_LISTINGS = 100;
    const MAX_LOTS     = 100;   // per listing change or purchase
    const MAX_PRIMS    = 10;    // in-world locations per market
    const VISIT_SEC    = 90;    // a visit lasts this long unless the HUD renews it (every 30 s)
    const PRIM_SEEN_MIN = 70;   // prims check in every 30 min; silent this long = gone
    const STALE_DAYS   = 7;     // a prim silent this long is not shown

    // type => [inventory table, its item column, item table]. Only found parts
    // have a market price, and those are always grade 0 (the default).
    const STOCK = [
        'bait' => ['player_bait', 'bait_id', 'bait_types'],
        'buff' => ['player_buff_items', 'buff_item_id', 'buff_items'],
        'part' => ['player_parts', 'part_id', 'craft_parts'],
    ];

    // ═══════════════════════════════════════
    // ACCESS
    // ═══════════════════════════════════════

    public static function live(): bool {
        return defined('MARKET_LIVE') ? (bool)MARKET_LIVE : self::LIVE;   // tests define MARKET_LIVE
    }

    public static function availableTo(array $player): bool {
        return self::live() || (int)$player['is_admin'] === 1;
    }

    public static function requireAccess(array $player): void {
        if (!self::availableTo($player)) json_error('Markets are not open yet.', 403);
    }

    // ═══════════════════════════════════════
    // PRICES
    // ═══════════════════════════════════════

    /** What the system pays for a fish worth $value: half once markets are live. */
    public static function systemFishPrice(int $value): int {
        return self::live() ? max(1, intdiv($value, 2)) : $value;
    }

    /** Points for one lot at the seller's -10 / 0 / +10 %. */
    public static function price(int $base, int $mod): int {
        return max(1, (int)round($base * (100 + $mod) / 100));
    }

    // ═══════════════════════════════════════
    // MY MARKET
    // ═══════════════════════════════════════

    /** The owner's page: the market, its listings, what they can add, sales. */
    public static function mine(array $player): array {
        $pid = (int)$player['id'];
        $market = self::byPlayer($pid);
        return [
            'market'    => $market,
            'listings'  => $market ? self::listings((int)$market['id']) : [],
            'locations' => $market ? self::locations((int)$market['id']) : [],
            'inventory' => self::sellable($pid),
            'sales'     => self::sales($pid),
            'points'    => (int)$player['fishing_points'],
        ];
    }

    /** Open a market (first time) or change its name / open sign. */
    public static function save(array $player, ?string $name, ?bool $open): array {
        $pid = (int)$player['id'];
        $market = self::byPlayer($pid);
        if ($name !== null) {
            $name = trim(preg_replace('/[\x00-\x1F\x7F|]+/u', ' ', $name) ?? '');
            if ($name === '' || mb_strlen($name) > 64) json_error('Give your market a name of up to 64 characters.');
        }
        if (!$market) {
            if ($name === null) json_error('Give your market a name.');
            db()->prepare('INSERT IGNORE INTO markets (player_id, name) VALUES (:pid, :n)')
                ->execute([':pid' => $pid, ':n' => $name]);
            return ['message' => 'Your market is open!'];
        }
        db()->prepare('UPDATE markets SET name = :n, is_open = :o WHERE id = :id')->execute([
            ':n'  => $name ?? $market['name'],
            ':o'  => $open === null ? (int)$market['is_open'] : (int)$open,
            ':id' => $market['id'],
        ]);
        return ['message' => $open === null ? 'Market renamed' : ($open ? 'Market opened' : 'Market closed')];
    }

    /** Put something from the player's inventory on sale. Adding more of a listed item tops it up. */
    public static function addListing(array $player, string $type, int $itemId, int $lots, int $mod): array {
        self::checkLots($lots);
        self::checkMod($mod);
        $pid = (int)$player['id'];
        $market = self::byPlayer($pid);
        if (!$market) json_error('Open your market first.');
        $mid = (int)$market['id'];

        return self::transact(function (\PDO $pdo) use ($pid, $mid, $type, $itemId, $lots, $mod) {
            // One change to a market at a time, so the listing cap holds.
            $pdo->prepare('SELECT id FROM markets WHERE id = :id FOR UPDATE')->execute([':id' => $mid]);

            if ($type === 'fish') {
                $s = $pdo->prepare("UPDATE player_fish SET status = 'market' WHERE id = :id AND player_id = :pid AND status = 'held'");
                $s->execute([':id' => $itemId, ':pid' => $pid]);
                if ($s->rowCount() !== 1) self::fail($pdo, 'That fish is not in your inventory.');
                $qty = 1;
            } else {
                $item = self::item($pdo, $type, $itemId);
                if (!$item) self::fail($pdo, "That can't be sold on a market.");
                $qty = $lots * $item['lot'];
                if (!self::take($pdo, $type, $pid, $itemId, $qty)) self::fail($pdo, "You don't have {$qty} {$item['name']}.");
            }

            $s = $pdo->prepare('SELECT quantity FROM market_listings WHERE market_id = :m AND item_type = :t AND item_id = :i FOR UPDATE');
            $s->execute([':m' => $mid, ':t' => $type, ':i' => $itemId]);
            $have = $s->fetchColumn();
            if ($have === false) {
                $c = $pdo->prepare('SELECT COUNT(*) FROM market_listings WHERE market_id = :m');
                $c->execute([':m' => $mid]);
                if ((int)$c->fetchColumn() >= self::MAX_LISTINGS) {
                    self::fail($pdo, 'Your market is full (' . self::MAX_LISTINGS . ' listings).');
                }
            }
            if ($type !== 'fish' && (int)$have + $qty > self::stallMax($type, $item)) {
                // The owner must always be able to take a listing back.
                self::fail($pdo, 'One listing can hold at most ' . self::stallMax($type, $item) . '.');
            }
            $pdo->prepare('
                INSERT INTO market_listings (market_id, item_type, item_id, quantity, price_mod)
                VALUES (:m, :t, :i, :q, :p)
                ON DUPLICATE KEY UPDATE quantity = quantity + VALUES(quantity), price_mod = VALUES(price_mod)
            ')->execute([':m' => $mid, ':t' => $type, ':i' => $itemId, ':q' => $qty, ':p' => $mod]);
            return ['message' => 'Added to your market'];
        });
    }

    public static function setPriceMod(array $player, int $listingId, int $mod): array {
        self::checkMod($mod);
        $s = db()->prepare('
            UPDATE market_listings l JOIN markets m ON m.id = l.market_id
            SET l.price_mod = :p WHERE l.id = :id AND m.player_id = :pid
        ');
        $s->execute([':p' => $mod, ':id' => $listingId, ':pid' => $player['id']]);
        return ['message' => $mod === 0 ? 'Normal price' : ($mod > 0 ? 'Price raised 10%' : 'On sale: 10% off')];
    }

    /** Take a whole listing back into the owner's inventory. */
    public static function removeListing(array $player, int $listingId): array {
        $pid = (int)$player['id'];
        return self::transact(function (\PDO $pdo) use ($pid, $listingId) {
            $l = self::lockListing($pdo, $listingId);
            if (!$l || (int)$l['seller_id'] !== $pid) self::fail($pdo, 'Listing not found.', 404);
            $itemId = (int)$l['item_id'];
            if ($l['item_type'] === 'fish') {
                $pdo->prepare("UPDATE player_fish SET status = 'held' WHERE id = :id AND player_id = :pid AND status = 'market'")
                    ->execute([':id' => $itemId, ':pid' => $pid]);
            } elseif (!self::give($pdo, $l['item_type'], $pid, $itemId, (int)$l['quantity'])) {
                self::fail($pdo, 'You can carry at most ' . MAX_BAIT_STACK . ' of that. Use some up first.');
            }
            $pdo->prepare('DELETE FROM market_listings WHERE id = :id')->execute([':id' => $listingId]);
            return ['message' => 'Back in your inventory'];
        });
    }

    // ═══════════════════════════════════════
    // VISITING AND BUYING
    // ═══════════════════════════════════════

    /** Open markets, for browsing. */
    public static function directory(): array {
        // Before launch only admins' markets can exist, and only admins see this.
        $rows = db()->query('
            SELECT m.id, m.name, p.display_name AS owner_name,
                   (SELECT COUNT(*) FROM market_listings l WHERE l.market_id = m.id) AS listing_count
            FROM markets m JOIN players p ON p.id = m.player_id
            WHERE m.is_open = 1 AND p.is_banned = 0
            HAVING listing_count > 0
            ORDER BY m.name
        ')->fetchAll();
        foreach ($rows as &$r) $r['locations'] = self::locations((int)$r['id']);
        return ['markets' => $rows];
    }

    public static function view(array $player, int $marketId): array {
        $s = db()->prepare('
            SELECT m.id, m.player_id, m.name, m.is_open, p.display_name AS owner_name, p.is_banned
            FROM markets m JOIN players p ON p.id = m.player_id WHERE m.id = :id
        ');
        $s->execute([':id' => $marketId]);
        $m = $s->fetch();
        $mine = $m && (int)$m['player_id'] === (int)$player['id'];
        if (!$m || (int)$m['is_banned']) json_error('Market not found.', 404);
        $blocked = $mine ? 'This is your own market.'
            : (!(int)$m['is_open'] ? 'This market is closed right now.'
            : (!self::isVisiting($player, $marketId) ? 'You\'re not at this market. Go there and touch it to shop.' : ''));
        return [
            'market'    => ['id' => (int)$m['id'], 'name' => $m['name'], 'owner_name' => $m['owner_name'], 'is_open' => (int)$m['is_open']],
            'mine'      => $mine,
            'blocked'   => $blocked,
            // A copied link shows no stock to someone who isn't there.
            'listings'  => $mine || $blocked === '' ? self::listings($marketId) : [],
            'locations' => self::locations($marketId),
            'points'    => (int)$player['fishing_points'],
        ];
    }

    /**
     * Buy $lots lots of a listing. $expected is the total the buyer was shown.
     * Everything moves in one transaction with the listing locked.
     */
    public static function buy(array $player, int $listingId, int $lots, int $expected): array {
        self::checkLots($lots);
        $pid = (int)$player['id'];
        return self::transact(function (\PDO $pdo) use ($player, $pid, $listingId, $lots, $expected) {
            $l = self::lockListing($pdo, $listingId);
            if (!$l || (int)$l['is_banned']) self::fail($pdo, 'That was just sold or taken off the market.', 409);
            $seller = (int)$l['seller_id'];
            $type   = $l['item_type'];
            $itemId = (int)$l['item_id'];
            if ($seller === $pid) self::fail($pdo, "You can't buy from your own market.");
            if (!(int)$l['is_open']) self::fail($pdo, 'This market is closed right now.');
            if (!self::isVisiting($player, (int)$l['market_id'])) {
                self::fail($pdo, 'You\'re not at this market. Go there and touch it to shop.', 403);
            }

            $item = self::item($pdo, $type, $itemId);
            if (!$item) self::fail($pdo, 'That is no longer for sale.');
            $qty = $lots * $item['lot'];
            if ($qty > (int)$l['quantity']) self::fail($pdo, 'Not that many left.', 409);
            $total = self::price($item['base'], (int)$l['price_mod']) * $lots;
            if ($total !== $expected) self::fail($pdo, "The price changed to {$total} points. Check it and try again.", 409);

            // Both accounts locked in id order: two players buying from each
            // other at once can't deadlock. Points only move; none are made,
            // so total_points_earned stays as it was.
            $s = $pdo->prepare('SELECT id FROM players WHERE id IN (:a, :b) ORDER BY id FOR UPDATE');
            $s->execute([':a' => $pid, ':b' => $seller]);
            $s->fetchAll();
            $s = $pdo->prepare('UPDATE players SET fishing_points = fishing_points - :t WHERE id = :id AND fishing_points >= :t2');
            $s->execute([':t' => $total, ':t2' => $total, ':id' => $pid]);
            if ($s->rowCount() !== 1) self::fail($pdo, "You need {$total} points.");
            $pdo->prepare('UPDATE players SET fishing_points = fishing_points + :t WHERE id = :id')
                ->execute([':t' => $total, ':id' => $seller]);

            if ($type === 'fish') {
                $s = $pdo->prepare("
                    UPDATE player_fish SET player_id = :pid, status = 'held', traded = 1
                    WHERE id = :id AND player_id = :seller AND status = 'market'
                ");
                $s->execute([':pid' => $pid, ':id' => $itemId, ':seller' => $seller]);
                if ($s->rowCount() !== 1) self::fail($pdo, 'That fish is no longer for sale.', 409);
            } elseif (!self::give($pdo, $type, $pid, $itemId, $qty)) {
                self::fail($pdo, 'You can carry at most ' . MAX_BAIT_STACK . " {$item['name']}.");
            }

            if ($qty === (int)$l['quantity']) {
                $pdo->prepare('DELETE FROM market_listings WHERE id = :id')->execute([':id' => $listingId]);
            } else {
                $pdo->prepare('UPDATE market_listings SET quantity = quantity - :q WHERE id = :id')
                    ->execute([':q' => $qty, ':id' => $listingId]);
            }
            $pdo->prepare('
                INSERT INTO market_sales (market_id, seller_id, buyer_id, item_type, item_id, item_name, quantity, points)
                VALUES (:m, :s, :b, :t, :i, :n, :q, :p)
            ')->execute([':m' => $l['market_id'], ':s' => $seller, ':b' => $pid, ':t' => $type,
                         ':i' => $itemId, ':n' => $item['name'], ':q' => $qty, ':p' => $total]);

            $what = $qty > 1 ? "{$qty} {$item['name']}" : $item['name'];
            return ['message' => "Bought {$what} for {$total} points", 'points_spent' => $total];
        });
    }

    // ═══════════════════════════════════════
    // IN-WORLD
    // ═══════════════════════════════════════

    /**
     * What the in-world screen (public/market.html) shows. No login: a media
     * prim is one address for everyone looking at it, so it only displays.
     * $key comes from the prim's last check-in and is replaced at every one,
     * so an address copied off the screen stops working soon after.
     */
    public static function shopfront(int $marketId, string $key): array {
        if (!preg_match('/^[0-9a-f]{32}$/', $key)) json_error('Visit this market in-world.', 403);
        $s = db()->prepare('
            SELECT m.name, m.is_open, p.display_name AS owner_name, p.is_admin, p.is_banned
            FROM markets m JOIN players p ON p.id = m.player_id
            WHERE m.id = :id AND EXISTS (
                SELECT 1 FROM market_locations l
                WHERE l.market_id = m.id AND :k IN (l.screen_key, l.screen_prev)
                  AND l.last_seen > UTC_TIMESTAMP() - INTERVAL ' . self::PRIM_SEEN_MIN . ' MINUTE)
        ');
        $s->execute([':id' => $marketId, ':k' => $key]);
        $m = $s->fetch();
        // Before launch only admins' markets are shown.
        if (!$m || (int)$m['is_banned'] || !self::availableTo($m)) json_error('Market not found.', 404);
        return [
            'name' => $m['name'], 'owner_name' => $m['owner_name'], 'is_open' => (int)$m['is_open'],
            'listings' => (int)$m['is_open'] ? self::listings($marketId) : [],
        ];
    }

    /**
     * The market prim says where it is, on rez and as a heartbeat. The sim's
     * own headers name the prim, its owner and its region; the body doesn't.
     */
    public static function registerPrim(string $gridName, array $data): array {
        $owner = strtolower((string)($_SERVER['HTTP_X_SECONDLIFE_OWNER_KEY'] ?? ''));
        $prim  = strtolower((string)($_SERVER['HTTP_X_SECONDLIFE_OBJECT_KEY'] ?? ''));
        $region = self::headerRegion();
        if ($owner === '' || $region === '' || !preg_match('/^[0-9a-f-]{36}$/', $prim)) json_error('not_from_a_sim', 401);

        $s = db()->prepare('SELECT * FROM players WHERE id = (SELECT pu.player_id FROM player_uuids pu WHERE pu.uuid = :u)');
        $s->execute([':u' => $owner]);
        $player = $s->fetch();
        if (!$player || !empty($player['is_banned'])) json_error('You need an OSFishing account to place a market.', 403);
        self::requireAccess($player);
        $market = self::byPlayer((int)$player['id']);
        if (!$market) {
            // First stall: open the market here, so setting up never needs the
            // website. The owner can rename it on the page a touch opens.
            $who = trim(preg_replace('/[\x00-\x1F\x7F|]+/u', ' ', (string)$player['display_name']) ?? '');
            self::save($player, mb_substr($who === '' ? 'My Market' : $who . "'s Market", 0, 64), null);
            $market = self::byPlayer((int)$player['id']);
        }

        $s = db()->prepare('SELECT COUNT(*) FROM market_locations WHERE market_id = :m AND prim_uuid <> :p AND last_seen > UTC_TIMESTAMP() - INTERVAL ' . self::STALE_DAYS . ' DAY');
        $s->execute([':m' => $market['id'], ':p' => $prim]);
        if ((int)$s->fetchColumn() >= self::MAX_PRIMS) json_error('You already have ' . self::MAX_PRIMS . ' markets placed. Remove one first.');

        $key = bin2hex(random_bytes(16));
        db()->prepare('
            INSERT INTO market_locations (market_id, prim_uuid, region_name, grid_name, region_x, region_y, pos_x, pos_y, pos_z, screen_key)
            VALUES (:m, :p, :r, :g, :rx, :ry, :x, :y, :z, :k)
            ON DUPLICATE KEY UPDATE market_id = VALUES(market_id), region_name = VALUES(region_name), grid_name = VALUES(grid_name),
                region_x = VALUES(region_x), region_y = VALUES(region_y),
                pos_x = VALUES(pos_x), pos_y = VALUES(pos_y), pos_z = VALUES(pos_z), last_seen = UTC_TIMESTAMP(),
                screen_prev = screen_key, screen_key = VALUES(screen_key)
        ')->execute([
            ':m' => $market['id'], ':p' => $prim, ':r' => $region, ':g' => $gridName, ':k' => $key,
            ':rx' => isset($data['region_x']) ? (int)$data['region_x'] : null,
            ':ry' => isset($data['region_y']) ? (int)$data['region_y'] : null,
            ':x' => (float)($data['pos_x'] ?? 0), ':y' => (float)($data['pos_y'] ?? 0), ':z' => (float)($data['pos_z'] ?? 0),
        ]);
        return ['market_id' => (int)$market['id'], 'name' => $market['name'], 'screen_key' => $key];
    }

    // ── Presence ──
    // The shopper's HUD and the market must be in the same region of the same
    // grid. A visit starts with a touch, the HUD renews it while the market
    // page is open, and it ends when the HUD reports from anywhere else, or
    // on its own after VISIT_SEC of silence (HUD taken off, logged out).

    /**
     * A player touched a market: their HUD (signed request) says so, and the
     * sim's region header shows they are really in its region. $gridName is
     * the grid the HUD is on now, not the one it was paired on: a hypergrid
     * visitor keeps their pairing.
     */
    public static function visit(array $player, int $marketId, string $gridName): array {
        self::requireAccess($player);
        Grid::requireApproved($gridName, 'Trading');
        $region = self::headerRegion();
        $s = db()->prepare('
            SELECT 1 FROM market_locations
            WHERE market_id = :m AND region_name = :r AND ' . Grid::sameGridSql('grid_name', ':gi') . '
              AND last_seen > UTC_TIMESTAMP() - INTERVAL ' . self::PRIM_SEEN_MIN . ' MINUTE
            LIMIT 1
        ');
        $s->execute([':m' => $marketId, ':r' => $region, ':gi' => Grid::identityOf($gridName)]);
        if (!$s->fetchColumn()) {
            db()->prepare('DELETE FROM market_visits WHERE player_id = :p')->execute([':p' => $player['id']]);
            json_error('You left the market.', 403);
        }
        db()->prepare('
            INSERT INTO market_visits (player_id, market_id, region_name) VALUES (:p, :m, :r)
            ON DUPLICATE KEY UPDATE market_id = VALUES(market_id), region_name = VALUES(region_name), visited_at = UTC_TIMESTAMP()
        ')->execute([':p' => $player['id'], ':m' => $marketId, ':r' => $region]);
        return ['market_id' => $marketId];
    }

    /** Every signed HUD request passes here: one from another region ends a visit. */
    public static function endVisitElsewhere(int $playerId): void {
        db()->prepare('DELETE FROM market_visits WHERE player_id = :p AND region_name <> :r')
            ->execute([':p' => $playerId, ':r' => self::headerRegion()]);
    }

    // ═══════════════════════════════════════
    // HELPERS
    // ═══════════════════════════════════════

    private static function byPlayer(int $playerId): ?array {
        $s = db()->prepare('SELECT * FROM markets WHERE player_id = :p');
        $s->execute([':p' => $playerId]);
        return $s->fetch() ?: null;
    }

    private static function isVisiting(array $player, int $marketId): bool {
        $s = db()->prepare('
            SELECT 1 FROM market_visits
            WHERE player_id = :p AND market_id = :m AND visited_at > UTC_TIMESTAMP() - INTERVAL ' . self::VISIT_SEC . ' SECOND
        ');
        $s->execute([':p' => $player['id'], ':m' => $marketId]);
        return (bool)$s->fetchColumn();
    }

    /** "Region Name (1000, 1000)" → "Region Name" */
    private static function headerRegion(): string {
        return trim((string)preg_replace('/\s*\(\d+,\s*\d+\)\s*$/', '', (string)($_SERVER['HTTP_X_SECONDLIFE_REGION'] ?? '')));
    }

    private static function checkLots(int $lots): void {
        if ($lots < 1 || $lots > self::MAX_LOTS) json_error('Choose 1 to ' . self::MAX_LOTS . '.');
    }

    private static function checkMod(int $mod): void {
        if (!in_array($mod, self::PRICE_MODS, true)) json_error('The price can only be normal, 10% lower or 10% higher.');
    }

    /**
     * Run $fn in a transaction; anything thrown rolls it back. When another
     * trade got in the way (1020 row changed since read, 1205 lock wait,
     * 1213 deadlock) nothing has happened yet, so it simply runs again.
     */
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

    private static function lockListing(\PDO $pdo, int $listingId): ?array {
        $s = $pdo->prepare('
            SELECT l.*, m.player_id AS seller_id, m.is_open, p.is_banned
            FROM market_listings l
            JOIN markets m ON m.id = l.market_id
            JOIN players p ON p.id = m.player_id
            WHERE l.id = :id
        ');
        // Lock the listing alone, then read it with its market: the seller's
        // account row is locked later, in id order with the buyer's.
        $lock = $pdo->prepare('SELECT id FROM market_listings WHERE id = :id FOR UPDATE');
        $lock->execute([':id' => $listingId]);
        if (!$lock->fetchColumn()) return null;
        $s->execute([':id' => $listingId]);
        return $s->fetch() ?: null;
    }

    /** ['name', 'lot', 'base' (points per lot)], or null if it can't be traded. */
    private static function item(\PDO $pdo, string $type, int $itemId): ?array {
        if ($type === 'fish') {
            $s = $pdo->prepare('
                SELECT pf.weight, fs.name, fs.base_points, fs.min_weight
                FROM player_fish pf JOIN fish_species fs ON fs.id = pf.fish_species_id WHERE pf.id = :id
            ');
            $s->execute([':id' => $itemId]);
            $f = $s->fetch();
            return $f ? ['name' => $f['name'], 'lot' => 1, 'base' => FishInventory::calculatePointValue($f)] : null;
        }
        $table = self::STOCK[$type][2] ?? null;
        if (!$table) return null;
        $s = $pdo->prepare("SELECT name, market_lot, market_price FROM $table WHERE id = :id AND market_price > 0 AND is_active = 1");
        $s->execute([':id' => $itemId]);
        $i = $s->fetch();
        return $i ? ['name' => $i['name'], 'lot' => max(1, (int)$i['market_lot']), 'base' => (int)$i['market_price']] : null;
    }

    private static function take(\PDO $pdo, string $type, int $pid, int $itemId, int $qty): bool {
        [$table, $col] = self::STOCK[$type];
        $s = $pdo->prepare("UPDATE $table SET quantity = quantity - :q WHERE player_id = :p AND $col = :i AND quantity >= :q2" . ($type === 'part' ? ' AND grade = 0' : ''));
        $s->execute([':q' => $qty, ':q2' => $qty, ':p' => $pid, ':i' => $itemId]);
        return $s->rowCount() === 1;
    }

    /** Add to an inventory; false if that would pass MAX_BAIT_STACK. */
    private static function give(\PDO $pdo, string $type, int $pid, int $itemId, int $qty): bool {
        [$table, $col] = self::STOCK[$type];
        if ($type === 'bait') {
            $s = $pdo->prepare('SELECT quantity FROM player_bait WHERE player_id = :p AND bait_id = :i FOR UPDATE');
            $s->execute([':p' => $pid, ':i' => $itemId]);
            if ((int)$s->fetchColumn() + $qty > MAX_BAIT_STACK) return false;
        }
        $pdo->prepare("
            INSERT INTO $table (player_id, $col, quantity) VALUES (:p, :i, :q)
            ON DUPLICATE KEY UPDATE quantity = quantity + VALUES(quantity)
        ")->execute([':p' => $pid, ':i' => $itemId, ':q' => $qty]);
        return true;
    }

    /** Gathered bait keeps on a stall, so a stall must not be a second fridge. */
    private static function stallMax(string $type, array $item): int {
        return $type === 'bait' && Fridge::spoils($item['name']) ? Fridge::SAFE : MAX_BAIT_STACK;
    }

    private static function category(string $type): string {
        return $type === 'part' ? 'crafting' : $type;
    }

    /** What's on sale, with prices. Items that stopped being tradable are left out for buyers. */
    private static function listings(int $marketId): array {
        $s = db()->prepare("
            SELECT l.id, l.item_type, l.item_id, l.quantity, l.price_mod,
                   COALESCE(fs.name, bt.name, bi.name, cp.name) AS name,
                   COALESCE(bt.description, bi.description, cp.description) AS description,
                   COALESCE(bt.market_lot, bi.market_lot, cp.market_lot, 1) AS lot,
                   COALESCE(bt.market_price, bi.market_price, cp.market_price, 0) AS market_price,
                   pf.weight, fs.base_points, fs.min_weight, rt.name AS rarity_name
            FROM market_listings l
            LEFT JOIN player_fish pf  ON l.item_type = 'fish' AND pf.id = l.item_id
            LEFT JOIN fish_species fs ON fs.id = pf.fish_species_id
            LEFT JOIN rarity_tiers rt ON rt.id = pf.rarity_id
            LEFT JOIN bait_types bt   ON l.item_type = 'bait' AND bt.id = l.item_id
            LEFT JOIN buff_items bi   ON l.item_type = 'buff' AND bi.id = l.item_id
            LEFT JOIN craft_parts cp  ON l.item_type = 'part' AND cp.id = l.item_id
            WHERE l.market_id = :m
            ORDER BY rt.id DESC, name, l.id
        ");
        $s->execute([':m' => $marketId]);
        $out = [];
        foreach ($s->fetchAll() as $r) {
            $base = $r['item_type'] === 'fish' ? FishInventory::calculatePointValue($r) : (int)$r['market_price'];
            $lot  = max(1, (int)$r['lot']);
            $out[] = [
                'id' => (int)$r['id'], 'category' => self::category($r['item_type']),
                'name' => $r['name'], 'description' => $r['description'],
                'rarity' => $r['rarity_name'], 'weight' => $r['weight'] === null ? null : (float)$r['weight'],
                'lot' => $lot, 'lots' => intdiv((int)$r['quantity'], $lot),
                'price_mod' => (int)$r['price_mod'], 'price' => self::price($base, (int)$r['price_mod']),
            ];
        }
        return $out;
    }

    /** Everything in the player's inventory that can go on a market. */
    private static function sellable(int $pid): array {
        $pdo = db();
        $out = [];
        $s = $pdo->prepare("
            SELECT pf.id, pf.weight, fs.name, fs.base_points, fs.min_weight, rt.name AS rarity
            FROM player_fish pf
            JOIN fish_species fs ON fs.id = pf.fish_species_id
            JOIN rarity_tiers rt ON rt.id = pf.rarity_id
            WHERE pf.player_id = :p AND pf.status = 'held'
            ORDER BY pf.rarity_id DESC, fs.name, pf.weight DESC
        ");
        $s->execute([':p' => $pid]);
        foreach ($s->fetchAll() as $f) {
            $out[] = ['type' => 'fish', 'item_id' => (int)$f['id'], 'category' => 'fish', 'name' => $f['name'],
                      'rarity' => $f['rarity'], 'weight' => (float)$f['weight'], 'have' => 1, 'lot' => 1, 'lots' => 1,
                      'price' => FishInventory::calculatePointValue($f)];
        }
        foreach (self::STOCK as $type => [$inv, $col, $table]) {
            $s = $pdo->prepare("
                SELECT t.id, t.name, t.market_lot, t.market_price, i.quantity
                FROM $inv i JOIN $table t ON t.id = i.$col
                WHERE i.player_id = :p AND i.quantity > 0 AND t.market_price > 0 AND t.is_active = 1
                ORDER BY t.name
            ");
            $s->execute([':p' => $pid]);
            foreach ($s->fetchAll() as $i) {
                $lot = max(1, (int)$i['market_lot']);
                $out[] = ['type' => $type, 'item_id' => (int)$i['id'], 'category' => self::category($type),
                          'name' => $i['name'], 'rarity' => null, 'weight' => null, 'have' => (int)$i['quantity'],
                          'lot' => $lot, 'lots' => intdiv((int)$i['quantity'], $lot), 'price' => (int)$i['market_price']];
            }
        }
        return $out;
    }

    private static function locations(int $marketId): array {
        $s = db()->prepare('
            SELECT region_name, grid_name, pos_x, pos_y, pos_z FROM market_locations
            WHERE market_id = :m AND last_seen > UTC_TIMESTAMP() - INTERVAL ' . self::STALE_DAYS . ' DAY
            ORDER BY last_seen DESC
        ');
        $s->execute([':m' => $marketId]);
        $out = [];
        foreach ($s->fetchAll() as $r) {
            $identity = Grid::identityOf($r['grid_name']);
            $out[] = ['region_name' => $r['region_name'], 'grid' => $identity, 'hop_gateway' => Grid::hopGatewayFor($identity),
                      'x' => (int)round((float)$r['pos_x']), 'y' => (int)round((float)$r['pos_y']), 'z' => (int)round((float)$r['pos_z'])];
        }
        return $out;
    }

    private static function sales(int $pid): array {
        $s = db()->prepare('
            SELECT ms.item_name, ms.quantity, ms.points, ms.sold_at, (ms.seller_id = :a) AS sold, p.display_name AS other_name
            FROM market_sales ms
            LEFT JOIN players p ON p.id = IF(ms.seller_id = :b, ms.buyer_id, ms.seller_id)
            WHERE ms.seller_id = :c OR ms.buyer_id = :d
            ORDER BY ms.id DESC LIMIT 25
        ');
        $s->execute([':a' => $pid, ':b' => $pid, ':c' => $pid, ':d' => $pid]);
        return $s->fetchAll();
    }
}
