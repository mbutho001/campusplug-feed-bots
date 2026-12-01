#!/usr/bin/env python3
"""Connect the Plug Store Google Drive inbox to the cloud store-sync job (run it yourself, once).

    python3 store-sync/drive_token.py

Uses the same Google OAuth client as YouTube (Google Cloud -> Credentials, "Desktop app").
Enable the Google Drive API on that project first:
    https://console.cloud.google.com/apis/library/drive.googleapis.com
Asks for the client ID + secret (hidden), opens Google sign-in: choose the account that owns the
"Plug Store - Apple Price Lists & Deals" folder and allow "See and download your Google Drive files"
(read-only). Saves DRIVE_REFRESH_TOKEN to the GitHub secrets. Nothing is printed or written locally.
"""
import getpass
import http.server
import json
import secrets
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

REPO = "mbutho001/campusplug-feed-bots"
SCOPE = "https://www.googleapis.com/auth/drive.readonly"
FOLDER = json.loads((Path(__file__).resolve().parent / "drive.json").read_text())["pricelists"]


def post_form(url, fields):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(fields).encode(), method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as exc:
        sys.exit(f"token exchange failed: {exc.read()[:300].decode('utf-8', 'replace')}")


def main():
    cid = input("OAuth client ID (same as YouTube): ").strip()
    csecret = getpass.getpass("OAuth client secret (hidden): ").strip()
    got = {}

    class Catch(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            got.update(urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query))
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<h2>Plug Store: Google Drive connected. You can close this tab.</h2>")

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), Catch)
    redirect = f"http://127.0.0.1:{srv.server_port}/"
    state = secrets.token_urlsafe(12)
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": cid, "redirect_uri": redirect, "response_type": "code", "state": state,
        "scope": SCOPE, "access_type": "offline", "prompt": "consent"})
    print("\nOpening Google sign-in. Pick the account that owns the Plug Store Drive folder.\n"
          "If Google warns the app is unverified: Advanced -> Go to ... (it is your own app).\n" + url)
    webbrowser.open(url)
    while "code" not in got and "error" not in got:
        srv.handle_request()
    if got.get("state", [""])[0] != state or "code" not in got:
        sys.exit(f"Google sign-in did not finish: {got.get('error')}")
    tok = post_form("https://oauth2.googleapis.com/token", {
        "code": got["code"][0], "client_id": cid, "client_secret": csecret,
        "redirect_uri": redirect, "grant_type": "authorization_code"})
    if "refresh_token" not in tok:
        sys.exit("Google gave no refresh token - run again")
    if "drive" not in tok.get("scope", ""):
        sys.exit("Drive permission was NOT granted - run again and tick the Drive box")
    q = urllib.parse.urlencode({"q": f"'{FOLDER}' in parents and trashed=false", "fields": "files(name)"})
    req = urllib.request.Request(f"https://www.googleapis.com/drive/v3/files?{q}",
                                 headers={"Authorization": f"Bearer {tok['access_token']}"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            names = [f["name"] for f in json.loads(r.read()).get("files", [])]
        print("Price lists folder readable:", ", ".join(names) or "(empty)")
    except urllib.error.HTTPError as exc:
        body = exc.read()[:400].decode("utf-8", "replace")
        if "accessNotConfigured" in body or "has not been used" in body or "disabled" in body:
            sys.exit("Google Drive API is not enabled on this client's project - enable it, wait 2 min, run again:\n"
                     "https://console.cloud.google.com/apis/library/drive.googleapis.com")
        sys.exit(f"Folder check failed ({exc.code}): {body}\nWrong Google account? Run again and pick the folder owner.")
    subprocess.run(["gh", "secret", "set", "DRIVE_REFRESH_TOKEN", "-R", REPO], input=tok["refresh_token"].encode(), check=True)
    print(f"DRIVE_REFRESH_TOKEN saved to {REPO}. The store reads the folder every Monday and Thursday.")


if __name__ == "__main__":
    main()
