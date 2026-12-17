# Design direction: concept 1

Status: first concept, 2026-12-09, for Alana's feedback. Built from real stories
and photos pulled from baysoundings.com on 2026-12-09.

## The idea

A *sounding* is a depth measurement on a nautical chart. The design borrows the
look of a NOAA chart of Tampa Bay:

- **One loud element:** the homepage masthead is drawn as a chart: shoal-water
  blue, depth contour lines, small italic depth soundings, and a dashed magenta
  channel with two buoys. Section and events pages reuse a quieter version.
  The contours draw in once on page load (skipped for people who turn off motion).
- **Everything else is quiet** and lets the photography lead.

## Brand

The logo is unchanged. The header uses the existing high-resolution white logo
recolored to the brand teal, because the green logo on the live site is only
328 pixels wide and looks soft on modern screens.

| Name | Hex | Use | Contrast |
|---|---|---|---|
| Brand teal | `#28687b` | Logo, links, section labels | 6.3:1 on white |
| Deep channel | `#123c48` | Headings, subscribe band | 9.8:1 on shoal |
| Shoal | `#dcecef` | Chart backgrounds, "Make a difference" band | |
| Ink | `#1c2b30` | Body text | 14.6:1 |
| Muted | `#4a5d63` | Dates, bylines | 6.9:1 |
| Chart magenta | `#a3236f` | Subscribe button, event dates, keyboard focus, Opinion label | 6.9:1 |

All text pairings pass WCAG 2.1 AA. Every concept page passes an automated axe
check (WCAG 2.1 A/AA plus best practices) with no violations.

Typefaces: **Newsreader** (made for news reading) for headlines and story text,
**Public Sans** for navigation and labels. Public Sans is also TBRPC's UI face,
which ties the journal to its publisher without copying tbrpc.org.

## Sections: 29 categories become six

| Section | Takes in |
|---|---|
| Water | Water Quality, Pollution (and Stormwater) |
| Wildlife | Fish & Wildlife, Invasive Species |
| Habitat | Habitat Protection & Restoration, Conservation & Restoration, Human Impacts |
| Climate | Climate Change |
| People | People and the Bay, Profiles/Spotlight, History, Business & Industry, Education |
| Explore | Exploring the Bay, BackBay Adventures, Things To Do, Books |

Opinion becomes a label on a story, not a section. Make a Difference becomes a
homepage band of practical stories. The old categories stay as topic filters
inside each section, so nothing is lost and old category links can redirect.

## Pages in the concept

- **Home:** lead story on the chart, latest three, the six sections with three
  headlines each, Make a Difference, upcoming events, more stories, email signup.
  No story appears twice on the page.
- **Story** (all 40 recent stories): headline, byline, reading time, large photo
  with caption, readable column, a **Republish this story** box that copies the
  reprint credit the About page asks for, a letter-to-the-editor link, and three
  related stories.
- **Section** (6): big section name on the chart, lead story, topic filters.
- **All stories:** search box and section filter.
- **Events:** list from The Events Calendar.
- **Footer:** same layout as the tbrpc.org footer, since Bay Soundings is a TBRPC
  publication: logo, contact and address, link row, Follow Bay Soundings, "A
  publication of" TBRPC, then the policy links, page editor, public records
  custodian and the Florida public-records notice.

## Photos

- Photos inside a story always fill the text column. WordPress's fixed widths,
  "medium" sizes and left/right floats from older posts are ignored.
- The photo at the top of a story is never cropped. Tall photos show whole,
  no taller than the screen.
- Cards and tiles need a fixed shape, so they crop; tall photos crop from near
  the top, where faces usually are.

## What is mocked up

There is no on-page banner (removed at Sarah's request), so the mockup parts say so themselves: the signup form answers "Concept only" when submitted, and the search page notes that it covers only the 40 recent stories.
Event links go to the live site. Photos load from baysoundings.com and are not
stored in this repository (they belong to the photographers).

## Questions for Alana

1. Does the nautical-chart idea feel right for Bay Soundings?
2. Are the six sections the right ones, and the right names?
3. Should the masthead keep the tagline "Tampa Bay's environmental news", or the
   current site title "Tampa Bay's Science and Nature News Journal"?
4. Is there a newsletter today, and which service sends it?
5. Should the print archive (the "20th book" stories, legacy archives) get its own section?
6. Would editors fill in a Byline field and a one-sentence summary for each new story?
7. Is there a sponsors section that needs a spot on the homepage?
