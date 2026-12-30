<?php
/**
 * Markets only work while you're there (includes/Market.php, "Presence").
 *   market_visits.region_name      where the visit is, so any HUD request from elsewhere ends it
 *   market_locations.screen_key    key in the in-world screen's address, new at every check-in
 *   market_locations.screen_prev   the one before, so a reload mid-change still works
 */
return function (PDO $pdo): void {
    $has = fn(string $t, string $c): bool =>
        in_array($c, $pdo->query("SHOW COLUMNS FROM $t")->fetchAll(PDO::FETCH_COLUMN), true);
    if (!$has('market_visits', 'region_name')) {
        $pdo->exec("ALTER TABLE market_visits ADD COLUMN region_name VARCHAR(64) NOT NULL DEFAULT ''");
    }
    if (!$has('market_locations', 'screen_key')) {
        $pdo->exec("ALTER TABLE market_locations ADD COLUMN screen_key CHAR(32) NOT NULL DEFAULT ''");
    }
    if (!$has('market_locations', 'screen_prev')) {
        $pdo->exec("ALTER TABLE market_locations ADD COLUMN screen_prev CHAR(32) NOT NULL DEFAULT ''");
    }
};
