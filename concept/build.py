"""Build the Bay Soundings redesign concept (static HTML) from content/*.json.

    python3 concept/build.py

Writes the pages next to this script. Story photos load from baysoundings.com.
"""
import html
import json
import math
import random
import re
import calendar
import subprocess
import urllib.parse
from datetime import date, datetime, timezone
from pathlib import Path

HERE = Path(__file__).parent
CONTENT = HERE.parent / "content"
LIVE = "https://baysoundings.com"
esc = html.escape

POSTS = json.loads((CONTENT / "posts.json").read_text())
EVENTS = json.loads((CONTENT / "events.json").read_text())
# calendar files are stamped with when the event data last changed, so rebuilding alone leaves them untouched
_t = subprocess.run(["git", "log", "-1", "--format=%ct", "--", "events.json"], cwd=CONTENT, capture_output=True, text=True).stdout.strip()
EVENTS_STAMP = f"{datetime.fromtimestamp(int(_t) if _t else datetime.now().timestamp(), timezone.utc):%Y%m%dT%H%M%SZ}"

# --- Sections: 29 overlapping categories become six ---------------------------
SECTIONS = {
    "water": {
        "name": "Water",
        "blurb": "Water quality, stormwater and pollution in the bay and the rivers, lakes and ponds that feed it.",
        "cats": ["Water Quality", "Pollution"],
    },
    "wildlife": {
        "name": "Wildlife",
        "blurb": "The fish, birds, insects and mammals of Tampa Bay, and the invasive species that crowd them out.",
        "cats": ["Fish & Wildlife", "Invasive Species"],
    },
    "habitat": {
        "name": "Habitat",
        "blurb": "Protecting and restoring seagrass, mangroves, wetlands, wildlife corridors and backyard landscapes.",
        "cats": ["Habitat Protection & Restoration", "Conservation & Restoration", "Human Impacts"],
    },
    "climate": {
        "name": "Climate",
        "blurb": "Drought, flooding, heat and storms, and how the region is preparing for them.",
        "cats": ["Climate Change"],
    },
    "people": {
        "name": "People",
        "blurb": "Profiles, history, schools and the businesses and agencies doing the work for the bay.",
        "cats": ["People and the Bay", "Profiles/Spotlight", "History", "Business & Industry", "Education"],
    },
    "explore": {
        "name": "Explore",
        "blurb": "Trails, paddles, festivals, field trips and books for getting out on the bay.",
        "cats": ["Exploring the Bay", "BackBay Adventures", "Things To Do", "Books"],
    },
}
# Order decides a story's home section when it carries several categories.
PRIORITY = ["water", "wildlife", "climate", "explore", "people", "habitat"]
SUBTOPIC = {  # filter chips on section pages
    "water": ["Water Quality", "Pollution", "Stormwater"],
    "wildlife": ["Fish & Wildlife", "Invasive Species", "Birds"],
    "habitat": ["Habitat Protection & Restoration", "Conservation & Restoration", "Human Impacts"],
    "climate": ["Drought", "Flooding", "Resiliency"],
    "people": ["Profiles/Spotlight", "Education", "Business & Industry", "History"],
    "explore": ["BackBay Adventures", "Things To Do", "Exploring the Bay", "Books"],
}
KEYWORDS = {  # light keyword tags so chips that are not categories still work
    "Stormwater": r"stormwater|pond|runoff",
    "Birds": r"bird|owl|egret|spoonbill|vulture",
    "Drought": r"drought|wildfire",
    "Flooding": r"flood",
    "Resiliency": r"resilien",
}


def section_of(p):
    cats = set(p["categories"])
    for key in PRIORITY:
        if cats & set(SECTIONS[key]["cats"]):
            return key
    t = (p["title"] + " " + p["excerpt"]).lower()
    if re.search(r"oyster|orp|shoreline", t):
        return "habitat"
    return "habitat"


def topics_of(p):
    found = set(p["categories"])
    blob = (p["title"] + " " + p["excerpt"] + " " + " ".join(p["tags"])).lower()
    for name, rx in KEYWORDS.items():
        if re.search(rx, blob):
            found.add(name)
    return sorted(found)


# Bylines are typed into the story body in several forms, e.g.
# "<p><em>By Vicki Parsons, originally published May 18, 2026</em></p>".
NAME = r"((?:[A-Z][\w.'\-]+)(?:\s+(?:[A-Z][\w.'\-]+|de|van|von)){1,3})"
BYLINE = re.compile(
    r"<p[^>]*>\s*(?:<(?:strong|em|b|i)>)?\s*By\s+" + NAME +
    r"(?:,?\s*orig\w*\s+published[^<]*)?\s*(?:&nbsp;|\s)*(?:</(?:strong|em|b|i)>)?\s*(?:<br\s*/?>)?\s*</p>")
EXCERPT_BYLINE = re.compile(r"\bBy\s+" + NAME + r"(?:,?\s*orig\w*\s+published\s+[A-Z][a-z]+\.?\s+\d{1,2},\s+\d{4})?\s*")


def find_byline(content):
    for m in list(BYLINE.finditer(content))[:1]:
        if m.start() < 1500:  # only near the top of the story
            return html.unescape(m.group(1)).strip(), content[:m.start()] + content[m.end():]
    return None, content


def fit_story_img(m):
    """In-story photos fill the text column: drop WordPress's fixed widths, size hints and floats."""
    tag = re.sub(r'\s(?:style|sizes)="[^"]*"', "", m.group(0))
    tag = tag.replace("<img", '<img sizes="(min-width: 760px) 680px, 100vw"', 1)
    w, h = re.search(r'\swidth="(\d+)"', tag), re.search(r'\sheight="(\d+)"', tag)
    if w and h and int(h.group(1)) > int(w.group(1)):
        tag = re.sub(r'\sclass="', ' class="is-portrait ', tag, count=1) if ' class="' in tag else tag.replace("<img", '<img class="is-portrait"', 1)
    return tag


def tidy(content):
    """Accessibility fixes for imported WordPress markup, shared by stories and events."""
    content = re.sub(r"<a [^>]*>((?:&nbsp;|\s)*)</a>", r"\1", content)  # links around a blank space say nothing to screen readers
    content = re.sub(r'href="undefined" title="(https?://[^"]+)"', r'href="\1"', content)  # the old editor left the address in the title
    content = re.sub(r'href="((?:www\.)?[\w-]+\.(?:org|com|gov|net|edu|us)\b[^"]*)"', r'href="https://\1"', content, flags=re.I)  # links typed without https://
    content = re.sub(r"<iframe(?![^>]*\stitle=)", '<iframe title="Embedded video"', content)
    # the page title is the h1, so body headings start at h2 and step down one level at a time
    levels = sorted({int(n) for n in re.findall(r"<h([2-6])\b", content)})
    remap = {old: new for new, old in enumerate(levels, start=2)}
    return re.sub(r"<(/?)h([2-6])\b", lambda m: f"<{m.group(1)}h{remap[int(m.group(2))]}", content)


def prepare(p):
    name, content = find_byline(p["content"])
    byline = name or p["author"] or "Bay Soundings"
    words = len(re.sub(r"<[^>]+>", " ", content).split())
    title = p["title"]
    fmt = None
    if title.upper().startswith("OPINION:") or "Opinion" in p["categories"]:
        fmt = "Opinion"
        title = re.sub(r"^OPINION:\s*", "", title, flags=re.I)
    content = re.sub(r"\sclass=\"wp-block-paragraph\"", "", content)
    # in-story photos link to the bare image file with no text; unwrap them
    content = re.sub(r"<a [^>]*href=\"[^\"]+\.(?:jpe?g|png|webp|gif|avif)\"[^>]*>\s*(<img[^>]*>)\s*</a>", r"\1", content, flags=re.I)
    content = re.sub(r"<p>(?:&nbsp;|\s)*</p>", "", content)
    content = tidy(content)
    # a paragraph that is all bold is a subhead; bold inside a sentence stays inline
    content = re.sub(r"<p>\s*<strong>((?:(?!</strong>|</?p\b).)*)</strong>\s*</p>", r'<p class="subhead">\1</p>', content, flags=re.S)
    content = re.sub(r"<img[^>]*>", fit_story_img, content)
    content = re.sub(r"(<figure[^>]*?)\sstyle=\"[^\"]*\"", r"\1", content)
    dek = p["excerpt"].replace("\xa0", " ")
    if name:
        dek = re.sub(r"\bBy\s+" + re.escape(name) + r"(?:,?\s*orig\w*\s+published\s+[A-Z][a-z]+\.?\s+\d{1,2},\s+\d{4})?\s*", "", dek)
    dek = EXCERPT_BYLINE.sub("", dek) if dek.startswith("By ") else dek
    dek = re.sub(r"^(Column|Opinion)\s+", "", dek).strip()
    dek = re.sub(r"\s*(\[(?:&hellip;|…|\.\.\.)\]|…|&hellip;)\s*$", "…", dek)
    if len(dek) > 220:
        dek = dek[:220].rsplit(" ", 1)[0] + "…"
    sec = section_of(p)
    return {
        **p,
        "title": title,
        "format": fmt,
        "byline": byline,
        "body": content,
        "minutes": max(1, round(words / 230)),
        "dek": dek,
        # WordPress fills empty excerpts with the opening words; don't repeat them above the story
        "dek_is_lede": re.sub(r"\W+", " ", html.unescape(re.sub(r"<[^>]+>", " ", content))).strip().startswith(
            re.sub(r"\W+", " ", dek.rstrip("…")).strip()[:80]),
        "section": sec,
        "topics": topics_of(p),
        "make_a_difference": "Make a Difference" in p["categories"],
        "dt": datetime.fromisoformat(p["date"]),
        "url": f"story-{p['slug']}.html",
    }


STORIES = [prepare(p) for p in POSTS]


def nice_date(dt):
    return f"{dt:%B} {dt.day}, {dt.year}"


# --- Nautical chart art --------------------------------------------------------
def spline(pts, closed=False):
    """Catmull-Rom curve through pts, as cubic Beziers."""
    n = len(pts)
    at = (lambda i: pts[i % n]) if closed else (lambda i: pts[max(0, min(n - 1, i))])
    d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
    for i in range(n if closed else n - 1):
        p0, p1, p2, p3 = at(i - 1), at(i), at(i + 1), at(i + 2)
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f" C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}"
    return d + ("Z" if closed else "")


def stroke(d, weight="0.9"):
    # pathLength=1 lets the draw-in animation finish every line, whatever its length
    return f'<path d="{d}" stroke-width="{weight}" pathLength="1"/>'


