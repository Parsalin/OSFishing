// ============================================================
// GATHERING SPOT - sit down, and the patch opens on your HUD
// ============================================================
// Scenery that knows its KIND. It has no menus and no settings: who may have
// one out, how full it is and what is found are all decided by the server
// (docs/GATHERING.md). When someone sits, it asks their own HUD to open the
// gathering page, then acts out every dig or sweep they make there.
//
// One script for every kind. It knows its kind from the animations inside
// it (setKind); everything that differs is set there.
//
// PIECES (linked prims, by name; a missing one is skipped):
//   Item     what the spot gives. Hidden while there's nothing left.
//   Base     the ground: the root. Plants: always there.
//   Tool     the tool lying in the scene. Hidden while the sitter holds one.
//   Find_<x> an extra find. Hidden, and shown for a moment when it turns up.
//   Trap     a shrimp trap: gone while it is down in the water. Line: its rope then, hidden otherwise.
//
// CONTENTS (a missing one is skipped):
//               worms                              minnows
//   animations: dig_idle, dig_scoop, dig_find      net_idle, net_sweep, net_find
//   sounds:     soil_scoop, soil_worm, soil_find   water_dip, water_fish, water_glass
//   object:     OSFishing Trowel                   OSFishing Minnow Net
//               (each with GatherTool.lsl in it)
//               crickets (bare hands, no tool)
//   animations: cricket_idle, cricket_cup, cricket_peek
//   sounds:     leaf_rustle, cricket_caught, leaf_find, and cricket_song: the log
//               sings by itself now and then, until someone sits down
//               grasshoppers
//   animations: hat_idle, hat_drop, hat_peek
//   sounds:     hat_flop, hopper_caught, meadow_find, and hopper_leap while nobody is there
//   object:     OSFishing Straw Hat
//               corn
//   animations: corn_idle, corn_pull, corn_rub, corn_pick
//   sounds:     husk_tear, corn_kernels, corn_drop, corn_find
//   object:     OSFishing Corn (with corn_munch and corn_crunch inside it)
//               bread (bare hands, no tool)
//   animations: dough_idle, dough_fold, dough_dust, dough_ball, dough_pick
//   sounds:     dough_squish, flour_puff, dough_splash, dough_pat, picnic_find
//   object:     OSFishing Bread Roll (with roll_eat and roll_bite inside it): only to keep
//               shrimp (bare hands, no tool)
//   animations: rope_idle, rope_haul, rope_take
//   sounds:     rope_creak, trap_splash, shrimp_flick, shell_find
//   object:     OSFishing Seashell (with shell_listen and shell_sea inside it): only to keep
//               leeches (a bare foot, no tool)
//   animations: bog_idle, bog_shiver, bog_lift
//   sounds:     bog_dip, leech_tickle, bog_squelch, leech_pluck, bog_find
//   object:     OSFishing Leech Jar (with jar_look and jar_clink inside it): only to keep
//               clay (a crafting part, not bait)
//   animations: wire_idle, wire_cut, wire_press
//   sounds:     wire_slide, wire_snag, clay_slap, clay_find
//   object:     OSFishing Clay Wire (held), OSFishing Clay Fish (to keep, with fish_show and fish_pat inside it)
//               beeswax (a crafting part)
//   animations: hive_idle, hive_puff, hive_snap, hive_sting
//   sounds:     hive_hum, smoke_puff, wax_snap, bee_sting, hive_find
//   object:     OSFishing Smoke Bundle (held), OSFishing Beeswax Candle (to keep, with candle_blow,
//               candle_strike and candle_puff inside it)
//               herbs (a crafting part)
//   animations: herb_idle, herb_turn, herb_snip, nettle_ouch
//   sounds:     herb_rustle, snips_cut, herb_sweet, nettle_sting, herb_find
//   object:     OSFishing Snips (held), OSFishing Herb Sprig (to keep)
//               berries (a crafting part)
//   animations: berry_idle, berry_shake, berry_peek, berry_pick
//   sounds:     berry_leaves, berry_patter, berry_grass, berry_find
//   object:     OSFishing Basket (held), OSFishing Berry Basket (to keep, with berry_toss and berry_pop inside it)
//               shells (a crafting part; bare hands, no tool)
//   animations: beach_idle, beach_brush, beach_lift, beach_toss
//   sounds:     sand_brush, shell_lift, sand_thud, beach_find, and wave_wash: with each wave on
//               the page, and now and then while nobody is there
//   object:     OSFishing Shell Necklace: only to keep
//               glow grubs (only at night, by this region's own sun)
//   animations: grub_idle, grub_dark, grub_reach
//   sounds:     lamp_click, pebble_shift, grub_glow, grub_find
//   object:     OSFishing Lantern
//
// CHANNEL -7710005 (shared with fishing spots, markets and prep tables):
//   out: GATHER_OPEN|<spot id>|<sitter>   region-wide, for the sitter's HUD
//        GATHER_CLOSE|<sitter>            they got up
//   in:  GATHER_ACK                       from that HUD: "I've got it"
//        GATHER_ACT|<result>|<part>       from that HUD: act it out.
//                                         result: none, bait or find; or keep: give
//                                         them a copy of the tool (a button on the page);
//                                         or dark / light: the lantern was covered, uncovered.
//                                         part swap: they put one ear back for another;
//                                         flour / water: that went on the dough;
//                                         roll: the dough is rolled into balls;
//                                         out: the trap goes into the water, rope: it stays there
//                                         a while longer, haul (or what was found): it comes in;
//                                         dip: the foot goes in the bog, tickle: one settled on it,
//                                         lift (or what was found): out with it;
//                                         cut: the wire goes through, snag: a stone stopped it;
//                                         puff: smoke, snap: wax comes off, sting: it did not;
//                                         turn: a leaf is turned over, snip: one is cut, nettle: ouch;
//                                         catch: berries in the basket, miss: in the grass, green: only leaves;
//                                         wave: one runs up the beach, brush: sand swept away, shell: a whole
//                                         one is lifted, dud: not a whole one, over the shoulder with it
//        GATHER_FIT|<you>|<tool>|<turn>|<face>   from that HUD: how this avatar likes to
//                                         sit and hold the tool (Adjust on the page)
// The tool is talked to on a channel of its own, made up for each one.
// ============================================================

