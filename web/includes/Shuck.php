<?php
/**
 * Shuck.php - the corn game: six ears in their husks, and a few pulls to spend.
 *
 * Each pull takes one strip of husk off and shows a third of the cob. An ear
 * with all three off gives its kernels: a full one a handful or two, a patchy
 * one now and then, a dud nothing. How plump it is and how dark its silk is
 * lean the right way, and so does each strip, but none of them promises.
 * Sometimes berries or beeswax lie under an ear; they show once that ear has
 * been picked up and pulled at, and picking them up costs TAKE pulls.
 *
 * No clock and nothing to aim at: a round is which strips came off, in what
 * order. The page gets what shows on the outside and the strips already off.
 */
class Shuck
{
    const EARS   = 6;
    const STRIPS = 3;
    const TAKE   = 2;       // pulls it costs to pick up what lies under an ear
    const MOST   = 3;       // handfuls in a round

    /** By what is inside (0 dud, 1 patchy, 2 full): chances in % of how it looks outside, and under a strip, as 0, 1, 2. */
    const OUTSIDE = [[45, 37, 18], [30, 40, 30], [18, 37, 45]];
    const UNDER   = [[76, 20, 4], [25, 50, 25], [4, 16, 80]];
    const ONE     = [0, 45, 100];   // % chance of a handful
    const TWO     = [0, 0, 35];     // and of a second one

    public static function start(array $kind): array {
        $in = [2, 1, 1, 0, 0, self::roll([20, 35, 45])];
        shuffle($in);
        $ears = [];
        foreach ($in as $i => $what) {
            $under = [];
            for ($k = 0; $k < self::STRIPS; $k++) $under[] = self::roll(self::UNDER[$what]);
            $ears[] = ['in' => $what, 'fat' => self::roll(self::OUTSIDE[$what]), 'silk' => self::roll(self::OUTSIDE[$what]),
                       'under' => $under, 'off' => [], 'n' => null];
        }
        $find = null; $roll = random_int(1, 100);
        foreach ($kind['finds'] as $part => $pct) { $roll -= $pct; if ($roll <= 0) { $find = ['part' => $part, 'ear' => random_int(0, self::EARS - 1)]; break; } }
        return ['ears' => $ears, 'find' => $find, 'last' => -1, 'got' => 0];
    }

    /** What the page may know. Everything under the husks only once the round is over. */
    public static function shown(array $l, bool $open): array {
        $ears = [];
        foreach ($l['ears'] as $e) {
            $off = [];
            foreach ($e['under'] as $k => $v) $off[] = !$open || in_array($k, $e['off'], true) ? $v : null;
            $ears[] = ['fat' => $e['fat'], 'silk' => $e['silk'], 'off' => $off, 'mine' => count($e['off']), 'n' => $e['n']];
        }
        $f = $l['find'];
        return ['ears' => $ears, 'last' => $l['last'], 'got' => $l['got'],
                'find' => $f && empty($f['took']) && self::seen($l) ? $f : null];
    }

    /** Has the ear it lies under been picked up? */
    public static function seen(array $l): bool {
        return $l['find'] && count($l['ears'][$l['find']['ear']]['off']) > 0;
    }

    public static function canPull(array $l, int $ear, int $strip): bool {
        return isset($l['ears'][$ear]) && $strip >= 0 && $strip < self::STRIPS && !in_array($strip, $l['ears'][$ear]['off'], true);
    }

    /** Handfuls in an ear that is open now. */
    public static function kernels(array $l, int $ear): int {
        $in = $l['ears'][$ear]['in'];
        if (random_int(1, 100) > self::ONE[$in]) return 0;
        return min(self::MOST - $l['got'], random_int(1, 100) <= self::TWO[$in] ? 2 : 1);
    }

    /** Nothing left that so few pulls could do. Goes only by what the page knows. */
    public static function over(array $l, int $pulls): bool {
        if ($pulls < 1 || $l['got'] >= self::MOST) return true;
        if ($pulls >= self::TAKE && $l['find'] && empty($l['find']['took']) && self::seen($l)) return false;
        foreach ($l['ears'] as $e) { $left = self::STRIPS - count($e['off']); if ($left > 0 && $left <= $pulls) return false; }
        return true;
    }

    private static function roll(array $pct): int {
        $r = random_int(1, 100);
        foreach ($pct as $i => $p) { $r -= $p; if ($r <= 0) return $i; }
        return count($pct) - 1;
    }
}
