<?php
/**
 * Lore notes: one short, true thing about one fish, found while fishing,
 * gathering bait or chopping.
 *
 * Only WHAT a note is about is stored (fish, topic, bait). The words are made
 * on read from the fish's own numbers, so a note stays true after a balance
 * change, and a rumor turns into a plain fact once that fish is caught.
 *
 * RULES
 *  - A fish the player has not caught (and doesn't know as a STARTER) is only
 *    ever a rumor: its name and id never leave the server.
 *  - A bought fish is no exception: its notes stay rumors, because they give
 *    away water and bait, and its page never shows those.
 *  - A bait outside OPEN_BAITS is only named to a player who has had it.
 *  - Notes can't be traded or given away. The daily tip is the one way to pass
 *    something on: a fisher tells a lower-level one fishing at the same spot
 *    one thing they know themselves. The game picks what. Guilds will later let a member
 *    share one they found that day, by choice; hence found_at and source.
 */

require_once __DIR__ . '/bootstrap.php';
require_once __DIR__ . '/FishJournal.php';
require_once __DIR__ . '/PairingAuth.php';

class Lore
{
    const PER_DAY = 3;

    /** Chance per catch, per gather, and per fish chopped, in percent. */
    const CHANCE = ['catch' => 5, 'gather' => 2, 'chop' => 3];

    /** This many catches since the last note and the next one is sure. With 5% that averages about 1 in 15. */
    const SURE_AFTER = 30;

    /** Of 100 notes, how many are about a fish you know, when there is a choice. */
    const FACT_PCT = 60;

    /** Baits everybody can see in the shop, at a bait point or in a starting recipe. The rest are discoveries. */
    const OPEN_BAITS = ['Earthworms', 'Grasshoppers', 'Crickets', 'Minnows', 'Cut Bait', 'Leeches', 'Corn Kernels',
                        'Shrimp', 'Bread Dough', 'Glow Grubs', 'Fish Chunks', 'Sweet Dough'];

    /** How well a fish must like a bait for a note to say so (FishJournal::taste 'likes' and 'loves'). */
    const LIKES = 1.5;
    const LOVES = 2.5;

    /** A rumor only brags about a fish that can reach this many lbs. */
    const BIG = 10;

    /** Two people are fishing together when both last cast at the same spot within this many minutes. */
    const TOGETHER_MIN = 30;

    /** Tips one player can be given in a day, from different people. */
    const TIPS_TAKEN = 3;

    /** What the HUD says. It has room for one short line. */
    const FOUND = [
        'catch'  => 'A note in a bottle! Read it in your journal.',
        'gather' => 'You found a scrap of paper! Read it in your journal.',
    ];

    /** About a fish you know. {fish} {bait} {when} {min} {max} {line}. Every line must hold for any fish. */
    const FACTS = [
        'loves'   => ['Tried everything on {fish}. {bait} won, easily.', 'For {fish}, bring {bait}. Trust me.', '{fish} can\'t say no to {bait}.'],
        'likes'   => ['Good luck today with {fish} on {bait}.', '{bait} worked on {fish}. Worth remembering.', '{fish} will come over for {bait}.'],
        'hours'   => ['Went after {fish} at {when}. Should have done that years ago.', 'Best time for {fish}: {when}. I nap the rest of the day.'],
        'anytime' => ['{fish} will bite at any hour. No need to get up early.', 'Morning or midnight, it makes no difference to {fish}.'],
        'season'  => ['My best days with {fish} were all in {when}.', 'Want {fish}? Wait for {when}.'],
        'size'    => ['The smallest {fish} I ever weighed was {min} lbs. The biggest was {max}.', '{fish}: from {min} lbs up to {max}. I have the scale to prove it.'],
        'line'    => ['{line} is as heavy as I dare go for {fish}. Anything it can see better, and it stays away.', '{fish} never noticed my {line}. It did notice the thicker stuff.'],
    ];