string  KIND;
vector  STAND;               // where the sitter is: from the middle, height above the bottom. They face +X
string  TOOL;
string  ANIM_IDLE;
string  ANIM_ACT;
string  ANIM_FIND;
string  SND_ACT;
string  SND_BAIT;
string  SND_FIND;
float   DIG_SEC;             // into ANIM_ACT, it comes up
float   DIP_SEC  = 0.0;      // into ANIM_ACT, the net goes in or the hat comes down. 0 = at once
integer WATER    = FALSE;    // a splash then, not a puff
string  SND_ALONE = "";      // heard now and then while nobody sits here
integer PEEK     = FALSE;    // ANIM_FIND also follows a catch, not just an extra find
string  ANIM_BAIT = "";      // follows a catch (when it isn't ANIM_FIND)
string  ANIM_PICK = "";      // picks a find up, instead of ANIM_ACT
string  SND_SWAP = "";
string  ANIM_ADD = "";       // puts flour or water on, instead of ANIM_ACT
string  SND_FLOUR = "";
string  SND_WATER = "";
string  KEEP     = "";       // what they may keep, when it isn't the tool
string  SND_ROPE = "";       // a trap on a rope belongs here: the rope, felt
string  ANIM_SHIVER = "";    // a bare foot in the bog belongs here: one has settled on it
string  SND_DIP = "";
string  SND_TICKLE = "";
string  SND_SNAG = "";       // a wire belongs here: it caught on a stone
string  ANIM_STING = "";     // smoke belongs here: a hand among the bees
string  SND_STING = "";
string  ANIM_TURN = "";      // leaves belong here: one is turned over, not cut. On a beach: sand is brushed away
string  SND_TURN = "";
string  ANIM_HURT = "";      // and that was a nettle. On a beach: no good, and thrown away
string  SND_HURT = "";
string  SND_MISS = "";       // berries belong here: these fell in the grass
string  ANIM_DARK = "";      // a lantern belongs here: this is how they cover it
string  SND_LAMP = "";
integer NIGHT    = FALSE;    // only at night: tell the server when that changes
vector  DUST     = <0.30, 0.21, 0.14>;   // colour of what gets stirred up

