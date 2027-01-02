<?php
/**
 * Fishing Game - API Router
 * Single entry point: /api/index.php
 *
 * All requests come as POST with an 'action' parameter.
 * HUD requests include uuid, timestamp, signature for HMAC auth.
 * Web requests include a session cookie.
 *
 * Example HUD request:
 *   POST /api/ { action: "cast", uuid: "...", timestamp: "...", signature: "...", spot_id: 5, cast_power: 0.8 }
 *
 * Example Web request:
 *   POST /api/ { action: "web_dashboard" }  (with fishing_session cookie)
 */

require_once __DIR__ . '/../../includes/bootstrap.php';
require_once __DIR__ . '/../../includes/Auth.php';
require_once __DIR__ . '/../../includes/Player.php';
require_once __DIR__ . '/../../includes/Fishing.php';
require_once __DIR__ . '/../../includes/Bait.php';
require_once __DIR__ . '/../../includes/Line.php';
require_once __DIR__ . '/../../includes/FishInventory.php';
require_once __DIR__ . '/../../includes/FishJournal.php';
require_once __DIR__ . '/../../includes/Land.php';
require_once __DIR__ . '/../../includes/Quest.php';
require_once __DIR__ . '/../../includes/Shop.php';
require_once __DIR__ . '/../../includes/Leaderboard.php';
require_once __DIR__ . '/../../includes/PairingAuth.php';
require_once __DIR__ . '/../../includes/Admin.php';
require_once __DIR__ . '/../../includes/GatherPoint.php';
require_once __DIR__ . '/../../includes/Gathering.php';
require_once __DIR__ . '/../../includes/FAQ.php';
require_once __DIR__ . '/../../includes/Tournament.php';
require_once __DIR__ . '/../../includes/Butcher.php';
require_once __DIR__ . '/../../includes/Grid.php';
require_once __DIR__ . '/../../includes/Buff.php';
require_once __DIR__ . '/../../includes/ShopSystem.php';
require_once __DIR__ . '/../../includes/Market.php';
require_once __DIR__ . '/../../includes/Crafting.php';
require_once __DIR__ . '/../../includes/Trophy.php';
require_once __DIR__ . '/../../includes/PrimCallback.php';
require_once __DIR__ . '/../../includes/PushQueue.php';
require_once __DIR__ . '/../../includes/Tutorial.php';
require_once __DIR__ . '/../../includes/AdminAlerts.php';
require_once __DIR__ . '/../../includes/LogicErrorLog.php';
require_once __DIR__ . '/../../includes/SimOrigin.php';
require_once __DIR__ . '/../../includes/AdminObjects.php';
require_once __DIR__ . '/../../includes/Changelog.php';
require_once __DIR__ . '/../../includes/News.php';
require_once __DIR__ . '/../../includes/FishingEvents.php';
require_once __DIR__ . '/../../includes/InWorldAuth.php';
require_once __DIR__ . '/../../includes/Throttle.php';

// No CORS headers: the portal, admin panel and HUD media panel are all
// same-origin, and sims don't use CORS. Another site gets no cross-origin
// read access to API replies.
if ($_SERVER['REQUEST_METHOD'] === 'OPTIONS') { exit; }

// ── Accept JSON body or form POST ──
$contentType = $_SERVER['CONTENT_TYPE'] ?? '';
if (strpos($contentType, 'application/json') !== false) {
    $json = json_decode(file_get_contents('php://input'), true);
    if ($json) $_POST = array_merge($_POST, $json);
}

// ── Route by action ──
// The one GET: a news picture, read by an <img>.
if ($_SERVER['REQUEST_METHOD'] === 'GET' && ($_GET['action'] ?? '') === 'news_picture') {
    $viewer = null;
    try { $viewer = Auth::currentWebPlayer(); } catch (\Throwable $e) {}
    News::picture((int)($_GET['id'] ?? 0), $viewer);
}
$action = require_param('action');

