// Goes in the glass of a fish tank (an upright cylinder). Tells any fish of the same owner how big the
// inside is, measured from the prim itself, so the tank can be moved or resized at any time.

integer CHANNEL = -7340211;     // same in FishSwimInTank.lsl

string inside()
{
    list shape = llGetPrimitiveParams([PRIM_TYPE]);
    vector size = llGetScale();
    vector c = llGetPos();
    float hollow = 0.95;                                    // not a hollowed cylinder: a guess at the glass
    if (llList2Integer(shape, 0) == PRIM_TYPE_CYLINDER && llList2Float(shape, 3) > 0.0)
        hollow = llList2Float(shape, 3);
    float across = size.x;
    if (size.y < across) across = size.y;
    return llDumpList2String(["TANK", c, across * 0.5 * hollow, c.z - size.z * 0.5, c.z + size.z * 0.5], "|");
}

default
{
    state_entry() { llListen(CHANNEL, "", NULL_KEY, "TANK?"); }
    on_rez(integer p) { llResetScript(); }
    listen(integer c, string n, key id, string m)
    {
        if (llGetOwnerKey(id) == llGetOwner()) llRegionSayTo(id, CHANNEL, inside());
    }
    changed(integer c)
    {
        if (c & (CHANGED_SCALE | CHANGED_SHAPE)) llRegionSay(CHANNEL, inside());
        if (c & CHANGED_OWNER) llResetScript();
    }
}