    /** The same, seen while chopping that fish. */
    const CHOPPED = [
        'loves'   => ['Its belly was full of {bait}. Nothing else.'],
        'likes'   => ['{bait} in its belly. So that is what it eats.'],
        'hours'   => ['By what it last ate, it feeds at {when}.'],
        'anytime' => ['It had been eating at all hours.'],
        'season'  => ['By the fat on it, it feeds best in {when}.'],
        'size'    => ['By its bones, this kind runs from {min} to {max} lbs.'],
        'line'    => ['Good eyes. It would miss a {line}, but nothing easier to see.'],
    ];

    /** About a fish you have never caught. Only {water}, {bait}, {when}, {max}: nothing that names it. */
    const RUMORS = [
        'bait'   => ['Something in the {water} keeps taking my {bait}. I never saw what.', 'Bring {bait} to the {water}. There is something there you have not met.'],
        'hours'  => ['Something stirs in the {water} at {when}. I only ever see the ripples.', 'Try the {water} at {when}. That is all I will say.'],
        'season' => ['The {water} has a secret, and it bites best in {when}.', 'Come back to the {water} in {when}. You will see.'],
        'size'   => ['There is something in the {water} that can reach {max} lbs. I had it on for a moment.', 'They laughed when I said {max} lbs. It is still out there in the {water}.'],
    ];

    // ═══════════════════════════════════════
    // FINDING
    // ═══════════════════════════════════════

    /** Maybe a note came up with this catch. Returns the line for the HUD, or ''. Call it after the catch is committed. */
    public static function onCatch(int $playerId, ?int $waterTypeId): string {
        return self::find($playerId, 'catch', self::CHANCE['catch'], null, $waterTypeId) ? self::FOUND['catch'] : '';
    }

    public static function onGather(int $playerId): string {
        return self::find($playerId, 'gather', self::CHANCE['gather']) ? self::FOUND['gather'] : '';
    }

    /** Something noticed about one of the fish just chopped (species ids, one per fish), or null. */
    public static function onChop(int $playerId, array $fishIds): ?array {
        $pct = 100 * (1 - (1 - self::CHANCE['chop'] / 100) ** count($fishIds));
        return self::find($playerId, 'chop', $pct, array_unique(array_map('intval', $fishIds)));
    }

    /** Never throws: a note must not cost anyone their fish. */
    private static function find(int $playerId, string $source, float $pct, ?array $onlyFish = null, ?int $water = null): ?array {
        $pdo = db();
        try {
            if (random_int(1, 10000) > $pct * 100 && !($source === 'catch' && self::isDue($pdo, $playerId))) return null;

            $pdo->beginTransaction();
            // One find at a time per player, so the daily limit holds.
            $pdo->prepare('SELECT id FROM players WHERE id = :p FOR UPDATE')->execute([':p' => $playerId]);
            $st = $pdo->prepare('SELECT COUNT(*) FROM player_lore WHERE player_id = :p AND found_at >= UTC_DATE() AND from_player_id IS NULL');
            $st->execute([':p' => $playerId]);
            $pick = (int)$st->fetchColumn() < self::PER_DAY ? self::pick($pdo, $playerId, $onlyFish, $water) : null;
            if ($pick) {
                $pdo->prepare('INSERT INTO player_lore (player_id, fish_id, topic, ref_id, source) VALUES (:p, :f, :t, :r, :s)')
                    ->execute([':p' => $playerId, ':f' => $pick['fish_id'], ':t' => $pick['topic'], ':r' => $pick['ref_id'], ':s' => $source]);
            }
            $pdo->commit();
            return $pick ? (self::notes($playerId, 1)[0] ?? null) : null;
        } catch (\Throwable $e) {
            if ($pdo->inTransaction()) $pdo->rollBack();
            error_log('Lore error: ' . $e->getMessage());
            return null;
        }
    }

