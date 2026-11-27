#!/usr/bin/env python3
"""
Universal Local Headless Price Tracker
Zero dependencies. Uses system Chromium/Chrome to render full DOM and bypass bot blocks.
Extracts prices from Amazon, eBay, and any site with Schema.org JSON-LD or OpenGraph tags.
"""

import sys
import os
import json
import subprocess
import re
import argparse
import shutil
from html import unescape
from datetime import datetime, timezone
from urllib.parse import urlparse, quote_plus

# Storage directory
DATA_DIR = os.path.expanduser("~/.local/share/price-tracker")
DEFAULT_HISTORY_FILE = os.path.join(DATA_DIR, "history.json")

def find_browser_binary() -> str:
    """Finds an available Chromium/Chrome executable on the system."""
    env_bin = os.environ.get("CHROME_BIN")
    if env_bin and os.path.isfile(env_bin) and os.access(env_bin, os.X_OK):
        return env_bin
        
    candidates = [
        "chromium",
        "chromium-browser",
        "google-chrome",
        "google-chrome-stable",
        "brave-browser",
        "microsoft-edge"
    ]
    for name in candidates:
        path = shutil.which(name)
        if path:
            return path
            
    # Common Linux paths
    common_paths = [
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/usr/bin/google-chrome"
    ]
    for cp in common_paths:
        if os.path.exists(cp) and os.access(cp, os.X_OK):
            return cp
            
    raise RuntimeError("No Chromium/Chrome binary found. Please install Chromium or set CHROME_BIN.")

def fetch_rendered_dom(url: str, timeout_sec: int = 25) -> str:
    """Renders page using headless browser and dumps completed DOM."""
    browser_bin = find_browser_binary()
    cmd = [
        browser_bin,
        "--headless=new",
        "--no-sandbox",
        "--disable-gpu",
        "--disable-dev-shm-usage",
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "--dump-dom",
        url
    ]
    
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_sec)
        if res.returncode != 0:
            raise RuntimeError(f"Browser failed (code {res.returncode}): {res.stderr[:200]}")
        return res.stdout
    except subprocess.TimeoutExpired:
        raise TimeoutError(f"Rendering {url} timed out after {timeout_sec}s.")

def parse_schema_org_json_ld(html: str) -> dict:
    """Extracts Product and Offer data from standard Schema.org JSON-LD scripts."""
    scripts = re.findall(r'<script[^>]*type=[\"\\\']application/ld\+json[\"\\\'][^>]*>(.*?)</script>', html, re.DOTALL | re.I)
    for s in scripts:
        try:
            data = json.loads(s.strip())
            items = data if isinstance(data, list) else [data]
            for item in items:
                # Check for graph
                if "@graph" in item and isinstance(item["@graph"], list):
                    items.extend(item["@graph"])
                    continue
                if item.get("@type") in ["Product", "IndividualProduct"]:
                    title = item.get("name")
                    offers = item.get("offers", {})
                    if isinstance(offers, list) and offers:
                        offers = offers[0]
                    price = offers.get("price") or offers.get("lowPrice")
                    currency = offers.get("priceCurrency", "")
                    if title and price is not None:
                        return {
                            "title": title,
                            "price": float(str(price).replace(",", "")),
                            "currency": currency,
                            "price_display": f"{currency} {price}".strip()
                        }
        except Exception:
            continue
    return {}

def parse_opengraph_meta(html: str) -> dict:
    """Extracts OpenGraph title and price meta tags."""
    title_m = re.search(r'<meta[^>]+property=[\"\\\']og:title[\"\\\'][^>]+content=[\"\\\'](.*?)[\"\\\']', html, re.I)
    price_m = re.search(r'<meta[^>]+property=[\"\\\']product:price:amount[\"\\\'][^>]+content=[\"\\\'](.*?)[\"\\\']', html, re.I)
    curr_m = re.search(r'<meta[^>]+property=[\"\\\']product:price:currency[\"\\\'][^>]+content=[\"\\\'](.*?)[\"\\\']', html, re.I)
    
    if title_m and price_m:
        title = unescape(title_m.group(1)).strip()
        try:
            price = float(price_m.group(1).replace(",", ""))
            curr = curr_m.group(1) if curr_m else ""
            return {
                "title": title,
                "price": price,
                "currency": curr,
                "price_display": f"{curr} {price}".strip()
            }
        except Exception:
            pass
    return {}

