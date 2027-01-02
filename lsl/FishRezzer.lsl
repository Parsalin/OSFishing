// ============================================================
// FISH REZZER - goes in the HUD's own prim named "FishRezzer", with the 35 fish
// ============================================================
// Each fish object is named fish_<species number>, holds GameFish.lsl and must be Copy for its owner.
//
// FishingHUD.lsl (root) says what it wants by link message 7710010:
//   LINE|species|name|weight|rarity|bobber key    hooked: put the fish under the bobber
//   PULL|LEFT, RIGHT, THRASH or TIRED             what it does on the line
//   HOLD|species|name|weight|rarity               landed: the same fish goes up in the hand (or a new one)
//   DROP                                          over: it gets away, or the hand comes down
//   WORLD|species|name|weight|rarity|fish id      a fish from My catch, to put down anywhere. One at a time
//   HUNG|1 or 0                                   the server's answer about a trophy: 1 = the board has it now
// It answers by link message 7710011: SAY|text, TROPHY|fish id|board key
//
// A fish comes out knowing only a number (its ticket). It asks who it is, and we tell it.
// ============================================================

integer GAME_CHANNEL = -7710010;    // same in GameFish.lsl
integer FROM_HUD = 7710010;
integer TO_HUD = 7710011;
float CHECK_IN = 6.0;               // no word from the fish this long: the land doesn't allow it

integer gHandTicket;    string gHandMode;    string gHandWho;    key gHand = NULL_KEY;   // on the line or in the hand
integer gWorldTicket;   string gWorldWho;    key gWorld = NULL_KEY;  integer gWorldId;   // out in the world
list gGone;                         // called off before they checked in

integer rez(string species, vector at)
{
    string name = "fish_" + species;
    if (llGetInventoryType(name) != INVENTORY_OBJECT) return 0;
    integer ticket = 1 + (integer)llFrand(2000000000.0);
    llRezObject(name, at, ZERO_VECTOR, ZERO_ROTATION, ticket);
    return ticket;
}

vector me() { return llList2Vector(llGetObjectDetails(llGetOwner(), [OBJECT_POS]), 0); }

vector ahead(float far)
{
    vector f = llRot2Fwd(llList2Rot(llGetObjectDetails(llGetOwner(), [OBJECT_ROT]), 0));
    f.z = 0.0;
    return me() + llVecNorm(f) * far;
}

string who(list a) { return llDumpList2String(llList2List(a, 1, 4), "|"); }     // species|name|weight|rarity

drop()
{
    if (gHand != NULL_KEY)
    {
        if (gHandMode == "LINE") llRegionSayTo(gHand, GAME_CHANNEL, "OFF");
        else llRegionSayTo(gHand, GAME_CHANNEL, "DIE");
    }
    else if (gHandTicket) gGone = llList2List(gGone, -5, -1) + [gHandTicket];       // told when it asks
    gHand = NULL_KEY; gHandTicket = 0;
}

default
{
    state_entry()
    {
        llListen(GAME_CHANNEL, "", NULL_KEY, "");
        llRegionSay(GAME_CHANNEL, "DIE");       // ours from before a reset; other fish don't listen to us
    }
    changed(integer c) { if (c & CHANGED_OWNER) llResetScript(); }

    link_message(integer from, integer num, string m, key id)
    {
        if (num != FROM_HUD) return;
        list a = llParseStringKeepNulls(m, ["|"], []);
        string what = llList2String(a, 0);
        if (what == "PULL") { if (gHand != NULL_KEY) llRegionSayTo(gHand, GAME_CHANNEL, m); }
        else if (what == "DROP") drop();
        else if (what == "LINE")
        {
            drop();
            vector p = me();
            vector way = llList2Vector(llGetObjectDetails(llList2Key(a, 5), [OBJECT_POS]), 0);
            if (way == ZERO_VECTOR) return;
            way -= p;
            if (llVecMag(way) > 8.0) way = llVecNorm(way) * 8.0;    // can't put it further out: it goes there itself
            way.z -= 0.4;
            gHandMode = "LINE"; gHandWho = who(a) + "|0|" + llList2String(a, 5);
            gHandTicket = rez(llList2String(a, 1), p + way);
        }
        else if (what == "HOLD")
        {
            if (gHandMode != "LINE" || llList2String(llParseString2List(gHandWho, ["|"], []), 0) != llList2String(a, 1)) drop();
            gHandMode = "HOLD";
            if (gHand != NULL_KEY && llGetObjectDetails(gHand, [OBJECT_POS]) != []) llRegionSayTo(gHand, GAME_CHANNEL, "HOLD");
            else
            {
                gHand = NULL_KEY; gHandWho = who(a) + "|0|";
                gHandTicket = rez(llList2String(a, 1), ahead(0.6));
            }
        }
        else if (what == "WORLD")
        {
            if (gWorld != NULL_KEY) llRegionSayTo(gWorld, GAME_CHANNEL, "DIE");
            else if (gWorldTicket) gGone = llList2List(gGone, -5, -1) + [gWorldTicket];
            gWorld = NULL_KEY;
            gWorldId = (integer)llList2String(a, 5);
            gWorldWho = who(a) + "|" + (string)gWorldId + "|";
            gWorldTicket = rez(llList2String(a, 1), ahead(1.5));
            if (gWorldTicket == 0) llMessageLinked(LINK_ROOT, TO_HUD, "SAY|This HUD has no " + llList2String(a, 2) + " to put out.", NULL_KEY);
            else llSetTimerEvent(CHECK_IN);
        }
        else if (what == "HUNG" && llList2String(a, 1) == "1" && gWorld != NULL_KEY)
        {
            llRegionSayTo(gWorld, GAME_CHANNEL, "DIE");
            gWorld = NULL_KEY; gWorldTicket = 0;
        }
    }

    listen(integer c, string n, key id, string m)
    {
        if (llGetOwnerKey(id) != llGetOwner()) return;
        list a = llParseString2List(m, ["|"], []);
        string what = llList2String(a, 0);
        integer ticket = (integer)llList2String(a, 1);
        if (what == "WHO")
        {
            if (llListFindList(gGone, [ticket]) != -1) llRegionSayTo(id, GAME_CHANNEL, "GONE|" + (string)ticket);
            else if (ticket == gHandTicket && ticket)
            {
                gHand = id;
                llRegionSayTo(id, GAME_CHANNEL, "YOU|" + (string)ticket + "|" + gHandMode + "|" + gHandWho);
            }
            else if (ticket == gWorldTicket && ticket)
            {
                gWorld = id;
                llRegionSayTo(id, GAME_CHANNEL, "YOU|" + (string)ticket + "|WORLD|" + gWorldWho);
            }
        }
        else if (what == "TROPHY" && id == gWorld && ticket == gWorldId)
            llMessageLinked(LINK_ROOT, TO_HUD, m, NULL_KEY);
    }

    timer()
    {
        llSetTimerEvent(0.0);
        if (gWorld == NULL_KEY && gWorldTicket)
            llMessageLinked(LINK_ROOT, TO_HUD, "SAY|The fish can't be put out here: this land doesn't let you place objects.", NULL_KEY);
    }
}
