"""Pull public content from baysoundings.com into content/*.json for the concept.

Reads only the public WordPress REST API. Photos are NOT downloaded: Bay Soundings
photos belong to their photographers ("Photos may not be reprinted without express
written permission", About Us), so the concept loads them from baysoundings.com.

    python3 content/fetch_content.py
"""
import html
import json
import re
import urllib.request
from pathlib import Path

API = "https://baysoundings.com/wp-json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
OUT = Path(__file__).parent


def get(path):
    req = urllib.request.Request(API + path, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r)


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
    posts = get("/wp/v2/posts?per_page=40&_embed=wp:featuredmedia,author,wp:term")
    # plus recent Make a Difference stories, which get their own homepage band
    mad_id = next(c["id"] for c in get("/wp/v2/categories?slug=make-a-difference&_fields=id"))
    seen = {p["id"] for p in posts}
    posts += [p for p in get(f"/wp/v2/posts?per_page=10&categories={mad_id}&_embed=wp:featuredmedia,author,wp:term")
              if p["id"] not in seen]
    posts.sort(key=lambda p: p["date"], reverse=True)
    (OUT / "posts.json").write_text(json.dumps([slim_post(p) for p in posts], indent=1, ensure_ascii=False))

    events = get("/tribe/events/v1/events?per_page=12").get("events", [])
    (OUT / "events.json").write_text(json.dumps([{
        "title": text(e["title"]),
        "start": e["start_date"],
        "end": e["end_date"],
        "url": e["url"],
        "excerpt": text(e.get("excerpt") or e.get("description", ""))[:300],
        "venue": (e.get("venue") or {}).get("venue", "") if isinstance(e.get("venue"), dict) else "",
        "city": (e.get("venue") or {}).get("city", "") if isinstance(e.get("venue"), dict) else "",
    } for e in events], indent=1, ensure_ascii=False))

    cats = get("/wp/v2/categories?per_page=100&_fields=id,name,slug,count,parent")
    (OUT / "categories.json").write_text(json.dumps(
        [{**c, "name": html.unescape(c["name"])} for c in cats], indent=1, ensure_ascii=False))
    print(f"{len(posts)} posts, {len(events)} events, {len(cats)} categories")


if __name__ == "__main__":
    main()
