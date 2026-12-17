# baysoundings.com: security and update audit

Status: first pass, 2026-12-09. Done from outside the site only (public pages,
response headers, the public WordPress REST API). Nothing was logged into and
nothing was changed. The host's bot check and firewall were respected, so the
login page and XML-RPC were not tested.

## The "doesn't support a secure connection" warning

HTTPS itself is healthy as of 2026-12-09:

| Check | Result |
|---|---|
| Certificate | Let's Encrypt, covers `baysoundings.com` and `*.baysoundings.com` |
| Issued / expires | 2026-11-27 / 2027-02-25 |
| Chain | Complete: YR2 → ISRG Root YR → ISRG Root X1. Verifies. |
| `https://www.baysoundings.com` | 301 to `https://baysoundings.com/` (WordPress redirect) |
| Mixed content on the homepage | None. The site sends `Content-Security-Policy: upgrade-insecure-requests`. |
| `Strict-Transport-Security` (HSTS) | **Missing** |
| Plain `http://` → `https://` redirect | Could not be tested from the audit sandbox. Check it in a browser. |

Likely causes of the warning, in order:

1. The screenshot predates the 2026-11-27 renewal, and the old certificate had expired.
2. A visit to an `http://` address that is not redirected at the server, with no
   HSTS header telling the browser to always use HTTPS. Edge then shows that warning.
3. The visitor's network resolves the domain differently (for example an IPv6
   record pointing at a server without the certificate). DNS could not be checked
   from the sandbox.

Need from staff: the exact address that was in the address bar, and the date.

### Update 2026-12-17: the admin page does not answer over HTTPS

The warning appears when opening the dashboard. `https://baysoundings.com/wp-admin/`
gave no response at all on two tries (30 and 40 seconds, zero bytes), while the
homepage, `/wp-login.php` and `/wp-admin` (no trailing slash) answered within a
second in the same run. It answered normally on 2026-12-09. Edge tries HTTPS
first, gets nothing, falls back to `http://`, and shows the warning; that is why
the login address carries `redirect_to=http://baysoundings.com/wp-admin/`.

Later checks that day were rate-limited by the host (429), so this needs
confirming from the server side.

- **Until fixed:** log in at `https://baysoundings.com/wp-login.php`, typed
  exactly. Don't log in from the warning page: on `http://` the password is
  sent unencrypted.
- **Ask the host** why `/wp-admin/` hangs over HTTPS (PHP and server error
  logs around the time of a failed load). A plugin making a slow outside call
  when the admin starts up, such as a license or update check, is a common cause.
- **Then** force HTTPS (below) and add `define('FORCE_SSL_ADMIN', true);` to
  `wp-config.php`. Doing this before the hang is fixed would make the dashboard
  unreachable over both addresses.

### Fix: force HTTPS at the server

Add to the top of `.htaccess`, above `# BEGIN WordPress`:

```apache
RewriteEngine On
RewriteCond %{HTTPS} !=on
RewriteRule ^ https://baysoundings.com%{REQUEST_URI} [L,R=301]
Header always set Strict-Transport-Security "max-age=86400"
```

Start HSTS at one day. Raise it to `31536000` (one year) after a week with no
problems; a long HSTS setting is hard to undo.

## Software versions found

| Item | Installed | Notes |
|---|---|---|
| WordPress core | 7.1.5 | **7.2.0 is out** (listed on Packagist). Update after a backup. |
| Theme | Squaretype 4.0.1 (Code Supply Co., ThemeForest) with `squaretype-child` 1.0.0 | Paid theme; does not update from the dashboard without the Envato license. |
| Canvas, Sight, Powerkit, Absolute Reviews, Advanced Popups | Code Supply Co. companion plugins | Powerkit loads files at two versions (3.1.1 and 4.0.0): a half-finished update. |
| All in One SEO | 5.0.5 | |
| Contact Form 7 | 6.1.5 | |
| WPForms | REST namespace present | Second form plugin. |
| The Events Calendar + Events Calendar Pro | Pro 7.8.5 | Also Zapier and Power Automate connectors. |
| MonsterInsights (Google Analytics) | 11.3.0 | |
| Site Kit by Google | 1.191.0 | Overlaps MonsterInsights. |
| UserFeedback, OptinMonster | REST namespaces present | |
| Kirki | 6.4.1 | **Crashing the editor; see the Kirki error below.** |
| Redirection, Post Duplicator, Regenerate Thumbnails, SearchWP Live Ajax Search | present | |

