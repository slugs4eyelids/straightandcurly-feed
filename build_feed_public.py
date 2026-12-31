#!/usr/bin/env python3
"""Shopify -> ChatGPT/OpenAI product feed.
Source: straightandcurly.com.au/products.json (public, no auth, no paid API)
plus gtin_map.json (variant id -> Shopify Admin barcode, refreshed locally by
refresh_gtin_map.py; description Barcode is fallback for new products).
GTINs are check-digit validated; leading zeros stripped in source data are
restored only when padding makes the check digit valid. Invalid GTINs omitted.
Products with no image are excluded: image_url is required by the spec and
no placeholder/fake image is sent. They are counted in the run output.
"""
import urllib.request, json, csv, re, html, os

def gtin_valid(g):
    if not g.isdigit() or len(g) not in (8, 12, 13, 14):
        return False
    d = [int(c) for c in g]
    s = sum(x * (3 if i % 2 == 0 else 1) for i, x in enumerate(reversed(d[:-1])))
    return (10 - s % 10) % 10 == d[-1]

def clean_gtin(raw):
    """First valid GTIN from a possibly comma-joined barcode value, else ''."""
    for cand in re.split(r"[,\s;]+", str(raw or "")):
        cand = "".join(c for c in cand if c.isdigit())
        if gtin_valid(cand):
            return cand
        for length in (12, 13, 14):
            if 0 < len(cand) < length and gtin_valid(cand.zfill(length)):
                return cand.zfill(length)
    return ""

gtin_map = {}
map_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gtin_map.json")
if os.path.exists(map_path):
    gtin_map = json.load(open(map_path))

rows = []
no_image_products = 0
page = 1
while True:
    req = urllib.request.Request(
        f"https://straightandcurly.com.au/products.json?limit=250&page={page}",
        headers={"User-Agent": "StraightAndCurlyFeed/3.0"})
    data = json.load(urllib.request.urlopen(req, timeout=60))
    if not data["products"]:
        break
    for p in data["products"]:
        desc = html.unescape(re.sub(r"<[^>]+>", " ", p.get("body_html") or "")).replace("\xa0", " ")
        desc = re.sub(r"\s+", " ", desc).strip()
        bc = re.search(r"Barcode:\s*([\d,]{8,})", desc)
        desc_gtin = clean_gtin(bc.group(1)) if bc else ""
        images = [i["src"] for i in p.get("images") or [] if i.get("src")]
        if not images:
            no_image_products += 1
            continue
        multi = len(p["variants"]) > 1
        option_names = [o["name"] for o in p.get("options") or []]
        for v in p["variants"]:
            price = float(v["price"])
            comp = float(v["compare_at_price"]) if v.get("compare_at_price") else None
            kg = (v.get("grams") or 0) / 1000
            ship = 10 if kg <= 2 else 15 if kg <= 5 else 20 if kg <= 10 else 30
            title = p["title"] if v["title"] == "Default Title" else f"{p['title']} - {v['title']}"
            gtin = clean_gtin((gtin_map.get(str(v["id"])) or {}).get("gtin")) or desc_gtin
            variant_dict = {}
            if multi:
                for i, name in enumerate(option_names):
                    val = v.get(f"option{i+1}")
                    if val and name.lower() not in ("title",):
                        variant_dict[name] = val
                if not variant_dict:
                    variant_dict = {"Variant": v["title"]}
            url = f"https://straightandcurly.com.au/products/{p['handle']}"
            if multi:
                url += f"?variant={v['id']}"
            rows.append({
                "item_id": v["id"], "title": title[:150],
                "description": (desc or title)[:5000],
                "url": url, "brand": (p.get("vendor") or "Straight & Curly")[:70],
                "seller_name": "Straight & Curly", "image_url": images[0],
                "additional_image_urls": ",".join(u.replace(",", "%2C") for u in images[1:11]),
                "price": f"{(comp if comp and comp > price else price):.2f} AUD",
                "sale_price": f"{price:.2f} AUD" if comp and comp > price else "",
                "availability": "in_stock" if v.get("available") else "out_of_stock",
                "condition": "new",
                "group_id": p["id"] if multi else "",
                "listing_has_variations": "true" if multi else "",
                "variant_dict": json.dumps(variant_dict) if multi else "",
                "product_category": p.get("product_type") or "",
                "gtin": gtin, "mpn": v.get("sku") or "",
                "target_countries": '["AU"]', "store_country": "AU",
                "seller_url": "https://straightandcurly.com.au",
                "shipping_price": f"{ship:.2f} AUD",
                "accepts_returns": "false", "accepts_exchanges": "false",
                "return_policy": "https://straightandcurly.com.au/policies/refund-policy",
                "seller_privacy_policy": "https://straightandcurly.com.au/policies/privacy-policy",
                "seller_tos": "https://straightandcurly.com.au/policies/terms-of-service",
                "is_eligible_search": "true"})
    page += 1

assert len(rows) > 2000, f"guard: only {len(rows)} rows, refusing to write"
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "feed.csv")
with open(out, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
print(len(rows), "rows,", sum(r["availability"] == "in_stock" for r in rows), "in stock,",
      sum(bool(r["gtin"]) for r in rows), "valid GTIN,",
      sum(bool(r["additional_image_urls"]) for r in rows), "with additional images,",
      sum(bool(r["group_id"]) for r in rows), "variant rows,",
      no_image_products, "no-image products excluded")
