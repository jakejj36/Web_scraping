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
    From the text we saw, 'NAD C3050' appears as a main heading.
    We'll look for the first <h1> or strong product heading.
    """
    # Try typical heading tags
    h1 = soup.find("h1")
    if h1 and h1.get_text(strip=True):
        return h1.get_text(strip=True)

    # Fallback: look for the product name near the top by heuristics
    # e.g., text that matches 'NAD C3050'
    text = soup.get_text(" ", strip=True)
    match = re.search(r"NAD\s*C3050", text)
    if match:
        return "NAD C3050"

    return None


def extract_offers(soup: BeautifulSoup) -> list[dict]:
    """
    Extract offers from the 'Preisvergleich' part of the OffersOfProduct page.

    In the text snapshot, each offer is a bullet with:
    - some description / title
    - a price like '€ 1.459,00'
    - then '€ 1.459,00 inkl. Versand'
    - then the shop name, e.g. 'HomeCineSolutions AT - Shop aus Compiègne'
    We'll approximate by scanning list items (<li>) and extracting price + shop.
    """
    offers = []

    # Strategy:
    # 1. Find the 'Preisvergleich' heading.
    # 2. From there, collect all <li> elements until the next section.
    # 3. For each <li>, use regex to find the first euro price.
    # 4. From the remaining text, treat the longest tail segment as shop name.

    # 1) Find heading with text 'Preisvergleich'
    preisvergleich_heading = None
    for tag in soup.find_all(["h2", "h3", "h4"]):
        if "Preisvergleich" in tag.get_text(strip=True):
            preisvergleich_heading = tag
            break

    if not preisvergleich_heading:
        print("No 'Preisvergleich' heading found.")
        return offers

    # 2) Collect subsequent <li> siblings until the next heading or until we leave the section
    # To keep this simple, scan all <li> tags and keep those that contain '€'.
    li_tags = soup.find_all("li")

    euro_pattern = re.compile(r"€\s*[\d\.\,]+")

    for li in li_tags:
        li_text = li.get_text(" ", strip=True)
        if "€" not in li_text:
            continue

        # 3) Extract first euro price in this li
        price_match = euro_pattern.search(li_text)
        if not price_match:
            continue
        price_raw = price_match.group(0).strip()

        # 4) Approximate shop name:
        # After the first price, look for the last bracketed or descriptive part as shop name.
        # For example:
        # '... € 1.459,00 ... HomeCineSolutions AT - Shop aus Compiègne'
        # We'll take everything after the price as a candidate and trim.
        after_price = li_text[price_match.end():].strip()

        # Remove common phrases like 'inkl. Versand', 'Günstigster Gesamtpreis'
        cleanup_phrases = [
            "inkl. Versand",
            "Günstigster Gesamtpreis",
            "Zum Shop",
            "Details",
        ]
        for phrase in cleanup_phrases:
            after_price = after_price.replace(phrase, "")

        # Heuristic: shop name is often before '(Shop aus ...' or rating.
        # Split by ' - Shop aus' if present.
        shop_name = after_price
        shop_split = re.split(r"\s*-\s*Shop aus", after_price, maxsplit=1)
        if shop_split:
            shop_name = shop_split[0].strip()

        # Also remove any trailing brackets content like '(AT)' etc.
        shop_name = re.sub(r"\s*\(.*?\)", "", shop_name).strip()

        # Very short or empty shop name → skip
        if len(shop_name) < 2:
            continue

        offers.append(
            {
                "price_raw": price_raw,
                "shop_name": shop_name,
                "offer_text_full": li_text,  # keep full text for debugging
            }
        )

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

    offers = extract_offers(soup)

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

    print(df_offers.head())
    df_offers.to_csv("idealo_offers_test.csv", index=False)
