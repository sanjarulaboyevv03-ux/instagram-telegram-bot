
import os
import re
import asyncio
import tempfile
from pathlib import Path

import yt_dlp
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

TOKEN = os.environ["BOT_TOKEN"]

CHANNELS = [
    ("@ichimdagi_gaplarim", "https://t.me/ichimdagi_gaplarim"),
    ("@qora_videolar6", "https://t.me/qora_videolar6"),
]

INSTAGRAM_URL = "https://www.instagram.com/sanjarulaboyevvv/"


def sub_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 Ichimdagi gaplarim", url=CHANNELS[0][1])],
        [InlineKeyboardButton("📢 Qora videolar", url=CHANNELS[1][1])],
        [InlineKeyboardButton("📸 Instagram sahifamiz", url=INSTAGRAM_URL)],
        [InlineKeyboardButton("✅ Obunani tekshirish", callback_data="check_sub")]
    ])


async def is_subscribed(user_id, context):
    for channel, link in CHANNELS:
        try:
            member = await context.bot.get_chat_member(
                chat_id=channel,
                user_id=user_id
            )
            if member.status in ("left", "kicked"):
                return False
        except Exception:
            return False
    return True


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_subscribed(update.effective_user.id, context):
        await update.message.reply_text(
            "🔒 Botdan foydalanish uchun 2 ta Telegram kanalga obuna bo‘ling:",
            reply_markup=sub_keyboard()
        )
        return

    await update.message.reply_text(
        "Assalomu alaykum! 👋\n\n"
        "Instagram video yoki Reels havolasini yuboring. 📥"
    )


async def check_sub(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()

    if await is_subscribed(q.from_user.id, context):
        await q.message.reply_text(
            "✅ Obuna tasdiqlandi!\nInstagram havolasini yuboring."
        )
    else:
        await q.message.reply_text(
            "❌ Ikkala kanalga ham obuna bo‘ling va qayta tekshiring.",
            reply_markup=sub_keyboard()
        )


def download_video(url, folder):
    options = {
        "outtmpl": str(Path(folder) / "video.%(ext)s"),
        "format": "best[ext=mp4]/best",
        "noplaylist": True,
        "quiet": True,
    }

    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)

    path = Path(filename)

    if not path.exists():
        files = list(Path(folder).glob("video.*"))
        if not files:
            raise FileNotFoundError("Video topilmadi")
        path = files[0]

    if path.stat().st_size > 49 * 1024 * 1024:
        raise ValueError("Video juda katta")

    return path


async def get_video(update, context):
    if not await is_subscribed(update.effective_user.id, context):
        await update.message.reply_text(
            "🔒 Avval kanallarga obuna bo‘ling:",
            reply_markup=sub_keyboard()
        )
        return

    url = (update.message.text or "").strip()

    if not re.match(
        r"^https?://(www\.)?(instagram\.com|instagr\.am)/",
        url,
        re.I
    ):
        await update.message.reply_text(
            "❌ Instagram havolasini yuboring."
        )
        return

    status = await update.message.reply_text("⏳ Video yuklanmoqda...")

    try:
        with tempfile.TemporaryDirectory() as folder:
            path = await asyncio.to_thread(
                download_video, url, folder
            )

            with open(path, "rb") as video:
                await update.message.reply_video(
                    video=video,
                    caption="✅ Video tayyor!"
                )

        await status.delete()

    except Exception:
        await status.edit_text(
            "❌ Video yuklanmadi. Boshqa havolani sinab ko‘ring."
        )


async def help_command(update, context):
    await update.message.reply_text(
        "Instagram video yoki Reels havolasini yuboring."
    )


async def main():
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(
        CallbackQueryHandler(check_sub, pattern="^check_sub$")
    )
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, get_video)
    )

    await app.initialize()
    await app.start()
    await app.updater.start_polling(drop_pending_updates=True)

    print("Instagram bot ishga tushdi!")

    try:
        await asyncio.Event().wait()
    finally:
        await app.updater.stop()
        await app.stop()
        await app.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
