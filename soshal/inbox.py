#!/usr/bin/env python3
"""So-Shal inbox sweep (07:00, 10:00, 13:00, 16:00 SAST; tick jobs `soshal-inbox-early`, `-am`, `soshal-inbox`, `-pm`).

Reads everything people sent @soshalapp since the last sweep and answers what is safe to answer:
  - Instagram comments on our posts           (reply: instagram_manage_comments)
  - Facebook comments on our Page posts        (reply: pages_manage_engagement)
  - Instagram DMs and Facebook Messenger       (reply inside Meta's 24-hour window: instagram_manage_messages /
                                                pages_messaging)
  - Threads replies to our threads             (reply: threads_manage_replies)
TikTok and YouTube have no comment/DM API on our apps: the mail says "check the app".

Each new message is classified by a free LLM (Groq gpt-oss, Gemini fallback). Only these are answered
automatically: praise, simple questions the feature facts below answer, a "yes / keen" to our
#BeTheConnector outreach, and "where do I download". Everything else (complaints, safety, privacy, money,
partnership terms, anything unclear) is NOT answered: it goes into the sweep's mail with a suggested reply.
A permission the token lacks is reported in the mail, never retried in a loop.

Access (2026-12-17): both brands' Page tokens carry every permission needed to read and answer Instagram and Facebook
comments, Instagram DMs and Messenger (list: opportunities/scripts/meta_token.py PAGE_PERMISSIONS). The read side was
tested clean for both that day. If a channel is refused again, the log says "access:" and the cron guard mails the owner.

State: soshal/state/inbox.json (handled ids). Mail: SOSHAL_DIGEST_TO, else STATS_RECIPIENTS.

    python3 soshal/inbox.py              # sweep, reply, mail
    python3 soshal/inbox.py --dry-run    # sweep and classify, reply to nothing, write out/inbox-<date>.html
"""
import argparse
import html
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STATE = HERE / "state" / "inbox.json"
SAST = ZoneInfo("Africa/Johannesburg")
MAX_AGE_DAYS = 7            # older messages are past Meta's reply window and stale anyway
MAX_AUTO_REPLIES = 40       # per sweep, a brake if something goes wrong
NO_LLM = "no LLM available"
MAX_RETRIES = 3             # sweeps that may try again when every free LLM was out of quota

sys.path.insert(0, str(HERE))
import post  # noqa: E402  (sets the So-Shal env names and imports meta_post)
meta_post = post.meta_post
sys.path.insert(0, str(ROOT / "trend-bots" / "engine"))
import llm  # noqa: E402
import copy_lint  # noqa: E402  (marketingskills AI-tell rules + check)

import comms  # noqa: E402  shared facts + growth ask (owner rule 2026-12-12)
FACTS = comms.FACTS + "\n\n" + comms.GROWTH_RULES

SYSTEM = ("You answer messages sent to So-Shal's social accounts. Voice: warm, brief, South African English, "
          "no emojis overload (one at most), no hashtags except #BeTheConnector when relevant, never pushy. "
          "Use only these facts:\n" + FACTS + "\n\n" + copy_lint.RULES)

PROMPT = """Message on {platform} ({kind}) from @{who}:
\"\"\"{text}\"\"\"
{context}
Classify it and, if it is safe, write our reply (max 60 words for DMs, 30 for comments; a comment reply starts
with @{who}). Categories:
  auto_ok: praise / thanks / emoji-only love; a simple question the facts answer; "how/where do I download";
           a club/host/organiser saying yes or keen (reply: thank them, then the three steps in one or two short
           sentences: download So-Shal and register at https://so-shal.vercel.app/get?src=ig_dm , add their event as a
           plan themselves (purple button in the middle, "Your own idea"), invite their crew from the app; once it
           is on the app, we promote it in the app and on all our social media accounts; send us a screenshot); a no-thanks (reply: graceful thanks,
           no follow-up). Every auto_ok reply to a person (not to spam) ends by inviting them to download So-Shal
           and post a plan, unless they said no.
  human: complaints, bugs, account/login problems, safety, privacy, data deletion, money or paid partnership
         terms, media/press, anything personal or unclear, anything the facts do not answer.
  ignore: spam, scams, bots, unrelated promotion.
Return ONLY JSON: {{"category": "auto_ok|human|ignore", "reason": "<8 words>", "reply": "<our reply or suggested
reply for human>"}}"""


def load(p, default):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return default


