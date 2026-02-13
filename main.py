import os
import asyncio
import aiohttp
import qrcode
import logging
from io import BytesIO
from datetime import datetime

# Kutubxonalar: aiogram, yt-dlp, qrcode, aiohttp
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import BufferedInputFile, FSInputFile, KeyboardButton
from aiogram.utils.keyboard import ReplyKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

# --- LOGGING ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# --- SOZLAMALAR ---
# Tokenni BotFather'dan olingan token bilan almashtiring
BOT_TOKEN = "8556030564:AAEdY_4K1TWLxChO_e2QQkUgwlznA5bc8DE" 
WEATHER_API_KEY = "e9aeed4b66c76258284d8245679f411c"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# --- HOLATLAR (States) ---
class BotStates(StatesGroup):
    waiting_for_img_query = State()
    waiting_for_weather_city = State()

# --- KLAVIATURA ---
def get_main_menu():
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text="🌤 Ob-havo"), KeyboardButton(text="🆔 Mening ID"))
    builder.row(KeyboardButton(text="🖼 Rasm qidirish"), KeyboardButton(text="💱 Kurslar"))
    builder.row(KeyboardButton(text="❔ Yordam"))
    return builder.as_markup(resize_keyboard=True)

# --- START ---
@dp.message(Command("start"))
async def start_handler(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        f"Assalomu alaykum, {message.from_user.full_name}! 👋\n\n"
        "Barcha funksiyalari tuzatilgan botga xush kelibsiz.\n"
        "Quyidagi tugmalardan foydalanishingiz mumkin:",
        reply_markup=get_main_menu()
    )

# --- YORDAM (Tuzatildi) ---
@dp.message(F.text == "❔ Yordam")
@dp.message(Command("help"))
async def help_handler(message: types.Message):
    help_text = (
        "📚 **Botdan foydalanish yo'riqnomasi:**\n\n"
        "1️⃣ **ID:** ID raqamingizni bilish uchun 'Mening ID' tugmasini bosing.\n"
        "2️⃣ **Ob-havo:** Shahar nomini yozing va ob-havoni biling.\n"
        "3️⃣ **Rasm qidirish:** Kalit so'z yozing (masalan: 'olma') va rasm oling.\n"
        "4️⃣ **Video yuklash:** YouTube, Instagram yoki TikTok havolasini (link) yuboring.\n"
        "5️⃣ **QR Kod:** Shunchaki biror matn yuborsangiz, uni QR kodga aylantiraman."
    )
    await message.answer(help_text, parse_mode="Markdown")

# --- ID ANIQLASH ---
@dp.message(F.text == "🆔 Mening ID")
async def get_id(message: types.Message):
    await message.reply(f"Sizning ID raqamingiz: `{message.from_user.id}`", parse_mode="Markdown")

# --- VALYUTA KURSLARI (Tuzatildi) ---
@dp.message(F.text == "💱 Kurslar")
async def get_currency(message: types.Message):
    try:
        # Markaziy bankning rasmiy ochiq API xizmati
        url = "https://cbu.uz/uz/arkhiv-kursov-valyut/json/"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=10) as resp:
                res = await resp.json()
                # Dollar, Yevro va Rubl kurslarini qidiramiz
                usd = next(item for item in res if item["Ccy"] == "USD")
                eur = next(item for item in res if item["Ccy"] == "EUR")
                rub = next(item for item in res if item["Ccy"] == "RUB")
                
                text = (
                    "🏦 **Markaziy bank kurslari:**\n\n"
                    f"🇺🇸 1 USD = {usd['Rate']} so'm\n"
                    f"🇪🇺 1 EUR = {eur['Rate']} so'm\n"
                    f"🇷🇺 1 RUB = {rub['Rate']} so'm\n\n"
                    f"📅 Sana: {usd['Date']}"
                )
                await message.answer(text, parse_mode="Markdown")
    except Exception as e:
        logger.error(f"Valyuta xatosi: {e}")
        await message.answer("⚠️ Hozirda kurslarni olishda muammo bor. Keyinroq urinib ko'ring.")

# --- OB-HAVO ---
@dp.message(F.text == "🌤 Ob-havo")
async def weather_btn(message: types.Message, state: FSMContext):
    await state.set_state(BotStates.waiting_for_weather_city)
    await message.answer("Qaysi shahar ob-havosi kerak? (Masalan: Tashkent)", reply_markup=types.ReplyKeyboardRemove())

