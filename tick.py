#!/usr/bin/env python3
"""One scheduler tick for the Campus Plug feed bots on GitHub Actions.

The workflow fires every 10 minutes (GitHub may start it late or skip one), so this
script works out which jobs are due instead of trusting the cron minute. The times
are the old crontab on the home PC, in SAST:

  06:15 community am    06:30 opportunities collect + digest mail + morning slot    07:00 user stats mail
  12:00 social radar mail    11:30 midday slot
  12:45 community pm    15:00 afternoon slot    18:30 evening slot    21:30 daily report
  Mon 08:00 weekly report
  scout hourly 06-22, opportunity bots (2 listings) hourly 07-21, publish every tick 07-22

A daily job runs once on the first tick after its time and before its deadline, so a
late tick catches up and a missed morning never fires at night. A job is marked as
attempted even when it fails, so a broken step never re-runs every 10 minutes.

  python3 tick.py            run whatever is due
  python3 tick.py --list     show what would run now, run nothing
  python3 tick.py --only publish scout   run just these jobs (manual trigger)
"""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

SAST = ZoneInfo("Africa/Johannesburg")
ROOT = Path(__file__).resolve().parent
TREND = ROOT / "trend-bots"
OPP = ROOT / "opportunities"
RADAR = ROOT / "social-radar"
STATS = ROOT / "user-stats"
CAMP = ROOT / "campaign"
STORE = ROOT / "store-sync"
SOSHAL = ROOT / "soshal"
CPUGC = ROOT / "cpugc"
AMB = ROOT / "ambassadors"
GROWTH = ROOT / "growth"
STATE = ROOT / "tick-state.json"

PY = sys.executable
TREND_RUN = [PY, "run.py"]

# name: (start HH:MM, deadline HH:MM, weekday or None, cwd, [commands], timeout minutes)
DAILY = {
    "community-am":   ("06:15", "12:00", None, TREND, [TREND_RUN + ["community", "am"]], 30),
    "opp-collect":    ("06:30", "21:00", None, OPP, [[PY, "scripts/collect.py"], [PY, "scripts/posts.py"]], 25),
    # Fliers + today's social posting plan + the daily opportunities mail (was the 06:30 sa-opportunities cron on the home PC).
    "opp-digest":     ("06:30", "21:00", None, OPP, [[PY, "scripts/fliers.py"], [PY, "scripts/social_plan.py"], [PY, "scripts/meta_post.py", "--stage"], [PY, "scripts/shorts.py"], [PY, "scripts/email_digest.py"]], 45),
    "user-stats":     ("07:00", "12:00", None, STATS, [[PY, "stats_email.py"]], 10),
    # So-Shal campaign report: posted / failed / not posted + TikTok draft captions (only while live).
    "soshal-digest":  ("21:30", "23:50", None, SOSHAL, [[PY, "digest.py"]], 10),
    # All brands: TikTok draft captions grouped by account ("switch to @x first") + follower counts (growth/nightly.py).
    "growth-nightly": ("20:15", "23:50", None, GROWTH, [[PY, "nightly.py"]], 10),
    "video-guard-report": ("22:45", "23:55", None, GROWTH, [[PY, "video_guard.py", "--report"]], 10),
    # Inbox sweeps, both brands, 4 a day between 07:00 and 17:00 (owner 2026-12-17): answer safe comments, DMs and Threads
    # replies from people who wrote to us first, mail the rest. Each window closes before the next opens, so they never double up.
    "soshal-inbox-early": ("07:00", "09:50", None, SOSHAL, [[PY, "inbox.py"]], 20),
    "soshal-inbox-am": ("10:00", "12:50", None, SOSHAL, [[PY, "inbox.py"]], 20),
    "soshal-inbox": ("13:00", "15:50", None, SOSHAL, [[PY, "inbox.py"]], 20),
    "soshal-inbox-pm": ("16:00", "17:00", None, SOSHAL, [[PY, "inbox.py"]], 20),
    "cp-inbox-early": ("07:00", "09:50", None, CAMP, [[PY, "inbox.py"]], 20),
    "cp-inbox-am": ("10:00", "12:50", None, CAMP, [[PY, "inbox.py"]], 20),
    "cp-inbox-mid": ("13:00", "15:50", None, CAMP, [[PY, "inbox.py"]], 20),
    "cp-inbox-pm": ("16:00", "17:00", None, CAMP, [[PY, "inbox.py"]], 20),
    "social-radar":   ("12:00", "18:00", None, RADAR, [[PY, "agent.py"]], 55),
    "slot-morning":   ("06:30", "11:00", None, TREND, [TREND_RUN + ["slot", "morning"]], 40),
    "slot-midday":    ("11:30", "15:00", None, TREND, [TREND_RUN + ["slot", "midday"]], 40),
    "community-pm":   ("12:45", "18:00", None, TREND, [TREND_RUN + ["community", "pm"]], 30),
    "slot-afternoon": ("15:00", "18:00", None, TREND, [TREND_RUN + ["slot", "afternoon"]], 40),
    "slot-evening":   ("18:30", "21:30", None, TREND, [TREND_RUN + ["slot", "evening"]], 40),
    "report-daily":   ("21:30", "23:59", None, TREND, [TREND_RUN + ["report", "daily"]], 10),
    "report-weekly":  ("08:00", "23:59", 0, TREND, [TREND_RUN + ["report", "weekly"]], 10),
    # Traction campaign (campaign/run.py): today's plan + posters + Short, the trend-desk repost,
    # poll results, and the Monday Plug Pulse report. Posting is the campaign-post repeat job.
    "campaign-make":    ("06:45", "15:00", None, CAMP, [[PY, "run.py", "make"]], 30),
    "campaign-pulse":   ("17:15", "21:00", None, CAMP, [[PY, "run.py", "pulse"]], 10),
    "campaign-collect": ("21:45", "23:59", None, CAMP, [[PY, "run.py", "collect"]], 15),
    "campaign-report":  ("08:30", "23:59", 0, CAMP, [[PY, "run.py", "collect"], [PY, "run.py", "report"]], 20),
    # Plug Store <- Core Group (Apple): price list, products, availability, 15 % Plug Deals by season, front card, feed promos.
    "store-sync":       ("06:20", "20:00", None, STORE, [[PY, "run.py", "sync"]], 40),
    "store-check":      ("13:20", "21:00", None, STORE, [[PY, "run.py", "check"]], 25),
    # Owner's Google Drive inbox (price list, discounts, posters), Mondays and Thursdays.
    "store-drive-mon":  ("07:10", "20:00", 0, STORE, [[PY, "run.py", "drive"]], 45),
    "store-drive-thu":  ("07:10", "20:00", 3, STORE, [[PY, "run.py", "drive"]], 45),
}

