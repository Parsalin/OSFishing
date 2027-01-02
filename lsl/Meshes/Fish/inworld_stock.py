"""python inworld_stock.py <fish>[=how many]...|all     puts one of each fish (or that many) in the tank: copies the one on the floor, adds its animations and FishSwimInTank.
A fish that is already in the tank only gets the script again. Needs Claude's viewer, logged in."""
import json, math, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "..", "PulceGrid", "scripts"))
import foliage_lib as f
TANK = "Tank Glass."

def need(r, what):
    if r.get("error") or r.get("ok") is False or r.get("isError"): raise SystemExit(what + ": " + json.dumps(r)[:700])
    return r

def main():
    every = sorted(d for d in os.listdir(HERE) if os.path.isfile(os.path.join(HERE, d, d + ".dae")))
    count = {a.split("=")[0]: int(a.split("=")[1]) for a in sys.argv[1:] if "=" in a}; sys.argv[1:] = [a.split("=")[0] for a in sys.argv[1:]]
    fish = every if sys.argv[1:] == ["all"] else sys.argv[1:]
    if not fish or [x for x in fish if x not in every]: raise SystemExit(__doc__)
    f.m.start(); f.here(); src = open(os.path.join(HERE, "FishSwimInTank.lsl"), encoding="utf8").read()
    scan = [o for o in f.sc("radar_scan_objects", {"max_radius_m": 60, "limit": 200})["objects"] if o["owner_id"] == f.ME]
    tank = [o for o in scan if o["name"] == TANK]
    if len(tank) != 1: raise SystemExit("%d tanks" % len(tank))
    c, r = tank[0]["position"], tank[0]["scale"][0] / 2
    inside = lambda o: math.dist(o["position"][:2], c[:2]) < r and abs(o["position"][2] - c[2]) < tank[0]["scale"][2] / 2
    for name in fish:
      mine = [o for o in scan if o["name"] == name]; swimming = [o for o in mine if inside(o)]; model = ([o for o in mine if not inside(o)] or mine)[:1]
      for n in range(max(len(swimming), count.get(name, 1))):
        old = n < len(swimming); lease = f.acquire(300)
        try:
            if old: i = swimming[n]["local_id"]
            else:
                if not model: print(name, "NOT FOUND"); continue
                k = every.index(name) + 11 * n; a = k * 2.4; at = (c[0] + 2.6 * math.cos(a), c[1] + 2.6 * math.sin(a), c[2] - 3 + 6 * (k * 7 % 35) / 35)
                now = [o for o in f.sc("radar_scan_objects", {"max_radius_m": 60, "limit": 200})["objects"] if o["local_id"] == model[0]["local_id"]]
                model = now or model      # one that swims has moved since
                res = need(f.sc("prim_duplicate", {"local_id": model[0]["local_id"], "offset": [x - y for x, y in zip(at, model[0]["position"])], "lease_id": lease}), name + " copy")
                new = [x["local_id"] for x in res.get("created", [])]
                if len(new) != 1: raise SystemExit(name + " copy: " + json.dumps(res)[:900])
                i = new[0]; time.sleep(.5)
            have = {x.get("name") for x in f.sc("object_contents", {"object_local_id": i}).get("items", [])}
            for e in ("_swim", "_flop", "_held"):
                if name + e in have: continue
                item = [x for x in f.sc("inventory_search", {"query": name + e, "limit": 20})["items"] if x["name"] == name + e and x["type"] == "animation"]
                if not item: raise SystemExit("not in inventory: " + name + e)
                need(f.sc("task_item_add", {"object_local_id": i, "inventory_item_id": item[0]["item_id"], "lease_id": lease}), name + e)
            need(f.sc("lsl_write_and_compile", {"object_local_id": i, "script_name": "FishSwimInTank", "source_code": src, "lease_id": lease}), name + " script")
            for a in ("select", "deselect"): f.sc("prim_select", {"action": a, "local_id": i, "lease_id": lease}); time.sleep(.3)     # or the grid never saves it
            print(name, i, "script again" if old else "in", flush=True)
        finally: f.release(lease)

if __name__ == "__main__": main()
