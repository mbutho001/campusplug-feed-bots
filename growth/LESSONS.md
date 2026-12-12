# Growth lessons register (all brands)

Every lesson learnt on ONE brand's social accounts is applied to EVERY active brand in `growth/brands.json`.
Skill: `growth-lessons` (~/.claude/skills/growth-lessons). Parity column: ✅ done · ⏳ pending (why) · n/a.

| ID | Lesson (what went wrong or worked) | Rule now | Where | Campus Plug | So-Shal |
|----|------------------------------------|----------|-------|-------------|---------|
| L01 | TikTok drafts (unaudited app) arrive with no caption. CP captions were never mailed, so CP TikToks went out blank; drafts also invite posting from the wrong account. | Every brand's draft captions are mailed nightly, grouped by account, with "switch to @account first". | growth/nightly.py, channel_post.tiktok_post | ✅ 2026-12-12 | ✅ 2026-12-12 |
| L02 | One shared WhatsApp linked device served both channels. One logout (10 Dec) killed both for 3 days, and the relinked phone only owned one channel. | One WhatsApp session per brand, linked from that channel's OWNER phone. Check role = OWNER/ADMIN after linking. | soshal/post.py (WA_AUTH_BLOB), wa_link.mjs | ✅ relinked 2026-12-12 (…9167, verified in cloud via `only=wa-check`) | ✅ linked 2026-12-12 (…7072 = owner), secret set, verified in cloud via `only=soshal-check` |
| L03 | The same caption was pasted to every platform. | One caption, made native per platform: hashtag budget, link vs "link in bio", length. | growth/platform_copy.adapt | ✅ campaign/run.py | ✅ soshal/post.py |
| L04 | Copy rules (marketingskills AI tells) only ran on generated replies, not on scheduled posts. | adapt() repairs dashes and HOLDS any post with AI tells at post time; it shows as FAILED in the digest. | growth/platform_copy.adapt | ✅ | ✅ |
| L05 | So-Shal posted 47 times to 0 followers and nobody noticed: posting was measured, reach was not. | Follower counts for every brand nightly, with the 7-day change. Growth = followers and installs, not posts sent. | growth/nightly.py | ✅ | ✅ |
| L06 | Salute and partner posts mentioned the organiser but only reached our own (zero) audience. | Salute/partner posts invite the organiser as an Instagram Collab co-author (shows on their profile too) and @mention them on Threads/X. Ask them to repost. | meta_post.ig_post(collaborators), soshal collaborators() | ✅ (pass item["collab"]) | ✅ auto on salutes |
| L07 | Daily failures sat silently in logs for days (CP, Nov). | Every brand has an evening digest with posted / FAILED / not posted. | soshal/digest.py, growth/nightly.py | ✅ | ✅ |
| L08 | A stock photo showed minors on an 18+ brand. | 18+ brands: check every photo for minors before it enters assets. | soshal/assets/photos/CREDITS.json | n/a (students) | ✅ |
| L09 | Unconnected platforms (X, LinkedIn) "post" nothing for weeks while the plan counts them. | Plans count only connected platforms; the digest lists what is off and why. | config skip_platforms | ✅ LinkedIn connected 2026-12-12 (Mbutho, admin of both pages, verified in cloud); ⏳ X needs a token | ✅ LinkedIn connected 2026-12-12 (Mon/Wed/Fri + salutes from 14 Dec); ⏳ X needs a token |
| L10 | LinkedIn's Posts API reads text as markup: ( ) @ # _ etc. cut or break posts. | Every LinkedIn post goes through pro_post.li_text (escapes markup, real hashtags). One admin login + one app serve every brand's page (org id per brand). | opportunities/scripts/pro_post.py | ✅ | ✅ |
| L11 | The LinkedIn Allow page opened in the default browser and connected a non-admin account ("admin of []"). | Every OAuth helper prints whose account it connected and the pages it can manage; OAuth links are opened in Chrome, where the admin is signed in. | channel_token.py, pro_post.linkedin_check | ✅ | ✅ |

| L12 | One-post-a-week LinkedIn and per-bot LinkedIn slots left the pages near empty; DMs are where LinkedIn converts. | One LinkedIn engine for every brand (growth/linkedin.py): 5 slots a day, fresh brand posts first, LinkedIn-native audience posts at 10:00 and 18:00, backfill of missed posts. DMs stay human-sent from the founder profile with prepared lists and templates (no automation: LinkedIn User Agreement). | growth/linkedin.py, linkedin_pool.json, plan doc PjrwJQ45K1HPYUazNnpGMV | ✅ | ✅ |

## How to add a lesson
1. Add a row (next ID), state the rule, link the code.
2. Implement it for every active brand, in shared code (`growth/`, `opportunities/scripts/`) where possible.
3. Fill the parity columns. ⏳ needs a reason and who unblocks it.
