#!/usr/bin/env python3
"""So-Shal daily social report (21:30 SAST, tick job `soshal-digest`), sent only while the campaign is live.

Lesson from Campus Plug: failures sat silently in logs for days, and TikTok drafts (unaudited app) arrive
WITHOUT their caption. So every evening this mails:
  - every item due today: posted (with link/id), FAILED (with the error), or skipped (platform not connected)
  - the TikTok captions to paste into today's inbox drafts
  - tomorrow's schedule, so a missing connection can be fixed in time

Recipients: SOSHAL_DIGEST_TO, else STATS_RECIPIENTS (the owner). From: campusplug.qconnec@gmail.com.

    python3 soshal/digest.py            # send today's report (only when live)
    python3 soshal/digest.py --dry-run  # write out/digest-<date>.html, send nothing
    python3 soshal/digest.py --day 2026-12-08 --dry-run
"""
import argparse
import html
import json
import os
import sys
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
SAST = ZoneInfo("Africa/Johannesburg")
NAMES = {"facebook": "Facebook", "instagram": "Instagram", "igstory": "Instagram Story", "threads": "Threads",
         "x": "X", "whatsapp": "WhatsApp Channel", "tiktok": "TikTok", "youtube": "YouTube Shorts"}


def load(p, default):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return default


SKIP = set()


def items_for(q, go_live, day):
    n = (day - date.fromisoformat(go_live)).days
    return [i for i in q["posts"] if i["day"] == n and i["platform"] not in SKIP]


def row(i, st):
    name = NAMES.get(i["platform"], i["platform"])
    if "id" in st:
        state, colour, note = "posted", "#16a34a", st.get("note", "")
        if str(st["id"]).isdigit() and i["platform"] == "x":
            note = f"https://x.com/soshalapp/status/{st['id']}"
    elif "error" in st:
        state, colour, note = "FAILED", "#dc2626", st["error"]
    else:
        state, colour, note = "not posted", "#d97706", "platform not connected, or the slot was missed"
    return (f"<tr><td>{i['time']}</td><td>{name}</td><td style='color:{colour};font-weight:600'>{state}</td>"
            f"<td style='font-size:12px'>{html.escape(note)}</td></tr>"), state


def render(day, cfg, q, done):
    today = items_for(q, cfg["go_live"], day)
    tomorrow = items_for(q, cfg["go_live"], day + timedelta(days=1))
    rows, counts = [], {"posted": 0, "FAILED": 0, "not posted": 0}
    for i in today:
        r, state = row(i, done.get(i["id"], {}))
        rows.append(r)
        counts[state] += 1
    tiktok = [i for i in today if i["platform"] == "tiktok"]
    tt = "".join(f"<p><b>{i['time']}</b> TikTok draft caption (open TikTok, tap the draft notification, "
                 f"paste, Post):</p><pre style='background:#f3f0ff;padding:10px;white-space:pre-wrap'>"
                 f"{html.escape(i['text'])}</pre>" for i in tiktok)
    nxt = "".join(f"<li>{i['time']} {NAMES.get(i['platform'], i['platform'])}</li>" for i in tomorrow) \
        or "<li>nothing queued: add the next week (so-shal-social-autopost skill)</li>"
    n = (day - date.fromisoformat(cfg["go_live"])).days
    subject = (f"So-Shal socials day {n} ({day}): {counts['posted']} posted, {counts['FAILED']} failed, "
               f"{counts['not posted']} not posted")
    body = (f"<div style='font-family:Arial,sans-serif;max-width:680px'>"
            f"<h2 style='color:#7C3AED'>So-Shal launch campaign: day {n}</h2>"
            f"<table cellpadding='6' style='border-collapse:collapse;font-size:14px'>"
            f"<tr style='background:#120B2E;color:#fff'><th>Time</th><th>Platform</th><th>Status</th><th>Detail</th></tr>"
            f"{''.join(rows) or '<tr><td colspan=4>nothing scheduled today</td></tr>'}</table>"
            f"{tt}<h3>Tomorrow</h3><ul>{nxt}</ul>"
            f"<p style='color:#666;font-size:12px'>Failed or not posted? Fix the connection "
            f"(python3 soshal/connect.py &lt;platform&gt;), then post it with post.py --now ID.</p></div>")
    text = subject + "\n\n" + "\n".join(
        f"{i['time']} {NAMES.get(i['platform'], i['platform'])}: "
        f"{'posted' if 'id' in done.get(i['id'], {}) else ('FAILED' if 'error' in done.get(i['id'], {}) else 'not posted')}"
        for i in today) + "".join(f"\n\nTikTok caption ({i['time']}):\n{i['text']}" for i in tiktok)
    return subject, body, text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--day")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    cfg = load(HERE / "config.json", {})
    SKIP.update(cfg.get("skip_platforms", []))
    if not a.dry_run and not (cfg.get("live") and cfg.get("go_live")):
        print("so-shal campaign not live - no report")
        return 0
    if not cfg.get("go_live"):
        cfg["go_live"] = date.today().isoformat()   # dry run before go-live: pretend today is day 0
    day = date.fromisoformat(a.day) if a.day else datetime.now(SAST).date()
    if day < date.fromisoformat(cfg["go_live"]):
        print("before go-live - no report")
        return 0
    subject, body, text = render(day, cfg, load(HERE / "queue.json", {"posts": []}),
                                 load(HERE / "state" / "posted.json", {}))
    if a.dry_run:
        out = HERE / "out"
        out.mkdir(exist_ok=True)
        (out / f"digest-{day}.html").write_text(body)
        print(f"dry run: {subject} -> out/digest-{day}.html")
        return 0
    to = [x.strip() for x in (os.environ.get("SOSHAL_DIGEST_TO") or os.environ.get("STATS_RECIPIENTS", "")).split(",")
          if x.strip()]
    if not to:
        print("no recipients (SOSHAL_DIGEST_TO / STATS_RECIPIENTS) - not sent")
        return 1
    sys.path.insert(0, str(Path.home() / "claude-code" / "qconnec" / "qconnec-mail"))
    from cron_sender import send
    msg = EmailMessage()
    msg["From"] = "So-Shal Socials <campusplug.qconnec@gmail.com>"
    msg["To"] = ", ".join(to)
    msg["Subject"] = subject
    msg.set_content(text)
    msg.add_alternative(body, subtype="html")
    print(f"sent '{subject}' via {send(msg, print)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
