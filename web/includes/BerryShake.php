<?php
/**
 * BerryShake.php - the berry game: a basket put where the berries will land.
 *
 * Clusters hang in a bush. Ripe ones are redder and swing more when the branch is
 * stirred. Both only lean: a pale one can be ripe. A shake brings a ripe cluster
 * down. On its way it slides off the leaf below it, the way that leaf tips, and a
 * leaning branch throws it a little the same way it leans. The basket catches what
 * lands in it.
 *
 * The page gets what can be seen: colour, swing, leaf and lean. It never gets
 * which clusters are ripe ('ripe') or where they will land ('land') before they
 * are shaken.
 */
class BerryShake
{
    const W = 700; const H = 500;
    const GROUND = 448;            // where things land
    const CLUSTERS = 7;
    const RIPE   = [2, 3];
    const BASKET = 40;             // half its width: berries landing this near are caught
    const LEAF   = [44, 78];       // how far a tipping leaf sends them
    const LEAN   = 26;             // and a leaning branch
    const STRAY  = 42;             // and luck, either way
    const LEFT = 50; const RIGHT = 650;     // as far as the basket goes

    public static function start(array $kind): array {
        $ripe = array_merge(array_fill(0, $r = random_int(...self::RIPE), 1), array_fill(0, self::CLUSTERS - $r, 0)); shuffle($ripe);
        $out = [];
        foreach (self::scatter() as $i => [$x, $y]) {
            $lean = random_int(-1, 1);
            $tip = random_int(1, 100) <= 78 ? (random_int(0, 1) ? 1 : -1) * random_int(...self::LEAF) : 0;     // 0: no leaf in the way
            $land = max(self::LEFT - 10, min(self::RIGHT + 10, $x + $lean * self::LEAN + $tip + random_int(-self::STRAY, self::STRAY)));
            $out[] = ['id' => $i + 1, 'x' => $x, 'y' => $y, 'lean' => $lean, 'tip' => $tip, 'leaf' => $tip ? random_int(70, 104) : 0, 'look' => random_int(1, 9999), 'ripe' => $ripe[$i], 'land' => $land, 'shaken' => 0,
                      'red' => $ripe[$i] ? random_int(38, 100) : random_int(5, 76), 'swing' => $ripe[$i] ? random_int(42, 100) : random_int(8, 76)];
        }
        return ['bush' => $out, 'got' => 0, 'basket' => (int)(self::W / 2)];
    }

    /** Nobody's rows: random places in the bush, apart from each other. */
    private static function scatter(): array {
        for ($gap = 118; ; $gap -= 3) for ($try = 0; $try < 12; $try++) {
            $at = [];
            for ($t = 0; $t < 200 && count($at) < self::CLUSTERS; $t++) {
                $x = random_int(105, self::W - 105); $y = random_int(78, 262);
                if (abs($x - 350) > 300 - max(0, 130 - $y) * 1.3) continue;       // the bush is round at the top
                foreach ($at as [$a, $b]) if (hypot($a - $x, ($b - $y) * 1.1) < $gap || abs($a - $x) < 30) continue 2;
                $at[] = [$x, $y];
            }
            if (count($at) === self::CLUSTERS) return $at;
        }
    }

    /** A branch shaken, with the basket standing at $x. Null if there is no such cluster left. */
    public static function shake(array $l, int $id, int $x): ?array {
        $x = max(self::LEFT, min(self::RIGHT, $x));
        foreach ($l['bush'] as $i => $c) {
            if ($c['id'] !== $id || $c['shaken']) continue;
            $n = $c['ripe'] && abs($c['land'] - $x) <= self::BASKET ? 1 : 0;
            $l['bush'][$i]['shaken'] = 1; $l['basket'] = $x; $l['got'] += $n;
            $l['news'] = ['act' => 'shake', 'n' => $n, 'id' => $id, 'why' => $n ? 'catch' : ($c['ripe'] ? 'miss' : 'green'), 'land' => $c['ripe'] ? $c['land'] : null];
            return $l;
        }
        return null;
    }

    /** What the page may know. Once the round is over it also shows which ones were ripe. */
    public static function shown(array $l, bool $open): array {
        $out = [];
        foreach ($l['bush'] as $c) {
            $p = array_diff_key($c, ['ripe' => 1, 'land' => 1]);
            if ($c['shaken'] || !$open) $p['ripe'] = $c['ripe'];
            $out[] = $p;
        }
        return ['bush' => $out, 'got' => $l['got'], 'basket' => $l['basket']];
    }
}
