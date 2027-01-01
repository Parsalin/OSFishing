<?php
/**
 * Hush.php - the cricket game: creep closer while it sings, keep still while it listens.
 *
 * Three crickets, one after the other. The page gets the cricket it is on: its
 * song (ticks of singing and silence, over and over), how far away it is and how
 * nervous it is, because all of that shows. It sends back when the hands moved,
 * tick by tick; the same creep is played again here and only this counts. It
 * never gets the crickets still to come, nor whether closing the hands will work.
 *
 * run() is also in web/public/hud/hush.js. Change both.
 */
class Hush
{
    const TICK   = 0.05;
    const GRACE  = 12;      // ticks of silence before it minds (0.6 s)
    const START  = 3;       // ticks of moving in the silence that startle it
    const LONG   = 14;      // and this many startle it again
    const NEAR   = 0.10;    // a find beside the way can be picked up from here ...
    const PAST   = 0.55;    // ... to here, as a share of the way
    const MOST   = 12000;   // ten minutes for one cricket
    const CHANCE = 76;      // % that the hands close over it in time
    const NERVES = 20;      // % less for every time it was startled

    public static function start(array $kind): array {
        $takes = [0, 1, 2]; shuffle($takes);
        $crickets = [];
        foreach ($takes as $take) {
            $song = [];
            for ($i = 0; $i < 7; $i++) { $song[] = random_int(30, 64); $song[] = random_int(28, 56); }
            $crickets[] = ['take' => $take, 'flip' => random_int(0, 1), 'way' => random_int(86, 116), 'song' => $song,
                           'nerve' => random_int(1, 100) <= 60 ? 2 : 3, 'find' => ''];
        }
        $roll = random_int(1, 100);
        foreach ($kind['finds'] as $part => $pct) {
            $roll -= $pct;
            if ($roll <= 0) { $crickets[random_int(0, 2)]['find'] = $part; break; }
        }
        return ['crickets' => $crickets, 'end' => 0, 'got' => 0];
    }

    /** Only the cricket they are on. */
    public static function shown(array $l, int $left): array {
        $n = min(2, 3 - $left);
        return ['n' => $n, 'cricket' => $l['crickets'][$n], 'end' => $l['end']];
    }

    /** "12,8,30": still for 12 ticks, moving for 8, still for 30 ... */
    public static function readMoves(string $moves): ?array {
        if (strlen($moves) > 6000 || !preg_match('/^\d{1,5}(,\d{1,5})*$/', $moves)) return null;
        $runs = array_map('intval', explode(',', $moves));
        $sum = array_sum($runs);
        return $sum >= 1 && $sum <= self::MOST ? $runs : null;
    }

    /** Play it: how it ended ('' = not yet), how often it was startled, if the find was picked up, and the ticks it took. */
    public static function run(array $c, array $runs, int $pick): array {
        $way = 0; $nerves = 0; $moved = 0; $picked = false; $k = 0;
        $i = 0; $at = 0;                                    // place in the song, ticks into it
        foreach ($runs as $r => $ticks) {
            for ($j = 0; $j < $ticks; $j++, $k++) {
                if ($at >= $c['song'][$i]) { $at = 0; $moved = 0; $i = ($i + 1) % count($c['song']); }
                $quiet = $i % 2 === 1;
                if ($r % 2 === 1) {
                    $way++;
                    if ($quiet && $at >= self::GRACE) {
                        $moved++;
                        if ($moved === self::START || $moved === self::LONG) $nerves++;
                    }
                }
                if ($k === $pick && !$picked && $c['find'] !== '' && $way >= $c['way'] * self::NEAR && $way <= $c['way'] * self::PAST) {
                    $picked = true; $nerves++;
                }
                $at++;
                if ($nerves >= $c['nerve']) return ['end' => 'gone', 'nerves' => $nerves, 'picked' => $picked, 'ticks' => $k + 1];
                if ($way >= $c['way']) return ['end' => 'near', 'nerves' => $nerves, 'picked' => $picked, 'ticks' => $k + 1];
            }
        }
        return ['end' => '', 'nerves' => $nerves, 'picked' => $picked, 'ticks' => $k];
    }

    public static function caught(array $run): bool {
        return $run['end'] === 'near' && random_int(1, 100) <= self::CHANCE - self::NERVES * $run['nerves'];
    }
}
