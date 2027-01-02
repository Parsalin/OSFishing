// Swims an animesh fish around the tank it is in: slow circles, and now and then it picks a spot, turns to it
// and shoots there in a straight line. Use it instead of FishMoves.lsl.
// Pace, turning and darts go by the fish's length. Three swim their own way, known by their animation's name:
//   turtle: a push and a glide with each stroke, no darts, and up to the top now and then for air
//   jellyfish: each squeeze pushes it along the way its bell points, and it sinks a little all the time
//   flounder: flat on its side, near the bottom
// Koi also school: now and then one leads, others in the same tank follow the way it went, each in its own place
// behind it. They drop out by themselves, and after a minute or so the school breaks up. More kinds: SCHOOLS.
// They also rush at food thrown on the water (KoiFood.lsl).
// The tank needs TankInfo.lsl. Put the fish anywhere inside the glass: it finds the tank and its size by itself.
// The fish must face +X, have "Animated Mesh" ticked and hold an animation ending in _swim.

integer CHANNEL = -7340211;     // same in TankInfo.lsl
integer SCHOOL_CHANNEL = -7340212;
list SCHOOLS = ["koi"];         // fish whose animation name holds one of these swim together
float SCHOOL_MIN = 45.0;        // seconds a school lasts: at least this, plus up to SCHOOL_MORE
float SCHOOL_MORE = 60.0;
float ALONE_MIN = 20.0;         // seconds alone before a fish leads or follows again, plus up to ALONE_MORE
float ALONE_MORE = 35.0;
// places behind the leader: metres back, to the side and up, for a fish 0.6 m long
list PLACES = [<0.7, 0.45, 0.1>, <0.8, -0.5, -0.15>, <1.3, 0.05, 0.3>, <1.5, 0.9, -0.2>, <1.6, -0.9, 0.15>,
    <2.0, -0.25, -0.35>, <2.2, 0.55, 0.25>, <2.7, -0.7, -0.1>, <2.8, 0.1, 0.05>];
float EAT_MIN = 6.0;             // seconds a feeding lasts: at least this, plus up to EAT_MORE
float EAT_MORE = 4.0;
float DART_MIN = 15.0;          // seconds between darts: at least this...
float DART_MORE = 20.0;         // ...plus up to this much more
float STEP = 0.5;               // seconds per piece of a circle
integer STEPS = 8;              // pieces planned at a time
integer FISH = 0; integer TURTLE = 1; integer JELLY = 2; integer FLAT = 3;

key gTank = NULL_KEY;           // the tank we are in, and its inside
vector gCentre;
float gInner;
float gBottom;
float gTop;
float gHeard;                   // when it last answered
float gAsked = -100.0;

float gReach;                   // how far from the middle the nose may go: the tail needs room to swing
float gLow;
float gHigh;
float gSlow;
float gFast;

integer gKind;
float gTurn;                    // radians a second
float gSteep;                   // steepest climb, rise over run
float gBeat;                    // turtle and jellyfish: seconds a stroke, and how much of that is the push
float gPush;
float gBeat0;                   // when a push began
integer gAir;                   // turtle: on its way up to breathe
integer gEar;

integer gWay = 1;               // 1 = anticlockwise, -1 = clockwise
float gRing;                    // circle and depth being swum
float gDepth;
float gNextDart;

vector gP;                      // where the plan has got to
rotation gQ;
float gYaw;
float gSlope;                   // rise over run; jellyfish: how far its bell leans, radians
list gPlan;
float gTime;

float clamp(float v, float lo, float hi) { if (v < lo) return lo; if (v > hi) return hi; return v; }
float wrap(float a) { while (a > PI) a -= TWO_PI; while (a < -PI) a += TWO_PI; return a; }

// Nose up by rise over run, then turned to the heading. Not one llEuler2Rot(<0, pitch, yaw>): that turns first and
// then tilts towards the east whatever the heading, so a fish climbing westwards points its nose down.
rotation facing(float rise, float run, float yaw)
{
    rotation q = llEuler2Rot(<0.0, -llAtan2(rise, run), 0.0>) * llEuler2Rot(<0.0, 0.0, yaw>);
    if (gKind == FLAT) q = llEuler2Rot(<PI_BY_TWO, 0.0, 0.0>) * q;     // right side down, eyes up
    return q;
}

