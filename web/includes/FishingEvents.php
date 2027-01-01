<?php
/**
 * FishingEvents.php - Events players host at a fishing spot.
 *
 * An event is a name, a time and a spot; the page adds the hypergrid link and
 * the spot's live buffs. A host picks a spot they own or a system spot, on a
 * grid that is approved and shown on "Where to fish" (Grid::mapHosts), so an
 * event never advertises a grid an admin has hidden. That is checked again
 * whenever events are listed: closing the spot or the grid hides the event.
 *
 * Weekly events are one row; the next date is worked out on read. They stop
 * after REPEAT_WEEKS unless the host saves them again.
 *
 * Later (Matthew): a spot setting that lets others host there.
 */

require_once __DIR__ . '/bootstrap.php';
require_once __DIR__ . '/Grid.php';
require_once __DIR__ . '/Buff.php';
require_once __DIR__ . '/AdminAlerts.php';

class FishingEvents
{
    const MAX_PER_HOST = 3;
    const MIN_MINUTES  = 30;
    const MAX_MINUTES  = 360;
    const MAX_AHEAD    = 60;    // days
    const REPEAT_WEEKS = 12;
    const WEEK         = 604800;

    /** Everything on now or still to come, soonest first. */
    public static function upcoming(int $limit = 100): array {
        return array_slice(self::fetch('', []), 0, $limit);
    }

    public static function atSpot(int $spotId): array {
        return self::fetch(' AND e.spot_id = :s', [':s' => $spotId]);
    }

    /** One event, with its spot's live buffs while it is on. $viewer may be null. */
    public static function detail(int $id, ?array $viewer): array {
        $e = self::fetch(' AND e.id = :e', [':e' => $id])[0] ?? null;
        if (!$e) json_error('This event is over, or was called off.', 404);
        $e['buffs'] = $e['live'] ? array_map(
            static fn($b) => ['name' => $b['buff_name'], 'minutes' => (int)$b['mins_remaining']],
            Buff::getSpotBuffs($e['spot_id'])['buffs']
        ) : [];
        $mine = $viewer && $e['host_id'] === (int)$viewer['id'];
        return ['event' => $e, 'can_edit' => $mine, 'can_cancel' => $mine || ($viewer && (int)$viewer['is_admin'] === 1)];
    }

    /** The host form: spots this player may host at, and the event being changed. */
    public static function form(array $player, int $eventId): array {
        $event = null;
        if ($eventId) {
            $s = db()->prepare('SELECT * FROM fishing_events WHERE id = :e AND host_id = :p AND cancelled_at IS NULL');
            $s->execute([':e' => $eventId, ':p' => $player['id']]);
            $event = $s->fetch();
            if (!$event) json_error('This event is over, or was called off.', 404);
            $event['starts_at'] = gmdate('Y-m-d H:i:s', self::next($event)[0] ?? time());
        }
        return ['spots' => self::hostable((int)$player['id']), 'event' => $event,
                'mine' => self::fetch(' AND e.host_id = :h', [':h' => $player['id']]), 'max' => self::MAX_PER_HOST];
    }

    /** May this player host here? Decides whether the spot page offers it. */
    public static function canHost(int $playerId, int $spotId): bool {
        return in_array($spotId, array_column(self::hostable($playerId), 'id'), true);
    }

