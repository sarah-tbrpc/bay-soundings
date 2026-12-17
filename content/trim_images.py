"""Measure blank bands above and below each story image (logos and graphics saved with white margins).

Writes image_margins.json: {full image URL: [top, bottom]} as fractions of the height. The build trims
those bands from story heroes. Run again after fetch_content.py; images already measured are skipped.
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


def blank_rows(im):
    """Fractions of the height that are blank (near-white or transparent) at the top and bottom."""
    im = im.convert("RGBA")
    w, h = im.size
    px = im.load()

    def blank(y):
        return all(px[x, y][3] < 16 or min(px[x, y][:3]) > 245 for x in range(0, w, max(1, w // 200)))

    top = next((y for y in range(h) if not blank(y)), h)
    bottom = next((y for y in range(h) if not blank(h - 1 - y)), h)
    return round(top / h, 4), round(bottom / h, 4)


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
        if not im or im["full"] in done:
            continue
        try:
            done[im["full"]] = blank_rows(Image.open(io.BytesIO(fetch(im.get("medium") or im["full"]))))
        except Exception as e:  # one bad image must not lose the rest
            print("skip", im["full"], e)
        OUT.write_text(json.dumps(done, indent=1))
        time.sleep(5)
    print(f"{len(done)} images measured")


assert blank_rows(Image.new("RGB", (10, 10), "white")) == (1.0, 1.0)
_t = Image.new("RGB", (10, 10), "white"); _t.paste((0, 0, 0), (0, 2, 10, 7))
assert blank_rows(_t) == (0.2, 0.3), blank_rows(_t)

if __name__ == "__main__":
    main()