setKind() {
    if (llGetInventoryType("net_idle") == INVENTORY_ANIMATION) {
        KIND = "minnow_shallows";
        STAND = <-0.64, 0.0, 0.14>;
        TOOL = "OSFishing Minnow Net";
        ANIM_IDLE = "net_idle";   ANIM_ACT = "net_sweep"; ANIM_FIND = "net_find";
        SND_ACT = "water_dip";    SND_BAIT = "water_fish"; SND_FIND = "water_glass";
        WATER = TRUE;
        DIP_SEC = 0.9;
        DIG_SEC = 2.65;
        return;
    }
    if (llGetInventoryType("hat_idle") == INVENTORY_ANIMATION) {
        KIND = "grasshopper_meadow";
        STAND = <-0.68, 0.0, 0.29>;
        TOOL = "OSFishing Straw Hat";
        ANIM_IDLE = "hat_idle";   ANIM_ACT = "hat_drop"; ANIM_FIND = "hat_peek";
        SND_ACT = "hat_flop";     SND_BAIT = "hopper_caught"; SND_FIND = "meadow_find";
        SND_ALONE = "hopper_leap";
        PEEK = TRUE;
        DUST = <0.62, 0.64, 0.28>;
        DIP_SEC = 0.6;
        DIG_SEC = 1.9;
        return;
    }
    if (llGetInventoryType("grub_idle") == INVENTORY_ANIMATION) {
        KIND = "glow_grubs";
        STAND = <-0.66, 0.0, 0.27>;
        TOOL = "OSFishing Lantern";
        ANIM_IDLE = "grub_idle";  ANIM_ACT = "grub_reach"; ANIM_FIND = "";
        SND_ACT = "pebble_shift"; SND_BAIT = "grub_glow"; SND_FIND = "grub_find";
        SND_ALONE = "grub_glow";
        ANIM_DARK = "grub_dark";  SND_LAMP = "lamp_click";
        NIGHT = TRUE;
        DUST = <0.34, 0.33, 0.34>;
        DIP_SEC = 0.9;
        DIG_SEC = 2.5;
        return;
    }
    if (llGetInventoryType("corn_idle") == INVENTORY_ANIMATION) {
        KIND = "corn_basket";
        STAND = <-0.80, 0.0, 0.08>;
        TOOL = "OSFishing Corn";
        ANIM_IDLE = "corn_idle";  ANIM_ACT = "corn_pull"; ANIM_FIND = "";
        ANIM_BAIT = "corn_rub";   ANIM_PICK = "corn_pick";
        SND_ACT = "husk_tear";    SND_BAIT = "corn_kernels"; SND_FIND = "corn_find";
        SND_SWAP = "corn_drop";
        DUST = <0.68, 0.72, 0.40>;
        DIP_SEC = 0.5;
        DIG_SEC = 1.3;
        return;
    }
    if (llGetInventoryType("dough_idle") == INVENTORY_ANIMATION) {
        KIND = "bread_picnic";
        STAND = <-0.70, -0.05, 0.11>;
        TOOL = "";
        KEEP = "OSFishing Bread Roll";
        ANIM_IDLE = "dough_idle"; ANIM_ACT = "dough_fold"; ANIM_FIND = "";
        ANIM_BAIT = "dough_ball"; ANIM_PICK = "dough_pick"; ANIM_ADD = "dough_dust";
        SND_ACT = "dough_squish"; SND_BAIT = "dough_pat"; SND_FIND = "picnic_find";
        SND_FLOUR = "flour_puff"; SND_WATER = "dough_splash";
        DUST = <0.95, 0.93, 0.88>;
        DIP_SEC = 0.75;
        DIG_SEC = 1.3;
        return;
    }
    if (llGetInventoryType("rope_idle") == INVENTORY_ANIMATION) {
        KIND = "shrimp_trap";
        STAND = <-0.68, 0.0, 0.21>;      // the rope goes out below the ground: that is our bottom
        TOOL = "";
        KEEP = "OSFishing Seashell";
        ANIM_IDLE = "rope_idle"; ANIM_ACT = "rope_haul"; ANIM_FIND = "rope_take";
        ANIM_BAIT = "rope_take";
        SND_ACT = "trap_splash"; SND_BAIT = "shrimp_flick"; SND_FIND = "shell_find";
        SND_ROPE = "rope_creak";
        WATER = TRUE;
        DIP_SEC = 1.7;
        DIG_SEC = 2.6;
        return;
    }
    if (llGetInventoryType("bog_idle") == INVENTORY_ANIMATION) {
        KIND = "leech_bog";
        STAND = <-0.56, 0.02, 0.14>;     // on the boulder; its foot reaches 6 cm below the mud
        TOOL = "";
        KEEP = "OSFishing Leech Jar";
        ANIM_IDLE = "bog_idle";   ANIM_ACT = "bog_lift"; ANIM_FIND = "";
        ANIM_SHIVER = "bog_shiver";
        SND_ACT = "bog_squelch";  SND_BAIT = "leech_pluck"; SND_FIND = "bog_find";
        SND_DIP = "bog_dip";      SND_TICKLE = "leech_tickle";
        WATER = TRUE;
        DIP_SEC = 0.5;
        DIG_SEC = 1.85;
        return;
    }
    if (llGetInventoryType("wire_idle") == INVENTORY_ANIMATION) {
        KIND = "clay_bank";
        STAND = <-0.66, 0.0, 0.09>;
        TOOL = "OSFishing Clay Wire";
        KEEP = "OSFishing Clay Fish";
        ANIM_IDLE = "wire_idle";  ANIM_ACT = "wire_cut"; ANIM_FIND = "wire_press";
        ANIM_BAIT = "wire_press";
        SND_ACT = "wire_slide";   SND_BAIT = "clay_slap"; SND_FIND = "clay_find";
        SND_SNAG = "wire_snag";
        DUST = <0.45, 0.31, 0.21>;
        DIP_SEC = 0.5;
        DIG_SEC = 1.9;
        return;
    }
    if (llGetInventoryType("hive_idle") == INVENTORY_ANIMATION) {
        KIND = "beehive";
        STAND = <-0.74, 0.0, 0.09>;
        TOOL = "OSFishing Smoke Bundle";
        KEEP = "OSFishing Beeswax Candle";
        ANIM_IDLE = "hive_idle";  ANIM_ACT = "hive_puff"; ANIM_FIND = "";
        ANIM_BAIT = "hive_snap";  ANIM_STING = "hive_sting";
        SND_ACT = "smoke_puff";   SND_BAIT = "wax_snap";  SND_FIND = "hive_find";
        SND_STING = "bee_sting";  SND_ALONE = "hive_hum";
        DIP_SEC = 0.6;
        DIG_SEC = 1.0;
        return;
    }
    if (llGetInventoryType("herb_idle") == INVENTORY_ANIMATION) {
        KIND = "herb_patch";
        STAND = <-0.66, 0.0, 0.09>;
        TOOL = "OSFishing Snips";
        KEEP = "OSFishing Herb Sprig";
        ANIM_IDLE = "herb_idle";  ANIM_ACT = "herb_snip"; ANIM_FIND = "";
        ANIM_TURN = "herb_turn";  SND_TURN = "herb_rustle";
        ANIM_HURT = "nettle_ouch"; SND_HURT = "nettle_sting";
        SND_ACT = "snips_cut";    SND_BAIT = "herb_sweet"; SND_FIND = "herb_find";
        DUST = <0.30, 0.46, 0.17>;
        DIP_SEC = 0.9;
        DIG_SEC = 1.8;
        return;
    }
    if (llGetInventoryType("berry_idle") == INVENTORY_ANIMATION) {
        KIND = "berry_bush";
        STAND = <-0.64, 0.0, 0.09>;
        TOOL = "OSFishing Basket";
        KEEP = "OSFishing Berry Basket";
        ANIM_IDLE = "berry_idle"; ANIM_ACT = "berry_shake"; ANIM_FIND = "berry_pick";
        ANIM_BAIT = "berry_peek";
        SND_ACT = "berry_leaves"; SND_BAIT = "berry_patter"; SND_FIND = "berry_find";
        SND_MISS = "berry_grass";
        DUST = <0.22, 0.40, 0.14>;
        DIP_SEC = 0.55;
        DIG_SEC = 1.25;
        return;
    }
    if (llGetInventoryType("beach_idle") == INVENTORY_ANIMATION) {
        KIND = "beach_pile";
        STAND = <-0.66, 0.0, 0.11>;
        TOOL = "";
        KEEP = "OSFishing Shell Necklace";
        ANIM_IDLE = "beach_idle"; ANIM_ACT = "beach_lift"; ANIM_FIND = "";
        ANIM_TURN = "beach_brush"; SND_TURN = "sand_brush";
        ANIM_HURT = "beach_toss"; SND_HURT = "sand_thud";
        SND_ACT = "sand_brush";   SND_BAIT = "shell_lift"; SND_FIND = "beach_find";
        SND_ALONE = "wave_wash";
        DUST = <0.70, 0.56, 0.38>;
        DIP_SEC = 0.5;
        DIG_SEC = 1.25;
        return;
    }
    if (llGetInventoryType("cricket_idle") == INVENTORY_ANIMATION) {
        KIND = "cricket_log";
        STAND = <-0.70, 0.0, 0.05>;
        TOOL = "";
        ANIM_IDLE = "cricket_idle"; ANIM_ACT = "cricket_cup"; ANIM_FIND = "cricket_peek";
        SND_ACT = "leaf_rustle";  SND_BAIT = "cricket_caught"; SND_FIND = "leaf_find";
        SND_ALONE = "cricket_song";
        PEEK = TRUE;
        DUST = <0.55, 0.33, 0.13>;
        DIP_SEC = 0.0;
        DIG_SEC = 1.75;
        return;
    }
    KIND = "worm_patch";
    STAND = <-0.68, 0.0, 0.11>;
    TOOL = "OSFishing Trowel";
    ANIM_IDLE = "dig_idle";   ANIM_ACT = "dig_scoop"; ANIM_FIND = "dig_find";
    SND_ACT = "soil_scoop";   SND_BAIT = "soil_worm"; SND_FIND = "soil_find";
    DIP_SEC = 0.0;
    DIG_SEC = 1.1;
}

