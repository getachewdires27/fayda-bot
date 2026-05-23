
# -*- coding: utf-8 -*-
import os
import io
import re
import base64
import threading
import time
import qrcode
import barcode
import requests
import json
from datetime import datetime
from flask import Flask, request, jsonify, send_file, render_template_string, Response
from flask_cors import CORS
from PIL import Image, ImageDraw, ImageFont
from barcode.writer import ImageWriter
# rembg is optional — if not installed or missing onnxruntime, the bot still works fine
try:
    from rembg import remove as _rembg_remove, new_session as _rembg_new_session
    _REMBG_AVAILABLE = True
    # Pre-load the human segmentation model (best for portrait photos)
    try:
        _SESSION_HUMAN = _rembg_new_session("u2net_human_seg")
    except Exception:
        _SESSION_HUMAN = None
    try:
        _SESSION_U2NET = _rembg_new_session("u2net")
    except Exception:
        _SESSION_U2NET = None
except Exception:
    _REMBG_AVAILABLE = False
    _SESSION_HUMAN = None
    _SESSION_U2NET = None

from PIL import ImageEnhance, ImageFilter
import numpy as np

def _has_white_bg(img: Image.Image, threshold=230, ratio=0.22) -> bool:
    arr = np.array(img.convert("RGB"))
    h, w = arr.shape[:2]
    m = max(15, int(min(h, w) * 0.10))
    corners = [arr[:m,:m], arr[:m,-m:], arr[-m:,:m], arr[-m:,-m:]]
    light = total = 0
    for c in corners:
        light += int(np.sum(np.all(c > threshold, axis=2)))
        total += c.shape[0] * c.shape[1]
    return (light / total) >= ratio

def _has_dark_bg(img: Image.Image, threshold=55, ratio=0.25) -> bool:
    arr = np.array(img.convert("RGB"))
    h, w = arr.shape[:2]
    m = max(15, int(min(h, w) * 0.10))
    corners = [arr[:m,:m], arr[:m,-m:], arr[-m:,:m], arr[-m:,-m:]]
    dark = total = 0
    for c in corners:
        dark  += int(np.sum(np.all(c < threshold, axis=2)))
        total += c.shape[0] * c.shape[1]
    return (dark / total) >= ratio

def _smooth_alpha(img_rgba: Image.Image, radius: int = 1) -> Image.Image:
    r, g, b, a = img_rgba.split()
    a = a.filter(ImageFilter.GaussianBlur(radius=radius))
    return Image.merge("RGBA", (r, g, b, a))

def _clean_dark_residue(img_rgba: Image.Image, thresh: int = 35) -> Image.Image:
    arr = np.array(img_rgba).copy()
    r, g, b, a = arr[:,:,0], arr[:,:,1], arr[:,:,2], arr[:,:,3]
    mask = (r < thresh) & (g < thresh) & (b < thresh) & (a < 200)
    arr[mask, 3] = 0
    return Image.fromarray(arr, "RGBA")

def remove(img: Image.Image) -> Image.Image:
    """
    Smart background removal with human-segmentation model.
    Falls back gracefully if rembg is unavailable.
    """
    if not _REMBG_AVAILABLE:
        return img

    # Enhance input
    img = ImageEnhance.Sharpness(img.convert("RGB")).enhance(1.8)
    img = ImageEnhance.Contrast(img).enhance(1.1)

    white_bg = _has_white_bg(img)
    dark_bg  = _has_dark_bg(img)

    # Add padding so edges aren't clipped
    PAD = 50
    padded = Image.new("RGB", (img.width + PAD*2, img.height + PAD*2), (255, 255, 255))
    padded.paste(img, (PAD, PAD))

    session = _SESSION_HUMAN or _SESSION_U2NET

    try:
        if white_bg:
            result = _rembg_remove(
                padded, session=session,
                alpha_matting=True,
                alpha_matting_foreground_threshold=240,
                alpha_matting_background_threshold=10,
                alpha_matting_erode_size=10,
            )
        elif dark_bg:
            result = _rembg_remove(
                padded, session=session,
                alpha_matting=True,
                alpha_matting_foreground_threshold=190,
                alpha_matting_background_threshold=5,
                alpha_matting_erode_size=4,
            )
            result = _clean_dark_residue(result, thresh=35)
        else:
            result = _rembg_remove(
                padded, session=session,
                alpha_matting=True,
                alpha_matting_foreground_threshold=220,
                alpha_matting_background_threshold=8,
                alpha_matting_erode_size=7,
            )
    except Exception:
        # If alpha matting fails, try without it
        try:
            result = _rembg_remove(padded, session=session)
        except Exception:
            return img.convert("RGBA")

    # Remove padding
    result = result.crop((PAD, PAD, result.width - PAD, result.height - PAD))
    result = _smooth_alpha(result, radius=1)
    return result.convert("RGBA")

