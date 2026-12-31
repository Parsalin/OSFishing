<?php
/** Lore notes players have found (Lore.php). Only adds a table. */
return function (PDO $pdo): void {
    $pdo->exec('
        CREATE TABLE IF NOT EXISTS player_lore (
            id         INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
            player_id  INT UNSIGNED NOT NULL,
            fish_id    INT UNSIGNED NOT NULL,
            topic      VARCHAR(12) NOT NULL,
            ref_id     INT UNSIGNED NOT NULL DEFAULT 0,
            source     VARCHAR(8) NOT NULL,
            found_at   DATETIME NOT NULL DEFAULT UTC_TIMESTAMP(),
            UNIQUE KEY uk_note (player_id, fish_id, topic, ref_id),
            KEY idx_found (player_id, found_at),
            CONSTRAINT fk_lore_player FOREIGN KEY (player_id) REFERENCES players (id) ON DELETE CASCADE,
            CONSTRAINT fk_lore_fish FOREIGN KEY (fish_id) REFERENCES fish_species (id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    ');
};
