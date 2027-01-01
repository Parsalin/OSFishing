<?php
/**
 * Fridge.php - how much gathered bait keeps (docs/GATHERING.md)
 *
 * SAFE of each kind keeps forever. Only what is above that spoils, slowly.
 * Handmade bait, bait found inside fish, Glow Grubs and parts never spoil.
 */

require_once __DIR__ . '/bootstrap.php';

class Fridge
{
    const SAFE = 100;
    const KEEP = 0.9;    // share of the extra that is left after each UTC day

    /** First UTC day anything spoils ('YYYY-MM-DD'). null = nothing does yet. Two weeks after gathering opens. */
    const SPOILS_FROM = null;

    const SPOILS = ['Earthworms', 'Grasshoppers', 'Crickets', 'Minnows', 'Leeches', 'Corn Kernels', 'Shrimp', 'Bread Dough'];

    private static function from(): ?string {
        return defined('FRIDGE_SPOILS_FROM') ? FRIDGE_SPOILS_FROM : self::SPOILS_FROM;   // tests define it
    }

    public static function spoils(string $baitName): bool {
        return in_array($baitName, self::SPOILS, true);
    }

    /** What a page shows next to a bait: null when it keeps for good. */
    public static function note(string $baitName, int $have): ?array {
        if (self::from() === null || !self::spoils($baitName)) return null;
        return ['safe' => self::SAFE, 'extra' => max(0, $have - self::SAFE), 'from' => self::from()];
    }

    /** Spoil what is due, once per UTC day. A bait never checked before starts today. Never throws. */
    public static function settle(int $playerId): void {
        $from = self::from();
        if ($from === null || gmdate('Y-m-d') < $from) return;
        try {
            $names = implode(',', array_fill(0, count(self::SPOILS), '?'));
            // quantity is set first: it must still see the old checked_on
            db()->prepare('
                UPDATE player_bait SET
                    quantity = IF(quantity > ' . self::SAFE . ' AND checked_on IS NOT NULL,
                        ' . self::SAFE . ' + FLOOR((quantity - ' . self::SAFE . ') * POW(' . self::KEEP . ', DATEDIFF(UTC_DATE(), checked_on))),
                        quantity),
                    checked_on = UTC_DATE()
                WHERE player_id = ? AND (checked_on IS NULL OR checked_on < UTC_DATE())
                  AND bait_id IN (SELECT id FROM bait_types WHERE name IN (' . $names . '))
            ')->execute(array_merge([$playerId], self::SPOILS));
        } catch (\Throwable $e) { error_log('Fridge: ' . $e->getMessage()); }
    }
}
