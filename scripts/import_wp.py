#!/usr/bin/env python3
"""Import content from the live WordPress site (recovery180md.com) into staging.

Pulls every page and post from the WordPress REST API and writes clean,
semantic HTML to content/body/<slug>.html. Images are downloaded to
assets/img/wp/ and links to the live domain become root-relative.

- Posts use the block editor, so their HTML is cleaned and kept as is.
- Pages are built with Elementor. The importer walks the Elementor widgets in
  order and keeps only the content (headings, text, lists, images, FAQs,
  icon boxes). Widgets it can't convert (forms, review sliders, shortcodes)
  become an HTML comment so you can rebuild them by hand.

Run by .github/workflows/import-wp.yml. Requires beautifulsoup4.
"""
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from html import escape
from urllib.parse import quote, urlparse, urlunparse

from bs4 import BeautifulSoup, Comment, NavigableString, Tag

LIVE = "https://recovery180md.com"
ROOT = Path(__file__).resolve().parent.parent
BODY = ROOT / "content" / "body"
IMG_DIR = ROOT / "assets" / "img" / "wp"
UA = "Mozilla/5.0 (compatible; Recovery180StagingImporter/1.0; +https://github.com/dannyfelici/recovery180md)"

KEEP_TAGS = {"p", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "li", "a", "strong", "b", "em", "i",
             "blockquote", "table", "thead", "tbody", "tr", "th", "td", "figure", "figcaption",
             "img", "br", "hr", "details", "summary", "sup", "sub", "code"}
KEEP_ATTRS = {"a": {"href", "target", "rel"}, "img": {"src", "alt", "width", "height"},
              "th": {"colspan", "rowspan", "scope"}, "td": {"colspan", "rowspan"}}

report = {"pages": [], "unconverted": [], "images": 0, "errors": []}


def fetch(url, binary=False, tries=5):
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
                return (data, dict(r.headers)) if binary else (data.decode("utf-8"), dict(r.headers))
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and n < tries - 1:
                time.sleep(5 * (n + 1))
                continue
            raise
        except urllib.error.URLError:
            if n < tries - 1:
                time.sleep(5 * (n + 1))
                continue
            raise


def api_all(kind):
    items, page = [], 1
    while True:
        url = f"{LIVE}/wp-json/wp/v2/{kind}?per_page=100&page={page}&status=publish&_fields=id,link,slug,title,content,date,featured_media"
        data, headers = fetch(url)
        items += json.loads(data)
        total_pages = int(headers.get("X-WP-TotalPages") or headers.get("x-wp-totalpages") or 1)
        if page >= total_pages:
            return items
        page += 1
        time.sleep(1)


def slug_for(path):
    return path.strip("/").replace("/", "-") or "home"


def local_image(src):
    """Download an image from the live site and return its staging path."""
    if not src:
        return src
    src = src.split("?")[0]
    if src.startswith("/"):
        src = LIVE + src
    if urlparse(src).netloc not in ("recovery180md.com", "www.recovery180md.com"):
        return src
    name = Path(urlparse(src).path).name
    dest = IMG_DIR / name
    if not dest.exists():
        try:
            u = urlparse(src)
            data, _ = fetch(urlunparse(u._replace(path=quote(u.path))), binary=True)
            data = shrink(data, name)
            IMG_DIR.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            report["images"] += 1
            time.sleep(0.5)
        except Exception as e:  # keep going; note it in the report
            report["errors"].append(f"image {src}: {e}")
            return src
    return f"/assets/img/wp/{name}"


def shrink(data, name, max_w=1600):
    """Resize large images to max_w wide and recompress; keeps the filename."""
    try:
        from io import BytesIO
        from PIL import Image
        im = Image.open(BytesIO(data))
        if im.width <= max_w and len(data) < 300_000:
            return data
        if im.width > max_w:
            im = im.resize((max_w, round(im.height * max_w / im.width)), Image.LANCZOS)
        out = BytesIO()
        ext = name.lower().rsplit(".", 1)[-1]
        if ext in ("jpg", "jpeg"):
            im.convert("RGB").save(out, "JPEG", quality=82, optimize=True, progressive=True)
        elif ext == "png":
            im.save(out, "PNG", optimize=True)
        elif ext == "webp":
            im.save(out, "WEBP", quality=82)
        else:
            return data
        return out.getvalue() if out.tell() < len(data) else data
    except Exception:
        return data


def best_src(img):
    """Prefer the largest srcset candidate, else src (handles lazy-load attrs)."""
    srcset = img.get("srcset") or img.get("data-srcset") or ""
    if srcset:
        cands = []
        for part in srcset.split(","):
            bits = part.strip().split()
            if bits:
                w = int(bits[1][:-1]) if len(bits) > 1 and bits[1].endswith("w") else 0
                cands.append((w, bits[0]))
        if cands:
            return max(cands)[1]
    return img.get("data-src") or img.get("data-lazy-src") or img.get("src") or ""


