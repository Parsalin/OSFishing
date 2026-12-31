<?php
/**
 * grids.map_hidden: leave a grid off "Where to fish" (an admin's choice, on
 * the Grids tab). Fishing there is not affected. Darkhearts starts hidden.
 */
return function (PDO $pdo): void {
    $cols = $pdo->query('SHOW COLUMNS FROM grids')->fetchAll(PDO::FETCH_COLUMN);
    if (!in_array('map_hidden', $cols, true)) {
        $pdo->exec('ALTER TABLE grids ADD COLUMN map_hidden TINYINT(1) NOT NULL DEFAULT 0');
        $pdo->exec("UPDATE grids SET map_hidden = 1 WHERE grid_identity = 'darkheartsos.net'");
    }
};
