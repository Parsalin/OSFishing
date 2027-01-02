<?php
/**
 * Trophy.php - Saved fish system
 *
 * Players can save fish from their inventory to their trophy collection.
 * Saved fish have a personal note and can be displayed on a wall plaque in-world.
 * Fish can be returned to inventory from the trophy page.
 */

class Trophy
{
    /**
     * Save a fish to the trophy collection.
     */
    public static function saveFish(int $playerId, int $playerFishId, string $note = ''): array {
        $pdo = db();

        // Verify fish belongs to this player and is held
        $stmt = $pdo->prepare('SELECT * FROM player_fish WHERE id = :id AND player_id = :pid AND status = \'held\'');
        $stmt->execute([':id' => $playerFishId, ':pid' => $playerId]);
        $fish = $stmt->fetch();
        if (!$fish) json_error('Fish not found or not in your inventory');
        if ((int)$fish['traded']) json_error("You bought this fish, so it can't be a trophy. Trophies are for fish you caught.");

        // Mark as saved (guarded: it may have just been sold or listed)
        $stmt = $pdo->prepare('UPDATE player_fish SET status = \'saved\' WHERE id = :id AND player_id = :pid AND status = \'held\' AND traded = 0');
        $stmt->execute([':id' => $playerFishId, ':pid' => $playerId]);
        if ($stmt->rowCount() !== 1) json_error('Fish not found or not in your inventory');

        // Create trophy entry
        $pdo->prepare('
            INSERT INTO player_saved_fish (player_id, player_fish_id, note)
            VALUES (:pid, :fid, :note)
            ON DUPLICATE KEY UPDATE note = :note2
        ')->execute([':pid' => $playerId, ':fid' => $playerFishId, ':note' => trim($note), ':note2' => trim($note)]);

        return ['message' => 'Fish saved to trophy collection!'];
    }

    /**
     * Return a saved fish to the inventory.
     */
    public static function returnToInventory(int $playerId, int $savedFishId): array {
        $pdo = db();

        $stmt = $pdo->prepare('SELECT * FROM player_saved_fish WHERE id = :id AND player_id = :pid');
        $stmt->execute([':id' => $savedFishId, ':pid' => $playerId]);
        $saved = $stmt->fetch();
        if (!$saved) json_error('Saved fish not found');

        // Mark fish as held again
        $pdo->prepare('UPDATE player_fish SET status = \'held\' WHERE id = :id')
            ->execute([':id' => $saved['player_fish_id']]);

        // Remove from trophy
        $pdo->prepare('DELETE FROM player_saved_fish WHERE id = :id')
            ->execute([':id' => $savedFishId]);

        return ['message' => 'Fish returned to inventory'];
    }

    /**
     * Update the note on a saved fish.
     */
    public static function updateNote(int $playerId, int $savedFishId, string $note): array {
        $pdo = db();
        $stmt = $pdo->prepare('SELECT id FROM player_saved_fish WHERE id = :id AND player_id = :pid');
        $stmt->execute([':id' => $savedFishId, ':pid' => $playerId]);
        if (!$stmt->fetch()) json_error('Saved fish not found');

        $pdo->prepare('UPDATE player_saved_fish SET note = :n WHERE id = :id')
            ->execute([':n' => trim($note), ':id' => $savedFishId]);

        return ['message' => 'Note updated'];
    }

    /** First HUD that can put fish out (FishRezzer.lsl). */
    const SPAWN_HUD = '2027.01.02.01';

    /** One of this player's own fish, in the inventory or a trophy. */
    private static function ownFish(int $playerId, int $playerFishId): array {
        $stmt = db()->prepare('
            SELECT pf.id, pf.fish_species_id, pf.weight, pf.status, pf.caught_at,
                   fs.name AS species, rt.name AS rarity, bt.name AS bait,
                   sp.region_name AS region, psf.note
              FROM player_fish pf
              JOIN fish_species fs ON fs.id = pf.fish_species_id
              JOIN rarity_tiers rt ON rt.id = pf.rarity_id
              LEFT JOIN bait_types bt ON bt.id = pf.bait_used_id
              LEFT JOIN fishing_spots sp ON sp.id = pf.spot_id
              LEFT JOIN player_saved_fish psf ON psf.player_fish_id = pf.id AND psf.player_id = pf.player_id
             WHERE pf.id = :id AND pf.player_id = :pid AND pf.status IN (\'held\', \'saved\')
        ');
        $stmt->execute([':id' => $playerFishId, ':pid' => $playerId]);
        $fish = $stmt->fetch();
        if (!$fish) json_error("You don't have that fish any more.");
        return $fish;
    }

    /** "Put in world": the HUD puts a copy out to play with. The fish itself stays where it is. */
    public static function spawn(int $playerId, int $playerFishId): array {
        $fish = self::ownFish($playerId, $playerFishId);

        // The HUD PairingAuth::pushToPlayer would reach. It checks in every 30 min.
        $stmt = db()->prepare('
            SELECT hud_version, last_used > DATE_SUB(UTC_TIMESTAMP(), INTERVAL 40 MINUTE) AS fresh
              FROM hud_tokens
             WHERE player_id = :pid AND is_active = 1 AND revoked_at IS NULL
             ORDER BY callback_url IS NULL, last_used DESC LIMIT 1
        ');
        $stmt->execute([':pid' => $playerId]);
        $hud = $stmt->fetch();
        if (!$hud || !$hud['fresh']) json_error('Wear your OSFishing HUD first. It puts the fish out for you.');
        if (strcmp((string)$hud['hud_version'], self::SPAWN_HUD) < 0) json_error('Your HUD is too old for this. Get the newest one.');

        PairingAuth::pushToPlayer($playerId, [
            'type'       => 'fish_spawn',
            'fish_id'    => (int)$fish['id'],
            'species_id' => (int)$fish['fish_species_id'],
            'name'       => $fish['species'],
            'weight'     => number_format((float)$fish['weight'], 2, '.', ''),
            'rarity'     => $fish['rarity'],
        ]);
        return ['message' => $fish['species'] . ' is on its way. Look in front of you.'];
    }

    /**
     * The player put a fish on their trophy board: make it a trophy (unless it
     * is one) and say what the board shows. Bought fish are refused by saveFish.
     */
    public static function hang(int $playerId, int $playerFishId): array {
        $fish = self::ownFish($playerId, $playerFishId);
        if ($fish['status'] === 'held') self::saveFish($playerId, $playerFishId);
        $clean = static fn($v) => trim(str_replace(['|', ';', "\r", "\n"], ' ', (string)$v));
        return ['board' => implode('|', [
            (int)$fish['fish_species_id'],
            $clean($fish['species']),
            number_format((float)$fish['weight'], 2, '.', ''),
            $clean($fish['rarity']),
            $clean($fish['region']),
            substr((string)$fish['caught_at'], 0, 10),
            $clean($fish['bait']),
            mb_substr($clean($fish['note']), 0, 60),
        ])];
    }

    /**
     * Get all saved fish for a player.
     */
    public static function getSaved(int $playerId): array {
        $stmt = db()->prepare('
            SELECT
                psf.id AS saved_id,
                psf.note,
                psf.saved_at,
                pf.id AS fish_id,
                pf.weight,
                pf.caught_at,
                COALESCE(fspot.region_name, \'Unknown\') AS caught_region,
                fsp.name AS species_name,
                fsp.min_weight, fsp.max_weight,
                rt.name AS rarity_name,
                rt.color_hex AS rarity_color,
                bt.name AS bait_name
            FROM player_saved_fish psf
            JOIN player_fish pf ON pf.id = psf.player_fish_id
            JOIN fish_species fsp ON fsp.id = pf.fish_species_id
            LEFT JOIN fishing_spots fspot ON fspot.id = pf.spot_id
            JOIN rarity_tiers rt ON rt.id = pf.rarity_id
            LEFT JOIN bait_types bt ON bt.id = pf.bait_used_id
            WHERE psf.player_id = :pid
            ORDER BY psf.saved_at DESC
        ');
        $stmt->execute([':pid' => $playerId]);
        return ['saved_fish' => $stmt->fetchAll()];
    }

    /**
     * Get saved fish for in-world plaque — returns only what the plaque needs.
     */
    public static function getForPlaque(int $playerId): array {
        $stmt = db()->prepare('
            SELECT
                psf.id AS saved_id,
                pf.id AS fish_id,
                pf.weight,
                pf.caught_at,
                COALESCE(fspot.region_name, \'Unknown\') AS caught_region,
                fsp.name AS species_name,
                fsp.min_weight, fsp.max_weight,
                rt.name AS rarity_name,
                bt.name AS bait_name,
                psf.note
            FROM player_saved_fish psf
            JOIN player_fish pf ON pf.id = psf.player_fish_id
            JOIN fish_species fsp ON fsp.id = pf.fish_species_id
            LEFT JOIN fishing_spots fspot ON fspot.id = pf.spot_id
            JOIN rarity_tiers rt ON rt.id = pf.rarity_id
            LEFT JOIN bait_types bt ON bt.id = pf.bait_used_id
            WHERE psf.player_id = :pid
            ORDER BY pf.weight DESC
        ');
        $stmt->execute([':pid' => $playerId]);
        return ['saved_fish' => $stmt->fetchAll()];
    }
}
