#!/usr/bin/env python3
"""Nightly socials mail for ALL brands (tick job `growth-nightly`, 20:15 SAST).

Lessons this encodes (growth/LESSONS.md):
  L01 TikTok inbox drafts arrive with no caption. Campus Plug's captions were never mailed, so its
      TikToks went out blank. Every brand's draft captions now come in one mail, grouped by account,
      with "switch to @account first" so a draft is never published from the wrong profile.
  L05 Posting without measuring followers hides a zero-reach problem (So-Shal: 47 posts, 0 followers).
      Follower counts for every active brand, today vs 7 days ago, in the same mail.

    python3 growth/nightly.py            # snapshot followers + send
    python3 growth/nightly.py --dry-run  # print, send nothing, save nothing
"""
import argparse
import html
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STATE = HERE / "state"
DRAFTS = STATE / "tiktok-drafts.json"
FOLLOWERS = STATE / "followers.json"
SAST = ZoneInfo("Africa/Johannesburg")
GRAPH = "https://graph.facebook.com/v23.0"
THREADS = "https://graph.threads.net/v1.0"


def load(p, default):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return default


def record_draft(username, caption, video):
    """Called by channel_post.tiktok_post after an inbox draft lands (any brand)."""
    STATE.mkdir(parents=True, exist_ok=True)
    d = load(DRAFTS, [])
    d.append({"user": username, "caption": caption, "video": Path(str(video)).name,
              "at": datetime.now(SAST).isoformat(timespec="minutes")})
    DRAFTS.write_text(json.dumps(d[-200:], indent=1, ensure_ascii=False))


def get(url, params):
    with urllib.request.urlopen(url + "?" + urllib.parse.urlencode(params), timeout=30) as r:
        return json.loads(r.read())


def threads_tok(b):
    saved = load(ROOT / b.get("threads_state", "-"), {})
    return saved.get("token") or os.environ.get(b["env"]["threads"], "").strip()


def snapshot(b):
    snap = {}
    tok = os.environ.get(b["env"]["meta"], "").strip()
    if tok:
        try:
            me = get(f"{GRAPH}/me", {"fields": "followers_count,fan_count,instagram_business_account{followers_count}",
                                      "access_token": tok})
            snap["facebook"] = me.get("followers_count") if me.get("followers_count") is not None else me.get("fan_count")
            snap["instagram"] = (me.get("instagram_business_account") or {}).get("followers_count")
        except Exception as exc:  # noqa: BLE001
            snap["meta_error"] = str(exc)[:120]
    ttok = threads_tok(b)
    if ttok:
        try:
            r = get(f"{THREADS}/me/threads_insights", {"metric": "followers_count", "access_token": ttok})
            for m in r.get("data", []):
                if m.get("name") == "followers_count":
                    snap["threads"] = (m.get("total_value") or {}).get("value")
        except Exception as exc:  # noqa: BLE001
            snap["threads_error"] = str(exc)[:120]
    return snap


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    brands = {k: v for k, v in load(HERE / "brands.json", {})["brands"].items() if v.get("status") == "active"}
    today = datetime.now(SAST).date()
    hist = load(FOLLOWERS, {})
    week_ago = hist.get((today - timedelta(days=7)).isoformat(), {})
    hist[today.isoformat()] = {k: snapshot(b) for k, b in brands.items()}
    drafts = [d for d in load(DRAFTS, []) if d["at"][:10] == today.isoformat()]

    parts, text = [], []
    for k, b in brands.items():
        snap, old = hist[today.isoformat()][k], week_ago.get(k, {})
        cells = []
        for plat in ("facebook", "instagram", "threads"):
            v = snap.get(plat)
            delta = "" if v is None or old.get(plat) is None else f" ({v - old[plat]:+d} in 7 days)"
            cells.append(f"{plat.title()}: {'?' if v is None else v}{delta}")
        errs = [snap[e] for e in ("meta_error", "threads_error") if e in snap]
        mine = [d for d in drafts if d["user"] == b.get("tiktok_user")]
        parts.append(f"<h2 style='margin-bottom:4px'>{html.escape(b['name'])}</h2><p>Followers: {' · '.join(cells)}</p>"
                     + (f"<p style='color:#b00'>Check: {html.escape('; '.join(errs))}</p>" if errs else ""))
        text.append(f"== {b['name']} ==\nFollowers: {' | '.join(cells)}")
        if mine:
            parts.append(f"<div style='border:3px solid #f60;padding:10px;border-radius:8px'><b>TikTok: SWITCH TO "
                         f"@{html.escape(b['tiktok_user'])} FIRST</b> (profile → tap your name → pick @{html.escape(b['tiktok_user'])}), "
                         f"then open each draft notification, paste the caption, Post.")
            for d in mine:
                parts.append(f"<p><b>{d['at'][11:16]}</b> {html.escape(d['video'])}</p><pre style='white-space:pre-wrap;"
                             f"background:#f4f4f4;padding:8px'>{html.escape(d['caption'])}</pre>")
                text.append(f"TikTok @{b['tiktok_user']} {d['at'][11:16]} ({d['video']}):\n{d['caption']}")
            parts.append("</div>")
    n = len(drafts)
    subject = f"Socials {today}: {n} TikTok draft{'s' if n != 1 else ''} to publish" if n else f"Socials {today}: followers"
    body = "<div style='font-family:sans-serif;max-width:680px'>" + "".join(parts) + "</div>"
    if a.dry_run:
        print(subject + "\n\n" + "\n\n".join(text))
        return 0
    FOLLOWERS.write_text(json.dumps(hist, indent=1))
    to = [x.strip() for x in os.environ.get("STATS_RECIPIENTS", "").split(",") if x.strip()]
    if not to:
        print("no STATS_RECIPIENTS - not sent")
        return 1
    sys.path.insert(0, str(Path.home() / "claude-code" / "qconnec" / "qconnec-mail"))
    from cron_sender import send
    msg = EmailMessage()
    msg["From"] = "QCONNEC Socials <campusplug.qconnec@gmail.com>"
    msg["To"] = ", ".join(to)
    msg["Subject"] = subject
    msg.set_content(subject + "\n\n" + "\n\n".join(text))
    msg.add_alternative(body, subtype="html")
    print(f"sent '{subject}' via {send(msg, print)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
