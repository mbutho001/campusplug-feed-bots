"""Which posting failures are worth another try (growth/LESSONS.md L17). Shared by every brand's poster.

Only temporary platform errors BEFORE anything was published are retried, at most MAX_TRIES times inside the item's
grace window. Errors from a publish step are never retried: the post may be live and would go out twice.
"""
import re

MAX_TRIES = 3
TEMPORARY = re.compile(r"unexpected error has occurred|unknown error( has)? occurred|temporarily unavailable|try again later|"
                       r"HTTP (500|502|503|504)\b|timed out|Connection reset|Remote end closed", re.I)
PUBLISH = re.compile(r"_publish|/feed\b|/videos\b|/publish/", re.I)


def temporary(error):
    return bool(TEMPORARY.search(error or "")) and not PUBLISH.search(error or "")


def settled(entry):
    """True when this state entry must not be posted again (posted, or failed for good)."""
    if not entry:
        return False
    return "id" in entry or not (temporary(entry.get("error")) and entry.get("tries", 1) < MAX_TRIES)
