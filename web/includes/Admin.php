<?php
/**
 * Admin.php - Admin panel management functions
 */

class Admin
{
    /**
     * Verify the current user is an admin. Returns player row or errors.
     */
    public static function requireAdmin(): array {
        $player = Auth::requireWeb();
        if (!(int)$player['is_admin']) {
            json_error('Admin access required', 403);
        }
        return $player;
    }

    // ═══════════════════════════════════════
    // PLAYER MANAGEMENT
    // ═══════════════════════════════════════

    public static function listPlayers(string $search = '', int $limit = 50, int $offset = 0): array {
        $pdo = db();
        $where = '';
        $params = [];
        if ($search !== '') {
            // Any linked avatar's UUID or name matches too, not only the primary.
            $where = 'WHERE p.username LIKE :s OR p.display_name LIKE :s2 OR p.uuid LIKE :s3
                       OR EXISTS (SELECT 1 FROM player_uuids pu WHERE pu.player_id = p.id
                                   AND (pu.uuid LIKE :s4 OR pu.avatar_name LIKE :s5))';
            $params = [':s' => "%$search%", ':s2' => "%$search%", ':s3' => "%$search%",
                       ':s4' => "%$search%", ':s5' => "%$search%"];
        }
        $stmt = $pdo->prepare("
            SELECT p.id, p.uuid, p.username, p.display_name, p.level, p.xp,
                   p.fishing_points, p.total_casts, p.total_catches,
                   p.is_admin, p.is_banned, p.spot_limit_override,
                   p.equipped_line_id, p.equipped_bait_id,
                   p.last_fished, p.created_at,
                   lt.name AS line_name,
                   bt.name AS bait_name
            FROM players p
            LEFT JOIN line_types lt ON lt.id = p.equipped_line_id
            LEFT JOIN bait_types bt ON bt.id = p.equipped_bait_id
            $where
            ORDER BY p.id ASC
            LIMIT $limit OFFSET $offset
        ");
        $stmt->execute($params);
        $players = $stmt->fetchAll();

        $stmt = $pdo->prepare("SELECT COUNT(*) FROM players p $where");
        $stmt->execute($params);
        $total = (int)$stmt->fetchColumn();

        return ['players' => $players, 'total' => $total];
    }

    public static function getPlayer(int $playerId): array {
        $pdo = db();
        $stmt = $pdo->prepare('
            SELECT p.*,
                   lt.name AS line_name, lt.weight_lb AS line_weight,
                   bt.name AS bait_name,
                   (SELECT COUNT(*) FROM hud_exclusion_triggers
                    WHERE player_id = p.id) AS exclusion_triggers
            FROM players p
            LEFT JOIN line_types lt ON lt.id = p.equipped_line_id
            LEFT JOIN bait_types bt ON bt.id = p.equipped_bait_id
            WHERE p.id = :id
        ');
        $stmt->execute([':id' => $playerId]);
        $player = $stmt->fetch();
        if (!$player) json_error('Player not found', 404);

        // Get their bait inventory
        $stmt = $pdo->prepare('
            SELECT bt.id, bt.name, pb.quantity
            FROM player_bait pb JOIN bait_types bt ON bt.id = pb.bait_id
            WHERE pb.player_id = :pid ORDER BY bt.name
        ');
        $stmt->execute([':pid' => $playerId]);
        $bait = $stmt->fetchAll();

        // Get their lines
        $stmt = $pdo->prepare('
            SELECT lt.id, lt.name, lt.weight_lb, lt.visibility,
                   CASE WHEN p.equipped_line_id = lt.id THEN 1 ELSE 0 END AS equipped
            FROM player_lines pl
            JOIN line_types lt ON lt.id = pl.line_id
            JOIN players p ON p.id = pl.player_id
            WHERE pl.player_id = :pid ORDER BY lt.sort_order
        ');
        $stmt->execute([':pid' => $playerId]);
        $lines = $stmt->fetchAll();

        // Get their spots
        $stmt = $pdo->prepare('
            SELECT fs.id, fs.name, fs.region_name, fs.is_active,
                   wt.name AS water_type
            FROM fishing_spots fs
            JOIN water_types wt ON wt.id = fs.water_type_id
            WHERE fs.player_id = :pid AND fs.is_system = 0
            ORDER BY fs.created_at DESC
        ');
        $stmt->execute([':pid' => $playerId]);
        $spots = $stmt->fetchAll();

        // Recent catches
        $stmt = $pdo->prepare('
            SELECT cl.weight, cl.caught_at, fs2.name AS species_name,
                   rt.name AS rarity_name
            FROM catch_log cl
            JOIN fish_species fs2 ON fs2.id = cl.fish_species_id
            JOIN rarity_tiers rt ON rt.id = cl.rarity_id
            WHERE cl.player_id = :pid
            ORDER BY cl.caught_at DESC LIMIT 10
        ');
        $stmt->execute([':pid' => $playerId]);
        $catches = $stmt->fetchAll();

        // Remove sensitive fields
        unset($player['password_hash'], $player['setup_token'], $player['token_expires']);

        require_once __DIR__ . '/PairingAuth.php';
        $avatars = PairingAuth::linkedAvatars($playerId);

        return [
            'player'  => $player,
            'avatars' => $avatars,
            'bait'    => $bait,
            'lines'   => $lines,
            'spots'   => $spots,
            'catches' => $catches,
        ];
    }

    /**
     * The canonical account lookup: always resolve a player this way before
     * doing anything with a name or UUID someone gave you. Tiered exact match
     * (player id, any linked avatar UUID, username) and only then a partial
     * match on usernames, display names, avatar names and UUIDs. Exact match
     * returns one account; otherwise every candidate.
     */
    public static function findAccount(string $query): array {
        $pdo = db();
        $q = trim($query);
        if ($q === '') json_error('Enter a name, username, UUID or player id');

        $ids = [];
        $how = 'partial';
        if (ctype_digit($q)) {
            $s = $pdo->prepare('SELECT id FROM players WHERE id = :id');
            $s->execute([':id' => (int)$q]);
            if ($id = $s->fetchColumn()) { $ids = [(int)$id]; $how = 'player id'; }
        }
        if (!$ids && preg_match('/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i', $q)) {
            $s = $pdo->prepare('SELECT player_id FROM player_uuids WHERE uuid = :u');
            $s->execute([':u' => strtolower($q)]);
            if ($id = $s->fetchColumn()) { $ids = [(int)$id]; $how = 'avatar uuid'; }
        }
        if (!$ids) {
            $s = $pdo->prepare('SELECT id FROM players WHERE username = :u');
            $s->execute([':u' => $q]);
            if ($id = $s->fetchColumn()) { $ids = [(int)$id]; $how = 'username'; }
        }
        if (!$ids) {
            $like = '%' . $q . '%';
            $s = $pdo->prepare('
                SELECT DISTINCT p.id FROM players p
                LEFT JOIN player_uuids pu ON pu.player_id = p.id
                WHERE p.username LIKE :a OR p.display_name LIKE :b OR pu.avatar_name LIKE :c OR pu.uuid LIKE :d
                ORDER BY p.id LIMIT 25
            ');
            $s->execute([':a' => $like, ':b' => $like, ':c' => $like, ':d' => $like]);
            $ids = array_map('intval', $s->fetchAll(PDO::FETCH_COLUMN));
        }

        require_once __DIR__ . '/PairingAuth.php';
        $out = [];
        foreach ($ids as $id) {
            $s = $pdo->prepare('SELECT id, uuid, username, display_name, level, is_admin, is_banned, created_at, last_login, last_fished
                                  FROM players WHERE id = :id');
            $s->execute([':id' => $id]);
            $row = $s->fetch();
            if (!$row) continue;
            $row['avatars'] = PairingAuth::linkedAvatars($id);
            $out[] = $row;
        }
        return ['match' => $how, 'accounts' => $out];
    }

    public static function updatePlayer(int $playerId, array $data): array {
        $pdo = db();
        $allowed = ['level','xp','fishing_points','is_admin','is_banned','spot_limit_override','display_name'];
        $sets = [];
        $params = [':id' => $playerId];

        foreach ($allowed as $field) {
            if (array_key_exists($field, $data)) {
                $val = $data[$field];
                if ($field === 'spot_limit_override' && ($val === '' || $val === 'null')) {
                    $sets[] = "$field = NULL";
                } else {
                    $sets[] = "$field = :$field";
                    $params[":$field"] = $val;
                }
            }
        }

        if (empty($sets)) json_error('Nothing to update');

        $sql = 'UPDATE players SET ' . implode(', ', $sets) . ' WHERE id = :id';
        $stmt = $pdo->prepare($sql);
        $stmt->execute($params);

        return ['message' => 'Player updated', 'rows_affected' => $stmt->rowCount()];
    }

    public static function grantBait(int $playerId, int $baitId, int $qty): array {
        $stmt = db()->prepare('
            INSERT INTO player_bait (player_id, bait_id, quantity)
            VALUES (:pid, :bid, :qty)
            ON DUPLICATE KEY UPDATE quantity = quantity + :qty2
        ');
        $stmt->execute([':pid' => $playerId, ':bid' => $baitId, ':qty' => $qty, ':qty2' => $qty]);
        return ['message' => "Granted $qty bait"];
    }

    public static function grantLine(int $playerId, int $lineId): array {
        $stmt = db()->prepare('
            INSERT IGNORE INTO player_lines (player_id, line_id) VALUES (:pid, :lid)
        ');
        $stmt->execute([':pid' => $playerId, ':lid' => $lineId]);
        return ['message' => 'Line granted'];
    }

    // ═══════════════════════════════════════
    // FISHING SPOTS
    // ═══════════════════════════════════════

    public static function listSpots(string $search = '', string $view = 'active'): array {
        $pdo = db();
        $conditions = [];
        $params = [];
        // Archive filter
        if ($view === 'archived') {
            $conditions[] = 'fs.archived = 1';
        } else {
            $conditions[] = 'fs.archived = 0 AND NOT (fs.setup_complete = 0 AND fs.setup_prim IS NOT NULL)';   // not spots still being set up
        }
        if ($search !== '') {
            $conditions[] = '(fs.name LIKE :s OR fs.region_name LIKE :s2 OR p.display_name LIKE :s3)';
            $params[':s']  = "%$search%";
            $params[':s2'] = "%$search%";
            $params[':s3'] = "%$search%";
        }
        $where = 'WHERE ' . implode(' AND ', $conditions);
        $stmt = $pdo->prepare("
            SELECT fs.*, wt.name AS water_type, p.display_name AS owner_name
            FROM fishing_spots fs
            JOIN water_types wt ON wt.id = fs.water_type_id
            LEFT JOIN players p ON p.id = fs.player_id
            $where
            ORDER BY fs.id ASC
        ");
        $stmt->execute($params);
        return ['spots' => $stmt->fetchAll()];
    }

    /**
     * Restore an archived spot to active list (inactive state).
     */
    public static function unarchiveSpot(int $spotId): array {
        db()->prepare('
            UPDATE fishing_spots
            SET archived = 0, archived_at = NULL, is_active = 0
            WHERE id = :id
        ')->execute([':id' => $spotId]);
        return ['message' => 'Spot un-archived (now inactive)'];
    }

    public static function updateSpot(int $spotId, array $data): array {
        $pdo = db();
        $allowed = ['name','water_type_id','is_active','is_system','player_id','region_name','spot_level','min_level'];
        $sets = [];
        $params = [':id' => $spotId];

        foreach ($allowed as $field) {
            if (array_key_exists($field, $data)) {
                $val = $data[$field];
                if ($field === 'player_id' && ($val === '' || $val === 'null')) {
                    $sets[] = "player_id = NULL";
                } else {
                    $sets[] = "$field = :$field";
                    $params[":$field"] = $val;
                }
            }
        }

        if (empty($sets)) json_error('Nothing to update');

        // Auto-update loot_modifier when spot_level is set
        if (array_key_exists('spot_level', $data)) {
            $newLevel = max(1, (int)$data['spot_level']);
            $newMod   = Fishing::lootModifierForLevel($newLevel);
            $sets[]             = 'loot_modifier = :loot_modifier';
            $params[':loot_modifier'] = $newMod;
            $sets[]             = 'spot_level_ready = 0';
        }

        $sql = 'UPDATE fishing_spots SET ' . implode(', ', $sets) . ' WHERE id = :id';
        $stmt = $pdo->prepare($sql);
        $stmt->execute($params);

        return ['message' => 'Spot updated'];
    }

    public static function deleteSpot(int $spotId): array {
        $pdo = db();
        // Archive instead of delete — catch history and leaderboards stay intact
        $pdo->prepare('
            UPDATE fishing_spots
            SET archived = 1, archived_at = UTC_TIMESTAMP(), is_active = 0
            WHERE id = :id
        ')->execute([':id' => $spotId]);
        return ['message' => 'Spot archived', 'deleted' => true];
    }

    // ═══════════════════════════════════════
    // GAME BALANCE
    // ═══════════════════════════════════════

    public static function listFishSpecies(): array {
        $stmt = db()->query('
            SELECT fs.*, rt.name AS rarity_name, rt.base_xp AS rarity_base_xp
            FROM fish_species fs
            JOIN rarity_tiers rt ON rt.id = fs.rarity_id
            ORDER BY fs.id
        ');
        return ['fish' => $stmt->fetchAll()];
    }

    public static function updateFish(int $fishId, array $data): array {
        $allowed = ['line_tolerance','min_weight','max_weight','fight_power','fight_stamina',
                     'fight_speed','fight_unpredictability','base_points','is_active'];
        $sets = [];
        $params = [':id' => $fishId];

        foreach ($allowed as $field) {
            if (array_key_exists($field, $data)) {
                $sets[] = "$field = :$field";
                $params[":$field"] = $data[$field];
            }
        }

        if (empty($sets)) json_error('Nothing to update');

        $sql = 'UPDATE fish_species SET ' . implode(', ', $sets) . ' WHERE id = :id';
        $stmt = db()->prepare($sql);
        $stmt->execute($params);
        return ['message' => 'Fish updated'];
    }

    public static function listLineTypes(): array {
        return ['lines' => db()->query('SELECT * FROM line_types ORDER BY sort_order')->fetchAll()];
    }

    public static function updateLine(int $lineId, array $data): array {
        $allowed = ['weight_lb','visibility','min_level','cost_points','name','description'];
        $sets = [];
        $params = [':id' => $lineId];

        foreach ($allowed as $field) {
            if (array_key_exists($field, $data)) {
                $sets[] = "$field = :$field";
                $params[":$field"] = $data[$field];
            }
        }

        if (empty($sets)) json_error('Nothing to update');

        $sql = 'UPDATE line_types SET ' . implode(', ', $sets) . ' WHERE id = :id';
        $stmt = db()->prepare($sql);
        $stmt->execute($params);
        return ['message' => 'Line type updated'];
    }

    public static function listBaitTypes(): array {
        return ['bait' => db()->query('SELECT * FROM bait_types ORDER BY id')->fetchAll()];
    }

    public static function updateBait(int $baitId, array $data): array {
        $allowed = ['name','description','shop_price','shop_quantity','catch_rate_mod','rarity_mod','gather_location','shop_enabled'];
        $sets = [];
        $params = [':id' => $baitId];

        foreach ($allowed as $field) {
            if (array_key_exists($field, $data)) {
                $sets[] = "$field = :$field";
                $params[":$field"] = $data[$field];
            }
        }

        if (empty($sets)) json_error('Nothing to update');

        $sql = 'UPDATE bait_types SET ' . implode(', ', $sets) . ' WHERE id = :id';
        $stmt = db()->prepare($sql);
        $stmt->execute($params);
        return ['message' => 'Bait type updated'];
    }

    public static function listBaitAffinity(int $fishId): array {
        $stmt = db()->prepare('
            SELECT fba.*, bt.name AS bait_name
            FROM fish_bait_affinity fba
            JOIN bait_types bt ON bt.id = fba.bait_id
            WHERE fba.fish_id = :fid
            ORDER BY bt.name
        ');
        $stmt->execute([':fid' => $fishId]);
        return ['affinities' => $stmt->fetchAll()];
    }

    public static function setBaitAffinity(int $fishId, int $baitId, float $affinity): array {
        $stmt = db()->prepare('
            INSERT INTO fish_bait_affinity (fish_id, bait_id, affinity)
            VALUES (:fid, :bid, :aff)
            ON DUPLICATE KEY UPDATE affinity = :aff2
        ');
        $stmt->execute([':fid' => $fishId, ':bid' => $baitId, ':aff' => $affinity, ':aff2' => $affinity]);
        return ['message' => 'Affinity set'];
    }

    // ═══════════════════════════════════════
    // STATS & ANNOUNCEMENTS
    // ═══════════════════════════════════════

    public static function globalStats(): array {
        $pdo = db();
        return [
            'total_players'  => (int)$pdo->query('SELECT COUNT(*) FROM players')->fetchColumn(),
            'active_players' => (int)$pdo->query('SELECT COUNT(*) FROM players WHERE last_fished > DATE_SUB(UTC_TIMESTAMP(), INTERVAL 7 DAY)')->fetchColumn(),
            'total_catches'  => (int)$pdo->query('SELECT COALESCE(SUM(total_catches),0) FROM players')->fetchColumn(),
            'total_casts'    => (int)$pdo->query('SELECT COALESCE(SUM(total_casts),0) FROM players')->fetchColumn(),
            'total_spots'    => (int)$pdo->query('SELECT COUNT(*) FROM fishing_spots WHERE is_active=1')->fetchColumn(),
            'total_fish_held'=> (int)$pdo->query("SELECT COUNT(*) FROM player_fish WHERE status='held'")->fetchColumn(),
        ];
    }

    public static function listAnnouncements(): array {
        return ['announcements' => db()->query('
            SELECT a.id, a.title, COALESCE(a.body, a.message) AS body, a.priority, a.is_active,
                   a.starts_at, a.expires_at, a.created_at, p.display_name AS author
            FROM announcements a
            LEFT JOIN players p ON p.id = a.created_by
            ORDER BY a.created_at DESC
        ')->fetchAll()];
    }

    /**
     * The admin panel offers info / warning / urgent; the column is
     * low / normal / high / urgent. `message` is filled too, for the
     * `announcements` API that reads it.
     */
    public static function createAnnouncement(int $adminId, string $title, string $body, string $priority = 'info', ?string $expiresAt = null): array {
        $map = ['info' => 'normal', 'warning' => 'high', 'urgent' => 'urgent',
                'low' => 'low', 'normal' => 'normal', 'high' => 'high'];
        $pri = $map[strtolower(trim($priority))] ?? 'normal';
        $title = mb_substr(trim($title), 0, 150);
        $body = trim($body);
        $stmt = db()->prepare('
            INSERT INTO announcements (title, body, message, priority, created_by, expires_at, is_active)
            VALUES (:t, :b, :m, :p, :aid, :exp, 1)
        ');
        $stmt->execute([
            ':t' => $title, ':b' => $body, ':m' => $title !== '' ? "{$title}: {$body}" : $body,
            ':p' => $pri, ':aid' => $adminId, ':exp' => ($expiresAt ?: null),
        ]);
        return ['message' => 'Announcement created', 'id' => (int)db()->lastInsertId()];
    }

    public static function toggleAnnouncement(int $annId, bool $active): array {
        $stmt = db()->prepare('UPDATE announcements SET is_active = :a WHERE id = :id');
        $stmt->execute([':a' => $active ? 1 : 0, ':id' => $annId]);
        return ['message' => $active ? 'Activated' : 'Deactivated'];
    }

    public static function deleteAnnouncement(int $annId): array {
        $stmt = db()->prepare('DELETE FROM announcements WHERE id = :id');
        $stmt->execute([':id' => $annId]);
        return ['message' => 'Announcement deleted'];
    }
}
