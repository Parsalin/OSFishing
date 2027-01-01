// SimOwnerCheck: goes in the root prim of the fishing HUD, next to FishingHUD.
//
// Asks the sim one question: does the person wearing this own the sim? If so
// it tells the HUD script, which tells the server (signed), and the sim shows
// up under "My spots" on their website.
//
// The question is llManageEstateAccess(0, <wearer>): "let this person onto the
// estate". The sim refuses (0) unless the wearer owns the estate. The owner
// always has access already, so for them it answers 1 and changes nothing.
// KEEP THE FIRST NUMBER AT 0. Other numbers remove people or ban them.
//
// This is a script of its own so that a grid without that function only loses
// this, never the HUD. Say /simowner to check by hand and see the answer.

integer LINK_SIM_OWNER = 7710009;   // link message to FishingHUD
float   SETTLE         = 20.0;      // let the HUD connect first

integer ownsSim() {
    return llManageEstateAccess(0, llGetOwner());
}

tell() {
    llMessageLinked(LINK_THIS, LINK_SIM_OWNER, llGetRegionName(), llGetOwner());
}

default {
    state_entry() {
        llListen(0, "", llGetOwner(), "/simowner");
        if (llGetAttached()) llSetTimerEvent(SETTLE);
    }

    on_rez(integer p) { llResetScript(); }

    attach(key id) {
        if (id) llResetScript();
    }

    changed(integer change) {
        if (change & CHANGED_OWNER) llResetScript();
        if (change & (CHANGED_REGION | CHANGED_REGION_RESTART)) {
            if (llGetAttached()) llSetTimerEvent(SETTLE);
        }
    }

    timer() {
        llSetTimerEvent(0.0);
        if (ownsSim()) tell();
    }

    listen(integer channel, string name, key id, string message) {
        if (ownsSim()) {
            llOwnerSay("Yes, you own this sim (" + llGetRegionName() + "). It will be on your My spots page in a moment.");
            tell();
        } else {
            llOwnerSay("This sim says you are not its owner (" + llGetRegionName() + ").");
        }
    }
}
