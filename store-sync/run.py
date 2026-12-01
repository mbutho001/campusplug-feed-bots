#!/usr/bin/env python3
"""Plug Store <- Core Group (Apple Reseller Program) daily sync, deals and season engine.

Runs on GitHub Actions through tick.py:
  store-sync   06:20 SAST daily   full check: new price list, products, prices, deals, hero, feed posts, mail
  store-check  13:20 SAST daily   light check: Core availability, cost guard, deal start/end (no list probing)

  python3 run.py sync [--dry-run] [--force-build]
  python3 run.py check [--dry-run]
  python3 run.py status

Pricing rules
  regular price  = ceil(Core RRP incl. VAT x 1.20)   (Core promo RRP while Core runs a promo)
  Plug Deal      = ceil(Core RRP incl. VAT x 1.15), shown with compare-at = the regular price
  A product only goes on a Plug Deal after it has sold at its regular price for 7+ days and not been
  on a deal in the last 21 days, so the "was" price is always a real price (CPA s29/s41).
  Rounds are intermittent: N deals (season slots) for D days, then a rest of G days (seasons.py).

Price list discovery (the Download link sits behind the reseller login):
  1. state/pricelist_url.txt (drop a link there, or ask Claude to fetch it via Chrome)
  2. the price-list page (works if Core ever shows the link logged out)
  3. Core's CDN, probing YYYYMMDD_ARP_Price_list_<Campaign>_<Month>_<Year>.xlsx names since the last list
If none is found but Core's public wholesale prices moved, it mails an alert and protects margins
(variants whose Core cost leaves < 5 % margin are hidden until the new list arrives). Core promo SKUs are
hidden after the promo end date until a new list arrives (their regular RRP isn't known).

Private data (price lists, costs, deal history) stays in state/ -> the private campusplug-feed-state repo.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import random
import re
import sys
import traceback
from email.message import EmailMessage
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import core  # noqa: E402
import drive  # noqa: E402
import hero  # noqa: E402
import social  # noqa: E402
from seasons import season_for  # noqa: E402

SAST = ZoneInfo("Africa/Johannesburg")
STATE_DIR = ROOT / "state"
STATE = STATE_DIR / "state.json"
XLSX = STATE_DIR / "pricelist.xlsx"
CACHE = STATE_DIR / "core_cache.json"
SNAPS = STATE_DIR / "prices"
LOGS = ROOT / "logs"
MARKUP = json.loads((ROOT / "markup.json").read_text())


def _clamp(m: float) -> float:
    return max(float(MARKUP["min"]), min(float(MARKUP["max"]), float(m)))


def regular_markup(ptype: str) -> float:
    """Regular markup % on Core RRP incl. VAT for a product type (markup.json, clamped 16..22)."""
    return _clamp(MARKUP["regular"].get(ptype, MARKUP["default"]))


DEAL_MARKUP = _clamp(MARKUP["deal"])
MARKUP_SIG = json.dumps({"r": MARKUP["regular"], "d": MARKUP["default"], "deal": MARKUP["deal"]}, sort_keys=True)


def item_type(it: dict) -> str:
    return core.category(it["section"], core.group_key(it)[0])[0]
TOP = 40
FEATURED = 8
MIN_MARGIN = 0.05
DEAL_MIN_LISTED_DAYS = 7
DEAL_COOLDOWN_DAYS = 21
CAMPAIGNS = ["", "Black_November_", "Black_Friday_", "Festive_", "Christmas_", "Back_to_School_",
             "Back_to_Business_", "Back_to_Campus_", "Summer_", "Easter_", "Winter_", "Mid_Year_"]
CDN = "https://cdn.shopify.com/s/files/1/0571/8340/4192/files"

LOG_LINES: list[str] = []


def log(msg: str):
    line = f"{dt.datetime.now(SAST):%F %T} {msg}"
    print(line, flush=True)
    LOG_LINES.append(line)


# --------------------------------------------------------------------------- env / rpc

def env() -> dict:
    e = {}
    for f in (Path.home() / ".config/campusplug/app.env", Path.home() / ".config/campusplug/store-sync.env"):
        e.update(core.load_env(f))
    for k in ("CAMPUSPLUG_SUPABASE_URL", "CAMPUSPLUG_SUPABASE_PUBLISHABLE", "STORE_SYNC_TOKEN"):
        if os.environ.get(k):
            e[k] = os.environ[k]
    missing = [k for k in ("CAMPUSPLUG_SUPABASE_URL", "CAMPUSPLUG_SUPABASE_PUBLISHABLE", "STORE_SYNC_TOKEN") if not e.get(k)]
    if missing:
        raise SystemExit(f"missing {missing}")
    return e


def rpc(e: dict, name: str, payload: dict):
    url = e["CAMPUSPLUG_SUPABASE_URL"].rstrip("/") + f"/rest/v1/rpc/{name}"
    key = e["CAMPUSPLUG_SUPABASE_PUBLISHABLE"]
    r = requests.post(url, headers={"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                      json={"p_token": e["STORE_SYNC_TOKEN"], **payload}, timeout=180)
    if r.status_code >= 300:
        raise RuntimeError(f"{name} {r.status_code}: {r.text[:400]}")
    return r.json()


# --------------------------------------------------------------------------- state

def load_state() -> dict:
    if STATE.exists():
        return json.loads(STATE.read_text())
    return {}


def save_state(st: dict):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(st, indent=1, default=str))


def dget(s: str | None) -> dt.date | None:
    return dt.date.fromisoformat(s) if s else None


# --------------------------------------------------------------------------- price list discovery

def list_date(url: str) -> dt.date | None:
    m = re.search(r"(20\d{6})[_\- ]*ARP[_\- ]*Price[_\- ]*list", url or "", re.I)
    return dt.datetime.strptime(m.group(1), "%Y%m%d").date() if m else None


def probe_cdn(since: dt.date, today: dt.date) -> str | None:
    """Newest existing YYYYMMDD_ARP_Price_list_*.xlsx after `since` (HEAD requests only)."""
    start = max(since + dt.timedelta(days=1), today - dt.timedelta(days=21))
    d = today
    while d >= start:
        month = d.strftime("%B")
        for camp in CAMPAIGNS:
            names = [f"{d:%Y%m%d}_ARP_Price_list_{camp}{month}_{d.year}.xlsx",
                     f"{d:%Y%m%d}_ARP_Price_list_{camp}{d.year}.xlsx"]
            if not camp:
                names += [f"{d:%Y%m%d}_-_ARP_Pricelist.xlsx", f"{d:%Y%m%d}_ARP_Pricelist.xlsx"]
            for name in names:
                try:
                    r = requests.head(f"{CDN}/{name}", timeout=15, headers=core.UA)
                except requests.RequestException:
                    continue
                if r.status_code == 200:
                    return f"{CDN}/{name}"
        d -= dt.timedelta(days=1)
    return None


def discover(st: dict, today: dt.date, probe: bool, force: bool = False) -> str | None:
    """Returns a NEWER price list URL than the current one, or None."""
    cur = st.get("pricelist_url")
    cur_d = list_date(cur) or dget(st.get("pricelist_date")) or dt.date(2000, 1, 1)
    cands = []
    f = STATE_DIR / "pricelist_url.txt"
    if f.exists() and f.read_text().strip():
        cands.append(f.read_text().strip())
    page = core.find_pricelist_url(None)
    if page:
        cands.append(page)
    if probe and (force or st.get("last_probe") != today.isoformat()):
        st["last_probe"] = today.isoformat()
        hit = probe_cdn(cur_d, today)
        if hit:
            cands.append(hit)
    for u in cands:
        if u.split("?")[0] != (cur or "").split("?")[0] and (list_date(u) or dt.date(2000, 1, 1)) >= cur_d:
            return u
    return None


def load_list(url: str, path: Path | None = None) -> bool:
    try:
        p = path or core.download(url)
        items, eff = core.parse_pricelist(p)
    except Exception as ex:
        log(f"price list {url} unusable: {ex}")
        return False
    if len(items) < 200:
        log(f"price list {url} has only {len(items)} SKUs, ignored")
        return False
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    XLSX.write_bytes(p.read_bytes())
    log(f"NEW price list: {url.split('/')[-1].split('?')[0]} ({len(items)} SKUs, {eff})")
    return True


# --------------------------------------------------------------------------- catalogue

def catalogue(force: bool = False) -> tuple[dict, dict]:
    if CACHE.exists() and not force:
        c = json.loads(CACHE.read_text())
        if dt.datetime.now().timestamp() - c.get("at", 0) < 5 * 3600:
            return c["cat"], c["ranks"]
    try:
        cat = core.fetch_catalogue()
        ranks = core.fetch_bestsellers()
        CACHE.write_text(json.dumps({"at": dt.datetime.now().timestamp(), "cat": cat, "ranks": ranks}))
        return cat, ranks
    except Exception as ex:
        if not CACHE.exists():
            raise
        log(f"Core catalogue fetch failed ({ex}); using cache")
        c = json.loads(CACHE.read_text())
        return c["cat"], c["ranks"]


# --------------------------------------------------------------------------- helpers

def feed_time(today: dt.date, hh=12, mm=30) -> str:
    t = dt.datetime.combine(today, dt.time(hh, mm), SAST)
    now = dt.datetime.now(SAST)
    return (max(t, now + dt.timedelta(minutes=2))).isoformat()


def rand(c: int) -> str:
    return f"R{c // 100:,}".replace(",", " ")


def ptype_of(p: dict) -> str:
    return p.get("product_type") or "Accessories"


def _poster(st: dict, handles: list[str]) -> tuple[str, dict] | None:
    for h in handles:
        for pid, pz in sorted(st.get("posters", {}).items(), key=lambda x: x[1].get("seen", ""), reverse=True):
            if pz.get("handle") == h and (STATE_DIR / pz["file"]).exists():
                return pid, pz
    return None


def poster_for(st: dict, handles: list[str]) -> str | None:
    """Public URL of the newest Drive poster for one of these products (Posters folder is link-shared)."""
    hit = _poster(st, handles)
    return drive.public_image_url(hit[0]) if hit else None


def poster_file(st: dict, handles: list[str]) -> str | None:
    hit = _poster(st, handles)
    return hit[1]["file"] if hit else None


# --------------------------------------------------------------------------- Drive inbox (Mon + Thu)

def drive_inbox(dry: bool) -> dict:
    """Reads the owner's Drive folder: newest price list, discount sheets, new posters."""
    st = load_state()
    out = {"notes": [], "alerts": [], "posters": []}
    try:
        lists = [f for f in drive.files("pricelists") if drive.is_sheet(f)]
        discs = drive.files("discounts")
        posters = drive.files("posters")
    except drive.DriveOff as ex:
        log(f"Drive inbox off: {ex}")
        out["alerts"].append(f"Drive inbox not connected: {ex}")
        return out
    log(f"Drive: {len(lists)} price lists, {len(discs)} discount files, {len(posters)} posters")
    tmp = STATE_DIR / "drive"
    # price list: the newest sheet in 1 - Price lists (or a full ARP list dropped in Discounts)
    cands = lists + [f for f in discs if drive.is_sheet(f)]
    cands.sort(key=lambda f: f["modifiedTime"], reverse=True)
    for f in cands:
        if drive.sig(f) == st.get("drive_pricelist"):
            break
        path = drive.download(f, tmp / f"list-{f['id']}.xlsx")
        try:
            n = len(core.parse_pricelist(path)[0])
        except Exception:
            n = 0
        if n >= 200:
            name = f["name"] if f["name"].lower().endswith(".xlsx") else f["name"] + ".xlsx"
            out["pricelist"] = (name, path, dt.date.fromisoformat(f["modifiedTime"][:10]))
            out["pricelist_sig"] = drive.sig(f)
            break
        if f in lists:
            out["alerts"].append(f"'{f['name']}' in 1 - Price lists is not a Core ARP price list ({n} SKUs read).")
            out["pricelist_sig"] = None
    # discounts: re-read when any discount file changed (all files merged; newest wins per SKU)
    dsig = ",".join(sorted(drive.sig(f) for f in discs))
    if dsig != st.get("drive_disc_sig"):
        base = out["pricelist"][1] if out.get("pricelist") else XLSX
        rrp = {i["sku"]: i["rrp_incl"] for i in core.parse_pricelist(base)[0]} if base.exists() else {}
        merged = {}
        for f in sorted(discs, key=lambda f: f["modifiedTime"]):
            if not drive.is_sheet(f):
                out["alerts"].append(f"Discount file '{f['name']}' is a {f['mimeType']}: I can only read "
                                     f".xlsx/.csv/Google Sheets. Ask Claude (plug-store-owner skill) to load it.")
                continue
            if out.get("pricelist_sig") == drive.sig(f):
                continue   # it is the price list itself
            path = drive.download(f, tmp / f"disc-{f['id']}.xlsx")
            try:
                found, note = drive.parse_discounts(path, rrp, Path(f["name"]).stem)
            except Exception as ex:
                found, note = {}, f"{f['name']}: unreadable ({ex})"
            merged.update(found)
            out["notes" if found else "alerts"].append("Discounts " + note)
        st["discounts"] = merged
        st["drive_disc_sig"] = dsig
    # posters: download new ones and attach them to a product by file name
    st.setdefault("posters", {})
    rows = None
    for f in posters:
        if f["mimeType"] not in drive.IMAGE_EXT or f["id"] in st["posters"]:
            continue
        if rows is None:
            rows = rpc(env(), "store_sync_state", {})
        rel = f"posters/{f['id']}{drive.IMAGE_EXT[f['mimeType']]}"
        drive.download(f, STATE_DIR / rel)
        st["posters"][f["id"]] = {"file": rel, "name": f["name"], "handle": drive.match_poster(f["name"], rows),
                                  "seen": dt.date.today().isoformat()}
        out["posters"].append(f["id"])
    out["patch"] = {k: st[k] for k in ("discounts", "drive_disc_sig", "posters") if k in st}
    return out


