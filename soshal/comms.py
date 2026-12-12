"""So-Shal outgoing communication: one source of truth for facts, the growth ask and the email design.

Used by the local outreach job (~/claude-code/automations/so-shal-outreach: deliver.py, replies.py) and the
cloud inbox sweep (soshal/inbox.py). Design rules: ~/claude-code/so-shal/brand/DESIGN-SYSTEM.md.

OWNER RULE (2026-12-12): the one goal of every DM, email and reply is app growth. Every message asks the
person to (1) download So-Shal, (2) post their event or session as a plan themselves (be the organiser),
(3) invite their contacts and crew on the app. Our social shout-outs are a bonus that follows step 2.
"""
import html
import re

GET_URL = "https://so-shal.vercel.app/get"          # store link page (Google Play); add ?src=<channel>
GET_EMAIL = GET_URL + "?src=email"
GET_DM = GET_URL + "?src=ig_dm"
PLAY_URL = "https://play.google.com/store/apps/details?id=co.qconnec.soshal"
SITE = "https://so-shal.vercel.app"
LOGO_URL = "https://so-shal.vercel.app/img/icon.png"
# Our own profiles (the /ig /fb short links on the site go to the download page, not here)
SOCIALS = [("Instagram", "https://www.instagram.com/soshalapp/"),
           ("Facebook", "https://www.facebook.com/profile.php?id=61597044812563"),
           ("Threads", "https://www.threads.net/@soshalapp"),
           ("WhatsApp Channel", "https://whatsapp.com/channel/0029VbERiM71noz3zwGxru45"),
           ("TikTok", "https://www.tiktok.com/@soshalapp")]
FROM_ADDR = "so-shal@qconnec.co.za"

# Brand tokens for email (light card on a lilac wash: survives Gmail/Outlook dark-mode inversion; the deep
# night header carries the app's dark identity). Mirrors so-shal-app/src/theme.ts.
C = dict(night="#120A2A", violet="#7C3AED", violet_dark="#5B21B6", lilac="#C4B5FD", wash="#F4F1FB",
         card="#FFFFFF", ink="#1E1440", body="#3B3260", muted="#6B6390", line="#E6E0F5", neon="#0284C7")

# How to do the ask inside the app (1.0.9, live on Google Play since 2026-12-12).
STEPS = [
    ("Download So-Shal", "Free on Google Play. Sign in with Google or an email code."),
    ("Post {thing} as a plan", "Tap the purple button in the middle, choose “Your own idea”, add the time and place. "
                               "Members within 100 km see it and tap I’m in."),
    ("Invite your people", "Share the plan to WhatsApp or invite your contacts from the app, so your crew can join you there."),
]

FACTS = """So-Shal is a free Android app (Google Play, South Africa; iPhone coming soon) for turning "we should" into
real plans with people nearby. LIVE today (version 1.0.9): sign in with Google or an email code; profile with
interests and city; POST YOUR OWN PLAN (tap the purple button in the middle, "Your own idea", set time and place):
members within 100 km see it in their Plans deck and tap I'm in; full plans show a waiting list and the organiser
can make room; real public events near you in the Plans deck; invite your crew by WhatsApp, share link or
contacts; private reports, block, push notifications, Help & feedback. NOT live (never claim): chats, Shals
(small groups), club sessions, iPhone app, ticket sales or payments. Download: https://so-shal.vercel.app/get .
Help: support@qconnec.co.za . Partnerships/venues: sales@qconnec.co.za . Privacy: privacy@qconnec.co.za .
Safety: safety@qconnec.co.za . Never invent numbers, users, partners or features."""

GROWTH_RULES = """THE ONE GOAL of every message is that the person downloads So-Shal and uses it as an organiser.
Every outreach message and every reply asks for these three things, in this order, in plain words:
 1. Download So-Shal (free on Google Play): https://so-shal.vercel.app/get
 2. Post their event / session / club night on So-Shal themselves as a plan, so people nearby can tap I'm in
    (they are the organiser).
 3. Invite their contacts and crew on the app (WhatsApp share or contacts).
The bonus comes after: once their plan is up, we shout it out on So-Shal's Instagram, Facebook, Threads and
WhatsApp Channel (tagged, with their OK), and they can follow us there. Never offer money, prizes, paid deals or
user numbers. Never make the shout-out the main ask."""

