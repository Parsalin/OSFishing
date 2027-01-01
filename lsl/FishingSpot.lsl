// ============================================================
// FishingSpot — Fishing spot prim: setup, management, buffs
// ============================================================
// Persistence: LinksetData keys "spot_id", "spot_owner", "spot_prim"
// Buff delivery: server push via llRequestURL (primary)
//               + poll fallback every BUFF_POLL_INTERVAL seconds
//
// Click (set-up spot): targets it — the toucher's HUD fishes here (SPOT).
// Long press (LONG_PRESS s+), anyone: the toucher's HUD opens this spot's
//   page in its panel (SPOT_OPEN): details, buffs, their fish here, and for
//   the owner the settings. Website changes reach us as a spot_refresh push.
// Not set up yet: the owner's touch asks the server for a draft spot and
//   opens ITS page on the HUD the same way; they set it up there. We ask how
//   it went (spot_setup_status) until it's done. There are no dialogs.
// Starting with a spot in linkset data (rezzed, copied, new script):
//   another owner's     -> wiped, we are a blank spot
//   ours, same object   -> carry on
//   ours, other object  -> (a copy, or rezzed again) the setup page asks: take
//                          that spot over, or make a new one? Until then we are
//                          no spot at all, so the original is left alone.
// A button on the spot's page also turns a live object into a new spot.
// What the page asks us, answered in the push reply:
//   where   -> AT|x|y|z (where the first of the named avatars stands) or AWAY
//   objects -> OBJECTS, then the objects in our inventory, one per line
//   forget  -> FORGOT (we are a new spot now, setup opens) or NO
// ============================================================

string  gApiUrl = "https://osfishing.flamesfall.net/api/";

// ── Canonical spot state ──
integer gSpotId        = 0;
string  gSpotName      = "";
string  gWaterType     = "";
integer gIsActive      = FALSE;
integer gIsPublic      = TRUE;
integer gIsSystem      = FALSE;
integer gRegistered    = FALSE;
integer gSetupDone     = FALSE;
integer gSpotLevel     = 1;      // what it has grown to (rare fish)
integer gMinLevel      = 1;      // the owner's choice: level needed, and fish size
integer gSpotLevelReady = FALSE;

// ── HTTP ──
key     gHttpReq    = NULL_KEY;
string  gHttpAction = "";

// ── Server push (llRequestURL) ──
string  gCallbackUrl = "";

// ── Active buff tracking ──
list    gActiveBuffNames   = [];
integer gHasActiveBuffs    = FALSE;
integer gLastBuffPoll      = 0;
integer BUFF_POLL_INTERVAL = 300;

// ── Region-empty idle optimization ──
integer gPlayersPresent = TRUE;
float   gNormalTimer    = 60.0;
float   gIdleTimer      = 600.0;

// ── Heartbeat ──
integer gLastHeartbeat     = 0;
integer HEARTBEAT_INTERVAL = 1800;

// ── Sensor ──
float gScanRate = 10.0;
list  gInRange  = [];

// ── Channel ──
integer CH_SPOT_TO_HUD = -7710005;

// ── Touch hold detection ──
float   LONG_PRESS      = 1.0;   // seconds held = open the spot page
float   gTouchStartTime = 0.0;
key     gTouchKey       = NULL_KEY;

// ── Text cache ──
string  gLastText      = "";
vector  gLastTextColor = <0,0,0>;
float   gLastTextAlpha = 0.0;

// ── Setup on the web page ──
string  gSiteUrl    = "https://osfishing.flamesfall.net/";
integer gDraftId    = 0;        // the spot being set up, 0 = none
integer gDraftUntil = 0;        // stop asking after this (unix time)
float   DRAFT_POLL  = 10.0;
integer DRAFT_SECS  = 1200;

integer gWasSpot    = 0;        // the spot we remember being, to ask about
string  gWasName    = "";


// ============================================================
// Helpers
// ============================================================

// ── Grid detection ────────────────────────────────────────
// Never call osGetGridName() / osGetGridLoginURI(). On a grid that denies the
// function the call does not return empty — it raises an OSSL Permission Error
// that HALTS the script ("Script must be Reset to re-enable"). In state_entry
// that bricks the object on rez with no timer and no retry path, and LSL has
// no try/catch, so there is no safe guarded form of the call.
// Hostname is always readable; the server normalizes it to a grid.
string detectGrid() {
    string h = llGetSimulatorHostname();
    if (h == "") h = llGetEnv("simulator_hostname");
    if (h == "") return "unknown";
    if (llSubStringIndex(h, ":") == -1) h += ":8002";
    return h;
}

