<?php
/**
 * Gathering spots and their builders (includes/Gathering.php, docs/GATHERING.md),
 * and the day a player's bait was last checked for spoiling (includes/Fridge.php).
 */
return function (PDO $pdo): void {
    $opts = 'ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci';
    $pdo->exec("
        CREATE TABLE IF NOT EXISTS gather_builders (
            player_id INT UNSIGNED NOT NULL PRIMARY KEY,
            points INT UNSIGNED NOT NULL DEFAULT 0,
            energy DECIMAL(8,2) NOT NULL DEFAULT 0,
            energy_at DATETIME NOT NULL DEFAULT UTC_TIMESTAMP(),
            bought_slots TINYINT UNSIGNED NOT NULL DEFAULT 0,
            round_limit SMALLINT UNSIGNED NULL DEFAULT NULL,
            CONSTRAINT fk_gbuilder_player FOREIGN KEY (player_id) REFERENCES players (id) ON DELETE CASCADE
        ) $opts
    ");
    $pdo->exec("
        CREATE TABLE IF NOT EXISTS gather_spots (
            id INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
            player_id INT UNSIGNED NOT NULL,
            kind VARCHAR(32) NOT NULL,
            prim_uuid CHAR(36) NOT NULL,
            region_name VARCHAR(128) NOT NULL,
            grid_name VARCHAR(128) NOT NULL,
            pos_x FLOAT NOT NULL DEFAULT 0,
            pos_y FLOAT NOT NULL DEFAULT 0,
            pos_z FLOAT NOT NULL DEFAULT 0,
            callback_url VARCHAR(512) NULL DEFAULT NULL,
            is_on TINYINT(1) NOT NULL DEFAULT 1,
            last_seen DATETIME NOT NULL DEFAULT UTC_TIMESTAMP(),
            created_at DATETIME NOT NULL DEFAULT UTC_TIMESTAMP(),
            UNIQUE KEY uq_prim (prim_uuid),
            KEY idx_owner (player_id, is_on, last_seen),
            KEY idx_region (region_name),
            CONSTRAINT fk_gspot_player FOREIGN KEY (player_id) REFERENCES players (id) ON DELETE CASCADE
        ) $opts
    ");
    $pdo->exec("
        CREATE TABLE IF NOT EXISTS gather_visits (
            player_id INT UNSIGNED NOT NULL PRIMARY KEY,
            spot_id INT UNSIGNED NOT NULL,
            region_name VARCHAR(128) NOT NULL,
            visited_at DATETIME NOT NULL DEFAULT UTC_TIMESTAMP(),
            CONSTRAINT fk_gvisit_player FOREIGN KEY (player_id) REFERENCES players (id) ON DELETE CASCADE
        ) $opts
    ");
    // layout: what is in each place. Never sent to a player while the round is open.
    $pdo->exec("
        CREATE TABLE IF NOT EXISTS gather_rounds (
            id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
            player_id INT UNSIGNED NOT NULL,
            builder_id INT UNSIGNED NOT NULL,
            spot_id INT UNSIGNED NOT NULL,
            kind VARCHAR(32) NOT NULL,
            layout TEXT NOT NULL,
            digs_left TINYINT UNSIGNED NOT NULL,
            is_open TINYINT(1) NOT NULL DEFAULT 1,
            started_at DATETIME NOT NULL DEFAULT UTC_TIMESTAMP(),
            KEY idx_share (player_id, builder_id, started_at),
            KEY idx_open (player_id, is_open),
            KEY idx_spot (spot_id, started_at),
            CONSTRAINT fk_ground_player FOREIGN KEY (player_id) REFERENCES players (id) ON DELETE CASCADE
        ) $opts
    ");
    // One builder point per visitor, per place, per UTC day.
    $pdo->exec("
        CREATE TABLE IF NOT EXISTS gather_guests (
            builder_id INT UNSIGNED NOT NULL,
            guest_id INT UNSIGNED NOT NULL,
            day DATE NOT NULL,
            source ENUM('gather','fish') NOT NULL,
            ref_id INT UNSIGNED NOT NULL,
            PRIMARY KEY (builder_id, day, guest_id, source, ref_id),
            CONSTRAINT fk_gguest_builder FOREIGN KEY (builder_id) REFERENCES players (id) ON DELETE CASCADE
        ) $opts
    ");
    if (!$pdo->query("SHOW COLUMNS FROM player_bait LIKE 'checked_on'")->fetch()) {
        $pdo->exec('ALTER TABLE player_bait ADD COLUMN checked_on DATE NULL DEFAULT NULL');
    }
};
