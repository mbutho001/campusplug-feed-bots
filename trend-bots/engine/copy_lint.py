"""Deterministic AI-tell check for marketing copy, from the coreyhaines31/marketingskills copywriting
(references/ai-tells.md), copy-editing and social skills. Every bot that publishes or sends copy runs
`check()` before it goes out: `fix()` repairs what is safe to repair (dashes), `problems()` lists the rest.

    from copy_lint import check
    text, bad = check(text)      # bad == [] means OK to publish
"""
import re
from pathlib import Path

RULES = (Path(__file__).resolve().parent.parent / "prompts" / "marketing_rules.md").read_text(encoding="utf-8")

_BANNED = [
    # (label, regex) - matched case-insensitively on the whole text
    ("contrast reveal", r"\b(it'?s|this is|that'?s|it is) not (just |only |about )?[^.!?\n]{1,40}[,;.] (it'?s|this is|it is|but)\b"),
    ("contrast reveal", r"\bnot just [^.!?\n]{1,40}, but\b"),
    ("contrast reveal", r"\bthis isn'?t [^.!?\n]{1,40}\. this is\b"),
    ("contrast reveal", r"\bnot because [^.!?\n]{1,60}\. because\b"),
    ("negation list", r"\bno [^,.!?\n]{1,25}, no [^,.!?\n]{1,25}, (and )?no\b"),
    ("negation list", r"\bno [^.!?\n]{1,25}\. no [^.!?\n]{1,25}\. just\b"),
    ("self-answered question", r"(^|[.!\n]\s*)the (result|catch|answer|secret|twist|kicker|best part)\?"),
    ("colon reveal", r"(^|[.!\n]\s*)(the best part|here'?s the (secret|thing|deal)|one word|the truth):"),
    ("stock phrase", r"in today'?s (fast[- ]paced|digital|modern) world|whether you'?re an? [^.!?\n]{1,30} or\b|here'?s the thing|"
                     r"say goodbye to|unlock the power|take (it|your [a-z]+) to the next level|let that sink in|read that again|"
                     r"look no further|buckle up|without further ado"),
    ("engagement bait", r"(^|\n|[.!]\s)(thoughts|agree|who can relate|am i right)\?\s*(\S{0,4})\s*$"),
    ("AI vocabulary", r"\b(delve|delves|delving|tapestry|testament to|realm|embark|beacon|myriad|plethora|utili[sz]e|leverage|"
                      r"supercharge|turbocharge|unleash|game[- ]changer|revolutionary|cutting[- ]edge|ever[- ]evolving)\b"),
    ("hype punctuation", r"\?!|!\?|!!"),
    ("self-narration", r"here'?s why (this|it) matters|the takeaway is simple|this is where it gets interesting|because you deserve better"),
]
_CAPPED = r"\b(seamless(ly)?|robust|streamline|empower|elevate|unlock|harness|foster|enhance|optimi[sz]e|innovative|transformative|holistic|pivotal|crucial|world[- ]class|next[- ]level)\b"


def fix(text):
    """Safe repairs: dashes used as pauses become commas/full stops (ranges like 9-5 or 2024-25 untouched)."""
    if not text:
        return text
    t = re.sub(r"\s+[—–]\s+([A-Z])", r". \1", text)
    t = re.sub(r"\s*[—–]\s*", ", ", t)
    t = re.sub(r",\s*,", ",", t)
    return t


def problems(text):
    low = (text or "").lower()
    bad = [label for label, rx in _BANNED if re.search(rx, low, re.M)]
    if "—" in text or "–" in text:
        bad.append("dash")
    if len(re.findall(_CAPPED, low)) >= 2:
        bad.append("2+ puffery words")
    if text.count("!") > 2:
        bad.append("too many exclamation marks")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) >= 6 and sum(len(ln.split()) <= 8 for ln in lines) / len(lines) > 0.85:
        bad.append("broetry")
    return sorted(set(bad))


def check(text):
    """Returns (fixed_text, problems). problems == [] means OK."""
    t = fix(text or "")
    return t, problems(t)
