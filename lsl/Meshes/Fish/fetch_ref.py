"""Downloads the two public domain pictures the bass and the eel get their skin from (US Fish & Wildlife Service)."""
import os, time, urllib.parse, urllib.request
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_ref"); os.makedirs(D, exist_ok=True)
for n, t, q in (("bass", "Largemouth bass - DPLA - (white background).jpg", ""), ("eel", "American Eel (Anguilla rostrata) - white background.jpg", "?width=3840")):
    p = os.path.join(D, n + ".jpg")
    if os.path.exists(p): print(n, "already here"); continue
    r = urllib.request.Request("https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(t) + q, headers={"User-Agent": "mesh-ref-fetch/1.0"})
    b = urllib.request.urlopen(r, timeout=60).read(); open(p, "wb").write(b); print(n, len(b) // 1024, "KB"); time.sleep(3)