string  API_URL  = "https://osfishing.flamesfall.net/api/";
string  SITE_URL = "https://osfishing.flamesfall.net/";
integer CH_HUD   = -7710005;
float   ACK_WAIT = 5.0;      // seconds for the HUD to answer
float   FIND_SEC = 12.0;     // an extra find stays in the scene this long
float   RETRY    = 300.0;    // after a check-in that failed

integer gSpotId  = 0;        // 0 = the server doesn't know us yet
integer gReady   = FALSE;    // there is something to gather
string  gUrl     = "";
key     gReq     = NULL_KEY;
integer gCheckAt = 0;        // when to check in again
key     gSitter  = NULL_KEY;
integer gListen  = 0;
integer gAckBy   = 0;        // the HUD must have answered by then. 0 = it did
integer gHoldCh  = 0;        // the tool's channel, 0 = none out
integer gHold    = 0;        // its listen handle
list    gNoTool  = [];       // said no to holding the tool (until the script resets)
string  gResult  = "";       // go being acted out: "" = none
string  gPart    = "";
float   gDigAt   = 0.0;
float   gDipAt   = 0.0;      // the net goes in then. 0 = it has
string  gShown   = "";       // the find lying in the scene now
float   gHideAt  = 0.0;
float   gGiveAt  = 0.0;      // no other copy of the tool before then
integer gOut     = FALSE;    // the trap is down in the water
integer gEmpty   = FALSE;    // it came up with nothing in it
integer gDark    = FALSE;    // the sitter has covered the lantern
integer gHeld    = FALSE;    // they hold the tool
integer gNight   = -1;       // what we last told the server
float   gSingAt  = 0.0;      // when SND_ALONE is next
vector  gFace    = ZERO_VECTOR;   // and which way they face, in degrees
vector  gFit     = ZERO_VECTOR;   // the sitter's own place, from STAND
string  gToolFit = "";       // and how they hold the tool: FIT|<move>|<turn>
float   gFloor   = 0.0;      // our bottom, from the middle. Measured while nobody sits

string detectGrid() {
    string h = llGetSimulatorHostname();
    if (h == "") h = llGetEnv("simulator_hostname");
    if (h == "") return "unknown";
    if (llSubStringIndex(h, ":") == -1) h += ":8002";
    return h;
}

string jget(string body, string k) {
    string v = llJsonGetValue(body, [k]);
    if (v == JSON_INVALID) return "";
    return v;
}

// ── The scene ──

integer linkNamed(string name) {
    integer i = llGetNumberOfPrims();
    for (; i > 1; --i) if (llGetLinkName(i) == name) return i;
    return 0;
}

showPiece(string name, integer on) {
    integer i = linkNamed(name);
    if (i) llSetLinkAlpha(i, (float)on, ALL_SIDES);
}

// What the spot gives lies there while there is some. In a trap, it goes and comes with the trap.
showItem() {
    showPiece("Item", gReady && !gOut && !gEmpty);
}

setTrap(integer out) {
    if (SND_ROPE == "") return;
    gOut = out;
    showPiece("Trap", !out);
    showPiece("Line", out);
    showItem();
}

hideFinds() {
    integer i = llGetNumberOfPrims();
    for (; i > 1; --i) if (llSubStringIndex(llGetLinkName(i), "Find_") == 0) llSetLinkAlpha(i, 0.0, ALL_SIDES);
    gShown = "";
}

// The region's own sun, whatever the clock says elsewhere.
integer isNight() {
    vector sun = llGetSunDirection();
    return sun.z < 0.0;
}

// Grubs glow for an empty place and in the dark; by lantern light there is nothing to
// see. The lantern in the scene burns while someone sits here and doesn't hold theirs.
// Its faces: 0 flame, 1 glass, 2 brass.
lights() {
    if (ANIM_DARK == "") return;
    integer on = gReady && (gSitter == NULL_KEY || gDark);
    integer i = linkNamed("Item");
    if (i) llSetLinkPrimitiveParamsFast(i, [PRIM_FULLBRIGHT, ALL_SIDES, on, PRIM_GLOW, ALL_SIDES, 0.22 * on]);
    showPiece("Item", on);
    i = linkNamed("Tool");
    on = gSitter != NULL_KEY && !gDark && !gHeld;
    if (i) llSetLinkPrimitiveParamsFast(i, [PRIM_POINT_LIGHT, on, <1.0, 0.72, 0.40>, 1.0, 6.0, 0.9,
        PRIM_FULLBRIGHT, 0, on, PRIM_GLOW, 0, 0.30 * on, PRIM_COLOR, 0, <1.0, 1.0, 1.0>, (float)on]);
}

