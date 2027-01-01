<?php
/**
 * Setting up a fishing spot on the web page instead of in dialogs.
 *
 * The owner touches a new spot. The object asks for a draft (begin), then
 * tells the toucher's HUD to open that draft's page, the same way it opens any
 * spot's page. The owner answers there, logged in (finish, or restore an old
 * spot). Meanwhile the object asks how it went (status). A draft is a
 * fishing_spots row with setup_complete = 0: inactive, and listed nowhere.
 *
 * Two things only the object can see: where its owner stands, and what is in
 * its inventory. The page asks for those through PushQueue::ask().
 */
require_once __DIR__ . '/bootstrap.php';
require_once __DIR__ . '/Grid.php';
require_once __DIR__ . '/PairingAuth.php';
require_once __DIR__ . '/PushQueue.php';
require_once __DIR__ . '/PrimCallback.php';

class SpotSetup
{
    const DRAFT_DAYS = 2;     // an unfinished setup is dropped after this
    const MAX_DRAFTS = 10;    // per player
    const MAX_LEVEL  = 50;    // highest set level an admin can choose
    const RARITY = ['common' => 5.0, 'uncommon' => 2.0, 'rare' => 0.5, 'legendary' => 0.1];

    private static function header(string $name): string {
        return strtolower(trim((string)($_SERVER['HTTP_X_SECONDLIFE_' . $name] ?? '')));
    }

    /** The object's own request: [object key, its owner's players row]. */
    private static function object(): array {
        $prim = self::header('OBJECT_KEY');
        $uuid = self::header('OWNER_KEY');
        if (!preg_match('/^[0-9a-f-]{36}$/', $prim) || $uuid === '') json_error('not_from_a_sim', 401);
        $s = db()->prepare('SELECT * FROM players WHERE id = (SELECT pu.player_id FROM player_uuids pu WHERE pu.uuid = :u)');
        $s->execute([':u' => $uuid]);
        $p = $s->fetch();
        if (!$p) json_error('You need a fishing account first. Wear the fishing HUD and touch it to make one.', 403);
        if ((int)$p['is_banned']) json_error('This account is banned.', 403);
        return [$prim, $p];
    }

