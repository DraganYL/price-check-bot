import json
import os
import xml.etree.ElementTree as ET
import requests

WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL")
RSS_URLS = [
    "https://www.dealabs.com/rss/groupe/ram",
    "https://www.dealabs.com/rss/groupe/composants-pc",
    "https://www.dealabs.com/rss/nouveaux",
    "https://www.dealabs.com/rss/hot",
]
SEEN_FILE = "seen.json"
KEYWORDS = ["ddr4", "ddr5", "2x8", "2x16", "ram ", " ram", "mémoire vive", "barrette"]

def load_seen():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def save_seen(seen):
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(seen[-100:], f, indent=2)

def send_discord(title, link):
    if not WEBHOOK_URL:
        print("ERREUR : DISCORD_WEBHOOK_URL est vide ou manquant.")
        return
    payload = {
        "embeds": [
            {
                "title": f"🔥 Bon plan RAM : {title}",
                "url": link,
                "color": 3066993
            }
        ]
    }
    r = requests.post(WEBHOOK_URL, json=payload, timeout=10)
    print(f"Envoi Discord ({r.status_code}) : {title}")

def main():
    seen = load_seen()
    first_run = len(seen) == 0
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    sent_count = 0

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

                if any(kw in title.lower() for kw in KEYWORDS):
                    send_discord(title, link)
                    seen.append(link)
                    sent_count += 1
                    if first_run and sent_count >= 3:
                        break
        except Exception as e:
            print(f"Erreur sur {url} : {e}")

        if first_run and sent_count >= 3:
            break

    if sent_count > 0:
        save_seen(seen)
        print(f"{sent_count} nouvelle(s) alerte(s) envoyée(s).")
    else:
        print("Aucun nouveau bon plan RAM pour le moment.")

if __name__ == "__main__":
    main()
