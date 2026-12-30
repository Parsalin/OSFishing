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
// WHERE THE AVATAR STANDS (done the AVsitter way: the seated avatar is a link,
// and is put at an exact position and rotation once the pose is playing).
// Until it's set, a guess from the table's size: on the floor behind it.
// To set it: the owner sits down, HOLDS a click on the table for a second, and
// moves themselves with the menu. Every step is saved, survives resets and
// goes with copies. The feet are what's saved, so any height stands right.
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
float   LONG_PRESS = 1.0;   // seconds held = the owner's adjust menu
list    STEPS = [0.05, 0.25, 0.01];   // metres; turns are 100 degrees per metre

key     gSitter = NULL_KEY;
integer gListen = 0;
vector  gStand   = ZERO_VECTOR;   // where the feet go, relative to the root
float   gTurn    = 0.0;     // which way they face, degrees, relative to the root
integer gStep    = 0;       // which of STEPS the menu uses
integer gMenuCh  = 0;
integer gMenu    = 0;       // listen handle while the adjust menu is open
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

// First guess: on the floor behind the table, facing it (+X of the root).
guessSeat() {
    list bb = llGetBoundingBox(llGetKey());
    vector lo = llList2Vector(bb, 0);
    vector hi = llList2Vector(bb, 1);
    gStand = <lo.x - 0.25, (lo.y + hi.y) * 0.5, lo.z>;
    gTurn = 0.0;
}

// Where to stand, saved or guessed, and a sit target close to it (minus the
// viewer's 0.4 m offset, plus 0.05 up). placeSitter does the exact placing.
setSeat() {
    list saved = llParseString2List(llLinksetDataRead("seat"), ["|"], []);
    if (llGetListLength(saved) == 2) {
        gStand = (vector)llList2String(saved, 0);
        gTurn  = (float)llList2String(saved, 1);
    }
    else guessSeat();
    vector   pos = gStand + <0.0, 0.0, 0.9>;   // the middle of a typical avatar
    rotation rot = llEuler2Rot(<0.0, 0.0, gTurn * DEG_TO_RAD>);
    if (llGetLinkNumber() > 1) {               // the target is relative to this prim
        pos = (pos - llGetLocalPos()) / llGetLocalRot();
        rot = rot / llGetLocalRot();
    }
    llSitTarget(pos - <0.0, 0.0, 0.35>, rot);
}

// The seated avatar is one of the last links: set its position (its middle)
// and rotation outright, relative to the root.
placeSitter() {
    vector size = llGetAgentSize(gSitter);
    if (gSitter == NULL_KEY || size == ZERO_VECTOR) return;
    integer link = llGetNumberOfPrims();
    while (link > 1 && llGetLinkKey(link) != gSitter) --link;
    if (link < 2) return;
    llSetLinkPrimitiveParamsFast(link, [
        PRIM_ROT_LOCAL, llEuler2Rot(<0.0, 0.0, gTurn * DEG_TO_RAD>),
        PRIM_POS_LOCAL, gStand + <0.0, 0.0, size.z * 0.5>]);
}

closeMenu() {
    if (gMenu) llListenRemove(gMenu);
    gMenu = 0;
}

adjustMenu() {
    if (!gMenu) {
        gMenuCh = -1000000 - (integer)llFrand(1000000.0);
        gMenu = llListen(gMenuCh, "", gSitter, "");
    }
    float step = llList2Float(STEPS, gStep);
    llDialog(gSitter, "Move yourself to where players should stand. Each step is saved.\n\nStep: "
        + (string)llRound(step * 100.0) + " cm, turns " + (string)llRound(step * 100.0) + " degrees",
        ["Step size", "Start over", "Done", "Down", " ", "Up", "Left", "Back", "Right", "Turn left", "Forward", "Turn right"], gMenuCh);
}

// One press in the adjust menu. Directions are the avatar's own.
adjust(string what) {
    if (what == "Done") {
        closeMenu();
        llRegionSayTo(gSitter, 0, "Saved. Standing spot: " + (string)gStand + ", turn " + (string)llRound(gTurn));
        return;
    }
    if (what == "Step size") gStep = (gStep + 1) % 3;
    else if (what == "Start over") {
        llLinksetDataDelete("seat");
        guessSeat();
        placeSitter();
    }
    else if (what != " ") {
        float step = llList2Float(STEPS, gStep);
        vector move = ZERO_VECTOR;
        if (what == "Forward")         move.x = step;
        else if (what == "Back")       move.x = -step;
        else if (what == "Left")       move.y = step;
        else if (what == "Right")      move.y = -step;
        else if (what == "Up")         move.z = step;
        else if (what == "Down")       move.z = -step;
        else if (what == "Turn left")  gTurn += step * 100.0;
        else if (what == "Turn right") gTurn -= step * 100.0;
        gStand += move * llEuler2Rot(<0.0, 0.0, gTurn * DEG_TO_RAD>);
        llLinksetDataWrite("seat", (string)gStand + "|" + (string)gTurn);
        placeSitter();
    }
    adjustMenu();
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
        closeMenu();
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
        setSeat();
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
        placeSitter();
    }

    touch_start(integer n) {
        llResetTime();
    }

    touch_end(integer n) {
        key who = llDetectedKey(0);
        if (who == gSitter) {
            if (who == llGetOwner() && llGetTime() >= LONG_PRESS) { adjustMenu(); return; }
            playAnim("prep_idle");   // openPage takes over the timer that would end a chop
            openPage();              // they closed the page and want it back
        }
        else if (gSitter != NULL_KEY) llRegionSayTo(who, 0, "Someone is using this table.");
        else llRegionSayTo(who, 0, "Sit down to use the table.");
    }

    listen(integer ch, string name, key id, string msg) {
        if (ch == gMenuCh && gMenu) {
            if (id == gSitter && id == llGetOwner()) adjust(msg);
            return;
        }
        if (llGetOwnerKey(id) != gSitter) return;   // only the sitter's own HUD
        if (msg == "TABLE_ACK") {
            if (gWaiting == "ack") waitFor("", 0.0);
            placeSitter();   // again, in case the sit settled late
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