    /** Add an event, or change one ($eventId). */
    public static function save(array $player, int $eventId, array $in): array {
        $pid   = (int)$player['id'];
        $title = self::clean((string)($in['title'] ?? ''), 60, false);
        $text  = self::clean((string)($in['description'] ?? ''), 600, true);
        $spot  = (int)($in['spot_id'] ?? 0);
        $mins  = (int)($in['minutes'] ?? 0);
        // Only a full ISO time with its zone: strtotime() also reads words like "x" as now.
        $at    = (string)($in['starts_at'] ?? '');
        $start = preg_match('/^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:\d\d)$/', $at) ? strtotime($at) : false;
        if (mb_strlen($title) < 3) json_error('Give your event a name.');
        if (!$start) json_error('Choose when it starts.');
        if ($start < time() - 900) json_error('That time has passed. Choose a later one.');
        if ($start > time() + self::MAX_AHEAD * 86400) json_error('Choose a day within the next ' . self::MAX_AHEAD . ' days.');
        if ($mins < self::MIN_MINUTES || $mins > self::MAX_MINUTES) json_error('An event lasts from half an hour to six hours.');
        if (!self::canHost($pid, $spot)) json_error('You can host at your own open spots and at system spots, on an approved grid.', 403);

        $row = [':s' => $spot, ':t' => $title, ':d' => $text, ':at' => gmdate('Y-m-d H:i:s', $start), ':m' => $mins,
                ':r' => ($in['weekly'] ?? '') === '1' ? gmdate('Y-m-d H:i:s', $start + self::REPEAT_WEEKS * self::WEEK) : null];
        $pdo = db();
        $pdo->beginTransaction();
        try {
            // One save at a time per host, so the limit holds.
            $pdo->prepare('SELECT id FROM players WHERE id = :p FOR UPDATE')->execute([':p' => $pid]);
            if ($eventId) {
                $s = $pdo->prepare('SELECT 1 FROM fishing_events WHERE id = :e AND host_id = :p AND cancelled_at IS NULL');
                $s->execute([':e' => $eventId, ':p' => $pid]);
                $error = $s->fetchColumn() ? null : 'This event is over, or was called off.';
            } else {
                $error = self::openCount($pid) >= self::MAX_PER_HOST ? 'You have ' . self::MAX_PER_HOST . ' events coming up already.' : null;
            }
            if ($error) {
                $pdo->rollBack();
                json_error($error, 409);
            }
            if ($eventId) {
                $pdo->prepare('UPDATE fishing_events SET spot_id = :s, title = :t, description = :d, starts_at = :at, minutes = :m, repeat_until = :r WHERE id = :e')
                    ->execute($row + [':e' => $eventId]);
            } else {
                $pdo->prepare('INSERT INTO fishing_events (host_id, spot_id, title, description, starts_at, minutes, repeat_until) VALUES (:h, :s, :t, :d, :at, :m, :r)')
                    ->execute($row + [':h' => $pid]);
                $eventId = (int)$pdo->lastInsertId();
            }
            $pdo->commit();
        } catch (\Throwable $e) {
            if ($pdo->inTransaction()) $pdo->rollBack();
            throw $e;
        }
        return ['event_id' => $eventId, 'message' => 'Your event is on the Events page'];
    }

    /** Its host or an admin calls it off. A weekly one stops for good. */
    public static function cancel(array $player, int $eventId): array {
        $s = db()->prepare('UPDATE fishing_events SET cancelled_at = UTC_TIMESTAMP() WHERE id = :e AND cancelled_at IS NULL AND (host_id = :p OR :a = 1)');
        $s->execute([':e' => $eventId, ':p' => $player['id'], ':a' => (int)$player['is_admin']]);
        if ($s->rowCount() !== 1) json_error('This event is over, or was called off.', 404);
        return ['message' => 'The event is called off'];
    }

    /** A player says something is wrong with an event: one alert a day per event. */
    public static function report(array $player, int $eventId): array {
        $e = self::detail($eventId, null)['event'];
        AdminAlerts::send('event_reported',
            "{$player['display_name']} reported the event \"{$e['title']}\" by {$e['host']}. You can call it off on its page.",
            '/?page=event&event_id=' . $eventId, ['event_id' => $eventId, 'by' => (int)$player['id']], 'event_reported:' . $eventId, 24);
        return ['message' => 'Thanks. An admin will have a look.'];
    }

    // ═══════════════════════════════════════
    // HELPERS
    // ═══════════════════════════════════════

    /** SQL list of grid hosts events may be on, with its params; null if none. */
    private static function hostList(): ?array {
        $params = [];
        foreach (array_values(Grid::mapHosts()) as $i => $host) $params[":g$i"] = $host;
        return $params ? [implode(',', array_keys($params)), $params] : null;
    }

