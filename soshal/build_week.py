#!/usr/bin/env python3
"""Build the So-Shal launch-week queue: renders every card into soshal/media/ and writes soshal/queue.json.

Days are counted from go-live (day 0 = the day the public Play listing exists), so the whole
week can be built now and switched on later with `post.py --go-live YYYY-MM-DD`.

Copy rules (so-shal-marketing skill): no animal references, no invented users, wins or numbers,
safety copy only covers what the app does, every CTA goes to so-shal.vercel.app/<short link>.
Posting times follow the campaign plan (SAST).

    python3 soshal/build_week.py          # render + write the queue
"""
import json
from pathlib import Path

import render

HERE = Path(__file__).resolve().parent
MEDIA = HERE / "media"
LINK = {p: f"so-shal.vercel.app/{s}" for p, s in
        {"facebook": "fb", "instagram": "ig", "threads": "th", "x": "x", "whatsapp": "wa",
         "tiktok": "tt", "youtube": "yt"}.items()}
TAGS = "#SoShal #BeTheConnector #FindYourTribe"

# Each day: cards to render, then posts. Card = (name, layout, kwargs); sizes are added per platform.
DAYS = [
    {  # Day 0, go-live: the launch post
        "cards": [("launch", "text", dict(kick="Now on Google Play",
                                          head="Plans die in the group chat.",
                                          body="Be the one who makes it happen. Pick what, when and who. "
                                               "When enough people say \"I'm in\", it's on."))],
        "posts": [
            ("07:30", "x", "launch", "Plans die in the group chat. Be the one who makes it happen.\n\n"
             "So-Shal is live on Google Play: 3 taps to a plan, and when enough people say \"I'm in\", it's on."),
            ("12:30", "facebook", "launch", "Plans die in the group chat. Be the one who makes it happen. 🙌\n\n"
             "So-Shal is now on Google Play. Pick what, when and who. When enough people say \"I'm in\", "
             "it's on. Runs, padel, braais, quiz nights: whatever your crew keeps \"planning\".\n\n"
             "Get So-Shal: {link}\n\n" + TAGS),
            ("18:30", "instagram", "launch", "Plans die in the group chat. Be the one who makes it happen. 🙌\n\n"
             "So-Shal is live on Google Play. 3 taps: what, when, who. When enough people say \"I'm in\", it's on.\n\n"
             "Link in bio. " + TAGS),
            ("20:30", "threads", "launch", "Be honest: how many plans has your group chat killed this year? 😅\n\n"
             "We built So-Shal so the plan actually happens. It's live on Google Play today."),
            ("09:00", "whatsapp", "launch", "*So-Shal is live* 🎉\n\nPlans die in the group chat. Be the one who "
             "makes it happen: pick what, when and who, and when enough people say \"I'm in\", it's on.\n\n"
             "Get it: {link}\n\n_Forward this to the friend who always says \"we should do something\"._"),
        ],
    },
    {  # Day 1: how it works, 3 taps
        "cards": [("taps", "screen", dict(kick="How it works", head="3 taps to a plan.",
                                          body="What, when, who. Each step comes pre-filled.", screen="compose.png"))],
        "posts": [
            ("07:30", "x", "taps", "3 taps to a plan: what, when, who.\n\nEach step comes pre-filled, so the hardest "
             "part is pressing post."),
            ("12:30", "facebook", "taps", "How So-Shal works, part 1: three taps to a plan.\n\nWhat → when → who. "
             "Each step comes pre-filled, so making a plan takes less time than asking \"who's keen?\".\n\n"
             "Get So-Shal: {link}\n\n" + TAGS),
            ("18:30", "instagram", "taps", "3 taps to a plan. What, when, who. 👇\n\nSave this for the next time "
             "your crew says \"we should do something\".\n\nLink in bio. " + TAGS),
            ("20:30", "threads", "taps", "What's the one plan your crew keeps saying \"next week\" about?"),
        ],
    },
    {  # Day 2: It's on
        "cards": [("itson", "screen", dict(kick="How it works", head="When enough say \"I'm in\", it's on.",
                                           body="Set a minimum. Maybe is always fine.", screen="itson-p-5k.png"))],
        "posts": [
            ("07:30", "x", "itson", "Set a minimum. When enough people say \"I'm in\", it's on.\n\n"
             "No more 5am alarm for a run nobody shows up to."),
            ("12:30", "facebook", "itson", "Every plan on So-Shal has a minimum. When enough people say \"I'm in\", "
             "it's on, and everyone gets told. Not enough? No awkward cancel. Maybe is always fine.\n\n"
             "Get So-Shal: {link}\n\n" + TAGS),
            ("18:30", "instagram", "itson", "When enough say \"I'm in\", it's on. ✅\n\nSet the minimum, share the plan, "
             "watch it fill up.\n\nLink in bio. " + TAGS),
            ("20:30", "threads", "itson", "Minimum for a five-a-side that actually happens: 10. What's yours for a braai?"),
        ],
    },
    {  # Day 3: group chat graveyard
        "cards": [("grave", "chat", dict(messages=[("Thando", "We should do something this weekend"),
                                                   ("Lerato", "Keen!!"), ("Sipho", "Maybe"),
                                                   ("", "Seen by 12"), ("", "Sunday, 21:47"),
                                                   ("Thando", "Next weekend then?")],
                                         punch="47 messages. 0 plans."))],
        "posts": [
            ("07:30", "x", "grave", "\"We should do something this weekend\"\n→ 47 messages\n→ nothing\n\nSound familiar?"),
            ("12:30", "facebook", "grave", "Tag the group chat this happens in. 😂\n\nOn So-Shal, the plan has a time, "
             "a place and a minimum. When enough say \"I'm in\", it's on.\n\nGet So-Shal: {link}\n\n" + TAGS),
            ("18:30", "instagram", "grave", "Tag the group chat that needs this. 😂\n\nLink in bio. " + TAGS),
            ("20:30", "threads", "grave", "What's the most useless group chat you're in? 😅"),
        ],
    },
    {  # Day 4: Friday hero video V1
        "cards": [("v1", "text", dict(kick="Shal we? Friday", head="The group chat that died.",
                                      body="Same idea, two endings. Watch what happens in 3 taps."))],
        "video": "V1.mp4",
        "posts": [
            ("09:00", "whatsapp", "v1", "*Weekend plan drop* 🗓️\n\nStop asking \"who's keen?\". Post the plan, set the "
             "minimum, and when enough say \"I'm in\", it's on.\n\nGet So-Shal: {link}"),
            ("07:30", "x", "v1", "Same plan. Two endings.\n\nOne dies in the group chat. One happens. Be the connector."),
            ("12:30", "facebook", "VIDEO", "Same plan, two endings. 🎬\n\nOne dies in the group chat. The other takes 3 "
             "taps and ends with \"It's on\".\n\nGet So-Shal: {link}\n\n" + TAGS),
            ("17:00", "youtube", "VIDEO", "The group chat that died vs the plan that happened #Shorts"),
            ("18:30", "instagram", "VIDEO", "Same plan. Two endings. Which one is your crew? 👀\n\nLink in bio. " + TAGS),
            ("19:30", "tiktok", "VIDEO", "POV: your group chat vs a plan with a minimum 👀 Which one is your crew? "
             "Link in bio. Save this 📌 #SoShal #BeTheConnector #FindYourTribe #fyp #SouthAfrica"),
            ("20:30", "threads", "v1", "Friday question: what are you actually doing this weekend? 👇"),
        ],
    },
    {  # Day 5: salute the connectors + V7
        "cards": [("salute", "text", dict(kick="#BeTheConnector", head="Salute to the lunch host.",
                                          body="The long table, the extra chair, the \"bring a friend\". Tag yours."))],
        "video": "V7.mp4",
        "posts": [
            ("10:00", "x", "salute", "Salute to the lunch host: the long table, the extra chair, the \"bring a friend\".\n\n"
             "Tag the one in your crew. #BeTheConnector"),
            ("09:30", "facebook", "salute", "Every crew has one. 🙌 The lunch host: the long table, the extra chair, "
             "the \"bring a friend\".\n\nTag yours and say thanks. #BeTheConnector\n\nGet So-Shal: {link}"),
            ("10:00", "instagram", "VIDEO", "Salute to the lunch host 🥂 Tag the one who actually organises it.\n\n"
             "Link in bio. #SoShal #BeTheConnector"),
            ("11:00", "tiktok", "VIDEO", "To the one who actually organised this 🥂 Tag your lunch host. "
             "#BeTheConnector #SoShal #fyp #SouthAfrica"),
            ("17:00", "youtube", "VIDEO", "Salute to the lunch host #BeTheConnector #Shorts"),
            ("20:30", "threads", "salute", "Who's the connector in your crew, and what's the best plan they ever made happen?"),
        ],
    },
    {  # Day 6: Sunday question
        "cards": [("sunday", "text", dict(kick="Same time next week?", head="What should your crew plan next?",
                                          body="Sunrise hike, padel round-robin, braai in the park. Pick one."))],
        "posts": [
            ("10:00", "x", "sunday", "Sunday question: what's the one plan your group chat never makes happen?"),
            ("09:30", "facebook", "sunday", "Plan for next week: sunrise hike, padel round-robin or a braai in the park? "
             "Tell us in the comments 👇\n\nThen post it on So-Shal: {link}"),
            ("10:00", "instagram", "sunday", "Next week's plan: hike, padel or braai? Comment below 👇\n\nLink in bio. " + TAGS),
            ("20:30", "threads", "sunday", "Same time next week? What are you planning?"),
        ],
    },
]

