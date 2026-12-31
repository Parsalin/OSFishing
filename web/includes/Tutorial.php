<?php
/**
 * Tutorial.php - tutorial state and event tracking
 */

class Tutorial
{
    /**
     * Get a player's current tutorial state. Someone who has landed a fish
     * and isn't part-way through (old HUDs save a step) needs no guide.
     */
    public static function getState(int $playerId): array {
        $stmt = db()->prepare('SELECT tutorial_completed, tutorial_step, total_catches FROM players WHERE id = :id');
        $stmt->execute([':id' => $playerId]);
        $row = $stmt->fetch();
        if (!$row) {
            return ['completed' => 0, 'step' => 0];
        }
        return [
            'completed' => (int)($row['tutorial_completed'] || ($row['total_catches'] > 0 && !$row['tutorial_step'])),
            'step'      => (int)$row['tutorial_step'],
            'caught'    => (int)($row['total_catches'] > 0),
        ];
    }

    /**
     * Update the tutorial step. Only HUDs from before 2026-12-31 save one;
     * newer ones work the step out from what the player is doing.
     */
    public static function setStep(int $playerId, int $step): void {
        db()->prepare('UPDATE players SET tutorial_step = :s WHERE id = :id')
            ->execute([':s' => $step, ':id' => $playerId]);
    }

    /**
     * Mark the tutorial as complete (or skipped).
     */
    public static function complete(int $playerId): void {
        db()->prepare('UPDATE players SET tutorial_completed = 1 WHERE id = :id')
            ->execute([':id' => $playerId]);
    }

    /**
     * Restart the tutorial.
     */
    public static function restart(int $playerId): void {
        db()->prepare('UPDATE players SET tutorial_completed = 0, tutorial_step = 0 WHERE id = :id')
            ->execute([':id' => $playerId]);
    }

    /**
     * Tell the player's HUD to show the guide again.
     */
    public static function pushEvent(int $playerId, string $event, array $extra = []): void {
        // pushToPlayer queues on no URL or a failed POST, so an event is
        // never dropped (that would strand the player mid-tutorial).
        require_once __DIR__ . '/PairingAuth.php';
        PairingAuth::pushToPlayer($playerId, array_merge([
            'type'  => 'tutorial_event',
            'event' => $event,
        ], $extra));
    }
}