def recent(ts):
    try:
        t = datetime.fromisoformat(ts.replace("+0000", "+00:00"))
    except (AttributeError, ValueError):
        return True
    return datetime.now(timezone.utc) - t < timedelta(days=MAX_AGE_DAYS)


def classify(item, log):
    prompt = PROMPT.format(platform=item["platform"], kind=item["kind"], who=item["who"],
                           text=item["text"][:1500], context=item.get("context", ""))
    for provider, model in (("groq", "openai/gpt-oss-120b"), ("groq", "openai/gpt-oss-20b"),
                            ("gemini", "gemini-flash-latest")):
        if not llm.available(provider):
            continue
        try:
            text, _ = llm.call(provider, prompt, model, search=False, system=SYSTEM, timeout=90)
            out = llm.parse_json(text)
            if isinstance(out, dict) and out.get("category") in ("auto_ok", "human", "ignore"):
                out["reply"], tells = copy_lint.check(str(out.get("reply") or ""))
                if tells and out["category"] == "auto_ok":  # never auto-send copy that fails the check
                    out["category"], out["reason"] = "human", f"copy lint: {', '.join(tells)}"[:60]
                return out
        except llm.LLMError as exc:
            log(f"  llm {provider}/{model}: {exc}")
    return {"category": "human", "reason": NO_LLM, "reply": ""}


# ---------------------------------------------------------------- collectors (each returns items, problems)

def meta_items(log):
    items, problems = [], []
    pg = post.meta_page()
    if not pg:
        return items, ["Facebook/Instagram: SOSHAL_META_PAGE_TOKEN not set"]
    tok, page_id, ig_id = pg
    G = meta_post.GRAPH

    def get(url, params, label):
        try:
            return meta_post.call("GET", url, dict(params, access_token=tok))
        except Exception as exc:  # noqa: BLE001  (permission or API error: report, carry on)
            problems.append(f"{label}: {str(exc)[:200]}")
            return {}

    if ig_id:
        me = get(f"{G}/{ig_id}", {"fields": "username"}, "Instagram account")
        ig_user = me.get("username", "soshalapp")
        media = get(f"{G}/{ig_id}/media", {"fields": "id,caption,permalink,timestamp,comments.limit(50)"
                                           "{id,text,username,timestamp,replies{username}}", "limit": 25},
                    "Instagram comments")
        for m in media.get("data", []):
            for c in (m.get("comments") or {}).get("data", []):
                answered = any(r.get("username") == ig_user for r in (c.get("replies") or {}).get("data", []))
                if c.get("username") == ig_user or answered or not recent(c.get("timestamp", "")):
                    continue
                items.append({"id": f"igc:{c['id']}", "platform": "Instagram", "kind": "comment",
                              "who": c.get("username", "?"), "text": c.get("text", ""), "link": m.get("permalink"),
                              "context": f"Our post said: {(m.get('caption') or '')[:300]}",
                              "reply_to": ("ig_comment", c["id"])})
    posts = get(f"{G}/{page_id}/posts", {"fields": "id,permalink_url,message,comments.limit(50)"
                                         "{id,message,from,created_time,comments{from}}", "limit": 25},
                "Facebook comments")
    for p in posts.get("data", []):
        for c in (p.get("comments") or {}).get("data", []):
            frm = c.get("from") or {}
            answered = any((r.get("from") or {}).get("id") == page_id for r in (c.get("comments") or {}).get("data", []))
            if frm.get("id") == page_id or answered or not recent(c.get("created_time", "")):
                continue
            items.append({"id": f"fbc:{c['id']}", "platform": "Facebook", "kind": "comment",
                          "who": frm.get("name", "someone"), "text": c.get("message", ""),
                          "link": p.get("permalink_url"), "context": f"Our post said: {(p.get('message') or '')[:300]}",
                          "reply_to": ("fb_comment", c["id"])})
    for platform, label in (("instagram", "Instagram DMs"), ("messenger", "Facebook Messenger")):
        convs = get(f"{G}/{page_id}/conversations", {"platform": platform, "limit": 25,
                    "fields": "id,updated_time,messages.limit(6){id,message,from,created_time}"}, label)
        for cv in convs.get("data", []):
            msgs = (cv.get("messages") or {}).get("data", [])
            if not msgs:
                continue
            last = msgs[0]                                   # newest first
            frm = last.get("from") or {}
            if frm.get("id") in (page_id, ig_id) or not recent(last.get("created_time", "")):
                continue                                     # we spoke last, or too old to answer
            ours = [m.get("message", "") for m in msgs[1:] if (m.get("from") or {}).get("id") in (page_id, ig_id)]
            items.append({"id": f"dm:{last['id']}", "platform": "Instagram" if platform == "instagram" else "Facebook",
                          "kind": "DM", "who": frm.get("username") or frm.get("name", "someone"),
                          "text": last.get("message", "") or "(attachment)",
                          "context": f"Our earlier message to them: {ours[0][:500]}" if ours else "",
                          "reply_to": ("dm", frm.get("id"))})
    return items, problems


