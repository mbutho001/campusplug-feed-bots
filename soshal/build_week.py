#!/usr/bin/env python3
"""Build the So-Shal launch queue (Phase 1: founding members + festive season 2026/27).

Renders every card into soshal/media/ and writes soshal/queue.json. Day 0 = go-live
(config.json go_live). The calendar below is written for go-live Tue 8 Dec 2026: day N is
8 Dec + N days. Event dates were checked on 7 Dec 2026 against organiser/ticket listings
(Durban Botanic Gardens Trail of Lights, Webtickets, Time Out, V&A Waterfront, parkrun SA).

PHASE 1 COPY RULES (owner decision 2026-12-07, so-shal-marketing skill):
- The public app's live features: sign in (Google / email code), profile, interests, city,
  invite your crew (WhatsApp / link / contacts), safety promises + Help & feedback.
- Plans / "I'm in" / "It's on" / Discover / Shals are NOT live yet -> only "coming soon".
- Aspirational South African imagery (assets/photos, credits in CREDITS.json); no animals;
  no invented users, numbers or partners; events are context, never partners.
- Every CTA goes to so-shal.vercel.app/<short link>.

    python3 soshal/build_week.py          # render + write the queue
"""
import json
from pathlib import Path

import extra_week
import render

HERE = Path(__file__).resolve().parent
MEDIA = HERE / "media"
LINK = {p: f"so-shal.vercel.app/{s}" for p, s in
        {"facebook": "fb", "instagram": "ig", "threads": "th", "x": "x", "whatsapp": "wa",
         "tiktok": "tt", "youtube": "yt", "linkedin": "li"}.items()}
TAGS = "#SoShal #BeTheConnector #Mzansi"
FM = "Founding members"


def P(name, photo, head, body="", kick="", focus=0.5):
    return (name, "photo", dict(photo=photo, head=head, body=body, kick=kick, focus=focus))


def S(name, screen, head, body="", kick=""):
    return (name, "screen", dict(screen=screen, head=head, body=body, kick=kick))


