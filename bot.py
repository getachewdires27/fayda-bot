# -*- coding: utf-8 -*-
"""
Fayda ID Telegram Bot â€“ Production Version
Features:
  - 2 free trials per user
  - Screenshot-based payment proof (50 ETB â†’ 0914973934)
  - Admin @hdtecs approves/rejects payments, edits wallet
  - Wallet system: 50 birr deducted per conversion
  - Concurrent multi-user support via asyncio (no slowdown)
  - Zero crash design with full error handling
  - A4 PVC ID Card generation (from app2.py)
"""

import os
import io
import re
import json
import logging
import sqlite3
import asyncio
from datetime import datetime
from contextlib import asynccontextmanager

import requests
from PIL import Image, ImageDraw
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    ReplyKeyboardMarkup, KeyboardButton
)
from telegram.ext import (
    Application, ApplicationBuilder, CommandHandler, MessageHandler,
    CallbackQueryHandler, ConversationHandler, ContextTypes, filters
)
from telegram.constants import ParseMode
from telegram.error import TelegramError

# â”€â”€â”€ Import ID card generator from app.py â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
from app import merge_to_template

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#  A4 CONVERSION  (from app2.py â€” unchanged)
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
A4_WIDTH = 2480
A4_HEIGHT = 3508

CARD_WIDTH = 2191
CARD_HEIGHT = 667

MAX_PER_PAGE = 5
DPI = 300

OUTPUT_FOLDER = "output"

CROP_LENGTH = 40
CROP_WIDTH = 3
CROP_OFFSET = 15
CENTER_MARK_LENGTH = 80

os.makedirs(OUTPUT_FOLDER, exist_ok=True)


def draw_crop_marks(draw, x, y):
    draw.line((x - CROP_OFFSET, y - CROP_LENGTH, x - CROP_OFFSET, y - CROP_OFFSET), fill="black", width=CROP_WIDTH)
    draw.line((x - CROP_LENGTH, y - CROP_OFFSET, x - CROP_OFFSET, y - CROP_OFFSET), fill="black", width=CROP_WIDTH)
    draw.line((x + CARD_WIDTH + CROP_OFFSET, y - CROP_LENGTH, x + CARD_WIDTH + CROP_OFFSET, y - CROP_OFFSET), fill="black", width=CROP_WIDTH)
    draw.line((x + CARD_WIDTH + CROP_OFFSET, y - CROP_OFFSET, x + CARD_WIDTH + CROP_LENGTH, y - CROP_OFFSET), fill="black", width=CROP_WIDTH)
    draw.line((x - CROP_OFFSET, y + CARD_HEIGHT + CROP_OFFSET, x - CROP_OFFSET, y + CARD_HEIGHT + CROP_LENGTH), fill="black", width=CROP_WIDTH)
    draw.line((x - CROP_LENGTH, y + CARD_HEIGHT + CROP_OFFSET, x - CROP_OFFSET, y + CARD_HEIGHT + CROP_OFFSET), fill="black", width=CROP_WIDTH)
    draw.line((x + CARD_WIDTH + CROP_OFFSET, y + CARD_HEIGHT + CROP_OFFSET, x + CARD_WIDTH + CROP_OFFSET, y + CARD_HEIGHT + CROP_LENGTH), fill="black", width=CROP_WIDTH)
    draw.line((x + CARD_WIDTH + CROP_OFFSET, y + CARD_HEIGHT + CROP_OFFSET, x + CARD_WIDTH + CROP_LENGTH, y + CARD_HEIGHT + CROP_OFFSET), fill="black", width=CROP_WIDTH)


def draw_center_marks(draw):
    center_x = A4_WIDTH // 2
    center_y = A4_HEIGHT // 2
    draw.line((center_x, 0, center_x, CENTER_MARK_LENGTH), fill="black", width=CROP_WIDTH)
    draw.line((center_x, A4_HEIGHT - CENTER_MARK_LENGTH, center_x, A4_HEIGHT), fill="black", width=CROP_WIDTH)
    draw.line((0, center_y, CENTER_MARK_LENGTH, center_y), fill="black", width=CROP_WIDTH)
    draw.line((A4_WIDTH - CENTER_MARK_LENGTH, center_y, A4_WIDTH, center_y), fill="black", width=CROP_WIDTH)


def generate_a4_pages(images, mirror=False):
    """
    Takes a list of PIL Images (2191x667), returns (pages, pdf_path, png_paths).
    Exactly the logic from app2.py.
    """
    processed = []
    for img in images:
        img = img.convert("RGB")
        if img.size == (CARD_WIDTH, CARD_HEIGHT):
            if mirror:
                img = img.transpose(Image.FLIP_LEFT_RIGHT)
            processed.append(img)

    if not processed:
        return [], None, []

    pages = []
    png_paths = []
    left_margin = (A4_WIDTH - CARD_WIDTH) // 2
    total_cards_height = MAX_PER_PAGE * CARD_HEIGHT
    remaining_space = A4_HEIGHT - total_cards_height
    vertical_gap = remaining_space // (MAX_PER_PAGE + 1)

    page_number = 1
    page = Image.new("RGB", (A4_WIDTH, A4_HEIGHT), "white")
    draw = ImageDraw.Draw(page)
    count = 0

    for card in processed:
        if count == MAX_PER_PAGE:
            draw_center_marks(draw)
            png_path = os.path.join(OUTPUT_FOLDER, f"A4_page_{page_number}.png")
            page.save(png_path, dpi=(DPI, DPI))
            png_paths.append(png_path)
            pages.append(page)
            page_number += 1
            page = Image.new("RGB", (A4_WIDTH, A4_HEIGHT), "white")
            draw = ImageDraw.Draw(page)
            count = 0

        x = left_margin
        y = vertical_gap + count * (CARD_HEIGHT + vertical_gap)
        page.paste(card, (x, y))
        draw_crop_marks(draw, x, y)
        count += 1

    if count > 0:
        draw_center_marks(draw)
        png_path = os.path.join(OUTPUT_FOLDER, f"A4_page_{page_number}.png")
        page.save(png_path, dpi=(DPI, DPI))
        png_paths.append(png_path)
        pages.append(page)

    pdf_path = os.path.join(OUTPUT_FOLDER, "A4_ID_Cards_PVC_READY.pdf")
    pages[0].save(pdf_path, save_all=True, append_images=pages[1:], format="PDF", resolution=DPI)

    return pages, pdf_path, png_paths

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#  CONFIG  (edit only these lines)
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
BOT_TOKEN      = os.getenv("BOT_TOKEN", "8795777301:AAHrHiXM1ToskX8t0wh1g-6dS5Hky1VBLDo")
ADMIN_USERNAME = "dhtechs_admin"
ADMIN_CHAT_ID  = int(os.getenv("ADMIN_CHAT_ID", "0"))
PAYMENT_PHONE  = "0919545335"
PRICE_PER_GEN  = 50
FREE_TRIALS    = 1
DB_PATH        = "fayda_bot.db"
REQUIRED_CHANNEL = "dhtechs"   # users must join this channel