play(string ending)
{
    integer i = llGetInventoryNumber(INVENTORY_ANIMATION);
    while (i-- > 0)
    {
        string name = llGetInventoryName(INVENTORY_ANIMATION, i);
        if (llSubStringIndex(name, "turtle") != -1) gKind = TURTLE;
        else if (llSubStringIndex(name, "jellyfish") != -1) gKind = JELLY;
        else if (llSubStringIndex(name, "flounder") != -1) gKind = FLAT;
        integer k = llGetListLength(SCHOOLS);
        while (k-- > 0) if (llSubStringIndex(name, llList2String(SCHOOLS, k)) != -1) gSchool = llList2String(SCHOOLS, k);
        if (llSubStringIndex(name, ending) != -1) llStartObjectAnimation(name);
        else llStopObjectAnimation(name);
    }
}

integer isInside(vector p, vector c, float inner, float bottom, float top)
{
    return p.z > bottom && p.z < top && llVecDist(<p.x, p.y, 0.0>, <c.x, c.y, 0.0>) < inner;
}

newRing()
{
    gRing = gReach * (0.6 + llFrand(0.35));
    gDepth = gLow + llFrand(gHigh - gLow);
}

fit()       // the tank's size and the fish's length decide everything else
{
    vector s = llGetScale();
    float h = gTop - gBottom;
    gReach = gInner * 0.95 - s.x;
    if (gReach < gInner * 0.25) gReach = gInner * 0.25;
    gHigh = gBottom + h * 0.8;
    gLow = gBottom + h * 0.12;
    if (gLow < gBottom + s.z) gLow = gBottom + s.z;     // room for a deep body, or tentacles
    if (gLow > gHigh) gLow = gHigh;
    if (gKind == FLAT) gHigh = gLow + (gHigh - gLow) * 0.2;
    gSlow = clamp(0.25 + s.x * 0.25, 0.1, clamp(gReach * 0.12, 0.1, 0.8));
    gFast = clamp(1.5 + s.x * 4.0, 0.8, clamp(gReach * 0.9, 0.8, 4.0));
    gTurn = clamp(1.05 - s.x * 0.25, 0.5, 1.0);
    gSteep = 0.3;
    if (gKind == TURTLE) { gSlow *= 0.6; gTurn = 0.45; gSteep = 0.5; gBeat = 1.2; gPush = 0.5; }    // beats as in the animations
    if (gKind == JELLY) { gTurn = 0.3; gBeat = 2.0; gPush = 0.72; }
    newRing();
}

add(vector p, rotation q, float t)
{
    t = (float)llRound(t * 100.0) * 0.01;
    gPlan += [p - gP, q / gQ, t];
    gP = p; gQ = q; gTime += t;
}

planDart()
{
    vector to; vector d; float flat; integer tries;
    do
    {
        float a = llFrand(TWO_PI);
        float r = gReach * llSqrt(llFrand(0.9));
        to = <gCentre.x + r * llCos(a), gCentre.y + r * llSin(a), gP.z>;
        d = to - gP; flat = llVecMag(d);
    }
    while (flat < gReach * 0.8 && ++tries < 20);
    if (flat < 0.1) return;
    to.z = clamp(gP.z + (llFrand(0.8) - 0.4) * flat, gLow, gHigh);
    d = to - gP;

    float yaw = llAtan2(d.y, d.x);
    float turn = llFabs(wrap(yaw - gYaw));
    rotation aim = facing(d.z, flat, yaw);
    add(gP, aim, 0.35 + turn / 3.5);                // turn to it
    add(gP, aim, 0.3);                              // take aim
    float t = llVecMag(d) / gFast;
    if (t < 0.6) t = 0.6;
    vector from = gP;
    add(from + d * 0.15, aim, t * 0.25);            // and go: quick off the mark, braking at the end
    add(from + d * 0.80, aim, t * 0.40);
    add(to, aim, t * 0.45);
    gYaw = yaw; gSlope = d.z / flat;          // comes out of it still pointing that way

    d = gP - gCentre;                               // carry on round whichever way is the smaller turn
    if (wrap(gYaw - llAtan2(d.y, d.x)) >= 0.0) gWay = 1; else gWay = -1;
    newRing();
    gNextDart = llGetTime() + gTime + DART_MIN + llFrand(DART_MORE);
}