// Covered or uncovered on the page.
cover(integer dark) {
    if (ANIM_DARK == "" || dark == gDark) return;
    gDark = dark;
    playSound(SND_LAMP, 0.5);
    anim(ANIM_DARK, dark);
    if (gHoldCh) llRegionSay(gHoldCh, llList2String(["LIGHT", "DARK"], dark));
    lights();
}

// A puff of soil or bits of leaf: short, low and the colour of the ground.
puff() {
    llLinkParticleSystem(digLink(), [
        PSYS_PART_FLAGS, PSYS_PART_INTERP_COLOR_MASK | PSYS_PART_INTERP_SCALE_MASK,
        PSYS_SRC_PATTERN, PSYS_SRC_PATTERN_ANGLE_CONE,
        PSYS_SRC_ANGLE_BEGIN, 0.0, PSYS_SRC_ANGLE_END, 0.9,
        PSYS_PART_START_COLOR, DUST, PSYS_PART_END_COLOR, DUST + <0.08, 0.07, 0.06>,
        PSYS_PART_START_ALPHA, 0.75, PSYS_PART_END_ALPHA, 0.0,
        PSYS_PART_START_SCALE, <0.04, 0.04, 0.0>, PSYS_PART_END_SCALE, <0.07, 0.07, 0.0>,
        PSYS_PART_MAX_AGE, 0.6, PSYS_SRC_ACCEL, <0.0, 0.0, -1.8>,
        PSYS_SRC_BURST_SPEED_MIN, 0.25, PSYS_SRC_BURST_SPEED_MAX, 0.7,
        PSYS_SRC_BURST_RATE, 0.05, PSYS_SRC_BURST_PART_COUNT, 3, PSYS_SRC_MAX_AGE, 0.35]);
}

// Ripe berries out of the bush, towards whoever shook it.
berries() {
    llLinkParticleSystem(digLink(), [
        PSYS_PART_FLAGS, 0,
        PSYS_SRC_PATTERN, PSYS_SRC_PATTERN_EXPLODE, PSYS_SRC_BURST_RADIUS, 0.10,
        PSYS_PART_START_COLOR, <0.68, 0.06, 0.07>, PSYS_PART_START_ALPHA, 1.0,
        PSYS_PART_START_SCALE, <0.032, 0.032, 0.0>,
        PSYS_PART_MAX_AGE, 0.5, PSYS_SRC_ACCEL, <-1.6, 0.0, -3.6> * llGetRot(),
        PSYS_SRC_BURST_SPEED_MIN, 0.0, PSYS_SRC_BURST_SPEED_MAX, 0.15,
        PSYS_SRC_BURST_RATE, 0.06, PSYS_SRC_BURST_PART_COUNT, 3, PSYS_SRC_MAX_AGE, 0.4]);
}

// A ring on the water where the net goes in.
ripple() {
    llLinkParticleSystem(digLink(), [
        PSYS_PART_FLAGS, PSYS_PART_INTERP_COLOR_MASK | PSYS_PART_INTERP_SCALE_MASK,
        PSYS_SRC_PATTERN, PSYS_SRC_PATTERN_ANGLE_CONE,
        PSYS_SRC_ANGLE_BEGIN, 1.50, PSYS_SRC_ANGLE_END, 1.57,
        PSYS_PART_START_COLOR, <0.92, 0.97, 1.0>, PSYS_PART_END_COLOR, <0.80, 0.92, 1.0>,
        PSYS_PART_START_ALPHA, 0.5, PSYS_PART_END_ALPHA, 0.0,
        PSYS_PART_START_SCALE, <0.03, 0.03, 0.0>, PSYS_PART_END_SCALE, <0.05, 0.05, 0.0>,
        PSYS_PART_MAX_AGE, 1.0, PSYS_SRC_BURST_RADIUS, 0.05, PSYS_SRC_ACCEL, <0.0, 0.0, 0.05>,
        PSYS_SRC_BURST_SPEED_MIN, 0.24, PSYS_SRC_BURST_SPEED_MAX, 0.27,
        PSYS_SRC_BURST_RATE, 0.3, PSYS_SRC_BURST_PART_COUNT, 30, PSYS_SRC_MAX_AGE, 0.5]);
}

// A few slow glints over a good find.
glint(integer link) {
    llLinkParticleSystem(link, [
        PSYS_PART_FLAGS, PSYS_PART_INTERP_COLOR_MASK | PSYS_PART_INTERP_SCALE_MASK | PSYS_PART_EMISSIVE_MASK,
        PSYS_SRC_PATTERN, PSYS_SRC_PATTERN_EXPLODE, PSYS_SRC_BURST_RADIUS, 0.06,
        PSYS_PART_START_COLOR, <1.0, 0.95, 0.75>, PSYS_PART_END_COLOR, <1.0, 0.85, 0.5>,
        PSYS_PART_START_ALPHA, 0.9, PSYS_PART_END_ALPHA, 0.0,
        PSYS_PART_START_SCALE, <0.04, 0.04, 0.0>, PSYS_PART_END_SCALE, <0.04, 0.04, 0.0>,
        PSYS_PART_MAX_AGE, 1.4, PSYS_SRC_ACCEL, <0.0, 0.0, 0.08>,
        PSYS_SRC_BURST_SPEED_MIN, 0.02, PSYS_SRC_BURST_SPEED_MAX, 0.08,
        PSYS_SRC_BURST_RATE, 0.25, PSYS_SRC_BURST_PART_COUNT, 2, PSYS_SRC_MAX_AGE, 2.0]);
}

// Where the digging happens: at the Item, or a find near the middle, or the root.
integer digLink() {
    integer i = linkNamed("Item");
    if (!i) i = linkNamed("Find_Beeswax");
    if (i) return i;
    return LINK_THIS;
}

playSound(string s, float volume) {
    if (llGetInventoryType(s) == INVENTORY_SOUND) llTriggerSound(s, volume);
}

