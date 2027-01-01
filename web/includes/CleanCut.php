<?php
/**
 * CleanCut.php - the clay game: a wire drawn through the face of a clay bank.
 *
 * A band of smooth clay runs across the bank. It only shows where the earth has
 * crumbled away; in between, two thin layers of soil follow it loosely. The wire
 * cuts where the player draws. A long enough stretch in the clay, without a
 * break, and a clean slab comes off. A stone in the way ends the cut there,
 * and comes out with it. Every cut uncovers the clay it touched, or nearly did.
 *
 * The page gets the clay that shows, the soil layers, the stones and the worm's
 * tail. It never gets where the clay runs under the earth while the round is open.
 */
class CleanCut
{
    const W = 700; const H = 500;
    const STEP   = 25;            // the band is stored every this many px: 29 places
    const HALF   = 20;            // half as thick as the band
    const BIN    = 10;            // a cut is judged in pieces this wide
    const SHORT  = 150;           // a cut must cross at least this much
    const NEED   = 460;           // px of unbroken clay for a slab: one lump a cut, so 3 in a round
    const NEAR   = 26;            // px outside the band where a cut still uncovers it
    const LAYER  = 28;            // how far a soil layer strays from the band
    const DRIFT  = 26;            // how far the band moves between one cut and the next, deeper in

    public static function start(array $kind): array {
        $y = random_int(180, 320); $knots = [$y];
        for ($i = 0; $i < 4; $i++) {
            $d = random_int(45, 110) * (random_int(0, 1) ? 1 : -1);
            if ($y + $d < 130 || $y + $d > 370) $d = -$d;
            $knots[] = $y += $d;
        }
        $band = self::curve($knots);
        $last = count($band) - 1;
        $seen = array_fill(0, $last + 1, 0);
        $a = random_int(0, 3); $b = random_int($last - 7, $last - 4);
        for ($i = 0; $i < 4; $i++) $seen[$a + $i] = $seen[$b + $i] = 1;
        if (random_int(1, 4) === 1) { $m = random_int(11, 14); for ($i = 0; $i < 3; $i++) $seen[$m + $i] = 1; }

        $stones = [];
        foreach ([[18, 32], [18, 32], [75, 125], [75, 125]] as $i => $far) {
            for ($try = 0; $try < 60; $try++) {
                $x = random_int(90, 610); $r = random_int(17, 25);
                $y = self::at($band, $x) + random_int(...$far) * (random_int(0, 1) ? 1 : -1);
                $ok = $y > 45 && $y < 455;
                foreach ($stones as $s) if (hypot($s['x'] - $x, $s['y'] - $y) < 110) $ok = false;
                if ($ok) { $stones[] = ['id' => $i, 'x' => $x, 'y' => (int)round($y), 'r' => $r]; break; }
            }
        }
        usort($stones, static fn($p, $q) => $p['x'] <=> $q['x']);      // their order says nothing about which are in the way
        foreach ($stones as $i => &$s) $s['id'] = $i + 1;
        unset($s);

        $worm = null;
        if (random_int(1, 100) <= ($kind['finds']['worms'] ?? 0)) {
            for ($try = 0; $try < 60 && !$worm; $try++) {
                $x = random_int(120, 580); $y = (int)round(self::at($band, $x)) + random_int(70, 105) * (random_int(0, 1) ? 1 : -1);
                $ok = $y > 50 && $y < 450;
                foreach ($stones as $s) if (hypot($s['x'] - $x, $s['y'] - $y) < 65) $ok = false;
                if ($ok) $worm = [$x, $y];
            }
        }
        return ['band' => $band, 'layers' => [self::layer($band, -74), self::layer($band, 74)], 'seen' => $seen,
                'stones' => $stones, 'worm' => $worm, 'got' => 0, 'cuts' => 0];
    }

    /** A smooth line through knots spread evenly over the width. */
    private static function curve(array $knots): array {
        $out = []; $n = count($knots) - 1;
        for ($x = 0; $x <= self::W; $x += self::STEP) {
            $k = $x / self::W * $n; $i = min($n - 1, (int)$k); $t = (1 - cos(M_PI * ($k - $i))) / 2;
            $out[] = (int)round($knots[$i] + ($knots[$i + 1] - $knots[$i]) * $t);
        }
        return $out;
    }

    private static function layer(array $band, int $off): array {
        $stray = self::curve(array_map(static fn() => random_int(-self::LAYER, self::LAYER), range(0, 5)));
        return array_map(static fn($y, $s) => $y + $off + $s, $band, $stray);
    }

