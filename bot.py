import json
import os
import re
import requests
from playwright.sync_api import sync_playwright

WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL")
HISTORY_FILE = "prices.json"

TARGETS = {
    "DDR4 2x8 Go": "https://www.idealo.fr/cat/4812F1748801-2135562-102006944/memoire-ram.html?sortKey=minPrice",
    "DDR4 2x16 Go": "https://www.idealo.fr/cat/4812F1748801-2135564-102006944/memoire-ram.html?sortKey=minPrice",
    "DDR5 2x8 Go": "https://www.idealo.fr/cat/4812F102006944-102203667-2135562/memoire-ram.html?sortKey=minPrice",
    "DDR5 2x16 Go": "https://www.idealo.fr/cat/4812F102006944-102203667-2135564/memoire-ram.html?sortKey=minPrice",
}

def load_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_history(data):
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def parse_price(text):
    match = re.search(r"(\d+[\s\u00a0]?\d*,\d{2})\s*€", text)
    if not match:
        return None
    cleaned = match.group(1).replace(" ", "").replace("\u00a0", "").replace(",", ".")
    return float(cleaned)

def send_discord_alert(category, name, new_price, old_price, link):
    if not WEBHOOK_URL:
        print("DISCORD_WEBHOOK_URL manquant.")
        return

    diff_text = (
        f"~~{old_price:.2f} €~~ → **{new_price:.2f} €** (-{old_price - new_price:.2f} €)"
        if old_price
        else f"**{new_price:.2f} €** (premier relevé)"
    )

    payload = {
        "embeds": [
            {
                "title": f"📉 Baisse de prix RAM : {category}",
                "description": f"**{name}**\n\nPrix : {diff_text}\n[Voir l'offre sur Idealo]({link})",
                "color": 3066993,
            }
        ]
    }
    resp = requests.post(WEBHOOK_URL, json=payload, timeout=10)
    print(f"[{category}] Envoi Discord : HTTP {resp.status_code}")

def check_prices():
    history = load_history()
    updated = False

    with sync_playwright() as p:
        # Options pour masquer l'automatisation auprès des sites
        browser = p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled"]
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            locale="fr-FR",
            viewport={"width": 1920, "height": 1080},
        )
        page = context.new_page()
        page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

        for category, url in TARGETS.items():
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(4000)

                # Teste plusieurs sélecteurs possibles pour les cartes produits Idealo
                selectors = [
                    "[data-testid='resultItem']",
                    ".sr-resultList__item",
                    "div[class*='resultItem']",
                    "li[class*='resultList']"
                ]
                first_card = None
                for sel in selectors:
                    loc = page.locator(sel).first
                    if loc.count() > 0:
                        first_card = loc
                        break

                if not first_card:
                    print(f"[{category}] Aucun produit