anim(string a, integer on) {
    if (!(llGetPermissions() & PERMISSION_TRIGGER_ANIMATION)) return;
    if (llGetPermissionsKey() != gSitter || llGetAgentSize(gSitter) == ZERO_VECTOR) return;
    if (llGetInventoryType(a) != INVENTORY_ANIMATION) return;
    if (on) llStartAnimation(a);
    else llStopAnimation(a);
}

// ── The server ──

checkIn() {
    vector p = llGetPos();
    gCheckAt = llGetUnixTime() + (integer)RETRY;   // the answer sets the real time
    string night = "";
    if (NIGHT) {
        gNight = isNight();
        night = "&night=" + (string)gNight;
    }
    gReq = llHTTPRequest(API_URL, [
        HTTP_METHOD, "POST",
        HTTP_MIMETYPE, "application/x-www-form-urlencoded",
        HTTP_BODY_MAXLENGTH, 2048
    ], "action=gather_spot_register&kind=" + KIND + "&grid_name=" + llEscapeURL(detectGrid()) + night
        + "&callback_url=" + llEscapeURL(gUrl)
        + "&pos_x=" + (string)p.x + "&pos_y=" + (string)p.y + "&pos_z=" + (string)p.z);
}

// ── The sitter ──

measure() {
    list bb = llGetBoundingBox(llGetKey());
    vector lo = llList2Vector(bb, 0);
    gFloor = lo.z;
    // placeSitter does the exact placing; 0.35 is the viewer's own sit offset
    llSitTarget(STAND + <0.0, 0.0, gFloor + 0.9 - 0.35>, ZERO_ROTATION);
}

// The seated avatar is one of the last links. Its position is its middle, so
// any height kneels on the ground. (The same way AVsitter does it; the tiny
// turn makes every viewer notice the move.)
placeSitter() {
    vector size = llGetAgentSize(gSitter);
    if (gSitter == NULL_KEY || size == ZERO_VECTOR) return;
    integer link = llGetNumberOfPrims();
    while (link > 1 && llGetLinkKey(link) != gSitter) --link;
    if (link < 2) return;
    llSetLinkPrimitiveParamsFast(link, [PRIM_ROT_LOCAL, llEuler2Rot((gFace + <0.0, 0.0, 0.002>) * DEG_TO_RAD),
        PRIM_POS_LOCAL, STAND + gFit + <0.0, 0.0, gFloor + size.z * 0.5>]);
}

openPage() {
    if (gSpotId == 0) {
        llRegionSayTo(gSitter, 0, "This spot isn't ready yet. Try again in a moment.");
        if (gReq == NULL_KEY) checkIn();
        return;
    }
    gAckBy = llGetUnixTime() + (integer)ACK_WAIT;
    llRegionSay(CH_HUD, "GATHER_OPEN|" + (string)gSpotId + "|" + (string)gSitter);
}

// Offer the tool to hold. The viewer asks them; the tool only lives while they sit.
offerTool() {
    if (gHoldCh || llGetInventoryType(TOOL) != INVENTORY_OBJECT || llListFindList(gNoTool, [gSitter]) != -1) return;
    gHoldCh = -1000000 - (integer)llFrand(1000000000.0);
    gHold = llListen(gHoldCh, "", NULL_KEY, "");
    llRezObject(TOOL, llGetPos() + <0.0, 0.0, 0.4>, ZERO_VECTOR, ZERO_ROTATION, gHoldCh);
}

takeTool() {
    if (gHoldCh) llRegionSay(gHoldCh, "OFF");
    if (gHold) llListenRemove(gHold);
    gHoldCh = 0;
    gHold = 0;
    gHeld = FALSE;
    showPiece("Tool", TRUE);
    lights();
}

checkSeat() {
    key sitter = llAvatarOnSitTarget();
    if (sitter == gSitter) return;
    if (gSitter != NULL_KEY) {
        llRegionSay(CH_HUD, "GATHER_CLOSE|" + (string)gSitter);
        anim(ANIM_FIND, FALSE);
        anim(ANIM_ACT, FALSE);
        anim(ANIM_BAIT, FALSE);
        anim(ANIM_PICK, FALSE);
        anim(ANIM_ADD, FALSE);
        anim(ANIM_IDLE, FALSE);
        anim(ANIM_DARK, FALSE);
        anim(ANIM_SHIVER, FALSE);
        anim(ANIM_STING, FALSE);
        anim(ANIM_TURN, FALSE);
        anim(ANIM_HURT, FALSE);
        takeTool();
        gResult = "";
        gAckBy = 0;
    }
    if (gListen) { llListenRemove(gListen); gListen = 0; }
    gSitter = sitter;
    gFit = ZERO_VECTOR;
    gFace = ZERO_VECTOR;
    gToolFit = "";
    gDark = FALSE;
    lights();
    gEmpty = FALSE;
    setTrap(FALSE);
    if (gSitter == NULL_KEY) {
        setTimer();
        return;
    }
    gListen = llListen(CH_HUD, "", NULL_KEY, "");
    llRequestPermissions(gSitter, PERMISSION_TRIGGER_ANIMATION);
    openPage();
    setTimer();
}

// A copy of the tool to keep, for the sitter only. Not twice for a double click.
giveTool() {
    string what = KEEP;
    if (what == "") what = TOOL;
    if (llGetInventoryType(what) != INVENTORY_OBJECT || gSitter == NULL_KEY || llGetTime() < gGiveAt) return;
    gGiveAt = llGetTime() + 5.0;
    llGiveInventory(gSitter, what);
}

