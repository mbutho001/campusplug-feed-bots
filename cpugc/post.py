#!/usr/bin/env python3
"""Campus Plug student UGC video series (owner ask 2026-12-16): posts cpugc/manifest.json videos to the
Campus Plug accounts, once each (state/posted.json), with the same posting code and tokens as the other
Campus Plug bots (opportunities/scripts: meta_post, channel_post; their rotated token state is shared).

Videos are made by ~/claude-code/campus-plug/marketing/2026-12-16-ugc (shared engine
~/claude-code/automations/ugc-engine) and appended by its publish.py / the cron ~/claude-code/automations/cp-ugc.

Schedule (config.json start + per_day): manifest order, PER_DAY videos a day. config.json "rerun" adds the daily ambassador slot.
  slot A  12:15 instagram reel  12:45 facebook video  13:15 tiktok  13:45 threads
  slot B  18:45 instagram reel  19:15 tiktok  19:30 facebook video  20:00 threads  20:15 youtube Short  20:45 whatsapp
Students scroll at lunch and in the evening; the morning belongs to the opportunity posts (07:30 WhatsApp, etc.).
YouTube: one UGC Short a day (the API project is shared with the 17:00 opportunity Short and So-Shal).
Every item carries ai=True (YouTube containsSyntheticMedia, TikTok is_aigc). Captions say "Dramatisation." and never
mention AI (Campus Plug copy rule); copy goes through growth.platform_copy.adapt (lessons L03/L04).

    python3 cpugc/post.py              # post what is due
    python3 cpugc/post.py --dry-run    # show what is due
    python3 cpugc/post.py --schedule   # print the calendar
    python3 cpugc/post.py --now ID     # post one item now
    python3 cpugc/post.py --retry ID   # clear a failure so it posts again (within grace)
"""
import argparse
import json
import os
import re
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
MANIFEST = HERE / "manifest.json"
SAST = ZoneInfo("Africa/Johannesburg")
GRACE_HOURS = 3
RAW = "https://raw.githubusercontent.com/mbutho001/campusplug-feed-bots/main/cpugc/"
PLAY = "https://play.google.com/store/apps/details?id=co.qconnec.campusplug"
SLOTS = {
    0: (("12:15", "instagram"), ("12:45", "facebook"), ("13:15", "tiktok"), ("13:45", "threads")),
    1: (("18:45", "instagram"), ("19:15", "tiktok"), ("19:30", "facebook"), ("20:00", "threads"),
        ("20:15", "youtube"), ("20:45", "whatsapp")),
}
NOTE = "Dramatisation."
TAGS = "#CampusPlug #StudentLife #SAStudents #Mzansi"
BANNED = [r"\bAI\b", r"\bbots?\b", r"\bwin(s|ning|ner)?\b", r"\bguarantee", r"\bcampus cash\b", r"\biOS\b", r"App Store",
          r"—"]

sys.path.insert(0, str(ROOT))
from growth.platform_copy import adapt  # noqa: E402
from growth import retry  # noqa: E402
sys.path.insert(0, str(OPP))
import channel_post  # noqa: E402
import meta_post  # noqa: E402


def env(name):
    return os.environ.get(name, "").strip()


def load(p, default):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return default


def tracked(platform):
    return f"{PLAY}&referrer=utm_source%3D{platform}%26utm_medium%3Dsocial%26utm_campaign%3Dugc"


def caption(v, platform):
    cap, extra = v["cap"], v.get("tags", "")
    if platform in ("instagram", "tiktok"):
        text = (f"{cap}\n\nGet Campus Plug free on Google Play: link in bio. iPhone coming soon.\n\n{NOTE}\n{TAGS} {extra}"
                if platform == "instagram" else
                f"{cap} Get Campus Plug free on Google Play, link in bio. iPhone coming soon. {NOTE} {TAGS} #fyp {extra}")
    elif platform == "youtube":
        text = (f"{cap}\n\nCampus Plug: the free student app for SA campuses. Campus feed, Thrift Store, Plug Points and "
                f"student tools that work offline. Free on Google Play (Android). iPhone coming soon.\n"
                f"Get it: {tracked('youtube')}\n\n{NOTE}\n{TAGS}")
    else:
        text = (f"{cap}\n\nGet Campus Plug free on Google Play: {tracked(platform)}\niPhone coming soon.\n\n{NOTE}"
                + (f"\n{TAGS}" if platform == "facebook" else ""))
    for pat in BANNED:
        if re.search(pat, text, re.I if pat not in (r"\bAI\b", r"\biOS\b") else 0):
            raise ValueError(f"{v['id']}: caption breaks the copy rules ({pat})")
    return text.strip()


