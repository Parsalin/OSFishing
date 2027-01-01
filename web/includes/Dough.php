<?php
/**
 * Dough.php - the bread game: one lump of dough, and a few moves to get it right.
 *
 * Every batch is different. It starts too wet or too dry (now and then just
 * right), its flour is more or less thirsty, and it wants more or less work.
 * A fold works it and shows how it feels; a pinch of flour or a splash of
 * water changes it, which only shows at the next fold. Rolling it into balls
 * ends the round whenever they like: the closer to right, the more good balls.
 * What a fold shows leans the right way and now and then is a step off.
 *
 * Sometimes berries or beeswax lie beside the bowl. Taking them costs TAKE
 * moves. The page never gets the batch itself, only what the last fold showed.
 */
class Dough
{
    const TAKE  = 2;        // moves it costs to pick up the find
    const MOST  = 3;        // balls in a round
    const SLIP  = 12;       // % chance that a sign is one step off
    const GOOD  = [[100, 75, 28], [100, 38, 0], [72, 0, 0], [38, 0, 0]];   // % chance of a 1st, 2nd, 3rd ball, by how far off it is

    public static function start(array $kind): array {
        $step = random_int(1, 2);
        $wet = random_int(1, 100) <= 12 ? 0 : $step * random_int(1, 2) * (random_int(0, 1) ? 1 : -1);
        $find = null; $roll = random_int(1, 100);
        foreach ($kind['finds'] as $part => $pct) { $roll -= $pct; if ($roll <= 0) { $find = ['part' => $part]; break; } }
        return ['wet' => $wet, 'step' => $step, 'need' => random_int(3, 5), 'folds' => 0, 'dough' => null, 'on' => '', 'find' => $find, 'got' => null];
    }

    /** What the page may know: the last fold's signs, and what was put on since. */
    public static function shown(array $l): array {
        $f = $l['find'];
        return ['dough' => $l['dough'], 'on' => $l['on'], 'folds' => $l['folds'], 'got' => $l['got'], 'find' => $f && empty($f['took']) ? $f['part'] : null];
    }

    /** One fold: works it, and shows how wet (-2 dry to 2 wet) and how smooth (0 shaggy to 3 right, 4 too tight) it seems. */
    public static function fold(array $l): array {
        $l['folds']++;
        $left = $l['need'] - $l['folds'];
        $l['dough'] = ['wet' => self::sign($l['wet'], -2, 2), 'smooth' => self::sign(3 - $left, 0, 4)];
        $l['on'] = '';
        return $l;
    }

    public static function add(array $l, bool $water): array {
        $l['wet'] += $water ? $l['step'] : -$l['step'];
        $l['on'] = $water ? 'water' : 'flour';
        return $l;
    }

    /** How many steps from right: in wetness, and in folds too few or too many. */
    public static function off(array $l): int {
        return abs($l['wet']) + abs($l['need'] - $l['folds']);
    }

    public static function balls(array $l): int {
        $n = 0;
        foreach (self::GOOD[self::off($l)] ?? [] as $pct) { if (random_int(1, 100) > $pct) break; $n++; }
        return $n;
    }

    /** What was the matter, said once it is over: the bigger of the two. */
    public static function why(array $l): string {
        $w = abs($l['wet']); $d = $l['need'] - $l['folds'];
        if (!$w && !$d) return 'right';
        if ($w >= abs($d)) return $l['wet'] > 0 ? 'wet' : 'dry';
        return $d > 0 ? 'early' : 'tough';
    }

    private static function sign(int $true, int $min, int $max): int {
        $v = max($min, min($max, $true));
        if (random_int(1, 100) <= self::SLIP) $v += random_int(0, 1) ? 1 : -1;
        return max($min, min($max, $v));
    }
}
