<?php
/**
 * LookAlike.php - the herb game: know the plant before you cut it.
 *
 * A cut sprig shows today's herb. The patch holds a few of the same, some that
 * look almost like it, and nettles. Three things can be seen from above: the edge
 * of a leaf (toothed or smooth), the stem (red or green) and how the leaves sit
 * (in pairs or staggered). The fourth, the underside (pale or green), shows only
 * when a leaf is turned over, and there are not enough turns for every plant.
 *
 * The page gets what can be seen. It never gets which ones are right ('kind') or
 * an underside nobody has turned ('under') while the round is open.
 */
class LookAlike
{
    const W = 700; const H = 500;
    const PLANTS = 10;
    const TURNS  = 5;
    const NETTLES = 2;
    const TRUE_ONES = [1, 2, 2, 3];      // how many of the real herb, one of these
    const TWINS  = 3;                  // look just like it until a leaf is turned
    const GAP    = 116;                // plants keep about this far apart
    const CORNER = [205, 330];         // the cut sprig lies left of and below this

    public static function start(array $kind): array {
        $herb = ['tooth' => random_int(0, 1), 'red' => random_int(0, 1), 'pairs' => random_int(0, 1), 'under' => random_int(0, 1)];
        $good = self::TRUE_ONES[array_rand(self::TRUE_ONES)];
        $list = array_fill(0, $good, ['kind' => 'herb'] + $herb);
        for ($i = 0; $i < self::TWINS; $i++) $list[] = ['kind' => 'twin', 'under' => 1 - $herb['under']] + $herb;
        for ($i = 0; $i < self::NETTLES; $i++) $list[] = ['kind' => 'nettle', 'tooth' => 2, 'red' => 0, 'pairs' => 1, 'under' => 0];
        // The rest differ in one thing that can be seen, sometimes two. Each thing gets its turn
        $ways = ['tooth', 'red', 'pairs']; shuffle($ways);
        for ($i = 0; count($list) < self::PLANTS; $i++) {
            $p = ['kind' => 'other', 'under' => random_int(0, 1)] + $herb;
            $p[$ways[$i % 3]] = 1 - $p[$ways[$i % 3]];
            if (random_int(1, 100) <= 25) { $w = $ways[($i + 1) % 3]; $p[$w] = 1 - $p[$w]; }
            $list[] = $p;
        }
        shuffle($list);
        $sprigs = [];
        foreach (self::scatter() as $i => [$x, $y]) $sprigs[] = ['id' => $i + 1, 'x' => $x, 'y' => $y, 'turn' => random_int(0, 359), 'look' => random_int(1, 9999), 'turned' => 0, 'cut' => 0] + $list[$i];
        return ['sprigs' => $sprigs, 'sample' => $herb, 'turns' => self::TURNS, 'got' => 0];
    }

    /** Places that are nobody's rows: random, but not on top of each other or the cut sprig. */
    private static function scatter(): array {
        for ($gap = self::GAP; ; $gap -= 3) for ($try = 0; $try < 12; $try++) {
            $at = [];
            for ($t = 0; $t < 260 && count($at) < self::PLANTS; $t++) {
                $x = random_int(70, self::W - 70); $y = random_int(66, self::H - 66);
                if ($x < self::CORNER[0] && $y > self::CORNER[1] - 50) continue;
                foreach ($at as [$a, $b]) if (hypot($a - $x, $b - $y) < $gap) continue 2;
                $at[] = [$x, $y];
            }
            if (count($at) === self::PLANTS) return $at;
        }
    }

    private static function find(array $l, int $id): ?int {
        foreach ($l['sprigs'] as $i => $s) if ($s['id'] === $id && !$s['cut']) return $i;
        return null;
    }

    /** A leaf turned over. Null if it can't be: no turns left, cut, or turned already. */
    public static function turn(array $l, int $id): ?array {
        $i = self::find($l, $id);
        if ($i === null || $l['turns'] < 1 || $l['sprigs'][$i]['turned']) return null;
        $l['turns']--; $l['sprigs'][$i]['turned'] = 1;
        $l['news'] = ['act' => 'turn', 'n' => 0, 'sprig' => $id, 'why' => $l['sprigs'][$i]['kind'] === 'nettle' ? 'hairs' : ($l['sprigs'][$i]['under'] ? 'pale' : 'green')];
        return $l;
    }

    /** One cut. Null if there is none by that number. */
    public static function snip(array $l, int $id): ?array {
        $i = self::find($l, $id);
        if ($i === null) return null;
        $k = $l['sprigs'][$i]['kind']; $n = $k === 'herb' ? 1 : 0;
        $l['sprigs'][$i]['cut'] = 1; $l['got'] += $n;
        $l['news'] = ['act' => 'snip', 'n' => $n, 'sprig' => $id, 'why' => $n ? 'herb' : ($k === 'nettle' ? 'nettle' : 'plain')];
        return $l;
    }

    /** Nothing of it left to find: no reason to make anyone cut at weeds. */
    public static function over(array $l): bool {
        foreach ($l['sprigs'] as $s) if ($s['kind'] === 'herb' && !$s['cut']) return false;
        return true;
    }

    /** What the page may know. Once the round is over it also shows which ones were right. */
    public static function shown(array $l, bool $open): array {
        $out = [];
        foreach ($l['sprigs'] as $s) {
            $p = array_intersect_key($s, array_flip(['id', 'x', 'y', 'turn', 'look', 'turned', 'cut', 'tooth', 'red', 'pairs']));
            if ($s['turned'] || $s['cut'] || !$open) $p['under'] = $s['under'];
            if ($s['cut'] || !$open) $p['right'] = $s['kind'] === 'herb' ? 1 : 0;
            $out[] = $p;
        }
        return ['sprigs' => $out, 'sample' => $l['sample'], 'turns' => $l['turns'], 'got' => $l['got'], 'all' => self::over($l) ? 1 : 0];
    }
}
