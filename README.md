# Recovery 180 — staging site

Staging rebuild of [recovery180md.com](https://recovery180md.com). Static HTML/CSS, no framework, no tracking.

Hosted on Cloudflare Workers (static assets). Every page carries `noindex, nofollow` (in the HTML and as an `X-Robots-Tag` header from `_headers`), `robots.txt` blocks all crawlers, and each page's canonical points to the live URL, so staging can't compete with the live site in search.

## Structure

| Path | What it is |
|---|---|
| `templates/home.html` | Homepage body (the new design) |
| `content/pages.json` | Every URL on the live site: path, title tag, meta description, H1, publish date |
| `content/body/<slug>.html` | Migrated body content for one page (empty until you add it) |
| `assets/css/site.css` | All styles |
| `build.py` | Generates `dist/<path>/index.html` for every URL in `pages.json` |
| `wrangler.jsonc` | Cloudflare Workers config |
| `_headers` | Cloudflare response headers (staging `noindex`) |

URLs match the live site 1:1, so no redirects are needed at launch.

## Import content from the live site

`scripts/import_wp.py` pulls every page and post from the WordPress REST API on recovery180md.com and writes clean HTML to `content/body/`, downloads images to `assets/img/wp/`, and writes `content/import-report.json` listing anything it couldn't convert. It runs in GitHub Actions (**Actions › Import content from live WordPress › Run workflow**) and commits the result. Re-running it overwrites `content/body/`, so make manual edits only after the final import.

## Migrate a page by hand

1. Copy the page's body content into `content/body/<slug>.html`. The slug is the URL path with `/` replaced by `-`. For example, `/locations/baltimore/` becomes `locations-baltimore.html`. The page's own staging URL shows its slug.
2. Write the body as plain HTML: `<h2>`, `<p>`, `<ul>`. The page title (H1) comes from `pages.json`, so don't repeat it.
3. Run `python3 build.py` and commit.

To change a title tag, meta description, or H1, edit `content/pages.json` and rebuild.

## Build and deploy

Cloudflare Workers (static assets) builds and deploys the site on every push to `main`:

- Build command: `python3 build.py`
- Deploy command: `npx wrangler deploy` (reads `wrangler.jsonc`, which serves `dist/`)

To preview locally: `python3 build.py && cd dist && python3 -m http.server`.

## Structured data

`build.py` adds JSON-LD to every page: the organization (MedicalOrganization) and website, breadcrumbs, a MedicalClinic for each home (`SCHEMA_LOCATIONS`), BlogPosting on posts, MedicalWebPage on treatment pages, and FAQPage wherever a page has question-and-answer toggles. URLs in the markup already use the live domain. Keep each home's name, address, and phone in `SCHEMA_LOCATIONS` matching its Google Business Profile.

## Before launch

Build with `SITE_URL=https://recovery180md.com` (or change its default in `build.py`) so share previews point at the live domain. Remove the staging protections: the `noindex` meta tag and staging bar in `build.py`, the `X-Robots-Tag` line in `_headers`, and the `Disallow: /` line in `robots.txt`.

## Not migrated

Category archives (`/blog/category/...`) and author archives (`/blog/author/...`) are left out on purpose. Redirect them to `/blogs/` at launch.

## Image credit

The homepage hero is "Baltimore's Inner Harbor" by Aaron Burden, used under the Unsplash License.
