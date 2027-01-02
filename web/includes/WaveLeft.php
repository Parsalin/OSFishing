<?php
/**
 * WaveLeft.php - the beach game: what a wave left in the sand.
 *
 * Shells, broken shells and stones lie just under the wet sand. A wave runs out
 * and parts around some of them: those leave a V behind. Brushing the sand away
 * there uncovers an edge. Whole shells mostly have an even edge and full ridges,
 * broken ones a jagged edge or ridges that stop short, stones are mostly smooth.
 * It only leans. Three may be lifted. Another wave shows other trails, and
 * smooths over everything that was uncovered.
 *
 * The page never gets what something is ('is') before it is lifted, what its edge
 * looks like ('jag', 'ridge') before it is brushed free, or that something lies
 * where no trail shows.
 */
class WaveLeft
{
    const W = 700; const H = 500;
    const BURIED = 12;
    const WHOLE  = 3;
    const BROKEN = 5;              // the rest are stones
    const TRAILS = 5;              // how many of them each wave shows
    const WAVES  = 2;              // after the first one

    /** What its edge looks like, by what it is: chances of jag 0 (even) to 4, and of ridge 0 (smooth) to 3 (full). */
    const LOOKS = [
        'whole'  => [[50, 34, 13, 3, 0],  [1, 8, 31, 60]],
        'broken' => [[4, 12, 28, 32, 24], [14, 36, 34, 16]],
        'stone'  => [[46, 34, 16, 4, 0],  [60, 30, 10, 0]],
    ];
    const TRAIL = ['whole' => [42, 100], 'broken' => [28, 96], 'stone' => [8, 74]];     // how wide the V is

    public static function start(array $kind): array {
        $is = array_merge(array_fill(0, self::WHOLE, 'whole'), array_fill(0, self::BROKEN, 'broken'), array_fill(0, self::BURIED - self::BROKEN - self::WHOLE, 'stone'));
        shuffle($is);
        $out = [];
        foreach (self::scatter() as $i => [$x, $y]) {
            [$jag, $ridge] = self::LOOKS[$is[$i]];
            $out[] = ['id' => $i + 1, 'x' => $x, 'y' => $y, 'is' => $is[$i], 'size' => random_int(...self::TRAIL[$is[$i]]), 'jag' => self::pick($jag), 'ridge' => self::pick($ridge),
                      'look' => random_int(1, 9999), 'trail' => 0, 'bare' => 0, 'up' => 0];
        }
        return self::wash(['beach' => $out, 'waves' => self::WAVES, 'got' => 0]);
    }

    /** A wave: everything uncovered is smooth again, and some of what is left shows a trail. */
    private static function wash(array $l): array {
        $left = [];
        foreach ($l['beach'] as $i => $b) { $l['beach'][$i]['trail'] = $l['beach'][$i]['bare'] = 0; if (!$b['up']) $left[] = $i; }
        shuffle($left);
        foreach (array_slice($left, 0, self::TRAILS) as $i) $l['beach'][$i]['trail'] = 1;
        return $l;
    }

    private static function pick(array $chances): int {
        $roll = random_int(1, array_sum($chances));
        foreach ($chances as $i => $c) if (($roll -= $c) <= 0) return $i;
        return 0;
    }

    /** Nobody's rows: anywhere in the sand, apart from each other. */
    private static function scatter(): array {
        for ($gap = 112; ; $gap -= 3) for ($try = 0; $try < 12; $try++) {
            $at = [];
            for ($t = 0; $t < 250 && count($at) < self::BURIED; $t++) {
                $x = random_int(60, self::W - 60); $y = random_int(135, 440);
                foreach ($at as [$a, $b]) if (hypot($a - $x, $b - $y) < $gap) continue 2;
                $at[] = [$x, $y];
            }
            if (count($at) === self::BURIED) return $at;
        }
    }

    /** Another wave. Null when there are no more. */
    public static function wave(array $l): ?array {
        if ($l['waves'] < 1) return null;
        $l['waves']--;
        return self::wash($l);
    }

    /** The sand brushed away where a trail is. Null if there is none. */
    public static function brush(array $l, int $id): ?array {
        foreach ($l['beach'] as $i => $b) if ($b['id'] === $id && $b['trail'] && !$b['up']) { $l['beach'][$i]['bare'] = 1; return $l; }
        return null;
    }

    /** One taken out of the sand. It must be uncovered first. */
    public static function lift(array $l, int $id): ?array {
        foreach ($l['beach'] as $i => $b) {
            if ($b['id'] !== $id || !$b['bare'] || $b['up']) continue;
            $l['beach'][$i]['up'] = 1;
            $l['got'] += $n = $b['is'] === 'whole' ? 1 : 0;
            $l['news'] = ['n' => $n, 'id' => $id, 'why' => $b['is']];
            return $l;
        }
        return null;
    }

    /** What the page may know. Once the round is over it also shows the whole ones that were left. */
    public static function shown(array $l, bool $open): array {
        $out = [];
        foreach ($l['beach'] as $b) {
            $left = !$open && $b['is'] === 'whole' && !$b['up'];
            if (!$b['trail'] && !$left) continue;
            $p = ['id' => $b['id'], 'x' => $b['x'], 'y' => $b['y'], 'size' => $b['size'], 'look' => $b['look'], 'bare' => $b['bare'], 'up' => $b['up']];
            if ($b['bare']) $p += ['jag' => $b['jag'], 'ridge' => $b['ridge']];
            if ($b['up'] || $left) $p['is'] = $b['is'];
            $out[] = $p;
        }
        return ['beach' => $out, 'waves' => $l['waves'], 'got' => $l['got']];
    }
}