# --------------------------------------------------------------------------- main job

def run(mode: str, dry: bool, force_build: bool, inbox: dict | None = None):
    """inbox (Drive mode): {"pricelist": (name, path, date) | None, "notes": [...], "posters": [...]}"""
    today = dt.datetime.now(SAST).date()
    st = load_state()
    st.setdefault("listed_since", {})
    st.setdefault("deals", {})
    st.setdefault("deal_history", {})
    alerts, changes = [], []
    e = env()
    inbox = inbox or {}
    st.update(inbox.get("patch", {}))
    changes += inbox.get("notes", [])
    alerts += inbox.get("alerts", [])

    # 1. price list (Drive inbox first, then Core's page / CDN)
    new_list = False
    if inbox.get("pricelist"):
        name, path, fdate = inbox["pricelist"]
        if load_list(f"drive:{name}", path):
            st["pricelist_url"] = f"drive:{name}"
            st["pricelist_date"] = (list_date(name) or fdate).isoformat()
            st["pricelist_seen"] = today.isoformat()
            st["drive_pricelist"] = inbox["pricelist_sig"]
            new_list = True
            changes.append(f"New price list from Drive: {name}")
        else:
            alerts.append(f"Drive price list '{name}' could not be read as a Core ARP list (needs 200+ SKUs with "
                          f"SKU / name / status / wholesale excl. / RRP incl. columns). Store left on the previous list.")
            st["drive_pricelist"] = inbox["pricelist_sig"]
    new_url = discover(st, today, probe=(mode == "sync"), force=force_build) if mode == "sync" and not new_list else None
    if new_url and load_list(new_url):
        st["pricelist_url"] = new_url
        st["pricelist_date"] = (list_date(new_url) or today).isoformat()
        st["pricelist_seen"] = today.isoformat()
        new_list = True
        changes.append(f"New Core price list: {new_url.split('/')[-1].split('?')[0]}")
        (STATE_DIR / "pricelist_url.txt").unlink(missing_ok=True)
    if not XLSX.exists():
        raise SystemExit("no price list in state/ yet: put a link in state/pricelist_url.txt")
    items, effective = core.parse_pricelist(XLSX)
    promo_start, promo_end, promo_name = core.promo_window(XLSX)
    # Core discounts dropped in Drive: promo RRP replaces the RRP while the discount runs
    disc_live = []
    for it in items:
        d = st.get("discounts", {}).get(it["sku"])
        if not d:
            continue
        start, end = dget(d.get("start") or None), dget(d.get("end") or None)
        if (start and today < start) or (end and today > end):
            continue
        if d["promo_rrp"] < it["rrp_incl"]:
            it["regular_rrp"] = it["rrp_incl"]
            it["rrp_incl"], it["promo"], it["_drive_promo"] = d["promo_rrp"], True, True
            disc_live.append(it["sku"])
    if disc_live:
        log(f"Drive discounts live on {len(disc_live)} SKUs")
    disc_sig = ",".join(sorted(disc_live))
    if disc_sig != st.get("disc_sig"):
        force_build = force_build or bool(st.get("disc_sig") is not None or disc_live)
        st["disc_sig"] = disc_sig
    # markup change: rebuild, end running deals (their was-price must be a price really charged), restart the 7-day clock
    if st.get("markup_sig") != MARKUP_SIG:
        if st.get("markup_sig"):
            changes.append(f"Markup changed to {MARKUP['regular']} (deal {DEAL_MARKUP:g} %): prices rebuilt, running deals ended")
            st["markup_since"] = today.isoformat()
            st["end_deals_now"] = True
        else:
            st["markup_since"] = today.isoformat()
            st["end_deals_now"] = True
            changes.append(f"Markup set per category {MARKUP['regular']}, Plug Deals at {DEAL_MARKUP:g} % "
                           f"(range {MARKUP['min']}-{MARKUP['max']} %): prices rebuilt, running deals ended")
        st["markup_sig"] = MARKUP_SIG
        force_build = True
    by_sku = {i["sku"]: i for i in items}
    cat, ranks = catalogue(force=(mode == "sync"))

    # 2. products (rebuild on a new list, every Monday, or when forced)
    rows = rpc(e, "store_sync_state", {})
    active_core = [r for r in rows if r["status"] == "active"]
    build_due = new_list or force_build or not active_core or (
        today.weekday() == 0 and st.get("last_build") != today.isoformat() and mode == "sync")
    prev = {}
    snaps = sorted(SNAPS.glob("*.json")) if SNAPS.exists() else []
    if snaps:
        prev = json.loads(snaps[-1].read_text()).get("sell_cents", {})
    if build_due:
        products, report = core.build(items, cat, ranks, regular_markup, TOP, prev, promo_end, promo_name)
        log(f"build: {len(products)} products")
        old_handles = {r["handle"] for r in active_core}
        new_handles = [p["handle"] for p in products if p["handle"] not in old_handles]
        if not dry:
            res = rpc(e, "store_sync_import", {"p_actor": "store-sync", "p_products": [
                {**{k: v for k, v in p.items() if not k.startswith("_")},
                 "variants": [{k: v for k, v in var.items() if not k.startswith("_")} for var in p["variants"]]}
                for p in products], "p_status": "active"})
            if res.get("errors"):
                alerts.append(f"import errors: {res['errors'][:3]}")
            rpc(e, "store_sync_apply", {"p_actor": "store-sync", "p_payload": {
                "products": [{"handle": p["handle"], "sort": p["_sort"], "is_featured": p["_sort"] <= FEATURED,
                              "status": "active"} for p in products],
                "archive_core_except": [p["handle"] for p in products],
                "collections": [{"handle": "apple", "sort": 1}, {"handle": "plug-deals", "title": "Plug Deals", "sort": 2},
                                {"handle": "phones", "sort": 10}, {"handle": "laptops-tablets", "sort": 12},
                                {"handle": "audio", "sort": 20}, {"handle": "wearables", "sort": 22},
                                {"handle": "accessories", "sort": 50}]}})
            SNAPS.mkdir(parents=True, exist_ok=True)
            (SNAPS / f"{today}.json").write_text(json.dumps({"pricelist_url": st.get("pricelist_url"), "effective": effective,
                "sell_cents": {i["sku"]: core.sell_cents(i["rrp_incl"], regular_markup(item_type(i))) for i in items}}))
        st["last_build"] = today.isoformat()
        for h in new_handles:
            st["listed_since"][h] = today.isoformat()
        if new_handles:
            changes.append(f"{len(new_handles)} products added: " + ", ".join(new_handles[:8]))
        # "just landed": newest NEW-status product among the additions, one post
        fresh = [p for p in products if p["handle"] in new_handles and "new" in p["tags"]]
        if fresh and not dry:
            p = fresh[0]
            lo = min(v["price_cents"] for v in p["variants"])
            social.queue(st, f"landed-{p['handle']}", feed_time(today, 12, 30),
                         poster_file(st, [p["handle"]]) or (p["images"] or [None])[0],
                         f"Just landed in the Plug Store: {p['title']} 🍎\n\nFrom {rand(lo)}. Official South African stock "
                         f"from Core, Apple's authorised distributor, with Apple's 1-year warranty.\n\n"
                         f"Campus Plug app → Market → Plug Store. Free app: campusplug.club")
            rpc(e, "store_sync_apply", {"p_actor": "store-sync", "p_payload": {"feed_posts": [{
                "dedupe_key": f"landed-{p['handle']}", "post_at": feed_time(today, 9, 30), "product_handle": p["handle"],
                "image_url": (p["images"] or [None])[0],
                "content": f"Just landed in the Plug Store: {p['title']} 🍎\n\nFrom {rand(lo)}. Official South African "
                           f"stock from Core, Apple's authorised distributor, with Apple's 1-year warranty.\n\nMarket → Plug Store."}]}})
        rows = rpc(e, "store_sync_state", {}) if not dry else rows
    for r in rows:
        st["listed_since"].setdefault(r["handle"], today.isoformat())

    # 3. guards: Core availability, promo expiry, margin
    drift = 0
    updates: dict[str, dict] = {}
    for r in rows:
        if r["status"] != "active":
            continue
        for v in r["variants"]:
            sku = (v.get("sku") or "").upper()
            it, c = by_sku.get(sku), cat.get(sku, {})
            want, why = True, ""
            if not it:
                want, why = False, "not on Core list"
            elif it["status"] == "EOL":
                want, why = False, "EOL"
            elif c and not c.get("available", True):
                want, why = False, "out of stock at Core"
            elif it["promo"] and not it.get("_drive_promo") and promo_end and today > promo_end:
                want, why = False, f"{promo_name} promo ended {promo_end}"
            if it and c.get("price"):
                core_cost = c["price"] * 100
                if abs(c["price"] - it["wholesale_excl"] * 1.15) > 0.02 * it["wholesale_excl"] * 1.15:
                    drift += 1
                if core_cost * (1 + MIN_MARGIN) > v["price_cents"]:
                    want, why = False, f"Core cost R{c['price']:,.0f} leaves < {MIN_MARGIN:.0%} margin"
            if want != v["is_active"]:
                updates.setdefault(r["handle"], {"handle": r["handle"], "variants": []})["variants"].append(
                    {"sku": v["sku"], "is_active": want})
                changes.append(f"{'show' if want else 'hide'} {r['title']} / {v['sku']} {why}")
    if promo_end and today > promo_end and not new_list and st.get("promo_alert") != str(promo_end):
        alerts.append(f"Core's {promo_name} promo ended {promo_end} and no newer price list has been found. "
                      f"Promo SKUs are hidden. Put the new list link in store-sync/state/pricelist_url.txt "
                      f"(core.co.za/pages/arp-arp-price-list-page → Download) or ask Claude to fetch it.")
        st["promo_alert"] = str(promo_end)
    if drift >= 10 and st.get("drift_alert") != today.isoformat():
        alerts.append(f"Core's live wholesale prices differ from the price list on {drift} SKUs: a new list is "
                      f"probably out. Margin guard is on. Send the new Download link.")
        st["drift_alert"] = today.isoformat()

    # 4. Plug Deals (deal markup, was-price = regular price) driven by the season
    season = season_for(today)
    deals = st["deals"]
    row_by = {r["handle"]: r for r in rows}

    def var_prices(r, deal: bool):
        out = []
        for v in r["variants"]:
            it = by_sku.get((v.get("sku") or "").upper())
            if it:
                reg = core.sell_cents(it["rrp_incl"], regular_markup(ptype_of(r)))
                if deal:
                    dp = core.sell_cents(it["rrp_incl"], DEAL_MARKUP)
                    if dp >= reg:
                        continue
                    out.append({"sku": v["sku"], "price_cents": dp, "compare_at_cents": reg})
                else:
                    out.append({"sku": v["sku"], "price_cents": reg, "compare_at_cents": None})
        return out

    ended = []
    for h, d in list(deals.items()):
        r = row_by.get(h)
        if today > dget(d["end"]) or not r or r["status"] != "active" or st.get("end_deals_now"):
            ended.append(h)
            st["deal_history"][h] = today.isoformat()
            del deals[h]
            if r:
                u = updates.setdefault(h, {"handle": h, "variants": []})
                u["variants"] = merge_variants(u["variants"], var_prices(r, False))
                u["remove_tags"] = ["plug-deal"]
    if ended:
        changes.append("Plug Deals ended: " + ", ".join(ended))
        if not st.get("end_deals_now"):
            st["last_round_end"] = today.isoformat()
    st.pop("end_deals_now", None)

    started = []
    gap_ok = (today - (dget(st.get("last_round_end")) or dt.date(2000, 1, 1))).days >= season["gap_days"]
    if not deals and gap_ok:
        rnd = random.Random(today.toordinal())
        cands = []
        for r in rows:
            if r["status"] != "active" or not any(v["is_active"] for v in r["variants"]):
                continue
            listed = max(dget(st["listed_since"].get(r["handle"])) or today, dget(st.get("markup_since")) or dt.date(2000, 1, 1))
            last = dget(st["deal_history"].get(r["handle"]))
            if (today - listed).days < DEAL_MIN_LISTED_DAYS or (last and (today - last).days < DEAL_COOLDOWN_DAYS):
                continue
            if not var_prices(r, True):
                continue
            w = season["focus"].get(ptype_of(r), 0.6) / math.log((r.get("sort") or 50) + 2)
            if "core-promo" in (r.get("tags") or []):
                w *= 0.6
            cands.append((w * rnd.uniform(0.8, 1.2), r))
        cands.sort(key=lambda x: -x[0])
        per_type: dict[str, int] = {}
        for _, r in cands:
            if len(started) >= season["slots"]:
                break
            t = ptype_of(r)
            if per_type.get(t, 0) >= (1 if season["slots"] <= 5 else 2):
                continue
            per_type[t] = per_type.get(t, 0) + 1
            started.append(r)
        end = today + dt.timedelta(days=season["deal_days"] - 1)
        for r in started:
            deals[r["handle"]] = {"start": today.isoformat(), "end": end.isoformat(), "season": season["name"]}
        if started:
            changes.append(f"Plug Deals started ({season['theme']}, until {end}): " + ", ".join(r["title"] for r in started))
    # (re)apply deal prices to every live deal: a rebuild resets prices to regular
    for h in deals:
        r = row_by.get(h)
        if r:
            u = updates.setdefault(h, {"handle": h, "variants": []})
            u["variants"] = merge_variants(u["variants"], var_prices(r, True))
            u["add_tags"] = ["plug-deal"]

    feed = []
    if started:
        end = dget(deals[started[0]["handle"]]["end"])
        lines = []
        for r in started:
            vp = var_prices(r, True)
            lo = min(vp, key=lambda x: x["price_cents"])
            lines.append(f"• {r['title']}: {rand(lo['price_cents'])} (was {rand(lo['compare_at_cents'])})")
        kick = ""
        if st.get("season_seen") != season["name"]:
            kick = season["kickoff"] + "\n\n"
        cover = poster_for(st, [r["handle"] for r in started]) or (started[0].get("images") or [None])[0]
        social.queue(st, f"deals-{today}", feed_time(today, 17, 30), poster_file(st, [r["handle"] for r in started]) or
                     (started[0].get("images") or [None])[0],
                     f"🔥 New Plug Deals on Apple, until {end.day} {end:%b}:\n\n" + "\n".join(lines) +
                     "\n\nOfficial South African stock from Core, Apple's authorised distributor, with Apple's 1-year "
                     "warranty. Shop in the Campus Plug app → Market → Plug Store → Plug Deals. Free app: campusplug.club")
        feed.append({"dedupe_key": f"deals-{today}", "post_at": feed_time(today, 17, 30), "product_handle": "plug-deals",
                     "image_url": cover,
                     "content": f"{kick}🔥 New Plug Deals, until {end.day} {end:%b}:\n\n" + "\n".join(lines) +
                                "\n\nOfficial SA Apple stock with Apple warranty. Free courier over R1 500. "
                                "Market → Plug Store → Plug Deals."})
    elif st.get("season_seen") != season["name"] and mode == "sync":
        feed.append({"dedupe_key": f"season-{season['name']}-{today.year}", "post_at": feed_time(today),
                     "product_handle": "apple", "content": season["kickoff"] + "\n\nMarket → Plug Store.",
                     "image_url": None})
    st["season_seen"] = season["name"]

    # Drive posters: one feed + social post per new poster (max 2 a day), with the product's live price
    for pid in inbox.get("posters", [])[:2]:
        pz = st["posters"][pid]
        r = row_by.get(pz.get("handle") or "")
        if r and r["status"] == "active":
            vp = var_prices(r, r["handle"] in deals) or var_prices(r, False)
            lo = min(vp, key=lambda x: x["price_cents"])
            was = f" (was {rand(lo['compare_at_cents'])})" if lo.get("compare_at_cents") else ""
            text = (f"{r['title']} 🍎 now in the Plug Store from {rand(lo['price_cents'])}{was}.\n\nOfficial South African "
                    f"stock from Core, Apple's authorised distributor, with Apple's 1-year warranty.")
        else:
            text = ("Apple in the Plug Store 🍎 iPhone, MacBook, iPad, AirPods and more: official South African stock "
                    "from Core, Apple's authorised distributor, with Apple's 1-year warranty.")
        slot = feed_time(today, 12, 30) if not feed else feed_time(today, 15, 0)
        feed.append({"dedupe_key": f"poster-{pid}", "post_at": slot, "product_handle": (r or {}).get("handle") or "apple",
                     "image_url": drive.public_image_url(pid) or ((r or {}).get("images") or [None])[0], "content": text + "\n\nMarket → Plug Store."})
        social.queue(st, f"poster-{pid}", slot, pz["file"], text + "\n\nCampus Plug app → Market → Plug Store. "
                     "Free app: campusplug.club")
        changes.append(f"Poster '{pz['name']}' → feed + socials ({(r or {}).get('title') or 'general Apple post'})")

    # 5. front card (laptop / phone / tablet), weekly or after a rebuild or when a slot product is hidden
    hero_payload = []
    hero_handles = st.get("hero", [])
    hero_broken = any(h not in row_by or row_by[h]["status"] != "active" for h in hero_handles)
    if mode == "sync" and (build_due or hero_broken or not hero_handles or today.weekday() == 0):
        winners = hero.pick(rows, log=log)
        if len(winners) == 3:
            win = {w["handle"] for w in winners}
            for i, w in enumerate(winners, 1):
                hero_payload.append({"handle": w["handle"], "sort": i, "is_featured": True,
                                     "images": [w["url"]] + [u for u in w["images"] if u != w["url"]]})
            for r in rows:
                if r.get("is_featured") and r["handle"] not in win and (r.get("sort") or 0) <= 3:
                    hero_payload.append({"handle": r["handle"], "sort": (r.get("sort") or 0) + 3})
            st["hero"] = [w["handle"] for w in winners]

    # 6. write
    payload = {"products": list(updates.values()) + hero_payload,
               "collection_members": {"plug-deals": sorted(deals)},
               "collections": [{"handle": "plug-deals", "title": "Plug Deals", "sort": 2, "is_active": bool(deals)}],
               "feed_posts": feed}
    log(f"season {season['name']} slots {season['slots']} | deals live {len(deals)} | updates {len(updates)} | "
        f"hero {len(hero_payload)} | feed {len(feed)} | drift {drift}")
    for c in changes:
        log("  " + c)
    for a in alerts:
        log("  ALERT " + a)
    if dry:
        log("dry run: nothing written")
        print(json.dumps(payload, indent=1, default=str)[:4000])
        return
    res = rpc(e, "store_sync_apply", {"p_actor": "store-sync", "p_payload": payload})
    log(f"applied {res}")
    st["last_run"] = dt.datetime.now(SAST).isoformat(timespec="seconds")
    save_state(st)
    if alerts or (changes and mode == "sync"):
        mail(season, deals, changes, alerts)


