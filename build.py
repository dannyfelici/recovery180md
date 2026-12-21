#!/usr/bin/env python3
"""Build the Recovery 180 staging site.

Reads content/pages.json (one entry per URL on recovery180md.com) and
templates/, and writes a static page to <path>/index.html for each URL,
so staging keeps the live site's URL structure.

    python3 build.py    # writes the site to dist/ (Cloudflare Pages build command)

To migrate a page, add its body HTML to content/body/<slug>.html
(slug = the URL path with slashes turned into dashes, e.g.
locations-baltimore.html) and rebuild. Pages without a body file show a
migration box with the live URL, title tag, and meta description.
"""
import html
import shutil
import json
import re
import os
from pathlib import Path

ROOT = Path(__file__).parent
BASE = os.environ.get("BASE", "").rstrip("/")
OUT = ROOT / "dist"
LIVE = "https://recovery180md.com"
# Absolute base for share (Open Graph) image URLs. Set SITE_URL to the live domain at launch.
SITE_URL = os.environ.get("SITE_URL", "https://recovery180md.jaclyn-e97.workers.dev").rstrip("/")

ICONS = {
    "ICON_ARROW": '<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg>',
    "ICON_PHONE": '<svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#0E2A30" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1.9.4 1.8.7 2.7a2 2 0 0 1-.5 2.1L8 9.8a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.7.7a2 2 0 0 1 1.7 2z"/></svg>',
    "ICON_HOME": '<svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#43C9A1" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/></svg>',
    "ICON_PEOPLE": '<svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#43C9A1" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 7M18.5 14.5A6.5 6.5 0 0 1 21.5 20"/></svg>',
}
ICONS["ICON_PHONE_MINT"] = ICONS["ICON_PHONE"].replace("#0E2A30", "#11785E").replace('width="20" height="20"', 'width="22" height="22"')

# Mirrors the live site's header menu (recovery180md.com, Dec 2026).
NAV = [
    ("Home", "/", []),
    ("About Us", "/about/", [("Medicaid Rehab Maryland", "/about/medicaid-rehab-maryland/"), ("Our Team", "/about/staff/")]),
    ("Residential Treatment", "/treatment/", [("Alcohol Addiction Treatment", "/addiction-treatment/alcohol/"), ("Opioid Addiction Treatment", "/addiction-treatment/opioid/")]),
    ("Locations", "/locations/", [("Baltimore Maryland", "/locations/baltimore/"), ("Elkridge Maryland", "/locations/elkridge/"), ("Quantico, Maryland", "/locations/quantico/"), ("Taneytown, Maryland", "/locations/taneytown/")]),
    ("Blogs", "/blogs/", []),
    ("Contact Us", "/contact/", [("Verify insurance", "/verify-insurance/")]),
]
SECTION_PREFIXES = {"/addiction-treatment/": "/treatment/", "/blog/": "/blogs/", "/sober-living-baltimore/": "/locations/"}


def u(path):
    return BASE + path


def esc(s):
    return html.escape(s or "", quote=True)


def slug(path):
    return path.strip("/").replace("/", "-") or "home"


def section_of(path):
    for prefix, sec in SECTION_PREFIXES.items():
        if path.startswith(prefix):
            return sec
    for label, href, kids in NAV:
        if href != "/" and (path.startswith(href) or any(path == k[1] for k in kids)):
            return href
    return "/" if path == "/" else None


def header(path):
    cur = section_of(path)
    items = []
    for label, href, kids in NAV:
        current = ' aria-current="page"' if href == cur else ""
        if kids:
            menu = "".join(f'<a href="{u(h)}">{esc(l)}</a>' for l, h in kids)
            items.append(f'<div class="dd"><a href="{u(href)}"{current}>{esc(label)} ▾</a><div class="dd-menu">{menu}</div></div>')
        else:
            items.append(f'<a href="{u(href)}"{current}>{esc(label)}</a>')
    mobile = []
    for label, href, kids in NAV:
        mobile.append(f'<a href="{u(href)}">{esc(label)}</a>')
        mobile += [f'<a class="sub" href="{u(h)}">{esc(l)}</a>' for l, h in kids if h != href]
    mobile.append('<a href="tel:4432898606">Call (443) 289-8606</a>')
    return f"""<header class="site-header">
    <a class="logo" href="{u('/')}" aria-label="Recovery 180 home"><img src="{u('/assets/img/logo.png')}" alt="Recovery 180" width="167" height="40"></a>
    <nav class="nav" aria-label="Main">{''.join(items)}</nav>
    <a class="call" href="tel:4432898606"><span class="call-icon">{ICONS['ICON_PHONE']}</span><span><small>Admissions 24/7/365</small><strong>(443) 289-8606</strong></span></a>
    <details class="menu-toggle"><summary>Menu</summary><nav class="mobile-nav" aria-label="Mobile">{''.join(mobile)}</nav></details>
  </header>"""


