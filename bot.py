# -*- coding: utf-8 -*-
"""
â•”â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•—
â•‘          ðŸ‡ªðŸ‡¹  FAYDA ID BOT  â€” ULTRA PREMIUM EDITION         â•‘
â•‘                                                              â•‘
â•‘  âœ¨ Smart â€¢ Colorful â€¢ Beautiful â€¢ Production-Ready          â•‘
â•‘  ðŸªª Fayda Digital ID Generation via Official API            â•‘
â•‘  ðŸ–¨ï¸  A4 PVC Card Layout (All Users)                         â•‘
â•‘  ðŸ’³ Wallet System | ðŸ“¸ Screenshot Payments                  â•‘
â•šâ•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
"""

import os, io, re, logging, sqlite3, asyncio
from datetime import datetime

import requests
from PIL import Image, ImageDraw
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    ReplyKeyboardMarkup, KeyboardButton
)
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    CallbackQueryHandler, ConversationHandler, ContextTypes, filters
)
from telegram.constants import ParseMode
from telegram.error import TelegramError

from app import merge_to_template

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  âš™ï¸  CONFIG
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
BOT_TOKEN        = os.getenv("BOT_TOKEN", "8795777301:AAHrHiXM1ToskX8t0wh1g-6dS5Hky1VBLDo")
ADMIN_USERNAME   = "dhtechs_admin"
ADMIN_CHAT_ID    = int(os.getenv("ADMIN_CHAT_ID", "0"))
PAYMENT_PHONE    = "0919545335"
PRICE_PER_GEN    = 50
FREE_TRIALS      = 1
DB_PATH          = "fayda_bot.db"
REQUIRED_CHANNEL = "dhtechs"

BASE_URL    = "https://api-resident.fayda.et"
API_HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://resident.fayda.et",
    "Referer": "https://resident.fayda.et/"
}

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  ðŸ–¨ï¸  A4 SETTINGS (from app2.py â€” exact)
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
A4_WIDTH          = 2480
A4_HEIGHT         = 3508
CARD_WIDTH        = 2191
CARD_HEIGHT       = 667
MAX_PER_PAGE      = 5
DPI               = 300
OUTPUT_FOLDER     = "output"
CROP_LENGTH       = 40
CROP_WIDTH_PX     = 3
CROP_OFFSET       = 15
CENTER_MARK_LEN   = 80

os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  ðŸ“  LOGGING
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
    handlers=[logging.StreamHandler(), logging.FileHandler("bot.log", encoding="utf-8")]
)
log = logging.getLogger("fayda_bot")

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  ðŸ”¢  STATES
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
(
    WAIT_ID, WAIT_CAPTCHA, WAIT_OTP,
    WAIT_SCREENSHOT,
    WAIT_EDIT_CREDITS, WAIT_BROADCAST,
    WAIT_A4_IMAGES, WAIT_A4_FLIP,
) = range(8)

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  ðŸ—„ï¸  DATABASE
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
def _get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn

def init_db():
    conn = _get_conn()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            chat_id     INTEGER PRIMARY KEY,
            username    TEXT    DEFAULT '',
            full_name   TEXT    DEFAULT '',
            wallet      INTEGER DEFAULT 0,
            trials_used INTEGER DEFAULT 0,
            joined_at   TEXT    DEFAULT (datetime('now')),
            last_seen   TEXT    DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS payments (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id       INTEGER NOT NULL,
            username      TEXT    DEFAULT '',
            full_name     TEXT    DEFAULT '',
            amount        INTEGER NOT NULL,
            screenshot_id TEXT,
            status        TEXT    DEFAULT 'pending',
            created_at    TEXT    DEFAULT (datetime('now')),
            reviewed_at   TEXT,
            reviewed_by   TEXT,
            note          TEXT    DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS generations (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id      INTEGER NOT NULL,
            username     TEXT    DEFAULT '',
            generated_at TEXT    DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS global_settings (
            key        TEXT PRIMARY KEY,
            value      TEXT DEFAULT '',
            updated_at TEXT DEFAULT (datetime('now'))
        );
        INSERT OR IGNORE INTO global_settings (key,value) VALUES ('admin_chat_id','0');
        INSERT OR IGNORE INTO global_settings (key,value) VALUES ('dd_token','');
    """)
    conn.commit(); conn.close()
    log.info("âœ… Database initialised.")

def _db_upsert_user(chat_id, username, full_name):
    conn = _get_conn()
    conn.execute("""
        INSERT INTO users (chat_id,username,full_name) VALUES (?,?,?)
        ON CONFLICT(chat_id) DO UPDATE SET
            username=excluded.username, full_name=excluded.full_name,
            last_seen=datetime('now')
    """, (chat_id, username or "", full_name or ""))
    conn.commit(); conn.close()

def _db_get_user(chat_id):
    conn = _get_conn()
    row = conn.execute("SELECT * FROM users WHERE chat_id=?", (chat_id,)).fetchone()
    conn.close()
    return dict(row) if row else None

def _db_can_generate(chat_id):
    u = _db_get_user(chat_id)
    return u and (u["trials_used"] < FREE_TRIALS or u["wallet"] >= PRICE_PER_GEN)

def _db_deduct(chat_id):
    conn = _get_conn()
    u = conn.execute("SELECT * FROM users WHERE chat_id=?", (chat_id,)).fetchone()
    if not u: conn.close(); return None, 0
    if u["trials_used"] < FREE_TRIALS:
        conn.execute("UPDATE users SET trials_used=trials_used+1 WHERE chat_id=?", (chat_id,))
        conn.execute("INSERT INTO generations (chat_id,username) VALUES (?,?)", (chat_id, u["username"]))
        conn.commit(); remaining = FREE_TRIALS - u["trials_used"] - 1; conn.close()
        return "trial", remaining
    else:
        new_w = u["wallet"] - PRICE_PER_GEN
        conn.execute("UPDATE users SET wallet=? WHERE chat_id=?", (new_w, chat_id))
        conn.execute("INSERT INTO generations (chat_id,username) VALUES (?,?)", (chat_id, u["username"]))
        conn.commit(); conn.close()
        return "wallet", new_w

def _db_add_payment(chat_id, username, full_name, amount, screenshot_id):
    conn = _get_conn()
    cur = conn.execute(
        "INSERT INTO payments (chat_id,username,full_name,amount,screenshot_id) VALUES (?,?,?,?,?)",
        (chat_id, username or "", full_name or "", amount, screenshot_id)
    )
    pid = cur.lastrowid; conn.commit(); conn.close(); return pid

def _db_get_payment(pid):
    conn = _get_conn()
    row = conn.execute("SELECT * FROM payments WHERE id=?", (pid,)).fetchone()
    conn.close(); return dict(row) if row else None

def _db_update_payment(pid, status, reviewed_by, note=""):
    conn = _get_conn()
    conn.execute("UPDATE payments SET status=?,reviewed_at=datetime('now'),reviewed_by=?,note=? WHERE id=?",
                 (status, reviewed_by, note, pid))
    conn.commit(); conn.close()

def _db_add_wallet(chat_id, amount):
    conn = _get_conn()
    conn.execute("UPDATE users SET wallet=wallet+? WHERE chat_id=?", (amount, chat_id))
    conn.commit(); conn.close()

def _db_set_wallet(chat_id, amount):
    conn = _get_conn()
    conn.execute("UPDATE users SET wallet=? WHERE chat_id=?", (amount, chat_id))
    conn.commit(); conn.close()

def _db_pending_payments():
    conn = _get_conn()
    rows = conn.execute("SELECT * FROM payments WHERE status='pending' ORDER BY created_at ASC").fetchall()
    conn.close(); return [dict(r) for r in rows]

def _db_has_pending(chat_id):
    conn = _get_conn()
    row = conn.execute("SELECT id FROM payments WHERE chat_id=? AND status='pending'", (chat_id,)).fetchone()
    conn.close(); return row is not None

def _db_stats():
    conn = _get_conn()
    tu = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    tg = conn.execute("SELECT COUNT(*) FROM generations").fetchone()[0]
    pp = conn.execute("SELECT COUNT(*) FROM payments WHERE status='pending'").fetchone()[0]
    tr = conn.execute("SELECT COALESCE(SUM(amount),0) FROM payments WHERE status='approved'").fetchone()[0]
    conn.close(); return tu, tg, pp, tr

def _db_all_users(limit=30):
    conn = _get_conn()
    rows = conn.execute(
        "SELECT chat_id,username,full_name,wallet,trials_used FROM users ORDER BY last_seen DESC LIMIT ?",
        (limit,)).fetchall()
    conn.close(); return [dict(r) for r in rows]

def _db_get_setting(key):
    conn = _get_conn()
    row = conn.execute("SELECT value FROM global_settings WHERE key=?", (key,)).fetchone()
    conn.close(); return row["value"] if row else ""

def _db_set_setting(key, value):
    conn = _get_conn()
    conn.execute("""
        INSERT INTO global_settings (key,value,updated_at) VALUES (?,?,datetime('now'))
        ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=datetime('now')
    """, (key, str(value))); conn.commit(); conn.close()

def _db_get_all_chat_ids():
    conn = _get_conn()
    rows = conn.execute("SELECT chat_id FROM users").fetchall()
    conn.close(); return [r["chat_id"] for r in rows]

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  ðŸ‘‘  ADMIN HELPERS
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
_admin_chat_id = 0

def get_admin_chat_id():
    global _admin_chat_id
    if _admin_chat_id: return _admin_chat_id
    saved = _db_get_setting("admin_chat_id")
    if saved and saved != "0": _admin_chat_id = int(saved)
    return _admin_chat_id

def set_admin_chat_id(cid):
    global _admin_chat_id
    _admin_chat_id = cid; _db_set_setting("admin_chat_id", cid)

def is_admin(update):
    u = update.effective_user
    if not u: return False
    if u.username and u.username.lower() == ADMIN_USERNAME.lower(): return True
    aid = get_admin_chat_id()
    return aid != 0 and u.id == aid

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  ðŸ–¨ï¸  A4 CORE FUNCTIONS (app2.py â€” exact, verbatim)
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
def draw_crop_marks(draw, x, y):
    draw.line((x-CROP_OFFSET, y-CROP_LENGTH, x-CROP_OFFSET, y-CROP_OFFSET), fill="black", width=CROP_WIDTH_PX)
    draw.line((x-CROP_LENGTH, y-CROP_OFFSET, x-CROP_OFFSET, y-CROP_OFFSET), fill="black", width=CROP_WIDTH_PX)
    draw.line((x+CARD_WIDTH+CROP_OFFSET, y-CROP_LENGTH, x+CARD_WIDTH+CROP_OFFSET, y-CROP_OFFSET), fill="black", width=CROP_WIDTH_PX)
    draw.line((x+CARD_WIDTH+CROP_OFFSET, y-CROP_OFFSET, x+CARD_WIDTH+CROP_LENGTH, y-CROP_OFFSET), fill="black", width=CROP_WIDTH_PX)
    draw.line((x-CROP_OFFSET, y+CARD_HEIGHT+CROP_OFFSET, x-CROP_OFFSET, y+CARD_HEIGHT+CROP_LENGTH), fill="black", width=CROP_WIDTH_PX)
    draw.line((x-CROP_LENGTH, y+CARD_HEIGHT+CROP_OFFSET, x-CROP_OFFSET, y+CARD_HEIGHT+CROP_OFFSET), fill="black", width=CROP_WIDTH_PX)
    draw.line((x+CARD_WIDTH+CROP_OFFSET, y+CARD_HEIGHT+CROP_OFFSET, x+CARD_WIDTH+CROP_OFFSET, y+CARD_HEIGHT+CROP_LENGTH), fill="black", width=CROP_WIDTH_PX)
    draw.line((x+CARD_WIDTH+CROP_OFFSET, y+CARD_HEIGHT+CROP_OFFSET, x+CARD_WIDTH+CROP_LENGTH, y+CARD_HEIGHT+CROP_OFFSET), fill="black", width=CROP_WIDTH_PX)

def draw_center_marks(draw):
    cx, cy = A4_WIDTH//2, A4_HEIGHT//2
    draw.line((cx, 0, cx, CENTER_MARK_LEN), fill="black", width=CROP_WIDTH_PX)
    draw.line((cx, A4_HEIGHT-CENTER_MARK_LEN, cx, A4_HEIGHT), fill="black", width=CROP_WIDTH_PX)
    draw.line((0, cy, CENTER_MARK_LEN, cy), fill="black", width=CROP_WIDTH_PX)
    draw.line((A4_WIDTH-CENTER_MARK_LEN, cy, A4_WIDTH, cy), fill="black", width=CROP_WIDTH_PX)

def generate_a4_pages(images, mirror=False):
    processed = []
    for img in images:
        img = img.convert("RGB")
        if img.size == (CARD_WIDTH, CARD_HEIGHT):
            if mirror:
                img = img.transpose(Image.FLIP_LEFT_RIGHT)
            processed.append(img)
    if not processed: return [], None, []

    pages, png_paths = [], []
    left_margin   = (A4_WIDTH - CARD_WIDTH) // 2
    remaining_sp  = A4_HEIGHT - MAX_PER_PAGE * CARD_HEIGHT
    vertical_gap  = remaining_sp // (MAX_PER_PAGE + 1)
    page_num = 1
    page = Image.new("RGB", (A4_WIDTH, A4_HEIGHT), "white")
    draw = ImageDraw.Draw(page)
    count = 0

    for card in processed:
        if count == MAX_PER_PAGE:
            draw_center_marks(draw)
            p = os.path.join(OUTPUT_FOLDER, f"A4_page_{page_num}.png")
            page.save(p, dpi=(DPI, DPI)); png_paths.append(p); pages.append(page)
            page_num += 1
            page = Image.new("RGB", (A4_WIDTH, A4_HEIGHT), "white")
            draw = ImageDraw.Draw(page); count = 0
        x = left_margin
        y = vertical_gap + count * (CARD_HEIGHT + vertical_gap)
        page.paste(card, (x, y)); draw_crop_marks(draw, x, y); count += 1

    if count > 0:
        draw_center_marks(draw)
        p = os.path.join(OUTPUT_FOLDER, f"A4_page_{page_num}.png")
        page.save(p, dpi=(DPI, DPI)); png_paths.append(p); pages.append(page)

    pdf_path = os.path.join(OUTPUT_FOLDER, "A4_ID_Cards_PVC_READY.pdf")
    pages[0].save(pdf_path, save_all=True, append_images=pages[1:], format="PDF", resolution=DPI)
    return pages, pdf_path, png_paths

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  ðŸŒ  CHANNEL CHECK
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def is_channel_member(bot, user_id):
    try:
        m = await bot.get_chat_member(f"@{REQUIRED_CHANNEL}", user_id)
        return m.status in ("member", "administrator", "creator")
    except TelegramError:
        return False

async def require_channel(update, context):
    if is_admin(update): return True
    uid = update.effective_user.id
    if await is_channel_member(context.bot, uid): return True
    kb = InlineKeyboardMarkup([[
        InlineKeyboardButton("ðŸ“¢ Join Channel", url=f"https://t.me/{REQUIRED_CHANNEL}"),
        InlineKeyboardButton("âœ… I've Joined", callback_data="check_channel"),
    ]])
    await update.effective_message.reply_text(
        "ðŸ” <b>Access Required</b>\n\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
        "ðŸŒŸ Join our official channel to unlock the bot:\n\n"
        f"   ðŸ‘‰ <b>t.me/{REQUIRED_CHANNEL}</b>\n\n"
        "After joining, tap <b>âœ… I've Joined</b> below ðŸ‘‡",
        parse_mode=ParseMode.HTML, reply_markup=kb
    )
    return False

async def cb_check_channel(update, context):
    query = update.callback_query
    await query.answer()
    uid = update.effective_user.id
    if await is_channel_member(context.bot, uid):
        await query.edit_message_text(
            "ðŸŽ‰ <b>Welcome to the Family!</b>\n\n"
            "âœ… Membership verified successfully!\n\n"
            "Tap <b>ðŸªª Generate ID Card</b> to get started ðŸš€",
            parse_mode=ParseMode.HTML
        )
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, _db_upsert_user,
            uid, update.effective_user.username, update.effective_user.full_name)
        await context.bot.send_message(uid,
            "ðŸ‡ªðŸ‡¹ <b>Fayda ID Bot</b> â€” Use the menu below ðŸ‘‡",
            parse_mode=ParseMode.HTML, reply_markup=user_menu())
    else:
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("ðŸ“¢ Join Channel", url=f"https://t.me/{REQUIRED_CHANNEL}"),
            InlineKeyboardButton("âœ… I've Joined", callback_data="check_channel"),
        ]])
        await query.edit_message_text(
            "âŒ <b>Not joined yet!</b>\n\n"
            f"Please join <b>t.me/{REQUIRED_CHANNEL}</b> first,\nthen tap âœ… I've Joined.",
            parse_mode=ParseMode.HTML, reply_markup=kb)

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  ðŸ”Œ  API
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
def _api_verify(id_number, captcha_value):
    dd = _db_get_setting("dd_token")
    headers = API_HEADERS.copy()
    if dd: headers["Authorization"] = f"Bearer {dd}"
    r = requests.post(f"{BASE_URL}/verify",
        json={"idNumber": id_number, "verificationMethod": "FCN", "captchaValue": captcha_value},
        headers=headers, timeout=90)
    r.raise_for_status()
    return r.json().get("token", "")

def _api_validate_otp(otp, unique_id, token):
    dd = _db_get_setting("dd_token")
    headers = {**API_HEADERS, "Authorization": f"Bearer {token}"}
    if dd: headers["X-DD-Token"] = dd
    r = requests.post(f"{BASE_URL}/validateOtp",
        json={"otp": otp, "uniqueId": unique_id, "verificationMethod": "FCN"},
        headers=headers, timeout=90)
    r.raise_for_status()
    return r.json()

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  âŒ¨ï¸  KEYBOARDS
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
def user_menu():
    return ReplyKeyboardMarkup([
        [KeyboardButton("ðŸªª Generate ID Card")],
        [KeyboardButton("ðŸ–¨ï¸ A4 Converter"), KeyboardButton("ðŸ’³ My Wallet")],
        [KeyboardButton("ðŸ’° Top Up"), KeyboardButton("ðŸ“ž Support")],
    ], resize_keyboard=True)

def admin_menu():
    return ReplyKeyboardMarkup([
        [KeyboardButton("ðŸªª Generate ID Card"), KeyboardButton("ðŸ–¨ï¸ A4 Converter")],
        [KeyboardButton("ðŸ“‹ Pending Payments"), KeyboardButton("ðŸ“ˆ Stats")],
        [KeyboardButton("ðŸ‘¥ Users"), KeyboardButton("âœï¸ Edit Wallet")],
        [KeyboardButton("ðŸ“£ Broadcast"), KeyboardButton("ðŸ’³ My Wallet")],
    ], resize_keyboard=True)

def cancel_kb():
    return ReplyKeyboardMarkup([[KeyboardButton("âŒ Cancel")]], resize_keyboard=True)

def a4_collect_kb():
    return ReplyKeyboardMarkup([
        [KeyboardButton("âœ… Done â€” Generate A4")],
        [KeyboardButton("âŒ Cancel")]
    ], resize_keyboard=True)

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  ðŸ“¡  SAFE SEND
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def safe_send(bot, chat_id, text, **kw):
    try: await bot.send_message(chat_id, text, **kw)
    except TelegramError as e: log.warning(f"safe_send {chat_id}: {e}")

async def safe_send_photo(bot, chat_id, photo, caption=None, **kw):
    try: await bot.send_photo(chat_id, photo, caption=caption, **kw)
    except TelegramError as e: log.warning(f"safe_send_photo {chat_id}: {e}")

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  ðŸ   /start
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _db_upsert_user, u.id, u.username, u.full_name)
    user = await loop.run_in_executor(None, _db_get_user, u.id)

    if u.username and u.username.lower() == ADMIN_USERNAME.lower():
        if get_admin_chat_id() != u.id:
            set_admin_chat_id(u.id)
            log.info(f"ðŸ‘‘ Admin registered: {u.id}")

    if is_admin(update):
        await update.message.reply_text(
            "ðŸ‘‘ <b>ADMIN PANEL</b> â€” Fayda ID Bot\n"
            "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n\n"
            f"ðŸ™‹ Welcome back, <b>{u.first_name}</b>!\n\n"
            "ðŸ“Š Use the menu below to manage users,\n"
            "   payments, wallet & broadcasts.\n\n"
            "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
            "âš¡ All systems operational",
            reply_markup=admin_menu(), parse_mode=ParseMode.HTML)
        return

    if not await require_channel(update, context):
        return

    trials_left = FREE_TRIALS - user["trials_used"]
    if trials_left > 0:
        status_line = (
            f"ðŸŽ <b>Free Trial Available!</b>\n"
            f"   You have <b>{trials_left}</b> free generation(s) ready to use!"
        )
        status_icon = "ðŸŸ¢"
    else:
        birr = user["wallet"]
        gens = birr // PRICE_PER_GEN
        status_icon = "ðŸŸ¡" if birr > 0 else "ðŸ”´"
        status_line = (
            f"ðŸ’³ <b>Wallet Balance:</b> {birr} ETB\n"
            f"   ðŸªª Can generate: <b>{gens}</b> ID card(s)"
        )

    await update.message.reply_text(
        f"ðŸ‡ªðŸ‡¹ <b>áˆ°áˆ‹áˆá£ {u.first_name}!</b>  Welcome to Fayda ID Bot\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n\n"
        "ðŸªª Generate your <b>official Fayda Digital ID</b> card\n"
        "   in seconds using the Fayda API.\n\n"
        f"{status_icon} <b>Your Status:</b>\n"
        f"{status_line}\n\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
        f"ðŸ’µ <b>Price:</b> {PRICE_PER_GEN} ETB / generation\n"
        f"ðŸ“± <b>TeleBirr:</b> <code>{PAYMENT_PHONE}</code>\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n\n"
        "ðŸ‘‡ <b>Choose an option below to get started!</b>",
        reply_markup=user_menu(), parse_mode=ParseMode.HTML)

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  ðŸªª  GENERATE ID FLOW
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def start_generate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _db_upsert_user, u.id, u.username, u.full_name)

    if not await require_channel(update, context):
        return ConversationHandler.END

    can = await loop.run_in_executor(None, _db_can_generate, u.id)
    if not can:
        has_pending = await loop.run_in_executor(None, _db_has_pending, u.id)
        if has_pending:
            await update.message.reply_text(
                "â³ <b>Payment Under Review</b>\n\n"
                "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
                "ðŸ” Your payment screenshot is being\n"
                "   reviewed by our admin team.\n\n"
                "â±ï¸ Approval is usually within minutes.\n"
                "   You'll get a notification once approved!\n"
                "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”",
                parse_mode=ParseMode.HTML)
        else:
            await update.message.reply_text(
                "âŒ <b>Insufficient Balance</b>\n\n"
                "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
                f"ðŸ’° You need at least <b>{PRICE_PER_GEN} ETB</b>\n"
                "   to generate an ID card.\n\n"
                "ðŸ“± Tap <b>ðŸ’° Top Up</b> to add funds\n"
                f"   via TeleBirr: <code>{PAYMENT_PHONE}</code>\n"
                "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”",
                parse_mode=ParseMode.HTML)
        return ConversationHandler.END

    context.user_data.clear()
    await update.message.reply_text(
        "ðŸªª <b>Generate Fayda ID Card</b>\n\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
        "ðŸ“‹ <b>Step 1 of 3</b> â€” Enter your FCN\n\n"
        "ðŸ”¢ Please type your <b>16-digit</b>\n"
        "   Fayda ID Number (FCN):\n\n"
        "   Example: <code>1234567890123456</code>\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”",
        parse_mode=ParseMode.HTML, reply_markup=cancel_kb())
    return WAIT_ID

async def recv_id_number(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if text == "âŒ Cancel": return await _cancel(update, context)
    digits = re.sub(r"[\s\-]", "", text)
    if not digits.isdigit() or len(digits) != 16:
        await update.message.reply_text(
            "âš ï¸ <b>Invalid FCN Number</b>\n\n"
            "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
            "â— Your FCN must be <b>exactly 16 digits</b>.\n\n"
            "âœï¸ Please try again:\n"
            "   Example: <code>1234567890123456</code>\n"
            "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”",
            parse_mode=ParseMode.HTML)
        return WAIT_ID
    context.user_data["id_number"] = digits
    context.user_data["unique_id"] = digits
    await update.message.reply_text(
        "ðŸ” <b>Step 2 of 3</b> â€” CAPTCHA Verification\n\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
        "ðŸ¤– To verify you're human, type exactly:\n\n"
        "        <b>A</b>  â† Capital letter A\n\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”",
        parse_mode=ParseMode.HTML)
    return WAIT_CAPTCHA

async def recv_captcha(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if text == "âŒ Cancel": return await _cancel(update, context)
    id_number = context.user_data.get("id_number", "")
    msg = await update.message.reply_text(
        "â³ <b>Connecting to Fayda API...</b>\n\n"
        "ðŸ“¡ Sending OTP to your registered phone.\n"
        "   Please wait a moment... ðŸ”„")
    loop = asyncio.get_event_loop()
    try:
        token = await loop.run_in_executor(None, _api_verify, id_number, text)
        context.user_data["token"] = token
        await msg.edit_text(
            "ðŸ“± <b>OTP Sent Successfully!</b>\n\n"
            "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
            "ðŸ“‹ <b>Step 3 of 3</b> â€” Enter OTP\n\n"
            "âœ‰ï¸ Check your phone for the OTP\n"
            "   from Fayda and enter it below:\n"
            "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”",
            parse_mode=ParseMode.HTML)
        return WAIT_OTP
    except requests.HTTPError as e:
        code = e.response.status_code
        body = e.response.text[:200]
        if code in (401, 403):
            aid = get_admin_chat_id()
            if aid:
                await safe_send(context.bot, aid,
                    f"âš ï¸ <b>ðŸ”´ DD Token Expired!</b>\n\n"
                    f"ðŸ‘¤ User: {update.effective_user.full_name}\n"
                    f"   (@{update.effective_user.username})\n"
                    f"ðŸ”¢ Error: HTTP {code}\n\n"
                    f"ðŸ”§ Fix: <code>/set_ddtoken NEW_TOKEN</code>",
                    parse_mode=ParseMode.HTML)
            await msg.edit_text(
                "ðŸ”´ <b>System Token Expired</b>\n\n"
                "Our admin has been notified automatically.\n"
                "Please try again in a few minutes. ðŸ™")
        else:
            await msg.edit_text(
                f"âŒ <b>API Error (HTTP {code})</b>\n\n"
                f"Please check your ID number and try again.\n"
                f"<i>{body}</i>", parse_mode=ParseMode.HTML)
        return WAIT_ID
    except requests.RequestException as e:
        await msg.edit_text(
            f"ðŸŒ <b>Connection Error</b>\n\n"
            f"Network issue. Please try again.\n<i>{str(e)[:150]}</i>",
            parse_mode=ParseMode.HTML)
        return WAIT_CAPTCHA
    except Exception as e:
        log.exception("captcha error")
        await msg.edit_text(f"âŒ Unexpected error: {str(e)[:200]}")
        return WAIT_ID

async def recv_otp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if text == "âŒ Cancel": return await _cancel(update, context)
    token = context.user_data.get("token", "")
    unique_id = context.user_data.get("unique_id", "")
    if not token or not unique_id:
        await update.message.reply_text("âš ï¸ Session expired. Please start over with /start.")
        return await _cancel(update, context)
    msg = await update.message.reply_text(
        "âš™ï¸ <b>Generating your ID Card...</b>\n\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
        "ðŸ” Validating OTP...\n"
        "ðŸ“¥ Fetching your Fayda data...\n"
        "ðŸŽ¨ Rendering ID card...\n\n"
        "â±ï¸ This may take 30â€“60 seconds\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”")
    loop = asyncio.get_event_loop()
    try:
        api_data = await loop.run_in_executor(None, _api_validate_otp, text, unique_id, token)
        api_data["uniqueId"] = unique_id
        png_bytes = await loop.run_in_executor(None, merge_to_template, api_data, unique_id)
        deduct_type, remaining = await loop.run_in_executor(None, _db_deduct, update.effective_user.id)
        if deduct_type == "trial":
            bal_note = (
                f"ðŸŽ Free trial used! <b>{remaining}</b> trial(s) remaining."
                if remaining > 0 else
                "ðŸŽ Last free trial used.\nTap ðŸ’° Top Up to continue!"
            )
        else:
            gens_left = remaining // PRICE_PER_GEN
            bal_note = f"ðŸ’³ Wallet: <b>{remaining} ETB</b>  ({gens_left} generation(s) left)"

        await msg.delete()
        await update.message.reply_photo(
            photo=io.BytesIO(png_bytes),
            caption=(
                "âœ… <b>Your Fayda ID Card is Ready!</b>\n\n"
                "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
                f"{bal_note}\n\n"
                "ðŸ–¨ï¸ Want a print-ready version?\n"
                "   Tap <b>ðŸ–¨ï¸ A4 Converter</b> and upload this image!\n\n"
                f"ðŸ“ž Support: @{ADMIN_USERNAME}\n"
                "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”"
            ),
            parse_mode=ParseMode.HTML)

        kb = admin_menu() if is_admin(update) else user_menu()
        await update.message.reply_text("ðŸ‘‡ What would you like to do next?", reply_markup=kb)
        return ConversationHandler.END
    except requests.HTTPError as e:
        code = e.response.status_code
        if code in (401, 403):
            await msg.edit_text("âŒ OTP expired or invalid.\nPlease start over with /start.")
        else:
            await msg.edit_text(f"âŒ Validation failed (HTTP {code}).\nCheck OTP and try again.")
        return ConversationHandler.END
    except Exception as e:
        log.exception("OTP/ID generation error")
        await msg.edit_text(f"âŒ Error generating ID: {str(e)[:300]}\n\nPlease try again.")
        return ConversationHandler.END

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  ðŸ’°  TOP UP FLOW
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def start_topup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _db_upsert_user, u.id, u.username, u.full_name)
    has_pending = await loop.run_in_executor(None, _db_has_pending, u.id)
    if has_pending:
        await update.message.reply_text(
            "â³ <b>Payment Still Pending</b>\n\n"
            "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
            "ðŸ” You already have a payment under review.\n\n"
            "â±ï¸ Please wait for admin approval.\n"
            "   You'll be notified once it's done!\n"
            "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”",
            parse_mode=ParseMode.HTML)
        return ConversationHandler.END

    await update.message.reply_text(
        "ðŸ’° <b>Top Up Your Wallet</b>\n\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
        f"ðŸ“Œ <b>Step 1:</b> Send ETB to:\n"
        f"   ðŸ“± TeleBirr: <code>{PAYMENT_PHONE}</code>\n\n"
        f"   â€¢ Minimum: <b>{PRICE_PER_GEN} ETB</b> = 1 ID card\n"
        f"   â€¢ 100 ETB = 2 cards | 150 ETB = 3 cards\n\n"
        f"ðŸ“Œ <b>Step 2:</b> Screenshot the confirmation\n\n"
        f"ðŸ“Œ <b>Step 3:</b> Send the screenshot here ðŸ‘‡\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
        "âš¡ Approval is usually within minutes!",
        parse_mode=ParseMode.HTML, reply_markup=cancel_kb())
    return WAIT_SCREENSHOT

async def recv_screenshot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text and update.message.text.strip() == "âŒ Cancel":
        return await _cancel(update, context)
    if not update.message.photo:
        await update.message.reply_text(
            "ðŸ“¸ <b>Screenshot Required</b>\n\n"
            "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
            "Please send a <b>photo/screenshot</b> of your\n"
            "TeleBirr payment confirmation.\n\n"
            "ðŸ“± Take a screenshot â†’ Send it here\n"
            "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”",
            parse_mode=ParseMode.HTML)
        return WAIT_SCREENSHOT

    u = update.effective_user
    photo = update.message.photo[-1]
    file_id = photo.file_id
    loop = asyncio.get_event_loop()
    amount = PRICE_PER_GEN
    caption = (update.message.caption or "").strip()
    if caption.isdigit():
        amount = max(PRICE_PER_GEN, int(caption))

    pid = await loop.run_in_executor(None, _db_add_payment, u.id, u.username, u.full_name, amount, file_id)
    admin_id = get_admin_chat_id()
    if admin_id:
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("âœ… Approve", callback_data=f"pay_ok:{pid}"),
            InlineKeyboardButton("âŒ Reject", callback_data=f"pay_no:{pid}"),
        ]])
        try:
            await context.bot.send_photo(admin_id, photo=file_id,
                caption=(
                    f"ðŸ”” <b>New Payment Request #{pid}</b>\n\n"
                    f"ðŸ‘¤ {u.full_name} (@{u.username or 'N/A'})\n"
                    f"ðŸ†” Chat: <code>{u.id}</code>\n"
                    f"ðŸ’µ Amount: <b>{amount} ETB</b>\n"
                    f"ðŸ“… {datetime.now().strftime('%Y-%m-%d %H:%M')}"
                ),
                reply_markup=kb, parse_mode=ParseMode.HTML)
        except TelegramError as e:
            log.warning(f"Admin notify failed: {e}")

    await update.message.reply_text(
        "âœ… <b>Payment Screenshot Received!</b>\n\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
        f"ðŸ“‹ Reference #: <b>{pid}</b>\n"
        f"ðŸ’µ Amount: <b>{amount} ETB</b>\n\n"
        "â³ Waiting for admin approval...\n"
        "   ðŸ”” You'll be notified automatically!\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”",
        parse_mode=ParseMode.HTML, reply_markup=user_menu())
    return ConversationHandler.END

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  ðŸ–¨ï¸  A4 CONVERTER FLOW  (all users, no size restriction)
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def start_a4_convert(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _db_upsert_user, u.id, u.username, u.full_name)

    context.user_data["a4_images"] = []
    context.user_data["a4_flip"] = False

    await update.message.reply_text(
        "ðŸ–¨ï¸ <b>A4 PVC Card Converter</b>\n\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
        "ðŸ“ Creates print-ready A4 layout with:\n"
        "   âœ‚ï¸ Crop marks for precise cutting\n"
        "   âŠ• Center alignment guides\n"
        "   ðŸ—‚ï¸ Up to 5 cards per A4 page\n"
        "   ðŸ“„ Output: PDF + PNG (300 DPI)\n\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
        "âš ï¸ <b>IMPORTANT:</b>\n"
        "   ðŸ“² Upload only ID card images\n"
        "   <b>downloaded from this bot</b>.\n"
        "   Other images won't fit the template\n"
        "   (must be exactly 2191Ã—667 px).\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n\n"
        "ðŸ“¤ Send your card image(s) now:",
        parse_mode=ParseMode.HTML,
        reply_markup=a4_collect_kb())
    return WAIT_A4_IMAGES

async def recv_a4_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip() if update.message.text else ""

    if text == "âŒ Cancel":
        context.user_data.pop("a4_images", None)
        kb = admin_menu() if is_admin(update) else user_menu()
        await update.message.reply_text("âŒ Cancelled.", reply_markup=kb)
        return ConversationHandler.END

    if text == "âœ… Done â€” Generate A4":
        images_data = context.user_data.get("a4_images", [])
        if not images_data:
            await update.message.reply_text(
                "âš ï¸ <b>No Images Yet!</b>\n\n"
                "Please send at least one ID card image\n"
                "downloaded from this bot first.",
                parse_mode=ParseMode.HTML)
            return WAIT_A4_IMAGES

        # Ask about flip
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("â†”ï¸ Yes, Flip Horizontally", callback_data="a4_flip_yes"),
            InlineKeyboardButton("âž¡ï¸ No, Keep Normal", callback_data="a4_flip_no"),
        ]])
        await update.message.reply_text(
            "â†”ï¸ <b>Horizontal Flip Option</b>\n\n"
            "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
            f"ðŸ“¦ {len(images_data)} image(s) ready to process.\n\n"
            "ðŸ”„ Do you want to <b>flip the cards\n"
            "   horizontally</b> before printing?\n\n"
            "   <i>(Useful for double-sided PVC printing)</i>\n"
            "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”",
            parse_mode=ParseMode.HTML,
            reply_markup=kb)
        return WAIT_A4_FLIP

    # Receiving photo
    if update.message.photo or update.message.document:
        if update.message.photo:
            file_obj = await context.bot.get_file(update.message.photo[-1].file_id)
        else:
            file_obj = await context.bot.get_file(update.message.document.file_id)

        buf = io.BytesIO()
        await file_obj.download_to_memory(buf)
        buf.seek(0)

        try:
            img = Image.open(buf)
            w, h = img.size
            if (w, h) != (CARD_WIDTH, CARD_HEIGHT):
                await update.message.reply_text(
                    "âš ï¸ <b>Wrong Image Size â€” Skipped!</b>\n\n"
                    "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
                    f"âŒ Your image: <b>{w}Ã—{h} px</b>\n"
                    f"âœ… Required:   <b>{CARD_WIDTH}Ã—{CARD_HEIGHT} px</b>\n\n"
                    "ðŸ”” <b>Only use ID card images downloaded\n"
                    "   directly from this bot.</b>\n\n"
                    "   Other images will not fit the\n"
                    "   official Fayda card template.\n"
                    "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”",
                    parse_mode=ParseMode.HTML)
                return WAIT_A4_IMAGES

            buf.seek(0)
            context.user_data.setdefault("a4_images", []).append(buf.read())
            count = len(context.user_data["a4_images"])
            pages_needed = -(-count // MAX_PER_PAGE)  # ceiling division
            await update.message.reply_text(
                f"âœ… <b>Image {count} Added!</b>\n\n"
                f"â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
                f"ðŸ“¦ Cards collected: <b>{count}</b>\n"
                f"ðŸ“„ A4 pages needed: <b>{pages_needed}</b>\n\n"
                f"{'Send more images or tap âœ… Done!' if count < MAX_PER_PAGE * 10 else 'ðŸ“‹ That\\'s a big batch!'}\n"
                f"â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”",
                parse_mode=ParseMode.HTML)
        except Exception as e:
            await update.message.reply_text(f"âš ï¸ Could not read image: {str(e)[:100]}")
        return WAIT_A4_IMAGES

    await update.message.reply_text(
        "ðŸ“¤ Please <b>send a photo</b> or document,\n"
        "or tap <b>âœ… Done</b> to generate the A4 layout.",
        parse_mode=ParseMode.HTML)
    return WAIT_A4_IMAGES

async def cb_a4_flip(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    mirror = query.data == "a4_flip_yes"
    images_data = context.user_data.get("a4_images", [])

    flip_label = "â†”ï¸ Horizontal flip: ON" if mirror else "âž¡ï¸ Horizontal flip: OFF"

    await query.edit_message_text(
        f"âš™ï¸ <b>Generating A4 Layout...</b>\n\n"
        f"â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
        f"ðŸ–¼ï¸ Processing <b>{len(images_data)}</b> card(s)...\n"
        f"{flip_label}\n\n"
        f"ðŸ“ Arranging layout...\n"
        f"âœ‚ï¸ Adding crop marks...\n"
        f"ðŸ“„ Exporting PDF + PNG...\n"
        f"â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”",
        parse_mode=ParseMode.HTML)

    loop = asyncio.get_event_loop()

    def _build():
        imgs = [Image.open(io.BytesIO(b)) for b in images_data]
        return generate_a4_pages(imgs, mirror=mirror)

    try:
        pages, pdf_path, png_paths = await loop.run_in_executor(None, _build)
        if not pages:
            await context.bot.send_message(
                update.effective_chat.id,
                "âŒ No valid images found. Please check sizes.",
                parse_mode=ParseMode.HTML)
            context.user_data.pop("a4_images", None)
            kb = admin_menu() if is_admin(update) else user_menu()
            await context.bot.send_message(update.effective_chat.id, "Back to menu.", reply_markup=kb)
            return ConversationHandler.END

        # Send PDF
        with open(pdf_path, "rb") as f:
            await context.bot.send_document(
                update.effective_chat.id,
                document=f,
                filename="Fayda_A4_PVC_READY.pdf",
                caption=(
                    "âœ… <b>A4 Print-Ready PDF!</b>\n\n"
                    "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
                    f"ðŸ“„ Pages: <b>{len(pages)}</b>\n"
                    f"ðŸªª Cards: <b>{len(images_data)}</b>\n"
                    f"{flip_label}\n"
                    f"ðŸ–¨ï¸ Resolution: <b>300 DPI</b>\n\n"
                    "ðŸ“‹ Send to your PVC card printer!\n"
                    "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”"
                ),
                parse_mode=ParseMode.HTML)

        # Send PNG pages
        for i, png_path in enumerate(png_paths, 1):
            with open(png_path, "rb") as f:
                await context.bot.send_document(
                    update.effective_chat.id,
                    document=f,
                    filename=f"A4_Page_{i}.png",
                    caption=f"ðŸ–¼ï¸ <b>Page {i} of {len(png_paths)}</b> â€” PNG (300 DPI)",
                    parse_mode=ParseMode.HTML)

    except Exception as e:
        log.exception("A4 generation error")
        await context.bot.send_message(
            update.effective_chat.id,
            f"âŒ <b>Error generating A4:</b>\n<i>{str(e)[:300]}</i>",
            parse_mode=ParseMode.HTML)

    context.user_data.pop("a4_images", None)
    kb = admin_menu() if is_admin(update) else user_menu()
    await context.bot.send_message(
        update.effective_chat.id,
        "ðŸŽ‰ <b>Done!</b> Your print files are ready above ðŸ‘†",
        parse_mode=ParseMode.HTML,
        reply_markup=kb)
    return ConversationHandler.END

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  ðŸ’³  PAYMENT CALLBACKS
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def cb_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if not is_admin(update):
        await query.answer("â›” Admin only!", show_alert=True); return

    action, pid_str = query.data.split(":", 1)
    pid = int(pid_str)
    loop = asyncio.get_event_loop()
    payment = await loop.run_in_executor(None, _db_get_payment, pid)
    if not payment:
        await query.edit_message_caption("â“ Payment not found."); return
    if payment["status"] != "pending":
        await query.edit_message_caption(f"â„¹ï¸ Payment #{pid} already {payment['status']}."); return

    admin_name = update.effective_user.username or str(update.effective_user.id)

    if action == "pay_ok":
        amount = payment["amount"]
        await loop.run_in_executor(None, _db_update_payment, pid, "approved", admin_name)
        await loop.run_in_executor(None, _db_add_wallet, payment["chat_id"], amount)
        gens = amount // PRICE_PER_GEN
        await safe_send(context.bot, payment["chat_id"],
            f"ðŸŽ‰ <b>Payment Approved!</b>\n\n"
            f"â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
            f"âœ… <b>{amount} ETB</b> added to your wallet!\n"
            f"ðŸªª You can now generate <b>{gens}</b> ID card(s)\n\n"
            f"ðŸ‘‡ Tap <b>ðŸªª Generate ID Card</b> to start!\n"
            f"â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”",
            parse_mode=ParseMode.HTML)
        await query.edit_message_caption(
            f"âœ… <b>APPROVED â€” Payment #{pid}</b>\n\n"
            f"ðŸ‘¤ {payment['full_name']} (@{payment['username']})\n"
            f"ðŸ’µ {amount} ETB â†’ +{gens} generation(s)\n"
            f"ðŸ‘‘ By: @{admin_name}")

    elif action == "pay_no":
        await loop.run_in_executor(None, _db_update_payment, pid, "rejected", admin_name)
        await safe_send(context.bot, payment["chat_id"],
            f"âŒ <b>Payment Rejected</b>\n\n"
            f"â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
            f"ðŸ“‹ Reference #: {pid}\n\n"
            f"If you think this is a mistake,\n"
            f"please contact @{ADMIN_USERNAME} directly.\n"
            f"â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”",
            parse_mode=ParseMode.HTML)
        await query.edit_message_caption(
            f"âŒ <b>REJECTED â€” Payment #{pid}</b>\n\n"
            f"ðŸ‘¤ {payment['full_name']} (@{payment['username']})\n"
            f"ðŸ’µ {payment['amount']} ETB\n"
            f"ðŸ‘‘ By: @{admin_name}")

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  ðŸ‘‘  ADMIN HANDLERS
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def admin_pending(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update): return
    loop = asyncio.get_event_loop()
    payments = await loop.run_in_executor(None, _db_pending_payments)
    if not payments:
        await update.message.reply_text(
            "âœ… <b>All Clear!</b>\n\nNo pending payments at this time. ðŸŽ‰",
            parse_mode=ParseMode.HTML); return
    await update.message.reply_text(
        f"ðŸ“‹ <b>{len(payments)} Pending Payment(s)</b>",
        parse_mode=ParseMode.HTML)
    for p in payments:
        text = (
            f"ðŸ”” <b>Payment #{p['id']}</b>\n"
            f"â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
            f"ðŸ‘¤ {p['full_name']} (@{p['username'] or 'N/A'})\n"
            f"ðŸ†” Chat: <code>{p['chat_id']}</code>\n"
            f"ðŸ’µ Amount: <b>{p['amount']} ETB</b>\n"
            f"ðŸ“… {p['created_at']}"
        )
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("âœ… Approve", callback_data=f"pay_ok:{p['id']}"),
            InlineKeyboardButton("âŒ Reject", callback_data=f"pay_no:{p['id']}"),
        ]])
        if p["screenshot_id"]:
            try:
                await context.bot.send_photo(update.effective_chat.id,
                    photo=p["screenshot_id"], caption=text, reply_markup=kb, parse_mode=ParseMode.HTML)
            except:
                await update.message.reply_text(text, reply_markup=kb, parse_mode=ParseMode.HTML)
        else:
            await update.message.reply_text(text, reply_markup=kb, parse_mode=ParseMode.HTML)

async def admin_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update): return
    loop = asyncio.get_event_loop()
    tu, tg, pp, tr = await loop.run_in_executor(None, _db_stats)
    await update.message.reply_text(
        "ðŸ“ˆ <b>Bot Statistics</b>\n\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
        f"ðŸ‘¥ Total Users:       <b>{tu}</b>\n"
        f"ðŸªª Total Generations: <b>{tg}</b>\n"
        f"â³ Pending Payments:  <b>{pp}</b>\n"
        f"ðŸ’° Total Revenue:     <b>{tr} ETB</b>\n"
        f"â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
        f"ðŸ’¡ Avg Revenue/User: <b>{round(tr/tu) if tu else 0} ETB</b>",
        parse_mode=ParseMode.HTML)

async def admin_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update): return
    loop = asyncio.get_event_loop()
    users = await loop.run_in_executor(None, _db_all_users, 25)
    if not users:
        await update.message.reply_text("No users yet."); return
    lines = ["ðŸ‘¥ <b>Recent Users (Top 25)</b>\nâ”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"]
    for u in users:
        trials_left = max(0, FREE_TRIALS - u["trials_used"])
        gens = u["wallet"] // PRICE_PER_GEN
        lines.append(
            f"â€¢ <b>{u['full_name']}</b> (@{u['username'] or 'N/A'})\n"
            f"  ðŸ†” <code>{u['chat_id']}</code> | ðŸ’³ {u['wallet']} ETB ({gens}gen) | ðŸŽ {trials_left} trial")
    msg = "\n".join(lines)
    if len(msg) > 4000:
        for i in range(0, len(lines), 10):
            await update.message.reply_text("\n".join(lines[i:i+10]), parse_mode=ParseMode.HTML)
    else:
        await update.message.reply_text(msg, parse_mode=ParseMode.HTML)

async def start_edit_wallet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update): return ConversationHandler.END
    await update.message.reply_text(
        "âœï¸ <b>Edit User Wallet</b>\n\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
        "Format: <code>CHAT_ID AMOUNT</code>\n\n"
        "Examples:\n"
        "â€¢ <code>123456789 200</code>  â†’ set to 200 ETB\n"
        "â€¢ <code>123456789 +100</code> â†’ add 100 ETB\n"
        "â€¢ <code>123456789 -50</code>  â†’ subtract 50 ETB\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”",
        parse_mode=ParseMode.HTML, reply_markup=cancel_kb())
    return WAIT_EDIT_CREDITS

async def recv_edit_wallet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update): return ConversationHandler.END
    text = update.message.text.strip()
    if text == "âŒ Cancel":
        await update.message.reply_text("Cancelled.", reply_markup=admin_menu())
        return ConversationHandler.END
    try:
        parts = text.split()
        if len(parts) < 2: raise ValueError()
        chat_id = int(parts[0])
        amount_str = parts[1]
        loop = asyncio.get_event_loop()
        user = await loop.run_in_executor(None, _db_get_user, chat_id)
        if not user:
            await update.message.reply_text("âŒ User not found. Check Chat ID.")
            return WAIT_EDIT_CREDITS
        if amount_str.startswith("+"):
            amt = int(amount_str[1:]); new_bal = user["wallet"] + amt; action = f"âž• Added {amt} ETB"
        elif amount_str.startswith("-"):
            amt = int(amount_str[1:]); new_bal = max(0, user["wallet"] - amt); action = f"âž– Subtracted {amt} ETB"
        else:
            new_bal = int(amount_str); action = f"ðŸ“Œ Set to {new_bal} ETB"
        await loop.run_in_executor(None, _db_set_wallet, chat_id, new_bal)
        gens = new_bal // PRICE_PER_GEN
        await update.message.reply_text(
            f"âœ… <b>Wallet Updated!</b>\n\n"
            f"â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
            f"ðŸ‘¤ {user['full_name']} (@{user['username'] or 'N/A'})\n"
            f"ðŸ”§ {action}\n"
            f"ðŸ’³ New Balance: <b>{new_bal} ETB</b> ({gens} gen)\n"
            f"â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”",
            parse_mode=ParseMode.HTML, reply_markup=admin_menu())
        await safe_send(context.bot, chat_id,
            f"ðŸ’³ <b>Wallet Updated!</b>\n\n"
            f"â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
            f"New balance: <b>{new_bal} ETB</b>\n"
            f"ðŸªª Can generate: <b>{gens}</b> ID card(s)\n"
            f"â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”",
            parse_mode=ParseMode.HTML)
        return ConversationHandler.END
    except:
        await update.message.reply_text(
            "âš ï¸ Invalid format. Use:\n<code>CHAT_ID AMOUNT</code>", parse_mode=ParseMode.HTML)
        return WAIT_EDIT_CREDITS

async def start_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update): return ConversationHandler.END
    await update.message.reply_text(
        "ðŸ“£ <b>Broadcast Message</b>\n\n"
        "Type your message to send to all users:",
        parse_mode=ParseMode.HTML, reply_markup=cancel_kb())
    return WAIT_BROADCAST

async def recv_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update): return ConversationHandler.END
    text = update.message.text.strip()
    if text == "âŒ Cancel":
        await update.message.reply_text("Cancelled.", reply_markup=admin_menu())
        return ConversationHandler.END
    loop = asyncio.get_event_loop()
    chat_ids = await loop.run_in_executor(None, _db_get_all_chat_ids)
    sent = failed = 0
    status_msg = await update.message.reply_text(
        f"ðŸ“£ Broadcasting to <b>{len(chat_ids)}</b> users...",
        parse_mode=ParseMode.HTML)
    for cid in chat_ids:
        try:
            await context.bot.send_message(cid,
                f"ðŸ“¢ <b>Message from Fayda ID Bot</b>\n\n"
                f"â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
                f"{text}\n"
                f"â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”",
                parse_mode=ParseMode.HTML)
            sent += 1
        except: failed += 1
        await asyncio.sleep(0.05)
    await status_msg.edit_text(
        f"ðŸ“£ <b>Broadcast Complete!</b>\n\n"
        f"âœ… Delivered: <b>{sent}</b>\n"
        f"âŒ Failed: <b>{failed}</b>",
        parse_mode=ParseMode.HTML, reply_markup=admin_menu())
    return ConversationHandler.END

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  ðŸ’³  WALLET & SUPPORT
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def show_wallet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _db_upsert_user, u.id, u.username, u.full_name)
    user = await loop.run_in_executor(None, _db_get_user, u.id)
    trials_left = max(0, FREE_TRIALS - user["trials_used"])
    gens = user["wallet"] // PRICE_PER_GEN
    total_gens = trials_left + gens
    status = "ðŸŸ¢ Ready to generate!" if total_gens > 0 else "ðŸ”´ Add funds to generate"
    await update.message.reply_text(
        f"ðŸ’³ <b>Your Wallet</b>\n\n"
        f"â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
        f"ðŸ‘¤ {u.full_name}\n\n"
        f"ðŸŽ Free Trials:   <b>{trials_left}</b> remaining\n"
        f"ðŸ’° Balance:       <b>{user['wallet']} ETB</b>\n"
        f"ðŸªª Can Generate:  <b>{total_gens}</b> ID card(s)\n\n"
        f"{status}\n"
        f"â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
        f"ðŸ’µ Rate: {PRICE_PER_GEN} ETB per generation",
        parse_mode=ParseMode.HTML)

async def show_support(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "ðŸ“ž <b>Support Center</b>\n\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
        f"ðŸ’¬ Admin: @{ADMIN_USERNAME}\n\n"
        "Common issues:\n"
        f"â€¢ ðŸ’³ Payment not approved â†’ Send screenshot to admin\n"
        f"â€¢ ðŸªª ID generation failed â†’ Try /start again\n"
        f"â€¢ ðŸ’° Wallet issue â†’ Contact @{ADMIN_USERNAME}\n"
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
        "â±ï¸ Response time: Usually within minutes",
        parse_mode=ParseMode.HTML)

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  ðŸ”§  ADMIN COMMANDS
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def cmd_set_ddtoken(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        await update.message.reply_text("â›” Admin only."); return
    if not context.args:
        await update.message.reply_text("Usage: /set_ddtoken YOUR_TOKEN"); return
    _db_set_setting("dd_token", " ".join(context.args).strip())
    await update.message.reply_text("âœ… DD Token updated successfully!")

async def cmd_get_ddtoken(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update): return
    t = _db_get_setting("dd_token")
    await update.message.reply_text(
        f"ðŸ”‘ Current DD Token:\n<code>{t or 'Not set'}</code>",
        parse_mode=ParseMode.HTML)

async def cmd_addwallet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update): return
    try:
        chat_id = int(context.args[0]); amount = int(context.args[1])
        loop = asyncio.get_event_loop()
        user = await loop.run_in_executor(None, _db_get_user, chat_id)
        if not user:
            await update.message.reply_text("âŒ User not found."); return
        await loop.run_in_executor(None, _db_add_wallet, chat_id, amount)
        new_bal = user["wallet"] + amount
        await update.message.reply_text(
            f"âœ… Added {amount} ETB to {user['full_name']}.\nNew balance: {new_bal} ETB")
        await safe_send(context.bot, chat_id,
            f"ðŸ’³ Admin added <b>{amount} ETB</b> to your wallet!\n"
            f"New balance: <b>{new_bal} ETB</b>",
            parse_mode=ParseMode.HTML)
    except:
        await update.message.reply_text("Usage: /addwallet CHAT_ID AMOUNT")

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  âŒ  CANCEL
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def _cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    kb = admin_menu() if is_admin(update) else user_menu()
    await update.message.reply_text("âŒ Operation cancelled.", reply_markup=kb)
    return ConversationHandler.END

async def cmd_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    return await _cancel(update, context)

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  ðŸ”€  MESSAGE ROUTER
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def route_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text: return
    u = update.effective_user
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _db_upsert_user, u.id, u.username, u.full_name)
    text = update.message.text.strip()
    if   text == "ðŸ’³ My Wallet":                              await show_wallet(update, context)
    elif text == "ðŸ“ž Support":                                await show_support(update, context)
    elif text == "ðŸ“‹ Pending Payments" and is_admin(update):  await admin_pending(update, context)
    elif text == "ðŸ‘¥ Users"           and is_admin(update):   await admin_users(update, context)
    elif text == "ðŸ“ˆ Stats"           and is_admin(update):   await admin_stats(update, context)
    else:
        kb = admin_menu() if is_admin(update) else user_menu()
        await update.message.reply_text(
            "ðŸ‘‡ Please use the menu buttons below.",
            reply_markup=kb)

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  ðŸ›¡ï¸  ERROR HANDLER
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    log.error("Unhandled exception:", exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "âš ï¸ <b>Something went wrong.</b>\n\n"
                "Please try again or use /start.",
                parse_mode=ParseMode.HTML)
        except: pass

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  ðŸš€  BUILD & RUN
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
def build_app():
    init_db()
    app = (
        ApplicationBuilder()
        .token(BOT_TOKEN)
        .concurrent_updates(True)
        .connection_pool_size(16)
        .connect_timeout(30)
        .read_timeout(30)
        .write_timeout(30)
        .build()
    )

    gen_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex(r"^ðŸªª Generate ID Card$"), start_generate)],
        states={
            WAIT_ID:      [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_id_number)],
            WAIT_CAPTCHA: [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_captcha)],
            WAIT_OTP:     [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_otp)],
        },
        fallbacks=[CommandHandler("cancel", cmd_cancel), MessageHandler(filters.Regex(r"^âŒ Cancel$"), cmd_cancel)],
        allow_reentry=True, conversation_timeout=300,
    )

    topup_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex(r"^ðŸ’° Top Up$"), start_topup)],
        states={
            WAIT_SCREENSHOT: [
                MessageHandler(filters.PHOTO, recv_screenshot),
                MessageHandler(filters.TEXT & ~filters.COMMAND, recv_screenshot),
            ],
        },
        fallbacks=[CommandHandler("cancel", cmd_cancel), MessageHandler(filters.Regex(r"^âŒ Cancel$"), cmd_cancel)],
        allow_reentry=True, conversation_timeout=180,
    )

    edit_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex(r"^âœï¸ Edit Wallet$"), start_edit_wallet)],
        states={WAIT_EDIT_CREDITS: [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_edit_wallet)]},
        fallbacks=[CommandHandler("cancel", cmd_cancel), MessageHandler(filters.Regex(r"^âŒ Cancel$"), cmd_cancel)],
        allow_reentry=True,
    )

    broadcast_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex(r"^ðŸ“£ Broadcast$"), start_broadcast)],
        states={WAIT_BROADCAST: [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_broadcast)]},
        fallbacks=[CommandHandler("cancel", cmd_cancel), MessageHandler(filters.Regex(r"^âŒ Cancel$"), cmd_cancel)],
        allow_reentry=True,
    )

    a4_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex(r"^ðŸ–¨ï¸ A4 Converter$"), start_a4_convert)],
        states={
            WAIT_A4_IMAGES: [
                MessageHandler(filters.PHOTO | filters.Document.ALL, recv_a4_image),
                MessageHandler(filters.TEXT & ~filters.COMMAND, recv_a4_image),
            ],
            WAIT_A4_FLIP: [],  # handled via callback
        },
        fallbacks=[CommandHandler("cancel", cmd_cancel), MessageHandler(filters.Regex(r"^âŒ Cancel$"), cmd_cancel)],
        allow_reentry=True, conversation_timeout=600,
    )

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("cancel", cmd_cancel))
    app.add_handler(CommandHandler("set_ddtoken", cmd_set_ddtoken))
    app.add_handler(CommandHandler("get_ddtoken", cmd_get_ddtoken))
    app.add_handler(CommandHandler("addwallet", cmd_addwallet))
    app.add_handler(gen_conv)
    app.add_handler(topup_conv)
    app.add_handler(edit_conv)
    app.add_handler(broadcast_conv)
    app.add_handler(a4_conv)
    app.add_handler(CallbackQueryHandler(cb_payment,     pattern=r"^pay_(ok|no):\d+$"))
    app.add_handler(CallbackQueryHandler(cb_check_channel, pattern=r"^check_channel$"))
    app.add_handler(CallbackQueryHandler(cb_a4_flip,     pattern=r"^a4_flip_(yes|no)$"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, route_message))
    app.add_error_handler(error_handler)
    return app

def main():
    log.info("â•”â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•—")
    log.info("â•‘  ðŸ‡ªðŸ‡¹ Fayda ID Bot â€” Starting...  â•‘")
    log.info("â•šâ•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•")
    log.info(f"  ðŸ‘‘ Admin: @{ADMIN_USERNAME}")
    log.info(f"  ðŸ“± Payment: {PAYMENT_PHONE}")
    log.info(f"  ðŸ’µ Price: {PRICE_PER_GEN} ETB/gen | ðŸŽ Trials: {FREE_TRIALS}")
    build_app().run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)

if __name__ == "__main__":
    main()
