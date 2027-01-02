// ============================================================
// LEADERBOARD DISPLAY - Rendered with osSetDynamicTextureData
// ============================================================
// Draws a styled leaderboard on prim face 0.
// Touch → dialog to select scope, metric, water type.
// Auto-refreshes every 5 minutes. Top 10.
// ============================================================

string  gApiUrl = "https://osfishing.flamesfall.net/api/";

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

string fmtWeight(float w) {
    // Round to 2 decimal places
    integer cents = (integer)(w * 100.0 + 0.5);
    integer whole = cents / 100;
    integer dec = cents % 100;
    string ds = (string)dec;
    if (dec < 10) ds = "0" + ds;
    return (string)whole + "." + ds;
}

key     gHttpReq    = NULL_KEY;
string  gMetric     = "weight";
string  gScope      = "world";
string  gWaterType  = "";
string  gScopeName  = "World";
string  gMetricName = "Heaviest Catch";
string  gWaterName  = "All Waters";
string  gRegion     = "";
string  gGridName   = "";

// Spot linking
integer gSpotId     = 0;       // 0 = not linked to a spot
string  gSpotName   = "";
list    gNearbySpots = [];     // Strided: [spot_id, spot_name]
integer CH_SPOT_TO_HUD = -7710005;

integer gDialogCh     = 0;
integer gDialogHandle = 0;
string  gDialogMode   = "";
integer gDialogTick   = 0;
integer gRenderFace   = 0;

list    gEntries = [];  // Each: "name|value|detail"

string  gNote       = "Loading...";   // shown while there are no rows

// The site's water blue, same as the market screen (web/public/market.html)
string COL_BG       = "ff082a66";   // deep water
string COL_FOOT     = "ff061f4d";
string COL_PALE     = "ffcfe6ff";   // small text on blue
string COL_CARD     = "ffffffff";
string COL_TEXT     = "ff082a66";   // on a card
string COL_MUTED    = "ff3f5f92";
string COL_VALUE    = "ff1452b8";
string COL_EMPTY    = "ff103a80";   // a place nobody has taken
string COL_BADGE    = "ffdcebfa";
list   MEDALS       = ["ffffc83d", "ffc3d0de", "ffe0a06c"];
list   RARITY       = ["common", "ff9db0c8", "uncommon", "ff2fae5e", "rare", "ff1f6fe0", "epic", "ff9a45e0", "legendary", "fff08a1c"];

// The picture is a 1024 square (textures must be), but only its top VIEW_H
// lines are used and shown, so the text isn't stretched on a wide board.
// Made for about 4.2 by 2.9; other shapes work, stretched a little.
integer TEX    = 1024;
integer VIEW_H = 714;

fetchLeaderboard() {
    string body = "action=leaderboard&metric=" + gMetric + "&scope=" + gScope + "&limit=10";
    if (gScope == "grid" && gGridName != "") body += "&scope_value=" + llEscapeURL(gGridName);
    else if (gScope == "sim" && gRegion != "") body += "&scope_value=" + llEscapeURL(gRegion) + "&grid_name=" + llEscapeURL(gGridName);   // region names repeat across grids
    if (gWaterType != "") body += "&water_type=" + llEscapeURL(gWaterType);
    if (gSpotId > 0) body += "&spot_id=" + (string)gSpotId;
    gHttpReq = llHTTPRequest(gApiUrl, [HTTP_METHOD, "POST", HTTP_MIMETYPE, "application/x-www-form-urlencoded", HTTP_BODY_MAXLENGTH, 8192], body);
}

string at(integer x, integer y) { return "MoveTo " + (string)x + "," + (string)y + ";"; }

string rect(string col, integer x, integer y, integer w, integer h) {
    return "PenColour " + col + ";" + at(x, y) + "FillRectangle " + (string)w + "," + (string)h + ";";
}

string oval(integer x, integer y, integer w, integer h) {
    return at(x, y) + "FillEllipse " + (string)w + "," + (string)h + ";";
}

// A box with round corners (c = twice the corner's radius).
string box(string col, integer x, integer y, integer w, integer h) {
    integer c = 24;
    return rect(col, x + c / 2, y, w - c, h) + rect(col, x, y + c / 2, w, h - c)
        + oval(x, y, c, c) + oval(x + w - c, y, c, c)
        + oval(x, y + h - c, c, c) + oval(x + w - c, y + h - c, c, c);
}

