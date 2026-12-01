"""Google Drive inbox for the Plug Store: the owner drops Core's latest files into one folder.

    1 - Price lists          Core ARP price list (.xlsx or a Google Sheet). Newest file wins.
    2 - Discounts & promos   Core promo/discount sheets (.xlsx/.csv/Google Sheet): SKU + promo RRP (+ dates),
                             or a full ARP list with the promo in blue. PDFs/images are reported, not read.
    3 - Posters              campaign posters (.jpg/.png/.webp). Name them after the product
                             (e.g. "iphone 17 pro.jpg") so they attach to it; must not show prices.

Auth: drive.readonly refresh token (DRIVE_REFRESH_TOKEN) on the same Google OAuth client as YouTube
(YT_CLIENT_ID / YT_CLIENT_SECRET). Nothing is ever written to Drive.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import os
import re
from pathlib import Path

import openpyxl
import requests

ROOT = Path(__file__).resolve().parent
CFG = json.loads((ROOT / "drive.json").read_text())
API = "https://www.googleapis.com/drive/v3"
SHEET = "application/vnd.google-apps.spreadsheet"
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
IMAGE_EXT = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
MONTHS = {m.lower(): i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
     "November", "December"], 1)}
MONTHS.update({k[:3]: v for k, v in list(MONTHS.items())})


class DriveOff(RuntimeError):
    pass


_token = None


def token() -> str:
    global _token
    if _token:
        return _token
    need = {k: os.environ.get(k, "").strip() for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "DRIVE_REFRESH_TOKEN")}
    if not all(need.values()):
        raise DriveOff("DRIVE_REFRESH_TOKEN not set (run store-sync/drive_token.py)")
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": need["YT_CLIENT_ID"], "client_secret": need["YT_CLIENT_SECRET"],
        "refresh_token": need["DRIVE_REFRESH_TOKEN"], "grant_type": "refresh_token"}, timeout=30)
    if r.status_code >= 300:
        raise DriveOff(f"Google token refresh failed {r.status_code}: {r.text[:200]}")
    _token = r.json()["access_token"]
    return _token


def _get(url, **params):
    r = requests.get(url, params=params, headers={"Authorization": f"Bearer {token()}"}, timeout=120)
    if r.status_code >= 300:
        raise RuntimeError(f"Drive {url.split('/v3/')[-1][:60]} {r.status_code}: {r.text[:200]}")
    return r


def files(folder_key: str) -> list[dict]:
    """Files directly in one of the inbox folders, newest first."""
    q = f"'{CFG[folder_key]}' in parents and trashed=false and mimeType!='application/vnd.google-apps.folder'"
    r = _get(f"{API}/files", q=q, orderBy="modifiedTime desc", pageSize=100,
             fields="files(id,name,mimeType,modifiedTime,size)")
    return r.json().get("files", [])


def download(f: dict, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if f["mimeType"] == SHEET:
        r = _get(f"{API}/files/{f['id']}/export", mimeType=XLSX_MIME)
    else:
        r = _get(f"{API}/files/{f['id']}", alt="media")
    dest.write_bytes(r.content)
    return dest


def sig(f: dict) -> str:
    return f"{f['id']}@{f['modifiedTime']}"


def is_sheet(f: dict) -> bool:
    n = f["name"].lower()
    return f["mimeType"] in (SHEET, XLSX_MIME) or n.endswith((".xlsx", ".xlsm", ".csv"))


def public_image_url(file_id: str) -> str | None:
    """Public URL of a poster, or None unless the Posters folder is shared 'anyone with the link can view'."""
    url = f"https://lh3.googleusercontent.com/d/{file_id}=w1600"
    try:
        r = requests.get(url, timeout=20, stream=True)
        ok = r.status_code == 200 and r.headers.get("content-type", "").startswith("image/")
        r.close()
        return url if ok else None
    except requests.RequestException:
        return None


# --------------------------------------------------------------------------- discount sheets

SKU_H = re.compile(r"\b(sku|part\s*(no|number|#)?|article|product\s*code|item\s*code|material|code)\b", re.I)
PRICE_H = re.compile(r"(promo|special|discount|deal|offer|sale|black|festive|now)", re.I)
RRP_H = re.compile(r"(rrp|retail|incl)", re.I)
PCT_H = re.compile(r"(%|percent)", re.I)
END_H = re.compile(r"(end|valid\s*(to|until)|expir|until)", re.I)
START_H = re.compile(r"(start|valid\s*from|from)", re.I)
SKU_V = re.compile(r"^[A-Z0-9]{4,}[A-Z0-9/\-]*$")


def _date(v) -> dt.date | None:
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    if isinstance(v, str):
        m = re.search(r"(\d{4})-(\d{2})-(\d{2})", v)
        if m:
            return dt.date(*map(int, m.groups()))
        m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,})\s+(\d{4})", v)
        if m and m.group(2).lower()[:3] in MONTHS:
            return dt.date(int(m.group(3)), MONTHS[m.group(2).lower()[:3]], int(m.group(1)))
        m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", v)
        if m:
            return dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    return None


def _num(v) -> float | None:
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        t = re.sub(r"[^\d.,]", "", v).replace(",", "")
        try:
            return float(t) if t else None
        except ValueError:
            return None
    return None


def _rows(path: Path) -> list[list]:
    if path.suffix.lower() == ".csv":
        return [r for r in csv.reader(io.StringIO(path.read_text(errors="replace")))]
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    out = []
    for ws in wb.worksheets:
        out += [list(r) for r in ws.iter_rows(values_only=True)]
        out.append([])
    return out


def parse_discounts(path: Path, rrp_by_sku: dict[str, float], name: str) -> tuple[dict, str]:
    """-> ({SKU: {promo_rrp, start, end, name}}, note). Promo price must be the RRP incl. VAT
    (or a % off RRP); columns marked excl. VAT are wholesale and ignored."""
    rows = _rows(path)
    window = [None, None]
    for r in rows[:40]:
        for c in r:
            if isinstance(c, str) and re.search(r"valid|from|until|ends?", c, re.I):
                ds = re.findall(r"\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]{3,}\s+\d{4}", c)
                ds = [d for d in (_date(x) for x in ds) if d]
                if len(ds) >= 2:
                    window = [ds[0], ds[-1]]
                elif len(ds) == 1 and window[1] is None:
                    window[1] = ds[0]
    out, header, cols = {}, None, {}
    for r in rows:
        cells = [str(c).strip() if c is not None else "" for c in r]
        if not any(cells):
            header = None
            continue
        if header is None:
            sku_i = next((i for i, c in enumerate(cells) if SKU_H.search(c) and len(c) < 40), None)
            if sku_i is None:
                continue
            price_i = pct_i = end_i = start_i = None
            for i, c in enumerate(cells):
                if not c or i == sku_i:
                    continue
                if re.search(r"excl", c, re.I):
                    continue
                if PCT_H.search(c) and pct_i is None:
                    pct_i = i
                elif PRICE_H.search(c) and (price_i is None or RRP_H.search(c)):
                    price_i = i
                elif END_H.search(c) and end_i is None:
                    end_i = i
                elif START_H.search(c) and start_i is None:
                    start_i = i
            if price_i is None and pct_i is None:
                continue
            header, cols = cells, {"sku": sku_i, "price": price_i, "pct": pct_i, "end": end_i, "start": start_i}
            continue
        sku = cells[cols["sku"]].upper() if cols["sku"] < len(cells) else ""
        if not SKU_V.match(sku):
            continue
        rrp = rrp_by_sku.get(sku)
        promo = _num(r[cols["price"]]) if cols["price"] is not None and cols["price"] < len(r) else None
        if promo is None and cols["pct"] is not None and rrp:
            pct = _num(r[cols["pct"]])
            if pct is not None:
                pct = pct * 100 if pct < 1 else pct
                promo = round(rrp * (1 - pct / 100), 2)
        if not promo or promo <= 0:
            continue
        if rrp and not (0.4 * rrp <= promo < rrp):
            continue   # not a discount on the listed RRP (or an excl.-VAT cost): skip
        end = _date(r[cols["end"]]) if cols["end"] is not None and cols["end"] < len(r) else None
        start = _date(r[cols["start"]]) if cols["start"] is not None and cols["start"] < len(r) else None
        out[sku] = {"promo_rrp": promo, "start": str(start or window[0] or ""), "end": str(end or window[1] or ""),
                    "name": name, "known_sku": bool(rrp)}
    note = f"{name}: {len(out)} discounted SKUs" + (
        f" ({sum(1 for v in out.values() if not v['known_sku'])} not on the price list)" if out else
        " (no SKU + promo price columns found)")
    if out and not any(v["end"] for v in out.values()):
        note += "; NO end date found, treated as running until the next price list"
    return out, note


# --------------------------------------------------------------------------- posters

STOP = {"apple", "poster", "promo", "campaign", "core", "jpg", "png", "webp", "jpeg", "final", "copy", "the",
        "and", "with", "new", "deal", "deals", "black", "november", "festive", "img", "sa", "za"}


def tokens(s: str) -> set[str]:
    return {t for t in re.split(r"[^a-z0-9]+", s.lower()) if t and t not in STOP}


def match_poster(name: str, rows: list[dict]) -> str | None:
    """Best product handle for a poster file name (needs 2 shared words, or 1 for one-word products)."""
    want = tokens(Path(name).stem)
    best, score = None, 0.0
    for r in rows:
        if r.get("status") != "active":
            continue
        have = tokens(r["title"])
        hit = len(want & have)
        if not hit:
            continue
        s = hit / len(have) + hit
        if (hit >= 2 or len(have) == 1) and s > score:
            best, score = r["handle"], s
    return best