// Act out one go. Another one that comes in meanwhile takes over.
act(string result, string part) {
    if (part == "wave") {
        hideFinds();         // the sea takes it back
        playSound(SND_ALONE, 0.5);
        return;
    }
    if (SND_ROPE != "" && (part == "out" || part == "rope")) {
        if (!gOut) {                     // over the side with it
            gResult = "";                // the last haul is over, seen or not
            hideFinds();
            gEmpty = FALSE;
            ripple();
            playSound(SND_ACT, 0.4);
            setTrap(TRUE);
        }
        else playSound(SND_ROPE, 0.35);
        return;
    }
    if (ANIM_SHIVER != "" && (part == "dip" || part == "tickle")) {
        anim(ANIM_SHIVER, FALSE);
        if (part == "dip") {
            hideFinds();
            ripple();
            playSound(SND_DIP, 0.45);
        }
        else {
            anim(ANIM_SHIVER, TRUE);
            playSound(SND_TICKLE, 0.45);
        }
        return;
    }
    if (gResult == "") {
        integer pick = ANIM_PICK != "" && result == "find";
        string go = ANIM_ACT;
        if (pick) go = ANIM_PICK;
        else if (part == "roll" && ANIM_ADD != "") go = ANIM_BAIT;
        else if ((part == "turn" || part == "brush") && ANIM_TURN != "") go = ANIM_TURN;
        else if ((part == "nettle" || part == "dud") && ANIM_HURT != "") go = ANIM_HURT;
        else if (ANIM_STING != "" && part == "sting") go = ANIM_STING;
        else if (ANIM_STING != "" && part != "puff") go = ANIM_BAIT;     // the wax, whatever was found with it
        else if ((part == "flour" || part == "water") && ANIM_ADD != "") go = ANIM_ADD;
        anim(ANIM_FIND, FALSE);
        anim(ANIM_BAIT, FALSE);
        anim(ANIM_PICK, FALSE);
        anim(ANIM_ADD, FALSE);
        anim(ANIM_SHIVER, FALSE);
        anim(ANIM_STING, FALSE);
        anim(ANIM_TURN, FALSE);
        anim(ANIM_HURT, FALSE);
        anim(ANIM_ACT, FALSE);
        anim(go, TRUE);
        if (part == "swap") playSound(SND_SWAP, 0.5);
        if (part == "sting") playSound(SND_STING, 0.55);
        gDigAt = llGetTime() + DIG_SEC;
        if (part == "dud") gDigAt += 0.65;     // it has to come down first
        if (pick || go == ANIM_BAIT || go == ANIM_STING) gDipAt = 0.0;
        else if (go == ANIM_ADD) gDipAt = llGetTime() + 1.2;     // shaken off over the dough
        else if (DIP_SEC > 0.0) gDipAt = llGetTime() + DIP_SEC;
        else playSound(SND_ACT, 0.6);
    }
    gResult = result;
    gPart = part;
    setTimer();
}

// The net goes in, or the hat is down.
dip() {
    gDipAt = 0.0;
    if (gPart == "water" && SND_WATER != "") {
        playSound(SND_WATER, 0.5);
        return;
    }
    if (ANIM_TURN != "" && (gPart == "turn" || gPart == "nettle" || gPart == "brush")) {
        if (gPart == "brush") puff();
        if (gPart == "nettle") playSound(SND_HURT, 0.55);
        else playSound(SND_TURN, 0.5);
        return;
    }
    if (gPart == "flour" && SND_FLOUR != "") playSound(SND_FLOUR, 0.5);
    else playSound(SND_ACT, 0.6);
    if (gPart == "snag" && SND_SNAG != "") playSound(SND_SNAG, 0.5);
    if (WATER) ripple();
    else if (ANIM_STING != "") {
        if (gHoldCh) llRegionSay(gHoldCh, "PUFF");   // the smoke comes from what they hold
    }
    else if (SND_MISS != "" && gPart != "green") berries();
    else puff();
}

// It is up: show what was in it.
turnUp() {
    string r = gResult;
    gResult = "";
    gEmpty = (r == "none" && SND_ROPE != "");     // only a trap comes up empty: a patch still has what it had
    setTrap(FALSE);
    if (DIP_SEC == 0.0) puff();
    else if (SND_MISS != "" && r != "none" && gHeld) llRegionSay(gHoldCh, "FULL");   // berries in their basket, once it is in the hand
    else if (WATER && gHoldCh) llRegionSay(gHoldCh, "DRIP");   // the net drips, if they hold one
    if (r == "bait") {
        if (PEEK) anim(ANIM_FIND, TRUE);
        if (gPart != "roll" && ANIM_STING == "") anim(ANIM_BAIT, TRUE);     // these have begun already
        playSound(SND_BAIT, 0.6);
    }
    else if (gPart == "miss") playSound(SND_MISS, 0.5);
    else if (gPart == "dud") playSound(SND_HURT, 0.5);
    else if (r == "find") {
        anim(ANIM_FIND, TRUE);
        if (ANIM_STING != "" || SND_MISS != "") playSound(SND_BAIT, 0.5);     // the wax came off, the berries are in, as well
        playSound(SND_FIND, 0.55);
        hideFinds();
        string name = "Find_" + llToUpper(llGetSubString(gPart, 0, 0)) + llGetSubString(gPart, 1, -1);
        if (gPart == "wax") name = "Find_Beeswax";
        if (gPart == "weed") name = "Find_Waterweed";
        if (linkNamed(name)) {
            gShown = name;
            gHideAt = llGetTime() + FIND_SEC;
            showPiece(name, TRUE);
            glint(linkNamed(name));
        }
    }
}

// Only while there's something here and nobody listens for it: the page sings then.
integer sings() { return SND_ALONE != "" && gReady && gSitter == NULL_KEY; }

setTimer() {
    float t = (float)(gCheckAt - llGetUnixTime());
    if (sings() && gSingAt - llGetTime() < t) t = gSingAt - llGetTime();
    if (NIGHT && t > 60.0) t = 60.0;     // has the sun gone down?
    if (gSitter != NULL_KEY || gShown != "") t = 1.0;
    if (gResult != "") t = gDigAt - llGetTime();
    if (gResult != "" && gDipAt > 0.0) t = gDipAt - llGetTime();
    if (t < 0.1) t = 0.1;
    llSetTimerEvent(t);
}