float computeRange() {
    vector sz = llGetScale();
    float r = sz.x;
    if (sz.y > r) r = sz.y;
    if (sz.z > r) r = sz.z;
    return r + 20.0;
}

setTextSafe(string text, vector color, float alpha) {
    if (text == gLastText && color == gLastTextColor && alpha == gLastTextAlpha) return;
    gLastText      = text;
    gLastTextColor = color;
    gLastTextAlpha = alpha;
    llSetText(text, color, alpha);
}

setTextLabel() {
    if (!gSetupDone) {
        if (gDraftId) setTextSafe("Fishing Spot\n(Being set up...)", <1.0, 0.8, 0.3>, 1.0);
        else if (gWasSpot) setTextSafe("Fishing Spot\nWas " + gWasName + "\n(Touch to choose)", <1.0, 0.8, 0.3>, 1.0);
        else          setTextSafe("Fishing Spot\n(Touch to set up)", <1.0, 0.8, 0.3>, 1.0);
    } else if (!gIsActive) {
        string levelTag = " (Lvl " + (string)gSpotLevel + " - Inactive)";
        setTextSafe(gSpotName + "\n" + gWaterType + levelTag, <0.5, 0.5, 0.5>, 0.8);
    } else {
        string levelTag = " (Lvl " + (string)gSpotLevel + ")";
        if (gSpotLevelReady) levelTag = " (Lvl " + (string)gSpotLevel + " - LEVEL UP!)";
        integer junkCount = llGetInventoryNumber(INVENTORY_OBJECT);
        string extra = "";
        if (gMinLevel > 1)   extra += "Anglers level " + (string)gMinLevel + "+\n";
        if (junkCount > 0)   extra += "[Junk]";
        if (gHasActiveBuffs) extra += " [Buffs]";
        vector col = gSpotLevelReady ? <1.0, 0.9, 0.1> : <0.3, 0.9, 0.5>;
        setTextSafe(gSpotName + "\n" + gWaterType + levelTag + "\n" + extra, col, 1.0);
    }
}

// Whose land we stand on, for the land owner's page on the website.
string parcelInfo() {
    list p = llGetParcelDetails(llGetPos(), [PARCEL_DETAILS_ID, PARCEL_DETAILS_OWNER, PARCEL_DETAILS_NAME]);
    if (llGetListLength(p) < 3) return "";
    return "&parcel_id="    + llList2String(p, 0) +
           "&parcel_owner=" + llList2String(p, 1) +
           "&parcel_name="  + llEscapeURL(llList2String(p, 2));
}

sendHeartbeat() {
    if (gSpotId <= 0) return;
    gLastHeartbeat = llGetUnixTime();
    gHttpAction    = "heartbeat";
    gHttpReq       = llHTTPRequest(gApiUrl, [
        HTTP_METHOD, "POST", HTTP_MIMETYPE, "application/x-www-form-urlencoded", HTTP_BODY_MAXLENGTH, 4096
    ], "action=prim_heartbeat&prim_uuid=" + (string)llGetKey() + parcelInfo());
}

pollBuffStatus() {
    if (gSpotId <= 0 || !gIsActive) return;
    gLastBuffPoll = llGetUnixTime();
    gHttpAction   = "buff_poll";
    gHttpReq      = llHTTPRequest(gApiUrl, [
        HTTP_METHOD, "POST", HTTP_MIMETYPE, "application/x-www-form-urlencoded", HTTP_BODY_MAXLENGTH, 4096
    ], "action=buff_spot_status&spot_id=" + (string)gSpotId);
}

registerCallback() {
    integer spot = gSpotId;
    if (gDraftId) spot = gDraftId;
    if (gCallbackUrl == "" || spot <= 0) return;
    if (!gDraftId && !gRegistered) return;   // not sure yet that we are this spot
    llHTTPRequest(gApiUrl, [
        HTTP_METHOD, "POST", HTTP_MIMETYPE, "application/x-www-form-urlencoded", HTTP_BODY_MAXLENGTH, 4096
    ], "action=register_spot_callback" +
       "&spot_id="      + (string)spot +
       "&prim_uuid="    + llEscapeURL((string)llGetKey()) +
       "&callback_url=" + llEscapeURL(gCallbackUrl) +
       "&region="       + llEscapeURL(llGetRegionName()) +
       "&grid_name="    + llEscapeURL(detectGrid()) + parcelInfo());
}

