#!/usr/bin/env python3
"""Connect So-Shal's accounts to the autopost: you run this, values are typed hidden and go
straight into GitHub secrets (SOSHAL_*). Nothing is printed or written to disk.

    python3 soshal/connect.py facebook   # Page token for the So-Shal Page (+ its Instagram)
    python3 soshal/connect.py threads    # Threads token for @soshalapp
    python3 soshal/connect.py x          # signs @soshalapp into the X app with a PIN
    python3 soshal/connect.py tiktok     # TikTok: log in as @soshalapp on the consent page
    python3 soshal/connect.py youtube    # Google: pick the So-Shal channel (soshal.qconnec@gmail.com)

The Meta / TikTok / Google / X apps can be the Campus Plug ones: only the account tokens differ.
Each step prints which account it connected, so a wrong login is caught straight away.
"""
import getpass
import secrets
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "opportunities" / "scripts"))
import channel_token  # noqa: E402
import meta_token  # noqa: E402

REPO = "mbutho001/campusplug-feed-bots"


def set_secret(name, value):
    name = name if name.startswith("SOSHAL_") else f"SOSHAL_{name}"
    subprocess.run(["gh", "secret", "set", name, "-R", REPO], input=value.encode(), check=True)
    print(f"{name} saved to {REPO}")


meta_token.set_secret = set_secret
channel_token.set_secret = set_secret
meta_token.PAGE_NAME = "So-Shal"
meta_token.PAGE_ID = "61597044812563"
META_APP_ID = "4115329085440375"   # Campus Plug Publisher (public id, not a secret)
THREADS_APP_ID = "954020454164381"
YT_CLIENT_ID = "504459451511-mjquudgav49u9ietcfg87e8n3m8r8lv3.apps.googleusercontent.com"  # "Campus Plug feed bot" (public id)  # its Threads app id (Use cases -> Threads API -> Settings)

_input = input


def _prefilled(prompt=""):
    if prompt.strip().startswith("OAuth client ID"):
        print(f"{prompt}{YT_CLIENT_ID}  (Campus Plug feed bot)")
        return YT_CLIENT_ID
    if prompt.strip().startswith("Threads App ID"):
        print(f"{prompt}{THREADS_APP_ID}  (Campus Plug Publisher - Threads)")
        return THREADS_APP_ID
    if prompt.strip().startswith("App ID"):
        print(f"{prompt}{META_APP_ID}  (Campus Plug Publisher)")
        return META_APP_ID
    return _input(prompt)


meta_token.input = _prefilled
import builtins  # noqa: E402
builtins.input = _prefilled


def x_pin():
    """OAuth 1.0a PIN flow: the app's consumer keys + @soshalapp's approval -> its access token."""
    ck = getpass.getpass("X app API Key (consumer key) (hidden): ").strip()
    cs = getpass.getpass("X app API Key Secret (hidden): ").strip()

    def signed(url, extra, token="", token_secret=""):
        import base64
        import hashlib
        import hmac
        params = {"oauth_consumer_key": ck, "oauth_nonce": secrets.token_hex(16),
                  "oauth_signature_method": "HMAC-SHA1", "oauth_timestamp": str(int(time.time())),
                  "oauth_version": "1.0", **extra}
        if token:
            params["oauth_token"] = token
        q = lambda s: urllib.parse.quote(str(s), safe="")  # noqa: E731
        base = "&".join(["POST", q(url), q("&".join(f"{q(k)}={q(v)}" for k, v in sorted(params.items())))])
        sig = base64.b64encode(hmac.new(f"{q(cs)}&{q(token_secret)}".encode(), base.encode(), hashlib.sha1).digest())
        params["oauth_signature"] = sig.decode()
        auth = "OAuth " + ", ".join(f'{q(k)}="{q(v)}"' for k, v in params.items() if k.startswith("oauth_"))
        req = urllib.request.Request(url, data=b"", method="POST", headers={"Authorization": auth})
        with urllib.request.urlopen(req, timeout=30) as r:
            return dict(urllib.parse.parse_qsl(r.read().decode()))

    rt = signed("https://api.x.com/oauth/request_token", {"oauth_callback": "oob"})
    print("\n1. Make sure x.com is logged in as @soshalapp\n2. Open: "
          f"https://api.x.com/oauth/authorize?oauth_token={rt['oauth_token']}\n3. Authorize, copy the PIN")
    pin = input("PIN: ").strip()
    at = signed("https://api.x.com/oauth/access_token", {"oauth_verifier": pin},
                rt["oauth_token"], rt["oauth_token_secret"])
    print(f"X: connected @{at.get('screen_name')}")
    if at.get("screen_name", "").lower() != "soshalapp":
        sys.exit("That is not @soshalapp - log x.com into @soshalapp and run again")
    set_secret("X_API_KEY", ck)
    set_secret("X_API_SECRET", cs)
    set_secret("X_ACCESS_TOKEN", at["oauth_token"])
    set_secret("X_ACCESS_SECRET", at["oauth_token_secret"])


