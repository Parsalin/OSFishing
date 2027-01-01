<?php
/**
 * RopeTrap.php - the shrimp game: a trap out in murky water, and only its rope to go by.
 *
 * Every time they let it sit, one thing happens down there and the rope shows
 * it: a shrimp swims in (a twitch), one finds its way out (slack), something
 * heavy gets in, or nothing. What the rope shows is now and then missed or
 * only a brush against the wire. The rope also trembles while they nibble at
 * the bait, and that fades as it is eaten, sooner on some days than on others.
 * When it is gone hardly any come, and the ones inside leave. Hauling it in is
 * free, ends the round, and brings up what is in it at that moment.
 *
 * The page never gets how many are in there, or how much bait is left: only
 * what the rope did, until the trap is up.
 */
class RopeTrap
{
    const MOST = 3;                       // shrimp in a trap
    const SLIP = 8;                       // % chance that the rope tells it wrong
    const BUSY = [45, 62, 80];            // % chance that one swims in while there is bait: some days are slower
    const BARE = 5;                       // and when it is all eaten
    const OUT  = ['fed' => 3, 'bare' => 60];    // % chance, for each one inside, that it swims out

    public static function start(array $kind): array {
        $find = null; $roll = random_int(1, 100);
        foreach ($kind['finds'] as $part => $pct) { $roll -= $pct; if ($roll <= 0) { $find = ['part' => $part, 'at' => random_int(2, 6)]; break; } }
        return ['food' => random_int(1, 8), 'busy' => self::BUSY[random_int(0, 2)], 'in' => 0, 'peak' => 0, 'feels' => [], 'find' => $find, 'got' => null];
    }

    /** What the page may know: what the rope did, and what came up once it is up. */
    public static function shown(array $l): array {
        $up = $l['got'] !== null;
        return ['rope' => $l['feels'], 'got' => $l['got'], 'find' => $up && !empty($l['find']['in']) ? $l['find']['part'] : null];
    }

    /** Let it sit: one thing happens, and the rope shows it: in, out, heavy or still, and how much they nibble (2 a lot to 0 not). */
    public static function sit(array $l): array {
        $bait = $l['food'] > 0 ? 'fed' : 'bare';
        $l['food']--;
        $what = 'still';
        if ($l['find'] && $l['find']['at'] === count($l['feels']) + 1) { $what = 'heavy'; $l['find']['in'] = 1; }
        elseif (random_int(1, 100) <= self::OUT[$bait] * $l['in']) { $what = 'out'; $l['in']--; }
        elseif ($l['in'] < self::MOST && random_int(1, 100) <= ($bait === 'fed' ? $l['busy'] : self::BARE)) { $what = 'in'; $l['in']++; $l['peak'] = max($l['peak'], $l['in']); }
        if ($what !== 'heavy' && random_int(1, 100) <= self::SLIP) $what = $what === 'still' ? 'in' : 'still';
        $hum = $l['food'] > 2 ? 2 : ($l['food'] > 0 ? 1 : 0);
        if (random_int(1, 100) <= self::SLIP) $hum = $hum === 1 ? 2 * random_int(0, 1) : 1;
        $l['feels'][] = [$what, $hum];
        return $l;
    }

    /** Said once it is up. */
    public static function why(array $l): string {
        if ($l['in'] >= 2) return 'well';
        if ($l['peak'] > $l['in']) return 'late';
        return $l['food'] > 0 ? 'early' : 'quiet';
    }
}
