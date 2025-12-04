import time
import random
import re
import requests
from bs4 import BeautifulSoup
import pandas as pd

BASE_URL = "https://www.idealo.at"

# Start by testing with just one product page
PRODUCT_URLS = [
    "https://www.idealo.at/preisvergleich/OffersOfProduct/203044261_-c3050-nad.html"
]

headers = {
    "User-Agent": "Mozilla/5.0 (compatible; SchoolProjectBot/1.0; +https://example.com/)",
    "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
}

BASE_DELAY = 8.0  # seconds between requests


def polite_sleep():
    delay = BASE_DELAY + random.uniform(0, 4)  # 8–12 seconds
    print(f"Sleeping {delay:.1f}s before next request...")
    time.sleep(delay)


def fetch_page(url: str) -> BeautifulSoup:
    polite_sleep()
    resp = requests.get(url, headers=headers, timeout=20)

    if resp.status_code == 429:
        print("Got 429 Too Many Requests, backing off for 60s and retrying once...")
        time.sleep(60)
        resp = requests.get(url, headers=headers, timeout=20)

    resp.raise_for_status()
    return BeautifulSoup(resp.text, "html.parser")


def extract_product_name(soup: BeautifulSoup) -> str | None:
    """
    Extract the main product name from the OffersOfProduct page.
    Looks for the <h1> tag with id="oopStage-title"
    """
    heading = soup.find("h1", id="oopStage-title")
    if heading:
        return heading.get_text(strip=True)
    return None


def extract_offers(soup: BeautifulSoup) -> list[dict]:
    """
    Extract offers from the Preisvergleich section using a simpler approach.
    
    Strategy:
    1. Find the "Preisvergleich" section in the page.
    2. Extract all text between "Preisvergleich" and "Das könnte dir auch gefallen".
    3. Use regex to find all euro prices and shop names.
    """
    offers = []
    
    # Get page text and find the Preisvergleich section
    page_text = soup.get_text(" ", strip=True)
    
    # Find the section between "Preisvergleich" and "Das könnte dir auch gefallen"
    start_idx = page_text.find("Preisvergleich")
    end_idx = page_text.find("Das könnte dir auch gefallen")
    
    if start_idx == -1 or end_idx == -1:
        print("Could not find Preisvergleich section in page text")
        return offers
    
    preisvergleich_text = page_text[start_idx:end_idx]
    
    # Split by common offer separators (e.g., "Details" or multiple euro signs in sequence)
    # We'll look for patterns: "€ X.XXX,XX" followed by optional text, then shop name
    
    # Find all occurrences of prices and shop names
    price_pattern = r"€\s*[\d\.]+,\d+"
    prices = re.findall(price_pattern, preisvergleich_text)
    
    # Remove duplicates while preserving order (prices appear twice: once for item price, once for total price)
    # We'll only keep unique prices in pairs (main price)
    seen_prices = set()
    unique_prices = []
    for p in prices:
        if p not in seen_prices:
            unique_prices.append(p)
            seen_prices.add(p)
    
    # Now extract shop names
    # Shop names appear after the price and before the next price or "Details"
    # Look for patterns like "HomeCineSolutions AT - Shop aus Compiègne"
    shop_pattern = r"([A-Za-z0-9\-\.\(\)/]+\s*(?:AT|DE|FR)?.*?(?= € |\s*Details|\s*$))"
    
    # Split the section by prices to find shops between them
    price_sections = re.split(price_pattern, preisvergleich_text)
    
    for i, section in enumerate(price_sections[1:]):  # Skip first (before first price)
        # Look for shop name in this section
        # Shop names usually appear at the start and contain common terms
        lines = section.strip().split("\n")
        shop_name = None
        
        for line in lines:
            line = line.strip()
            # Skip common non-shop text
            if line and line not in ["", "ohne Bewertung", "Details", "Zum Shop", "Günstigster Gesamtpreis", "Zum Shop"]:
                if "inkl. Versand" not in line and "€" not in line and len(line) > 3:
                    shop_name = line
                    break
        
        if shop_name and i > 0:
            # Get the price from the regex matches
            price = unique_prices[i - 1] if i - 1 < len(unique_prices) else None
            if price:
                offers.append({
                    "price_raw": price,
                    "shop_name": shop_name,
                })
    
    return offers


def clean_price_to_float(price_raw: str) -> float | None:
    """
    Convert '€ 1.459,00' to 1459.00
    """
    if not price_raw:
        return None
    s = price_raw
    s = s.replace("€", "")
    s = s.replace(".", "")
    s = s.replace(",", ".")
    match = re.search(r"([\d\.]+)", s)
    if not match:
        return None
    try:
        return float(match.group(1))
    except ValueError:
        return None


def scrape_product_offers(product_url: str) -> pd.DataFrame:
    soup = fetch_page(product_url)

    product_name = extract_product_name(soup)
    if not product_name:
        product_name = "Unknown"

    print(f"Product: {product_name}")
    
    offers = extract_offers(soup)
    print(f"Found {len(offers)} offers")

    for offer in offers:
        offer["product_name"] = product_name
        offer["product_url"] = product_url
        offer["price_eur"] = clean_price_to_float(offer["price_raw"])

    return pd.DataFrame(offers)


def scrape_multiple_products(urls: list[str]) -> pd.DataFrame:
    all_rows = []

    for i, url in enumerate(urls, start=1):
        print(f"\n=== Product {i}/{len(urls)} ===")
        print(url)
        try:
            df = scrape_product_offers(url)
            all_rows.append(df)
        except Exception as e:
            print(f"Error scraping {url}: {e}")

    if not all_rows:
        return pd.DataFrame()

    return pd.concat(all_rows, ignore_index=True)


if __name__ == "__main__":
    df_offers = scrape_multiple_products(PRODUCT_URLS)

    print("\n=== RESULTS ===")
    print(df_offers)
    df_offers.to_csv("idealo_offers_test.csv", index=False)
    print("\nData saved to idealo_offers_test.csv")