    private static function at(array $line, float $x): float {
        $k = max(0, min(self::W, $x)) / self::STEP; $i = min(count($line) - 2, (int)$k);
        return $line[$i] + ($line[$i + 1] - $line[$i]) * ($k - $i);
    }

    /** "x,y;x,y;..." from the page: one way only, so a line that turns back is flattened. Null if it is no cut. */
    public static function readPath(string $raw): ?array {
        if (strlen($raw) > 4000 || !preg_match('/^(\d{1,3},\d{1,3};?)+$/', $raw)) return null;
        $in = array_map(static fn($p) => array_map('intval', explode(',', $p)), explode(';', rtrim($raw, ';')));
        $way = end($in)[0] >= $in[0][0] ? 1 : -1; $out = [];
        foreach ($in as [$x, $y]) {
            if ($x > self::W || $y > self::H) return null;
            if (!$out || ($x - end($out)[0]) * $way > 0) $out[] = [$x, $y];
        }
        return abs(end($out)[0] - $out[0][0]) >= self::SHORT ? $out : null;
    }

    /** One cut along this line. Adds what came of it as 'news'. */
    public static function cut(array $l, array $path): array {
        $way = end($path)[0] > $path[0][0] ? 1 : -1; $worm = false; $snag = null; $in = [];
        $stop = end($path)[0]; $run = $best = $miss = 0; $k = 0;
        for ($x = $path[0][0]; ($stop - $x) * $way >= 0; $x += $way * self::BIN) {
            while ($k < count($path) - 2 && ($path[$k + 1][0] - $x) * $way < 0) $k++;
            [$ax, $ay] = $path[$k]; [$bx, $by] = $path[$k + 1];
            $y = $ay + ($by - $ay) * max(0, min(1, ($x - $ax) / ($bx - $ax)));
            foreach ($l['stones'] as $i => $s) if (hypot($s['x'] - $x, $s['y'] - $y) < $s['r']) { $snag = $s; unset($l['stones'][$i]); break 2; }
            if ($l['worm'] && hypot($l['worm'][0] - $x, $l['worm'][1] - $y) < 30) $worm = true;
            $off = abs($y - self::at($l['band'], $x));
            if ($off <= self::HALF) { $run += self::BIN + $miss; $miss = 0; }
            elseif ($run && !$miss) $miss = self::BIN;                    // one slip of the hand is forgiven
            else $run = $miss = 0;
            $best = max($best, $run); $in[] = $off <= self::HALF ? 1 : 0;
            if ($off <= self::HALF + self::NEAR) $l['seen'][(int)round($x / self::STEP)] = 1;
        }
        $l['stones'] = array_values($l['stones']);
        $n = $best >= self::NEED ? 1 : 0;
        if ($worm) $l['worm'] = null;
        $l['cuts']++; $l['got'] += $n;
        $clay = $in ? array_sum($in) / count($in) : 0;
        $l['news'] = ['n' => $n, 'worm' => $worm, 'snag' => $snag ? ['id' => $snag['id'], 'x' => $snag['x'], 'y' => $snag['y']] : null, 'in' => $in,
                      'why' => $n ? ($best >= 620 ? 'clean' : 'good') : ($snag ? 'snag' : (($clay > .55 ? 'broken' : ($clay > .15 ? 'crumbled' : 'earth'))))];
        // Deeper in, the band runs a little differently
        $d = self::curve(array_map(static fn() => random_int(-self::DRIFT, self::DRIFT), range(0, 4)));
        $l['band'] = array_map(static fn($y, $s) => max(95, min(405, $y + $s)), $l['band'], $d);
        foreach ($l['layers'] as &$line) $line = array_map(static fn($y, $s) => $y + $s, $line, $d);
        unset($line);
        return $l;
    }

    /** What the page may know. */
    public static function shown(array $l, bool $open): array {
        $clay = []; $on = false;
        foreach ($l['band'] as $i => $y) {
            if ($open && !$l['seen'][$i]) { $on = false; continue; }
            if (!$on) $clay[] = ['from' => $i, 'y' => []];
            $on = true; $clay[count($clay) - 1]['y'][] = $y;
        }
        return ['clay' => $clay, 'layers' => $l['layers'], 'stones' => $l['stones'], 'worm' => $l['worm'], 'cuts' => $l['cuts'], 'got' => $l['got']];
    }
}
