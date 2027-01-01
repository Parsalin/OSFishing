<?php
/**
 * HatTrick.php - the grasshopper game: drop a straw hat where one is about to land.
 *
 * Three grasshoppers hop round a patch of meadow, each in its own way. One that
 * sits and has its wits about it springs off when a hat comes down; one that is
 * just landing doesn't. The player has three drops of the hat.
 *
 * The page gets the whole dance, because it shows it. It sends the tick and the
 * place of each drop; the meadow is played again here from the start, with every
 * earlier drop in it, and only this counts. Whether one stays under the hat when
 * it is lifted is decided here, at the drop.
 *
 * Meadow (tick) is also in web/public/hud/hat.js. Change both.
 */
class HatTrick
{
    const TICK   = 0.05;
    const FLAT   = 0.743;   // the picture looks down at a slant: this much less high than wide
    const SCARE  = 3;       // ticks after the drop: those who see it coming jump
    const FALL   = 7;       // the hat is down
    const LIFT   = 40;      // and up again
    const NEXT   = 48;      // soonest next drop
    const SETTLE = 14;      // ticks after a landing before one is alert again
    const LATE   = 5;       // still in the air, but this close to landing: under the hat
    const R      = 80;      // the hat covers this far ...
    const WIDE   = 130;     // ... and frightens this far
    const MOST   = 72000;   // an hour
    const CHANCE = 72;      // % that one under the hat is still there when it's lifted

    /** How each kind of jumper moves: length of a hop, ticks it sits, how it picks its way. */
    const WAYS = [
        'even'   => ['hop' => [118, 128], 'sit' => [26, 36], 'turn' => 14, 'zig' => 0],
        'zigzag' => ['hop' => [96, 110],  'sit' => [20, 28], 'turn' => 8,  'zig' => 48],
        'far'    => ['hop' => [225, 290], 'sit' => [56, 88], 'turn' => 70, 'zig' => 0],
    ];

    public static function start(array $kind): array {
        $hoppers = [];
        foreach (self::WAYS as $way) $hoppers[] = self::path($way, 90);
        $find = null; $roll = random_int(1, 100);
        foreach ($kind['finds'] as $part => $pct) {
            $roll -= $pct;
            if ($roll <= 0) { $find = ['part' => $part, 'x' => random_int(150, 550), 'y' => random_int(190, 380), 't' => random_int(70, 230)]; break; }
        }
        return ['hoppers' => $hoppers, 'find' => $find, 'drops' => [], 'end' => 0, 'got' => 0];
    }

    /** Landings: [x, y, ticks it sits there]. */
    private static function path(array $way, int $n): array {
        $x = random_int(130, 570); $y = random_int(170, 390); $dir = random_int(0, 359); $out = [];
        for ($i = 0; $i < $n; $i++) {
            $out[] = [(int)round($x), (int)round($y), random_int(...$way['sit'])];
            $dir += random_int(-$way['turn'], $way['turn']);
            $len = random_int(...$way['hop']); $side = $i % 2 ? $way['zig'] : -$way['zig'];
            for ($try = 0; $try < 24; $try++) {                     // turn until it stays in the picture
                $a = deg2rad($dir + $side); $nx = $x + $len * cos($a); $ny = $y + $len * sin($a) * self::FLAT;
                if ($nx >= 75 && $nx <= 625 && $ny >= 125 && $ny <= 425) break;
                $dir += ($i % 3 ? 30 : -30);
                $nx = max(75, min(625, $nx)); $ny = max(125, min(425, $ny));
            }
            $x = $nx; $y = $ny;
        }
        return $out;
    }

    public static function shown(array $l): array {
        return ['hoppers' => $l['hoppers'], 'find' => $l['find'], 'drops' => $l['drops'], 'end' => $l['end']];
    }

    /** What the hat comes down on. null = a drop that can't be. */
    public static function drop(array $l, int $t, int $x, int $y): ?array {
        $last = $l['drops'] ? end($l['drops'])['t'] + self::NEXT : 0;
        if ($t < $last || $t > self::MOST || $x < 0 || $x > 700 || $y < 0 || $y > 500) return null;
        $l['drops'][] = ['t' => $t, 'x' => $x, 'y' => $y, 'got' => []];
        $m = self::meadow($l, $t + self::FALL);
        $f = $l['find'];
        return ['under' => array_keys(array_filter($m, fn($h) => $h['under'])),
                'find' => $f && empty($l['took']) && $t + self::FALL >= $f['t'] && self::far($f['x'], $f['y'], $x, $y) < self::R];
    }

    public static function stays(): bool { return random_int(1, 100) <= self::CHANCE; }

    private static function far(float $x, float $y, float $x2, float $y2): float {
        return sqrt(($x - $x2) ** 2 + (($y - $y2) / self::FLAT) ** 2);
    }

    /** Where every grasshopper is after this tick. */
    public static function meadow(array $l, int $until): array {
        $H = [];
        foreach ($l['hoppers'] as $p) $H[] = ['i' => 0, 'fly' => false, 'at' => 0, 'dur' => 0, 'under' => false, 'gone' => false];
        $leap = function (array &$h, array $p): void {
            $a = $p[$h['i']]; $b = $p[($h['i'] + 1) % count($p)];
            $h['fly'] = true; $h['at'] = 0; $h['dur'] = 14 + intdiv((int)floor(self::far($a[0], $a[1], $b[0], $b[1])), 30);
        };
        for ($k = 1; $k <= $until; $k++) {
            foreach ($H as $n => &$h) {
                if ($h['gone'] || $h['under']) continue;
                $p = $l['hoppers'][$n]; $h['at']++;
                if ($h['fly']) { if ($h['at'] >= $h['dur']) { $h['i'] = ($h['i'] + 1) % count($p); $h['fly'] = false; $h['at'] = 0; } }
                elseif ($h['at'] >= $p[$h['i']][2]) $leap($h, $p);
            }
            unset($h);
            foreach ($l['drops'] as $d) {
                $s = $k - $d['t'];
                if ($s !== self::SCARE && $s !== self::FALL && $s !== self::LIFT) continue;
                foreach ($H as $n => &$h) {
                    if ($h['gone']) continue;
                    $p = $l['hoppers'][$n]; $q = $p[$h['fly'] ? ($h['i'] + 1) % count($p) : $h['i']];
                    $r = self::far($q[0], $q[1], $d['x'], $d['y']);
                    if ($s === self::SCARE) { if (!$h['fly'] && !$h['under'] && $h['at'] >= self::SETTLE && $r < self::WIDE) $leap($h, $p); }
                    elseif ($s === self::FALL) { if ($r < self::R && (!$h['fly'] || $h['dur'] - $h['at'] <= self::LATE)) $h['under'] = true; }
                    elseif ($h['under']) {
                        if (in_array($n, $d['got'], true)) { $h['gone'] = true; $h['under'] = false; continue; }
                        if ($h['fly']) { $h['i'] = ($h['i'] + 1) % count($p); $h['fly'] = false; }
                        $h['under'] = false; $leap($h, $p);
                    }
                }
                unset($h);
            }
        }
        return $H;
    }
}
