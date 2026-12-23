"""Daily Live Product Scraper & SEO Product Blog Publisher (5 real products/day per repo)."""

import argparse
import gzip
import json
import re
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

REPO_ROOT = Path(__file__).resolve().parent.parent
SITE_CFG_FILE = REPO_ROOT / "site_config.json"
PROD_LOG_FILE = REPO_ROOT / "published_products.json"
PRODUCTS_DIR = REPO_ROOT / "products"
BLOGS_DIR = REPO_ROOT / "blogs"
PRODUCTS_INDEX_FILE = REPO_ROOT / "PRODUCTS_INDEX.md"
README_FILE = REPO_ROOT / "README.md"

HEADERS = {
    "User-Agent": "AntigravitySEOProductBot/1.0 (+https://antigravity.google)",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:78] or "product-guide"


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def fetch_sitemap_urls(sitemap_url: str, max_urls: int = 3000) -> list[str]:
    visited: set[str] = set()
    urls: list[str] = []
    seen: set[str] = set()
    queue = [sitemap_url]
    while queue and len(urls) < max_urls:
        sm = queue.pop(0)
        if sm in visited:
            continue
        visited.add(sm)
        try:
            r = requests.get(sm, headers=HEADERS, timeout=20, allow_redirects=True)
            if r.status_code != 200:
                continue
            raw = r.content
            if sm.endswith(".gz") or raw[:2] == b"\x1f\x8b":
                raw = gzip.decompress(raw)
            root = ET.fromstring(raw)
            tag = _strip_ns(root.tag).lower()
            if tag == "sitemapindex":
                for child in root:
                    for sub in child:
                        if _strip_ns(sub.tag).lower() == "loc" and sub.text:
                            queue.append(sub.text.strip())
            elif tag == "urlset":
                for child in root:
                    for sub in child:
                        if _strip_ns(sub.tag).lower() == "loc" and sub.text:
                            loc = sub.text.strip()
                            if loc not in seen:
                                seen.add(loc)
                                urls.append(loc)
                                if len(urls) >= max_urls:
                                    break
        except Exception:
            continue
    return urls


def _find_product_jsonld(soup: BeautifulSoup) -> dict:
    for sc in soup.find_all("script", type="application/ld+json"):
        if not sc.string:
            continue
        try:
            data = json.loads(sc.string)
        except Exception:
            continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            item = stack.pop(0)
            if isinstance(item, dict):
                if "@graph" in item and isinstance(item["@graph"], list):
                    stack.extend(item["@graph"])
                t = item.get("@type", "")
                types = t if isinstance(t, list) else [t]
                if any(str(x).lower() == "product" for x in types):
                    return item
    return {}


def _clean_text(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "")).strip()


def _name_from_url(url: str) -> str:
    path = urllib.parse.urlparse(url).path.strip("/")
    seg = path.split("/")[-1] if path else "product"
    # Strip trailing numeric IDs like -1631001948
    seg = re.sub(r"-\d{8,}$", "", seg)
    return " ".join(w.capitalize() for w in re.split(r"[-_]+", seg) if w)