def merge_variants(a: list[dict], b: list[dict]) -> list[dict]:
    m = {x["sku"]: dict(x) for x in a}
    for x in b:
        m.setdefault(x["sku"], {}).update(x)
    return list(m.values())


def mail(season, deals, changes, alerts):
    to = os.environ.get("STORE_SYNC_RECIPIENTS") or os.environ.get("STATS_RECIPIENTS") or ""
    to = [a.strip() for a in to.split(",") if a.strip()]
    if not to:
        log("no recipients set; mail skipped")
        return
    sys.path.insert(0, str(Path.home() / "claude-code/qconnec/qconnec-mail"))
    try:
        import cron_sender
    except ImportError:
        log("mailer missing; mail skipped")
        return
    msg = EmailMessage()
    msg["Subject"] = ("⚠️ " if alerts else "") + f"Plug Store × Core sync: {len(changes)} changes, {len(deals)} Plug Deals live"
    msg["From"] = "Campus Plug Store Sync <campusplug.qconnec@gmail.com>"
    msg["To"] = ", ".join(to)
    body = [f"Season: {season['theme']} ({season['slots']} deal slots, {season['deal_days']}-day rounds, "
            f"{season['gap_days']}-day rest{', payday boost' if season.get('payday') else ''})", ""]
    if alerts:
        body += ["ACTION NEEDED"] + [f"- {a}" for a in alerts] + [""]
    body += ["Changes"] + [f"- {c}" for c in changes[:60]]
    body += ["", f"Markup on Core RRP incl. VAT: {MARKUP['regular']} (range {MARKUP['min']}-{MARKUP['max']} %)",
             f"Live Plug Deals ({DEAL_MARKUP:g} % markup, was-price = the regular price)"]
    body += [f"- {h} until {d['end']}" for h, d in sorted(deals.items())]
    msg.set_content("\n".join(body))
    try:
        cron_sender.send(msg, log=log)
        log("mail sent")
    except Exception as ex:
        log(f"mail failed: {ex}")


