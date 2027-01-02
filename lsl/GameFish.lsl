// ============================================================
// GAME FISH - goes in every animesh fish (golden koi to blue marlin)
// ============================================================
// The object: faces +X, "Animated Mesh" ticked, holds its three animations (names ending _swim, _flop, _held).
//
// Placed by hand, it looks where it is and does the right thing:
//   inside a tank or pond that holds TankInfo.lsl, or in open water: swims
//   anywhere else: drops to the ground on its side and flops about. Drag it into a pond and it swims.
//
// Put out by the HUD (FishRezzer.lsl, start number not 0) it asks who it is, and the rezzer answers with what it
// is for:
//   LINE   on the hook: fights under the bobber until it is landed or gets away
//   HOLD   hangs from the wearer's raised left hand, then goes
//   MOUNT  on a trophy board (TrophyPlaque.lsl), which puts it out itself. Keeps still, goes with the board
//   WORLD  a fish from "My catch", put out to play with. It knows its name, weight and id. Only one of these per
//          player: a new one makes the old one go. Put on a trophy board, it asks the HUD to hang it there.
//
// Pace, turning and darts go by the fish's length. Three swim their own way, known by their animation's name:
//   turtle: a push and a glide with each stroke, no darts, and up to the top now and then for air
//   jellyfish: each squeeze pushes it along the way its bell points, and it sinks a little all the time
//   flounder: flat on its side, near the bottom
// Koi also school: now and then one leads, others in the same tank follow the way it went, each in its own place
// behind it. They drop out by themselves, and after a minute or so the school breaks up. More kinds: SCHOOLS.
// They also rush at food thrown on the water (KoiFood.lsl).
// It finds the tank and its size by itself.
// ============================================================

integer CHANNEL = -7340211;     // same in TankInfo.lsl
integer GAME_CHANNEL = -7710010;    // fish <-> FishRezzer.lsl in the HUD
integer BOARD_CHANNEL = -7710011;   // fish <-> TrophyPlaque.lsl
float AWAY_MAX = 600.0;             // a WORLD fish goes when its owner has been out of the region this long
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

integer LOOSE = 0; integer LINE = 1; integer HOLD = 2; integer WORLD = 3; integer MOUNT = 4;
integer gMode;                  // what we are out for; LOOSE = placed by hand
integer gTicket;                // the number the rezzer put us out with
integer gWaiting;               // asked who we are, no answer yet
integer gFishId;                // the catch this is, for the trophy board
string gTitle;                  // "Largemouth Bass, 5.20 lb"
string gRarity;
key gHud = NULL_KEY;            // the rezzer
key gBobber;
string gPull;                   // what it is doing on the line: LEFT, RIGHT, THRASH, TIRED
integer gTicks;
float gOwnerSeen;               // when its owner was last in the region

string gPlaying;
integer gLand;                  // lying on the ground
integer gSea;                   // swimming in open water
vector gStill;                  // where it was a moment ago
integer gMoved;                 // being carried, or just put down
float gBoardWait;               // a board may be taking us: don't drop until then
integer gHopAt;
integer gOut;                   // found itself outside its tank
float gPullIn = -100.0;         // the tank has just changed: outside means "back in", until then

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

float REGION = 256.0;
vector HAND = <0.155, 0.258, 0.58>;  // the raised left hand, in avatar heights from its middle: forward, left, up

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

look()              // what kind of fish are we? Its animations say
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
    }
}