integer regionHasPlayers() {
    return (llGetListLength(llGetAgentList(AGENT_LIST_REGION, [])) > 0);
}

notifyPlayer(key av) {
    if (!gRegistered || !gIsActive) return;
    vector pos    = llGetPos();
    vector primSz = llGetScale();
    float  radius = primSz.x;
    if (primSz.y > radius) radius = primSz.y;
    if (radius < 5.0)      radius = 5.0;
    llRegionSayTo(av, CH_SPOT_TO_HUD,
        "SPOT|" + (string)gSpotId + "|" + gSpotName + "|" +
        (string)pos.x + "|" + (string)pos.y + "|" + (string)pos.z +
        "|" + gWaterType + "|" + (string)radius + "|" + (string)gMinLevel);
}

saveSpotData() {
    llLinksetDataWrite("spot_id",    (string)gSpotId);
    llLinksetDataWrite("spot_owner", (string)llGetOwner());
    llLinksetDataWrite("spot_prim",  (string)llGetKey());
}

clearSpotData() {
    llLinksetDataDelete("spot_id");
    llLinksetDataDelete("spot_owner");
    llLinksetDataDelete("spot_prim");
}

resetToUnsetup() {
    if (gCallbackUrl != "") {
        string url = gCallbackUrl;
        gCallbackUrl = "";
        llReleaseURL(url);
    }
    clearSpotState();
    llRequestURL();   // the next setup needs one
}

// Be an object that was never set up. Keeps the callback URL.
clearSpotState() {
    gSpotId           = 0;
    gSpotName         = "";
    gWaterType        = "";
    gIsActive         = FALSE;
    gSetupDone        = FALSE;
    gRegistered       = FALSE;
    gActiveBuffNames  = [];
    gHasActiveBuffs   = FALSE;
    gSpotLevel        = 1;
    gMinLevel         = 1;
    gDraftId          = 0;
    gSpotLevelReady   = FALSE;
    gInRange          = [];
    gWasSpot          = 0;
    gWasName          = "";
    llSensorRemove();
    llSetTimerEvent(0.0);
    setTextLabel();
}

applyBuffPush(string bname) {
    if (bname == "" || bname == JSON_INVALID) return;
    if (llListFindList(gActiveBuffNames, [bname]) != -1) return;
    gActiveBuffNames += [bname];
    gHasActiveBuffs   = TRUE;
    llSay(0, "[Buff] " + bname + " is now active on " + gSpotName + ".");
    setTextLabel();
}

expireBuffPush(string bname) {
    if (bname == "" || bname == JSON_INVALID) return;
    integer idx = llListFindList(gActiveBuffNames, [bname]);
    if (idx == -1) return;
    gActiveBuffNames = llDeleteSubList(gActiveBuffNames, idx, idx);
    gHasActiveBuffs  = (llGetListLength(gActiveBuffNames) > 0);
    llSay(0, "[Buff] " + bname + " has worn off on " + gSpotName + ".");
    setTextLabel();
}

// Start or stop detecting players after is_active changed.
applyActiveState() {
    setTextLabel();
    if (gIsActive) {
        llSensorRepeat("", NULL_KEY, AGENT, computeRange(), PI, gScanRate);
        llSetTimerEvent(gNormalTimer);
    } else {
        llSensorRemove();
        integer i;
        for (i = 0; i < llGetListLength(gInRange); i++)
            llRegionSayTo(llList2Key(gInRange, i), CH_SPOT_TO_HUD, "UNSPOT|" + (string)gSpotId);
        gInRange = [];
        llSetTimerEvent(gIdleTimer);
    }
}

