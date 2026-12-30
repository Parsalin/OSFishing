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

key     gSitter = NULL_KEY;
integer gListen = 0;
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
        llSitTarget(<0.0, 0.0, 0.6>, ZERO_ROTATION);
        llSetText("Prep Table\nSit to chop fish and make things", COLOR, 1.0);
        checkSeat();   // script replaced or reset while someone is at the table
    }

    on_rez(integer p) { llResetScript(); }

    changed(integer change) {
        if (change & CHANGED_OWNER) llResetScript();
        if (change & CHANGED_LINK) checkSeat();
    }

    run_time_permissions(integer perm) {
        if (!(perm & PERMISSION_TRIGGER_ANIMATION) || gSitter == NULL_KEY) return;
        if (llGetInventoryType("prep_idle") == INVENTORY_ANIMATION) llStopAnimation("sit");
        playAnim("prep_idle");
    }

    touch_start(integer n) {
        key who = llDetectedKey(0);
        if (who == gSitter) {   // they closed the page and want it back
            playAnim("prep_idle");   // openPage takes over the timer that would end a chop
            openPage();
        }
        else if (gSitter != NULL_KEY) llRegionSayTo(who, 0, "Someone is using this table.");
        else llRegionSayTo(who, 0, "Sit down to use the table.");
    }

    listen(integer ch, string name, key id, string msg) {
        if (llGetOwnerKey(id) != gSitter) return;   // only the sitter's own HUD
        if (msg == "TABLE_ACK") {
            if (gWaiting == "ack") waitFor("", 0.0);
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
