#!/usr/bin/env python3
"""Shopify -> ChatGPT feed. Source: straightandcurly.com.au/products.json (public, no auth, no paid API)."""
import urllib.request, json, csv, re, html
rows=[]; page=1
while True:
    req=urllib.request.Request(f"https://straightandcurly.com.au/products.json?limit=250&page={page}",headers={"User-Agent":"StraightAndCurlyFeed/2.0"})
    data=json.load(urllib.request.urlopen(req,timeout=60))
    if not data["products"]: break
    for p in data["products"]:
        desc=html.unescape(re.sub(r"<[^>]+>"," ",p.get("body_html") or "")).replace("\xa0"," ")
        desc=re.sub(r"\s+"," ",desc).strip()
        bc=re.search(r"Barcode:\s*(\d{8,14})",desc)
        img=(p["images"][0]["src"] if p.get("images") else "")
        if not img: continue
        for v in p["variants"]:
            price=float(v["price"]); comp=float(v["compare_at_price"]) if v.get("compare_at_price") else None
            kg=(v.get("grams") or 0)/1000
            ship=10 if kg<=5 else 18 if kg<=10 else 30
            title=p["title"] if v["title"]=="Default Title" else f"{p['title']} - {v['title']}"
            rows.append({"item_id":v["id"],"title":title[:150],"description":(desc or title)[:5000],
             "url":f"https://straightandcurly.com.au/products/{p['handle']}","brand":p.get("vendor") or "Straight & Curly",
             "seller_name":"Straight & Curly","image_url":img,
             "price":f"{(comp if comp and comp>price else price):.2f} AUD","sale_price":f"{price:.2f} AUD" if comp and comp>price else "",
             "availability":"in_stock" if v.get("available") else "out_of_stock","condition":"new",
             "gtin":bc.group(1) if bc else "","mpn":v.get("sku") or "","target_countries":'["AU"]',"store_country":"AU",
             "seller_url":"https://straightandcurly.com.au","shipping_price":f"{ship:.2f} AUD",
             "shipping":"Australia Post Parcel Post only; $10 up to 5kg, $18 over 5kg to 10kg, $30 over 10kg; no free shipping, no express; dispatch 1-2 business days, transit 2-8 business days; support@straightandcurly.com.au",
             "accepts_returns":"false","accepts_exchanges":"false",
             "return_policy":"https://straightandcurly.com.au/policies/refund-policy",
             "seller_privacy_policy":"https://straightandcurly.com.au/policies/privacy-policy",
             "seller_tos":"https://straightandcurly.com.au/policies/terms-of-service","is_eligible_search":"true"})
    page+=1
assert len(rows)>2000, f"guard: only {len(rows)} rows, refusing to write"
with open("feed.csv","w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print(len(rows),"rows,",sum(r["availability"]=="in_stock" for r in rows),"in stock")
