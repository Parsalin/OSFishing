<?php
/**
 * Fishing Game - Quest Manager
 * What is on offer, accepting, progress and rewards.
 */

require_once __DIR__ . '/bootstrap.php';
require_once __DIR__ . '/FishJournal.php';

class Quest {

    /**
     * Four kinds, as on Fertility:
     *  - board:  shared by everyone. Taking one puts a new quest in its slot,
     *            and the whole board changes every UTC day. A finished one
     *            rests REST_DAYS for that player; at most MAX_BOARD at once.
     *  - daily / weekly: each player's own picks for the UTC day / ISO week.
     *            Unfinished ones run out with it.
     *  - chain:  ordered steps; finishing one starts the next.
     * Rewards are paid the moment the last requirement is met.
     */
    const CHAINS = [
        1 => ['Pond days', 'Where everybody starts.'],
        2 => ['River life', 'Faster water, faster fish.'],
        3 => ['Lake legends', 'Deep, still, and full of stories.'],
        4 => ['Out to sea', 'Bring a strong line.'],
        5 => ['Master angler', 'A bit of everything.'],
    ];
    const DAILY_PICKS  = 2;
    const WEEKLY_PICKS = 1;
    const MAX_BOARD    = 5;
    const REST_DAYS    = 3;
    const BOARD_SLOTS  = 6;    // stored; BOARD_BASE of them show on a quiet day
    const BOARD_BASE   = 3;

    /** Everything on the Quests page. */
    public static function overview(int $playerId, int $level): array {
        $running = self::running($playerId);
        $out = ['today' => [], 'week' => [], 'board' => [], 'chains' => self::chains($playerId, $level, $running),
                'day_ends' => gmdate('Y-m-d H:i:s', self::period('daily')[1]),
                'week_ends' => gmdate('Y-m-d H:i:s', self::period('weekly')[1])];
        foreach (['today' => 'daily', 'week' => 'weekly'] as $key => $kind) {
            foreach (self::picks($playerId, $level, $kind) as $q) {
                $out[$key][] = self::card($playerId, $q, $q['done'] ? 'done' : (isset($running[(int)$q['id']]) ? 'active' : 'open'), $running);
            }
        }
        // Taken from the board, or a daily or weekly from before today's picks: still yours to finish.
        $shown = array_merge(array_column($out['today'], 'id'), array_column($out['week'], 'id'));
        $out['taken'] = [];
        foreach ($running as $id => $r) {
            if ($r['kind'] !== 'chain' && !in_array($id, $shown, true)) $out['taken'][] = self::card($playerId, $r['quest'], 'active', $running);
        }
        $full = self::boardCount($running) >= self::MAX_BOARD;
        foreach (self::boardQuests() as $q) {
            $id = (int)$q['id'];
            if (isset($running[$id])) continue;   // already under "taken"
            $back   = self::restsUntil($playerId, $id);
            $status = $level < (int)$q['min_level'] ? 'level' : ($back ? 'resting' : ($full ? 'full' : 'open'));
            $out['board'][] = self::card($playerId, $q, $status, $running) + ['back_on' => $back ? gmdate('Y-m-d H:i:s', $back) : null];
        }
        return $out;
    }

    /** Every quest this player could accept right now, as one list. */
    public static function getAvailable(int $playerId, int $playerLevel): array {
        $o = self::overview($playerId, $playerLevel);
        $all = array_merge(...array_map(static fn($c) => $c['steps'], $o['chains'] ?: [['steps' => []]]));
        $out = [];
        foreach (array_merge($o['today'], $all, $o['board'], $o['week']) as $q) {
            if ($q['status'] !== 'open') continue;
            $q['repeat_type'] = in_array($q['kind'], ['daily', 'weekly'], true) ? $q['kind'] : 'none';
            $q['is_daily']    = $q['kind'] === 'daily';
            $q['is_weekly']   = $q['kind'] === 'weekly';
            $out[] = $q;
        }
        return $out;
    }

