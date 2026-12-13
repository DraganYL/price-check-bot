import json
import os
import re
import requests
from playwright.sync_api import sync_playwright

WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL")
HISTORY_FILE = "prices.json"

# URLs Idealo triées par prix croissant pour chaque catégorie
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
    # Extrait le prix numérique (ex: "à partir de 45,99 €" -> 45.99)
    match = re.search(r"(\d+[\s\u00a0]?\d*,\d{2})", text)
    if not match:
        return None
    cleaned = match.group(1).replace(" ", "").replace("\u00a0", "").replace(",", ".")
    return float(cleaned)

def send_discord_alert(category, name, new_price, old_price, link):
    if not WEBHOOK_URL:
        print("DISCORD_WEBHOOK_URL manquant.")
        return

    diff_text = f"~~{old_price:.2f} €~~ → **{new_price:.2f} €** (-{old_price - new_price:.2f} €)" if old_price else f"**{new_price:.2f} €** (premier relevé)"
    
    payload = {
        "embeds": [
            {
                "title": f"📉 Baisse de prix RAM : {category}",
                "description": f"**{name}**\n\nPrix : {diff_text}\n[Voir l'offre sur Idealo]({link})",
                "color": 3066993  # Vert
            }
        ]
    }
    requests.post(WEBHOOK_URL, json=payload, timeout=10)

def check_prices():
    history = load_history()
    updated = False

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
            locale="fr-FR"
        )
        page = context.new_page()

        for category, url in TARGETS.items():
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(3000)  # Laisse le JS charger les offres

                # Récupère la première carte produit (la moins chère)
                first_card = page.locator("[data-testid='resultItem']").first
                if first_card.count() == 0:
                    print(f"[{category}] Aucun produit trouvé.")
                    continue

                card_text = first_card.inner_text()
                price = parse_price(card_text)
                if not price:
                    print(f"[{category}] Prix introuvable.")
                    continue

                title_el = first_card.locator("a").first
                name = title_el.get_attribute("title") or card_text.splitlines()[0]
                href = title_el.get_attribute("href") or ""
                link = href if href.startswith("http") else f"https://www.idealo.fr{href}"

                old_price = history.get(category)
                print(f"[{category}] {name} : {price:.2f} € (ancien : {old_price})")

                # Alerte si c'est le 1er relevé ou si le prix a baissé
                if old_price is None or price < old_price:
                    send_discord_alert(category, name, price, old_price, link)
                    history[category] = price
                    updated = True

            except Exception as e:
                print(f"[{category}] Erreur : {e}")

        browser.close()

    if updated:
        save_history(history)

if __name__ == "__main__":
    check_prices()
