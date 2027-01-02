"""python inworld_script.py <object name> <file.lsl>     puts a script (again) into one object of yours through Claude's viewer, and starts it"""
import json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "PulceGrid", "scripts"))
import foliage_lib as f

if len(sys.argv) != 3: raise SystemExit(__doc__)
name, path = sys.argv[1:]; src = open(path, encoding="utf8").read(); f.m.start(); f.here()
print("check:", json.dumps(f.sc("lsl_syntax_check", {"source_code": src}))[:900])
o = [x for x in f.sc("radar_scan_objects", {"max_radius_m": 60, "limit": 200, "name_filter": name})["objects"] if x["name"] == name and x["owner_id"] == f.ME]
if len(o) != 1: raise SystemExit("%d objects of yours called %s" % (len(o), name))
i = o[0]["local_id"]; lease = f.acquire(300)
try:
    print("compile:", json.dumps(f.sc("lsl_write_and_compile", {"object_local_id": i, "script_name": os.path.splitext(os.path.basename(path))[0], "source_code": src, "lease_id": lease}))[:900])
    for a in ("select", "deselect"): f.sc("prim_select", {"action": a, "local_id": i, "lease_id": lease}); time.sleep(1)      # or the grid never saves it
finally: f.release(lease)
print("contents:", [(x.get("name"), x.get("running")) for x in f.sc("object_contents", {"object_local_id": i}).get("items", [])])
