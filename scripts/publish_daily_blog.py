"""Daily automated SEO blog publisher (1 new blog post per day at 8:00 AM Nepal Time)."""

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

REPO_ROOT = Path(__file__).resolve().parent.parent
QUEUE_FILE = REPO_ROOT / "blog_queue.json"
LOG_FILE = REPO_ROOT / "published_log.json"
BLOGS_DIR = REPO_ROOT / "blogs"
README_FILE = REPO_ROOT / "README.md"


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:72] or "seo-guide"


def build_article(item: dict, profile: dict, site_url: str, pub_date: str) -> tuple[str, str]:
    pk = item["Primary Keyword"].strip()
    sec_raw = item.get("Secondary Keywords", "")
    sec_list = [s.strip() for s in sec_raw.split(",") if s.strip()]
    title = item["Suggested Blog Title"].strip()
    meta = item["Meta Description"].strip()[:158]
    money_page = item.get("Internal Link Target (Money Page)") or site_url
    slug = slugify(pk)
    brand = profile.get("brand", site_url)
    cta = profile.get("cta", f"Visit {brand} at {site_url}.")
    eeat = profile.get("eeat_note", "")

    sec_yaml = "\n".join(f'  - "{s}"' for s in sec_list) if sec_list else f'  - "{pk} nepal"'
    site_domain = site_url.replace("https://", "").replace("http://", "").strip("/")

    if "bhagwatimedicare" in site_domain:
        body_sections = f"""## Why Choosing the Right {pk.title()} Matters in Nepal

Finding reliable **{pk}** in Nepal requires balancing medical-grade accuracy, local after-sales warranty, and fast delivery across Kathmandu Valley and outside-valley cities. Many buyers end up paying more over time when they purchase unverified units without spare parts or service support.

> **Medical Disclaimer:** {eeat}

---

## Key Buying Factors to Compare Before Ordering

| Factor | What to Look For | Why It Matters in Nepal |
|---|---|---|
| **Quality & Certification** | Verified medical-grade build & accuracy specs | Ensures safe, consistent readings or therapy at home |
| **Power & Portability** | Inverter/UPS compatibility or rechargeable battery | Essential during power fluctuations or home transport |
| **Included Accessories** | Complete starter kit (masks, cables, manuals) | Ready to use immediately upon delivery |
| **Local Warranty & Spares** | Kathmandu-based supplier support & consumables | Saves replacement cost and downtime |

👉 **Check live Nepal pricing, availability & warranty details:**
- [Official Product / Category Page — {brand}]({money_page})
- [Browse All Medical Equipment at {brand}]({site_url})

---

## Step-by-Step Buyer Checklist

1. **Confirm Doctor Specifications**: Match capacity, size, or clinical rating to your physician's advice.
2. **Verify Genuine Packaging & Seal**: Inspect brand labels, warranty card, and accessories on delivery.
3. **Ask About Spare Parts & Maintenance**: Confirm filter, mask, or consumable availability in Kathmandu.
4. **Compare Total Ownership Cost**: Factor in warranty, consumables, and delivery support—not only upfront price.
"""
        faqs = [
            (f"Where can I buy genuine {pk} with delivery in Nepal?", f"You can check updated Nepal prices, product specifications, and local warranty support directly at {brand} ({money_page})."),
            (f"What should I check before buying {pk}?", "Always verify medical-grade accuracy, included accessories, inverter/battery compatibility, and local after-sales warranty in Nepal."),
            (f"Does {brand} deliver outside Kathmandu Valley?", f"Yes, {brand} supports home delivery inside Kathmandu Valley as well as major cities across Nepal."),
        ]
    elif "bjsconstruction" in site_domain:
        body_sections = f"""## Understanding {pk.title()} in Nepal

Whether you are starting residential construction or applying for municipal building permit approval (**Naksa Pass**), following Nepal's **National Building Code (NBC)** and local **EBPS** rules from day one saves months of rework and unexpected costs.

> **Engineering Note:** {eeat}

---

## Essential Requirements & Compliance Overview

| Stage | Key Requirement | Practical Tip |
|---|---|---|
| **Land & Legal Docs** | Lalpurja, Napi Naksa trace, Citizenship & Malpot receipt | Ensure names and plot area match across all documents |
| **Technical Drawings** | Architectural, structural & municipal setback compliance | Must be prepared by an NEC-registered engineer/architect |
| **EBPS Portal Filing** | Online upload + ward Charkilla & 15-day public notice | Check road Right-of-Way (ROW) and GCR/FAR before designing |
| **Site Execution** | Tested steel/cement, proper curing & engineering supervision | Follow milestone BOQ checks from foundation to finishing |

👉 **Get expert engineering & EBPS Naksa Pass assistance:**
- [Dedicated Service Guide — {brand}]({money_page})
- [Explore Construction & Design Services at {brand}]({site_url})

---

## Practical Checklist to Avoid Approval Delays

1. Verify exact municipal road setback and height limits before finalizing architectural sketches.
2. Conduct soil assessment on soft or filled plots before structural footing design.
3. Keep digital PDFs and AutoCAD files formatted strictly to municipal EBPS checklist rules.
4. Obtain plinth-level approval (DPC pass) before pouring superstructure columns.
"""
        faqs = [
            (f"How long does {pk} typically take in Nepal?", "When land documents and NBC-compliant architectural and structural drawings are complete, municipal review typically takes 30 to 45 days including the 15-day ward notice."),
            (f"Who can help with {pk}?", f"An NEC-registered engineering team like {brand} ({money_page}) handles design, structural analysis, EBPS portal submission, and construction supervision."),
            ("Why is following Nepal National Building Code (NBC) mandatory?", "NBC seismic design rules protect families during earthquakes and are legally required to obtain municipal Naksa Pass and Nirman Sampanna completion certificates."),
        ]
    elif "nrenterprisees" in site_domain:
        body_sections = f"""## Patient Education Overview: {pk.title()}

Clear, responsible healthcare information helps patients, caregivers, and pharmacies handle medicines safely in Nepal. Below is a practical safety and product-verification checklist related to **{pk}**.

> **Important Medical Disclaimer:** {eeat}

---

## 5 Essential Safety Checks for Every Medicine

| Safety Check | What to Verify | Why It Matters |
|---|---|---|
| **Prescription Match** | Brand name, generic composition & exact strength (mg/ml) | Prevents accidental under- or over-dosing |
| **Expiry & Batch** | Intact foil blister, clear batch number & valid expiry | Protects potency in Nepal's heat and humidity |
| **Dosage Timing** | Before/after meals & exact duration prescribed | Maximizes effectiveness and reduces side effects |
| **Proper Storage** | Cool, dry shelf away from bathroom steam & sunlight | Prevents moisture degradation |
| **Doctor Consultation** | Report allergies, pregnancy, or other ongoing medicines | Prevents dangerous drug interactions |

👉 **View official product listing & verified distributor information:**
- [Product Specification Page — {brand}]({money_page})
- [Browse Official Catalogue at {brand}]({site_url})

---

## Responsible Use Reminder

- Complete the full prescribed duration unless your doctor instructs otherwise.
- Never share prescription tablets with friends or family members even if symptoms feel similar.
- Keep all medicines securely out of reach of children.
"""
        faqs = [
            (f"Where can I check verified product information for {pk} in Nepal?", f"You can review official pack and product specifications on {brand} ({money_page}) and confirm dosage instructions with your licensed doctor or pharmacist."),
            ("Can I change or stop a prescribed medicine once I feel better?", "No. Always consult your prescribing doctor before stopping or adjusting any prescription medicine, especially antibiotics or long-term therapy."),
            ("How should medicines be stored in Nepal's climate?", "Keep tablets and capsules in their original sealed blister packs inside a cool, dry cabinet below 25-30°C, away from bathrooms and direct sunlight."),
        ]
    elif "bhagwatisergical" in site_domain:
        body_sections = f"""## B2B Procurement & Rental Guide: {pk.title()}

Hospitals, polyclinics, nursing homes, and home-recovery families in Kathmandu need dependable sourcing for **{pk}**. Choosing durable medical-grade equipment with local spare parts and flexible rental options lowers both upfront and maintenance costs.

> **Procurement Note:** {eeat}

---

## Key Specifications & Evaluation Table

| Evaluation Criteria | Recommended Standard | Benefit |
|---|---|---|
| **Material Grade** | Medical-grade stainless steel / powder-coated frame | Resists rust, disinfectants & autoclave cycles |
| **Patient Safety** | Lockable wheels, sturdy rails & ergonomic design | Minimizes ward transfer & fall risks |
| **Buy vs. Rent Option** | Purchase for clinics; monthly rental for short home recovery | Optimizes capital & temporary care budgets |
| **After-Sales Support** | Kathmandu stock for wheels, mattresses & spare kits | Zero operational downtime |

👉 **Request wholesale clinic quotes or Kathmandu rental availability:**
- [Direct Category / Product Page — {brand}]({money_page})
- [Explore {brand} Full Catalogue]({site_url})

---

## Quick Checklist Before Ordering

1. Confirm exact ward dimensions, load capacity, and sterilization compatibility.
2. Ask for bulk/institutional pricing when equipping multiple beds or clinic rooms.
3. Verify delivery, installation, and pickup terms for Kathmandu Valley equipment rentals.
"""
        faqs = [
            (f"Where can hospitals or families source {pk} in Nepal?", f"{brand} ({money_page}) supplies hospital furniture, surgical instruments, and home-care equipment rentals across Kathmandu and Nepal."),
            ("Is renting medical equipment better than buying for short-term recovery?", "Yes. For 1 to 3 months of post-surgery home care, renting hospital beds or mobility equipment is usually much more economical than purchasing new."),
        ]
    elif "kamalshreeherbal" in site_domain:
        body_sections = f"""## Natural Nepali Ayurvedic Guide: {pk.title()}

Everyday pollution, hard tap water, and harsh chemical cleansers strip away natural scalp and skin barriers. A gentle, consistent herbal routine focused on **{pk}** supports healthier skin and hair naturally without synthetic sulfates.

> **Skincare Tip:** {eeat}

---

## Routine & Ingredient Guide

| Step | Natural Approach | Frequency |
|---|---|---|
| **Gentle Cleansing** | Handcrafted herbal soap or sulfate-free herbal shampoo | Daily (skin) / 2–3x weekly (scalp) |
| **Botanical Nourishment** | Herbal oil massage (such as Himalayan rosemary) | 2x per week before washing |
| **Hydration & Protection** | Lukewarm water rinse + light moisturizer & sun protection | Every day |

👉 **Shop authentic handcrafted Nepali herbal products:**
- [Featured Product / Guide Page — {brand}]({money_page})
- [Explore All Herbal Care at {brand}]({site_url})

---

## 4 Tips for Best Results with Herbal Products

1. **Stay Consistent for 4–8 Weeks**: Plant-based formulations work gently and steadily.
2. **Avoid Very Hot Water**: Lukewarm water preserves natural moisture in skin and hair shafts.
3. **Store Handcrafted Soaps Dry**: Use a draining soap dish so natural glycerin bars last twice as long.
4. **Patch-Test New Botanicals**: Test briefly on the inner wrist if you have very sensitive skin.
"""
        faqs = [
            (f"Where can I buy authentic {pk} in Nepal?", f"You can order handcrafted natural soaps, herbal oils, and shampoos directly from {brand} ({money_page})."),
            ("How long do natural herbal skincare and haircare routines take to show results?", "Most users notice softer texture within 2 weeks and clearer, stronger results after 6 to 8 weeks of consistent gentle use."),
        ]
    else:
        body_sections = f"""## Public Health Citizen Guide: {pk.title()}

Access to timely, accurate public health information helps every household in **Rautamai Rural Municipality** stay healthy and utilize free government health services across all wards.

> **Official Health Notice:** {eeat}

---

## Key Public Health Information Overview

| Area | Citizen Guidance |
|---|---|
| **Where to Visit** | Your nearest ward Health Post, Basic Health Service Center, or Municipal Health Office |
| **Cost of Basic Services** | Government-listed essential medicines, ANC/PNC checkups & routine childhood vaccines are free |
| **Documents to Carry** | Citizenship / Birth Registration, Maternal-Child Health Card, or Health Insurance Card |
| **When to Seek Urgent Care** | High fever, breathing difficulty, dehydration, or pregnancy danger signs—visit immediately |

👉 **Official Municipal Health Resources:**
- [Official Service / Directory Page — {brand}]({money_page})
- [Rautamai Health Portal Home]({site_url})

---

## Community Prevention Checklist

1. Drink boiled or properly filtered safe water, especially during monsoon season.
2. Complete all scheduled childhood vaccinations and maternal health checkups on time.
3. Keep household surroundings clean and free of stagnant water to prevent vector-borne illness.
"""
        faqs = [
            (f"Where can citizens get official updates on {pk}?", f"Visit the official {brand} portal ({money_page}) or contact your nearest ward health post."),
            ("Are basic maternal and childhood health services free at ward health posts?", "Yes. Routine childhood immunizations, basic ANC checkups, and government-listed essential medicines are provided free of charge."),
        ]

    faq_md = "\n\n".join(f"### {i}. {q}\n{a}" for i, (q, a) in enumerate(faqs, start=1))
    faq_schema = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": q,
                    "acceptedAnswer": {"@type": "Answer", "text": a},
                }
                for q, a in faqs
            ],
        },
        indent=2,
        ensure_ascii=False,
    )

    safe_title = title.replace('"', "'")
    safe_meta = meta.replace('"', "'")
    md = f"""---
title: "{safe_title}"
meta_description: "{safe_meta}"
slug: "/blog/{slug}"
primary_keyword: "{pk}"
secondary_keywords:
{sec_yaml}
site: "{site_url}"
internal_links:
  - "{money_page}"
date: "{pub_date}"
author: "{brand} Editorial Team"
---

# {title}

{body_sections}

---

## Frequently Asked Questions (FAQ)

{faq_md}

---

> {cta}

## Ready-to-Paste JSON-LD Schema

```html
<script type="application/ld+json">
{faq_schema}
</script>
```
"""
    return f"{slug}.md", md