string gSchool;                 // "" = a loner
integer gLead;                  // leading until gUntil
float gUntil;
float gNextSchool;
key gLeader = NULL_KEY;         // whose path we know; following it only if gFollow
float gLeaderHeard = -100.0;
list gTrail;                    // where it went and is going, a point every STEP
integer gFollow;
integer gPlace;
vector gSpot;
list gTaken;
integer gEat;                   // food has just landed at gFood
vector gFood;
float gEating = -1.0;           // busy with it until then
integer gFresh;                 // the leader's path has just come in

integer gPushing;
float piece()       // seconds the next piece lasts: turtle and jellyfish keep time with their animation
{
    if (gBeat == 0.0) return STEP;
    float at = llGetTime() + gTime - gBeat0;
    at -= gBeat * llFloor(at / gBeat);
    gPushing = at < gPush - 0.1 || at > gBeat - 0.1;
    if (at > gBeat - 0.1) at -= gBeat;
    if (gPushing) return gPush - at;
    return gBeat - at;
}

steer(float t)      // along the circle, leaning in when too far out and out when too far in
{
    vector d = gP - gCentre; d.z = 0.0;
    float want = llAtan2(d.y, d.x) + gWay * (PI_BY_TWO + clamp((llVecMag(d) - gRing) / gReach * 1.6, -1.0, 1.0));
    gYaw = wrap(gYaw + clamp(wrap(want - gYaw), -gTurn * t, gTurn * t));
}

vector keepIn(vector p)     // never through the glass
{
    vector d = p - gCentre; d.z = 0.0;
    vector was = gP - gCentre; was.z = 0.0;
    if (llVecMag(d) > gReach && llVecMag(d) > llVecMag(was))
    {
        d = llVecNorm(d) * gReach;
        p = <gCentre.x + d.x, gCentre.y + d.y, p.z>;
    }
    return p;
}

planCircle()
{
    integer i;
    for (; i < STEPS; ++i)
    {
        float t = piece();
        float v = gSlow;
        if (gKind == TURTLE) { if (gPushing) v *= 1.5; else v *= 0.65; }
        steer(t);
        float slope = clamp((gDepth - gP.z) * 0.25 / gSlow, -gSteep, gSteep);
        gSlope += clamp(slope - gSlope, -0.16 * t, 0.16 * t);       // tips over gently, never at once
        add(keepIn(gP + <llCos(gYaw), llSin(gYaw), gSlope> * v * t), facing(gSlope, 1.0, gYaw), t);
    }
}

dash(vector to, float speed, float least, float most)      // a quick one; nose between least and most, rise over run
{
    vector d = to - gP;
    float flat = llVecMag(<d.x, d.y, 0.0>);
    if (flat > 0.05) gYaw = llAtan2(d.y, d.x);
    rotation aim = facing(clamp(d.z / (flat + 0.05), least, most), 1.0, gYaw);
    float t = llVecMag(d) / speed;
    if (t < 0.35) t = 0.35;
    add(gP + d * 0.25, aim, t * 0.35);
    add(to, aim, t * 0.65);
}

vector near(vector c, float least, float most, float z)    // a place round c, inside the glass
{
    float a = llFrand(TWO_PI);
    float r = least + llFrand(most - least);
    vector d = <c.x + r * llCos(a) - gCentre.x, c.y + r * llSin(a) - gCentre.y, 0.0>;
    if (llVecMag(d) > gReach + 0.2) d = llVecNorm(d) * (gReach + 0.2);
    return <gCentre.x + d.x, gCentre.y + d.y, z>;
}

