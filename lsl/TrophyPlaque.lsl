// ============================================================
// TROPHY PLAQUE - a board that shows one fish
// ============================================================
// Put a fish out from "My catch" on the website and move it onto this board. The fish goes, it becomes a trophy on
// your account, and the board puts out its own copy, which stays. Touch the board to take it down.
//
// Needs: the 35 fish (fish_<species number>, each with GameFish.lsl) in this prim, and a linked prim named
// "Trophy_Text" with TrophyText.lsl for the words. The front of the board is its -X side.
//
// The HUD says what to show, after the server made the fish a trophy. This board never talks to the server.
// ============================================================

integer BOARD_CHANNEL = -7710011;   // same in GameFish.lsl and FishingHUD.lsl
integer GAME_CHANNEL = -7710010;
float NEAR = 0.6;                   // a fish this close to the board is on it

vector FISH_AT = <-0.10, 0.0, 0.18>;        // the middle of the fish, seen from the board
float FISH_TURN = 90.0;                     // nose to the left as you look at it

list gFish;                 // species|name|weight|rarity|region|date|bait|note
key gShown = NULL_KEY;
integer gTicket;
integer gMenu; integer gMenuEar; float gMenuTill;
integer gText = 0;
vector gWas; rotation gTurned;

rotation fishRot() { return llEuler2Rot(<0.0, 0.0, FISH_TURN * DEG_TO_RAD>) * llGetRot(); }
string fishAt() { return (string)(llGetPos() + FISH_AT * llGetRot()) + "|" + (string)fishRot(); }

takeDown()
{
    llRegionSay(GAME_CHANNEL, "DIE");       // only the fish this board put out listen; also one from before a reset
    gShown = NULL_KEY; gTicket = 0;
}

show()
{
    takeDown();
    gWas = llGetPos(); gTurned = llGetRot();
    draw();
    if (gFish == []) return;
    string name = "fish_" + llList2String(gFish, 0);
    if (llGetInventoryType(name) != INVENTORY_OBJECT) { llOwnerSay("This board has no " + llList2String(gFish, 1) + " inside."); return; }
    gTicket = 1 + (integer)llFrand(2000000000.0);
    llRezObject(name, llGetPos() + FISH_AT * llGetRot(), ZERO_VECTOR, fishRot(), gTicket);
}

string at(integer x, integer y, integer size, string colour, string text)
{
    return "PenColour ff" + colour + ";FontSize " + (string)size + ";MoveTo " + (string)x + "," + (string)y + ";Text " + text + ";";
}

string line(integer y, string what, string value)
{
    if (value == "") return "";
    return at(28, y, 22, "a8b4b8", what) + at(210, y, 22, "ffffff", llGetSubString(value, 0, 35));
}

draw()              // 1024 x 512
{
    string d = "PenColour ff14242c;MoveTo 0,0;FillRectangle 1024,512;PenColour ff2f7fa8;MoveTo 0,0;FillRectangle 1024,76;FontName Arial;";
    if (gFish == []) d += at(28, 18, 28, "ffffff", "TROPHY") + at(170, 250, 34, "ffffff", "Put a fish on this board");
    else
    {
        string rarity = llToLower(llList2String(gFish, 3));
        string colour = "e0e0e0";
        integer k = llListFindList(["uncommon", "rare", "epic", "legendary"], [rarity]);
        if (k != -1) colour = llList2String(["5be07a", "5aa8ff", "c77dff", "ff9a33"], k);
        d += at(28, 18, 28, "ffffff", "TROPHY") + at(28, 96, 46, "ffffff", llList2String(gFish, 1))
            + at(28, 184, 46, "6cc3ea", llList2String(gFish, 2) + " lb") + at(560, 196, 34, colour, llToUpper(rarity))
            + line(290, "Caught at", llList2String(gFish, 4)) + line(334, "Date", llList2String(gFish, 5))
            + line(378, "Bait", llList2String(gFish, 6));
        if (llList2String(gFish, 7) != "") d += at(28, 440, 22, "ffe7a8", llList2String(gFish, 7));
    }
    if (gText) llMessageLinked(gText, 4, d, NULL_KEY);
}

