<?php
/**
 * How each avatar likes to sit at a kind of gathering spot and hold its tool
 * (the Adjust button on the gathering page). Distances in metres, turns in degrees,
 * all measured from the normal place.
 */
return function (PDO $pdo): void {
    $pdo->exec("
        CREATE TABLE IF NOT EXISTS gather_fits (
            avatar_uuid CHAR(36) NOT NULL,
            kind VARCHAR(40) NOT NULL,
            player_id INT UNSIGNED NOT NULL,
            fit VARCHAR(255) NOT NULL,
            updated_at DATETIME NOT NULL DEFAULT UTC_TIMESTAMP(),
            PRIMARY KEY (avatar_uuid, kind),
            CONSTRAINT fk_gfit_player FOREIGN KEY (player_id) REFERENCES players (id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    ");
    // Which avatar sits there: the page only knows the account
    $pdo->exec("ALTER TABLE gather_visits ADD COLUMN IF NOT EXISTS avatar_uuid CHAR(36) NOT NULL DEFAULT '' AFTER player_id");
};