    private static function hostable(int $playerId): array {
        if (!$list = self::hostList()) return [];
        $s = db()->prepare("
            SELECT fs.id, fs.name, fs.region_name, fs.is_system, wt.name AS water_type
              FROM fishing_spots fs JOIN water_types wt ON wt.id = fs.water_type_id
             WHERE (fs.is_system = 1 OR fs.player_id = :p) AND fs.is_active = 1 AND fs.archived = 0 AND fs.setup_complete = 1
               AND fs.grid_name IN ({$list[0]})
             ORDER BY fs.is_system, fs.name
        ");
        $s->execute($list[1] + [':p' => $playerId]);
        return array_map(static fn($r) => ['id' => (int)$r['id'], 'is_system' => (int)$r['is_system']] + $r, $s->fetchAll());
    }

    private static function fetch(string $and, array $params): array {
        if (!$list = self::hostList()) return [];
        $s = db()->prepare("
            SELECT e.*, p.display_name AS host, fs.name AS spot, fs.region_name, fs.grid_name, fs.min_level AS spot_level,
                   COALESCE(fs.arrive_x, fs.pos_x) AS pos_x, COALESCE(fs.arrive_y, fs.pos_y) AS pos_y, COALESCE(fs.arrive_z, fs.pos_z) AS pos_z, wt.name AS water_type,
                   g.nickname, g.hop_gateway, g.grid_identity
              FROM fishing_events e
              JOIN players p ON p.id = e.host_id AND p.is_banned = 0
              JOIN fishing_spots fs ON fs.id = e.spot_id AND fs.is_active = 1 AND fs.archived = 0
              JOIN water_types wt ON wt.id = fs.water_type_id
              JOIN grids g ON g.grid_name = fs.grid_name
             WHERE e.cancelled_at IS NULL AND fs.grid_name IN ({$list[0]})
               AND COALESCE(e.repeat_until, e.starts_at) > UTC_TIMESTAMP() - INTERVAL 1 DAY $and
        ");
        $s->execute($list[1] + $params);
        $out = [];
        foreach ($s->fetchAll() as $r) {
            if (!$when = self::next($r)) continue;
            $at = implode('/', array_map(static fn($k) => (string)round((float)$r[$k]), ['pos_x', 'pos_y', 'pos_z']));
            $out[] = [
                'id' => (int)$r['id'], 'title' => $r['title'], 'description' => $r['description'],
                'host_id' => (int)$r['host_id'], 'host' => $r['host'],
                'starts_at' => gmdate('Y-m-d H:i:s', $when[0]), 'ends_at' => gmdate('Y-m-d H:i:s', $when[1]),
                'live' => $when[0] <= time(), 'weekly_until' => $r['repeat_until'],
                'spot_id' => (int)$r['spot_id'], 'spot' => $r['spot'], 'water_type' => $r['water_type'], 'spot_level' => (int)$r['spot_level'],
                'region' => $r['region_name'], 'grid' => $r['nickname'] ?: $r['grid_identity'],
                'hop' => $r['hop_gateway'] && $r['region_name'] ? "hop://{$r['hop_gateway']}/" . rawurlencode($r['region_name']) . "/$at" : null,
            ];
        }
        usort($out, static fn($a, $b) => strcmp($a['starts_at'], $b['starts_at']));
        return $out;
    }

    /** [start, end] of the date that is on now or next, or null if it is over. */
    private static function next(array $e): ?array {
        $start = strtotime($e['starts_at'] . ' UTC');
        $long  = (int)$e['minutes'] * 60;
        if ($start + $long <= time() && $e['repeat_until']) {
            $start += (int)(floor((time() - $start - $long) / self::WEEK) + 1) * self::WEEK;
            if ($start >= strtotime($e['repeat_until'] . ' UTC')) return null;
        }
        return $start + $long > time() ? [$start, $start + $long] : null;
    }

    /** Events not over yet, listed or not: a closed spot doesn't free a place. */
    private static function openCount(int $playerId): int {
        $s = db()->prepare('SELECT * FROM fishing_events WHERE host_id = :p AND cancelled_at IS NULL');
        $s->execute([':p' => $playerId]);
        return count(array_filter($s->fetchAll(), static fn($e) => self::next($e) !== null));
    }

    private static function clean(string $t, int $max, bool $lines): string {
        $t = (string)preg_replace($lines ? '/[^\P{C}\n]/u' : '/\p{C}/u', $lines ? '' : ' ', str_replace("\r", '', $t));
        return mb_substr(trim((string)preg_replace('/\n{3,}/', "\n\n", $t)), 0, $max);
    }
}
