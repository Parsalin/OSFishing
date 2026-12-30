// ============================================================
// PREP TABLE - sit down to chop fish and make things
// ============================================================
// The table has no menus and never talks to the server. When someone sits,
// it asks their own HUD to open the prep table page, where they are already
// logged in; the HUD tells the server they are here (docs/CRAFTING.md).
// While the page chops or makes something, the avatar acts it out.
//
// CONTENTS: prep_chop, prep_done (animations; a missing one is skipped)
//
// CHANNEL -7710005 (shared with fishing spots and markets):
//   out: TABLE_OPEN|<sitter>    region-wide, for the sitter's HUD
//        TABLE_CLOSE|<sitter>   they got up
//   in:  TABLE_ACK              from that HUD: "I've got it"
//        PREP_DONE              from that HUD: act it out
// No answer = no (or an old) HUD: they get told to wear one.
// ============================================================

string  SITE_URL = "https://osfishing.flamesfall.net/";
integer CH_HUD   = -7710005;
float   ACK_WAIT = 5.0;     // seconds for the HUD to answer
float   CHOP_SEC = 2.0;
float   DONE_SEC = 1.5;
vector  COLOR    = <0.85, 0.55, 0.3>;

key     gSitter = NULL_KEY;
integer gListen = 0;
string  gWaiting = "";      // what the timer is for: "ack", "chop", "done" or nothing

startAnim(string a) {
    if (llGetInventoryType(a) != INVENTORY_ANIMATION) return;
    if (llGetPermissions() & PERMISSION_TRIGGER_ANIMATION) llStartAnimation(a);
}

stopAnim(string a) {
    if (llGetInventoryType(a) != INVENTORY_ANIMATION) return;
    if (llGetPermissions() & PERMISSION_TRIGGER_ANIMATION) llStopAnimation(a);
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

default {
    state_entry() {
        llSitTarget(<0.0, 0.0, 0.6>, ZERO_ROTATION);
        llSetText("Prep Table\nSit to chop fish and make things", COLOR, 1.0);
    }

    on_rez(integer p) { llResetScript(); }

    changed(integer change) {
        if (change & CHANGED_OWNER) llResetScript();
        if (!(change & CHANGED_LINK)) return;
        key sitter = llAvatarOnSitTarget();
        if (sitter == gSitter) return;

        if (gSitter != NULL_KEY) {
            llRegionSay(CH_HUD, "TABLE_CLOSE|" + (string)gSitter);
            stopAnim("prep_chop");
            stopAnim("prep_done");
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

    touch_start(integer n) {
        key who = llDetectedKey(0);
        if (who == gSitter) openPage();   // they closed the page and want it back
        else if (gSitter != NULL_KEY) llRegionSayTo(who, 0, "Someone is using this table.");
        else llRegionSayTo(who, 0, "Sit down to use the table.");
    }

    listen(integer ch, string name, key id, string msg) {
        if (llGetOwnerKey(id) != gSitter) return;   // only the sitter's own HUD
        if (msg == "TABLE_ACK") {
            if (gWaiting == "ack") waitFor("", 0.0);
        }
        else if (msg == "PREP_DONE") {
            if (gWaiting == "chop" || gWaiting == "done") return;   // already at it
            startAnim("prep_chop");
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
            stopAnim("prep_chop");
            startAnim("prep_done");
            waitFor("done", DONE_SEC);
        }
        else if (was == "done") stopAnim("prep_done");
    }
}
