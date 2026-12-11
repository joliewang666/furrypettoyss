#!/usr/bin/env python3
"""Build the static SEO layer from the original site files.
Usage: python3 tools/build_seo.py --source /path/to/original --output /path/to/output
The domain and identity are read from tools/seo-config.json.
"""
import argparse
import html
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import quote
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "tools/seo-config.json").read_text(encoding="utf-8"))
BASE = CFG["site_url"].rstrip("/")
ORG = CFG["organization"]
BUILD_DATE = CFG.get("lastmod", date.today().isoformat())
MAIN = ["index.html", "products.html", "about.html", "blog.html", "faq.html", "contact.html"]


def abs_url(path):
    return BASE + "/" if path == "index.html" else BASE + "/" + path.lstrip("/")


def shorten_description(text, limit=170):
    text = str(text or "").strip()
    if len(text) <= limit:
        return text
    first = re.split(r"(?<=[.!?])\s+", text)[0]
    if len(first) <= limit:
        return first
    return text[:limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"


ARTICLE_TITLES = {
    "how-to-dress-up": "Christmas Pet Outfits: Cute Ideas for Cats and Dogs",
    "how-to-choose": "How to Choose the Right Size Pet Carrier",
    "soft-sided-vs": "Soft-Sided vs Hard-Shell Pet Carriers: Which Is Best?",
    "pet-backpack-carriers": "Pet Backpack Carriers: When a Backpack Beats a Bag",
    "flying-with": "Flying With a Cat or Small Dog: Airline Carrier Rules",
    "bubble-window-carriers": "Bubble Window Pet Carriers: Pros, Cons and Best Uses",
    "ventilation-materials": "Pet Carrier Ventilation, Materials and Weight",
    "a-7-day-plan": "A 7-Day Plan to Get Your Cat Comfortable With a Carrier",
    "trolley-carriers-and": "Trolley Carriers and Pet Strollers for Senior Pets",
    "how-to-clean": "How to Clean and Maintain a Pet Carrier",
    "sourcing-custom": "Sourcing Custom Pet Carriers: A Buyer's Guide"
}


def image_url(src):
    if not src:
        return abs_url(CFG["default_social_image"])
    return abs_url(src) if src.startswith(("http://", "https://", "/")) else abs_url(src)


def slugify(text):
    text = text.lower().replace("&", " and ")
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text


def esc(value):
    return html.escape(str(value or ""), quote=True)


def add_jsonld(soup, data):
    node = BeautifulSoup("", "html.parser").new_tag("script", type="application/ld+json")
    node.string = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    soup.head.append(node)


def ensure_meta(soup, attr, key, content):
    node = soup.find("meta", attrs={attr: key})
    if not node:
        node = soup.new_tag("meta")
        node[attr] = key
        soup.head.append(node)
    node["content"] = str(content or "")


def ensure_h1(soup, text):
    if soup.find("h1"):
        return
    container = soup.find("section")
    if container:
        inner = container.find("div", class_="container") or container
        h1 = soup.new_tag("h1")
        h1["class"] = "section-title"
        h1.string = text
        inner.insert(0, h1)
        old = inner.find("h2", class_="section-title")
        if old:
            old.decompose()
    else:
        h1 = soup.new_tag("h1")
        h1.string = text
        soup.body.insert(0, h1)


def nav_html(soup, current):
    nav = soup.new_tag("nav", attrs={"aria-label": "Main navigation"})
    nav["class"] = "main-nav"
    for label, filename in [("Home", "index.html"), ("Products", "products.html"), ("About", "about.html"), ("Blog", "blog.html"), ("Contact", "contact.html")]:
        a = soup.new_tag("a", href=filename)
        a.string = label
        if filename == current:
            a["class"] = "active"
            a["aria-current"] = "page"
        nav.append(a)
    return nav


def base_graph(soup, filename, title, description, page_type):
    webpage = {
        "@type": page_type,
        "@id": abs_url(filename) + "#webpage",
        "url": abs_url(filename),
        "name": title,
        "description": description,
        "isPartOf": {"@id": abs_url("index.html") + "#website"},
        "about": {"@id": abs_url("index.html") + "#organization"},
        "inLanguage": "en"
    }
    crumbs = [{"@type": "ListItem", "position": 1, "name": "Home", "item": abs_url("index.html")}]
    if filename.startswith("product-"):
        crumbs.append({"@type": "ListItem", "position": 2, "name": "Products", "item": abs_url("products.html")})
    elif filename.startswith("blog-") and filename != "blog.html":
        crumbs.append({"@type": "ListItem", "position": 2, "name": "Blog", "item": abs_url("blog.html")})
    if filename != "index.html":
        crumbs.append({"@type": "ListItem", "position": len(crumbs) + 1, "name": title.split(" | ")[0], "item": abs_url(filename)})
    return [webpage, {"@type": "BreadcrumbList", "@id": abs_url(filename) + "#breadcrumb", "itemListElement": crumbs}]


def optimize_page(source, products, posts):
    filename = source.name
    soup = BeautifulSoup(source.read_text(encoding="utf-8"), "html.parser")
    title = soup.title.get_text(" ", strip=True)
    if filename == "index.html":
        title = "Pet Carriers & Bowls Wholesale | Furry Pet Toys"
        soup.title.string = title
    if filename.startswith("blog-") and filename != "blog.html":
        for prefix, short_title in ARTICLE_TITLES.items():
            if filename.startswith("blog-" + prefix):
                title = short_title + " | Furry Pet Toys"
                soup.title.string = title
                break
    if not soup.find("a", class_="skip-link"):
        skip = soup.new_tag("a", href="#main-content", **{"class": "skip-link"})
        skip.string = "Skip to content"
        soup.body.insert(0, skip)
        main = soup.find("main") or soup.find("section")
        if main:
            main["id"] = "main-content"
            main["tabindex"] = "-1"
    for nav in soup.find_all("nav"):
        if not nav.get("aria-label"):
            nav["aria-label"] = "Main navigation"
    logo = soup.find("a", class_="logo")
    if logo and not logo.get("aria-label"):
        logo["aria-label"] = "Furry Pet Toys home"
    desc_tag = soup.find("meta", attrs={"name": "description"})
    description = desc_tag.get("content", "").strip() if desc_tag else CFG["default_description"]
    description = shorten_description(description)
    if desc_tag:
        desc_tag["content"] = description
    canonical = abs_url(filename)
    old = soup.find("link", rel="canonical")
    if old:
        old["href"] = canonical
    else:
        node = soup.new_tag("link", rel="canonical", href=canonical)
        soup.head.append(node)
    ensure_meta(soup, "property", "og:type", "website" if filename == "index.html" else "article" if filename.startswith("blog-") and filename != "blog.html" else "website")
    ensure_meta(soup, "property", "og:site_name", ORG["name"])
    ensure_meta(soup, "property", "og:locale", "en_US")
    ensure_meta(soup, "property", "og:title", title)
    ensure_meta(soup, "property", "og:description", description)
    ensure_meta(soup, "property", "og:url", canonical)
    ensure_meta(soup, "name", "twitter:card", "summary_large_image")
    ensure_meta(soup, "name", "twitter:title", title)
    ensure_meta(soup, "name", "twitter:description", description)
    ensure_meta(soup, "name", "theme-color", "#ffffff")
    ensure_meta(soup, "name", "referrer", "strict-origin-when-cross-origin")
    if soup.find("meta", attrs={"name": "keywords"}):
        soup.find("meta", attrs={"name": "keywords"}).decompose()
    first_img = soup.find("img")
    social_image = image_url(first_img.get("src") if first_img else CFG["default_social_image"])
    ensure_meta(soup, "property", "og:image", social_image)
    ensure_meta(soup, "property", "og:image:alt", title)
    ensure_meta(soup, "name", "twitter:image", social_image)
    for attr, rel, href in [("href", "icon", "favicon.ico"), ("href", "apple-touch-icon", "seo/icons/apple-touch-icon.png"), ("href", "manifest", "seo/site.webmanifest")]:
        if not soup.find("link", rel=rel):
            node = soup.new_tag("link", rel=rel, href=href)
            soup.head.append(node)
    if first_img and filename == "index.html":
        first_img["fetchpriority"] = "high"
        first_img["loading"] = "eager"
    if filename == "index.html":
        page_type = "WebPage"
    elif filename == "about.html":
        page_type = "AboutPage"
    elif filename == "contact.html":
        page_type = "ContactPage"
    elif filename == "faq.html":
        page_type = "FAQPage" if not soup.find("script", type="application/ld+json") else "WebPage"
    elif filename.startswith("product-"):
        page_type = "Product"
    elif filename.startswith("blog-") and filename != "blog.html":
        page_type = "BlogPosting"
    else:
        page_type = "WebPage"
    graph = base_graph(soup, filename, title, description, page_type)
    add_jsonld(soup, {"@context": "https://schema.org", "@graph": graph})
    if filename.startswith("product-"):
        product = next((p for p in products if p.get("url") == filename), None)
        if product:
            h1 = soup.find("h1")
            data = {
                "@context": "https://schema.org", "@type": "Product",
                "@id": canonical + "#product", "name": product["title"],
                "description": product.get("desc", description),
                "image": image_url(product.get("image")), "url": canonical,
                "brand": {"@type": "Brand", "name": "Furry Pet Toys"},
                "manufacturer": {"@id": abs_url("index.html") + "#organization"},
                "category": product.get("tag", "Pet Supplies")
            }
            if h1:
                data["name"] = h1.get_text(" ", strip=True)
            add_jsonld(soup, data)
    return soup, title, description, canonical, page_type


def build_article(post, all_posts):
    filename = "blog-" + slugify(post["title"]) + ".html"
    title = post["title"] + " | Furry Pet Toys"
    description = post.get("seo_desc", "")
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", post.get("body", "")) if p.strip()]
    body_html = "\n".join("<p>" + esc(p) + "</p>" for p in paragraphs)
    toc = ""
    if len(paragraphs) >= 6:
        toc = '<nav class="article-toc" aria-label="Table of contents"><strong>In this guide</strong><ol>' + "".join('<li><a href="#section-' + str(i + 1) + '">' + esc(p.split(".")[0][:90]) + '</a></li>' for i, p in enumerate(paragraphs[:6])) + '</ol></nav>'
        body_html = "\n".join('<section id="section-' + str(i + 1) + '"><h2>Part ' + str(i + 1) + '</h2><p>' + esc(p) + '</p></section>' for i, p in enumerate(paragraphs))
    related_links = "".join('<li><a href="' + esc(p["url"]) + '">' + esc(p["title"]) + '</a></li>' for p in all_posts[:4] if p.get("url") != filename)
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{abs_url(filename)}">
<link rel="stylesheet" href="style.css">
<link rel="stylesheet" href="seo/blog-post.css">
<script type="application/ld+json">
{{"@context":"https://schema.org","@type":"BlogPosting","@id":"{abs_url(filename)}#article","headline":{json.dumps(post['title'], ensure_ascii=False)},"description":{json.dumps(description, ensure_ascii=False)},"datePublished":"{post['date']}","dateModified":"{post['date']}","image":"{image_url(post.get('cover'))}","mainEntityOfPage":"{abs_url(filename)}","author":{{"@type":"Organization","name":{json.dumps(ORG['name'], ensure_ascii=False)},"url":"{abs_url('index.html')}"}},"publisher":{{"@id":"{abs_url('index.html')}#organization"}}}}
</script>
</head>
<body>
<header class="site-header"><div class="container nav-wrap"><a class="logo" href="index.html">Furry<span>PetToys</span></a><a href="index.html" class="skip-link">Skip to content</a><nav aria-label="Breadcrumb"><a href="index.html">Home</a> / <a href="blog.html">Blog</a> / <span>Article</span></nav></div></header>
<main class="article-shell container">
<nav class="article-breadcrumb" aria-label="Breadcrumb"><a href="index.html">Home</a> <span>/</span> <a href="blog.html">Blog</a> <span>/</span> <span class="current">{esc(post['title'])}</span></nav>
<article itemscope itemtype="https://schema.org/BlogPosting">
<header class="article-header"><p class="article-kicker">Pet care &amp; sourcing guide</p><h1 itemprop="headline">{esc(post['title'])}</h1><p class="article-meta"><time datetime="{post['date']}" itemprop="datePublished">{post['date']}</time> · By {esc(ORG['name'])} · {len(paragraphs)} min read</p></header>
<img class="article-cover" src="{esc(post.get('cover', ''))}" alt="{esc(post['title'])}" width="1200" height="675" fetchpriority="high">
<div class="article-layout"><div class="article-content" itemprop="articleBody">{body_html}</div><aside class="article-sidebar">{toc}<div class="article-cta"><h2>Need a wholesale quote?</h2><p>Send your product, quantity and destination.</p><a class="btn btn-primary" href="contact.html">Contact Us</a></div></aside></div>
</article>
<section class="section"><div class="container"><h2 class="section-title">Related Guides</h2><ul class="related-list">{related_links}</ul><p><a class="btn btn-outline" href="blog.html">Back to all articles</a></p></div></section>
</main>
<footer class="site-footer"><div class="container"><p><a href="index.html">Home</a> · <a href="products.html">Products</a> · <a href="about.html">About</a> · <a href="blog.html">Blog</a> · <a href="faq.html">FAQ</a> · <a href="contact.html">Contact</a></p><p>&copy; 2026 {esc(ORG['name'])}. All rights reserved.</p></div></footer>
<script src="unobfuscate.js" defer></script>
</body>
</html>'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    source_dir, output_dir = Path(args.source), Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    products = json.loads((source_dir / "products.json").read_text(encoding="utf-8"))["products"]
    posts = json.loads((source_dir / "blog.json").read_text(encoding="utf-8"))["posts"]
    entries = []
    for post in posts:
        post["url"] = "blog-" + slugify(post["title"]) + ".html"
    for post in posts:
        article = build_article(post, posts)
        path = output_dir / post["url"]
        path.write_text(article, encoding="utf-8")
        soup, title, desc, canonical, typ = optimize_page(path, products, posts)
        entries.append((post["url"], post["date"], "0.7"))
        path.write_text(str(soup), encoding="utf-8")
    for source in sorted(source_dir.glob("*.html")):
        soup, title, desc, canonical, typ = optimize_page(source, products, posts)
        filename = source.name
        if filename in ("blog.html", "products.html", "about.html", "contact.html", "faq.html"):
            ensure_h1(soup, {"blog.html": "Blog", "products.html": "Our Products", "about.html": "About Furry Pet Toys", "contact.html": "Contact Us", "faq.html": "Pet Carrier FAQ"}[filename])
        if filename == "blog.html":
            grid = soup.find(id="blog-container")
            if grid:
                grid.clear()
                for post in posts:
                    article = soup.new_tag("article", attrs={"class": "blog-item"})
                    cover = soup.new_tag("div", attrs={"class": "blog-cover"})
                    img = soup.new_tag("img", src=post.get("cover", ""), alt=post.get("title", ""), loading="lazy", width="1200", height="675")
                    cover.append(img)
                    h2 = soup.new_tag("h2")
                    a = soup.new_tag("a", href=post["url"])
                    a.string = post["title"]
                    h2.append(a)
                    meta = soup.new_tag("p", attrs={"class": "blog-date"})
                    meta.string = post["date"]
                    excerpt = soup.new_tag("p")
                    excerpt.string = post.get("seo_desc", "")
                    read = soup.new_tag("a", attrs={"class": "btn btn-outline", "href": post["url"]})
                    read.string = "Read Full Article"
                    for node in [cover, h2, meta, excerpt, read]:
                        article.append(node)
                    grid.append(article)
            if soup.find(id="blog-empty"):
                soup.find(id="blog-empty").decompose()
            # The listing is server-rendered so every title, URL and excerpt is crawlable.
            # Remove the old client renderer, which would replace those links on load.
            for script in list(soup.find_all("script")):
                if not script.get("type") and script.get_text() and "fetch(\"blog.json\"" in script.get_text():
                    script.decompose()
            add_jsonld(soup, {"@context": "https://schema.org", "@type": "Blog", "@id": abs_url("blog.html") + "#blog", "url": abs_url("blog.html"), "name": "Furry Pet Toys Blog", "blogPost": [{"@type": "BlogPosting", "headline": p["title"], "url": abs_url(p["url"]), "datePublished": p["date"]} for p in posts]})
        if filename == "products.html":
            grid = soup.find(id="product-grid")
            if grid:
                grid.clear()
                for product in products:
                    card = soup.new_tag("a", attrs={"class": "product-card", "href": product["url"], "aria-label": product["title"]})
                    thumb = soup.new_tag("div", attrs={"class": "product-thumb"})
                    img = soup.new_tag("img", src=product.get("image", ""), alt=product["title"], loading="lazy", width="800", height="800")
                    thumb.append(img)
                    body = soup.new_tag("div", attrs={"class": "product-body"})
                    if product.get("tag"):
                        tag = soup.new_tag("span", attrs={"class": "product-tag"})
                        tag.string = product["tag"]
                        body.append(tag)
                    h3 = soup.new_tag("h3")
                    h3.string = product["title"]
                    body.append(h3)
                    if product.get("price"):
                        price = soup.new_tag("div", attrs={"class": "product-price"})
                        price.string = product["price"]
                        body.append(price)
                    p = soup.new_tag("p")
                    p.string = product.get("desc", "")
                    body.append(p)
                    more = soup.new_tag("span", attrs={"class": "product-more"})
                    more.string = "View details →"
                    body.append(more)
                    card.append(thumb)
                    card.append(body)
                    grid.append(card)
            add_jsonld(soup, {"@context": "https://schema.org", "@type": "ItemList", "name": "Pet Products", "numberOfItems": len(products), "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": abs_url(p["url"]), "name": p["title"]} for i, p in enumerate(products)]})
        if filename == "index.html":
            add_jsonld(soup, {"@context": "https://schema.org", "@type": "Organization", "@id": abs_url("index.html") + "#organization", "name": ORG["name"], "alternateName": ORG["alternateName"], "url": abs_url("index.html"), "logo": {"@type": "ImageObject", "url": abs_url("seo/icons/logo-512.png"), "width": 512, "height": 512}, "image": image_url(CFG["default_social_image"]), "description": desc, "email": ORG["email"], "telephone": ORG["telephone"], "address": {"@type": "PostalAddress", "addressLocality": ORG["addressLocality"], "addressRegion": ORG["addressRegion"], "addressCountry": ORG["addressCountry"]}, "areaServed": ["US", "EU", "Middle East"], "contactPoint": [{"@type": "ContactPoint", "contactType": "sales", "email": ORG["email"], "telephone": ORG["telephone"], "availableLanguage": ["English"]}]})
            add_jsonld(soup, {"@context": "https://schema.org", "@type": "WebSite", "@id": abs_url("index.html") + "#website", "url": abs_url("index.html"), "name": ORG["alternateName"], "publisher": {"@id": abs_url("index.html") + "#organization"}, "inLanguage": "en"})
        if filename == "thanks.html":
            ensure_meta(soup, "name", "robots", "noindex, follow")
            soup.find("link", rel="canonical")["href"] = abs_url("thanks.html")
        output_dir.joinpath(filename).write_text(str(soup), encoding="utf-8")
        if filename not in ("thanks.html",):
            entries.append((filename, BUILD_DATE, "1.0" if filename == "index.html" else "0.9" if filename in ("products.html", "contact.html") else "0.8" if filename.startswith("product-") else "0.7"))
    for filename in ["products.json", "blog.json", "faq.json", "homepage.json", "style.css", "unobfuscate.js", "config.yml"]:
        output_dir.joinpath(filename).write_bytes(source_dir.joinpath(filename).read_bytes())
    # Keep only unique canonical URLs, in priority order.
    entries = list(dict((x[0], x) for x in entries).values())
    (output_dir / "robots.txt").write_text("User-agent: *\nAllow: /\n\n# Keep utility and utility-data URLs out of the index.\nDisallow: /thanks.html\nDisallow: /tools/\nDisallow: /docs/\nDisallow: /platform/\nDisallow: /seo/\nDisallow: /*?\n\nSitemap: " + abs_url("sitemap.xml") + "\n", encoding="utf-8")
    xml = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">']
    for filename, lastmod, priority in entries:
        xml += ["  <url>", "    <loc>" + esc(abs_url(filename)) + "</loc>", "    <lastmod>" + lastmod + "</lastmod>", "    <changefreq>" + ("weekly" if filename in ("index.html", "products.html", "blog.html") else "monthly") + "</changefreq>", "    <priority>" + priority + "</priority>", "  </url>"]
    xml.append("</urlset>")
    (output_dir / "sitemap.xml").write_text("\n".join(xml) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
