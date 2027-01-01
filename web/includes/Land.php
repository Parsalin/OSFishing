<?php
/**
 * The land owner page: every fishing spot on someone's sim or parcel, and how
 * it is doing. Look only; each spot still belongs to whoever placed it.
 *
 * Who owns what:
 *  - A sim: the owner's HUD asks the sim (SimOwnerCheck.lsl) and reports yes,
 *    signed (claimSim). Because a script could be made to say that, the
 *    request must also come from that sim's own address; if it doesn't, the
 *    admins are told and can set the owner by hand on the page (setOwner).
 *  - A parcel: each spot reports the owner of the land it stands on
 *    (reportParcel). Group land is owned by the group, so it matches nobody.
 */
require_once __DIR__ . '/bootstrap.php';
require_once __DIR__ . '/Grid.php';
require_once __DIR__ . '/Buff.php';
require_once __DIR__ . '/Fishing.php';
require_once __DIR__ . '/FishJournal.php';
require_once __DIR__ . '/SimOrigin.php';
require_once __DIR__ . '/AdminAlerts.php';

class Land
{
    const DAYS       = 30;   // the page's stats look back this far
    const CLAIM_DAYS = 90;   // a sim owner not seen on their sim for this long drops off
    const BUSY_MIN   = 20;   // catches needed before "busiest time" means anything

    // ── What the objects tell us ──

