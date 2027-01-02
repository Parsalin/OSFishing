"""python inworld_track.py <fish object name> [seconds]     follows a fish in-world through Claude's viewer: place, speed, heading. Changes nothing."""
import json, math, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "PulceGrid", "scripts"))
import claude_viewer_mcp as v

def call(name, args=None): return v.call(name, args)["result"]["structuredContent"]

if len(sys.argv) < 2: raise SystemExit(__doc__)
name = sys.argv[1]; dur = float(sys.argv[2]) if len(sys.argv) > 2 else 40; v.start(); last = None; t0 = time.time()
while time.time() - t0 < dur:
    o = [x for x in call("radar_scan_objects", {"max_radius_m": 60, "limit": 50, "name_filter": name})["objects"] if x["name"] == name]
    if not o: raise SystemExit("not found within 60 m: " + name)
    s = time.time() - t0; p = o[0]["position"]; x, y, z, w = o[0]["rotation_quat"]
    print("%5.1f s  %s  %.2f m/s  facing %4.0f" % (s, " ".join("%.2f" % a for a in p), math.dist(p, last[1]) / (s - last[0]) if last else 0, math.degrees(math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)))))
    last = (s, p); time.sleep(.9)
