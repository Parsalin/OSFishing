// ============================================================
// MARKET DISPLAY BUILDER (one-shot)
// ============================================================
// Builds the market stall described in lsl/Textures/Market/BUILD.md.
//
// 1. Rez 10 cubes and link them into one object (root + 9 children).
//    Prims already named after a row below keep that job wherever they sit
//    in the link order; unnamed cubes get the remaining rows.
// 2. Put every market_*.png texture and MarketDisplay.lsl in the ROOT prim.
// 3. Drop this script in. It names, sizes, places and textures every prim,
//    stands the stall on the spot the root cube was resting on, resets the
//    market script, then removes itself. To rebuild, drop in a fresh copy.
//
// The front faces the root's -X side. Turn the finished stall as you like.
// ============================================================

// Overall size. 1.0 = about 3.7 m wide and 4.1 m tall.
float   SCALE = 1.0;

// Height of the root's centre above the ground, in metres at SCALE 1.
float   ROOT_UP = 2.0;

// How the texture goes on:
//   0 = every face          1 = front and back only, other faces invisible
//   2 = front only, the other faces plain in the row's colour
//   3 = every face, with the top tiled along its length (the counter)
//   4 = no texture, just the colour
//
// name, size, offset from the root's centre, tilt (degrees about Y),
// texture, mode, repeats across, repeats up, colour
// Row 1 is the root (link 1). Its name is the object name and is never written.
list PRIMS = [
    "Board",         <0.10, 3.10, 1.86>, <0, 0, 0>,              0.0, "market_board",   2, 1.0, 1.0,  <0.03, 0.16, 0.40>,
    "MarketScreen",  <0.04, 2.88, 1.62>, <-0.06, 0, 0>,          0.0, "market_screen",  2, 1.0, 1.0,  <0.03, 0.16, 0.40>,
    "PostLeft",      <0.16, 0.16, 3.30>, <0, 1.65, -0.35>,       0.0, "",               4, 1.0, 1.0,  <1, 1, 1>,
    "PostRight",     <0.16, 0.16, 3.30>, <0, -1.65, -0.35>,      0.0, "",               4, 1.0, 1.0,  <1, 1, 1>,
    "Awning",        <1.10, 3.70, 0.06>, <-0.42, 0, 1.32>,     -20.0, "market_awning",  0, 1.0, 1.0,  <1, 1, 1>,
    "Valance",       <0.04, 3.70, 0.28>, <-0.94, 0, 1.01>,       0.0, "market_valance", 1, 1.0, 1.0,  <1, 1, 1>,
    "MarketSign",    <0.05, 2.24, 0.56>, <0, 0, 1.80>,           0.0, "market_sign",    1, 1.0, 1.0,  <1, 1, 1>,
    "Counter",       <0.70, 3.30, 0.10>, <-0.30, 0, -1.12>,      0.0, "market_wood",    3, 3.0, 0.2,  <1, 1, 1>,
    "Skirt",         <0.06, 3.10, 0.83>, <-0.55, 0, -1.585>,     0.0, "market_wood",    0, 3.0, 1.0,  <1, 1, 1>,
    "MarketButton",  <0.06, 1.80, 0.45>, <-0.60, 0, -1.55>,      0.0, "market_button",  1, 1.0, 1.0,  <1, 1, 1>
];
integer STRIDE = 9;

integer FRONT = 4;   // a box's -X face
integer BACK  = 2;
integer TOP   = 0;

vector wantSize(integer i)
{
    return llList2Vector(PRIMS, i * STRIDE + 1) * SCALE;
}

vector wantPos(integer i)
{
    return llList2Vector(PRIMS, i * STRIDE + 2) * SCALE;
}

rotation wantRot(integer i)
{
    return llEuler2Rot(<0.0, llList2Float(PRIMS, i * STRIDE + 3) * DEG_TO_RAD, 0.0>);
}

list surface(integer i)
{
    string  tex    = llList2String(PRIMS, i * STRIDE + 4);
    integer mode   = llList2Integer(PRIMS, i * STRIDE + 5);
    float   across = llList2Float(PRIMS, i * STRIDE + 6);
    float   up     = llList2Float(PRIMS, i * STRIDE + 7);
    vector  color  = llList2Vector(PRIMS, i * STRIDE + 8);

    list plain = [PRIM_TEXTURE, ALL_SIDES, TEXTURE_BLANK, <1, 1, 0>, ZERO_VECTOR, 0.0,
                  PRIM_COLOR, ALL_SIDES, color, 1.0];
    if (mode == 4 || llGetInventoryType(tex) != INVENTORY_TEXTURE) return plain;

    vector repeats = <across, up, 0>;
    if (mode == 1)
        return [PRIM_TEXTURE, ALL_SIDES, TEXTURE_TRANSPARENT, <1, 1, 0>, ZERO_VECTOR, 0.0,
                PRIM_COLOR, ALL_SIDES, <1, 1, 1>, 0.0,
                PRIM_TEXTURE, FRONT, tex, repeats, ZERO_VECTOR, 0.0, PRIM_COLOR, FRONT, <1, 1, 1>, 1.0,
                PRIM_TEXTURE, BACK,  tex, repeats, ZERO_VECTOR, 0.0, PRIM_COLOR, BACK,  <1, 1, 1>, 1.0];
    if (mode == 2)
        return plain + [PRIM_TEXTURE, FRONT, tex, repeats, ZERO_VECTOR, 0.0, PRIM_COLOR, FRONT, <1, 1, 1>, 1.0];

    list p = [PRIM_TEXTURE, ALL_SIDES, tex, repeats, ZERO_VECTOR, 0.0, PRIM_COLOR, ALL_SIDES, color, 1.0];
    if (mode == 3) p += [PRIM_TEXTURE, TOP, tex, <1, 4, 0>, ZERO_VECTOR, 0.0];
    return p;
}