def clean(fragment):
    """Reduce an HTML fragment to semantic tags with minimal attributes."""
    soup = BeautifulSoup(fragment, "html.parser")
    for c in soup.find_all(string=lambda s: isinstance(s, Comment)):
        c.extract()
    for t in soup.find_all(["script", "style", "noscript", "svg", "form", "iframe", "button", "input", "select", "textarea"]):
        t.decompose()
    for h1 in soup.find_all("h1"):
        h1.name = "h2"
    for img in soup.find_all("img"):
        img["src"] = local_image(best_src(img))
        img["alt"] = img.get("alt", "")
    for tag in list(soup.find_all(True)):
        if tag.name not in KEEP_TAGS:
            tag.unwrap()
            continue
        allowed = KEEP_ATTRS.get(tag.name, set())
        for attr in list(tag.attrs):
            if attr not in allowed:
                del tag[attr]
        if tag.name == "a" and tag.get("href"):
            href = tag["href"]
            for host in ("https://recovery180md.com", "http://recovery180md.com", "https://www.recovery180md.com"):
                if href.startswith(host):
                    href = href[len(host):] or "/"
            if href.startswith("/") and not href.startswith("//"):
                path, _, frag = href.partition("#")
                if not path.endswith("/") and "." not in path.rsplit("/", 1)[-1]:
                    path += "/"
                href = path + (f"#{frag}" if frag else "")
                tag.attrs.pop("target", None)
                tag.attrs.pop("rel", None)
            tag["href"] = href
    for img in soup.find_all("img"):
        img["loading"] = "lazy"
    # drop empty paragraphs and headings
    for t in soup.find_all(["p", "h2", "h3", "h4", "li"]):
        if not t.get_text(strip=True) and not t.find("img"):
            t.decompose()
    html = str(soup)
    html = re.sub(r"\n\s*\n+", "\n", html)
    return html.strip()


def heading(level, text):
    level = max(2, min(int(level), 4))
    return f"<h{level}>{text}</h{level}>"