def note(x, y, s):
    return f'<text x="{x:.0f}" y="{y:.0f}">{s}</text>'


def svg(cls, w, h, strokes, notes, extra="", defs="", fit="xMidYMid"):
    return (f'<svg class="{cls}" viewBox="0 0 {w} {h}" preserveAspectRatio="{fit} slice" aria-hidden="true" focusable="false">{defs}'
            f'<g class="contours">{"".join(strokes)}</g>{extra}<g class="soundings">{"".join(notes)}</g></svg>')


def rings(rnd, cx, cy, levels, rmax, sx=0.78, sy=1.35, rot=-0.55):
    """Wobbly closed contours around a deep (or high) point. Returns strokes plus helpers to read depth back."""
    harmonics = [(k, rnd.uniform(0.03, 0.12) / k ** 0.35, rnd.uniform(0, 2 * math.pi)) for k in range(2, 7)]

    def shape(theta, lvl):
        return 1 + sum(a * (1 + 0.25 * math.sin(lvl * 1.7 + ph)) * math.sin(k * theta + ph + lvl * 0.08) for k, a, ph in harmonics)

    def point(theta, r):
        x, y = r * math.cos(theta) * sx, r * math.sin(theta) * sy
        c, s = math.cos(rot), math.sin(rot)
        return cx + x * c - y * s, cy + x * s + y * c

    def level_at(x, y):
        c, s = math.cos(-rot), math.sin(-rot)
        dx, dy = x - cx, y - cy
        lx, ly = (dx * c - dy * s) / sx, (dx * s + dy * c) / sy
        r, th = math.hypot(lx, ly), math.atan2(ly, lx)
        return sum(1 for i, R in enumerate(radii) if r < R * shape(th, i))

    radii = [rmax * (1 - i / (levels + 0.6)) ** 1.15 for i in range(levels)]
    strokes = [stroke(spline([point(2 * math.pi * j / 96, R * shape(2 * math.pi * j / 96, i)) for j in range(96)], closed=True),
                      "1.6" if i % 4 == 0 else "0.9") for i, R in enumerate(radii)]
    return strokes, point, level_at


def chart_svg(seed=7, w=1600, h=720, cx=1120, cy=380, levels=11, rmax=640, soundings=46, channel=True, cls="chart", xmin=40, fit="xMidYMid"):
    """Water: bathymetric contours with italic depth soundings, drawn like a NOAA chart."""
    rnd = random.Random(seed)
    strokes, point, level_at = rings(rnd, cx, cy, levels, rmax)
    notes, placed, tries = [], [], 0
    while len(notes) < soundings and tries < 4000:  # depth in feet rises toward the deepest ring
        tries += 1
        x, y = rnd.uniform(xmin, w - 40), rnd.uniform(40, h - 30)
        if any((x - a) ** 2 + (y - b) ** 2 < 70 ** 2 for a, b in placed):
            continue
        depth = max(1, round(level_at(x, y) * 3.1 + rnd.uniform(-1.5, 2.5)))
        placed.append((x, y))
        frac = rnd.random() < 0.3 and depth < 12
        notes.append(note(x, y, f"{depth}<tspan dy=\"5\" font-size=\"0.72em\">{rnd.randint(1, 9)}</tspan>" if frac else str(depth)))
    extra = ""
    if channel:
        a, b = point(math.pi * 0.98, rmax * 1.5), point(-0.1, rmax * 0.35)
        mx, my = point(math.pi * 0.55, rmax * 0.55)
        extra = (f'<path class="channel" d="M{a[0]:.0f},{a[1]:.0f} Q{mx:.0f},{my:.0f} {b[0]:.0f},{b[1]:.0f}"/>'
                 f'<circle class="buoy" cx="{(a[0] + mx) / 2:.0f}" cy="{(a[1] + my) / 2 - 16:.0f}" r="5"/>'
                 f'<circle class="buoy" cx="{(mx + b[0]) / 2:.0f}" cy="{(my + b[1]) / 2 + 14:.0f}" r="5"/>')
    return svg(cls, w, h, strokes, notes, extra, fit=fit)


# Section mastheads: the same chart language, each drawing something from its topic.
# Headlines sit on the left, so drawings keep their labels right of x=640.
W, H = 1600, 720


def walk(f, step):
    """Points every `step` px along the curve f(t), t in 0..1, with the heading at each."""
    out, prev, run = [], f(0), 0.0
    for i in range(1, 2001):
        p = f(i / 2000)
        run += math.dist(prev, p)
        if run >= step:
            out.append((p, math.atan2(p[1] - prev[1], p[0] - prev[0])))
            run = 0.0
        prev = p
    return out


def art_wildlife(rnd):
    """Bird tracks across rippled sand at low tide: a heron and a plover."""
    strokes = []
    for i in range(16):
        y0, ph, amp = 20 + i * 46, rnd.uniform(0, 6.3), rnd.uniform(4, 9)
        strokes.append(stroke(spline([(x, y0 + amp * math.sin(x * 0.009 + ph) + 8 * math.sin(x * 0.002 + i)) for x in range(-40, W + 81, 60)]),
                              "1.4" if i % 5 == 0 else "0.7"))

    def tracks(f, step, size, spread=0.55):
        d = ""
        for k, ((x, y), a) in enumerate(walk(f, step)):
            side = size * 0.45 * (1 if k % 2 else -1)
            ox, oy = x - side * math.sin(a), y + side * math.cos(a)
            for s in (-spread, 0, spread):  # three toes forward, one back
                d += f"M{ox:.1f},{oy:.1f}L{ox + size * math.cos(a + s):.1f},{oy + size * math.sin(a + s):.1f}"
            d += f"M{ox:.1f},{oy:.1f}L{ox - size * 0.5 * math.cos(a):.1f},{oy - size * 0.5 * math.sin(a):.1f}"
        return d

    strokes.append(stroke(tracks(lambda t: (700 + 920 * t, 500 - 290 * t + 24 * math.sin(t * 5)), 74, 24), "1.6"))
    strokes.append(stroke(tracks(lambda t: (1640 - 600 * t, 500 + 20 * math.sin(t * 9)), 30, 10, 0.7), "1.1"))
    return strokes, [note(960, 350, "great blue heron"), note(1260, 550, "snowy plover")], ""


def art_habitat(rnd):
    """A seagrass meadow growing up from the bay floor, thickening toward the open water."""
    floor = lambda x: H - 46 + 14 * math.sin(x * 0.006 + 1.3)
    strokes = [stroke(spline([(x, floor(x)) for x in range(-40, W + 81, 40)]), "1.6"),
               stroke(spline([(x, 205 + 6 * math.sin(x * 0.012)) for x in range(-40, W + 81, 40)]), "0.9")]  # the surface
    x = 600.0
    while x < W + 20:
        for _ in range(rnd.randint(3, 6)):
            bx = x + rnd.uniform(-10, 10)
            by, tall, sway = floor(bx), rnd.uniform(140, 440) * min(1, (x - 520) / 520), rnd.uniform(-70, 90)
            strokes.append(stroke(f"M{bx:.1f},{by:.1f} Q{bx + sway * .1:.1f},{by - tall * .6:.1f} {bx + sway:.1f},{by - tall:.1f}"))
        x += rnd.uniform(28, 56)
    return strokes, [note(720, 480, "shoal grass"), note(1010, 380, "turtle grass"), note(1360, 280, "manatee grass")], ""


def art_climate(rnd):
    """Gulf water temperature lines bending north, with a storm track curving into the coast."""
    strokes, notes, n = [], [], 10
    for i in range(n):
        y0, ph = -20 + i * (H + 40) / (n - 1), rnd.uniform(0, 6.3)
        f = lambda x: y0 - 110 * math.exp(-((x - 1180) / 360) ** 2) + 16 * math.sin(x * 0.004 + ph)
        strokes.append(stroke(spline([(x, f(x)) for x in range(-40, W + 81, 60)]), "1.6" if i % 3 == 0 else "0.9"))
        lx = 680 + (i * 331) % 860
        notes.append(note(lx, f(lx) - 8, f"{78 + i}°"))
    track = [(1560, H + 40), (1390, 560), (1230, 420), (1160, 260), (1220, 110), (1380, -40)]
    extra = f'<path class="channel" d="{spline(track)}"/>' + "".join(f'<circle class="buoy" cx="{x}" cy="{y}" r="5"/>' for x, y in track[1:5])
    return strokes, notes, extra


def art_people(rnd):
    """A planning map: a waterfront neighborhood's streets and lots, a pier, and the shore path."""
    shore = lambda y: 1000 + 70 * math.sin(y * 0.008 + 0.6)
    edge = [(shore(y), y) for y in range(-40, H + 81, 40)]
    land_id = f"land{rnd.getrandbits(32):x}"
    defs = f'<defs><clipPath id="{land_id}"><path d="{spline(edge)} L{W + 40},{H + 80} L{W + 40},-40Z"/></clipPath></defs>'
    streets, lots = "", ""
    for bx in range(760, 1900, 130):
        streets += f"M{bx - 6},-300V1000M{bx + 6},-300V1000"
        for by in range(-300, 1000, 100):
            lots += "".join(f"M{bx + 10 + k * 22},{by + 10}V{by + 90}" for k in range(1, 5)) + f"M{bx + 10},{by + 50}H{bx + 120}"
    for by in range(-300, 1000, 100):
        streets += f"M600,{by - 6}H2000M600,{by + 6}H2000"
    strokes = [stroke(spline(edge), "1.6")]
    strokes += [stroke(spline([(shore(y) - off, y) for y in range(-40, H + 81, 40)]), "0.9") for off in (70, 170)]
    strokes += [stroke(f"M{shore(300) - 4:.0f},300H{shore(300) - 150:.0f}", "1.6")]  # pier
    extra = (f'<g clip-path="url(#{land_id})"><g transform="rotate(-8 1200 360)" class="contours">'
             f'{stroke(streets, "1.1")}{stroke(lots, "0.5")}</g></g>'
             f'<path class="channel" d="{spline([(shore(y) + 34, y) for y in range(-40, H + 81, 40)])}"/>')
    notes = [note(shore(y) - off, y, d) for y, off, d in ((230, 110, "4"), (420, 140, "7"), (500, 60, "3"))]
    return strokes, notes + [note(shore(300) - 130, 288, "pier")], extra, defs