planFeed()          // snap at it, whip away, come back for more; at the end off in all directions
{
    float end = EAT_MIN + llFrand(EAT_MORE);
    add(gP, gQ, 0.12 + llFrand(0.5));                       // they don't all notice at once
    while (gTime < end)
    {
        dash(near(gFood, 0.05, 0.45, gFood.z - 0.07), 2.5 + llFrand(1.5), 0.25, 0.8);
        add(gP, gQ, 0.12 + llFrand(0.35));                  // a mouthful
        float z = gFood.z - 0.15 - llFrand(0.4);
        if (z < gLow) z = gLow;
        dash(near(gP, 0.5, 1.4, z), 1.6 + llFrand(1.2), -0.6, 0.1);
        if (llFrand(1.0) < 0.3) add(gP, gQ, 0.12 + llFrand(0.3));
    }
    dash(near(gP, 1.5, 3.5, gLow + llFrand(gHigh - gLow)), gFast * 0.7, -0.4, 0.2);
    gSlope = 0.0; gEat = FALSE;
    gEating = llGetTime() + gTime;
    gNextDart = gEating + DART_MIN + llFrand(DART_MORE);
    newRing();
}

leave()             // swim alone for a while
{
    gFollow = FALSE;
    gNextSchool = llGetTime() + ALONE_MIN + llFrand(ALONE_MORE);
    newRing();
}

takePlace()
{
    integer n = llGetListLength(PLACES); integer i = (integer)llFrand(n); integer k = n;
    while (k-- > 0 && llListFindList(gTaken, [i]) != -1) i = (i + 1) % n;
    gPlace = i;
    vector size = llGetScale();
    gSpot = (llList2Vector(PLACES, i) + <llFrand(0.3) - 0.15, llFrand(0.2) - 0.1, llFrand(0.2) - 0.1>) * (size.x / 0.6);
}

planFollow()        // along the leader's own path, a little later than it
{
    integer back = llRound(gSpot.x / (gSlow * STEP));
    integer now = llGetListLength(gTrail) - STEPS - 1;
    integer i;
    for (; i < STEPS; ++i)
    {
        integer k = now + i + 1 - back;
        if (k < 1) k = 1;
        vector to = llList2Vector(gTrail, k);
        vector way = to - llList2Vector(gTrail, k - 1); way.z = 0.0;
        way = llVecNorm(way);
        to += <-way.y, way.x, 0.0> * gSpot.y + <0.0, 0.0, gSpot.z>;
        to.z = clamp(to.z, gLow, gHigh);
        vector d = to - gP;
        float ahead = d * <llCos(gYaw), llSin(gYaw), 0.0>;
        float v = clamp(gSlow + ahead * 0.5, gSlow * 0.5, gSlow * 2.2);     // hurry when behind, dawdle when ahead
        vector aim = d + way * 0.8;
        gYaw = wrap(gYaw + clamp(wrap(llAtan2(aim.y, aim.x) - gYaw), -1.3 * gTurn * STEP, 1.3 * gTurn * STEP));
        gSlope += clamp(clamp(d.z * 0.5 / v, -gSteep, gSteep) - gSlope, -0.12, 0.12);
        add(keepIn(gP + <llCos(gYaw), llSin(gYaw), gSlope> * v * STEP), facing(gSlope, 1.0, gYaw), STEP);
    }
}

lead()              // tell the others the way just planned
{
    gP = llGetPos();
    string m = llDumpList2String(["PATH", gSchool, gTank, gP], "|");
    integer i;
    for (; i < STEPS; ++i)
    {
        gP += llList2Vector(gPlan, i * 3);
        m += "|" + (string)gP;
    }
    llRegionSay(SCHOOL_CHANNEL, m);
}

