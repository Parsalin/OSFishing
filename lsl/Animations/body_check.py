"""Where the palms end up on a real avatar, next to the skeleton the animations are made for.

    python body_check.py <body.json> dough_idle dough_fold ...

body.json: {bone: {position_offset, scale}}, from the viewer's poser_inspect while that avatar is logged in.
Prints, for every keyframe, both palms as (left, up from the ground, forward) in inches: here | there.
Heights are from each body's own knees; in-world a mesh body also kneels 2-3 in lower, so look at it there too.
"""
import sys, json
import make_animations as m

UPPER = {"Collar": "mCollar", "Shldr": "mShoulder", "ForeArm": "mElbow", "Hand": "mWrist"}


def body(path):
    j = json.load(open(path))
    def off(bone, parent):
        s = j[parent]["scale"] if parent else (1, 1, 1)
        x, y, z = (a * b / .0254 for a, b in zip(j[bone]["position_offset"], s))
        return (y, z, x)
    o = {"abdomen": off("mTorso", "mPelvis"), "chest": off("mChest", "mTorso")}
    for s, side in (("l", "Left"), ("r", "Right")):
        up = "mChest"
        for n, b in UPPER.items():
            o[s + n] = off(b + side, up)
            up = b + side
        o[s + "Thigh"], o[s + "Shin"], o[s + "Foot"] = off("mHip" + side, "mPelvis"), off("mKnee" + side, "mHip" + side), off("mAnkle" + side, "mKnee" + side)
    return o


def place(q, own):
    pos, rot = {}, {}
    for n, par, o, _ in m.SKEL:
        o = own.get(n, o)
        if par is None:
            pos[n], rot[n] = (0.0, 0.0, 0.0), q[n]
        else:
            pos[n], rot[n] = tuple(a + b for a, b in zip(pos[par], m.qrot(rot[par], o))), m.qmul(rot[par], q[n])
    floor = min(pos[s + "Shin"][1] for s in "lr") - 2.4
    out = []
    for s, d in (("l", 2.5), ("r", -2.5)):
        v = tuple(a + b for a, b in zip(pos[s + "Hand"], m.qrot(rot[s + "Hand"], (d, 0, 0))))
        out.append((round(v[0], 1), round(v[1] - floor, 1), round(v[2], 1)))
    return out


if __name__ == "__main__":
    own = body(sys.argv[1])
    for name in sys.argv[2:]:
        for t, p in m.ANIMS[name][0]():
            q = m.pose_quats(p)
            print(f"{name:11} {t:5.2f}  {place(q, {})}  |  {place(q, own)}")