// Read name / active / public / level from a spot_status reply.
// Returns FALSE if the spot is gone or deleted (local data is then cleared).
integer readStatus(string body) {
    string exists = llJsonGetValue(body, ["exists"]);
    string arch   = llJsonGetValue(body, ["archived"]);
    if (exists == "false" || exists == JSON_FALSE || arch == "1" || arch == "true" || arch == JSON_TRUE) {
        clearSpotData();
        resetToUnsetup();
        llOwnerSay("This fishing spot was deleted. Touch it to restore a spot or set up a new one.");
        return FALSE;
    }
    string active = llJsonGetValue(body, ["is_active"]);
    gIsActive = (active == "1" || active == "true" || active == JSON_TRUE);

    string nm = llJsonGetValue(body, ["name"]);
    if (nm != JSON_INVALID && nm != "") gSpotName = nm;

    string wt = llJsonGetValue(body, ["water_type"]);
    if (wt != JSON_INVALID && wt != "") gWaterType = wt;

    string pub = llJsonGetValue(body, ["is_public"]);
    if (pub != JSON_INVALID) gIsPublic = (pub == "1" || pub == "true" || pub == JSON_TRUE);

    string sys = llJsonGetValue(body, ["is_system"]);
    if (sys != JSON_INVALID) gIsSystem = (sys == "1" || sys == "true" || sys == JSON_TRUE);

    string slvl = llJsonGetValue(body, ["spot_level"]);
    if (slvl != JSON_INVALID && slvl != "") gSpotLevel = (integer)slvl;

    string mlvl = llJsonGetValue(body, ["min_level"]);
    if (mlvl != JSON_INVALID && mlvl != "") gMinLevel = (integer)mlvl;

    string slvlr = llJsonGetValue(body, ["spot_level_ready"]);
    if (slvlr != JSON_INVALID) gSpotLevelReady = (slvlr == "1" || slvlr == "true" || slvlr == JSON_TRUE);
    return TRUE;
}

requestStatus(string why) {
    gHttpAction = why;
    gHttpReq    = llHTTPRequest(gApiUrl, [
        HTTP_METHOD, "POST", HTTP_MIMETYPE, "application/x-www-form-urlencoded", HTTP_BODY_MAXLENGTH, 4096
    ], "action=spot_status&spot_id=" + (string)gSpotId);
}

// Ask the toucher's HUD to open this spot's page. Region-wide and naming
// the toucher: llRegionSayTo(<avatar>) may not reach a HUD's script.
openOnHud(key who, integer spotId) {
    llRegionSay(CH_SPOT_TO_HUD, "SPOT_OPEN|" + (string)spotId + "|" + (string)who);
}

activateSpotSession() {
    setTextLabel();
    registerCallback();
    sendHeartbeat();
    if (gIsActive) {
        llSensorRepeat("", NULL_KEY, AGENT, computeRange(), PI, gScanRate);
        llSetTimerEvent(gNormalTimer);
        pollBuffStatus();
    } else {
        llSetTimerEvent(gIdleTimer);
    }
}

// ============================================================
// Setup (on the web page)
// ============================================================

// Ask the server for a draft spot here; its reply opens the page.
beginSetup() {
    vector pos    = llGetPos();
    vector corner = llGetRegionCorner();
    gHttpAction   = "setup_begin";
    gHttpReq      = llHTTPRequest(gApiUrl, [
        HTTP_METHOD, "POST", HTTP_MIMETYPE, "application/x-www-form-urlencoded", HTTP_BODY_MAXLENGTH, 4096
    ], "action=spot_setup_begin" +
       "&region="       + llEscapeURL(llGetRegionName()) +
       "&grid_name="    + llEscapeURL(detectGrid()) +
       "&region_x="     + (string)((integer)(corner.x / 256.0)) +
       "&region_y="     + (string)((integer)(corner.y / 256.0)) +
       "&pos_x="        + (string)pos.x +
       "&pos_y="        + (string)pos.y +
       "&pos_z="        + (string)pos.z +
       "&was_spot="     + (string)gWasSpot +
       "&callback_url=" + llEscapeURL(gCallbackUrl));
}

askSetup() {
    gHttpAction = "setup_status";
    gHttpReq    = llHTTPRequest(gApiUrl, [
        HTTP_METHOD, "POST", HTTP_MIMETYPE, "application/x-www-form-urlencoded", HTTP_BODY_MAXLENGTH, 4096
    ], "action=spot_setup_status");
}

// Forget which spot we are and start setup for a new one.
becomeNewSpot() {
    clearSpotData();
    clearSpotState();
    beginSetup();
}

// Are we the object this spot lives in, or a copy / rezzed again? Our own
// note says so; without one (an older script) the server knows the object.
integer isSameObject(string body) {
    if (llLinksetDataRead("spot_prim") == (string)llGetKey()) return TRUE;
    string same = llJsonGetValue(body, ["same_object"]);
    return (same == JSON_INVALID || same == "true" || same == "1" || same == JSON_TRUE);
}