def _say(*a, **k):
    print(*(str(x).replace("@campusplug_sa", "@soshalapp") for x in a), **k)


channel_token.print = _say


def threads_checked():
    """Save the Threads token only when it belongs to @soshalapp."""
    held = {}
    meta_token.set_secret = lambda n, v: held.__setitem__(n, v)
    meta_token.threads()
    tok = held["THREADS_TOKEN"]
    me = meta_token.get("https://graph.threads.net/v1.0/me", {"fields": "username", "access_token": tok})
    if (me.get("username") or "").lower() != "soshalapp":
        sys.exit(f"That token is @{me.get('username')}, not @soshalapp - nothing saved. In the User Token "
                 "Generator pick soshalapp (accept its tester invite in the Threads app first) and run again.")
    set_secret("THREADS_TOKEN", tok)


SOSHAL_YT_CHANNEL = "UC6zp87fy2gylNw3iF7e-20w"   # So-Shal @soshalapp, owned by soshal.qconnec@gmail.com


def youtube_checked():
    """Lessons from Campus Plug: sign in as the channel OWNER (wrong Google account = 'no channel'), and check
    the channel by id before saving. The Google client can be Campus Plug's (consent screen In production)."""
    import json as _json
    held = {}
    channel_token.set_secret = lambda n, v: held.__setitem__(n, v)
    channel_token.print = lambda *a, **k: print(*(str(x).replace(
        "Choose the Campus Plug channel when asked.",
        "Sign in as soshal.qconnec@gmail.com and choose the So-Shal channel. Tick EVERY box on the consent screen.")
        for x in a), **k)
    channel_token.youtube()
    tok = channel_token.post_form("https://oauth2.googleapis.com/token", {
        "client_id": held["YT_CLIENT_ID"], "client_secret": held["YT_CLIENT_SECRET"],
        "refresh_token": held["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"})
    req = urllib.request.Request("https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true",
                                 headers={"Authorization": f"Bearer {tok['access_token']}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        chans = {c["id"]: c["snippet"]["title"] for c in _json.loads(r.read()).get("items", [])}
    print("This login reaches:", ", ".join(f"{t} ({i})" for i, t in chans.items()) or "no channel")
    if SOSHAL_YT_CHANNEL not in chans:
        sys.exit("That is not the So-Shal channel - nothing saved. Sign in as soshal.qconnec@gmail.com, pick So-Shal, run again.")
    for n in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"):
        set_secret(n, held[n])
    print("Note: uploads stay PRIVATE until Google audits the API project (the nightly report says so).")


def tiktok_checked():
    """Campus Plug's helper saves without checking the account: buffer, verify it is @soshalapp, then save."""
    import json as _json
    held = {}
    channel_token.set_secret = lambda n, v: held.__setitem__(n, v)
    print("TikTok: in the browser that opens, be logged in to tiktok.com as @soshalapp "
          "(log out of campusplug_sa first, or use a private window).")
    channel_token.tiktok()
    tok = channel_token.post_form("https://open.tiktokapis.com/v2/oauth/token/", {
        "client_key": held["TIKTOK_CLIENT_KEY"], "client_secret": held["TIKTOK_CLIENT_SECRET"],
        "grant_type": "refresh_token", "refresh_token": held["TIKTOK_REFRESH_TOKEN"]})
    req = urllib.request.Request("https://open.tiktokapis.com/v2/post/publish/creator_info/query/", data=b"{}",
                                 method="POST", headers={"Authorization": f"Bearer {tok['access_token']}",
                                                         "Content-Type": "application/json; charset=UTF-8"})
    with urllib.request.urlopen(req, timeout=30) as r:
        user = (_json.loads(r.read()).get("data") or {}).get("creator_username", "?")
    print(f"TikTok: this login is @{user}")
    if user.lower() != "soshalapp":
        sys.exit("Not @soshalapp - nothing saved. Log tiktok.com into @soshalapp and run again.")
    set_secret("TIKTOK_CLIENT_KEY", held["TIKTOK_CLIENT_KEY"])
    set_secret("TIKTOK_CLIENT_SECRET", held["TIKTOK_CLIENT_SECRET"])
    set_secret("TIKTOK_REFRESH_TOKEN", tok.get("refresh_token", held["TIKTOK_REFRESH_TOKEN"]))


if __name__ == "__main__":
    which = " ".join(sys.argv[1:]).strip().lower() or input(
        "Which? facebook, threads, x, tiktok or youtube: ").strip().lower()
    {"facebook": meta_token.facebook, "instagram": meta_token.facebook, "threads": threads_checked,
     "x": x_pin, "tiktok": tiktok_checked, "youtube": youtube_checked}.get(
        which, lambda: sys.exit(f"Didn't understand {which!r}"))()