def footer():
    return f"""<footer class="site-footer">
  <div class="wrap cols">
    <div class="col"><img src="{u('/assets/img/logo.png')}" alt="Recovery 180" width="150" height="36" style="align-self:flex-start;height:36px;width:auto"><p>ASAM 3.1 low-intensity residential treatment and structured sober living in Maryland.</p></div>
    <nav aria-label="Quick links"><h3>Quick Links</h3><a href="{u('/')}">Home</a><a href="{u('/about/')}">About Us</a><a href="{u('/treatment/')}">Treatment</a><a href="{u('/locations/')}">Locations</a><a href="{u('/blogs/')}">Blogs</a><a href="{u('/contact/')}">Contact Us</a><a href="{u('/privacy-policy/')}">Privacy Policy</a></nav>
    <nav aria-label="Locations"><h3>Locations</h3><a href="{u('/locations/baltimore/')}">Baltimore Maryland</a><a href="{u('/locations/elkridge/')}">Elkridge Maryland</a><a href="{u('/locations/quantico/')}">Quantico, Maryland</a><a href="{u('/locations/taneytown/')}">Taneytown, Maryland</a><a href="{u('/treatment/')}">Treatment Program</a><a href="{u('/verify-insurance/')}">Verify insurance</a></nav>
    <div class="col"><h3>Admissions 24/7</h3><a class="phone" href="tel:4432898606">(443) 289-8606</a><a href="mailto:admissions@recovery180md.com">admissions@recovery180md.com</a><a href="{u('/verify-insurance/')}">Verify insurance</a></div>
  </div>
  <div class="wrap legal"><span>© 2026 Recovery 180. All rights reserved. · <a href="{u('/sitemap/')}">Sitemap</a></span><span>If you are in crisis, call or text 988.</span></div>
</footer>"""


def share_image(page):
    """Logo share preview on the homepage only."""
    if page["p"] != "/":
        return ""
    return f"""<meta property="og:image" content="{SITE_URL}/assets/img/share.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Recovery 180">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{SITE_URL}/assets/img/share.png">"""



# ---------- Structured data (JSON-LD) ----------
PAGES = {}  # path -> page entry, filled in main()
ORG_ID = f"{LIVE}/#organization"
ADMISSIONS_PHONE = "+1-443-289-8606"
# Each home's details for LocalBusiness markup. Keep these matching each Google Business Profile.
SCHEMA_LOCATIONS = {
    "/locations/baltimore/": {
        "name": "Recovery 180 Baltimore", "street": "3220 Southern Ave", "city": "Baltimore", "zip": "21214",
        "phone": "+1-410-457-3679", "geo": (39.3434248, -76.5638645), "open247": True,
        "map": "https://www.google.com/maps?cid=15195200708822813043",
    },
    "/locations/quantico/": {"name": "Recovery 180 Quantico", "street": "5438 Sandy Hill Rd", "city": "Quantico", "zip": "21856"},
    "/locations/taneytown/": {"name": "Recovery 180 Taneytown", "street": "162 W Baltimore St", "city": "Taneytown", "zip": "21787"},
}


def _address(loc):
    return {"@type": "PostalAddress", "streetAddress": loc["street"], "addressLocality": loc["city"],
            "addressRegion": "MD", "postalCode": loc["zip"], "addressCountry": "US"}