// We remember a spot but aren't its object: the owner chooses on the page.
// The linkset data stays until they do, so a reset asks again.
askWhichSpot() {
    integer was = gSpotId;
    string  nm  = gSpotName;
    clearSpotState();
    gWasSpot = was;
    gWasName = nm;
    setTextLabel();
    beginSetup();
}

// Where the first of these avatars stands, if one is in this region.
string whereIs(string who) {
    list ids = llCSV2List(who);
    integer i;
    for (i = 0; i < llGetListLength(ids); i++) {
        key av = (key)llList2String(ids, i);
        if (llGetAgentSize(av) != ZERO_VECTOR) {
            list d = llGetObjectDetails(av, [OBJECT_POS]);
            if (llGetListLength(d) > 0) {
                vector p = llList2Vector(d, 0);
                return "AT|" + (string)p.x + "|" + (string)p.y + "|" + (string)p.z;
            }
        }
    }
    return "AWAY";
}

// Reply bodies are cut at 2048 bytes: stop well before that.
string objectNames() {
    string out = "OBJECTS";
    integer count = llGetInventoryNumber(INVENTORY_OBJECT);
    integer i;
    for (i = 0; i < count && llStringLength(out) < 900; i++)
        out += "\n" + llGetInventoryName(INVENTORY_OBJECT, i);
    return out;
}

// ============================================================
// Main state
// ============================================================

