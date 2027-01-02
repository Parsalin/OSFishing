// Swims an animesh fish around the tank it is in: slow circles, and now and then it picks a spot, turns to it
// and shoots there in a straight line. Use it instead of FishMoves.lsl.
// The tank needs TankInfo.lsl. Put the fish anywhere inside the glass: it finds the tank and its size by itself.
// The fish must face +X, have "Animated Mesh" ticked and hold an animation ending in _swim.

integer CHANNEL = -7340211;     // same in TankInfo.lsl
float DART_MIN = 15.0;          // seconds between darts: at least this...
float DART_MORE = 20.0;         // ...plus up to this much more
float STEP = 0.5;               // seconds per piece of a circle
integer STEPS = 8;              // pieces planned at a time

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

integer gWay = 1;               // 1 = anticlockwise, -1 = clockwise
float gRing;                    // circle and depth being swum
float gDepth;
float gNextDart;

vector gP;                      // where the plan has got to
rotation gQ;
float gYaw;
float gRise;                    // metres a second upwards
list gPlan;
float gTime;

float clamp(float v, float lo, float hi) { if (v < lo) return lo; if (v > hi) return hi; return v; }
float wrap(float a) { while (a > PI) a -= TWO_PI; while (a < -PI) a += TWO_PI; return a; }

// Nose up by rise over run, then turned to the heading. Not one llEuler2Rot(<0, pitch, yaw>): that turns first and
// then tilts towards the east whatever the heading, so a fish climbing westwards points its nose down.
rotation facing(float rise, float run, float yaw)
{
    return llEuler2Rot(<0.0, -llAtan2(rise, run), 0.0>) * llEuler2Rot(<0.0, 0.0, yaw>);
}

play(string ending)
{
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
    gLow = gBottom + h * 0.12;
    gHigh = gBottom + h * 0.8;
    gSlow = clamp(gReach * 0.09, 0.1, 0.5);
    gFast = clamp(gReach * 0.9, 0.8, 4.0);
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
    gYaw = yaw; gRise = gSlow * d.z / flat;          // comes out of it still pointing that way

    d = gP - gCentre;                               // carry on round whichever way is the smaller turn
    if (wrap(gYaw - llAtan2(d.y, d.x)) >= 0.0) gWay = 1; else gWay = -1;
    newRing();
    gNextDart = llGetTime() + gTime + DART_MIN + llFrand(DART_MORE);
}

planCircle()
{
    integer i;
    for (; i < STEPS; ++i)
    {
        vector d = gP - gCentre; d.z = 0.0;
        float r = llVecMag(d);
        // along the circle, leaning in when too far out and out when too far in
        float want = llAtan2(d.y, d.x) + gWay * (PI_BY_TWO + clamp((r - gRing) / gReach * 1.6, -1.0, 1.0));
        gYaw = wrap(gYaw + clamp(wrap(want - gYaw), -0.9 * STEP, 0.9 * STEP));
        float rise = clamp((gDepth - gP.z) * 0.25, -gSlow * 0.3, gSlow * 0.3);
        gRise += clamp(rise - gRise, -gSlow * 0.08, gSlow * 0.08);  // tips over gently, never at once
        vector p = gP + <llCos(gYaw) * gSlow, llSin(gYaw) * gSlow, gRise> * STEP;
        d = p - gCentre; d.z = 0.0;
        if (llVecMag(d) > gReach && llVecMag(d) > r)    // never through the glass
        {
            d = llVecNorm(d) * gReach;
            p = <gCentre.x + d.x, gCentre.y + d.y, p.z>;
        }
        add(p, facing(gRise, gSlow, gYaw), STEP);
    }
}

swim()
{
    gP = llGetPos(); gQ = llGetRot();
    if (!isInside(gP, gCentre, gInner, gBottom, gTop))  // the tank was moved or made smaller: back in
    {
        llSetKeyframedMotion([], []);
        llSetRegionPos(<gCentre.x, gCentre.y, (gLow + gHigh) * 0.5>);
        gP = llGetPos();
    }
    vector f = llRot2Fwd(gQ);
    gYaw = llAtan2(f.y, f.x);
    gPlan = []; gTime = 0.0;
    if (llGetTime() > gNextDart) planDart();
    else if (llFrand(1.0) < 0.12) newRing();
    planCircle();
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
        llListen(CHANNEL, "", NULL_KEY, "");
        if (llGetAttached()) { play("_held"); return; }
        play("_swim");
        gNextDart = llGetTime() + 8.0;
        ask();
        llSetTimerEvent(5.0);
    }
    on_rez(integer p) { llResetScript(); }
    attach(key id) { llResetScript(); }
    changed(integer c) { if (c & (CHANGED_REGION_START | CHANGED_INVENTORY | CHANGED_OWNER)) llResetScript(); }

    listen(integer c, string n, key id, string m)
    {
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
        if (first) swim();
    }

    timer()
    {
        if (llGetTime() - gAsked > 10.0) ask();
        if (gTank != NULL_KEY && llGetTime() - gHeard > 45.0)   // the tank is gone: stop and look for another
        {
            gTank = NULL_KEY;
            llSetKeyframedMotion([], []);
            llSetTimerEvent(5.0);
        }
        if (gTank != NULL_KEY) swim();
    }
}
