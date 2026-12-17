#!/usr/bin/env python3
"""Video post guard (owner ask 2026-12-17: "make sure these videos post as scheduled ... and correct it if a
video didn't post"). Tick job `video-guard` (every tick 06-23) + `video-guard-report` (22:45 mail).

Watches every scheduled UGC video post of every brand that runs a video series:
  So-Shal      soshal/queue.json items from soshal/ugc.py (ids end in -U<nn>), state soshal/state/posted.json
  Campus Plug  cpugc/post.py queue(), state cpugc/state/posted.json
For each video post whose time is at least LATE_MIN minutes past (looking back LOOKBACK_H hours):
  posted                 -> ok
  nothing recorded       -> the poster missed it (late tick, crash, token not yet loaded): post it now with post.py --now
  failed, safe to retry  -> post it again with post.py --now (the poster's own retries are used up or its grace has passed)
  failed at a publish step, or on a token / permission error -> not retried (could post twice, or needs the owner);
                            listed in the report as "needs you"
At most GUARD_TRIES catch-up attempts per post, GAP_MIN minutes apart; catch-ups only 06:00-22:30 SAST.
State: growth/state/video_guard.json. Lesson L16 in growth/LESSONS.md.

    python3 growth/video_guard.py              # check and fix
    python3 growth/video_guard.py --dry-run    # show what it would do
    python3 growth/video_guard.py --status     # today's video posts per brand, changes nothing
    python3 growth/video_guard.py --report     # mail today's summary (tick job video-guard-report)
"""
import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STATE = HERE / "state" / "video_guard.json"
SAST = ZoneInfo("Africa/Johannesburg")
LATE_MIN, LOOKBACK_H, GUARD_TRIES, GAP_MIN = 25, 30, 3, 30
CATCHUP_HOURS = ((6, 0), (22, 30))
NEEDS_OWNER = re.compile(r"token|expired|oauth|permission|not authori[sz]ed|invalid_grant|unauthori[sz]ed|\b40[13]\b|"
                         r"session|logged out|scope|review", re.I)
PY = sys.executable

sys.path.insert(0, str(HERE))
import retry  # noqa: E402  (growth/retry.py: which errors came from a publish step)


def load(p, default):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return default


def _module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    spec.loader.exec_module(mod)
    return mod


def soshal_items():
    cfg = load(ROOT / "soshal/config.json", {})
    if not cfg.get("live") or not cfg.get("go_live"):
        return []
    base = date.fromisoformat(cfg["go_live"])
    skip = set(cfg.get("skip_platforms", []))
    out = []
    for i in load(ROOT / "soshal/queue.json", {"posts": []})["posts"]:
        if not re.search(r"-U\d+$", i["id"]) or i["platform"] in skip:
            continue
        d = base + timedelta(days=i["day"]); hh, mm = map(int, i["time"].split(":"))
        out.append(("So-Shal", i["id"], i["platform"], datetime(d.year, d.month, d.day, hh, mm, tzinfo=SAST)))
    return out


def cpugc_items():
    cfg = load(ROOT / "cpugc/config.json", {})
    if not cfg.get("live"):
        return []
    mod = _module(ROOT / "cpugc/post.py", "cpugc_post")
    skip = set(cfg.get("skip_platforms", []))
    return [("Campus Plug", i["id"], i["platform"], mod.when(i)) for i in mod.queue() if i["platform"] not in skip]


BRANDS = {
    "So-Shal": dict(items=soshal_items, posted=ROOT / "soshal/state/posted.json", cwd=ROOT / "soshal",
                    paused=ROOT / "soshal/state/PAUSE"),
    "Campus Plug": dict(items=cpugc_items, posted=ROOT / "cpugc/state/posted.json", cwd=ROOT / "cpugc",
                        paused=ROOT / "cpugc/state/PAUSE"),
}


def classify(entry):
    """ok | missing | retryable | needs_owner | pending (poster may still retry it)"""
    if entry and "id" in entry:
        return "ok"
    if not entry:
        return "missing"
    err = entry.get("error", "")
    if NEEDS_OWNER.search(err):
        return "needs_owner"
    if retry.PUBLISH.search(err):
        return "needs_owner"   # failed while publishing: it may be live already, a repost could double it
    return "retryable"


def scan(now):
    rows = []
    for brand, b in BRANDS.items():
        try:
            items = b["items"]()
        except Exception as exc:  # noqa: BLE001 - one brand's queue failing never hides the other
            rows.append((brand, f"(queue unreadable: {exc})", "-", now, "error", ""))
            continue
        done = load(b["posted"], {})
        for _, pid, platform, at in items:
            if not (now - timedelta(hours=LOOKBACK_H) <= at <= now - timedelta(minutes=LATE_MIN)):
                continue
            e = done.get(pid)
            rows.append((brand, pid, platform, at, classify(e), (e or {}).get("error", "")[:160]))
    return rows


