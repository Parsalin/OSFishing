// ============================================================
// PREP TABLE - sit down to chop fish and make things
// ============================================================
// The table has no menus and never talks to the server. When someone sits,
// it asks their own HUD to open the prep table page, where they are already
// logged in; the HUD tells the server they are here (docs/CRAFTING.md).
// They stand ready at the board, and act out every chop and mix.
//
// CONTENTS (a missing one is skipped):
//   animations: prep_idle, prep_chop, prep_done   (lsl/Animations)
//   sounds:     knife_chop, craft_success, craft_fail   (lsl/Sounds)
//
// Goes in the ROOT prim. The avatar stands on the floor behind the table,
// facing it: the table is measured, so any size works. To adjust, put
// "gap,height,turn" in the description and touch the empty table:
//   gap    metres between the table's edge and the middle of the avatar (0.25)
//   height metres up (or down, negative) from the table's bottom (0)
//   turn   degrees: 180 = the other side, 90 / -90 = the ends (0)
//
// CHANNEL -7710005 (shared with fishing spots and markets):
//   out: TABLE_OPEN|<sitter>    region-wide, for the sitter's HUD
//        TABLE_CLOSE|<sitter>   they got up
//   in:  TABLE_ACK              from that HUD: "I've got it"
//        PREP_DONE|<result>     from that HUD: act it out. result: chop (fish
//                               chopped), made (it worked), mush (it didn't)
// No answer = no (or an old) HUD: they get told to wear one.
// ============================================================

string  SITE_URL = "https://osfishing.flamesfall.net/";
integer CH_HUD   = -7710005;
float   ACK_WAIT = 5.0;     // seconds for the HUD to answer
float   CHOP_SEC = 1.1;     // prep_chop.anim is 1 s; knife_chop has its two strikes
float   DONE_SEC = 1.5;
vector  COLOR    = <0.85, 0.55, 0.3>;
float   HALF_HEIGHT = 0.9;  // typical avatar, until fitSitter measures

key     gSitter = NULL_KEY;
integer gListen = 0;
vector  gStand   = ZERO_VECTOR;   // where the feet go, relative to the root; zero = not measured
string  gAnim    = "";      // animation playing now
string  gResult  = "";      // result of what is being acted out
string  gWaiting = "";      // what the timer is for: "ack", "chop", "done" or nothing

// Switch to animation a ("" = none). The new one starts before the old one
// stops, so the avatar never drops back into a sit in between.
playAnim(string a) {
    if (!(llGetPermissions() & PERMISSION_TRIGGER_ANIMATION)) return;
    if (a != "" && llGetInventoryType(a) != INVENTORY_ANIMATION) a = "";
    if (a == gAnim) return;
    string old = gAnim;
    gAnim = a;
    if (a != "") llStartAnimation(a);
    if (old != "" && llGetInventoryType(old) == INVENTORY_ANIMATION) llStopAnimation(old);
}

// Triggered, so everyone nearby hears it.
playSound(string s, float volume) {
    if (llGetInventoryType(s) == INVENTORY_SOUND) llTriggerSound(s, volume);
}

waitFor(string what, float seconds) {
    gWaiting = what;
    llSetTimerEvent(seconds);
}

// Region-wide and naming them: llRegionSayTo(<avatar>) may not reach a HUD's script.
openPage() {
    waitFor("ack", ACK_WAIT);
    llRegionSay(CH_HUD, "TABLE_OPEN|" + (string)gSitter);
}

// Work out where to stand. Only while nobody sits: a seated avatar counts
// toward the bounding box.
setSeat() {
    float gap = 0.25;
    float height = 0.0;
    float turn = 0.0;
    list d = llParseStringKeepNulls(llGetObjectDesc(), [","], []);
    if (llGetListLength(d) == 3) {
        gap    = (float)llList2String(d, 0);
        height = (float)llList2String(d, 1);
        turn   = (float)llList2String(d, 2);
    }
    list bb = llGetBoundingBox(llGetKey());
    vector lo = llList2Vector(bb, 0);
    vector hi = llList2Vector(bb, 1);
    vector mid = (lo + hi) * 0.5;
    vector half = (hi - lo) * 0.5;
    rotation facing = llEuler2Rot(<0.0, 0.0, turn * DEG_TO_RAD>);
    vector fwd = <1.0, 0.0, 0.0> * facing;
    float back = llFabs(fwd.x) * half.x + llFabs(fwd.y) * half.y + gap;
    gStand = <mid.x, mid.y, lo.z + height> - fwd * back;
    // As BaitGatherPoint: minus the viewer's 0.4 m offset, plus 0.05 up
    llSitTarget(gStand + <0.0, 0.0, HALF_HEIGHT - 0.35>, facing);
}

