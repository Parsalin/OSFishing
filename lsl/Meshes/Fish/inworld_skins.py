"""python inworld_skins.py stage            puts the koi skins in golden_koi/morphs in the viewer's import list (Matthew presses Upload)
python inworld_skins.py paint            once uploaded: gives the koi in the tank their skins"""
import json, math, os, shutil, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "..", "PulceGrid", "scripts"))
import foliage_lib as f
KINDS = ["kohaku", "showa", "asagi", "tancho", "utsuri"]; FILE = "golden_koi_%s_skin"
WEAR = dict(golden_koi=[None, None, "asagi", "utsuri", "tancho"], koi=[None, "kohaku", "kohaku", "showa", "utsuri"])      # None keeps its own skin
if len(sys.argv) != 2 or sys.argv[1] not in ("stage", "paint"): raise SystemExit(__doc__)
f.m.start(); f.here()
if sys.argv[1] == "stage":
    drop = os.path.join(os.environ["LOCALAPPDATA"], "PulceGrid", "ClaudeViewer", "files", "fish", "koi_skins"); os.makedirs(drop, exist_ok=True); st = f.sc("mesh_upload_status")
    if st["entries"] or st["busy"]: raise SystemExit("the import list is not empty")
    paths = [shutil.copy2(os.path.join(HERE, "golden_koi", "morphs", FILE % k + ".png"), drop) for k in KINDS]; lease = f.acquire(120)
    try: print(json.dumps(f.sc("asset_upload", {"action": "stage", "choice": "texture", "paths": paths, "lease_id": lease}))[:500]); time.sleep(4); print(json.dumps(f.sc("asset_upload", {"action": "quote", "lease_id": lease}))[:1500]); time.sleep(3)
    finally: f.release(lease)
    print([(e["name"], e["status"], e.get("fee")) for e in f.sc("mesh_upload_status")["entries"]])
else:
    tex = {}
    for k in KINDS:
        hit = [x for x in f.sc("inventory_search", {"query": FILE % k, "limit": 20})["items"] if x["type"] == "texture"]
        if not hit: raise SystemExit("not uploaded yet: " + k)
        tex[k] = hit[0]["asset_id"]
    scan = f.sc("radar_scan_objects", {"max_radius_m": 60, "limit": 200})["objects"]; tank = [o for o in scan if o["name"] == "Tank Glass."][0]; lease = f.acquire(300)
    try:
        for name, kinds in WEAR.items():
            fish = sorted(o["local_id"] for o in scan if o["name"] == name and math.dist(o["position"], tank["position"]) < tank["scale"][0] * .75)
            for i, k in zip(fish, kinds):
                if k: f.sc("prim_set_material", {"local_id": i, "texture_id": tex[k], "lease_id": lease}); time.sleep(.5); [f.sc("prim_select", {"action": a, "local_id": i, "lease_id": lease}) for a in ("select", "deselect")]
                t = {x["texture_id"] for x in f.sc("object_inspect", {"local_id": i})["faces"]}; print(name, i, k or "own skin", "ok" if not k or t == {tex[k]} else t)
    finally: f.release(lease)
