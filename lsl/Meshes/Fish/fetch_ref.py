"""Downloads the pictures the skins come from into _ref: all public domain, painted for the US Fish & Wildlife
Service (Duane Raver, Timothy Knepp) or photographed by it, from Wikimedia Commons. Slow on purpose: asked any
faster, Commons shuts the door for ten minutes."""
import os, time, urllib.parse, urllib.request
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_ref"); os.makedirs(D, exist_ok=True)
PICS = [("bass", "Largemouth bass - DPLA - (white background).jpg", 3840), ("eel", "American Eel (Anguilla rostrata) - white background.jpg", 3840),
        ("sunfish", "Lepomis gibbosus2 (white background).jpg", 1920),
        ("bluegill", "Redearsunfishnctc (white background).jpg", 1920),
        ("bullhead", "Brown bullhead fish ameiurus nebulosus (white background).jpg", 1920),
        ("carp", "Common carp (white background).jpg", 1920),
        ("chub", "Creekchub fish illustration.jpg", 1920),
        ("smallmouth", "Micropterus dolomieu smallmouth bass fish.jpg", 1920),
        ("walleye", "Walleye fish stizostedion canadense.jpg", 1920),
        ("salmon", "Salmo salar (crop).jpg", 1920),
        ("sturgeon", "Acipenser oxyrhynchus (recropped).png", 1920),
        ("perch", "Yellow perch fish perca flavescens.jpg", 1920),
        ("crappie", "White crappie pomoxis annularis (white background).jpg", 1920),
        ("channelcat", "Ictalurus punctatus (white background).png", 1920),
        ("pike", "Esox lucius1.jpg", 1920),
        ("muskie", "Muskellunge USFWS.jpg", 1920),
        ("seabass", "Black sea bass (Duane Raver).png", 1920),
        ("barracuda", "Great barracuda (Duane Raver).png", 1920),
        ("swordfish", "Swordfish (Duane Raver).png", 1920),
        ("tuna", "Yellowfin-transp.png", 1920),
]
for n, t, w in PICS:
    p = os.path.join(D, n + os.path.splitext(t)[1].lower())
    if os.path.exists(p): continue
    for _ in range(3):
        try: b = urllib.request.urlopen(urllib.request.Request("https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(t) + f"?width={w}", headers={"User-Agent": "mesh-ref-fetch/1.0"}), timeout=60).read(); open(p, "wb").write(b); print(n, len(b) // 1024, "KB", flush=True); break
        except Exception as e: w8 = int((getattr(e, "headers", None) or {}).get("Retry-After") or 30); print(n, e, "waiting", w8, flush=True); time.sleep(max(20, w8))
    time.sleep(12)