def _clinic(path, loc):
    node = {
        "@type": "MedicalClinic", "@id": f"{LIVE}{path}#clinic", "name": loc["name"], "url": f"{LIVE}{path}",
        "image": f"{SITE_URL}/assets/img/share.png", "telephone": loc.get("phone", ADMISSIONS_PHONE),
        "address": _address(loc), "parentOrganization": {"@id": ORG_ID},
        "medicalSpecialty": "Psychiatric", "isAcceptingNewPatients": True,
        "description": "Low-intensity residential addiction treatment (ASAM 3.1) with structured sober living.",
    }
    if "geo" in loc:
        node["geo"] = {"@type": "GeoCoordinates", "latitude": loc["geo"][0], "longitude": loc["geo"][1]}
    if loc.get("open247"):
        node["openingHoursSpecification"] = {"@type": "OpeningHoursSpecification",
            "dayOfWeek": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
            "opens": "00:00", "closes": "23:59"}
    if "map" in loc:
        node["hasMap"] = loc["map"]
    return node


def _organization():
    return {
        "@type": ["MedicalOrganization", "Organization"], "@id": ORG_ID, "name": "Recovery 180",
        "alternateName": "Recovery180", "url": f"{LIVE}/",
        "logo": {"@type": "ImageObject", "url": f"{SITE_URL}/assets/img/logo.png"},
        "image": f"{SITE_URL}/assets/img/share.png",
        "description": "Low-intensity residential addiction treatment (ASAM 3.1) and structured sober living in Maryland. Accepts all forms of Maryland Medicaid.",
        "telephone": ADMISSIONS_PHONE, "email": "admissions@recovery180md.com",
        "areaServed": {"@type": "State", "name": "Maryland"},
        "contactPoint": {"@type": "ContactPoint", "contactType": "admissions", "telephone": ADMISSIONS_PHONE,
                         "email": "admissions@recovery180md.com", "areaServed": "US-MD", "availableLanguage": "English",
                         "hoursAvailable": {"@type": "OpeningHoursSpecification",
                             "dayOfWeek": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
                             "opens": "00:00", "closes": "23:59"}},
        "department": [{"@id": f"{LIVE}{p}#clinic"} for p in SCHEMA_LOCATIONS],
    }


def _breadcrumbs(path):
    items = [("Home", "/")]
    acc = "/"
    for part in [p for p in path.strip("/").split("/") if p]:
        acc += part + "/"
        if acc == "/blog/":
            items.append(("Blog", "/blogs/"))
            continue
        entry = PAGES.get(acc)
        if entry is None and acc != path:
            continue
        name = (entry or {}).get("h1") or ((entry or {}).get("t") or part).split(" | ")[0].split(" - ")[0]
        items.append((name, acc))
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": html.unescape(n), "item": f"{LIVE}{p}"} for i, (n, p) in enumerate(items)]}