// Names come from players: a ; would end the drawing command early.
string clean(string s, integer max) {
    s = llDumpList2String(llParseStringKeepNulls(s, [";", "|", "\n"], []), " ");
    if (llStringLength(s) > max) s = llGetSubString(s, 0, max - 3) + "..";
    return s;
}

string words(string col, integer size, integer x, integer y, string s) {
    return "PenColour " + col + ";FontSize " + (string)size + ";" + at(x, y) + "Text " + s + ";";
}

drawLeaderboard() {
    string d = rect(COL_BG, 0, 0, TEX, TEX) + "FontName Arial;FontProp B;";
    integer i;

    // Header: bright water at the top, deeper below (1F6FE0 to 0B3D91)
    list shade = ["ff1f6fe0", "ff1d6ad9", "ff1b66d2", "ff1a61ca", "ff185dc3", "ff1658bc",
                  "ff1454b5", "ff124fae", "ff104ba7", "ff0f469f", "ff0d4298", "ff0b3d91"];
    for (i = 0; i < 12; ++i) d += rect(llList2String(shade, i), 0, i * 8, TEX, 8);

    // The fish
    d += "PenColour " + COL_CARD + ";" + oval(26, 26, 62, 42)
        + "FillPolygon 80,47,106,26,100,47,106,68;"
        + "PenColour " + COL_TEXT + ";" + oval(39, 39, 8, 8);

    string subtitle = gScopeName + "  -  " + gMetricName + "  -  " + gWaterName;
    if (gSpotId > 0 && gSpotName != "") subtitle = clean(gSpotName, 34) + "  -  " + gMetricName;
    d += words(COL_CARD, 38, 126, 8, "Leaderboard");
    d += "FontProp R;" + words(COL_PALE, 20, 128, 58, subtitle) + "FontProp B;";

    // Ten places
    integer count = llGetListLength(gEntries);
    for (i = 0; i < 10; ++i) {
        integer y = 108 + i * 55;
        if (i >= count) d += box(COL_EMPTY, 24, y, 976, 48);
        else {
            list parts = llParseStringKeepNulls(llList2String(gEntries, i), ["|"], []);

            // The card's left edge has the colour of the fish's rarity
            integer r = llListFindList(RARITY, [llList2String(parts, 3)]);
            string edge = "ff7cc4ff";
            if (r != -1) edge = llList2String(RARITY, r + 1);
            d += box(edge, 24, y, 60, 48) + box(COL_CARD, 34, y, 966, 48);

            string medal = COL_BADGE;
            if (i < 3) medal = llList2String(MEDALS, i);
            d += "PenColour " + medal + ";" + oval(50, y + 5, 38, 38);
            integer nx = 62;
            if (i == 9) nx = 54;
            d += words(COL_TEXT, 21, nx, y + 12, (string)(i + 1));

            d += words(COL_TEXT, 24, 106, y + 9, llList2String(parts, 0));
            d += words(COL_VALUE, 24, 560, y + 9, llList2String(parts, 1));
            if (llList2String(parts, 2) != "")
                d += "FontProp R;" + words(COL_MUTED, 20, 740, y + 12, llList2String(parts, 2)) + "FontProp B;";
        }
    }
    if (count == 0) d += words(COL_CARD, 30, 60, 336, gNote);

    // Footer
    d += "FontProp R;" + rect(COL_FOOT, 0, 666, TEX, TEX - 666);
    d += words(COL_PALE, 20, 28, 677, "Touch to change the view");

    float part = (float)VIEW_H / (float)TEX;
    llScaleTexture(1.0, part, gRenderFace);
    llOffsetTexture(0.0, 0.5 - part / 2.0, gRenderFace);
    osSetDynamicTextureDataBlendFace("", "vector", d, "width:" + (string)TEX + ",height:" + (string)TEX, 0, 0, 0, 255, gRenderFace);
}

showMainMenu(key av) {
    gDialogCh = -1 - (integer)llFrand(1000000.0);
    gDialogHandle = llListen(gDialogCh, "", av, "");
    gDialogMode = "main";
    gDialogTick = 30;
    string spotInfo = "";
    if (gSpotId > 0) spotInfo = "\nLinked: " + gSpotName;
    llDialog(av, "\n🏆 Leaderboard\n\n" + gScopeName + " | " + gMetricName + " | " + gWaterName + spotInfo,
             ["Scope", "Metric", "Water", "Spot", "Refresh", "Close"], gDialogCh);
}