# ── CONFIG ────────────────────────────────────────────────────────────────────
BASE_URL = "https://api-resident.fayda.et"
PORTAL   = "https://resident.fayda.et"
HEADERS  = {
    "Content-Type": "application/json",
    "Accept":       "application/json, text/plain, */*",
    "Origin":       PORTAL,
    "Referer":      PORTAL + "/"
}

SHIFT_X = -97
SHIFT_Y = -58
DPI = 300

PHOTO_LARGE_POS = (50, 220 + SHIFT_Y)
PHOTO_SMALL_POS = (945 + SHIFT_X, 540 + SHIFT_Y)
BARCODE_POS     = (582 + SHIFT_X, 555 + SHIFT_Y)
FIN_POS         = (1270 + SHIFT_X, 562 + SHIFT_Y)
QR_BACK_POS     = (1728 + SHIFT_X, 115 + SHIFT_Y)
SN_POS          = (2105 + SHIFT_X, 640 + SHIFT_Y)

LINE_SPACING_FRONT = 40
LINE_SPACING_BACK  = 35
ORANGE_RED = (100, 50, 0)
BLACK      = (0, 0, 0)
YELLOW     = (242, 205, 45)

GREG_TOP    = 190 + SHIFT_Y
GREG_BOTTOM = 330 + SHIFT_Y
ETH_TOP     = 466 + SHIFT_Y
ETH_BOTTOM  = 590 + SHIFT_Y
DATE_X      = 115 + SHIFT_X

TEMPLATE_PATH = "static/template/id_template.png"
UPLOAD_DIR    = "static/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

app     = Flask(__name__)
CORS(app)
session = requests.Session()

# ── RECAPTCHA SITE KEY CACHE ──────────────────────────────────────────────────
# We auto-discover the real site key by fetching the Fayda portal JS bundle
# through a Playwright headless browser (if available) or by scraping the
# compiled JS files. The key is cached in memory and refreshed every 24 hours.
#
# This means: zero manual config, self-healing when Fayda rotates their key.

_rc_key_cache = {"key": "", "ts": 0}
_RC_KEY_LOCK  = threading.Lock()
_RC_KEY_TTL   = 86400   # re-fetch once per day

# Browser-like headers that pass Fayda's WAF
_BROWSER_HEADERS = {
    "User-Agent":                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                 "AppleWebKit/537.36 (KHTML, like Gecko) "
                                 "Chrome/124.0.0.0 Safari/537.36",
    "Accept":                    "text/html,application/xhtml+xml,application/xml;"
                                 "q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language":           "en-US,en;q=0.9",
    "Accept-Encoding":           "gzip, deflate, br",
    "Sec-Ch-Ua":                 '"Chromium";v="124", "Google Chrome";v="124"',
    "Sec-Ch-Ua-Mobile":          "?0",
    "Sec-Ch-Ua-Platform":        '"Windows"',
    "Sec-Fetch-Dest":            "document",
    "Sec-Fetch-Mode":            "navigate",
    "Sec-Fetch-Site":            "none",
    "Upgrade-Insecure-Requests": "1",
    "Cache-Control":             "no-cache",
}


