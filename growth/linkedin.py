#!/usr/bin/env python3
"""LinkedIn company pages for every active brand: one post per slot, every 4 hours (tick job `linkedin`).

The single path to LinkedIn for all brands (the per-brand LinkedIn slots in soshal/queue.json,
campaign linkedin_days and the opportunities 19:00 LinkedIn slot are switched off, so nothing doubles).

Each slot, per brand, posts the first unposted item from:
  1. fresh content the brand made for its other platforms in the last RECENT_DAYS days, newest first
     - Campus Plug: today's "closing soon" opportunities carousel, campaign posters (promo, pulse, poll)
     - So-Shal: the day's Facebook image posts from soshal/queue.json (link switched to /li)
  2. growth/linkedin_pool.json, LinkedIn-native posts, least recently used (reused after RECYCLE_DAYS)
Every caption goes through growth.platform_copy.adapt (copy rules + LinkedIn limits) and
pro_post.li_text (LinkedIn markup). Images only (the Posts API path here does not upload video).

    python3 growth/linkedin.py              # post the due slot(s)
    python3 growth/linkedin.py --dry-run    # show what each brand would post now
    python3 growth/linkedin.py --backfill   # post every recent post that never went to LinkedIn, oldest first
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
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "opportunities" / "scripts"))
from growth.platform_copy import CopyHeld, adapt  # noqa: E402

SAST = ZoneInfo("Africa/Johannesburg")
STATE = HERE / "state" / "linkedin.json"
CONFIG = HERE / "linkedin.json"
POOL = HERE / "linkedin_pool.json"
GRACE_HOURS = 3


def load(p, default):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return default


def cp_link():
    return ("https://play.google.com/store/apps/details?id=co.qconnec.campusplug&referrer="
            "utm_source%3Dlinkedin%26utm_medium%3Dsocial%26utm_campaign%3Dlinkedin_page")


# ---------------------------------------------------------------- candidates

def campusplug_fresh(today, days):
    out = []
    for n in range(days):
        d = (today - timedelta(days=n)).isoformat()
        plan = load(ROOT / "opportunities" / "out" / f"social-plan-{d}.json", {})
        for s in plan.get("slots", []):
            if "LinkedIn" in s.get("platforms", []) or ("Instagram feed" in s.get("platforms", []) and not any(
                    "LinkedIn" in x.get("platforms", []) for x in plan.get("slots", []))):
                folder = ROOT / "opportunities" / "out" / f"social-{d}"
                files = [str(folder / f) for f in s.get("files", []) if (folder / f).exists()]
                if files:
                    out.append({"key": f"opp:{d}", "date": d, "text": s.get("caption", ""), "files": files[:9]})
                break
        plan = load(ROOT / "campaign" / "out" / d / "plan.json", {})
        for it in plan.get("items", []):
            plats = set(it.get("platforms", []))
            files = [ROOT / "campaign" / f for f in it.get("files") or []]
            files = [str(f) for f in files if f.exists() and f.suffix == ".png"]
            if files and plats & {"facebook", "instagram"}:
                out.append({"key": f"camp:{d}#{it['id']}", "date": d, "text": it.get("caption", ""), "files": files[:1]})
            elif files and it["id"].startswith("poll-wa"):
                out.append({"key": f"camp:{d}#{it['id']}", "date": d, "text": it.get("caption", ""), "files": files[:1]})
    return out


def soshal_fresh(today, days):
    cfg = load(ROOT / "soshal" / "config.json", {})
    if not cfg.get("go_live"):
        return []
    go = date.fromisoformat(cfg["go_live"])
    out = []
    for it in load(ROOT / "soshal" / "queue.json", {"posts": []})["posts"]:
        d = go + timedelta(days=it["day"])
        if not (today - timedelta(days=days - 1) <= d <= today) or it["platform"] != "facebook":
            continue
        if not it["media"] or it["media"][0].endswith(".mp4"):
            continue
        f = ROOT / "soshal" / it["media"][0]
        if f.exists():
            out.append({"key": f"q:{it['id']}", "date": d.isoformat(), "time": it["time"],
                        "text": it["text"].replace("so-shal.vercel.app/fb", "so-shal.vercel.app/li"), "files": [str(f)]})
    return out


FRESH = {"campusplug": campusplug_fresh, "soshal": soshal_fresh}


def pool_pick(brand, st, cfg, now):
    items = load(POOL, {}).get(brand, [])
    used = st.setdefault("pool_used", {}).setdefault(brand, {})
    recycle = timedelta(days=cfg.get("recycle_days", 10))
    ready = [i for i in items if i["id"] not in used or now - datetime.fromisoformat(used[i["id"]]) >= recycle]
    if not ready:
        ready = sorted(items, key=lambda i: used.get(i["id"], ""))[:1]
    ready.sort(key=lambda i: used.get(i["id"], ""))
    for i in ready:
        yield {"key": f"pool:{i['id']}", "pool_id": i["id"], "text": i["text"], "files": [str(ROOT / i["image"])]}


# ---------------------------------------------------------------- post

def post(brand, item, bcfg, st, dry, log):
    link = bcfg["link"] if bcfg["link"] != "PLAY" else cp_link()
    if "{link}" not in item["text"] and "http" not in item["text"] and bcfg["link"].split("/")[0] not in item["text"]:
        item = {**item, "text": item["text"].rstrip() + "\n\n" + bcfg.get("cta", "Get the app: {link}")}
    if brand == "soshal":   # L16: every So-Shal post tells organisers to add their event, and what they get back
        from soshal.comms import with_organiser_line
        item = {**item, "text": with_organiser_line(item["text"], "linkedin")}
    try:
        text = adapt(item["text"].replace("{link}", link), "linkedin", link=link)
    except CopyHeld as exc:
        log(f"{brand} {item['key']}: {exc} - skipped")
        st.setdefault("held", {})[f"{brand} {item['key']}"] = str(exc)
        return False
    if dry:
        log(f"DRY {brand} {item['key']} ({len(item['files'])} img): {text[:110]!r}")
        return True
    os.environ["LINKEDIN_ORG_ID"] = bcfg["org"]
    import pro_post
    try:
        pid, note = pro_post.linkedin_post(text, item["files"])
    except Exception as exc:  # noqa: BLE001
        if "429" in str(exc):
            # LinkedIn's per-page post limit: back off, keep the post for a later slot.
            until = (datetime.now(SAST) + timedelta(hours=cfg_backoff())).isoformat(timespec="minutes")
            st.setdefault("limited", {})[brand] = until
            log(f"{brand} {item['key']}: LinkedIn post limit reached - paused until {until}")
            return "limit"
        log(f"{brand} {item['key']}: FAILED {exc}")
        st.setdefault("failed", {})[f"{brand} {item['key']}"] = {"error": str(exc)[:300],
                                                                   "at": datetime.now(SAST).isoformat(timespec="minutes")}
        return False
    if pid is None:
        log(f"{brand}: off ({note})")
        return False
    now = datetime.now(SAST).isoformat(timespec="minutes")
    st.setdefault("posted", {}).setdefault(brand, {})[item["key"]] = {"id": str(pid), "at": now}
    if item.get("pool_id"):
        st.setdefault("pool_used", {}).setdefault(brand, {})[item["pool_id"]] = now
    log(f"{brand} {item['key']}: posted {pid} ({note})")
    return True


STALE = re.compile(r"\b(tonight|today|tomorrow|this (morning|afternoon|evening|weekend|week))\b", re.I)


def stale(c, today):
    """A post written for an earlier day that talks about 'tonight' or 'this weekend' would be wrong now."""
    return c["date"] < today.isoformat() and bool(STALE.search(c["text"]))


def cfg_backoff():
    return load(CONFIG, {}).get("limit_backoff_hours", 2)


def limited(brand, st, now):
    until = st.get("limited", {}).get(brand)
    return bool(until) and now < datetime.fromisoformat(until)


def candidates(brand, st, cfg, now, fresh_only=False, oldest_first=False, pool_first=False):
    done = st.get("posted", {}).get(brand, {})
    fresh = [c for c in FRESH.get(brand, lambda *_: [])(now.date(), cfg.get("recent_days", 7))
             if c["key"] not in done and not stale(c, now.date())]
    fresh.sort(key=lambda c: (c["date"], c.get("time", "")), reverse=not oldest_first)
    if pool_first and not fresh_only:
        # Audience slots (partners, employers, organisers) lead with a LinkedIn-native post.
        yield from pool_pick(brand, st, cfg, now)
        yield from fresh
        return
    yield from fresh
    if not fresh_only:
        yield from pool_pick(brand, st, cfg, now)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--backfill", action="store_true")
    a = ap.parse_args()
    cfg, st = load(CONFIG, {}), load(STATE, {})
    now = datetime.now(SAST)
    log = print

    def save():
        if not a.dry_run:
            STATE.parent.mkdir(parents=True, exist_ok=True)
            STATE.write_text(json.dumps(st, indent=1, ensure_ascii=False))

    if (HERE / "state" / "LINKEDIN_PAUSE").exists():
        log("linkedin paused (growth/state/LINKEDIN_PAUSE)")
        return 0
    brands = {k: v for k, v in cfg.get("brands", {}).items() if v.get("on")}
    if a.backfill:
        for brand, bcfg in brands.items():
            for item in list(candidates(brand, st, cfg, now, fresh_only=True, oldest_first=True)):
                res = post(brand, item, bcfg, st, a.dry_run, log)
                if res == "limit":
                    break
                if res and not a.dry_run:
                    save()
                    time.sleep(cfg.get("backfill_gap_s", 60))
        save()
        return 0
    slots = st.setdefault("slots", {})
    for hhmm in cfg.get("slots", []):
        h, m = map(int, hhmm.split(":"))
        at = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if not (at <= now < at + timedelta(hours=GRACE_HOURS)) and not a.dry_run:
            continue
        for brand, bcfg in brands.items():
            if hhmm not in bcfg.get("slots", cfg.get("slots", [])):
                continue
            key = f"{now.date()} {hhmm} {brand}"
            if key in slots and not a.dry_run:
                continue
            if limited(brand, st, now) and not a.dry_run:
                continue  # retried on a later tick inside the slot's grace window
            for item in candidates(brand, st, cfg, now, pool_first=hhmm in cfg.get("pool_first_slots", [])):
                res = post(brand, item, bcfg, st, a.dry_run, log)
                if res == "limit":
                    break
                if res:
                    slots[key] = item["key"]
                    break
            else:
                slots[key] = "nothing to post"
            save()
        if a.dry_run:
            break
    return 0


if __name__ == "__main__":
    sys.exit(main())
