<?php
/**
 * Gathering.php - gathering spots: the digging game, and the people who build them
 * (rules and numbers: docs/GATHERING.md)
 *
 * A spot is scenery that knows its kind and who owns it. Sitting on it opens
 * the 'gather' page in the sitter's own HUD; their HUD tells the server they
 * are there (signed). Each kind has its own small game:
 *   tiles  the server hides things in PLACES places and sends only the hints.
 *          What is where leaves the server when it is dug up, or at the end.
 *   sweep  a net drawn through fish shadows (NetSweep.php).
 *   hush   creeping up on a cricket while it sings (Hush.php).
 *   hat    a hat dropped where a grasshopper will land (HatTrick.php).
 *   lights a lantern covered and uncovered to find what glows (LightsOut.php).
 *   shuck  husks pulled off ears of corn to see which is worth it (Shuck.php).
 *   dough  bread dough folded until it feels right (Dough.php).
 *   rope   a shrimp trap out of sight, felt through its rope (RopeTrap.php).
 *   still  a bare foot kept still while leeches come (HoldStill.php).
 *   cut    a wire drawn through a bank, along the clay (CleanCut.php).
 *   smoke  bees herded off the comb with smoke (SmokeHive.php).
 *   match  the right herb told from the ones that look like it (LookAlike.php).
 *   shake  a basket put where the berries will land (BerryShake.php).
 *   wave   shells told from stones by the trails a wave leaves (WaveLeft.php).
 *
 * Builders earn points from OTHER people gathering and fishing at their
 * spots. Points make a level; the level gives places to put spots out and a
 * bigger, faster pool of energy. Rounds use energy, fishing refills it.
 */

require_once __DIR__ . '/bootstrap.php';
require_once __DIR__ . '/Crafting.php';
require_once __DIR__ . '/Quest.php';
require_once __DIR__ . '/Lore.php';
require_once __DIR__ . '/Fridge.php';
require_once __DIR__ . '/PushQueue.php';
require_once __DIR__ . '/NetSweep.php';
require_once __DIR__ . '/Hush.php';
require_once __DIR__ . '/HatTrick.php';
require_once __DIR__ . '/LightsOut.php';
require_once __DIR__ . '/Shuck.php';
require_once __DIR__ . '/Dough.php';
require_once __DIR__ . '/RopeTrap.php';
require_once __DIR__ . '/HoldStill.php';
require_once __DIR__ . '/CleanCut.php';
require_once __DIR__ . '/SmokeHive.php';
require_once __DIR__ . '/LookAlike.php';
require_once __DIR__ . '/BerryShake.php';
require_once __DIR__ . '/WaveLeft.php';

class Gathering
{
    /** Off = only admins can use it, and the old sit-and-wait gather points still work. */
    const LIVE = false;

    const PLACES    = 12;
    const DIGS      = 5;
    const VISIT_SEC = 90;     // at the spot this long unless the HUD renews it (every 30 s)
    const SEEN_MIN  = 90;     // spots check in every 30 min; silent this long = gone

    const MAX_LEVEL = 14;
    const MAX_SLOTS = 14;
    const SLOT_PRICES = [150, 600];   // fishing points for the 1st and 2nd bought place

    const CATCH_ENERGY = 3;   // someone else lands a fish at one of the builder's spots

    /** Share of full energy at or above => rounds a visitor gets per UTC day, at all of this builder's spots. */
    const SHARES = [[0.6, 40], [0.3, 20], [0.1, 10], [0.0, 5]];

    /**
     * game: tiles (default), sweep, hush, hat or lights. digs: goes in a round (default DIGS).
     * bait/main: how many of it are hidden. finds: part => % chance that one is hidden.
     * cost: energy per round. hints: what a place looks like, by what is in it
     * ('' = nothing), as weights. Never certain, but worth reading.
     */
    const KINDS = [
        'worm_patch' => [
            'name' => 'Worm Patch', 'bait' => 'Earthworms', 'main' => 3, 'cost' => 1, 'tool' => 'Trowel',
            'finds' => ['clay' => 45],
            'hints' => [
                'bait' => ['wriggle' => 60, 'loose' => 25, 'bare' => 15],
                'find' => ['lump' => 65, 'loose' => 20, 'bare' => 15],
                ''     => ['wriggle' => 8, 'loose' => 25, 'lump' => 5, 'hole' => 17, 'bare' => 45],
            ],
        ],
        'minnow_shallows' => [
            'name' => 'Minnow Shallows', 'game' => 'sweep', 'digs' => 3, 'bait' => 'Minnows', 'cost' => 1, 'tool' => 'Net',
            'finds' => ['glass' => 60],   // % chance that the glint on the bottom is the real thing
        ],
        'cricket_log' => [
            'name' => 'Cricket Log', 'game' => 'hush', 'digs' => 3, 'bait' => 'Crickets', 'cost' => 1,
            'finds' => ['herbs' => 22, 'wax' => 22],   // % chance that one lies beside the way, once a round
        ],
        'grasshopper_meadow' => [
            'name' => 'Grasshopper Meadow', 'game' => 'hat', 'digs' => 3, 'bait' => 'Grasshoppers', 'cost' => 1, 'tool' => 'Hat',
            'keep' => 'hat',              // they can ask for a copy of the tool to keep (the spot gives it)
            'finds' => ['herbs' => 22, 'wax' => 22],   // % chance that one shows in the grass, once a round
        ],
        'glow_grubs' => [
            'name' => 'Glow Grub Den', 'game' => 'lights', 'digs' => 3, 'bait' => 'Glow Grubs', 'cost' => 2, 'tool' => 'Lantern',
            'keep' => 'lantern',
            'night' => true,              // only when it is night where the spot stands (the spot tells us)
            'finds' => ['clay' => 40],    // % chance that a lump lies between the stones
        ],
        'corn_basket' => [
            'name' => 'Corn Basket', 'game' => 'shuck', 'digs' => 8, 'bait' => 'Corn Kernels', 'cost' => 1, 'tool' => 'Corn',
            'keep' => 'corn',
            'finds' => ['berries' => 30, 'wax' => 30],   // % chance that one lies under an ear
        ],
        'bread_picnic' => [
            'name' => 'Bread Picnic', 'game' => 'dough', 'digs' => 8, 'bait' => 'Bread Dough', 'cost' => 1,
            'keep' => 'roll',
            'finds' => ['berries' => 22, 'wax' => 22],   // % chance that one lies beside the bowl
        ],
        'shrimp_trap' => [
            'name' => 'Shrimp Trap', 'game' => 'rope', 'digs' => 8, 'bait' => 'Shrimp', 'cost' => 1,
            'keep' => 'seashell',
            'finds' => ['clay' => 30, 'shell' => 40],   // % chance that one gets into the trap, if it is out for long enough
        ],
        'leech_bog' => [
            'name' => 'Leech Bog', 'game' => 'still', 'digs' => 9, 'bait' => 'Leeches', 'cost' => 1,
            'keep' => 'jar',
            'finds' => ['clay' => 40],    // % chance that a lump lies under the mud, if the foot stays in for long enough
        ],
        // Spots for crafting parts: 'part' is what they give, 'bait' the name the page uses for it
        'clay_bank' => [
            'name' => 'Clay Bank', 'game' => 'cut', 'digs' => 3, 'part' => 'clay', 'bait' => 'Clay', 'cost' => 1, 'tool' => 'Wire',
            'keep' => 'clay fish',
            'finds' => ['worms' => 35],   // % chance that one (an Earthworm) shows its tail in the earth
        ],
        'beehive' => [
            'name' => 'Beehive', 'game' => 'smoke', 'digs' => 3, 'part' => 'wax', 'bait' => 'Beeswax', 'cost' => 1, 'tool' => 'Smoke',
            'keep' => 'candle',
            'finds' => ['herbs' => 12],   // % chance with each piece of wax that comes off clean
        ],
        'herb_patch' => [
            'name' => 'Herb Patch', 'game' => 'match', 'digs' => 3, 'part' => 'herbs', 'bait' => 'Herbs', 'cost' => 1, 'tool' => 'Snips',
            'keep' => 'herb sprig',
            'finds' => ['wax' => 12],     // % chance with each right sprig
        ],
        'berry_bush' => [
            'name' => 'Berry Bush', 'game' => 'shake', 'digs' => 3, 'part' => 'berries', 'bait' => 'Berries', 'cost' => 1, 'tool' => 'Basket',
            'keep' => 'berry basket',
            'finds' => ['herbs' => 12],   // % chance with each good catch
        ],
        'beach_pile' => [
            'name' => 'Beach', 'game' => 'wave', 'digs' => 3, 'part' => 'shell', 'bait' => 'Shells', 'cost' => 1,
            'keep' => 'shell necklace',
            'finds' => ['glass' => 7, 'weed' => 7],   // % chance with each one lifted, whatever it is
        ],
    ];

    // ═══════════════════════════════════════
    // ACCESS AND PRESENCE
    // ═══════════════════════════════════════

    /** Players who may gather before it opens, by player id. Nothing else of an admin's. */
    const TESTERS = [46];       // Ahleya Moon

    public static function live(): bool {
        return defined('GATHERING_LIVE') ? (bool)GATHERING_LIVE : self::LIVE;   // tests define it
    }

    public static function availableTo(array $player): bool {
        return self::live() || (int)($player['is_admin'] ?? 0) === 1 || in_array((int)($player['id'] ?? 0), self::TESTERS, true);
    }

    public static function requireAccess(array $player): void {
        if (!self::availableTo($player)) json_error('Gathering spots are not open yet.', 403);
    }

    /** The old points give bait for waiting, with no limit. They stop when this opens. */
    public static function refuseOldPoint(): void {
        if (self::live()) json_error('This gather point is an old one. Its owner needs to put out the new version.', 410);
    }