    /** SURE_AFTER catches without a note? */
    private static function isDue(PDO $pdo, int $playerId): bool {
        $st = $pdo->prepare("
            SELECT COUNT(*) FROM catch_log
             WHERE player_id = :p
               AND caught_at > COALESCE((SELECT MAX(found_at) FROM player_lore WHERE player_id = :p2 AND from_player_id IS NULL), '2000-01-01')
        ");
        $st->execute([':p' => $playerId, ':p2' => $playerId]);
        return (int)$st->fetchColumn() >= self::SURE_AFTER;
    }

    // ═══════════════════════════════════════
    // THE DAILY TIP
    // ═══════════════════════════════════════

    /** Who this player could give today's tip to: ['spot_id' =>, 'people' => [id, name, level]]. Empty when it is used. */
    public static function tipFor(array $player): array {
        $none = ['spot_id' => 0, 'people' => []];
        $pdo  = db();
        $pid  = (int)$player['id'];
        if (self::tipUsed($pdo, $pid)) return $none;

        // Everyone's last cast, if it was recent; then those at my spot.
        $rows = $pdo->query('
            SELECT c.player_id, c.spot_id, p.display_name, p.level, p.is_banned
              FROM (SELECT MAX(id) AS id FROM fishing_casts GROUP BY player_id) last
              JOIN fishing_casts c ON c.id = last.id
              JOIN players p ON p.id = c.player_id
             WHERE c.started_at >= UTC_TIMESTAMP() - INTERVAL ' . self::TOGETHER_MIN . ' MINUTE
             ORDER BY p.level, c.id DESC
        ')->fetchAll();
        $spot = 0;
        foreach ($rows as $r) if ((int)$r['player_id'] === $pid) $spot = (int)$r['spot_id'];
        if (!$spot) return $none;

        $people = [];
        foreach ($rows as $r) {
            if ((int)$r['spot_id'] !== $spot || (int)$r['level'] >= (int)$player['level'] || $r['is_banned']) continue;
            $people[] = ['id' => (int)$r['player_id'], 'name' => $r['display_name'], 'level' => (int)$r['level']];
        }
        return ['spot_id' => $spot, 'people' => array_slice($people, 0, 8)];
    }

    /** Tell someone one thing you know and they don't. A tip that finds nothing to say isn't used up. */
    public static function giveTip(array $player, int $toId): array {
        $pdo  = db();
        $pid  = (int)$player['id'];
        if (self::tipUsed($pdo, $pid)) json_error('You have shared your tip for today. There is a new one tomorrow.', 409);
        $tip  = self::tipFor($player);
        $to   = array_values(array_filter($tip['people'], static fn($p) => $p['id'] === $toId))[0] ?? null;
        if (!$to) json_error('You can only tell someone of a lower level who is fishing at your spot.', 409);
        $st = $pdo->prepare('SELECT water_type_id FROM fishing_spots WHERE id = :s');
        $st->execute([':s' => $tip['spot_id']]);
        $water = (int)$st->fetchColumn();

        $error = null;
        $pick  = null;
        $pdo->beginTransaction();
        try {
            // Both rows, always in the same order, so the limits hold and two tips can't deadlock.
            $pdo->prepare('SELECT id FROM players WHERE id IN (:a, :b) ORDER BY id FOR UPDATE')->execute([':a' => $pid, ':b' => $toId]);
            $st = $pdo->prepare('SELECT COUNT(*) FROM player_lore WHERE player_id = :p AND found_at >= UTC_DATE() AND from_player_id IS NOT NULL');
            $st->execute([':p' => $toId]);
            if (self::tipUsed($pdo, $pid)) {
                $error = 'You have shared your tip for today. There is a new one tomorrow.';
            } elseif ((int)$st->fetchColumn() >= self::TIPS_TAKEN) {
                $error = $to['name'] . ' has heard enough tips for one day. Try someone else.';
            } elseif (!($pick = self::pick($pdo, $toId, null, $water ?: null, self::knownBy($pdo, $pid)))) {
                $error = 'You can\'t think of anything ' . $to['name'] . ' doesn\'t know. Catch more kinds of fish and you will have more to tell.';
            } else {
                $pdo->prepare("INSERT INTO player_lore (player_id, fish_id, topic, ref_id, source, from_player_id) VALUES (:p, :f, :t, :r, 'tip', :from)")
                    ->execute([':p' => $toId, ':f' => $pick['fish_id'], ':t' => $pick['topic'], ':r' => $pick['ref_id'], ':from' => $pid]);
            }
            $pdo->commit();
        } catch (\Throwable $e) {
            if ($pdo->inTransaction()) $pdo->rollBack();
            throw $e;
        }
        if ($error) json_error($error, 409);

        PairingAuth::pushToPlayer($toId, ['type' => 'announcement',
            'message' => $player['display_name'] . ' told you about a fish! Read it in your journal.']);

        // The teller knows this fish, so they see its name even when the other only got a rumor.
        $f = FishJournal::species($pdo)[$pick['fish_id']];
        return ['to' => $to['name'], 'fish' => $f['name'], 'rumor' => !(self::notes($toId, 1)[0]['fish'] ?? null)]
             + self::words($f, $pick['topic'], $pick['ref_id'], self::baits($pdo, $toId), true);
    }

    private static function tipUsed(PDO $pdo, int $playerId): bool {
        $st = $pdo->prepare('SELECT 1 FROM player_lore WHERE from_player_id = :p AND found_at >= UTC_DATE() LIMIT 1');
        $st->execute([':p' => $playerId]);
        return (bool)$st->fetchColumn();
    }

    /** What a player could truthfully tell someone about fish they have caught, as pick() keys. */
    private static function knownBy(PDO $pdo, int $playerId): array {
        $species = FishJournal::species($pdo);
        $caught  = FishJournal::caught($pdo, $playerId);
        $out = [];
        foreach ($caught as $id => $mine) {
            if (!isset($species[$id]) || $mine['times'] < FishJournal::studyAt($species[$id])) continue;
            foreach (['hours', 'season', 'size', 'line'] as $t) $out["$id:$t:0"] = true;
        }
        $st = $pdo->prepare('SELECT DISTINCT fish_species_id, bait_used_id FROM catch_log WHERE player_id = :p AND bait_used_id IS NOT NULL');
        $st->execute([':p' => $playerId]);
        foreach ($st->fetchAll() as $r) $out["{$r['fish_species_id']}:bait:{$r['bait_used_id']}"] = true;
        $st = $pdo->prepare('SELECT fish_id, topic, ref_id FROM player_lore WHERE player_id = :p');
        $st->execute([':p' => $playerId]);
        foreach ($st->fetchAll() as $r) if (isset($caught[(int)$r['fish_id']])) $out["{$r['fish_id']}:{$r['topic']}:{$r['ref_id']}"] = true;
        return $out;
    }

    // ═══════════════════════════════════════
    // CHOOSING
    // ═══════════════════════════════════════

    /**
     * Choose something this player doesn't know yet, or null when there is
     * nothing left to tell. $allowed (keys from knownBy) limits it to what
     * someone else knows.
     */
    private static function pick(PDO $pdo, int $playerId, ?array $onlyFish, ?int $water, ?array $allowed = null): ?array {
        $st = $pdo->prepare('SELECT level FROM players WHERE id = :p');
        $st->execute([':p' => $playerId]);
        $level   = (int)$st->fetchColumn();
        $species = FishJournal::species($pdo);
        $caught  = FishJournal::caught($pdo, $playerId);
        $minLvl  = $pdo->query('SELECT id, min_level FROM water_types')->fetchAll(PDO::FETCH_KEY_PAIR);
        $baits   = self::baits($pdo, $playerId);

        $have = [];
        $st = $pdo->prepare('SELECT fish_id, topic, ref_id FROM player_lore WHERE player_id = :p');
        $st->execute([':p' => $playerId]);
        foreach ($st->fetchAll() as $r) $have["{$r['fish_id']}:{$r['topic']}:{$r['ref_id']}"] = true;

        // Baits their own catches already showed them
        $st = $pdo->prepare('SELECT DISTINCT fish_species_id, bait_used_id FROM catch_log WHERE player_id = :p AND bait_used_id IS NOT NULL');
        $st->execute([':p' => $playerId]);
        foreach ($st->fetchAll() as $r) $have["{$r['fish_species_id']}:bait:{$r['bait_used_id']}"] = true;

        $pools = ['fact' => [], 'rumor' => []];
        foreach ($species as $id => $f) {
            if ($onlyFish !== null && !in_array($id, $onlyFish, true)) continue;
            $mine  = $caught[$id] ?? null;
            $known = $mine || in_array($f['name'], FishJournal::STARTERS, true);
            if (!$known && ($onlyFish !== null || (string)$f['special_condition'] !== '')) continue;
            // Nothing about water they can't fish yet.
            if (!$mine && $level < (int)($minLvl[$f['water_id']] ?? PHP_INT_MAX)) continue;

            // A studied fish has told you all but its other favourite baits.
            $studied = $mine && $mine['times'] >= FishJournal::studyAt($f);
            $topics  = $studied ? [] : ($known ? ['hours', 'season', 'size', 'line'] : ['hours', 'season', 'size']);
            $options = array_map(static fn($t) => [$t, 0], $topics);
            foreach (array_keys($baits[$id] ?? []) as $baitId) $options[] = ['bait', $baitId];

            foreach ($options as [$topic, $ref]) {
                if (isset($have["$id:$topic:$ref"]) || ($allowed !== null && !isset($allowed["$id:$topic:$ref"]))) continue;
                if (self::words($f, $topic, $ref, $baits, $known) === null) continue;
                $pools[$known ? 'fact' : 'rumor'][$id][] = ['fish_id' => $id, 'topic' => $topic, 'ref_id' => $ref];
            }
        }

        $pool = $pools['fact'] && (!$pools['rumor'] || random_int(1, 100) <= self::FACT_PCT) ? $pools['fact'] : $pools['rumor'];
        if (!$pool) return null;

        // A bottle is mostly about the water it came out of.
        if ($water) {
            $here = array_filter($pool, static fn($id) => $species[$id]['water_id'] === $water, ARRAY_FILTER_USE_KEY);
            if ($here) $pool = $here;
        }
        // The rarer the fish, the likelier: that is where a note helps most.
        $roll = random_int(1, array_sum(array_map(static fn($id) => $species[$id]['rarity_id'], array_keys($pool))));
        foreach ($pool as $id => $options) {
            $roll -= $species[$id]['rarity_id'];
            if ($roll <= 0) return $options[array_rand($options)];
        }
        return null;
    }

    // ═══════════════════════════════════════
    // READING
    // ═══════════════════════════════════════

    /**
     * A player's notes, newest first. A note about a fish they know has
     * 'fish' (id and name); any other is a rumor and has only its water.
     * $forGroup keeps a private '_fish_id' for FishJournal, which must drop it.
     */
    public static function notes(int $playerId, int $limit = 0, bool $forGroup = false): array {
        $pdo = db();
        $st = $pdo->prepare('SELECT l.*, p.display_name AS from_name FROM player_lore l LEFT JOIN players p ON p.id = l.from_player_id
                              WHERE l.player_id = :p ORDER BY l.id DESC' . ($limit ? ' LIMIT ' . $limit : ''));
        $st->execute([':p' => $playerId]);
        $rows = $st->fetchAll();
        if (!$rows) return [];

        $species = FishJournal::species($pdo);
        $caught  = FishJournal::caught($pdo, $playerId);
        $baits   = self::baits($pdo, $playerId);
        $out = [];
        foreach ($rows as $r) {
            $id = (int)$r['fish_id'];
            $f  = $species[$id] ?? null;
            if (!$f) continue;
            $known = isset($caught[$id]) || in_array($f['name'], FishJournal::STARTERS, true);
            $words = self::words($f, $r['topic'], (int)$r['ref_id'], $baits, $known, $r['source'], (int)$r['id']);
            if (!$words) continue;   // a balance change made it untrue
            $out[] = $words + [
                'fish'     => $known ? ['id' => $id, 'name' => $f['name']] : null,
                'source'   => $r['source'],
                'from'     => $r['from_name'],
                'found_at' => $r['found_at'],
            ] + ($forGroup ? ['_fish_id' => $id] : []);
        }
        return $out;
    }

    /** ['text' =>, 'utc' => its hours or null], or null when there is nothing true to say. */
    private static function words(array $f, string $topic, int $ref, array $baits, bool $known, string $source = 'catch', int $seed = 0): ?array {
        $v    = ['{fish}' => $f['name'], '{water}' => self::waters()[$f['water_id']] ?? 'water'];
        $kind = $topic;
        $utc  = null;
        switch ($topic) {
            case 'bait':
                $b = $baits[$f['id']][$ref] ?? null;
                if (!$b) return null;
                $v['{bait}'] = $b['name'];
                if ($known) $kind = $b['affinity'] >= self::LOVES ? 'loves' : 'likes';
                break;
            case 'hours':
                $h = FishJournal::HOURS[(string)$f['time_modifier']] ?? null;
                if (!$h && !$known) return null;
                if (!$h) { $kind = 'anytime'; break; }
                $v['{when}'] = $h['name'];
                $utc = $h['utc'];
                break;
            case 'season':
                $s = FishJournal::SEASONS[(string)$f['season_modifier']] ?? null;
                if (!$s) return null;
                $v['{when}'] = $s;
                break;
            case 'size':
                if (!$known && (float)$f['max_weight'] < self::BIG) return null;   // nothing to boast about
                $v['{min}'] = (string)round((float)$f['min_weight'], 2);
                $v['{max}'] = (string)round((float)$f['max_weight'], 2);
                break;
            case 'line':
                $line = self::heaviestLine((float)$f['line_tolerance']);
                if (!$line) return null;
                $v['{line}'] = $line;
                break;
            default:
                return null;
        }
        $set = $known ? ($source === 'chop' ? self::CHOPPED : self::FACTS) : self::RUMORS;
        if (empty($set[$kind])) return null;
        return ['text' => strtr($set[$kind][$seed % count($set[$kind])], $v), 'utc' => $utc];
    }

    /** fish id => [bait id => name, affinity]: the baits it likes that this player may hear about. */
    private static function baits(PDO $pdo, int $playerId): array {
        $open = implode(',', array_fill(0, count(self::OPEN_BAITS), '?'));
        $st = $pdo->prepare("
            SELECT a.fish_id, a.bait_id, b.name, a.affinity
              FROM fish_bait_affinity a
              JOIN bait_types b ON b.id = a.bait_id AND b.is_active = 1
             WHERE a.affinity >= " . self::LIKES . "
               AND (b.name IN ($open)
                    OR EXISTS (SELECT 1 FROM player_bait pb WHERE pb.player_id = ? AND pb.bait_id = b.id)
                    OR EXISTS (SELECT 1 FROM player_lore pl WHERE pl.player_id = ? AND pl.topic = 'bait' AND pl.ref_id = b.id))
        ");
        $st->execute([...self::OPEN_BAITS, $playerId, $playerId]);
        $out = [];
        foreach ($st->fetchAll() as $r) {
            $out[(int)$r['fish_id']][(int)$r['bait_id']] = ['name' => $r['name'], 'affinity' => (float)$r['affinity']];
        }
        return $out;
    }

    private static function waters(): array {
        static $w = null;
        return $w ??= db()->query('SELECT id, name FROM water_types')->fetchAll(PDO::FETCH_KEY_PAIR);
    }

    /** The heaviest line the fish can't see, or null if it sees them all or none. */
    private static function heaviestLine(float $tolerance): ?string {
        static $lines = null;
        $lines ??= db()->query('SELECT name, visibility FROM line_types ORDER BY weight_lb DESC')->fetchAll();
        foreach ($lines as $n => $l) {
            if ((float)$l['visibility'] <= $tolerance) return $n === 0 ? null : $l['name'];
        }
        return null;
    }
}