default {
    state_entry() {
        llListen(CH_SPOT_TO_HUD, "", NULL_KEY, "");
        llRequestURL();

        string storedId    = llLinksetDataRead("spot_id");
        string storedOwner = llLinksetDataRead("spot_owner");

        if (storedId == "" || storedOwner != (string)llGetOwner()) {
            clearSpotData();   // never carry another owner's spot
            gSetupDone  = FALSE;
            gRegistered = FALSE;
            gIsActive   = FALSE;
            setTextLabel();
            return;
        }

        gSpotId        = (integer)storedId;
        gSetupDone     = TRUE;
        gRegistered    = FALSE;   // until we know we are its object
        gLastHeartbeat = 0;
        setTextSafe("Fishing Spot\n(Loading...)", <1.0, 0.8, 0.3>, 1.0);

        gHttpAction = "status";
        gHttpReq    = llHTTPRequest(gApiUrl, [
            HTTP_METHOD, "POST", HTTP_MIMETYPE, "application/x-www-form-urlencoded", HTTP_BODY_MAXLENGTH, 4096
        ], "action=spot_status&spot_id=" + (string)gSpotId);
    }

    on_rez(integer p) {
        llResetScript();
    }

    changed(integer change) {
        if (change & CHANGED_OWNER) {
            clearSpotData();
            llResetScript();
            return;
        }
        if (change & CHANGED_REGION_RESTART) {
            gCallbackUrl = "";
            gHttpReq     = NULL_KEY;
            gHttpAction  = "";
            llRequestURL();
            if (gRegistered) sendHeartbeat();
        }
    }

    touch_start(integer n) {
        gTouchStartTime = llGetTime();
        gTouchKey       = llDetectedKey(0);
    }

    touch_end(integer n) {
        key who = gTouchKey;
        gTouchKey = NULL_KEY;
        if (who == NULL_KEY) return;

        float holdTime = llGetTime() - gTouchStartTime;

        if (!gSetupDone) {
            if (who != llGetOwner()) {
                llRegionSayTo(who, 0, "This fishing spot hasn't been set up yet.");
                return;
            }
            beginSetup();
            return;
        }

        if (!gRegistered) { requestStatus("status"); return; }   // loading failed: try again
        setTextLabel();

        // Long press: the toucher's HUD opens this spot's page (details,
        // buffs, their fish here; settings too if it's theirs).
        if (holdTime >= LONG_PRESS) {
            openOnHud(who, gSpotId);
            return;
        }

        // Click: target this spot (the HUD fishes here).
        if (gRegistered && gIsActive) notifyPlayer(who);
        else llRegionSayTo(who, 0, gSpotName + " is switched off right now. Hold-click it to see its details.");
    }

    sensor(integer num) {
        if (!gRegistered || !gIsActive) return;
        list now = [];
        integer i;
        for (i = 0; i < num; i++) now += [llDetectedKey(i)];

        for (i = 0; i < num; i++) {
            key av = llDetectedKey(i);
            if (llListFindList(gInRange, [av]) == -1) notifyPlayer(av);
        }

        integer old = llGetListLength(gInRange);
        for (i = 0; i < old; i++) {
            key av = llList2Key(gInRange, i);
            if (llListFindList(now, [av]) == -1)
                llRegionSayTo(av, CH_SPOT_TO_HUD, "UNSPOT|" + (string)gSpotId);
        }
        gInRange = now;
    }

    no_sensor() {
        integer i;
        integer count = llGetListLength(gInRange);
        for (i = 0; i < count; i++)
            llRegionSayTo(llList2Key(gInRange, i), CH_SPOT_TO_HUD, "UNSPOT|" + (string)gSpotId);
        gInRange = [];
    }

    timer() {
        if (gDraftId) {
            if (llGetUnixTime() < gDraftUntil) { askSetup(); return; }
            gDraftId = 0;
            llSetTimerEvent(0.0);
            setTextLabel();
            return;
        }
        if (!gRegistered) return;
        integer now = llGetUnixTime();

        integer hadPlayers = gPlayersPresent;
        gPlayersPresent = regionHasPlayers();

        if (gPlayersPresent && !hadPlayers) {
            sendHeartbeat();
            llSetTimerEvent(gNormalTimer);
        } else if (!gPlayersPresent && hadPlayers) {
            llSetTimerEvent(gIdleTimer);
        }

        if (now - gLastHeartbeat >= HEARTBEAT_INTERVAL) sendHeartbeat();

        if (gIsActive && gPlayersPresent && now - gLastBuffPoll >= BUFF_POLL_INTERVAL)
            pollBuffStatus();
    }

    http_request(key id, string method, string body) {
        if (method == URL_REQUEST_GRANTED) {
            gCallbackUrl = body;
            registerCallback();
            return;
        }
        if (method == URL_REQUEST_DENIED) {
            gCallbackUrl = "";
            return;
        }

        // The server sends "type" + "buff_label"; older payloads used
        // "event" / "action" and "buff_name".
        string ptype = llJsonGetValue(body, ["type"]);
        if (ptype == JSON_INVALID) ptype = llJsonGetValue(body, ["event"]);
        if (ptype == JSON_INVALID) ptype = llJsonGetValue(body, ["action"]);
        string bname = llJsonGetValue(body, ["buff_label"]);
        if (bname == JSON_INVALID || bname == "") bname = llJsonGetValue(body, ["buff_name"]);

        if (ptype == "where")   { llHTTPResponse(id, 200, whereIs(llJsonGetValue(body, ["who"]))); return; }
        if (ptype == "objects") { llHTTPResponse(id, 200, objectNames()); return; }
        if (ptype == "forget") {
            if (gRegistered && llListFindList(llCSV2List(llJsonGetValue(body, ["who"])), [(string)llGetOwner()]) != -1) {
                llHTTPResponse(id, 200, "FORGOT");
                becomeNewSpot();
            } else llHTTPResponse(id, 200, "NO");
            return;
        }
        llHTTPResponse(id, 200, "OK");

        // The owner finished on the page (or brought back an old spot).
        if (ptype == "spot_setup") { askSetup(); return; }
        if (ptype == "buff_active")  { applyBuffPush(bname);  return; }
        if (ptype == "buff_expired") { expireBuffPush(bname); return; }
        // Settings changed on the website: re-read them.
        if (ptype == "spot_refresh" && gSpotId > 0) { requestStatus("refresh"); return; }
        if (ptype == "spot_removed" && gSpotId > 0) {
            string was = gSpotName;
            gIsActive = FALSE;
            applyActiveState();   // tells HUDs in range the spot is gone
            clearSpotData();
            resetToUnsetup();
            if (llJsonGetValue(body, ["why"]) == "taken") llOwnerSay(was + " lives in another object now. This one is a blank spot.");
            else llOwnerSay("This fishing spot was deleted on the website. Touch it to restore a spot or set up a new one.");
            return;
        }
    }

    http_response(key req, integer status, list meta, string body) {
        if (req != gHttpReq) return;

        // ── Non-200: extract clean error message ──
        if (status != 200) {
            string err = llJsonGetValue(body, ["error"]);
            if (err == JSON_INVALID || err == "") err = "HTTP " + (string)status;

            if (gHttpAction == "status" && (status == 410 || status == 404)) {
                clearSpotData();
                resetToUnsetup();
                return;
            }
            if (gHttpAction != "heartbeat" && gHttpAction != "setup_status") llOwnerSay("⚠️ " + err);
            return;
        }

        // ── success=false ──
        string ok = llJsonGetValue(body, ["success"]);
        if (ok != "true" && ok != "1" && ok != JSON_TRUE) {
            string err = llJsonGetValue(body, ["error"]);
            if (err == JSON_INVALID || err == "") err = "Unknown error";

            if (gHttpAction != "heartbeat" && gHttpAction != "setup_status") llOwnerSay("⚠️ " + err);
            return;
        }

        // ── Spot status (on load / after restore) ──
        if (gHttpAction == "status") {
            if (!readStatus(body)) return;
            if (!isSameObject(body)) { askWhichSpot(); return; }
            gRegistered = TRUE;
            saveSpotData();
            activateSpotSession();
            return;
        }

        // ── Settings changed on the website (spot_refresh push) ──
        if (gHttpAction == "refresh") {
            if (readStatus(body)) applyActiveState();
            return;
        }

        // ── Buff poll (fallback) ──
        if (gHttpAction == "buff_poll") {
            string buffsJson = llJsonGetValue(body, ["buffs"]);
            list newNames = [];

            if (buffsJson != JSON_INVALID && buffsJson != "[]" && buffsJson != "") {
                integer i = 0;
                while (i < 9) {
                    string entry = llJsonGetValue(buffsJson, [i]);
                    if (entry == JSON_INVALID) jump poll_done;
                    string bn = llJsonGetValue(entry, ["buff_name"]);
                    if (bn != JSON_INVALID && bn != "") newNames += [bn];
                    i++;
                }
                @poll_done;
            }

            integer i;
            for (i = 0; i < llGetListLength(newNames); i++) {
                string n = llList2String(newNames, i);
                if (llListFindList(gActiveBuffNames, [n]) == -1)
                    llSay(0, "[Buff] " + n + " is now active on " + gSpotName + ".");
            }
            for (i = 0; i < llGetListLength(gActiveBuffNames); i++) {
                string n = llList2String(gActiveBuffNames, i);
                if (llListFindList(newNames, [n]) == -1)
                    llSay(0, "[Buff] " + n + " has worn off on " + gSpotName + ".");
            }

            gActiveBuffNames = newNames;
            gHasActiveBuffs  = (llGetListLength(newNames) > 0);
            setTextLabel();
            return;
        }

        // ── Setup: the draft is ready, open its page on the owner's HUD ──
        if (gHttpAction == "setup_begin") {
            gDraftId    = (integer)llJsonGetValue(body, ["spot_id"]);
            if (gDraftId <= 0) return;
            gDraftUntil = llGetUnixTime() + DRAFT_SECS;
            setTextLabel();
            openOnHud(llGetOwner(), gDraftId);
            llOwnerSay("Set up your fishing spot on your HUD's panel. If it doesn't open, use " +
                       gSiteUrl + "?page=spot&spot_id=" + (string)gDraftId);
            llSetTimerEvent(DRAFT_POLL);
            return;
        }

        // ── Setup: done? ──
        if (gHttpAction == "setup_status") {
            if (llJsonGetValue(body, ["done"]) != "1") return;
            gDraftId       = 0;
            gSpotId        = (integer)llJsonGetValue(body, ["spot_id"]);
            gWasSpot       = 0;
            gWasName       = "";
            gSetupDone     = TRUE;
            gRegistered    = TRUE;
            gLastHeartbeat = 0;
            saveSpotData();
            requestStatus("status");
            return;
        }
    }

    listen(integer ch, string name, key id, string msg) {
        // ── Junk delivery from HUD ──
        if (ch == CH_SPOT_TO_HUD) {
            list parts = llParseString2List(msg, ["|"], []);
            if (llList2String(parts, 0) == "DELIVER_JUNK") {
                integer reqSpotId = (integer)llList2String(parts, 1);
                if (reqSpotId != gSpotId) return;
                string itemName  = llList2String(parts, 2);
                key    recipient = (key)llList2String(parts, 3);
                // Only a recipient's own HUD may ask: the channel is shared,
                // so otherwise any object could hand our junk to anyone.
                if (llGetOwnerKey(id) != recipient) return;
                if (llGetInventoryType(itemName) == INVENTORY_OBJECT)
                    llGiveInventory(recipient, itemName);
            }
            return;
        }
    }
}
