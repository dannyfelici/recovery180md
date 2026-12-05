# Recovery 180 — staging site

Staging rebuild of [recovery180md.com](https://recovery180md.com). Static HTML/CSS, no framework, no tracking.

Every page carries `noindex, nofollow`, `robots.txt` blocks all crawlers, and each page's canonical points to the live URL, so staging can't compete with the live site in search.

## Structure

| Path | What it is |
|---|---|
| `templates/home.html` | Homepage body (the new design) |
| `content/pages.json` | Every URL on the live site: path, title tag, meta description, H1, publish date |
| `content/body/<slug>.html` | Migrated body content for one page (empty until you add it) |
| `assets/css/site.css` | All styles |
| `build.py` | Generates `<path>/index.html` for every URL in `pages.json` |

URLs match the live site 1:1, so no redirects are needed at launch.

## Migrate a page

1. Copy the page's body content into `content/body/<slug>.html`. The slug is the URL path with `/` replaced by `-`. For example, `/locations/baltimore/` becomes `locations-baltimore.html`. The page's own staging URL shows its slug.
2. Write the body as plain HTML: `<h2>`, `<p>`, `<ul>`. The page title (H1) comes from `pages.json`, so don't repeat it.
3. Run `python3 build.py` and commit.

To change a title tag, meta description, or H1, edit `content/pages.json` and rebuild.

## Build

```
python3 build.py              # for GitHub Pages (served at /recovery180md/)
BASE="" python3 build.py      # for a custom domain such as staging.recovery180md.com
```

## Not migrated

Category archives (`/blog/category/...`) and author archives (`/blog/author/...`) are left out on purpose. Redirect them to `/blogs/` at launch.

## Image credit

The homepage hero is "Baltimore's Inner Harbor" by Aaron Burden, used under the Unsplash License.