def scrape_product(url: str, cfg: dict) -> dict | None:
    try:
        r = requests.get(url, headers=HEADERS, timeout=18, allow_redirects=True)
        if r.status_code != 200 or "html" not in r.headers.get("Content-Type", "").lower():
            return None
        r.encoding = "utf-8"
        soup = BeautifulSoup(r.text, "html.parser")

        prod_ld = _find_product_jsonld(soup)
        title_tag = _clean_text(soup.title.get_text(" ")) if soup.title else ""
        h1_tag = _clean_text(soup.find("h1").get_text(" ")) if soup.find("h1") else ""
        meta_desc_el = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
        meta_desc = _clean_text(meta_desc_el.get("content", "")) if meta_desc_el else ""

        # Choose cleanest real product name
        ld_name = _clean_text(str(prod_ld.get("name", "")))
        slug_name = _name_from_url(r.url)
        brand_name = cfg.get("brand", "")
        if ld_name and len(ld_name) >= 5:
            name = ld_name
        elif h1_tag and len(h1_tag) >= 5 and brand_name.lower() not in h1_tag.lower()[:20]:
            name = h1_tag
        elif title_tag and len(title_tag) >= 5 and not title_tag.lower().startswith(brand_name.lower()):
            name = title_tag.split("|")[0].split("—")[0].strip()
        else:
            name = slug_name

        # Extract price cleanly
        price_str = ""
        offers = prod_ld.get("offers", {})
        if isinstance(offers, list) and offers:
            offers = offers[0]
        if isinstance(offers, dict) and offers.get("price"):
            cur = offers.get("priceCurrency", "NPR")
            price_str = f"{cur} {offers['price']}"
        if not price_str:
            m = re.search(r"(?:Rs\.?|NPR)\s*[\d,]+(?:\.\d+)?", meta_desc or soup.get_text(" "), re.I)
            if m:
                price_str = _clean_text(m.group(0))

        # Extract availability & SKU & brand from JSON-LD
        avail = "In Stock (Check live page)"
        if isinstance(offers, dict) and offers.get("availability"):
            av_raw = str(offers["availability"]).split("/")[-1]
            avail = re.sub(r"([a-z])([A-Z])", r"\1 \2", av_raw)
        sku = _clean_text(str(prod_ld.get("sku", "")))
        ld_brand = prod_ld.get("brand", {})
        if isinstance(ld_brand, dict):
            ld_brand = _clean_text(str(ld_brand.get("name", "")))
        else:
            ld_brand = _clean_text(str(ld_brand))

        # Extract clean product description & bullets
        ld_desc = _clean_text(str(prod_ld.get("description", "")))
        paragraphs: list[str] = []
        skip_words = ("all rights reserved", "copyright", "©", "engineered & architected", "privacy policy", "cookie")
        for p in soup.find_all("p"):
            pt = _clean_text(p.get_text(" "))
            if 45 <= len(pt) <= 500 and not any(sw in pt.lower() for sw in skip_words):
                if pt not in paragraphs:
                    paragraphs.append(pt)
            if len(paragraphs) >= 4:
                break

        bullets: list[str] = []
        for li in soup.find_all("li"):
            lt = _clean_text(li.get_text(" "))
            if 18 <= len(lt) <= 180 and not any(sw in lt.lower() for sw in skip_words):
                if lt not in bullets and not lt.startswith(("Home", "About", "Contact", "Login", "Cart")):
                    bullets.append(lt)
            if len(bullets) >= 8:
                break

        summary_desc = ld_desc or meta_desc or (paragraphs[0] if paragraphs else "")
        if len(summary_desc) > 450:
            summary_desc = summary_desc[:447].rsplit(" ", 1)[0] + "..."

        return {
            "url": r.url,
            "slug": slugify(slug_name or name),
            "name": name,
            "page_title": title_tag or name,
            "meta_description": meta_desc or f"Check details, features & Nepal availability for {name} at {brand_name}.",
            "price": price_str or "Check live price on website",
            "availability": avail,
            "sku": sku,
            "product_brand": ld_brand or brand_name,
            "description": summary_desc,
            "paragraphs": paragraphs[:3],
            "bullets": bullets[:6],
        }
    except Exception:
        return None