def _scrape_site_key_from_js(portal_html: str, js_base: str) -> str:
    """
    Given the portal HTML and base URL for assets, fetch every JS bundle
    and search for a reCAPTCHA site key (6L...  40-char pattern).
    Returns the key string or '' if not found.
    """
    # Find all JS bundle paths referenced in the HTML
    js_paths = re.findall(r'src=["\']([^"\']*\.js(?:\?[^"\']*)?)["\']', portal_html)
    # Also look for lazy-loaded chunks in the HTML itself
    chunks   = re.findall(r'["\']([^"\']*chunk[^"\']*\.js)["\']', portal_html)
    js_paths = list(dict.fromkeys(js_paths + chunks))  # dedupe, preserve order

    # Pattern: reCAPTCHA site keys are always 6L + 38 alphanumeric/punct chars
    KEY_RE = re.compile(r'\b(6L[0-9A-Za-z_\-]{38})\b')

    for path in js_paths[:30]:   # cap at 30 bundles to be fast
        if path.startswith("http"):
            url = path
        elif path.startswith("/"):
            url = js_base + path
        else:
            url = js_base + "/" + path
        try:
            r = session.get(url, headers=_BROWSER_HEADERS, timeout=10)
            if r.status_code == 200:
                m = KEY_RE.search(r.text)
                if m:
                    print(f"[rc_key] Found in bundle {path}: {m.group(1)[:20]}…")
                    return m.group(1)
        except Exception:
            pass

    # Also search the HTML itself (some SPAs inline the key)
    m = KEY_RE.search(portal_html)
    if m:
        print(f"[rc_key] Found in HTML: {m.group(1)[:20]}…")
        return m.group(1)

    return ""


def _fetch_site_key_fresh() -> str:
    """
    Try multiple strategies to get the live reCAPTCHA site key:
    1. Try Playwright headless (renders JS, most reliable)
    2. Fetch portal HTML + JS bundles (works for many SPAs)
    3. Try the Fayda API's own OPTIONS/preflight response headers
    Returns the key or '' on complete failure.
    """
    # ── Strategy 1: Playwright (if installed) ─────────────────────────────
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page    = browser.new_page()
            keys_found = []

            def on_request(req):
                m = re.search(r'[?&]k=(6L[0-9A-Za-z_\-]{38})', req.url)
                if m:
                    keys_found.append(m.group(1))

            page.on("request", on_request)
            page.goto(PORTAL, wait_until="networkidle", timeout=30000)
            browser.close()

            if keys_found:
                key = keys_found[0]
                print(f"[rc_key] Playwright found: {key[:20]}…")
                return key
    except ImportError:
        print("[rc_key] Playwright not installed, skipping strategy 1")
    except Exception as e:
        print(f"[rc_key] Playwright failed: {e}")

    # ── Strategy 2: Fetch HTML + JS bundles ───────────────────────────────
    try:
        r = session.get(PORTAL, headers=_BROWSER_HEADERS, timeout=20)
        if r.status_code == 200 and len(r.text) > 100:
            from urllib.parse import urlparse
            parsed   = urlparse(PORTAL)
            js_base  = f"{parsed.scheme}://{parsed.netloc}"
            key = _scrape_site_key_from_js(r.text, js_base)
            if key:
                return key
            print("[rc_key] Portal HTML fetched but key not found in bundles")
        else:
            print(f"[rc_key] Portal returned {r.status_code} — WAF blocked")
    except Exception as e:
        print(f"[rc_key] HTML scrape failed: {e}")

    # ── Strategy 3: Check known CDN paths for the app bundle ──────────────
    # Many React apps have predictable chunk names; try a few
    KEY_RE = re.compile(r'\b(6L[0-9A-Za-z_\-]{38})\b')
    for path in ["/static/js/main.chunk.js", "/static/js/2.chunk.js",
                 "/main.js", "/app.js", "/bundle.js", "/vendor.js"]:
        try:
            r = session.get(PORTAL.rstrip("/") + path,
                            headers=_BROWSER_HEADERS, timeout=10)
            if r.status_code == 200:
                m = KEY_RE.search(r.text)
                if m:
                    print(f"[rc_key] Found via CDN path {path}: {m.group(1)[:20]}…")
                    return m.group(1)
        except Exception:
            pass

    print("[rc_key] All strategies failed — returning empty key")
    return ""


def get_recaptcha_site_key() -> str:
    """
    Returns the cached reCAPTCHA site key, refreshing if stale (> 24 h).
    Thread-safe.
    """
    with _RC_KEY_LOCK:
        if _rc_key_cache["key"] and (time.time() - _rc_key_cache["ts"]) < _RC_KEY_TTL:
            return _rc_key_cache["key"]

        print("[rc_key] Refreshing reCAPTCHA site key…")
        key = _fetch_site_key_fresh()
        if key:
            _rc_key_cache["key"] = key
            _rc_key_cache["ts"]  = time.time()
            print(f"[rc_key] Site key cached: {key[:20]}…")
        else:
            print("[rc_key] WARNING: could not obtain site key")
        return _rc_key_cache["key"]