def art_explore(rnd):
    """A trail map: hills and a mangrove island in contour, a dashed trail with mile markers."""
    strokes = []
    for cx, cy, lv, r in ((900, 230, 6, 210), (1350, 540, 7, 260), (1500, 110, 4, 150)):
        strokes += rings(rnd, cx, cy, lv, r, 1, 1, rnd.uniform(-1, 1))[0]
    trail = [(600, 600), (760, 470), (1060, 420), (1150, 330), (1290, 250), (1420, 320), (1660, 290)]
    extra = f'<path class="channel" d="{spline(trail)}"/>' + "".join(f'<circle class="buoy" cx="{x}" cy="{y}" r="5"/>' for x, y in trail[1:6:2])
    notes = [note(x + 14, y - 14, m) for (x, y), m in zip(trail[1:6:2], ("0.5 mi", "1.5 mi", "2.5 mi"))]
    return strokes, notes, extra


def art_events(rnd):
    """A week of Tampa Bay tides: mixed tides, each day about 50 minutes later."""
    strokes, notes = [], []
    for day in range(5):
        base, lag = 110 + day * 125, day * 50 / 60
        ht = lambda t: 1.1 * math.cos(2 * math.pi * (t - lag) / 12.42) + 0.6 * math.cos(2 * math.pi * (t - lag) / 24.84 + 1)
        y = lambda x: base - 30 * ht(x / 33)  # 33 px per hour, two days across
        strokes.append(stroke(spline([(x, y(x)) for x in range(-40, W + 41, 20)]), "1.6" if day == 2 else "0.9"))
        for x in range(660, W - 60, 6):
            if (y(x) - y(x - 6)) * (y(x + 6) - y(x)) < 0:  # turning point: high or low water
                hi = y(x) < base
                notes.append(note(x - 18, y(x) + (-14 if hi else 28), f"{'H' if hi else 'L'} {1.2 + 0.9 * ht(x / 33):.1f}"))
    return strokes, notes, ""


ART = {"wildlife": art_wildlife, "habitat": art_habitat, "climate": art_climate, "people": art_people,
       "explore": art_explore, "events": art_events}


def masthead_svg(topic, seed=3, cls="chart"):
    # card thumbnails (mini-chart) crop to the right, where each drawing has its detail
    fit = "xMaxYMid" if cls == "mini-chart" else "xMidYMid"
    if topic not in ART:
        return chart_svg(seed=seed, levels=8, soundings=30, channel=True, xmin=640, cls=cls, fit=fit)
    strokes, notes, extra, *defs = ART[topic](random.Random(seed))
    return svg(cls, W, H, strokes, notes, extra, *defs, fit=fit)


# --- Shared page parts ---------------------------------------------------------
NAV = [(k, v["name"]) for k, v in SECTIONS.items()]


# Same languages and translation set-up as the TBRPC header (2027-web-update/wordpress/menu.json, build_header.py).
# Names stay in their own language, so translation must leave them alone (notranslate).
LANGS = [("en", "English"), ("es", "Español"), ("ht", "Kreyòl Ayisyen"), ("vi", "Tiếng Việt"), ("pt", "Português"), ("zh-CN", "中文")]
GLOBE = ('<svg class="globe" viewBox="2 2 20 20" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round">'
         '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.6 2.5 3.9 5.5 3.9 9s-1.3 6.5-3.9 9c-2.6-2.5-3.9-5.5-3.9-9s1.3-6.5 3.9-9z"/></g></svg>')
LANG_ITEMS = "".join(f'<li><a href="#" lang="{c}" data-lang="{c}"{" aria-current=\"true\"" if c == "en" else ""}>{n}</a></li>' for c, n in LANGS)
CHEV = '<svg class="chev" viewBox="0 0 12 12" aria-hidden="true"><path d="M2.5 4.5 6 8l3.5-3.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
LOUPE = ('<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" stroke-width="2.2"/>'
         '<path d="M15.5 15.5 21 21" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>')
ARROW = '<span aria-hidden="true">&rarr;</span>'
RESOURCES = [("events", "Events Calendar", "events.html"), ("about", "About Bay Soundings", "about.html"), ("glossary", "Glossary", "glossary.html"),
             ("archive", "Print Archive", "archive.html"), ("sponsors", "Our Sponsors", "sponsors.html"), ("subscribe", "Subscribe", "subscribe.html")]


def nav_link(key, text, href, current):
    return f'<li><a href="{href}"{" aria-current=\"page\"" if key == current else ""}>{esc(text)}</a></li>'


def mega(current):
    """The Menu panel: the six topics with their chart drawings, then the latest story and the site's pages."""
    tiles = "".join(f'''<li><a href="section-{k}.html"{" aria-current=\"page\"" if k == current else ""}><img src="assets/topic-{k}.svg" width="1600" height="720" alt="" loading="lazy">
          <span class="t-name">{v["name"]}</span><span class="t-blurb">{esc(v["blurb"])}</span></a></li>''' for k, v in SECTIONS.items())
    pages = [("home", "Home", "index.html"), ("stories", "All Stories", "stories.html"), *RESOURCES]
    x = next(x for x in STORIES if x.get("image"))
    e = UPCOMING[0] if UPCOMING else None
    nxt = (f'<p class="mega-next"><span class="wrap"><span>Next event: <a href="{e["page"]}">{esc(e["title"])}</a>, {e["dt"]:%A}, {nice_date(e["dt"])}</span>'
           f'<a class="m-cal" href="events.html">Full Calendar {ARROW}</a></span></p>') if e else ""
    return f'''<nav class="mega" id="mega" aria-label="Menu" hidden>
    <div class="wrap mega-grid">
      <div><p class="mega-label">Topics</p><ul class="topic-tiles">{tiles}</ul></div>
      <div class="mega-side">
        <p class="mega-label m-story-label">Latest Story</p>
        <a class="m-story" href="{x["url"]}">{img(x, "medium", sizes="300px")}<span class="t-name">{esc(x["title"])}</span><span class="t-blurb">{nice_date(x["dt"])}</span></a>
        <p class="mega-label">Bay Soundings</p>
        <ul class="m-links">{"".join(nav_link(*g, current) for g in pages)}</ul>
      </div>
    </div>
    {nxt}
  </nav>'''


def topic_svg(key):
    """A topic drawing as its own file, so the Menu loads it only when opened. Same look as the mini-chart CSS."""
    inner = re.sub(r"^<svg[^>]*>", "", masthead_svg(key, 3, "mini-chart"))
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 720" preserveAspectRatio="xMaxYMid slice"><style>'
            "path{vector-effect:non-scaling-stroke;stroke-linecap:round}.contours path{fill:none;stroke:#9cc3cb}"
            ".channel{fill:none;stroke:#a3236f;stroke-width:1.4;stroke-dasharray:10 8;opacity:.55}.buoy{fill:#a3236f;opacity:.7}text{display:none}"
            '</style><rect width="1600" height="720" fill="#dcecef"/>' + inner)


def drop(key, label, items, current):
    return (f'<div class="dd dd-nav"><button type="button" aria-expanded="false" aria-controls="drop-{key}">{label} {CHEV}</button>'
            f'<div class="drop" id="drop-{key}" hidden><ul>{"".join(nav_link(*i, current) for i in items)}</ul></div></div>')


# GTranslate's hidden widget does the translating (our menu drives it, as on tbrpc.org); UserWay is TBRPC's accessibility widget account
THIRD_PARTY = ('<div class="gtranslate_wrapper sr-only"></div>\n'
               '<script>window.gtranslateSettings = {"default_language": "en", "languages": ' + json.dumps([c for c, _ in LANGS])
               + ', "wrapper_selector": ".gtranslate_wrapper"};</script>\n'
               '<script src="https://cdn.gtranslate.net/widgets/latest/dropdown.js" defer></script>\n'
               '<script src="https://cdn.userway.org/widget.js" data-account="ru1vdn4iqj" defer></script>\n')


def head(title, desc, current="", image=None):
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta property="og:site_name" content="Bay Soundings (concept)">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
{f'<meta property="og:image" content="{esc(image)}">' if image else ""}
<meta name="twitter:card" content="{"summary_large_image" if image else "summary"}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400..700;1,6..72,400..600&family=Public+Sans:wght@400..700&display=swap">
<link rel="stylesheet" href="assets/style.css">
<link rel="icon" href="assets/favicon.svg" type="image/svg+xml">
</head>
<body>
<a class="skip" href="#main">Skip to main content</a>
<header class="site-header">
  <div class="wrap header-row">
    <a class="brand" href="index.html"><img src="assets/bay-soundings-logo.png" width="230" height="60" alt="Bay Soundings, Tampa Bay's environmental news"></a>
    <div class="bar-left">
      <button class="menu-btn" type="button" aria-expanded="false" aria-controls="mega">Menu <span class="plus" aria-hidden="true"></span></button>
      <form class="hsearch" role="search" action="stories.html" aria-label="Site">
        <label class="sr-only" for="hq">Search stories</label>
        <input id="hq" name="q" type="search" placeholder="Search">
        <button type="submit" aria-label="Search">{LOUPE}</button>
      </form>
    </div>
    <nav class="quick" aria-label="Quick links">
      {drop("topics", "Topics", [(k, n, f"section-{k}.html") for k, n in NAV] + [("stories", "All Stories", "stories.html")], current)}
      {drop("resources", "Resources", RESOURCES, current)}
      <div class="dd lang"><button type="button" class="lang-btn notranslate" translate="no" aria-expanded="false" aria-controls="drop-lang">{GLOBE}<span class="sr-only">Language: <span class="lang-name">English</span>, </span><span class="lang-code">EN</span></button>
        <div class="drop notranslate" id="drop-lang" translate="no" hidden><p class="m-label">Language</p><ul id="lang-menu">{LANG_ITEMS}</ul></div></div>
      <a class="btn btn-buoy quick-sub" href="subscribe.html"{" aria-current=\"page\"" if current == "subscribe" else ""}>Subscribe</a>
    </nav>
  </div>
  {mega(current)}
</header>
"""


def subscribe_band():
    return """
<section class="subscribe" id="subscribe" aria-labelledby="subscribe-h">
  <div class="wrap subscribe-inner">
    <div>
      <h2 id="subscribe-h">Subscribe to Bay Soundings</h2>
      <p>New stories are published weekly. Subscribers get a monthly newsletter with links to the latest.</p>
    </div>
    <form class="subscribe-form" novalidate>
      <label for="sub-email">Email address</label>
      <div class="field-row">
        <input id="sub-email" name="email" type="email" autocomplete="email" required>
        <button class="btn btn-buoy" type="submit">Subscribe</button>
      </div>
      <p class="form-status" role="status" aria-live="polite"></p>
    </form>
  </div>
