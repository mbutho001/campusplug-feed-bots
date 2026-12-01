"""Plug Store posts on the Campus Plug Facebook Page, Instagram and Threads.

run.py queues posts in state.json["social_queue"] ({key, at, image (url or state-relative file), caption});
`run.py social` (repeat tick job) posts every due item once per platform with opportunities/scripts/meta_post.py.
Posting is off when META_PAGE_TOKEN is missing. A failed platform is retried on the next tick, at most 3 times.
"""
from __future__ import annotations

import datetime as dt
import sys
import tempfile
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "opportunities" / "scripts"))
SAST = ZoneInfo("Africa/Johannesburg")
MAX_TRIES = 3
TAGS = "#CampusPlug #PlugStore #Apple #StudentDeals #SouthAfrica"


def queue(st: dict, key: str, at: str, image: str | None, caption: str):
    q = st.setdefault("social_queue", [])
    if any(x["key"] == key for x in q) or key in st.setdefault("social_done", {}):
        return
    q.append({"key": key, "at": at, "image": image, "caption": caption.strip() + "\n\n" + TAGS})


def _file(image: str, state_dir: Path, tmp: Path) -> Path | None:
    if not image:
        return None
    if not image.startswith("http"):
        p = state_dir / image
        return p if p.exists() else None
    r = requests.get(image, timeout=60)
    if r.status_code >= 300:
        return None
    ext = ".png" if "png" in r.headers.get("content-type", "") else ".jpg"
    p = tmp / ("img" + ext)
    p.write_bytes(r.content)
    return p


def post_due(st: dict, state_dir: Path, log, dry: bool = False) -> int:
    import meta_post as mp
    now = dt.datetime.now(SAST)
    q = st.get("social_queue", [])
    done_all = st.setdefault("social_done", {})
    due = [x for x in q if dt.datetime.fromisoformat(x["at"]) <= now]
    if not due:
        return 0
    ptok = mp.page_token()
    if not ptok and not dry:
        log("social: META_PAGE_TOKEN not set, posting off")
        return 0
    ttok = mp.threads_token() if not dry else ""
    page_id = ig_id = None
    fails = 0
    for x in due:
        done = x.setdefault("done", {})
        x["tries"] = x.get("tries", 0) + 1
        if dry:
            log(f"social [dry] {x['key']} image={x['image']}\n{x['caption']}")
            continue
        if page_id is None:
            page_id, _, ig_id, _ = mp.page_info(ptok)
        with tempfile.TemporaryDirectory() as td:
            f = _file(x["image"], state_dir, Path(td))
            if not f:
                log(f"social {x['key']}: image unavailable, skipped")
                x["tries"] = MAX_TRIES
            else:
                urls = done.get("urls")
                if "facebook" not in done:
                    try:
                        done["facebook"], urls = mp.fb_post(page_id, ptok, [f], x["caption"])
                        done["urls"] = urls
                        log(f"social {x['key']}: facebook {done['facebook']}")
                    except mp.GraphError as ex:
                        fails += 1
                        log(f"social {x['key']}: facebook FAILED {ex}")
                if urls and ig_id and "instagram" not in done:
                    try:
                        done["instagram"] = mp.ig_post(ig_id, ptok, urls, x["caption"])
                        log(f"social {x['key']}: instagram {done['instagram']}")
                    except mp.GraphError as ex:
                        fails += 1
                        log(f"social {x['key']}: instagram FAILED {ex}")
                if urls and ttok and "threads" not in done:
                    try:
                        done["threads"] = mp.threads_post(ttok, urls, x["caption"])
                        log(f"social {x['key']}: threads {done['threads']}")
                    except mp.GraphError as ex:
                        fails += 1
                        log(f"social {x['key']}: threads FAILED {ex}")
        want = {"facebook", "instagram"} | ({"threads"} if ttok else set())
        if want <= set(done) or x["tries"] >= MAX_TRIES:
            done_all[x["key"]] = now.isoformat(timespec="minutes")
    st["social_queue"] = [x for x in q if x["key"] not in done_all]
    cutoff = (now - dt.timedelta(days=60)).isoformat()
    st["social_done"] = {k: v for k, v in done_all.items() if v >= cutoff}
    return fails
