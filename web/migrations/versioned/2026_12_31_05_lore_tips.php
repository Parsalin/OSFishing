<?php
/** Who shared a lore note as a daily tip (Lore.php). NULL = found by the player. Only adds a column. */
return function (PDO $pdo): void {
    if ($pdo->query("SHOW COLUMNS FROM player_lore LIKE 'from_player_id'")->fetch()) return;
    $pdo->exec('
        ALTER TABLE player_lore
            ADD COLUMN from_player_id INT UNSIGNED NULL DEFAULT NULL AFTER source,
            ADD KEY idx_from (from_player_id, found_at),
            ADD CONSTRAINT fk_lore_from FOREIGN KEY (from_player_id) REFERENCES players (id) ON DELETE SET NULL
    ');
};
