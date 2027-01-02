"""python inworld_rezzer.py     fills the prim called "FishRezzer" (makes one if there is none): every fish_<id> in the inventory that it doesn't have
yet, and FishRezzer.lsl. Link that prim to the HUD. Needs Claude's viewer, logged in."""
import os, time
from inworld_prepare import f, need, item, HERE
from fish_ids import IDS

def rezzer():
    return [o for o in f.sc("radar_scan_objects", {"max_radius_m": 60, "limit": 200})["objects"] if o["name"] == "FishRezzer" and o["owner_id"] == f.ME]

def main():
    f.m.start(); f.here(); lease = f.acquire(300)
    try:
        if not rezzer():
            need(f.sc("prim_rez_new", {"name": "FishRezzer", "position": [729.3, 174.5, 501.5], "scale": [.2, .2, .2], "lease_id": lease}), "rez"); time.sleep(1.5)
        i = rezzer()[0]["local_id"]; have = {x.get("name") for x in f.sc("object_contents", {"object_local_id": i}).get("items", [])}; missing = []
        for n in sorted(IDS.values()):
            name = "fish_%d" % n
            if name in have: continue
            it = item(name, "object")
            if it: need(f.sc("task_item_add", {"object_local_id": i, "inventory_item_id": it, "lease_id": lease}), name); have.add(name)
            else: missing.append(name)
        need(f.sc("lsl_write_and_compile", {"object_local_id": i, "script_name": "FishRezzer", "source_code": open(os.path.join(HERE, "..", "..", "FishRezzer.lsl"), encoding="utf8").read(), "lease_id": lease}), "script")
        for a in ("select", "deselect"): f.sc("prim_select", {"action": a, "local_id": i, "lease_id": lease}); time.sleep(.3)
        print(i, "fish:", sum(x.startswith("fish_") for x in have), "missing:", missing)
    finally: f.release(lease)

if __name__ == "__main__": main()
