<?php
/**
 * SmokeHive.php - the beeswax game: bees herded off the comb with a little smoke.
 *
 * A piece of comb hangs in the hive. Pale new wax grows along its edge, and clumps
 * of bees sit on it. A puff of smoke sends the bees near it away from where it was
 * blown; after everything that happens they drift back towards their honey. Wax
 * with no bees on it snaps off clean. Wax with bees on it means a sting, and that
 * try is gone. Smoke makes them cross: when they have had enough the round is over.
 *
 * Everything on the comb is seen. The page never gets how much these bees will
 * stand ('limit'), only how they sound, nor where they will go next.
 */
class SmokeHive
{
    const W = 700; const H = 500;
    const CX = 350; const CY = 235; const RX = 250; const RY = 165;      // the comb; the page draws it from these too
    const PIECES = 6;
    const CLUMPS = 7;
    const ON     = 66;             // bees this near to the middle of a piece are on it
    const REACH  = 150;            // how far a puff is felt
    const PUSH   = 135;            // how far it sends bees it was blown right beside
    const DRIFT  = 26;             // the way back towards honey, each time something happens
    const ROOM   = 54;             // clumps keep this far apart
    const LIMIT  = [5, 8];         // how cross they can get before it is over
    const PUFF = 2; const FACE = 2; const SNAP = 1; const STING = 3;     // what makes them cross; FACE: blown right at them
    const FACE_R = 30;

    public static function start(array $kind): array {
        // Along the edge, leaving the top, where the comb hangs from
        $pieces = []; $a0 = -48; $step = 276 / (self::PIECES - 1);
        for ($i = 0; $i < self::PIECES; $i++) {
            $a = deg2rad($a0 + $i * $step + random_int(-9, 9)); $r = random_int(97, 106) / 100;
            $pieces[] = ['id' => $i + 1, 'x' => (int)round(self::CX + self::RX * $r * cos($a)), 'y' => (int)round(self::CY + self::RY * $r * sin($a)), 'gone' => 0];
        }
        // Honey behind the wax, all but one piece; and bees on their honey
        $order = range(0, self::PIECES - 1); shuffle($order); $odd = array_pop($order); $honey = []; $bees = [];
        foreach ($order as $i) {
            $p = $pieces[$i]; $in = random_int(86, 93) / 100;
            $at = static fn(float $k) => [(int)round(self::CX + ($p['x'] - self::CX) * $k), (int)round(self::CY + ($p['y'] - self::CY) * $k)];
            [$x, $y] = $at($in); [$hx, $hy] = $at(.60);             // they sit between the honey and the wax they are building
            $honey[] = ['x' => $x, 'y' => $y, 'at' => [$hx, $hy, random_int(32, 42)]];
        }
        for ($i = 0; $i < self::CLUMPS; $i++) {
            $at = $i < count($honey) ? $honey[$i] : ($i === count($honey) && random_int(1, 100) <= 75 ? $pieces[$odd] : $honey[array_rand($honey)]);
            $bees[] = ['id' => $i + 1, 'x' => $at['x'] + random_int(-20, 20), 'y' => $at['y'] + random_int(-20, 20)];
        }
        sort($honey);
        return ['hive' => 1, 'pieces' => $pieces, 'honey' => $honey, 'bees' => self::settle($bees), 'cross' => 0, 'limit' => random_int(...self::LIMIT), 'got' => 0, 'puffs' => 0];
    }

    /** Nobody leaves the comb, and nobody sits on top of the others. */
    private static function settle(array $bees): array {
        for ($t = 0; $t < 6; $t++) {
            foreach ($bees as $i => &$b) foreach ($bees as $j => $o) {
                if ($i === $j) continue;
                $dx = $b['x'] - $o['x']; $dy = $b['y'] - $o['y']; $d = hypot($dx, $dy);
                if ($d >= self::ROOM) continue;
                if ($d < 1) { $dx = 1; $dy = 0; $d = 1; }
                $b['x'] += $dx / $d * (self::ROOM - $d) / 2; $b['y'] += $dy / $d * (self::ROOM - $d) / 2;
            }
            unset($b);
            foreach ($bees as &$b) {
                $q = hypot(($b['x'] - self::CX) / self::RX, ($b['y'] - self::CY) / self::RY);
                if ($q > 1) { $b['x'] = self::CX + ($b['x'] - self::CX) / $q; $b['y'] = self::CY + ($b['y'] - self::CY) / $q; }
            }
            unset($b);
        }
        foreach ($bees as &$b) { $b['x'] = (int)round($b['x']); $b['y'] = (int)round($b['y']); }
        unset($b);
        return $bees;
    }

