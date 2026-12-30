
import os
import json
import random
import re
import asyncio

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters
)

import firebase_admin
from firebase_admin import credentials, db


TOKEN = os.environ["BOT_TOKEN"]
ADMIN_ID = 5483351113

cred = credentials.Certificate(
    json.loads(os.environ["FIREBASE_SERVICE_ACCOUNT_JSON"])
)

firebase_admin.initialize_app(cred, {
    "databaseURL": os.environ["FIREBASE_DATABASE_URL"]
})

root = db.reference("tournament")


def get_data():
    return root.get() or {
        "players": {},
        "matches": {},
        "tournament": {"status": "registration"}
    }


def username(user):
    return user.username or f"user{user.id}"


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton(
            "⚽ Turnirga qo‘shilish", callback_data="join"
        )],
        [InlineKeyboardButton(
            "👤 Mening raqibim", callback_data="opponent"
        )],
        [InlineKeyboardButton(
            "🌐 Turnir setkasi",
            url=os.environ["SITE_URL"]
        )]
    ]

    await update.message.reply_text(
        "🏆 EFOOTBALL CUP\n\n"
        "64 o‘yinchilik turnirga xush kelibsiz!",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def join(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()

    data = get_data()
    players = data.get("players", {})
    uid = str(q.from_user.id)

    if uid in players:
        await q.message.reply_text("Siz allaqachon ro‘yxatdasiz.")
        return

    if data["tournament"]["status"] != "registration":
        await q.message.reply_text("Ro‘yxatdan o‘tish yopilgan.")
        return

    if len(players) >= 64:
        await q.message.reply_text("64 ta joy to‘ldi.")
        return

    players[uid] = {
        "id": q.from_user.id,
        "username": username(q.from_user)
    }

    root.child("players").set(players)

    await q.message.reply_text(
        f"✅ Siz turnirga qo‘shildingiz!\n"
        f"Ishtirokchilar: {len(players)}/64"
    )


async def opponent(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()

    uid = str(q.from_user.id)
    matches = get_data().get("matches", {})

    for m in matches.values():
        if uid in (str(m.get("player1Id")), str(m.get("player2Id"))):
            other = (
                m.get("player2Username")
                if str(m.get("player1Id")) == uid
                else m.get("player1Username")
            )

            await q.message.reply_text(
                f"⚔️ Raqibingiz: @{other or 'Aniqlanmoqda'}\n"
                "O‘yin tugagach, natija skrinshotini yuboring."
            )
            return

    await q.message.reply_text("Sizga hali raqib biriktirilmagan.")


def make_bracket(players):
    ids = list(players.keys())
    random.SystemRandom().shuffle(ids)

    matches = {}

    # 1/32 finaldan finalgacha 63 ta o‘yin joyi
    for round_no in range(1, 7):
        count = 32 // (2 ** (round_no - 1))

        for number in range(1, count + 1):
            key = f"r{round_no}_m{number}"

            matches[key] = {
                "id": key,
                "round": round_no,
                "number": number,
                "player1Id": None,
                "player2Id": None,
                "player1Username": None,
                "player2Username": None,
                "score1": None,
                "score2": None,
                "winnerId": None,
                "status": "waiting"
            }

    for i in range(32):
        a = players[ids[i * 2]]
        b = players[ids[i * 2 + 1]]

        key = f"r1_m{i + 1}"
        matches[key]["player1Id"] = a["id"]
        matches[key]["player2Id"] = b["id"]
        matches[key]["player1Username"] = a["username"]
        matches[key]["player2Username"] = b["username"]

    return matches


async def draw(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    data = get_data()
    players = data.get("players", {})

    if len(players) != 64:
        await update.message.reply_text(
            f"Hozir {len(players)}/64 o‘yinchi bor."
        )
        return

    if data.get("matches"):
        await update.message.reply_text("Qur’a avval tashlangan.")
        return

    matches = make_bracket(players)

    root.child("matches").set(matches)
    root.child("tournament").update({"status": "started"})

    for m in matches.values():
        if m["round"] != 1:
            continue

        for pid, other in [
            (m["player1Id"], m["player2Username"]),
            (m["player2Id"], m["player1Username"])
        ]:
            try:
                await context.bot.send_message(
                    pid,
                    f"🎲 Qur’a natijasi!\n"
                    f"Raqibingiz: @{other}\n\n"
                    "O‘yinni kelishib o‘ynang va natija "
                    "skrinshotini botga yuboring."
                )
            except Exception:
                pass

    await update.message.reply_text(
        "✅ Qur’a tashlandi!\n"
        "32 ta juftlik va barcha keyingi bosqichlar setkaga joylandi."
    )


async def receive_photo(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    uid = str(update.effective_user.id)
    data = get_data()

    for m in data.get("matches", {}).values():
        if uid not in (
            str(m.get("player1Id")),
            str(m.get("player2Id"))
        ):
            continue

        if m["status"] == "approved":
            continue

        if not m.get("player1Id") or not m.get("player2Id"):
            continue

        report = {
            "fromId": int(uid),
            "fileId": update.message.photo[-1].file_id,
            "status": "pending"
        }

        root.child("reports").child(m["id"]).set(report)

        keyboard = [[
            InlineKeyboardButton(
                f"🏆 @{m['player1Username']}",
                callback_data=f"winner:{m['id']}:{m['player1Id']}"
            ),
            InlineKeyboardButton(
                f"🏆 @{m['player2Username']}",
                callback_data=f"winner:{m['id']}:{m['player2Id']}"
            )
        ], [
            InlineKeyboardButton(
                "❌ Rad etish",
                callback_data=f"reject:{m['id']}"
            )
        ]]

        await context.bot.send_photo(
            ADMIN_ID,
            photo=report["fileId"],
            caption=(
                f"📸 Natija tekshiruvi\n"
                f"@{m['player1Username']} — "
                f"@{m['player2Username']}"
            ),
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

        await update.message.reply_text(
            "✅ Skrinshot sudyaga yuborildi."
        )
        return

    await update.message.reply_text(
        "Sizda faol turnir uchrashuvi topilmadi."
    )


async def admin_button(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    q = update.callback_query

    if q.from_user.id != ADMIN_ID:
        await q.answer("Faqat bosh admin!")
        return

    await q.answer()
    parts = q.data.split(":")

    if parts[0] == "reject":
        root.child("reports").child(parts[1]).update({
            "status": "rejected"
        })
        await q.edit_message_caption("❌ Natija rad etildi.")
        return

    match_id = parts[1]
    winner_id = int(parts[2])

    context.user_data["pending_score"] = {
        "match_id": match_id,
        "winner_id": winner_id
    }

    await q.message.reply_text(
        "G‘olib tanlandi.\n"
        "Endi hisobni yuboring. Masalan: 3-1"
    )


async def save_score(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if update.effective_user.id != ADMIN_ID:
        return

    pending = context.user_data.get("pending_score")

    if not pending:
        return

    result = re.fullmatch(
        r"(\d+)\s*[-:]\s*(\d+)",
        update.message.text.strip()
    )

    if not result:
        await update.message.reply_text("Masalan: 3-1 shaklida yozing.")
        return

    score1, score2 = map(int, result.groups())

    if score1 == score2:
        await update.message.reply_text("Durang bo‘lishi mumkin emas.")
        return

    match_id = pending["match_id"]
    data = get_data()
    m = data["matches"][match_id]

    winner = m["player1Id"] if score1 > score2 else m["player2Id"]

    if winner != pending["winner_id"]:
        await update.message.reply_text(
            "Hisob tanlangan g‘olibga mos kelmadi. Qayta kiriting."
        )
        return

    m["score1"] = score1
    m["score2"] = score2
    m["winnerId"] = winner
    m["winnerUsername"] = (
        m["player1Username"]
        if winner == m["player1Id"]
        else m["player2Username"]
    )
    m["status"] = "approved"

    root.child("matches").child(match_id).set(m)
    root.child("reports").child(match_id).update({
        "status": "approved"
    })

    # G‘olibni keyingi bosqichga joylash
    round_no = m["round"]

    if round_no < 6:
        next_round = round_no + 1
        next_number = (m["number"] + 1) // 2
        next_key = f"r{next_round}_m{next_number}"

        slot = "player1" if m["number"] % 2 else "player2"
        next_match = root.child("matches").child(next_key).get()

        next_match[slot + "Id"] = winner
        next_match[slot + "Username"] = m["winnerUsername"]

        root.child("matches").child(next_key).set(next_match)

    else:
        root.child("tournament").update({
            "status": "finished",
            "championUsername": m["winnerUsername"]
        })

    context.user_data.pop("pending_score", None)

    await update.message.reply_text(
        f"✅ Tasdiqlandi: {score1}-{score2}\n"
        f"🏆 G‘olib: @{m['winnerUsername']}"
    )


def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("draw", admin_command))
    app.add_handler(CallbackQueryHandler(admin_decision, pattern=r"^(win|reject):"))
    app.add_handler(CallbackQueryHandler(button))
    app.add_handler(MessageHandler(filters.PHOTO, photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, admin_score))

    port = int(os.environ.get("PORT", "10000"))
    base_url = os.environ.get("RENDER_EXTERNAL_URL") or os.environ.get("SERVICE_URL")
    if not base_url:
        raise RuntimeError("Render URL topilmadi")

    app.run_webhook(
        listen="0.0.0.0",
        port=port,
        url_path="telegram",
        webhook_url=f"{base_url.rstrip('/')}/telegram",
        secret_token=os.environ["WEBHOOK_SECRET"],
        drop_pending_updates=True,
    )

if __name__ == "__main__":
    main()
