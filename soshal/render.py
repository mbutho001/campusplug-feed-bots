"""So-Shal campaign cards, drawn with Pillow (no browser, no network: runs the same on the CI runner).

Brand: night #120B2E, violet #7C3AED, lilac #C4B5FD, white; Fredoka Bold headings, Inter body;
Shally the speech-bubble mascot. Three layouts:

    text    big headline, a line of body copy, Shally, CTA bar
    screen  headline + a real app screen in a phone frame, CTA bar
    chat    a dead group chat (the "group chat graveyard" joke), punchline, CTA bar

Sizes: square 1080x1080 (X, WhatsApp, Facebook), portrait 1080x1350 (Instagram, Threads),
story 1080x1920 (Instagram Story; text kept clear of the top/bottom 250px UI zones).
No emoji in the art: the runner has no colour emoji font.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
NIGHT, VIOLET, LILAC, WHITE, SOFT = "#120B2E", "#7C3AED", "#C4B5FD", "#FFFFFF", "#9D93C7"
SIZES = {"square": (1080, 1080), "portrait": (1080, 1350), "story": (1080, 1920)}
CTA = "so-shal.vercel.app/get"


def font(kind, size):
    name = {"head": "Fredoka-Bold.ttf", "bold": "Inter-700.ttf", "body": "Inter-500.ttf"}[kind]
    return ImageFont.truetype(str(ASSETS / "fonts" / name), size)


def wrap(draw, text, fnt, width):
    lines = []
    for para in text.split("\n"):
        words, line = para.split(), ""
        for w in words:
            trial = f"{line} {w}".strip()
            if draw.textlength(trial, font=fnt) <= width:
                line = trial
            else:
                if line:
                    lines.append(line)
                line = w
        lines.append(line)
    return lines


def fit(draw, text, kind, width, max_lines, start, low=40):
    """Largest font size (down to `low`) at which text fits in max_lines."""
    size = start
    while size > low:
        f = font(kind, size)
        lines = wrap(draw, text, f, width)
        if len(lines) <= max_lines:
            return f, lines
        size -= 4
    f = font(kind, low)
    return f, wrap(draw, text, f, width)


def background(w, h):
    img = Image.new("RGB", (w, h), NIGHT)
    glow = Image.new("RGB", (w, h), NIGHT)
    d = ImageDraw.Draw(glow)
    d.ellipse((int(w * .45), int(-h * .25), int(w * 1.35), int(h * .55)), fill="#3B1D8F")
    d.ellipse((int(-w * .4), int(h * .6), int(w * .45), int(h * 1.3)), fill="#2A1466")
    img = Image.blend(img, glow.filter(ImageFilter.GaussianBlur(160)), .85)
    # faint dots, like the app's night sky
    d = ImageDraw.Draw(img)
    for i in range(70):
        x, y = (i * 397) % w, (i * 677) % h
        d.ellipse((x, y, x + 3, y + 3), fill="#3A2F66")
    return img


def mascot(size):
    m = Image.open(ASSETS / "mascot.png").convert("RGBA")
    return m.resize((size, size), Image.LANCZOS)


def kicker(d, x, y, text):
    f = font("bold", 30)
    tw = d.textlength(text.upper(), font=f)
    d.rounded_rectangle((x, y, x + tw + 44, y + 58), 29, fill=VIOLET)
    d.text((x + 22, y + 11), text.upper(), font=f, fill=WHITE)
    return y + 58


def cta_bar(img, d, w, h, line="Be the connector.", lift=0):
    y = h - 130 - lift
    d.rounded_rectangle((60, y, w - 60, y + 86), 43, fill=WHITE)
    fb = font("head", 40)
    d.text((100, y + 20), line, font=fb, fill=NIGHT)
    fs = font("bold", 30)
    tw = d.textlength(CTA, font=fs)
    d.text((w - 100 - tw, y + 27), CTA, font=fs, fill=VIOLET)
    m = mascot(64)
    img.paste(m, (w - 100 - int(tw) - 84, y + 11), m)


def text_card(head, body="", kick="", size="square", out=None):
    w, h = SIZES[size]
    img = background(w, h)
    d = ImageDraw.Draw(img)
    tall = size != "square"
    y = 300 if size == "story" else 90
    if kick:
        y = kicker(d, 72, y, kick) + 40
    fh, lines = fit(d, head, "head", w - 144, 5 if tall else 4, 118)
    lh = int(fh.size * 1.08)
    for ln in lines:
        d.text((72, y), ln, font=fh, fill=WHITE)
        y += lh
    if body:
        y += 30
        fb, blines = fit(d, body, "body", w - 144 - (0 if tall else 260), 5, 44, 32)
        for ln in blines:
            d.text((72, y), ln, font=fb, fill=LILAC)
            y += int(fb.size * 1.35)
    m = mascot(300 if tall else 250)
    img.paste(m, (w - m.width - 50, h - m.height - (420 if size == "story" else 170)), m)
    cta_bar(img, d, w, h, lift=280 if size == "story" else 0)
    img.save(out)
    return out


def phone(screen, height):
    s = Image.open(screen).convert("RGB")
    sw = int(s.width * height / s.height)
    s = s.resize((sw, height), Image.LANCZOS)
    pad = 16
    frame = Image.new("RGBA", (sw + 2 * pad, height + 2 * pad), (0, 0, 0, 0))
    fd = ImageDraw.Draw(frame)
    fd.rounded_rectangle((0, 0, frame.width - 1, frame.height - 1), 64, fill="#05030F", outline="#4C3A8F", width=4)
    mask = Image.new("L", s.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, sw - 1, height - 1), 50, fill=255)
    frame.paste(s, (pad, pad), mask)
    return frame


def screen_card(head, screen, body="", kick="", size="portrait", out=None):
    w, h = SIZES[size]
    img = background(w, h)
    d = ImageDraw.Draw(img)
    tall = size != "square"
    y = 280 if size == "story" else 80
    if kick:
        y = kicker(d, 72, y, kick) + 34
    text_w = w - 144 if tall else 520
    fh, lines = fit(d, head, "head", text_w, 3 if tall else 5, 92, 48)
    for ln in lines:
        d.text((72, y), ln, font=fh, fill=WHITE)
        y += int(fh.size * 1.08)
    if body:
        y += 18
        fb, blines = fit(d, body, "body", text_w, 3 if tall else 6, 38, 30)
        for ln in blines:
            d.text((72, y), ln, font=fb, fill=LILAC)
            y += int(fb.size * 1.35)
    lift = 280 if size == "story" else 0
    if tall:
        ph = phone(ASSETS / "screens" / screen, h - y - 230 - lift)
        img.paste(ph, ((w - ph.width) // 2, y + 40), ph)
    else:
        ph = phone(ASSETS / "screens" / screen, h - 230)
        img.paste(ph, (w - ph.width - 70, 60), ph)
    cta_bar(img, d, w, h, lift=lift)
    img.save(out)
    return out


def chat_card(messages, punch, size="square", out=None):
    """messages: list of (who, text); who '' = system line."""
    w, h = SIZES[size]
    img = background(w, h)
    d = ImageDraw.Draw(img)
    top = 280 if size == "story" else 60
    lift = 280 if size == "story" else 0
    d.rounded_rectangle((60, top, w - 60, top + 90), 30, fill="#1E1446")
    d.text((100, top + 22), "Weekend plans", font=font("head", 44), fill=WHITE)
    d.text((w - 330, top + 32), "12 members", font=font("body", 30), fill=SOFT)
    y, fb, fs = top + 120, font("body", 32), font("bold", 24)
    for who, text in messages:
        if not who:
            tw = d.textlength(text, font=fs)
            d.text(((w - tw) / 2, y), text, font=fs, fill=SOFT)
            y += 44
            continue
        lines = wrap(d, text, fb, 640)
        bw = max(d.textlength(l, font=fb) for l in lines) + 60
        bh = 44 * len(lines) + 62
        d.rounded_rectangle((80, y, 80 + bw, y + bh), 34, fill="#2A1F5C")
        d.text((110, y + 14), who, font=fs, fill=LILAC)
        for i, l in enumerate(lines):
            d.text((110, y + 44 + 44 * i), l, font=fb, fill=WHITE)
        y += bh + 16
    fp, plines = fit(d, punch, "head", w - 144, 2, 64, 44)
    y = max(y + 10, h - 160 - lift - len(plines) * int(fp.size * 1.1))
    for ln in plines:
        d.text((72, y), ln, font=fp, fill=WHITE)
        y += int(fp.size * 1.1)
    cta_bar(img, d, w, h, "Make it happen.", lift=lift)
    img.save(out)
    return out


PHOTOS = ASSETS / "photos"


def _credit(name):
    import json
    try:
        return json.loads((PHOTOS / "CREDITS.json").read_text()).get(name, {}).get("credit_line", "")
    except Exception:
        return ""


def photo_card(head, photo, body="", kick="", size="portrait", out=None, focus=0.5):
    """Full-bleed South African photo, dark fade, headline + body bottom-left, CTA bar.
    photo = file stem in assets/photos; focus = horizontal crop centre (0 left .. 1 right)."""
    w, h = SIZES[size]
    src = Image.open(PHOTOS / f"{photo}.jpg").convert("RGB")
    s = max(w / src.width, h / src.height)
    src = src.resize((int(src.width * s) + 1, int(src.height * s) + 1), Image.LANCZOS)
    x0 = int((src.width - w) * focus)
    img = src.crop((x0, (src.height - h) // 2, x0 + w, (src.height - h) // 2 + h))
    # fade to night at the bottom (and a little at the top for the kicker)
    fade = Image.new("L", (1, h))
    for y in range(h):
        t = y / h
        a = 0 if t < .38 else int(235 * min(1, (t - .38) / .42))
        if t < .12:
            a = max(a, int(110 * (1 - t / .12)))
        fade.putpixel((0, y), a)
    night = Image.new("RGB", (w, h), NIGHT)
    img = Image.composite(night, img, fade.resize((w, h)))
    d = ImageDraw.Draw(img)
    lift = 280 if size == "story" else 0
    if kick:
        kicker(d, 72, 300 if size == "story" else 70, kick)
    fh, lines = fit(d, head, "head", w - 144, 3, 100 if size != "square" else 88)
    fb, blines = (fit(d, body, "body", w - 144, 3, 40, 30) if body else (None, []))
    lh = int(fh.size * 1.06)
    block = len(lines) * lh + (30 + len(blines) * int(fb.size * 1.35) if blines else 0)
    y = h - 130 - lift - 50 - block
    for ln in lines:
        d.text((72, y), ln, font=fh, fill=WHITE)
        y += lh
    if blines:
        y += 30
        for ln in blines:
            d.text((72, y), ln, font=fb, fill=LILAC)
            y += int(fb.size * 1.35)
    cta_bar(img, d, w, h, line="Your crew. Real plans.", lift=lift)
    c = _credit(photo)
    if c:
        fc = font("body", 20)
        d.text((w - 72 - d.textlength(c, font=fc), h - 34 - lift), c, font=fc, fill=SOFT)
    img.save(out)
    return out