PORTRAIT = {"instagram", "threads"}

# Second X post of the day (plan: 07:30 + 17:30). Text only, no link: X charges $0.20 a post with a URL.
X_EVENING = [
    "Launch day question: what's the plan your crew has \"postponed\" the most times?",
    "Pre-filled plans: pick a template, tweak the time, share. That's it.",
    "Maybe is always fine on So-Shal. Nobody gets guilt-tripped for not knowing yet.",
    "The group chat isn't the problem. A plan with no time, no place and no minimum is.",
    "Friday rule: if it doesn't have a time, it's not a plan. Be the connector.",
    "Every crew has a connector. Tag yours. #BeTheConnector",
    "Sunday reset: one plan for next week. Just one. What is it?",
]
STORY_TIME = "08:00"      # plan: Instagram Story daily morning slot


def card_file(name, size):
    return MEDIA / f"{name}-{size}.png"


def make_cards():
    MEDIA.mkdir(exist_ok=True)
    for day in DAYS:
        for name, layout, kw in day["cards"]:
            for size in ("square", "portrait", "story"):
                out = card_file(name, size)
                if layout == "text":
                    render.text_card(size=size, out=out, **kw)
                elif layout == "screen":
                    render.screen_card(size=size, out=out, **kw)
                else:
                    render.chat_card(size=size, out=out, **kw)