# Each day: cards (first card also becomes the 08:00 Instagram Story), optional video, posts.
# post = (time, platform, card-name | "VIDEO", text)
DAYS = [
    {  # d0 Tue 8 Dec: go-live
        "cards": [P("launch", "camps-bay-apostles", "Your Dezemba crew starts here.",
                    "So-Shal is on Google Play. Join as a founding member and bring your people.", FM)],
        "video": "HOWTO.mp4",
        "posts": [
            ("07:30", "facebook", "launch", "So-Shal is live on Google Play. 🎉\n\nSundowners, beach days, hikes, "
             "braais: this festive, be the one who gets the crew together. Join as a founding member, set up "
             "your profile and invite your people.\n\nGet So-Shal free: {link}\n\n" + TAGS),
            ("09:00", "whatsapp", "launch", "*So-Shal is live on Google Play* 🎉\n\nJoin as a founding member, set up "
             "in a minute and bring your crew.\n\nGet it free: {link}\n\n_Forward this to the friend who always "
             "says \"we should do something\"._"),
            ("12:30", "facebook", "VIDEO", "How to get set up on So-Shal in about a minute 👇\n\nSign in, pick what "
             "you're into, add your city, invite your crew. Plans are coming next.\n\nGet it: {link}\n\n" + TAGS),
            ("17:00", "youtube", "VIDEO", "How to get set up on So-Shal (in about a minute) #Shorts"),
            ("18:30", "instagram", "VIDEO", "So-Shal is live 🇿🇦 Here's how to get set up in about a minute.\n\n"
             "Founding members get in first. Link in bio. " + TAGS),
            ("19:30", "tiktok", "VIDEO", "How to get set up on So-Shal in 60 seconds 🇿🇦 Founding members get in "
             "first. Link in bio. #SoShal #BeTheConnector #SouthAfrica #Mzansi #fyp"),
            ("20:30", "threads", "launch", "So-Shal is live on Google Play today. 🇿🇦\n\nOne question: who's the "
             "friend in your crew who actually makes plans happen?"),
            ("07:30", "x", "launch", "So-Shal is live on Google Play. This festive, be the one who gets the crew together."),
        ],
    },
    {  # d1 Wed 9 Dec: Durban Trail of Lights opens
        "cards": [P("lights", "durban-skyline-dusk", "Trail of Lights opens tonight.",
                    "Durban Botanic Gardens, 9 Dec to 2 Jan. Who are you going with?", "Durban")],
        "posts": [
            ("12:30", "facebook", "lights", "Durban, the Botanic Gardens Trail of Lights opens tonight and runs to "
             "2 January. ✨ Tag the crew you're going with.\n\nGet your people on So-Shal: {link}\n\n" + TAGS),
            ("18:30", "instagram", "lights", "Trail of Lights season, Durban ✨ (Botanic Gardens, 9 Dec to 2 Jan). "
             "Tag who you're going with.\n\nLink in bio. " + TAGS),
            ("20:30", "threads", "lights", "Festive lights crew: who's the one who always organises the outing?"),
            ("07:30", "x", "lights", "Durban Botanic Gardens Trail of Lights opens tonight. Who's your lights crew?"),
        ],
    },
    {  # d2 Thu 10 Dec: how-to, sign in
        "cards": [S("signin", "signin.png", "Set up in a minute.", "Continue with Google, or get a code by email.",
                    "How to")],
        "posts": [
            ("12:30", "facebook", "signin", "Getting set up on So-Shal, step 1: sign in with Google or an email code. "
             "Same button whether you're new or coming back.\n\nGet it: {link}\n\n" + TAGS),
            ("18:30", "instagram", "signin", "Step 1: sign in. Google or an email code, that's it. Save this 📌\n\n"
             "Link in bio. " + TAGS),
            ("20:30", "threads", "signin", "We kept sign-up to one screen. What's the most annoying sign-up you've ever done?"),
            ("07:30", "x", "signin", "Sign up for So-Shal in one screen: Google or an email code."),
        ],
    },
    {  # d3 Fri 11 Dec: lights weekend (Hillcrest/Umhlanga/Joburg Zoo)
        "cards": [P("weekend1", "joburg-skyline", "Festive lights weekend.",
                    "Joburg Zoo to 3 Jan. Lights in the Park: Hillcrest from 11 Dec, Umhlanga from 12 Dec.", "This weekend")],
        "posts": [
            ("09:00", "whatsapp", "weekend1", "*This weekend* ✨\n\nFestival of Lights at Joburg Zoo (to 3 Jan), Lights in "
             "the Park at Camp Orchards, Hillcrest (from 11 Dec) and Chris Saunders Park, Umhlanga (from 12 Dec).\n\n"
             "Get your crew on So-Shal: {link}"),
            ("12:30", "facebook", "weekend1", "Festive lights weekend ✨ Joburg Zoo Festival of Lights runs to 3 Jan. "
             "Lights in the Park opens in Hillcrest (11 Dec) and Umhlanga (12 Dec). Check times before you go.\n\n"
             "Who's coming? Get your people on So-Shal: {link}\n\n" + TAGS),
            ("18:30", "instagram", "weekend1", "Lights season in Joburg and KZN ✨ Who's your weekend crew? Tag them.\n\n"
             "Link in bio. " + TAGS),
            ("20:30", "threads", "weekend1", "Friday: what's the plan for this weekend? Be specific 👇"),
            ("07:30", "x", "weekend1", "Festive lights weekend: Joburg Zoo, Hillcrest, Umhlanga. Who's your crew?"),
        ],
    },
    {  # d4 Sat 12 Dec: #BeTheConnector Saturday, big Joburg night
        "cards": [P("salute1", "maboneng-rooftop", "Salute to the one who bought the tickets.",
                    "Every big night starts with someone saying \"I'll sort it.\"", "#BeTheConnector")],
        "posts": [
            ("10:00", "facebook", "salute1", "#BeTheConnector Saturday 🙌 Big night in Joburg tonight (J. Cole at FNB "
             "Stadium, Fatboy Slim at Huddle Park). Salute to the friend who bought everyone's tickets and sorted the "
             "lift. Tag them.\n\nGet So-Shal: {link}"),
            ("10:30", "instagram", "salute1", "Salute to the one who bought the tickets 🙌 Tag your connector. "
             "#BeTheConnector\n\nLink in bio. #SoShal #Mzansi"),
            ("20:30", "threads", "salute1", "Who's the connector in your crew, and what's the best night they ever organised?"),
            ("10:00", "x", "salute1", "Salute to the friend who bought the tickets and sorted the lift. #BeTheConnector"),
        ],
    },
    {  # d5 Sun 13 Dec: the Berg
        "cards": [P("berg", "drakensberg-amphitheatre", "Holiday hike list: the Berg.",
                    "Amphitheatre, Cathedral Peak, Champagne Castle. Who's driving?", "Outdoors")],
        "posts": [
            ("09:30", "facebook", "berg", "Holiday hike list: the Drakensberg 🏔️ Amphitheatre, Cathedral Peak, "
             "Champagne Castle. Who's coming, and who's driving?\n\nGet your hiking crew on So-Shal: {link}"),
            ("10:00", "instagram", "berg", "The Berg is calling 🏔️ Tag your hiking crew.\n\nLink in bio. " + TAGS),
            ("20:30", "threads", "berg", "Best hike in South Africa. Go. 👇"),
            ("10:00", "x", "berg", "Holiday hike list: the Drakensberg. Who's driving?"),
        ],
    },
    {  # d6 Mon 14 Dec: bring your people
        "cards": [S("invite", "invite.png", "Bring your people.", "Invite your crew on WhatsApp in one tap.", "How to")],
        "video": "HOWTO30.mp4",
        "posts": [
            ("12:30", "facebook", "invite", "So-Shal is better with your people. Invite your crew on WhatsApp in one "
             "tap, or let friends who have your number find you. We never message anyone for you.\n\n{link}\n\n" + TAGS),
            ("17:00", "youtube", "VIDEO", "Set up So-Shal in 30 seconds #Shorts"),
            ("18:30", "instagram", "VIDEO", "30-second setup 👇 Then invite your crew. Founding members get in first.\n\n"
             "Link in bio. " + TAGS),
            ("19:30", "tiktok", "VIDEO", "Set up So-Shal in 30 seconds, then bring your crew 🇿🇦 #SoShal "
             "#BeTheConnector #SouthAfrica #fyp"),
            ("20:30", "threads", "invite", "Name the one friend you'd invite first. No pressure. 😅"),
            ("07:30", "x", "invite", "Invite your crew to So-Shal on WhatsApp in one tap. We never message anyone for you."),
        ],
    },
    {  # d7 Tue 15 Dec: long weekend ahead
        "cards": [P("longwknd", "friends-table", "Long weekend loading.",
                    "Day of Reconciliation tomorrow. Who's hosting?", "16 December")],
        "posts": [
            ("12:30", "facebook", "longwknd", "Public holiday tomorrow 🙌 Braai, picnic, beach or a long lunch? "
             "Who's hosting? Tell us 👇\n\nGet your crew on So-Shal: {link}"),
            ("18:30", "instagram", "longwknd", "Holiday tomorrow. Who's hosting? 🙌\n\nLink in bio. " + TAGS),
            ("20:30", "threads", "longwknd", "Holiday plans for tomorrow: go 👇"),
            ("07:30", "x", "longwknd", "Day of Reconciliation tomorrow. Who's hosting?"),
        ],
    },
    {  # d8 Wed 16 Dec: Day of Reconciliation
        "cards": [P("recon", "friends-hilltop", "Bring someone new to the table.",
                    "Happy Day of Reconciliation, Mzansi.", "16 December")],
        "posts": [
            ("09:00", "whatsapp", "recon", "*Happy Day of Reconciliation* 🇿🇦\n\nToday's challenge: invite someone "
             "new to the table.\n\n{link}"),
            ("09:30", "facebook", "recon", "Happy Day of Reconciliation, Mzansi 🇿🇦 Today's challenge: invite "
             "someone new to the table.\n\n" + TAGS),
            ("10:00", "instagram", "recon", "Happy Day of Reconciliation 🇿🇦 Bring someone new to the table today.\n\n"
             + TAGS),
            ("20:30", "threads", "recon", "Who's someone you met as a stranger and now can't imagine your crew without?"),
            ("10:00", "x", "recon", "Happy Day of Reconciliation, Mzansi. Bring someone new to the table."),
        ],
    },
    {  # d9 Thu 17 Dec: Golden Mile
        "cards": [P("goldenmile", "golden-mile-aerial", "Sunrise on the Golden Mile.",
                    "Walk, run or swim before the heat. Who's in at 6?", "Durban")],
        "posts": [
            ("12:30", "facebook", "goldenmile", "Durban holiday rule: the Golden Mile before 7am 🌅 Walk, run or a "
             "swim before the heat. Who's your sunrise crew?\n\n{link}\n\n" + TAGS),
            ("18:30", "instagram", "goldenmile", "Golden Mile, golden hour 🌅 Tag your sunrise crew.\n\nLink in bio. " + TAGS),
            ("20:30", "threads", "goldenmile", "Sunrise people vs sunset people. Which are you?"),
            ("07:30", "x", "goldenmile", "Durban holiday rule: the Golden Mile before 7am."),
        ],
    },
    {  # d10 Fri 18 Dec: Anywhere Festival weekend + festive teaser video
        "cards": [P("anywhere", "moses-mabhida-dusk", "Festival weekend, Durban.",
                    "Anywhere Festival, Moses Mabhida People's Park, 19-20 Dec (18+).", "This weekend")],
        "video": "FESTIVE15.mp4",
        "posts": [
            ("09:00", "whatsapp", "anywhere", "*Weekend* 🎶 Anywhere Festival, Moses Mabhida People's Park, 19-20 Dec "
             "(18+). Who's going?\n\nGet your crew on So-Shal: {link}"),
            ("12:30", "facebook", "VIDEO", "This festive, be the connector. 🇿🇦\n\nCamps Bay sundowners, the Golden "
             "Mile at sunrise, the Berg. Join So-Shal as a founding member: {link}\n\n" + TAGS),
            ("17:00", "youtube", "VIDEO", "This festive, be the connector 🇿🇦 #Shorts"),
            ("18:30", "instagram", "VIDEO", "Your Dezemba, your crew 🇿🇦 Founding members get in first.\n\nLink in bio. "
             + TAGS),
            ("19:30", "tiktok", "VIDEO", "POV: you're the one who gets the crew together this Dezemba 🇿🇦 "
             "#SoShal #BeTheConnector #Dezemba #SouthAfrica #fyp"),
            ("20:30", "threads", "anywhere", "Festival this weekend or quiet one? 👇"),
            ("07:30", "x", "anywhere", "Anywhere Festival this weekend at Moses Mabhida People's Park. Who's going?"),
        ],
    },
    {  # d11 Sat 19 Dec: #BeTheConnector Saturday, Cape Town
        "cards": [P("salute2", "blouberg-table-mountain", "Salute to the road-trip driver.",
                    "Snacks sorted, playlist ready, nobody left behind.", "#BeTheConnector"),
                  P("salute_onelove", "fireworks", "Salute to the Connexion NYE crew.",
                    "OneLove Productions bring the festival family together near Richmond, KZN. 30 Dec to 2 Jan.",
                    "#BeTheConnector")],
        "posts": [
            # Founding Connector salute, OK given by DM 2026-12-12 (connectors.csv c0099)
            ("11:00", "whatsapp", "salute_onelove", "*#BeTheConnector salute* 🙌\n\nTo OneLove Productions, who bring "
             "the festival family together every New Year. Connexion NYE Festival #9 runs 30 Dec to 2 Jan near "
             "Richmond, KZN.\n\nGoing with your crew? Plan it together on So-Shal: {link}"),
            ("12:30", "facebook", "salute_onelove", "#BeTheConnector salute 🙌 To OneLove Productions, the crew behind "
             "Connexion NYE Festival #9 (30 Dec to 2 Jan near Richmond, KZN). Every year they bring the festival "
             "family together for New Year. Tag who you're going with 👇\n\n{link}\n\n" + TAGS),
            ("13:00", "instagram", "salute_onelove", "#BeTheConnector salute to @onelove_productions_sa 🙌 Connexion "
             "NYE Festival #9, 30 Dec to 2 Jan near Richmond, KZN. Tag your festival crew.\n\nLink in bio. " + TAGS),
            ("18:00", "threads", "salute_onelove", "Salute to @onelove_productions_sa for Connexion NYE #9 🙌 Who's "
             "seeing in 2027 at a festival?"),
            ("12:30", "x", "salute_onelove", "Salute to OneLove Productions for Connexion NYE Festival #9, 30 Dec to "
             "2 Jan near Richmond, KZN. #BeTheConnector"),
            ("10:00", "facebook", "salute2", "#BeTheConnector Saturday 🚗 Salute to the holiday road-trip driver: "
             "snacks sorted, playlist ready, nobody left behind. Tag yours.\n\n{link}"),
            ("10:30", "instagram", "salute2", "Salute to the road-trip driver 🚗 Tag yours. #BeTheConnector\n\n"
             "Link in bio. #SoShal #Mzansi"),
            ("20:30", "threads", "salute2", "Road-trip song that has to be on the playlist. One only."),
            ("10:00", "x", "salute2", "Salute to the road-trip driver. Tag yours. #BeTheConnector"),
        ],
    },
    {  # d12 Sun 20 Dec: Camps Bay sunset
        "cards": [P("sundowner", "camps-bay-sunset", "Sundowner crew, assemble.",
                    "Camps Bay, 7:45pm. Bring the blanket.", "Cape Town")],
        "posts": [
            ("09:30", "facebook", "sundowner", "Summer in Cape Town = sundowners 🌅 Camps Bay, Clifton or Blouberg? "
             "Pick your spot 👇\n\nGet your crew on So-Shal: {link}"),
            ("10:00", "instagram", "sundowner", "Sundowner crew, assemble 🌅 Where's your spot?\n\nLink in bio. " + TAGS),
            ("20:30", "threads", "sundowner", "Best sundowner spot in your city. Go 👇"),
            ("10:00", "x", "sundowner", "Camps Bay, Clifton or Blouberg for sundowners?"),
        ],
    },
    {  # d13 Mon 21 Dec: Muizenberg
        "cards": [P("muizenberg", "muizenberg-huts", "This holiday: learn to surf.",
                    "Muizenberg, Durban, J-Bay. Better with a crew.", "Holiday list", focus=0.4)],
        "posts": [
            ("12:30", "facebook", "muizenberg", "Holiday bucket list: finally learn to surf 🏄 Muizenberg, Durban or "
             "J-Bay. It's better (and less embarrassing) with a crew.\n\n{link}\n\n" + TAGS),
            ("18:30", "instagram", "muizenberg", "Learn-to-surf crew? 🏄 Tag who's in.\n\nLink in bio. " + TAGS),
            ("20:30", "threads", "muizenberg", "What's on your holiday bucket list this year?"),
            ("07:30", "x", "muizenberg", "Holiday bucket list: learn to surf. Better with a crew."),
        ],
    },
    {  # d14 Tue 22 Dec: safety
        "cards": [S("safety", "promises.png", "Meeting people? Safety first.",
                    "18+ only, public venues first, report privately, help in the app.", "How we keep it safe")],
        "posts": [
            ("12:30", "facebook", "safety", "How we think about safety on So-Shal: 18+ only, first meetups default to "
             "public venues, share your plan with someone you trust, and report anyone privately. Help & feedback "
             "is always under You.\n\n{link}"),
            ("18:30", "instagram", "safety", "Meeting people in person? Safety first. Here's how So-Shal works 👆\n\n"
             "Link in bio. " + TAGS),
            ("20:30", "threads", "safety", "Your number one rule for meeting new people in person?"),
            ("07:30", "x", "safety", "So-Shal: 18+ only, public venues first, private reports, help in the app."),
        ],
    },
    {  # d15 Wed 23 Dec: salute the lunch host
        "cards": [P("host", "christmas-friends", "Salute to the Christmas host.",
                    "The long table, the extra chair, the \"bring a friend\".", "#BeTheConnector")],
        "posts": [
            ("12:30", "facebook", "host", "To everyone hosting Christmas lunch this week: the long table, the extra "
             "chair, the \"bring a friend\". We salute you 🙌 Tag your host.\n\n{link}"),
            ("18:30", "instagram", "host", "Salute to the Christmas host 🎄 Tag yours. #BeTheConnector\n\nLink in bio. "
             "#SoShal #Mzansi"),
            ("20:30", "threads", "host", "Christmas lunch: the one dish that has to be there?"),
            ("07:30", "x", "host", "Salute to everyone hosting Christmas lunch. #BeTheConnector"),
        ],
    },
    {  # d16 Thu 24 Dec: Christmas Eve
        "cards": [P("xmaseve", "durban-pier-sunset", "Safe travels home.",
                    "Wherever you're spending Christmas, enjoy your people.", "Christmas Eve")],
        "posts": [
            ("09:00", "whatsapp", "xmaseve", "*Christmas Eve* 🎄 Safe travels to everyone heading home. Enjoy your people."),
            ("12:30", "facebook", "xmaseve", "Safe travels to everyone on the road today 🚗🎄 Enjoy your people.\n\n" + TAGS),
            ("18:30", "instagram", "xmaseve", "Wherever you're spending Christmas: enjoy your people 🎄\n\n" + TAGS),
            ("20:30", "threads", "xmaseve", "Christmas Eve tradition in your house?"),
        ],
    },
    {  # d17 Fri 25 Dec: Christmas
        "cards": [P("xmas", "table-mountain-night", "Merry Christmas, Mzansi.", "From all of us at So-Shal.", "25 December")],
        "posts": [
            ("10:00", "facebook", "xmas", "Merry Christmas, Mzansi 🎄 From all of us at So-Shal."),
            ("10:30", "instagram", "xmas", "Merry Christmas, Mzansi 🎄\n\n#SoShal"),
            ("10:00", "threads", "xmas", "Merry Christmas 🎄 What's on the table today?"),
        ],
    },
    {  # d18 Sat 26 Dec: Day of Goodwill
        "cards": [P("goodwill", "friends-three-women", "Day of Goodwill.",
                    "Check in on the friend who's alone this festive.", "26 December")],
        "posts": [
            ("10:00", "facebook", "goodwill", "Day of Goodwill 💜 Check in on the friend who's alone this festive. A "
             "message, a coffee, a seat at your table.\n\n" + TAGS),
            ("10:30", "instagram", "goodwill", "Day of Goodwill 💜 Check in on someone today.\n\n" + TAGS),
            ("20:30", "threads", "goodwill", "Who are you checking in on today?"),
            ("10:00", "x", "goodwill", "Day of Goodwill: check in on the friend who's alone this festive."),
        ],
    },
    {  # d19 Sun 27 Dec: beach day
        "cards": [P("beachday", "durban-beachfront", "Beach day, full crew.",
                    "Umbrella, cooler box, and that one friend who forgets sunscreen.", "Holiday mode")],
        "posts": [
            ("09:30", "facebook", "beachday", "Holiday mode 🏖️ Umbrella, cooler box, and that one friend who always "
             "forgets sunscreen. Tag them.\n\n{link}"),
            ("10:00", "instagram", "beachday", "Beach day, full crew 🏖️ Tag the sunscreen forgetter.\n\nLink in bio. " + TAGS),
            ("20:30", "threads", "beachday", "Durban or Cape Town beaches? Settle it 👇"),
            ("10:00", "x", "beachday", "Beach day rule: someone always forgets sunscreen."),
        ],
    },
    {  # d20 Mon 28 Dec: NYE guide
        "cards": [P("nye", "durban-pier-aerial", "Where are you seeing in 2027?",
                    "V&A Waterfront (free), Kings Park, Beachwood, Rivonia. Check before you go.", "New Year's Eve")],
        "posts": [
            ("09:00", "whatsapp", "nye", "*Where are you seeing in 2027?* 🎆\n\nCape Town: V&A Waterfront (free, "
             "18:00-01:00). Durban: 031 NYE at Kings Park, Summerdaze at Beachwood. Joburg: The Beach Rivonia.\n\n"
             "Check tickets and times with the organisers. Get your crew on So-Shal: {link}"),
            ("12:30", "facebook", "nye", "NYE 2026 🎆 Cape Town: V&A Waterfront (free public celebration, 18:00-01:00). "
             "Durban: 031 NYE at Kings Park and Summerdaze at Beachwood Beach. Joburg: The Beach Rivonia. Always check "
             "tickets and times with the organisers.\n\nWhere's your crew going? {link}\n\n" + TAGS),
            ("18:30", "instagram", "nye", "Where are you seeing in 2027? 🎆 Comment your city 👇\n\nLink in bio. " + TAGS),
            ("20:30", "threads", "nye", "NYE: big party or small crew at home?"),
            ("07:30", "x", "nye", "Where are you seeing in 2027? V&A Waterfront, Kings Park, Beachwood or Rivonia?"),
        ],
    },
    {  # d21 Tue 29 Dec: New Year's Day parkrun
        "cards": [P("nyparkrun", "road-run", "First run of 2027?",
                    "Many parkruns run on New Year's Day. Check yours on parkrun.co.za.", "1 January")],
        "posts": [
            ("12:30", "facebook", "nyparkrun", "Start 2027 on your feet 🏃 Many parkruns hold a New Year's Day event "
             "on 1 January. Check which ones on parkrun.co.za, then bring a friend.\n\n{link}\n\n" + TAGS),
            ("18:30", "instagram", "nyparkrun", "First run of 2027? 🏃 Tag your running buddy.\n\nLink in bio. " + TAGS),
            ("20:30", "threads", "nyparkrun", "New Year's Day: parkrun or sleep in? Be honest."),
            ("07:30", "x", "nyparkrun", "New Year's Day parkrun, anyone? Check yours on parkrun.co.za."),
        ],
    },
    {  # d22 Wed 30 Dec: resolution
        "cards": [P("resolution", "table-mountain-sunset", "2027: fewer \"we should\".",
                    "More \"we did\". Plans are coming to So-Shal soon.", "New Year")],
        "posts": [
            ("12:30", "facebook", "resolution", "Our 2027 resolution: fewer \"we should do something\", more \"we did\". "
             "Plans are coming to So-Shal soon. Founding members get them first.\n\n{link}\n\n" + TAGS),
            ("18:30", "instagram", "resolution", "2027: fewer \"we should\", more \"we did\" ✨ What's your one plan for "
             "the new year?\n\nLink in bio. " + TAGS),
            ("20:30", "threads", "resolution", "One thing you'll actually do with your friends in 2027. Go 👇"),
            ("07:30", "x", "resolution", "2027 resolution: fewer \"we should\", more \"we did\"."),
        ],
    },
    {  # d23 Thu 31 Dec: NYE safety
        "cards": [P("nyeeve", "fireworks", "Have the best night.",
                    "Plan your lift home and tell someone where you'll be.", "New Year's Eve")],
        "posts": [
            ("09:00", "whatsapp", "nyeeve", "*Happy New Year's Eve* 🎆 Plan your lift home, keep your crew close and "
             "tell someone where you'll be. See you in 2027."),
            ("12:30", "facebook", "nyeeve", "Tonight's the night 🎆 Plan your lift home, keep your crew close and tell "
             "someone you trust where you'll be. Have the best night.\n\n" + TAGS),
            ("18:30", "instagram", "nyeeve", "Have the best night 🎆 Lift home sorted? Crew close? Let's go.\n\n" + TAGS),
            ("20:30", "threads", "nyeeve", "Where are you right now? 🎆"),
        ],
    },
    {  # d24 Fri 1 Jan: Happy New Year
        "cards": [P("ny", "blouberg-yoga", "Happy 2027.", "First plan of the year?", "1 January")],
        "posts": [
            ("09:00", "whatsapp", "ny", "*Happy 2027* 🎉 What's the first plan of the year? {link}"),
            ("10:00", "facebook", "ny", "Happy 2027, Mzansi 🎉 What's the first plan of the year?\n\n{link}"),
            ("10:30", "instagram", "ny", "Happy 2027 🎉 First plan of the year? 👇\n\n" + TAGS),
            ("20:30", "threads", "ny", "Happy New Year! First plan of 2027?"),
            ("10:00", "x", "ny", "Happy 2027, Mzansi. First plan of the year?"),
        ],
    },
    {  # d25 Sat 2 Jan: Tweede Nuwe Jaar
        "cards": [P("tweede", "minstrels-joy", "Tweede Nuwe Jaar.",
                    "Cape Town's second New Year: music, colour and the whole city out.", "Cape Town")],
        "posts": [
            ("10:00", "facebook", "tweede", "Tweede Nuwe Jaar 🎺 Cape Town's second New Year: the Kaapse Klopse, "
             "music, colour and the whole city out. Check the City's official parade date and route before you go.\n\n"
             + TAGS),
            ("10:30", "instagram", "tweede", "Tweede Nuwe Jaar 🎺 Who's going to the Klopse?\n\n" + TAGS),
            ("20:30", "threads", "tweede", "Capetonians: best Tweede Nuwe Jaar memory?"),
            ("10:00", "x", "tweede", "Tweede Nuwe Jaar: Cape Town's second New Year. 🎺"),
        ],
    },
    {  # d26 Sun 3 Jan: plans coming
        "cards": [S("comingsoon", "compose.png", "Coming soon: plans.",
                    "What, when, who. When enough say \"I'm in\", it's on. Founding members first.", "Sneak peek")],
        "posts": [
            ("09:30", "facebook", "comingsoon", "Sneak peek 👀 Coming soon to So-Shal: post a plan in three taps (what, "
             "when, who). When enough people say \"I'm in\", it's on. Founding members get it first.\n\n{link}\n\n" + TAGS),
            ("10:00", "instagram", "comingsoon", "Sneak peek 👀 Plans are coming. Founding members first.\n\n"
             "Link in bio. " + TAGS),
            ("20:30", "threads", "comingsoon", "What's the first plan you'd post on So-Shal?"),
            ("10:00", "x", "comingsoon", "Coming soon to So-Shal: plans that actually happen."),
        ],
    },
]