# Kick off background key fetch at startup so the first request is fast
threading.Thread(target=get_recaptcha_site_key, daemon=True).start()


# ── API CALLS ─────────────────────────────────────────────────────────────────

def api_verify(id_number: str, captcha_value: str) -> str:
    """Step 1 – send OTP; returns bearer token."""
    r = session.post(
        f"{BASE_URL}/verify",
        json={
            "idNumber":           id_number,
            "verificationMethod": "FCN",
            "captchaValue":       captcha_value,
        },
        headers=HEADERS,
        timeout=90,
    )
    r.raise_for_status()
    return r.json().get("token", "")


def api_validate_otp(otp: str, unique_id: str, token: str) -> dict:
    """Step 2 – validate OTP; returns full identity data."""
    r = session.post(
        f"{BASE_URL}/validateOtp",
        json={
            "otp":                otp,
            "uniqueId":           unique_id,
            "verificationMethod": "FCN",
        },
        headers={**HEADERS, "Authorization": f"Bearer {token}"},
        timeout=90,
    )
    r.raise_for_status()
    return r.json()


# ── HELPERS ───────────────────────────────────────────────────────────────────

def format_date(date_str: str) -> str:
    try:
        parts = date_str.replace("-", "/").split("/")
        if len(parts) == 3:
            y, m, d = parts
            months = ["Jan","Feb","Mar","Apr","May","Jun",
                      "Jul","Aug","Sep","Oct","Nov","Dec"]
            mon = months[int(m) - 1] if 1 <= int(m) <= 12 else m
            return f"{d}/{mon}/{y}"
    except Exception:
        pass
    return date_str


def decode_photo_b64(photo_b64: str):
    try:
        raw = base64.b64decode(photo_b64)
        return Image.open(io.BytesIO(raw)).convert("RGBA")
    except Exception:
        return None


def _encode_photo_webp(photo_b64: str) -> str:
    try:
        raw = base64.b64decode(photo_b64)
        img = Image.open(io.BytesIO(raw)).convert("RGB")
        img = img.resize((50, 67), Image.LANCZOS)
        for quality in (85, 75, 65, 55, 45, 35, 25):
            buf = io.BytesIO()
            img.save(buf, format="WEBP", quality=quality)
            encoded = base64.urlsafe_b64encode(buf.getvalue()).decode().rstrip("=")
            if len(encoded) <= 1100:
                return encoded
        buf.seek(0)
        return base64.urlsafe_b64encode(buf.read()).decode().rstrip("=")
    except Exception:
        return ""


def format_dob_dual(dob_str: str) -> str:
    try:
        parts = dob_str.replace("-", "/").split("/")
        if len(parts) == 3:
            y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
            months_upper = ["JAN","FEB","MAR","APR","MAY","JUN",
                            "JUL","AUG","SEP","OCT","NOV","DEC"]
            greg_str = f"{d:02d}/{months_upper[m-1]}/{y}"
            ey, em, ed = gregorian_to_ethiopian(y, m, d)
            eth_str = f"{ed:02d}/{em:02d}/{ey}"
            return f"{eth_str}|{greg_str}"
    except Exception:
        pass
    return dob_str


def format_dob_qr(dob_str: str) -> str:
    return dob_str.replace("-", "/")


def _build_sign_field(data: dict) -> str:
    JWT_HEADER = "eyJhbGciOiJSUzI1NiJ9"
    qr_sign = data.get("qr_sign", "").strip()
    if qr_sign:
        if ".." in qr_sign:
            return qr_sign
        parts = qr_sign.split(".")
        if len(parts) == 3 and parts[2]:
            return f"{parts[0]}..{parts[2]}"
        return qr_sign
    qr_jwt = data.get("qr_jwt", "").strip()
    if qr_jwt:
        parts = qr_jwt.split(".")
        if len(parts) == 3 and parts[2]:
            return f"{parts[0]}..{parts[2]}"
    sha256_hex = data.get("signature", "").strip()
    if sha256_hex:
        try:
            sig_b64url = base64.urlsafe_b64encode(
                bytes.fromhex(sha256_hex)
            ).decode().rstrip("=")
            return f"{JWT_HEADER}..{sig_b64url}"
        except Exception:
            pass
    return f"{JWT_HEADER}.."


