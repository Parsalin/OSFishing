<?php
/**
 * Glow grubs only come out at night, by the sun of the region the spot stands in.
 * The spot tells us when that changes; NULL = it hasn't said (kinds that don't care).
 */
return function (PDO $pdo): void {
    $pdo->exec('ALTER TABLE gather_spots ADD COLUMN IF NOT EXISTS is_night TINYINT(1) NULL DEFAULT NULL AFTER is_on');
};