    /** The player's own HUD (signed) says they sit at this spot; it repeats while they do. */
    public static function visit(array $player, int $spotId, string $gridName): array {
        self::requireAccess($player);
        $pid = (int)$player['id'];
        $s = db()->prepare('
            SELECT region_name FROM gather_spots
            WHERE id = :s AND region_name = :r AND ' . Grid::sameGridSql('grid_name', ':gi') . '
              AND last_seen > UTC_TIMESTAMP() - INTERVAL ' . self::SEEN_MIN . ' MINUTE
        ');
        $s->execute([':s' => $spotId, ':r' => self::headerRegion(), ':gi' => Grid::identityOf($gridName)]);
        $region = $s->fetchColumn();
        if ($region === false) {
            self::leave($player);
            json_error('You left the gathering spot.', 403);
        }
        db()->prepare('
            INSERT INTO gather_visits (player_id, avatar_uuid, spot_id, region_name) VALUES (:p, :u, :s, :r)
            ON DUPLICATE KEY UPDATE avatar_uuid = VALUES(avatar_uuid), spot_id = VALUES(spot_id), region_name = VALUES(region_name), visited_at = UTC_TIMESTAMP()
        ')->execute([':p' => $pid, ':u' => $player['uuid'], ':s' => $spotId, ':r' => $region]);
        return ['spot_id' => $spotId, 'fit' => self::fitText(self::fitHere($pid)['fit'])];
    }

    // ── Adjust: how this avatar sits here and holds the tool ──

    /** part => [furthest from the normal place, one press]. Metres, and degrees for turn (the tool) and face (the avatar). */
    const FIT = ['you' => [0.6, 0.02], 'tool' => [0.3, 0.01], 'turn' => [180.0, 5.0], 'face' => [180.0, 5.0]];

    /** The avatar sitting somewhere right now, the kind of spot, and its fit. */
    private static function fitHere(int $pid): array {
        $s = db()->prepare('
            SELECT v.avatar_uuid, g.kind, f.fit FROM gather_visits v JOIN gather_spots g ON g.id = v.spot_id
            LEFT JOIN gather_fits f ON f.avatar_uuid = v.avatar_uuid AND f.kind = g.kind
            WHERE v.player_id = :p
        ');
        $s->execute([':p' => $pid]);
        $r = $s->fetch() ?: ['avatar_uuid' => '', 'kind' => '', 'fit' => null];
        $saved = json_decode((string)$r['fit'], true) ?: [];
        $r['fit'] = [];
        foreach (self::FIT as $part => $_) $r['fit'][$part] = array_map('floatval', array_slice(($saved[$part] ?? []) + [0, 0, 0], 0, 3));
        return $r;
    }

    /** As the scripts read it: four vectors, <you>|<tool>|<turn>|<face>. */
    private static function fitText(array $fit): string {
        return implode('|', array_map(fn($v) => vsprintf('<%.3F,%.3F,%.3F>', $v), array_values($fit)));
    }

    /** One press of Adjust. $part '' puts everything back. Returns the text for the scripts. */
    public static function adjust(array $player, string $part, int $axis, int $dir): string {
        $pid = (int)$player['id'];
        if (!self::spotHere($pid)) json_error('Sit at a gathering spot first.', 403);
        $r = self::fitHere($pid);
        if ($r['avatar_uuid'] === '') json_error('Stand up and sit down again first.', 409);
        $fit = $r['fit'];
        if ($part === '') $fit = array_map(fn() => [0.0, 0.0, 0.0], self::FIT);
        else {
            if (!isset(self::FIT[$part]) || $axis < 0 || $axis > 2) json_error('Unknown adjustment', 400);
            [$max, $step] = self::FIT[$part];
            $v = $fit[$part][$axis] + ($dir < 0 ? -$step : $step);
            if ($part === 'turn' || $part === 'face') $v = $v > 180 ? $v - 360 : ($v < -180 ? $v + 360 : $v);
            $fit[$part][$axis] = round(max(-$max, min($max, $v)), 3);
        }
        db()->prepare('
            INSERT INTO gather_fits (avatar_uuid, kind, player_id, fit) VALUES (:u, :k, :p, :f)
            ON DUPLICATE KEY UPDATE fit = VALUES(fit), player_id = VALUES(player_id), updated_at = UTC_TIMESTAMP()
        ')->execute([':u' => $r['avatar_uuid'], ':k' => $r['kind'], ':p' => $pid, ':f' => json_encode($fit)]);
        return self::fitText($fit);
    }

    public static function leave(array $player): array {
        db()->prepare('DELETE FROM gather_visits WHERE player_id = :p')->execute([':p' => $player['id']]);
        return ['spot_id' => 0];
    }

    /** Every signed HUD request passes here: one from another region ends a visit. */
    public static function endVisitElsewhere(int $playerId): void {
        db()->prepare('DELETE FROM gather_visits WHERE player_id = :p AND region_name <> :r')
            ->execute([':p' => $playerId, ':r' => self::headerRegion()]);
    }

    private static function spotHere(int $playerId): ?array {
        $s = db()->prepare('
            SELECT gs.*, p.display_name AS owner_name, p.is_admin AS owner_admin, p.is_banned AS owner_banned
            FROM gather_visits v
            JOIN gather_spots gs ON gs.id = v.spot_id
            JOIN players p ON p.id = gs.player_id
            WHERE v.player_id = :p AND v.visited_at > UTC_TIMESTAMP() - INTERVAL ' . self::VISIT_SEC . ' SECOND
        ');
        $s->execute([':p' => $playerId]);
        return $s->fetch() ?: null;
    }

    private static function headerRegion(): string {
        return trim((string)preg_replace('/\s*\([^)]*\)\s*$/', '', (string)($_SERVER['HTTP_X_SECONDLIFE_REGION'] ?? '')));
    }

    // ═══════════════════════════════════════
    // THE GAME
    // ═══════════════════════════════════════

    /** Everything the page shows. */
    public static function view(array $player): array {
        $pid = (int)$player['id'];
        $spot = self::spotHere($pid);
        if (!$spot) return ['here' => false];
        $kind = self::KINDS[$spot['kind']];
        $b = self::builder((int)$spot['player_id']);
        $round = self::openRound($pid, (int)$spot['id']);
        $left = self::roundsLeft($pid, $b);
        $ready = self::isActive($spot) && (self::testing($pid) || $b['energy'] >= $kind['cost']);

        $s = db()->prepare('SELECT bt.id, bt.name, COALESCE(pb.quantity, 0) AS have FROM bait_types bt LEFT JOIN player_bait pb ON pb.bait_id = bt.id AND pb.player_id = :p WHERE bt.name = :n');
        $s->execute([':p' => $pid, ':n' => $kind['bait']]);
        $bait = isset($kind['part']) ? ['name' => $kind['bait'], 'have' => Crafting::partHave($pid, $kind['part'])] : $s->fetch();
        return [
            'here' => true, 'kind' => $spot['kind'], 'game' => $kind['game'] ?? 'tiles', 'digs' => $kind['digs'] ?? self::DIGS, 'name' => $kind['name'], 'tool' => $kind['tool'] ?? null, 'keep' => $kind['keep'] ?? null, 'owner' => $spot['owner_name'],
            'bait' => $bait['name'], 'have' => (int)$bait['have'], 'fridge' => isset($kind['part']) ? null : Fridge::note($bait['name'], (int)$bait['have']),
            'ready' => $ready, 'rounds_left' => $left, 'asleep' => self::asleep($spot),
            'low' => $ready && $b['energy'] < $b['max'] * self::SHARES[1][0],
            'round' => $round ? self::shown($round) : null,
        ];
    }

    /** Start a round: pays the energy, hides things. An open round here carries on instead. */
    public static function start(array $player): array {
        $pid = (int)$player['id'];
        $spot = self::requireHere($pid);
        $kind = self::KINDS[$spot['kind']];
        if (self::openRound($pid, (int)$spot['id'])) return self::view($player);

        $bid = (int)$spot['player_id'];
        self::ensureBuilder($bid);
        $state = self::transact(function (\PDO $pdo) use ($pid, $bid, $spot, $kind) {
            // Locking the player too: two taps at once must not start two rounds
            $pdo->prepare('SELECT id FROM players WHERE id = :p FOR UPDATE')->execute([':p' => $pid]);
            if (self::openRound($pid, (int)$spot['id'])) return null;
            $b = self::builder($bid, true);
            if (self::testing($pid)) $kind['cost'] = 0;
            if (!self::isActive($spot) || $b['energy'] < $kind['cost']) {
                self::fail($pdo, 'There is nothing left here right now.', 409);
            }
            if (self::asleep($spot)) self::fail($pdo, 'They only come out at night. Come back when it is dark here.', 409);
            if (self::roundsLeft($pid, $b) < 1) self::fail($pdo, 'You have gathered all you can here today.', 409);
            self::setEnergy($bid, $b['energy'] - $kind['cost']);
            $pdo->prepare('UPDATE gather_rounds SET is_open = 0 WHERE player_id = :p AND is_open = 1')->execute([':p' => $pid]);
            $pdo->prepare('INSERT INTO gather_rounds (player_id, builder_id, spot_id, kind, layout, digs_left) VALUES (:p, :b, :s, :k, :l, :d)')
                ->execute([':p' => $pid, ':b' => $bid, ':s' => $spot['id'], ':k' => $spot['kind'],
                           ':l' => json_encode(match ($kind['game'] ?? 'tiles') { 'sweep' => NetSweep::start($kind), 'hush' => Hush::start($kind), 'hat' => HatTrick::start($kind), 'lights' => LightsOut::start($kind), 'shuck' => Shuck::start($kind), 'dough' => Dough::start($kind), 'rope' => RopeTrap::start($kind), 'still' => HoldStill::start($kind), 'cut' => CleanCut::start($kind), 'smoke' => SmokeHive::start($kind), 'match' => LookAlike::start($kind), 'shake' => BerryShake::start($kind), 'wave' => WaveLeft::start($kind), default => self::hide($kind) }), ':d' => $kind['digs'] ?? self::DIGS]);
            return $b['energy'] - $kind['cost'] < $kind['cost'] ? 'empty' : null;
        });
        if ($state === 'empty') self::pushStates($bid);
        return self::view($player);
    }

    /** Dig in one place. */
    public static function dig(array $player, int $roundId, int $place): array {
        $pid = (int)$player['id'];
        $spot = self::requireHere($pid);
        if ($place < 0 || $place >= self::PLACES) json_error('Pick a place to dig.');
        $kind = self::KINDS[$spot['kind']];
        if (($kind['game'] ?? 'tiles') !== 'tiles') json_error('There is nothing to dig here.');

        $res = self::transact(function (\PDO $pdo) use ($pid, $roundId, $place, $spot, $kind) {
            $round = self::lockRound($pdo, $roundId, $pid, (int)$spot['id']);
            $layout = json_decode($round['layout'], true);
            if (!empty($layout[$place]['dug'])) self::fail($pdo, 'You already dug there.', 409);

            $layout[$place]['dug'] = 1;
            $what = $layout[$place]['in'];
            $name = null; $full = false;
            if ($what === 'bait') {
                $name = self::giveBait($pdo, $pid, $kind['bait']);
                $full = $name === null;
            } elseif ($what !== '') {
                $name = Crafting::giveFoundPart($pdo, $pid, $what);
                $full = $name === null;
            }
            $left = (int)$round['digs_left'] - 1;
            $pdo->prepare('UPDATE gather_rounds SET layout = :l, digs_left = :d, is_open = :o WHERE id = :i')
                ->execute([':l' => json_encode($layout), ':d' => $left, ':o' => $left > 0 ? 1 : 0, ':i' => $roundId]);
            $round = ['layout' => json_encode($layout), 'digs_left' => $left, 'is_open' => $left > 0 ? 1 : 0] + $round;
            return ['round' => $round, 'what' => $what, 'name' => $name, 'full' => $full,
                    'clue' => $what === '' && $left > 0 ? self::clue($layout, $place) : ''];
        });

        $extra = self::afterwards($pid, $spot, $res['round'], $res['name'] !== null && $res['what'] === 'bait' ? 1 : 0);
        return [
            'dug' => ['place' => $place, 'what' => $res['what'] === 'bait' || $res['what'] === '' ? $res['what'] : 'find',
                      'part' => $res['what'] !== 'bait' ? $res['what'] : '', 'name' => $res['name'], 'full' => $res['full'],
                      'clue' => $res['clue'], 'extra' => $extra],
            'view' => ['round' => self::shown($res['round'])] + self::view($player),
        ];
    }

    /**
     * One sweep of the net. $from: seconds since the round began. $path: where
     * the net was every NetSweep::TICK, "x,y;x,y;...".
     */
    public static function sweep(array $player, int $roundId, float $from, string $path): array {
        $pid = (int)$player['id'];
        $spot = self::requireHere($pid);
        $kind = self::KINDS[$spot['kind']];
        if (($kind['game'] ?? '') !== 'sweep') json_error('There is no net here.');
        $points = NetSweep::readPath($path);
        if (!$points || !is_finite($from)) json_error('The net never touched the water. Try again.');

        $res = self::transact(function (\PDO $pdo) use ($pid, $roundId, $from, $points, $spot, $kind) {
            $round = self::lockRound($pdo, $roundId, $pid, (int)$spot['id']);
            $layout = json_decode($round['layout'], true);
            $until = $from + count($points) * NetSweep::TICK;
            self::requireRealTime($pdo, $round, $layout, $from, $until);

            $run = NetSweep::run($layout, $from, $points);
            $n = 0; $full = false;
            for ($i = NetSweep::caught($run['passed'], $layout['got']); $i > 0; $i--) {
                if (self::giveBait($pdo, $pid, $kind['bait']) === null) { $full = true; break; }
                $n++;
            }
            $part = ''; $find = null; $pebble = false;
            if ($run['glint']) {
                if ($layout['part'] === '') $pebble = true;
                else {
                    $part = $layout['part'];
                    $find = Crafting::giveFoundPart($pdo, $pid, $part);
                    if ($find === null) { $full = true; $part = ''; }
                }
                $layout['glint'] = null;
            }
            $layout['got'] += $n;
            $layout['end'] = round($until, 2);
            $left = (int)$round['digs_left'] - 1;
            $pdo->prepare('UPDATE gather_rounds SET layout = :l, digs_left = :d, is_open = :o WHERE id = :i')
                ->execute([':l' => json_encode($layout), ':d' => $left, ':o' => $left > 0 ? 1 : 0, ':i' => $roundId]);
            $round = ['layout' => json_encode($layout), 'digs_left' => $left, 'is_open' => $left > 0 ? 1 : 0] + $round;
            return ['round' => $round, 'n' => $n, 'find' => $find, 'part' => $part, 'full' => $full, 'pebble' => $pebble,
                    'passed' => $run['passed'], 'pace' => $run['pace'], 'total' => $layout['got']];
        });

        $extra = self::afterwards($pid, $spot, $res['round'], $res['n']);
        $round = $res['round'];
        unset($res['round']);
        return ['swept' => $res + ['extra' => $extra], 'view' => ['round' => self::shown($round)] + self::view($player)];
    }

    /**
     * One cricket, from first listening to the end of it. $from: seconds since the
     * round began. $moves: when the hands moved (Hush::readMoves). $pick: the tick
     * they picked up the find, -1 for never.
     */
    public static function creep(array $player, int $roundId, float $from, string $moves, int $pick): array {
        $pid = (int)$player['id'];
        $spot = self::requireHere($pid);
        $kind = self::KINDS[$spot['kind']];
        if (($kind['game'] ?? '') !== 'hush') json_error('There is nothing singing here.');
        $runs = Hush::readMoves($moves);
        if (!$runs || !is_finite($from)) json_error('It went quiet for good. Try again.');

        $res = self::transact(function (\PDO $pdo) use ($pid, $roundId, $from, $runs, $pick, $spot, $kind) {
            $round = self::lockRound($pdo, $roundId, $pid, (int)$spot['id']);
            $layout = json_decode($round['layout'], true);
            $c = $layout['crickets'][3 - (int)$round['digs_left']];
            $run = Hush::run($c, $runs, $pick);
            if ($run['end'] === '') self::fail($pdo, 'You are not there yet.', 409);
            $until = $from + $run['ticks'] * Hush::TICK;
            self::requireRealTime($pdo, $round, $layout, $from, $until);

            $caught = Hush::caught($run); $full = false; $n = 0;
            if ($caught) { if (self::giveBait($pdo, $pid, $kind['bait']) === null) $full = true; else $n = 1; }
            $find = null; $part = '';
            if ($run['picked']) {
                $find = Crafting::giveFoundPart($pdo, $pid, $c['find']);
                if ($find === null) $full = true; else $part = $c['find'];
            }
            $layout['got'] += $n;
            $layout['end'] = round($until, 2);
            $left = (int)$round['digs_left'] - 1;
            $pdo->prepare('UPDATE gather_rounds SET layout = :l, digs_left = :d, is_open = :o WHERE id = :i')
                ->execute([':l' => json_encode($layout), ':d' => $left, ':o' => $left > 0 ? 1 : 0, ':i' => $roundId]);
            $round = ['layout' => json_encode($layout), 'digs_left' => $left, 'is_open' => $left > 0 ? 1 : 0] + $round;
            return ['round' => $round, 'n' => $n, 'end' => $run['end'], 'caught' => $caught, 'find' => $find, 'part' => $part, 'full' => $full, 'total' => $layout['got']];
        });

        $extra = self::afterwards($pid, $spot, $res['round'], $res['n']);
        $round = $res['round'];
        unset($res['round']);
        return ['crept' => $res + ['extra' => $extra], 'view' => ['round' => self::shown($round)] + self::view($player)];
    }

    /** The hat dropped at a place, at a tick of the meadow's own clock. */
    public static function hat(array $player, int $roundId, int $t, int $x, int $y): array {
        $pid = (int)$player['id'];
        $spot = self::requireHere($pid);
        $kind = self::KINDS[$spot['kind']];
        if (($kind['game'] ?? '') !== 'hat') json_error('There is nothing jumping here.');

        $res = self::transact(function (\PDO $pdo) use ($pid, $roundId, $t, $x, $y, $spot, $kind) {
            $round = self::lockRound($pdo, $roundId, $pid, (int)$spot['id']);
            $layout = json_decode($round['layout'], true);
            self::requireRealTime($pdo, $round, $layout, $t * HatTrick::TICK, ($t + HatTrick::FALL) * HatTrick::TICK);
            $d = HatTrick::drop($layout, $t, $x, $y);
            if ($d === null) self::fail($pdo, 'The hat slipped. Try that again.', 409);

            $got = []; $full = false;
            foreach ($d['under'] as $h) {
                if (!HatTrick::stays()) continue;
                if (self::giveBait($pdo, $pid, $kind['bait']) === null) $full = true; else $got[] = $h;
            }
            $find = null; $part = '';
            if ($d['find']) {
                $find = Crafting::giveFoundPart($pdo, $pid, $layout['find']['part']);
                if ($find === null) $full = true; else { $part = $layout['find']['part']; $layout['took'] = 1; }
            }
            $n = count($got);
            $layout['drops'][] = ['t' => $t, 'x' => $x, 'y' => $y, 'got' => $got] + ($find !== null ? ['find' => 1] : []);
            $layout['got'] += $n;
            $layout['end'] = round(($t + HatTrick::FALL) * HatTrick::TICK, 2);
            $left = (int)$round['digs_left'] - 1;
            $pdo->prepare('UPDATE gather_rounds SET layout = :l, digs_left = :d, is_open = :o WHERE id = :i')
                ->execute([':l' => json_encode($layout), ':d' => $left, ':o' => $left > 0 ? 1 : 0, ':i' => $roundId]);
            $round = ['layout' => json_encode($layout), 'digs_left' => $left, 'is_open' => $left > 0 ? 1 : 0] + $round;
            return ['round' => $round, 'n' => $n, 'got' => $got, 'under' => count($d['under']), 'find' => $find, 'part' => $part, 'full' => $full, 'total' => $layout['got']];
        });

        $extra = self::afterwards($pid, $spot, $res['round'], $res['n']);
        $round = $res['round'];
        unset($res['round']);
        return ['hat' => $res + ['extra' => $extra], 'view' => ['round' => self::shown($round)] + self::view($player)];
    }

    /** One strip of husk off an ear; ear -1 picks up what lies under one instead. */
    public static function shuck(array $player, int $roundId, int $ear, int $strip): array {
        $pid = (int)$player['id'];
        $spot = self::requireHere($pid);
        $kind = self::KINDS[$spot['kind']];
        if (($kind['game'] ?? '') !== 'shuck') json_error('There is no corn here.');

        $res = self::transact(function (\PDO $pdo) use ($pid, $roundId, $ear, $strip, $spot, $kind) {
            $round = self::lockRound($pdo, $roundId, $pid, (int)$spot['id']);
            $layout = json_decode($round['layout'], true);
            $left = (int)$round['digs_left'];
            $r = ['ear' => $ear, 'under' => null, 'n' => null, 'find' => null, 'part' => '', 'full' => false, 'swap' => false, 'lies' => null];
            if ($ear === -1) {
                if (!$layout['find'] || !empty($layout['find']['took']) || !Shuck::seen($layout) || $left < Shuck::TAKE) self::fail($pdo, 'That went wrong. Try it again.');
                $left -= Shuck::TAKE;
                $layout['find']['took'] = 1;
                $r['find'] = Crafting::giveFoundPart($pdo, $pid, $layout['find']['part']);
                if ($r['find'] === null) $r['full'] = true; else $r['part'] = $layout['find']['part'];
            } else {
                if (!Shuck::canPull($layout, $ear, $strip)) self::fail($pdo, 'That went wrong. Try it again.');
                $left--;
                $r['swap'] = $layout['last'] !== -1 && $layout['last'] !== $ear;
                $seen = Shuck::seen($layout);
                $layout['last'] = $ear;
                $layout['ears'][$ear]['off'][] = $strip;
                $r['under'] = $layout['ears'][$ear]['under'][$strip];
                if (!$seen && Shuck::seen($layout)) $r['lies'] = $layout['find']['part'];
                if (count($layout['ears'][$ear]['off']) === Shuck::STRIPS) {
                    $r['n'] = 0;
                    for ($i = Shuck::kernels($layout, $ear); $i > 0; $i--) {
                        if (self::giveBait($pdo, $pid, $kind['bait']) === null) { $r['full'] = true; break; }
                        $r['n']++;
                    }
                    $layout['ears'][$ear]['n'] = $r['n'];
                    $layout['got'] += $r['n'];
                }
            }
            $open = !Shuck::over($layout, $left);
            $pdo->prepare('UPDATE gather_rounds SET layout = :l, digs_left = :d, is_open = :o WHERE id = :i')
                ->execute([':l' => json_encode($layout), ':d' => $open ? $left : 0, ':o' => $open ? 1 : 0, ':i' => $roundId]);
            $round = ['layout' => json_encode($layout), 'digs_left' => $open ? $left : 0, 'is_open' => $open ? 1 : 0] + $round;
            return $r + ['round' => $round, 'total' => $layout['got'], 'spare' => $open ? 0 : $left];
        });

        $extra = self::afterwards($pid, $spot, $res['round'], (int)$res['n']);
        $round = $res['round'];
        unset($res['round']);
        return ['shuck' => $res + ['extra' => $extra], 'view' => ['round' => self::shown($round)] + self::view($player)];
    }

    /**
     * One move on the dough. $do: fold, flour, water, find (pick up what lies there) or roll.
     * Out of moves the round stays open: rolling it into balls is always free, and ends it.
     */
    public static function dough(array $player, int $roundId, string $do): array {
        $pid = (int)$player['id'];
        $spot = self::requireHere($pid);
        $kind = self::KINDS[$spot['kind']];
        if (($kind['game'] ?? '') !== 'dough') json_error('There is no dough here.');
        if (!in_array($do, ['fold', 'flour', 'water', 'find', 'roll'], true)) json_error('Unknown move', 400);

        $res = self::transact(function (\PDO $pdo) use ($pid, $roundId, $do, $spot, $kind) {
            $round = self::lockRound($pdo, $roundId, $pid, (int)$spot['id']);
            $layout = json_decode($round['layout'], true);
            $left = (int)$round['digs_left'];
            $r = ['do' => $do, 'n' => 0, 'why' => '', 'find' => null, 'part' => '', 'full' => false];
            $cost = ['find' => Dough::TAKE, 'roll' => 0][$do] ?? 1;
            if ($left < $cost) self::fail($pdo, $do === 'find' ? 'You would need two moves for that.' : 'No moves left. Roll it into balls.', 409);
            $left -= $cost;
            if ($do === 'fold') $layout = Dough::fold($layout);
            elseif ($do === 'flour' || $do === 'water') $layout = Dough::add($layout, $do === 'water');
            elseif ($do === 'find') {
                if (!$layout['find'] || !empty($layout['find']['took'])) self::fail($pdo, 'There is nothing lying there.', 409);
                $layout['find']['took'] = 1;
                $r['find'] = Crafting::giveFoundPart($pdo, $pid, $layout['find']['part']);
                if ($r['find'] === null) $r['full'] = true; else $r['part'] = $layout['find']['part'];
            } else {
                if (!$layout['folds']) self::fail($pdo, 'Fold it first.', 409);
                for ($i = Dough::balls($layout); $i > 0; $i--) {
                    if (self::giveBait($pdo, $pid, $kind['bait']) === null) { $r['full'] = true; break; }
                    $r['n']++;
                }
                $r['why'] = Dough::why($layout);
                $layout['got'] = $r['n'];
            }
            $open = $do !== 'roll';
            $new = ['layout' => json_encode($layout), 'digs_left' => $open ? $left : 0, 'is_open' => $open ? 1 : 0];
            $pdo->prepare('UPDATE gather_rounds SET layout = :l, digs_left = :d, is_open = :o WHERE id = :i')
                ->execute([':l' => $new['layout'], ':d' => $new['digs_left'], ':o' => $new['is_open'], ':i' => $roundId]);
            return $r + ['round' => $new + $round];
        });

        $extra = self::afterwards($pid, $spot, $res['round'], $res['n']);
        $round = $res['round'];
        unset($res['round']);
        return ['dough' => $res + ['extra' => $extra], 'view' => ['round' => self::shown($round)] + self::view($player)];
    }

    /** Let the trap sit a little longer, or haul it in: free, and the end of the round. */
    public static function rope(array $player, int $roundId, bool $haul): array {
        $pid = (int)$player['id'];
        $spot = self::requireHere($pid);
        $kind = self::KINDS[$spot['kind']];
        if (($kind['game'] ?? '') !== 'rope') json_error('There is no trap here.');

        $res = self::transact(function (\PDO $pdo) use ($pid, $roundId, $haul, $spot, $kind) {
            $round = self::lockRound($pdo, $roundId, $pid, (int)$spot['id']);
            $layout = json_decode($round['layout'], true);
            $left = (int)$round['digs_left'];
            $r = ['haul' => $haul, 'n' => 0, 'why' => '', 'find' => null, 'part' => '', 'full' => false];
            if (!$haul) {
                if ($left < 1) self::fail($pdo, 'The bait is long gone. Haul it in.', 409);
                $left--;
                $layout = RopeTrap::sit($layout);
            } else {
                if (!$layout['feels']) self::fail($pdo, 'It has only just gone in. Let it sit first.', 409);
                for ($i = $layout['in']; $i > 0; $i--) {
                    if (self::giveBait($pdo, $pid, $kind['bait']) === null) { $r['full'] = true; break; }
                    $r['n']++;
                }
                if (!empty($layout['find']['in'])) {
                    $r['find'] = Crafting::giveFoundPart($pdo, $pid, $layout['find']['part']);
                    if ($r['find'] !== null) $r['part'] = $layout['find']['part'];
                }
                $r['why'] = RopeTrap::why($layout);
                $layout['got'] = $layout['in'];
            }
            $new = ['layout' => json_encode($layout), 'digs_left' => $haul ? 0 : $left, 'is_open' => $haul ? 0 : 1];
            $pdo->prepare('UPDATE gather_rounds SET layout = :l, digs_left = :d, is_open = :o WHERE id = :i')
                ->execute([':l' => $new['layout'], ':d' => $new['digs_left'], ':o' => $new['is_open'], ':i' => $roundId]);
            return $r + ['round' => $new + $round];
        });

        $extra = self::afterwards($pid, $spot, $res['round'], $res['n']);
        $round = $res['round'];
        unset($res['round']);
        return ['rope' => $res + ['extra' => $extra], 'view' => ['round' => self::shown($round)] + self::view($player)];
    }

    /** The foot stays in for another moment ($stirred: it moved meanwhile), or comes out: free, and the end of the round. */
    public static function foot(array $player, int $roundId, bool $lift, bool $stirred): array {
        $pid = (int)$player['id'];
        $spot = self::requireHere($pid);
        $kind = self::KINDS[$spot['kind']];
        if (($kind['game'] ?? '') !== 'still') json_error('There is no bog here.');

        $res = self::transact(function (\PDO $pdo) use ($pid, $roundId, $lift, $stirred, $spot, $kind) {
            $round = self::lockRound($pdo, $roundId, $pid, (int)$spot['id']);
            $layout = json_decode($round['layout'], true);
            $left = (int)$round['digs_left'];
            $r = ['lift' => $lift, 'n' => 0, 'why' => '', 'find' => null, 'part' => '', 'full' => false, 'news' => null];
            if (!$lift) {
                if ($left < 1) self::fail($pdo, 'Your foot is getting cold. Lift it out.', 409);
                $left--;
                $layout = HoldStill::still($layout, $stirred);
                $r['news'] = $layout['news'];
                unset($layout['news']);
            } else {
                if (!$layout['past']) self::fail($pdo, 'It has only just gone in. Keep it still first.', 409);
                for ($i = count($layout['on']); $i > 0; $i--) {
                    if (self::giveBait($pdo, $pid, $kind['bait']) === null) { $r['full'] = true; break; }
                    $r['n']++;
                }
                if (!empty($layout['find']['felt'])) {
                    $r['find'] = Crafting::giveFoundPart($pdo, $pid, $layout['find']['part']);
                    if ($r['find'] !== null) $r['part'] = $layout['find']['part'];
                }
                $r['why'] = HoldStill::why($layout);
                $layout['got'] = count($layout['on']);
            }
            $new = ['layout' => json_encode($layout), 'digs_left' => $lift ? 0 : $left, 'is_open' => $lift ? 0 : 1];
            $pdo->prepare('UPDATE gather_rounds SET layout = :l, digs_left = :d, is_open = :o WHERE id = :i')
                ->execute([':l' => $new['layout'], ':d' => $new['digs_left'], ':o' => $new['is_open'], ':i' => $roundId]);
            return $r + ['round' => $new + $round];
        });

        $extra = self::afterwards($pid, $spot, $res['round'], $res['n']);
        $round = $res['round'];
        unset($res['round']);
        return ['foot' => $res + ['extra' => $extra], 'view' => ['round' => self::shown($round)] + self::view($player)];
    }

    /** One cut with the wire. $path: where it was drawn, "x,y;x,y;..." (CleanCut::readPath). */
    public static function cut(array $player, int $roundId, string $path): array {
        $pid = (int)$player['id'];
        $spot = self::requireHere($pid);
        $kind = self::KINDS[$spot['kind']];
        if (($kind['game'] ?? '') !== 'cut') json_error('There is no bank here.');
        $points = CleanCut::readPath($path);
        if (!$points) json_error('That was too short to cut anything. Draw right across the bank.');

        $res = self::transact(function (\PDO $pdo) use ($pid, $roundId, $points, $spot, $kind) {
            $round = self::lockRound($pdo, $roundId, $pid, (int)$spot['id']);
            $layout = CleanCut::cut(json_decode($round['layout'], true), $points);
            $r = $layout['news'] + ['worms' => 0, 'full' => false];
            unset($layout['news']);
            if ($r['n'] && Crafting::giveFoundPart($pdo, $pid, $kind['part']) === null) { $r['n'] = 0; $r['full'] = true; }
            if ($r['worm']) { if (self::giveBait($pdo, $pid, 'Earthworms') === null) $r['full'] = true; else $r['worms'] = 1; }
            $left = (int)$round['digs_left'] - 1;
            $new = ['layout' => json_encode($layout), 'digs_left' => $left, 'is_open' => $left > 0 ? 1 : 0];
            $pdo->prepare('UPDATE gather_rounds SET layout = :l, digs_left = :d, is_open = :o WHERE id = :i')
                ->execute([':l' => $new['layout'], ':d' => $new['digs_left'], ':o' => $new['is_open'], ':i' => $roundId]);
            return $r + ['round' => $new + $round];
        });

        $extra = self::afterwards($pid, $spot, $res['round'], $res['worms']);
        $round = $res['round'];
        unset($res['round']);
        return ['cut' => $res + ['extra' => $extra], 'view' => ['round' => self::shown($round)] + self::view($player)];
    }

    /** At the hive: smoke blown at (x, y), or, with $piece, a piece of wax pulled off. Only a pull uses up a try. */
    public static function smoke(array $player, int $roundId, int $piece, int $x, int $y): array {
        $pid = (int)$player['id'];
        $spot = self::requireHere($pid);
        $kind = self::KINDS[$spot['kind']];
        if (($kind['game'] ?? '') !== 'smoke') json_error('There is no hive here.');
        if (!$piece && ($x < 0 || $x > SmokeHive::W || $y < 0 || $y > SmokeHive::H)) json_error('Blow the smoke at the comb.');

        $res = self::transact(function (\PDO $pdo) use ($pid, $roundId, $piece, $x, $y, $spot, $kind) {
            $round = self::lockRound($pdo, $roundId, $pid, (int)$spot['id']);
            $layout = json_decode($round['layout'], true);
            $layout = $piece ? SmokeHive::pull($layout, $piece) : SmokeHive::puff($layout, $x, $y);
            if (!$layout) json_error('That piece is gone.');
            $r = $layout['news'] + ['herbs' => 0, 'full' => false];
            unset($layout['news']);
            if ($r['n']) {
                if (random_int(1, 100) <= $kind['finds']['herbs']) { if (Crafting::giveFoundPart($pdo, $pid, 'herbs') === null) $r['full'] = true; else $r['herbs'] = 1; }
                if (Crafting::giveFoundPart($pdo, $pid, $kind['part']) === null) { $r['n'] = 0; $r['full'] = true; }
            }
            $left = (int)$round['digs_left'] - ($piece ? 1 : 0);
            $new = ['layout' => json_encode($layout), 'digs_left' => $left, 'is_open' => $left > 0 && !SmokeHive::over($layout) ? 1 : 0];
            $pdo->prepare('UPDATE gather_rounds SET layout = :l, digs_left = :d, is_open = :o WHERE id = :i')
                ->execute([':l' => $new['layout'], ':d' => $new['digs_left'], ':o' => $new['is_open'], ':i' => $roundId]);
            return $r + ['round' => $new + $round];
        });

        $extra = self::afterwards($pid, $spot, $res['round'], 0);
        $round = $res['round'];
        unset($res['round']);
        return ['smoke' => $res + ['extra' => $extra], 'view' => ['round' => self::shown($round)] + self::view($player)];
    }

    /** In the herb patch: a leaf of sprig $id turned over, or, with $cut, the sprig snipped. Only a snip uses up a try. */
    public static function herb(array $player, int $roundId, int $id, bool $cut): array {
        $pid = (int)$player['id'];
        $spot = self::requireHere($pid);
        $kind = self::KINDS[$spot['kind']];
        if (($kind['game'] ?? '') !== 'match') json_error('There are no herbs here.');

        $res = self::transact(function (\PDO $pdo) use ($pid, $roundId, $id, $cut, $spot, $kind) {
            $round = self::lockRound($pdo, $roundId, $pid, (int)$spot['id']);
            $layout = json_decode($round['layout'], true);
            $layout = $cut ? LookAlike::snip($layout, $id) : LookAlike::turn($layout, $id);
            if (!$layout) json_error($cut ? 'That one is cut already.' : 'That leaf can\'t be turned.');
            $r = $layout['news'] + ['wax' => 0, 'full' => false];
            unset($layout['news']);
            if ($r['n']) {
                if (random_int(1, 100) <= $kind['finds']['wax']) { if (Crafting::giveFoundPart($pdo, $pid, 'wax') === null) $r['full'] = true; else $r['wax'] = 1; }
                if (Crafting::giveFoundPart($pdo, $pid, $kind['part']) === null) { $r['n'] = 0; $r['full'] = true; }
            }
            $left = (int)$round['digs_left'] - ($cut ? 1 : 0);
            $new = ['layout' => json_encode($layout), 'digs_left' => $left, 'is_open' => $left > 0 && !LookAlike::over($layout) ? 1 : 0];
            $pdo->prepare('UPDATE gather_rounds SET layout = :l, digs_left = :d, is_open = :o WHERE id = :i')
                ->execute([':l' => $new['layout'], ':d' => $new['digs_left'], ':o' => $new['is_open'], ':i' => $roundId]);
            return $r + ['round' => $new + $round];
        });

        $extra = self::afterwards($pid, $spot, $res['round'], 0);
        $round = $res['round'];
        unset($res['round']);
        return ['herb' => $res + ['extra' => $extra], 'view' => ['round' => self::shown($round)] + self::view($player)];
    }

    /** At the berry bush: branch $id shaken, with the basket standing at $x. */
    public static function shake(array $player, int $roundId, int $id, int $x): array {
        $pid = (int)$player['id'];
        $spot = self::requireHere($pid);
        $kind = self::KINDS[$spot['kind']];
        if (($kind['game'] ?? '') !== 'shake') json_error('There is no berry bush here.');

        $res = self::transact(function (\PDO $pdo) use ($pid, $roundId, $id, $x, $spot, $kind) {
            $round = self::lockRound($pdo, $roundId, $pid, (int)$spot['id']);
            $layout = BerryShake::shake(json_decode($round['layout'], true), $id, $x);
            if (!$layout) json_error('You have shaken that one already.');
            $r = $layout['news'] + ['herbs' => 0, 'full' => false];
            unset($layout['news']);
            if ($r['n']) {
                if (random_int(1, 100) <= $kind['finds']['herbs']) { if (Crafting::giveFoundPart($pdo, $pid, 'herbs') === null) $r['full'] = true; else $r['herbs'] = 1; }
                if (Crafting::giveFoundPart($pdo, $pid, $kind['part']) === null) { $r['n'] = 0; $r['full'] = true; }
            }
            $left = (int)$round['digs_left'] - 1;
            $new = ['layout' => json_encode($layout), 'digs_left' => $left, 'is_open' => $left > 0 ? 1 : 0];
            $pdo->prepare('UPDATE gather_rounds SET layout = :l, digs_left = :d, is_open = :o WHERE id = :i')
                ->execute([':l' => $new['layout'], ':d' => $new['digs_left'], ':o' => $new['is_open'], ':i' => $roundId]);
            return $r + ['round' => $new + $round];
        });

        $extra = self::afterwards($pid, $spot, $res['round'], 0);
        $round = $res['round'];
        unset($res['round']);
        return ['shake' => $res + ['extra' => $extra], 'view' => ['round' => self::shown($round)] + self::view($player)];
    }

    /** On the beach: another wave, or trail $id brushed free, or the thing there lifted out. Only lifting uses a go. */
    public static function beach(array $player, int $roundId, string $act, int $id): array {
        $pid = (int)$player['id'];
        $spot = self::requireHere($pid);
        $kind = self::KINDS[$spot['kind']];
        if (($kind['game'] ?? '') !== 'wave') json_error('There is no beach here.');
        if (!in_array($act, ['wave', 'brush', 'lift'], true)) json_error('Unknown action', 400);

        $res = self::transact(function (\PDO $pdo) use ($pid, $roundId, $act, $id, $spot, $kind) {
            $round = self::lockRound($pdo, $roundId, $pid, (int)$spot['id']);
            $layout = json_decode($round['layout'], true);
            $layout = match ($act) { 'wave' => WaveLeft::wave($layout), 'brush' => WaveLeft::brush($layout, $id), 'lift' => WaveLeft::lift($layout, $id) };
            if (!$layout) self::fail($pdo, $act === 'wave' ? 'The sea has gone quiet. No more waves this time.' : ($act === 'brush' ? 'There is only sand here.' : 'Brush the sand off it first.'), 409);
            $r = ($layout['news'] ?? ['n' => 0, 'id' => $id, 'why' => '']) + ['act' => $act, 'find' => null, 'part' => '', 'full' => false];
            unset($layout['news']);
            $left = (int)$round['digs_left'];
            if ($act === 'lift') {
                $left--;
                $roll = random_int(1, 100);
                foreach ($kind['finds'] as $part => $pct) {
                    if ($roll > 0 && $roll <= $pct) { $r['find'] = Crafting::giveFoundPart($pdo, $pid, $part); if ($r['find'] === null) $r['full'] = true; else $r['part'] = $part; }
                    $roll -= $pct;
                }
                if ($r['n'] && Crafting::giveFoundPart($pdo, $pid, $kind['part']) === null) { $r['n'] = 0; $r['full'] = true; }
            }
            $new = ['layout' => json_encode($layout), 'digs_left' => $left, 'is_open' => $left > 0 ? 1 : 0];
            $pdo->prepare('UPDATE gather_rounds SET layout = :l, digs_left = :d, is_open = :o WHERE id = :i')
                ->execute([':l' => $new['layout'], ':d' => $new['digs_left'], ':o' => $new['is_open'], ':i' => $roundId]);
            return $r + ['round' => $new + $round];
        });

        $extra = self::afterwards($pid, $spot, $res['round'], 0);
        $round = $res['round'];
        unset($res['round']);
        return ['beach' => $res + ['extra' => $extra], 'view' => ['round' => self::shown($round)] + self::view($player)];
    }

    /** A hand between the stones by lamplight. $darks: how long the lamp was covered each time since the last one (LightsOut::readDarks). */
    public static function lights(array $player, int $roundId, string $darks, int $x, int $y): array {
        $pid = (int)$player['id'];
        $spot = self::requireHere($pid);
        $kind = self::KINDS[$spot['kind']];
        if (($kind['game'] ?? '') !== 'lights') json_error('There is nothing glowing here.');
        $new = LightsOut::readDarks($darks);
        if ($new === null || $x < 0 || $x > 700 || $y < 0 || $y > 500) json_error('That went wrong. Try it again.');

        $res = self::transact(function (\PDO $pdo) use ($pid, $roundId, $new, $x, $y, $spot, $kind) {
            $round = self::lockRound($pdo, $roundId, $pid, (int)$spot['id']);
            $layout = json_decode($round['layout'], true);
            $layout['darks'] = array_merge($layout['darks'], $new);
            $until = array_sum($layout['darks']) * LightsOut::TICK;
            if (count($layout['darks']) > 400) self::fail($pdo, 'That round is over.', 409);
            self::requireRealTime($pdo, $round, $layout, $layout['end'], $until);

            $r = LightsOut::reach($layout, $x, $y); $n = 0; $full = false;
            if ($r['grub'] >= 0) {
                $layout['gone'][] = $r['grub'];
                if (LightsOut::holds($r['off'])) { if (self::giveBait($pdo, $pid, $kind['bait']) === null) $full = true; else $n = 1; }
            }
            $find = null; $part = '';
            if ($r['clay']) {
                $find = Crafting::giveFoundPart($pdo, $pid, $layout['clay']['part']);
                if ($find === null) $full = true; else { $part = $layout['clay']['part']; $layout['took'] = 1; }
            }
            $layout['got'] += $n;
            $layout['end'] = round($until, 2);
            $left = (int)$round['digs_left'] - 1;
            $shy = $layout['got'] >= LightsOut::MOST && $left > 0;
            if ($shy) $left = 0;
            $pdo->prepare('UPDATE gather_rounds SET layout = :l, digs_left = :d, is_open = :o WHERE id = :i')
                ->execute([':l' => json_encode($layout), ':d' => $left, ':o' => $left > 0 ? 1 : 0, ':i' => $roundId]);
            $round = ['layout' => json_encode($layout), 'digs_left' => $left, 'is_open' => $left > 0 ? 1 : 0] + $round;
            return ['round' => $round, 'n' => $n, 'slipped' => $r['grub'] >= 0 && !$n && !$full, 'near' => $r['near'], 'moss' => $r['moss'],
                    'find' => $find, 'part' => $part, 'full' => $full, 'shy' => $shy, 'total' => $layout['got']];
        });

        $extra = self::afterwards($pid, $spot, $res['round'], $res['n']);
        $round = $res['round'];
        unset($res['round']);
        return ['lights' => $res + ['extra' => $extra], 'view' => ['round' => self::shown($round)] + self::view($player)];
    }

    /** They covered or uncovered the lamp on the page: only for the spot to act out. */
    public static function lamp(array $player): void {
        if ((self::KINDS[self::requireHere((int)$player['id'])['kind']]['game'] ?? '') !== 'lights') json_error('There is no lamp here.');
    }

    /** A kind that only comes out at night, and it isn't night there. */
    private static function asleep(array $spot): bool {
        return !empty(self::KINDS[$spot['kind']]['night']) && (int)($spot['is_night'] ?? 0) !== 1;
    }

    /** They'd like a copy of the tool to keep. The spot hands it over; this only says they may. */
    public static function keep(array $player): void {
        $spot = self::requireHere((int)$player['id']);
        if (empty(self::KINDS[$spot['kind']]['keep'])) json_error('There is nothing to keep here.');
    }

    /** What the page says happened took real time: after the last go, never ahead of the server's clock (4 s of leeway). */
    private static function requireRealTime(\PDO $pdo, array $round, array $layout, float $from, float $until): void {
        if ($from < $layout['end'] - 0.1 || $until > (int)$round['age'] + 4) self::fail($pdo, 'That went wrong. Try it again.', 409);
    }

    private static function lockRound(\PDO $pdo, int $roundId, int $pid, int $spotId): array {
        $s = $pdo->prepare('SELECT *, TIMESTAMPDIFF(SECOND, started_at, UTC_TIMESTAMP()) AS age FROM gather_rounds
                            WHERE id = :i AND player_id = :p AND spot_id = :s AND is_open = 1 FOR UPDATE');
        $s->execute([':i' => $roundId, ':p' => $pid, ':s' => $spotId]);
        $round = $s->fetch();
        if (!$round) self::fail($pdo, 'That round is over.', 409);
        return $round;
    }

    /** What a find sets off besides itself: quests, and at the end of a round a note and the builder's point. */
    private static function afterwards(int $pid, array $spot, array $round, int $bait): array {
        $extra = [];
        if ($bait > 0) {
            try {
                foreach (Quest::trackGather($pid, $bait) as $q) if (!empty($q['ready_to_claim'])) $extra[] = trim($q['message']);
            } catch (\Throwable $e) { error_log('Quest gather error: ' . $e->getMessage()); }
        }
        if ((int)$round['is_open'] === 0) {
            $note = Lore::onGather($pid);
            if ($note !== '') $extra[] = $note;
            self::guest((int)$spot['player_id'], $pid, 'gather', (int)$spot['id']);
        }
        return $extra;
    }

    private static function requireHere(int $pid): array {
        $spot = self::spotHere($pid);
        if (!$spot) json_error('Sit at the gathering spot to do that.', 403);
        return $spot;
    }

    private static function openRound(int $pid, int $spotId): ?array {
        $s = db()->prepare('SELECT *, TIMESTAMPDIFF(SECOND, started_at, UTC_TIMESTAMP()) AS age FROM gather_rounds WHERE player_id = :p AND spot_id = :s AND is_open = 1 ORDER BY id DESC LIMIT 1');
        $s->execute([':p' => $pid, ':s' => $spotId]);
        return $s->fetch() ?: null;
    }

    /** What the player may see of a round: hints, and what was dug up. All of it once it is over. */
    private static function shown(array $round): array {
        $open = (int)$round['is_open'] === 1;
        $base = ['id' => (int)$round['id'], 'digs_left' => (int)$round['digs_left'], 'open' => $open];
        $layout = json_decode($round['layout'], true);
        if (isset($layout['fish'])) return $base + NetSweep::shown($layout) + ['age' => (int)$round['age']];
        if (isset($layout['hoppers'])) return $base + HatTrick::shown($layout) + ['age' => (int)$round['age']];
        if (isset($layout['grubs'])) return $base + LightsOut::shown($layout) + ['age' => (int)$round['age']];
        if (isset($layout['ears'])) return $base + Shuck::shown($layout, $open);
        if (isset($layout['need'])) return $base + Dough::shown($layout);
        if (isset($layout['food'])) return $base + RopeTrap::shown($layout);
        if (isset($layout['shadows'])) return $base + HoldStill::shown($layout);
        if (isset($layout['band'])) return $base + CleanCut::shown($layout, $open);
        if (isset($layout['hive'])) return $base + SmokeHive::shown($layout);
        if (isset($layout['sprigs'])) return $base + LookAlike::shown($layout, $open);
        if (isset($layout['bush'])) return $base + BerryShake::shown($layout, $open);
        if (isset($layout['beach'])) return $base + WaveLeft::shown($layout, $open);
        if (isset($layout['crickets'])) return $base + Hush::shown($layout, $base['digs_left']) + ['age' => (int)$round['age']];
        $places = [];
        foreach ($layout as $p) {
            $dug = !empty($p['dug']);
            $places[] = ['hint' => $p['hint'], 'dug' => $dug] + ($dug || !$open ? ['in' => $p['in']] : []);
        }
        return $base + ['places' => $places];
    }

    private static function hide(array $kind): array {
        $in = array_fill(0, $kind['main'], 'bait');
        foreach ($kind['finds'] as $part => $pct) if (random_int(1, 100) <= $pct) $in[] = $part;
        $in = array_pad($in, self::PLACES, '');
        for ($i = self::PLACES - 1; $i > 0; $i--) { $j = random_int(0, $i); [$in[$i], $in[$j]] = [$in[$j], $in[$i]]; }
        return array_map(static function (string $what) use ($kind) {
            $weights = $kind['hints'][$what === 'bait' || $what === '' ? $what : 'find'];
            $roll = random_int(1, array_sum($weights));
            foreach ($weights as $hint => $w) { $roll -= $w; if ($roll <= 0) break; }
            return ['in' => $what, 'hint' => $hint];
        }, $in);
    }

    /** After an empty dig, half the time: which way something still is. Places are 4 across, 3 down. */
    private static function clue(array $layout, int $from): string {
        if (random_int(0, 1)) return '';
        $best = null; $near = 99;
        foreach ($layout as $i => $p) {
            if ($p['in'] !== 'bait' || !empty($p['dug'])) continue;
            $dx = $i % 4 - $from % 4; $dy = intdiv($i, 4) - intdiv($from, 4);
            if ($dx * $dx + $dy * $dy < $near) { $near = $dx * $dx + $dy * $dy; $best = [$dx, $dy]; }
        }
        if (!$best) return '';
        [$dx, $dy] = $best;
        if (abs($dx) >= abs($dy)) return $dx < 0 ? 'left' : 'right';
        return $dy < 0 ? 'up' : 'down';
    }

    private static function giveBait(\PDO $pdo, int $pid, string $name): ?string {
        $s = $pdo->prepare('SELECT bt.id, COALESCE(pb.quantity, 0) AS have FROM bait_types bt LEFT JOIN player_bait pb ON pb.bait_id = bt.id AND pb.player_id = :p WHERE bt.name = :n');
        $s->execute([':p' => $pid, ':n' => $name]);
        $bait = $s->fetch();
        if (!$bait) throw new \RuntimeException("Bait missing: {$name}");
        if ((int)$bait['have'] >= MAX_BAIT_STACK) return null;
        $pdo->prepare('INSERT INTO player_bait (player_id, bait_id, quantity, checked_on) VALUES (:p, :b, 1, UTC_DATE()) ON DUPLICATE KEY UPDATE quantity = quantity + 1')
            ->execute([':p' => $pid, ':b' => $bait['id']]);
        return $name;
    }

    // ═══════════════════════════════════════
    // BUILDERS
    // ═══════════════════════════════════════

    /** Points needed in total for a level: 15, 45, 90, 150 ... */
    public static function pointsFor(int $level): int {
        return (int)(15 * ($level - 1) * $level / 2);
    }

    public static function levelOf(int $points): int {
        $l = 1;
        while ($l < self::MAX_LEVEL && $points >= self::pointsFor($l + 1)) $l++;
        return $l;
    }

    private static function maxEnergy(int $level): int   { return 60 + 30 * ($level - 1); }
    private static function energyPerHour(int $level): int { return 2 + $level; }

    private static function ensureBuilder(int $pid): void {
        db()->prepare('INSERT IGNORE INTO gather_builders (player_id, energy) VALUES (:p, :e)')
            ->execute([':p' => $pid, ':e' => self::maxEnergy(1)]);
    }

    /** The builder with their level and their energy as it is now. */
    private static function builder(int $pid, bool $lock = false): array {
        if (!$lock) self::ensureBuilder($pid);
        $s = db()->prepare('
            SELECT b.*, GREATEST(0, TIMESTAMPDIFF(SECOND, b.energy_at, UTC_TIMESTAMP())) AS secs, p.is_admin, p.fishing_points
            FROM gather_builders b JOIN players p ON p.id = b.player_id WHERE b.player_id = :p' . ($lock ? ' FOR UPDATE' : ''));
        $s->execute([':p' => $pid]);
        $b = $s->fetch();
        $b['level'] = self::levelOf((int)$b['points']);
        $b['max'] = self::maxEnergy($b['level']);
        $b['per_hour'] = self::energyPerHour($b['level']);
        $b['energy'] = min($b['max'], (float)$b['energy'] + $b['per_hour'] * (int)$b['secs'] / 3600);
        // Admins put out what they like
        $b['slots'] = (int)$b['is_admin'] ? 999 : min(self::MAX_SLOTS, $b['level'] - 1 + (int)$b['bought_slots']);
        return $b;
    }

    private static function setEnergy(int $pid, float $energy): void {
        db()->prepare('UPDATE gather_builders SET energy = :e, energy_at = UTC_TIMESTAMP() WHERE player_id = :p')
            ->execute([':e' => round(max(0, $energy), 2), ':p' => $pid]);
    }

    /** Testers, until it opens to everyone: no daily limit, and their rounds use no energy. */
    private static function testing(int $pid): bool { return !self::live() && in_array($pid, self::TESTERS, true); }

    /** Rounds this player still has today at this builder's spots. Fuller energy = a bigger share. */
    private static function roundsLeft(int $pid, array $b): int {
        if (self::testing($pid)) return 99;
        $share = 0;
        foreach (self::SHARES as [$from, $rounds]) if ($b['energy'] >= $b['max'] * $from) { $share = $rounds; break; }
        if ($b['round_limit'] !== null) $share = min($share, (int)$b['round_limit']);
        $s = db()->prepare('SELECT COUNT(*) FROM gather_rounds WHERE player_id = :p AND builder_id = :b AND started_at >= UTC_DATE()');
        $s->execute([':p' => $pid, ':b' => $b['player_id']]);
        return max(0, $share - (int)$s->fetchColumn());
    }

    /** A spot works when it is switched on and among the first ones the builder has room for. */
    private static function activeIds(int $builderId): array {
        $s = db()->prepare('SELECT id FROM gather_spots WHERE player_id = :p AND is_on = 1
                            AND last_seen > UTC_TIMESTAMP() - INTERVAL ' . self::SEEN_MIN . ' MINUTE ORDER BY id LIMIT ' . self::builder($builderId)['slots']);
        $s->execute([':p' => $builderId]);
        return array_map('intval', $s->fetchAll(PDO::FETCH_COLUMN));
    }

    private static function isActive(array $spot): bool {
        return in_array((int)$spot['id'], self::activeIds((int)$spot['player_id']), true);
    }

    /** Someone used one of the builder's places: one point per person, place and UTC day. Never their own. */
    private static function guest(int $builderId, int $guestId, string $source, int $refId): void {
        if ($builderId === $guestId) return;
        try {
            self::ensureBuilder($builderId);
            $s = db()->prepare('INSERT IGNORE INTO gather_guests (builder_id, guest_id, day, source, ref_id) VALUES (:b, :g, UTC_DATE(), :s, :r)');
            $s->execute([':b' => $builderId, ':g' => $guestId, ':s' => $source, ':r' => $refId]);
            if ($s->rowCount() === 1) {
                db()->prepare('UPDATE gather_builders SET points = points + 1 WHERE player_id = :b')->execute([':b' => $builderId]);
            }
        } catch (\Throwable $e) { error_log('Gather guest: ' . $e->getMessage()); }
    }

    /** A fish was landed at a spot. Never throws: this must not cost anyone their catch. */
    public static function onCatch(int $playerId, int $spotId): void {
        try {
            $s = db()->prepare('SELECT player_id FROM fishing_spots WHERE id = :s AND is_system = 0');
            $s->execute([':s' => $spotId]);
            $owner = (int)$s->fetchColumn();
            if (!$owner || $owner === $playerId) return;
            self::guest($owner, $playerId, 'fish', $spotId);
            $woke = self::transact(function () use ($owner) {
                $b = self::builder($owner, true);
                self::setEnergy($owner, min($b['max'], $b['energy'] + self::CATCH_ENERGY));
                return $b['energy'] < 1;
            });
            if ($woke) self::pushStates($owner);
        } catch (\Throwable $e) { error_log('Gather energy: ' . $e->getMessage()); }
    }

    /** The builder's own page. */
    public static function builderPage(array $player): array {
        $pid = (int)$player['id'];
        $b = self::builder($pid);
        $active = self::activeIds($pid);
        $s = db()->prepare('
            SELECT gs.id, gs.kind, gs.region_name, gs.is_on, gs.last_seen,
                   gs.last_seen > UTC_TIMESTAMP() - INTERVAL ' . self::SEEN_MIN . ' MINUTE AS here,
                   (SELECT COUNT(DISTINCT r.player_id) FROM gather_rounds r
                     WHERE r.spot_id = gs.id AND r.player_id <> gs.player_id AND r.started_at > UTC_TIMESTAMP() - INTERVAL 7 DAY) AS guests
            FROM gather_spots gs WHERE gs.player_id = :p ORDER BY here DESC, gs.id
        ');
        $s->execute([':p' => $pid]);
        $spots = array_map(static fn($r) => [
            'id' => (int)$r['id'], 'name' => self::KINDS[$r['kind']]['name'] ?? $r['kind'], 'region' => $r['region_name'],
            'on' => (int)$r['is_on'] === 1, 'here' => (int)$r['here'] === 1, 'active' => in_array((int)$r['id'], $active, true),
            'guests' => (int)$r['guests'], 'last_seen' => $r['last_seen'],
        ], $s->fetchAll());
        $bought = (int)$b['bought_slots'];
        return [
            'level' => $b['level'], 'points' => (int)$b['points'],
            'level_from' => self::pointsFor($b['level']),
            'level_next' => $b['level'] < self::MAX_LEVEL ? self::pointsFor($b['level'] + 1) : null,
            'energy' => (int)floor($b['energy']), 'energy_max' => $b['max'], 'per_hour' => $b['per_hour'],
            'slots' => (int)$b['is_admin'] ? null : $b['slots'], 'used' => count($active),
            'slot_price' => self::SLOT_PRICES[$bought] ?? null, 'fishing_points' => (int)$b['fishing_points'],
            'round_limit' => $b['round_limit'] === null ? null : (int)$b['round_limit'],
            'spots' => $spots,
        ];
    }

    public static function buySlot(array $player): array {
        $pid = (int)$player['id'];
        self::ensureBuilder($pid);
        self::transact(function (\PDO $pdo) use ($pid) {
            $b = self::builder($pid, true);
            $price = self::SLOT_PRICES[(int)$b['bought_slots']] ?? null;
            if ($price === null) self::fail($pdo, 'You have bought all the places you can. Your builder level gives more.');
            $s = $pdo->prepare('UPDATE players SET fishing_points = fishing_points - :c WHERE id = :p AND fishing_points >= :c2');
            $s->execute([':c' => $price, ':c2' => $price, ':p' => $pid]);
            if ($s->rowCount() !== 1) self::fail($pdo, "You need {$price} fishing points for that.");
            $pdo->prepare('UPDATE gather_builders SET bought_slots = bought_slots + 1 WHERE player_id = :p')->execute([':p' => $pid]);
        });
        self::pushStates($pid);
        return self::builderPage($player);
    }

    /** $limit 0 = no limit of their own. It can only lower what the energy allows. */
    public static function setLimit(array $player, int $limit): array {
        if (!in_array($limit, [0, 5, 10, 20], true)) json_error('Pick one of the limits.');
        self::ensureBuilder((int)$player['id']);
        db()->prepare('UPDATE gather_builders SET round_limit = :l WHERE player_id = :p')
            ->execute([':l' => $limit ?: null, ':p' => $player['id']]);
        return self::builderPage($player);
    }

    public static function toggle(array $player, int $spotId, bool $on): array {
        $pid = (int)$player['id'];
        if ($on) {
            $b = self::builder($pid);
            if (count(array_diff(self::activeIds($pid), [$spotId])) >= $b['slots']) json_error('All your places are in use. Switch another one off first.');
        }
        db()->prepare('UPDATE gather_spots SET is_on = :o WHERE id = :s AND player_id = :p')
            ->execute([':o' => $on ? 1 : 0, ':s' => $spotId, ':p' => $pid]);
        self::pushStates($pid);
        return self::builderPage($player);
    }

    /** Forget a spot that is no longer out. One still standing would only sign in again. */
    public static function forget(array $player, int $spotId): array {
        db()->prepare('DELETE FROM gather_spots WHERE id = :s AND player_id = :p AND last_seen < UTC_TIMESTAMP() - INTERVAL ' . self::SEEN_MIN . ' MINUTE')
            ->execute([':s' => $spotId, ':p' => $player['id']]);
        return self::builderPage($player);
    }

    /** For the land page: every builder with a gathering spot in this region. */
    public static function inRegion(string $region, string $gridIdentity): array {
        $s = db()->prepare('
            SELECT gs.player_id, p.display_name, COUNT(*) AS spots FROM gather_spots gs JOIN players p ON p.id = gs.player_id
            WHERE gs.region_name = :r AND ' . Grid::sameGridSql('gs.grid_name', ':gi') . '
              AND gs.last_seen > UTC_TIMESTAMP() - INTERVAL ' . self::SEEN_MIN . ' MINUTE
            GROUP BY gs.player_id, p.display_name ORDER BY p.display_name
        ');
        $s->execute([':r' => $region, ':gi' => $gridIdentity]);
        return array_map(static function ($r) {
            $b = self::builder((int)$r['player_id']);
            return ['name' => $r['display_name'], 'spots' => (int)$r['spots'], 'level' => $b['level'],
                    'energy' => (int)floor($b['energy']), 'energy_max' => $b['max']];
        }, $s->fetchAll());
    }

    // ═══════════════════════════════════════
    // THE OBJECT
    // ═══════════════════════════════════════

    /** A spot says it is there, on rez and as a heartbeat. The sim's headers name it, its owner and its region. */
    public static function registerPrim(string $gridName, array $in): array {
        $owner = strtolower((string)($_SERVER['HTTP_X_SECONDLIFE_OWNER_KEY'] ?? ''));
        $prim  = strtolower((string)($_SERVER['HTTP_X_SECONDLIFE_OBJECT_KEY'] ?? ''));
        $region = self::headerRegion();
        if ($owner === '' || $region === '' || !preg_match('/^[0-9a-f-]{36}$/', $prim)) json_error('not_from_a_sim', 401);
        $kind = (string)($in['kind'] ?? '');
        if (!isset(self::KINDS[$kind])) json_error('Unknown kind of gathering spot.');

        $s = db()->prepare('SELECT * FROM players WHERE id = (SELECT pu.player_id FROM player_uuids pu WHERE pu.uuid = :u)');
        $s->execute([':u' => $owner]);
        $player = $s->fetch();
        if (!$player || !empty($player['is_banned'])) json_error('You need an OSFishing account to put this out.', 403);
        self::requireAccess($player);
        $pid = (int)$player['id'];

        $url = (string)($in['callback_url'] ?? '');
        if (!preg_match('#^https?://[^\s]{5,500}$#', $url)) $url = null;
        $s = db()->prepare('SELECT player_id FROM gather_spots WHERE prim_uuid = :u');
        $s->execute([':u' => $prim]);
        if ($s->fetchColumn() === false) self::freeGoneSpots($pid);
        db()->prepare('
            INSERT INTO gather_spots (player_id, kind, prim_uuid, region_name, grid_name, pos_x, pos_y, pos_z, callback_url, is_night)
            VALUES (:p, :k, :u, :r, :g, :x, :y, :z, :c, :n)
            ON DUPLICATE KEY UPDATE player_id = VALUES(player_id), kind = VALUES(kind), region_name = VALUES(region_name), grid_name = VALUES(grid_name),
                pos_x = VALUES(pos_x), pos_y = VALUES(pos_y), pos_z = VALUES(pos_z), callback_url = VALUES(callback_url), is_night = VALUES(is_night), last_seen = UTC_TIMESTAMP()
        ')->execute([':n' => isset($in['night']) ? (int)((int)$in['night'] === 1) : null, ':p' => $pid, ':k' => $kind, ':u' => $prim, ':r' => $region, ':g' => $gridName, ':c' => $url,
                     ':x' => (float)($in['pos_x'] ?? 0), ':y' => (float)($in['pos_y'] ?? 0), ':z' => (float)($in['pos_z'] ?? 0)]);
        if ($url) Grid::checkPushLater($gridName, $url);
        $s = db()->prepare('SELECT * FROM gather_spots WHERE prim_uuid = :u');
        $s->execute([':u' => $prim]);
        return self::stateFor($s->fetch());
    }

    /**
     * Everything in use and a new one comes out: spots that were picked up
     * still hold their place until they go silent. Ask them; one whose
     * address is dead is gone.
     */
    private static function freeGoneSpots(int $pid): void {
        $active = self::activeIds($pid);
        if (!$active || count($active) < self::builder($pid)['slots']) return;
        $s = db()->prepare('SELECT id, callback_url FROM gather_spots WHERE id IN (' . implode(',', $active) . ') AND callback_url IS NOT NULL');
        $s->execute();
        foreach ($s->fetchAll() as $r) {
            if (PushQueue::ask($r['callback_url'], ['type' => 'ping'], 3)['dead']) {
                db()->prepare('DELETE FROM gather_spots WHERE id = :i')->execute([':i' => $r['id']]);
            }
        }
    }

    /** What the object shows, and when to ask again. */
    private static function stateFor(array $spot): array {
        $b = self::builder((int)$spot['player_id']);
        $active = self::isActive($spot);
        $cost = self::KINDS[$spot['kind']]['cost'];
        $ready = $active && $b['energy'] >= $cost;
        $wait = $active && !$ready ? (int)ceil(($cost - $b['energy']) / $b['per_hour'] * 3600) + 5 : 1800;
        return ['spot_id' => (int)$spot['id'], 'state' => $ready && !self::asleep($spot) ? 'ready' : 'empty', 'placed' => $active ? 1 : 0, 'next' => max(60, min(1800, $wait))];
    }

    /** Tell the builder's spots to ask how they stand (they run dry and come back together). */
    private static function pushStates(int $builderId): void {
        $s = db()->prepare('SELECT callback_url FROM gather_spots WHERE player_id = :p AND callback_url IS NOT NULL AND last_seen > UTC_TIMESTAMP() - INTERVAL ' . self::SEEN_MIN . ' MINUTE LIMIT 40');
        $s->execute([':p' => $builderId]);
        foreach ($s->fetchAll(PDO::FETCH_COLUMN) as $url) PushQueue::sendLater($url, ['type' => 'gather_refresh']);
    }

    // ═══════════════════════════════════════

    /** All or nothing; runs again when another request got in the way (as in Market). */
    private static function transact(callable $fn) {
        $pdo = db();
        for ($try = 1; ; $try++) {
            $pdo->beginTransaction();
            try {
                $result = $fn($pdo);
                $pdo->commit();
                return $result;
            } catch (\Throwable $e) {
                if ($pdo->inTransaction()) $pdo->rollBack();
                $deadlock = $e instanceof \PDOException && in_array((int)($e->errorInfo[1] ?? 0), [1213, 1205, 1020], true);
                if (!$deadlock || $try >= 3) throw $e;
            }
        }
    }

    private static function fail(\PDO $pdo, string $msg, int $status = 400): void {
        $pdo->rollBack();
        json_error($msg, $status);
    }
}