# Fayda API
BASE_URL    = "https://api-resident.fayda.et"
API_HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://resident.fayda.et",
    "Referer": "https://resident.fayda.et/"
}

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#  LOGGING
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("bot.log", encoding="utf-8")
    ]
)
log = logging.getLogger("fayda_bot")

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#  CONVERSATION STATES
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
(
    WAIT_ID,
    WAIT_CAPTCHA,
    WAIT_OTP,
    WAIT_SCREENSHOT,
    WAIT_EDIT_CREDITS,
    WAIT_BROADCAST,
    WAIT_A4_IMAGES,
) = range(7)

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#  DATABASE  (thread-safe with WAL mode for concurrent reads)
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
_db_lock = asyncio.Lock()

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
            chat_id      INTEGER PRIMARY KEY,
            username     TEXT    DEFAULT '',
            full_name    TEXT    DEFAULT '',
            wallet       INTEGER DEFAULT 0,
            trials_used  INTEGER DEFAULT 0,
            joined_at    TEXT    DEFAULT (datetime('now')),
            last_seen    TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS payments (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id         INTEGER NOT NULL,
            username        TEXT    DEFAULT '',
            full_name       TEXT    DEFAULT '',
            amount          INTEGER NOT NULL,
            screenshot_id   TEXT,
            status          TEXT    DEFAULT 'pending',
            created_at      TEXT    DEFAULT (datetime('now')),
            reviewed_at     TEXT,
            reviewed_by     TEXT,
            note            TEXT    DEFAULT ''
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

        INSERT OR IGNORE INTO global_settings (key, value) VALUES ('admin_chat_id', '0');
        INSERT OR IGNORE INTO global_settings (key, value) VALUES ('dd_token', '');
    """)
    conn.commit()
    conn.close()
    log.info("Database initialised.")

# â”€â”€ Sync DB helpers (called from async via run_in_executor) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def _db_upsert_user(chat_id, username, full_name):
    conn = _get_conn()
    conn.execute("""
        INSERT INTO users (chat_id, username, full_name)
        VALUES (?, ?, ?)
        ON CONFLICT(chat_id) DO UPDATE SET
            username  = excluded.username,
            full_name = excluded.full_name,
            last_seen = datetime('now')
    """, (chat_id, username or "", full_name or ""))
    conn.commit()
    conn.close()

def _db_get_user(chat_id):
    conn = _get_conn()
    row = conn.execute("SELECT * FROM users WHERE chat_id=?", (chat_id,)).fetchone()
    conn.close()
    return dict(row) if row else None

def _db_can_generate(chat_id):
    user = _db_get_user(chat_id)
    if not user:
        return False
    return user["trials_used"] < FREE_TRIALS or user["wallet"] >= PRICE_PER_GEN

def _db_deduct(chat_id):
    """Deduct a trial or 50 birr from wallet. Returns ('trial'|'wallet', remaining)."""
    conn = _get_conn()
    user = conn.execute("SELECT * FROM users WHERE chat_id=?", (chat_id,)).fetchone()
    if not user:
        conn.close()
        return None, 0
    if user["trials_used"] < FREE_TRIALS:
        conn.execute("UPDATE users SET trials_used=trials_used+1 WHERE chat_id=?", (chat_id,))
        conn.execute("INSERT INTO generations (chat_id, username) VALUES (?,?)", (chat_id, user["username"]))
        conn.commit()
        remaining = FREE_TRIALS - user["trials_used"] - 1
        conn.close()
        return "trial", remaining
    else:
        new_wallet = user["wallet"] - PRICE_PER_GEN
        conn.execute("UPDATE users SET wallet=? WHERE chat_id=?", (new_wallet, chat_id))
        conn.execute("INSERT INTO generations (chat_id, username) VALUES (?,?)", (chat_id, user["username"]))
        conn.commit()
        conn.close()
        return "wallet", new_wallet

def _db_add_payment(chat_id, username, full_name, amount, screenshot_id):
    conn = _get_conn()
    cur = conn.execute(
        "INSERT INTO payments (chat_id,username,full_name,amount,screenshot_id) VALUES (?,?,?,?,?)",
        (chat_id, username or "", full_name or "", amount, screenshot_id)
    )
    pid = cur.lastrowid
    conn.commit()
    conn.close()
    return pid

def _db_get_payment(pid):
    conn = _get_conn()
    row = conn.execute("SELECT * FROM payments WHERE id=?", (pid,)).fetchone()
    conn.close()
    return dict(row) if row else None

def _db_update_payment(pid, status, reviewed_by, note=""):
    conn = _get_conn()
    conn.execute("""
        UPDATE payments SET status=?, reviewed_at=datetime('now'), reviewed_by=?, note=?
        WHERE id=?
    """, (status, reviewed_by, note, pid))
    conn.commit()
    conn.close()

def _db_add_wallet(chat_id, amount):
    conn = _get_conn()
    conn.execute("UPDATE users SET wallet=wallet+? WHERE chat_id=?", (amount, chat_id))
    conn.commit()
    conn.close()

def _db_set_wallet(chat_id, amount):
    conn = _get_conn()
    conn.execute("UPDATE users SET wallet=? WHERE chat_id=?", (amount, chat_id))
    conn.commit()
    conn.close()

def _db_pending_payments():
    conn = _get_conn()
    rows = conn.execute(
        "SELECT * FROM payments WHERE status='pending' ORDER BY created_at ASC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def _db_has_pending(chat_id):
    conn = _get_conn()
    row = conn.execute(
        "SELECT id FROM payments WHERE chat_id=? AND status='pending'", (chat_id,)
    ).fetchone()
    conn.close()
    return row is not None

def _db_stats():
    conn = _get_conn()
    tu = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    tg = conn.execute("SELECT COUNT(*) FROM generations").fetchone()[0]
    pp = conn.execute("SELECT COUNT(*) FROM payments WHERE status='pending'").fetchone()[0]
    tr = conn.execute("SELECT COALESCE(SUM(amount),0) FROM payments WHERE status='approved'").fetchone()[0]
    conn.close()
    return tu, tg, pp, tr

def _db_all_users(limit=30):
    conn = _get_conn()
    rows = conn.execute(
        "SELECT chat_id,username,full_name,wallet,trials_used FROM users ORDER BY last_seen DESC LIMIT ?",
        (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def _db_get_setting(key):
    conn = _get_conn()
    row = conn.execute("SELECT value FROM global_settings WHERE key=?", (key,)).fetchone()
    conn.close()
    return row["value"] if row else ""

def _db_set_setting(key, value):
    conn = _get_conn()
    conn.execute("""
        INSERT INTO global_settings (key, value, updated_at)
        VALUES (?, ?, datetime('now'))
        ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=datetime('now')
    """, (key, str(value)))
    conn.commit()
    conn.close()

def _db_get_all_chat_ids():
    conn = _get_conn()
    rows = conn.execute("SELECT chat_id FROM users").fetchall()
    conn.close()
    return [r["chat_id"] for r in rows]

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#  ADMIN ID helper (persisted in DB so it survives restarts)
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
_admin_chat_id = 0   # module-level cache, filled on first admin /start

def get_admin_chat_id():
    global _admin_chat_id
    if _admin_chat_id:
        return _admin_chat_id
    saved = _db_get_setting("admin_chat_id")
    if saved and saved != "0":
        _admin_chat_id = int(saved)
    return _admin_chat_id

def set_admin_chat_id(cid: int):
    global _admin_chat_id
    _admin_chat_id = cid
    _db_set_setting("admin_chat_id", cid)

def is_admin(update: Update) -> bool:
    u = update.effective_user
    if not u:
        return False
    if u.username and u.username.lower() == ADMIN_USERNAME.lower():
        return True
    aid = get_admin_chat_id()
    return aid != 0 and u.id == aid

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#  CHANNEL MEMBERSHIP CHECK
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
async def is_channel_member(bot, user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(f"@{REQUIRED_CHANNEL}", user_id)
        return member.status in ("member", "administrator", "creator")
    except TelegramError:
        return False

async def require_channel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    if is_admin(update):
        return True
    user_id = update.effective_user.id
    if await is_channel_member(context.bot, user_id):
        return True
    kb = InlineKeyboardMarkup([[
        InlineKeyboardButton("ðŸ“¢ Join Channel", url=f"https://t.me/{REQUIRED_CHANNEL}"),
        InlineKeyboardButton("âœ… I've Joined", callback_data="check_channel"),
    ]])
    await update.effective_message.reply_text(
        "ðŸ”’ <b>Join Required</b>\n\n"
        f"To use this bot you must first join our channel:\n"
        f"ðŸ‘‰ <b>t.me/{REQUIRED_CHANNEL}</b>\n\n"
        "After joining tap <b>âœ… I've Joined</b> below.",
        parse_mode=ParseMode.HTML,
        reply_markup=kb
    )
    return False

async def cb_check_channel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = update.effective_user.id
    if await is_channel_member(context.bot, user_id):
        await query.edit_message_text(
            "âœ… <b>Verified! Welcome.</b>\n\nTap <b>ðŸªª Generate ID Card</b> to start!",
            parse_mode=ParseMode.HTML
        )
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, _db_upsert_user,
            update.effective_user.id,
            update.effective_user.username,
            update.effective_user.full_name)
        await context.bot.send_message(
            user_id,
            "ðŸ‡ªðŸ‡¹ <b>Fayda ID Bot</b>\n\nUse the menu below.",
            parse_mode=ParseMode.HTML,
            reply_markup=user_menu()
        )
    else:
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("ðŸ“¢ Join Channel", url=f"https://t.me/{REQUIRED_CHANNEL}"),
            InlineKeyboardButton("âœ… I've Joined", callback_data="check_channel"),
        ]])
        await query.edit_message_text(
            f"âŒ Not joined yet.\n\nJoin <b>t.me/{REQUIRED_CHANNEL}</b> then tap âœ… I've Joined.",
            parse_mode=ParseMode.HTML,
            reply_markup=kb
        )


def _api_verify(id_number: str, captcha_value: str) -> str:
    dd = _db_get_setting("dd_token")
    headers = API_HEADERS.copy()
    if dd:
        headers["Authorization"] = f"Bearer {dd}"
    r = requests.post(
        f"{BASE_URL}/verify",
        json={"idNumber": id_number, "verificationMethod": "FCN", "captchaValue": captcha_value},
        headers=headers,
        timeout=90
    )
    r.raise_for_status()
    return r.json().get("token", "")

def _api_validate_otp(otp: str, unique_id: str, token: str) -> dict:
    dd = _db_get_setting("dd_token")
    headers = {**API_HEADERS, "Authorization": f"Bearer {token}"}
    if dd:
        headers["X-DD-Token"] = dd
    r = requests.post(
        f"{BASE_URL}/validateOtp",
        json={"otp": otp, "uniqueId": unique_id, "verificationMethod": "FCN"},
        headers=headers,
        timeout=90
    )
    r.raise_for_status()
    return r.json()

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#  KEYBOARDS
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
def user_menu():
    return ReplyKeyboardMarkup([
        [KeyboardButton("ðŸªª Generate ID Card")],
        [KeyboardButton("ðŸ’³ My Wallet"), KeyboardButton("ðŸ’° Top Up")],
        [KeyboardButton("ðŸ“ž Support")],
    ], resize_keyboard=True)

def admin_menu():
    return ReplyKeyboardMarkup([
        [KeyboardButton("ðŸ“‹ Pending Payments")],
        [KeyboardButton("ðŸ‘¥ Users"), KeyboardButton("ðŸ“ˆ Stats")],
        [KeyboardButton("âœï¸ Edit Wallet"), KeyboardButton("ðŸ“£ Broadcast")],
        [KeyboardButton("ðŸªª Generate ID Card"), KeyboardButton("ðŸ–¨ï¸ A4 Convert")],
    ], resize_keyboard=True)

def cancel_kb():
    return ReplyKeyboardMarkup([[KeyboardButton("âŒ Cancel")]], resize_keyboard=True)

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#  SAFE SEND helpers
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
async def safe_send(bot, chat_id, text, **kwargs):
    try:
        await bot.send_message(chat_id, text, **kwargs)
    except TelegramError as e:
        log.warning(f"safe_send to {chat_id} failed: {e}")

async def safe_send_photo(bot, chat_id, photo, caption=None, **kwargs):
    try:
        await bot.send_photo(chat_id, photo, caption=caption, **kwargs)
    except TelegramError as e:
        log.warning(f"safe_send_photo to {chat_id} failed: {e}")

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#  /start
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _db_upsert_user, u.id, u.username, u.full_name)
    user = await loop.run_in_executor(None, _db_get_user, u.id)

    # Auto-register admin chat_id
    if u.username and u.username.lower() == ADMIN_USERNAME.lower():
        if get_admin_chat_id() == 0 or get_admin_chat_id() != u.id:
            set_admin_chat_id(u.id)
            log.info(f"Admin chat_id registered: {u.id}")

    if is_admin(update):
        await update.message.reply_text(
            "ðŸ‘‘ <b>Fayda Bot â€“ Admin Panel</b>\n\nWelcome back, Admin!",
            reply_markup=admin_menu(),
            parse_mode=ParseMode.HTML
        )
        return

    # Channel membership gate
    if not await require_channel(update, context):
        return

    trials_left = FREE_TRIALS - user["trials_used"]
    if trials_left > 0:
        status_line = f"ðŸŽ You have <b>{trials_left} free trial(s)</b> remaining!"
    else:
        birr = user["wallet"]
        gens = birr // PRICE_PER_GEN
        status_line = f"ðŸ’³ Wallet: <b>{birr} ETB</b> ({gens} generation(s))"

    text = (
        f"ðŸ‡ªðŸ‡¹ <b>Welcome to Fayda ID Bot!</b>\n\n"
        f"Generate your official Fayda Digital ID card instantly.\n\n"
        f"{status_line}\n\n"
        f"â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
        f"ðŸ’µ <b>Price:</b> {PRICE_PER_GEN} ETB per generation\n"
        f"ðŸ“± <b>Pay via TeleBirr:</b> <code>{PAYMENT_PHONE}</code>\n"
        f"â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n\n"
        f"Tap <b>ðŸªª Generate ID Card</b> to start!"
    )
    await update.message.reply_text(text, reply_markup=user_menu(), parse_mode=ParseMode.HTML)

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#  GENERATE ID FLOW
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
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
                "Your payment is waiting for admin approval. Please wait.",
                parse_mode=ParseMode.HTML
            )
        else:
            await update.message.reply_text(
                f"âŒ <b>Insufficient Balance</b>\n\n"
                f"You need at least {PRICE_PER_GEN} ETB to generate an ID.\n"
                f"Tap <b>ðŸ’° Top Up</b> to add funds.",
                parse_mode=ParseMode.HTML
            )
        return ConversationHandler.END

    context.user_data.clear()
    await update.message.reply_text(
        "ðŸªª <b>Generate Fayda ID Card</b>\n\n"
        "Please enter your <b>Fayda ID Number (FCN)</b>:",
        parse_mode=ParseMode.HTML,
        reply_markup=cancel_kb()
    )
    return WAIT_ID

async def recv_id_number(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if text == "âŒ Cancel":
        return await _cancel(update, context)
    if len(text) < 8:
        pass  # replaced below
    digits_only = re.sub(r"[\s\-]", "", text)
    if not digits_only.isdigit() or len(digits_only) != 16:
        await update.message.reply_text(
            "âš ï¸ <b>Invalid FCN</b>\n\n"
            "Please enter your <b>16-digit</b> Fayda ID number.\n"
            "Example: <code>1234567890123456</code>",
            parse_mode=ParseMode.HTML
        )
        return WAIT_ID
    context.user_data["id_number"] = digits_only
    context.user_data["unique_id"] = digits_only
    await update.message.reply_text(
        "ðŸ”¢ <b>write send  Capital Letter   A</b>\n\n",
        parse_mode=ParseMode.HTML
    )
    return WAIT_CAPTCHA

async def recv_captcha(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if text == "âŒ Cancel":
        return await _cancel(update, context)

    id_number = context.user_data.get("id_number", "")
    msg = await update.message.reply_text("â³ Sending OTP to your phone...")

    loop = asyncio.get_event_loop()
    try:
        token = await loop.run_in_executor(None, _api_verify, id_number, text)
        context.user_data["token"] = token
        await msg.edit_text("ðŸ“± <b>OTP Sent!</b>\n\nEnter the OTP received on your phone:", parse_mode=ParseMode.HTML)
        return WAIT_OTP
    except requests.HTTPError as e:
        code = e.response.status_code
        body = e.response.text[:200]
        if code in (401, 403):
            aid = get_admin_chat_id()
            if aid:
                await safe_send(
                    context.bot, aid,
                    f"âš ï¸ <b>DD Token May Be Expired</b>\n"
                    f"User: {update.effective_user.full_name} (@{update.effective_user.username})\n"
                    f"Error: HTTP {code}\n\nUpdate: <code>/set_ddtoken NEW_TOKEN</code>",
                    parse_mode=ParseMode.HTML
                )
            await msg.edit_text("âŒ System token expired. Admin has been notified. Please try again later.")
        else:
            await msg.edit_text(f"âŒ <b>API Error {code}</b>\n\nCheck your ID number and captcha value.\n<i>{body}</i>", parse_mode=ParseMode.HTML)
        return WAIT_ID
    except requests.RequestException as e:
        await msg.edit_text(f"âŒ Connection error. Please try again.\n<i>{str(e)[:150]}</i>", parse_mode=ParseMode.HTML)
        return WAIT_CAPTCHA
    except Exception as e:
        log.exception("captcha error")
        await msg.edit_text(f"âŒ Unexpected error: {str(e)[:200]}")
        return WAIT_ID

async def recv_otp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if text == "âŒ Cancel":
        return await _cancel(update, context)

    otp = text
    token = context.user_data.get("token", "")
    unique_id = context.user_data.get("unique_id", "")
    if not token or not unique_id:
        await update.message.reply_text("âš ï¸ Session expired. Please start over.")
        return await _cancel(update, context)

    msg = await update.message.reply_text("â³ Validating OTP and generating your ID cardâ€¦ (this may take 30â€“60 seconds)")

    loop = asyncio.get_event_loop()
    try:
        api_data = await loop.run_in_executor(None, _api_validate_otp, otp, unique_id, token)
        api_data["uniqueId"] = unique_id
        png_bytes = await loop.run_in_executor(None, merge_to_template, api_data, unique_id)

        # Deduct trial or wallet
        deduct_type, remaining = await loop.run_in_executor(None, _db_deduct, update.effective_user.id)

        if deduct_type == "trial":
            bal_note = (
                f"ðŸŽ Free trial used! {remaining} trial(s) left."
                if remaining > 0
                else f"ðŸŽ Last free trial used. Top up to continue generating."
            )
        else:
            gens_left = remaining // PRICE_PER_GEN
            bal_note = f"ðŸ’³ Wallet: {remaining} ETB ({gens_left} generation(s) left)"

        await msg.delete()
        await update.message.reply_photo(
            photo=io.BytesIO(png_bytes),
            caption=(
                f"âœ… <b>Your Fayda ID Card is ready!</b>\n\n"
                f"{bal_note}\n\n"
                f"ðŸ’° Top up: Tap <b>ðŸ’° Top Up</b>\n"
                f"ðŸ“ž Support: @{ADMIN_USERNAME}"
            ),
            parse_mode=ParseMode.HTML
        )

        user = await loop.run_in_executor(None, _db_get_user, update.effective_user.id)
        kb = admin_menu() if is_admin(update) else user_menu()
        await update.message.reply_text("What would you like to do next?", reply_markup=kb)
        return ConversationHandler.END

    except requests.HTTPError as e:
        code = e.response.status_code
        if code in (401, 403):
            await msg.edit_text("âŒ OTP expired or invalid. Please start over with /start.")
        else:
            await msg.edit_text(f"âŒ Validation failed (HTTP {code}). Check OTP and try again.")
        return ConversationHandler.END
    except Exception as e:
        log.exception("OTP validation / ID generation error")
        await msg.edit_text(f"âŒ Error generating ID: {str(e)[:300]}\n\nPlease try again.")
        return ConversationHandler.END

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#  TOP UP FLOW  (screenshot-based)
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
async def start_topup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _db_upsert_user, u.id, u.username, u.full_name)

    has_pending = await loop.run_in_executor(None, _db_has_pending, u.id)
    if has_pending:
        await update.message.reply_text(
            "â³ <b>Already Pending</b>\n\nYou have a payment awaiting admin review. Please wait.",
            parse_mode=ParseMode.HTML
        )
        return ConversationHandler.END

    text = (
        f"ðŸ’° <b>Top Up Wallet</b>\n\n"
        f"1ï¸âƒ£ Send <b>{PRICE_PER_GEN} ETB</b> (or any multiple) to:\n"
        f"   ðŸ“± TeleBirr: <code>{PAYMENT_PHONE}</code>\n\n"
        f"2ï¸âƒ£ Take a <b>screenshot</b> of the payment confirmation\n\n"
        f"3ï¸âƒ£ Send the screenshot here\n\n"
        f"â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”\n"
        f"â„¹ï¸ 50 ETB = 1 generation\n"
        f"You can send more for multiple generations."
    )
    await update.message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=cancel_kb())
    return WAIT_SCREENSHOT

async def recv_screenshot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Handle cancel text
    if update.message.text and update.message.text.strip() == "âŒ Cancel":
        return await _cancel(update, context)

    # Must be a photo
    if not update.message.photo:
        await update.message.reply_text(
            "ðŸ“¸ Please send a <b>photo/screenshot</b> of your payment.\n\n"
            "Take a screenshot of your TeleBirr transaction and send it here.",
            parse_mode=ParseMode.HTML
        )
        return WAIT_SCREENSHOT

    u = update.effective_user
    # Get highest-res photo
    photo = update.message.photo[-1]
    file_id = photo.file_id

    loop = asyncio.get_event_loop()

    # Determine amount (50 birr minimum, user may have sent caption with amount)
    amount = PRICE_PER_GEN
    caption = (update.message.caption or "").strip()
    if caption.isdigit():
        amount = max(PRICE_PER_GEN, int(caption))

    pid = await loop.run_in_executor(
        None, _db_add_payment, u.id, u.username, u.full_name, amount, file_id
    )

    # Notify admin
    admin_id = get_admin_chat_id()
    if admin_id:
        admin_text = (
            f"ðŸ”” <b>New Payment Request #{pid}</b>\n\n"
            f"ðŸ‘¤ {u.full_name} (@{u.username or 'N/A'})\n"
            f"ðŸ†” Chat ID: <code>{u.id}</code>\n"
            f"ðŸ’µ Amount: <b>{amount} ETB</b>\n"
            f"ðŸ“… {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        )
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("âœ… Approve", callback_data=f"pay_ok:{pid}"),
            InlineKeyboardButton("âŒ Reject", callback_data=f"pay_no:{pid}"),
        ]])
        try:
            await context.bot.send_photo(
                admin_id,
                photo=file_id,
                caption=admin_text,
                reply_markup=kb,
                parse_mode=ParseMode.HTML
            )
        except TelegramError as e:
            log.warning(f"Admin notify failed: {e}")

    await update.message.reply_text(
        f"âœ… <b>Payment Screenshot Received!</b>\n\n"
        f"ðŸ“‹ Reference #: <b>{pid}</b>\n"
        f"ðŸ’µ Amount: <b>{amount} ETB</b>\n\n"
        f"â³ Waiting for admin approval. You'll be notified once approved.",
        parse_mode=ParseMode.HTML,
        reply_markup=user_menu()
    )
    return ConversationHandler.END

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#  A4 CONVERT FLOW  (admin only)
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
async def start_a4_convert(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return ConversationHandler.END
    context.user_data["a4_images"] = []
    await update.message.reply_text(
        "ðŸ–¨ï¸ <b>A4 PVC ID Card Converter</b>\n\n"
        "Send me the <b>2191Ã—667 px</b> card images one by one.\n"
        "When done, send <b>âœ… Done</b> to generate the A4 PDF & PNGs.\n\n"
        "â€¢ Up to 5 cards per A4 page\n"
        "â€¢ Crop marks and center guides are added automatically\n\n"
        "Send images now, or âŒ Cancel to abort.",
        parse_mode=ParseMode.HTML,
        reply_markup=ReplyKeyboardMarkup(
            [[KeyboardButton("âœ… Done"), KeyboardButton("âŒ Cancel")]],
            resize_keyboard=True
        )
    )
    return WAIT_A4_IMAGES

async def recv_a4_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip() if update.message.text else ""

    if text == "âŒ Cancel":
        context.user_data.pop("a4_images", None)
        await update.message.reply_text("Cancelled.", reply_markup=admin_menu())
        return ConversationHandler.END

    if text == "âœ… Done":
        images_data = context.user_data.get("a4_images", [])
        if not images_data:
            await update.message.reply_text(
                "âš ï¸ No valid images received. Send at least one 2191Ã—667 px image.",
                parse_mode=ParseMode.HTML
            )
            return WAIT_A4_IMAGES

        msg = await update.message.reply_text(f"â³ Generating A4 layout for {len(images_data)} card(s)â€¦")
        loop = asyncio.get_event_loop()

        def _build_pages():
            pil_images = [Image.open(io.BytesIO(b)) for b in images_data]
            return generate_a4_pages(pil_images, mirror=False)

        try:
            pages, pdf_path, png_paths = await loop.run_in_executor(None, _build_pages)
            if not pages:
                await msg.edit_text("âŒ No valid 2191Ã—667 px images found. Check image dimensions.")
                return WAIT_A4_IMAGES

            await msg.delete()
            # Send PDF
            with open(pdf_path, "rb") as f:
                await update.message.reply_document(
                    document=f,
                    filename="A4_ID_Cards_PVC_READY.pdf",
                    caption=f"âœ… <b>A4 PDF ready!</b>\n{len(pages)} page(s) | {len(images_data)} card(s)",
                    parse_mode=ParseMode.HTML
                )
            # Send PNGs
            for png_path in png_paths:
                with open(png_path, "rb") as f:
                    await update.message.reply_document(
                        document=f,
                        filename=os.path.basename(png_path),
                        caption=f"ðŸ–¼ï¸ {os.path.basename(png_path)}"
                    )
        except Exception as e:
            log.exception("A4 generation error")
            await msg.edit_text(f"âŒ Error: {str(e)[:300]}")

        context.user_data.pop("a4_images", None)
        await update.message.reply_text("Done!", reply_markup=admin_menu())
        return ConversationHandler.END

    # Receiving a photo
    if update.message.photo:
        photo = update.message.photo[-1]
        file = await context.bot.get_file(photo.file_id)
        buf = io.BytesIO()
        await file.download_to_memory(buf)
        buf.seek(0)

        # Validate dimensions
        try:
            img = Image.open(buf)
            if img.size != (CARD_WIDTH, CARD_HEIGHT):
                await update.message.reply_text(
                    f"âš ï¸ Image must be <b>{CARD_WIDTH}Ã—{CARD_HEIGHT} px</b>.\n"
                    f"This image is {img.size[0]}Ã—{img.size[1]} px â€” skipped.",
                    parse_mode=ParseMode.HTML
                )
                return WAIT_A4_IMAGES
            buf.seek(0)
            context.user_data.setdefault("a4_images", []).append(buf.read())
            count = len(context.user_data["a4_images"])
            await update.message.reply_text(
                f"âœ… Image {count} received. Send more or tap <b>âœ… Done</b>.",
                parse_mode=ParseMode.HTML
            )
        except Exception as e:
            await update.message.reply_text(f"âš ï¸ Could not read image: {str(e)[:100]}")
        return WAIT_A4_IMAGES

    await update.message.reply_text(
        "Please send a photo, or tap <b>âœ… Done</b> to generate, or âŒ Cancel.",
        parse_mode=ParseMode.HTML
    )
    return WAIT_A4_IMAGES

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#  ADMIN CALLBACK: Approve / Reject
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
async def cb_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if not is_admin(update):
        await query.answer("â›” Admin only!", show_alert=True)
        return

    action, pid_str = query.data.split(":", 1)
    pid = int(pid_str)
    loop = asyncio.get_event_loop()
    payment = await loop.run_in_executor(None, _db_get_payment, pid)

    if not payment:
        await query.edit_message_caption("â“ Payment not found.")
        return
    if payment["status"] != "pending":
        await query.edit_message_caption(
            f"â„¹ï¸ Payment #{pid} already {payment['status']}."
        )
        return

    admin_name = update.effective_user.username or str(update.effective_user.id)

    if action == "pay_ok":
        amount = payment["amount"]
        credits = amount  # wallet stores raw birr
        await loop.run_in_executor(None, _db_update_payment, pid, "approved", admin_name, "")
        await loop.run_in_executor(None, _db_add_wallet, payment["chat_id"], credits)

        gens = credits // PRICE_PER_GEN
        await safe_send(
            context.bot,
            payment["chat_id"],
            f"ðŸŽ‰ <b>Payment Approved!</b>\n\n"
            f"âœ… {credits} ETB added to your wallet\n"
            f"ðŸªª You can now generate <b>{gens}</b> ID card(s)\n\n"
            f"Tap <b>ðŸªª Generate ID Card</b> to start!",
            parse_mode=ParseMode.HTML
        )
        await query.edit_message_caption(
            f"âœ… <b>Payment #{pid} APPROVED</b>\n"
            f"ðŸ‘¤ {payment['full_name']} (@{payment['username']})\n"
            f"ðŸ’µ {amount} ETB â†’ +{gens} generation(s)"
        )

    elif action == "pay_no":
        await loop.run_in_executor(None, _db_update_payment, pid, "rejected", admin_name, "")
        await safe_send(
            context.bot,
            payment["chat_id"],
            f"âŒ <b>Payment Rejected</b>\n\n"
            f"Reference #: {pid}\n\n"
            f"If you believe this is an error, contact @{ADMIN_USERNAME}.",
            parse_mode=ParseMode.HTML
        )
        await query.edit_message_caption(
            f"âŒ <b>Payment #{pid} REJECTED</b>\n"
            f"ðŸ‘¤ {payment['full_name']} (@{payment['username']})\n"
            f"ðŸ’µ {payment['amount']} ETB"
        )

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#  ADMIN MENU HANDLERS
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
async def admin_pending(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return
    loop = asyncio.get_event_loop()
    payments = await loop.run_in_executor(None, _db_pending_payments)
    if not payments:
        await update.message.reply_text("âœ… No pending payments.")
        return
    for p in payments:
        text = (
            f"ðŸ”” <b>Payment #{p['id']}</b>\n"
            f"ðŸ‘¤ {p['full_name']} (@{p['username'] or 'N/A'})\n"
            f"ðŸ†” Chat: <code>{p['chat_id']}</code>\n"
            f"ðŸ’µ {p['amount']} ETB\n"
            f"ðŸ“… {p['created_at']}"
        )
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("âœ… Approve", callback_data=f"pay_ok:{p['id']}"),
            InlineKeyboardButton("âŒ Reject", callback_data=f"pay_no:{p['id']}"),
        ]])
        if p["screenshot_id"]:
            try:
                await context.bot.send_photo(
                    update.effective_chat.id,
                    photo=p["screenshot_id"],
                    caption=text,
                    reply_markup=kb,
                    parse_mode=ParseMode.HTML
                )
            except:
                await update.message.reply_text(text, reply_markup=kb, parse_mode=ParseMode.HTML)
        else:
            await update.message.reply_text(text, reply_markup=kb, parse_mode=ParseMode.HTML)

async def admin_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return
    loop = asyncio.get_event_loop()
    tu, tg, pp, tr = await loop.run_in_executor(None, _db_stats)
    await update.message.reply_text(
        f"ðŸ“ˆ <b>Bot Statistics</b>\n\n"
        f"ðŸ‘¥ Total Users: <b>{tu}</b>\n"
        f"ðŸªª Total Generations: <b>{tg}</b>\n"
        f"â³ Pending Payments: <b>{pp}</b>\n"
        f"ðŸ’° Total Revenue: <b>{tr} ETB</b>",
        parse_mode=ParseMode.HTML
    )

async def admin_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return
    loop = asyncio.get_event_loop()
    users = await loop.run_in_executor(None, _db_all_users, 25)
    if not users:
        await update.message.reply_text("No users yet.")
        return
    lines = ["ðŸ‘¥ <b>Recent Users (top 25)</b>\n"]
    for u in users:
        trials_left = max(0, FREE_TRIALS - u["trials_used"])
        gens = u["wallet"] // PRICE_PER_GEN
        lines.append(
            f"â€¢ <b>{u['full_name']}</b> (@{u['username'] or 'N/A'})\n"
            f"  ID: <code>{u['chat_id']}</code> | ðŸ’³ {u['wallet']} ETB ({gens} gen) | ðŸŽ {trials_left} trial(s)"
        )
    # Send in chunks if needed
    msg = "\n".join(lines)
    if len(msg) > 4000:
        for i in range(0, len(lines), 10):
            chunk = "\n".join(lines[i:i+10])
            await update.message.reply_text(chunk, parse_mode=ParseMode.HTML)
    else:
        await update.message.reply_text(msg, parse_mode=ParseMode.HTML)

async def start_edit_wallet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return ConversationHandler.END
    await update.message.reply_text(
        "âœï¸ <b>Edit User Wallet</b>\n\n"
        "Send in format: <code>CHAT_ID AMOUNT</code>\n\n"
        "Examples:\n"
        "â€¢ <code>123456789 200</code> â†’ set wallet to 200 ETB\n"
        "â€¢ <code>123456789 +100</code> â†’ add 100 ETB\n"
        "â€¢ <code>123456789 -50</code> â†’ subtract 50 ETB",
        parse_mode=ParseMode.HTML,
        reply_markup=cancel_kb()
    )
    return WAIT_EDIT_CREDITS

async def recv_edit_wallet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return ConversationHandler.END
    text = update.message.text.strip()
    if text == "âŒ Cancel":
        await update.message.reply_text("Cancelled.", reply_markup=admin_menu())
        return ConversationHandler.END
    try:
        parts = text.split()
        if len(parts) < 2:
            raise ValueError("Need CHAT_ID and AMOUNT")
        chat_id = int(parts[0])
        amount_str = parts[1]

        loop = asyncio.get_event_loop()
        user = await loop.run_in_executor(None, _db_get_user, chat_id)
        if not user:
            await update.message.reply_text("âŒ User not found. Check the Chat ID.")
            return WAIT_EDIT_CREDITS

        if amount_str.startswith("+"):
            amount = int(amount_str[1:])
            new_bal = user["wallet"] + amount
            await loop.run_in_executor(None, _db_set_wallet, chat_id, new_bal)
            action = f"Added {amount} ETB"
        elif amount_str.startswith("-"):
            amount = int(amount_str[1:])
            new_bal = max(0, user["wallet"] - amount)
            await loop.run_in_executor(None, _db_set_wallet, chat_id, new_bal)
            action = f"Subtracted {amount} ETB"
        else:
            new_bal = int(amount_str)
            await loop.run_in_executor(None, _db_set_wallet, chat_id, new_bal)
            action = f"Set to {new_bal} ETB"

        gens = new_bal // PRICE_PER_GEN
        await update.message.reply_text(
            f"âœ… <b>Wallet Updated</b>\n\n"
            f"ðŸ‘¤ {user['full_name']} (@{user['username'] or 'N/A'})\n"
            f"ðŸ”§ Action: {action}\n"
            f"ðŸ’³ New Balance: <b>{new_bal} ETB</b> ({gens} generation(s))",
            parse_mode=ParseMode.HTML,
            reply_markup=admin_menu()
        )
        await safe_send(
            context.bot, chat_id,
            f"ðŸ’³ <b>Wallet Updated by Admin</b>\n\n"
            f"New balance: <b>{new_bal} ETB</b> ({gens} generation(s))",
            parse_mode=ParseMode.HTML
        )
        return ConversationHandler.END
    except (ValueError, IndexError):
        await update.message.reply_text(
            "âš ï¸ Invalid format. Use: <code>CHAT_ID AMOUNT</code>\n"
            "Example: <code>123456789 200</code>",
            parse_mode=ParseMode.HTML
        )
        return WAIT_EDIT_CREDITS

async def start_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return ConversationHandler.END
    await update.message.reply_text(
        "ðŸ“£ <b>Broadcast Message</b>\n\nSend the message to broadcast to all users:",
        parse_mode=ParseMode.HTML,
        reply_markup=cancel_kb()
    )
    return WAIT_BROADCAST

async def recv_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return ConversationHandler.END
    text = update.message.text.strip()
    if text == "âŒ Cancel":
        await update.message.reply_text("Cancelled.", reply_markup=admin_menu())
        return ConversationHandler.END

    loop = asyncio.get_event_loop()
    chat_ids = await loop.run_in_executor(None, _db_get_all_chat_ids)
    sent, failed = 0, 0
    status_msg = await update.message.reply_text(f"ðŸ“£ Broadcasting to {len(chat_ids)} users...")

    for cid in chat_ids:
        try:
            await context.bot.send_message(cid, f"ðŸ“£ <b>Message from Admin</b>\n\n{text}", parse_mode=ParseMode.HTML)
            sent += 1
        except:
            failed += 1
        await asyncio.sleep(0.05)  # Telegram rate limit

    await status_msg.edit_text(
        f"ðŸ“£ <b>Broadcast Complete</b>\n\nâœ… Sent: {sent}\nâŒ Failed: {failed}",
        parse_mode=ParseMode.HTML,
        reply_markup=admin_menu()
    )
    return ConversationHandler.END

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#  BALANCE & SUPPORT
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
async def show_wallet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _db_upsert_user, u.id, u.username, u.full_name)
    user = await loop.run_in_executor(None, _db_get_user, u.id)
    trials_left = max(0, FREE_TRIALS - user["trials_used"])
    gens = user["wallet"] // PRICE_PER_GEN
    await update.message.reply_text(
        f"ðŸ’³ <b>Your Wallet</b>\n\n"
        f"ðŸ‘¤ {u.full_name}\n"
        f"ðŸŽ Free Trials: <b>{trials_left}</b> left\n"
        f"ðŸ’° Balance: <b>{user['wallet']} ETB</b>\n"
        f"ðŸªª Can Generate: <b>{trials_left + gens}</b> ID(s)\n\n"
        f"ðŸ’µ {PRICE_PER_GEN} ETB per generation",
        parse_mode=ParseMode.HTML
    )

async def show_support(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"ðŸ“ž <b>Support</b>\n\n"
        f"Contact admin: @{ADMIN_USERNAME}\n\n"
        f"For payment issues, send your TeleBirr transaction screenshot to the admin directly.",
        parse_mode=ParseMode.HTML
    )

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#  ADMIN COMMANDS
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
async def cmd_set_ddtoken(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        await update.message.reply_text("â›” Admin only.")
        return
    if not context.args:
        await update.message.reply_text("Usage: /set_ddtoken YOUR_TOKEN")
        return
    token = " ".join(context.args).strip()
    _db_set_setting("dd_token", token)
    await update.message.reply_text(f"âœ… DD Token updated.")

async def cmd_get_ddtoken(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return
    t = _db_get_setting("dd_token")
    await update.message.reply_text(f"Current DD Token:\n<code>{t or 'Not set'}</code>", parse_mode=ParseMode.HTML)

async def cmd_addwallet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Quick: /addwallet CHAT_ID AMOUNT"""
    if not is_admin(update):
        return
    try:
        chat_id = int(context.args[0])
        amount = int(context.args[1])
        loop = asyncio.get_event_loop()
        user = await loop.run_in_executor(None, _db_get_user, chat_id)
        if not user:
            await update.message.reply_text("User not found.")
            return
        await loop.run_in_executor(None, _db_add_wallet, chat_id, amount)
        new_bal = user["wallet"] + amount
        await update.message.reply_text(f"âœ… Added {amount} ETB to {user['full_name']}. New balance: {new_bal} ETB")
        await safe_send(context.bot, chat_id, f"ðŸ’³ Admin added {amount} ETB to your wallet. Balance: {new_bal} ETB")
    except:
        await update.message.reply_text("Usage: /addwallet CHAT_ID AMOUNT")

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#  CANCEL helper
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
async def _cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    kb = admin_menu() if is_admin(update) else user_menu()
    await update.message.reply_text("Operation cancelled.", reply_markup=kb)
    return ConversationHandler.END

async def cmd_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    return await _cancel(update, context)

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#  GENERIC MESSAGE ROUTER (handles keyboard buttons outside conversations)
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
async def route_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return
    u = update.effective_user
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _db_upsert_user, u.id, u.username, u.full_name)

    text = update.message.text.strip()

    # User buttons
    if text == "ðŸ’³ My Wallet":
        await show_wallet(update, context)
    elif text == "ðŸ“ž Support":
        await show_support(update, context)
    # Admin buttons
    elif text == "ðŸ“‹ Pending Payments" and is_admin(update):
        await admin_pending(update, context)
    elif text == "ðŸ‘¥ Users" and is_admin(update):
        await admin_users(update, context)
    elif text == "ðŸ“ˆ Stats" and is_admin(update):
        await admin_stats(update, context)
    else:
        kb = admin_menu() if is_admin(update) else user_menu()
        await update.message.reply_text("Please use the menu buttons below.", reply_markup=kb)

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#  ERROR HANDLER â€” never crashes the bot
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    log.error("Unhandled exception:", exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "âš ï¸ Something went wrong. Please try again or use /start."
            )
        except:
            pass

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#  BUILD APPLICATION
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
def build_app() -> Application:
    init_db()

    app = (
        ApplicationBuilder()
        .token(BOT_TOKEN)
        .concurrent_updates(True)       # â† multiple users handled simultaneously
        .connection_pool_size(16)       # â† larger connection pool
        .connect_timeout(30)
        .read_timeout(30)
        .write_timeout(30)
        .build()
    )

    # Generate ID conversation
    gen_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex(r"^ðŸªª Generate ID Card$"), start_generate)],
        states={
            WAIT_ID:      [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_id_number)],
            WAIT_CAPTCHA: [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_captcha)],
            WAIT_OTP:     [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_otp)],
        },
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(r"^âŒ Cancel$"), cmd_cancel),
        ],
        allow_reentry=True,
        conversation_timeout=300,
    )

    # Top up conversation
    topup_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex(r"^ðŸ’° Top Up$"), start_topup)],
        states={
            WAIT_SCREENSHOT: [
                MessageHandler(filters.PHOTO, recv_screenshot),
                MessageHandler(filters.TEXT & ~filters.COMMAND, recv_screenshot),
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(r"^âŒ Cancel$"), cmd_cancel),
        ],
        allow_reentry=True,
        conversation_timeout=180,
    )

    # Edit wallet conversation (admin)
    edit_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex(r"^âœï¸ Edit Wallet$"), start_edit_wallet)],
        states={
            WAIT_EDIT_CREDITS: [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_edit_wallet)],
        },
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(r"^âŒ Cancel$"), cmd_cancel),
        ],
        allow_reentry=True,
    )

    # Broadcast conversation (admin)
    broadcast_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex(r"^ðŸ“£ Broadcast$"), start_broadcast)],
        states={
            WAIT_BROADCAST: [MessageHandler(filters.TEXT & ~filters.COMMAND, recv_broadcast)],
        },
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(r"^âŒ Cancel$"), cmd_cancel),
        ],
        allow_reentry=True,
    )

    # A4 Convert conversation (admin only)
    a4_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex(r"^ðŸ–¨ï¸ A4 Convert$"), start_a4_convert)],
        states={
            WAIT_A4_IMAGES: [
                MessageHandler(filters.PHOTO, recv_a4_image),
                MessageHandler(filters.TEXT & ~filters.COMMAND, recv_a4_image),
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(r"^âŒ Cancel$"), cmd_cancel),
        ],
        allow_reentry=True,
        conversation_timeout=600,
    )

    # Register handlers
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
    app.add_handler(CallbackQueryHandler(cb_payment, pattern=r"^pay_(ok|no):\d+$"))
    app.add_handler(CallbackQueryHandler(cb_check_channel, pattern=r"^check_channel$"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, route_message))
    app.add_error_handler(error_handler)

    return app

def main():
    log.info("=" * 50)
    log.info("Fayda ID Bot starting...")
    log.info(f"Admin: @{ADMIN_USERNAME}")
    log.info(f"Payment phone: {PAYMENT_PHONE}")
    log.info(f"Price: {PRICE_PER_GEN} ETB / generation")
    log.info(f"Free trials: {FREE_TRIALS}")
    log.info("=" * 50)

    application = build_app()
    application.run_polling(
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=True,
    )

if __name__ == "__main__":
    main()