</section>"""


# Social icons as on tbrpc.org (wordpress/build_footer.py in 2027-web-update), plus X
ICONS = {
    "Facebook": '<svg viewBox="0.1 1.15 24 24" fill="currentColor" aria-hidden="true"><path d="M13.5 22v-8h2.7l.4-3.2h-3.1V8.8c0-.9.3-1.6 1.6-1.6h1.7V4.4c-.3 0-1.3-.1-2.5-.1-2.5 0-4.1 1.5-4.1 4.2v2.3H7.4V14h2.8v8h3.3z"/></svg>',
    "Instagram": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="16.8" cy="7.2" r="1.15" fill="currentColor" stroke="none"/></svg>',
    "LinkedIn": '<svg viewBox="0.15 0.25 24 24" fill="currentColor" aria-hidden="true"><path d="M6.5 8.5H3.6V21h2.9V8.5zM5 3.5a1.7 1.7 0 100 3.4 1.7 1.7 0 000-3.4zM21 13.3c0-3.3-1.8-5-4.3-5-1.9 0-2.8 1-3.3 1.8V8.5H10.5V21h2.9v-6.2c0-1.6.3-3.2 2.3-3.2s2.3 1.9 2.3 3.3V21H21v-7.7z"/></svg>',
    "X": '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M17.8 3h3.1l-6.8 7.7L22 21h-6.2l-4.9-6.3L5.3 21H2.2l7.3-8.3L2 3h6.4l4.4 5.8L17.8 3zm-1.1 16.2h1.7L7.4 4.7H5.6l11.1 14.5z"/></svg>',
}
SOCIALS = [  # from baysoundings.com
    ("Facebook", "https://www.facebook.com/BaySoundings/"),
    ("Instagram", "https://www.instagram.com/baysoundings"),
    ("LinkedIn", "https://www.linkedin.com/company/bay-soundings"),
    ("X", "https://x.com/Bay_Soundings"),
]
LEGAL = ("Under Florida law, email addresses are public records. If you do not want your email address released in "
         "response to a public records request, do not send electronic mail to this entity. Instead, contact this office "
         "by calling (727) 570-5151 or in writing to 4000 Gateway Centre Blvd., Suite 100, Pinellas Park, Florida 33782.")
MAP = "https://www.google.com/maps/search/?api=1&amp;query=4000+Gateway+Centre+Blvd+Suite+100+Pinellas+Park+FL+33782"


def footer(updated=None):
    """Same structure as the tbrpc.org footer: Bay Soundings is a TBRPC publication."""
    updated = updated or datetime.now()
    row = [("About Us", "about.html"), ("Our Sponsors", "sponsors.html"), ("Glossary", "glossary.html"),
           ("Print Archive", "archive.html"), ("Events", "events.html")]
    return f"""
<footer class="site-footer">
  <div class="wrap">
    <div class="ft-top">
      <div class="ft-id">
        <a class="ft-logo" href="index.html"><img src="assets/bay-soundings-logo.png" width="230" height="60" alt="Bay Soundings home" loading="lazy"></a>
        <p class="ft-contact"><a href="mailto:editor@baysoundings.com">editor@baysoundings.com</a><span aria-hidden="true">|</span><a href="tel:+17275705151">727-570-5151</a></p>
        <p class="ft-addr"><a href="{MAP}">4000 Gateway Centre Blvd. Suite 100, Pinellas Park, Florida 33782</a></p>
        <nav class="ft-row-wrap" aria-label="About Bay Soundings"><span class="ft-row">{"".join(f'<a href="{u}">{t}</a>' for t, u in row)}</span></nav>
      </div>
      <div class="ft-follow">
        <h2>Follow Bay Soundings</h2>
        <div class="ft-socials">{"".join(f'<a href="{u}" aria-label="{n}">{ICONS[n]}</a>' for n, u in SOCIALS)}</div>
        <p class="ft-pub">A publication of</p>
        <a class="ft-tbrpc" href="https://tbrpc.org/"><img src="assets/tbrpc-logo.png" width="600" height="105" alt="Tampa Bay Regional Planning Council" loading="lazy"></a>
        <ul><li><a href="subscribe.html">Subscribe to the Newsletter</a></li></ul>
      </div>
    </div>
    <div class="ft-bottom">
      <nav class="ft-links" aria-label="Policies">
        <a href="civil-rights.html">Non-Discrimination &amp; Civil Rights</a>
        <a href="accessibility.html">Accessibility</a>
      </nav>
      <div class="ft-meta">
        <span>Page Last Updated:<b>{updated:%b %d, %Y}</b></span>
        <span>Editor:<b>Victoria Parsons</b></span>
        <span>Website Manager:<b>Sarah Vitale</b></span>
        <span>Public Records Custodian:<b>Maria Robles</b></span>
      </div>
      <p class="ft-legal">{LEGAL} Photos may not be reprinted without written permission. © {datetime.now().year} Tampa Bay Regional Planning Council.</p>
    </div>
  </div>
</footer>
<script src="assets/site.js" defer></script>
{THIRD_PARTY}</body>
</html>"""


def url_width(url, full_w):
    """WordPress names resized copies name-WxH.ext; anything else is the original."""
    m = re.search(r"-(\d+)x\d+\.\w+$", url)
    return int(m.group(1)) if m else full_w


assert url_width("a/b-300x300.png", 500) == 300 and url_width("a/b.png", 500) == 500


def img(story, size="medium", cls="", sizes="(min-width: 900px) 33vw, 100vw", eager=False):
    im = story.get("image")
    if not im:
        return f'<div class="img-fallback {cls}" aria-hidden="true">{masthead_svg(story["section"], story["id"], "mini-chart")}</div>'
    src = im.get(size) or im["full"]
    w, h = im.get("width") or 4, im.get("height") or 3
    srcset = ", ".join(f"{u} {wd}w" for u, wd in {u: url_width(u, w) for u in (im.get("medium"), im.get("large"), im["full"]) if u}.items())
    if h > w:
        cls = f"{cls} is-portrait".strip()
    load = 'fetchpriority="high"' if eager else 'loading="lazy"'
    return (f'<img class="{cls}" src="{esc(src)}" srcset="{esc(srcset)}" sizes="{sizes}" '
            f'width="{w}" height="{h}" alt="{esc(im.get("alt") or "")}" {load} decoding="async">')


def label(story):
    sec = SECTIONS[story["section"]]["name"]
    fmt = f'<span class="format">{story["format"]}</span>' if story["format"] else ""
    return f'<p class="label"><a href="section-{story["section"]}.html">{sec}</a>{fmt}</p>'


def card(story, size="medium", dek=True, h="h3", sizes="(min-width: 900px) 33vw, 100vw"):
    return f"""
<article class="card">
  <a class="card-media" href="{story["url"]}" tabindex="-1" aria-hidden="true">{img(story, size, sizes=sizes)}</a>
  {label(story)}
  <{h} class="card-title"><a href="{story["url"]}">{esc(story["title"])}</a></{h}>
  {f'<p class="card-dek">{esc(story["dek"])}</p>' if dek else ""}
  <p class="meta"><time datetime="{story["date"][:10]}">{nice_date(story["dt"])}</time></p>
</article>"""


def headline_item(story):
    return f"""<li><a href="{story["url"]}">{esc(story["title"])}</a><p class="meta"><time datetime="{story["date"][:10]}">{nice_date(story["dt"])}</time></p></li>"""


TODAY = date.today()
HOSTS = {"Bay Soundings": "bs", "TBRPC": "tbrpc"}


def clock(dt):
    return dt.strftime("%I:%M %p").lstrip("0").lower().replace(":00", "")


def event_dates():
    out = []
    for e in EVENTS:
        dt, end = (datetime.fromisoformat(e[k].replace(" ", "T")) for k in ("start", "end"))
        when = "All day" if e["all_day"] else clock(dt) + (f" to {clock(end)}" if end.date() == dt.date() and end > dt else "")
        out.append({**e, "dt": dt, "when": when, "page": f"event-{e['slug']}-{dt:%Y%m%d}.html"})
    return out


ALL_EVENTS = event_dates()
UPCOMING = [e for e in ALL_EVENTS if e["dt"].date() >= TODAY]


def host_tag(e):
    return f'<span class="host host-{HOSTS[e["host"]]}">{esc(e["host"])}</span>'


def event_item(e, h="h3"):
    dt = e["dt"]
    return f"""
<li class="event event-{HOSTS[e["host"]]}" data-topics="{esc(e["host"])}">
  <p class="event-date" aria-hidden="true"><span class="m">{dt:%b}</span><span class="d">{dt.day}</span></p>
  <div>
    {host_tag(e)}
    <{h}><a href="{e["page"]}">{esc(e["title"])}</a></{h}>
    <p class="meta"><time datetime="{dt:%Y-%m-%dT%H:%M}">{dt:%A}, {nice_date(dt)}, {e["when"]}</time></p>
    <p class="meta">{esc(e["venue"] or "Online")}{", " + esc(e["city"]) if e.get("city") else ""}</p>
  </div>