def _faq(body):
    qa = []
    for q, a in re.findall(r"<details(?![^>]*menu-toggle)[^>]*>\s*<summary[^>]*>(.*?)</summary>(.*?)</details>", body, flags=re.S):
        q = html.unescape(re.sub(r"<[^>]+>", "", q)).strip()
        a = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", a))).strip()
        if q.endswith("?") and a:  # only real questions; collapsible feature lists are not FAQs
            qa.append({"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}})
    return {"@type": "FAQPage", "mainEntity": qa} if qa else None


def schema_for(page, body):
    path = page["p"]
    if path == "/404/":
        return ""
    url = f"{LIVE}{path}"
    title = (page.get("t") or "").strip()
    graph = [_organization(),
             {"@type": "WebSite", "@id": f"{LIVE}/#website", "url": f"{LIVE}/", "name": "Recovery 180", "publisher": {"@id": ORG_ID}}]
    page_type = "WebPage"
    if path.startswith("/blog/"):
        page_type = "WebPage"
        post = {"@type": "BlogPosting", "@id": f"{url}#article", "headline": html.unescape(page.get("h1") or title),
                "description": page.get("m", ""), "mainEntityOfPage": {"@id": url},
                "author": {"@id": ORG_ID}, "publisher": {"@id": ORG_ID}, "inLanguage": "en-US"}
        if page.get("dt"):
            post["datePublished"] = page["dt"]
        if page.get("img", "").startswith("/"):
            post["image"] = f"{SITE_URL}{page['img']}"
        graph.append(post)
    elif path in ("/contact/", "/verify-insurance/"):
        page_type = "ContactPage"
    elif path == "/about/" or path == "/about/staff/":
        page_type = "AboutPage"
    elif path in ("/blogs/",):
        page_type = "CollectionPage"
    elif path.startswith(("/treatment/", "/addiction-treatment/", "/sober-living")):
        page_type = "MedicalWebPage"
    webpage = {"@type": page_type, "@id": f"{url}#webpage", "url": url, "name": html.unescape(title),
               "description": page.get("m", ""), "isPartOf": {"@id": f"{LIVE}/#website"},
               "about": {"@id": ORG_ID}, "inLanguage": "en-US"}
    if path != "/":
        crumbs = _breadcrumbs(path)
        crumbs["@id"] = f"{url}#breadcrumb"
        webpage["breadcrumb"] = {"@id": crumbs["@id"]}
        graph.append(crumbs)
    graph.append(webpage)
    if path in SCHEMA_LOCATIONS:
        graph.append(_clinic(path, SCHEMA_LOCATIONS[path]))
    elif path in ("/", "/locations/"):
        graph += [_clinic(p, l) for p, l in SCHEMA_LOCATIONS.items()]
    faq = _faq(body)
    if faq:
        faq["@id"] = f"{url}#faq"
        graph.append(faq)
    data = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, indent=1)
    return '<script type="application/ld+json">\n' + data.replace("</", "<\\/") + "\n</script>"


def doc(page, body):
    title = page.get("t") or "Recovery 180"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{esc(title)}</title>
<meta name="description" content="{esc(page.get('m'))}">
<link rel="canonical" href="{LIVE}{page['p']}">
<meta property="og:type" content="{'article' if page['p'].startswith('/blog/') else 'website'}">
<meta property="og:site_name" content="Recovery 180">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(page.get('m'))}">
<meta property="og:url" content="{LIVE}{page['p']}">
{share_image(page)}
{schema_for(page, body)}
<link rel="icon" href="{u('/assets/img/logo.png')}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{u('/assets/css/site.css')}">
</head>
<body>
<div class="staging-bar">Staging site — not live. Content is being migrated from recovery180md.com.</div>
{body}
{footer()}
</body>
</html>
"""


def fill(tpl, path, extra=None):
    out = tpl.replace("{{HEADER}}", header(path)).replace("{{BASE}}", BASE)
    for k, v in {**ICONS, **(extra or {})}.items():
        out = out.replace("{{" + k + "}}", v)
    return out


def crumbs(path, pages_by_path):
    parts = [p for p in path.strip("/").split("/") if p]
    trail = [f'<a href="{u("/")}">Home</a>']
    acc = "/"
    for i, part in enumerate(parts):
        acc += part + "/"
        name = pages_by_path.get(acc, {}).get("h1") or part.replace("-", " ").title()
        if acc == "/blog/" :
            trail.append(f'<a href="{u("/blogs/")}">Blog</a>')
        elif i == len(parts) - 1:
            trail.append(f"<span>{esc(name)}</span>")
        elif acc in pages_by_path:
            trail.append(f'<a href="{u(acc)}">{esc(name)}</a>')
    return " / ".join(trail)


def migrate_box(page):
    return f"""<div class="migrate">
      <h2>Content to migrate</h2>
      <dl>
        <dt>Live URL</dt><dd><a href="{LIVE}{page['p']}" target="_blank" rel="noopener">{LIVE}{page['p']}</a></dd>
        <dt>Title tag</dt><dd>{esc(page.get('t'))}</dd>
        <dt>Meta description</dt><dd>{esc(page.get('m')) or '<em>None set</em>'}</dd>
        <dt>H1</dt><dd>{esc(page.get('h1')) or '<em>None set</em>'}</dd>
        <dt>Body file</dt><dd><code>content/body/{slug(page['p'])}.html</code></dd>
      </dl>
    </div>"""


def nice_date(iso):
    from datetime import date
    d = date.fromisoformat(iso)
    return f"{d.strftime('%B')} {d.day}, {d.year}"


def post_rows(posts, n=None):
    rows = []
    for p in posts[:n] if n else posts:
        date = f'<span class="cat">{nice_date(p["dt"])}</span>' if p.get("dt") else '<span class="cat">Article</span>'
        thumb = f'<img class="thumb" src="{u(p["img"])}" alt="" loading="lazy">' if p.get("img") and p["img"].startswith("/") else '<span class="thumb"></span>'
        rows.append(f'<a class="post-row" href="{u(p["p"])}">{thumb}<span>{date}<span class="ttl">{esc(p.get("h1") or p.get("t"))}</span></span></a>')
    return "\n".join(rows)


EYEBROWS = [("/locations/", "Locations"), ("/sober-living-baltimore/", "Sober Living"), ("/addiction-treatment/", "Addiction Treatment"),
            ("/treatment/", "Residential Treatment"), ("/about/", "About Recovery 180"), ("/blog/", "Recovery Blog"),
            ("/blogs/", "Recovery Blog"), ("/contact/", "Admissions"), ("/verify-insurance/", "Admissions")]

# Location facts shown in the "At a glance" card (from the live site).
LOCATIONS = {
    "/locations/baltimore/": "3220–3226 Southern Ave, Baltimore, MD 21214 (2 homes)",
    "/locations/quantico/": "5438 Sandy Hill Rd, Quantico, MD 21856",
    "/locations/taneytown/": "162–168 W Baltimore St, Taneytown, MD 21787",
    "/locations/elkridge/": "Elkridge, MD (coming soon)",
}


def eyebrow(path):
    return next((label for prefix, label in EYEBROWS if path.startswith(prefix)), "Recovery 180")


def glance(path):
    rows = [("Level of care", "Low-intensity residential treatment (ASAM 3.1)"),
            ("Setting", "Structured sober living homes"),
            ("Who we treat", "Adults with substance use and co-occurring mental health conditions"),
            ("Insurance", "All forms of Maryland Medicaid accepted"),
            ("Location", LOCATIONS.get(path, "Baltimore, Quantico, and Taneytown, MD"))]
    dl = "".join(f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>" for k, v in rows)
    return f"""<aside class="glance" aria-label="At a glance"><h2>At a glance</h2><dl>{dl}</dl>
      <a class="btn btn-ink" href="tel:4432898606">Talk with admissions</a></aside>"""


def anchor(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60]


def add_ids(html_body):
    """Give every h2 an id and return (html, [(id, text)]) for the jumplink menu."""
    toc, used = [], set()
    def repl(m):
        text = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        aid = anchor(html.unescape(text)) or "section"
        while aid in used:
            aid += "-2"
        used.add(aid)
        toc.append((aid, html.unescape(text)))
        return f'<h2{m.group(1)} id="{aid}">{m.group(2)}</h2>'
    return re.sub(r"<h2([^>]*)>(.*?)</h2>", repl, html_body, flags=re.S), toc


WAVE = '<svg class="wave" viewBox="0 0 1440 48" preserveAspectRatio="none" aria-hidden="true"><path d="M0 24c120 18 240 22 360 10S600 0 720 10s240 30 360 26 240-24 360-18v30H0z" fill="currentColor"/></svg>'


def inner(page, pages_by_path, posts):
    path = page["p"]
    is_post = path.startswith("/blog/")
    body_file = ROOT / "content" / "body" / f"{slug(path)}.html"
    intro, toc = "", []
    fig = f'<figure class="feature-img"><img src="{u(page["img"])}" alt="{esc(page.get("img_alt"))}"></figure>' if page.get("img", "").startswith("/") else ""
    if path == "/blogs/":
        content = f'<div class="stack">{post_rows(posts)}</div>'
    elif path == "/sitemap/":
        links = "".join(f'<li><a href="{u(p["p"])}">{esc(p.get("h1") or p.get("t"))}</a></li>' for p in pages_by_path.values())
        content = f'<ul class="prose">{links}</ul>'
    elif body_file.exists():
        body_html = body_file.read_text().replace('src="/assets/', f'src="{BASE}/assets/').replace('href="/', f'href="{BASE}/')
        m = re.match(r"\s*<p>(.*?)</p>", body_html, flags=re.S)
        if m and not is_post:  # lift the opening paragraph into the hero, like Bays Mountain
            intro, body_html = m.group(1), body_html[m.end():]
        body_html, toc = add_ids(body_html)
        content = f'{fig}<div class="prose">{body_html}</div>'
    else:
        content = migrate_box(page)
    if not intro and not is_post and page.get("m"):
        intro = esc(page["m"])
    h1 = page.get("h1") or (page.get("t") or "").split(" - ")[0].split(" | ")[0]
    meta = ""
    if is_post and page.get("dt"):
        from datetime import date
        d = date.fromisoformat(page["dt"])
        meta = f'<p class="post-meta">Published {d.strftime("%B")} {d.day}, {d.year}</p>'
    show_glance = not is_post and path not in ("/blogs/", "/sitemap/", "/privacy-policy/", "/about/staff/")
    buttons = f'''<div class="actions"><a class="btn btn-ink" href="tel:4432898606">Call (443) 289-8606</a><a class="btn btn-outline" href="{u('/verify-insurance/')}">Check your insurance</a></div>'''
    hero = f"""<section class="ihero{' ihero-split' if show_glance else ''}{' is-post' if is_post else ''}">
  <div class="wrap ihero-grid">
    <div class="ihero-copy">
      <p class="crumbs">{crumbs(path, pages_by_path)}</p>
      <p class="kicker">{esc(eyebrow(path))}</p>
      <h1>{esc(h1)}</h1>
      {meta}
      {f'<p class="intro">{intro}</p>' if intro else ''}
      {buttons}
    </div>
    {glance(path) if show_glance else ''}
  </div>
  <div class="ihero-wave">{WAVE}</div>
