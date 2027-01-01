<?php
/**
 * Durable delivery for server-initiated pushes.
 *
 * The rule, applied to every push path:
 *
 *     queue on empty callback URL; live POST on non-empty; REQUEUE on failure.
 *
 * Previously each push did a fire-and-forget POST and dropped the message if it
 * failed, so a transient blip silently lost a buff notification and grids that
 * deny llRequestURL() could never be pushed to at all. Now nothing is lost:
 * anything undelivered sits in push_queue and flushes on the target's next
 * inbound contact (hud_status / register_callback / prim_heartbeat).
 *
 * Two kinds of payload, which must be treated differently:
 *
 *   - Collapsible (equip_update): a snapshot of current state. Queueing five
 *     and replaying all five is pointless and wrong — only the newest matters,
 *     so a new one replaces any pending row with the same target and type.
 *   - Non-collapsible (buff_active, buff_expired, tutorial_event): discrete
 *     events. Every one must be delivered, in creation order.
 */

require_once __DIR__ . '/bootstrap.php';

class PushQueue {

    /** Give up on a message after this many failed attempts. */
    const MAX_ATTEMPTS = 8;

    /** Discard anything older than this regardless of attempts. */
    const MAX_AGE_HOURS = 48;

    /** Most messages to deliver in one flush, so an inbound request stays fast. */
    const FLUSH_BATCH = 12;

    /** Payload 'type' values that are state snapshots rather than events. */
    // spot_refresh only says "re-read your settings": one pending is enough.
    private static $collapsible = ['equip_update', 'spot_refresh'];

    public static function isCollapsible(string $pushType): bool {
        return in_array($pushType, self::$collapsible, true);
    }

    // ── Enqueue ───────────────────────────────────────────────

    /**
     * Queue a push for a player. Safe to call when the player has no callback
     * URL — that is the case this exists for.
     */
    public static function queueForPlayer(int $playerId, array $payload): void {
        self::insert('player', $playerId, null, null, $payload);
    }

    /**
     * Queue a push for an in-world prim, identified the same way
     * PrimCallback addresses them.
     */
    public static function queueForPrim(string $primType, int $refId, array $payload): void {
        self::insert('prim', null, $primType, $refId, $payload);
    }