# name: (first hour, last hour, minimum minutes between runs, cwd, command, timeout minutes)
REPEAT = {
    "scout":       (6, 22, 55, TREND, TREND_RUN + ["scout"], 20),
    "opp-publish": (7, 21, 55, OPP, [PY, "scripts/app_publish.py", "--all", "--max", "2"], 10),
    "publish":     (7, 22, 0, TREND, TREND_RUN + ["publish"], 10),
    # Posts the Meta slots of today's social plan (FB Page, Instagram, Threads) once each.
    "meta-post":   (7, 23, 0, OPP, [PY, "scripts/meta_post.py"], 15),
    # Posts the WhatsApp Channel, TikTok and YouTube Shorts slots once each.
    "channel-post": (7, 23, 0, OPP, [PY, "scripts/channel_post.py"], 20),
    # Posts every due item of today's campaign plan once per platform.
    "campaign-post": (7, 23, 0, CAMP, [PY, "run.py", "post"], 30),
    # Plug Store deal / new-product / poster posts queued by store-sync -> FB Page, Instagram, Threads.
    "store-social": (7, 21, 0, STORE, [PY, "run.py", "social"], 15),
    # So-Shal launch campaign (soshal/queue.json): off until soshal/config.json is live with a go_live date.
    "soshal-post": (6, 23, 0, SOSHAL, [PY, "post.py"], 30),
    # Campus Plug student UGC videos (cpugc/manifest.json, 2 a day): Reels, FB video, TikTok, Threads, YouTube, WhatsApp.
    "cpugc-post": (11, 23, 0, CPUGC, [PY, "post.py"], 30),
    # Ambassador sign-up and approval emails queued by the database (046).
    "ambassador-mail": (6, 22, 0, AMB, [PY, "mail.py"], 5),
    # Video guard (owner 2026-12-17): re-posts any So-Shal / Campus Plug UGC video that missed its slot (growth/video_guard.py).
    "video-guard": (6, 22, 10, GROWTH, [PY, "video_guard.py"], 20),
    # LinkedIn, both company pages, one post every 4 hours (growth/linkedin.json slots).
    "linkedin": (6, 23, 0, GROWTH, [PY, "linkedin.py"], 15),
}

