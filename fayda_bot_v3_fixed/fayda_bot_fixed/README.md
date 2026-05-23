# Fayda ID Bot — Deployment Guide

## Free 24/7 Hosting on Render.com

Render's **free tier** keeps workers alive continuously (no sleep for background workers).

### Steps

1. **Push your code to GitHub**
   ```bash
   git init
   git add .
   git commit -m "Fayda bot"
   git remote add origin https://github.com/YOUR_USERNAME/fayda-bot.git
   git push -u origin main
   ```

2. **Create a free Render account** → https://render.com

3. **New → Background Worker**
   - Connect your GitHub repo
   - Render auto-detects `render.yaml`

4. **Set environment variables** in Render dashboard:
   | Key | Value |
   |-----|-------|
   | `BOT_TOKEN` | Your bot token from @BotFather |
   | `ADMIN_CHAT_ID` | Your Telegram numeric ID |

5. **Click Deploy** — your bot is live 24/7 for free!

---

## Alternative: Railway.app

1. https://railway.app → New Project → Deploy from GitHub
2. Set BOT_TOKEN and ADMIN_CHAT_ID in Variables tab
3. Deploy — free $5/month credit

---

## Changes in this version (v3)

### Fix 1 — Broadcast no longer shows error after success
- Edits progress message (without reply_markup to avoid Telegram error)
- Sends a separate message with admin keyboard
- Per-user errors caught without crashing

### Fix 2 — FCN strictly requires exactly 16 digits
- Rejects anything not exactly 16 digits
- Strips spaces/dashes so formatted input still works

### Fix 3 — Smarter background removal (no more cut heads)
- Uses u2net_human_seg model
- Detects white/dark/mixed backgrounds and uses optimal settings
- Adds padding before processing to prevent edge clipping
- Alpha edge smoothing after removal

### Fix 4 — Channel join gate (t.me/dhtechs)
- Users must join before using any feature
- "I've Joined" button verifies in real time
- Admins bypass automatically
