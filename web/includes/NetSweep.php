<?php
/**
 * NetSweep.php - the minnow game: draw a net slowly through fish shadows.
 *
 * The fish swim along paths made up when the round starts. They are on the
 * screen, so the page gets them, and how the fish react to the net. The page
 * sends where the net went; the same sweep is worked out here again, and only
 * this counts. What it never gets: which shadows end up in the net (rolled
 * here, afterwards) and whether the glint is anything.
 *
 * run() and swim() are also in web/public/hud/sweep.js. Change both or the
 * screen and the catch no longer agree (a test compares them).
 *
 * Units: the water is 700 x 500, seconds.
 */
class NetSweep
{
    const W = 700, H = 500;
    const TICK  = 0.05;    // the page notes the net this often
    const FISH  = 11;
    const NET   = 30;      // how near counts as passed
    const REACH = 560;     // one sweep goes this far, then the net comes up
    const MAX_POINTS = 260;

    const CHANCE = 13;     // % for each shadow passed
    const MAX    = 5;      // minnows a round

    /** A new round. $kind['finds']: the one part a glint can be, and how often it is. */
    public static function start(array $kind): array {
        $fish = [];
        for ($i = 0; $i < self::FISH; $i++) {
            // place in the school, two slow sways each way, size
            $fish[] = [self::r(-125, 125), self::r(-85, 85),
                       self::r(.35, .55), self::r(0, 6.28), self::r(.7, .95), self::r(0, 6.28),
                       self::r(.35, .55), self::r(0, 6.28), self::r(.7, .95), self::r(0, 6.28), self::r(.8, 1.2)];
        }
        $part = (string)array_key_first($kind['finds']);
        return [
            'fish' => $fish,
            'mid'  => [self::r(.06, .09), self::r(0, 6.28), self::r(.08, .11), self::r(0, 6.28)],
            'pace' => self::r(125, 190),          // px a second, just right today
            'glint' => random_int(1, 100) <= 70 ? [self::r(70, 630), self::r(60, 440)] : null,
            'part' => random_int(1, 100) <= $kind['finds'][$part] ? $part : '',
            'end' => 0, 'got' => 0,
        ];
    }

    private static function r(float $a, float $b): float { return round($a + ($b - $a) * random_int(0, 1000000) / 1000000, 3); }

    /** What the page needs to draw it. */
    public static function shown(array $l): array {
        return ['fish' => $l['fish'], 'mid' => $l['mid'], 'pace' => $l['pace'], 'glint' => $l['glint'], 'end' => $l['end']];
    }

    public static function readPath(string $path): ?array {
        if (strlen($path) > self::MAX_POINTS * 14) return null;
        $out = [];
        foreach (explode(';', $path) as $p) {
            if (!preg_match('/^(\d{1,3}(?:\.\d)?),(\d{1,3}(?:\.\d)?)$/', $p, $m)) return null;
            if ($m[1] > self::W || $m[2] > self::H) return null;
            $out[] = [(float)$m[1], (float)$m[2]];
        }
        return count($out) >= 4 && count($out) <= self::MAX_POINTS ? $out : null;
    }

    /** Where a fish would be if nothing bothered it. */
    public static function swim(array $mid, array $f, float $t): array {
        return [350 + 150 * sin($t * $mid[0] + $mid[1]) + $f[0] + 34 * sin($t * $f[2] + $f[3]) + 18 * sin($t * $f[4] + $f[5]),
                250 + 95 * sin($t * $mid[2] + $mid[3]) + $f[1] + 28 * sin($t * $f[6] + $f[7]) + 15 * sin($t * $f[8] + $f[9])];
    }

    /** One sweep. Returns how many shadows were passed, if the glint was, and what was wrong with the pace. */
    public static function run(array $l, float $from, array $points): array {
        $n = count($l['fish']);
        $ox = $oy = $fear = array_fill(0, $n, 0.0);
        $hit = array_fill(0, $n, false);
        $v = 0.0; $far = 0.0; $fast = 0; $slow = 0; $glint = false; $ticks = 0;
        foreach ($points as $k => [$x, $y]) {
            if ($far > self::REACH * 1.1) break;
            $ticks++;
            $d = $k ? hypot($x - $points[$k - 1][0], $y - $points[$k - 1][1]) : 0.0;
            $far += $d;
            $v += ($d / self::TICK - $v) * .26;
            $r = $v / $l['pace'];
            if ($r > 1.45) $fast++;
            if ($r < .45 && $k > 10) $slow++;
            if ($l['glint'] && $r <= 1.45 && hypot($x - $l['glint'][0], $y - $l['glint'][1]) < self::NET) $glint = true;
            $at = [];
            foreach ($l['fish'] as $i => $f) {
                $p = self::swim($l['mid'], $f, $from + $k * self::TICK);
                $at[$i] = [$p[0] + $ox[$i], $p[1] + $oy[$i]];
            }
            for ($i = 0; $i < $n; $i++) {
                $dx = $at[$i][0] - $x; $dy = $at[$i][1] - $y;
                $q = max(1.0, hypot($dx, $dy));
                if ($r > 1.45 && $q < 135) $fear[$i] = 1.2;
                if ($fear[$i] > 0) {                          // gone
                    $s = 220 * min(1.0, $fear[$i]) * self::TICK / $q;
                    $ox[$i] += $dx * $s; $oy[$i] += $dy * $s;
                    $fear[$i] -= self::TICK;
                } elseif ($r < .45 && $k > 10 && $q < 85) {   // out of the way, no hurry
                    $s = 62 * self::TICK / $q;
                    $ox[$i] += $dx * $s; $oy[$i] += $dy * $s;
                } else {
                    $ox[$i] *= .97; $oy[$i] *= .97;
                    if ($q < self::NET && $r >= .45 && !$hit[$i]) {
                        $hit[$i] = true;
                        for ($j = 0; $j < $n; $j++) {         // some of its friends notice
                            if ($j !== $i && !$hit[$j] && $fear[$j] <= 0 && ($i * 7 + $j * 3) % 10 < 3
                                && hypot($at[$j][0] - $at[$i][0], $at[$j][1] - $at[$i][1]) < 90) $fear[$j] = .7;
                        }
                    }
                }
            }
        }
        $passed = count(array_filter($hit));
        return ['passed' => $passed, 'glint' => $glint,
                'pace' => $fast > $ticks * .3 ? 'fast' : ($slow > $ticks * .5 ? 'slow' : '')];
    }

    /** How many stay in the net. */
    public static function caught(int $passed, int $already): int {
        $n = 0;
        for ($i = 0; $i < $passed; $i++) if (random_int(1, 100) <= self::CHANCE) $n++;
        return min($n, self::MAX - $already);
    }
}