# Manual-only jobs (run with --only): token checks that post nothing.
MANUAL = {
    "channel-check": (OPP, [PY, "scripts/channel_post.py", "--check"], 5),
    "meta-check": (OPP, [PY, "scripts/meta_post.py", "--check"], 5),
    "shorts": (OPP, [PY, "scripts/shorts.py"], 20),
    # Catch-up posts after a fix: today's IG/FB stories and today's failed TikTok, whatever the time.
    "stories-now": (OPP, [PY, "scripts/meta_post.py", "--stories-now"], 15),
    "campaign-dry": (CAMP, [PY, "run.py", "post", "--dry-run"], 5),
    "store-dry": (STORE, [PY, "run.py", "sync", "--dry-run"], 30),
    "store-rebuild": (STORE, [PY, "run.py", "sync", "--force-build"], 40),
    "store-drive": (STORE, [PY, "run.py", "drive"], 45),
    "store-drive-dry": (STORE, [PY, "run.py", "drive", "--dry-run"], 45),
    # Catch-up: post today's poll items whatever the time (e.g. after a missed 10:00 slot).
    "campaign-polls-now": (CAMP, [PY, "run.py", "post", "--force", "poll-app", "poll-threads"], 10),
    # Upload the last 7 days' Shorts that never reached YouTube (rebuilt as they were that day).
    "yt-backfill": (OPP, [PY, "scripts/yt_backfill.py"], 90),
    "soshal-check": (SOSHAL, [PY, "post.py", "--check"], 5),
    "growth-dry": (GROWTH, [PY, "nightly.py", "--dry-run"], 5),
    # Post every recent post that never reached LinkedIn (both pages, oldest first), then the dry run.
    "linkedin-backfill": (GROWTH, [PY, "linkedin.py", "--backfill"], 40),
    "linkedin-dry": (GROWTH, [PY, "linkedin.py", "--dry-run"], 5),
    # Is Campus Plug's WhatsApp linked device still logged in, and which channel does it reach? (no post)
    "wa-check": (OPP, ["node", "scripts/wa/wa_post.mjs", "--check"], 5),
    "soshal-dry": (SOSHAL, [PY, "post.py", "--dry-run"], 5),
    "video-guard-dry": (GROWTH, [PY, "video_guard.py", "--dry-run"], 10),
    "soshal-inbox-now": (SOSHAL, [PY, "inbox.py"], 20),
    "cp-inbox-now": (CAMP, [PY, "inbox.py"], 20),
    "cp-inbox-dry": (CAMP, [PY, "inbox.py", "--dry-run"], 20),
    "soshal-inbox-dry": (SOSHAL, [PY, "inbox.py", "--dry-run"], 20),
    "tiktok-now": (OPP, [PY, "scripts/channel_post.py", "--only", "tiktok", "--force"], 20),  # re-render today's Short after a failure
}

# Each job logs where its cron line used to (logs/<job>.log), so the logs read the same.
LOG_NAME = {"campaign-make": "campaign", "campaign-pulse": "campaign", "campaign-collect": "campaign",
            "campaign-report": "campaign", "campaign-post": "campaign", "store-sync": "store-sync", "store-check": "store-sync", "store-dry": "store-sync", "store-rebuild": "store-sync", "store-drive": "store-sync", "store-drive-dry": "store-sync", "store-drive-mon": "store-sync", "store-drive-thu": "store-sync", "store-social": "store-sync", "campaign-dry": "campaign", "campaign-polls-now": "campaign", "cp-inbox-am": "campaign", "cp-inbox-early": "campaign", "cp-inbox-mid": "campaign", "cp-inbox-pm": "campaign", "cp-inbox-now": "campaign", "cp-inbox-dry": "campaign",
            "opp-collect": "run", "opp-digest": "digest", "user-stats": "run", "social-radar": "cron", "opp-publish": "app_publish", "meta-post": "meta_post", "channel-post": "channel_post", "stories-now": "meta_post", "tiktok-now": "channel_post", "yt-backfill": "channel_post", "publish": "publish", "scout": "scout",
            "report-daily": "report", "report-weekly": "report",
            "soshal-post": "soshal", "soshal-digest": "soshal", "soshal-check": "soshal", "soshal-dry": "soshal",
            "soshal-inbox": "soshal", "soshal-inbox-am": "soshal", "soshal-inbox-early": "soshal", "soshal-inbox-pm": "soshal", "soshal-inbox-now": "soshal", "soshal-inbox-dry": "soshal",
            "cpugc-post": "cpugc", "ambassador-mail": "ambassadors", "growth-nightly": "growth", "growth-dry": "growth", "video-guard": "video_guard", "video-guard-report": "video_guard",
            "linkedin": "linkedin", "linkedin-backfill": "linkedin", "linkedin-dry": "linkedin"}