def generate_qr_bytes(data: dict) -> bytes:
    name      = data.get("fullName", {}).get("eng", "")
    dob       = data.get("dateOfBirth", "")
    gender    = data.get("gender", {}).get("eng", "").lower()
    uin       = str(data.get("uin", ""))
    photo_b64 = data.get("photo", "")
    fan       = str(data.get("uniqueId", uin))

    gender_code = "F" if "female" in gender else "M"
    dob_qr      = format_dob_qr(dob)
    photo_part  = _encode_photo_webp(photo_b64) if photo_b64 else ""
    sign_field  = _build_sign_field(data)

    def _payload(with_photo: bool) -> str:
        photo = photo_part if (with_photo and photo_part) else ""
        return (
            f"{photo}"
            f":DLT:{name}"
            f":V:4"
            f":G:{gender_code}"
            f":A:{fan}"
            f":D:{dob_qr}"
            f":SIGN:{sign_field}"
        )

    payload = _payload(with_photo=True)
    if len(payload.encode("utf-8")) > 2900:
        payload = _payload(with_photo=False)

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=2,
    )
    qr.add_data(payload.encode("utf-8"))
    qr.make(fit=True)

    img   = qr.make_image(fill_color="black", back_color="white").convert("RGBA")
    alpha = Image.new("L", img.size, 255)
    img.putalpha(alpha)
    img   = img.resize((487, 487), Image.LANCZOS)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def create_barcode_img(fan: str) -> Image.Image:
    code128   = barcode.get("code128", fan, writer=ImageWriter())
    raw_bytes = io.BytesIO()
    code128.write(
        raw_bytes,
        options={"module_width": 0.3, "module_height": 25,
                 "quiet_zone": 2, "write_text": False}
    )
    raw_bytes.seek(0)
    raw = Image.open(raw_bytes).convert("RGBA").resize((350, 58), Image.LANCZOS)

    final = Image.new("RGBA", (350, 98), (255, 255, 255, 0))
    draw  = ImageDraw.Draw(final)
    draw.rectangle([(0, 0), (350, 40)], fill="white")
    try:
        font = ImageFont.truetype("arial.ttf", 34)
    except Exception:
        font = ImageFont.load_default()
    bbox = draw.textbbox((0, 0), fan, font=font)
    w    = bbox[2] - bbox[0]
    h    = bbox[3] - bbox[1]
    draw.text(((350 - w) / 2, (40 - h) / 2), fan, fill="black", font=font)
    final.paste(raw, (0, 40), raw)
    return final