integer onBoard(vector p)       // is that point on the board, or a hand's width from it?
{
    vector v = (p - llGetPos()) / llGetRot();
    vector s = llGetScale() * 0.5;
    return llFabs(v.x) < s.x + NEAR && llFabs(v.y) < s.y + NEAR && llFabs(v.z) < s.z + NEAR;
}

default
{
    state_entry()
    {
        integer n = llGetNumberOfPrims();
        while (n > 1) { if (llGetLinkName(n) == "Trophy_Text") gText = n; --n; }
        llListen(BOARD_CHANNEL, "", NULL_KEY, "");
        llListen(GAME_CHANNEL, "", NULL_KEY, "");
        string kept = llLinksetDataRead("trophy");
        if (kept != "") gFish = llParseStringKeepNulls(kept, ["|"], []);
        show();
        llSetTimerEvent(5.0);
    }
    on_rez(integer p) { llResetScript(); }      // the fish of the old place goes by itself when it can't find us
    changed(integer c)
    {
        if (c & CHANGED_OWNER) llLinksetDataDelete("trophy");
        if (c & (CHANGED_OWNER | CHANGED_REGION_START)) llResetScript();
    }

    listen(integer c, string n, key id, string m)
    {
        if (c == gMenu && c != 0)
        {
            if (m == "Take down") { gFish = []; llLinksetDataDelete("trophy"); show(); llRegionSayTo(id, 0, "Taken down. It is still in your trophies."); }
            llListenRemove(gMenuEar); gMenu = 0;
            return;
        }
        if (llGetOwnerKey(id) != llGetOwner()) return;
        list a = llParseStringKeepNulls(m, ["|"], []);
        string what = llList2String(a, 0);
        if (c == GAME_CHANNEL)
        {
            if (what == "WHO" && gTicket && (integer)llList2String(a, 1) == gTicket)
            {
                gShown = id;
                llRegionSayTo(id, GAME_CHANNEL, "YOU|" + (string)gTicket + "|MOUNT|" + llDumpList2String(llList2List(gFish, 0, 3), "|") + "|0||" + fishAt());
            }
            return;
        }
        if (what == "BOARD?")
        {
            list p = llGetObjectDetails(id, [OBJECT_POS, OBJECT_ROT]);
            if (p == []) return;
            vector at = llList2Vector(p, 0);
            vector tail = at - llRot2Fwd(llList2Rot(p, 1)) * 0.4;       // held by the mouth, so look along the body too
            if (onBoard(at) || onBoard(tail)) llRegionSayTo(id, BOARD_CHANNEL, "BOARD");
        }
        else if (what == "HANG" && llGetListLength(a) >= 9)
        {
            gFish = llList2List(a, 1, 8);
            llLinksetDataWrite("trophy", llDumpList2String(gFish, "|"));
            show();
        }
    }

    touch_end(integer n)
    {
        key who = llDetectedKey(0);
        if (gFish == []) { llRegionSayTo(who, 0, "Nothing here yet. Its owner can put a fish out from My catch and move it onto the board."); return; }
        if (who != llGetOwner())
        {
            llRegionSayTo(who, 0, llList2String(gFish, 1) + ", " + llList2String(gFish, 2) + " lb (" + llList2String(gFish, 3) + ")");
            return;
        }
        if (gMenu) llListenRemove(gMenuEar);
        gMenu = -1000 - (integer)llFrand(1000000000.0);
        gMenuEar = llListen(gMenu, "", who, "");
        gMenuTill = llGetTime() + 60.0;
        llDialog(who, "\n" + llList2String(gFish, 1) + ", " + llList2String(gFish, 2) + " lb\n\nTaking it down keeps it in your trophies.", ["Take down", "Close"], gMenu);
    }

    timer()
    {
        if (gMenu && llGetTime() > gMenuTill) { llListenRemove(gMenuEar); gMenu = 0; }
        if (gWas == llGetPos() && gTurned == llGetRot()) return;        // moved: the fish comes along
        gWas = llGetPos(); gTurned = llGetRot();
        if (gShown != NULL_KEY) llRegionSayTo(gShown, GAME_CHANNEL, "AT|" + fishAt());
    }
}