    /** A little nearer to the honey they are closest to, each in its own way. */
    private static function drift(array $l): array {
        foreach ($l['bees'] as &$b) {
            $to = null; $near = 1e9;
            foreach ($l['honey'] as $h) { $d = hypot($h['x'] - $b['x'], $h['y'] - $b['y']); if ($d < $near) { $near = $d; $to = $h; } }
            $go = min(self::DRIFT, max(0, $near - 20));
            $b['x'] += ($to['x'] - $b['x']) / max(1, $near) * $go + random_int(-9, 9);
            $b['y'] += ($to['y'] - $b['y']) / max(1, $near) * $go + random_int(-9, 9);
        }
        unset($b);
        $l['bees'] = self::settle($l['bees']);
        return $l;
    }

    private static function push(array $l, float $x, float $y, float $reach, float $push): array {
        foreach ($l['bees'] as &$b) {
            $dx = $b['x'] - $x; $dy = $b['y'] - $y; $d = hypot($dx, $dy);
            if ($d >= $reach) continue;
            if ($d < 1) { $a = random_int(0, 628) / 100; $dx = cos($a); $dy = sin($a); $d = 1; }
            $a = atan2($dy, $dx) + random_int(-22, 22) / 100; $go = $push * (1 - .55 * $d / $reach);
            $b['x'] += cos($a) * $go; $b['y'] += sin($a) * $go;
        }
        unset($b);
        return $l;
    }

    /** Smoke blown here. */
    public static function puff(array $l, int $x, int $y): array {
        $near = 1e9;
        foreach ($l['bees'] as $b) $near = min($near, hypot($b['x'] - $x, $b['y'] - $y));
        $l['cross'] += self::PUFF + ($near < self::FACE_R ? self::FACE : 0); $l['puffs']++;
        $l = self::drift(self::push($l, $x, $y, self::REACH, self::PUSH));
        $l['news'] = ['act' => 'puff', 'n' => 0, 'why' => $near < self::FACE_R ? 'face' : ($near > self::REACH ? 'far' : 'puff')];
        return $l;
    }

    /** A piece of wax pulled. Null if there is none by that number. */
    public static function pull(array $l, int $id): ?array {
        $k = null;
        foreach ($l['pieces'] as $i => $p) if ($p['id'] === $id && !$p['gone']) $k = $i;
        if ($k === null) return null;
        $p = $l['pieces'][$k]; $on = false;
        foreach ($l['bees'] as $b) if (hypot($b['x'] - $p['x'], $b['y'] - $p['y']) < self::ON) $on = true;
        if ($on) $l['cross'] += self::STING;
        else { $l['pieces'][$k]['gone'] = 1; $l['got']++; $l['cross'] += self::SNAP; }
        $l = self::drift($l);
        $l['news'] = ['act' => 'pull', 'n' => $on ? 0 : 1, 'piece' => $id, 'why' => $on ? 'sting' : 'snap'];
        return $l;
    }

    public static function over(array $l): bool { return $l['cross'] >= $l['limit']; }

    /** What the page may know. 'hum': 0 sleepy, 1 stirring, 2 cross (one more puff is too much), 3 had enough. */
    public static function shown(array $l): array {
        $left = $l['limit'] - $l['cross'];
        return ['pieces' => $l['pieces'], 'honey' => array_column($l['honey'], 'at'), 'bees' => $l['bees'], 'got' => $l['got'], 'puffs' => $l['puffs'],
                'hum' => $left <= 0 ? 3 : ($left <= self::PUFF ? 2 : ($l['cross'] ? 1 : 0))];
    }
}