def rerun():
    """The ambassador run (owner 2026-12-29: until mid March): config.json "rerun" gives one slot a day, from/until dates and a
    fixed list of videos that take turns, each time with the next caption opener. The list is fixed so past dates never change."""
    r = load(CONFIG, {}).get("rerun")
    return (r, date.fromisoformat(r["from"]), date.fromisoformat(r["until"])) if r else None


def rerun_days():
    if not (r := rerun()):
        return
    cfg, start, until = r
    vids = {v["id"]: v for v in load(MANIFEST, [])}
    for k in range((until - start).days + 1):
        v = vids.get(cfg["videos"][k % len(cfg["videos"])])
        if not v:   # a missing video skips its day, it never stops the poster
            continue
        turn = k // len(cfg["videos"])
        yield {**v, "cap": f"{cfg['openers'][(k + turn) % len(cfg['openers'])]} {v['cap']}".strip(),
               "on": (start + timedelta(days=k)).isoformat(), "slot": cfg["slot"]}


def queue():
    cfg = load(CONFIG, {})
    start = date.fromisoformat(cfg.get("start", "2026-12-17"))
    per_day = int(cfg.get("per_day", 2))
    out = []
    for k, v in enumerate([*load(MANIFEST, []), *rerun_days()]):
        # "on" + "slot" (set by the studio's publish.py) win; older videos keep the date of their place in the list (L27).
        day, slot = ((date.fromisoformat(v["on"]), v["slot"]) if v.get("on") else (start + timedelta(days=k // per_day), k % per_day))
        for t, platform in SLOTS[min(slot, 1) if per_day == 2 else slot % len(SLOTS)]:
            item = {"id": f"{day.isoformat()}-{platform}-{t.replace(':', '')}-{v['id']}", "date": day.isoformat(),
                    "time": t, "platform": platform, "text": caption(v, platform), "media": [v["file"]], "ai": True}
            if platform == "youtube":
                item["title"] = v["yt"][:95]
                item["tags"] = ["Campus Plug", "student life", "South Africa", "university", "student app", "TVET"]
            out.append(item)
    return out


def next_free(after=None, items=None):
    """(ISO date, slot) of the next empty video slot, never before tomorrow: a late video must not be dated in the past."""
    cfg = load(CONFIG, {}); per_day = int(cfg.get("per_day", 2)); start = date.fromisoformat(cfg.get("start", "2026-12-17"))
    items = load(MANIFEST, []) if items is None else items
    taken = {(v["on"], v["slot"]) if v.get("on") else ((start + timedelta(days=k // per_day)).isoformat(), k % per_day)
             for k, v in enumerate(items)}
    if r := rerun():   # the rerun owns its slot every day of its run
        taken |= {((r[1] + timedelta(days=k)).isoformat(), r[0]["slot"]) for k in range((r[2] - r[1]).days + 1)}
    day = after or datetime.now(SAST).date() + timedelta(days=1)
    while True:
        for slot in range(per_day):
            if (day.isoformat(), slot) not in taken:
                return day.isoformat(), slot
        day += timedelta(days=1)


def when(item):
    d = date.fromisoformat(item["date"]); hh, mm = map(int, item["time"].split(":"))
    return datetime(d.year, d.month, d.day, hh, mm, tzinfo=SAST)


def files(item):
    return [HERE / m for m in item["media"]]


def urls(item):
    return [RAW + m for m in item["media"]]


# ---------------------------------------------------------------- per platform (all video)

def meta_page():
    tok = env("META_PAGE_TOKEN")
    if not tok:
        return None
    page_id, _, ig_id, _ = meta_post.page_info(tok)
    return tok, page_id, ig_id


def post_facebook(item):
    pg = meta_page()
    if not pg:
        return None, "META_PAGE_TOKEN not set - Facebook off"
    tok, page_id, _ = pg
    r = meta_post.call("POST", f"{meta_post.GRAPH}/{page_id}/videos", {"description": item["text"], "access_token": tok},
                       files={"source": files(item)[0]}, timeout=600)
    return r.get("id"), "facebook video"


def post_instagram(item):
    pg = meta_page()
    if not pg or not pg[2]:
        return None, "no Instagram account on the Campus Plug Page token - Instagram off"
    tok, _, ig_id = pg
    G = meta_post.GRAPH
    c = meta_post.call("POST", f"{G}/{ig_id}/media", {"media_type": "REELS", "video_url": urls(item)[0],
                       "caption": item["text"], "share_to_feed": "true", "access_token": tok})["id"]
    meta_post.wait_ready(G, c, tok, tries=60)
    return meta_post.call("POST", f"{G}/{ig_id}/media_publish", {"creation_id": c, "access_token": tok}).get("id"), "reel"


def post_threads(item):
    tok = meta_post.threads_token()
    if not tok:
        return None, "THREADS_TOKEN not set - Threads off"
    T = meta_post.THREADS
    c = meta_post.call("POST", f"{T}/me/threads", {"media_type": "VIDEO", "video_url": urls(item)[0],
                                                   "text": item["text"], "access_token": tok})["id"]
    meta_post.wait_ready(T, c, tok, field="status", tries=60)
    return meta_post.call("POST", f"{T}/me/threads_publish", {"creation_id": c, "access_token": tok}).get("id"), "threads video"


def post_whatsapp(item):
    return channel_post.whatsapp_post({"caption": item["text"]}, files(item))


def post_tiktok(item):
    return channel_post.tiktok_post({"caption": item["text"], "ai": True}, files(item)[0])


def post_youtube(item):
    return channel_post.youtube_post({"title": item["title"], "caption": item["text"], "tags": item["tags"], "ai": True},
                                     files(item)[0])


POSTERS = {"facebook": post_facebook, "instagram": post_instagram, "threads": post_threads,
           "whatsapp": post_whatsapp, "tiktok": post_tiktok, "youtube": post_youtube}


def save_posted(done):
    STATE_DIR.mkdir(exist_ok=True)
    POSTED.write_text(json.dumps(done, indent=1, ensure_ascii=False))


def post_one(item, done):
    stamp = datetime.now(SAST).isoformat(timespec="minutes")
    try:
        item = {**item, "text": adapt(item["text"], item["platform"])}
        pid, note = POSTERS[item["platform"]](item)
    except Exception as exc:  # noqa: BLE001 - one platform failing never stops the others
        done[item["id"]] = {"error": str(exc)[:400], "tries": done.get(item["id"], {}).get("tries", 0) + 1, "at": stamp}
        print(f"{item['id']}: FAILED {exc}")
        return False
    if pid is None:
        print(f"{item['id']}: off ({note})")
        return False
    done[item["id"]] = {"id": str(pid), "note": note, "at": stamp}
    print(f"{item['id']}: posted {pid} ({note})")
    return True


def run(dry):
    cfg = load(CONFIG, {})
    if not cfg.get("live"):
        print("cp ugc: off (config.json live=false)")
        return 0
    if (STATE_DIR / "PAUSE").exists():
        print("cp ugc: paused (state/PAUSE)")
        return 0
    now, done, skip = datetime.now(SAST), load(POSTED, {}), set(cfg.get("skip_platforms", []))
    due = [i for i in queue() if not retry.settled(done.get(i["id"])) and i["platform"] not in skip
           and when(i) <= now < when(i) + timedelta(hours=GRACE_HOURS)]
    if not due:
        print("cp ugc: nothing due")
    for item in due:
        if dry:
            print(f"DUE {item['id']}: {item['text'][:80]!r}")
            continue
        post_one(item, done)
        save_posted(done)
        time.sleep(2)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--schedule", action="store_true")
    ap.add_argument("--now")
    ap.add_argument("--retry")
    a = ap.parse_args()
    if a.schedule:
        done = load(POSTED, {})
        for i in queue():
            st = done.get(i["id"], {})
            print(f"{when(i):%a %d %b %H:%M} {i['platform']:9} {'posted' if 'id' in st else 'FAILED' if 'error' in st else '':7} "
                  f"{i['id'].split('-')[-1]} {i['text'][:60]!r}")
        return 0
    if a.retry:
        done = load(POSTED, {}); done.pop(a.retry, None); save_posted(done)
        return 0
    if a.now:
        item = next((i for i in queue() if i["id"] == a.now), None) or sys.exit(f"no item {a.now}")
        done = load(POSTED, {}); ok = post_one(item, done); save_posted(done)
        return 0 if ok else 1
    return run(a.dry_run or env("CPUGC_DRY_RUN") == "1")


if __name__ == "__main__":
    sys.exit(main())