def build_product_blog_md(prod: dict, cfg: dict, pub_date: str) -> str:
    brand = cfg["brand"]
    site_url = cfg["site_url"]
    niche = cfg.get("niche_type", "ecommerce")
    location = cfg.get("location", "Kathmandu, Nepal")
    delivery = cfg.get("delivery_note", f"Available across Kathmandu Valley and nationwide in Nepal via {brand}.")
    disclaimer = cfg.get("disclaimer", "")

    name = prod["name"]
    pk = name.lower()
    if "nepal" not in pk:
        pk = f"{pk} price in nepal" if niche in ("medical", "herbal", "surgical") else f"{pk} nepal"

    seo_title = f"{name} — Details, Features & Price in Nepal ({pub_date[:4]})" if "nepal" not in name.lower() else f"{name} ({pub_date[:4]} Full Details & Buying Guide)"
    meta_desc = prod["meta_description"][:158].replace('"', "'")
    safe_title = seo_title.replace('"', "'")

    details_block = []
    if prod["description"]:
        details_block.append(prod["description"])
    for p in prod["paragraphs"]:
        if p not in prod["description"]:
            details_block.append(p)
    if not details_block:
        details_block.append(
            f"**{name}** is available through **{brand}** ({location}). Review verified specifications, availability, and direct ordering options on the official page below."
        )
    overview_md = "\n\n".join(details_block[:3])

    bullets_md = ""
    if prod["bullets"]:
        bullets_md = "## Key Highlights & Features\n\n" + "\n".join(f"- {b}" for b in prod["bullets"]) + "\n"

    disclaimer_md = f"\n> **Important Note:** {disclaimer}\n" if disclaimer else ""

    faqs = [
        (f"What is the price of {name} in Nepal?", f"Current listed price: {prod['price']}. Visit the official {brand} page ({prod['url']}) for live stock, offers, and delivery confirmation."),
        (f"Where can I buy or inquire about genuine {name} in Nepal?", f"You can order or request verified details directly from {brand} ({location}) at {prod['url']}."),
        (f"Is delivery or service available across Nepal?", delivery),
    ]
    faq_md = "\n\n".join(f"### {i}. {q}\n{a}" for i, (q, a) in enumerate(faqs, start=1))
    faq_schema = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                for q, a in faqs
            ],
        },
        indent=2,
        ensure_ascii=False,
    )

    sku_row = f"| **SKU / Code** | `{prod['sku']}` |\n" if prod["sku"] else ""

    return f"""---
title: "{safe_title}"
meta_description: "{meta_desc}"
slug: "/products/{prod['slug']}"
product_name: "{name.replace('"', "'")}"
price_nepal: "{prod['price']}"
primary_keyword: "{pk.replace('"', "'")}"
product_url: "{prod['url']}"
site: "{site_url}"
date: "{pub_date}"
author: "{brand} Product Team"
---

# {seo_title}

## Quick Product Summary

| Specification | Details |
|---|---|
| **Product / Service** | **{name}** |
| **Price in Nepal** | **{prod['price']}** |
| **Availability** | {prod['availability']} |
| **Brand / Supplier** | {prod['product_brand']} |
{sku_row}| **Location** | {location} |
| **Official Page** | [View Live Product & Order ↗]({prod['url']}) |

---

## Product Overview & Details

{overview_md}
{disclaimer_md}
{bullets_md}
---

## Why Choose {brand} in Nepal?

- **Verified & Authentic**: Sourced directly through **{brand}** ({location}).
- **Nepal-Wide Support**: {delivery}
- **Direct Official Link**: Always check live stock and latest Nepal pricing on the official product page: **[{prod['url']}]({prod['url']})**

---

## Frequently Asked Questions (FAQ)

{faq_md}

---

## Ready-to-Paste JSON-LD Schema

```html
<script type="application/ld+json">
{faq_schema}
</script>
```
"""