def status():
    st = load_state()
    print(json.dumps({k: st.get(k) for k in ("pricelist_url", "last_build", "last_run", "season_seen", "hero", "deals",
                                             "last_round_end")}, indent=1, default=str))
    print("season today:", season_for(dt.datetime.now(SAST).date()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["sync", "check", "status", "drive", "social"])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force-build", action="store_true")
    a = ap.parse_args()
    if a.mode == "status":
        return status()
    if (STATE_DIR / "PAUSE").exists():
        log("PAUSE file present: skipped")
        return
    try:
        if a.mode == "social":
            st = load_state()
            fails = social.post_due(st, STATE_DIR, log, a.dry_run)
            if not a.dry_run:
                save_state(st)
            if fails:
                raise SystemExit(1)
            return
        if a.mode == "drive":
            inbox = drive_inbox(a.dry_run)
            try:
                run("sync", a.dry_run, a.force_build or bool(inbox.get("pricelist")), inbox)
            finally:
                import shutil
                shutil.rmtree(STATE_DIR / "drive", ignore_errors=True)
            return
        run(a.mode, a.dry_run, a.force_build)
    except Exception:
        log("FAILED\n" + traceback.format_exc())
        raise
    finally:
        LOGS.mkdir(exist_ok=True)
        with (LOGS / "store-sync.log").open("a") as f:
            f.write("\n".join(LOG_LINES) + "\n")


if __name__ == "__main__":
    main()