    /** A player's running quests with progress. */
    public static function getActive(int $playerId): array {
        $stmt = db()->prepare('
            SELECT pq.*, q.title, q.description, q.quest_type, q.repeat_type, q.quest_group, q.quest_tier, q.kind
              FROM player_quests pq
              JOIN quests q ON q.id = pq.quest_id
             WHERE pq.player_id = :pid AND pq.status = \'active\'
               AND (pq.expires_at IS NULL OR pq.expires_at > UTC_TIMESTAMP())
             ORDER BY pq.accepted_at DESC
        ');
        $stmt->execute([':pid' => $playerId]);
        $rows = $stmt->fetchAll();
        foreach ($rows as &$r) {
            $r['rewards']  = self::getRewards((int)$r['quest_id']);
            $r['progress'] = self::getProgress((int)$r['id'], $playerId);
        }
        unset($r);
        return $rows;
    }

    /**
     * Pay quests that are finished but unpaid (from when rewards had to be
     * claimed) and close the ones whose day or week is over. Returns what
     * was paid, to tell the player.
     */
    public static function settle(int $playerId): array {
        $stmt = db()->prepare('SELECT id, quest_id FROM player_quests WHERE player_id = :pid AND status = \'active\'');
        $stmt->execute([':pid' => $playerId]);
        $paid = [];
        foreach ($stmt->fetchAll() as $r) {
            if (self::checkAllComplete((int)$r['id']) && ($msg = self::finish($playerId, (int)$r['id'])) !== null) $paid[] = $msg;
        }
        db()->prepare('
            UPDATE player_quests SET status = \'failed\'
             WHERE player_id = :pid AND status = \'active\' AND expires_at IS NOT NULL AND expires_at <= UTC_TIMESTAMP()
        ')->execute([':pid' => $playerId]);
        return $paid;
    }

    /**
     * Accept a quest that is on offer to this player.
     */
    public static function accept(int $playerId, int $questId, int $playerLevel): array {
        $pdo = db();
        $stmt = $pdo->prepare('SELECT * FROM quests WHERE id = :id AND is_active = 1');
        $stmt->execute([':id' => $questId]);
        $quest = $stmt->fetch();
        if (!$quest) json_error('Quest not found');
        if ($playerLevel < (int)$quest['min_level']) json_error("Requires level {$quest['min_level']}");

        $pdo->beginTransaction();
        try {
            // One accept at a time per player: a double click can't take two.
            $pdo->prepare('SELECT id FROM players WHERE id = :id FOR UPDATE')->execute([':id' => $playerId]);
            $error = self::whyNot($playerId, $quest, $playerLevel);
            if ($error !== null) {
                $pdo->rollBack();
                json_error($error);
            }
            $started = self::start($playerId, $quest);
            $pdo->commit();
        } catch (\Throwable $e) {
            if ($pdo->inTransaction()) $pdo->rollBack();
            throw $e;
        }
        if ($quest['kind'] === 'board') self::rerollSlotOf($questId);

        // Tutorial advancement: notify HUD if waiting on this step
        Tutorial::pushEvent($playerId, 'quest_accepted', ['quest_title' => $quest['title']]);

        return $started + ['quest_title' => $quest['title'], 'message' => "Quest accepted: {$quest['title']}"];
    }

    /** Why this player can't take this quest now, or null. */
    private static function whyNot(int $playerId, array $quest, int $level): ?string {
        $id = (int)$quest['id'];
        $running = self::running($playerId);
        if (isset($running[$id])) return 'You are already on that quest';
        if ($quest['kind'] === 'board') {
            if (!in_array($id, array_map(static fn($q) => (int)$q['id'], self::boardQuests()), true)) return 'Someone just took that one. Have another look at the board.';
            if (self::restsUntil($playerId, $id)) return 'You did that one lately. It comes back in a few days.';
            if (self::boardCount($running) >= self::MAX_BOARD) return 'You have ' . self::MAX_BOARD . ' quests from the board already. Finish one first.';
            return null;
        }
        if ($quest['kind'] === 'chain') {
            foreach (self::chains($playerId, $level, $running) as $c) {
                foreach ($c['steps'] as $s) if ($s['id'] === $id) return $s['status'] === 'open' ? null : ($s['status'] === 'done' ? 'You finished that quest' : 'Finish the step before it first');
            }
            return 'Quest not found';
        }
        foreach (self::picks($playerId, $level, $quest['kind']) as $q) {
            if ((int)$q['id'] === $id) return $q['done'] ? 'You finished that one. Something new comes ' . ($quest['kind'] === 'daily' ? 'tomorrow.' : 'next week.') : null;
        }
        return 'That quest is not one of yours ' . ($quest['kind'] === 'daily' ? 'today' : 'this week');
    }

    /** Put a quest on the player's list, with empty progress. */
    private static function start(int $playerId, array $quest): array {
        $pdo = db();
        $period = $ends = null;
        if (in_array($quest['kind'], ['daily', 'weekly'], true)) {
            [$period, $end] = self::period($quest['kind']);
            $ends = gmdate('Y-m-d H:i:s', $end);
        } elseif ($quest['time_limit']) {
            $ends = gmdate('Y-m-d H:i:s', time() + (int)$quest['time_limit'] * 60);
        }
        $pdo->prepare('INSERT INTO player_quests (player_id, quest_id, accepted_at, expires_at, period_key) VALUES (:p, :q, UTC_TIMESTAMP(), :e, :k)')
            ->execute([':p' => $playerId, ':q' => $quest['id'], ':e' => $ends, ':k' => $period]);
        $id = (int)$pdo->lastInsertId();
        $pdo->prepare('INSERT INTO player_quest_progress (player_quest_id, requirement_id, current_count) SELECT :pq, id, 0 FROM quest_requirements WHERE quest_id = :q')
            ->execute([':pq' => $id, ':q' => $quest['id']]);
        return ['player_quest_id' => $id, 'expires_at' => $ends];
    }

    // ═══════════════════════════════════════
    // WHAT IS ON OFFER
    // ═══════════════════════════════════════

    /** quest id => ['row' => player_quests id, 'kind', 'quest'] for everything under way. */
    private static function running(int $playerId): array {
        $s = db()->prepare('
            SELECT q.*, pq.id AS pq_id, pq.expires_at
              FROM player_quests pq JOIN quests q ON q.id = pq.quest_id
             WHERE pq.player_id = :p AND pq.status = \'active\' AND (pq.expires_at IS NULL OR pq.expires_at > UTC_TIMESTAMP())
             ORDER BY pq.accepted_at
        ');
        $s->execute([':p' => $playerId]);
        $out = [];
        foreach ($s->fetchAll() as $r) $out[(int)$r['id']] = ['row' => (int)$r['pq_id'], 'kind' => $r['kind'], 'quest' => $r];
        return $out;
    }

    private static function boardCount(array $running): int {
        return count(array_filter($running, static fn($r) => $r['kind'] === 'board'));
    }

    private static function card(int $playerId, array $q, string $status, array $running): array {
        $id  = (int)$q['id'];
        $run = $running[$id] ?? null;
        return [
            'id' => $id, 'title' => $q['title'], 'description' => $q['description'], 'kind' => $q['kind'],
            'min_level' => (int)$q['min_level'], 'status' => $status,
            'rewards' => array_column(self::getRewards($id), 'description'),
            'player_quest_id' => $run ? $run['row'] : null,
            'ends' => $run ? $run['quest']['expires_at'] : null,
            'progress' => $run ? self::getProgress($run['row'], $playerId) : [],
        ];
    }

    /** [period key, end timestamp] of this UTC day or ISO week. */
    private static function period(string $kind): array {
        $day = strtotime(gmdate('Y-m-d') . ' 00:00:00 UTC');
        return $kind === 'weekly'
            ? ['w' . gmdate('o-\WW'), $day + (8 - (int)gmdate('N')) * 86400]
            : ['d' . gmdate('Y-m-d'), $day + 86400];
    }

    /**
     * This player's dailies or weekly: what they took this period, topped up
     * to the usual number. The order is a hash of player and period, so it is
     * the same on every look without storing it. One per quest group, at the
     * highest tier their level allows.
     */
    private static function picks(int $playerId, int $level, string $kind): array {
        $pdo = db();
        [$period] = self::period($kind);
        $s = $pdo->prepare('
            SELECT q.*, MAX(pq.status = \'completed\') AS done
              FROM player_quests pq JOIN quests q ON q.id = pq.quest_id
             WHERE pq.player_id = :p AND pq.period_key = :k AND q.kind = :kind AND pq.status IN (\'active\', \'completed\')
             GROUP BY q.id ORDER BY MIN(pq.id)
        ');
        $s->execute([':p' => $playerId, ':k' => $period, ':kind' => $kind]);
        $picks = $s->fetchAll();

        $groups = array_column($picks, 'quest_group');
        $s = $pdo->prepare('
            SELECT * FROM quests
             WHERE kind = :kind AND is_active = 1 AND min_level <= :l AND (season IS NULL OR season = :s)
             ORDER BY quest_tier DESC
        ');
        $s->execute([':kind' => $kind, ':l' => $level, ':s' => self::getCurrentSeason()]);
        $best = [];
        foreach ($s->fetchAll() as $q) $best[$q['quest_group'] ?: 'q' . $q['id']] ??= $q;
        uksort($best, static fn($a, $b) => strcmp(md5("$playerId|$period|$a"), md5("$playerId|$period|$b")));
        foreach ($best as $group => $q) {
            if (count($picks) >= ($kind === 'daily' ? self::DAILY_PICKS : self::WEEKLY_PICKS)) break;
            if (!in_array($group, $groups, true)) $picks[] = $q + ['done' => 0];
        }
        foreach ($picks as &$q) $q['done'] = (bool)(int)$q['done'];
        unset($q);
        return $picks;
    }

    /** Every chain with its steps: done, active, open, level (needs a higher level) or later. */
    private static function chains(int $playerId, int $level, array $running): array {
        $pdo = db();
        $s = $pdo->prepare('SELECT DISTINCT quest_id FROM player_quests WHERE player_id = :p AND status = \'completed\'');
        $s->execute([':p' => $playerId]);
        $done = array_flip(array_map('intval', $s->fetchAll(PDO::FETCH_COLUMN)));

        $out = [];
        foreach ($pdo->query("SELECT * FROM quests WHERE kind = 'chain' AND is_active = 1 AND chain_id IS NOT NULL ORDER BY chain_id, chain_order")->fetchAll() as $q) {
            $c = (int)$q['chain_id'];
            $out[$c] ??= ['id' => $c, 'title' => self::CHAINS[$c][0] ?? 'Quest', 'summary' => self::CHAINS[$c][1] ?? '', 'done' => 0, 'steps' => []];
            $id = (int)$q['id'];
            // The next one opens when nothing before it is unfinished.
            $before = array_filter($out[$c]['steps'], static fn($s) => $s['status'] !== 'done');
            $status = isset($running[$id]) ? 'active'
                : (isset($done[$id]) ? 'done'
                : ($before ? 'later' : ($level < (int)$q['min_level'] ? 'level' : 'open')));
            if ($status === 'done') $out[$c]['done']++;
            $out[$c]['steps'][] = self::card($playerId, $q, $status, $running);
        }
        return array_values($out);
    }

    // ── The board ──

    /** The quests showing on the board now. Fills and turns it over when due. */
    private static function boardQuests(): array {
        $pdo  = db();
        $read = static fn(): array => $pdo->query('
            SELECT b.slot, b.assigned_at, q.*
              FROM quest_board b JOIN quests q ON q.id = b.quest_id AND q.is_active = 1 AND q.kind = \'board\'
             ORDER BY b.slot
        ')->fetchAll();
        $fresh = static fn(array $rows): bool => count($rows) >= self::BOARD_SLOTS
            && min(array_column($rows, 'assigned_at')) >= gmdate('Y-m-d 00:00:00');

        $rows = $read();
        if (!$fresh($rows)) {
            // One request turns the board over; the others wait and read it.
            $got = (int)$pdo->query("SELECT GET_LOCK('osf_quest_board', 3)")->fetchColumn();
            try {
                if ($got && !$fresh($read())) {
                    $have = [];
                    for ($slot = 1; $slot <= self::BOARD_SLOTS; $slot++) $have[] = self::fillSlot($slot, $have, array_map('intval', array_column($rows, 'id')));
                }
            } finally {
                if ($got) $pdo->query("SELECT RELEASE_LOCK('osf_quest_board')")->fetchColumn();
            }
            $rows = $read();
        }
        // More people fishing, more on the board.
        $busy = (int)$pdo->query('SELECT COUNT(*) FROM players WHERE last_fished > UTC_TIMESTAMP() - INTERVAL 1 DAY')->fetchColumn();
        $show = min(self::BOARD_SLOTS, self::BOARD_BASE + intdiv($busy, 5));
        return array_values(array_filter($rows, static fn($r) => (int)$r['slot'] <= $show));
    }

    /**
     * Put a new quest in a slot: none that is on the board, and not one of
     * $avoid if there is a choice. Slot 1 always suits a beginner and slot 2
     * a low level, so the board has something for everyone.
     */
    private static function fillSlot(int $slot, array $onBoard, array $avoid): int {
        $pdo = db();
        $max = [1 => 1, 2 => 4][$slot] ?? 99;
        $s = $pdo->prepare("SELECT id FROM quests WHERE kind = 'board' AND is_active = 1 AND min_level <= :l");
        $s->execute([':l' => $max]);
        $fit = array_values(array_diff(array_map('intval', $s->fetchAll(PDO::FETCH_COLUMN)), $onBoard));
        $new = array_values(array_diff($fit, $avoid)) ?: $fit;
        $id  = $new ? $new[random_int(0, count($new) - 1)] : null;
        $pdo->prepare('REPLACE INTO quest_board (slot, quest_id, assigned_at) VALUES (:s, :q, UTC_TIMESTAMP())')->execute([':s' => $slot, ':q' => $id]);
        return (int)$id;
    }

    /** Someone took this quest: something else takes its place. */
    private static function rerollSlotOf(int $questId): void {
        $pdo = db();
        if (!(int)$pdo->query("SELECT GET_LOCK('osf_quest_board', 3)")->fetchColumn()) return;
        try {
            $slots = $pdo->query('SELECT slot, quest_id FROM quest_board')->fetchAll(PDO::FETCH_KEY_PAIR);
            $slot = array_search($questId, array_map('intval', $slots), true);
            if ($slot !== false) self::fillSlot((int)$slot, array_map('intval', array_values($slots)), []);
        } finally {
            $pdo->query("SELECT RELEASE_LOCK('osf_quest_board')")->fetchColumn();
        }
    }

    /** When a finished board quest is back for this player (timestamp), or null if it is. */
    private static function restsUntil(int $playerId, int $questId): ?int {
        $s = db()->prepare('SELECT MAX(completed_at) FROM player_quests WHERE player_id = :p AND quest_id = :q AND status = \'completed\'');
        $s->execute([':p' => $playerId, ':q' => $questId]);
        $last = $s->fetchColumn();
        if (!$last) return null;
        $back = strtotime(substr((string)$last, 0, 10) . ' 00:00:00 UTC') + self::REST_DAYS * 86400;
        return $back > time() ? $back : null;
    }

    // ═══════════════════════════════════════
    // PROGRESS
    // Each returns lines for the HUD: ['quest_title','progress','complete'] and,
    // for a finished quest, ['ready_to_claim' => true, 'message'] (the HUD's
    // name for "show this message"; the reward is already paid).
    // ═══════════════════════════════════════

    /** Called by Fishing::confirmCatch after the catch is in catch_log. */
    public static function trackCatch(int $playerId, int $fishSpeciesId, float $weight, int $spotId, ?int $baitUsedId, ?int $waterTypeId, ?int $rarityId = null): array {
        return self::track($playerId, 'catch', static function (array $req) use ($playerId, $fishSpeciesId, $weight, $spotId, $baitUsedId, $waterTypeId, $rarityId): int {
            if ($req['fish_species_id'] && (int)$req['fish_species_id'] !== $fishSpeciesId) return 0;
            if ($req['water_type_id'] && (int)$req['water_type_id'] !== $waterTypeId) return 0;
            if ($req['bait_required_id'] && (int)$req['bait_required_id'] !== $baitUsedId) return 0;
            if ($req['spot_id'] && (int)$req['spot_id'] !== $spotId) return 0;
            if ($req['min_weight'] && $weight < (float)$req['min_weight']) return 0;
            if (!empty($req['min_rarity_id']) && $rarityId !== null && $rarityId < (int)$req['min_rarity_id']) return 0;
            if (!(int)$req['distinct_species']) return 1;
            // Different kinds: this one counts if it is the first of its kind since accepting.
            $s = db()->prepare('
                SELECT COUNT(*) FROM catch_log cl LEFT JOIN fishing_spots sp ON sp.id = cl.spot_id
                 WHERE cl.player_id = :p AND cl.fish_species_id = :f AND cl.caught_at >= :since
                   AND (:w IS NULL OR sp.water_type_id = :w2)
            ');
            $s->execute([':p' => $playerId, ':f' => $fishSpeciesId, ':since' => $req['accepted_at'], ':w' => $req['water_type_id'], ':w2' => $req['water_type_id']]);
            return (int)$s->fetchColumn() <= 1 ? 1 : 0;
        });
    }

    /** Called by GatherPoint::gather after each gather tick. */
    public static function trackGather(int $playerId, int $amount): array {
        return self::track($playerId, 'gather', static fn() => $amount);
    }

    /** At the prep table: 'chop' (fish chopped) or 'make' (things that worked). Returns finished-quest messages. */
    public static function trackCraft(int $playerId, string $type, int $amount): array {
        return array_values(array_filter(array_column(self::track($playerId, $type, static fn() => $amount), 'message')));
    }

    /** Add $gain(requirement) to every open requirement of this type, and pay what that finishes. */
    private static function track(int $playerId, string $type, callable $gain): array {
        $s = db()->prepare('
            SELECT qr.*, pqp.id AS progress_id, pqp.current_count, pq.id AS pq_id, pq.accepted_at, q.title
              FROM player_quests pq
              JOIN quests q ON q.id = pq.quest_id
              JOIN player_quest_progress pqp ON pqp.player_quest_id = pq.id AND pqp.is_complete = 0
              JOIN quest_requirements qr ON qr.id = pqp.requirement_id AND qr.track_type = :t
             WHERE pq.player_id = :p AND pq.status = \'active\'
               AND (pq.expires_at IS NULL OR pq.expires_at > UTC_TIMESTAMP())
             ORDER BY pq.id, qr.id
        ');
        $s->execute([':p' => $playerId, ':t' => $type]);
        $updates = [];
        $touched = [];
        foreach ($s->fetchAll() as $req) {
            $n = $gain($req);
            if ($n < 1) continue;
            $need  = (int)$req['quantity'];
            $count = min($need, (int)$req['current_count'] + $n);
            db()->prepare('UPDATE player_quest_progress SET current_count = :c, is_complete = :d WHERE id = :id')
                ->execute([':c' => $count, ':d' => $count >= $need ? 1 : 0, ':id' => $req['progress_id']]);
            $updates[] = ['quest_title' => $req['title'], 'progress' => "$count/$need", 'complete' => $count >= $need];
            $touched[(int)$req['pq_id']] = $req['title'];
        }
        foreach ($touched as $pqId => $title) {
            if (!self::checkAllComplete($pqId)) continue;
            $msg = self::finish($playerId, $pqId);
            if ($msg !== null) $updates[] = ['quest_title' => $title, 'ready_to_claim' => true, 'message' => $msg . "\n"];
        }
        return $updates;
    }

    /**
     * Pay a finished quest and, in a chain, start the next step. Null if
     * another request already did.
     */
    private static function finish(int $playerId, int $playerQuestId): ?string {
        $pdo = db();
        $s = $pdo->prepare('SELECT q.* FROM player_quests pq JOIN quests q ON q.id = pq.quest_id WHERE pq.id = :id AND pq.player_id = :p');
        $s->execute([':id' => $playerQuestId, ':p' => $playerId]);
        $quest = $s->fetch();
        if (!$quest) return null;

        $own = !$pdo->inTransaction();
        if ($own) $pdo->beginTransaction();
        try {
            $rewards = self::completeQuest($playerId, $playerQuestId, (int)$quest['id']);
            if ($rewards === null) {
                if ($own) $pdo->rollBack();
                return null;
            }
            $msg = "Quest complete: {$quest['title']}! " . implode(', ', $rewards);
            if ($quest['kind'] === 'chain') {
                $l = $pdo->prepare('SELECT level FROM players WHERE id = :p');
                $l->execute([':p' => $playerId]);
                $running = self::running($playerId);
                foreach (self::chains($playerId, (int)$l->fetchColumn(), $running) as $c) {
                    if ($c['id'] !== (int)$quest['chain_id']) continue;
                    foreach ($c['steps'] as $step) {
                        if ($step['status'] !== 'open') continue;
                        $n = $pdo->prepare('SELECT * FROM quests WHERE id = :id');
                        $n->execute([':id' => $step['id']]);
                        self::start($playerId, $n->fetch());
                        $msg .= "\nNext: {$step['title']}";
                        break;
                    }
                }
            }
            if ($own) $pdo->commit();
            return $msg;
        } catch (\Throwable $e) {
            if ($own && $pdo->inTransaction()) $pdo->rollBack();
            throw $e;
        }
    }

    /** Kept for pages opened before rewards were paid by themselves. */
    public static function claimRewards(int $playerId, int $playerQuestId): array {
        $paid = self::settle($playerId);
        if (!$paid) json_error('Nothing to collect. Rewards are paid as soon as a quest is done.');
        return ['message' => implode("\n", $paid), 'rewards' => []];
    }

    /**
     * Turn in fish toward a quest requirement.
     * Consumes fish from inventory.
     */
    public static function turnInFish(int $playerId, int $playerQuestId, int $requirementId, array $fishIds): array {
        $pdo = db();
        $pdo->beginTransaction();

        try {
            // Validate quest ownership and status
            $stmt = $pdo->prepare('
                SELECT pq.*, q.title FROM player_quests pq
                JOIN quests q ON q.id = pq.quest_id
                WHERE pq.id = :id AND pq.player_id = :pid AND pq.status = \'active\'
                FOR UPDATE
            ');
            $stmt->execute([':id' => $playerQuestId, ':pid' => $playerId]);
            $pq = $stmt->fetch();

            if (!$pq) {
                $pdo->rollBack();
                json_error('Quest not active');
            }

            // Get the requirement
            $stmt = $pdo->prepare('SELECT * FROM quest_requirements WHERE id = :id AND quest_id = :qid');
            $stmt->execute([':id' => $requirementId, ':qid' => $pq['quest_id']]);
            $req = $stmt->fetch();

            if (!$req) {
                $pdo->rollBack();
                json_error('Invalid requirement');
            }

            // Get current progress
            $stmt = $pdo->prepare('
                SELECT * FROM player_quest_progress
                WHERE player_quest_id = :pqid AND requirement_id = :rid
            ');
            $stmt->execute([':pqid' => $playerQuestId, ':rid' => $requirementId]);
            $progress = $stmt->fetch();

            if ((int)$progress['is_complete']) {
                $pdo->rollBack();
                json_error('This requirement is already complete');
            }

            $needed = (int)$req['quantity'] - (int)$progress['current_count'];
            $accepted = 0;

            foreach ($fishIds as $fishId) {
                if ($accepted >= $needed) break;

                // Get fish and validate against requirement
                $stmt = $pdo->prepare('
                    SELECT * FROM player_fish
                    WHERE id = :id AND player_id = :pid AND status = \'held\'
                ');
                $stmt->execute([':id' => (int)$fishId, ':pid' => $playerId]);
                $fish = $stmt->fetch();

                if (!$fish) continue;
                if ((int)$fish['traded']) continue;   // bought fish never count

                // Check species match
                if ($req['fish_species_id'] && (int)$fish['fish_species_id'] !== (int)$req['fish_species_id']) continue;

                // Check weight threshold
                if ($req['min_weight'] && (float)$fish['weight'] < (float)$req['min_weight']) continue;

                // Check spot requirement
                if ($req['spot_id'] && (int)$fish['spot_id'] !== (int)$req['spot_id']) continue;

                // Check bait requirement
                if ($req['bait_required_id'] && (int)$fish['bait_used_id'] !== (int)$req['bait_required_id']) continue;

                // Fish qualifies — consume it
                $stmt = $pdo->prepare('
                    UPDATE player_fish
                    SET status = \'quest\', quest_id = :qid
                    WHERE id = :id
                ');
                $stmt->execute([':qid' => $pq['quest_id'], ':id' => $fish['id']]);
                $accepted++;
            }

            if ($accepted === 0) {
                $pdo->rollBack();
                json_error('None of those fish meet the requirement');
            }

            // Update progress
            $newCount = (int)$progress['current_count'] + $accepted;
            $isComplete = $newCount >= (int)$req['quantity'] ? 1 : 0;

            $stmt = $pdo->prepare('
                UPDATE player_quest_progress
                SET current_count = :cnt, is_complete = :done
                WHERE player_quest_id = :pqid AND requirement_id = :rid
            ');
            $stmt->execute([
                ':cnt'  => $newCount,
                ':done' => $isComplete,
                ':pqid' => $playerQuestId,
                ':rid'  => $requirementId,
            ]);

            // Check if all requirements are now complete
            $allComplete = self::checkAllComplete($playerQuestId);
            $rewards = null;

            if ($allComplete) {
                $rewards = self::completeQuest($playerId, $playerQuestId, (int)$pq['quest_id']);
                if ($rewards === null) {
                    $pdo->rollBack();
                    json_error('Quest rewards already claimed');
                }
            }

            $pdo->commit();

            return [
                'fish_accepted'  => $accepted,
                'progress'       => "{$newCount}/{$req['quantity']}",
                'req_complete'   => (bool)$isComplete,
                'quest_complete' => $allComplete,
                'rewards'        => $rewards,
                'message'        => $allComplete
                    ? "Quest complete: {$pq['title']}!"
                    : "Turned in {$accepted} fish. Progress: {$newCount}/{$req['quantity']}",
            ];

        } catch (\Throwable $e) {
            if ($pdo->inTransaction()) $pdo->rollBack();
            throw $e;
        }
    }

    /**
     * Check if all requirements for a player quest are complete.
     */
    private static function checkAllComplete(int $playerQuestId): bool {
        $stmt = db()->prepare('
            SELECT COUNT(*) as total,
                   SUM(is_complete) as done
            FROM player_quest_progress
            WHERE player_quest_id = :pqid
        ');
        $stmt->execute([':pqid' => $playerQuestId]);
        $row = $stmt->fetch();
        return (int)$row['total'] === (int)$row['done'];
    }

    /**
     * Complete a quest and grant rewards. Runs inside the caller's
     * transaction. Returns null, granting nothing, when the quest is no
     * longer active (a concurrent request already claimed it).
     */
    private static function completeQuest(int $playerId, int $playerQuestId, int $questId): ?array {
        $pdo = db();

        // Mark complete; only the request that flips it from active pays out
        $stmt = $pdo->prepare('
            UPDATE player_quests SET status = \'completed\', completed_at = UTC_TIMESTAMP()
            WHERE id = :id AND status = \'active\'
        ');
        $stmt->execute([':id' => $playerQuestId]);
        if ($stmt->rowCount() !== 1) return null;

        // Get and grant rewards
        $rewards = self::getRewards($questId);
        $granted = [];

        foreach ($rewards as $r) {
            switch ($r['reward_type']) {
                case 'points':
                    Player::addPoints($playerId, (int)$r['reward_value']);
                    $granted[] = "{$r['reward_value']} Fishing Points";
                    break;

                case 'xp':
                    $lvl = Player::awardXP($playerId, (int)$r['reward_value']);
                    $granted[] = "{$r['reward_value']} XP";
                    if ($lvl) $granted[] = "Level up! Now level {$lvl['new_level']}";
                    break;

                case 'bait':
                    if ($r['reward_ref_id']) {
                        $stmt = $pdo->prepare('
                            INSERT INTO player_bait (player_id, bait_id, quantity)
                            VALUES (:pid, :bid, :qty)
                            ON DUPLICATE KEY UPDATE quantity = LEAST(quantity + :qty2, :max)
                        ');
                        $stmt->execute([
                            ':pid' => $playerId,
                            ':bid' => $r['reward_ref_id'],
                            ':qty' => $r['reward_value'],
                            ':qty2'=> $r['reward_value'],
                            ':max' => MAX_BAIT_STACK,
                        ]);
                        $granted[] = $r['description'] ?: "{$r['reward_value']} bait";
                    }
                    break;

                case 'rod':
                    if ($r['reward_ref_id']) {
                        $stmt = $pdo->prepare('
                            INSERT IGNORE INTO player_rods (player_id, rod_id)
                            VALUES (:pid, :rid)
                        ');
                        $stmt->execute([':pid' => $playerId, ':rid' => $r['reward_ref_id']]);
                        $granted[] = "New rod unlocked!";
                    }
                    break;

                case 'title':
                    if ($r['reward_title']) {
                        $stmt = $pdo->prepare('
                            INSERT IGNORE INTO player_titles (player_id, title, source)
                            VALUES (:pid, :title, \'quest\')
                        ');
                        $stmt->execute([':pid' => $playerId, ':title' => $r['reward_title']]);
                        $granted[] = "Title earned: {$r['reward_title']}";
                    }
                    break;

                case 'buff_item':
                    if ($r['reward_ref_id']) {
                        $qty = max(1, (int)$r['reward_value']);
                        Buff::grantItem($playerId, (int)$r['reward_ref_id'], $qty);
                        // Get item name
                        $stmt = $pdo->prepare('SELECT name FROM buff_items WHERE id = :id');
                        $stmt->execute([':id' => $r['reward_ref_id']]);
                        $itemName = $stmt->fetchColumn() ?: 'buff item';
                        $granted[] = "{$qty}x {$itemName}";
                    }
                    break;
            }
        }

        return $granted;
    }

    /**
     * Fail a quest (timed out or abandoned).
     */
    private static function failQuest(int $playerQuestId): void {
        $stmt = db()->prepare('UPDATE player_quests SET status = \'failed\' WHERE id = :id');
        $stmt->execute([':id' => $playerQuestId]);
    }

    /**
     * Abandon a quest voluntarily.
     */
    public static function abandon(int $playerId, int $playerQuestId): array {
        $pdo = db();

        $stmt = $pdo->prepare('
            SELECT pq.*, q.title FROM player_quests pq
            JOIN quests q ON q.id = pq.quest_id
            WHERE pq.id = :id AND pq.player_id = :pid AND pq.status = \'active\'
        ');
        $stmt->execute([':id' => $playerQuestId, ':pid' => $playerId]);
        $pq = $stmt->fetch();

        if (!$pq) {
            json_error('Quest not found or not active');
        }

        // Return any fish consumed by this quest back to held
        $stmt = $pdo->prepare('
            UPDATE player_fish SET status = \'held\', quest_id = NULL
            WHERE player_id = :pid AND quest_id = :qid AND status = \'quest\'
        ');
        $stmt->execute([':pid' => $playerId, ':qid' => $pq['quest_id']]);
        $returned = $stmt->rowCount();

        $stmt = $pdo->prepare('UPDATE player_quests SET status = \'abandoned\' WHERE id = :id');
        $stmt->execute([':id' => $playerQuestId]);

        return [
            'message'       => "Abandoned quest: {$pq['title']}",
            'fish_returned' => $returned,
        ];
    }

    /**
     * Get completed quests history.
     */
    public static function getCompleted(int $playerId): array {
        $pdo = db();

        // Get unique completed quests with count, most recent first
        $stmt = $pdo->prepare('
            SELECT
                q.id AS quest_id,
                q.title,
                q.description,
                q.repeat_type,
                q.quest_group,
                q.quest_tier,
                COUNT(pq.id) AS times_completed,
                MAX(pq.completed_at) AS completed_at
            FROM player_quests pq
            JOIN quests q ON q.id = pq.quest_id
            WHERE pq.player_id = :pid AND pq.status = \'completed\'
            GROUP BY q.id
            ORDER BY MAX(pq.completed_at) DESC
        ');
        $stmt->execute([':pid' => $playerId]);
        return $stmt->fetchAll();
    }

    // ── Helpers ──

    private static function getRewards(int $questId): array {
        $stmt = db()->prepare('SELECT * FROM quest_rewards WHERE quest_id = :qid');
        $stmt->execute([':qid' => $questId]);
        return $stmt->fetchAll();
    }

    /** Progress lines. A fish the player hasn't found yet stays ???. */
    private static function getProgress(int $playerQuestId, int $playerId): array {
        $stmt = db()->prepare('
            SELECT pqp.id, pqp.current_count, pqp.is_complete, qr.description AS req_description,
                   qr.quantity AS required_qty, qr.fish_species_id, fs.name AS fish_name
            FROM player_quest_progress pqp
            JOIN quest_requirements qr ON qr.id = pqp.requirement_id
            LEFT JOIN fish_species fs ON fs.id = qr.fish_species_id
            WHERE pqp.player_quest_id = :pqid
            ORDER BY qr.id
        ');
        $stmt->execute([':pqid' => $playerQuestId]);
        $rows = $stmt->fetchAll();
        foreach ($rows as &$r) {
            if ($r['fish_name'] && !FishJournal::knows($playerId, (int)$r['fish_species_id'])) {
                $r['req_description'] = str_ireplace($r['fish_name'], '???', (string)$r['req_description']);
            }
            unset($r['fish_name'], $r['fish_species_id']);
        }
        unset($r);
        return $rows;
    }

    private static function getCurrentSeason(): string {
        $month = (int)gmdate('n');
        if ($month >= 3 && $month <= 5) return 'spring';
        if ($month >= 6 && $month <= 8) return 'summer';
        if ($month >= 9 && $month <= 11) return 'fall';
        return 'winter';
    }
}
