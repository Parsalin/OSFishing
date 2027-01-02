// Goes in the water surface of a fish pond. Click the water: food is scattered there and the fish that hold
// FishSwimInTank.lsl (koi, or any kind in its SCHOOLS) come for it. The food is drawn by a small linked prim
// named "Food", which moves to where you clicked.

integer SCHOOL_CHANNEL = -7340212;  // same in FishSwimInTank.lsl
float AGAIN = 1.0;                  // seconds between handfuls
float HEIGHT = 0.5;                 // metres above the water the food falls from

integer gFood;      // link number of "Food"
integer gStep;
float gLast = -10.0;
vector gAt;

findFood()
{
    integer i = llGetNumberOfPrims();
    gFood = 0;
    while (i > 1) { if (llGetLinkName(i) == "Food") gFood = i; --i; }
    if (gFood) llLinkParticleSystem(gFood, []);
}

place(vector p) { llSetLinkPrimitiveParamsFast(gFood, [PRIM_POS_LOCAL, (p - llGetPos()) / llGetRot()]); }

crumbs(float speed, float age, vector accel, integer count, float life)
{
    llLinkParticleSystem(gFood, [
        PSYS_SRC_PATTERN, PSYS_SRC_PATTERN_ANGLE_CONE, PSYS_SRC_ANGLE_BEGIN, PI_BY_TWO - 0.03, PSYS_SRC_ANGLE_END, PI_BY_TWO,
        PSYS_SRC_BURST_RADIUS, 0.0, PSYS_SRC_BURST_SPEED_MIN, speed * 0.1, PSYS_SRC_BURST_SPEED_MAX, speed,
        PSYS_SRC_BURST_RATE, 0.05, PSYS_SRC_BURST_PART_COUNT, count, PSYS_SRC_MAX_AGE, life, PSYS_SRC_ACCEL, accel,
        PSYS_PART_MAX_AGE, age, PSYS_PART_START_SCALE, <0.05, 0.05, 0.0>, PSYS_PART_END_SCALE, <0.04, 0.04, 0.0>,
        PSYS_PART_START_COLOR, <0.62, 0.36, 0.14>, PSYS_PART_END_COLOR, <0.50, 0.28, 0.10>,
        PSYS_PART_START_ALPHA, 1.0, PSYS_PART_END_ALPHA, 0.6,
        PSYS_PART_FLAGS, PSYS_PART_INTERP_COLOR_MASK | PSYS_PART_INTERP_SCALE_MASK]);
}

default
{
    state_entry() { findFood(); }
    on_rez(integer p) { llResetScript(); }
    changed(integer c) { if (c & CHANGED_LINK) findFood(); }

    touch_start(integer n)
    {
        if (llGetTime() - gLast < AGAIN || !gFood || llDetectedTouchFace(0) == -1) return;
        gLast = llGetTime();
        gAt = llDetectedTouchPos(0);
        place(gAt + <0.0, 0.0, HEIGHT>);
        crumbs(0.7, 0.45, <0.0, 0.0, -2.0 * HEIGHT / 0.2>, 5, 0.4);     // falling
        gStep = 1;
        llSetTimerEvent(0.45);
    }

    timer()
    {
        if (gStep == 1)         // on the water, drifting apart
        {
            place(gAt + <0.0, 0.0, 0.02>);
            crumbs(0.10, 6.0, ZERO_VECTOR, 5, 0.5);
            llRegionSay(SCHOOL_CHANNEL, "FOOD|" + (string)gAt);
            gStep = 2;
            llSetTimerEvent(1.0);
            return;
        }
        llSetTimerEvent(0.0);
        llLinkParticleSystem(gFood, []);
    }
}
