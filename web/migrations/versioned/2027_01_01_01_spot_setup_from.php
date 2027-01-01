<?php
/**
 * fishing_spots.setup_from: on a draft, the spot its object remembers being
 * (a copy, or one rezzed again). Setup asks: take that one over, or a new one?
 */
return function (PDO $pdo): void {
    if ($pdo->query("SHOW COLUMNS FROM fishing_spots LIKE 'setup_from'")->fetch()) return;
    $pdo->exec('ALTER TABLE fishing_spots ADD COLUMN setup_from INT UNSIGNED NULL DEFAULT NULL AFTER setup_prim');
};