def update_indexes(cfg: dict) -> None:
    brand = cfg["brand"]
    site_url = cfg["site_url"]
    niche = cfg.get("subtitle", "SEO Product & Resource Guides")

    # 1. Rebuild PRODUCTS_INDEX.md
    prod_files = sorted(PRODUCTS_DIR.glob("*.md")) if PRODUCTS_DIR.exists() else []
    prod_rows = []
    for pf in prod_files:
        txt = pf.read_text(encoding="utf-8")
        name = pf.stem.replace("-", " ").title()
        price = ""
        url = ""
        dt = ""
        for line in txt.splitlines()[:20]:
            if line.startswith("product_name:"):
                name = line.split(":", 1)[1].strip().strip('"')
            elif line.startswith("price_nepal:"):
                price = line.split(":", 1)[1].strip().strip('"')
            elif line.startswith("product_url:"):
                url = line.split(":", 1)[1].strip().strip('"')
            elif line.startswith("date:"):
                dt = line.split(":", 1)[1].strip().strip('"')
        prod_rows.append((dt, name, price, f"./products/{pf.name}", url))
    prod_rows.sort(key=lambda x: (x[0], x[1]), reverse=True)

    p_lines = [
        f"# {brand} — Complete SEO Product Guides Index ({len(prod_rows)} Products)",
        "",
        f"Official Store: **[{site_url}]({site_url})** · Auto-updated daily (+5 fresh products/day at 8:00 AM Nepal Time).",
        "",
        "| Date | Product Name | Price in Nepal | SEO Guide | Official Link |",
        "|---|---|---|---|---|",
    ]
    for dt, name, price, rel, url in prod_rows:
        p_lines.append(f"| {dt} | **{name}** | {price} | [Read Guide]({rel}) | [View Product ↗]({url}) |")
    p_lines.append("")
    PRODUCTS_INDEX_FILE.write_text("\n".join(p_lines), encoding="utf-8")

    # 2. Rebuild README.md combining both blogs/ and latest products/
    blog_files = sorted(BLOGS_DIR.glob("*.md")) if BLOGS_DIR.exists() else []
    blog_rows = []
    for bf in blog_files:
        txt = bf.read_text(encoding="utf-8")
        title = bf.stem.replace("-", " ").title()
        pk = ""
        dt = ""
        for line in txt.splitlines()[:20]:
            if line.startswith("title:"):
                title = line.split(":", 1)[1].strip().strip('"')
            elif line.startswith("primary_keyword:"):
                pk = line.split(":", 1)[1].strip().strip('"')
            elif line.startswith("date:"):
                dt = line.split(":", 1)[1].strip().strip('"')
        blog_rows.append((dt, title, pk, f"./blogs/{bf.name}"))
    blog_rows.sort(key=lambda x: (x[0], x[1]), reverse=True)

    r_lines = [
        f"# {brand} — {niche}",
        "",
        f"Official Website: **[{site_url}]({site_url})**",
        "",
        f"Automated daily SEO content & product guide repository for **{brand}** — publishing **5 real product guides + 1 pillar SEO blog every day at 8:00 AM Nepal Time**.",
        "",
        "---",
        "",
        f"## Latest Product SEO Guides ({len(prod_rows)} live — [View Full Index](./PRODUCTS_INDEX.md))",
        "",
        "| Date | Product | Price in Nepal | Guide | Official Page |",
        "|---|---|---|---|---|",
    ]
    for dt, name, price, rel, url in prod_rows[:20]:
        r_lines.append(f"| {dt} | **{name}** | {price} | [Read Guide]({rel}) | [Order / View ↗]({url}) |")

    r_lines += [
        "",
        "---",
        "",
        f"## Pillar Buying Guides & Blogs ({len(blog_rows)} live in `blogs/`)",
        "",
        "| Date | Guide Title | Primary Keyword | Read |",
        "|---|---|---|---|",
    ]
    for dt, title, pk, rel in blog_rows[:15]:
        r_lines.append(f"| {dt} | **{title}** | `{pk}` | [Read Guide]({rel}) |")

    r_lines += ["", "---", "", f"Visit **[{brand}]({site_url})** for live inventory, verified Nepal pricing, and direct inquiries.", ""]
    README_FILE.write_text("\n".join(r_lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=None, help="Number of new products to publish")
    args = parser.parse_args()

    cfg = json.loads(SITE_CFG_FILE.read_text(encoding="utf-8"))
    count = args.count if args.count is not None else int(cfg.get("count_per_day", 5))
    pub_date = datetime.now(ZoneInfo("Asia/Kathmandu")).strftime("%Y-%m-%d")

    log = json.loads(PROD_LOG_FILE.read_text(encoding="utf-8")) if PROD_LOG_FILE.exists() else {"published_urls": [], "history": []}
    published_norm = {u.rstrip("/").lower() for u in log.get("published_urls", [])}

    PRODUCTS_DIR.mkdir(parents=True, exist_ok=True)
    existing_slugs = {p.stem for p in PRODUCTS_DIR.glob("*.md")}

    all_urls = fetch_sitemap_urls(cfg["sitemap_url"], max_urls=3000)
    url_filter = cfg.get("url_filter", "/product/")
    exclude_patterns = cfg.get(
        "exclude_patterns",
        ["/cart", "/checkout", "/login", "/contact", "/about", "/privacy", "/terms"],
    )
    skip_suffixes = ("/price", "/price-in-nepal", "/specs", "/benefits", "/reviews", "/faq", "/blog", "/blogs")

    candidates = []
    for u in all_urls:
        low = u.rstrip("/").lower()
        if low in published_norm:
            continue
        if url_filter and url_filter not in u:
            continue
        if any(ex in low for ex in exclude_patterns):
            continue
        if low.endswith(skip_suffixes):
            continue
        if low == cfg["site_url"].rstrip("/").lower():
            continue
        candidates.append(u)

    created = 0
    for u in candidates:
        if created >= count:
            break
        prod = scrape_product(u, cfg)
        if not prod:
            continue
        if prod["url"].rstrip("/").lower() in published_norm or prod["slug"] in existing_slugs:
            continue
        md = build_product_blog_md(prod, cfg, pub_date)
        out_file = PRODUCTS_DIR / f"{prod['slug']}.md"
        out_file.write_text(md, encoding="utf-8")
        existing_slugs.add(prod["slug"])
        published_norm.add(u.rstrip("/").lower())
        published_norm.add(prod["url"].rstrip("/").lower())
        log["published_urls"].append(prod["url"])
        log["history"].append({"date": pub_date, "name": prod["name"], "file": f"products/{prod['slug']}.md", "url": prod["url"]})
        created += 1
        print(f"  + [{created}/{count}] products/{prod['slug']}.md ({prod['price']})")

    PROD_LOG_FILE.write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8")
    update_indexes(cfg)
    print(f"DONE {cfg['brand']}: published {created} new product SEO blogs (total live: {len(existing_slugs)})")


if __name__ == "__main__":
    main()