def in_catchup_hours(now):
    return CATCHUP_HOURS[0] <= (now.hour, now.minute) <= CATCHUP_HOURS[1]


def fix(now, dry):
    gs = load(STATE, {})
    acted = 0
    for brand, pid, platform, at, status, err in scan(now):
        if status not in ("missing", "retryable"):
            continue
        b = BRANDS[brand]
        if b["paused"].exists() or not in_catchup_hours(now):
            continue
        g = gs.setdefault(pid, {"tries": 0})
        if g["tries"] >= GUARD_TRIES:
            continue
        if g.get("last") and now - datetime.fromisoformat(g["last"]) < timedelta(minutes=GAP_MIN):
            continue
        late = int((now - at).total_seconds() // 60)
        print(f"{brand} {pid}: {status} ({late} min late) -> {'would post now' if dry else 'posting now'}")
        if dry:
            continue
        p = subprocess.run([PY, "post.py", "--now", pid], cwd=b["cwd"], capture_output=True, text=True, timeout=600)
        out = (p.stdout + p.stderr).strip().splitlines()
        g.update(tries=g["tries"] + 1, last=now.isoformat(timespec="minutes"), was=status,
                 result=("fixed" if p.returncode == 0 else "failed"), detail=(out[-1] if out else "")[:200])
        print(f"  -> {g['result']}: {g['detail']}")
        acted += 1
        STATE.parent.mkdir(exist_ok=True)
        STATE.write_text(json.dumps(gs, indent=1, ensure_ascii=False))
    if not acted and not dry:
        print("video guard: every video post that is due has gone out (or is still inside its poster's window)")
    # forget entries older than a week
    cutoff = (now - timedelta(days=7)).isoformat()
    gs = {k: v for k, v in gs.items() if v.get("last", now.isoformat()) >= cutoff}
    if not dry:
        STATE.parent.mkdir(exist_ok=True)
        STATE.write_text(json.dumps(gs, indent=1, ensure_ascii=False))
    return 0


def summary(now):
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
    gs = load(STATE, {})
    lines, bad = [], 0
    for brand in BRANDS:
        rows = [r for r in scan(now) if r[0] == brand and r[3] >= day0]
        ok = sum(r[4] == "ok" for r in rows)
        fixed = [r for r in rows if r[4] == "ok" and gs.get(r[1], {}).get("result") == "fixed"]
        miss = [r for r in rows if r[4] != "ok"]
        bad += len(miss)
        lines.append(f"{brand}: {ok} of {len(rows)} video posts due so far went out"
                     + (f" ({len(fixed)} of them caught up by the guard)" if fixed else "") + ".")
        for r in miss:
            g = gs.get(r[1], {})
            why = {"needs_owner": "NEEDS YOU (token, permission, or failed while publishing: check the account)",
                   "missing": "not posted", "retryable": "failed"}.get(r[4], r[4])
            lines.append(f"  - {r[3]:%H:%M} {r[2]:9} {r[1]}: {why}; guard tries {g.get('tries', 0)}. {r[5]}")
    return bad, lines


def report(now, dry):
    bad, lines = summary(now)
    subject = (f"Video posts {now:%d %b}: {bad} need attention" if bad else f"Video posts {now:%d %b}: all posted")
    text = subject + "\n\n" + "\n".join(lines) + "\n\nVideo guard (growth/video_guard.py) re-posts missed or failed videos " \
        "every 10 minutes, 06:00-22:30. 'Needs you' items are left alone so nothing posts twice."
    print(text)
    if dry:
        return 0
    to = [x.strip() for x in (os.environ.get("SOSHAL_DIGEST_TO") or os.environ.get("STATS_RECIPIENTS", "")).split(",") if x.strip()]
    if not to:
        print("no recipients (SOSHAL_DIGEST_TO / STATS_RECIPIENTS) - not sent")
        return 1
    sys.path.insert(0, str(Path.home() / "claude-code" / "qconnec" / "qconnec-mail"))
    from cron_sender import send
    msg = EmailMessage()
    msg["From"] = "Video guard <campusplug.qconnec@gmail.com>"
    msg["To"] = ", ".join(to)
    msg["Subject"] = subject
    msg.set_content(text)
    print(f"sent '{subject}' via {send(msg, print)}")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--now", help="pretend it is this ISO time (testing)")
    a = ap.parse_args()
    now = datetime.fromisoformat(a.now).astimezone(SAST) if a.now else datetime.now(SAST)
    if a.status:
        bad, lines = summary(now)
        print("\n".join(lines))
        return 0
    if a.report:
        return report(now, a.dry_run)
    return fix(now, a.dry_run)


if __name__ == "__main__":
    sys.exit(main())