schoolTalk(key id, string m)
{
    list a = llParseString2List(m, ["|"], []);
    string what = llList2String(a, 0);
    if (gTank == NULL_KEY || llGetOwnerKey(id) != llGetOwner()) return;
    if (what == "FOOD")
    {
        vector at = (vector)llList2String(a, 1);
        if (!isInside(at, gCentre, gInner, gBottom, gTop + 0.5)) return;    // another pond
        gFood = at; gEat = TRUE;
        gLead = FALSE; gLeaderHeard = -100.0; gTrail = [];
        leave();
        swim();
        return;
    }
    if (llGetTime() < gEating) return;
    if (llList2String(a, 1) != gSchool || llList2Key(a, 2) != gTank) return;
    float t = llGetTime();
    if (what == "PLACE")
    {
        if (llList2Key(a, 3) != gLeader) return;
        integer n = (integer)llList2String(a, 4);
        if (llListFindList(gTaken, [n]) == -1) gTaken += n;
        if (gFollow && n == gPlace && (integer)("0x" + llGetSubString((string)id, 0, 6)) < (integer)("0x" + llGetSubString((string)llGetKey(), 0, 6))) takePlace();
        return;
    }
    if (id != gLeader && t - gLeaderHeard < 9.0) return;        // one leader at a time
    if (what == "END")
    {
        if (gFollow) { leave(); if (llFrand(1.0) < 0.5) gNextDart = t + llFrand(4.0); }
        gLeaderHeard = -100.0; gTrail = [];
        return;
    }
    if (what != "PATH" || gLead) return;
    if (id != gLeader || t - gLeaderHeard > 9.0) { gTrail = []; gTaken = []; gFollow = FALSE; }
    gLeader = id; gLeaderHeard = t;
    gTrail = llList2List(gTrail, 0, -2);
    integer i = 3;
    for (; i < STEPS + 4; ++i) gTrail += (vector)llList2String(a, i);
    gTrail = llList2List(gTrail, -28, -1);
    if (gFollow) { if (llFrand(1.0) < 0.04) { leave(); return; } }
    else
    {
        if (t < gNextSchool || llFrand(1.0) > 0.4) return;
        gFollow = TRUE; takePlace();
    }
    llRegionSay(SCHOOL_CHANNEL, llDumpList2String(["PLACE", gSchool, gTank, gLeader, gPlace], "|"));
    gFresh = TRUE;
    swim();
}

school()            // alone, leading or following?
{
    float t = llGetTime();
    if (gFollow && t - gLeaderHeard > 9.0) leave();
    if (gLead && t > gUntil)
    {
        gLead = FALSE; leave();
        llRegionSay(SCHOOL_CHANNEL, llDumpList2String(["END", gSchool, gTank], "|"));
    }
    else if (!gLead && !gFollow && t > gNextSchool && t - gLeaderHeard > 9.0 && llFrand(1.0) < 0.25)
    {
        gLead = TRUE; gUntil = t + SCHOOL_MIN + llFrand(SCHOOL_MORE);
    }
}

planPulses()        // jellyfish
{
    integer i;
    for (; i < STEPS; ++i)
    {
        float t = piece();
        float v; float lean;
        if (gDepth > gP.z) { lean = 0.45; if (gPushing) v = 0.42; else v = 0.11; }     // up: upright and pushing hard
        else { lean = 0.7; if (gPushing) v = 0.13; else v = 0.07; }                     // down: leaning over, idling
        steer(t);
        gSlope += clamp(lean - gSlope, -0.1 * t, 0.1 * t);
        rotation q = llEuler2Rot(<0.0, gSlope, 0.0>) * llEuler2Rot(<0.0, 0.0, gYaw>);
        vector p = gP + (llRot2Up(q) * v - <0.0, 0.0, 0.12>) * t;
        add(keepIn(p), q, t);
        if (llFabs(gDepth - gP.z) < 0.1) newRing();
    }
}

planAir()           // turtle at the top: nose up, hanging there a while, then down again
{
    add(gP + <llCos(gYaw), llSin(gYaw), 0.3> * 0.15, facing(0.45, 1.0, gYaw), 1.5);
    add(gP + <0.0, 0.0, 0.03>, gQ, 2.5);
    add(gP - <0.0, 0.0, 0.03>, facing(0.1, 1.0, gYaw), 2.0);
    gSlope = 0.1; gAir = FALSE;
    newRing(); gDepth = gLow + llFrand((gHigh - gLow) * 0.5);
    gNextDart = llGetTime() + gTime + 40.0 + llFrand(40.0);
}

