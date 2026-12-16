"""So-Shal character UGC series (owner ask 2026-12-16: aggressive UGC video drive on every account).

Videos: assets/video/ugc/<id>.mp4, 9:16, ~20 s. Made from Google Vids (Veo) character clips plus real app
screens by ~/claude-code/so-shal/marketing/2026-12-16-ugc/render_ugc.py, and listed in ugc/manifest.json
(appended by publish.py there, and by the daily cron ~/claude-code/automations/so-shal-ugc).

Schedule: manifest order, three videos a day (two until 16 Dec) from START_DAY (day 0 = go-live 8 Dec 2026, so day 9 = Thu 17 Dec).
  slot A  09:30 instagram reel  10:00 tiktok  10:30 facebook reel  11:00 youtube Short  11:30 threads
  slot B  20:00 instagram reel  20:15 tiktok  20:30 facebook reel  21:00 threads        21:15 whatsapp
  slot C  14:00 instagram reel  14:15 tiktok  14:30 facebook reel  14:45 threads        15:15 whatsapp
YouTube takes one video a day: the API project is shared with Campus Plug (10k units/day, 1,600 per upload).
Every item carries ai=True: YouTube containsSyntheticMedia + TikTok is_aigc, and captions say
"Dramatisation, AI-generated characters" (Meta has no API label).
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "ugc" / "manifest.json"
START_DAY = 9
MARKET_TAG = {"ZA": "South Africa", "US": "USA", "UK": "UK", "EU": "Europe", "ASIA": "Asia", "AU": "Australia",
              "LATAM": "South America"}
SLOTS = {
    0: (("09:30", "instagram"), ("10:00", "tiktok"), ("10:30", "facebook"), ("11:00", "youtube"), ("11:30", "threads")),
    1: (("20:00", "instagram"), ("20:15", "tiktok"), ("20:30", "facebook"), ("21:00", "threads"), ("21:15", "whatsapp")),
    # slot C (owner 2026-12-17: 3 a day). 14:00 SAST = 12:00 London, 13:00 Berlin, 07:00 New York: suits the international cuts.
    2: (("14:00", "instagram"), ("14:15", "tiktok"), ("14:30", "facebook"), ("14:45", "threads"), ("15:15", "whatsapp")),
}
NOTE = "Dramatisation, AI-generated characters."
TAGS = "#SoShal #SoShallWe #Mzansi"


def load():
    return json.loads(MANIFEST.read_text()) if MANIFEST.exists() else []


def ugc_posts(link):
    out = []
    for k, v in enumerate(load()):
        day, slot = START_DAY + k // 3, k % 3
        media = [v["file"]]
        for time, platform in SLOTS[slot]:
            cap = v["cap"]
            if platform == "instagram":
                text = f"{cap}\n\nGet So-Shal free on Google Play: link in bio. iPhone version coming soon.\n\n{NOTE}\n{TAGS} {v.get('tags', '')}"
            elif platform == "tiktok":
                text = f"{cap} Get So-Shal free on Google Play, link in bio. iPhone coming soon. {NOTE} {TAGS} #fyp {v.get('tags', '')}"
            elif platform == "youtube":
                text = (f"{cap}\n\nSo-Shal: post a plan, people near you tap I'm in, bring your crew. Free on Google Play "
                        f"(Android{', South Africa' if v.get('market', 'ZA') == 'ZA' else ''}). iPhone version coming soon.\nGet it: https://{link['youtube']}\n\n{NOTE}\n{TAGS}")
            else:
                text = f"{cap}\n\nGet So-Shal free on Google Play: {link[platform]}\niPhone version coming soon.\n\n{NOTE}" + (f"\n{TAGS}" if platform == "facebook" else "")
            item = {"id": f"d{day}-{platform}-{time.replace(':', '')}-{v['id']}", "day": day, "time": time,
                    "platform": platform, "text": text.strip(), "media": media, "ai": True}
            if platform == "youtube":
                item["title"] = v["yt"][:95]
                item["tags"] = ["So-Shal", MARKET_TAG.get(v.get("market", "ZA"), "South Africa"), "make friends", "festive season", "new year resolution",
                                "social app", "things to do"]
            out.append(item)
    return out
