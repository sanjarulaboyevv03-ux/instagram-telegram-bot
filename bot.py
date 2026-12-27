# eFootball turnir boti. Faqat Python 3.8+ kerak, qo'shimcha kutubxona yo'q.
import json, os, random, time, urllib.request

TOKEN = "TOKENNI_SHU_YERGA"   # BotFather bergan token
SUDYA_ID = 0                  # botga /id yuborib bilib oling
SIZE = 64                     # ishtirokchilar soni: 4, 8, 16, 32 yoki 64
FAYL = "turnir.json"
NOMLAR = {32: "1/32 final", 16: "1/16 final", 8: "1/8 final", 4: "Chorak final", 2: "Yarim final", 1: "Final"}

db = {"players": {}, "rounds": []}
if os.path.exists(FAYL):
    with open(FAYL, encoding="utf-8") as f:
        db = json.load(f)

def save():
    with open(FAYL + ".tmp", "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False)
    os.replace(FAYL + ".tmp", FAYL)

def api(method, **data):
    req = urllib.request.Request(f"https://api.telegram.org/bot{TOKEN}/{method}",
                                 json.dumps(data).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=70) as r:
        return json.load(r)["result"]

def send(chat, text, **kw):
    try:
        api("sendMessage", chat_id=chat, text=text, **kw)
    except Exception as e:
        print("Yuborilmadi:", chat, e)

def nik(uid):
    return db["players"].get(uid, "?")

def nom(r):
    return NOMLAR[SIZE >> (r + 1)]

def qator(i, m):
    s = f"{i + 1}. {nik(m['a'])} vs {nik(m['b'])}"
    return s + (f"  ✅ {nik(m['w'])}" if m["w"] else "")

def raund_boshla(juftlar):
    db["rounds"].append([{"a": a, "b": b, "w": None} for a, b in juftlar])
    save()
    r = len(db["rounds"]) - 1
    for i, m in enumerate(db["rounds"][r]):
        bosqich = "3-o'rin uchun" if i == 1 and nom(r) == "Final" else nom(r)
        for men, raqib in ((m["a"], m["b"]), (m["b"], m["a"])):
            send(men, f"{bosqich}: raqibingiz {nik(raqib)}.\nO'yindan keyin hisob skrinshotini shu yerga yuboring.")

def golib(r, i, uid):
    if r != len(db["rounds"]) - 1:
        return "Bu bosqich yopilgan."
    rnd = db["rounds"][r]
    m = rnd[i]
    if m["w"]:
        return "Bu o'yin natijasi allaqachon tasdiqlangan."
    if uid not in (m["a"], m["b"]):
        return "Bu o'yinchi shu o'yinda yo'q."
    m["w"] = uid
    save()
    for p in (m["a"], m["b"]):
        send(p, f"Natija tasdiqlandi. G'olib: {nik(uid)}")
    if all(x["w"] for x in rnd):
        w = [x["w"] for x in rnd]
        if nom(r) == "Final":
            xabar = f"🏆 Chempion: {nik(w[0])}"
            if len(w) > 1:
                xabar += f"\n🥉 3-o'rin: {nik(w[1])}"
            for p in db["players"]:
                send(p, xabar)
        elif len(rnd) == 2:  # yarim final: final va 3-o'rin o'yini
            yutqazgan = [x["b"] if x["w"] == x["a"] else x["a"] for x in rnd]
            raund_boshla([(w[0], w[1]), (yutqazgan[0], yutqazgan[1])])
        else:
            raund_boshla([(w[j], w[j + 1]) for j in range(0, len(w), 2)])
    return "Tasdiqlandi."

def oyini(uid):
    if db["rounds"]:
        r = len(db["rounds"]) - 1
        for i, m in enumerate(db["rounds"][r]):
            if uid in (m["a"], m["b"]) and not m["w"]:
                return r, i, m

def xabar_keldi(msg):
    if msg["chat"]["type"] != "private":
        return
    uid = str(msg["chat"]["id"])
    text = msg.get("text", "").strip()
    sudya = uid == str(SUDYA_ID)
    cmd = text.split()

    if text == "/id":
        send(uid, f"Sizning ID: {uid}")
    elif text == "/start":
        send(uid, "Salom! Ro'yxatdan o'tish uchun o'yindagi nikingizni yozing.\n/setka - o'yinlar ro'yxati")
    elif text == "/setka":
        if not db["rounds"]:
            send(uid, f"Qur'a hali tashlanmagan. Ro'yxatda: {len(db['players'])}/{SIZE}")
        else:
            r = len(db["rounds"]) - 1
            qatorlar = [qator(i, m) for i, m in enumerate(db["rounds"][r])]
            send(uid, nom(r) + "\n" + "\n".join(qatorlar))
    elif text == "/qura" and sudya:
        if db["rounds"]:
            send(uid, "Qur'a allaqachon tashlangan.")
        elif len(db["players"]) != SIZE:
            send(uid, f"Ro'yxatda {len(db['players'])}/{SIZE}. Hali to'lmagan.")
        else:
            p = list(db["players"])
            random.shuffle(p)
            raund_boshla([(p[j], p[j + 1]) for j in range(0, SIZE, 2)])
            send(uid, "Qur'a tashlandi.")
    elif cmd and cmd[0] == "/golib" and sudya:
        # texnik mag'lubiyat: /golib <o'yin raqami> <1 yoki 2>
        try:
            r = len(db["rounds"]) - 1
            i, k = int(cmd[1]) - 1, {"1": "a", "2": "b"}[cmd[2]]
            if i < 0:
                raise ValueError
            send(uid, golib(r, i, db["rounds"][r][i][k]))
        except (ValueError, IndexError, KeyError):
            send(uid, "Namuna: /golib 3 1")
    elif "photo" in msg or msg.get("document", {}).get("mime_type", "").startswith("image/"):
        o = oyini(uid)
        if not o:
            send(uid, "Sizda hozir kutilayotgan o'yin yo'q.")
            return
        r, i, m = o
        tugma = [[{"text": f"G'olib: {nik(p)}", "callback_data": f"{r}:{i}:{p}"}] for p in (m["a"], m["b"])]
        try:
            api("copyMessage", chat_id=SUDYA_ID, from_chat_id=uid, message_id=msg["message_id"],
                caption=f"{nom(r)}, {qator(i, m)}\nYubordi: {nik(uid)}\nIzoh: {msg.get('caption', '-')[:200]}",
                reply_markup={"inline_keyboard": tugma})
            send(uid, "Skrinshot sudyaga yuborildi.")
        except Exception as e:
            print(e)
            send(uid, "Yuborilmadi, birozdan keyin qayta urinib ko'ring.")
    elif text and not text.startswith("/") and not db["rounds"]:
        ism = text[:30]
        boshqalar = [n.lower() for u, n in db["players"].items() if u != uid]
        if ism.lower() in boshqalar:
            send(uid, "Bu nik band, boshqasini yozing.")
        elif uid not in db["players"] and len(db["players"]) >= SIZE:
            send(uid, "Joylar to'lgan.")
        else:
            db["players"][uid] = ism
            save()
            send(uid, f"Ro'yxatga olindingiz: {ism} ({len(db['players'])}/{SIZE})")

def tugma_bosildi(q):
    javob = "Faqat sudya uchun."
    if str(q["from"]["id"]) == str(SUDYA_ID):
        r, i, uid = q["data"].split(":")
        r, i = int(r), int(i)
        javob = golib(r, i, uid) if r < len(db["rounds"]) else "Eski xabar."
    api("answerCallbackQuery", callback_query_id=q["id"], text=javob)

def main():
    offset = 0
    print("Bot ishga tushdi")
    while True:
        try:
            for u in api("getUpdates", offset=offset, timeout=50):
                offset = u["update_id"] + 1
                try:
                    if "message" in u:
                        xabar_keldi(u["message"])
                    elif "callback_query" in u:
                        tugma_bosildi(u["callback_query"])
                except Exception as e:
                    print("Xato:", e)
        except Exception as e:
            print("Aloqa xatosi:", e)
            time.sleep(5)

if __name__ == "__main__":
    main()
