import sqlite3
import pandas as pd
from datetime import datetime, timedelta
from docx import Document
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes

TOKEN = "8251161341:AAHxCasQnifn9gumIuHPNOXwmo90vsY_3sE"

admins = [123456789]  # admin telegram ID

conn = sqlite3.connect("kafe.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS products(
id INTEGER PRIMARY KEY AUTOINCREMENT,
name TEXT,
category TEXT,
kg REAL,
price REAL,
date TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS users(
user_id INTEGER,
role TEXT
)
""")

conn.commit()


menu = [
["➕ Mahsulot qo'shish"],
["📊 Hisobot"],
["🗑 O'chirish"]
]


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user_id = update.message.from_user.id

    cursor.execute("SELECT role FROM users WHERE user_id=?", (user_id,))
    role = cursor.fetchone()

    if not role:
        if user_id in admins:
            cursor.execute("INSERT INTO users VALUES (?,?)", (user_id, "admin"))
        else:
            cursor.execute("INSERT INTO users VALUES (?,?)", (user_id, "waiter"))

        conn.commit()

    await update.message.reply_text(
        "Kafe boshqaruv botiga xush kelibsiz",
        reply_markup=ReplyKeyboardMarkup(menu, resize_keyboard=True)
    )


async def add_product(update: Update, context: ContextTypes.DEFAULT_TYPE):

    await update.message.reply_text(
        "Mahsulotni quyidagi formatda yuboring:\n\n"
        "Nomi,Kategoriya,Kg,Narx"
    )

    context.user_data["add"] = True


async def save_product(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if "add" not in context.user_data:
        return

    data = update.message.text.split(",")

    name = data[0]
    category = data[1]
    kg = float(data[2])
    price = float(data[3])
    date = datetime.now().strftime("%Y-%m-%d")

    cursor.execute(
        "INSERT INTO products(name,category,kg,price,date) VALUES (?,?,?,?,?)",
        (name, category, kg, price, date)
    )

    conn.commit()

    context.user_data.pop("add")

    await update.message.reply_text("Mahsulot qo'shildi ✅")


def generate_excel(data):

    df = pd.DataFrame(data, columns=["ID", "Nomi", "Kategoriya", "Kg", "Narx", "Sana"])
    file = "hisobot.xlsx"
    df.to_excel(file, index=False)

    return file


def generate_word(data):

    doc = Document()
    doc.add_heading("Kafe Hisoboti", 0)

    table = doc.add_table(rows=1, cols=6)

    headers = ["ID", "Nomi", "Kategoriya", "Kg", "Narx", "Sana"]

    for i in range(6):
        table.rows[0].cells[i].text = headers[i]

    for row in data:
        cells = table.add_row().cells
        for i in range(6):
            cells[i].text = str(row[i])

    file = "hisobot.docx"
    doc.save(file)

    return file


async def report(update: Update, context: ContextTypes.DEFAULT_TYPE):

    keyboard = [
        ["Kunlik"],
        ["Haftalik"],
        ["Oylik"]
    ]

    await update.message.reply_text(
        "Qaysi hisobot kerak?",
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )


async def report_type(update: Update, context: ContextTypes.DEFAULT_TYPE):

    text = update.message.text
    today = datetime.now()

    if text == "Kunlik":
        start = today.strftime("%Y-%m-%d")

    elif text == "Haftalik":
        start = (today - timedelta(days=7)).strftime("%Y-%m-%d")

    elif text == "Oylik":
        start = (today - timedelta(days=30)).strftime("%Y-%m-%d")

    else:
        return

    cursor.execute(
        "SELECT * FROM products WHERE date >= ?",
        (start,)
    )

    data = cursor.fetchall()

    excel = generate_excel(data)
    word = generate_word(data)

    await update.message.reply_document(open(excel, "rb"))
    await update.message.reply_document(open(word, "rb"))


async def delete_product(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user_id = update.message.from_user.id

    cursor.execute("SELECT role FROM users WHERE user_id=?", (user_id,))
    role = cursor.fetchone()[0]

    if role != "admin":
        await update.message.reply_text("Siz o'chira olmaysiz ❌")
        return

    await update.message.reply_text("O'chirish uchun ID yuboring")

    context.user_data["delete"] = True


async def confirm_delete(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if "delete" not in context.user_data:
        return

    id = int(update.message.text)

    cursor.execute("DELETE FROM products WHERE id=?", (id,))
    conn.commit()

    context.user_data.pop("delete")

    await update.message.reply_text("O'chirildi ✅")


app = ApplicationBuilder().token(TOKEN).build()

app.add_handler(CommandHandler("start", start))

app.add_handler(MessageHandler(filters.Regex("➕ Mahsulot qo'shish"), add_product))
app.add_handler(MessageHandler(filters.Regex("📊 Hisobot"), report))
app.add_handler(MessageHandler(filters.Regex("🗑 O'chirish"), delete_product))

app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, save_product))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, report_type))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, confirm_delete))

app.run_polling()