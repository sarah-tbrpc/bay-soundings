# Bay Soundings

Work on [baysoundings.com](https://baysoundings.com/), Tampa Bay's environmental
news journal, published by the Tampa Bay Regional Planning Council.

| Folder | What it is |
|---|---|
| `docs/01-audit.md` | Security and update audit of the live WordPress site, with priorities |
| `docs/02-design-direction.md` | Redesign concept: the idea, palette, type, sections, questions for review |
| `concept/` | Clickable static HTML concept, published to GitHub Pages |
| `content/` | Stories, events and categories pulled from the live site's public REST API |

## Concept

Published at <https://sarah-tbrpc.github.io/bay-soundings/> once GitHub Pages is
on for this repository (Settings → Pages → Source: GitHub Actions).

Rebuild after editing:

```bash
python3 content/fetch_content.py   # refresh stories from baysoundings.com (optional)
python3 concept/build.py           # regenerate the pages
```

Preview locally with `python3 -m http.server -d concept` and open
<http://localhost:8000>.

The concept is set to `noindex` and its `robots.txt` blocks search engines, so it
won't compete with the live site in search results.

## Next

1. Fix the priority items in `docs/01-audit.md` on the live site.
2. Revise the concept from feedback.
3. Build the custom WordPress theme in `theme/`, tested on a local copy of the site.
