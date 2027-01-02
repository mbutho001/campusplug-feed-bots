#!/usr/bin/env python3
"""Ambassador emails (owner 2026-12-29: onboarding and approvals online). Sends what the database queued in ambassador_mail (046):
to the student: form received, accepted, something to approve; to the team: new form, new answer.
The student's private page link is in their email only. Nothing personal is printed: this repo and its Actions log are public.

    python3 mail.py            send what is waiting
    python3 mail.py --dry-run  count what is waiting, send nothing
"""
import os
import sys
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path

import requests

sys.path.insert(0, str(Path.home() / "claude-code/qconnec/qconnec-mail"))
ENV = Path.home() / ".config/campusplug/app.env"
TEAM = [a.strip() for a in os.environ.get("STATS_RECIPIENTS", "").split(",") if a.strip()]
CONSOLE = "https://campusplug-dashboard.vercel.app/control/ambassadors"
SIGN = "\n\nThe Campus Plug team\ncampusplug@qconnec.co.za"


def text(m):
    link = f"https://campusplug.club/ambassadors/my#{m['portal_key']}"
    if m["kind"] == "received":
        return "We've got your Campus Plug ambassador form", (
            f"Hi {m['first_name']}\n\nThanks for signing up to be the plug at {m['campus']}. We read every form and we'll email you our answer.\n\n"
            f"This is your private page. You can change what we may use there at any time, and approve anything we make with you in it:\n{link}\n\n"
            "Keep this link to yourself: anyone who has it can answer for you.\n\n"
            "While you wait, open Campus Plug, tap Invite friends and find your code.\n\n"
            "Didn't fill in this form? Reply to this email and we'll delete it." + SIGN)
    if m["kind"] == "accepted":
        return "You're a Campus Plug ambassador", (
            f"Hi {m['first_name']}\n\nYou're in. You're now a Campus Plug ambassador at {m['campus']}.\n\n"
            f"Your guide is on your private page: your first two weeks, what to film and how paid campaigns work.\n{link}\n\n"
            "Start today: check in on the app, find your invite code and send it to 5 friends you can help sign up.\n\n"
            "You're now first in line for our incentives and prizes, and you can take part in paid campaigns with partner brands. When one comes up, we send you the brief and the fee, and you choose.\n\n"
            "There's still a reference letter from QCONNEC if you complete the programme. We tried offering only that. Nobody signed up.\n\n"
            "You can stop whenever you like." + SIGN)
    if m["kind"] == "piece":
        return "Can we post this with you in it?", (
            f"Hi {m['first_name']}\n\nWe've made something with you in it. Have a look and tell us yes or no:\n{link}\n\n"
            "We won't post it until you say yes. If you'd change something, write it there." + SIGN)
    if m["kind"] == "team_new":
        return f"New ambassador form: {m['full_name']}, {m['campus']}", f"See their form and photos, then accept or decline:\n{CONSOLE}"
    return f"{m['full_name']} answered on their ambassador page", (
        f"They answered an approval or changed what we may use. Check it before you post anything with them in it:\n{CONSOLE}")


def main():
    env = dict(line.split("=", 1) for line in ENV.read_text().splitlines() if "=" in line and not line.startswith("#"))
    url, key, token = (env[f"CAMPUSPLUG_{k}"].strip() for k in ("SUPABASE_URL", "SUPABASE_PUBLISHABLE", "TREND_BOT_TOKEN"))

    def rpc(fn, **args):
        r = requests.post(f"{url}/rest/v1/rpc/{fn}", json={"p_token": token, **args}, headers={"apikey": key}, timeout=60)
        if r.status_code >= 400:
            raise RuntimeError(f"{fn}: HTTP {r.status_code}")
        return r.json() if r.text else None

    waiting = rpc("ambassador_mail_next")
    if "--dry-run" in sys.argv:
        print(f"ambassador mail: {len(waiting)} waiting")
        return 0
    import cron_sender
    sent = failed = 0
    for m in waiting:
        team = m["kind"].startswith("team_")
        if team and not TEAM:
            print("ambassador mail: STATS_RECIPIENTS not set, team email kept")
            continue
        msg = EmailMessage()
        msg["From"] = formataddr(("Campus Plug", "campusplug.qconnec@gmail.com"))
        msg["To"] = ", ".join(TEAM) if team else m["email"]
        msg["Reply-To"] = "campusplug@qconnec.co.za"
        msg["Subject"], body = text(m)
        msg.set_content(body)
        try:
            cron_sender.send(msg)
        except Exception as exc:  # noqa: BLE001 - one bad address never stops the others; it stays queued
            failed += 1
            print(f"ambassador mail {m['id']} ({m['kind']}): FAILED {type(exc).__name__}")
            continue
        rpc("ambassador_mail_sent", p_id=m["id"])
        sent += 1
    if waiting:
        print(f"ambassador mail: {sent} sent, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