def create_fin_img(fin_digits: str) -> Image.Image:
    fin_formatted = " ".join(
        [fin_digits[i:i+4] for i in range(0, min(12, len(fin_digits)), 4)]
    )
    img  = Image.new("RGBA", (372, 57), (255, 255, 255, 255))
    draw = ImageDraw.Draw(img)
    try:
        font_label = ImageFont.truetype("NotoSansEthiopic-Regular.ttf", 24)
        font_value = ImageFont.truetype("arial.ttf", 28)
    except Exception:
        font_label = font_value = ImageFont.load_default()
    draw.text((5,  2), "ፋይዳ",     fill=BLACK, font=font_label)
    draw.text((5, 25), "ልዩ ቁጥር", fill=BLACK, font=font_label)
    draw.line([(100, 2), (100, 48)], fill=BLACK, width=5)
    fin_str = f"FIN {fin_formatted}"
    bbox    = draw.textbbox((0, 0), fin_str, font=font_value)
    fw = bbox[2] - bbox[0]
    fh = bbox[3] - bbox[1]
    draw.text((110, (57 - fh) // 2), fin_str, fill=BLACK, font=font_value)
    return img


def draw_strong_text(draw, position, text, font, color):
    x, y = position
    for dx, dy in [(0,0),(1,0),(0,1),(1,1)]:
        draw.text((x+dx, y+dy), text, font=font, fill=color)


def draw_rotated_date(base_img, text, x, y_top, y_bottom, font):
    temp = Image.new("RGBA", (800, 200), (255, 255, 255, 0))
    d    = ImageDraw.Draw(temp)
    d.text((0, 0), text, fill=BLACK, font=font)
    bbox = temp.getbbox()
    if not bbox:
        return
    temp    = temp.crop(bbox)
    rotated = temp.rotate(90, expand=True)
    ratio     = (y_bottom - y_top) / rotated.height
    new_width = max(1, int(rotated.width * ratio))
    rotated   = rotated.resize((new_width, y_bottom - y_top), Image.LANCZOS)
    base_img.paste(rotated, (x, y_top), rotated)


def gregorian_to_ethiopian(year: int, month: int, day: int) -> tuple:
    JDN_EPOCH_OFFSET_AMETE_MIHRET = 1723856
    def _jdn(y, m, d):
        a  = (14 - m) // 12
        y2 = y + 4800 - a
        m2 = m + 12 * a - 3
        return d + (153*m2+2)//5 + 365*y2 + y2//4 - y2//100 + y2//400 - 32045
    jdn       = _jdn(year, month, day)
    r         = jdn - JDN_EPOCH_OFFSET_AMETE_MIHRET
    eth_year  = 4 * (r // 1461)
    r        %= 1461
    if r > 365:
        eth_year += (r - 1) // 365
        r         = (r - 1) % 365
    eth_month = r // 30 + 1
    eth_day   = r % 30 + 1
    return eth_year, eth_month, eth_day


def merge_to_template(api_data: dict, unique_id: str) -> bytes:
    full_name_eng   = api_data.get("fullName", {}).get("eng", "")
    full_name_amh   = api_data.get("fullName", {}).get("amh", "")
    dob             = api_data.get("dateOfBirth", "")
    gender_eng      = api_data.get("gender",  {}).get("eng", "")
    gender_amh      = api_data.get("gender",  {}).get("amh", "")
    nationality_eng = api_data.get("residenceStatus", {}).get("eng", "Ethiopian")
    nationality_amh = api_data.get("residenceStatus", {}).get("amh", "ኢትዮጵያዊ")
    phone           = api_data.get("phone", "")
    region_eng      = api_data.get("region",  {}).get("eng", "")
    region_amh      = api_data.get("region",  {}).get("amh", "")
    zone_eng        = api_data.get("zone",    {}).get("eng", "")
    zone_amh        = api_data.get("zone",    {}).get("amh", "")
    woreda_eng      = api_data.get("woreda",  {}).get("eng", "")
    woreda_amh      = api_data.get("woreda",  {}).get("amh", "")
    uin             = str(api_data.get("uin", ""))
    reg_id          = api_data.get("regId", "")
    photo_b64       = api_data.get("photo", "")
    fan             = unique_id if unique_id else (reg_id if reg_id else uin)
    fin_digits      = uin

    api_data["uniqueId"] = unique_id

    if not os.path.exists(TEMPLATE_PATH):
        raise FileNotFoundError(f"Template not found at {TEMPLATE_PATH}")

    template = Image.open(TEMPLATE_PATH).convert("RGBA")
    draw     = ImageDraw.Draw(template)

    def _font(name, size):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            return ImageFont.load_default()

    font_label        = _font("NotoSansEthiopic-Regular.ttf", 28)
    font_value        = _font("NotoSansEthiopic-Regular.ttf", 32)
    font_value_yellow = _font("NotoSansEthiopic-Regular.ttf", 24)
    font_date         = _font("arial.ttf", 24)
    font_sn           = _font("arial.ttf", 18)

    x, y = 417, 112
    draw.text((x, y), "ሙሉ ስም | Full Name", fill=ORANGE_RED, font=font_value_yellow)
    y += LINE_SPACING_FRONT
    draw_strong_text(draw, (x, y), full_name_amh, font_value, BLACK)
    y += LINE_SPACING_FRONT
    draw_strong_text(draw, (x, y), full_name_eng, font_value, BLACK)
    y += LINE_SPACING_FRONT

    draw.text((x, y), "የትውልድ ቀን | Date of Birth", fill=ORANGE_RED, font=font_value_yellow)
    y += LINE_SPACING_FRONT
    dob_formatted = format_dob_dual(dob)
    draw_strong_text(draw, (x, y), dob_formatted, font_value, BLACK)
    y += LINE_SPACING_FRONT

    draw.text((x, y), "ጾታ | Sex", fill=ORANGE_RED, font=font_value_yellow)
    y += LINE_SPACING_FRONT
    sex_str = f"{gender_amh} | {gender_eng}" if gender_amh else gender_eng
    draw_strong_text(draw, (x, y), sex_str, font_value, BLACK)
    y += LINE_SPACING_FRONT

    draw.text((x, y), "የሚያበቃበት ቀን | Date of Expiry", fill=ORANGE_RED, font=font_value_yellow)
    y += LINE_SPACING_FRONT
    try:
        today    = datetime.now()
        exp_greg = datetime(today.year + 5, today.month, today.day)
        exp_mons = ["JAN","FEB","MAR","APR","MAY","JUN",
                    "JUL","AUG","SEP","OCT","NOV","DEC"]
        greg_exp_str = f"{exp_greg.day:02d}/{exp_mons[exp_greg.month-1]}/{exp_greg.year}"
        ey, em, ed   = gregorian_to_ethiopian(exp_greg.year, exp_greg.month, exp_greg.day)
        eth_exp_str  = f"{ed:02d}/{em:02d}/{ey}"
        expiry       = f"{eth_exp_str}|{greg_exp_str}"
    except Exception:
        expiry = "2030/12/31"
    draw_strong_text(draw, (x, y), expiry, font_value, BLACK)

    today = datetime.today()
    draw_rotated_date(template, today.strftime("%Y/%m/%d"),
                      DATE_X, GREG_TOP, GREG_BOTTOM, font_date)
    ey, em, ed = gregorian_to_ethiopian(today.year, today.month, today.day)
    draw_rotated_date(template, f"{ey}/{em}/{ed}",
                      DATE_X, ETH_TOP, ETH_BOTTOM, font_date)

    x_b, y_b = 1193, 57
    draw.text((x_b, y_b), "ስልክ | Phone Number", fill=ORANGE_RED, font=font_value_yellow)
    y_b += LINE_SPACING_BACK
    draw_strong_text(draw, (x_b, y_b), phone, font_value, BLACK)
    y_b += LINE_SPACING_BACK

    draw.text((x_b, y_b), "ዜግነት | Nationality", fill=ORANGE_RED, font=font_value_yellow)
    y_b += LINE_SPACING_BACK
    draw.text((x_b, y_b), "(በተገለጸው መሰረት | Self declared)", fill=ORANGE_RED, font=font_value_yellow)
    y_b += LINE_SPACING_BACK
    nat_str = f"{nationality_amh} | {nationality_eng}"
    draw_strong_text(draw, (x_b, y_b), nat_str, font_value, BLACK)
    y_b += LINE_SPACING_BACK

    draw.text((x_b, y_b), "አድራሻ | Address", fill=ORANGE_RED, font=font_value_yellow)
    y_b += LINE_SPACING_BACK
    for line in [region_amh, region_eng, zone_amh, zone_eng, woreda_amh, woreda_eng]:
        if line:
            draw_strong_text(draw, (x_b, y_b), line, font_value, BLACK)
            y_b += LINE_SPACING_BACK

    if photo_b64:
        photo_img = decode_photo_b64(photo_b64)
        if photo_img:
            try:
                photo_no_bg = remove(photo_img).convert("RGBA")
            except Exception:
                photo_no_bg = photo_img
            photo_large = photo_no_bg.resize((350, 400), Image.LANCZOS)
            photo_small = photo_no_bg.resize((124, 124), Image.LANCZOS)
            template.paste(photo_large, PHOTO_LARGE_POS, photo_large)
            template.paste(photo_small, PHOTO_SMALL_POS, photo_small)

    if fan:
        try:
            bc_img = create_barcode_img(fan)
            template.paste(bc_img, BARCODE_POS, bc_img)
        except Exception as e:
            print(f"[warn] barcode: {e}")

    fin_img = create_fin_img(fin_digits)
    template.paste(fin_img, FIN_POS, fin_img)

    qr_bytes = generate_qr_bytes(api_data)
    qr_img   = Image.open(io.BytesIO(qr_bytes)).convert("RGBA")
    alpha    = Image.new("L", qr_img.size, 255)
    qr_img.putalpha(alpha)
    template.paste(qr_img, QR_BACK_POS, qr_img)

    sn = fan[-12:] if len(fan) >= 12 else fan
    draw.text(SN_POS, sn, fill=BLACK, font=font_sn)

    out = io.BytesIO()
    template.save(out, format="PNG", dpi=(DPI, DPI))
    return out.getvalue()


# ── FLASK ROUTES ──────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template_string(open("templates/index.html", encoding="utf-8").read())


@app.route("/api/config", methods=["GET"])
def route_config():
    """
    Returns the reCAPTCHA site key to the frontend.
    Key is discovered automatically — no manual config needed.
    Includes a 'ready' flag so the UI can wait if discovery is still running.
    """
    key = get_recaptcha_site_key()
    return jsonify({
        "recaptchaSiteKey": key,
        "ready": bool(key),
    })


@app.route("/api/verify", methods=["POST"])
def route_verify():
    body          = request.get_json(force=True)
    id_number     = body.get("idNumber", "").strip()
    captcha_value = body.get("captchaValue", "").strip()

    if not id_number:
        return jsonify({"error": "idNumber required"}), 400
    if not captcha_value:
        return jsonify({"error": "captchaValue required"}), 400

    try:
        token = api_verify(id_number, captcha_value)
        return jsonify({"token": token, "message": "OTP sent to registered phone"})
    except requests.HTTPError as e:
        return jsonify({"error": str(e), "status": e.response.status_code}), 502
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/validate", methods=["POST"])
def route_validate():
    body      = request.get_json(force=True)
    otp       = body.get("otp", "").strip()
    unique_id = body.get("uniqueId", "").strip()
    token     = body.get("token", "").strip()

    if not all([otp, unique_id, token]):
        return jsonify({"error": "otp, uniqueId and token required"}), 400

    try:
        data    = api_validate_otp(otp, unique_id, token)
        preview = {
            "fullName":        data.get("fullName", {}),
            "dateOfBirth":     data.get("dateOfBirth", ""),
            "gender":          data.get("gender", {}),
            "phone":           data.get("phone", ""),
            "uin":             data.get("uin", ""),
            "region":          data.get("region", {}),
            "zone":            data.get("zone", {}),
            "woreda":          data.get("woreda", {}),
            "residenceStatus": data.get("residenceStatus", {}),
        }
        app._id_cache = {"data": data, "uniqueId": unique_id, "jwt": token}
        return jsonify({"success": True, "preview": preview})
    except requests.HTTPError as e:
        return jsonify({"error": str(e), "status": e.response.status_code}), 502
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/generate-id", methods=["POST"])
def route_generate():
    cache = getattr(app, "_id_cache", None)
    if not cache:
        return jsonify({"error": "No authenticated session. Please verify OTP first."}), 400
    try:
        cache["data"]["qr_jwt"] = cache.get("jwt", "")
        png_bytes = merge_to_template(cache["data"], cache["uniqueId"])
        return send_file(
            io.BytesIO(png_bytes),
            mimetype="image/png",
            as_attachment=False,
            download_name="fayda_id.png",
        )
    except FileNotFoundError as e:
        return jsonify({"error": str(e)}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/generate-qr", methods=["POST"])
def route_generate_qr():
    cache = getattr(app, "_id_cache", None)
    if not cache:
        return jsonify({"error": "No authenticated session."}), 400
    try:
        cache["data"]["qr_jwt"] = cache.get("jwt", "")
        qr_bytes = generate_qr_bytes(cache["data"])
        return send_file(io.BytesIO(qr_bytes), mimetype="image/png")
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/download-photo", methods=["POST"])
def route_download_photo():
    cache = getattr(app, "_id_cache", None)
    if not cache:
        return jsonify({"error": "No authenticated session. Please verify OTP first."}), 400

    photo_b64 = cache["data"].get("photo", "")
    if not photo_b64:
        return jsonify({"error": "No photo found in identity data."}), 404

    try:
        body = request.get_json(force=True, silent=True) or {}
        size = body.get("size", [600, 700])
        w, h = int(size[0]), int(size[1])

        photo_img = decode_photo_b64(photo_b64)
        if not photo_img:
            return jsonify({"error": "Failed to decode photo."}), 500

        photo_rgb     = photo_img.convert("RGB")
        photo_resized = photo_rgb.resize((w, h), Image.LANCZOS)

        buf = io.BytesIO()
        photo_resized.save(buf, format="PNG", dpi=(300, 300))
        buf.seek(0)

        full_name = (
            cache["data"].get("fullName", {}).get("eng", "photo").replace(" ", "_")
        )
        return send_file(
            buf,
            mimetype="image/png",
            as_attachment=True,
            download_name=f"{full_name}_photo.png",
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True, port=5000)