    /** A spot object says whose land it stands on. Never stops the request it rides on. */
    public static function reportParcel(string $primUuid, array $in): void {
        $id    = strtolower(trim((string)($in['parcel_id'] ?? '')));
        $owner = strtolower(trim((string)($in['parcel_owner'] ?? '')));
        $uuid  = '/^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/';
        $prim  = strtolower(trim($primUuid));
        if (!preg_match($uuid, $id) || !preg_match($uuid, $owner)) return;
        if (strtolower(trim((string)($_SERVER['HTTP_X_SECONDLIFE_OBJECT_KEY'] ?? ''))) !== $prim) return;
        db()->prepare("
            UPDATE fishing_spots fs
            JOIN prim_callbacks pc ON pc.ref_id = fs.id AND pc.prim_type = 'fishing_spot'
            SET fs.parcel_id = :i, fs.parcel_name = :n, fs.parcel_owner = :o
            WHERE pc.prim_uuid = :p
        ")->execute([':i' => $id, ':n' => mb_substr(trim((string)($in['parcel_name'] ?? '')), 0, 255), ':o' => $owner, ':p' => $prim]);
    }

    /** The sim told this player's HUD that they own it. */
    public static function claimSim(array $player, string $gridName): array {
        $region = trim((string)preg_replace('/\s*\(\d+,\s*\d+\)\s*$/', '', (string)($_SERVER['HTTP_X_SECONDLIFE_REGION'] ?? '')));
        if ($region === '' || mb_strlen($region) > 128 || $gridName === '') json_error('Missing region or grid');
        $grid = Grid::findOrRegister($gridName);
        $gi   = Grid::identityOf($gridName);

        if (self::ownerOf($region, $gi) === (int)$player['id']) {
            db()->prepare('UPDATE sim_owners SET checked_at = UTC_TIMESTAMP() WHERE region_name = :r AND grid_identity = :g')
                ->execute([':r' => $region, ':g' => $gi]);
            return ['ok' => true];
        }
        $ip = (string)($_SERVER['REMOTE_ADDR'] ?? '');
        $ok = SimOrigin::check($gridName, $ip)['ok']
            || (!empty($grid['public_host']) && SimOrigin::check((string)$grid['public_host'], $ip)['ok']);
        if (!$ok) {
            AdminAlerts::send('security',
                "[Land] {$player['display_name']}'s HUD says they own the sim {$region} on {$gi}, but the request did not come from that sim's address. "
                . 'Nothing was changed. If you know it is theirs, open any spot on that sim, press "See the whole sim" and set the owner there.',
                '', [], "sim_owner:{$gi}:{$region}:{$player['id']}", 24 * 7);
            return ['ok' => false];
        }
        // An owner set by an admin stays.
        db()->prepare("
            INSERT INTO sim_owners (region_name, grid_identity, player_id, source, checked_at)
            VALUES (:r, :g, :p, 'hud', UTC_TIMESTAMP())
            ON DUPLICATE KEY UPDATE player_id = IF(source = 'admin', player_id, VALUES(player_id)),
                                    checked_at = UTC_TIMESTAMP()
        ")->execute([':r' => $region, ':g' => $gi, ':p' => (int)$player['id']]);
        return ['ok' => true];
    }

    // ── Who owns it ──

    private static function current(): string {
        return "(source = 'admin' OR checked_at > UTC_TIMESTAMP() - INTERVAL " . self::CLAIM_DAYS . ' DAY)';
    }

    private static function ownerOf(string $region, string $gi): int {
        $s = db()->prepare('SELECT player_id FROM sim_owners WHERE region_name = :r AND grid_identity = :g AND ' . self::current());
        $s->execute([':r' => $region, ':g' => $gi]);
        return (int)$s->fetchColumn();
    }

    private static function avatars(int $playerId): array {
        $s = db()->prepare('SELECT LOWER(uuid) FROM player_uuids WHERE player_id = :p');
        $s->execute([':p' => $playerId]);
        return $s->fetchAll(PDO::FETCH_COLUMN);
    }

    /** 'sim' (all of it), 'parcel' (only their land) or '' for this player here. */
    public static function scope(array $player, string $region, string $gi): string {
        if ($region === '' || $gi === '') return '';
        if ((int)$player['is_admin'] || self::ownerOf($region, $gi) === (int)$player['id']) return 'sim';
        foreach (self::parcels((int)$player['id']) as $l) {
            if ($l['grid'] === $gi && strcasecmp($l['region'], $region) === 0) return 'parcel';
        }
        return '';
    }

    private static function parcels(int $playerId): array {
        $s = db()->prepare('
            SELECT fs.region_name, fs.grid_name, COUNT(*) AS spots
            FROM fishing_spots fs JOIN player_uuids pu ON pu.uuid = fs.parcel_owner
            WHERE pu.player_id = :p AND fs.setup_complete = 1 AND fs.archived = 0
            GROUP BY fs.region_name, fs.grid_name
        ');
        $s->execute([':p' => $playerId]);
        $out = [];
        foreach ($s->fetchAll() as $r) {
            $gi = Grid::identityOf((string)$r['grid_name']);
            $k  = $gi . '|' . mb_strtolower((string)$r['region_name']);
            $out[$k] = ['scope' => 'parcel', 'region' => $r['region_name'], 'grid' => $gi, 'spots' => ($out[$k]['spots'] ?? 0) + (int)$r['spots']];
        }
        return $out;
    }

    /** The sims and land this player owns, for My spots. */
    public static function mine(int $playerId): array {
        $s = db()->prepare('SELECT region_name, grid_identity FROM sim_owners WHERE player_id = :p AND ' . self::current() . ' ORDER BY region_name');
        $s->execute([':p' => $playerId]);
        $out = [];
        foreach ($s->fetchAll() as $r) {
            $out[$r['grid_identity'] . '|' . mb_strtolower($r['region_name'])] =
                ['scope' => 'sim', 'region' => $r['region_name'], 'grid' => $r['grid_identity'], 'spots' => count(self::spots($r['region_name'], $r['grid_identity'], null))];
        }
        $out = array_values($out + self::parcels($playerId));
        foreach ($out as &$l) $l['grid_label'] = self::gridLabel($l['grid']);
        return $out;
    }

    private static function gridLabel(string $gi): string {
        $s = db()->prepare("SELECT nickname FROM grids WHERE grid_identity = :g AND nickname IS NOT NULL AND nickname <> '' LIMIT 1");
        $s->execute([':g' => $gi]);
        return (string)($s->fetchColumn() ?: $gi);
    }

    // ── The page ──

    /** @param ?array $owners only spots on land of these avatars; null = the whole sim */
    private static function spots(string $region, string $gi, ?array $owners): array {
        $s = db()->prepare('
            SELECT fs.id, fs.name, wt.name AS water_type, fs.is_active, fs.is_system, fs.min_level, fs.parcel_name,
                   LOWER(fs.parcel_owner) AS parcel_owner, p.display_name AS owner_name,
                   (SELECT MAX(pc.last_seen) FROM prim_callbacks pc WHERE pc.prim_type = \'fishing_spot\' AND pc.ref_id = fs.id) AS last_seen
            FROM fishing_spots fs
            JOIN water_types wt ON wt.id = fs.water_type_id
            LEFT JOIN players p ON p.id = fs.player_id
            WHERE fs.region_name = :r AND ' . Grid::sameGridSql('fs.grid_name', ':gi') . ' AND fs.setup_complete = 1 AND fs.archived = 0
            ORDER BY fs.is_active DESC, fs.name, fs.id
        ');
        $s->execute([':r' => $region, ':gi' => $gi]);
        $rows = $s->fetchAll();
        if ($owners !== null) $rows = array_values(array_filter($rows, fn($r) => in_array($r['parcel_owner'], $owners, true)));
        return $rows;
    }

    public static function detail(array $player, string $region, string $grid): array {
        $pid   = (int)$player['id'];
        $gi    = Grid::identityOf($grid);
        $scope = self::scope($player, $region, $gi);
        if ($scope === '') json_error('This page is for the owner of this land.', 403);

        $rows = self::spots($region, $gi, $scope === 'sim' ? null : self::avatars($pid));
        $out  = [
            'scope' => $scope, 'region' => $region, 'grid' => $gi, 'grid_label' => self::gridLabel($gi), 'days' => self::DAYS,
            'stats' => ['catches' => 0, 'people' => 0, 'today' => 0, 'all' => 0], 'hours' => [], 'fish' => [], 'spots' => [],
        ];
        if ((int)$player['is_admin']) {
            $s = db()->prepare('SELECT p.display_name, so.source FROM sim_owners so JOIN players p ON p.id = so.player_id
                                WHERE so.region_name = :r AND so.grid_identity = :g AND ' . self::current());
            $s->execute([':r' => $region, ':g' => $gi]);
            $out['owner']    = $s->fetch() ?: null;
            $out['is_admin'] = true;
        }
        // The energy of each builder's gathering spots here, for whoever has the whole sim
        $out['builders'] = $scope === 'sim' ? Gathering::inRegion($region, $gi) : [];
        if (!$rows) return $out;

        $ids   = implode(',', array_map(fn($r) => (int)$r['id'], $rows));
        $since = 'caught_at >= UTC_TIMESTAMP() - INTERVAL ' . self::DAYS . ' DAY';
        $pdo   = db();

        $out['stats'] = array_map('intval', $pdo->query("
            SELECT COUNT(*) AS catches, COUNT(DISTINCT player_id) AS people,
                   COALESCE(SUM(caught_at >= UTC_TIMESTAMP() - INTERVAL 1 DAY), 0) AS today
            FROM catch_log WHERE spot_id IN ({$ids}) AND {$since}")->fetch());
        $out['stats']['all'] = (int)$pdo->query("SELECT COUNT(*) FROM catch_log WHERE spot_id IN ({$ids})")->fetchColumn();

        // Catches per UTC weekday (0 = Monday) and hour; the page turns them into local time.
        if ($out['stats']['catches'] >= self::BUSY_MIN) {
            foreach ($pdo->query("SELECT WEEKDAY(caught_at) d, HOUR(caught_at) h, COUNT(*) n FROM catch_log
                                  WHERE spot_id IN ({$ids}) AND {$since} GROUP BY d, h")->fetchAll() as $r) {
                $out['hours'][] = [(int)$r['d'], (int)$r['h'], (int)$r['n']];
            }
        }
        // A fish the viewer hasn't met stays nameless.
        foreach ($pdo->query("SELECT cl.fish_species_id AS id, f.name, COUNT(*) AS n FROM catch_log cl JOIN fish_species f ON f.id = cl.fish_species_id
                              WHERE cl.spot_id IN ({$ids}) AND cl.{$since} GROUP BY cl.fish_species_id, f.name ORDER BY n DESC, cl.fish_species_id LIMIT 5")->fetchAll() as $f) {
            $out['fish'][] = ['name' => FishJournal::knows($pid, (int)$f['id']) ? $f['name'] : null, 'times' => (int)$f['n']];
        }
        $per = $pdo->query("SELECT spot_id, COUNT(*) FROM catch_log WHERE spot_id IN ({$ids}) AND {$since} GROUP BY spot_id")->fetchAll(PDO::FETCH_KEY_PAIR);
        foreach ($rows as $r) {
            $buffs = (int)$r['is_active'] ? Buff::getSpotBuffs((int)$r['id'])['buffs'] : [];
            $out['spots'][] = [
                'id' => (int)$r['id'], 'name' => $r['name'], 'water_type' => $r['water_type'],
                'owner' => (int)$r['is_system'] ? null : $r['owner_name'], 'is_active' => (int)$r['is_active'],
                'min_level' => (int)$r['min_level'], 'parcel' => $r['parcel_name'] ?: null, 'last_seen' => $r['last_seen'],
                'catches' => (int)($per[$r['id']] ?? 0),
                'buffs' => array_map(fn($b) => ['name' => $b['buff_name'], 'mins' => (int)$b['mins_remaining']], $buffs),
            ];
        }
        return $out;
    }

    /** Admin: say who owns a sim ('' = nobody). */
    public static function setOwner(string $region, string $grid, string $username): array {
        $gi = Grid::identityOf($grid);
        if ($region === '' || $gi === '') json_error('Missing region or grid');
        if ($username === '') {
            db()->prepare('DELETE FROM sim_owners WHERE region_name = :r AND grid_identity = :g')->execute([':r' => $region, ':g' => $gi]);
            return ['message' => 'This sim has no owner set now.'];
        }
        $s = db()->prepare('SELECT id, display_name FROM players WHERE username = :u');
        $s->execute([':u' => $username]);
        $p = $s->fetch();
        if (!$p) json_error('No account has that username.', 404);
        db()->prepare("
            INSERT INTO sim_owners (region_name, grid_identity, player_id, source, checked_at) VALUES (:r, :g, :p, 'admin', UTC_TIMESTAMP())
            ON DUPLICATE KEY UPDATE player_id = VALUES(player_id), source = 'admin', checked_at = UTC_TIMESTAMP()
        ")->execute([':r' => $region, ':g' => $gi, ':p' => (int)$p['id']]);
        return ['message' => "{$p['display_name']} owns this sim now."];
    }
}
