"""python inworld_load.py mesh|anim <fish>...|all     fills the import list of Claude's viewer; uploads nothing
mesh = <fish>.dae with its levels of detail, textures, skin weights and joint positions on. anim = its _swim, _flop, _held.
The viewer (PulceGrid/scripts/run-claude-viewer.ps1) must be running and logged in, and its import list empty."""
import json, os, shutil, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "..", "PulceGrid", "scripts"))
import claude_viewer_mcp as v
DROP = os.path.join(os.environ["LOCALAPPDATA"], "PulceGrid", "ClaudeViewer", "files", "fish")   # the viewer reads files only from here

def call(name, args=None):
    r = v.call(name, args); x = r.get("result", {})
    if "error" in r or x.get("isError"): raise SystemExit(name + ": " + json.dumps(r)[:900])
    return x["structuredContent"]

def main():
    kinds = {"mesh": ["", "_LOD0", "_LOD1", "_LOD2"], "anim": ["_swim", "_flop", "_held"]}
    if len(sys.argv) < 3 or sys.argv[1] not in kinds: raise SystemExit(__doc__)
    kind = sys.argv[1]; every = sorted(f for f in os.listdir(HERE) if os.path.isfile(os.path.join(HERE, f, f + ".dae")))
    fish = every if sys.argv[2:] == ["all"] else sys.argv[2:]
    wrong = [f for f in fish if f not in every]
    if wrong: raise SystemExit("no such fish: " + ", ".join(wrong))
    v.start(); st = call("mesh_upload_status")
    if st["entries"] or st["busy"]: raise SystemExit("the import list is not empty")
    load = []
    for f in fish:
        os.makedirs(os.path.join(DROP, f), exist_ok=True)
        for n in [f + e + (".dae" if kind == "mesh" else ".anim") for e in kinds[kind]] + ([f + "_skin.png"] if kind == "mesh" else []):
            shutil.copy2(os.path.join(HERE, f, n), os.path.join(DROP, f, n))
            if kind == "anim" or n == f + ".dae": load.append(os.path.join(DROP, f, n))
    lease = call("control_acquire", {"owner": "Claude fish import", "purpose": "fill the import list", "seconds": 600})["lease"]["lease_id"]
    try:
        step = 6 if kind == "mesh" else 35
        for i in range(0, len(load), step):
            part = load[i:i + step]; call("asset_upload", {"action": "stage", "choice": "mesh" if kind == "mesh" else "animation", "paths": part, "lease_id": lease}); t = time.time()
            while time.time() - t < 60:
                time.sleep(.7); st = call("mesh_upload_status")
                if not st["pending_files"] and st["entries_count"] >= i + len(part): break
            else: raise SystemExit("stuck at %d of %d" % (st["entries_count"], len(load)))
        if kind == "mesh":
            call("viewer_call", {"api": "Aurora.Imports", "operation": "set_mesh_options", "lease_id": lease, "arguments": {"entry_ids": [e["id"] for e in st["entries"]],
                 "include_textures": True, "include_skin_weights": True, "include_joint_positions": True}}); time.sleep(1); st = call("mesh_upload_status")
    finally: call("control_release", {"lease_id": lease})
    want = sorted(os.path.splitext(os.path.basename(p))[0] for p in load)
    bad = [(e["name"], e["status"]) for e in st["entries"] if not e["status"].startswith("Ready") or (kind == "mesh" and not (e["include_textures"] and e["include_joint_positions"]))]
    print(len(st["entries"]), "loaded; names right:", sorted(e["name"] for e in st["entries"]) == want, "; problems:", bad)

if __name__ == "__main__": main()
