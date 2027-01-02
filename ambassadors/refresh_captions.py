#!/usr/bin/env python3
"""Put the current ambassador wording on Facebook posts that are already up (Instagram and Threads have no caption edit API).
Run by .github/workflows/ambassador-captions.yml. Prints ids and results only."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "cpugc"), str(ROOT / "opportunities/scripts")]
import meta_post  # noqa: E402
import post  # noqa: E402
from growth.platform_copy import adapt  # noqa: E402

VIDEOS = {"CPA1": "1208658764846039", "CPA2": "1116484404783977", "CPA3": "1176344498579655",
          "CPA4": "2463121717829913", "CPA5": "30413652844992095", "CPA6": "1014229381436281"}
POSTS = ["1178829821991188_122134066611437922", "1178829821991188_122135224053437922"]


def main():
    tok = meta_post.page_token()
    vids = {v["id"]: v for v in json.loads(post.MANIFEST.read_text())}
    feed = next(x["caption"] for x in json.loads((ROOT / "campaign/announcements.json").read_text())["items"] if x["id"] == "amb-feed")
    jobs = [(i, "description", adapt(post.caption(vids[k], "facebook"), "facebook")) for k, i in VIDEOS.items()]
    jobs += [(i, "message", adapt(feed, "facebook")) for i in POSTS]
    bad = 0
    for i, field, text in jobs:
        try:
            meta_post.call("POST", f"{meta_post.GRAPH}/{i}", {field: text, "access_token": tok})
            now = meta_post.call("GET", f"{meta_post.GRAPH}/{i}", {"fields": field, "access_token": tok}).get(field, "")
            ok = "partner brands" in now and "voluntary" not in now
            print(i, "updated" if ok else "NOT changed")
            bad += not ok
        except meta_post.GraphError as exc:
            bad += 1
            print(i, exc)
    for i in ("17985832425132317", "18110668979354444"):   # Instagram posters: edit by hand, so print the link
        print(i, meta_post.call("GET", f"{meta_post.GRAPH}/{i}", {"fields": "permalink", "access_token": tok}).get("permalink"))
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
