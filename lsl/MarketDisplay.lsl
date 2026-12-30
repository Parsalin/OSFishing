// ============================================================
// MARKET DISPLAY — a player's market, in-world
// ============================================================
// Build it with lsl/Extra Tools/MarketDisplay_Builder.lsl (guide and layout
// in lsl/Textures/Market/BUILD.md). A single prim works too.
//
// The owner stocks their market on the website (Market page). This object
// only registers where it stands and shows the stock on its screen. It never
// trades: a touch asks the toucher's own HUD to open its market popup,
// where they are already logged in. The screen is one web address for
// everyone looking at it, so it can't know who is who. Its address carries a
// key the server replaces at every check-in: a copied one soon stops working.
//
// CHANNEL -7710005 (shared with fishing spots):
//   out: MARKET_OPEN|<market id>|<toucher>   region-wide, for the toucher's HUD
//   in:  MARKET_ACK|<market id>              from that HUD: "I've got it"
// No answer = no (or an old) HUD: they get a link to the website instead.
//
// Never call osGetGridName()/osGetGridLoginURI(): a denied OSSL call halts
// the script. detectGrid() uses the sim hostname only.
// ============================================================

string  API_URL      = "https://osfishing.flamesfall.net/api/";
string  SCREEN_PRIM  = "MarketScreen";   // the prim that shows the page
string  SIGN_PRIM    = "MarketSign";     // the prim the market's name floats above
integer SCREEN_FACE  = 4;
integer SCREEN_W_PX  = 1024;
integer SCREEN_H_PX  = 576;

integer CH_HUD       = -7710005;
float   CHECK_IN     = 1800.0;   // seconds between check-ins
float   RETRY        = 300.0;    // after a failed one
integer ACK_WAIT     = 5;        // seconds for a HUD to answer a touch

key     gOwner;
integer gMarketId    = 0;        // 0 = not registered yet
string  gKey         = "";       // screen key from the last check-in; new every time
string  gShown       = "";       // address on the screen
key     gRegReq      = NULL_KEY;
integer gNextCheckIn = 0;
integer gOwnerAsked  = FALSE;    // the owner touched us and wants to know how it goes
integer gListen      = 0;
list    gWaiting     = [];       // [toucher, give up at, ...]

string detectGrid() {
    string h = llGetSimulatorHostname();
    if (h == "") h = llGetEnv("simulator_hostname");
    if (h == "") return "unknown";
    if (llSubStringIndex(h, ":") == -1) h += ":8002";
    return h;
}

string siteUrl() {
    return llGetSubString(API_URL, 0, llSubStringIndex(API_URL, "api/") - 1);   // ends in "/"
}

string jget(string body, string k) {
    string v = llJsonGetValue(body, [k]);
    if (v == JSON_INVALID) return "";
    return v;
}

// The link with this name, or our own prim if there's none.
integer linkNamed(string name) {
    integer n = llGetNumberOfPrims();
    integer i;
    for (i = 2; i <= n; ++i)
        if (llGetLinkName(i) == name) return i;
    return LINK_THIS;
}

label(string text, vector color) {
    llSetLinkPrimitiveParamsFast(linkNamed(SIGN_PRIM), [PRIM_TEXT, text, color, 1.0]);
}

// Say where we are. The sim's request headers name this object, its owner and
// the region; the server uses those, never anything we claim about them.
register() {
    vector pos    = llGetRootPosition();
    vector corner = llGetRegionCorner();
    gNextCheckIn = llGetUnixTime() + (integer)RETRY;   // pushed out once it succeeds
    gRegReq = llHTTPRequest(API_URL, [HTTP_METHOD, "POST", HTTP_MIMETYPE, "application/x-www-form-urlencoded",
                                      HTTP_BODY_MAXLENGTH, 4096],
        "action=market_register"
        + "&grid_name=" + llEscapeURL(detectGrid())
        + "&pos_x=" + (string)pos.x + "&pos_y=" + (string)pos.y + "&pos_z=" + (string)pos.z
        + "&region_x=" + (string)((integer)(corner.x / 256.0))
        + "&region_y=" + (string)((integer)(corner.y / 256.0)));
}

showScreen() {
    string url = siteUrl() + "market.html?m=" + (string)gMarketId + "&k=" + gKey;
    if (url == gShown) return;   // setting media pauses the script about a second
    integer st = llSetLinkMedia(linkNamed(SCREEN_PRIM), SCREEN_FACE, [
        PRIM_MEDIA_CURRENT_URL,    url,
        PRIM_MEDIA_HOME_URL,       url,
        PRIM_MEDIA_AUTO_PLAY,      TRUE,
        PRIM_MEDIA_AUTO_SCALE,     TRUE,
        PRIM_MEDIA_AUTO_ZOOM,      FALSE,
        PRIM_MEDIA_WIDTH_PIXELS,   SCREEN_W_PX,
        PRIM_MEDIA_HEIGHT_PIXELS,  SCREEN_H_PX,
        // Nobody clicks the page itself: a touch should reach this script.
        PRIM_MEDIA_PERMS_INTERACT, PRIM_MEDIA_PERM_NONE,
        PRIM_MEDIA_PERMS_CONTROL,  PRIM_MEDIA_PERM_NONE
    ]);
    if (st == 0) gShown = url;
    else llOwnerSay("[Market] The screen couldn't show the page (media error " + (string)st + "). Touching the market still works.");
}