</li>"""


def calendar_months():
    """One table per month that has events; JS shows one at a time, starting with this month."""
    months = sorted({(e["dt"].year, e["dt"].month) for e in ALL_EVENTS})
    start = (TODAY.year, TODAY.month) if (TODAY.year, TODAY.month) in months else months[0]
    by_day = {}
    for e in ALL_EVENTS:
        by_day.setdefault(e["dt"].date(), []).append(e)
    tables = []
    for y, m in months:
        rows = ""
        for week in calendar.Calendar(firstweekday=6).monthdatescalendar(y, m):
            cells = ""
            for d in week:
                if d.month != m:
                    cells += '<td class="out"></td>'
                    continue
                evs = by_day.get(d, [])
                items = "".join(f'<li><a class="host-{HOSTS[e["host"]]}" href="{e["page"]}" title="{esc(e["title"])}">{esc(e["title"])}</a></li>' for e in evs)
                cells += (f'<td{" class=\"today\" aria-current=\"date\"" if d == TODAY else ""}><span class="day">{d.day}</span>'
                          + (f"<ul>{items}</ul>" if evs else "") + "</td>")
            rows += f"<tr>{cells}</tr>"
        title = date(y, m, 1).strftime("%B %Y")
        tables.append(f'<table class="cal-month" data-title="{title}"{"" if (y, m) == start else " hidden"}><caption class="sr-only">{title}</caption>'
                      '<thead><tr>' + "".join(f'<th scope="col" abbr="{d}">{d[:3]}</th>' for d in
                                               ("Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"))
                      + f"</tr></thead><tbody>{rows}</tbody></table>")
    return date(*start, 1).strftime("%B %Y"), "".join(tables)


# shortcut: the concept's address; becomes https://baysoundings.com/ at launch, where The Events Calendar serves its own feed
SITE = "https://sarah-tbrpc.github.io/bay-soundings/"
FEEDS = [("events.ics", "Bay Soundings Events", None), ("events-bay-soundings.ics", "Bay Soundings Events (Bay Soundings only)", "Bay Soundings"),
         ("events-tbrpc.ics", "Bay Soundings Events (TBRPC only)", "TBRPC")]


def subscribe_menu():
    """Calendar apps re-check a subscribed feed on their own, so new events appear without another download."""
    url = SITE + FEEDS[0][0]
    q = urllib.parse.quote
    webcal = url.replace("https://", "webcal://")
    apps = [("Google Calendar", f"https://calendar.google.com/calendar/render?cid={q(webcal, safe='')}"),
            ("Apple Calendar", webcal),
            ("Outlook.com", f"https://outlook.live.com/calendar/0/addfromweb?url={q(url, safe='')}&amp;name={q(FEEDS[0][1])}"),
            ("Outlook 365", f"https://outlook.office.com/calendar/0/addfromweb?url={q(url, safe='')}&amp;name={q(FEEDS[0][1])}")]
    only = " or ".join(f'<a href="{(SITE + f).replace("https://", "webcal://")}">{h} only</a>' for f, _, h in FEEDS[1:])
    return f'''<details class="cal-sub">
        <summary class="btn btn-quiet">Subscribe to Calendar</summary>
        <div class="cal-sub-panel">
          <p>New events appear in your calendar automatically.</p>
          <ul class="cal-sub-apps">{"".join(f'<li><a class="btn btn-quiet" href="{u}">{n}</a></li>' for n, u in apps)}</ul>
          <p class="cal-sub-url">Or copy the feed address into any calendar app: <code id="feed-url">{url}</code></p>
          <button class="btn btn-quiet" type="button" data-copy="feed-url" data-copied="Feed address copied.">Copy Link</button>
          <p class="form-status" role="status" aria-live="polite"></p>
          <p class="cal-sub-only">Subscribe to {only}.</p>
        </div>
      </details>'''


def page_events():
    title, tables = calendar_months()
    return head("Events | Bay Soundings", "Bay-related events around Tampa Bay, and meetings of the Tampa Bay Regional Planning Council.", "events") + f"""
<main id="main">
  <section class="chart-masthead section-masthead" aria-labelledby="ev-h">
    {masthead_svg("events")}
    <div class="wrap section-intro">
      <h1 id="ev-h">Events</h1>
      <p>Bird walks, cleanups, festivals and talks around Tampa Bay, plus public meetings of the Tampa Bay Regional Planning Council.</p>
    </div>
  </section>
  <section class="wrap block cal" aria-labelledby="cal-h">
    <div class="block-head">
      <h2 id="cal-h">Calendar</h2>
      <div class="cal-nav">
        <button type="button" class="btn btn-quiet" data-cal="-1">Previous<span class="sr-only"> month</span></button>
        <p class="cal-title" aria-live="polite">{title}</p>
        <button type="button" class="btn btn-quiet" data-cal="1">Next<span class="sr-only"> month</span></button>
      </div>
    </div>
    {tables}
    <p class="cal-key"><span class="host host-bs">Bay Soundings</span> <span class="host host-tbrpc">TBRPC</span></p>
  </section>
  <section class="wrap block events-block" aria-labelledby="up-h">
    <div class="block-head"><h2 id="up-h">Upcoming Events</h2>{subscribe_menu()}</div>
    <div class="chips" role="group" aria-label="Filter by host">
      <button type="button" class="chip" aria-pressed="true" data-topic="">All</button>
      {"".join(f'<button type="button" class="chip" aria-pressed="false" data-topic="{h}">{h}</button>' for h in HOSTS)}
    </div>
    <ol class="event-list" data-filter-list>{"".join(event_item(e, "h3") for e in UPCOMING)}</ol>
    <p class="empty" hidden>No upcoming events from that host. <button type="button" class="linkish" data-reset>Show All Events</button></p>
    <p class="aside-note">To submit an event for the calendar, <a href="mailto:editor@baysoundings.com?subject=Event%20for%20Bay%20Soundings">email the editor</a> with the date, time, location and a link.</p>
  </section>
  {subscribe_band()}
</main>""" + footer()


def ics(events, name=""):
    """A calendar file: one event to download, or a named feed people subscribe to.
    Lines are CRLF and folded at 75 octets, per RFC 5545."""
    def text(s):
        return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

    def fold(line):
        b, out = line.encode(), []
        while len(b) > 75:
            cut = 75 if not out else 74
            while (b[cut] & 0xC0) == 0x80:  # never split a UTF-8 character
                cut -= 1
            out.append(b[:cut].decode())
            b = b[cut:]
        return "\r\n ".join(out + [b.decode()])

    def vevent(e):
        end = datetime.fromisoformat(e["end"].replace(" ", "T"))
        # shortcut: floating local times (no TZID), fine while every event is in Tampa Bay; add a VTIMEZONE if that changes
        when = ([f"DTSTART;VALUE=DATE:{e['dt']:%Y%m%d}"] if e["all_day"]
                else [f"DTSTART:{e['dt']:%Y%m%dT%H%M%S}", f"DTEND:{end:%Y%m%dT%H%M%S}"])
        return ["BEGIN:VEVENT", f"UID:{e['slug']}-{e['dt']:%Y%m%d}@baysoundings.com", f"DTSTAMP:{EVENTS_STAMP}", *when,
                f"SUMMARY:{text(e['title'])}", f"LOCATION:{text(e['address'] or e['venue'] or 'Online')}", f"URL:{e['url']}", "END:VEVENT"]

    # a feed carries its name and asks calendar apps to check back twice a day
    feed = [f"X-WR-CALNAME:{text(name)}", "REFRESH-INTERVAL;VALUE=DURATION:PT12H", "X-PUBLISHED-TTL:PT12H"] if name else []
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Bay Soundings//Events//EN", *feed, *(l for e in events for l in vevent(e)), "END:VCALENDAR"]
    return "\r\n".join(fold(l) for l in lines) + "\r\n"


def clean_event_html(s):
    s = re.sub(r"<(script|style|iframe)\b.*?</\1>", "", s, flags=re.S | re.I)
    s = re.sub(r"</?(div|span|section)\b[^>]*>", "", s, flags=re.I)
    s = re.sub(r'\s(?:style|class|id|data-[\w-]+)="[^"]*"', "", s)
    s = re.sub(r'<a href="[^"]+\.(?:jpe?g|png|webp|gif)"[^>]*>(<img[^>]*>)</a>', r"\1", s, flags=re.I)
    return tidy(re.sub(r"<p>(\s|&nbsp;)*</p>", "", s))


def page_event(e):
    dt = e["dt"]
    place = ", ".join(x for x in (e["venue"], e["address"]) if x)
    rows = [("When", f'<time datetime="{dt:%Y-%m-%dT%H:%M}">{dt:%A}, {nice_date(dt)}</time><br>{e["when"]}'),
            ("Where", (f'{esc(e["venue"])}<br><a href="https://www.google.com/maps/search/?api=1&amp;query={urllib.parse.quote_plus(place)}">{esc(e["address"])}</a>'
                       if e["address"] else esc(e["venue"] or "Online"))),
            ("Cost", esc(e["cost"]) if e["cost"] else ""), ("Hosted on", esc(e["host"]))]
    more = [s for s in UPCOMING if s["host"] == e["host"] and s is not e][:3]
    return head(f'{e["title"]} | Events | Bay Soundings', e["excerpt"][:160], "events") + f"""
<main id="main">
  <article class="story event-page">
    <header class="story-head wrap-narrow">
      <p class="label"><a href="events.html">Events</a> {host_tag(e)}</p>
      <h1>{esc(e["title"])}</h1>
    </header>
    <div class="wrap-narrow">
      <dl class="event-facts">{"".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in rows if v)}</dl>
      <p class="event-actions">
        <a class="btn btn-buoy" href="{e["page"][:-5]}.ics" download>Add to Calendar</a>
        {f'<a class="btn btn-quiet" href="{esc(e["website"] if "://" in e["website"] else "https://" + e["website"])}">Event Website</a>' if e["website"] else ""}
        <a class="btn btn-quiet" href="{esc(e["url"])}">View on {"baysoundings.com" if e["host"] == "Bay Soundings" else "tbrpc.org"}</a>
      </p>
    </div>
    <div class="story-body wrap-narrow">{clean_event_html(e["description"])}</div>
  </article>
  {f'''<section class="wrap block events-block" aria-labelledby="more-ev">
    <div class="block-head"><h2 id="more-ev">More Events from {esc(e["host"])}</h2><a href="events.html">All Events</a></div>
    <ol class="event-list">{"".join(event_item(x) for x in more)}</ol>
  </section>''' if more else ""}