PORTRAIT = {"instagram", "threads"}
STORY_TIME = "08:00"      # Instagram Story daily morning slot


def card_file(name, size):
    return MEDIA / f"{name}-{size}.png"


def make_cards():
    MEDIA.mkdir(exist_ok=True)
    for day in DAYS:
        for name, layout, kw in day["cards"]:
            for size in ("square", "portrait", "story"):
                out = card_file(name, size)
                if layout == "photo":
                    render.photo_card(size=size, out=out, **kw)
                elif layout == "text":
                    render.text_card(size=size, out=out, **kw)
                elif layout == "screen":
                    kw2 = dict(kw)
                    kw2["screen"] = kw["screen"]
                    render.screen_card(size=size, out=out, **kw2)
                else:
                    render.chat_card(size=size, out=out, **kw)
    for x in extra_week.EXTRA:
        layout, kw = x["card"]
        for size in ("square", "portrait", "story"):
            fn = render.photo_card if layout == "photo" else render.screen_card
            fn(size=size, out=card_file(f"x{x['day']:02d}", size), **kw)


def extra_posts(base):
    """Frequency boost (extra_week.py): a second poster and a daily reel on every connected account."""
    have_wa = {p["day"] for p in base if p["platform"] == "whatsapp"}
    have_video = {n for n, d in enumerate(DAYS) if d.get("video")}
    out = []

    def add(n, time, platform, text, media, **kw):
        out.append({"id": f"d{n}-{platform}-{time.replace(':', '')}", "day": n, "time": time,
                    "platform": platform, "text": text.replace("{link}", LINK.get(platform, "")),
                    "media": [media], **kw})

    for x in extra_week.EXTRA:
        n, card = x["day"], f"x{x['day']:02d}"
        sq, pt, st = (str(card_file(card, z).relative_to(HERE)) for z in ("square", "portrait", "story"))
        add(n, "07:00", "facebook", x["post"] + "\n\nGet So-Shal free: {link}\n\n" + TAGS, sq)
        add(n, "07:15", "threads", x["q"], pt)
        add(n, "19:30", "igstory", "", st)
        if n not in have_wa:
            add(n, "08:30", "whatsapp", x["post"] + "\n\nGet So-Shal free: {link}", sq)
        if x["reel"] and n not in have_video:
            v = f"assets/video/R{n:02d}.mp4"
            add(n, "12:00", "instagram", x["cap"] + "\n\nFounding members get in first. Link in bio. " + TAGS, v)
            add(n, "13:00", "threads", x["cap"] + "\n\nGet So-Shal: {link}", v)
            add(n, "16:00", "facebook", x["cap"] + "\n\nGet So-Shal free: {link}\n\n" + TAGS, v)
            add(n, "17:30", "youtube", "So-Shal: your crew, real plans. Join as a founding member and bring your "
                f"people.\n\nGet it: https://{LINK['youtube']}\n\n{TAGS}", v, title=x["yt"][:95],
                tags=["So-Shal", "South Africa", "BeTheConnector", "festive season", "social app"])
            add(n, "19:00", "tiktok", x["cap"] + " Link in bio. #SoShal #BeTheConnector #SouthAfrica #Mzansi #fyp", v)
    return out


