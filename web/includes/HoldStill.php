<?php
/**
 * HoldStill.php - the leech game: a bare foot in the bog, and keeping it still.
 *
 * Shadows drift about in the dark water. Each moment the foot stays still they
 * come one step nearer, though some turn away. One that gets there settles on
 * the foot and begins to swell; when it has had enough it lets go and is gone.
 * Moving the foot frightens the shadows off, not the ones that have settled.
 * Lifting it out is free, ends the round, and keeps what is on it right then.
 *
 * So: is the next shadow worth waiting for, or is the first one nearly full?
 * The page sees the shadows and how fat they are. It never gets how long one
 * will stay, which shadow will turn away, or what lies under the mud.
 */
class HoldStill
{
    const MOST  = 3;              // on one foot
    const FAR   = 3;              // steps away when a shadow shows up
    const COMES = [34, 46, 58];   // % chance each moment that another shows up: some days are slower
    const TURNS = 14;             // % chance each moment that a shadow turns away
    const STAYS = [3, 6];         // moments before one has had enough

    public static function start(array $kind): array {
        $find = null; $roll = random_int(1, 100);
        foreach ($kind['finds'] as $part => $pct) { $roll -= $pct; if ($roll <= 0) { $find = ['part' => $part, 'at' => random_int(2, 6)]; break; } }
        return ['shadows' => [self::shadow(1, random_int(2, self::FAR))], 'next' => 2, 'on' => [], 'comes' => self::COMES[random_int(0, 2)],
                'past' => 0, 'peak' => 0, 'stirs' => 0, 'find' => $find, 'got' => null];
    }

    private static function shadow(int $id, int $far): array { return ['id' => $id, 'far' => $far, 'side' => random_int(0, 359)]; }

    /** 0 thin, 1 plump, 2 fat: fat ones let go soon, and nobody can say just when. */
    private static function size(array $one): int {
        $left = $one['stay'] - $one['age'];
        return $left <= 1 ? 2 : ($one['age'] >= 2 ? 1 : 0);
    }

    /** What the page may know. */
    public static function shown(array $l): array {
        return ['shadows' => array_map(static fn($s) => ['id' => $s['id'], 'far' => $s['far'], 'side' => $s['side']], $l['shadows']),
                'on' => array_map(static fn($o) => ['id' => $o['id'], 'size' => self::size($o)], $l['on']),
                'moments' => $l['past'], 'lump' => !empty($l['find']['felt']),
                'got' => $l['got'], 'find' => $l['got'] !== null && !empty($l['find']['felt']) ? $l['find']['part'] : null];
    }

    /** One moment goes by. $stirred: the foot moved since the last one. Adds what happened as 'news'. */
    public static function still(array $l, bool $stirred): array {
        $l['past']++;
        $news = ['settled' => 0, 'left' => 0, 'fled' => 0, 'lump' => false];
        $gone = static function (array $one) use (&$news): bool { $news['left']++; return false; };
        foreach ($l['on'] as &$o) $o['age']++;
        unset($o);
        $l['on'] = array_values(array_filter($l['on'], static fn($o) => $o['age'] < $o['stay'] || $gone($o)));
        if ($stirred) {
            $l['stirs']++;
            foreach ($l['shadows'] as &$s) $s['far'] += 2;
            unset($s);
            $near = count($l['shadows']);
            $l['shadows'] = array_values(array_filter($l['shadows'], static fn($s) => $s['far'] <= self::FAR));
            $news['fled'] = $near - count($l['shadows']);
        } else {
            $stay = [];
            foreach ($l['shadows'] as $s) {
                if (random_int(1, 100) <= self::TURNS) { $news['fled']++; continue; }
                if (--$s['far'] > 0) { $stay[] = $s; continue; }
                if (count($l['on']) >= self::MOST) { $news['fled']++; continue; }
                $l['on'][] = ['id' => $s['id'], 'age' => 0, 'stay' => random_int(...self::STAYS)];
                $news['settled']++;
            }
            $l['shadows'] = $stay;
        }
        if (count($l['shadows']) < 3 && random_int(1, 100) <= $l['comes']) $l['shadows'][] = self::shadow($l['next']++, self::FAR);
        if ($l['find'] && empty($l['find']['felt']) && $l['past'] >= $l['find']['at']) { $l['find']['felt'] = 1; $news['lump'] = true; }
        $l['peak'] = max($l['peak'], count($l['on']));
        $l['news'] = $news;
        return $l;
    }

    /** Said once the foot is out. */
    public static function why(array $l): string {
        $n = count($l['on']);
        if ($n >= 2) return 'well';
        if ($l['peak'] > $n) return 'late';
        if ($l['stirs'] > 1) return 'fidget';
        return $n || $l['past'] < 6 ? 'early' : 'quiet';
    }
}