def parse_amazon_product(html: str, url: str) -> dict:
    """Specialized parser for Amazon product pages."""
    title_match = re.search(r'<span[^>]*id=\"productTitle\"[^>]*>(.*?)</span>', html, re.DOTALL)
    title = unescape(title_match.group(1)).strip() if title_match else None
    
    price_match = re.search(r'<span[^>]*class=\"(?:a-offscreen|a-price-whole)\"[^>]*>(?:<span[^>]*class=\"a-price-symbol\"[^>]*>[^<]*</span>)?([£$€]?[\d,]+\.?\d*)</span>', html)
    price_str = price_match.group(1) if price_match else None
    
    price_val = None
    if price_str:
        num = re.sub(r'[^\d.]', '', price_str)
        try:
            price_val = float(num)
        except ValueError:
            pass
            
    asin_match = re.search(r'/dp/([A-Z0-9]{10})', url)
    asin = asin_match.group(1) if asin_match else "UNKNOWN"
    
    domain = urlparse(url).netloc or "amazon.co.uk"
    canonical_url = f"https://{domain}/dp/{asin}" if asin != "UNKNOWN" else url
    
    return {
        "id": asin,
        "title": title or "Amazon Product",
        "price": price_val,
        "price_display": price_str or "Unavailable",
        "url": canonical_url,
        "source": "amazon",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

def parse_amazon_search(html: str, domain: str = "amazon.co.uk", filter_keyword: str = None) -> list:
    """Parses Amazon search results."""
    card_pattern = re.compile(
        r'<div[^>]+data-asin=\"([A-Z0-9]{10})\"[^>]*>(.*?)</div>(?=\s*<div[^>]+data-asin|\s*<div class=\"s-pagination|$)',
        re.DOTALL
    )
    products = []
    seen = set()
    
    for match in card_pattern.finditer(html):
        asin = match.group(1)
        if not asin or asin in seen:
            continue
            
        content = match.group(2)
        title_match = re.search(r'<h2[^>]*>.*?<span[^>]*>(.*?)</span>.*?</h2>', content, re.DOTALL)
        if not title_match:
            continue
        title = unescape(re.sub(r'<[^>]+>', '', title_match.group(1)).strip())
        
        if not title or len(title) < 8 or "sponsored" in title.lower():
            continue
        if filter_keyword and filter_keyword.lower() not in title.lower():
            continue
            
        price_match = re.search(r'<span class=\"a-offscreen\">([£$€][\d,]+\.?\d*)</span>', content)
        price_str = price_match.group(1) if price_match else None
        price_val = None
        if price_str:
            try:
                price_val = float(re.sub(r'[^\d.]', '', price_str))
            except ValueError:
                pass
                
        products.append({
            "id": asin,
            "title": title,
            "price": price_val,
            "price_display": price_str or "Unavailable",
            "url": f"https://{domain}/dp/{asin}",
            "source": "amazon",
            "timestamp": datetime.now(timezone.utc).isoformat()
        })
        seen.add(asin)
        
    return products

def get_product_details(url: str) -> dict:
    """Extracts product information from any e-commerce URL."""
    html = fetch_rendered_dom(url)
    parsed_url = urlparse(url)
    
    # 1. Specialized Amazon parser
    if "amazon." in parsed_url.netloc:
        return parse_amazon_product(html, url)
        
    # 2. Universal Schema.org JSON-LD
    schema_data = parse_schema_org_json_ld(html)
    if schema_data and schema_data.get("title") and schema_data.get("price") is not None:
        return {
            "id": url,
            "title": schema_data["title"],
            "price": schema_data["price"],
            "price_display": schema_data["price_display"],
            "url": url,
            "source": parsed_url.netloc,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    # 3. OpenGraph tags
    og_data = parse_opengraph_meta(html)
    if og_data and og_data.get("title") and og_data.get("price") is not None:
        return {
            "id": url,
            "title": og_data["title"],
            "price": og_data["price"],
            "price_display": og_data["price_display"],
            "url": url,
            "source": parsed_url.netloc,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    # Fallback title
    title_m = re.search(r'<title>(.*?)</title>', html, re.I)
    title = unescape(title_m.group(1)).strip() if title_m else "Unknown Product"
    return {
        "id": url,
        "title": title,
        "price": None,
        "price_display": "Could not parse price automatically",
        "url": url,
        "source": parsed_url.netloc,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

def load_history(filepath: str) -> dict:
    if os.path.exists(filepath):
        try:
            with open(filepath, "r") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_history(filepath: str, data: dict):
    os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)

def update_and_diff(products: list, history_file: str) -> list:
    history = load_history(history_file)
    alerts = []
    
    for p in products:
        item_id = p["id"]
        prev = history.get(item_id)
        
        if prev and prev.get("price") is not None and p.get("price") is not None:
            prev_val = prev["price"]
            curr_val = p["price"]
            diff = curr_val - prev_val
            if diff < 0:
                alerts.append({
                    "type": "DROP",
                    "id": item_id,
                    "title": p["title"],
                    "old_price": prev["price_display"],
                    "new_price": p["price_display"],
                    "difference": round(diff, 2),
                    "url": p["url"],
                    "message": f"PRICE DROP: {p['title'][:45]}... dropped from {prev['price_display']} to {p['price_display']} (Save {abs(diff):.2f})"
                })
            elif diff > 0:
                alerts.append({
                    "type": "RISE",
                    "id": item_id,
                    "title": p["title"],
                    "old_price": prev["price_display"],
                    "new_price": p["price_display"],
                    "difference": round(diff, 2),
                    "url": p["url"],
                    "message": f"Price increase: {p['title'][:45]}... increased from {prev['price_display']} to {p['price_display']} (+{diff:.2f})"
                })
                
        # Preserve first seen timestamp
        p["first_seen"] = prev.get("first_seen", p["timestamp"]) if prev else p["timestamp"]
        history[item_id] = p
        
    save_history(history_file, history)
    return alerts

def main():
    parser = argparse.ArgumentParser(description="Universal Headless Price Tracker for AI Assistants")
    subparsers = parser.add_subparsers(dest="subcommand", required=True)
    
    # search subcommand
    p_search = subparsers.add_parser("search", help="Search an e-commerce platform")
    p_search.add_argument("query", help="Search keywords")
    p_search.add_argument("--domain", "-d", default="amazon.co.uk", help="Domain to search (default: amazon.co.uk)")
    p_search.add_argument("--filter", "-f", help="Title keyword filter")
    p_search.add_argument("--save", action="store_true", help="Save discovered items to tracking history")
    p_search.add_argument("--json", action="store_true", help="Output JSON")
    
    # get subcommand
    p_get = subparsers.add_parser("get", help="Get product details and price from a direct URL")
    p_get.add_argument("url", help="Product URL")
    p_get.add_argument("--save", action="store_true", default=True, help="Save to tracking history (default: True)")
    p_get.add_argument("--json", action="store_true", help="Output JSON")
    
    # list subcommand
    p_list = subparsers.add_parser("list", help="List all tracked items in history")
    p_list.add_argument("--json", action="store_true", help="Output JSON")
    
    # check subcommand
    p_check = subparsers.add_parser("check", help="Re-check prices for all tracked items and report alerts")
    p_check.add_argument("--json", action="store_true", help="Output JSON")
    
    args = parser.parse_args()
    history_file = DEFAULT_HISTORY_FILE
    
    if args.subcommand == "search":
        search_url = f"https://www.{args.domain}/s?k={quote_plus(args.query)}"
        html = fetch_rendered_dom(search_url)
        products = parse_amazon_search(html, domain=args.domain, filter_keyword=args.filter)
        alerts = update_and_diff(products, history_file) if args.save else []
        
        if args.json:
            print(json.dumps({"products": products, "alerts": alerts}, indent=2))
        else:
            print(f"\n[✓] Found {len(products)} matching items for '{args.query}':\n")
            for i, p in enumerate(products, 1):
                print(f"[{i}] {p['title']}")
                print(f"    Price: {p['price_display']} | ID: {p['id']}")
                print(f"    URL:   {p['url']}\n")
                
    elif args.subcommand == "get":
        item = get_product_details(args.url)
        alerts = update_and_diff([item], history_file) if args.save else []
        
        if args.json:
            print(json.dumps({"product": item, "alerts": alerts}, indent=2))
        else:
            print(f"\n[✓] Product Details:")
            print(f"    Title: {item['title']}")
            print(f"    Price: {item['price_display']}")
            print(f"    URL:   {item['url']}\n")
            if alerts:
                for a in alerts:
                    print(f"    Notice: {a['message']}")
                    
    elif args.subcommand == "list":
        history = load_history(history_file)
        if args.json:
            print(json.dumps(list(history.values()), indent=2))
        else:
            print(f"\n[✓] Tracking {len(history)} item(s) in {history_file}:\n")
            for i, (k, p) in enumerate(history.items(), 1):
                print(f"[{i}] {p['title']}")
                print(f"    Last Price: {p['price_display']} (as of {p['timestamp']})")
                print(f"    URL:        {p['url']}\n")
                
    elif args.subcommand == "check":
        history = load_history(history_file)
        updated = []
        all_alerts = []
        for k, p in history.items():
            try:
                latest = get_product_details(p["url"])
                alerts = update_and_diff([latest], history_file)
                updated.append(latest)
                all_alerts.extend(alerts)
            except Exception as e:
                print(f"Failed to check {p['url']}: {e}", file=sys.stderr)
                
        if args.json:
            print(json.dumps({"updated": updated, "alerts": all_alerts}, indent=2))
        else:
            print(f"\n[✓] Re-scanned {len(updated)} item(s).")
            if all_alerts:
                print("\n🚨 PRICE CHANGES DETECTED:")
                for a in all_alerts:
                    print(f"  • {a['message']}")
            else:
                print("No price changes detected since last check.")

if __name__ == "__main__":
    main()
