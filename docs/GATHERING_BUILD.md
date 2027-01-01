# Building the next gathering spot, step by step

How the Worm Patch was made (2026-12-31 to 2027-01-01), put in the order it
should have gone. What a spot *is* and its numbers: `GATHERING.md`. Each kind
gets **its own small mini game**; everything else is shared.

## Already there, don't build it again

- Seats, sitting, energy, shares, builder levels, places, the fridge, notes.
- Adjust (seat and tool, per avatar), tool in the hand, popup, page fit, the
  HUD asleep when not worn. A new kind normally needs **no HUD change**.
- `GatherSpot.lsl` and `GatherTool.lsl`: one script for all. Per kind only the
  settings at the top change. First job for kind two: move the animation,
  sound and tool names and the grip up there as settings, and decide how an
  action other than a dig is acted out.

## Every game keeps to this

- About 15 seconds, no clock, calm. Noticing, not speed. Again with one tap.
- Hints lean, never promise. Aiming for the part or the bait is a choice.
- Most 5 bait a round, usually 1 or 2; the part now and then.
- Playable blind, better when you look. It must be clear at first glance what
  to press (the tiles needed a visible grid).
- The server decides everything and never sends what is hidden while a round
  is open.

## The order

**1. Talk.** Agree the game, the tool, the pose and the three animations and
sounds with Matthew. No building, no mock-up.

**2. Scene.** In `scenes.py`:
- The tool is its own piece, `Tool`, never part of `Base` or `Plants`. Build
  the tool alone as a second model to hold.
- No water, no insects.
- `python check.py` must say 0 problems.

- **Tools are one-handed.** A tool attaches to one hand only, and the other can
  only pretend, so a two-handed pole never looks right.

**3. Game.** Server rules, then a test that plays thousands of rounds, blind
and with the hints, and checks nothing hidden leaks. Then page pictures
(`page_art.py`: lit materials, one light, so pieces join up).

**4. Page.** Look at it at 700x592 (popup), 640x724 (panel), 1024x1024 (a
viewer that draws it square) and on a desktop. Check the longest closing line.

**5. Animations and sounds.** Three each: a looping idle, the action, the rare
find. Names unique across everything in the object (an animation and a sound
can't share one). Run the rule check and `check_twist.py`. Hands a fist if a
tool is held. Note the second at which the action "lands" (`DIG_SEC`).

**6. Commit, then ask to deploy.** The in-world test needs the live server.
Only admins see it while `Gathering::LIVE` is false.

**7. One upload list** for Matthew: both models with textures, animations (say
which one loops), sounds, and any new HUD frame.

**8. In-world, in this order:**
1. Scan, then identify the pieces **by size**, never by order.
2. Name all links. If `Base` isn't the root, relink with it first.
3. Alpha: plants mask 100; the soft-edged ground face blend; the rest none.
   If the edge of the ground is jagged, it's the other face. Nets and wire
   need a look of their own.
4. Children to no physics shape.
5. Animations and sounds in. Script into the tool, name it, take a copy, put
   that in the spot. `GatherSpot` **last**.
6. Select and deselect, or the grid doesn't save.
7. Check the server has the spot, then look at the script errors in chat.

**9. Fit.** Sit, daylight (local to the viewer), close-ups. Handle across the
palm, blade or net ahead of the thumb. Turn it around the palm, not around its
middle. **Close is enough**: people do the rest with Adjust. Matthew's own
Adjust numbers are a good hint for the default height.

**10. Matthew plays.** He checks: the action, the find, sounds, particles, the
count on the HUD, standing up puts the tool away.

**11. Write down** what was new here, and commit.

## Traps we fell into

| What happened | What to do |
|---|---|
| The clay became the root | The exporter now lists `Base` first; still check |
| Claude can't click the page on a HUD | Matthew plays; Claude watches and reads the server |
| Claude's viewer can't read a worn HUD's contents | Take it off, rez it, update, rename, take, wear |
| "Take" reports a timeout but worked | Look in the inventory before trying again |
| A self-deleting script reports a timeout | Read its answer in chat |
| A stopped script keeps control of the viewer for 3 minutes | Always release; wait, don't force |
| Digs weren't acted out | The server had the HUD's old address; the HUD now retries |
| Updating `GatherSpot` while someone sits loses them | Stand up first |
| The tool was only placed once | `GatherTool` keeps checking its grip |

## Checklist to copy

- [ ] Game agreed
- [ ] `Tool` piece and hand model, `check.py` 0
- [ ] Rules and simulation
- [ ] Page art, four sizes looked at
- [ ] 3 animations, 3 sounds, checks pass
- [ ] Docs, changelog, commit, deploy
- [ ] Uploads
- [ ] Links, alpha, contents, scripts
- [ ] Fit, Matthew plays a round and a find
- [ ] Notes

## Next: Minnows, "the slow sweep" (agreed 2027-01-01)

Made: scene `minnow_shallows` (`Base`, `Plants`, `Item`, `Tool`, `Find_Glass`), `hand_net`,
`net_idle` / `net_sweep` / `net_find`, `water_dip` / `water_fish` / `water_glass`. To do: the game
itself, settings per kind in `GatherSpot.lsl`, the grip for the net.

- Fish shadows drift in a stream seen from above, drawn freely: nothing in
  rows or tiles. Press, draw the net through them, let go. Three sweeps.
- Each shadow passed is one chance, mostly luck. Too fast scatters them, too
  slow and they drift aside. The fish show it, never a meter. The right pace
  differs a little each round.
- Bonus: River Glass, a glint on the bottom (`Find_Glass` instead of the clay).
- Standing, a **short one-handed net**, the free hand on the knee.
- The page sends the path with its times; the server works out the fish, the
  pace and the catch. Most 5 a round, usually 1 or 2.
- First: `web/public/hud/sweep-test.html` tests dragging on a HUD (link on the
  gathering page, admins only). Remove both when the game is in.
