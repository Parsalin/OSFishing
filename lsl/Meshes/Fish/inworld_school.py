"""python inworld_school.py [seconds]     watches the koi in the tank: how many swim close to another going the same way, and any nose that
points against its climb. Changes nothing."""
import math, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "PulceGrid", "scripts"))
import foliage_lib as f
f.m.start(); dur = float(sys.argv[1]) if len(sys.argv) > 1 else 50; last = {}; t0 = time.time(); wrong = seen = 0; still = {}; near = 99
while time.time() - t0 < dur:
    all_ = f.sc("radar_scan_objects", {"max_radius_m": 60, "limit": 200})["objects"]; tank = [o for o in all_ if o["name"] == "Tank Glass."][0]; c = tank["position"]; R = tank["scale"][0] / 2
    fish = {}; t = time.time() - t0
    for o in all_:
        if o["name"] in ("koi", "golden_koi") and math.dist(o["position"][:2], c[:2]) < R + 2 and o["position"][2] > c[2] - R:
            x, y, z, w = o["rotation_quat"]; fish[o["local_id"]] = (o["position"], math.degrees(math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))), math.degrees(math.asin(max(-1, min(1, 2 * (x * z - w * y))))), t)
    for i, (p, yaw, nose, _) in fish.items():
        if i in last:
            q = last[i][0]; h = math.dist(p[:2], q[:2]); m = math.dist(p, q); still[i] = still.get(i, 0) + (m < .01)
            if m > .05: climb = math.degrees(math.atan2(p[2] - q[2], h)); seen += 1; wrong += abs(climb) > 6 and abs(nose) > 6 and climb * nose < 0
    pals = {i: sum(1 for j in fish if j != i and math.dist(fish[i][0], fish[j][0]) < 1.6 and abs((fish[i][1] - fish[j][1] + 180) % 360 - 180) < 45) for i in fish}
    gaps = [math.dist(fish[i][0], fish[j][0]) for i in fish for j in fish if i < j]; near = min([near] + gaps)
    print("%4.0f s  %d koi  together %2d  alone %2d  farthest from middle %.1f of %.1f" % (t, len(fish), sum(v > 0 for v in pals.values()), sum(v == 0 for v in pals.values()), max(math.dist(v[0][:2], c[:2]) for v in fish.values()), R))
    last = fish; time.sleep(1.6)
print("nose wrong way %d of %d; standing still (samples) %s; closest two %.2f m" % (wrong, seen, still, near))
