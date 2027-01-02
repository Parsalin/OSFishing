"""python inworld_prepare.py <fish>...|all [--leave]
Makes the finished fish: copies the plain one on the floor (or from the inventory), puts in its three animations and GameFish.lsl, and takes it into
the inventory as fish_<species id>, ready for the HUD's FishRezzer prim. --leave keeps it in-world instead, to look at. A fish that is in the
inventory already is skipped (take the old one away first to make it again). Needs Claude's viewer, logged in."""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "..", "PulceGrid", "scripts"))
import foliage_lib as f
from fish_ids import IDS

def need(r, what):
    if not isinstance(r, dict) or r.get("error") or r.get("ok") is False or r.get("isError"): raise SystemExit(what + ": " + json.dumps(r)[:900])
    return r

def item(name, kind):
    x = [x for x in f.sc("inventory_search", {"query": name, "limit": 60})["items"] if x["name"] == name and x["type"] == kind and "/Trash" not in x.get("parent_path", "")]
    return x[0]["item_id"] if x else None

def main():
    leave = "--leave" in sys.argv; want = [a for a in sys.argv[1:] if a != "--leave"]
    if want == ["all"]: want = sorted(IDS)
    if not want or [x for x in want if x not in IDS]: raise SystemExit(__doc__)
    f.m.start(); f.here(); src = open(os.path.join(HERE, "..", "..", "GameFish.lsl"), encoding="utf8").read()
    scan = [o for o in f.sc("radar_scan_objects", {"max_radius_m": 60, "limit": 200})["objects"] if o["owner_id"] == f.ME]
    for k, name in enumerate(want):
        done = "fish_%d" % IDS[name]
        if not leave and item(done, "object"): print(name, "is there already:", done); continue
        lease = f.acquire(300)
        try:
            at = [719.0 + 1.5 * (k % 6), 176.0, 501.5]
            model = [o for o in scan if o["name"] == name and not any(x.get("type") == "script" for x in f.sc("object_contents", {"object_local_id": o["local_id"]}).get("items", []))]     # a plain one
            if model: i = need(f.sc("prim_duplicate", {"local_id": model[0]["local_id"], "offset": [x - y for x, y in zip(at, model[0]["position"])], "lease_id": lease}), name + " copy")["created"][0]["local_id"]
            else:
                r = need(f.sc("inventory_rez_object", {"item_id": item(name, "object"), "position": at, "lease_id": lease}), name + " rez"); time.sleep(2)
                i = [o for o in f.sc("radar_scan_objects", {"max_radius_m": 60, "limit": 200, "name_filter": name})["objects"] if o["name"] == name][0]["local_id"]
            time.sleep(.5); have = {x.get("name") for x in f.sc("object_contents", {"object_local_id": i}).get("items", [])}
            for e in ("_swim", "_flop", "_held"):
                if name + e not in have: need(f.sc("task_item_add", {"object_local_id": i, "inventory_item_id": item(name + e, "animation"), "lease_id": lease}), name + e)
            need(f.sc("lsl_write_and_compile", {"object_local_id": i, "script_name": "GameFish", "source_code": src, "lease_id": lease}), name + " script")
            for a in ("select", "deselect"): f.sc("prim_select", {"action": a, "local_id": i, "lease_id": lease}); time.sleep(.3)     # or the grid never saves it
            if leave: print(name, i, "left in-world", flush=True); continue
            r = need(f.sc("object_take_or_derez", {"action": "take", "local_id": i, "lease_id": lease}), name + " take")
            new = r.get("item_id") or r.get("new_item_id") or (r.get("item") or {}).get("item_id")
            if not new: raise SystemExit(name + " taken, but which item? " + json.dumps(r)[:600])
            need(f.sc("inventory_rename", {"id": new, "name": done, "lease_id": lease}), name + " rename"); print(name, "->", done, flush=True)
        finally: f.release(lease)

if __name__ == "__main__": main()