def build():
    make_cards()
    posts = []
    for n, day in enumerate(DAYS):
        for time, platform, card, text in day["posts"]:
            if card == "VIDEO":
                media = [f"assets/video/{day['video']}"]
            else:
                size = "portrait" if platform in PORTRAIT else "square"
                media = [str(card_file(card, size).relative_to(HERE))]
            item = {"id": f"d{n}-{platform}-{time.replace(':', '')}", "day": n, "time": time,
                    "platform": platform, "text": text.replace("{link}", LINK[platform]), "media": media}
            if platform == "youtube":
                item["title"] = text[:95]
                item["text"] = ("So-Shal: plans that actually happen. Pick what, when and who, and when enough "
                                f"people say \"I'm in\", it's on.\n\nGet it: https://{LINK['youtube']}\n\n{TAGS}")
                item["tags"] = ["So-Shal", "group plans", "South Africa", "BeTheConnector", "social app"]
            posts.append(item)
    for n, day in enumerate(DAYS):
        card = day["cards"][0][0]
        posts.append({"id": f"d{n}-igstory-{STORY_TIME.replace(':', '')}", "day": n, "time": STORY_TIME,
                      "platform": "igstory", "text": "",
                      "media": [str(card_file(card, "story").relative_to(HERE))]})
        if n < len(X_EVENING):
            posts.append({"id": f"d{n}-x-1730", "day": n, "time": "17:30", "platform": "x",
                          "text": X_EVENING[n], "media": []})
    posts.sort(key=lambda p: (p["day"], p["time"]))
    q = {"note": "Built by build_week.py. Day 0 = go-live (config.json go_live).", "posts": posts}
    (HERE / "queue.json").write_text(json.dumps(q, indent=2, ensure_ascii=False) + "\n")
    print(f"{len(posts)} posts over {len(DAYS)} days, cards in {MEDIA}")


if __name__ == "__main__":
    build()