@dp.message(BotStates.waiting_for_weather_city)
async def process_weather(message: types.Message, state: FSMContext):
    city = message.text
    try:
        url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={WEATHER_API_KEY}&units=metric&lang=uz"
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as resp:
                res = await resp.json()
                if res.get("cod") != 200:
                    await message.answer("❌ Shahar topilmadi. Qaytadan urinib ko'ring (Inglizcha yozib ko'ring).", reply_markup=get_main_menu())
                    await state.clear()
                    return
                
                temp = res["main"]["temp"]
                desc = res["weather"][0]["description"]
                await message.answer(f"📍 {res['name']}\n🌡 Harorat: {temp}°C\n☁️ Holat: {desc.capitalize()}", reply_markup=get_main_menu())
                await state.clear()
    except Exception:
        await message.answer("⚠️ Ma'lumot olishda xato.", reply_markup=get_main_menu())
        await state.clear()

# --- RASM QIDIRISH (Tuzatildi) ---
@dp.message(F.text == "🖼 Rasm qidirish")
async def img_btn(message: types.Message, state: FSMContext):
    await state.set_state(BotStates.waiting_for_img_query)
    await message.answer("Qanday rasm qidiramiz? (Masalan: mushukcha)", reply_markup=types.ReplyKeyboardRemove())

@dp.message(BotStates.waiting_for_img_query)
async def process_img(message: types.Message, state: FSMContext):
    query = message.text
    try:
        # Unsplash bepul ochiq tasvirlar xizmati (source yopilgan, shuning uchun pexels yoki boshqa placeholder ishlatamiz)
        # Soddaroq bo'lishi uchun quyidagi havoladan foydalanamiz:
        photo_url = f"https://loremflickr.com/1024/768/{query}"
        await message.answer_photo(photo_url, caption=f"🔍 '{query}' bo'yicha topilgan rasm.", reply_markup=get_main_menu())
        await state.clear()
    except Exception:
        await message.answer("❌ Rasm yuklashda xatolik yuz berdi.", reply_markup=get_main_menu())
        await state.clear()

# --- VIDEO YUKLASH (Tuzatildi va optimallashtirildi) ---
@dp.message(F.text.regexp(r'(https?://[^\s]+)'))
async def video_handler(message: types.Message):
    url = message.text
    status = await message.answer("⏳ Video tahlil qilinmoqda, kuting...")
    
    try:
        import yt_dlp
        file_name = f"vid_{message.from_user.id}_{int(datetime.now().timestamp())}.mp4"
        file_path = f"downloads/{file_name}"
        
        ydl_opts = {
            'format': 'best[ext=mp4]/best',
            'outtmpl': file_path,
            'max_filesize': 49 * 1024 * 1024, # 49MB chegara
            'quiet': True,
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            # Faylni thread ichida yuklab olish (bot muzlab qolmasligi uchun)
            await asyncio.to_thread(ydl.download, [url])
            
            if os.path.exists(file_path):
                video = FSInputFile(file_path)
                await message.answer_video(video, caption="✅ Video tayyor!")
                os.remove(file_path)
            else:
                await message.answer("❌ Videoni yuklab bo'lmadi. Hajmi juda katta bo'lishi mumkin.")
    except Exception as e:
        logger.error(f"Video xatosi: {e}")
        await message.answer("⚠️ Link noto'g'ri yoki ushbu videoni yuklab bo'lmadi.")
    finally:
        await status.delete()

# --- QR KOD ---
@dp.message(F.text)
async def create_qr(message: types.Message, state: FSMContext):
    # Agar bot biror buyruqni kutayotgan bo'lsa, QR yasama
    current_state = await state.get_state()
    if current_state is not None:
        return

    # Menyu tugmalarini QR yasamaslik uchun
    if message.text in ["🌤 Ob-havo", "🆔 Mening ID", "🖼 Rasm qidirish", "💱 Kurslar", "❔ Yordam"]:
        return

    try:
        def generate_qr(text):
            qr = qrcode.make(text)
            bio = BytesIO()
            qr.save(bio, format="PNG")
            bio.seek(0)
            return bio

        bio = await asyncio.to_thread(generate_qr, message.text)
        await message.answer_photo(BufferedInputFile(bio.read(), filename="qr.png"), caption="✅ QR kod tayyor!")
    except Exception:
        await message.answer("⚠️ QR kod yaratishda xato.")

# --- ASOSIY ---
async def main():
    if not os.path.exists("downloads"):
        os.makedirs("downloads")
    print("Bot muvaffaqiyatli ishga tushdi!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        print("Bot to'xtatildi.")