    private static function insert(
        string $kind, ?int $playerId, ?string $primType, ?int $refId, array $payload
    ): void {
        $pushType = (string)($payload['type'] ?? 'unknown');
        $collapse = self::isCollapsible($pushType);
        $pdo      = db();

        // A collapsible push supersedes any pending one for the same target.
        // Delete-then-insert rather than UPDATE so the new row sorts last in
        // creation order alongside any events queued in between.
        if ($collapse) {
            if ($kind === 'player') {
                $pdo->prepare('DELETE FROM push_queue
                               WHERE target_kind = "player" AND player_id = :pid
                                 AND push_type = :pt')
                    ->execute([':pid' => $playerId, ':pt' => $pushType]);
            } else {
                $pdo->prepare('DELETE FROM push_queue
                               WHERE target_kind = "prim" AND prim_type = :ptype
                                 AND ref_id = :rid AND push_type = :pt')
                    ->execute([':ptype' => $primType, ':rid' => $refId, ':pt' => $pushType]);
            }
        }

        $pdo->prepare('
            INSERT INTO push_queue
                (target_kind, player_id, prim_type, ref_id, push_type, collapsible, payload)
            VALUES (:kind, :pid, :ptype, :rid, :pt, :col, :payload)
        ')->execute([
            ':kind'    => $kind,
            ':pid'     => $playerId,
            ':ptype'   => $primType,
            ':rid'     => $refId,
            ':pt'      => $pushType,
            ':col'     => $collapse ? 1 : 0,
            ':payload' => json_encode($payload),
        ]);
    }

    // ── Transport ─────────────────────────────────────────────

    /**
     * POST a payload to a callback URL.
     * Returns true only on a 2xx. Never throws — callers decide what a
     * failure means.
     */
    public static function post(string $url, array $payload, int $timeout = 3): array {
        // A grid whose sims report a private address gets its pushes sent to
        // the public host an admin (or Grid::checkPush) set for it.
        require_once __DIR__ . '/Grid.php';
        return self::postRaw(Grid::rewritePushUrl($url), $payload, $timeout);
    }

    /** POST and read what the object answers: ['ok', 'code', 'dead', 'err', 'body']. */
    public static function ask(string $url, array $payload, int $timeout = 6): array {
        require_once __DIR__ . '/Grid.php';
        $ch = self::handle(Grid::rewritePushUrl($url), $payload, $timeout);
        $body = curl_exec($ch);
        $res = self::result($ch) + ['body' => is_string($body) ? substr($body, 0, 4096) : ''];
        curl_close($ch);
        return $res;
    }

    /** POST to exactly this URL, no host rewrite. */
    public static function postRaw(string $url, array $payload, int $timeout = 3): array {
        $ch = self::handle($url, $payload, $timeout);
        curl_exec($ch);
        $res = self::result($ch);
        curl_close($ch);
        return $res;
    }

    /**
     * Where a push may go: http(s) only, to a public address. Returns the
     * curl RESOLVE entry that pins the host to the address checked here (so
     * DNS can't swap in another one between check and connect), or null when
     * the target is loopback, private, link-local or reserved (audit item 30:
     * a registered URL must not aim the server at itself or its network).
     * Private sim addresses never get here unrewritten when an admin set a
     * public host for the grid (Grid::rewritePushUrl).
     */
    private static function pinnedTarget(string $url): ?string {
        $p = parse_url($url);
        $scheme = strtolower((string)($p['scheme'] ?? ''));
        $host = strtolower(trim((string)($p['host'] ?? ''), '[]'));
        if (!in_array($scheme, ['http', 'https'], true) || $host === '') return null;
        $port = (int)($p['port'] ?? ($scheme === 'https' ? 443 : 80));

        if (filter_var($host, FILTER_VALIDATE_IP) !== false) {
            $ip = $host;
        } else {
            $ip = gethostbyname($host);
            if ($ip === $host) return null;   // no A record
        }
        $public = filter_var($ip, FILTER_VALIDATE_IP, FILTER_FLAG_NO_PRIV_RANGE | FILTER_FLAG_NO_RES_RANGE);
        if ($public === false) return null;
        return $host . ':' . $port . ':' . (str_contains($ip, ':') ? "[$ip]" : $ip);
    }

    private static function handle(string $url, array $payload, int $timeout) {
        $pin = self::pinnedTarget($url);
        // A refused target gets a URL curl rejects without connecting, so
        // callers see an ordinary failure (and the push queues).
        $ch = curl_init($pin === null ? 'blocked://refused-target/' : $url);
        curl_setopt($ch, CURLOPT_PROTOCOLS_STR, 'http,https');
        curl_setopt($ch, CURLOPT_REDIR_PROTOCOLS_STR, 'http,https');
        curl_setopt($ch, CURLOPT_FOLLOWLOCATION, false);
        if ($pin !== null) curl_setopt($ch, CURLOPT_RESOLVE, [$pin]);
        curl_setopt_array($ch, [
            CURLOPT_POST           => true,
            // Same flags as json_response(): the HUD's string parser doesn't
            // decode \uXXXX, so names and emoji must arrive as raw UTF-8.
            CURLOPT_POSTFIELDS     => json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES),
            CURLOPT_HTTPHEADER     => ['Content-Type: application/json'],
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_TIMEOUT        => $timeout,
            CURLOPT_CONNECTTIMEOUT => 2,
            CURLOPT_SSL_VERIFYPEER => false,
        ]);
        return $ch;
    }

    private static function result($ch): array {
        $code = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
        $err  = curl_error($ch);
        return [
            'ok'   => ($code >= 200 && $code < 300),
            'code' => $code,
            // A 404/410 means this specific URL is gone for good — the sim
            // dropped it. Anything else (0 = no connection, 5xx) is worth
            // retrying: the object may simply be in an offline region.
            'dead' => ($code === 404 || $code === 410),
            'err'  => $err !== '' ? substr($err, 0, 200) : ('HTTP ' . $code),
        ];
    }

    // ── Outbox: send after the reply ──────────────────────────
    //
    // A push made while handling a request (web equip, buff activation, ...)
    // used to POST before the reply, one at a time, each with a 3–5 s
    // timeout, so one sim in an offline region stalled the player's page.
    // Now pushes collect here and go out after fastcgi_finish_request():
    // different URLs in parallel (curl_multi), one URL's messages in order.

