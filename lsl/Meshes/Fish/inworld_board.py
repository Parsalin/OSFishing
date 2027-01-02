"""python inworld_board.py     builds the trophy board (or finds the one called "OsFishing - Trophy Board"): a wooden plank and the words under the fish,
its scripts, and every fish_<id> in the inventory that it doesn't have yet. Needs Claude's viewer, logged in."""
import os, time
from inworld_prepare import f, need, item, HERE
from fish_ids import IDS
NAME, AT = "OsFishing - Trophy Board", [732.0, 176.0, 502.0]

def find(name):
    return [o for o in f.sc("radar_scan_objects", {"max_radius_m": 60, "limit": 200})["objects"] if o["name"] == name and o["owner_id"] == f.ME]

def script(i, name, lease):
    need(f.sc("lsl_write_and_compile", {"object_local_id": i, "script_name": name, "source_code": open(os.path.join(HERE, "..", "..", name + ".lsl"), encoding="utf8").read(), "lease_id": lease}), name)

def main():
    f.m.start(); f.here(); lease = f.acquire(300)
    try:
        if not find(NAME):
            a = need(f.sc("prim_rez_new", {"name": NAME, "position": AT, "scale": [.06, 1.5, 1.0], "lease_id": lease}), "board")["local_id"]
            b = need(f.sc("prim_rez_new", {"name": "Trophy_Text", "position": AT, "scale": [.02, .8, .4], "lease_id": lease}), "words")["local_id"]; time.sleep(1.5); find(NAME)
            f.sc("prim_transform", {"local_id": a, "position": AT, "lease_id": lease}); f.sc("prim_transform", {"local_id": b, "position": [AT[0] - .035, AT[1], AT[2] - .26], "lease_id": lease})
            need(f.sc("prim_set_material", {"local_id": a, "face": -1, "color": [.36, .23, .14, 1], "lease_id": lease}), "colour"); time.sleep(.5)
            script(b, "TrophyText", lease)
            need(f.sc("prim_link", {"local_ids": [a, b], "lease_id": lease}), "link"); time.sleep(1.5)
        i = find(NAME)[0]["local_id"]; have = {x.get("name") for x in f.sc("object_contents", {"object_local_id": i}).get("items", [])}
        for n in sorted(IDS.values()):
            name = "fish_%d" % n; it = None if name in have else item(name, "object")
            if it: need(f.sc("task_item_add", {"object_local_id": i, "inventory_item_id": it, "lease_id": lease}), name); have.add(name)
        script(i, "TrophyPlaque", lease)
        for a in ("select", "deselect"): f.sc("prim_select", {"action": a, "local_id": i, "lease_id": lease}); time.sleep(.3)
        print(i, "fish:", sum(x.startswith("fish_") for x in have))
    finally: f.release(lease)

if __name__ == "__main__": main()
