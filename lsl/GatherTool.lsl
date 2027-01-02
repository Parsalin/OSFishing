// ============================================================
// GATHERING TOOL - a prop in the hand while you gather
// ============================================================
// Goes in the tool object inside a gathering spot (GatherSpot.lsl). The spot
// rezzes it, it asks the sitter if it may be held, and it is gone when they
// get up. Attached temporarily: it never lands in anyone's inventory.
//
// The object must be copy and transfer, or it can't be handed over.
// A copy someone keeps (the spot's "keep") never gets a channel, so there this
// script does nothing: it is simply a hat. Give it modify too, so it can be fitted.
// A kept lantern goes on and off when its owner touches it. A kept ear of corn (corn_munch and
// corn_crunch inside) is munched: three times, and the next touch is a fresh one. So is a
// bread roll (roll_eat and roll_bite inside). A kept seashell (shell_listen and shell_sea inside)
// goes up to the ear, a leech jar (jar_look and jar_clink inside) against the light,
// and a clay fish (fish_show and fish_pat inside) out for everyone to see. A beeswax candle
// (candle_blow, candle_strike, candle_puff inside) is lit, and the next touch blows it out.
// A basket of berries (berry_toss and berry_pop inside) tosses one up, and its owner catches it in the mouth.
// A sprig of herbs goes behind the ear the first time it is worn on the skull; move it as you like.
// So does a shell necklace, round the neck.
//
// On the channel given when it is rezzed:
//   out: WHO   who am I for?          in: FOR|<avatar>
//        ON    held                       OFF   put it away
//        NO    they'd rather not          FIT|<move>|<turn>   their own way of holding it
//                                         DRIP  it comes out of the water
//                                         PUFF  blown across: a cloud of smoke
//                                         FULL  berries in the basket: a lent one starts empty
//                                         DARK, LIGHT   the lantern is covered, or not
// ============================================================

// How it sits in the right hand. The trowel's; useGrip() has the others, by the object's name.
vector   HOLD_POS = <0.088, -0.041, -0.045>;
vector   HOLD_ROT = <4.0, 0.0, 65.0>;     // degrees: handle across the palm, blade low in front of the thumb
// A sprig behind the right ear, from the skull.
vector   EAR_POS  = <-0.101, 0.014, -0.064>;
vector   EAR_ROT  = <17.0, -24.0, 0.0>;
// A necklace, from the neck.
vector   NECK_POS = <0.052, 0.0, -0.056>;
vector   NECK_ROT = <-20.0, 0.0, 90.0>;    // tipped, so the shells lie on the chest
vector   PALM     = <0.0, 0.0, -0.015>;   // it turns around this point, so the handle stays in the hand
integer  WAIT_SEC = 60;                   // to answer the viewer's question

integer  gCh   = 0;
key      gFor  = NULL_KEY;
integer  gEnd  = 0;
vector   gMove = ZERO_VECTOR;
vector   gTurn = ZERO_VECTOR;   // degrees

integer gLit   = TRUE;
integer gWorn  = FALSE;        // a kept lantern or ear was put in the hand before
integer gCloud = 0;            // seconds until the smoke is a thin curl again
integer gBites = 0;            // bands of kernels eaten, from the tip
float   gChewed = 0.0;         // busy with a bite until then

integer isLantern() { return llSubStringIndex(llGetObjectName(), "Lantern") != -1; }

integer isCorn() { return llSubStringIndex(llGetObjectName(), "Corn") != -1; }

integer isBread() { return llSubStringIndex(llGetObjectName(), "Bread") != -1; }

integer isShell() { return llSubStringIndex(llGetObjectName(), "Seashell") != -1; }

integer isJar() { return llSubStringIndex(llGetObjectName(), "Leech Jar") != -1; }

integer isFish() { return llSubStringIndex(llGetObjectName(), "Clay Fish") != -1; }

integer isCandle() { return llSubStringIndex(llGetObjectName(), "Candle") != -1; }

integer isSmoke() { return llSubStringIndex(llGetObjectName(), "Smoke Bundle") != -1; }

integer isSprig() { return llSubStringIndex(llGetObjectName(), "Sprig") != -1; }

integer isNecklace() { return llSubStringIndex(llGetObjectName(), "Necklace") != -1; }

integer isBasket() { return llSubStringIndex(llGetObjectName(), "Basket") != -1; }