def threads_items(log):
    items, problems = [], []
    tok = meta_post.threads_token()
    if not tok:
        return items, ["Threads: SOSHAL_THREADS_TOKEN not set"]
    T = meta_post.THREADS
    try:
        me = meta_post.call("GET", f"{T}/me", {"fields": "id,username", "access_token": tok})
        mine = meta_post.call("GET", f"{T}/me/threads", {"fields": "id,text,permalink", "limit": 20,
                                                         "access_token": tok}).get("data", [])
        for th in mine:
            reps = meta_post.call("GET", f"{T}/{th['id']}/replies", {
                "fields": "id,text,username,timestamp,has_replies", "access_token": tok}).get("data", [])
            for r in reps:
                if r.get("username") == me.get("username") or not recent(r.get("timestamp", "")):
                    continue
                items.append({"id": f"thr:{r['id']}", "platform": "Threads", "kind": "reply",
                              "who": r.get("username", "?"), "text": r.get("text", ""), "link": th.get("permalink"),
                              "context": f"Our thread said: {(th.get('text') or '')[:300]}",
                              "reply_to": ("threads", r["id"])})
    except Exception as exc:  # noqa: BLE001
        problems.append(f"Threads replies: {str(exc)[:200]}")
    return items, problems


# ---------------------------------------------------------------- replying

def send_reply(item, text):
    kind, target = item["reply_to"]
    G = meta_post.GRAPH
    if kind in ("ig_comment", "fb_comment", "dm"):
        tok, page_id, _ = post.meta_page()
        if kind == "ig_comment":
            return meta_post.call("POST", f"{G}/{target}/replies", {"message": text, "access_token": tok}).get("id")
        if kind == "fb_comment":
            return meta_post.call("POST", f"{G}/{target}/comments", {"message": text, "access_token": tok}).get("id")
        return meta_post.call("POST", f"{G}/{page_id}/messages", {
            "recipient": json.dumps({"id": target}), "message": json.dumps({"text": text}),
            "messaging_type": "RESPONSE", "access_token": tok}).get("message_id")
    tok = meta_post.threads_token()
    T = meta_post.THREADS
    c = meta_post.call("POST", f"{T}/me/threads", {"media_type": "TEXT", "text": text, "reply_to_id": target,
                                                   "access_token": tok}).get("id")
    return meta_post.call("POST", f"{T}/me/threads_publish", {"creation_id": c, "access_token": tok}).get("id")


# ---------------------------------------------------------------- mail

def render(day, done, flagged, problems, counts):
    def rows(lst, cols):
        return "".join(
            f"<tr><td>{html.escape(i['platform'])} {i['kind']}</td><td>@{html.escape(i['who'])}</td>"
            f"<td>{html.escape(i['text'][:400])}</td><td>{html.escape(i.get(cols, '') or '')}</td>"
            f"<td>{'<a href=' + chr(34) + html.escape(i['link']) + chr(34) + '>open</a>' if i.get('link') else ''}</td></tr>"
            for i in lst)
    head = "<tr style='background:#120B2E;color:#fff'><th>Where</th><th>Who</th><th>They said</th><th>{}</th><th></th></tr>"
    subject = (f"So-Shal inbox {day}: {counts['new']} new, {len(done)} answered, {len(flagged)} need you"
               + (f", {len(problems)} access issues" if problems else ""))
    body = (f"<div style='font-family:Arial,sans-serif;max-width:760px'><h2 style='color:#7C3AED'>So-Shal inbox</h2>"
            f"<h3>Needs you ({len(flagged)})</h3><p>Not answered automatically. A suggested reply is in the last column.</p>"
            f"<table cellpadding='6' border='1' style='border-collapse:collapse;font-size:13px'>{head.format('Suggested reply')}"
            f"{rows(flagged, 'suggest') or '<tr><td colspan=5>nothing</td></tr>'}</table>"
            f"<h3>Answered automatically ({len(done)})</h3>"
            f"<table cellpadding='6' border='1' style='border-collapse:collapse;font-size:13px'>{head.format('Our reply')}"
            f"{rows(done, 'sent_reply') or '<tr><td colspan=5>nothing</td></tr>'}</table>"
            f"<h3>Check by hand</h3><ul><li>TikTok comments and DMs (no API for our app)</li>"
            f"<li>YouTube Shorts comments</li><li>WhatsApp Channel reactions</li>"
            f"{''.join('<li>' + html.escape(p) + '</li>' for p in problems)}</ul></div>")
    text = subject + "\n\nNEEDS YOU:\n" + "\n".join(
        f"- {i['platform']} {i['kind']} @{i['who']}: {i['text'][:200]}\n  suggested: {i.get('suggest', '')}" for i in flagged)
    return subject, body, text