notReady(string why) {
    gMarketId = 0;
    label(why, <1.0, 0.8, 0.3>);
}

setTimer() {
    if (gWaiting != []) llSetTimerEvent(1.0);
    else llSetTimerEvent(60.0);
}

// Ask the toucher's HUD to open this market. Region-wide and naming them:
// llRegionSayTo(<avatar>) may not reach a HUD's script.
openFor(key who) {
    if (llListFindList(gWaiting, [who]) != -1) return;   // already asking
    if (!gListen) gListen = llListen(CH_HUD, "", NULL_KEY, "MARKET_ACK|" + (string)gMarketId);
    gWaiting += [who, llGetUnixTime() + ACK_WAIT];
    setTimer();
    llRegionSay(CH_HUD, "MARKET_OPEN|" + (string)gMarketId + "|" + (string)who);
}

stopWaiting(integer i) {
    gWaiting = llDeleteSubList(gWaiting, i, i + 1);
    if (gWaiting == [] && gListen) { llListenRemove(gListen); gListen = 0; }
    setTimer();
}

default {
    state_entry() {
        gOwner = llGetOwner();
        label("Market\n(Starting...)", <1.0, 0.8, 0.3>);
        setTimer();
        register();
    }

    on_rez(integer p) {
        llResetScript();
    }

    changed(integer change) {
        if (change & CHANGED_OWNER) llResetScript();
        if (change & CHANGED_REGION_RESTART) register();
    }

    moving_end() {
        if (gMarketId > 0) register();
    }

    touch_start(integer n) {
        integer i;
        for (i = 0; i < n; ++i) {
            key who = llDetectedKey(i);
            if (gMarketId > 0) openFor(who);
            else if (who == gOwner) {
                gOwnerAsked = TRUE;
                llOwnerSay("[Market] Looking for your market...");
                register();
            }
            else llRegionSayTo(who, 0, "This market isn't set up yet.");
        }
    }

    listen(integer ch, string name, key id, string msg) {
        // Only a HUD answers for its wearer.
        integer i = llListFindList(gWaiting, [llGetOwnerKey(id)]);
        if (i != -1) stopWaiting(i);
    }

    timer() {
        integer now = llGetUnixTime();
        integer i;
        for (i = llGetListLength(gWaiting) - 2; i >= 0; i -= 2) {
            if (now >= llList2Integer(gWaiting, i + 1)) {
                key who = llList2Key(gWaiting, i);
                stopWaiting(i);
                llLoadURL(who, "To shop here, wear your OSFishing HUD (the newest one) and touch the market again. This link opens the OSFishing website.",
                    siteUrl());
            }
        }
        if (now >= gNextCheckIn) register();
    }

    http_response(key id, integer status, list meta, string body) {
        if (id != gRegReq) return;
        gRegReq = NULL_KEY;
        integer market = (integer)jget(body, "market_id");

        if (status == 200 && market > 0) {
            integer first = (gMarketId != market);
            gNextCheckIn = llGetUnixTime() + (integer)CHECK_IN;
            gMarketId = market;
            gKey = jget(body, "screen_key");
            string marketName = jget(body, "name");
            label(marketName, <1.0, 1.0, 1.0>);
            if (first) llOwnerSay("[Market] \"" + marketName + "\" is set up here. Stock it on the Market page of the website.");
            gOwnerAsked = FALSE;
            showScreen();
            return;
        }

        string err = jget(body, "error");
        // No answer worth reading: keep going with what we have, try again later.
        if (status >= 500 || status == 499 || err == "") {
            if (gOwnerAsked) llOwnerSay("[Market] Can't reach OSFishing right now (" + (string)status + "). I'll keep trying.");
            gOwnerAsked = FALSE;
            if (gMarketId == 0) notReady("Market\n(Can't reach OSFishing, retrying)");
            return;
        }
        // The server said no: the owner has something to do.
        notReady("Market\n(Owner: touch to set up)");
        llOwnerSay("[Market] " + err);
        if (status == 409 && gOwnerAsked)
            llLoadURL(gOwner, "Open your market on the OSFishing website, then touch this again.", siteUrl() + "?page=market");
        gOwnerAsked = FALSE;
    }
}