default {
    state_entry() {
        setKind();
        llSetStatus(STATUS_PHANTOM, TRUE);
        llSetClickAction(CLICK_ACTION_SIT);
        llSetSitText("Gather");
        llLinkParticleSystem(LINK_SET, []);
        hideFinds();
        showPiece("Tool", TRUE);
        lights();
        setTrap(FALSE);
        if (llAvatarOnSitTarget() == NULL_KEY) measure();
        gCheckAt = llGetUnixTime() + 20;   // the URL usually comes first and checks in
        setTimer();
        llRequestURL();
    }

    on_rez(integer p) { llResetScript(); }

    changed(integer change) {
        if (change & CHANGED_OWNER) llResetScript();
        if (change & CHANGED_INVENTORY) {
            string was = KIND;
            setKind();
            if (was != KIND) llResetScript();   // the animations arrived after us
        }
        if (change & (CHANGED_REGION | CHANGED_REGION_START | CHANGED_TELEPORT)) {
            gUrl = "";
            llRequestURL();
        }
        if (change & CHANGED_LINK) checkSeat();
        if ((change & CHANGED_SCALE) && gSitter == NULL_KEY) measure();
    }

    http_request(key id, string method, string body) {
        if (method == URL_REQUEST_GRANTED) {
            gUrl = body;
            checkIn();
            setTimer();
        }
        else if (method == URL_REQUEST_DENIED) {
            gUrl = "";   // no pushes here: the check-ins do it, just later
            checkIn();
            setTimer();
        }
        else {
            llHTTPResponse(id, 200, "OK");
            if (jget(body, "type") == "gather_refresh") { checkIn(); setTimer(); }
        }
    }

    http_response(key req, integer status, list meta, string body) {
        if (req != gReq) return;
        gReq = NULL_KEY;
        if (status == 200 && jget(body, "spot_id") != "") {
            integer first = (gSpotId == 0);
            gSpotId = (integer)jget(body, "spot_id");
            gReady = (jget(body, "state") == "ready");
            gCheckAt = llGetUnixTime() + (integer)jget(body, "next");
            showItem();
            lights();
            if (first && (integer)jget(body, "placed") == 0)
                llOwnerSay("All your gathering places are in use, so this one stays empty. Choose which ones work on the OSFishing website, under My spots.");
            if (first && gSitter != NULL_KEY) openPage();
        }
        else {
            string why = jget(body, "error");
            if (why == "") why = "The OSFishing server didn't answer. Trying again in a few minutes.";
            if (gSpotId == 0) { llOwnerSay(why); showItem(); }
        }
        setTimer();
    }

    run_time_permissions(integer perm) {
        if (!(perm & PERMISSION_TRIGGER_ANIMATION) || gSitter == NULL_KEY) return;
        if (llGetInventoryType(ANIM_IDLE) == INVENTORY_ANIMATION) {
            llStartAnimation(ANIM_IDLE);
            llStopAnimation("sit");
        }
        placeSitter();
        offerTool();
    }

    object_rez(key id) {
        // It may not listen yet: say who it's for a moment later too (timer)
        if (gHoldCh) llRegionSayTo(id, gHoldCh, "FOR|" + (string)gSitter);
    }

    touch_start(integer n) {
        if (llDetectedKey(0) == gSitter) openPage();   // they closed the page and want it back
    }

    listen(integer ch, string name, key id, string msg) {
        if (ch == gHoldCh) {
            if (msg == "WHO") llRegionSayTo(id, gHoldCh, "FOR|" + (string)gSitter);
            else if (msg == "ON" && llGetOwnerKey(id) == gSitter) {
                gHeld = TRUE;
                lights();
                showPiece("Tool", FALSE);
                if (gDark) llRegionSayTo(id, gHoldCh, "DARK");
                if (gToolFit != "") llRegionSayTo(id, gHoldCh, gToolFit);
            }
            else if (msg == "NO") {
                gNoTool = llList2List(gNoTool + [gSitter], -20, -1);
                takeTool();
            }
            return;
        }
        if (llGetOwnerKey(id) != gSitter) return;   // only the sitter's own HUD
        if (msg == "GATHER_ACK") {
            gAckBy = 0;
            placeSitter();   // again, in case the sit settled late
        }
        else if (llSubStringIndex(msg, "GATHER_ACT|") == 0) {
            list p = llParseStringKeepNulls(msg, ["|"], []);
            string what = llList2String(p, 1);
            if (what == "keep") giveTool();
            else if (what == "dark" || what == "light") cover(what == "dark");
            else act(llList2String(p, 1), llList2String(p, 2));
        }
        else if (llSubStringIndex(msg, "GATHER_FIT|") == 0) {
            list p = llParseStringKeepNulls(msg, ["|"], []);
            gFit = (vector)llList2String(p, 1);
            gToolFit = "FIT|" + llList2String(p, 2) + "|" + llList2String(p, 3);
            gFace = (vector)llList2String(p, 4);
            placeSitter();
            if (gHoldCh) llRegionSay(gHoldCh, gToolFit);
        }
    }

    timer() {
        if (gResult != "" && gDipAt > 0.0 && llGetTime() >= gDipAt - 0.05) dip();
        if (gResult != "" && llGetTime() >= gDigAt - 0.05) turnUp();
        if (gShown != "" && llGetTime() >= gHideAt) hideFinds();
        if (sings() && llGetTime() >= gSingAt - 0.05) {
            gSingAt = llGetTime() + 20.0 + llFrand(25.0);
            playSound(SND_ALONE, 0.3);
        }
        if (gAckBy && llGetUnixTime() > gAckBy) {
            gAckBy = 0;
            llLoadURL(gSitter, "To gather here, wear your OSFishing HUD (the newest one), then touch the spot. This link opens the OSFishing website.", SITE_URL);
        }
        if (llGetUnixTime() >= gCheckAt || (NIGHT && gNight != -1 && gReq == NULL_KEY && isNight() != gNight)) checkIn();
        setTimer();
    }
}
