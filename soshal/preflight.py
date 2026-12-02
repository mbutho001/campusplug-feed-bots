#!/usr/bin/env python3
"""So-Shal launch dress rehearsal: proves each platform would accept day-0 media, WITHOUT publishing.

  Instagram  creates a feed-image container, a Story container and a Reels container (video), waits for
             FINISHED, never calls media_publish (unpublished containers expire after 24 h)
  Threads    creates an image container, waits, never calls threads_publish
  Facebook   uploads the launch card as an UNPUBLISHED photo, then deletes it
TikTok and WhatsApp are proven by the full check (creator info / linked channel); posting there cannot be
rehearsed without posting.

    python3 soshal/preflight.py
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import post  # noqa: E402  (swaps in the SOSHAL_* tokens and imports the shared posting code)

mp = post.meta_post
RAW = post.RAW
ok = True


def step(name, fn):
    global ok
    try:
        print(f"PASS {name}: {fn()}")
    except Exception as exc:  # noqa: BLE001
        ok = False
        print(f"FAIL {name}: {str(exc)[:300]}")


def ig_container(params, field_wait=True):
    tok, _, ig_id = post.meta_page()
    c = mp.call("POST", f"{mp.GRAPH}/{ig_id}/media", {**params, "access_token": tok})["id"]
    mp.wait_ready(mp.GRAPH, c, tok, tries=60)
    return f"container {c} FINISHED (not published)"


def threads_container():
    tok = mp.threads_token()
    c = mp.call("POST", f"{mp.THREADS}/me/threads", {"media_type": "IMAGE", "image_url": RAW + "media/launch-portrait.png",
                                                     "text": "preflight (not published)", "access_token": tok})["id"]
    mp.wait_ready(mp.THREADS, c, tok, field="status", tries=30)
    return f"container {c} FINISHED (not published)"


def fb_unpublished():
    tok, page_id, _ = post.meta_page()
    pid, _ = mp.fb_upload(page_id, tok, post.HERE / "media" / "launch-square.png")
    mp.call("POST", f"{mp.GRAPH}/{pid}", {"method": "delete", "access_token": tok})
    return f"unpublished photo {pid} uploaded and deleted"


if not os.environ.get("META_PAGE_TOKEN"):
    sys.exit("SOSHAL_META_PAGE_TOKEN not set")
step("Facebook upload", fb_unpublished)
step("Instagram feed image", lambda: ig_container({"image_url": RAW + "media/launch-portrait.png",
                                                    "caption": "preflight (not published)"}))
step("Instagram Story", lambda: ig_container({"image_url": RAW + "media/launch-story.png", "media_type": "STORIES"}))
step("Instagram Reel (V1 video)", lambda: ig_container({"video_url": RAW + "assets/video/V1.mp4", "media_type": "REELS",
                                                         "caption": "preflight (not published)"}))
step("Threads image", threads_container)
print("ALL PASS - nothing was published" if ok else "SOME CHECKS FAILED - nothing was published")
sys.exit(0 if ok else 1)
