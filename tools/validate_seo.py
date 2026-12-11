#!/usr/bin/env python3
"""Validate the generated static SEO package. Exit 1 on errors, 0 with warnings."""
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse
from bs4 import BeautifulSoup
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "tools/seo-config.json").read_text(encoding="utf-8"))
BASE = CFG["site_url"].rstrip("/")
errors, warnings = [], []
missing_images = set()
pages = sorted(ROOT.glob("*.html"))
sitemap_urls = set()
try:
    tree = ET.parse(ROOT / "sitemap.xml")
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    sitemap_urls = {n.text for n in tree.findall(".//s:loc", ns)}
except Exception as exc:
    errors.append("sitemap.xml invalid: " + str(exc))
for path in pages:
    name = path.name
    soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
    h1s = soup.find_all("h1")
    if len(h1s) != 1:
        errors.append(f"{name}: expected 1 H1, found {len(h1s)}")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    if not title or len(title) > 75:
        warnings.append(f"{name}: title missing or over 75 characters ({len(title)})")
    desc = soup.find("meta", attrs={"name": "description"})
    if not desc or not desc.get("content", "").strip():
        errors.append(f"{name}: missing description")
    elif len(desc["content"]) > 180:
        warnings.append(f"{name}: description over 180 characters ({len(desc['content'])})")
    canonical = soup.find("link", rel="canonical")
    if not canonical:
        errors.append(f"{name}: missing canonical")
    else:
        href = canonical["href"]
        expected = BASE + ("/" if name == "index.html" else "/" + name)
        if href != expected:
            errors.append(f"{name}: canonical {href} != {expected}")
        if name not in ("404.html", "thanks.html") and href not in sitemap_urls:
            errors.append(f"{name}: canonical absent from sitemap")
    if name in ("404.html", "thanks.html"):
        robots = soup.find("meta", attrs={"name": "robots"})
        if not robots or "noindex" not in robots.get("content", ""):
            errors.append(f"{name}: noindex missing")
        if any(urlparse(u).path.lstrip("/") == name for u in sitemap_urls):
            errors.append(f"{name}: noindex page included in sitemap")
    for i, script in enumerate(soup.find_all("script", type="application/ld+json"), 1):
        try:
            json.loads(script.string or script.get_text())
        except Exception as exc:
            errors.append(f"{name}: JSON-LD block {i} invalid: {exc}")
    if name != "404.html":
        for attr in ("og:title", "og:description", "og:url", "og:image", "og:type", "twitter:card"):
            if not soup.find("meta", attrs={"property": attr}) and not soup.find("meta", attrs={"name": attr}):
                warnings.append(f"{name}: missing {attr}")
    for tag in soup.find_all(["a", "link", "script", "img"]):
        ref = tag.get("href") or tag.get("src")
        if not ref or ref.startswith(("http://", "https://", "mailto:", "tel:", "data:", "#", "javascript:")):
            continue
        path_part = unquote(urlparse(ref).path)
        if not path_part:
            continue
        target = ROOT / path_part.lstrip("/")
        if not target.exists():
            if tag.name == "img":
                missing_images.add(ref)
            else:
                errors.append(f"{name}: broken local reference {ref}")
for url in sitemap_urls:
    parsed = urlparse(url)
    if parsed.netloc != urlparse(BASE).netloc:
        errors.append("sitemap contains foreign host: " + url)
    filename = "index.html" if parsed.path == "/" else parsed.path.lstrip("/")
    if not (ROOT / filename).exists():
        errors.append("sitemap URL has no local HTML: " + url)
indexable = [p for p in pages if p.name not in ("404.html", "thanks.html")]
if len(sitemap_urls) != len(indexable):
    errors.append(f"sitemap count {len(sitemap_urls)} != indexable HTML count {len(indexable)}")
posts = json.loads((ROOT / "blog.json").read_text(encoding="utf-8"))["posts"]
if len(list(ROOT.glob("blog-*.html"))) != len(posts):
    errors.append("generated blog article count does not match blog.json")
products = json.loads((ROOT / "products.json").read_text(encoding="utf-8"))["products"]
for product in products:
    if not (ROOT / product["url"]).exists():
        errors.append("products.json points to missing page: " + product["url"])
robots = (ROOT / "robots.txt").read_text(encoding="utf-8")
if "Sitemap: " + BASE + "/sitemap.xml" not in robots:
    errors.append("robots.txt sitemap directive mismatch")
if missing_images:
    warnings.append(f"{len(missing_images)} unique image paths were not included in the supplied attachments; verify they exist in the deployed repository images/ folder before upload")
report = [
    "Furry Pet Toys - Static SEO Validation",
    "Validated: " + CFG["lastmod"],
    f"HTML pages: {len(pages)}; indexable pages: {len(indexable)}; sitemap URLs: {len(sitemap_urls)}; products: {len(products)}; articles: {len(posts)}",
    f"Errors: {len(errors)}; warnings: {len(warnings)}",
    "",
    "ERRORS", *(["- " + x for x in errors] or ["- None"]), "",
    "WARNINGS", *(["- " + x for x in warnings] or ["- None"])
]
text = "\n".join(report) + "\n"
(ROOT / "docs/SEO-VALIDATION.txt").write_text(text, encoding="utf-8")
print(text)
sys.exit(1 if errors else 0)