def mail(subject, body, text):
    to = [x.strip() for x in (os.environ.get("SOSHAL_DIGEST_TO") or os.environ.get("STATS_RECIPIENTS", "")).split(",")
          if x.strip()]
    if not to:
        print("no recipients - not mailed")
        return
    sys.path.insert(0, str(Path.home() / "claude-code" / "qconnec" / "qconnec-mail"))
    from cron_sender import send
    msg = EmailMessage()
    msg["From"] = "So-Shal Inbox <campusplug.qconnec@gmail.com>"
    msg["To"] = ", ".join(to)
    msg["Subject"] = subject
    msg.set_content(text)
    msg.add_alternative(body, subtype="html")
    print(f"mailed '{subject}' via {send(msg, print)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    log = print
    state = load(STATE, {"handled": {}})
    items, problems = [], []
    for collect in (meta_items, threads_items):
        i, p = collect(log)
        items += i
        problems += p
    new = [i for i in items if i["id"] not in state["handled"]]
    log(f"{len(items)} open items, {len(new)} new, {len(problems)} access issues")
    done, flagged = [], []
    for item in new:
        verdict = classify(item, log)
        cat = verdict.get("category")
        reply = (verdict.get("reply") or "").strip()
        # Every free LLM was out of quota: mail it now, but leave it open so the next sweeps can still answer it.
        retry = verdict.get("reason") == NO_LLM and state.setdefault("retried", {}).get(item["id"], 0) < MAX_RETRIES
        if cat == "auto_ok" and reply and len(done) < MAX_AUTO_REPLIES and not a.dry_run:
            try:
                send_reply(item, reply)
                item["sent_reply"] = reply
                done.append(item)
                state["handled"][item["id"]] = {"at": datetime.now(SAST).isoformat(), "how": "auto"}
                continue
            except Exception as exc:  # noqa: BLE001  (reply refused: hand it to the owner)
                problems.append(f"reply to {item['platform']} {item['kind']} @{item['who']} failed: {str(exc)[:150]}")
        if cat == "ignore":
            if not a.dry_run:
                state["handled"][item["id"]] = {"at": datetime.now(SAST).isoformat(), "how": "ignored"}
            continue
        item["suggest"] = reply
        flagged.append(item)
        if retry:
            item["suggest"] = "(reply writer was out of quota; the next sweeps try again, unless you answer first)"
            tries = state["retried"].get(item["id"], 0)
            if not a.dry_run:
                state["retried"][item["id"]] = tries + 1
            if tries:          # already mailed by an earlier sweep
                flagged.remove(item)
        elif not a.dry_run:      # mailed once; the owner answers in the app
            state["handled"][item["id"]] = {"at": datetime.now(SAST).isoformat(), "how": "flagged"}
    day = datetime.now(SAST).date().isoformat()
    subject, body, text = render(day, done, flagged, problems, {"new": len(new)})
    if a.dry_run:
        (HERE / "out").mkdir(exist_ok=True)
        (HERE / "out" / f"inbox-{day}.html").write_text(body)
        print(f"dry run: {subject}")
        for pr in problems:
            print("  access:", pr)
        for i in flagged:
            print(f"  would flag: {i['platform']} {i['kind']} @{i['who']}")
        return 0
    for pr in problems:         # the cron guard reads these lines and tells the owner when access is lost
        print("  access:", pr)
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(state, indent=1))
    if done or flagged or problems:      # 4 sweeps a day: no mail when there is nothing to say
        mail(subject, body, text)
    else:
        print("nothing to report - not mailed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