play(string ending)
{
    if (gPlaying == ending) return;
    gPlaying = ending;
    integer i = llGetInventoryNumber(INVENTORY_ANIMATION);
    while (i-- > 0)
    {
        string name = llGetInventoryName(INVENTORY_ANIMATION, i);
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
    if (gTank == NULL_KEY || gSea) return;      // anyone's fish may share a pond, so the owner doesn't matter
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
    if (!isInside(gP, gCentre, gInner, gBottom, gTop))
    {
        if (gSea) { land(); return; }                       // carried out of the water
        llSetKeyframedMotion([], []);
        if (llGetTime() > gPullIn)                          // is the tank where we think? Else someone took us out
        {
            if (gOut) { leaveTank(); return; }
            gOut = TRUE; ask(); llSetTimerEvent(2.0);
            return;
        }
        vector in = gP - gCentre; in.z = 0.0;               // the tank was moved or made smaller: back in
        if (llVecMag(in) > gReach * 0.9) in = llVecNorm(in) * gReach * 0.9;
        llSetRegionPos(<gCentre.x + in.x, gCentre.y + in.y, gLow + llFrand(gHigh - gLow)>);
        gP = llGetPos();
    }
    gOut = FALSE;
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

// ── On the ground ──

float floorUnder(vector p)      // what it would land on
{
    float z = llGround(p - llGetPos());
    list hit = llCastRay(p + <0.0, 0.0, 0.3>, p - <0.0, 0.0, 30.0>, [RC_REJECT_TYPES, RC_REJECT_AGENTS, RC_MAX_HITS, 1]);
    if (llList2Integer(hit, -1) > 0) { vector v = llList2Vector(hit, 1); if (v.z > z) z = v.z; }
    return z;
}

float lying()                   // how high its middle is when it lies there
{
    if (gKind == TURTLE) return 0.086;
    if (gKind == JELLY) return 0.217;
    vector s = llGetScale();
    return s.y * 0.5;
}

rotation onSide(float yaw)      // right side down, except the two that lie on their belly
{
    rotation q = llEuler2Rot(<0.0, 0.0, yaw>);
    if (gKind == TURTLE || gKind == JELLY) return q;
    return llEuler2Rot(<PI_BY_TWO, 0.0, 0.0>) * q;
}

integer openWater(vector p)     // deep enough to swim? Then that piece of water is our tank
{
    float top = llWater(ZERO_VECTOR);
    if (p.z > top + 0.3) return FALSE;
    float bottom = floorUnder(p);
    if (bottom > top - 0.6) return FALSE;
    if (bottom < top - 8.0) bottom = top - 8.0;
    float r = 8.0;
    integer i; vector me = llGetPos();
    while (r >= 1.5)            // as wide as the water allows
    {
        integer good = TRUE;
        for (i = 0; i < 8 && good; ++i)
        {
            vector at = p + <llCos(i * PI / 4.0), llSin(i * PI / 4.0), 0.0> * r;
            if (at.x < 1.0 || at.y < 1.0 || at.x > REGION - 1.0 || at.y > REGION - 1.0 || llGround(at - me) > top - 0.6) good = FALSE;
        }
        if (good)
        {
            gTank = llGetKey(); gSea = TRUE; gCentre = p; gInner = r; gBottom = bottom; gTop = top;
            if (p.z > top - 0.1) llSetRegionPos(<p.x, p.y, top - 0.3>);
            return TRUE;
        }
        r -= 1.5;
    }
    return FALSE;
}

startSwimming()
{
    gLand = FALSE; gOut = FALSE;
    vector f = llRot2Fwd(llGetRot());
    llSetRot(facing(0.0, 1.0, llAtan2(f.y, f.x)));
    play("_swim");
    gBeat0 = llGetTime();
    if (gKind == TURTLE) gBeat0 -= 0.25;                    // its legs are quickest as the animation starts
    gNextSchool = llGetTime() + 5.0 + llFrand(20.0);
    gNextDart = llGetTime() + 8.0 + llFrand(DART_MIN + DART_MORE);  // a tank full of fish must not all dart together
    fit();
    swim();
}

leaveTank()
{
    if (!gSea) { llListenRemove(gEar); gEar = llListen(CHANNEL, "", NULL_KEY, ""); }
    gTank = NULL_KEY; gSea = FALSE; gLead = FALSE; gFollow = FALSE; gEat = FALSE; gOut = FALSE;
    land();
}

land()              // not in a tank: water, or the ground?
{
    llSetKeyframedMotion([], []);
    if (gSea) { gTank = NULL_KEY; gSea = FALSE; }
    gLand = TRUE; gTicks = 0; gHopAt = 0;
    gStill = llGetPos(); gMoved = TRUE;
    play("_flop");
    llSetTimerEvent(1.0);
}

settle()
{
    vector p = llGetPos();
    vector f = llRot2Fwd(llGetRot());
    p.z = floorUnder(p) + lying() + 0.01;
    llSetRegionPos(p);
    llSetRot(onSide(llAtan2(f.y, f.x)));
    gStill = p;
}

landTick()          // once a second: look round, flop along a bit
{
    vector p = llGetPos();
    ++gTicks;
    if (llVecDist(p, gStill) > 0.03) { gStill = p; gMoved = TRUE; return; }     // being carried: leave it alone
    if (llGetTime() < gBoardWait) return;
    if (gMoved)                                             // put down: is this a pond, or a trophy board?
    {
        gMoved = FALSE;
        ask();
        if (gMode == WORLD) llRegionSay(BOARD_CHANNEL, "BOARD?");
        return;
    }
    if (openWater(p)) { startSwimming(); return; }
    float z = floorUnder(p) + lying() + 0.01;
    if (llFabs(p.z - z) > 0.05) { settle(); return; }
    if (gTicks % 20 == 0) ask();                            // a tank put round it later
    if (gTicks - gHopAt < 4) return;
    gHopAt = gTicks;
    vector size = llGetScale();
    vector hop = <llFrand(2.0) - 1.0, llFrand(2.0) - 1.0, 0.0> * 0.25 * clamp(size.x, 0.2, 0.8);
    if (llFabs(floorUnder(p + hop) - floorUnder(p)) > 0.05) return;     // not over an edge
    vector f = llRot2Fwd(llGetRot());
    rotation q = onSide(llAtan2(f.y, f.x) + (llFrand(1.0) - 0.5) * 1.2);
    llSetKeyframedMotion([hop * 0.5 + <0.0, 0.0, 0.06>, ZERO_ROTATION, 0.2, hop * 0.5 - <0.0, 0.0, 0.06>, q / llGetRot(), 0.2],
        [KFM_DATA, KFM_TRANSLATION | KFM_ROTATION, KFM_MODE, KFM_FORWARD]);
}

// ── On the line, and in the hand ──

go(vector to, rotation q, float t)
{
    vector p = llGetPos();
    if (llVecDist(p, to) > 15.0) { llSetRegionPos(to); llSetRot(q); return; }
    llSetKeyframedMotion([to - p, q / llGetRot(), t], [KFM_DATA, KFM_TRANSLATION | KFM_ROTATION, KFM_MODE, KFM_FORWARD]);
}

list wearer() { return llGetObjectDetails(llGetOwner(), [OBJECT_POS, OBJECT_ROT]); }

fightTick()
{
    list b = llGetObjectDetails(gBobber, [OBJECT_POS]);
    list w = wearer();
    if (b == [] || w == []) { if (++gTicks > 8) llDie(); return; }
    gTicks = 0;
    vector at = llList2Vector(b, 0);
    vector out = at - llList2Vector(w, 0); out.z = 0.0;     // away from the angler
    float away = llAtan2(out.y, out.x);
    float yaw = away + PI + (llFrand(0.5) - 0.25);          // tired: hauled in, mouth first
    float deep = 0.35;
    float slope = 0.25;
    if (gPull == "LEFT") { yaw = away + 1.2 + llFrand(0.3); deep = 0.45; slope = -0.15; }
    else if (gPull == "RIGHT") { yaw = away - 1.2 - llFrand(0.3); deep = 0.45; slope = -0.15; }
    else if (gPull == "THRASH")
    {
        yaw = away + PI + (llFrand(2.4) - 1.2); deep = llFrand(0.25); slope = llFrand(1.0) - 0.2;
        at += <llFrand(0.5) - 0.25, llFrand(0.5) - 0.25, 0.0>;
    }
    at.z -= deep;
    float low = llGround(at - llGetPos()) + 0.15;
    if (at.z < low) at.z = low;
    go(at, facing(slope, 1.0, yaw), 0.4);
}

holdUp(integer first)
{
    list w = wearer();
    if (w == [] || ++gTicks > 120) { llDie(); return; }     // never left hanging
    vector size = llGetAgentSize(llGetOwner());
    vector f = llRot2Fwd(llList2Rot(w, 1));
    rotation turn = llEuler2Rot(<0.0, 0.0, llAtan2(f.y, f.x)>);
    vector at = llList2Vector(w, 0) + (HAND * size.z) * turn;
    rotation q = llEuler2Rot(<0.0, -PI_BY_TWO, 0.0>) * llEuler2Rot(<0.0, 0.0, PI_BY_TWO>) * turn;   // head up, side to the front
    if (gKind == TURTLE || gKind == JELLY) q = turn;
    if (first) go(at, q, 0.7);
    else if (llVecDist(at, llGetPos()) > 0.02 || llAngleBetween(q, llGetRot()) > 0.05) go(at, q, 0.2);
}

// ── Who are we? ──

string gAt;                     // MOUNT: where, "position|rotation" of the middle of the fish
hang(string at)
{
    list a = llParseString2List(at, ["|"], []);
    rotation q = (rotation)llList2String(a, 1);
    vector middle = (vector)llList2String(a, 0);
    vector size = llGetScale();
    vector grip = <size.x * 0.5, 0.0, 0.0>;                 // we are held by the mouth
    if (gKind == TURTLE) grip = ZERO_VECTOR;
    else if (gKind == JELLY) grip = <0.0, 0.0, size.z * 0.33>;
    llSetKeyframedMotion([], []);
    llSetRegionPos(middle + grip * q);
    llSetRot(q);
}

hello()             // the rezzer's answer: YOU|mode|species|name|weight|rarity|fish id|bobber
{
    gOwnerSeen = llGetTime();
    if (gMode == LINE) { gPull = "TIRED"; gTicks = 0; play("_swim"); fightTick(); llSetTimerEvent(0.4); }
    else if (gMode == HOLD) { gTicks = 0; play("_held"); holdUp(TRUE); llSetTimerEvent(0.5); }
    else if (gMode == MOUNT) { play("none"); hang(gAt); llSetTimerEvent(60.0); }
    else
    {
        llRegionSay(GAME_CHANNEL, "ONLY");          // any other of ours goes
        toss();
    }
}

toss() { ask(); gLand = FALSE; llSetTimerEvent(1.5); }      // a pond near enough answers first

gameTalk(key id, string m)
{
    if (llGetOwnerKey(id) != llGetOwner()) return;
    list a = llParseStringKeepNulls(m, ["|"], []);
    string what = llList2String(a, 0);
    if (what == "ONLY") { if (gMode == WORLD && id != llGetKey()) llDie(); return; }
    if (gTicket == 0) return;
    if (what == "GONE" && (integer)llList2String(a, 1) == gTicket) { llDie(); return; }     // let go before we had checked in
    if (what == "YOU" && gWaiting && (integer)llList2String(a, 1) == gTicket)
    {
        gWaiting = FALSE; gHud = id;
        string mode = llList2String(a, 2);
        gMode = WORLD;
        if (mode == "LINE") gMode = LINE;
        else if (mode == "HOLD") gMode = HOLD;
        else if (mode == "MOUNT") { gMode = MOUNT; gAt = llList2String(a, 9) + "|" + llList2String(a, 10); }
        gTitle = llList2String(a, 4) + ", " + llList2String(a, 5) + " lb";
        gRarity = llList2String(a, 6);
        gFishId = (integer)llList2String(a, 7);
        gBobber = (key)llList2String(a, 8);
        llSetObjectName(gTitle);
        hello();
        return;
    }
    if (id != gHud) return;
    if (what == "PULL") gPull = llList2String(a, 1);
    else if (what == "AT" && gMode == MOUNT) hang(llList2String(a, 1) + "|" + llList2String(a, 2));
    else if (what == "HOLD" && gMode == LINE) { gMode = HOLD; hello(); }
    else if (what == "OFF" && gMode == LINE)        // got away: off and down
    {
        gMode = HOLD; gTicks = 100;
        list w = wearer();
        vector out = <1.0, 0.0, 0.0>;
        if (w != []) { out = llGetPos() - llList2Vector(w, 0); out.z = 0.0; out = llVecNorm(out); }
        go(llGetPos() + out * 4.0 - <0.0, 0.0, 0.8>, facing(-0.2, 1.0, llAtan2(out.y, out.x)), 1.2);
        llSleep(1.3);
        llDie();
    }
    else if (what == "DIE" || what == "OFF") llDie();
}

default
{
    state_entry()
    {
        llSetKeyframedMotion([], []);
        llSetStatus(STATUS_PHANTOM, TRUE);
        look();
        if (llGetAttached()) { play("_held"); return; }
        float wide = (float)llGetEnv("region_size_x");      // not osGetRegionSize: a refused os call stops the script
        if (wide > 0.0) REGION = wide;
        gEar = llListen(CHANNEL, "", NULL_KEY, "");
        llListen(GAME_CHANNEL, "", NULL_KEY, "");
        if (gSchool != "") llListen(SCHOOL_CHANNEL, "", NULL_KEY, "");
        gTicket = llGetStartParameter();
        gOwnerSeen = llGetTime();
        if (gTicket)
        {
            llListen(BOARD_CHANNEL, "", NULL_KEY, "");
            gWaiting = TRUE; gTicks = 0;
            llSetObjectDesc("spawned");
            llRegionSay(GAME_CHANNEL, "WHO|" + (string)gTicket);
            llSetTimerEvent(1.0);
            return;
        }
        if (llGetObjectDesc() == "spawned")     // a copy someone kept: the real one comes from My catch
        {
            llOwnerSay("This fish came from My catch on your HUD. Put it out from there.");
            llDie();
            return;
        }
        play("_swim");
        ask();
        llSetTimerEvent(3.0);
    }
    on_rez(integer p) { llResetScript(); }
    attach(key id) { llResetScript(); }
    changed(integer c) { if (c & (CHANGED_REGION_START | CHANGED_INVENTORY | CHANGED_OWNER)) { if (gTicket && (c & CHANGED_REGION_START)) llDie(); llResetScript(); } }

    touch_end(integer n)
    {
        if (gMode != WORLD && gMode != MOUNT) return;
        llRegionSayTo(llDetectedKey(0), 0, gTitle + " (" + gRarity + "), caught by " + llKey2Name(llGetOwner()));
    }

    listen(integer c, string n, key id, string m)
    {
        if (c == GAME_CHANNEL) { gameTalk(id, m); return; }
        if (c == SCHOOL_CHANNEL) { schoolTalk(id, m); return; }
        if (c == BOARD_CHANNEL)     // a trophy board of ours says we are on it
        {
            if (m == "BOARD" && gMode == WORLD && gLand && !gMoved && llGetOwnerKey(id) == llGetOwner())
            {
                gBoardWait = llGetTime() + 8.0;
                llRegionSay(GAME_CHANNEL, "TROPHY|" + (string)gFishId + "|" + (string)id);
            }
            return;
        }
        list a = llParseString2List(m, ["|"], []);
        if (llList2String(a, 0) != "TANK" || gWaiting || gSea || gMode == LINE || gMode == HOLD || gMode == MOUNT) return;
        vector centre = (vector)llList2String(a, 1);
        float inner = (float)llList2String(a, 2);
        float bottom = (float)llList2String(a, 3);
        float top = (float)llList2String(a, 4);
        if (id != gTank)
        {
            if (gTank != NULL_KEY) return;
            vector p = llGetPos();
            integer tossed = gMode == WORLD && !gLand;
            vector flat = p - centre; flat.z = 0.0;
            integer close = tossed && llVecMag(flat) < inner + 2.5 && p.z > bottom - 2.0 && p.z < top + 3.0;
            if (!isInside(p, centre, inner, bottom, top) && !close) return;
            gTank = id; gCentre = centre; gInner = inner; gBottom = bottom; gTop = top;
            gHeard = llGetTime();
            llListenRemove(gEar); gEar = llListen(CHANNEL, "", gTank, "");          // stop hearing the other fish ask
            fit();
            if (!isInside(p, centre, inner, bottom, top))                           // plop
            {
                vector in = llVecNorm(flat) * gReach * 0.8;
                vector to = <centre.x + in.x, centre.y + in.y, gHigh>;
                vector over = (to + p) * 0.5; over.z = top + 0.7;
                llSetKeyframedMotion([over - p, 0.45, to - over, 0.4], [KFM_DATA, KFM_TRANSLATION, KFM_MODE, KFM_FORWARD]);
                llSleep(1.0);
                llSetRegionPos(to);
            }
            startSwimming();
            return;
        }
        gHeard = llGetTime();
        if (centre == gCentre && inner == gInner && bottom == gBottom && top == gTop)
        {
            if (gOut) leaveTank();
            return;
        }
        gCentre = centre; gInner = inner; gBottom = bottom; gTop = top;
        gPullIn = llGetTime() + 30.0;
        fit();
        if (gOut) { gOut = FALSE; swim(); }
    }

    timer()
    {
        if (gWaiting)
        {
            if (++gTicks > 12) llDie();             // nobody knows us
            else llRegionSay(GAME_CHANNEL, "WHO|" + (string)gTicket);
            return;
        }
        if (gMode == LINE) { fightTick(); return; }
        if (gMode == HOLD) { holdUp(FALSE); return; }
        if (gMode == MOUNT) { if (llGetObjectDetails(gHud, [OBJECT_POS]) == []) llDie(); return; }
        if (gMode == WORLD)
        {
            if (llGetAgentSize(llGetOwner()) != ZERO_VECTOR) gOwnerSeen = llGetTime();
            else if (llGetTime() - gOwnerSeen > AWAY_MAX) llDie();
        }
        if (gTank == NULL_KEY)
        {
            if (gLand) landTick(); else land();
            return;
        }
        if (!gSea)
        {
            if (llGetTime() - gAsked > 20.0) ask();
            if (llGetTime() - gHeard > 65.0) { leaveTank(); return; }   // the tank is gone
        }
        swim();
    }
}