// One berry out of a kept basket: up, and down into the mouth. Not in the hand, it falls back in.
// The numbers go with berry_toss.anim: how the basket tips at 0.85 s, and where the mouth is then.
berry(integer worn) {
    float up = 1.7;
    vector pull = <0.0, 0.0, -3.2>;
    if (worn) {
        up = 2.6;
        pull = <0.57, 0.60, -3.2> * llGetRot();
    }
    llParticleSystem([
        PSYS_PART_FLAGS, PSYS_PART_EMISSIVE_MASK, PSYS_SRC_PATTERN, PSYS_SRC_PATTERN_ANGLE_CONE,
        PSYS_SRC_ANGLE_BEGIN, 0.0, PSYS_SRC_ANGLE_END, 0.0,
        PSYS_PART_START_COLOR, <0.68, 0.06, 0.07>, PSYS_PART_START_ALPHA, 1.0,
        PSYS_PART_START_SCALE, <0.07, 0.07, 0.0>, PSYS_PART_MAX_AGE, 1.08, PSYS_SRC_ACCEL, pull,
        PSYS_SRC_BURST_SPEED_MIN, up, PSYS_SRC_BURST_SPEED_MAX, up,
        PSYS_SRC_BURST_RATE, 5.0, PSYS_SRC_BURST_PART_COUNT, 1, PSYS_SRC_MAX_AGE, 0.5]);
}

// Touched: the flick, then (timer) the berry, then the catch.
toss() {
    if (llGetTime() < gChewed) return;
    gChewed = llGetTime() + 4.2;
    gBites = 0;
    float wait = 0.1;
    if (inHand() && llGetInventoryType("berry_toss") == INVENTORY_ANIMATION) {
        llStartAnimation("berry_toss");
        gBites = 1;
        wait = 0.6;         // the viewer draws it a moment later
    }
    llSetTimerEvent(wait);
}

integer inHand() {
    return llGetAttached() == ATTACH_RHAND && (llGetPermissions() & PERMISSION_TRIGGER_ANIMATION)
        && llGetPermissionsKey() == llGetOwner();
}

// Smoke from the upper end of it, `high` above its middle: a thin curl, or a cloud for a moment.
smoke(float high, integer cloud) {
    float size = 0.05;
    if (cloud) size = 0.10;
    llParticleSystem([
        PSYS_PART_FLAGS, PSYS_PART_INTERP_COLOR_MASK | PSYS_PART_INTERP_SCALE_MASK,
        PSYS_SRC_PATTERN, PSYS_SRC_PATTERN_ANGLE_CONE, PSYS_SRC_BURST_RADIUS, high,
        PSYS_SRC_ANGLE_BEGIN, 0.0, PSYS_SRC_ANGLE_END, 0.06 + 0.25 * cloud,
        PSYS_PART_START_COLOR, <0.86, 0.85, 0.82>, PSYS_PART_END_COLOR, <0.95, 0.95, 0.94>,
        PSYS_PART_START_ALPHA, 0.22 + 0.22 * cloud, PSYS_PART_END_ALPHA, 0.0,
        PSYS_PART_START_SCALE, <size, size, 0.0>, PSYS_PART_END_SCALE, <4.0 * size, 4.0 * size, 0.0>,
        PSYS_PART_MAX_AGE, 2.6, PSYS_SRC_ACCEL, <0.0, 0.0, 0.10>,
        PSYS_SRC_BURST_SPEED_MIN, 0.03 + 0.25 * cloud, PSYS_SRC_BURST_SPEED_MAX, 0.08 + 0.55 * cloud,
        PSYS_SRC_BURST_RATE, 0.14 - 0.09 * cloud, PSYS_SRC_BURST_PART_COUNT, 1 + 2 * cloud]);
}

// A kept candle: lit, or blown out. In the hand it goes up to the lips first.
candle() {
    if (llGetTime() < gChewed) return;
    if (!gLit) {
        gChewed = llGetTime() + 1.0;
        llParticleSystem([]);
        if (llGetInventoryType("candle_strike") == INVENTORY_SOUND) llTriggerSound("candle_strike", 0.5);
        light(TRUE);
        return;
    }
    gChewed = llGetTime() + 4.0;
    float wait = 0.1;
    if (llGetAttached() == ATTACH_RHAND && (llGetPermissions() & PERMISSION_TRIGGER_ANIMATION)
        && llGetPermissionsKey() == llGetOwner() && llGetInventoryType("candle_blow") == INVENTORY_ANIMATION) {
        llStartAnimation("candle_blow");
        wait = 1.25;
    }
    llSetTimerEvent(wait);          // the breath
}