Latest plugin versions could not be compared from the sandbox (wordpress.org is
blocked there). **Dashboard → Updates** in wp-admin is the definitive list.

Hosting: a cPanel account (`/home1/tbrpc/public_html`), PHP 8.5.13, per WordPress's own error email of 2026-12-06. (An earlier guess of Liquid Web, from a `liquidweb/harbor` REST namespace, was wrong: that namespace comes from a plugin library.)

## Kirki error: fix first (reported 2026-12-06)

WordPress emailed softwaregroup@tbrpc.org: a fatal error in **Kirki 6.4.1** while
opening post 29713 ("The geography of hope") in the editor.

What happens: when the editor opens a post, WordPress deletes that post's old
autosave. Kirki 6 hooks into every deletion and looks up its own database table
`wp_kirki_stages`, which **does not exist**, so the page dies. Any post with a
stale autosave can fail to open for editing, and other deletions (trashing posts,
cleaning revisions) can fail the same way.

Likely cause: Kirki updated itself from the 4.x/5.x line, the settings library
Squaretype was built on, to 6.x, which is a much larger rewrite with its own
database tables, and its table setup never ran.

Fix, in order:

1. Back up the database.
2. **Plugins → Kirki → Deactivate, then Activate.** Activation is when a plugin
   creates its tables. Then open post 29713 for editing and click Update.
3. If the error comes back, **roll Kirki back to the last 5.x release** (the
   free WP Rollback plugin, or the "Previous versions" list on Kirki's
   wordpress.org page) and **turn off auto-updates for Kirki** on the Plugins
   page. Squaretype 4.0.1 predates Kirki 6.
4. Check the Customizer (Appearance → Customize) and the homepage still look
   right, since the theme's colors and fonts are Kirki settings.

The new custom theme will not use Kirki, which removes this risk for good.
The `/wp-admin/` hang above may be related; check it again after the fix.

## Findings, highest priority first

1. **Back up first.** Files and database, before any update.
2. **Force HTTPS and add HSTS** (above).
3. **Update core, plugins and theme.** Core is a release behind; Powerkit is half-updated.
4. **Usernames are public.** `/wp-json/wp/v2/users` lists 5 accounts:
   `heather`, `alana`, `maria`, `susans`, `editor`. Delete the shared `editor`
   account if it is unused, turn on two-factor login for every administrator,
   and hide the users endpoint from logged-out visitors.
5. **Cut overlapping plugins.** Three analytics tools (Site Kit, MonsterInsights,
   UserFeedback), two form plugins (Contact Form 7, WPForms), and OptinMonster,
   Zapier/Power Automate, Post Duplicator and Regenerate Thumbnails that may not
   be needed. Each one is something to keep patched.
6. **`readme.html` and `license.txt` are public** and reveal the version. Minor; delete them.

Working well already: directory listing is off; backup, config and `.env` style
files are blocked; the login page, XML-RPC and `wp-cron.php` sit behind the
host's bot check; ModSecurity is on.

## Functional and content issues

- Homepage `<title>` is "- Bay Soundings" and its meta description is scraped
  menu text ("Featured Latest Articles view all latest articles…"). Fix in All in One SEO.
- **Bylines are typed into the story text**, in at least four formats
  (`By David Lasker`, `<em>By Vicki Parsons, originally published May 18, 2026</em>`, ...),
  and every post's WordPress author is Vicki Parsons. The new theme should have a
  Byline field.
- **39 of the 40 most recent stories have no written summary**, so WordPress uses
  the opening words. A one-sentence summary per story would improve the homepage,
  search results and social shares.
- **Photos inside stories have empty alt text** and link to the bare image file.
  That fails accessibility checks (a link with no text) and is a DOJ Title II
  web rule concern, as for tbrpc.org.
- **29 categories overlap heavily.** "Conservation & Restoration" is on almost every
  story, "Bay Soundings Picks" exists twice, and "Featured", "Home Hero" and
  "Uncategorized" are layout switches rather than topics. See
  `02-design-direction.md` for the proposed six sections.
- Events: only 5 upcoming events, all the same monthly bird walk.
