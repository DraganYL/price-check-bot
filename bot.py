import json
import os
import xml.etree.ElementTree as ET
import requests

WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL")
SEEN_FILE = "seen.json"

RSS_URLS = [
    "https://www.dealabs.com/rss/groupe/composants-pc",
    "https://www.dealabs.com/rss/groupe/ram",
    "https://www.dealabs.com/rss/groupe/cartes-graphiques",
    "https://www.dealabs.com/rss/groupe/processeurs",
    "https://www.dealabs.com/rss/groupe/ssd",
    "https://www.dealabs.com/rss/nouveaux",
    "https://www.dealabs.com/rss/hot",
]

# Catégories : (Nom affiché, Couleur Discord, Liste de mots-clés)
CATEGORIES = [
    (
        "🎮 Carte Graphique",
        15158332,  # Rouge
        ["rtx ", "rx 6", "rx 7", "rx 9", "radeon", "geforce", "carte graphique", "gpu"],
    ),
    (
        "🧠 Processeur",
        3447003,  # Bleu
        ["ryzen", "intel core", "i5-", "i7-", "i9-", "core ultra", "processeur", "cpu"],
    ),
    (
        "⚡ RAM",
        3066993,  # Vert
        ["ddr4", "ddr5", "2x8", "2x16", "ram ", " ram", "mémoire vive", "barrette"],
    ),
    (
        "💾 SSD",
        10181046,  # Violet
        ["ssd", "nvme", "m.2"],
    ),
    (
        "❄️ Ventirad / Refroidissement",
        1752220,  # Cyan
        ["ventirad", "watercooling", "aio ", "noctua", "thermalright", "peerless assassin", "phantom spirit", "refroidissement cpu"],
    ),
]


def load_seen():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_seen(seen):
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(seen[-200:], f, indent=2)


def detect_category(title):
    lower = title.lower()
    for name, color, keywords in CATEGORIES:
        if any(kw in lower for kw in keywords):
            return name, color
    return None, None


def send_discord(category_name, color, title, link):
    if not WEBHOOK_URL:
        print("ERREUR : DISCORD_WEBHOOK_URL est vide ou manquant.")
        return
    payload = {
        "embeds": [
            {
                "title": f"{category_name} : {title}",
                "url": link,
                "color": color,
            }
        ]
    }
    r = requests.post(WEBHOOK_URL, json=payload, timeout=10)
    print(f"Envoi Discord ({r.status_code}) [{category_name}] : {title}")


def main():
    seen = load_seen()
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    sent_count = 0
    max_per_run = 8  # Évite le spam Discord lors d'une grosse vague de promos

    for url in RSS_URLS:
        try:
            resp = requests.get(url, headers=headers, timeout=15)
            print(f"{url} -> HTTP {resp.status_code}")
            if resp.status_code != 200:
                continue

            root = ET.fromstring(resp.content)
            for item in root.findall(".//item"):
                title = item.findtext("title", "")
                link = item.findtext("link", "")

                if link in seen:
                    continue

                cat_name, color = detect_category(title)
                if cat_name:
                    send_discord(cat_name, color, title, link)
                    seen.append(link)
                    sent_count += 1
                    if sent_count >= max_per_run:
                        break
        except Exception as e:
            print(f"Erreur sur {url} : {e}")

        if sent_count >= max_per_run:
            break

    if sent_count > 0:
        save_seen(seen)
        print(f"{sent_count} nouvelle(s) alerte(s) envoyée(s).")
    else:
        print("Aucun nouveau bon plan composant pour le moment.")


if __name__ == "__main__":
    main()