</main>""" + footer()


# self-check: folded lines stay within 75 octets and a long title survives unfolding
_probe = ics([{**ALL_EVENTS[0], "title": "Ñ" * 120, "address": "a,b;c"}], "Feed")
assert all(len(l.encode()) <= 75 for l in _probe.split("\r\n")), "ics line too long"
assert "Ñ" * 120 in _probe.replace("\r\n ", ""), "ics fold broke text"
assert "a\\,b\\;c" in _probe
assert "X-WR-CALNAME:Feed" in _probe and _probe.count("BEGIN:VEVENT") == 1


# --- TBRPC: Bay Soundings' publisher, and ways to take part -------------------------
# Wording from TBRPC's own program pages (2027-web-update/content/subprograms.json and projects.json).
TB = "https://tbrpc.org"
TBRPC_LINKS = {
    "abcm": ("Agency on Bay and Coastal Management", f"{TB}/about/services/environmental-planning/abcm/",
             "The Council's natural resources committee and the region's forum on Tampa Bay since 1985. Meets the second Thursday of most months."),
    "stormwater": ("Stormwater Stewardship Month", f"{TB}/stormwaterstewardship/",
                   "A regional public education campaign each May on stormwater runoff, its sources of pollution and simple ways to reduce it."),
    "stormwater-committee": ("Stormwater Management Committee", f"{TB}/about/services/environmental-planning/stormwater-management-committee/",
                             "A regional committee that meets four times a year on stormwater pollution prevention education."),
    "shorelines": ("Resilient Shorelines Resource Hub", f"{TB}/shorelines/",
                   "Living shoreline guidance, permit resources and a model shoreline ordinance for local governments, contractors and waterfront owners."),
    "summit": ("Regional Resiliency Summit", f"{TB}/events/summit/",
               "A two-day summit each spring for people working on resilience in the region."),
    "resiliency": ("Resiliency Planning", f"{TB}/about/services/resiliency-planning/",
                   "How the region's local governments and partners plan together for sea level rise and extreme weather."),
    "coastal-plan": ("Tampa Bay Coastal Master Plan", f"{TB}/tbcmp/",
                     "A regional plan to identify flood-vulnerable communities and prioritize projects that reduce flood risk."),
    "awards": ("Future of the Region Awards", f"{TB}/events/for/",
               "The Council's awards for projects across the region, presented each spring at the Regional Resiliency Summit."),
    "value": ("2023 Economic Valuation of Tampa Bay", f"{TB}/valueoftampabay-pressrelease/",
              "What the estuary contributes to the regional economy: jobs, waterfront property values and ecosystem services."),
    "newsletters": ("TBRPC Newsletters", "https://visitor.r20.constantcontact.com/d.jsp?llr=6spvu5bab&amp;p=oi&amp;m=6spvu5bab&amp;sit=vbnccthcb&amp;f=65483342-421f-4b59-a439-a60a925fd988",
                    "Council news and meeting notices by email."),
}
SECTION_TBRPC = {"water": ["stormwater", "stormwater-committee", "abcm"], "wildlife": ["abcm", "value", "shorelines"],
                 "habitat": ["shorelines", "abcm", "value"], "climate": ["resiliency", "coastal-plan", "summit"],
                 "people": ["awards", "abcm", "newsletters"], "explore": ["value", "awards", "abcm"]}
HOME_TBRPC = ["abcm", "stormwater", "shorelines", "summit", "awards", "newsletters"]
NEXT_ABCM = next((e for e in UPCOMING if e["title"].startswith("Agency on Bay")), None)


def tbrpc_links(keys):
    return '<ul class="tb-links">' + "".join(
        f'<li><a href="{u}">{esc(t)}</a><p>{esc(d)}</p></li>' for t, u, d in (TBRPC_LINKS[k] for k in keys)) + "</ul>"


def tbrpc_band(keys, hid="tb-h"):
    nxt = (f'<p class="tb-next">Next Agency on Bay and Coastal Management meeting: <a href="{NEXT_ABCM["page"]}">{NEXT_ABCM["dt"]:%A}, {nice_date(NEXT_ABCM["dt"])}</a></p>'
           if NEXT_ABCM else "")
    return f"""
<section class="tb-band" aria-labelledby="{hid}">
  <div class="wrap tb-grid">
    <div class="tb-intro">
      <a class="tb-logo" href="https://tbrpc.org/"><img src="assets/tbrpc-logo.png" width="320" height="56" alt="Tampa Bay Regional Planning Council"></a>
      <div class="tb-text">
        <h2 id="{hid}">Get Involved with the Council</h2>
        <p>Bay Soundings is published by the Tampa Bay Regional Planning Council. Its committees, campaigns and events are open to residents. <a href="about.html#tbrpc">Learn more about Bay Soundings and the Council</a></p>
        {nxt}
      </div>
    </div>
    {tbrpc_links(keys)}
  </div>
</section>"""


def page_simple(slug, title, lede, body, current="", wide=False, lede_html=""):
    return head(f"{title} | Bay Soundings", lede, current or slug) + f"""
<main id="main">
  <article class="story page-{slug}">
    <header class="story-head {"wrap" if wide else "wrap-narrow"}"><h1>{esc(title)}</h1><p class="story-dek">{lede_html or esc(lede)}</p></header>
    <div class="story-body {"wrap" if wide else "wrap-narrow"}">{body}</div>
  </article>
</main>""" + footer()


PAGES = {p["slug"]: p["content"] for p in json.loads((CONTENT / "pages.json").read_text())}
EDITOR = '<a href="mailto:editor@baysoundings.com">editor@baysoundings.com</a>'
ALANA = 'Alana Todd, Principal Environmental Planner, <a href="mailto:alana@tbrpc.org">alana@tbrpc.org</a>, 727-570-5151 ext. 40'


def page_about():
    body = f"""
<p>Explore Tampa Bay's waterworld and watershed with Bay Soundings, an online news journal covering Florida's largest open-water estuary. Bay Soundings chronicles the news and issues affecting the bay, while profiling the people, places and creatures that make it so compelling.</p>
<h2>Letters to the Editor</h2>
<p>We welcome letters to the editor on topics covered in Bay Soundings, as well as articles or story ideas on issues affecting Tampa Bay and the region's natural resources. Send letters to {EDITOR}.</p>
<h2>Submit News and Events</h2>
<p>Bay Soundings welcomes news from community organizations working on Tampa Bay, and our <a href="events.html">calendar</a> highlights upcoming bay-related events and activities. Send news to {EDITOR}.</p>
<h2>Reprinting Stories</h2>
<p>Bay Soundings stories may be reprinted in other publications free of charge. Reprints must carry this credit: "Reprinted with permission from Bay Soundings." Photos may not be reprinted without express written permission.</p>
<h2 id="tbrpc">Published by the Tampa Bay Regional Planning Council (TBRPC)</h2>
<p>Bay Soundings is an independent publication of the <a href="https://tbrpc.org/">Tampa Bay Regional Planning Council</a> (TBRPC) that aims for complete and objective reporting on the challenges, programs and successes involving the Tampa Bay estuary, its watershed and the region's natural resources. It replaced the State of Tampa Bay Report, which TBRPC published each year until 2002.</p>
<p>TBRPC's <a href="{TBRPC_LINKS["abcm"][1]}">Agency on Bay and Coastal Management</a> (ABCM) is its natural resources committee: a forum for open discussion of issues facing the Tampa Bay estuary and a voice for the protection, restoration and wise use of the bay. Instituted in 1985, it is recognized for its part in establishing the statewide Surface Water Improvement and Management (SWIM) Program and the National Estuary Programs for Tampa Bay and Sarasota Bay.</p>
<h2>Get Involved with the Council</h2>
{tbrpc_links(HOME_TBRPC)}
<h2>Contact</h2>
<p>Bay Soundings, c/o <a href="https://tbrpc.org/">Tampa Bay Regional Planning Council</a> (TBRPC)<br>4000 Gateway Centre Blvd., Suite 100<br>Pinellas Park, FL 33782</p>
<p>{ALANA}</p>"""
    return page_simple("about", "About Bay Soundings", "Tampa Bay's environmental news, from the Tampa Bay Regional Planning Council.", body, "about",
                       lede_html='Tampa Bay&#x27;s environmental news, from the <a href="https://tbrpc.org/">Tampa Bay Regional Planning Council</a> (TBRPC).')


def page_sponsors():
    sponsors = [("Tampa Bay Regional Planning Council", "https://tbrpc.org/", "assets/tbrpc-logo.png", 600, 105),
                ("Tampa Bay Estuary Program", "https://tbep.org/", "assets/tbep-logo.png", 1213, 232),
                ("Florida Department of Transportation, District Seven", "https://www.fdot.gov/info/moredot/districts/dist7.shtm", "assets/fdot-logo.webp", 1125, 496)]
    cards = "".join(f'''<li><a href="{u}"><span class="sp-logo">{f'<img src="{src}" width="{w}" height="{h}" alt="" loading="lazy">' if w else ""}</span>
      <span class="sp-name">{n}</span></a></li>''' for n, u, src, w, h in sponsors)
    body = ("<p>Thank you to these sponsors for making Bay Soundings possible, with our deepest appreciation for your commitment to celebrating and preserving Florida's largest open-water estuary.</p>"
            f'<ul class="sponsor-grid">{cards}</ul>'
            f"<h2>Become a Sponsor</h2><p>For information on sponsoring Bay Soundings, contact {ALANA}.</p>")
    return page_simple("sponsors", "Our Sponsors", "The organizations that make Bay Soundings possible.", body, wide=True)


def page_glossary():
    terms = re.findall(r'<dt[^>]*>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>', PAGES["glossary"], re.S)
    by_letter = {}
    for t, d in terms:
        by_letter.setdefault(html.unescape(t).strip()[0].upper(), []).append((t.strip(), d.strip()))
    nav = '<nav class="letter-nav" aria-label="Letters">' + "".join(f'<a href="#letter-{k.lower()}">{k}</a>' for k in by_letter) + "</nav>"
    body = nav + "".join(f'<h2 id="letter-{k.lower()}">{k}</h2><dl class="glossary">' + "".join(f"<dt>{t}</dt><dd>{d}</dd>" for t, d in v) + "</dl>"
                         for k, v in by_letter.items())
    return page_simple("glossary", "Glossary", "Definitions of terms used in Bay Soundings stories.", body)


def page_archive():
    years = re.findall(r"<h3[^>]*>(.*?)</h3>(.*?)(?=<h3|$)", PAGES["legacy-archives-2"], re.S)
    body = ("<p>Issues of Bay Soundings from 2002 to 2013. Each opens on the current Bay Soundings website.</p>"
            + "".join(f'<h2>{esc(html.unescape(y))}</h2><ul class="issue-list">'
                      + "".join(f'<li><a href="{u}">{esc(html.unescape(n))}</a></li>' for u, n in re.findall(r'<a [^>]*href="([^"]+)"[^>]*>([^<]+)</a>', block))
                      + "</ul>" for y, block in years))
    return page_simple("archive", "Print Archive", "Past issues of Bay Soundings, by year.", body)


def page_subscribe():
    return head("Subscribe | Bay Soundings", "Get Bay Soundings stories by email.", "subscribe") + f"""
<main id="main">
  <article class="story">
    <header class="story-head wrap-narrow">
      <h1>Stay Up to Date with Tampa Bay's Environmental News</h1>
      <p class="story-dek">Bay Soundings stories are published weekly, and each month subscribers receive an email newsletter with links to the latest stories.</p>
    </header>
    <div class="story-body wrap-narrow">
      <p>Thank you to our loyal readers. Stay connected with the people, creatures and issues that affect Tampa Bay: join the email list below or follow us on <a href="https://www.facebook.com/BaySoundings/">Facebook</a>.</p>
    </div>
  </article>
  {subscribe_band()}