// Feet on the floor whatever their height. Measured and corrected, because
// grids offset sit targets differently. An avatar's position is its middle.
fitSitter() {
    if (gSitter == NULL_KEY || gStand == ZERO_VECTOR) return;
    integer link = llGetNumberOfPrims();
    while (link > 1 && llGetLinkKey(link) != gSitter) --link;
    vector size = llGetAgentSize(gSitter);
    vector now = llList2Vector(llGetObjectDetails(gSitter, [OBJECT_POS]), 0);
    if (link < 2 || size == ZERO_VECTOR || now == ZERO_VECTOR) return;
    vector off = llGetRootPosition() + gStand * llGetRootRotation() + <0.0, 0.0, size.z * 0.5> - now;
    if (llVecMag(off) < 0.01) return;
    vector local = llList2Vector(llGetLinkPrimitiveParams(link, [PRIM_POS_LOCAL]), 0);
    llSetLinkPrimitiveParamsFast(link, [PRIM_POS_LOCAL, local + off / llGetRootRotation()]);
}

// Someone sat down or got up.
checkSeat() {
    key sitter = llAvatarOnSitTarget();
    if (sitter == gSitter) return;

    if (gSitter != NULL_KEY) {
        llRegionSay(CH_HUD, "TABLE_CLOSE|" + (string)gSitter);
        // Gone from the region: there is no one left to animate
        if (llGetAgentSize(gSitter) != ZERO_VECTOR) playAnim("");
        gAnim = "";
        waitFor("", 0.0);
    }
    if (gListen) { llListenRemove(gListen); gListen = 0; }

    gSitter = sitter;
    if (gSitter == NULL_KEY) {
        llSetText("Prep Table\nSit to chop fish and make things", COLOR, 1.0);
        return;
    }
    llSetText("Prep Table\n(In use)", COLOR, 0.7);
    gListen = llListen(CH_HUD, "", NULL_KEY, "");
    llRequestPermissions(gSitter, PERMISSION_TRIGGER_ANIMATION);
    openPage();
}

default {
    state_entry() {
        if (llAvatarOnSitTarget() == NULL_KEY) setSeat();
        llSetText("Prep Table\nSit to chop fish and make things", COLOR, 1.0);
        checkSeat();   // script replaced or reset while someone is at the table
    }

    on_rez(integer p) { llResetScript(); }

    changed(integer change) {
        if (change & CHANGED_OWNER) llResetScript();
        if (change & CHANGED_LINK) checkSeat();
        if ((change & (CHANGED_LINK | CHANGED_SCALE)) && gSitter == NULL_KEY) setSeat();
    }

    run_time_permissions(integer perm) {
        if (!(perm & PERMISSION_TRIGGER_ANIMATION) || gSitter == NULL_KEY) return;
        if (llGetInventoryType("prep_idle") == INVENTORY_ANIMATION) llStopAnimation("sit");
        playAnim("prep_idle");
        fitSitter();   // the sit has settled by now
    }

    touch_start(integer n) {
        key who = llDetectedKey(0);
        if (who == gSitter) {   // they closed the page and want it back
            playAnim("prep_idle");   // openPage takes over the timer that would end a chop
            openPage();
        }
        else if (gSitter != NULL_KEY) llRegionSayTo(who, 0, "Someone is using this table.");
        else {
            if (who == llGetOwner()) setSeat();   // the description may have changed
            llRegionSayTo(who, 0, "Sit down to use the table.");
        }
    }

    listen(integer ch, string name, key id, string msg) {
        if (llGetOwnerKey(id) != gSitter) return;   // only the sitter's own HUD
        if (msg == "TABLE_ACK") {
            if (gWaiting == "ack") waitFor("", 0.0);
            fitSitter();   // again, in case the sit settled late
        }
        else if (llSubStringIndex(msg, "PREP_DONE") == 0) {
            gResult = llList2String(llParseString2List(msg, ["|"], []), 1);
            if (gWaiting == "chop") return;   // still chopping: just end on the newer result
            playAnim("prep_chop");
            playSound("knife_chop", 0.8);
            waitFor("chop", CHOP_SEC);
        }
    }

    timer() {
        string was = gWaiting;
        waitFor("", 0.0);
        if (gSitter == NULL_KEY) return;
        if (was == "ack") {
            llLoadURL(gSitter, "To use the prep table, wear your OSFishing HUD (the newest one), then touch the table. This link opens the OSFishing website.", SITE_URL);
        }
        else if (was == "chop") {
            playAnim("prep_done");
            if (gResult == "made") playSound("craft_success", 0.7);
            else if (gResult == "mush") playSound("craft_fail", 0.7);
            waitFor("done", DONE_SEC);
        }
        else if (was == "done") playAnim("prep_idle");
    }
}