    /** @var array<string, list<array{0: array, 1: ?callable}>> url => pending sends */
    private static $outbox = [];
    /** @var list<callable> */
    private static $afterJobs = [];
    private static $armed = false;

    /**
     * POST $payload to $url after the reply is sent. $onDone receives the
     * same result array as post() and decides what a failure means.
     */
    public static function sendLater(string $url, array $payload, ?callable $onDone = null): void {
        self::$outbox[$url][] = [$payload, $onDone];
        self::arm();
    }

    /** Run $job after the reply is sent (after the outbox). Never throws. */
    public static function later(callable $job): void {
        self::$afterJobs[] = $job;
        self::arm();
    }

    private static function arm(): void {
        if (self::$armed) return;
        self::$armed = true;
        register_shutdown_function(static function () {
            if (function_exists('fastcgi_finish_request')) fastcgi_finish_request();
            try {
                self::drainOutbox();
            } catch (Throwable $e) {
                error_log('PushQueue outbox failed: ' . $e->getMessage());
            }
            foreach (self::$afterJobs as $job) {
                try { $job(); } catch (Throwable $e) { error_log('PushQueue after-reply job failed: ' . $e->getMessage()); }
            }
        });
    }

    private static function drainOutbox(): void {
        if (!self::$outbox) return;
        require_once __DIR__ . '/Grid.php';
        $mh = curl_multi_init();
        $inFlight = [];   // spl_object_id(handle) => [url, onDone, handle]

        $startNext = static function (string $url) use ($mh, &$inFlight) {
            if (empty(self::$outbox[$url])) { unset(self::$outbox[$url]); return; }
            [$payload, $onDone] = array_shift(self::$outbox[$url]);
            $ch = self::handle(Grid::rewritePushUrl($url), $payload, 5);
            curl_multi_add_handle($mh, $ch);
            $inFlight[spl_object_id($ch)] = [$url, $onDone, $ch];
        };

        foreach (array_keys(self::$outbox) as $url) $startNext($url);

        while ($inFlight) {
            curl_multi_exec($mh, $running);
            if ($running) curl_multi_select($mh, 1.0);
            while ($info = curl_multi_info_read($mh)) {
                $ch = $info['handle'];
                [$url, $onDone] = $inFlight[spl_object_id($ch)];
                unset($inFlight[spl_object_id($ch)]);
                $res = self::result($ch);
                curl_multi_remove_handle($mh, $ch);
                curl_close($ch);
                if ($onDone) {
                    try { $onDone($res); } catch (Throwable $e) { error_log('PushQueue onDone failed: ' . $e->getMessage()); }
                }
                $startNext($url);   // that URL's next message, in order
            }
        }
        curl_multi_close($mh);
    }

    // ── Flush ─────────────────────────────────────────────────