OPT_OUT = "Not for you? No problem, just reply “no thanks” and we won’t contact you again."


def _e(s):
    return html.escape(s or "", quote=True)


def _inline(s):
    """Escape, then turn bare URLs into links."""
    s = _e(s)
    return re.sub(r"(https?://[^\s<]+)", lambda m: f'<a href="{m.group(1)}" style="color:{C["violet"]};'
                  f'text-decoration:underline">{m.group(1)}</a>', s)


def steps_for(thing):
    return [(t.format(thing=thing), d) for t, d in STEPS]


def render_text(greeting, paras, steps=None, cta=None, after=None, sign="The So-Shal team", footer=True):
    out = [greeting, ""] if greeting else []
    for p in paras:
        out += [p, ""]
    if steps:
        for i, (t, d) in enumerate(steps, 1):
            out += [f"{i}. {t}: {d}"]
        out.append("")
    if cta:
        out += [f"{cta[0]}: {cta[1]}", ""]
    for p in after or []:
        out += [p, ""]
    out += [sign, f"So-Shal · {FROM_ADDR} · {SITE}"]
    if footer:
        out += ["", "Follow us: " + " · ".join(f"{n} {u}" for n, u in SOCIALS[:4]), "", OPT_OUT]
    return "\n".join(out)


def render_html(greeting, paras, steps=None, cta=None, after=None, sign="The So-Shal team", preheader="",
                footer=True):
    """Branded, table-based, inline-styled email (Gmail/Outlook safe, 600px, mobile-first, 16px body)."""
    font = "'Inter','Segoe UI',Roboto,Helvetica,Arial,sans-serif"
    disp = "'Space Grotesk','Inter','Segoe UI',Helvetica,Arial,sans-serif"
    p_style = f"margin:0 0 16px;font:16px/1.55 {font};color:{C['body']}"
    body = []
    if greeting:
        body.append(f'<p style="{p_style};color:{C["ink"]}">{_e(greeting)}</p>')
    body += [f'<p style="{p_style}">{_inline(p)}</p>' for p in paras]
    if steps:
        rows = "".join(
            f'<tr><td valign="top" style="padding:0 12px 14px 0;width:32px">'
            f'<div style="width:28px;height:28px;border-radius:14px;background:{C["violet"]};color:#fff;'
            f'font:700 14px/28px {disp};text-align:center">{i}</div></td>'
            f'<td style="padding:0 0 14px;font:15px/1.5 {font};color:{C["body"]}">'
            f'<strong style="color:{C["ink"]};font-family:{disp}">{_e(t)}</strong><br>{_inline(d)}</td></tr>'
            for i, (t, d) in enumerate(steps, 1))
        body.append(f'<table role="presentation" cellpadding="0" cellspacing="0" style="margin:4px 0 8px;'
                    f'background:{C["wash"]};border-radius:16px;width:100%"><tr><td style="padding:18px 18px 4px">'
                    f'<table role="presentation" cellpadding="0" cellspacing="0" width="100%">{rows}</table>'
                    f'</td></tr></table>')
    if cta:
        body.append(f'<table role="presentation" cellpadding="0" cellspacing="0" style="margin:20px 0 24px">'
                    f'<tr><td style="border-radius:14px;background:{C["violet"]};border-bottom:4px solid '
                    f'{C["violet_dark"]}"><a href="{_e(cta[1])}" style="display:inline-block;padding:14px 26px;'
                    f'font:700 16px/1 {disp};color:#ffffff;text-decoration:none">{_e(cta[0])}</a></td></tr></table>')
    body += [f'<p style="{p_style}">{_inline(p)}</p>' for p in after or []]
    body.append(f'<p style="margin:8px 0 0;font:15px/1.5 {font};color:{C["ink"]}">{_e(sign)}<br>'
                f'<span style="color:{C["muted"]}">So-Shal · <a href="mailto:{FROM_ADDR}" style="color:'
                f'{C["muted"]}">{FROM_ADDR}</a></span></p>')
    foot = ""
    if footer:
        links = " &nbsp;·&nbsp; ".join(f'<a href="{u}" style="color:{C["violet"]};text-decoration:none">{n}</a>'
                                           for n, u in SOCIALS[:4])
        foot = (f'<tr><td style="padding:20px 32px 28px;font:13px/1.6 {font};color:{C["muted"]};text-align:center">'
                f'Follow So-Shal: {links}<br><br>{_e(OPT_OUT)}<br>So-Shal is a QCONNEC app, Durban, South Africa.'
                f'</td></tr>')
    pre = (f'<div style="display:none;max-height:0;overflow:hidden;opacity:0">{_e(preheader)}'
           f'{"&#847;&zwnj;&nbsp;" * 30}</div>') if preheader else ""
    return f"""<!doctype html><html lang="en-ZA"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light only">
<title>So-Shal</title></head><body style="margin:0;padding:0;background:{C['wash']}">{pre}
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{C['wash']}"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;background:{C['card']};border-radius:20px;overflow:hidden;border:1px solid {C['line']}">
<tr><td style="background:{C['night']};padding:18px 32px">
<table role="presentation" cellpadding="0" cellspacing="0"><tr>
<td style="padding-right:10px"><img src="{LOGO_URL}" width="36" height="36" alt="" style="display:block;border-radius:10px"></td>
<td style="font:700 22px/1 {disp};color:#ffffff;letter-spacing:-0.3px">So-Shal</td>
<td style="padding-left:12px;font:13px/1 {font};color:{C['lilac']}">Your crew. Real plans.</td></tr></table></td></tr>
<tr><td style="padding:28px 32px 8px">{''.join(body)}</td></tr>
{foot}</table></td></tr></table></body></html>"""