default {
    state_entry() {
        gRegion = llGetRegionName();
        gGridName = detectGrid();
        gEntries = [];
        // Establish the listen, ping and timer BEFORE the first render.
        // drawLeaderboard() calls osSetDynamicTextureDataBlendFace, and on a
        // grid that denies it the OSSL Permission Error halts the script — so
        // anything set up after it would never run. Ordered this way, a denial
        // costs the texture but leaves the prim listening and fetching.
        llSetText("", ZERO_VECTOR, 0.0);
        llListen(CH_SPOT_TO_HUD, "", NULL_KEY, "");  // Listen for nearby spots
        // Ping for spots by sending on spot channel
        llRegionSay(CH_SPOT_TO_HUD, "LEADERBOARD_PING");
        llSetTimerEvent(300.0);
        fetchLeaderboard();
        drawLeaderboard();
    }

    touch_start(integer n) { showMainMenu(llDetectedKey(0)); }

    listen(integer ch, string name, key id, string msg) {
        // Listen for SPOT broadcasts from fishing spots
        if (ch == CH_SPOT_TO_HUD) {
            list parts = llParseString2List(msg, ["|"], []);
            if (llList2String(parts, 0) == "SPOT") {
                integer sid = (integer)llList2String(parts, 1);
                string sname = llList2String(parts, 2);
                // Add to nearby spots if not already there
                integer idx = llListFindList(gNearbySpots, [(string)sid]);
                if (idx == -1) {
                    gNearbySpots += [(string)sid, sname];
                    // Keep max 8 spots (16 entries in strided list)
                    if (llGetListLength(gNearbySpots) > 16) {
                        gNearbySpots = llList2List(gNearbySpots, 2, -1);
                    }
                }
            }
            return;
        }

        if (ch != gDialogCh) return;
        gDialogTick = 0;

        if (gDialogMode == "main") {
            if (msg == "Scope") {
                gDialogMode = "scope"; gDialogTick = 30;
                llDialog(id, "Select scope:", ["World", "Grid", "Sim", "Back"], gDialogCh);
            } else if (msg == "Metric") {
                gDialogMode = "metric"; gDialogTick = 30;
                llDialog(id, "Rank by:", ["Heaviest", "Most Caught", "Back"], gDialogCh);
            } else if (msg == "Water") {
                gDialogMode = "water"; gDialogTick = 30;
                llDialog(id, "Filter by water:", ["All Waters", "Pond", "River", "Lake", "Ocean", "Back"], gDialogCh);
            } else if (msg == "Spot") {
                gDialogMode = "spot"; gDialogTick = 30;
                // Build spot list for dialog
                list buttons = ["All Spots"];
                integer i;
                integer count = llGetListLength(gNearbySpots) / 2;
                for (i = 0; i < count && i < 8; i++) {
                    string sn = llList2String(gNearbySpots, i * 2 + 1);
                    if (llStringLength(sn) > 20) sn = llGetSubString(sn, 0, 19);
                    buttons += [sn];
                }
                buttons += ["Back"];
                string info = "Link to a fishing spot:";
                if (count == 0) info += "\n\nNo spots found nearby. Place the leaderboard near a fishing spot.";
                llDialog(id, info, buttons, gDialogCh);
            } else if (msg == "Refresh") {
                fetchLeaderboard(); llListenRemove(gDialogHandle); gDialogHandle = 0;
            } else { llListenRemove(gDialogHandle); gDialogHandle = 0; }
        }
        else if (gDialogMode == "scope") {
            if (msg == "World") { gScope = "world"; gScopeName = "World"; }
            else if (msg == "Grid") { gScope = "grid"; gScopeName = "Grid"; }
            else if (msg == "Sim") { gScope = "sim"; gScopeName = "Sim"; }
            else if (msg == "Back") { showMainMenu(id); return; }
            fetchLeaderboard(); llListenRemove(gDialogHandle); gDialogHandle = 0;
        }
        else if (gDialogMode == "metric") {
            if (msg == "Heaviest") { gMetric = "weight"; gMetricName = "Heaviest Catch"; }
            else if (msg == "Most Caught") { gMetric = "catches"; gMetricName = "Most Caught"; }
            else if (msg == "Back") { showMainMenu(id); return; }
            fetchLeaderboard(); llListenRemove(gDialogHandle); gDialogHandle = 0;
        }
        else if (gDialogMode == "water") {
            if (msg == "All Waters") { gWaterType = ""; gWaterName = "All Waters"; }
            else if (msg == "Pond") { gWaterType = "pond"; gWaterName = "Pond"; }
            else if (msg == "River") { gWaterType = "river"; gWaterName = "River"; }
            else if (msg == "Lake") { gWaterType = "lake"; gWaterName = "Lake"; }
            else if (msg == "Ocean") { gWaterType = "ocean"; gWaterName = "Ocean"; }
            else if (msg == "Back") { showMainMenu(id); return; }
            fetchLeaderboard(); llListenRemove(gDialogHandle); gDialogHandle = 0;
        }
        else if (gDialogMode == "spot") {
            if (msg == "All Spots") {
                gSpotId = 0; gSpotName = "";
            } else if (msg == "Back") {
                showMainMenu(id); return;
            } else {
                // Find spot by name
                integer i;
                integer count = llGetListLength(gNearbySpots) / 2;
                for (i = 0; i < count; i++) {
                    string sn = llList2String(gNearbySpots, i * 2 + 1);
                    if (llStringLength(sn) > 20) sn = llGetSubString(sn, 0, 19);
                    if (sn == msg) {
                        gSpotId = (integer)llList2String(gNearbySpots, i * 2);
                        gSpotName = llList2String(gNearbySpots, i * 2 + 1);
                        jump spot_found;
                    }
                }
                @spot_found;
            }
            fetchLeaderboard(); llListenRemove(gDialogHandle); gDialogHandle = 0;
        }
    }

    http_response(key req, integer status, list meta, string body) {
        if (req != gHttpReq) return;

        // No answer: keep showing the last list
        if (status != 200) {
            gNote = "Can't reach OSFishing. Trying again soon.";
            if (gEntries == []) drawLeaderboard();
            return;
        }
        gEntries = [];
        gNote = "Nobody is on this board yet. Go fishing!";

        string lbJson = llJsonGetValue(body, ["leaderboard"]);
        if (lbJson == JSON_INVALID || lbJson == "[]") { drawLeaderboard(); return; }

        integer i = 0;
        while (i < 10) {
            string entry = llJsonGetValue(lbJson, [i]);
            if (entry == JSON_INVALID) jump pdone;

            string pn = llJsonGetValue(entry, ["display_name"]);
            if (pn == JSON_INVALID) pn = llJsonGetValue(entry, ["username"]);
            if (pn == JSON_INVALID) pn = "???";

            string val; string det; string rar = "";
            if (gMetric == "weight") {
                float w = (float)llJsonGetValue(entry, ["weight"]);
                val = fmtWeight(w) + " lb";
                det = llJsonGetValue(entry, ["fish_name"]);
                if (det == JSON_INVALID) det = "";
                rar = llJsonGetValue(entry, ["rarity_name"]);
            } else {
                val = llJsonGetValue(entry, ["total_catches"]);
                if (val == JSON_INVALID) val = "0";
                val += " fish";
                float bw = (float)llJsonGetValue(entry, ["best_weight"]);
                det = "best " + fmtWeight(bw) + " lb";
            }
            gEntries += [clean(pn, 22) + "|" + val + "|" + clean(det, 18) + "|" + rar];
            i++;
        }
        @pdone;
        drawLeaderboard();
        llSetTimerEvent(300.0);
    }

    timer() {
        if (gDialogTick > 0) {
            gDialogTick--;
            if (gDialogTick == 0 && gDialogHandle != 0) {
                llListenRemove(gDialogHandle); gDialogHandle = 0;
            }
        }
        // Skip refresh if region is empty
        if (llGetListLength(llGetAgentList(AGENT_LIST_REGION, [])) == 0) return;
        fetchLeaderboard();
    }

    on_rez(integer param) { llResetScript(); }
    changed(integer change) { if (change & (CHANGED_REGION | CHANGED_OWNER)) llResetScript(); }
}