def elementor_to_html(rendered, path):
    soup = BeautifulSoup(rendered, "html.parser")
    widgets = soup.select(".elementor-widget")
    seen, out = set(), []
    for w in widgets:
        if any(id(p) in seen for p in w.parents):
            continue
        seen.add(id(w))
        kind = (w.get("data-widget_type") or "").split(".")[0]
        c = w.select_one(".elementor-widget-container") or w
        if kind == "heading":
            h = c.find(re.compile(r"^h[1-6]$")) or c
            text = h.get_text(" ", strip=True)
            if not text or (h.name == "h1"):
                continue  # the page H1 comes from pages.json
            out.append(heading(h.name[1] if h.name and h.name[0] == "h" else 2, escape(text)))
        elif kind in ("text-editor", "theme-post-content"):
            out.append(clean(c.decode_contents()))
        elif kind == "image":
            img = c.find("img")
            if img:
                cap = c.find("figcaption")
                tag = f'<img src="{local_image(best_src(img))}" alt="{escape(img.get("alt", ""))}" loading="lazy">'
                out.append(f"<figure>{tag}<figcaption>{escape(cap.get_text(strip=True))}</figcaption></figure>" if cap else f"<figure>{tag}</figure>")
        elif kind == "icon-list":
            items = [li.get_text(" ", strip=True) for li in c.select("li") if li.get_text(strip=True)]
            if items:
                out.append("<ul>" + "".join(f"<li>{escape(i)}</li>" for i in items) + "</ul>")
        elif kind in ("icon-box", "image-box", "call-to-action", "flip-box"):
            title = c.select_one(".elementor-icon-box-title, .elementor-image-box-title, .elementor-cta__title, .elementor-flip-box__layer__title")
            desc = c.select_one(".elementor-icon-box-description, .elementor-image-box-description, .elementor-cta__description, .elementor-flip-box__layer__description")
            img = c.select_one(".elementor-image-box-img img, .elementor-icon-box-icon img, img")
            if img:  # photo card (e.g. staff headshots): keep image, title, and text together
                parts = [f'<img src="{local_image(best_src(img))}" alt="{escape(img.get("alt", "") or (title.get_text(" ", strip=True) if title else ""))}" loading="lazy">']
                if title:
                    parts.append(f"<h3>{escape(title.get_text(' ', strip=True))}</h3>")
                if desc and desc.get_text(strip=True):
                    parts.append(f"<p>{escape(desc.get_text(' ', strip=True))}</p>")
                out.append('<div class="card-item">' + "".join(parts) + "</div>")
                continue
            if title:
                out.append(heading(3, escape(title.get_text(" ", strip=True))))
            if desc and desc.get_text(strip=True):
                out.append(f"<p>{escape(desc.get_text(' ', strip=True))}</p>")
        elif kind in ("accordion", "toggle", "nested-accordion", "n-accordion"):
            titles = c.select(".elementor-tab-title, .e-n-accordion-item-title-text, summary")
            bodies = c.select(".elementor-tab-content, .e-n-accordion-item > div[role=region], .e-con")
            if titles and len(titles) == len(bodies):
                for t, b in zip(titles, bodies):
                    out.append(f"<details><summary>{t.get_text(' ', strip=True)}</summary>{clean(b.decode_contents())}</details>")
            else:
                for item in c.select("details, .elementor-accordion-item, .elementor-toggle-item"):
                    t = item.select_one("summary, .elementor-tab-title")
                    b = item.select_one(".elementor-tab-content") or item
                    if t:
                        out.append(f"<details><summary>{t.get_text(' ', strip=True)}</summary>{clean(b.decode_contents()).replace(t.get_text(' ', strip=True), '', 1)}</details>")
        elif kind == "testimonial":
            q = c.select_one(".elementor-testimonial-content")
            n = c.select_one(".elementor-testimonial-name")
            if q:
                out.append(f"<blockquote><p>{q.get_text(' ', strip=True)}</p>" + (f"<p>— {n.get_text(' ', strip=True)}</p>" if n else "") + "</blockquote>")
        elif kind == "shortcode" and c.get_text(" ", strip=True).startswith("Take The Next Step"):
            continue  # site-wide CTA block; the staging template has its own
        elif kind in ("button", "spacer", "divider", "google_maps", "html", "menu-anchor", "icon", "social-icons", "nav-menu", "theme-site-logo", "breadcrumbs"):
            continue  # layout or CTA chrome; the staging template supplies its own
        else:
            label = kind or "unknown"
            text = c.get_text(" ", strip=True)[:160]
            out.append(f"<!-- TODO rebuild Elementor widget: {label} | {text} -->")
            report["unconverted"].append({"page": path, "widget": label, "text": text})
    # wrap runs of consecutive photo cards in a grid
    grouped, run = [], []
    for x in out:
        if x and x.startswith('<div class="card-item">'):
            run.append(x)
            continue
        if run:
            grouped.append('<div class="card-grid">\n' + "\n".join(run) + "\n</div>")
            run = []
        grouped.append(x)
    if run:
        grouped.append('<div class="card-grid">\n' + "\n".join(run) + "\n</div>")
    return "\n".join(x for x in grouped if x)


def main():
    BODY.mkdir(parents=True, exist_ok=True)
    pages_json = ROOT / "content" / "pages.json"
    meta = json.loads(pages_json.read_text())
    by_path = {m["p"]: m for m in meta}

    for kind in ("pages", "posts"):
        for item in api_all(kind):
            path = urlparse(item["link"]).path
            if not path.endswith("/"):
                path += "/"
            rendered = item["content"]["rendered"]
            try:
                if kind == "pages" and "elementor" in rendered:
                    html = elementor_to_html(rendered, path)
                else:
                    html = clean(rendered)
            except Exception as e:
                report["errors"].append(f"{path}: {e}")
                continue
            if path == "/":
                (BODY / "home.html").write_text(html + "\n")  # reference only; the homepage uses the new design
            else:
                (BODY / f"{slug_for(path)}.html").write_text(html + "\n")
            entry = by_path.get(path)
            if entry is None:
                entry = {"p": path, "t": BeautifulSoup(item["title"]["rendered"], "html.parser").get_text(), "m": "", "h1": "", "dt": ""}
                meta.append(entry)
                by_path[path] = entry
            if kind == "posts":
                entry["dt"] = entry.get("dt") or item["date"][:10]
                if item.get("featured_media"):
                    try:
                        m, _ = fetch(f"{LIVE}/wp-json/wp/v2/media/{item['featured_media']}?_fields=source_url,alt_text")
                        m = json.loads(m)
                        entry["img"] = local_image(m.get("source_url"))
                        entry["img_alt"] = m.get("alt_text", "")
                    except Exception as e:
                        report["errors"].append(f"featured image {path}: {e}")
            report["pages"].append({"path": path, "type": kind[:-1], "chars": len(html)})
            time.sleep(0.5)

    pages_json.write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n")
    (ROOT / "content" / "import-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n")
    print(f"Imported {len(report['pages'])} items, {report['images']} images, "
          f"{len(report['unconverted'])} widgets to rebuild, {len(report['errors'])} errors")


if __name__ == "__main__":
    main()
