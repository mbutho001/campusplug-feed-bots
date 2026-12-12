"""One caption, made native per platform, and checked at post time. Shared by every brand's bots.

Lessons this encodes (growth/LESSONS.md):
  L03 the same caption pasted everywhere under-performs: each platform gets its own hashtag budget,
      link handling and length limit.
  L04 the copy rules (engine/copy_lint.py, from the coreyhaines31 marketingskills) were only applied to
      generated replies; scheduled posts skipped them. adapt() now repairs dashes and HOLDS copy with
      AI tells, for every brand, at the moment of posting.

    from growth.platform_copy import adapt, CopyHeld
    text = adapt(text, "facebook", link="https://so-shal.vercel.app/fb")
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "trend-bots"))
from engine import copy_lint  # noqa: E402

ALIAS = {"facebook_video": "facebook", "facebook_story": "story", "instagram_story": "story", "igstory": "story",
         "threads_poll": "threads", "x_poll": "x", "app_poll": "app"}
# Most hashtags allowed in the trailing tag line. Threads: one topic tag; WhatsApp: none.
TAGS = {"instagram": 5, "tiktok": 5, "facebook": 3, "youtube": 3, "x": 2, "linkedin": 3, "threads": 1, "whatsapp": 0}
LIMIT = {"x": 280, "threads": 500, "instagram": 2200, "tiktok": 2200, "facebook": 5000, "youtube": 5000,
         "linkedin": 3000, "whatsapp": 4000}
LINK_OK = {"facebook", "whatsapp", "x", "linkedin", "youtube"}   # a pasted link works here; IG/TikTok/Threads use the bio
TAIL = re.compile(r"(?:\s*#\w+)+\s*$")


class CopyHeld(Exception):
    """The caption has AI tells the safe repairs can't fix: don't post it, report it."""


def _trim_tags(text, keep):
    m = TAIL.search(text)
    if not m:
        return text
    body, tags = text[:m.start()].rstrip(), re.findall(r"#\w+", m.group(0))
    inline = len(re.findall(r"#\w+", body))
    keep = max(0, keep - inline) if keep else 0
    return body + ("\n\n" + " ".join(tags[:keep]) if keep and tags else "")


def _cut(text, limit):
    if len(text) <= limit:
        return text
    cut = text[:limit - 1].rsplit(" ", 1)[0].rstrip(" ,.;:")
    return cut + "…"


def adapt(text, platform, link=None, hold=True):
    """Returns the caption for this platform. Raises CopyHeld (when hold) if it fails the copy rules."""
    p = ALIAS.get(platform, platform)
    if p in ("app", "story") or not text:
        return text
    t, bad = copy_lint.check(text)
    if bad and hold:
        raise CopyHeld(f"copy held ({', '.join(bad)}): fix the text in the queue")
    if link and p in LINK_OK:
        t = re.sub(r"\blink in (our |the )?bio\b\.?", link, t, flags=re.I)   # no full stop glued to the URL
    t = _trim_tags(t, TAGS.get(p, 3))
    if p in LIMIT:
        t = _cut(t, LIMIT[p])
    return t


if __name__ == "__main__":
    demo = "Pick a day. — Be the one. Link in bio.\n\n#SoShal #BeTheConnector #Mzansi #fyp #SouthAfrica #Dezemba"
    for plat in ("instagram", "threads", "facebook", "whatsapp", "tiktok", "x"):
        print(f"--- {plat}\n{adapt(demo, plat, link='https://so-shal.vercel.app/fb')}")