def rebuild_readme(queue_data: dict, published_slugs: set[str]) -> None:
    prof = queue_data.get("profile", {})
    site = queue_data.get("site", "")
    site_url = site if site.startswith("http") else f"https://{site}/"
    brand = prof.get("brand", site)
    niche = prof.get("niche", "SEO Resource Guides")
    blogs_q = queue_data.get("blogs", [])

    post_files = sorted(BLOGS_DIR.glob("*.md"))
    post_rows = []
    for pf in post_files:
        txt = pf.read_text(encoding="utf-8")
        title = pf.stem.replace("-", " ").title()
        pk = ""
        dt = ""
        for line in txt.splitlines()[:20]:
            if line.startswith("title:"):
                title = line.split(":", 1)[1].strip().strip('"')
            elif line.startswith("primary_keyword:"):
                pk = line.split(":", 1)[1].strip().strip('"')
            elif line.startswith("date:"):
                dt = line.split(":", 1)[1].strip().strip('"')
        post_rows.append((dt, title, pk, f"./blogs/{pf.name}"))
    post_rows.sort(key=lambda x: (x[0], x[1]), reverse=True)

    lines = [
        f"# {brand} — {niche}",
        "",
        f"Official Website: **[{site_url}]({site_url})**",
        "",
        f"Automated daily SEO documentation & guide repository for **{brand}** (1 fresh guide published daily at 8:00 AM Nepal Time).",
        "",
        "---",
        "",
        f"## Published SEO Guides ({len(post_rows)} live in `blogs/`)",
        "",
        "| Date | Guide Title | Primary Keyword | Read |",
        "|---|---|---|---|",
    ]
    for dt, title, pk, rel in post_rows:
        lines.append(f"| {dt} | **{title}** | `{pk}` | [Read Guide]({rel}) |")

    pending = [b for b in blogs_q if slugify(b["Primary Keyword"]) not in published_slugs]
    lines += [
        "",
        "---",
        "",
        f"## Upcoming Queue ({len(pending)} topics scheduled)",
        "",
        "See [`BLOG_ROADMAP.md`](./BLOG_ROADMAP.md) for the full roadmap.",
        "",
        "| # | Target Topic | Official Resource Page |",
        "|---:|---|---|",
    ]
    for idx, b in enumerate(pending[:10], start=1):
        mp = b.get("Internal Link Target (Money Page)", site_url)
        lines.append(f"| {idx} | `{b['Primary Keyword']}` | [{mp}]({mp}) |")

    lines += ["", "---", "", f"Visit **[{brand}]({site_url})** for official services, pricing & direct inquiries.", ""]
    README_FILE.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="Preview next blog without writing files")
    args = parser.parse_args()

    queue_data = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
    prof = queue_data.get("profile", {})
    site = queue_data.get("site", "")
    site_url = site if site.startswith("http") else f"https://{site}/"
    blogs = queue_data.get("blogs", [])

    pub_log = json.loads(LOG_FILE.read_text(encoding="utf-8")) if LOG_FILE.exists() else {"published": []}
    published_slugs = set(pub_log.get("published", []))

    existing_keywords: set[str] = set()
    BLOGS_DIR.mkdir(parents=True, exist_ok=True)
    for pf in BLOGS_DIR.glob("*.md"):
        published_slugs.add(pf.stem)
        for line in pf.read_text(encoding="utf-8").splitlines()[:20]:
            if line.startswith("primary_keyword:"):
                existing_keywords.add(line.split(":", 1)[1].strip().strip('"').lower())

    next_item = None
    for item in blogs:
        pk = item["Primary Keyword"].strip()
        sl = slugify(pk)
        if sl in published_slugs or pk.lower() in existing_keywords or (BLOGS_DIR / f"{sl}.md").exists():
            continue
        next_item = item
        break

    if not next_item:
        print("QUEUE_COMPLETE: All queued blog topics are already published!")
        return

    pub_date = datetime.now(ZoneInfo("Asia/Kathmandu")).strftime("%Y-%m-%d")
    filename, md_content = build_article(next_item, prof, site_url, pub_date)

    if args.dry_run:
        print(f"DRY_RUN OK -> Next post: blogs/{filename} | Title: {next_item['Suggested Blog Title']}")
        return

    (BLOGS_DIR / filename).write_text(md_content, encoding="utf-8")
    published_slugs.add(Path(filename).stem)
    pub_log["published"] = sorted(published_slugs)
    pub_log["last_published"] = {
        "date": pub_date,
        "file": f"blogs/{filename}",
        "keyword": next_item["Primary Keyword"],
    }
    LOG_FILE.write_text(json.dumps(pub_log, indent=2, ensure_ascii=False), encoding="utf-8")

    rebuild_readme(queue_data, published_slugs)
    print(f"PUBLISHED: blogs/{filename} ({len(md_content)} bytes)")


if __name__ == "__main__":
    main()