def linkedin_posts(posts, from_day=0):
    """LinkedIn company page (growth lesson L09: connect every planned platform). Mon/Wed/Fri plus every
    #BeTheConnector salute, 08:00, from that day's first Facebook image post with the /li link. LinkedIn
    reaches organisers, venues and brand partners, so salutes always go out there."""
    out, seen = [], {p["id"] for p in posts}
    for n in sorted({p["day"] for p in posts}):
        if n < from_day:
            continue
        fb = [p for p in posts if p["day"] == n and p["platform"] == "facebook" and p["media"]
              and not p["media"][0].endswith(".mp4")]
        if not fb:
            continue
        salute = [p for p in fb if "salute" in p["text"].lower()]
        weekday = (1 + n) % 7                      # day 0 = Tue 8 Dec 2026; 0 = Monday
        if not salute and weekday not in (0, 2, 4):
            continue
        src = (salute or fb)[0]
        text = src["text"].replace(LINK["facebook"], LINK["linkedin"])
        item = {"id": f"d{n}-linkedin-0800", "day": n, "time": "08:00", "platform": "linkedin",
                "text": text, "media": src["media"][:1]}
        if item["id"] not in seen:
            out.append(item)
    return out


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
                item["text"] = ("So-Shal: your crew, real plans. Join as a founding member, set up in about a minute "
                                f"and bring your people.\n\nGet it: https://{LINK['youtube']}\n\n{TAGS}")
                item["tags"] = ["So-Shal", "South Africa", "BeTheConnector", "festive season", "social app"]
            posts.append(item)
        card = day["cards"][0][0]
        posts.append({"id": f"d{n}-igstory-{STORY_TIME.replace(':', '')}", "day": n, "time": STORY_TIME,
                      "platform": "igstory", "text": "",
                      "media": [str(card_file(card, "story").relative_to(HERE))]})
    extra = extra_posts(posts)
    clash = {p["id"] for p in posts} & {p["id"] for p in extra}
    assert not clash, f"extra posts clash with the base calendar: {sorted(clash)}"
    posts += extra
    import ugc  # character UGC series (ugc.py), two videos a day on every video platform
    u = ugc.ugc_posts(LINK)
    clash = {p["id"] for p in posts} & {p["id"] for p in u}
    assert not clash, f"ugc posts clash: {sorted(clash)}"
    posts += u
    # LinkedIn now runs from growth/linkedin.py (every 4 hours); linkedin_posts() kept for reference.
    posts.sort(key=lambda p: (p["day"], p["time"]))
    q = {"note": "Built by build_week.py (Phase 1: founding members + festive 2026/27). Day 0 = go-live.",
         "posts": posts}
    (HERE / "queue.json").write_text(json.dumps(q, indent=2, ensure_ascii=False) + "\n")
    print(f"{len(posts)} posts over {len(DAYS)} days, cards in {MEDIA}")


if __name__ == "__main__":
    build()
