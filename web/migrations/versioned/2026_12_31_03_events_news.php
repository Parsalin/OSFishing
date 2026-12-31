<?php
/** Hosted fishing events (FishingEvents.php) and news posts (News.php). Only adds tables. */
return function (PDO $pdo): void {
    $pdo->exec('
        CREATE TABLE IF NOT EXISTS fishing_events (
            id            INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
            host_id       INT UNSIGNED NOT NULL,
            spot_id       INT UNSIGNED NOT NULL,
            title         VARCHAR(60) NOT NULL,
            description   VARCHAR(600) NOT NULL DEFAULT \'\',
            starts_at     DATETIME NOT NULL,
            minutes       SMALLINT UNSIGNED NOT NULL,
            repeat_until  DATETIME NULL DEFAULT NULL,
            cancelled_at  DATETIME NULL DEFAULT NULL,
            created_at    DATETIME NOT NULL DEFAULT UTC_TIMESTAMP(),
            KEY idx_when (cancelled_at, starts_at),
            KEY idx_host (host_id),
            CONSTRAINT fk_event_host FOREIGN KEY (host_id) REFERENCES players (id) ON DELETE CASCADE,
            CONSTRAINT fk_event_spot FOREIGN KEY (spot_id) REFERENCES fishing_spots (id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    ');
    $pdo->exec('
        CREATE TABLE IF NOT EXISTS news_posts (
            id            INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
            kind          ENUM(\'news\',\'feature\') NOT NULL DEFAULT \'news\',
            title         VARCHAR(100) NOT NULL,
            body          TEXT NOT NULL,
            try_page      VARCHAR(30) NULL DEFAULT NULL,
            picture       MEDIUMBLOB NULL DEFAULT NULL,
            picture_alt   VARCHAR(200) NOT NULL DEFAULT \'\',
            published_at  DATETIME NULL DEFAULT NULL,
            created_by    INT UNSIGNED NULL,
            created_at    DATETIME NOT NULL DEFAULT UTC_TIMESTAMP(),
            updated_at    DATETIME NOT NULL DEFAULT UTC_TIMESTAMP(),
            KEY idx_published (published_at),
            CONSTRAINT fk_news_author FOREIGN KEY (created_by) REFERENCES players (id) ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    ');
};