    /** The object was touched and isn't set up: give it a draft to fill in. */
    public static function begin(array $in): array {
        [$prim, $p] = self::object();
        $pdo    = db();
        $region = trim((string)($in['region'] ?? ''));
        $grid   = trim((string)($in['grid_name'] ?? ''));
        if ($region === '' || $grid === '') json_error('Missing region or grid');
        Grid::findOrRegister($grid);

        $pdo->exec('DELETE FROM fishing_spots WHERE setup_complete = 0 AND archived = 0 AND is_active = 0
                    AND setup_prim IS NOT NULL AND created_at < UTC_TIMESTAMP() - INTERVAL ' . self::DRAFT_DAYS . ' DAY');

        $was = self::remembered($p, (int)($in['was_spot'] ?? 0), $region, $grid);
        $at = [
            ':r' => $region, ':g' => $grid, ':was' => $was,
            ':rx' => isset($in['region_x']) ? (int)$in['region_x'] : null,
            ':ry' => isset($in['region_y']) ? (int)$in['region_y'] : null,
            ':x' => (float)($in['pos_x'] ?? 0), ':y' => (float)($in['pos_y'] ?? 0), ':z' => (float)($in['pos_z'] ?? 0),
        ];
        $s = $pdo->prepare('SELECT id FROM fishing_spots WHERE setup_prim = :k AND setup_complete = 0 AND player_id = :p ORDER BY id DESC LIMIT 1');
        $s->execute([':k' => $prim, ':p' => $p['id']]);
        $id = (int)$s->fetchColumn();
        if ($id) {
            $pdo->prepare('UPDATE fishing_spots SET region_name = :r, grid_name = :g, region_x = :rx, region_y = :ry,
                           pos_x = :x, pos_y = :y, pos_z = :z, setup_from = :was, created_at = UTC_TIMESTAMP() WHERE id = :id')->execute($at + [':id' => $id]);
        } else {
            $s = $pdo->prepare('SELECT COUNT(*) FROM fishing_spots WHERE player_id = :p AND setup_complete = 0 AND setup_prim IS NOT NULL');
            $s->execute([':p' => $p['id']]);
            if ((int)$s->fetchColumn() >= self::MAX_DRAFTS) json_error('You have too many spots waiting to be set up. Finish one first.', 409);
            // An object is in one setup at a time.
            $pdo->prepare('UPDATE fishing_spots SET setup_prim = NULL WHERE setup_prim = :k')->execute([':k' => $prim]);
            $pdo->prepare("
                INSERT INTO fishing_spots (player_id, name, water_type_id, region_name, grid_name, region_x, region_y,
                                           pos_x, pos_y, pos_z, is_active, setup_complete, setup_prim, setup_from, created_at)
                VALUES (:p, '', (SELECT id FROM water_types ORDER BY min_level, id LIMIT 1), :r, :g, :rx, :ry, :x, :y, :z, 0, 0, :k, :was, UTC_TIMESTAMP())
            ")->execute($at + [':p' => $p['id'], ':k' => $prim]);
            $id = (int)$pdo->lastInsertId();
        }
        $url = trim((string)($in['callback_url'] ?? ''));
        if ($url !== '') PrimCallback::register($prim, 'fishing_spot', $url, $id, $region, $grid);
        return ['spot_id' => $id];
    }

    /** The spot an object says it used to be, if its owner may take it over here. */
    private static function remembered(array $player, int $spotId, string $region, string $grid): ?int {
        if ($spotId <= 0) return null;
        $s = db()->prepare('SELECT id, player_id, is_system, region_name, grid_name FROM fishing_spots WHERE id = :id AND setup_complete = 1');
        $s->execute([':id' => $spotId]);
        $r = $s->fetch();
        if (!$r || !self::maybeTheirs($player, $r) || strcasecmp((string)$r['region_name'], $region) !== 0
            || Grid::identityOf((string)$r['grid_name']) !== Grid::identityOf($grid)) return null;
        return (int)$r['id'];
    }

    private static function maybeTheirs(array $player, array $spot): bool {
        return (int)$spot['is_system'] ? (bool)(int)$player['is_admin'] : (int)$spot['player_id'] === (int)$player['id'];
    }

    /** The object a spot lives in right now, other than $not: its row, or null when none has checked in lately. */
    private static function liveObject(int $spotId, string $not): ?array {
        $s = db()->prepare("SELECT prim_uuid, callback_url FROM prim_callbacks WHERE prim_type = 'fishing_spot' AND ref_id = :s AND prim_uuid <> :n
                            AND last_seen > UTC_TIMESTAMP() - INTERVAL " . PrimCallback::STALE_SECS . ' SECOND ORDER BY last_seen DESC LIMIT 1');
        $s->execute([':s' => $spotId, ':n' => $not]);
        return $s->fetch() ?: null;
    }

    /** The object asks how its setup is going. */
    public static function status(): array {
        [$prim, $p] = self::object();
        $s = db()->prepare('SELECT id, setup_complete, name FROM fishing_spots WHERE setup_prim = :k AND archived = 0 ORDER BY setup_complete DESC, id DESC LIMIT 1');
        $s->execute([':k' => $prim]);
        $r = $s->fetch();
        return ['spot_id' => $r ? (int)$r['id'] : 0, 'done' => $r && (int)$r['setup_complete'] ? 1 : 0];
    }

    /** A spot this player may change, or stop. $draft: true = must be one, false = must not. */
    private static function spotFor(array $player, int $spotId, ?bool $draft = null): array {
        $s = db()->prepare('SELECT * FROM fishing_spots WHERE id = :id');
        $s->execute([':id' => $spotId]);
        $spot = $s->fetch();
        if (!$spot) json_error('Spot not found', 404);
        if ((int)$spot['player_id'] !== (int)$player['id'] && !(int)$player['is_admin']) json_error('Not authorized', 403);
        if ((int)$spot['archived']) json_error('This spot was deleted. Rez a spot to restore it.', 403);
        if ($draft !== null && $draft === (bool)(int)$spot['setup_complete']) {
            json_error($draft ? 'This spot is set up already.' : 'Finish setting up this spot first.', 409);
        }
        return $spot;
    }

    /** What the setup page needs. */
    public static function page(array $player, array $spot): array {
        $old = PairingAuth::getArchivedSpots(self::uuidOf((int)$player['id']), (string)$spot['region_name'], (string)$spot['grid_name']);
        $list = [];
        foreach (['archived' => 'deleted', 'inactive' => 'switched off', 'system_spots' => 'system'] as $k => $why) {
            foreach ($old[$k] ?? [] as $r) $list[] = ['id' => (int)$r['id'], 'name' => $r['name'], 'catches' => (int)$r['catch_count'], 'why' => $why];
        }
        // Spots still switched on whose object is gone.
        $s = db()->prepare('
            SELECT fs.id, fs.name, (SELECT COUNT(*) FROM catch_log cl WHERE cl.spot_id = fs.id) AS catches
            FROM fishing_spots fs
            WHERE fs.setup_complete = 1 AND fs.archived = 0 AND fs.is_active = 1 AND fs.region_name = :r AND ' . Grid::sameGridSql('fs.grid_name', ':gi') . '
              AND ' . ((int)$player['is_admin'] ? '(fs.is_system = 1 OR fs.player_id = :p)' : 'fs.is_system = 0 AND fs.player_id = :p') . '
            ORDER BY fs.id DESC');
        $s->execute([':r' => $spot['region_name'], ':gi' => Grid::identityOf((string)$spot['grid_name']), ':p' => $player['id']]);
        foreach ($s->fetchAll() as $r) {
            if (!self::liveObject((int)$r['id'], '')) $list[] = ['id' => (int)$r['id'], 'name' => $r['name'], 'catches' => (int)$r['catches'], 'why' => 'its object is gone'];
        }

        // The spot this object remembers being: asked about first.
        $was = null;
        $s = db()->prepare('SELECT setup_from, setup_prim FROM fishing_spots WHERE id = :id');
        $s->execute([':id' => $spot['id']]);
        $spot = $s->fetch() + $spot;
        if ($spot['setup_from']) {
            $s = db()->prepare('SELECT id, name, (SELECT COUNT(*) FROM catch_log cl WHERE cl.spot_id = fs.id) AS catches FROM fishing_spots fs WHERE id = :id AND setup_complete = 1');
            $s->execute([':id' => $spot['setup_from']]);
            if ($r = $s->fetch()) {
                $was  = ['id' => (int)$r['id'], 'name' => $r['name'], 'catches' => (int)$r['catches'], 'in_use' => (bool)self::liveObject((int)$r['id'], (string)$spot['setup_prim'])];
                $list = array_values(array_filter($list, fn($o) => $o['id'] !== $was['id']));
            }
        }
        return [
            'was'      => $was,
            'old'      => array_slice($list, 0, 12),
            'waters'   => db()->query('SELECT name FROM water_types ORDER BY id')->fetchAll(PDO::FETCH_COLUMN),
            'used'     => $old['spot_count'], 'limit' => $old['spot_limit'],
            'is_admin' => (int)$player['is_admin'],
        ];
    }

    private static function uuidOf(int $playerId): string {
        $s = db()->prepare('SELECT uuid FROM player_uuids WHERE player_id = :p ORDER BY id LIMIT 1');
        $s->execute([':p' => $playerId]);
        return (string)$s->fetchColumn();
    }

    /** The owner answered everything: the draft becomes a spot. */
    public static function finish(array $player, int $spotId, array $in): array {
        $pdo  = db();
        $spot = self::spotFor($player, $spotId, true);
        Grid::requireAllowed((string)$spot['grid_name']);
        $name = trim((string)($in['name'] ?? ''));
        if ($name === '' || mb_strlen($name) > 64) json_error('Give the spot a name, up to 64 letters.');
        $s = $pdo->prepare('SELECT id FROM water_types WHERE name = :n');
        $s->execute([':n' => (string)($in['water_type'] ?? '')]);
        $water = (int)$s->fetchColumn();
        if (!$water) json_error('Choose the water first.');

        $system = (int)$player['is_admin'] && ($in['is_system'] ?? '') === '1';
        $active = ($in['activate'] ?? '1') === '1';
        $pid    = (int)$spot['player_id'];

        // Another spot within 3 m: two would fight over the same cast.
        $s = $pdo->prepare('
            SELECT 1 FROM fishing_spots
            WHERE id <> :id AND setup_complete = 1 AND archived = 0 AND is_active = 1 AND region_name = :r AND ' . Grid::sameGridSql('grid_name', ':gi') . '
              AND ABS(pos_x - :x) < 3 AND ABS(pos_y - :y) < 3 AND ABS(pos_z - :z) < 3 LIMIT 1
        ');
        $s->execute([':id' => $spotId, ':r' => $spot['region_name'], ':gi' => Grid::identityOf((string)$spot['grid_name']),
                     ':x' => $spot['pos_x'], ':y' => $spot['pos_y'], ':z' => $spot['pos_z']]);
        if ($s->fetchColumn()) json_error('There is a fishing spot right here already. Move this one, or switch the other one off first.', 409);

        $pdo->beginTransaction();
        try {
            // One at a time per player, so the limit holds.
            $s = $pdo->prepare('SELECT level, spot_limit_override FROM players WHERE id = :p FOR UPDATE');
            $s->execute([':p' => $pid]);
            $o = $s->fetch();
            $stats = PairingAuth::spotStats($pid, (int)$o['level'], $o['spot_limit_override'] !== null ? (int)$o['spot_limit_override'] : null);
            if ($active && !$system && $stats['used'] >= $stats['limit']) {
                $pdo->rollBack();
                json_error("You have {$stats['used']} of {$stats['limit']} spots open. Switch one off first, or level up for more.", 403);
            }
            $s = $pdo->prepare('
                UPDATE fishing_spots SET name = :n, water_type_id = :w, is_system = :sys, player_id = :p, is_public = :pub,
                       is_active = :a, setup_complete = 1, min_level = 1
                WHERE id = :id AND setup_complete = 0
            ');
            $s->execute([':n' => $name, ':w' => $water, ':sys' => $system ? 1 : 0, ':p' => $system ? null : $pid,
                         ':pub' => ($in['is_public'] ?? '1') === '1' ? 1 : 0, ':a' => $active ? 1 : 0, ':id' => $spotId]);
            $ok = $s->rowCount() === 1;
            $pdo->commit();
        } catch (\Throwable $e) {
            if ($pdo->inTransaction()) $pdo->rollBack();
            throw $e;
        }
        if (!$ok) json_error('This spot is set up already.', 409);
        PrimCallback::pushToSpot($spotId, ['type' => 'spot_setup']);
        return ['message' => "{$name} is ready" . ($active ? '. Happy fishing!' : '. Switch it on when you want.'), 'spot_id' => $spotId];
    }

    /** Put an old spot in this object instead: it keeps its history. */
    public static function restore(array $player, int $draftId, int $oldId): array {
        $pdo   = db();
        $draft = self::spotFor($player, $draftId, true);
        $s = $pdo->prepare('SELECT * FROM fishing_spots WHERE id = :id AND setup_complete = 1');
        $s->execute([':id' => $oldId]);
        $old = $s->fetch();
        if (!$old) json_error('That spot can\'t be brought back here.', 404);
        if (!self::maybeTheirs($player, $old)) json_error('Not authorized', 403);
        // One that is open and has its object is only given up to an object that remembers being it.
        $live = self::liveObject($oldId, (string)$draft['setup_prim']);
        $open = (int)$old['is_active'] && !(int)$old['archived'];
        if ($open && $live && (int)$draft['setup_from'] !== $oldId) json_error('That spot is in use by another object.', 409);
        if ($old['region_name'] !== $draft['region_name']
            || Grid::identityOf((string)$old['grid_name']) !== Grid::identityOf((string)$draft['grid_name'])) {
            json_error('That spot belongs in another region.', 403);
        }
        $pdo->beginTransaction();
        try {
            // The arrival point was chosen for the old place: keep it only if the spot hasn't moved far.
            $far = hypot((float)$old['pos_x'] - (float)$draft['pos_x'], (float)$old['pos_y'] - (float)$draft['pos_y']) > 20;
            $pdo->prepare('
                UPDATE fishing_spots SET archived = 0, archived_at = NULL, is_active = :on, grid_name = :g, setup_prim = :k,
                       pos_x = :x, pos_y = :y, pos_z = :z' . ($far ? ', arrive_x = NULL, arrive_y = NULL, arrive_z = NULL' : '') . '
                WHERE id = :id
            ')->execute([':on' => $open ? 1 : 0, ':g' => $draft['grid_name'], ':k' => $draft['setup_prim'], ':x' => $draft['pos_x'], ':y' => $draft['pos_y'], ':z' => $draft['pos_z'], ':id' => $oldId]);
            $pdo->prepare("DELETE FROM prim_callbacks WHERE prim_type = 'fishing_spot' AND ref_id = :o AND prim_uuid <> :k")
                ->execute([':o' => $oldId, ':k' => (string)$draft['setup_prim']]);
            $pdo->prepare("UPDATE prim_callbacks SET ref_id = :o WHERE prim_type = 'fishing_spot' AND ref_id = :d")->execute([':o' => $oldId, ':d' => $draftId]);
            $pdo->prepare('DELETE FROM fishing_spots WHERE id = :d AND setup_complete = 0')->execute([':d' => $draftId]);
            $pdo->commit();
        } catch (\Throwable $e) {
            if ($pdo->inTransaction()) $pdo->rollBack();
            throw $e;
        }
        // The other object lets go. Sent straight to it, never queued: a queued
        // one would reach the object that has the spot now.
        if ($live && $live['callback_url']) {
            PushQueue::later(static fn() => PushQueue::post((string)$live['callback_url'], ['type' => 'spot_removed', 'why' => 'taken']));
        }
        PrimCallback::pushToSpot($oldId, ['type' => 'spot_setup']);
        return ['message' => $old['name'] . ' is back, with its history.' . ($open ? '' : ' Switch it on when you\'re ready.'), 'spot_id' => $oldId];
    }

    // ═══════════════════════════════════════
    // ASKING THE OBJECT
    // ═══════════════════════════════════════

    private static function ask(int $spotId, array $payload): string {
        $s = db()->prepare("SELECT callback_url FROM prim_callbacks WHERE prim_type = 'fishing_spot' AND ref_id = :id AND callback_url <> '' ORDER BY last_seen DESC LIMIT 1");
        $s->execute([':id' => $spotId]);
        $url = $s->fetchColumn();
        $res = $url ? PushQueue::ask((string)$url, $payload) : ['ok' => false, 'body' => ''];
        if (!$res['ok']) json_error('The spot didn\'t answer. Is it still rezzed? Wait a moment and try again.', 503);
        // Spots from before this answer every push with a bare OK.
        if (trim($res['body']) === 'OK') json_error('This spot has an older script. Put in the new one to do that from here.', 409);
        return trim($res['body']);
    }

    /** The player's avatars, for the object to recognise: "uuid,uuid". */
    private static function avatars(array $player): string {
        $s = db()->prepare('SELECT LOWER(uuid) FROM player_uuids WHERE player_id = :p ORDER BY last_used_at DESC LIMIT 8');
        $s->execute([':p' => $player['id']]);
        return implode(',', $s->fetchAll(PDO::FETCH_COLUMN));
    }

    /**
     * The spot's object stops being this spot and starts setup as a new one.
     * The spot itself isn't touched: it can be brought back in any object.
     * The object agrees only for its own owner.
     */
    public static function newObject(array $player, int $spotId): array {
        self::spotFor($player, $spotId, false);
        if (self::ask($spotId, ['type' => 'forget', 'who' => self::avatars($player)]) !== 'FORGOT') {
            json_error('Only the owner of the object can do that.', 403);
        }
        return ['message' => 'This object is a new spot now. Its setup is opening on your HUD.'];
    }

    /** Visitors arrive where the player stands now; the object looks. */
    public static function arriveHere(array $player, int $spotId): array {
        self::spotFor($player, $spotId);
        $a = explode('|', self::ask($spotId, ['type' => 'where', 'who' => self::avatars($player)]));
        if ($a[0] !== 'AT' || count($a) !== 4) json_error('You need to be in the same region as the spot. Stand where visitors should arrive, then press this again.', 409);
        return self::setArrival($spotId, $a[1], $a[2], $a[3]);
    }

    /** Typed in by hand, or cleared (all empty = at the spot itself). */
    public static function arriveAt(array $player, int $spotId, string $x, string $y, string $z): array {
        self::spotFor($player, $spotId);
        if (trim($x . $y . $z) === '') {
            db()->prepare('UPDATE fishing_spots SET arrive_x = NULL, arrive_y = NULL, arrive_z = NULL WHERE id = :id')->execute([':id' => $spotId]);
            return ['message' => 'Visitors arrive at the spot itself', 'arrive' => null];
        }
        return self::setArrival($spotId, $x, $y, $z);
    }

    private static function setArrival(int $spotId, string $x, string $y, string $z): array {
        $p = [];
        foreach ([[$x, 8192], [$y, 8192], [$z, 10000]] as [$v, $max]) {
            if (!is_numeric(trim($v)) || (float)$v < 0 || (float)$v > $max) json_error('Those numbers aren\'t a place in the region.');
            $p[] = round((float)$v, 1);
        }
        db()->prepare('UPDATE fishing_spots SET arrive_x = :x, arrive_y = :y, arrive_z = :z WHERE id = :id')
            ->execute([':x' => $p[0], ':y' => $p[1], ':z' => $p[2], ':id' => $spotId]);
        return ['message' => 'Visitors will arrive there', 'arrive' => $p];
    }

    /** The objects in the spot that aren't junk loot yet. */
    public static function junkChoices(array $player, int $spotId): array {
        self::spotFor($player, $spotId, false);
        $lines = explode("\n", self::ask($spotId, ['type' => 'objects']));
        if (array_shift($lines) !== 'OBJECTS') json_error('The spot gave an answer we couldn\'t read. Try again.', 503);
        $have = array_column(PairingAuth::listJunkItems($spotId)['junk_items'], 'item_name');
        return ['objects' => array_values(array_diff(array_filter(array_map('trim', $lines), 'strlen'), $have))];
    }

    public static function addJunk(array $player, int $spotId, string $item, string $rarity): array {
        self::spotFor($player, $spotId, false);
        $item = trim($item);
        if ($item === '' || mb_strlen($item) > 64) json_error('Choose an object first.');
        if (!isset(self::RARITY[$rarity])) json_error('Choose how rare it is.');
        if (in_array($item, array_column(PairingAuth::listJunkItems($spotId)['junk_items'], 'item_name'), true)) json_error('That one is in there already.', 409);
        db()->prepare('INSERT INTO spot_junk_items (spot_id, item_name, rarity_weight, rarity_label) VALUES (:s, :n, :w, :r)')
            ->execute([':s' => $spotId, ':n' => $item, ':w' => self::RARITY[$rarity], ':r' => $rarity]);
        return ['message' => "{$item} can be fished up now"];
    }
}
