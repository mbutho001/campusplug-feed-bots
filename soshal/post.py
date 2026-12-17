#!/usr/bin/env python3
"""So-Shal social autopost: posts the due items of soshal/queue.json, once each.

Runs every tick (tick.py job `soshal-post`). Nothing posts until config.json has "live": true
and a "go_live" date: day 0 of the queue is that date. Each item posts within GRACE_HOURS of
its time (SAST) and never twice (state/posted.json). A failure is recorded and not retried
every tick; `--retry ID` clears one. A platform without its secrets is simply off.

Platforms and secrets (GitHub secrets on mbutho001/campusplug-feed-bots, never in this repo):
    facebook, instagram   SOSHAL_META_PAGE_TOKEN   Page token for the So-Shal Page (+ its linked IG)
    threads               SOSHAL_THREADS_TOKEN     60-day token, refreshed weekly into state
    x                     SOSHAL_X_ACCESS_TOKEN, SOSHAL_X_ACCESS_SECRET  (+ the Campus Plug X app keys)
    whatsapp              WA_AUTH_KEY + own session soshal/state/wa-auth.enc (seed SOSHAL_WA_AUTH_SEED) + SOSHAL_WA_CHANNEL
    tiktok                SOSHAL_TIKTOK_REFRESH_TOKEN (+ the Campus Plug TikTok app key/secret)
    youtube               SOSHAL_YT_REFRESH_TOKEN (+ the Campus Plug Google OAuth client)
    linkedin              the shared LINKEDIN_* secrets (admin of both pages), org 145525501 (SOSHAL_LINKEDIN_ORG_ID)

Images for Instagram / Threads are fetched by Meta from this public repo's raw URLs.

    python3 soshal/post.py                    # post what is due
    python3 soshal/post.py --dry-run          # show what is due, post nothing
    python3 soshal/post.py --schedule         # print the whole calendar
    python3 soshal/post.py --check            # which accounts each token reaches
    python3 soshal/post.py --go-live 2026-12-07   # set day 0 and switch on (commit config.json)
    python3 soshal/post.py --now ID           # post one item now, whatever the time
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OPP = ROOT / "opportunities" / "scripts"
STATE_DIR = HERE / "state"
POSTED = STATE_DIR / "posted.json"
CONFIG = HERE / "config.json"
QUEUE = HERE / "queue.json"
SAST = ZoneInfo("Africa/Johannesburg")
GRACE_HOURS = 3
RAW = "https://raw.githubusercontent.com/mbutho001/campusplug-feed-bots/main/soshal/"


def env(name):
    return os.environ.get(name, "").strip()


# The shared posting code reads the Campus Plug variable names; point them at So-Shal's before import.
def use_soshal_env():
    swap = {"META_PAGE_TOKEN": "SOSHAL_META_PAGE_TOKEN", "THREADS_TOKEN": "SOSHAL_THREADS_TOKEN",
            "X_ACCESS_TOKEN": "SOSHAL_X_ACCESS_TOKEN", "X_ACCESS_SECRET": "SOSHAL_X_ACCESS_SECRET",
            "TIKTOK_REFRESH_TOKEN": "SOSHAL_TIKTOK_REFRESH_TOKEN", "YT_REFRESH_TOKEN": "SOSHAL_YT_REFRESH_TOKEN",
            "WA_CHANNEL": "SOSHAL_WA_CHANNEL"}
    for cp, ss in swap.items():
        os.environ[cp] = env(ss)          # empty when So-Shal's secret is missing: that platform is off
    # Own WhatsApp session (the So-Shal channel OWNER's linked device), not Campus Plug's: one logout
    # no longer takes both channels down (lesson L02). First cloud run seeds it from SOSHAL_WA_AUTH_SEED.
    # LinkedIn: the same admin login and app as Campus Plug (LINKEDIN_* secrets), posting as the So-Shal page.
    os.environ["LINKEDIN_ORG_ID"] = env("SOSHAL_LINKEDIN_ORG_ID") or "145525501"
    os.environ["WA_AUTH_BLOB"] = str(STATE_DIR / "wa-auth.enc")
    os.environ["WA_AUTH_SEED"] = env("SOSHAL_WA_AUTH_SEED")
    for k in ("SOSHAL_X_API_KEY", "SOSHAL_X_API_SECRET", "SOSHAL_TIKTOK_CLIENT_KEY", "SOSHAL_TIKTOK_CLIENT_SECRET",
              "SOSHAL_YT_CLIENT_ID", "SOSHAL_YT_CLIENT_SECRET"):
        if env(k):                         # an own app for So-Shal wins over Campus Plug's
            os.environ[k.removeprefix("SOSHAL_")] = env(k)


use_soshal_env()
sys.path.insert(0, str(ROOT))
from growth.platform_copy import adapt  # noqa: E402
from growth import retry  # noqa: E402
import comms  # noqa: E402
sys.path.insert(0, str(OPP))
import channel_post  # noqa: E402
import meta_post  # noqa: E402
import pro_post  # noqa: E402

meta_post.THREADS_STATE = STATE_DIR / "threads-token.json"
channel_post.TIKTOK_STATE = STATE_DIR / "tiktok-token.json"


def load(p, default):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return default


def save_posted(done):
    STATE_DIR.mkdir(exist_ok=True)
    POSTED.write_text(json.dumps(done, indent=1, ensure_ascii=False))


def when(item, go_live):
    d = date.fromisoformat(go_live) + timedelta(days=item["day"])
    hh, mm = map(int, item["time"].split(":"))
    return datetime(d.year, d.month, d.day, hh, mm, tzinfo=SAST)


def files(item):
    return [HERE / m for m in item["media"]]


def urls(item):
    return [RAW + m for m in item["media"]]


def is_video(item):
    return bool(item["media"]) and item["media"][0].endswith(".mp4")


# ---------------------------------------------------------------- per platform

def meta_page():
    tok = env("META_PAGE_TOKEN")
    if not tok:
        return None
    page_id, name, ig_id, ig_user = meta_post.page_info(tok)
    return tok, page_id, ig_id


def post_facebook(item):
    pg = meta_page()
    if not pg:
        return None, "SOSHAL_META_PAGE_TOKEN not set - Facebook off"
    tok, page_id, _ = pg
    if is_video(item):
        r = meta_post.call("POST", f"{meta_post.GRAPH}/{page_id}/videos",
                           {"description": item["text"], "access_token": tok},
                           files={"source": files(item)[0]}, timeout=600)
        return r.get("id"), "facebook video"
    pid, _ = meta_post.fb_post(page_id, tok, files(item), item["text"])
    return pid, "facebook post"


def collaborators(item):
    """Salute posts invite the organiser as an Instagram Collab co-author, so the post also shows to
    their followers (growth lesson L06). Explicit item["collab"] wins; else the @handles of a salute."""
    if item.get("collab"):
        return item["collab"][:3]
    if "salute" in item["text"].lower():
        return [h for h in re.findall(r"@([A-Za-z0-9_.]+)", item["text"]) if h.lower() != "soshalapp"][:3]
    return []


def post_instagram(item):
    pg = meta_page()
    if not pg:
        return None, "SOSHAL_META_PAGE_TOKEN not set - Instagram off"
    tok, _, ig_id = pg
    if not ig_id:
        return None, "no Instagram account linked to the So-Shal Page - Instagram off"
    collab = collaborators(item)
    if is_video(item):
        G = meta_post.GRAPH
        params = {"media_type": "REELS", "video_url": urls(item)[0], "caption": item["text"],
                  "share_to_feed": "true", "access_token": tok}
        try:
            c = meta_post.call("POST", f"{G}/{ig_id}/media",
                               {**params, "collaborators": json.dumps(collab)} if collab else params)["id"]
        except meta_post.GraphError:
            if not collab:
                raise
            c = meta_post.call("POST", f"{G}/{ig_id}/media", params)["id"]
        meta_post.wait_ready(G, c, tok, tries=60)
        return meta_post.call("POST", f"{G}/{ig_id}/media_publish", {"creation_id": c, "access_token": tok}).get("id"), "reel"
    return meta_post.ig_post(ig_id, tok, urls(item), item["text"], collab), \
        "instagram post" + (f" + collab invite to {', '.join(collab)}" if collab else "")


def post_igstory(item):
    pg = meta_page()
    if not pg:
        return None, "SOSHAL_META_PAGE_TOKEN not set - Instagram Story off"
    tok, _, ig_id = pg
    if not ig_id:
        return None, "no Instagram account linked to the So-Shal Page - Instagram Story off"
    return meta_post.ig_story(ig_id, tok, urls(item)[0]), "instagram story"


def post_threads(item):
    tok = meta_post.threads_token()
    if not tok:
        return None, "SOSHAL_THREADS_TOKEN not set - Threads off"
    if is_video(item):
        T = meta_post.THREADS
        c = meta_post.call("POST", f"{T}/me/threads", {"media_type": "VIDEO", "video_url": urls(item)[0],
                                                       "text": item["text"], "access_token": tok})["id"]
        meta_post.wait_ready(T, c, tok, field="status", tries=60)
        return meta_post.call("POST", f"{T}/me/threads_publish", {"creation_id": c, "access_token": tok}).get("id"), "threads video"
    return meta_post.threads_post(tok, urls(item), item["text"]), "threads post"


def post_x(item):
    if is_video(item):
        return None, "X video not supported here - use a card"
    tid, _ = pro_post.x_post(item["text"], files(item))
    if not tid:
        return None, "SOSHAL_X_* not set - X off"
    return tid, f"https://x.com/soshalapp/status/{tid}"


def post_whatsapp(item):
    return channel_post.whatsapp_post({"caption": item["text"]}, files(item))


def post_tiktok(item):
    if not is_video(item):
        return None, "TikTok needs a video"
    return channel_post.tiktok_post({"caption": item["text"], "ai": item.get("ai")}, files(item)[0])


def post_youtube(item):
    if not is_video(item):
        return None, "YouTube needs a video"
    return channel_post.youtube_post({"title": item.get("title", item["text"][:95]), "caption": item["text"],
                                      "tags": item.get("tags", []), "ai": item.get("ai")}, files(item)[0])


def post_linkedin(item):
    return pro_post.linkedin_post(item["text"], files(item))


POSTERS = {"linkedin": post_linkedin, "facebook": post_facebook, "instagram": post_instagram, "igstory": post_igstory, "threads": post_threads, "x": post_x,
           "whatsapp": post_whatsapp, "tiktok": post_tiktok, "youtube": post_youtube}


# ---------------------------------------------------------------- run

def post_one(item, done):
    try:
        item = {**item, "text": adapt(comms.with_organiser_line(item["text"], item["platform"]), item["platform"])}   # L03 + L04
        pid, note = POSTERS[item["platform"]](item)
    except Exception as exc:  # noqa: BLE001 - one platform failing never stops the others
        done[item["id"]] = {"error": str(exc)[:400], "tries": done.get(item["id"], {}).get("tries", 0) + 1, "at": datetime.now(SAST).isoformat(timespec="minutes")}
        print(f"{item['id']}: FAILED {exc}")
        return False
    if pid is None:
        print(f"{item['id']}: off ({note})")    # not recorded: it posts once the secret exists (within grace)
        return False
    done[item["id"]] = {"id": str(pid), "note": note, "at": datetime.now(SAST).isoformat(timespec="minutes")}
    print(f"{item['id']}: posted {pid} ({note})")
    return True


def run(dry):
    cfg, q = load(CONFIG, {}), load(QUEUE, {"posts": []})
    if not cfg.get("live") or not cfg.get("go_live"):
        print("so-shal autopost is off (config.json live=false or no go_live) - nothing to do")
        return 0
    if (STATE_DIR / "PAUSE").exists():
        print("so-shal autopost paused (state/PAUSE)")
        return 0
    now, done = datetime.now(SAST), load(POSTED, {})
    skip = set(cfg.get("skip_platforms", []))
    due = [i for i in q["posts"] if not retry.settled(done.get(i["id"])) and i["platform"] not in skip
           and when(i, cfg["go_live"]) <= now < when(i, cfg["go_live"]) + timedelta(hours=GRACE_HOURS)]
    if not due:
        print("so-shal: nothing due")
    for item in due:
        if dry:
            print(f"DUE {item['id']} {item['platform']}: {item['text'][:80]!r} {item['media']}")
            continue
        post_one(item, done)
        save_posted(done)
        time.sleep(2)
    return 0


def schedule():
    cfg, q = load(CONFIG, {}), load(QUEUE, {"posts": []})
    done = load(POSTED, {})
    base = cfg.get("go_live")
    print(f"live={cfg.get('live')} go_live={base}")
    for i in q["posts"]:
        at = when(i, base).strftime("%a %d %b %H:%M") if base else f"day {i['day']} {i['time']}"
        st = done.get(i["id"], {})
        mark = "posted" if "id" in st else ("FAILED" if "error" in st else "")
        print(f"{at:18} {i['platform']:9} {mark:7} {i['text'][:70]!r}")


def check(quick=False):
    """quick: the stateless soshal-check workflow. Skips WhatsApp (its linked-device session must not run
    beside the main tick) and TikTok (each refresh rotates the token, and that run saves no state)."""
    use_soshal_env()
    lines = []
    try:
        pg = meta_page()
        if pg:
            info = meta_post.page_info(pg[0])
            lines.append(f"Facebook Page: {info[1]} ({info[0]}); Instagram: @{info[3]}" if info[2]
                         else f"Facebook Page: {info[1]} ({info[0]}); NO Instagram linked")
        else:
            lines.append("Facebook/Instagram: SOSHAL_META_PAGE_TOKEN not set")
    except Exception as exc:  # noqa: BLE001
        lines.append(f"Facebook/Instagram: {exc}")
    try:
        tok = meta_post.threads_token()
        lines.append("Threads: @" + meta_post.call("GET", f"{meta_post.THREADS}/me", {"fields": "username",
                     "access_token": tok}).get("username", "?") if tok else "Threads: SOSHAL_THREADS_TOKEN not set")
    except Exception as exc:  # noqa: BLE001
        lines.append(f"Threads: {exc}")
    for name, fn in (("X", pro_post.x_check), ("LinkedIn", pro_post.linkedin_check)):
        try:
            lines.append(fn())
        except Exception as exc:  # noqa: BLE001
            lines.append(f"{name}: {exc}")
    if quick:
        lines.append("WhatsApp: skipped in the quick check (full check: tick job soshal-check)")
    elif env("WA_AUTH_KEY") and env("WA_CHANNEL"):
        p = subprocess.run(["node", "wa_post.mjs", "--check"], cwd=OPP / "wa", capture_output=True, text=True, timeout=120)
        lines.append("WhatsApp: " + ([l for l in p.stdout.splitlines() if l.startswith("linked")] or [p.stderr[-200:]])[0])
    else:
        lines.append("WhatsApp: WA_AUTH_KEY / SOSHAL_WA_CHANNEL not set")
    try:
        if quick:
            raise LookupError("key " + ("set" if env("TIKTOK_REFRESH_TOKEN") else "NOT set") +
                              " (not refreshed in the quick check: full check: tick job soshal-check)")
        tok = channel_post.tiktok_access()
        lines.append("TikTok: @" + channel_post.tt_call("/post/publish/creator_info/query/", tok, {}).get(
            "creator_username", "?") if tok else "TikTok: SOSHAL_TIKTOK_REFRESH_TOKEN not set")
    except Exception as exc:  # noqa: BLE001
        lines.append(f"TikTok: {exc}")
    try:
        tok = channel_post.yt_access()
        if tok:
            r = channel_post.http("GET", "https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true",
                                  headers={"Authorization": f"Bearer {tok}"})
            lines.append("YouTube: " + ", ".join(c["snippet"]["title"] for c in r.get("items", [])))
        else:
            lines.append("YouTube: SOSHAL_YT_REFRESH_TOKEN not set")
    except Exception as exc:  # noqa: BLE001
        lines.append(f"YouTube: {exc}")
    print("\n".join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--schedule", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--quick", action="store_true", help="with --check: skip WhatsApp and TikTok")
    ap.add_argument("--go-live")
    ap.add_argument("--now")
    ap.add_argument("--retry")
    a = ap.parse_args()
    if a.go_live:
        date.fromisoformat(a.go_live)
        cfg = load(CONFIG, {})
        cfg.update(live=True, go_live=a.go_live)
        CONFIG.write_text(json.dumps(cfg, indent=2) + "\n")
        print(f"go-live set to {a.go_live}: commit and push soshal/config.json to switch it on")
        return 0
    if a.schedule:
        return schedule()
    if a.check:
        return check(a.quick)
    if a.retry:
        done = load(POSTED, {})
        done.pop(a.retry, None)
        save_posted(done)
        return 0
    if a.now:
        item = next((i for i in load(QUEUE, {"posts": []})["posts"] if i["id"] == a.now), None)
        if not item:
            sys.exit(f"no item {a.now}")
        done = load(POSTED, {})
        ok = post_one(item, done)
        save_posted(done)
        return 0 if ok else 1
    return run(a.dry_run or env("SOSHAL_DRY_RUN") == "1")


if __name__ == "__main__":
    sys.exit(main())