</main>""" + footer()


def page_404():
    doc = page_simple("404", "Page Not Found", "The page you requested could not be found. It may have moved.",
                      f'<p><a href="stories.html">Search all stories</a> or browse by topic:</p><ul>'
                      + "".join(f'<li><a href="section-{k}.html">{v["name"]}</a></li>' for k, v in SECTIONS.items()) + "</ul>")
    # GitHub Pages serves this at any missing path, so relative links need the site root
    return doc.replace("<head>", '<head>\n<base href="/bay-soundings/">', 1)


# --- Pages ---------------------------------------------------------------------
def page_home():
    lead, latest = STORIES[0], STORIES[1:4]
    used = {s["id"] for s in [lead, *latest]}  # no story appears twice on the homepage
    # Make a Difference picks first: it is the band with the fewest candidates
    mad = [s for s in STORIES if s["make_a_difference"] and s["id"] not in used][:3]
    used.update(s["id"] for s in mad)
    by_sec = {k: [s for s in STORIES if s["section"] == k and s["id"] not in used] for k in SECTIONS}
    for items in by_sec.values():
        used.update(s["id"] for s in items[:3])
    rest = [s for s in STORIES if s["id"] not in used]
    evs = UPCOMING[:3]
    sec_html = []
    for k, v in SECTIONS.items():
        items = by_sec[k]
        if not items:
            continue
        top = items[0]
        sec_html.append(f"""
<article class="section-tile">
  <h3><a href="section-{k}.html">{v["name"]}</a></h3>
  <p class="section-blurb">{esc(v["blurb"])}</p>
  <a class="tile-media" href="{top["url"]}" tabindex="-1" aria-hidden="true">{img(top, "medium", sizes="(min-width: 900px) 30vw, 100vw")}</a>
  <ul class="headlines">{"".join(headline_item(s) for s in items[:3])}</ul>
</article>""")
    lead_img = lead["image"] or {}
    return head("Bay Soundings: Tampa Bay's environmental news", "Science and nature news from Florida's largest open-water estuary.", "home", image=(lead["image"] or {}).get("large")) + f"""
<main id="main">
  <section class="chart-masthead" aria-labelledby="lead-h">
    {chart_svg(seed=11)}
    <div class="wrap lead">
      <div class="lead-text">
        {label(lead)}
        <h1 id="lead-h" class="lead-title"><a href="{lead["url"]}">{esc(lead["title"])}</a></h1>
        <p class="lead-dek">{esc(lead["dek"])}</p>
        <p class="meta"><time datetime="{lead["date"][:10]}">{nice_date(lead["dt"])}</time> <span>By {esc(lead["byline"])}</span> <span>{lead["minutes"]} min read</span></p>
      </div>
      <figure class="lead-figure">
        <a href="{lead["url"]}" tabindex="-1" aria-hidden="true">{img(lead, "large", "lead-img", sizes="(min-width: 900px) 55vw, 100vw", eager=True)}</a>
        {f'<figcaption>{esc(lead_img.get("caption"))}</figcaption>' if lead_img.get("caption") else ""}
      </figure>
    </div>
  </section>

  <section class="wrap block" aria-labelledby="latest-h">
    <div class="block-head"><h2 id="latest-h">Latest Stories</h2><a href="stories.html">All Stories</a></div>
    <div class="grid-3">{"".join(card(s) for s in latest)}</div>
  </section>

  <section class="wrap block" aria-labelledby="sections-h">
    <div class="block-head"><h2 id="sections-h">Topics</h2></div>
    <div class="section-grid">{"".join(sec_html)}</div>
  </section>

  <section class="shoal block-band" aria-labelledby="mad-h">
    <div class="wrap">
      <div class="block-head"><h2 id="mad-h">Make a Difference</h2><p>Steps residents can take at home and in their neighborhoods.</p></div>
      <div class="grid-4">{"".join(card(s, dek=False, sizes="(min-width: 900px) 25vw, 50vw") for s in mad)}
        <aside class="invite" aria-labelledby="invite-h">
          <div class="invite-media" aria-hidden="true">{chart_svg(seed=5, w=600, h=400, cx=360, cy=210, levels=7, rmax=260, soundings=9, channel=True, cls="mini-chart")}</div>
          <h3 id="invite-h">Share Your Project</h3>
          <p>Bay Soundings welcomes story ideas about community cleanups, plantings, citizen science and school projects.</p>
          <a class="btn btn-quiet" href="mailto:editor@baysoundings.com?subject=Make%20a%20difference%3A%20our%20project">Contact the Editor</a>
        </aside>
      </div>
    </div>
  </section>

  <section class="wrap block events-block" aria-labelledby="events-h">
    <div class="block-head"><h2 id="events-h">Upcoming Events</h2><a href="events.html">All Events</a></div>
    <ol class="event-list">{"".join(event_item(e) for e in evs)}</ol>
    <p class="aside-note">To submit an event for the calendar, <a href="mailto:editor@baysoundings.com?subject=Event%20for%20Bay%20Soundings">email the editor</a>.</p>
  </section>

  {tbrpc_band(HOME_TBRPC)}
  <section class="wrap block" aria-labelledby="more-h">
    <div class="block-head"><h2 id="more-h">More Stories</h2></div>
    <ul class="story-list">{"".join(list_item(s) for s in rest[:8])}</ul>
    <p><a class="btn btn-quiet" href="stories.html">Browse All Stories</a></p>
  </section>
  {subscribe_band()}
</main>""" + footer()


def list_item(s, h="h3"):
    return f"""
<li class="list-item" data-section="{s["section"]}" data-topics="{esc("|".join(s["topics"]))}" data-search="{esc(" ".join([s["title"], s["dek"], s["byline"], *s["topics"], *s["categories"]]).lower())}">
  <a class="list-media" href="{s["url"]}" tabindex="-1" aria-hidden="true">{img(s, "medium", sizes="200px")}</a>
  <div>
    {label(s)}
    <{h}><a href="{s["url"]}">{esc(s["title"])}</a></{h}>
    <p class="card-dek">{esc(s["dek"])}</p>
    <p class="meta"><time datetime="{s["date"][:10]}">{nice_date(s["dt"])}</time></p>
  </div>
</li>"""


MARGINS = json.loads((CONTENT / "image_margins.json").read_text()) if (CONTENT / "image_margins.json").exists() else {}


def trim(tag, im):
    """Crops the blank margins a graphic was saved with (measured by content/trim_images.py), keeping a little air.
    The image sits in a box with hidden overflow, sized to its content and shifted so the margins fall outside."""
    m = MARGINS.get(im.get("full"), ())
    if len(m) != 4:
        return tag
    t, r, b, l = (max(x - .03, 0) for x in m)
    if (t + b < .06 and l + r < .06) or t + b > .8 or l + r > .8:
        return tag
    w, h = im.get("width") or 4, im.get("height") or 3
    cw, ch = 1 - l - r, 1 - t - b
    # percentage margins are of the box width, the image is 1/cw times as wide as the box
    pos = f"width: {100 / cw:.2f}%; max-width: none; max-height: none; margin: -{100 * t * h / (w * cw):.2f}% 0 0 -{100 * l / cw:.2f}%"
    box = (f'<span class="trim" style="aspect-ratio: {round(w * cw)} / {round(h * ch)}; max-width: {round(w * cw)}px">'
           + tag.replace("<img ", f'<img style="{pos}" ', 1) + "</span>")
    # a small graphic would leave the column half empty, so it sits centered on a tinted panel
    return f'<span class="trim-panel">{box}</span>' if w * cw < 560 else box


assert trim("<img >", {}) == "<img >"


def story_aside(s):
    """Beside the story text: its topic, the latest stories, the next event and a subscribe prompt."""
    k, v = s["section"], SECTIONS[s["section"]]
    latest = [x for x in STORIES if x["id"] != s["id"]][:3]
    e = UPCOMING[0] if UPCOMING else None
    ev = (f'''<div><p class="mega-label">Next Event</p><div class="as-event event-{HOSTS[e["host"]]}">
      <p class="event-date" aria-hidden="true"><span class="m">{e["dt"]:%b}</span><span class="d">{e["dt"].day}</span></p>
      <div><a href="{e["page"]}">{esc(e["title"])}</a><p class="meta">{e["dt"]:%A}, {nice_date(e["dt"])}</p></div></div></div>''') if e else ""
    return f'''<aside class="story-aside" aria-label="More from Bay Soundings">
    <a class="as-topic" href="section-{k}.html"><img src="assets/topic-{k}.svg" width="1600" height="720" alt="" loading="lazy">
      <span class="mega-label">Topic</span><span class="t-name">{v["name"]}</span><span class="t-blurb">{esc(v["blurb"])}</span></a>
    <div><p class="mega-label">Latest Stories</p><ul class="as-list">{"".join(headline_item(x) for x in latest)}</ul></div>
    {ev}
    <div class="as-sub"><p class="t-name">Subscribe to Bay Soundings</p><p class="t-blurb">A monthly newsletter with links to the latest stories.</p>
      <a class="btn btn-buoy" href="subscribe.html">Subscribe</a></div>
  </aside>'''


def page_story(s):
    related = [r for r in STORIES if r["section"] == s["section"] and r["id"] != s["id"]][:3]
    if len(related) < 3:
        related += [r for r in STORIES if r["id"] != s["id"] and r not in related][: 3 - len(related)]
    im = s["image"] or {}
    credit = f'"{s["title"]}" by {s["byline"]}. Reprinted with permission from Bay Soundings, baysoundings.com.'
    return head(f'{s["title"]} | Bay Soundings', s["dek"], s["section"], (s["image"] or {}).get("large")) + f"""
