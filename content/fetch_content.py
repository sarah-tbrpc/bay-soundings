"""Pull public content from baysoundings.com into content/*.json for the concept.

Reads only the public WordPress REST API. Photos are NOT downloaded: Bay Soundings
photos belong to their photographers ("Photos may not be reprinted without express
written permission", About Us), so the concept loads them from baysoundings.com.

    python3 content/fetch_content.py
"""
import html
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://baysoundings.com/wp-json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
OUT = Path(__file__).parent


def get(path, base=API):
    """GET JSON politely: the host rate-limits (429), so pause between calls and back off when told to."""
    req = urllib.request.Request(base + path, headers={"User-Agent": UA, "Accept": "application/json"})
    for attempt in range(4):
        time.sleep(5)
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 3:
                raise
            time.sleep(int(e.headers.get("Retry-After") or 0) or 60 * (attempt + 1))


def slim_event(e, host):
    venue = e.get("venue") if isinstance(e.get("venue"), dict) else {}
    return {
        "host": host,
        "title": text(e["title"]),
        "slug": e.get("slug", ""),
        "start": e["start_date"],
        "end": e["end_date"],
        "all_day": e.get("all_day", False),
        "url": e["url"],
        "website": e.get("website", ""),
        "cost": text(e.get("cost", "")),
        "excerpt": text(e.get("excerpt") or e.get("description", ""))[:300],
        "description": e.get("description", ""),
        "venue": venue.get("venue", ""),
        "city": venue.get("city", ""),
        "address": ", ".join(x for x in (venue.get(k, "") for k in ("address", "city", "stateprovince", "zip")) if x),
    }


def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def size_url(media, *names):
    sizes = (media.get("media_details") or {}).get("sizes") or {}
    for n in names:
        if n in sizes:
            return sizes[n]["source_url"]
    return media.get("source_url")


def slim_post(p):
    emb = p.get("_embedded", {})
    media = (emb.get("wp:featuredmedia") or [{}])[0] or {}
    cats = [html.unescape(t["name"]) for grp in emb.get("wp:term", []) for t in grp if t.get("taxonomy") == "category"]
    tags = [html.unescape(t["name"]) for grp in emb.get("wp:term", []) for t in grp if t.get("taxonomy") == "post_tag"]
    author = ((emb.get("author") or [{}])[0] or {}).get("name", "")
    return {
        "id": p["id"],
        "slug": p["slug"],
        "date": p["date"],
        "link": p["link"],
        "title": text(p["title"]["rendered"]),
        "excerpt": text(p["excerpt"]["rendered"]),
        "content": p["content"]["rendered"],
        "categories": cats,
        "tags": tags,
        "author": author,
        "image": {
            "large": size_url(media, "large", "full"),
            "medium": size_url(media, "medium_large", "csco-medium", "medium", "full"),
            "full": media.get("source_url"),
            "width": (media.get("media_details") or {}).get("width"),
            "height": (media.get("media_details") or {}).get("height"),
            "alt": media.get("alt_text", ""),
            "caption": text((media.get("caption") or {}).get("rendered", "")),
        } if media.get("source_url") else None,
    }


def main():
    posts = get("/wp/v2/posts?per_page=100&_embed=wp:featuredmedia,author,wp:term")
    # plus recent Make a Difference stories, which get their own homepage band
    mad_id = next(c["id"] for c in get("/wp/v2/categories?slug=make-a-difference&_fields=id"))
    seen = {p["id"] for p in posts}
    posts += [p for p in get(f"/wp/v2/posts?per_page=10&categories={mad_id}&_embed=wp:featuredmedia,author,wp:term")
              if p["id"] not in seen]
    posts.sort(key=lambda p: p["date"], reverse=True)
    (OUT / "posts.json").write_text(json.dumps([slim_post(p) for p in posts], indent=1, ensure_ascii=False))

    # a window around today; the Bay Soundings calendar also holds ~2,000 older imported events
    window = "start_date=2026-10-01&end_date=2027-06-30&per_page=50"
    events = [slim_event(e, "Bay Soundings") for e in get(f"/tribe/events/v1/events?{window}").get("events", [])]
    events += [slim_event(e, "TBRPC") for e in get(f"/tribe/events/v1/events?{window}", "https://tbrpc.org/wp-json").get("events", [])
               if not e["title"].startswith("Holiday")]
    events.sort(key=lambda e: e["start"])
    (OUT / "events.json").write_text(json.dumps(events, indent=1, ensure_ascii=False))

    pages = get("/wp/v2/pages?slug=about-us,our-sponsors,glossary,subscribe,legacy-archives-2&_fields=slug,title,content,modified")
    (OUT / "pages.json").write_text(json.dumps(
        [{"slug": p["slug"], "title": text(p["title"]["rendered"]), "modified": p["modified"], "content": p["content"]["rendered"]} for p in pages],
        indent=1, ensure_ascii=False))

    cats = get("/wp/v2/categories?per_page=100&_fields=id,name,slug,count,parent")
    (OUT / "categories.json").write_text(json.dumps(
        [{**c, "name": html.unescape(c["name"])} for c in cats], indent=1, ensure_ascii=False))
    print(f"{len(posts)} posts, {len(events)} events, {len(cats)} categories")


if __name__ == "__main__":
    main()