// Up to the ear, and the sea; or up against the light. Lying somewhere, it can still be heard.
liftIt() {
    if (llGetTime() < gChewed) return;
    string move = "shell_listen";
    string sound = "shell_sea";
    if (isJar()) { move = "jar_look"; sound = "jar_clink"; }
    else if (isFish()) { move = "fish_show"; sound = "fish_pat"; }
    gChewed = llGetTime() + 6.0;
    if (llGetAttached() == ATTACH_RHAND && (llGetPermissions() & PERMISSION_TRIGGER_ANIMATION)
        && llGetPermissionsKey() == llGetOwner() && llGetInventoryType(move) == INVENTORY_ANIMATION)
        llStartAnimation(move);
    if (llGetInventoryType(sound) == INVENTORY_SOUND) llTriggerSound(sound, 0.5);
}

// Faces: 0, 1, 2 what is eaten, from the tip down; 3 cob and husk, or the last bit of bread.
bites(integer n) {
    gBites = n;
    integer i;
    for (; i < 3; ++i) llSetAlpha((float)(i >= n), i);
}

// The animation (0) and the sound (1) of a bite.
string food(integer i) {
    if (isBread()) return llList2String(["roll_eat", "roll_bite"], i);
    return llList2String(["corn_munch", "corn_crunch"], i);
}

munch() {
    if (llGetTime() < gChewed) return;
    gChewed = llGetTime() + 2.9;
    if (gBites > 2) {
        bites(0);       // a fresh one
        return;
    }
    if (llGetAttached() == ATTACH_RHAND && (llGetPermissions() & PERMISSION_TRIGGER_ANIMATION)
        && llGetPermissionsKey() == llGetOwner() && llGetInventoryType(food(0)) == INVENTORY_ANIMATION)
        llStartAnimation(food(0));
    llSetTimerEvent(0.75);          // the cob is at the mouth
}

// Its faces: 0 flame, 1 glass, 2 brass.
light(integer on) {
    if (isCandle()) {               // 0 flame, 1 wax
        gLit = on;
        llSetLinkPrimitiveParamsFast(LINK_THIS, [PRIM_POINT_LIGHT, on, <1.0, 0.70, 0.36>, 0.7, 5.0, 1.0,
            PRIM_FULLBRIGHT, 0, on, PRIM_GLOW, 0, 0.25 * on, PRIM_COLOR, 0, <1.0, 1.0, 1.0>, (float)on]);
        return;
    }
    if (!isLantern()) return;
    gLit = on;
    llSetLinkPrimitiveParamsFast(LINK_THIS, [PRIM_POINT_LIGHT, on, <1.0, 0.72, 0.40>, 1.0, 7.0, 0.8,
        PRIM_FULLBRIGHT, 0, on, PRIM_GLOW, 0, 0.30 * on, PRIM_COLOR, 0, <1.0, 1.0, 1.0>, (float)on]);
}

