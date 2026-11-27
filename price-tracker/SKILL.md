---
name: price-tracker
description: >-
  Universal local price tracker and e-commerce product scraper.
  Uses the local headless Chromium browser to bypass bot protections (such as Cloudflare
  and Amazon anti-bot scripts) without any paid APIs or external services.
  Supports searching products, extracting live prices from direct URLs, maintaining
  a local price history, and alerting on price drops and changes.
---

# Universal Price Tracker

This skill allows the AI assistant to search for products, scrape real-time prices directly from e-commerce stores (Amazon, eBay, and generic webshops with Schema.org/OpenGraph tags), and track historical price drops locally.

## Features
* **Zero Paid APIs:** Uses local headless Chromium (`--headless=new`) to fully execute client-side JavaScript and render dynamic pricing.
* **Bypasses Anti-Bot Blocks:** Generates standard browser DOMs to avoid raw HTTP 503 bot-detection blocks.
* **Cross-Store Support:** Specialized extraction for Amazon (all global domains) and universal fallback for any store exposing Schema.org JSON-LD or OpenGraph meta tags.
* **History & Diffing:** Persists tracked prices in `~/.local/share/price-tracker/history.json` and reports price drop alerts.

## Usage

The helper script is located at:
`~/.local/share/skillsync/library/price-tracker/scripts/price_tracker.py` (or directly via the skill directory).

### 1. Search an E-Commerce Site
Search for products and view live listings:
```bash
python3 <skill_dir>/scripts/price_tracker.py search "snapdragon mini pc" --domain amazon.co.uk --json
```
Options:
* `--domain <domain>`: e.g. `amazon.co.uk`, `amazon.com`, `amazon.de` (default: `amazon.co.uk`)
* `--filter <word>`: filter results requiring a keyword in the title
* `--save`: automatically save all found listings to history
* `--json`: return structured JSON for easy tool parsing

### 2. Extract Price & Details from Direct Product URL
Scrapes a specific product page, updates history, and detects price drops:
```bash
python3 <skill_dir>/scripts/price_tracker.py get "https://www.amazon.co.uk/dp/B0GLJ7WQ2S" --json
```

### 3. List All Tracked Items
Show everything currently saved in the local history:
```bash
python3 <skill_dir>/scripts/price_tracker.py list --json
```

### 4. Check for Price Changes & Drops
Re-scrapes all currently tracked items and outputs price drop / increase alerts:
```bash
python3 <skill_dir>/scripts/price_tracker.py check --json
```
Output example:
```json
{
  "updated": [...],
  "alerts": [
    {
      "type": "DROP",
      "id": "B0GLJ7WQ2S",
      "title": "Lenovo IdeaCentre Mini 01Q8X10...",
      "old_price": "£459.00",
      "new_price": "£413.95",
      "difference": -45.05,
      "message": "PRICE DROP: Lenovo IdeaCentre Mini... dropped from £459.00 to £413.95 (Save 45.05)"
    }
  ]
}
```