<main id="main">
  <div class="wrap story-grid">
  <article class="story">
    <header class="story-head wrap-narrow">
      {label(s)}
      <h1>{esc(s["title"])}</h1>
      {"" if s["dek_is_lede"] else f'<p class="story-dek">{esc(s["dek"])}</p>'}
      <div class="byline-row">
        <p class="meta"><time datetime="{s["date"][:10]}">{nice_date(s["dt"])}</time> <span>By {esc(s["byline"])}</span> <span>{s["minutes"]} min read</span></p>
        <div class="story-actions">
          <button class="btn btn-quiet" type="button" data-share>Share</button>
          <a class="btn btn-quiet" href="#republish">Republish</a>
        </div>
      </div>
    </header>
    {f'''<figure class="story-hero wrap-narrow">{trim(img(s, "full", sizes="(min-width: 960px) 880px, 100vw", eager=True), im)}
      {f"<figcaption>{esc(im.get('caption'))}</figcaption>" if im.get("caption") else ""}</figure>''' if im else ""}
    <div class="story-body wrap-narrow">
      {s["body"]}
    </div>
    <footer class="story-foot wrap-narrow">
      <p class="topics">Filed under {", ".join(f'<a href="section-{s["section"]}.html">{esc(t)}</a>' for t in s["categories"] if t != "Uncategorized")}</p>
      <section class="republish" id="republish" aria-labelledby="rep-h">
        <h2 id="rep-h">Republish This Story</h2>
        <p>Newsletters and other publications may reprint Bay Soundings stories free of charge with this credit. Photos require separate written permission.</p>
        <p class="credit" id="credit-text">{esc(credit)}</p>
        <button class="btn btn-quiet" type="button" data-copy="credit-text">Copy Credit Line</button>
        <p class="form-status" role="status" aria-live="polite"></p>
      </section>
      <p class="letters">To comment on this story, <a href="mailto:editor@baysoundings.com?subject=Letter%3A%20{esc(s["title"])}">submit a letter to the editor</a>.</p>
    </footer>
  </article>
  {story_aside(s)}
  </div>
  <section class="wrap block" aria-labelledby="related-h">
    <div class="block-head"><h2 id="related-h">More from {SECTIONS[s["section"]]["name"]}</h2><a href="section-{s["section"]}.html">All {SECTIONS[s["section"]]["name"]} Stories</a></div>
    <div class="grid-3">{"".join(card(r, dek=False) for r in related)}</div>
  </section>
  {tbrpc_band(SECTION_TBRPC[s["section"]])}
  {subscribe_band()}
</main>""" + footer(s["dt"])


def page_section(key):
    v = SECTIONS[key]
    items = [s for s in STORIES if s["section"] == key]
    # a story counts toward a section's chips if any of its topics match
    chips = [c for c in SUBTOPIC[key] if any(c in s["topics"] for s in STORIES)]
    pool = [s for s in STORIES if s["section"] == key or set(s["topics"]) & set(v["cats"])]
    lead = items[0] if items else pool[0]
    others = [s for s in pool if s is not lead]
    return head(f'{v["name"]} | Bay Soundings', v["blurb"], key) + f"""
<main id="main">
  <section class="chart-masthead section-masthead" aria-labelledby="sec-h">
    {masthead_svg(key)}
    <div class="wrap section-intro">
      <h1 id="sec-h">{v["name"]}</h1>
      <p>{esc(v["blurb"])}</p>
    </div>
  </section>
  <section class="wrap block section-lead" aria-label="Top story">
    {card(lead, "large", h="h2", sizes="(min-width: 900px) 60vw, 100vw")}
  </section>
  <section class="wrap block" aria-labelledby="all-h">
    <div class="block-head"><h2 id="all-h">All {v["name"]} Stories</h2></div>
    <div class="chips" role="group" aria-label="Filter by topic">
      <button type="button" class="chip" aria-pressed="true" data-topic="">All</button>
      {"".join(f'<button type="button" class="chip" aria-pressed="false" data-topic="{esc(c)}">{esc(c.replace(" & ", " and "))}</button>' for c in chips)}
    </div>
    <ul class="story-list" data-filter-list>{"".join(list_item(s) for s in others)}</ul>
    <p class="empty" hidden>No stories match that topic yet. <button type="button" class="linkish" data-reset>Show All {v["name"]} Stories</button></p>
  </section>
  {tbrpc_band(SECTION_TBRPC[key])}
  {subscribe_band()}
</main>""" + footer()


def page_stories():
    return head("All Stories | Bay Soundings", "Search every Bay Soundings story.", "stories") + f"""
<main id="main">
  <section class="wrap block search-page" aria-labelledby="search-h">
    <h1 id="search-h">All Stories</h1>
    <form class="search-form" role="search" aria-label="Stories" onsubmit="return false">
      <label for="q">Search stories</label>
      <input id="q" type="search" placeholder="Try PFAS, drought or Crescent Lake" autocomplete="off">
      <label for="sec">Topic</label>
      <select id="sec">
        <option value="">All topics</option>
        {"".join(f'<option value="{k}">{v["name"]}</option>' for k, v in SECTIONS.items())}
      </select>
    </form>
    <p class="result-count" role="status" aria-live="polite"></p>
    <ul class="story-list" data-search-list>{"".join(list_item(s, "h2") for s in STORIES)}</ul>
    <p class="empty" hidden>No stories match. Try a shorter search term or <button type="button" class="linkish" data-reset>clear the search</button>.</p>
    <p class="aside-note">This concept searches the {len(STORIES)} stories in the mockup. The finished site searches all 620 stories and the print archive.</p>
  </section>
  {subscribe_band()}
</main>""" + footer()


CIVIL = json.loads((CONTENT / "civil-rights.json").read_text())  # TBRPC's page, from 2027-web-update/content/pages.json
# TBRPC prototype links -> pages that exist (tbrpc.org links checked 2026-12-04); unlisted ones are dropped
POLICY_LINKS = {"accessibility.html": "accessibility.html", "contact.html": "https://tbrpc.org/contact/",
                "careers.html": "https://tbrpc.org/about/careers/", "staff.html": "https://tbrpc.org/about/staff-directory/"}
COORDINATOR = ("Maria Robles, Manager of Administration and Public Information, Tampa Bay Regional Planning Council. "
               "Phone: 727-570-5151 ext. 11. Email: maria@tbrpc.org. "
               "Mail: 4000 Gateway Centre Blvd., Suite 100, Pinellas Park, Florida 33782.")


def page_policy(slug, title, lede, sections, aside_h):
    def links(sec):
        ls = [(l["text"], POLICY_LINKS[l["href"]]) for l in sec.get("links", []) if l["href"] in POLICY_LINKS]
        return f'<p>{" ".join(f"<a href=\"{u}\">{esc(t)}</a>" for t, u in ls)}</p>' if ls else ""
    body = "".join(
        f'<h2>{esc(sec["heading"])}</h2>' + "".join(f"<p>{esc(x)}</p>" for x in sec["paragraphs"])
        + (f'<ul>{"".join(f"<li>{esc(b)}</li>" for b in sec["bullets"])}</ul>' if sec.get("bullets") else "")
        + links(sec) for sec in sections)
    return head(f"{title} | Bay Soundings", lede) + f"""
<main id="main">
  <article class="story">
    <header class="story-head wrap-narrow"><h1>{esc(title)}</h1><p class="story-dek">{esc(lede)}</p></header>
    <div class="story-body wrap-narrow">{body}</div>
    <footer class="story-foot wrap-narrow">
      <section class="republish" aria-labelledby="{slug}-contact"><h2 id="{slug}-contact">{aside_h}</h2><p>{esc(COORDINATOR)}</p></section>
    </footer>
  </article>
</main>""" + footer()


def page_civil_rights():
    lede = ("Bay Soundings is published by the Tampa Bay Regional Planning Council, and the Council's "
            "non-discrimination policy covers it. " + CIVIL["lede"])
    return page_policy("civil-rights", CIVIL["title"], lede, CIVIL["sections"], "Civil Rights Coordinator")


def page_accessibility():
    sections = [
        {"heading": "What We Do", "paragraphs": [], "bullets": [
            "Build every page to work with a keyboard and a screen reader, with text and colors that meet WCAG contrast levels.",
            "Check every page template with an automated accessibility test before it is published.",
            "Describe photos with text for people who cannot see them."]},
        {"heading": "Known Limitations", "paragraphs": [], "bullets": [
            "Many photos in older stories have no text description yet. We are adding them, starting with the most-read stories.",
            "Some content comes from other services, such as embedded videos and maps, and is controlled by its provider."]},
        {"heading": "Tell Us About a Problem", "paragraphs": [
            "If any part of this website is not accessible to you, contact the Council's accessibility coordinator, listed below. "
            "Tell us the page and what went wrong, and we will provide the information another way."]},
        {"heading": "Formal Complaints", "paragraphs": [
            "The Council's non-discrimination policy describes how to file a complaint."],
         "links": []},
    ]
    html_ = page_policy("accessibility", "Accessibility",
                        "Bay Soundings is committed to a website everyone can use, meeting the Web Content Accessibility "
                        "Guidelines (WCAG) 2.1 at Level AA required of state and local governments under Title II of the "
                        "Americans with Disabilities Act.", sections, "Accessibility Coordinator")
    return html_.replace("<p>The Council&#x27;s non-discrimination policy describes how to file a complaint.</p>",
                         '<p>The <a href="civil-rights.html">Council&#x27;s non-discrimination policy</a> describes how to file a complaint.</p>')


def favicon():
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="12" fill="#28687b"/>'
            '<path d="M8 40c8-6 16-6 24 0s16 6 24 0M8 28c8-6 16-6 24 0s16 6 24 0" fill="none" stroke="#dcecef" stroke-width="4" stroke-linecap="round"/></svg>')


def main():
    out = {"index.html": page_home(), "stories.html": page_stories(), "events.html": page_events(), "about.html": page_about(), "sponsors.html": page_sponsors(), "glossary.html": page_glossary(), "archive.html": page_archive(), "subscribe.html": page_subscribe(), "404.html": page_404(), "civil-rights.html": page_civil_rights(), "accessibility.html": page_accessibility()}
    for k in SECTIONS:
        out[f"section-{k}.html"] = page_section(k)
    for s in STORIES:
        out[s["url"]] = page_story(s)
    for e in ALL_EVENTS:
        out[e["page"]] = page_event(e)
        (HERE / (e["page"][:-5] + ".ics")).write_bytes(ics([e]).encode())
    for name, doc in out.items():
        (HERE / name).write_text(doc)
    (HERE / "assets" / "favicon.svg").write_text(favicon())
    for k in SECTIONS:
        (HERE / "assets" / f"topic-{k}.svg").write_text(topic_svg(k))
    (HERE / "robots.txt").write_text("User-agent: *\nDisallow: /\n")
    print(f"wrote {len(out)} pages")
    for k in SECTIONS:
        print(f"  {k:9} {sum(1 for s in STORIES if s['section'] == k)} stories")
    for f, name, host in FEEDS:
        (HERE / f).write_bytes(ics([e for e in ALL_EVENTS if host in (None, e["host"])], name).encode())


if __name__ == "__main__":
    main()
