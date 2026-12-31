
import os
import re
import asyncio
import tempfile
from pathlib import Path

import yt_dlp
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

TOKEN = os.environ["BOT_TOKEN"]


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Assalomu alaykum! 👋\n\n"
        "Instagram video yoki Reels havolasini yuboring. "
        "Men videoni yuklab beraman. 📥"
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
        raise ValueError("Video hajmi 49 MB dan katta")

    return path


async def get_video(update, context):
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

    status = await update.message.reply_text(
        "⏳ Video yuklanmoqda..."
    )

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
            "❌ Videoni yuklab bo‘lmadi. "
            "Havolani tekshirib qayta urinib ko‘ring."
        )
async def help_command(update, context):
    await update.message.reply_text(
        "Instagram Reels yoki video havolasini yuboring."
    )

async def main():
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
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
