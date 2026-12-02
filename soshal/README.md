# So-Shal social autopost

In-house replacement for Postiz: posts the So-Shal launch campaign to Facebook, Instagram,
Threads, X, the WhatsApp Channel, TikTok and YouTube Shorts from GitHub Actions (the same
10-minute tick as the Campus Plug bots). Skill: `so-shal-social-autopost`.

| File | What |
|---|---|
| `build_week.py` | Week 1 copy + renders every card into `media/`, writes `queue.json` (day 0 = go-live) |
| `render.py` | Brand cards with Pillow: text, app-screen, group-chat layouts; square + portrait |
| `post.py` | Posts due items once each; `--schedule`, `--dry-run`, `--check`, `--go-live DATE`, `--now ID` |
| `connect.py` | You run it: connects one account and saves its `SOSHAL_*` GitHub secret |
| `config.json` | `live` + `go_live`. Off until the public Play listing exists |
| `state/` | posted.json + rotated tokens; lives in the private state repo |

Go live: `python3 soshal/post.py --go-live 2026-12-08`, commit + push `soshal/config.json`.
Pause: add `soshal/state/PAUSE` to the state repo.