    /**
     * Deliver queued messages for a player. Called when the player's HUD makes
     * contact, so the URL is known-good at that moment.
     *
     * Returns the number delivered.
     */
    public static function flushPlayer(int $playerId, ?string $url = null): int {
        if ($url === null) {
            $stmt = db()->prepare('
                SELECT callback_url FROM hud_tokens
                WHERE player_id = :pid AND is_active = 1 AND revoked_at IS NULL
                  AND callback_url IS NOT NULL
                ORDER BY last_used DESC LIMIT 1
            ');
            $stmt->execute([':pid' => $playerId]);
            $url = $stmt->fetchColumn() ?: null;
        }
        if (!$url) return 0;

        $stmt = db()->prepare('
            SELECT * FROM push_queue
            WHERE target_kind = "player" AND player_id = :pid
              AND next_retry_at <= UTC_TIMESTAMP()
            ORDER BY created_at ASC, id ASC
            LIMIT ' . self::FLUSH_BATCH
        );
        $stmt->execute([':pid' => $playerId]);
        return self::deliver($stmt->fetchAll(), $url);
    }

    /**
     * Pull-based delivery: return queued payloads and remove them, instead of
     * POSTing. This is the only path that works for a HUD whose grid denies
     * llRequestURL() — it can never be pushed to, so it collects its messages
     * on its next outbound request (hud_status).
     *
     * Rows are deleted in the same transaction they are read, so two
     * concurrent requests cannot both receive the same message.
     */
    public static function takeForPlayer(int $playerId, int $limit = self::FLUSH_BATCH): array {
        $pdo = db();
        $pdo->beginTransaction();
        try {
            $stmt = $pdo->prepare('
                SELECT id, payload FROM push_queue
                WHERE target_kind = "player" AND player_id = :pid
                ORDER BY created_at ASC, id ASC
                LIMIT ' . (int)$limit . '
                FOR UPDATE
            ');
            $stmt->execute([':pid' => $playerId]);
            $rows = $stmt->fetchAll();

            if (!$rows) { $pdo->commit(); return []; }

            $ids  = array_column($rows, 'id');
            $in   = implode(',', array_map('intval', $ids));
            $pdo->exec("DELETE FROM push_queue WHERE id IN ({$in})");
            $pdo->commit();
        } catch (Throwable $e) {
            $pdo->rollBack();
            error_log('push_queue takeForPlayer failed: ' . $e->getMessage());
            return [];
        }

        $out = [];
        foreach ($rows as $r) {
            $p = json_decode($r['payload'], true);
            if (is_array($p)) $out[] = $p;
        }
        return $out;
    }

    /**
     * Deliver queued messages for a prim.
     */
    public static function flushPrim(string $primType, int $refId, string $url): int {
        $stmt = db()->prepare('
            SELECT * FROM push_queue
            WHERE target_kind = "prim" AND prim_type = :pt AND ref_id = :rid
              AND next_retry_at <= UTC_TIMESTAMP()
            ORDER BY created_at ASC, id ASC
            LIMIT ' . self::FLUSH_BATCH
        );
        $stmt->execute([':pt' => $primType, ':rid' => $refId]);
        return self::deliver($stmt->fetchAll(), $url);
    }

    /**
     * Send each row, removing it on success and backing it off on failure.
     */
    private static function deliver(array $rows, string $url): int {
        if (!$rows) return 0;

        $pdo  = db();
        $del  = $pdo->prepare('DELETE FROM push_queue WHERE id = :id');
        $fail = $pdo->prepare('
            UPDATE push_queue
               SET attempts = attempts + 1,
                   last_error = :err,
                   next_retry_at = DATE_ADD(UTC_TIMESTAMP(), INTERVAL :backoff SECOND)
             WHERE id = :id
        ');

        $sent = 0;
        foreach ($rows as $row) {
            $payload = json_decode($row['payload'], true);
            if (!is_array($payload)) {          // corrupt row, do not retry forever
                $del->execute([':id' => $row['id']]);
                continue;
            }

            $res = self::post($url, $payload);

            if ($res['ok']) {
                $del->execute([':id' => $row['id']]);
                $sent++;
                continue;
            }

            $attempts = (int)$row['attempts'] + 1;

            // Stop trying if the URL is gone, or we have tried long enough.
            // Everything else backs off exponentially (2s, 4s, 8s ... capped).
            if ($res['dead'] || $attempts >= self::MAX_ATTEMPTS) {
                $del->execute([':id' => $row['id']]);
                error_log("push_queue: giving up on #{$row['id']} ({$row['push_type']}) after {$attempts} attempts: {$res['err']}");
                continue;
            }

            $fail->execute([
                ':err'     => $res['err'],
                ':backoff' => min(3600, (int)pow(2, $attempts)),
                ':id'      => $row['id'],
            ]);

            // The URL is failing right now; no point hammering it with the
            // rest of this batch. They keep their place in the queue.
            break;
        }

        return $sent;
    }

    // ── Maintenance ───────────────────────────────────────────

    /**
     * Drop messages too old to be worth delivering. Called opportunistically,
     * the same way PrimCallback sweeps stale callbacks.
     */
    public static function sweep(): int {
        $stmt = db()->prepare('
            DELETE FROM push_queue
            WHERE created_at < DATE_SUB(UTC_TIMESTAMP(), INTERVAL :h HOUR)
        ');
        $stmt->execute([':h' => self::MAX_AGE_HOURS]);
        return $stmt->rowCount();
    }

    /** Queue depth, for the admin panel. */
    public static function stats(): array {
        return db()->query('
            SELECT push_type,
                   COUNT(*)      AS queued,
                   MAX(attempts) AS max_attempts,
                   MIN(created_at) AS oldest
              FROM push_queue
          GROUP BY push_type
          ORDER BY queued DESC
        ')->fetchAll();
    }
}
