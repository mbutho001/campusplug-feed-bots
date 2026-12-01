# store-sync: Plug Store ← Core Group (Apple)

Daily jobs in `tick.py`:

| Job | When (SAST) | Does |
|---|---|---|
| `store-sync` | 06:20 | looks for a new Core price list; on a new list or every Monday rebuilds the 40 listed products (Core best-sellers × student fit); Core stock + margin guards; ends/starts Plug Deals; front-card images; queues feed posts; emails changes/alerts |
| `store-check` | 13:20 | guards + deal start/end only |
| `store-drive-mon` / `store-drive-thu` | Mon + Thu 07:10 | reads the owner's Google Drive inbox (below), then a full sync |
| `store-social` | every tick 07–21 | posts queued deal / just-landed / poster posts to the FB Page, Instagram and Threads |
| `store-dry` / `store-rebuild` / `store-drive` / `store-drive-dry` | manual (`only`) | dry run / force a rebuild (re-probes Core's CDN) / Drive run now |

**Prices** (`markup.json`, every value clamped to 16–22 %). Regular = Core's latest RRP incl. VAT × (1 + category markup):
iPhone 18, Mac 18, iPad 19, Apple Watch 20, Audio 20, Accessories 22 (Core's promo RRP while a Core promo or a Drive discount runs).
**Plug Deal** = RRP × 1.16, with the regular price shown as the "was" price. Changing markup.json rebuilds prices, ends running deals and restarts the 7-day clock.

**Drive inbox** (`drive.json`, folder "Plug Store - Apple Price Lists & Deals" owned by the owner's Google account): `1 - Price lists` (Core ARP .xlsx / Google Sheet, newest wins),
`2 - Discounts & promos` (sheets with SKU + promo RRP incl. VAT or % off, optional dates; a full ARP list also works), `3 - Posters` (images named after the product, no prices on them;
the folder is link-shared so the app feed can show them). Read-only via `DRIVE_REFRESH_TOKEN` on the YouTube OAuth client: `python3 store-sync/drive_token.py`. A product qualifies only after 7 days on sale at the regular price and 21 days since its last deal.

**Seasons** (`seasons.py`): Black November, festive gifting, year-end sales, back to campus (biggest), Easter, exams, Youth Month, winter break, Women's Month, Heritage/spring, early Black Friday, and a semester default. Each season sets the deal slots, round length, rest days between rounds and category focus. Payday weeks (25th–2nd) add a slot. When a new season starts, the job posts that season's kickoff to the feed.

**New price lists** (the link sits behind the reseller login). The job checks, in order: `state/pricelist_url.txt`, the price-list page, then probes Core's CDN for `YYYYMMDD_ARP_Price_list_*.xlsx`. If none is found but Core's live wholesale prices drift, it emails an alert, and the margin guard hides any variant with less than 5% margin. After Core's promo end date, promo SKUs stay hidden until a new list arrives.

**State** (private repo `campusplug-feed-state`, `store-sync/`): `state.json` (deals, history, hero, listed-since), `pricelist.xlsx`, `prices/<date>.json`, `core_cache.json`. Add `state/PAUSE` to stop the job.

**DB.** Uses app-db 031 `store_sync_state` / `store_sync_import` / `store_sync_apply`, gated by the `STORE_SYNC_TOKEN` secret, plus 030 `store_feed_queue`. These cannot touch orders, payments or settings.