useGrip() {
    if (llSubStringIndex(llGetObjectName(), "Hat") != -1) {   // by the brim, level, the crown up
        HOLD_POS = <0.055, -0.067, 0.149>;
        HOLD_ROT = <-63.7, 6.1, -80.9>;
        return;
    }
    if (isCorn()) {                                           // by the stalk, in either hand, the ear out by the thumb
        HOLD_POS = <0.051, 0.0, -0.015>;
        HOLD_ROT = <0.0, 90.0, 0.0>;
        return;
    }
    if (isBread()) {                                          // Matthew's own fit, 19 cm long
        HOLD_POS = <0.083, -0.033, -0.009>;
        HOLD_ROT = <0.0, 76.0, 0.0>;
        return;
    }
    if (isJar()) {                                            // round its belly, upright when the thumb is up
        HOLD_POS = <0.066, -0.005, -0.050>;
        HOLD_ROT = <0.0, 90.0, 0.0>;
        return;
    }
    if (isFish()) {                                           // by the tail, its nose out past the thumb: round the belly the palm hides it
        HOLD_POS = <0.124, -0.025, -0.022>;
        HOLD_ROT = <0.0, 0.0, 0.0>;
        return;
    }
    if (llSubStringIndex(llGetObjectName(), "Clay Wire") != -1) {    // handle across the palm, the bow out by the thumb
        HOLD_POS = <0.095, -0.010, -0.030>;
        HOLD_ROT = <0.0, 0.0, 0.0>;
        return;
    }
    if (isCandle() || isSmoke()) {                            // round it, upright when the thumb is up
        HOLD_POS = <0.060, -0.005, -0.040>;
        HOLD_ROT = <0.0, 90.0, 0.0>;
        if (isSmoke()) HOLD_POS = <0.085, -0.010, -0.030>;
        return;
    }
    if (llSubStringIndex(llGetObjectName(), "Snips") != -1) {      // one handle in the palm, the blades out past the thumb
        HOLD_POS = <0.094, -0.010, -0.030>;
        HOLD_ROT = <0.0, 90.0, 0.0>;
        return;
    }
    if (isBasket()) {                                         // by its handle, hanging straight down
        HOLD_POS = <-0.037, -0.144, -0.064>;
        HOLD_ROT = <-67.6, 22.3, 0.0>;
        return;
    }
    if (isShell()) {                                          // lying in the palm
        HOLD_POS = <0.075, -0.035, -0.010>;
        HOLD_ROT = <0.0, 0.0, 0.0>;
        return;
    }
    if (isLantern()) {                                        // by its ring, hanging straight down
        HOLD_POS = <-0.041, -0.016, -0.110>;
        HOLD_ROT = <-9.3, 23.4, -97.1>;
        return;
    }
    if (llSubStringIndex(llGetObjectName(), "Net") == -1) return;
    HOLD_POS = <0.040, -0.198, -0.067>;
    HOLD_ROT = <0.0, 30.0, 20.0>;
}