</section>"""
    if len(toc) >= 2:
        links = "".join(f'<li><a href="#{a}">{esc(t)}</a></li>' for a, t in toc)
        side = f"""<aside class="side">
      <nav class="toc" aria-label="On this page"><h2>On this page</h2><ol>{links}</ol></nav>
      <div class="side-cta"><h2>Questions about treatment?</h2><p>Talk with admissions. It's free and confidential.</p><a class="btn btn-mint" href="tel:4432898606">(443) 289-8606</a></div>
    </aside>"""
        main_html = f'<main class="ibody"><div class="wrap ibody-grid">{side}<div class="icontent">{content}</div></div></main>'
    else:
        main_html = f'<main class="ibody"><div class="wrap"><div class="icontent wide">{content}</div></div></main>'
    cta = f"""<section class="ready"><div class="ready-wave">{WAVE}</div><div class="wrap ready-inner">
  <h2>Ready to talk? We're here.</h2>
  <p>Whether you're looking for help for yourself or someone you love, reaching out is the first step. Ask about residential treatment, sober living, or how Maryland Medicaid covers your care.</p>
  <div class="actions"><a class="btn btn-mint" href="tel:4432898606">Call (443) 289-8606</a><a class="btn btn-ghost" href="{u('/contact/')}">Contact us online</a></div>