checkTextures()
{
    list missing = [];
    integer i;
    integer count = llGetListLength(PRIMS) / STRIDE;
    for (i = 0; i < count; ++i)
    {
        string tex = llList2String(PRIMS, i * STRIDE + 4);
        if (tex != "" && llGetInventoryType(tex) != INVENTORY_TEXTURE && llListFindList(missing, [tex]) == -1)
            missing += tex;
    }
    if (missing != [])
        llOwnerSay("Missing textures in the root prim: " + llDumpList2String(missing, ", ")
            + ". Prims using them are built in a plain colour.");
}

build()
{
    integer count = llGetListLength(PRIMS) / STRIDE;
    integer links = llGetNumberOfPrims();
    if (links != count)
    {
        llOwnerSay("This needs exactly " + (string)count + " linked prims (root + "
            + (string)(count - 1) + "). The object has " + (string)links + ". Nothing changed.");
        return;
    }
    checkTextures();

    // Assign rows BY NAME first; unnamed prims take the rows left over.
    list rowLink = [1];
    list used = [1];
    integer i;
    integer l;
    for (i = 1; i < count; ++i)
    {
        integer found = 0;
        for (l = 2; l <= links && !found; ++l)
            if (llGetLinkName(l) == llList2String(PRIMS, i * STRIDE) && llListFindList(used, [l]) == -1) found = l;
        rowLink += [found];
        if (found) used += [found];
    }
    for (i = 1; i < count; ++i)
    {
        if (llList2Integer(rowLink, i) == 0)
        {
            integer free = 0;
            for (l = 2; l <= links && !free; ++l)
            {
                if (llListFindList(used, [l]) == -1)
                {
                    integer named = FALSE;
                    integer r;
                    for (r = 1; r < count; ++r)
                        if (llGetLinkName(l) == llList2String(PRIMS, r * STRIDE)) named = TRUE;
                    if (!named) free = l;
                }
            }
            if (!free)
            {
                llOwnerSay("Could not find a prim for \"" + llList2String(PRIMS, i * STRIDE)
                    + "\": two prims share a name. Rename the duplicate and try again. Nothing changed.");
                return;
            }
            rowLink = llListReplaceList(rowLink, [free], i, i);
            used += [free];
        }
    }

    // Where the object rests now. On a rebuild the root hangs in the air, and
    // its description says how high.
    vector rootSize = llGetScale();
    float  rested   = rootSize.z * 0.5;
    string desc     = llGetObjectDesc();
    if (llSubStringIndex(desc, "stall up=") == 0) rested = (float)llGetSubString(desc, 9, -1);

    for (i = 0; i < count; ++i)
    {
        integer link = llList2Integer(rowLink, i);
        list p = [];
        if (link != 1) p += [PRIM_NAME, llList2String(PRIMS, i * STRIDE), PRIM_DESC, ""];
        else           p += [PRIM_DESC, "stall up=" + (string)(ROOT_UP * SCALE)];
        p += [
            PRIM_TYPE, PRIM_TYPE_BOX, PRIM_HOLE_DEFAULT, <0, 1, 0>, 0.0,
                ZERO_VECTOR, <1, 1, 0>, ZERO_VECTOR,
            PRIM_SIZE, wantSize(i),
            PRIM_GLOW, ALL_SIDES, 0.0,
            PRIM_FULLBRIGHT, ALL_SIDES, FALSE,
            PRIM_TEXT, "", ZERO_VECTOR, 0.0
        ];
        if (link != 1) p += [PRIM_POS_LOCAL, wantPos(i), PRIM_ROT_LOCAL, wantRot(i)];
        p += surface(i);
        // Readable at night
        string name = llList2String(PRIMS, i * STRIDE);
        if (name == "MarketScreen" || name == "MarketSign" || name == "MarketButton")
            p += [PRIM_FULLBRIGHT, ALL_SIDES, TRUE];
        llSetLinkPrimitiveParamsFast(link, p);
        if (name == "MarketScreen") llClearLinkMedia(link, FRONT);
    }

    // Verify every prim took its layout.
    for (i = 1; i < count; ++i)
    {
        integer link = llList2Integer(rowLink, i);
        list got = llGetLinkPrimitiveParams(link, [PRIM_SIZE, PRIM_POS_LOCAL]);
        if (llVecDist(llList2Vector(got, 0), wantSize(i)) > 0.005 || llVecDist(llList2Vector(got, 1), wantPos(i)) > 0.005)
        {
            llSetLinkPrimitiveParams(link, [PRIM_SIZE, wantSize(i), PRIM_POS_LOCAL, wantPos(i), PRIM_ROT_LOCAL, wantRot(i)]);
            llOwnerSay("Builder: \"" + llList2String(PRIMS, i * STRIDE) + "\" needed a second try.");
        }
    }

    llSetPos(llGetPos() + <0.0, 0.0, ROOT_UP * SCALE - rested>);

    integer s;
    for (s = 0; s < llGetInventoryNumber(INVENTORY_SCRIPT); ++s)
    {
        string script = llGetInventoryName(INVENTORY_SCRIPT, s);
        if (script != llGetScriptName()) llResetOtherScript(script);
    }

    llOwnerSay("Built the market stall at " + (string)llRound(SCALE * 100)
        + "% size. The builder has removed itself; drop a fresh copy in to rebuild.");
    llRemoveInventory(llGetScriptName());
}

default
{
    state_entry()
    {
        build();
    }
}
