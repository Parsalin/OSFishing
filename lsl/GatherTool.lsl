// ============================================================
// GATHERING TOOL - a prop in the hand while you gather
// ============================================================
// Goes in the tool object inside a gathering spot (GatherSpot.lsl). The spot
// rezzes it, it asks the sitter if it may be held, and it is gone when they
// get up. Attached temporarily: it never lands in anyone's inventory.
//
// The object must be copy and transfer, or it can't be handed over.
//
// On the channel given when it is rezzed:
//   out: WHO   who am I for?          in: FOR|<avatar>
//        ON    held                       OFF   put it away
//        NO    they'd rather not          FIT|<move>|<turn>   their own way of holding it
// ============================================================

// How it sits in the right hand
vector   HOLD_POS = <0.088, -0.041, -0.045>;
vector   HOLD_ROT = <4.0, 0.0, 65.0>;     // degrees: handle across the palm, blade low in front of the thumb
vector   PALM     = <0.0, 0.0, -0.015>;   // it turns around this point, so the handle stays in the hand
integer  WAIT_SEC = 60;                   // to answer the viewer's question

integer  gCh   = 0;
key      gFor  = NULL_KEY;
integer  gEnd  = 0;
vector   gMove = ZERO_VECTOR;
vector   gTurn = ZERO_VECTOR;   // degrees

// Turn it into the grip. Attaching can put it back to how it was lying, and it
// can get knocked, so the timer calls this again while it is held.
grip() {
    rotation turn = llEuler2Rot(gTurn * DEG_TO_RAD);
    rotation want = llEuler2Rot(HOLD_ROT * DEG_TO_RAD) * turn;
    vector at = PALM + (HOLD_POS - PALM) * turn + gMove;
    if (llVecDist(llGetLocalPos(), at) > 0.002) llSetPos(at);
    if (llAngleBetween(llGetLocalRot(), want) > 0.01) llSetLocalRot(want);
}

default {
    // A new copy starts here; rezzed by a spot it gets its channel as the parameter.
    on_rez(integer p) {
        if (llGetAttached()) return;
        gCh = p;
        if (!gCh) return;   // rezzed by hand, to work on
        gFor = NULL_KEY;
        gEnd = llGetUnixTime() + WAIT_SEC;
        llSetStatus(STATUS_PHANTOM, TRUE);
        llSetLinkAlpha(LINK_SET, 0.0, ALL_SIDES);   // not seen floating while they decide
        llListen(gCh, "", NULL_KEY, "");
        llRegionSay(gCh, "WHO");
        llSetTimerEvent(2.0);
    }

    listen(integer ch, string name, key id, string msg) {
        if (msg == "OFF") {
            if (llGetAttached()) llDetachFromAvatar();
            else llDie();
        }
        else if (llSubStringIndex(msg, "FIT|") == 0) {
            list p = llParseStringKeepNulls(msg, ["|"], []);
            gMove = (vector)llList2String(p, 1);
            gTurn = (vector)llList2String(p, 2);
            if (llGetAttached()) grip();
        }
        else if (llSubStringIndex(msg, "FOR|") == 0 && gFor == NULL_KEY) {
            gFor = (key)llGetSubString(msg, 4, -1);
            if (gFor == NULL_KEY) llDie();
            else llRequestPermissions(gFor, PERMISSION_ATTACH);
        }
    }

    run_time_permissions(integer perm) {
        if (perm & PERMISSION_ATTACH) llAttachToAvatarTemp(ATTACH_RHAND);
        else {
            llRegionSay(gCh, "NO");
            llDie();
        }
    }

    attach(key id) {
        if (id == NULL_KEY || !gCh) return;
        grip();
        llSetLinkAlpha(LINK_SET, 1.0, ALL_SIDES);
        llRegionSay(gCh, "ON");
        llSetTimerEvent(1.0);
    }

    timer() {
        if (llGetAttached()) {
            // The spot is gone or they left some other way: don't stay in the hand
            if (!(llGetAgentInfo(llGetOwner()) & AGENT_SITTING)) llDetachFromAvatar();
            else grip();
            return;
        }
        if (gFor == NULL_KEY) llRegionSay(gCh, "WHO");
        if (llGetUnixTime() > gEnd) llDie();
    }
}