</div></section>"""
    return f"""<div class="topbar"><div class="wrap">{header(path)}</div></div>
{hero}
{main_html}
{cta}"""


def reviews_html():
    data = json.loads((ROOT / "content" / "reviews.json").read_text())
    stars = lambda n: f'<span class="stars" role="img" aria-label="{n} out of 5 stars">' + "★" * n + "</span>"
    cards = []
    for i, r in enumerate(data["reviews"]):
        initial = esc(r["name"][0])
        cards.append(
            f'<figure class="rcard" id="review-{i+1}">'
            f'<figcaption class="rcard-head"><span class="avatar" aria-hidden="true">{initial}</span>'
            f'<span><strong>{esc(r["name"])}</strong><small>Google review</small></span>{stars(r["stars"])}</figcaption>'
            f'<blockquote class="rcard-text">{esc(r["text"])}</blockquote>'
            f'<button class="rcard-more" type="button" aria-expanded="false" hidden>Read more</button>'
            f'</figure>')
    summary = (f'<a class="review-summary" href="{esc(data["profile_url"])}" target="_blank" rel="noopener">'
               f'<strong>{data["rating"]}</strong><span class="stars" aria-hidden="true">★★★★★</span>'
               f'<span>{data["count"]} Google reviews</span></a>')
    wall = f"""<div class="rtrack-wrap">
      <div class="rtrack" id="rtrack" tabindex="0" aria-label="Google reviews">{''.join(cards)}</div>
      <div class="rprogress" aria-hidden="true"><span id="rprogress-bar"></span></div>
      <div class="rnav"><button type="button" class="rnav-btn" data-dir="-1" aria-label="Previous reviews">←</button><button type="button" class="rnav-btn" data-dir="1" aria-label="Next reviews">→</button><a href="{esc(data["profile_url"])}" target="_blank" rel="noopener">Read all reviews on Google →</a></div>
    </div>
    <script>
    (function(){{
      var t=document.getElementById('rtrack');if(!t)return;
      document.querySelectorAll('.rnav-btn').forEach(function(b){{b.addEventListener('click',function(){{var c=t.querySelector('.rcard');t.scrollBy({{left:(c?c.offsetWidth+20:320)*+b.dataset.dir,behavior:'smooth'}});}});}});
      var bar=document.getElementById('rprogress-bar'),cards=t.querySelectorAll('.rcard');
      function progress(){{var max=t.scrollWidth-t.clientWidth;var visible=t.clientWidth/t.scrollWidth;var p=max>0?t.scrollLeft/max:1;bar.style.width=(visible+(1-visible)*p)*100+'%';}}
      t.addEventListener('scroll',function(){{window.requestAnimationFrame(progress);}},{{passive:true}});window.addEventListener('resize',progress);progress();
      if('IntersectionObserver' in window){{
        var focus=new IntersectionObserver(function(es){{es.forEach(function(e){{e.target.classList.toggle('dim',e.intersectionRatio<0.9);}});}},{{root:t,threshold:[0,0.9,1]}});
        cards.forEach(function(c){{focus.observe(c);}});
        var wrap=t.closest('.rtrack-wrap');wrap.classList.add('pre');
        var reveal=new IntersectionObserver(function(es){{es.forEach(function(e){{if(e.isIntersecting){{wrap.classList.add('in');reveal.disconnect();setTimeout(function(){{wrap.classList.add('done');}},1400);}}}});}},{{threshold:0.25}});
        reveal.observe(wrap);
      }}
      cards.forEach(function(card,i){{card.style.setProperty('--i',i);
        var q=card.querySelector('.rcard-text'),btn=card.querySelector('.rcard-more');
        if(q.scrollHeight>q.clientHeight+2){{btn.hidden=false;}}
        btn.addEventListener('click',function(){{var open=card.classList.toggle('open');btn.textContent=open?'Show less':'Read more';btn.setAttribute('aria-expanded',open);}});
      }});
    }})();
    </script>"""
    return summary, wall


def main():
    pages = json.loads((ROOT / "content" / "pages.json").read_text())
    pages_by_path = {p["p"]: p for p in pages}
    PAGES.update(pages_by_path)
    posts = sorted([p for p in pages if p["p"].startswith("/blog/")], key=lambda p: p.get("dt", ""), reverse=True)
    home_tpl = (ROOT / "templates" / "home.html").read_text()
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(ROOT / "assets", OUT / "assets")
    for f in ("robots.txt", "_headers"):
        shutil.copy(ROOT / f, OUT / f)
    for page in pages:
        path = page["p"]
        if path == "/":
            summary, wall = reviews_html()
            body = fill(home_tpl, path, {"LATEST_POSTS": post_rows(posts, 3), "REVIEW_SUMMARY": summary, "REVIEWS": wall})
            out = OUT / "index.html"
        else:
            body = inner(page, pages_by_path, posts)
            out = OUT / path.strip("/") / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(doc(page, body))
    (OUT / "404.html").write_text(doc({"p": "/404/", "t": "Page not found | Recovery 180", "m": "", "h1": "Page not found"}, inner({"p": "/404/", "t": "Page not found", "h1": "Page not found"}, pages_by_path, posts).replace(migrate_box({"p": "/404/"}), f'<p class="lead">This page doesn\'t exist on staging yet. <a href="{u("/sitemap/")}">See all pages</a>.</p>')))
    print(f"Built {len(pages)} pages with BASE='{BASE}'")


if __name__ == "__main__":
    main()