swim()
{
    gP = llGetPos(); gQ = llGetRot();
    if (!isInside(gP, gCentre, gInner, gBottom, gTop))  // the tank was moved or made smaller: back in
    {
        llSetKeyframedMotion([], []);
        vector in = gP - gCentre; in.z = 0.0;
        if (llVecMag(in) > gReach * 0.9) in = llVecNorm(in) * gReach * 0.9;     // straight down or in, not all to the middle
        llSetRegionPos(<gCentre.x + in.x, gCentre.y + in.y, gLow + llFrand(gHigh - gLow)>);
        gP = llGetPos();
    }
    vector f = llRot2Fwd(gQ);
    gYaw = llAtan2(f.y, f.x);
    gPlan = []; gTime = 0.0;
    if (gEat) { planFeed(); planCircle(); }
    else if (gKind == JELLY) planPulses();
    else
    {
        if (gKind == TURTLE)
        {
            if (!gAir && llGetTime() > gNextDart) { gAir = TRUE; gDepth = gHigh; }
            if (gAir && gHigh - gP.z < 0.15) planAir();
        }
        else if (gSchool != "") school();
        if (gKind != TURTLE && !gLead && !gFollow && llGetTime() > gNextDart) planDart();
        if (!gAir && llFrand(1.0) < 0.12) newRing();
        if (gFollow && gFresh) planFollow(); else planCircle();
        gFresh = FALSE;
        if (gLead) lead();
    }
    llSetKeyframedMotion(gPlan, [KFM_DATA, KFM_TRANSLATION | KFM_ROTATION, KFM_MODE, KFM_FORWARD]);
    gPlan = [];
    llSetTimerEvent(gTime - 0.2);                       // plan the next piece just before this one ends
}

ask() { gAsked = llGetTime(); llRegionSay(CHANNEL, "TANK?"); }

default
{
    state_entry()
    {
        llSetKeyframedMotion([], []);
        gEar = llListen(CHANNEL, "", NULL_KEY, "");
        if (llGetAttached()) { play("_held"); return; }
        play("_swim");
        gBeat0 = llGetTime();
        gNextSchool = 5.0 + llFrand(20.0);
        if (gSchool != "") llListen(SCHOOL_CHANNEL, "", NULL_KEY, "");
        if (gKind == TURTLE) gBeat0 -= 0.25;                // its legs are quickest as the animation starts
        gNextDart = 8.0 + llFrand(DART_MIN + DART_MORE);    // a tank full of fish must not all dart together
        ask();
        llSetTimerEvent(5.0);
    }
    on_rez(integer p) { llResetScript(); }
    attach(key id) { llResetScript(); }
    changed(integer c) { if (c & (CHANGED_REGION_START | CHANGED_INVENTORY | CHANGED_OWNER)) llResetScript(); }

    listen(integer c, string n, key id, string m)
    {
        if (c == SCHOOL_CHANNEL) { schoolTalk(id, m); return; }
        list a = llParseString2List(m, ["|"], []);
        if (llList2String(a, 0) != "TANK" || llGetOwnerKey(id) != llGetOwner() || llGetAttached()) return;
        vector centre = (vector)llList2String(a, 1);
        float inner = (float)llList2String(a, 2);
        float bottom = (float)llList2String(a, 3);
        float top = (float)llList2String(a, 4);
        if (id != gTank && (gTank != NULL_KEY || !isInside(llGetPos(), centre, inner, bottom, top))) return;
        gHeard = llGetTime();
        if (id == gTank && centre == gCentre && inner == gInner && bottom == gBottom && top == gTop) return;
        integer first = gTank == NULL_KEY;
        gTank = id; gCentre = centre; gInner = inner; gBottom = bottom; gTop = top;
        fit();
        if (first) { llListenRemove(gEar); gEar = llListen(CHANNEL, "", gTank, ""); swim(); }   // stop hearing the other fish ask
    }

    timer()
    {
        if (llGetTime() - gAsked > 20.0) ask();
        if (gTank != NULL_KEY && llGetTime() - gHeard > 65.0)   // the tank is gone: stop and look for another
        {
            gTank = NULL_KEY;
            llListenRemove(gEar); gEar = llListen(CHANNEL, "", NULL_KEY, "");
            llSetKeyframedMotion([], []);
            llSetTimerEvent(5.0);
        }
        if (gTank != NULL_KEY) swim();
    }
}