def hm(text):
    h, m = text.split(":")
    return int(h), int(m)


def due_jobs(now, state):
    today = now.date().isoformat()
    jobs = []
    for name, (start, deadline, weekday, cwd, cmds, limit) in DAILY.items():
        if weekday is not None and now.weekday() != weekday:
            continue
        if not hm(start) <= (now.hour, now.minute) <= hm(deadline):
            continue
        if state.get(name) == today:
            continue
        jobs.append((name, cwd, cmds, limit))
    for name, (first, last, gap, cwd, cmd, limit) in REPEAT.items():
        if not first <= now.hour <= last:
            continue
        prev = state.get(name)
        if gap and prev and now - datetime.fromisoformat(prev) < timedelta(minutes=gap):
            continue
        jobs.append((name, cwd, [cmd], limit))
    return jobs


def log_path(name, cwd):
    stem = LOG_NAME.get(name) or name.split("-", 1)[0]
    path = cwd / "logs" / f"{stem}.log"
    path.parent.mkdir(exist_ok=True)
    return path


def run_job(name, cwd, cmds, limit):
    log = log_path(name, cwd)
    status = 0
    with log.open("a") as fh:
        for cmd in cmds:
            try:
                status = subprocess.run(cmd, cwd=cwd, stdout=fh, stderr=subprocess.STDOUT,
                                        timeout=limit * 60).returncode
            except subprocess.TimeoutExpired:
                status = 124
            if status:
                fh.write(f"{datetime.now(SAST):%F %T} {' '.join(cmd[1:])} exited {status}\n")
                break
    lines = log.read_text(errors="replace").splitlines()[-5000:]
    log.write_text("\n".join(lines) + "\n")
    return status


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--only", nargs="*")
    args = ap.parse_args()

    for base in (TREND, OPP, RADAR, STATS):  # run.sh used to create these; the bots write into them unchecked
        for sub in ("logs", "state", "out"):
            (base / sub).mkdir(exist_ok=True)
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    now = datetime.now(SAST).replace(tzinfo=None)
    if args.only:
        table = {n: (v[3], v[4], v[5]) for n, v in DAILY.items()}
        table.update({n: (v[3], [v[4]], v[5]) for n, v in REPEAT.items()})
        table.update({n: (v[0], [v[1]], v[2]) for n, v in MANUAL.items()})
        unknown = set(args.only) - set(table)
        if unknown:
            sys.exit(f"unknown job(s): {', '.join(sorted(unknown))}; known: {', '.join(table)}")
        jobs = [(n, *table[n]) for n in args.only]
    else:
        jobs = due_jobs(now, state)

    print(f"{now:%F %T} SAST due: {', '.join(j[0] for j in jobs) or 'nothing'}", flush=True)
    if args.list:
        return
    failed = []
    for name, cwd, cmds, limit in jobs:
        status = run_job(name, cwd, cmds, limit)
        state[name] = now.date().isoformat() if name in DAILY else now.isoformat(timespec="seconds")
        STATE.write_text(json.dumps(state, indent=2) + "\n")
        print(f"  {name}: {'ok' if status == 0 else f'exit {status}'}", flush=True)
        if status:
            failed.append(name)
    # One failing job must not block the state push, so this only reports.
    if failed:
        print(f"::warning::failed: {', '.join(failed)} (see the job logs in the state repo)")


if __name__ == "__main__":
    main()
