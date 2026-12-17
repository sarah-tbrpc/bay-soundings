"""Measure the blank margins around each story image (logos and graphics saved with white space).

Writes image_margins.json: {full image URL: [top, right, bottom, left]} as fractions of the height (top,
bottom) and width (right, left). The build trims those margins from story heroes.
Run again after fetch_content.py; images already measured are skipped.
Same pace as fetch_content.py: 5 s between requests, backs off on 429.
"""
import io
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

from fetch_content import UA

HERE = Path(__file__).parent
OUT = HERE / "image_margins.json"


def blank_edges(im):
    """Fractions of the image that are blank (near-white or transparent) at the top, right, bottom and left."""
    im = im.convert("RGBA")
    w, h = im.size
    px = im.load()

    def empty(x, y):
        return px[x, y][3] < 16 or min(px[x, y][:3]) > 245

    def row(y):
        return all(empty(x, y) for x in range(0, w, max(1, w // 200)))

    def col(x):
        return all(empty(x, y) for y in range(0, h, max(1, h // 200)))

    top = next((y for y in range(h) if not row(y)), h)
    bottom = next((y for y in range(h) if not row(h - 1 - y)), h)
    left = next((x for x in range(w) if not col(x)), w)
    right = next((x for x in range(w) if not col(w - 1 - x)), w)
    return [round(top / h, 4), round(right / w, 4), round(bottom / h, 4), round(left / w, 4)]


def fetch(url):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(int(e.headers.get("Retry-After") or 0) or 60 * (attempt + 1))
    raise RuntimeError(f"rate limited: {url}")


def main():
    done = json.loads(OUT.read_text()) if OUT.exists() else {}
    for post in json.loads((HERE / "posts.json").read_text()):
        im = post.get("image")
        if not im or len(done.get(im["full"], ())) == 4:  # older entries held only top and bottom
            continue
        try:
            done[im["full"]] = blank_edges(Image.open(io.BytesIO(fetch(im.get("medium") or im["full"]))))
        except Exception as e:  # one bad image must not lose the rest
            print("skip", im["full"], e)
        OUT.write_text(json.dumps(done, indent=1))
        time.sleep(5)
    print(f"{len(done)} images measured")


assert blank_edges(Image.new("RGB", (10, 10), "white")) == [1.0, 1.0, 1.0, 1.0]
_t = Image.new("RGB", (10, 10), "white"); _t.paste((0, 0, 0), (1, 2, 6, 7))
assert blank_edges(_t) == [0.2, 0.4, 0.3, 0.1], blank_edges(_t)

if __name__ == "__main__":
    main()
