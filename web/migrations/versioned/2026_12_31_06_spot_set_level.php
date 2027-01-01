<?php
/**
 * Spots: two levels, an arrival point, and setup on the web page.
 *
 *  - min_level is now the SET level: the player level a spot needs, which also
 *    decides how big its fish are (Fishing::sizeFor). It starts at what each
 *    spot asks for today (spot_level, until now the only gate). The old code
 *    never reads min_level.
 *  - arrive_x/y/z: where visitors land. NULL = at the spot itself.
 *  - setup_prim: the object waiting for its owner to finish setup.
 */
return function (PDO $pdo): void {
    if ($pdo->query("SHOW COLUMNS FROM fishing_spots LIKE 'arrive_x'")->fetch()) return;
    $pdo->exec('UPDATE fishing_spots SET min_level = GREATEST(1, spot_level)');
    $pdo->exec('
        ALTER TABLE fishing_spots
            ADD COLUMN arrive_x FLOAT NULL DEFAULT NULL AFTER pos_z,
            ADD COLUMN arrive_y FLOAT NULL DEFAULT NULL AFTER arrive_x,
            ADD COLUMN arrive_z FLOAT NULL DEFAULT NULL AFTER arrive_y,
            ADD COLUMN setup_prim CHAR(36) NULL DEFAULT NULL AFTER setup_complete,
            ADD KEY idx_setup_prim (setup_prim)
    ');
};