// Water running out of it.
drip() {
    llParticleSystem([
        PSYS_PART_FLAGS, PSYS_PART_INTERP_COLOR_MASK,
        PSYS_SRC_PATTERN, PSYS_SRC_PATTERN_EXPLODE, PSYS_SRC_BURST_RADIUS, 0.09,
        PSYS_PART_START_COLOR, <0.90, 0.96, 1.0>, PSYS_PART_END_COLOR, <0.80, 0.92, 1.0>,
        PSYS_PART_START_ALPHA, 0.8, PSYS_PART_END_ALPHA, 0.1,
        PSYS_PART_START_SCALE, <0.03, 0.045, 0.0>, PSYS_PART_MAX_AGE, 0.6, PSYS_SRC_ACCEL, <0.0, 0.0, -2.5>,
        PSYS_SRC_BURST_SPEED_MIN, 0.0, PSYS_SRC_BURST_SPEED_MAX, 0.04,
        PSYS_SRC_BURST_RATE, 0.1, PSYS_SRC_BURST_PART_COUNT, 2, PSYS_SRC_MAX_AGE, 1.6]);
}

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
    state_entry() { light(!isCandle()); }

    // A new copy starts here; rezzed by a spot it gets its channel as the parameter.
    on_rez(integer p) {
        gChewed = 0.0;
        if (llGetAttached()) return;
        useGrip();
        gCh = p;
        if (!gCh) return;   // rezzed by hand, to work on
        gFor = NULL_KEY;
        gEnd = llGetUnixTime() + WAIT_SEC;
        llSetStatus(STATUS_PHANTOM, TRUE);
        light(FALSE);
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
        else if (msg == "DRIP") drip();
        else if (msg == "FULL") {
            if (isBasket()) llSetAlpha(1.0, 0);
        }
        else if (msg == "PUFF") {
            smoke(0.13, TRUE);
            gCloud = 2;
        }
        else if (msg == "DARK") light(FALSE);
        else if (msg == "LIGHT") light(TRUE);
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
        if (!gCh) return;                                     // a kept ear: only the munching
        if (perm & PERMISSION_ATTACH) {
            if (isCorn()) llAttachToAvatarTemp(ATTACH_LHAND);   // peeled with the right
            else llAttachToAvatarTemp(ATTACH_RHAND);
        }
        else {
            llRegionSay(gCh, "NO");
            llDie();
        }
    }

    attach(key id) {
        gChewed = 0.0;      // saved with us when taken off, but llGetTime() starts again
        if (id == NULL_KEY) return;
        if (!gCh) {
            // A kept lantern, the first time in the hand: hanging from the fingers of an arm at rest
            if (isLantern() && !gWorn && llGetAttached() == ATTACH_RHAND) {
                gWorn = TRUE;
                llSetPos(<0.0, -0.16, -0.015>);
                llSetLocalRot(llEuler2Rot(<-90.0, 0.0, 0.0> * DEG_TO_RAD));
            }
            if (isBasket()) {       // the same, from the fingers
                if (!gWorn && llGetAttached() == ATTACH_RHAND) {
                    gWorn = TRUE;
                    llSetPos(<-0.012, -0.135, 0.005>);
                    llSetLocalRot(llEuler2Rot(<-76.4, 7.1, 0.0> * DEG_TO_RAD));
                }
                llRequestPermissions(id, PERMISSION_TRIGGER_ANIMATION);
            }
            if (isSprig() && !gWorn && llGetAttached() == ATTACH_HEAD) {
                gWorn = TRUE;
                llSetPos(EAR_POS);
                llSetLocalRot(llEuler2Rot(EAR_ROT * DEG_TO_RAD));
            }
            if (isNecklace() && !gWorn && llGetAttached() == ATTACH_NECK) {
                gWorn = TRUE;
                llSetPos(NECK_POS);
                llSetLocalRot(llEuler2Rot(NECK_ROT * DEG_TO_RAD));
            }
            if (isCorn() || isBread() || isShell() || isJar() || isFish() || isCandle()) {
                llRequestPermissions(id, PERMISSION_TRIGGER_ANIMATION);
                integer at = llGetAttached();
                if (!gWorn && (at == ATTACH_RHAND || at == ATTACH_LHAND)) {
                    gWorn = TRUE;
                    useGrip();
                    grip();
                }
            }
            return;
        }
        grip();
        llSetLinkAlpha(LINK_SET, 1.0, ALL_SIDES);
        light(TRUE);
        if (isBasket()) llSetAlpha(0.0, 0);                   // its berries
        if (isSmoke()) smoke(0.13, FALSE);
        llRegionSay(gCh, "ON");
        llSetTimerEvent(1.0);
    }

    // Only a kept one: the spot runs the one it lends
    touch_start(integer n) {
        if (gCh || llDetectedKey(0) != llGetOwner()) return;
        if (isLantern()) light(!gLit);
        else if (isCandle()) candle();
        else if (isCorn() || isBread()) munch();
        else if (isBasket()) toss();
        else if (isShell() || isJar() || isFish()) liftIt();
    }

    timer() {
        if (!gCh && isCandle()) {                             // blown out: a last curl of smoke
            llSetTimerEvent(0.0);
            if (!gLit) { llParticleSystem([]); return; }
            light(FALSE);
            if (llGetInventoryType("candle_puff") == INVENTORY_SOUND) llTriggerSound("candle_puff", 0.5);
            smoke(0.045, FALSE);
            llSetTimerEvent(3.0);
            return;
        }
        if (!gCh && isBasket()) {                             // out of the basket, and into the mouth
            llSetTimerEvent(0.0);
            if (gBites < 2) {
                berry(gBites);
                gBites += 2;
                llSetTimerEvent(1.1);
                return;
            }
            llParticleSystem([]);
            if (gBites == 3 && llGetInventoryType("berry_pop") == INVENTORY_SOUND) llTriggerSound("berry_pop", 0.5);
            return;
        }
        if (!gCh) {                                           // a bite of the kept ear
            llSetTimerEvent(0.0);
            if (llGetInventoryType(food(1)) == INVENTORY_SOUND) llTriggerSound(food(1), 0.6);
            bites(gBites + 1);
            return;
        }
        if (llGetAttached()) {
            // The spot is gone or they left some other way: don't stay in the hand
            if (!(llGetAgentInfo(llGetOwner()) & AGENT_SITTING)) llDetachFromAvatar();
            else grip();
            if (gCloud && !(--gCloud)) smoke(0.13, FALSE);
            return;
        }
        if (gFor == NULL_KEY) llRegionSay(gCh, "WHO");
        if (llGetUnixTime() > gEnd) llDie();
    }
}
