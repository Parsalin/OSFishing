// Moves an animesh fish with the animations inside it (names ending _swim, _flop, _held).
// Worn: held. Standing in the world: swims; touch (owner) to switch between swim, flop and still.
// The object must have "Animated Mesh" ticked (Edit > Features).

string gPlaying = "";

play(string ending)
{
    if (gPlaying != "") llStopObjectAnimation(gPlaying);
    gPlaying = "";
    integer i = llGetInventoryNumber(INVENTORY_ANIMATION);
    while (i-- > 0)
    {
        string name = llGetInventoryName(INVENTORY_ANIMATION, i);
        if (ending != "" && llSubStringIndex(name, ending) != -1)
        {
            gPlaying = name;
            llStartObjectAnimation(name);
            return;
        }
    }
}

start()
{
    if (llGetAttached()) play("_held");
    else play("_swim");
}

default
{
    state_entry() { start(); }
    on_rez(integer p) { start(); }
    attach(key id) { if (id != NULL_KEY) start(); }
    changed(integer c) { if (c & (CHANGED_INVENTORY | CHANGED_REGION_START)) start(); }

    touch_end(integer n)
    {
        if (llDetectedKey(0) != llGetOwner() || llGetAttached()) return;
        if (llSubStringIndex(gPlaying, "_swim") != -1) play("_flop");
        else if (gPlaying != "") play("");
        else play("_swim");
    }
}