def email(greeting, paras, steps=None, cta=None, after=None, preheader="", footer=True):
    """(text, html) for one email."""
    return (render_text(greeting, paras, steps, cta, after, footer=footer),
            render_html(greeting, paras, steps, cta, after, preheader=preheader, footer=footer))


def outreach_email(first, opener, thing):
    """First-touch email to an organiser. opener = 1-2 sentences about THEM (researched, true)."""
    paras = [opener,
             f"So-Shal is a free South African app where people nearby find plans and tap I’m in. "
             f"We’d love you to be an organiser on it, starting with {thing}:"]
    after = ["Once your plan is up, reply with a screenshot and we’ll shout it out on our Instagram, Facebook, "
             "Threads and WhatsApp Channel, tagged to you."]
    return email(f"Hi {first},", paras, steps_for(thing), ("Get So-Shal free", GET_EMAIL), after,
                 preheader=f"Post {thing} on So-Shal so people near you can join.")


def outreach_dm(opener, thing):
    """First-touch Instagram DM (under 90 words, no footer)."""
    return (f"{opener} Would you post {thing} on So-Shal? It's a free SA app where people nearby find plans and tap "
            f"I'm in. Download it ({GET_DM}), post it as a plan, and invite your crew from the app. Once it's up, "
            f"we'll shout you out on our socials. Keen?")


def follow_up_email(first, name, thing):
    paras = [f"Floating this back up in case it got buried in the festive rush. {thing[0].upper() + thing[1:]} "
             f"would make a great plan on So-Shal, and people near you can tap I’m in straight away."]
    after = ["Post it and reply with a screenshot, and we’ll share it on our socials. "
             "This is the last you’ll hear from us about it."]
    return email(f"Hi {first},", paras, steps_for(thing), ("Get So-Shal free", GET_EMAIL), after,
                 preheader=f"Post {thing} as a plan in about a minute.")