// ── Embed auth fallback: if embed token params are present, bootstrap a session ──
// This allows the HUD media prim to authenticate without cookies.
// We use a generous timeout (1 hour) since the panel stays open.
$GLOBALS['_embed_player_id'] = null;
if (isset($_POST['_embed_token_id']) && isset($_POST['_embed_sig'])) {
    $eTokenId = (int)$_POST['_embed_token_id'];
    $eSig = $_POST['_embed_sig'];
    $eTs = $_POST['_embed_ts'] ?? '0';
    if (abs(time() - (int)$eTs) <= 3600) {
        $stmt = db()->prepare('
            SELECT ht.token, ht.player_id FROM hud_tokens ht
            WHERE ht.id = :id AND ht.is_active = 1
        ');
        $stmt->execute([':id' => $eTokenId]);
        $eRow = $stmt->fetch();
        if ($eRow) {
            $eExpected = hash('sha256', $eTokenId . ':' . $eTs . ':' . $eRow['token']);
            if (hash_equals($eExpected, $eSig)) {
                $GLOBALS['_embed_player_id'] = (int)$eRow['player_id'];
            }
        }
    }
}

// Override Auth::requireWeb to support embed auth from HUD media prim.
// When embed token is validated, skip session auth entirely.
class AuthEmbed {
    public static function requireWeb(): array {
        // If embed auth was validated at the top of this request, use it directly
        $pid = $GLOBALS['_embed_player_id'] ?? null;
        if ($pid) {
            $stmt = db()->prepare('SELECT * FROM players WHERE id = :id');
            $stmt->execute([':id' => $pid]);
            $player = $stmt->fetch();
            if (!$player) json_error('Player not found', 401);
            if (!empty($player['is_banned'])) json_error('Account banned', 403);
            return $player;
        }

        // No embed auth present — use normal session auth
        return Auth::requireWeb();
    }

    /** Who is looking, or null: for pages anyone may read. */
    public static function viewer(): ?array {
        $pid = $GLOBALS['_embed_player_id'] ?? null;
        if (!$pid) {
            try { return Auth::currentWebPlayer(); } catch (\Throwable $e) { return null; }
        }
        $stmt = db()->prepare('SELECT * FROM players WHERE id = :id AND is_banned = 0');
        $stmt->execute([':id' => $pid]);
        return $stmt->fetch() ?: null;
    }
}

// ── In-world actions that act as a UUID param with no token ──
// Header cross-checks, log-only until InWorldAuth::ENFORCE (audit item 1).
// action => [kind, the param naming who it acts as]
const INWORLD_UUID_ACTIONS = [
    // the object's owner acting on their own object (admins may too)
    'spot_register'      => [InWorldAuth::OWNER, 'owner_key'],
    'shop_register'      => [InWorldAuth::OWNER, 'owner_key'],
    'gather_register'    => [InWorldAuth::OWNER, 'owner_key'],
    'spot_setup_info'    => [InWorldAuth::OWNER, 'uuid'],
    'spot_archived_list' => [InWorldAuth::OWNER, 'uuid'],
    'spot_restore'       => [InWorldAuth::OWNER, 'uuid'],
    'spot_update'        => [InWorldAuth::OWNER, 'uuid'],
    'spot_add_junk'      => [InWorldAuth::OWNER, 'uuid'],
    'spot_remove_junk'   => [InWorldAuth::OWNER, 'uuid'],
    'spot_level_up'      => [InWorldAuth::OWNER, 'uuid'],
    'spot_delete'        => [InWorldAuth::OWNER, 'uuid'],
    'shop_deposit'       => [InWorldAuth::OWNER, 'uuid'],
    'shop_withdraw'      => [InWorldAuth::OWNER, 'uuid'],
    'shop_set_modifier'  => [InWorldAuth::OWNER, 'uuid'],
    'admin_shop_restock' => [InWorldAuth::OWNER, 'uuid'],
    'trophy_for_plaque'  => [InWorldAuth::OWNER, 'uuid'],
    // whoever touched someone else's object: unverifiable server-side
    'shop_buy'           => [InWorldAuth::TOUCHER, 'uuid'],
    'shop_sell'          => [InWorldAuth::TOUCHER, 'uuid'],
    'shop_transactions'  => [InWorldAuth::TOUCHER, 'uuid'],
    'buff_inventory'     => [InWorldAuth::TOUCHER, 'uuid'],
    'buff_activate'      => [InWorldAuth::TOUCHER, 'uuid'],
    'buff_buy'           => [InWorldAuth::TOUCHER, 'uuid'],
    'craft_recipes'      => [InWorldAuth::TOUCHER, 'uuid'],
    'craft_item'         => [InWorldAuth::TOUCHER, 'uuid'],
    'butcher_list'       => [InWorldAuth::TOUCHER, 'uuid'],
    'butcher_fish'       => [InWorldAuth::TOUCHER, 'uuid'],
    // the web_ twins take the uuid branch too when one is sent
    'web_butcher_list'   => [InWorldAuth::TOUCHER, 'uuid'],
    'web_butcher_fish'   => [InWorldAuth::TOUCHER, 'uuid'],
];
if (isset(INWORLD_UUID_ACTIONS[$action])) {
    [$iwKind, $iwParam] = INWORLD_UUID_ACTIONS[$action];
    $iwUuid = (string)($_POST[$iwParam] ?? '');
    if ($iwUuid !== '') InWorldAuth::check($action, $iwUuid, $iwKind);
}

try {
    switch ($action) {

        // ════════════════════════════════════════════════
        // HUD ENDPOINTS (HMAC auth via uuid/timestamp/signature)
        // ════════════════════════════════════════════════

        // ════════════════════════════════════════════════
        // PAIRING ENDPOINTS (no auth required)
        // ════════════════════════════════════════════════

        // ── Admin objects (Account Recovery terminal) ──
        // Pairing is unauthenticated (owner must be an admin avatar); the
        // rest carry the object's token. See includes/AdminObjects.php.
        case 'aobj_pair_request':
        case 'aobj_pair_status':
        case 'aobj_hello':
        case 'aobj_recovery':
            $owner = strtolower(require_param('uuid'));
            $ownerHeader = strtolower((string)($_SERVER['HTTP_X_SECONDLIFE_OWNER_KEY'] ?? ''));
            if ($ownerHeader === '') json_response(['success' => false, 'ok' => false, 'error' => 'not_from_a_sim'], 401);
            if ($ownerHeader !== $owner) json_response(['success' => false, 'ok' => false, 'error' => 'owner_mismatch'], 401);
            $objectKey = strtolower((string)($_SERVER['HTTP_X_SECONDLIFE_OBJECT_KEY'] ?? ''));
            $ip = (string)($_SERVER['REMOTE_ADDR'] ?? '');
            if ($action === 'aobj_pair_request') {
                SimOrigin::allow($action, $owner, (string)optional_param('grid_name', ''));
                json_response(AdminObjects::pairRequest($owner, $objectKey, $ip, $_POST));
            }
            if ($action === 'aobj_pair_status') {
                json_response(AdminObjects::pairStatus($owner, $objectKey, $ip, $_POST));
            }
            [$reply, $status] = AdminObjects::handle($action, $owner, $objectKey, $ip, (string)optional_param('token', ''), $_POST);
            json_response($reply, $status);

        // ── Changelog (public; admins also see hidden entries) ──
        case 'changelog':
            $viewer = null;
            try { $viewer = Auth::currentWebPlayer(); } catch (\Throwable $e) {}
            if (!$viewer && !empty($GLOBALS['_embed_player_id'])) {
                $st = db()->prepare('SELECT * FROM players WHERE id = :id');
                $st->execute([':id' => (int)$GLOBALS['_embed_player_id']]);
                $viewer = $st->fetch() ?: null;
            }
            json_success(Changelog::forViewer($viewer));

        // ── News (News.php) and events (FishingEvents.php) ──
        case 'whats_on':   // the homepage and Home: the next events and latest posts
            json_success(['events' => FishingEvents::upcoming(3), 'news' => News::list(null, 3)]);

        case 'news':
            $viewer = AuthEmbed::viewer();
            json_success(['posts' => News::list($viewer)]);

        case 'news_post':
            json_success(['post' => News::get((int)require_param('id'), AuthEmbed::viewer())]);

        case 'admin_news_save':
            $admin = Admin::requireAdmin();
            json_success(News::save((int)$admin['id'], (int)optional_param('id', 0), $_POST, $_FILES['picture'] ?? null));

        case 'admin_news_publish':
            Admin::requireAdmin();
            json_success(News::setPublished((int)require_param('id'), optional_param('published', '0') === '1'));

        case 'admin_news_delete':
            Admin::requireAdmin();
            json_success(News::delete((int)require_param('id')));

        case 'events':
            json_success(['events' => FishingEvents::upcoming()]);

        case 'event':
            json_success(FishingEvents::detail((int)require_param('event_id'), AuthEmbed::viewer()));

        case 'web_event_form':
            json_success(FishingEvents::form(AuthEmbed::requireWeb(), (int)optional_param('event_id', 0)));

        case 'web_event_save':
            json_success(FishingEvents::save(AuthEmbed::requireWeb(), (int)optional_param('event_id', 0), $_POST));

        case 'web_event_cancel':
            json_success(FishingEvents::cancel(AuthEmbed::requireWeb(), (int)require_param('event_id')));

        case 'web_event_report':
            json_success(FishingEvents::report(AuthEmbed::requireWeb(), (int)require_param('event_id')));

        case 'changelog_unseen':
            $player = AuthEmbed::requireWeb();
            json_success(['unseen' => Changelog::unseenCount((int)$player['id'])]);

        case 'admin_changelog_publish':
            $admin = Admin::requireAdmin();
            json_success(Changelog::setPublished(require_param('entry_id'), optional_param('published', '0') === '1', (int)$admin['id']));

        case 'recovery_terminals':
            json_success(AdminObjects::recoveryTerminals());

        case 'check_account':
            $uuid = require_param('uuid');
            SimOrigin::allow($action, $uuid, (string)optional_param('grid_name', ''));
            json_success(PairingAuth::checkAccount($uuid));

        case 'register_callback':
            $player = PairingAuth::requireHUD($action);
            $url = require_param('callback_url');
            // $player has token_id from requireHUD
            $tokenId = (int)($_POST['token_id'] ?? 0);
            json_success(PairingAuth::registerCallback($tokenId, $url));

        case 'web_auto_login':
            // Auto-login from HUD media panel using pairing token signature.
            // Creates a real web session with cookie so subsequent page navigation works.
            $tokenId = (int)require_param('token_id');
            $sig = require_param('sig');
            $ts = optional_param('ts', '0');
            if (abs(time() - (int)$ts) > 3600) {
                json_error('Auth link expired. Close and reopen the panel.', 403);
            }
            $stmt = db()->prepare('
                SELECT ht.token, ht.player_id, p.*
                FROM hud_tokens ht
                JOIN players p ON p.id = ht.player_id
                WHERE ht.id = :id AND ht.is_active = 1
            ');
            $stmt->execute([':id' => $tokenId]);
            $row = $stmt->fetch();
            if (!$row) json_error('Invalid token', 403);
            $expected = hash('sha256', $tokenId . ':' . $ts . ':' . $row['token']);
            if (!hash_equals($expected, $sig)) json_error('Invalid signature', 403);
            // Create a real web session (same as webLogin does)
            $sessionId = bin2hex(random_bytes(64));
            $expires = gmdate('Y-m-d H:i:s', time() + (defined('SESSION_LIFETIME') ? SESSION_LIFETIME : 86400));
            $stmt = db()->prepare('
                INSERT INTO web_sessions (id, player_id, ip_address, expires_at)
                VALUES (:id, :pid, :ip, :exp)
            ');
            $stmt->execute([
                ':id'  => $sessionId,
                ':pid' => (int)$row['player_id'],
                ':ip'  => $_SERVER['REMOTE_ADDR'] ?? null,
                ':exp' => $expires,
            ]);
            setcookie('fishing_session', $sessionId, [
                'expires'  => time() + (defined('SESSION_LIFETIME') ? SESSION_LIFETIME : 86400),
                'path'     => '/',
                'secure'   => true,
                'httponly' => true,
                'samesite' => 'Lax',
            ]);
            json_success([
                'player' => Auth::publicPlayerData($row),
                'markets' => Market::availableTo($row),
                'crafting' => Crafting::availableTo($row),
                'gathering' => Gathering::availableTo($row),
                'message' => 'Auto-logged in from HUD',
            ]);

        case 'spot_register':
            // Any grid that isn't denied
            $gridName = require_param('grid_name');   // required: leaving it out skipped the grid check (audit 41)
            SimOrigin::allow($action, (string)optional_param('owner_key', ''), (string)$gridName);
            Grid::requireAllowed($gridName);
            json_success(PairingAuth::registerSpot($_POST));

        // The new spot object: setup happens on the web page (SpotSetup).
        case 'spot_setup_begin':
            $gridName = require_param('grid_name');
            SimOrigin::allow($action, (string)($_SERVER['HTTP_X_SECONDLIFE_OWNER_KEY'] ?? ''), (string)$gridName);
            Grid::requireAllowed($gridName);
            json_success(SpotSetup::begin($_POST));

        case 'spot_setup_status':
            json_success(SpotSetup::status());

        case 'spot_setup_info':
            $uuid = require_param('uuid');
            $gridName = require_param('grid_name');   // required: leaving it out skipped the grid check (audit 41)
            Grid::requireAllowed($gridName);
            json_success(PairingAuth::getSpotSetupInfo($uuid));

        case 'spot_archived_list':
            $uuid = require_param('uuid');
            $region = require_param('region');
            $gridName = optional_param('grid_name', '');
            json_success(PairingAuth::getArchivedSpots($uuid, $region, $gridName));

        case 'spot_restore':
            $uuid = require_param('uuid');
            $spotId = (int)require_param('spot_id');
            $primUuid = require_param('prim_uuid');
            $posX = (float)require_param('pos_x');
            $posY = (float)require_param('pos_y');
            $posZ = (float)require_param('pos_z');
            $region = require_param('region');
            $gridName = require_param('grid_name');   // required: leaving it out skipped the grid check (audit 41)
            Grid::requireAllowed($gridName);
            json_success(PairingAuth::restoreSpot($uuid, $spotId, $primUuid, $posX, $posY, $posZ, $region, $gridName));

        case 'spot_update':
            $uuid = require_param('uuid');
            $spotId = (int)require_param('spot_id');
            json_success(PairingAuth::updateSpot($uuid, $spotId, $_POST));

        case 'spot_add_junk':
            $uuid = require_param('uuid');
            $spotId = (int)require_param('spot_id');
            $itemName = require_param('item_name');
            $rarityWeight = (float)optional_param('rarity_weight', 1.0);
            $rarityLabel = optional_param('rarity_label', 'common');
            json_success(PairingAuth::addJunkItem($uuid, $spotId, $itemName, $rarityWeight, $rarityLabel));

        case 'spot_list_junk':
            $spotId = (int)require_param('spot_id');
            json_success(PairingAuth::listJunkItems($spotId));

        case 'spot_remove_junk':
            $uuid = require_param('uuid');
            $junkId = (int)require_param('junk_id');
            json_success(PairingAuth::removeJunkItem($uuid, $junkId));

        case 'spot_buffs':
            $spotId = (int)require_param('spot_id');
            json_success(PairingAuth::getSpotBuffs($spotId));

        case 'grid_map':
            $gridName = optional_param('grid_name', '');
            json_success(PairingAuth::getGridMap($gridName));

        case 'spot_status':
            $spotId = (int)require_param('spot_id');
            json_success(PairingAuth::spotStatus($spotId));

        case 'spot_level_up':
            $uuid   = require_param('uuid');
            $spotId = (int)require_param('spot_id');
            $stmt   = db()->prepare('SELECT id, is_admin FROM players WHERE id = (SELECT pu.player_id FROM player_uuids pu WHERE pu.uuid = :u)');
            $stmt->execute([':u' => $uuid]);
            $actor  = $stmt->fetch();
            if (!$actor) json_error('Player not found', 401);
            json_success(PairingAuth::confirmSpotLevelUp((int)$actor['id'], $spotId, (bool)$actor['is_admin']));

        // ── Line break report (small XP, magnet loss) ──
        case 'line_break':
            // spot_id is still sent by HUDs; the cast record decides the spot.
            $player = PairingAuth::requireHUD($action);
            json_success(Fishing::reportLineBreak((int)$player['id']));

        case 'spot_delete':
            $uuid = require_param('uuid');
            $spotId = (int)require_param('spot_id');
            // Verify ownership or admin
            $stmt = db()->prepare('SELECT id, is_admin FROM players WHERE id = (SELECT pu.player_id FROM player_uuids pu WHERE pu.uuid = :u)');
            $stmt->execute([':u' => $uuid]);
            $player = $stmt->fetch();
            if (!$player) json_error('Player not found');
            $stmt = db()->prepare('SELECT player_id FROM fishing_spots WHERE id = :id');
            $stmt->execute([':id' => $spotId]);
            $spot = $stmt->fetch();
            if (!$spot) json_error('Spot not found');
            if ((int)$spot['player_id'] !== (int)$player['id'] && !(int)$player['is_admin'])
                json_error('Not authorized', 403);
            // Use admin delete which handles FK cleanup
            json_success(Admin::deleteSpot($spotId));

        // ── Gather point: self-register from in-world object ──
        case 'gather_register':
            Gathering::refuseOldPoint();
            // BaitGatherPoint doesn't report its grid yet; check only when it does.
            if (optional_param('grid_name', '') !== '') {
                SimOrigin::allow($action, (string)optional_param('owner_key', ''), (string)optional_param('grid_name', ''));
            }
            json_success(GatherPoint::registerPoint($_POST));

        // ── Gather point: check status (stock level, respawn) ──
        case 'gather_status':
            $gpId = (int)require_param('point_id');
            json_success(GatherPoint::checkStatus($gpId));

        // ── Gather point: gather one tick of bait (called while sitting) ──
        case 'gather_tick':
            $player = PairingAuth::requireHUD($action);
            $gpId   = (int)require_param('point_id');
            Gathering::refuseOldPoint();
            $result = GatherPoint::gather((int)$player['id'], $gpId);
            // Push updated bait count to HUD
            if ($result['gathered'] > 0) {
                PairingAuth::pushEquipUpdate((int)$player['id']);
            }
            json_success($result);

        case 'web_my_spots':
            $player = AuthEmbed::requireWeb();
            $spots = PairingAuth::mySpots((int)$player['id']);
            $stats = PairingAuth::spotStats((int)$player['id'], (int)$player['level']);
            json_success(['spots' => $spots, 'stats' => $stats, 'land' => Land::mine((int)$player['id'])]);

        // ── Land owner page ──
        case 'web_land':
            $player = AuthEmbed::requireWeb();
            json_success(Land::detail($player, trim((string)require_param('region')), trim((string)require_param('grid'))));

        case 'web_land_owner':
            $player = AuthEmbed::requireWeb();
            if (!(int)$player['is_admin']) json_error('Not authorized', 403);
            json_success(Land::setOwner(trim((string)require_param('region')), trim((string)require_param('grid')), trim((string)optional_param('username', ''))));

        case 'web_spot_level_up':
            $player = AuthEmbed::requireWeb();
            $spotId = (int)require_param('spot_id');
            $res = PairingAuth::confirmSpotLevelUp((int)$player['id'], $spotId, (bool)$player['is_admin']);
            PairingAuth::pushSpotRefresh($spotId);
            json_success($res);

        case 'web_spot_leaderboard':
            json_success(['spots' => PairingAuth::spotLeaderboard()]);

        // Spot page: opened by clicking a spot in-world (the HUD loads it in
        // its panel) or from My Spots.
        case 'web_spot_detail':
            $player = AuthEmbed::requireWeb();
            json_success(PairingAuth::spotDetail($player, (int)require_param('spot_id')));

        // Spot page settings: any of name / is_active / is_public.
        case 'web_spot_settings':
            $player = AuthEmbed::requireWeb();
            $spotId = (int)require_param('spot_id');
            $data = array_intersect_key($_POST, array_flip(['name', 'is_active', 'is_public', 'min_level']));
            $res = PairingAuth::updateSpotFor($player, $spotId, $data);
            PairingAuth::pushSpotRefresh($spotId);
            json_success($res);

        case 'web_spot_setup':
            json_success(SpotSetup::finish(AuthEmbed::requireWeb(), (int)require_param('spot_id'), $_POST));

        case 'web_spot_restore':
            json_success(SpotSetup::restore(AuthEmbed::requireWeb(), (int)require_param('spot_id'), (int)require_param('old_id')));

        case 'web_spot_new_object':
            json_success(SpotSetup::newObject(AuthEmbed::requireWeb(), (int)require_param('spot_id')));

        case 'web_spot_arrive_here':
            json_success(SpotSetup::arriveHere(AuthEmbed::requireWeb(), (int)require_param('spot_id')));

        case 'web_spot_arrive_at':
            json_success(SpotSetup::arriveAt(AuthEmbed::requireWeb(), (int)require_param('spot_id'),
                (string)optional_param('x', ''), (string)optional_param('y', ''), (string)optional_param('z', '')));

        case 'web_spot_junk_choices':
            json_success(SpotSetup::junkChoices(AuthEmbed::requireWeb(), (int)require_param('spot_id')));

        case 'web_spot_add_junk':
            json_success(SpotSetup::addJunk(AuthEmbed::requireWeb(), (int)require_param('spot_id'),
                (string)require_param('item'), (string)require_param('rarity')));

        case 'web_spot_remove_junk':
            $player = AuthEmbed::requireWeb();
            json_success(PairingAuth::removeJunkItemFor($player, (int)require_param('junk_id')));

        case 'web_spot_rename':
            $player = AuthEmbed::requireWeb();
            $spotId = (int)require_param('spot_id');
            $name   = require_param('name');
            $res = PairingAuth::renameSpot((int)$player['id'], $spotId, $name);
            PairingAuth::pushSpotRefresh($spotId);
            json_success($res);

        case 'web_spot_toggle':
            $player = AuthEmbed::requireWeb();
            $spotId = (int)require_param('spot_id');
            $active = (bool)(int)require_param('active');
            $res = PairingAuth::toggleSpot((int)$player['id'], $spotId, $active);
            PairingAuth::pushSpotRefresh($spotId);
            json_success($res);

        case 'web_spot_delete':
            $player = AuthEmbed::requireWeb();
            $spotId = (int)require_param('spot_id');
            $res = PairingAuth::deleteSpot((int)$player['id'], $spotId);
            PairingAuth::pushSpotRefresh($spotId, true);
            json_success($res);

        case 'web_register':
            $uuid = require_param('uuid');
            $code = require_param('code');
            $username = require_param('username');
            $password = require_param('password');
            $displayName = optional_param('display_name', '');
            // The 6-digit code is the only proof of the avatar: cap guesses
            // per avatar and per address, as web_pair_claim does (audit 44).
            $regKey = 'reg:' . strtolower(trim($uuid));
            Throttle::check($regKey, 10, 30, 15, 'Too many wrong codes. Wait 15 minutes and try again.');
            Throttle::hit($regKey);
            json_success(PairingAuth::webRegister($uuid, $code, $username, $password, $displayName));

        case 'pair_request':
            $uuid = require_param('uuid');
            $gridName = require_param('grid_name');   // required: leaving it out skipped the grid check (audit 41)
            SimOrigin::allow($action, $uuid, (string)$gridName);
            Grid::requireAllowed($gridName);
            // Each request voids the avatar's older codes, so unlimited
            // requests would let anyone keep a player from ever pairing.
            $preqKey = 'preq:' . strtolower(trim($uuid));
            Throttle::check($preqKey, 10, 60, 15, 'Too many pairing requests. Wait a few minutes, then touch the HUD again.');
            Throttle::hit($preqKey);
            json_success(PairingAuth::requestCode($uuid, $gridName));

        case 'pair_status':
            $uuid = strtolower(trim(require_param('uuid')));
            $code = require_param('code');
            // Only the HUD polls this, from its sim, which stamps the owner
            // header. Wrong guesses are counted (in checkStatus) and capped,
            // so a code can't be brute-forced in its 5 minutes.
            $ownerHeader = strtolower(trim((string)($_SERVER['HTTP_X_SECONDLIFE_OWNER_KEY'] ?? '')));
            if ($ownerHeader === '') json_error('not_from_a_sim', 401);
            if ($ownerHeader !== $uuid) json_error('owner_mismatch', 401);
            Throttle::check('pair:' . $uuid, 10, 30, 15, 'Too many wrong pairing codes. Wait 15 minutes, then touch the HUD again.');
            json_success(PairingAuth::checkStatus($uuid, $code));

        case 'web_pair_claim':
            // A code from an avatar on no account returns needs_confirm first;
            // the portal asks "link this avatar?" and repeats with confirm_link=1.
            $player = AuthEmbed::requireWeb();
            $code = require_param('code');
            $deviceName = optional_param('device_name', 'HUD');
            $confirm = optional_param('confirm_link', '0') === '1';
            // Wrong codes are counted in claimCode; guessing a live code
            // could otherwise link someone else's new avatar to you.
            Throttle::check('claim:' . (int)$player['id'], 10, 30, 15, 'Too many wrong codes. Wait 15 minutes and try again.');
            json_success(PairingAuth::claimCode((int)$player['id'], $code, $deviceName, $confirm));

        case 'web_linked_avatars':
            $player = AuthEmbed::requireWeb();
            json_success(['avatars' => PairingAuth::linkedAvatars((int)$player['id'])]);

        case 'web_unlink_avatar':
            $player = AuthEmbed::requireWeb();
            json_success(PairingAuth::unlinkAvatar((int)$player['id'], require_param('avatar_uuid')));

        case 'web_paired_devices':
            $player = AuthEmbed::requireWeb();
            json_success(['devices' => PairingAuth::listDevices((int)$player['id'])]);

        case 'web_set_home_grid':
            $player = AuthEmbed::requireWeb();
            $g = trim(optional_param('grid_name', ''));
            db()->prepare('UPDATE players SET home_grid = :g WHERE id = :pid')
                ->execute([':g' => $g ?: null, ':pid' => (int)$player['id']]);
            json_success(['message' => $g ? 'Home grid set' : 'Home grid cleared']);

        case 'web_pair_attempts':
            $player = AuthEmbed::requireWeb();
            json_success(['attempts' => PairingAuth::listPairAttempts((int)$player['id'])]);

        case 'web_revoke_device':
            $player = AuthEmbed::requireWeb();
            $deviceId = (int)require_param('device_id');
            json_success(PairingAuth::revokeDevice((int)$player['id'], $deviceId));

        // ── Player status (HUD login / refresh) ──
        case 'hud_status':
            $player = PairingAuth::requireHUD($action);
            // HUD script version (HUD_VERSION, "YYYY.MM.DD.NN"); older HUDs don't send it.
            $hudVersion = (string)($_POST['hud_version'] ?? '');
            if (preg_match('/^\d{4}\.\d{2}\.\d{2}\.\d{2}$/', $hudVersion)) {
                db()->prepare('UPDATE hud_tokens SET hud_version = :v WHERE id = :id')
                    ->execute([':v' => $hudVersion, ':id' => (int)$_POST['token_id']]);
            }
            Fridge::settle((int)$player['id']);
            $profile = Player::getProfile((int)$player['id']);
            // Primary pull-based delivery path. For a HUD whose grid denies
            // llRequestURL() this is the ONLY way queued pushes ever arrive,
            // so hand them back inline rather than POSTing.
            //
            // Capped at 4 per response, well under the batch size: OpenSim's
            // llJsonGetValue fails SILENTLY on a large body, and this rides on
            // an already-populated profile. Anything left over comes on the
            // next hud_status rather than risking the whole response parsing
            // as empty.
            $profile['queued_pushes'] = PushQueue::takeForPlayer((int)$player['id'], 4);
            json_success($profile);

        // The sim told the HUD its wearer owns it (SimOwnerCheck.lsl).
        case 'sim_owner':
            $player = PairingAuth::requireHUD($action);
            json_success(Land::claimSim($player, trim((string)require_param('grid_name'))));

        // HUD reports that its grid denied llRequestURL(), so it can never
        // receive a server-initiated push. Delivery becomes pull-only.
        case 'hud_no_http_in':
            $player = PairingAuth::requireHUD($action);
            json_success(PairingAuth::markNoHttpIn((int)($_POST['token_id'] ?? 0),
                (string)($player['display_name'] ?? ''), (string)($_SERVER['HTTP_X_SECONDLIFE_REGION'] ?? '')));

        // ── Cast ──
        case 'cast':
            $player    = PairingAuth::requireHUD($action);
            $spotId    = (int)require_param('spot_id');
            $castPower = (float)require_param('cast_power');
            json_success(Fishing::cast($player, $spotId, $castPower));

        // ── Roll next minute (subsequent bite windows after first 60s) ──
        case 'roll_minute':
            $player  = PairingAuth::requireHUD($action);
            $spotId  = (int)require_param('spot_id');
            $minute  = (int)require_param('minute');
            json_success(Fishing::rollMinute((int)$player['id'], $spotId, $minute));

        // ── Reel in without a fish (the server decides bait loss) ──
        // cast_elapsed and caught_fish are still sent by HUDs and ignored:
        // the cast record has the real start time and knows about catches.
        case 'reel_in':
            $player = PairingAuth::requireHUD($action);
            $broken = (bool)(int)optional_param('line_broken', 0);
            json_success(Fishing::reelIn((int)$player['id'], $broken));

        // ── Confirm catch (after successful fight) ──
        case 'confirm_catch':
            // spot_id and cast_distance are still sent by HUDs and ignored:
            // the catch token's cast record supplies both.
            $player        = PairingAuth::requireHUD($action);
            $catchToken    = require_param('catch_token');
            $fightDuration = (float)optional_param('fight_duration', 0);
            json_success(Fishing::confirmCatch($player, $catchToken, $fightDuration));

        // ── Line: list for player (tackle page) ──
        case 'list_lines':
        case 'web_list_lines':
            if ($action === 'web_list_lines') $player = AuthEmbed::requireWeb();
            else $player = PairingAuth::requireHUD($action);
            json_success(['lines' => Line::listForPlayer((int)$player['id'])]);

        // ── Line: equip ──
        case 'line_equip':
        case 'web_line_equip':
            if ($action === 'web_line_equip') $player = AuthEmbed::requireWeb();
            else $player = PairingAuth::requireHUD($action);
            $lineId = (int)require_param('line_id');
            $result = Line::equip((int)$player['id'], $lineId);
            if ($action === 'web_line_equip') PairingAuth::pushEquipUpdate((int)$player['id']);
            json_success($result);

        // ── Line: buy ──
        case 'line_buy':
        case 'web_line_buy':
            if ($action === 'web_line_buy') $player = AuthEmbed::requireWeb();
            else $player = PairingAuth::requireHUD($action);
            $lineId = (int)require_param('line_id');
            $result = Line::buy((int)$player['id'], $lineId);
            if ($action === 'web_line_buy') PairingAuth::pushEquipUpdate((int)$player['id']);
            json_success($result);

        // ── Rod gallery (cosmetic only, no auth needed) ──
        case 'list_rods':
            $rods = db()->query('
                SELECT id, name, tier, description, cost AS cost_points, min_level
                FROM rod_types ORDER BY min_level ASC, id ASC
            ')->fetchAll();
            json_success(['rods' => $rods]);

        // ── Bait: get inventory (for HUD equip menu) ──
        case 'bait_inventory':
            $player = PairingAuth::requireHUD($action);
            json_success(['bait' => Bait::getInventory((int)$player['id'])]);

        // ── Bait: equip ──
        case 'bait_equip':
            $player = PairingAuth::requireHUD($action);
            $baitId = (int)require_param('bait_id');
            json_success(Bait::equip((int)$player['id'], $baitId));

        // ── Bait: cut fish into bait ──
        case 'bait_cut_fish':
            $player     = PairingAuth::requireHUD($action);
            Crafting::refuseOldTable();
            $fishId     = (int)require_param('fish_id');
            json_success(Bait::cutFishIntoBait((int)$player['id'], $fishId));

        // ── Rod: equip ──
        case 'rod_equip':
            $player = PairingAuth::requireHUD($action);
            $rodId  = (int)require_param('rod_id');
            $rod    = Player::equipRod((int)$player['id'], $rodId);
            json_success(['rod' => $rod, 'message' => "Equipped {$rod['name']}"]);

        // ── Fish: sell specific fish ──
        case 'fish_sell':
            $player  = PairingAuth::requireHUD($action);
            $fishIds = json_decode(require_param('fish_ids'), true);
            if (!is_array($fishIds) || empty($fishIds)) json_error('Provide fish_ids as JSON array');
            json_success(FishInventory::sellFish((int)$player['id'], $fishIds));

        // ── Fish: sell all of a rarity ──
        case 'fish_sell_rarity':
            $player   = PairingAuth::requireHUD($action);
            $rarityId = (int)require_param('rarity_id');
            json_success(FishInventory::sellByRarity((int)$player['id'], $rarityId));

        // ── Fish: sell all of a species ──
        case 'fish_sell_species':
            $player    = PairingAuth::requireHUD($action);
            $speciesId = (int)require_param('species_id');
            json_success(FishInventory::sellBySpecies((int)$player['id'], $speciesId));

        // ── Fish: request physical copy ──
        case 'fish_trophy':
            $player = PairingAuth::requireHUD($action);
            $fishId = (int)require_param('fish_id');
            json_success(FishInventory::requestPhysicalCopy((int)$player['id'], $fishId));

        // ── A fish was put on its owner's trophy board ──
        case 'trophy_hang':
            $player = PairingAuth::requireHUD($action);
            json_success(Trophy::hang((int)$player['id'], (int)require_param('fish_id')));

        // ── Fish: get inventory grouped (for HUD) ──
        case 'fish_inventory_grouped':
            $player = PairingAuth::requireHUD($action);
            json_success(['fish' => FishInventory::getGrouped((int)$player['id'])]);

        // ── Quest: get available ──
        case 'quest_available':
            $player = PairingAuth::requireHUD($action);
            json_success(['quests' => Quest::getAvailable((int)$player['id'], (int)$player['level'])]);

        // ── Quest: get active ──
        case 'quest_active':
            $player = PairingAuth::requireHUD($action);
            json_success(['quests' => Quest::getActive((int)$player['id'])]);

        // ── Quest: accept ──
        case 'quest_accept':
            $player  = PairingAuth::requireHUD($action);
            $questId = (int)require_param('quest_id');
            json_success(Quest::accept((int)$player['id'], $questId, (int)$player['level']));

        // ── Quest: turn in fish ──
        case 'quest_turnin':
            $player        = PairingAuth::requireHUD($action);
            $playerQuestId = (int)require_param('player_quest_id');
            $reqId         = (int)require_param('requirement_id');
            $fishIds       = json_decode(require_param('fish_ids'), true);
            if (!is_array($fishIds)) json_error('Provide fish_ids as JSON array');
            json_success(Quest::turnInFish((int)$player['id'], $playerQuestId, $reqId, $fishIds));

        // ── Quest: abandon ──
        case 'quest_abandon':
            $player        = PairingAuth::requireHUD($action);
            $playerQuestId = (int)require_param('player_quest_id');
            json_success(Quest::abandon((int)$player['id'], $playerQuestId));

        // ── Shop: list items ──
        case 'shop_items':
            $player = PairingAuth::requireHUD($action);
            json_success(Shop::getItems((int)$player['level']));

        // ── Shop: buy bait ──
        case 'shop_buy_bait':
            $player  = PairingAuth::requireHUD($action);
            $baitId  = (int)require_param('bait_id');
            $bundles = (int)optional_param('bundles', 1);
            json_success(Shop::buyBait((int)$player['id'], $baitId, $bundles));

        // ── Shop: buy rod ──
        case 'shop_buy_rod':
            $player = PairingAuth::requireHUD($action);
            $rodId  = (int)require_param('rod_id');
            json_success(Shop::buyRod((int)$player['id'], $rodId, (int)$player['level']));

        // ── Leaderboards (no auth needed) ──
        case 'leaderboard':
            $metric     = optional_param('metric', 'weight');
            $scope      = optional_param('scope', 'world');
            $scopeValue = optional_param('scope_value', null);
            $waterType  = optional_param('water_type', null);
            $spotId     = optional_param('spot_id', null);
            $waterTypeId = null;
            if ($waterType) {
                $stmt = db()->prepare('SELECT id FROM water_types WHERE name = :n');
                $stmt->execute([':n' => $waterType]);
                $waterTypeId = $stmt->fetchColumn() ?: null;
            }
            $limit = (int)optional_param('limit', 10);
            if ($limit < 1) $limit = 1;
            if ($limit > 25) $limit = 25;
            json_success([
                'leaderboard' => Leaderboard::get($metric, $scope, $scopeValue, $waterTypeId ? (int)$waterTypeId : null, $limit, $spotId ? (int)$spotId : null,
                                                  (string)optional_param('grid_name', '') ?: null),
                'metric' => $metric,
                'scope' => $scope,
                'water_type' => $waterType,
                'spot_id' => $spotId,
            ]);

        case 'leaderboard_biggest':
            $speciesId = optional_param('species_id', null, 'POST') ?? optional_param('species_id', null, 'GET');
            json_success(['leaderboard' => Leaderboard::biggestFish($speciesId ? (int)$speciesId : null)]);

        case 'leaderboard_catches':
            $period = optional_param('period', 'alltime', 'POST') ?? optional_param('period', 'alltime', 'GET');
            json_success(['leaderboard' => Leaderboard::mostCatches($period)]);

        case 'leaderboard_points':
            json_success(['leaderboard' => Leaderboard::mostPoints()]);

        case 'leaderboard_rarest':
            json_success(['leaderboard' => Leaderboard::rarestCatchers()]);


        // ════════════════════════════════════════════════
        // WEB PORTAL ENDPOINTS (session cookie auth)
        // ════════════════════════════════════════════════

        // ── Web: login ──
        case 'web_login':
            $username = require_param('username');
            $password = require_param('password');
            json_success(Auth::webLogin($username, $password));

        // ── Web: logout ──
        case 'web_logout':
            Auth::webLogout();
            json_success(['message' => 'Logged out']);

        // ── Web: dashboard ──
        case 'web_dashboard':
            $player = AuthEmbed::requireWeb();
            json_success(Player::getProfile((int)$player['id']) + ['markets' => Market::availableTo($player), 'crafting' => Crafting::availableTo($player), 'gathering' => Gathering::availableTo($player)]);

        // ── Web: full fish inventory (paginated) ──
        case 'web_fish_inventory':
            $player = AuthEmbed::requireWeb();
            $sort   = optional_param('sort', 'caught_at');
            $order  = optional_param('order', 'DESC');
            $limit  = (int)optional_param('limit', 50);
            $offset = (int)optional_param('offset', 0);
            json_success(FishInventory::getHeld((int)$player['id'], $sort, $order, $limit, $offset));

        // ── Web: catch log ──
        case 'web_catch_log':
            $player = AuthEmbed::requireWeb();
            $limit  = (int)optional_param('limit', 50);
            $offset = (int)optional_param('offset', 0);
            json_success(['log' => FishInventory::getCatchLog((int)$player['id'], $limit, $offset)]);

        // ── Web: fish collection / journal ──
        case 'web_collection':
            $player = AuthEmbed::requireWeb();
            json_success(FishInventory::getCollection((int)$player['id'])
                       + ['journal' => FishJournal::overview((int)$player['id'])]);

        // One fish's page. Says only what this player has found out.
        case 'web_fish_detail':
            $player = AuthEmbed::requireWeb();
            json_success(['fish' => FishJournal::detail((int)$player['id'], (int)require_param('fish_id'))]);

        // The daily tip: who I could tell something, and telling them (Lore.php).
        case 'web_tip_people':
            json_success(Lore::tipFor(AuthEmbed::requireWeb()));
        case 'web_tip_give':
            $player = AuthEmbed::requireWeb();
            json_success(['told' => Lore::giveTip($player, (int)require_param('player_id'))]);

        // ── Web: bait inventory ──
        case 'web_bait_inventory':
            $player = AuthEmbed::requireWeb();
            json_success(['bait' => Bait::getInventory((int)$player['id'])]);

        // ── Web: equip bait from web ──
        case 'web_bait_equip':
            $player = AuthEmbed::requireWeb();
            $baitId = (int)require_param('bait_id');
            $result = Bait::equip((int)$player['id'], $baitId);
            PairingAuth::pushEquipUpdate((int)$player['id']);
            json_success($result);

        // ── Web: sell fish ──
        case 'web_fish_sell':
            $player  = AuthEmbed::requireWeb();
            $fishIds = json_decode(require_param('fish_ids'), true);
            if (!is_array($fishIds)) json_error('Provide fish_ids as JSON array');
            $result = FishInventory::sellFish((int)$player['id'], $fishIds);
            PairingAuth::pushEquipUpdate((int)$player['id']);
            json_success($result);

        // ── Web: sell by rarity ──
        case 'web_fish_sell_rarity':
            $player   = AuthEmbed::requireWeb();
            $rarityId = (int)require_param('rarity_id');
            $result = FishInventory::sellByRarity((int)$player['id'], $rarityId);
            PairingAuth::pushEquipUpdate((int)$player['id']);
            json_success($result);

        // ── Web: quest log ──
        // The whole Quests page. 'paid' = rewards that were still waiting.
        case 'web_quests':
            $player = AuthEmbed::requireWeb();
            $paid = Quest::settle((int)$player['id']);
            json_success(Quest::overview((int)$player['id'], (int)$player['level']) + ['paid' => $paid]);

        case 'web_quest_active':
            $player = AuthEmbed::requireWeb();
            $paid = Quest::settle((int)$player['id']);
            json_success(['quests' => Quest::getActive((int)$player['id']), 'paid' => $paid]);

        case 'web_quest_available':
            $player = AuthEmbed::requireWeb();
            json_success(['quests' => Quest::getAvailable((int)$player['id'], (int)$player['level'])]);

        case 'web_quest_completed':
            $player = AuthEmbed::requireWeb();
            json_success(['quests' => Quest::getCompleted((int)$player['id'])]);

        case 'web_quest_accept':
            $player  = AuthEmbed::requireWeb();
            $questId = (int)require_param('quest_id');
            json_success(Quest::accept((int)$player['id'], $questId, (int)$player['level']));

        case 'web_quest_turnin':
            $player        = AuthEmbed::requireWeb();
            $playerQuestId = (int)require_param('player_quest_id');
            $reqId         = (int)require_param('requirement_id');
            $fishIds       = json_decode(require_param('fish_ids'), true);
            json_success(Quest::turnInFish((int)$player['id'], $playerQuestId, $reqId, $fishIds));

        case 'web_quest_abandon':
            $player        = AuthEmbed::requireWeb();
            $playerQuestId = (int)require_param('player_quest_id');
            json_success(Quest::abandon((int)$player['id'], $playerQuestId));

        case 'web_quest_claim':
            $player        = AuthEmbed::requireWeb();
            $playerQuestId = (int)require_param('player_quest_id');
            $result = Quest::claimRewards((int)$player['id'], $playerQuestId);
            PairingAuth::pushEquipUpdate((int)$player['id']);
            json_success($result);

        // ── Web: shop ──
        case 'web_shop':
            $player = AuthEmbed::requireWeb();
            json_success(Shop::getItems((int)$player['level']));

        case 'web_shop_buy_bait':
            // Same rules as the HUD's shop_buy_bait, daily limit included (Shop::buyBait).
            $player  = AuthEmbed::requireWeb();
            $baitId  = (int)require_param('bait_id');
            $bundles = (int)optional_param('bundles', 1);
            json_success(Shop::buyBait((int)$player['id'], $baitId, $bundles));

        case 'web_shop_buy_rod':
            $player = AuthEmbed::requireWeb();
            $rodId  = (int)require_param('rod_id');
            json_success(Shop::buyRod((int)$player['id'], $rodId, (int)$player['level']));

        // ── Web: owned rods ──
        case 'web_rods':
            $player = AuthEmbed::requireWeb();
            $equipped = (int)$player['equipped_rod_id'];
            $rods = Shop::getOwnedRods((int)$player['id']);
            foreach ($rods as &$r) $r['is_equipped'] = ((int)$r['id'] === $equipped);
            json_success(['rods' => $rods]);

        case 'web_rod_equip':
            $player = AuthEmbed::requireWeb();
            $rodId  = (int)require_param('rod_id');
            $rod    = Player::equipRod((int)$player['id'], $rodId);
            json_success(['rod' => $rod]);

        // ── Web: player titles ──
        case 'web_titles':
            $player = AuthEmbed::requireWeb();
            $stmt = db()->prepare('SELECT * FROM player_titles WHERE player_id = :pid ORDER BY earned_at DESC');
            $stmt->execute([':pid' => $player['id']]);
            json_success(['titles' => $stmt->fetchAll()]);

        case 'web_title_activate':
            $player  = AuthEmbed::requireWeb();
            $titleId = (int)require_param('title_id');
            // Deactivate all, activate chosen
            db()->prepare('UPDATE player_titles SET is_active = 0 WHERE player_id = :pid')
                ->execute([':pid' => $player['id']]);
            db()->prepare('UPDATE player_titles SET is_active = 1 WHERE id = :id AND player_id = :pid')
                ->execute([':id' => $titleId, ':pid' => $player['id']]);
            json_success(['message' => 'Title updated']);

        // ── Web: change password ──
        case 'web_change_password':
            $player  = AuthEmbed::requireWeb();
            $newPass = require_param('new_password');
            $sid = (string)($_COOKIE['fishing_session'] ?? '');
            $rec = db()->prepare('SELECT 1 FROM web_sessions WHERE id = :id AND player_id = :pid AND recovery_until > UTC_TIMESTAMP()');
            $rec->execute([':id' => $sid, ':pid' => $player['id']]);
            $recovery = (bool)$rec->fetchColumn();
            if (!$recovery) {
                $current = require_param('current_password');
                if (!password_verify($current, $player['password_hash'])) {
                    json_error('Current password incorrect');
                }
            }
            if (strlen($newPass) < 6) json_error('New password must be at least 6 characters');
            $hash = password_hash($newPass, PASSWORD_BCRYPT, ['cost' => 12]);
            db()->prepare('UPDATE players SET password_hash = :h WHERE id = :id')
                ->execute([':h' => $hash, ':id' => $player['id']]);
            // A new password ends every other session, and recovery mode.
            db()->prepare('DELETE FROM web_sessions WHERE player_id = :pid AND id <> :id')
                ->execute([':pid' => $player['id'], ':id' => $sid]);
            db()->prepare('UPDATE web_sessions SET recovery_until = NULL WHERE id = :id')->execute([':id' => $sid]);
            json_success(['message' => 'Password changed']);

        case 'web_recovery_mode':
            $player = AuthEmbed::requireWeb();
            $rec = db()->prepare('SELECT recovery_until FROM web_sessions WHERE id = :id AND player_id = :pid AND recovery_until > UTC_TIMESTAMP()');
            $rec->execute([':id' => (string)($_COOKIE['fishing_session'] ?? ''), ':pid' => $player['id']]);
            json_success(['recovery_until' => $rec->fetchColumn() ?: null]);


        // ════════════════════════════════════════════════
        // ADMIN ENDPOINTS
        // ════════════════════════════════════════════════

        case 'admin_announce':
            $player = AuthEmbed::requireWeb();
            Auth::requireAdmin($player);
            $message  = require_param('message');
            $priority = optional_param('priority', 'normal');
            $expires  = optional_param('expires_at');
            $stmt = db()->prepare('
                INSERT INTO announcements (message, priority, expires_at, created_by)
                VALUES (:msg, :pri, :exp, :by)
            ');
            $stmt->execute([':msg' => $message, ':pri' => $priority, ':exp' => $expires, ':by' => $player['id']]);
            json_success(['message' => 'Announcement posted']);

        case 'admin_event_toggle':
            $player = AuthEmbed::requireWeb();
            Auth::requireAdmin($player);
            $eventKey = require_param('event_key');
            $active   = (int)require_param('active');
            $stmt = db()->prepare('UPDATE world_events SET is_active = :a WHERE event_key = :ek');
            $stmt->execute([':a' => $active, ':ek' => $eventKey]);
            json_success(['message' => "Event {$eventKey} " . ($active ? 'activated' : 'deactivated')]);

        case 'admin_grant_points':
            $player = AuthEmbed::requireWeb();
            Auth::requireAdmin($player);
            $targetUuid = require_param('target_uuid');
            $amount     = (int)require_param('amount');
            $target     = Auth::getPlayerByUUID($targetUuid);
            if (!$target) json_error('Player not found');
            $newBal = Player::addPoints((int)$target['id'], $amount);
            json_success(['message' => "Granted {$amount} points", 'new_balance' => $newBal]);

        case 'admin_players':
            $player = AuthEmbed::requireWeb();
            Auth::requireAdmin($player);
            $stmt = db()->prepare('
                SELECT p.id, p.uuid, p.username, p.display_name, p.level, p.xp, p.fishing_points,
                       p.total_casts, p.total_catches, p.created_at, p.last_fished,
                       (SELECT COUNT(*) FROM hud_exclusion_triggers
                        WHERE player_id = p.id) AS exclusion_triggers
                FROM players p
                ORDER BY p.last_fished DESC
            ');
            $stmt->execute();
            json_success(['players' => $stmt->fetchAll()]);

        case 'admin_player_exclusions':
            $player = AuthEmbed::requireWeb();
            Auth::requireAdmin($player);
            $pid = (int)require_param('player_id');
            json_success(PairingAuth::getExclusionStats($pid));

        // ── Check announcements (HUD polls this) ──
        case 'announcements':
            $stmt = db()->prepare('
                SELECT message, priority FROM announcements
                WHERE is_active = 1
                  AND starts_at <= UTC_TIMESTAMP() AND (expires_at IS NULL OR expires_at > UTC_TIMESTAMP())
                ORDER BY priority DESC, id DESC LIMIT 5
            ');
            $stmt->execute();
            json_success(['announcements' => $stmt->fetchAll()]);


        // ════════════════════════════════════════════════
        // ADMIN ENDPOINTS
        // ════════════════════════════════════════════════

        // ── FAQ & Help (public + admin) ──
        case 'get_faq':
            json_success(['faqs' => FAQ::getAll()]);

        case 'submit_question':
            $pid = null; $pname = null;
            try { $p = AuthEmbed::requireWeb(); $pid = (int)$p['id']; $pname = $p['display_name'] ?? $p['username'] ?? null; } catch (\Throwable $e) {}
            $q = require_param('question');
            $qKey = 'question:' . ($pid ?: 'anon');
            Throttle::check($qKey, 5, 10, 60, 'You have sent several questions already. Please wait for an answer.');
            Throttle::hit($qKey);
            json_success(FAQ::submitQuestion($pid, $pname, mb_substr($q, 0, 2000)));

        case 'admin_list_questions':
            Admin::requireAdmin();
            json_success(FAQ::listQuestions(optional_param('status', 'all')));

        case 'admin_reply_question':
            Admin::requireAdmin();
            json_success(FAQ::replyQuestion((int)require_param('question_id'), require_param('reply')));

        case 'admin_dismiss_question':
            Admin::requireAdmin();
            json_success(FAQ::dismissQuestion((int)require_param('question_id')));

        case 'admin_list_faq':
            Admin::requireAdmin();
            json_success(FAQ::listAllFAQ());

        case 'admin_create_faq':
            Admin::requireAdmin();
            json_success(FAQ::createFAQ(require_param('question'), require_param('answer'), optional_param('category', 'general')));

        case 'admin_update_faq':
            Admin::requireAdmin();
            json_success(FAQ::updateFAQ((int)require_param('faq_id'), $_POST));

        case 'admin_delete_faq':
            Admin::requireAdmin();
            json_success(FAQ::deleteFAQ((int)require_param('faq_id')));

        case 'admin_stats':
            Admin::requireAdmin();
            $stats = Admin::globalStats();
            // Queue depth is the signal that pushes are failing to land —
            // a growing backlog means HUDs or spots are unreachable.
            $stats['push_queue'] = PushQueue::stats();
            $stats['unread_alerts'] = AdminAlerts::unreadCount();
            json_success($stats);

        case 'admin_list_players':
            Admin::requireAdmin();
            $search = optional_param('search', '');
            $limit  = (int)optional_param('limit', 50);
            $offset = (int)optional_param('offset', 0);
            json_success(Admin::listPlayers($search, $limit, $offset));

        case 'admin_get_player':
            Admin::requireAdmin();
            $pid = (int)require_param('player_id');
            json_success(Admin::getPlayer($pid));

        case 'admin_find_account':
            Admin::requireAdmin();
            json_success(Admin::findAccount(require_param('query')));

        case 'admin_unlink_avatar':
            Admin::requireAdmin();
            json_success(PairingAuth::unlinkAvatar((int)require_param('player_id'), require_param('avatar_uuid')));

        case 'admin_update_player':
            Admin::requireAdmin();
            $pid = (int)require_param('player_id');
            json_success(Admin::updatePlayer($pid, $_POST));

        case 'admin_grant_bait':
            Admin::requireAdmin();
            $pid = (int)require_param('player_id');
            $bid = (int)require_param('bait_id');
            $qty = (int)require_param('quantity');
            json_success(Admin::grantBait($pid, $bid, $qty));

        case 'admin_grant_line':
            Admin::requireAdmin();
            $pid = (int)require_param('player_id');
            $lid = (int)require_param('line_id');
            json_success(Admin::grantLine($pid, $lid));

        case 'admin_list_spots':
            Admin::requireAdmin();
            $search = optional_param('search', '');
            $view = optional_param('view', 'active');
            json_success(Admin::listSpots($search, $view));

        case 'admin_unarchive_spot':
            Admin::requireAdmin();
            $spotId = (int)require_param('spot_id');
            json_success(Admin::unarchiveSpot($spotId));

        case 'admin_update_spot':
            Admin::requireAdmin();
            $sid = (int)require_param('spot_id');
            json_success(Admin::updateSpot($sid, $_POST));

        case 'admin_delete_spot':
            Admin::requireAdmin();
            $sid = (int)require_param('spot_id');
            json_success(Admin::deleteSpot($sid));

        case 'admin_list_fish':
            Admin::requireAdmin();
            json_success(Admin::listFishSpecies());

        case 'admin_update_fish':
            Admin::requireAdmin();
            $fid = (int)require_param('fish_id');
            json_success(Admin::updateFish($fid, $_POST));

        case 'admin_list_lines':
            Admin::requireAdmin();
            json_success(Admin::listLineTypes());

        case 'admin_update_line':
            Admin::requireAdmin();
            $lid = (int)require_param('line_id');
            json_success(Admin::updateLine($lid, $_POST));

        case 'admin_list_bait':
            Admin::requireAdmin();
            json_success(Admin::listBaitTypes());

        case 'admin_update_bait':
            Admin::requireAdmin();
            $bid = (int)require_param('bait_id');
            json_success(Admin::updateBait($bid, $_POST));

        case 'admin_bait_affinity':
            Admin::requireAdmin();
            $fid = (int)require_param('fish_id');
            json_success(Admin::listBaitAffinity($fid));

        case 'admin_set_affinity':
            Admin::requireAdmin();
            $fid = (int)require_param('fish_id');
            $bid = (int)require_param('bait_id');
            $aff = (float)require_param('affinity');
            json_success(Admin::setBaitAffinity($fid, $bid, $aff));

        case 'admin_list_announcements':
            Admin::requireAdmin();
            json_success(Admin::listAnnouncements());

        case 'admin_create_announcement':
            $admin = Admin::requireAdmin();
            $title = require_param('title');
            $body  = require_param('body');
            $pri   = optional_param('priority', 'info');
            $exp   = optional_param('expires_at', null);
            json_success(Admin::createAnnouncement((int)$admin['id'], $title, $body, $pri, $exp));

        case 'admin_toggle_announcement':
            Admin::requireAdmin();
            $aid = (int)require_param('announcement_id');
            $act = (bool)(int)require_param('active');
            json_success(Admin::toggleAnnouncement($aid, $act));

        case 'admin_delete_announcement':
            Admin::requireAdmin();
            $aid = (int)require_param('announcement_id');
            json_success(Admin::deleteAnnouncement($aid));

        // ── Butchering (UUID auth from in-world table) ──
        case 'butcher_list':
        case 'web_butcher_list':
            Crafting::refuseOldTable();
            $uuid = optional_param('uuid', null);
            if ($uuid) {
                $stmt = db()->prepare('SELECT * FROM players WHERE id = (SELECT pu.player_id FROM player_uuids pu WHERE pu.uuid = :u)');
                $stmt->execute([':u' => $uuid]);
                $player = $stmt->fetch();
                if (!$player) json_error('Player not found');
            } else {
                $player = AuthEmbed::requireWeb();
            }
            json_success(Butcher::listFish((int)$player['id']));

        case 'butcher_fish':
        case 'web_butcher_fish':
            Crafting::refuseOldTable();
            $uuid = optional_param('uuid', null);
            if ($uuid) {
                $stmt = db()->prepare('SELECT * FROM players WHERE id = (SELECT pu.player_id FROM player_uuids pu WHERE pu.uuid = :u)');
                $stmt->execute([':u' => $uuid]);
                $player = $stmt->fetch();
                if (!$player) json_error('Player not found');
            } else {
                $player = AuthEmbed::requireWeb();
            }
            $fishId = (int)require_param('player_fish_id');
            json_success(Butcher::butcher((int)$player['id'], $fishId));

        // ── Tournaments ──
        case 'tournament_leaderboard':
            $tid = (int)require_param('tournament_id');
            json_success(Tournament::getLeaderboard($tid));

        case 'tournament_list':
            json_success(Tournament::listAll());

        case 'admin_tournament_create':
            $admin = Admin::requireAdmin();
            $_POST['admin_id'] = (int)$admin['id'];
            json_success(Tournament::create($_POST));

        case 'admin_tournament_end':
            Admin::requireAdmin();
            json_success(Tournament::endTournament((int)require_param('tournament_id')));

        case 'admin_tournament_delete':
            Admin::requireAdmin();
            json_success(Tournament::deleteTournament((int)require_param('tournament_id')));

        // ── Admin: gather points ──
        case 'admin_list_gather':
            Admin::requireAdmin();
            json_success(GatherPoint::listAll(optional_param('search', '')));

        case 'admin_update_gather':
            Admin::requireAdmin();
            $gid = (int)require_param('point_id');
            json_success(GatherPoint::adminUpdate($gid, $_POST));

        case 'admin_delete_gather':
            Admin::requireAdmin();
            $gid = (int)require_param('point_id');
            json_success(GatherPoint::adminDelete($gid));

        case 'admin_refill_gather':
            Admin::requireAdmin();
            $gid = (int)require_param('point_id');
            json_success(GatherPoint::adminRefill($gid));

        // ── Buff system ──
        case 'buff_items':
            json_success(Buff::listItems());

        case 'buff_inventory':
            $uuid = require_param('uuid');
            $stmt = db()->prepare('SELECT id FROM players WHERE id = (SELECT pu.player_id FROM player_uuids pu WHERE pu.uuid = :u)');
            $stmt->execute([':u' => $uuid]);
            $p = $stmt->fetch();
            if (!$p) json_error('Player not found');
            json_success(Buff::playerInventory((int)$p['id']));

        case 'buff_spot_status':
            $spotId = (int)require_param('spot_id');
            json_success(Buff::getSpotBuffs($spotId));

        case 'buff_activate':
            $uuid = require_param('uuid');
            $spotId = (int)require_param('spot_id');
            $buffItemId = (int)require_param('buff_item_id');
            $stmt = db()->prepare('SELECT id FROM players WHERE id = (SELECT pu.player_id FROM player_uuids pu WHERE pu.uuid = :u)');
            $stmt->execute([':u' => $uuid]);
            $p = $stmt->fetch();
            if (!$p) json_error('Player not found');
            json_success(Buff::activate((int)$p['id'], $spotId, $buffItemId));

        case 'buff_buy':
            $uuid = require_param('uuid');
            $buffItemId = (int)require_param('buff_item_id');
            $stmt = db()->prepare('SELECT id FROM players WHERE id = (SELECT pu.player_id FROM player_uuids pu WHERE pu.uuid = :u)');
            $stmt->execute([':u' => $uuid]);
            $p = $stmt->fetch();
            if (!$p) json_error('Player not found');
            json_success(Buff::buyFromShop((int)$p['id'], $buffItemId));

        case 'web_buff_inventory':
            $player = AuthEmbed::requireWeb();
            json_success(Buff::playerInventory((int)$player['id']));

        case 'web_buff_activate':
            $player = AuthEmbed::requireWeb();
            $spotId = (int)require_param('spot_id');
            $buffItemId = (int)require_param('buff_item_id');
            json_success(Buff::activate((int)$player['id'], $spotId, $buffItemId));

        case 'web_buff_buy':
            $player = AuthEmbed::requireWeb();
            $buffItemId = (int)require_param('buff_item_id');
            json_success(Buff::buyFromShop((int)$player['id'], $buffItemId));

        // ── Crafting (at butcher table) ──
        case 'craft_recipes':
            Crafting::refuseOldTable();
            $uuid = require_param('uuid');
            $stmt = db()->prepare('SELECT level FROM players WHERE id = (SELECT pu.player_id FROM player_uuids pu WHERE pu.uuid = :u)');
            $stmt->execute([':u' => $uuid]);
            $p = $stmt->fetch();
            if (!$p) json_error('Player not found');
            json_success(Buff::getCraftingRecipes((int)$p['level']));

        case 'craft_item':
            Crafting::refuseOldTable();
            $uuid = require_param('uuid');
            $buffType = require_param('buff_type');
            $stmt = db()->prepare('SELECT id FROM players WHERE id = (SELECT pu.player_id FROM player_uuids pu WHERE pu.uuid = :u)');
            $stmt->execute([':u' => $uuid]);
            $p = $stmt->fetch();
            if (!$p) json_error('Player not found');
            json_success(Buff::craft((int)$p['id'], $buffType));

        case 'admin_buff_grant':
            Admin::requireAdmin();
            $playerId = (int)require_param('player_id');
            $buffItemId = (int)require_param('buff_item_id');
            $qty = (int)optional_param('quantity', 1);
            json_success(Buff::adminGrant($playerId, $buffItemId, $qty));

        // ── Prim callback registration ──
        case 'register_prim_callback':
            $primUuid = require_param('prim_uuid');
            $primType = require_param('prim_type');
            $callbackUrl = require_param('callback_url');
            $refId = isset($_POST['ref_id']) ? (int)$_POST['ref_id'] : null;
            $regionName = optional_param('region_name', '');
            $gridName = optional_param('grid_name', '');
            json_success(PrimCallback::register($primUuid, $primType, $callbackUrl, $refId, $regionName, $gridName));

        // What FishingSpot.lsl actually sends (since May 2026; the server
        // never had it, so no spot was ever registered for pushes).
        case 'register_spot_callback':
            $registered = PrimCallback::register(
                require_param('prim_uuid'), 'fishing_spot', require_param('callback_url'),
                (int)require_param('spot_id'), optional_param('region', ''), optional_param('grid_name', ''));
            Land::reportParcel(require_param('prim_uuid'), $_POST);
            json_success($registered);

        case 'unregister_prim_callback':
            $primUuid = require_param('prim_uuid');
            json_success(PrimCallback::unregister($primUuid));

        case 'prim_heartbeat':
            $primUuid = require_param('prim_uuid');
            PrimCallback::heartbeat($primUuid);
            Land::reportParcel($primUuid, $_POST);
            // Opportunistic cleanup: ~5% chance per heartbeat, this prevents
            // every heartbeat from doing a sweep but keeps the table tidy.
            if (mt_rand(1, 20) === 1) {
                PrimCallback::cleanupStale();
                PushQueue::sweep();
                Buff::expireDue();   // every spot hears about its own expired buffs
            }
            json_success(['ok' => true]);

        // ── Tutorial ──
        case 'hud_tutorial_state':
            $auth = PairingAuth::requireHUD('hud_tutorial_state');
            json_success(Tutorial::getState((int)$auth['id']));

        case 'hud_tutorial_set_step':
            $auth = PairingAuth::requireHUD('hud_tutorial_set_step');
            $step = (int)require_param('step');
            Tutorial::setStep((int)$auth['id'], $step);
            json_success(['ok' => true, 'step' => $step]);

        case 'hud_tutorial_complete':
            $auth = PairingAuth::requireHUD('hud_tutorial_complete');
            Tutorial::complete((int)$auth['id']);
            json_success(['ok' => true]);

        case 'web_tutorial_restart':
            $player = AuthEmbed::requireWeb();
            Tutorial::restart((int)$player['id']);
            // Push event to HUD if connected
            Tutorial::pushEvent((int)$player['id'], 'tutorial_restart');
            json_success(['ok' => true, 'message' => 'The guide is starting on your HUD.']);

        // ── Trophy / Saved Fish ──
        case 'web_trophy_save':
            $player = AuthEmbed::requireWeb();
            $fishId = (int)require_param('fish_id');
            $note = optional_param('note', '');
            json_success(Trophy::saveFish((int)$player['id'], $fishId, $note));

        case 'web_fish_spawn':
            $player = AuthEmbed::requireWeb();
            json_success(Trophy::spawn((int)$player['id'], (int)require_param('fish_id')));

        case 'web_trophy_return':
            $player = AuthEmbed::requireWeb();
            $savedId = (int)require_param('saved_id');
            json_success(Trophy::returnToInventory((int)$player['id'], $savedId));

        case 'web_trophy_note':
            $player = AuthEmbed::requireWeb();
            $savedId = (int)require_param('saved_id');
            $note = optional_param('note', '');
            json_success(Trophy::updateNote((int)$player['id'], $savedId, $note));

        case 'web_trophy_list':
            $player = AuthEmbed::requireWeb();
            json_success(Trophy::getSaved((int)$player['id']));

        case 'trophy_for_plaque':
            $uuid = require_param('uuid');
            $stmt = db()->prepare('SELECT id FROM players WHERE id = (SELECT pu.player_id FROM player_uuids pu WHERE pu.uuid = :u)');
            $stmt->execute([':u' => $uuid]);
            $p = $stmt->fetch();
            if (!$p) json_error('Player not found');
            json_success(Trophy::getForPlaque((int)$p['id']));

        // ── Player Markets (includes/Market.php, docs/MARKET.md) ──
        case 'market_register':
            $gridName = require_param('grid_name');
            SimOrigin::allow($action, (string)($_SERVER['HTTP_X_SECONDLIFE_OWNER_KEY'] ?? ''), $gridName);
            Grid::requireApproved($gridName, 'Trading');
            json_success(Market::registerPrim($gridName, $_POST));

        case 'market_shopfront':
            json_success(Market::shopfront((int)require_param('market_id'), require_param('key')));

        case 'market_visit':
            $player = PairingAuth::requireHUD($action);
            $gridName = require_param('grid_name');
            SimOrigin::allow($action, (string)$player['uuid'], $gridName);
            json_success(Market::visit($player, (int)require_param('market_id'), $gridName));

        case 'web_market_mine':
        case 'web_market_save':
        case 'web_market_add':
        case 'web_market_price':
        case 'web_market_remove':
        case 'web_market_directory':
        case 'web_market_view':
        case 'web_market_buy':
            $player = AuthEmbed::requireWeb();
            Market::requireAccess($player);
            if ($action === 'web_market_mine') json_success(Market::mine($player));
            if ($action === 'web_market_save') {
                $open = optional_param('is_open');
                json_success(Market::save($player, optional_param('name'), $open === null ? null : $open === '1'));
            }
            if ($action === 'web_market_add') {
                $type = require_param('item_type');
                $res = Market::addListing($player, $type, (int)require_param('item_id'),
                    (int)optional_param('lots', 1), (int)optional_param('price_mod', 0));
                if ($type === 'bait') PairingAuth::pushEquipUpdate((int)$player['id']);
                json_success($res);
            }
            if ($action === 'web_market_price') {
                json_success(Market::setPriceMod($player, (int)require_param('listing_id'), (int)require_param('price_mod')));
            }
            if ($action === 'web_market_remove') {
                $res = Market::removeListing($player, (int)require_param('listing_id'));
                PairingAuth::pushEquipUpdate((int)$player['id']);
                json_success($res);
            }
            if ($action === 'web_market_directory') json_success(Market::directory());
            if ($action === 'web_market_view') json_success(Market::view($player, (int)require_param('market_id')));
            $res = Market::buy($player, (int)require_param('listing_id'), (int)optional_param('lots', 1), (int)require_param('total'));
            PairingAuth::pushEquipUpdate((int)$player['id']);
            json_success($res);

        // ── Prep table crafting (includes/Crafting.php, docs/CRAFTING.md) ──
        case 'prep_visit':
        case 'prep_leave':
            $player = PairingAuth::requireHUD($action);
            json_success($action === 'prep_leave' ? Crafting::leave($player) : Crafting::visit($player));

        case 'web_craft_bench':
        case 'web_craft_chop':
        case 'web_craft_make':
        case 'web_craft_render':
            $player = AuthEmbed::requireWeb();
            Crafting::requireAccess($player);
            if ($action === 'web_craft_bench') json_success(Crafting::bench($player));
            $res = $action === 'web_craft_render' ? Crafting::render($player, (int)require_param('times')) : ($action === 'web_craft_chop'
                ? Crafting::chop($player, explode(',', require_param('fish_ids')))
                : Crafting::make($player, ['base' => require_param('base'), 'binder' => require_param('binder'), 'kick' => require_param('kick')]));
            // The avatar acts it out at the table, with the sound for how it
            // went; the equipped bait may have changed.
            PairingAuth::pushToPlayer((int)$player['id'], ['type' => 'prep_done',
                'result' => $action === 'web_craft_chop' ? 'chop' : (($res['worked'] ?? true) ? 'made' : 'mush')]);
            PairingAuth::pushEquipUpdate((int)$player['id']);
            json_success($res);

        // ── Gathering spots (includes/Gathering.php, docs/GATHERING.md) ──
        case 'gather_spot_register':
            $gridName = require_param('grid_name');
            SimOrigin::allow($action, (string)($_SERVER['HTTP_X_SECONDLIFE_OWNER_KEY'] ?? ''), $gridName);
            Grid::requireAllowed($gridName);
            json_success(Gathering::registerPrim($gridName, $_POST));

        case 'gather_visit':
        case 'gather_leave':
            $player = PairingAuth::requireHUD($action);
            json_success($action === 'gather_leave' ? Gathering::leave($player)
                : Gathering::visit($player, (int)require_param('spot_id'), require_param('grid_name')));

        case 'web_gather_view':
        case 'web_gather_start':
        case 'web_gather_dig':
            $player = AuthEmbed::requireWeb();
            Gathering::requireAccess($player);
            if ($action === 'web_gather_view') json_success(Gathering::view($player));
            if ($action === 'web_gather_start') {
                $res = Gathering::start($player);
                // The trap leaves the scene: it is down in the water now
                if (($res['game'] ?? '') === 'rope') PairingAuth::pushToPlayer((int)$player['id'], ['type' => 'gather_act', 'result' => 'none', 'part' => 'out']);
                if (($res['game'] ?? '') === 'still') PairingAuth::pushToPlayer((int)$player['id'], ['type' => 'gather_act', 'result' => 'none', 'part' => 'dip']);
                json_success($res);
            }
            $res = Gathering::dig($player, (int)require_param('round_id'), (int)require_param('place'));
            // The avatar digs at the spot, and the scene shows what came up
            PairingAuth::pushToPlayer((int)$player['id'], ['type' => 'gather_act',
                'result' => $res['dug']['name'] === null ? 'none' : $res['dug']['what'], 'part' => $res['dug']['part']]);
            if ($res['dug']['what'] === 'bait') PairingAuth::pushEquipUpdate((int)$player['id']);
            json_success($res);

        case 'web_gather_sweep':
            $player = AuthEmbed::requireWeb();
            Gathering::requireAccess($player);
            $res = Gathering::sweep($player, (int)require_param('round_id'), (float)require_param('from'), (string)require_param('path'));
            $sw = $res['swept'];
            PairingAuth::pushToPlayer((int)$player['id'], ['type' => 'gather_act',
                'result' => $sw['find'] !== null ? 'find' : ($sw['n'] ? 'bait' : 'none'), 'part' => $sw['part']]);
            if ($sw['n']) PairingAuth::pushEquipUpdate((int)$player['id']);
            json_success($res);

        case 'web_gather_creep':
            $player = AuthEmbed::requireWeb();
            Gathering::requireAccess($player);
            $res = Gathering::creep($player, (int)require_param('round_id'), (float)require_param('from'), (string)require_param('moves'), (int)optional_param('pick', -1));
            $cr = $res['crept'];
            PairingAuth::pushToPlayer((int)$player['id'], ['type' => 'gather_act',
                'result' => $cr['find'] !== null ? 'find' : ($cr['n'] ? 'bait' : 'none'), 'part' => $cr['part']]);
            if ($cr['n']) PairingAuth::pushEquipUpdate((int)$player['id']);
            json_success($res);

        case 'web_gather_hat':
            $player = AuthEmbed::requireWeb();
            Gathering::requireAccess($player);
            $res = Gathering::hat($player, (int)require_param('round_id'), (int)require_param('t'), (int)require_param('x'), (int)require_param('y'));
            $ht = $res['hat'];
            PairingAuth::pushToPlayer((int)$player['id'], ['type' => 'gather_act',
                'result' => $ht['find'] !== null ? 'find' : ($ht['n'] ? 'bait' : 'none'), 'part' => $ht['part']]);
            if ($ht['n']) PairingAuth::pushEquipUpdate((int)$player['id']);
            json_success($res);

        case 'web_gather_lights':
            $player = AuthEmbed::requireWeb();
            Gathering::requireAccess($player);
            $res = Gathering::lights($player, (int)require_param('round_id'), (string)optional_param('darks', ''), (int)require_param('x'), (int)require_param('y'));
            $li = $res['lights'];
            PairingAuth::pushToPlayer((int)$player['id'], ['type' => 'gather_act',
                'result' => $li['find'] !== null ? 'find' : ($li['n'] ? 'bait' : 'none'), 'part' => $li['part']]);
            if ($li['n']) PairingAuth::pushEquipUpdate((int)$player['id']);
            json_success($res);

        case 'web_gather_shuck':
            $player = AuthEmbed::requireWeb();
            Gathering::requireAccess($player);
            $res = Gathering::shuck($player, (int)require_param('round_id'), (int)require_param('ear'), (int)optional_param('strip', 0));
            $sh = $res['shuck'];
            PairingAuth::pushToPlayer((int)$player['id'], ['type' => 'gather_act',
                'result' => $sh['find'] !== null ? 'find' : ($sh['n'] ? 'bait' : 'none'), 'part' => $sh['part'] ?: ($sh['swap'] ? 'swap' : '')]);
            if ($sh['n']) PairingAuth::pushEquipUpdate((int)$player['id']);
            json_success($res);

        case 'web_gather_dough':
            $player = AuthEmbed::requireWeb();
            Gathering::requireAccess($player);
            $res = Gathering::dough($player, (int)require_param('round_id'), (string)require_param('do'));
            $dg = $res['dough'];
            PairingAuth::pushToPlayer((int)$player['id'], ['type' => 'gather_act',
                'result' => $dg['find'] !== null ? 'find' : ($dg['n'] ? 'bait' : 'none'), 'part' => $dg['part'] ?: ($dg['do'] === 'fold' || $dg['do'] === 'find' ? '' : $dg['do'])]);
            if ($dg['n']) PairingAuth::pushEquipUpdate((int)$player['id']);
            json_success($res);

        case 'web_gather_rope':
            $player = AuthEmbed::requireWeb();
            Gathering::requireAccess($player);
            $res = Gathering::rope($player, (int)require_param('round_id'), require_param('do') === 'haul');
            $rp = $res['rope'];
            PairingAuth::pushToPlayer((int)$player['id'], ['type' => 'gather_act',
                'result' => $rp['find'] !== null ? 'find' : ($rp['n'] ? 'bait' : 'none'), 'part' => $rp['haul'] ? ($rp['part'] ?: 'haul') : 'rope']);
            if ($rp['n']) PairingAuth::pushEquipUpdate((int)$player['id']);
            json_success($res);

        case 'web_gather_foot':
            $player = AuthEmbed::requireWeb();
            Gathering::requireAccess($player);
            $res = Gathering::foot($player, (int)require_param('round_id'), require_param('do') === 'lift', optional_param('stirred', '0') === '1');
            $ft = $res['foot'];
            if ($ft['lift'] || $ft['news']['settled'])
                PairingAuth::pushToPlayer((int)$player['id'], ['type' => 'gather_act',
                    'result' => $ft['find'] !== null ? 'find' : ($ft['n'] ? 'bait' : 'none'), 'part' => $ft['lift'] ? ($ft['part'] ?: 'lift') : 'tickle']);
            if ($ft['n']) PairingAuth::pushEquipUpdate((int)$player['id']);
            json_success($res);

        case 'web_gather_cut':
            $player = AuthEmbed::requireWeb();
            Gathering::requireAccess($player);
            $res = Gathering::cut($player, (int)require_param('round_id'), (string)require_param('path'));
            $ct = $res['cut'];
            PairingAuth::pushToPlayer((int)$player['id'], ['type' => 'gather_act',
                'result' => $ct['worms'] ? 'find' : ($ct['n'] ? 'bait' : 'none'), 'part' => $ct['worms'] ? 'worms' : ($ct['snag'] ? 'snag' : 'cut')]);
            if ($ct['worms']) PairingAuth::pushEquipUpdate((int)$player['id']);
            json_success($res);

        case 'web_gather_smoke':
            $player = AuthEmbed::requireWeb();
            Gathering::requireAccess($player);
            $res = Gathering::smoke($player, (int)require_param('round_id'), (int)optional_param('piece', 0), (int)optional_param('x', 0), (int)optional_param('y', 0));
            $sm = $res['smoke'];
            PairingAuth::pushToPlayer((int)$player['id'], ['type' => 'gather_act',
                'result' => $sm['herbs'] ? 'find' : ($sm['why'] === 'snap' ? 'bait' : 'none'), 'part' => $sm['herbs'] ? 'herbs' : ($sm['act'] === 'puff' ? 'puff' : $sm['why'])]);
            json_success($res);

        case 'web_gather_herb':
            $player = AuthEmbed::requireWeb();
            Gathering::requireAccess($player);
            $res = Gathering::herb($player, (int)require_param('round_id'), (int)require_param('sprig'), (bool)(int)optional_param('cut', 0));
            $hb = $res['herb'];
            PairingAuth::pushToPlayer((int)$player['id'], ['type' => 'gather_act',
                'result' => $hb['wax'] ? 'find' : ($hb['why'] === 'herb' ? 'bait' : 'none'), 'part' => $hb['wax'] ? 'wax' : ($hb['act'] === 'turn' ? 'turn' : ($hb['why'] === 'nettle' ? 'nettle' : 'snip'))]);
            json_success($res);

        case 'web_gather_shake':
            $player = AuthEmbed::requireWeb();
            Gathering::requireAccess($player);
            $res = Gathering::shake($player, (int)require_param('round_id'), (int)require_param('branch'), (int)require_param('x'));
            $sh = $res['shake'];
            PairingAuth::pushToPlayer((int)$player['id'], ['type' => 'gather_act',
                'result' => $sh['herbs'] ? 'find' : ($sh['why'] === 'catch' ? 'bait' : 'none'), 'part' => $sh['herbs'] ? 'herbs' : $sh['why']]);
            json_success($res);

        case 'web_gather_beach':
            $player = AuthEmbed::requireWeb();
            Gathering::requireAccess($player);
            $res = Gathering::beach($player, (int)require_param('round_id'), (string)require_param('act'), (int)optional_param('id', 0));
            $be = $res['beach'];
            PairingAuth::pushToPlayer((int)$player['id'], ['type' => 'gather_act',
                'result' => $be['part'] !== '' ? 'find' : ($be['why'] === 'whole' ? 'bait' : 'none'), 'part' => $be['part'] !== '' ? $be['part'] : ($be['act'] === 'lift' ? ($be['why'] === 'whole' ? 'shell' : 'dud') : $be['act'])]);
            json_success($res);

        case 'web_gather_lamp':
            $player = AuthEmbed::requireWeb();
            Gathering::requireAccess($player);
            Gathering::lamp($player);
            PairingAuth::pushToPlayer((int)$player['id'], ['type' => 'gather_act', 'result' => (int)optional_param('dark', 0) ? 'dark' : 'light', 'part' => '']);
            json_success();

        case 'web_gather_keep':
            $player = AuthEmbed::requireWeb();
            Gathering::requireAccess($player);
            Gathering::keep($player);
            PairingAuth::pushToPlayer((int)$player['id'], ['type' => 'gather_act', 'result' => 'keep', 'part' => '']);
            json_success();

        case 'web_gather_fit':
            $player = AuthEmbed::requireWeb();
            Gathering::requireAccess($player);
            $fit = Gathering::adjust($player, (string)optional_param('part', ''), (int)optional_param('axis', 0), (int)optional_param('dir', 1));
            PairingAuth::pushToPlayer((int)$player['id'], ['type' => 'gather_fit', 'fit' => $fit]);
            json_success(['fit' => $fit]);

        case 'web_builder':
        case 'web_builder_slot':
        case 'web_builder_limit':
        case 'web_builder_toggle':
        case 'web_builder_forget':
            $player = AuthEmbed::requireWeb();
            Gathering::requireAccess($player);
            if ($action === 'web_builder_slot') {
                $res = Gathering::buySlot($player);
                PairingAuth::pushEquipUpdate((int)$player['id']);   // their fishing points changed
                json_success($res);
            }
            if ($action === 'web_builder_limit') json_success(Gathering::setLimit($player, (int)require_param('limit')));
            if ($action === 'web_builder_toggle') json_success(Gathering::toggle($player, (int)require_param('spot_id'), require_param('on') === '1'));
            if ($action === 'web_builder_forget') json_success(Gathering::forget($player, (int)require_param('spot_id')));
            json_success(Gathering::builderPage($player));

        // ── Physical Shops ──
        case 'shop_register':
            SimOrigin::allow($action, (string)optional_param('owner_key', ''), (string)optional_param('grid_name', ''));
            json_success(ShopSystem::registerShop($_POST));

        case 'shops_in_region':
            $region = require_param('region');
            $gridName = optional_param('grid_name', '');
            json_success(ShopSystem::getShopsInRegion($region, $gridName));

        case 'bait_list_shop':
            // All sellable bait types (for vendor setup) — shop_enabled only
            $bait = db()->query('
                SELECT id, name, shop_price FROM bait_types
                WHERE shop_enabled = 1 AND shop_price > 0
                ORDER BY shop_price ASC, name ASC
            ')->fetchAll();
            json_success(['bait' => $bait]);

        case 'shop_deposit':
            $uuid = require_param('uuid');
            $listingId = (int)require_param('listing_id');
            $qty = (int)require_param('quantity');
            json_success(ShopSystem::deposit($uuid, $listingId, $qty));

        case 'shop_withdraw':
            $uuid = require_param('uuid');
            $listingId = (int)require_param('listing_id');
            $qty = (int)require_param('quantity');
            json_success(ShopSystem::withdraw($uuid, $listingId, $qty));

        case 'admin_shop_restock':
            $uuid = require_param('uuid');
            $listingId = (int)require_param('listing_id');
            json_success(ShopSystem::adminRestock($uuid, $listingId));

        case 'shop_register_listing':
            // The vendor's owner, as the sim stamps it, must own the shop.
            json_success(ShopSystem::registerListing($_POST, (string)($_SERVER['HTTP_X_SECONDLIFE_OWNER_KEY'] ?? '')));

        case 'shop_listing_status':
            json_success(ShopSystem::getListingStatus((int)require_param('listing_id')));

        case 'shop_buy':
            $uuid = require_param('uuid');
            $stmt = db()->prepare('SELECT id FROM players WHERE id = (SELECT pu.player_id FROM player_uuids pu WHERE pu.uuid = :u)');
            $stmt->execute([':u' => $uuid]);
            $p = $stmt->fetch();
            if (!$p) json_error('Player not found');
            $qty = (int)optional_param('quantity', 1);
            json_success(ShopSystem::buy((int)$p['id'], (int)require_param('listing_id'), $qty));

        case 'shop_sell':
            $uuid = require_param('uuid');
            $stmt = db()->prepare('SELECT id FROM players WHERE id = (SELECT pu.player_id FROM player_uuids pu WHERE pu.uuid = :u)');
            $stmt->execute([':u' => $uuid]);
            $p = $stmt->fetch();
            if (!$p) json_error('Player not found');
            $qty = (int)optional_param('quantity', 1);
            json_success(ShopSystem::sell((int)$p['id'], (int)require_param('listing_id'), $qty));

        case 'shop_transactions':
            $uuid = require_param('uuid');
            $stmt = db()->prepare('SELECT id FROM players WHERE id = (SELECT pu.player_id FROM player_uuids pu WHERE pu.uuid = :u)');
            $stmt->execute([':u' => $uuid]);
            $p = $stmt->fetch();
            if (!$p) json_error('Player not found');
            json_success(ShopSystem::playerTransactions((int)$p['id']));

        case 'shop_set_modifier':
            $uuid = require_param('uuid');
            json_success(ShopSystem::setModifier($uuid, (int)require_param('listing_id'), (float)require_param('modifier')));

        case 'shop_map':
            json_success(ShopSystem::getShopsForMap(optional_param('grid_name', '')));

        case 'web_shop_transactions':
            $player = AuthEmbed::requireWeb();
            json_success(ShopSystem::playerTransactions((int)$player['id']));

        case 'web_daily_limit':
            $player = AuthEmbed::requireWeb();
            json_success(ShopSystem::checkWebDailyLimit((int)$player['id']));

        case 'grid_list_approved':
            json_success(Grid::listApproved());

        case 'grid_check':
            $gridName = require_param('grid_name');
            json_success(Grid::checkGrid($gridName));

        case 'admin_grid_list':
            Admin::requireAdmin();
            json_success(Grid::listAll());

        case 'admin_grid_approve':
            Admin::requireAdmin();
            json_success(Grid::approve((int)require_param('grid_id')));

        case 'admin_grid_deny':
            Admin::requireAdmin();
            json_success(Grid::deny((int)require_param('grid_id')));

        case 'admin_grid_nickname':
            Admin::requireAdmin();
            json_success(Grid::setNickname((int)require_param('grid_id'), (string)optional_param('nickname', '')));

        case 'admin_grid_hop_gateway':
            Admin::requireAdmin();
            json_success(Grid::setHopGateway((int)require_param('grid_id'), (string)optional_param('hop_gateway', '')));

        case 'admin_grid_set':
            Admin::requireAdmin();
            json_success(Grid::setForIdentity(require_param('identity'), require_param('field'), (string)optional_param('value', '')));

        case 'admin_grid_clear_no_http_in_all':
            Admin::requireAdmin();
            json_success(Grid::clearNoHttpInForIdentity(require_param('identity')));

        case 'admin_grid_status_all':
            Admin::requireAdmin();
            json_success(Grid::setStatusForIdentity(require_param('identity'), require_param('status')));

        case 'admin_grid_rename_nickname':
            Admin::requireAdmin();
            json_success(Grid::renameNickname(require_param('old_nickname'), (string)optional_param('new_nickname', '')));

        case 'admin_grid_public_host':
            Admin::requireAdmin();
            json_success(Grid::setPublicHost((int)require_param('grid_id'), (string)optional_param('public_host', '')));

        case 'admin_grid_notes':
            Admin::requireAdmin();
            json_success(Grid::setNotes((int)require_param('grid_id'), (string)optional_param('notes', '')));

        case 'admin_grid_clear_no_http_in':
            Admin::requireAdmin();
            json_success(Grid::clearNoHttpIn((int)require_param('grid_id')));

        case 'admin_grid_delete':
            Admin::requireAdmin();
            json_success(Grid::deleteGrid((int)require_param('grid_id')));


        // ── Admin objects ──
        case 'admin_objects_list':
            Admin::requireAdmin();
            json_success(AdminObjects::listForAdmin());

        case 'admin_object_pending':
            Admin::requireAdmin();
            $obj = AdminObjects::pendingForCode(require_param('code'));
            if (!$obj) json_error('That setup request has expired or was already handled. Reset the object to try again.', 410);
            json_success(['object' => $obj]);

        case 'admin_object_approve':
            $admin = Admin::requireAdmin();
            json_success(AdminObjects::approve((int)require_param('object_id'), $admin));

        case 'admin_object_reject':
            $admin = Admin::requireAdmin();
            json_success(AdminObjects::reject((int)require_param('object_id'), $admin));

        case 'admin_object_revoke':
            $admin = Admin::requireAdmin();
            json_success(AdminObjects::adminRevoke((int)require_param('object_id'), $admin));

        case 'admin_object_accept_ip':
            $admin = Admin::requireAdmin();
            json_success(AdminObjects::adminAcceptIp((int)require_param('object_id'), $admin));

        case 'admin_object_rename':
            Admin::requireAdmin();
            json_success(AdminObjects::adminRename((int)require_param('object_id'), (string)optional_param('label', '')));

        case 'admin_object_delete':
            Admin::requireAdmin();
            json_success(AdminObjects::adminDelete((int)require_param('object_id')));

        // ── Admin alerts inbox + logic error log ──
        case 'admin_alerts_list':
            Admin::requireAdmin();
            json_success(AdminAlerts::listAlerts((bool)(int)optional_param('unread_only', 0)));

        case 'admin_alert_read':
            $admin = Admin::requireAdmin();
            if (optional_param('all', '') === '1') json_success(AdminAlerts::markAllRead((int)$admin['id']));
            json_success(AdminAlerts::markRead((int)require_param('alert_id'), (int)$admin['id']));

        case 'admin_logic_errors':
            Admin::requireAdmin();
            json_success(LogicErrorLog::listEntries(optional_param('category', '')));

        // ════════════════════════════════════════════════
        default:
            json_error("Unknown action: {$action}", 404);
    }

} catch (PDOException $e) {
    error_log("Fishing API DB Error: " . $e->getMessage());
    json_error('A database error occurred', 500);
} catch (\Throwable $e) {
    // \Throwable, not \Exception: a TypeError (an array where a string was
    // expected, from a crafted request) used to escape as a blank 500.
    error_log("Fishing API Error: " . get_class($e) . ': ' . $e->getMessage() . ' @ ' . basename($e->getFile()) . ':' . $e->getLine());
    json_error('An internal error occurred', 500);
}
