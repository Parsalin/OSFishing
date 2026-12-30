<?php
/**
 * Player Markets (docs/MARKET.md, includes/Market.php).
 *
 *   player_fish.status 'market'  listed: off the player's hands until sold or taken back
 *   player_fish.traded           bought from another player: never a trophy or quest turn-in
 *   markets                      one per player
 *   market_locations             in-world market prims
 *   market_listings              what's on sale; quantity is single items, fish are always 1
 *   market_visits                the market a player's HUD last opened in person (needed to buy)
 *   market_sales                 history
 *
 * Only adds things, so the old code keeps working while this runs.
 */
return function (PDO $pdo): void {
    $cols = $pdo->query('SHOW COLUMNS FROM player_fish')->fetchAll(PDO::FETCH_ASSOC);
    $cols = array_column($cols, 'Type', 'Field');
    if (strpos($cols['status'], "'market'") === false) {
        $pdo->exec("ALTER TABLE player_fish MODIFY status ENUM('held','sold','saved','market') NOT NULL DEFAULT 'held'");
    }
    if (!isset($cols['traded'])) {
        $pdo->exec('ALTER TABLE player_fish ADD COLUMN traded TINYINT(1) NOT NULL DEFAULT 0');
    }

    $opts = 'ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci';
    $pdo->exec("
        CREATE TABLE IF NOT EXISTS markets (
            id         INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
            player_id  INT UNSIGNED NOT NULL,
            name       VARCHAR(64)  NOT NULL,
            is_open    TINYINT(1)   NOT NULL DEFAULT 1,
            created_at DATETIME     NOT NULL DEFAULT UTC_TIMESTAMP(),
            UNIQUE KEY uk_player (player_id),
            CONSTRAINT fk_market_player FOREIGN KEY (player_id) REFERENCES players (id) ON DELETE CASCADE
        ) $opts
    ");
    $pdo->exec("
        CREATE TABLE IF NOT EXISTS market_locations (
            id          INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
            market_id   INT UNSIGNED NOT NULL,
            prim_uuid   CHAR(36)     NOT NULL,
            region_name VARCHAR(64)  NOT NULL,
            grid_name   VARCHAR(128) NOT NULL,
            region_x    INT          NULL,
            region_y    INT          NULL,
            pos_x       FLOAT        NOT NULL DEFAULT 0,
            pos_y       FLOAT        NOT NULL DEFAULT 0,
            pos_z       FLOAT        NOT NULL DEFAULT 0,
            last_seen   DATETIME     NOT NULL DEFAULT UTC_TIMESTAMP(),
            created_at  DATETIME     NOT NULL DEFAULT UTC_TIMESTAMP(),
            UNIQUE KEY uk_prim (prim_uuid),
            KEY idx_market (market_id),
            CONSTRAINT fk_mloc_market FOREIGN KEY (market_id) REFERENCES markets (id) ON DELETE CASCADE
        ) $opts
    ");
    $pdo->exec("
        CREATE TABLE IF NOT EXISTS market_listings (
            id        INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
            market_id INT UNSIGNED NOT NULL,
            item_type ENUM('fish','bait','buff') NOT NULL,
            item_id   INT UNSIGNED NOT NULL,
            quantity  INT UNSIGNED NOT NULL,
            price_mod TINYINT      NOT NULL DEFAULT 0,
            listed_at DATETIME     NOT NULL DEFAULT UTC_TIMESTAMP(),
            UNIQUE KEY uk_item (market_id, item_type, item_id),
            CONSTRAINT fk_mlist_market FOREIGN KEY (market_id) REFERENCES markets (id) ON DELETE CASCADE
        ) $opts
    ");
    $pdo->exec("
        CREATE TABLE IF NOT EXISTS market_visits (
            player_id  INT UNSIGNED NOT NULL PRIMARY KEY,
            market_id  INT UNSIGNED NOT NULL,
            visited_at DATETIME     NOT NULL DEFAULT UTC_TIMESTAMP(),
            CONSTRAINT fk_mvisit_player FOREIGN KEY (player_id) REFERENCES players (id) ON DELETE CASCADE,
            CONSTRAINT fk_mvisit_market FOREIGN KEY (market_id) REFERENCES markets (id) ON DELETE CASCADE
        ) $opts
    ");
    $pdo->exec("
        CREATE TABLE IF NOT EXISTS market_sales (
            id        INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
            market_id INT UNSIGNED NOT NULL,
            seller_id INT UNSIGNED NOT NULL,
            buyer_id  INT UNSIGNED NOT NULL,
            item_type ENUM('fish','bait','buff') NOT NULL,
            item_id   INT UNSIGNED NOT NULL,
            item_name VARCHAR(100) NOT NULL,
            quantity  INT UNSIGNED NOT NULL,
            points    INT UNSIGNED NOT NULL,
            sold_at   DATETIME     NOT NULL DEFAULT UTC_TIMESTAMP(),
            KEY idx_seller (seller_id, sold_at),
            KEY idx_buyer (buyer_id, sold_at)
        ) $opts
    ");
};
