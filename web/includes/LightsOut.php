<?php
/**
 * LightsOut.php - the glow grub game: cover the lantern, see what glows, and
 * remember where it was.
 *
 * Grubs only glow in the dark, and hands can only reach in the light. A while
 * after the lantern is covered each grub starts to glow, creeps along, and goes
 * out again. Those glowing when the light comes back stay where they were, for
 * three reaches. Moss glows too, but it doesn't breathe. Clay only shows in the
 * light. Rare bait: when there are MOST in the jar the others have hidden.
 *
 * Nothing here happens while the light is on, so a round is fully told by how
 * long each darkness was. The page shows it all, so it is sent all of it; what
 * a reach finds is decided here.
 *
 * out() and place() are also in web/public/hud/grub.js. Change both.
 */
class LightsOut
{
    const TICK  = 0.05;
    const FLAT  = 0.743;    // the picture looks down at a slant: this much less high than wide
    const MOST  = 2;        // grubs in a round
    const SURE  = 20;       // a hand this close has it, nearly always (SURE_PCT) ...
    const R     = 58;       // ... and out here now and then (EDGE_PCT)
    const SURE_PCT = 60;
    const EDGE_PCT = 20;
    const NEAR  = 125;      // missed, but worth a word
    const CLAY  = 46;
    const LONGEST = 72000;  // an hour of darkness

    /** Each grub: ticks of darkness before it glows, and how long it does. */
    const GRUBS = [[[14, 34], [70, 100]], [[40, 70], [80, 120]], [[80, 120], [100, 150]], [[130, 180], [120, 170]]];

    public static function start(array $kind): array {
        $taken = [];
        $free = static function (int $gap) use (&$taken): array {
            for ($try = 0; $try < 300; $try++) {
                $x = random_int(70, 630); $y = random_int(105, 425);
                if ($x > 470 && $y > 215) continue;                                // the lantern stands there
                foreach ($taken as $q) if (self::far($x, $y, $q[0], $q[1]) < $gap - $try / 6) continue 2;
                break;
            }
            return $taken[] = [$x, $y];
        };
        $grubs = [];
        foreach (self::GRUBS as [$wake, $stay]) {
            $a = $free(115); $turn = deg2rad(random_int(0, 359)); $len = random_int(26, 48);
            $b = [max(60, min(640, (int)round($a[0] + $len * cos($turn)))), max(95, min(435, (int)round($a[1] + $len * sin($turn) * self::FLAT)))];
            $grubs[] = ['a' => $a, 'b' => $b, 'trip' => $len * 5, 'wake' => random_int(...$wake), 'stay' => random_int(...$stay)];
        }
        shuffle($grubs);
        $moss = [];
        for ($i = 0; $i < 3; $i++) $moss[] = $free(95);
        $clay = null; $roll = random_int(1, 100);
        foreach ($kind['finds'] as $part => $pct) { $roll -= $pct; if ($roll <= 0) { $clay = ['part' => $part, 'at' => $free(95)]; break; } }
        return ['grubs' => $grubs, 'moss' => $moss, 'clay' => $clay, 'darks' => [], 'gone' => [], 'got' => 0, 'end' => 0];
    }

    public static function shown(array $l): array {
        return ['grubs' => $l['grubs'], 'moss' => $l['moss'], 'clay' => $l['clay'], 'darks' => $l['darks'], 'gone' => $l['gone'],
                'took' => !empty($l['took']), 'end' => $l['end']];
    }

    /** "38,120": how many ticks each darkness since the last reach lasted. null = can't be. */
    public static function readDarks(string $s): ?array {
        if ($s === '') return [];
        if (!preg_match('/^\d{1,5}(,\d{1,5}){0,199}$/', $s)) return null;
        $d = array_map('intval', explode(',', $s));
        return min($d) < 1 || array_sum($d) > self::LONGEST ? null : $d;
    }

    /** Is grub $i glowing, $n ticks into darkness number $j (from 0)? */
    public static function out(array $g, int $i, int $j, int $n): bool {
        $wake = $g['wake'] + ($j * 7 + $i * 3) % 5 * 6;
        return $n >= $wake && $n < $wake + $g['stay'];
    }

    /** Where it is after $t ticks of darkness in all: to and fro between its two ends. */
    public static function place(array $g, int $t): array {
        $u = $t % (2 * $g['trip']) / $g['trip'];
        if ($u > 1) $u = 2 - $u;
        return [$g['a'][0] + ($g['b'][0] - $g['a'][0]) * $u, $g['a'][1] + ($g['b'][1] - $g['a'][1]) * $u];
    }

    /** What a hand finds: ['grub' => n or -1, 'off' => how far from it, 'clay' => bool, 'moss' => bool, 'near' => bool]. */
    public static function reach(array $l, int $x, int $y): array {
        $r = ['grub' => -1, 'off' => 9999.0, 'clay' => false, 'moss' => false, 'near' => false];
        $j = count($l['darks']) - 1; $t = array_sum($l['darks']);
        foreach ($l['grubs'] as $i => $g) {
            if ($j < 0 || in_array($i, $l['gone'], true) || !self::out($g, $i, $j, $l['darks'][$j])) continue;
            [$gx, $gy] = self::place($g, $t); $d = self::far($gx, $gy, $x, $y);
            if ($d < $r['off']) { $r['off'] = $d; $r['grub'] = $i; }
        }
        if ($r['off'] >= self::R) { $r['near'] = $r['off'] < self::NEAR; $r['grub'] = -1; }
        if ($r['grub'] < 0 && $l['clay'] && empty($l['took'])) $r['clay'] = self::far($l['clay']['at'][0], $l['clay']['at'][1], $x, $y) < self::CLAY;
        if ($r['grub'] < 0) foreach ($l['moss'] as $m) if (self::far($m[0], $m[1], $x, $y) < 48) $r['moss'] = true;
        return $r;
    }

    /** The better the aim, the surer the grip. */
    public static function holds(float $off): bool {
        $u = max(0, ($off - self::SURE) / (self::R - self::SURE));
        return random_int(1, 1000) <= 10 * (self::SURE_PCT - (self::SURE_PCT - self::EDGE_PCT) * $u);
    }

    private static function far(float $x, float $y, float $x2, float $y2): float {
        return sqrt(($x - $x2) ** 2 + (($y - $y2) / self::FLAT) ** 2);
    }
}
