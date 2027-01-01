<?php
/**
 * Land owner page (includes/Land.php).
 *
 *  - fishing_spots.parcel_*: the land a spot stands on, as its object reports
 *    it. NULL = a spot script from before this.
 *  - sim_owners: who owns a whole sim. source 'hud' = the sim told the
 *    owner's HUD so; 'admin' = set by hand, and a HUD never changes it.
 */
return function (PDO $pdo): void {
    if (!$pdo->query("SHOW COLUMNS FROM fishing_spots LIKE 'parcel_id'")->fetch()) {
        $pdo->exec('
            ALTER TABLE fishing_spots
                ADD COLUMN parcel_id CHAR(36) NULL DEFAULT NULL,
                ADD COLUMN parcel_name VARCHAR(255) NULL DEFAULT NULL,
                ADD COLUMN parcel_owner CHAR(36) NULL DEFAULT NULL,
                ADD KEY idx_parcel_owner (parcel_owner)
        ');
    }
    $pdo->exec("
        CREATE TABLE IF NOT EXISTS sim_owners (
            id INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
            region_name VARCHAR(128) NOT NULL,
            grid_identity VARCHAR(128) NOT NULL,
            player_id INT UNSIGNED NOT NULL,
            source ENUM('hud','admin') NOT NULL DEFAULT 'hud',
            checked_at DATETIME NOT NULL DEFAULT UTC_TIMESTAMP(),
            UNIQUE KEY uq_sim (grid_identity, region_name),
            KEY idx_player (player_id),
            CONSTRAINT fk_sim_owner_player FOREIGN KEY (player_id) REFERENCES players (id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    ");
};
