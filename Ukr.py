from aiogram import Bot, Dispatcher, Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart, Command, CommandObject
from aiogram.fsm.storage.memory import MemoryStorage
from flask import Flask
from threading import Thread
import asyncio
import os
import random
import time
from datetime import datetime, timedelta
from collections import Counter
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
from bson import ObjectId
from pymongo import ReturnDocument
import logging
from html import escape
from pymongo.errors import DuplicateKeyError
from aiogram.exceptions import TelegramBadRequest
from zoneinfo import ZoneInfo

load_dotenv()

# ================== Flask для Render ==================
app = Flask('')

@app.route('/')
def home():
    return "Бот працює, братан!"

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

# ================== Конфіг ==================
TOKEN = os.getenv("BOT_TOKEN")
MONGO_URL = os.getenv("MONGO_URL")
GROUP_ID = -1002128624256
ADMIN_ID = 1876083446

bot = Bot(token=TOKEN)
dp = Dispatcher(storage=MemoryStorage())
router = Router()

mongo_client = AsyncIOMotorClient(MONGO_URL)
db = mongo_client["casino_bot_db"]
users_collection = db["users"]
casino_collection = db["casino"]
market_collection = db["market"]
settings_collection = db["settings"]
labs_collection = db["labs"]
infections_collection = db["infections"]
pigs_collection = db["pigs"]
pig_queue_collection = db["pig_queue"]

last_farm_time = {}
FARM_COOLDOWN = 3600
ITEM_COOLDOWN = 3600

# Активні ігри казино (короткоживучі)
active_casino_games = {}
# ================== Дуелі ==================
pending_duels = {}      # duel_id -> дані пропозиції
active_duels = {}       # duel_id -> дані активної дуелі
DUEL_ACCEPT_TIME = 300  # 5 хвилин на прийняття
pending_arest = {}  # user_id: expire_timestamp
AREST_CHOICE_TIME = 600  # 10 хвилин

# ================== Константи ==================
ITEMS = {
    "marijuana": {"name": "Марихуана", "seed_price": 15, "base_avg": 17, "fluct": 5, "zmina": 3},
    "hashish":   {"name": "Гашиш",     "seed_price": 30, "base_avg": 35, "fluct": 10, "zmina": 5},
    "poppy":     {"name": "Мак",       "seed_price": 60, "base_avg": 75, "fluct": 20, "zmina": 10},
    "cocaine":   {"name": "Кокаїн",    "seed_price": 120, "base_avg": 150, "fluct": 40, "zmina": 25},
    "katinon":   {"name": "Катінон",    "seed_price": 250, "base_avg": 300, "fluct": 80, "zmina": 50},
    "ephedrin":   {"name": "Ефедрін",    "seed_price": 500, "base_avg": 600, "fluct": 160, "zmina": 100},
}

# ================= Налаштування ворів =====================
# protect_level:
#   1 — рятує звичайна охорона (has_protection) АБО покращена (has_protection2)
#   2 — рятує ТІЛЬКИ покращена охорона (has_protection2)
#   0 — ніяка охорона не рятує (повний піздець)

THIEVES = {
    "1": {"name": "Вор",         "days": 2, "percent": 0.20, "protect_level": 1, "start_msg": "🕵️ Вор активований на 2 дні",             "stop_msg": "Вор зупинений"},
    "2": {"name": "Вор",         "days": 5, "percent": 0.10, "protect_level": 1, "start_msg": "🕵️ Вор активований на 5 днів",            "stop_msg": "Вор зупинений"},
    "3": {"name": "Вор",         "days": 1, "percent": 0.50, "protect_level": 1, "start_msg": "🕵️ Вор активований на 1 день",            "stop_msg": "Вор зупинений"},
    "4": {"name": "Вор майстер", "days": 3, "percent": 0.25, "protect_level": 2, "start_msg": "🕵️ Вор майстер активований на 3 дні",     "stop_msg": "Вор майстер зупинений"},
    "5": {"name": "Супер вор",   "days": 5, "percent": 0.50, "protect_level": 0, "start_msg": "🕵️ Наступні 5 днів буде піздець",         "stop_msg": "Ад зупинений"},
}

ECONOM_MESSAGES = {
    "1": "📢 Долар упаде завтра\n\nТреба запастися врожаєм.",
    "2": "📢 Долар виросте завтра\n\nПродавайте все.",
    "3": "📢 Курс долара змінеться\n\nГотуйтесь."
}

SUPER_POWERS = [
    "ти вмієш літати",
    "ти керуєш вогнем",
    "ти читаєш думки",
    "ти стріляєш лазерами з глаз",
    "ти можеш ставати невидимим",
    "у тебе супер-сила",
    "ти дихаєш під водою",
    "ти телепортуєшся",
    "час зупиняється, коли ти кліпаєш",
    "ти розумієш мову тварин",
    "ти керуєш погодою",
    "ти вмієш проходити крізь стіни",
    "ти можеш клонувати себе",
    "ти бачиш майбутнє на 5 секунд уперед",
    "ти біжиш швидше за звук",
    "ти можеш змінювати колір волосся силою думки",
    "ти розмовляєш з технікою, і вона тебе слухається",
    "ти вмієш відновлюватися після будь-яких ран",
    "ти керуєш гравітацією",
    "ти можеш ставати гігантом",
    "ти можеш зменшуватися до розміру кота",
    "ти матеріалізуєш їжу з повітря",
    "ти вмієш телепатично спілкуватися з будь-ким",
    "ти керуєш електрикою",
    "ти завжди знаєш, де лежить будь-яка загублена річ",
    "ти можеш перетворювати воду на лимонад",
    "ти керуєш льодом",
    "ти вмієш літати, але тільки задом наперед",
    "ти заморожуєш предмети поглядом",
    "ти можеш перемотувати час на хвилину назад",
    "ти керуєш тінями",
    "ти вмієш оживляти малюнки",
    "ти можеш лікувати дотиком",
    "ти завжди виграєш у камінь-ножиці-папір",
    "ти чуєш, що думають кішки",
    "ти притягуєш до себе будь-який метал",
    "ти можеш стрибати на 20 метрів угору",
]

SIDE_EFFECTS = [
    "але тільки по понеділках",
    "але після цього сильно хочеться спати",
    "але твій голос стає як у міньйона",
    "але ти на годину забуваєш, як тебе звати",
    "але тільки коли тримаєш у руках ложку",
    "але від тебе пахне рибою",
    "але ти весь час падаєш на ліве коліно",
    "але твої зуби стають яскраво-зеленими",
    "але тільки якщо ти босоніж",
    "але навколо починають літати голуби і заважати тобі",
    "але в цей момент ти говориш тільки римами",
    "але в тебе починається гикавка на 3 години",
    "але твоє волосся стає рожевим",
    "але кожні 5 хвилин ти мимоволі кричиш «кукареку»",
    "але ти розумієш лише мову собак, а людей не чуєш",
    "але тільки коли ніхто на тебе не дивиться",
    "але після цього ти хочеш їсти борщ, і тільки борщ",
    "але твоя тінь тікає від тебе на цілий день",
    "але ти починаєш говорити задом наперед",
    "але всі навколо чують твої думки",
    "але в тебе вискакує на лобі напис «ЛОХ»",
    "але ти смердиш шкарпетками",
    "але тільки під час повного місяця",
    "але тебе супроводжує музика з 90-х",
    "але кожен твій крок супроводжує звук скрипучих дверей",
    "але ти став на 10 см нижчим на добу",
    "але тільки якщо ти стоїш на одній нозі",
    "але всі навколо починають звати тебе Валєрою",
    "але в тебе замість голосу пищить гумова качка",
    "але ти не можеш вимовити літеру «р»",
    "але після кожного використання ти чхаєш конфетті",
    "але тільки коли близько до тебе є хоча б один кактус",
    "але з кишень починають сипатися насіння соняшника",
    "але ти постійно смієшся як лиходій із мультика",
    "але тебе супроводжує невидимий оркестр, який грає марш",
    "але в цей момент усі тебе сприймають як довбойоба",
    "але твої руки на добу стають липкими",
    "але ти тимчасово перетворюєшся на собаку",
]

# ================== Хряки ==================
PIG_TZ = ZoneInfo("Europe/Kyiv")
PIG_START_MASS = 10          # кг сала на старті
GROW_MIN, GROW_MAX = 5, 30   # скільки кг дає /grow
FIGHT_GAIN_BASE = 10         # нагорода при рівних масах
FIGHT_GAIN_MIN = 1           # менше цього переможець не отримає
FIGHT_GAIN_MAX = 30          # більше цього теж
CRIT_MIN, CRIT_MAX = 5, 35   # межі денного шансу крита, %
FIGHT_ROUNDS = 3
FIGHT_QUEUE_TTL = 24 * 3600  # скільки чекає в черзі перший гравець, сек

pig_fight_lock = asyncio.Lock()

FIGHT_INTROS = [
    "Кидається монета, і {a} починає сутичку",
    "У {a} панівна висота, і він видає войовничий клич",
    "{a} з розгону стрибає на купу гною і гордо хрюкає",
    "{a} і {d} зійшлися посеред свинарника. Перший ривок за {a}",
]

# {a} - той, хто виграв раунд і б'є, {d} - той, хто програв раунд
FIGHT_ATTACKS = [
    "{a} кинув суперника в калюжу",
    "{a} провів потужну зуботичину",
    "{a} вкусив ворога за шосте підборіддя",
    "{a} вдарив опонента лобом у рильце",
    "{a} обрушив свої копитця на ворога",
    "{a} сміливо пукнув ворогові в обличчя",
    "{a} з розгону влетів у ворога всім салом",
]

FIGHT_DEFENSES = [
    "{d} влаштовує барраж грудками бруду, але {a} встигає накритися коритом",
    "{d} робить свинячий дропкік, але {a} ловить його і ставить назад на землю",
    "{d} проводить атаку, але {a} успішно захищається",
    "{d} намагається вкусити за хвіст, але {a} вивертається",
    "{d} біжить на таран, але {a} відступає вбік, і {d} впирається в паркан",
]

FIGHT_ENDINGS = [
    "🐖 {d} тікає назад у свинарник, {a} упивається перемогою, отримуючи {gain}кг чистого сала",
    "🥇 {a} скуштував чужого сала! Сьогодні він нажер {gain}кг сала.",
    "🥇 {d} ховається в кущах, а {a} гордо йде до корита і додає {gain}кг сала",
]



CASINO_BETS = [10, 50, 300]          # потім заміниш
CASINO_PRICE = 300               # потім заміниш
PROTECTION_PRICE = 150
PROTECTION2_PRICE = 500
ADVOCAT_PRICE = 50
FREEZE_PRICE = 5
ROT_TIME = 86400  # Время до гниения в секундах (86400 = 24 часа, 3600 = 1 час)
ECONOM_PRICE = 300
DUEL_TURN_TIME = 120  # секунд на ход
PATHOGEN_BASE = 2           # пробірок на старті (1 рівень місткості)
MAX_LVL = 30                # макс. рівень будь-якого навику
UPGRADE_BASE_COST = 75      # ціна підвищення = 50 * поточний рівень
RES_PER_HOUR_BASE = 4       # біо-ресурс/год від жертви на 1 рів. летальності
RES_PER_HOUR_STEP = 2       # + стільки за кожен наступний рівень
SKILL_MAX = {"cap": 9}      # свій ліміт для місткості: 7 рів = 8 пробірок
SKILLS = {
    "sci":  ("👨‍🔬 Вчені",      "lvl_sci"),
    "cap":  ("🧪 Місткість",   "lvl_cap"),
    "inf":  ("🦠 Заразність",  "lvl_inf"),
    "imm":  ("🛡 Імунітет",    "lvl_imm"),
    "leth": ("☠️ Летальність", "lvl_leth"),
}



DEFAULT_USER = {
    "balance": 0,
    "has_protection": False,
    "has_protection2": False,
    "has_econom": False,
    "has_advocat": False,
    "arest": False,
    "arest_end": 0,
    "last_zaderjanie_at": 0,
}




# ================== Допоміжні функції ==================

def default_inventory() -> dict:
    return {key: {"normal": [], "frozen": 0} for key in ITEMS}

async def ensure_user(user_id: int) -> dict:
    user = await users_collection.find_one_and_update(
        {"user_id": user_id},
        {"$setOnInsert": {**DEFAULT_USER, "inventory": default_inventory()}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )

    updates = {k: v for k, v in DEFAULT_USER.items() if k not in user}
    inv = user.get("inventory", {})
    for key in ITEMS:
        if key not in inv:
            updates[f"inventory.{key}"] = {"normal": [], "frozen": 0}

    if updates:
        await users_collection.update_one({"user_id": user_id}, {"$set": updates})
        user = await users_collection.find_one({"user_id": user_id})

    return user

async def get_balance(user_id: int) -> int:
    user = await ensure_user(user_id)
    return user["balance"]

async def update_balance(user_id: int, delta: int):
    await ensure_user(user_id)
    await users_collection.update_one(
        {"user_id": user_id},
        {"$inc": {"balance": delta}}
    )

async def get_inventory(user_id: int) -> dict:
    user = await ensure_user(user_id)
    return user.get("inventory", {})

async def add_item(user_id: int, item: str, frozen: bool = False, amount: int = 1):
    await ensure_user(user_id)
    if frozen:
        await users_collection.update_one(
            {"user_id": user_id},
            {"$inc": {f"inventory.{item}.frozen": amount}}
        )
    else:
        now = time.time()
        timestamps = [now] * amount
        await users_collection.update_one(
            {"user_id": user_id},
            {"$push": {f"inventory.{item}.normal": {"$each": timestamps}}}
        )

async def remove_item(user_id: int, item: str, frozen: bool = False, amount: int = 1) -> bool:
    await clean_rotten_items(user_id)  # спочатку чистимо гниль

    # ---------- Заморожені: вже атомарно (умова + зміна в одній команді) ----------
    if frozen:
        path = f"inventory.{item}.frozen"
        result = await users_collection.update_one(
            {"user_id": user_id, path: {"$gte": amount}},
            {"$inc": {path: -amount}}
        )
        return result.modified_count > 0

    # ---------- Звичайні: оптимістичне блокування з повторними спробами ----------
    path = f"inventory.{item}.normal"

    for _ in range(5):  # кілька спроб, якщо хтось встиг змінити дані між нашими кроками
        user = await users_collection.find_one({"user_id": user_id})
        if not user:
            return False

        raw = user.get("inventory", {}).get(item, {}).get("normal", [])

        # Сумісність зі старою базою, де лежить число
        normal = [time.time()] * raw if isinstance(raw, int) else list(raw)

        now = time.time()
        ready = sorted(ts for ts in normal if ts <= now)
        if len(ready) < amount:
            return False

        # Беремо amount найстаріших готових
        to_remove = ready[:amount]
        new_normal = list(normal)
        for ts in to_remove:
            new_normal.remove(ts)  # прибирає рівно одне входження

        # Ключовий момент: записуємо ТІЛЬКИ якщо масив у базі досі такий самий,
        # яким ми його прочитали
        result = await users_collection.update_one(
            {"user_id": user_id, path: raw},
            {"$set": {path: new_normal}}
        )

        if result.modified_count == 1:
            return True  # успішно забрали

        # modified_count == 0: хтось змінив масив поки ми рахували, пробуємо ще раз

    return False  # не вдалося після кількох спроб

async def get_current_prices() -> dict:
    settings = await settings_collection.find_one({"_id": "main"})
    if not settings or "prices" not in settings:
        prices = {k: v["base_avg"] for k, v in ITEMS.items()}
        await settings_collection.update_one(
            {"_id": "main"},
            {"$set": {"prices": prices}},
            upsert=True
        )
        return prices
    return settings["prices"]

async def get_sell_price(item: str) -> int:
    prices = await get_current_prices()
    avg = prices.get(item, ITEMS[item]["base_avg"])
    fluct = ITEMS[item]["fluct"]
    return random.randint(max(1, avg - fluct), avg + fluct)

async def get_seed_prices() -> dict:
    settings = await settings_collection.find_one({"_id": "main"})
    if not settings or "seed_prices" not in settings:
        prices = {k: v["seed_price"] for k, v in ITEMS.items()}
        await settings_collection.update_one(
            {"_id": "main"},
            {"$set": {"seed_prices": prices}},
            upsert=True
        )
        return prices
    return settings["seed_prices"]

async def get_casino():
    doc = await casino_collection.find_one({"_id": "main"})
    if not doc:
        doc = {"_id": "main", "owner_id": None, "is_active": False}
        await casino_collection.insert_one(doc)
    return doc

async def set_casino_owner(owner_id: int | None):
    await casino_collection.update_one(
        {"_id": "main"},
        {"$set": {"owner_id": owner_id, "is_active": owner_id is not None}},
        upsert=True
    )

@router.callback_query(F.data.startswith("choose_arest_"))
async def choose_arest_callback(callback: CallbackQuery):
    owner_id = int(callback.data.rsplit("_", 1)[1])
    if callback.from_user.id != owner_id:
        await callback.answer("Це не твій вибір!", show_alert=True)
        return

    user_id = callback.from_user.id

    expire = pending_arest.pop(user_id, None)
    if expire is None:
        await callback.answer("Вибір вже неактуальний", show_alert=True)
        return

    await force_arest(user_id)

    await callback.answer("Ти сів у тюрму на 1 день!", show_alert=True)
    await callback.message.edit_text("🔒 Тебе заарештували. Наступні 24 години ферма, шоп і продаж закриті.")

@router.callback_query(F.data.startswith("try_bribe_"))
async def try_bribe_callback(callback: CallbackQuery):
    owner_id = int(callback.data.rsplit("_", 1)[1])
    if callback.from_user.id != owner_id:
        await callback.answer("Це не твій вибір!", show_alert=True)
        return

    user_id = callback.from_user.id

    expire = pending_arest.pop(user_id, None)
    if expire is None:
        await callback.answer("Вибір вже неактуальний", show_alert=True)
        return

    if not await try_spend(user_id, 100):
        pending_arest[user_id] = expire   # повертаємо вибір
        await callback.answer("Немає 100$ на взятку!", show_alert=True)
        return

    # === ВАЖЛИВО: ставимо кулдаун одразу ===
    await users_collection.update_one(
        {"user_id": user_id},
        {"$set": {"last_zaderjanie_at": time.time()}}
    )

    roll = random.random()
    if roll < 0.25:
        # Не повезло
        await force_arest(user_id)
        await callback.answer("Невдалося!", show_alert=True)
        await callback.message.edit_text(
            "👮‍♂️ Міліція взяла 100$ і все одно арештувала тебе на 1 день!"
        )
    else:
        # Пощастило
        await callback.answer("Вдалося!", show_alert=True)
        await callback.message.edit_text(
            "🎉 Міліція взяла бабки і відпустила тебе. Тобі пощастило."
        )

@router.message(Command("vubir"))
async def cmd_vubir(message: Message):
    user_id = message.from_user.id
    await ensure_user(user_id)

    text = (
        "🛒 <b>Вибір</b>\n\n"
        "Тебе прижала міліція. Вибирай:\n"
        "• Арест на 1 день (без ферми, шопа та продажу)\n"
        "• Дати взятку 100$ (<b>Увага:</b> шанс, що мусора заберуть бабки і все одно посадять — 25%!)"
    )
    buttons = [
        [InlineKeyboardButton(text="🔒 Піти в тюрму на 1 день", callback_data=f"choose_arest_{user_id}")],
        [InlineKeyboardButton(text="💸 Дати взятку 100$ (ризик 25%)", callback_data=f"try_bribe_{user_id}")]
    ]

    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    await message.answer(text, reply_markup=kb, parse_mode="HTML")

async def is_krizis() -> bool:
    settings = await settings_collection.find_one({"_id": "main"}) or {}
    return settings.get("krizis", False)

async def is_jailed(user_id: int) -> bool:
    user = await ensure_user(user_id)
    if not user.get("arest"):
        return False
    if time.time() < user.get("arest_end", 0):
        return True
    await users_collection.update_one({"user_id": user_id}, {"$set": {"arest": False}})
    return False

def user_tag(user) -> str:
    """@юзернейм, а якщо його немає, то ім'я з посиланням на профіль."""
    if user.username:
        return f"@{user.username}"
    return f"<a href='tg://user?id={user.id}'>{escape(user.first_name)}</a>"

def today_key() -> str:
    """Календарний день за Києвом, наприклад 2026-11-27."""
    return datetime.now(PIG_TZ).strftime("%Y-%m-%d")

# ================== Старт ==================

@router.message(CommandStart())
async def start_command(message: Message):
    await ensure_user(message.from_user.id)
    await message.reply(
        "Привіт, братан\n\n"
        "Команди:\n"
        "/balance — баланс\n"
        "/shop — магазин\n"
        "/inv — інвентар\n"
        "/market — дошка оголошень\n"
        "/casino — казино\n"
        "ферма — заробити бабло\n"
        "/top — топ бариг\n"
        "/grow — нагодувати хряка\n"
        "/pigtop — топ хряків\n"
        "/fight — битва хряків\n"
        "/name — назвати хряка\n"
        "/pig — мій хряк\n"
        "/duel — дуель\n"
        "/lab — лабораторія\n"
        "заразити — заразити людину (у відповіді)\n"
        "/biotop — рейтинг лабораторій\n"
        "побочка — отримати суперсилу"
        )
    
# ================== Баланс ==================

@router.message(Command("balance"))
async def cmd_balance(message: Message):
    user_id = message.from_user.id
    await ensure_user(user_id)
    await try_steal(user_id)  # перевірка вора
    await try_arest(user_id)
    balance = await get_balance(user_id)
    user = await users_collection.find_one({"user_id": user_id})
    if user.get("has_protection2"):
        prot = "🛡🛡 Охорона II (максимальна)"
    elif user.get("has_protection"):
        prot = "✅ Звичайна охорона"
    else:
        prot = "❌ Немає охорони"

    await message.answer(
        f"💰 У тебе в кишені: <b>{balance}</b> $\n"
        f"🛡 {prot}",
        parse_mode="HTML"
    )

# ================== Ферма ==================

@router.message(F.text.lower() == "ферма")
async def ferma(message: Message):
    user_id = message.from_user.id
    await ensure_user(user_id)
    await try_steal(user_id)
    await try_arest(user_id)

    user = await ensure_user(message.from_user.id) # или callback.from_user.id
    if await is_jailed(user_id):
        await message.answer("🔒 Ти в тюрмі, куди сунешся? Чекай звільнення.")
        return
    
    now = time.time()
    if user_id in last_farm_time:
        left = FARM_COOLDOWN - (now - last_farm_time[user_id])
        if left > 0:
            minutes = int(left // 60)
            seconds = int(left % 60)
            await message.answer(f"⏳ Ще рано. Чекай {minutes} хв {seconds} сек")
            return
    
    last_farm_time[user_id] = now

    if await is_krizis():
        bablo = random.randint(0, 5)

        if bablo == 0:
            await message.answer("Ніхуя не випало 😅 Спробуй пізніше")
        else:
            await update_balance(user_id, bablo)
            new_bal = await get_balance(user_id)
            await message.answer(
            f"💰 Заробив <b>{bablo}</b> $\n"
            f"Тепер у тебе: {new_bal}",
            parse_mode="HTML"
            )
        await message.answer("нахуй пішов")
        return

    bablo = random.randint(0, 10)

    if bablo == 0:
        await message.answer("Ніхуя не випало 😅 Спробуй пізніше")
    else:
        await update_balance(user_id, bablo)
        new_bal = await get_balance(user_id)
        await message.answer(
            f"💰 Заробив <b>{bablo}</b> $\n"
            f"Тепер у тебе: {new_bal}",
            parse_mode="HTML"
        )

# ================== Магазин ==================

@router.message(Command("shop"))
async def cmd_shop(message: Message):
    user_id = message.from_user.id
    user = await ensure_user(message.from_user.id) # или callback.from_user.id
    if await is_jailed(user_id):
        await message.answer("🔒 Ти в тюрмі, куди сунешся? Чекай звільнення.")
        return


    if await is_krizis():
        await message.answer("нахуй пішов")
        return

    await ensure_user(message.from_user.id)
    seed_prices = await get_seed_prices()
    settings = await settings_collection.find_one({"_id": "main"}) or {}
    deficit_items = settings.get("deficit_items", [])

    text = "🛒 <b>Магазин</b>\n\n"
    text += "<b>Насіння</b> (треба чекати годину для врожаю):\n"
    buttons = []

    for key, data in ITEMS.items():
        price = seed_prices.get(key, data["seed_price"])
        if key in deficit_items:
            text += f"• {data['name']} — <b>❌ ДЕФІЦИТ</b>\n"
            buttons.append([InlineKeyboardButton(text=f"❌ {data['name']} (немає)", callback_data=f"buy_seed_{key}")])
        else:
            text += f"• {data['name']} — {price}$\n"
            buttons.append([InlineKeyboardButton(text=f"{data['name']} {price}$", callback_data=f"buy_seed_{key}")])

    text += f"\n🛡 Охорона (назавжди) — {PROTECTION_PRICE}$\n"
    text += f"🛡🛡 Охорона II (від майстра) — {PROTECTION2_PRICE}$\n"
    text += f"📈 Економічна розвідка — {ECONOM_PRICE}$\n"
    text += f"Адвокат — {ADVOCAT_PRICE}$\n"    
    text += f"🎰 Казино — {CASINO_PRICE}$\n"

    buttons.append([InlineKeyboardButton(text=f"Охорона {PROTECTION_PRICE}$", callback_data="buy_protection")])
    buttons.append([InlineKeyboardButton(text=f"Охорона II {PROTECTION2_PRICE}$", callback_data="buy_protection2")])
    buttons.append([InlineKeyboardButton(text=f"Купити економічну розвідку {ECONOM_PRICE}$", callback_data="buy_econom")])
    buttons.append([InlineKeyboardButton(text=f"Купити адвоката {ADVOCAT_PRICE}$", callback_data="buy_advocat")])
    buttons.append([InlineKeyboardButton(text=f"Купити казино {CASINO_PRICE}$", callback_data="buy_casino")])

    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    await message.answer(text, reply_markup=kb, parse_mode="HTML")

@router.callback_query(F.data == "buy_protection2")
async def buy_protection2(callback: CallbackQuery):
    user_id = callback.from_user.id
    user = await ensure_user(user_id)

    if user.get("has_protection2"):
        await callback.answer("У тебе вже є Охорона II!", show_alert=True)
        return

    result = await users_collection.update_one(
        {
            "user_id": user_id,
            "has_protection2": {"$ne": True},
            "balance": {"$gte": PROTECTION2_PRICE}
        },
        {
            "$inc": {"balance": -PROTECTION2_PRICE},
            "$set": {"has_protection2": True}
        }
    )

    if result.modified_count == 0:
        await callback.answer("Не вистачає бабла", show_alert=True)
        return

    await callback.answer()
    await callback.message.answer("🛡🛡 Охорону II купив! Тепер навіть Вор-майстер тебе не дістане.")

@router.callback_query(F.data.startswith("buy_seed_"))
async def buy_seed(callback: CallbackQuery):
    user_id = callback.from_user.id
    item = callback.data.replace("buy_seed_", "")

    if await is_krizis():
        await callback.answer("нахуй пішов", show_alert=True)
        return
    
    if await is_jailed(user_id):
        await callback.answer("🔒 Ти в тюрмі, куди сунешся? Чекай звільнення.")
        return

    if item not in ITEMS:
        await callback.answer("Хуйня якась", show_alert=True)
        return

    # 1. Спочатку перевіряємо дефіцит (ДО списання грошей!)
    settings = await settings_collection.find_one({"_id": "main"}) or {}
    deficit_items = settings.get("deficit_items", [])
    if item in deficit_items:
        await callback.answer("Немає товара, бля (Дефіцит)", show_alert=True)
        return

    # 2. Беремо актуальну ціну і списуємо гроші
    seed_prices = await get_seed_prices()
    price = seed_prices.get(item, ITEMS[item]["seed_price"])

    if not await try_spend(user_id, price):
        await callback.answer("Немає бабла, бля", show_alert=True)
        return


    # 3. Видаємо врожай (з'явиться через ITEM_COOLDOWN)
    ready_at = time.time() + ITEM_COOLDOWN
    await users_collection.update_one(
        {"user_id": user_id},
        {"$push": {f"inventory.{item}.normal": ready_at}}
    )

    await callback.answer()
    buyer = user_tag(callback.from_user)
    await callback.message.answer(
        f"✅ {buyer} купив {ITEMS[item]['name']} за {price}$\n"
        f"Врожай з'явиться в інвентарі через 1 годину. Дивись /inv",
        parse_mode="HTML"
    )

@router.callback_query(F.data == "buy_econom")
async def buy_econom(callback: CallbackQuery):
    user_id = callback.from_user.id
    user = await ensure_user(user_id)

    if user.get("has_econom"):
        await callback.answer("У тебе вже є економічна розвідка, нахуй повторно", show_alert=True)
        return

    result = await users_collection.update_one(
        {
            "user_id": user_id,
            "has_econom": {"$ne": True},
            "balance": {"$gte": ECONOM_PRICE}
        },
        {
            "$inc": {"balance": -ECONOM_PRICE},
            "$set": {"has_econom": True}
        }
    )

    if result.modified_count == 0:
        await callback.answer("Не вистачає бабла", show_alert=True)
        return

    await callback.answer()
    await callback.message.answer("Економічну розвідку купив. Тепер ти готовий до всього. Для отримання повідомлень напиши у лс боту")

@router.callback_query(F.data == "buy_protection")
async def buy_protection(callback: CallbackQuery):
    user_id = callback.from_user.id
    user = await ensure_user(user_id)

    if user.get("has_protection"):
        await callback.answer("У тебе вже є охорона, нахуй повторно", show_alert=True)
        return

    result = await users_collection.update_one(
        {
            "user_id": user_id,
            "has_protection": {"$ne": True},
            "balance": {"$gte": PROTECTION_PRICE}
        },
        {
            "$inc": {"balance": -PROTECTION_PRICE},
            "$set": {"has_protection": True}
        }
    )

    if result.modified_count == 0:
        await callback.answer("Не вистачає бабла", show_alert=True)
        return

    await callback.answer()
    await callback.message.answer("🛡 Охорону купив. Тепер вор тебе не дістане.")

@router.callback_query(F.data == "buy_advocat")
async def buy_advocat(callback: CallbackQuery):
    user_id = callback.from_user.id
    user = await ensure_user(user_id)

    if user.get("has_advocat"):
        await callback.answer("У тебе вже є адвокат, нахуй повторно", show_alert=True)
        return

    result = await users_collection.update_one(
        {
            "user_id": user_id,
            "has_advocat": {"$ne": True},
            "balance": {"$gte": ADVOCAT_PRICE}
        },
        {
            "$inc": {"balance": -ADVOCAT_PRICE},
            "$set": {"has_advocat": True}
        }
    )

    if result.modified_count == 0:
        await callback.answer("Не вистачає бабла", show_alert=True)
        return

    await callback.answer()
    await callback.message.answer("🛡 Адвоката купив. Тепер поліція тебе не можливо не троне.")

@router.callback_query(F.data == "buy_casino")
async def buy_casino(callback: CallbackQuery):
    user_id = callback.from_user.id

    res = await casino_collection.update_one(
        {"_id": "main", "owner_id": None},
        {"$set": {"owner_id": user_id, "is_active": True}}
    )
    if res.modified_count == 0:
        await callback.answer("Казино вже хтось купив", show_alert=True)
        return

    if not await try_spend(user_id, CASINO_PRICE):
        await casino_collection.update_one(
            {"_id": "main", "owner_id": user_id},
            {"$set": {"owner_id": None, "is_active": False}}
        )
        await callback.answer("Немає стількох бабок", show_alert=True)
        return

    await callback.answer()
    await callback.message.answer(f"🎰 Вітаю, ти купив казино за {CASINO_PRICE}$.")

# ================== Інвентар ==================
async def clean_rotten_items(user_id: int) -> tuple[dict, list]:
    user = await ensure_user(user_id)
    now = time.time()
    rot_border = now - ROT_TIME  # усе, що "старіше" за цей час, згнило

    # 1. Міграція старого формату (число -> список міток).
    #    Фільтр path: raw гарантує, що ми міняємо, тільки якщо значення не змінилось.
    for item_key in ITEMS:
        path = f"inventory.{item_key}.normal"
        raw = user.get("inventory", {}).get(item_key, {}).get("normal", [])
        if isinstance(raw, int):
            await users_collection.update_one(
                {"user_id": user_id, path: raw},
                {"$set": {path: [now] * raw}}
            )

    # 2. Одна атомарна команда: видаляє згнилі мітки з усіх предметів
    #    і повертає документ ДО змін, щоб порахувати, що саме згнило.
    pull_ops = {
        f"inventory.{item_key}.normal": {"$lte": rot_border}
        for item_key in ITEMS
    }
    before = await users_collection.find_one_and_update(
        {"user_id": user_id},
        {"$pull": pull_ops},
        return_document=ReturnDocument.BEFORE
    )
    if not before:
        return {}, []

    # 3. Рахуємо звіт і будуємо актуальний інвентар з документа "до"
    inv_before = before.get("inventory", {})
    inv_after = {}
    rotten_report = []

    for item_key, data in ITEMS.items():
        item_data = inv_before.get(item_key, {})
        normal = item_data.get("normal", [])
        if isinstance(normal, int):  # на випадок гонки при міграції
            normal = [now] * normal

        fresh = [ts for ts in normal if ts > rot_border]
        rotten_count = len(normal) - len(fresh)

        if rotten_count > 0:
            rotten_report.append(f"{data['name']}: {rotten_count} шт.")

        inv_after[item_key] = {
            "normal": fresh,
            "frozen": item_data.get("frozen", 0)
        }

    return inv_after, rotten_report

@router.message(Command("inv"))
async def cmd_inv(message: Message):
    user_id = message.from_user.id
    inv, rotten_report = await clean_rotten_items(user_id)
    now = time.time()

    text = ""
    if rotten_report:
        text += "🤢 <b>Поки ти спав, частина врожаю згнила:</b>\n"
        text += "• " + "\n• ".join(rotten_report) + "\n\n"

    text += "🎒 <b>Твій інвентар:</b>\n\n"
    has_anything = False
    buttons = []

    for key, data in ITEMS.items():
        normal_list = inv.get(key, {}).get("normal", [])
        if isinstance(normal_list, int):
            normal_list = [now] * normal_list

        ready_list = [ts for ts in normal_list if ts <= now]
        normal = len(ready_list)
        frozen = inv.get(key, {}).get("frozen", 0)

        if normal > 0 or frozen > 0:
            has_anything = True
            text += f"<b>{data['name']}</b>\n"
            if normal > 0:
                # Считаем остаток жизни самого старого готового предмета
                oldest_ts = min(ready_list)
                left_sec = max(0, int(ROT_TIME - (now - oldest_ts)))
                hours = left_sec // 3600
                mins = (left_sec % 3600) // 60

                text += f"  • Звичайний: {normal} шт. (згниє через {hours}г {mins}хв)\n"
                buttons.append([
                    InlineKeyboardButton(text=f"Продати боту {data['name']}", callback_data=f"sellbot_{key}"),
                    InlineKeyboardButton(text=f"❄️ Заморозити ({FREEZE_PRICE}$)", callback_data=f"freeze_{key}")
                ])
                buttons.append([
                    InlineKeyboardButton(text=f"На дошку {data['name']}", callback_data=f"market_add_{key}_0")
                ])
            if frozen > 0:
                text += f"  • Заморожений: {frozen} шт.\n"
                buttons.append([
                    InlineKeyboardButton(text=f"Розморозити", callback_data=f"unfreeze_{key}"),
                    InlineKeyboardButton(text=f"На дошку (зам)", callback_data=f"market_add_{key}_1")
                ])

    if not has_anything:
        text += "Порожньо, бля 🤷‍♂️"

    kb = InlineKeyboardMarkup(inline_keyboard=buttons) if buttons else None
    await message.answer(text, reply_markup=kb, parse_mode="HTML")

@router.callback_query(F.data.startswith("sellbot_"))
async def sell_to_bot(callback: CallbackQuery):
    user_id = callback.from_user.id
    user = await ensure_user(user_id)

    if await is_jailed(user_id):
        await callback.answer("🔒 Ти в тюрмі, куди сунешся? Чекай звільнення.")
        return

    if await is_krizis():
        await callback.answer("нахуй пішов")
        return

    parts = callback.data.split("_")
    item = parts[1]
    # frozen flag not used here, always normal

    success = await remove_item(user_id, item, frozen=False, amount=1)
    if not success:
        await callback.answer("Немає такого врожаю", show_alert=True)
        return

    price = await get_sell_price(item)
    await update_balance(user_id, price)

    await callback.answer()
    await callback.message.answer(
        f"✅ Продав {ITEMS[item]['name']} боту за <b>{price}$</b>",
        parse_mode="HTML"
    )

@router.callback_query(F.data.startswith("freeze_"))
async def freeze_item(callback: CallbackQuery):
    item = callback.data.replace("freeze_", "")
    user_id = callback.from_user.id

    if not await try_spend(user_id, FREEZE_PRICE):
        await callback.answer(f"Треба {FREEZE_PRICE}$ на заморозку!", show_alert=True)
        return

    success = await remove_item(user_id, item, frozen=False, amount=1)
    if not success:
        # Товар уже сгнил или его нет — возвращаем 5$
        await update_balance(user_id, FREEZE_PRICE)
        await callback.answer("Немає свіжого врожаю (можливо, вже згнив)", show_alert=True)
        return

    await add_item(user_id, item, frozen=True, amount=1)
    await callback.answer()
    await callback.message.answer(f"❄️ {ITEMS[item]['name']} заморозив за {FREEZE_PRICE}$. Тепер не згниє.")

@router.callback_query(F.data.startswith("unfreeze_"))
async def unfreeze_item(callback: CallbackQuery):
    item = callback.data.replace("unfreeze_", "")
    user_id = callback.from_user.id

    success = await remove_item(user_id, item, frozen=True, amount=1)
    if not success:
        await callback.answer("Немає замороженого", show_alert=True)
        return

    await add_item(user_id, item, frozen=False, amount=1)
    await callback.answer("Розморожено!")
    await callback.message.answer(f"🌡 {ITEMS[item]['name']} розморожено.")

# ================== Дошка оголошень ==================

@router.message(Command("market"))
async def cmd_market(message: Message):
    listings = await market_collection.find().sort("created_at", -1).limit(15).to_list(15)

    text = "📋 <b>Дошка оголошень</b>\n\n"
    buttons = []

    for listing in listings:
        item_data = ITEMS.get(listing.get("item"))
        if not item_data:
            continue

        frozen_text = " (зам)" if listing.get("frozen") else ""
        seller_name = escape(str(listing.get("seller_name", listing["seller_id"])))
        text += (
            f"• {item_data['name']}{frozen_text} — <b>{listing['price']}$</b>\n"
            f"  від {seller_name}\n\n"
        )
        buttons.append([InlineKeyboardButton(
            text=f"Купити за {listing['price']}$",
            callback_data=f"market_buy_{listing['_id']}"
        )])

    if not buttons:
        await message.answer("Дошка оголошень порожня.")
        return

    await message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons), parse_mode="HTML")

@router.callback_query(F.data.startswith("market_add_"))
async def market_add(callback: CallbackQuery):
    # market_add_{item}_{frozen_flag}
    parts = callback.data.split("_")
    item = parts[2]
    frozen = parts[3] == "1"
    user_id = callback.from_user.id

    # Просимо ціну наступним повідомленням — спрощений варіант
    # Для простоти зараз ставимо фіксовану логіку через окрему команду
    await callback.answer()
    await callback.message.answer(
        f"Щоб виставити {ITEMS[item]['name']}{' (зам)' if frozen else ''} на дошку, "
        f"напиши команду:\n"
        f"<code>/sellmarket {item} {'1' if frozen else '0'} ціна</code>\n\n"
        f"Приклад: <code>/sellmarket {item} {'1' if frozen else '0'} 25</code>",
        parse_mode="HTML"
    )

@router.message(Command("sellmarket"))
async def cmd_sellmarket(message: Message, command: CommandObject):
    user_id = message.from_user.id
    if not command.args:
        await message.answer("Формат: /sellmarket предмет 0/1 ціна\nПриклад: /sellmarket marijuana 0 20")
        return

    try:
        parts = command.args.split()
        if len(parts) < 3:
            await message.answer("Невірний формат. Приклад: /sellmarket marijuana 0 20")
            return
        item = parts[0]
        frozen = parts[1] == "1"
        price = int(parts[2])
    except ValueError:
        await message.answer("Невірний формат")
        return

    if item not in ITEMS:
        await message.answer("Невідомий предмет")
        return
    if price < 1:
        await message.answer("Ціна має бути більше 0")
        return

    success = await remove_item(user_id, item, frozen=frozen, amount=1)
    if not success:
        await message.answer("У тебе немає цього врожаю")
        return

    await market_collection.insert_one({
        "seller_id": user_id,
        "seller_name": message.from_user.first_name,
        "item": item,
        "frozen": frozen,
        "price": price,
        "created_at": time.time()
    })

    await message.answer(f"✅ Виставив {ITEMS[item]['name']} за {price}$ на дошку.")

async def try_spend(user_id: int, amount: int) -> bool:
    await ensure_user(user_id)
    result = await users_collection.update_one(
        {"user_id": user_id, "balance": {"$gte": amount}},
        {"$inc": {"balance": -amount}}
    )
    return result.modified_count > 0

@router.callback_query(F.data.startswith("market_buy_"))
async def market_buy(callback: CallbackQuery):
    listing_id = callback.data.replace("market_buy_", "")
    buyer_id = callback.from_user.id

    try:
        obj_id = ObjectId(listing_id)
    except Exception:
        await callback.answer("Оголошення не знайдено", show_alert=True)
        return

    # 1. Атомарно забираємо лот з ринку, щоб ніхто інший його не перехопив
    listing = await market_collection.find_one_and_delete({"_id": obj_id})
    if not listing:
        await callback.answer("Вже хтось купив або видалено", show_alert=True)
        return

    # 2. Якщо покупець = продавець — повертаємо лот назад на дошку
    if listing["seller_id"] == buyer_id:
        await market_collection.insert_one(listing)
        await callback.answer("Не можна купити своє", show_alert=True)
        return

    price = listing["price"]

    # 3. Пробуємо атомарно списати гроші. Якщо не вистачає — повертаємо лот назад
    paid = await try_spend(buyer_id, price)
    if not paid:
        await market_collection.insert_one(listing)
        await callback.answer("Недостатньо грошей", show_alert=True)
        return

    # 4. Усе пройшло успішно — нараховуємо гроші продавцю і видаємо товар покупцю
    try:
        await add_item(buyer_id, listing["item"], frozen=listing.get("frozen", False), amount=1)
    except Exception:
        logging.exception("market_buy: add_item failed")
        await update_balance(buyer_id, price)       # вернуть деньги покупателю
        await market_collection.insert_one(listing)  # вернуть лот на доску
        await callback.answer("Помилка, гроші повернуто", show_alert=True)
        return
    await update_balance(listing["seller_id"], price)

    await callback.answer("Куплено!")
    await callback.message.answer(
        f"✅ Ти купив {ITEMS[listing['item']]['name']} за {price}$"
    )

    try:
        await bot.send_message(
            listing["seller_id"],
            f"💰 Твій {ITEMS[listing['item']]['name']} купили за {price}$"
        )
    except Exception:
        pass

# ================== Казино ==================

@router.message(Command("casino"))
async def cmd_casino(message: Message):
    user_id = message.from_user.id
    await ensure_user(user_id)

    casino = await get_casino()
    if not casino.get("owner_id"):
        await message.answer("Казино зараз нікому не належить. Купи його в /shop")
        return

    # Показуємо варіанти ставок
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"Ставка {bet}$", callback_data=f"casinobet_{bet}")]
        for bet in CASINO_BETS
    ])

    owner = casino["owner_id"]
    await message.answer(
        f"🎰 <b>Казино</b>\n"
        f"Власник: <code>{owner}</code>\n\n"
        f"Вибери ставку:",
        reply_markup=kb,
        parse_mode="HTML"
    )

@router.callback_query(F.data.startswith("casinobet_"))
async def casino_choose_bet(callback: CallbackQuery):
    user_id = callback.from_user.id
    bet = int(callback.data.replace("casinobet_", ""))

    if bet not in CASINO_BETS:
        await callback.answer("Невірний варіант", show_alert=True)
        return
    
    casino = await get_casino()
    owner_id = casino.get("owner_id")
    if not owner_id:
        await callback.answer("Казино вже не працює", show_alert=True)
        return


    if owner_id == user_id:
        await callback.answer("Не можна грати у своє казино", show_alert=True)
        return

# Владелец должен покрыть максимальный выигрыш (x3)
    if await get_balance(owner_id) < bet * 2:
        await callback.answer("У власника не вистачить грошей на виплату, обери меншу ставку", show_alert=True)
        return

    if not await try_spend(user_id, bet):
        await callback.answer("Немає стількох бабок", show_alert=True)
        return

    # Генеруємо поле
    pool = ["😂"] * 3 + ["😒"] * 2 + ["👍"] * 2 + ["🙊"] * 2
    random.shuffle(pool)

    keyboard_rows = []
    for r in range(3):
        row = []
        for c in range(3):
            idx = r * 3 + c
            row.append(InlineKeyboardButton(text="⬛", callback_data=f"casopen_{user_id}_{idx}"))
        keyboard_rows.append(row)

    markup = InlineKeyboardMarkup(inline_keyboard=keyboard_rows)

    sent = await callback.message.answer(
        f"Ставка: <b>{bet}$</b>\nВідкрий 3 клітинки",
        reply_markup=markup,
        parse_mode="HTML"
    )

    active_casino_games[sent.message_id] = {
        "user_id": user_id,
        "bet": bet,
        "owner_id": owner_id,
        "emojis": pool,
        "opened": set(),
        "finished": False
    }
    await callback.answer()

@router.callback_query(F.data.startswith("casopen_"))
async def casino_open_cell(callback: CallbackQuery):
    parts = callback.data.split("_")
    owner_of_game = int(parts[1])
    cell_idx = int(parts[2])
    user_id = callback.from_user.id

    if user_id != owner_of_game:
        await callback.answer("Це не твоя гра!", show_alert=True)
        return

    msg_id = callback.message.message_id
    game = active_casino_games.get(msg_id)

    if not game or game.get("finished"):
        await callback.answer("Гра вже закінчена", show_alert=True)
        return

    if cell_idx in game["opened"]:
        await callback.answer("Вже відкрито")
        return

    # Захист від лагів — одразу додаємо
    if len(game["opened"]) >= 3:
        await callback.answer("Вже відкрито 3 клітинки")
        return

    game["opened"].add(cell_idx)

    opened_count = len(game["opened"])

    # Оновлюємо клавіатуру
    keyboard_rows = []
    for r in range(3):
        row = []
        for c in range(3):
            idx = r * 3 + c
            if idx in game["opened"]:
                row.append(InlineKeyboardButton(text=game["emojis"][idx], callback_data="noop"))
            else:
                row.append(InlineKeyboardButton(text="⬛", callback_data=f"casopen_{user_id}_{idx}"))
        keyboard_rows.append(row)

    if opened_count < 3:
        await callback.message.edit_text(
            f"Ставка: <b>{game['bet']}$</b>\nВідкрий ще {3 - opened_count}",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard_rows),
            parse_mode="HTML"
        )
        await callback.answer()
        return

    # === Гра закінчена ===
    game["finished"] = True
    active_casino_games.pop(msg_id, None)

    chosen = [game["emojis"][i] for i in game["opened"]]
    counts = Counter(chosen)
    max_count = max(counts.values())

    bet = game["bet"]
    owner_id = game["owner_id"]
    win_amount = 0
    result_text = ""

    if max_count == 3:
        win_amount = bet * 3
        result_text = f"🎉 Джекпот ×3! +{win_amount - bet}$"
    elif max_count == 2:
        win_amount = bet * 2
        result_text = f"🔥 Виграш ×2! +{win_amount - bet}$"
    else:
        result_text = f"💸 Програш -{bet}$"

    # Розрахунки з власником
    if win_amount > 0:
        paid = await try_spend(owner_id, win_amount - bet)
        if paid:
            await update_balance(user_id, win_amount)
        else:
            await update_balance(user_id, bet)   # вернуть ставку
            await set_casino_owner(None)
            result_text = "⚠️ У власника немає грошей на виплату. Ставку повернуто, казино закрито."
    else:
        await update_balance(owner_id, bet)

    # Фінальна клавіатура (все відкрито або ні)
    final_rows = []
    for r in range(3):
        row = []
        for c in range(3):
            idx = r * 3 + c
            if idx in game["opened"]:
                row.append(InlineKeyboardButton(text=game["emojis"][idx], callback_data="noop"))
            else:
                row.append(InlineKeyboardButton(text="⬛", callback_data="noop"))
        final_rows.append(row)

    current_balance = await get_balance(user_id)

    await callback.message.edit_text(
        f"Ставка: <b>{bet}$</b>\n"
        f"{result_text}\n\n"
        f"Твій баланс: <b>{current_balance}$</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=final_rows),
        parse_mode="HTML"
    )

    await callback.answer()

@router.callback_query(F.data == "noop")
async def noop_callback(callback: CallbackQuery):
    await callback.answer()

# ================== Топ ==================

@router.message(Command("top"))
async def cmd_top(message: Message):
    cursor = users_collection.find().sort("balance", -1).limit(10)
    top_users = await cursor.to_list(10)

    if not top_users:
        await message.answer("Поки ніхто нічого не має")
        return

    text = "🏆 <b>Топ бариг:</b>\n\n"
    medals = ["🥇", "🥈", "🥉"] + ["🔹"] * 7

    for i, user_data in enumerate(top_users):
        uid = user_data["user_id"]
        bal = user_data["balance"]
        try:
            user = await bot.get_chat(uid)
            name = escape(user.first_name or str(uid))
        except Exception:
            name = escape(str(uid))
        text += f"{medals[i]} {name} — <b>{bal}$</b>\n"

    await message.answer(text, parse_mode="HTML")

#==================== развлекаловка

@router.message(Command("duel"))
async def cmd_duel(message: Message, command: CommandObject):
    if not message.reply_to_message:
        await message.answer("Відповідай на повідомлення людини, з якою хочеш дуель:\n<code>/duel 50</code>", parse_mode="HTML")
        return

    if not command.args:
        await message.answer("Вкажи ставку: /duel 50")
        return

    try:
        stake = int(command.args.strip())
    except ValueError:
        await message.answer("Ставка має бути числом")
        return

    if stake < 1:
        await message.answer("Мінімальна ставка — 1$")
        return

    challenger_id = message.from_user.id
    target_id = message.reply_to_message.from_user.id

    if message.reply_to_message.from_user.is_bot:
        await message.answer("Ти як з ботом зібрався грати")
        return

    if challenger_id == target_id:
        await message.answer("Тут в себе не хуярять")
        return

    # Перевірка балансів
    bal1 = await get_balance(challenger_id)
    bal2 = await get_balance(target_id)

    if bal1 < stake:
        await message.answer("У тебе недостатньо грошей")
        return
    if bal2 < stake:
        await message.answer("У суперника недостатньо грошей")
        return

    # Перевірка, чи вже в дуелі
    for d in list(pending_duels.values()) + list(active_duels.values()):
        if challenger_id in (d.get("p1"), d.get("p2")) or target_id in (d.get("p1"), d.get("p2")):
            await message.answer("Хтось із вас вже в дуелі / очікує відповіді")
            return

    p1_name = escape(message.from_user.first_name)
    p2_name = escape(message.reply_to_message.from_user.first_name)

    duel_id = f"{challenger_id}_{target_id}_{int(time.time())}"
    pending_duels[duel_id] = {
        "p1": challenger_id,
        "p2": target_id,
        "stake": stake,
        "chat_id": message.chat.id,
        "expire": time.time() + DUEL_ACCEPT_TIME,
        "p1_name": p1_name,
        "p2_name": p2_name,
    }

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Прийняти", callback_data=f"duel_accept_{duel_id}"),
            InlineKeyboardButton(text="❌ Відхилити", callback_data=f"duel_reject_{duel_id}")
        ]
    ])

    await message.answer(
        f"⚔️ <b>Дуель!</b>\n\n"
        f"{p1_name} викликає {p2_name}\n"
        f"Ставка: <b>{stake}$</b> (банк буде {stake*2}$)\n\n"
        f"У тебе є 5 хвилин, щоб прийняти.",
        reply_markup=kb,
        parse_mode="HTML"
    )

    # Авто-скасування через 5 хвилин
    async def auto_reject():
        await asyncio.sleep(DUEL_ACCEPT_TIME)
        if duel_id in pending_duels:
            del pending_duels[duel_id]
            try:
                await bot.send_message(message.chat.id, f"⏰ Час вийшов. Дуель скасовано.")
            except Exception:
                pass

    asyncio.create_task(auto_reject())

@router.callback_query(F.data.startswith("duel_accept_"))
async def duel_accept(callback: CallbackQuery):
    duel_id = callback.data.replace("duel_accept_", "")
    duel = pending_duels.pop(duel_id, None)
    if not duel:
        await callback.answer("Дуель вже неактуальна", show_alert=True)
        return

    if callback.from_user.id != duel["p2"]:
        pending_duels[duel_id] = duel
        await callback.answer("Це не твоя дуель", show_alert=True)
        return

    if time.time() > duel["expire"]:
        await callback.answer("Час вийшов", show_alert=True)
        return

    if not await try_spend(duel["p1"], duel["stake"]):
        await callback.answer("У викликача вже немає грошей", show_alert=True)
        return
    if not await try_spend(duel["p2"], duel["stake"]):
        await update_balance(duel["p1"], duel["stake"])
        await callback.answer("У тебе недостатньо грошей", show_alert=True)
        return

    active_duels[duel_id] = {
        "p1": duel["p1"],
        "p2": duel["p2"],
        "stake": duel["stake"],
        "pot": duel["stake"] * 2,
        "acc1": 40,
        "acc2": 40,
        "turn": duel["p1"],
        "p1_name": duel["p1_name"],
        "p2_name": duel["p2_name"],
        "chat_id": duel["chat_id"],
        "last_move": time.time(),
    }

    asyncio.create_task(duel_watchdog(duel_id))

    await callback.message.edit_text(
        f"⚔️ <b>Дуель почалася!</b>\n\n"
        f"{duel['p1_name']} vs {duel['p2_name']}\n"
        f"Банк: <b>{duel['stake']*2}$</b>\n\n"
        f"Приціл:\n"
        f"• {duel['p1_name']}: 40%\n"
        f"• {duel['p2_name']}: 40%\n\n"
        f"Хід: <b>{duel['p1_name']}</b>",
        reply_markup=get_duel_keyboard(duel_id),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data.startswith("duel_reject_"))
async def duel_reject(callback: CallbackQuery):
    duel_id = callback.data.replace("duel_reject_", "")
    duel = pending_duels.get(duel_id)

    if not duel:
        await callback.answer("Дуель вже неактуальна", show_alert=True)
        return

    if callback.from_user.id != duel["p2"]:
        await callback.answer("Це не твоя дуель", show_alert=True)
        return

    del pending_duels[duel_id]
    await callback.message.edit_text(
        f"❌ {escape(callback.from_user.first_name)} відхилив дуель.",
        parse_mode="HTML"
    )
    await callback.answer()

def get_duel_keyboard(duel_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🎯 Прицілитися", callback_data=f"duel_aim_{duel_id}"),
            InlineKeyboardButton(text="🔫 Вистрілити", callback_data=f"duel_shoot_{duel_id}")
        ],
        [
            InlineKeyboardButton(text="💨 Збити приціл", callback_data=f"duel_disrupt_{duel_id}")
        ]
    ])

@router.callback_query(F.data.startswith("duel_aim_"))
async def duel_aim(callback: CallbackQuery):
    duel_id = callback.data.replace("duel_aim_", "")
    duel = active_duels.get(duel_id)
    if not duel:
        await callback.answer("Дуель закінчена", show_alert=True)
        return

    uid = callback.from_user.id
    if uid != duel["turn"]:
        await callback.answer("Зараз не твій хід!", show_alert=True)
        return

    # Підвищуємо приціл
    if uid == duel["p1"]:
        duel["acc1"] = min(95, duel["acc1"] + random.randint(18, 28))
        new_acc = duel["acc1"]
        name = duel["p1_name"]
    else:
        duel["acc2"] = min(95, duel["acc2"] + random.randint(18, 28))
        new_acc = duel["acc2"]
        name = duel["p2_name"]

    # Передаємо хід
    duel["turn"] = duel["p2"] if uid == duel["p1"] else duel["p1"]
    duel["last_move"] = time.time()
    next_name = duel["p2_name"] if duel["turn"] == duel["p2"] else duel["p1_name"]

    await callback.message.edit_text(
        f"⚔️ <b>Дуель</b>\n\n"
        f"{duel['p1_name']} vs {duel['p2_name']}\n"
        f"Банк: <b>{duel['pot']}$</b>\n\n"
        f"Приціл:\n"
        f"• {duel['p1_name']}: {duel['acc1']}%\n"
        f"• {duel['p2_name']}: {duel['acc2']}%\n\n"
        f"🎯 {name} прицілився → {new_acc}%\n"
        f"Хід: <b>{next_name}</b>",
        reply_markup=get_duel_keyboard(duel_id),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data.startswith("duel_shoot_"))
async def duel_shoot(callback: CallbackQuery):
    duel_id = callback.data.replace("duel_shoot_", "")
    duel = active_duels.get(duel_id)
    if not duel:
        await callback.answer("Дуель закінчена", show_alert=True)
        return

    uid = callback.from_user.id
    if uid != duel["turn"]:
        await callback.answer("Зараз не твій хід!", show_alert=True)
        return

    if uid == duel["p1"]:
        acc = duel["acc1"]
        shooter_name = duel["p1_name"]
        target_name = duel["p2_name"]
        target_id = duel["p2"]
    else:
        acc = duel["acc2"]
        shooter_name = duel["p2_name"]
        target_name = duel["p1_name"]
        target_id = duel["p1"]

    hit = random.randint(1, 100) <= acc

    if hit:
        finished = active_duels.pop(duel_id, None)
        if not finished:
            await callback.answer("Дуель закінчена", show_alert=True)
            return

        await update_balance(uid, finished["pot"])

        await callback.message.edit_text(
            f"💥 <b>ВИСТРІЛ В ГОЛОВУ!</b>\n\n"
            f"{shooter_name} влучив у {target_name}!\n\n"
            f"🏆 Переможець: <b>{shooter_name}</b>\n"
            f"Забирає банк: <b>{finished['pot']}$</b>",
            parse_mode="HTML"
        )
        await callback.answer("Влучив!")
    else:
        # Промах
        if uid == duel["p1"]:
            duel["acc1"] = max(15, duel["acc1"] - random.randint(12, 22))
        else:
            duel["acc2"] = max(15, duel["acc2"] - random.randint(12, 22))

        duel["turn"] = target_id
        duel["last_move"] = time.time()

        await callback.message.edit_text(
            f"⚔️ <b>Дуель</b>\n\n"
            f"{duel['p1_name']} vs {duel['p2_name']}\n"
            f"Банк: <b>{duel['pot']}$</b>\n\n"
            f"Приціл:\n"
            f"• {duel['p1_name']}: {duel['acc1']}%\n"
            f"• {duel['p2_name']}: {duel['acc2']}%\n\n"
            f"🔫 {shooter_name} стріляє... <b>ПРОМАХ!</b>\n"
            f"Хід: <b>{target_name}</b>",
            reply_markup=get_duel_keyboard(duel_id),
            parse_mode="HTML"
        )
        await callback.answer("Промах...")

@router.callback_query(F.data.startswith("duel_disrupt_"))
async def duel_disrupt(callback: CallbackQuery):
    duel_id = callback.data.replace("duel_disrupt_", "")
    duel = active_duels.get(duel_id)
    if not duel:
        await callback.answer("Дуель закінчена", show_alert=True)
        return

    uid = callback.from_user.id
    if uid != duel["turn"]:
        await callback.answer("Зараз не твій хід!", show_alert=True)
        return

    if uid == duel["p1"]:
        duel["acc2"] = max(10, duel["acc2"] - random.randint(15, 30))
        name = duel["p1_name"]
        target_acc = duel["acc2"]
        target_name = duel["p2_name"]
    else:
        duel["acc1"] = max(10, duel["acc1"] - random.randint(15, 30))
        name = duel["p2_name"]
        target_acc = duel["acc1"]
        target_name = duel["p1_name"]

    duel["turn"] = duel["p2"] if uid == duel["p1"] else duel["p1"]
    duel["last_move"] = time.time()
    next_name = duel["p2_name"] if duel["turn"] == duel["p2"] else duel["p1_name"]

    await callback.message.edit_text(
        f"⚔️ <b>Дуель</b>\n\n"
        f"{duel['p1_name']} vs {duel['p2_name']}\n"
        f"Банк: <b>{duel['pot']}$</b>\n\n"
        f"Приціл:\n"
        f"• {duel['p1_name']}: {duel['acc1']}%\n"
        f"• {duel['p2_name']}: {duel['acc2']}%\n\n"
        f"💨 {name} збив приціл {target_name} → {target_acc}%\n"
        f"Хід: <b>{next_name}</b>",
        reply_markup=get_duel_keyboard(duel_id),
        parse_mode="HTML"
    )
    await callback.answer()

async def duel_watchdog(duel_id: str):
    while True:
        await asyncio.sleep(15)
        try:
            duel = active_duels.get(duel_id)
            if not duel:
                return
            if time.time() - duel["last_move"] > DUEL_TURN_TIME:
                if active_duels.pop(duel_id, None) is None:
                    return
                await update_balance(duel["p1"], duel["stake"])
                await update_balance(duel["p2"], duel["stake"])
                try:
                    await bot.send_message(duel["chat_id"], "⏰ Дуель скасовано через бездіяльність. Ставки повернуто.")
                except Exception:
                    logging.exception("duel_watchdog send")
                return
        except Exception:
            logging.exception("duel_watchdog loop")

@router.message(F.text.lower() == "побочка")
async def cmd_pobochka(message: Message):
    user_id = message.from_user.id
    await ensure_user(user_id)
    
    power = random.choice(SUPER_POWERS)
    effect = random.choice(SIDE_EFFECTS)
    
    name = message.from_user.first_name
    
    text = (
        f"✨ Твоя суперсила: <b>{power}</b>!\n"
        f"⚠️ Побічний ефект: <b>{effect}</b>."
    )
    
    await message.answer(text, parse_mode="HTML")

#===============хряки=============

async def get_pig(user_id: int, first_name: str = "") -> dict:
    """Повертає хряка. Якщо його немає, видає. Раз на день оновлює крит."""
    today = today_key()
    default_name = f"Хряк {first_name}"[:24] if first_name else "Хряк"

    update = {"$setOnInsert": {
        "name": default_name,
        "mass": PIG_START_MASS,
        "crit": random.randint(CRIT_MIN, CRIT_MAX),
        "crit_day": today,
        "last_grow_day": "",
        "last_fight_day": "",
    }}
    if first_name:
        update["$set"] = {"owner_name": first_name}   # щоб у топі було видно, чий хряк

    pig = await pigs_collection.find_one_and_update(
        {"user_id": user_id}, update,
        upsert=True, return_document=ReturnDocument.AFTER,
    )

    if pig["crit_day"] != today:
        # Фільтр crit_day != today: два одночасні запити не перекинуть крит двічі
        await pigs_collection.update_one(
            {"user_id": user_id, "crit_day": {"$ne": today}},
            {"$set": {"crit": random.randint(CRIT_MIN, CRIT_MAX), "crit_day": today}}
        )
        pig = await pigs_collection.find_one({"user_id": user_id})

    return pig

def calc_fight_gain(winner_mass: int, loser_mass: int) -> int:
    """Чим слабший переможець проти важчого суперника, тим більша нагорода."""
    ratio = loser_mass / max(winner_mass, 1)
    gain = round(FIGHT_GAIN_BASE * ratio)
    return max(FIGHT_GAIN_MIN, min(FIGHT_GAIN_MAX, gain))

def simulate_fight(p1: dict, p2: dict):
    """Грає бій. Повертає (переможець, переможений, текст)."""
    names = {p1["user_id"]: escape(p1["name"]), p2["user_id"]: escape(p2["name"])}
    wins = {p1["user_id"]: 0, p2["user_id"]: 0}

    starter = random.choice([p1, p2])
    other = p2 if starter is p1 else p1
    lines = [
        "⚔️ <b>Починається битва</b> ⚔️",
        random.choice(FIGHT_INTROS).format(a=names[starter["user_id"]], d=names[other["user_id"]]),
    ]

    for _ in range(FIGHT_ROUNDS):
        strength = {}
        crit_hit = {}
        for p in (p1, p2):
            s = p["mass"] * random.uniform(0.7, 1.3)
            crit_hit[p["user_id"]] = random.random() * 100 < p["crit"]
            if crit_hit[p["user_id"]]:
                s *= 2
            strength[p["user_id"]] = s

        if strength[p1["user_id"]] >= strength[p2["user_id"]]:
            att, dfn = p1, p2
        else:
            att, dfn = p2, p1

        wins[att["user_id"]] += 1
        a, d = names[att["user_id"]], names[dfn["user_id"]]

        attack_line = "🩸 " + random.choice(FIGHT_ATTACKS).format(a=a, d=d)
        if crit_hit[att["user_id"]]:
            attack_line += " 💥 <b>КРИТ!</b>"
        lines.append(attack_line)
        lines.append("🛡 " + random.choice(FIGHT_DEFENSES).format(a=a, d=d))

    if wins[p1["user_id"]] > wins[p2["user_id"]]:
        winner, loser = p1, p2
    else:
        winner, loser = p2, p1

    gain = calc_fight_gain(winner["mass"], loser["mass"])
    lines.append(random.choice(FIGHT_ENDINGS).format(
        a=names[winner["user_id"]], d=names[loser["user_id"]], gain=gain
    ))
    return winner, loser, "\n".join(lines), gain

@router.message(Command("grow"))
async def cmd_grow(message: Message):
    uid = message.from_user.id
    pig = await get_pig(uid, message.from_user.first_name)
    today = today_key()
    gain = random.randint(GROW_MIN, GROW_MAX)

    # Фільтр last_grow_day != today: другий швидкий виклик нічого не змінить
    res = await pigs_collection.find_one_and_update(
        {"user_id": uid, "last_grow_day": {"$ne": today}},
        {"$inc": {"mass": gain}, "$set": {"last_grow_day": today}},
        return_document=ReturnDocument.AFTER,
    )
    if not res:
        await message.answer(
            f"🐖 <b>{escape(pig['name'])}</b> вже їв сьогодні. Приходь завтра, після півночі.",
            parse_mode="HTML"
        )
        return

    await message.answer(
        f"🐖 <b>{escape(res['name'])}</b> набрав <b>{gain} кг</b> сала!\n"
        f"Тепер у нього: <b>{res['mass']} кг</b>",
        parse_mode="HTML"
    )

@router.message(Command("name"))
async def cmd_name(message: Message, command: CommandObject):
    uid = message.from_user.id
    await get_pig(uid, message.from_user.first_name)

    name = (command.args or "").strip()
    if not name:
        await message.answer("Формат: /name ім'я\nПриклад: /name Даздраспермич Елдаков")
        return
    if len(name) > 24:
        await message.answer("Ім'я задовге, максимум 24 символи")
        return

    await pigs_collection.update_one({"user_id": uid}, {"$set": {"name": name}})
    await message.answer(f"🐖 Хряка тепер звати <b>{escape(name)}</b>", parse_mode="HTML")

@router.message(Command("pig"))
async def cmd_pig(message: Message):
    uid = message.from_user.id
    pig = await get_pig(uid, message.from_user.first_name)
    today = today_key()

    grown = "✅ так" if pig["last_grow_day"] == today else "❌ ще ні"
    fought = "✅ так" if pig["last_fight_day"] == today else "❌ ще ні"

    await message.answer(
        f"🐖 <b>{escape(pig['name'])}</b>\n\n"
        f"⚖️ Маса: <b>{pig['mass']} кг</b>\n"
        f"💥 Шанс крита сьогодні: <b>{pig['crit']}%</b>\n"
        f"🍽 Годували сьогодні: {grown}\n"
        f"⚔️ Бився сьогодні: {fought}",
        parse_mode="HTML"
    )

@router.message(Command("fight"))
async def cmd_fight(message: Message):
    user = message.from_user
    chat_id = message.chat.id
    today = today_key()

    if message.chat.type not in ("group", "supergroup"):
        await message.answer("Битви хряків тільки в групі")
        return

    async with pig_fight_lock:
        pig = await get_pig(user.id, user.first_name)
        if pig["last_fight_day"] == today:
            await message.answer(
                f"⚔️ <b>{escape(pig['name'])}</b> сьогодні вже бився. Наступний бій завтра.",
                parse_mode="HTML"
            )
            return

        now = time.time()

        # 1. Я вже стою в черзі? Перевіряємо ДО того, як щось забирати з черги
        mine = await pig_queue_collection.find_one(
            {"_id": chat_id, "user_id": user.id, "expire": {"$gt": now}}
        )
        if mine:
            await message.answer("Ти вже стоїш у черзі, чекай суперника")
            return

        # 2. Атомарно забираємо того, хто чекає (якщо він є і не прострочений)
        waiting = await pig_queue_collection.find_one_and_delete(
            {"_id": chat_id, "expire": {"$gt": now}}
        )

        # 3. Нікого немає: стаємо в чергу
        if not waiting:
            await pig_queue_collection.replace_one(
                {"_id": chat_id},
                {"_id": chat_id, "user_id": user.id, "expire": now + FIGHT_QUEUE_TTL},
                upsert=True
            )
            await message.answer(
                f"🐖 <b>{escape(pig['name'])}</b> вийшов на арену й чекає суперника (до 24 годин).\n"
                f"Хто наважиться? Пишіть /fight",
                parse_mode="HTML"
            )
            return

        opponent = await get_pig(waiting["user_id"])

        # 4. Суперник за цей час уже встиг побитись в іншому місці: стаємо в чергу самі
        if opponent["last_fight_day"] == today:
            await pig_queue_collection.replace_one(
                {"_id": chat_id},
                {"_id": chat_id, "user_id": user.id, "expire": now + FIGHT_QUEUE_TTL},
                upsert=True
            )
            await message.answer("Суперник уже встиг побитись сьогодні. Ти став у чергу, чекай нового.")
            return

        # 5. Відмічаємо бій обом ДО розрахунку
        await pigs_collection.update_many(
            {"user_id": {"$in": [user.id, opponent["user_id"]]}},
            {"$set": {"last_fight_day": today}}
        )

        winner, loser, text, gain = simulate_fight(pig, opponent)

        await pigs_collection.update_one(
            {"user_id": winner["user_id"]},
            {"$inc": {"mass": gain}}
        )

    await message.answer(text, parse_mode="HTML")

@router.message(Command("givesalo"))
async def cmd_givesalo(message: Message):
    if message.from_user.id != ADMIN_ID:
        return

    args = message.text.split()
    first_name = ""
    if message.reply_to_message and len(args) == 2:
        try:
            amount = int(args[1])
        except ValueError:
            await message.answer("Відповідай на повідомлення: /givesalo 100")
            return
        target_id = message.reply_to_message.from_user.id
        first_name = message.reply_to_message.from_user.first_name
        target_name = first_name
    elif len(args) == 3:
        try:
            target_id = int(args[1])
            amount = int(args[2])
        except ValueError:
            await message.answer("Формат: /givesalo ID кількість")
            return
        target_name = str(target_id)
    else:
        await message.answer("Формат: /givesalo 100 (реплаєм) або /givesalo ID 100")
        return

    if amount == 0:
        await message.answer("Число не може бути нулем")
        return

    await get_pig(target_id, first_name)   # видасть хряка, якщо його ще немає

    # Атомарно додаємо; від'ємне число віднімає, але нижче нуля не опуститься
    pig = await pigs_collection.find_one_and_update(
        {"user_id": target_id},
        [{"$set": {"mass": {"$max": [0, {"$add": [{"$ifNull": ["$mass", 0]}, amount]}]}}}],
        return_document=ReturnDocument.AFTER
    )
    await message.answer(f"✅ Сало: {amount:+d} кг для {target_name}\nТепер: {pig['mass']} кг")

@router.message(Command("pigtop"))
async def cmd_pigtop(message: Message):
    pigs = await pigs_collection.find().sort("mass", -1).limit(10).to_list(10)

    if not pigs:
        await message.answer("Поки що немає жодного хряка. Почни з /grow")
        return

    medals = ["🥇", "🥈", "🥉"] + ["🔹"] * 7
    text = "🐖 <b>Топ хряків за салом:</b>\n\n"

    for i, p in enumerate(pigs):
        name = escape(p["name"])
        owner = "власник хряка:" + p.get("owner_name")
        owner_part = f" ({escape(owner)})" if owner else ""
        text += f"{medals[i]} {name}{owner_part} — <b>{p['mass']} кг</b>\n"

    await message.answer(text, parse_mode="HTML")

# ================== Біолабораторії: формули ==================

def pathogen_period_min(lvl_sci: int) -> int:
    return max(10, 60 - (lvl_sci - 1))

def incubation_min(lvl_leth: int) -> int:
    return 1 + (lvl_leth - 1) // 5

def duration_days(lvl_leth: int) -> int:
    return lvl_leth

def res_per_hour(lvl_leth: int) -> int:
    return RES_PER_HOUR_BASE + RES_PER_HOUR_STEP * (lvl_leth - 1)

def exp_per_hour(lvl_leth: int) -> int:
    return 1 + (lvl_leth - 1) // 3

def upgrade_cost(lvl: int) -> int:
    return UPGRADE_BASE_COST * lvl

def infect_chance(lvl_inf: int, lvl_imm: int) -> int:
    return max(10, min(95, 50 + (lvl_inf - lvl_imm) * 5))

async def get_lab(user_id: int, owner_name: str = "") -> dict:
    """Повертає лабораторію. Якщо її немає, створює безкоштовно."""
    update = {"$setOnInsert": {
        "user_id": user_id,
        "virus_name": "вірус",
        "pathogens": PATHOGEN_BASE,
        "pathogen_tick": time.time(),
        "lvl_sci": 1, "lvl_cap": 1, "lvl_inf": 1, "lvl_imm": 1, "lvl_leth": 1,
        "bio_exp": 0, "bio_res": 0,
        "ops_total": 0, "ops_ok": 0,
    }}
    if owner_name:
        update["$set"] = {"owner_name": owner_name}

    lab = await labs_collection.find_one_and_update(
        {"user_id": user_id}, update,
        upsert=True, return_document=ReturnDocument.AFTER
    )

    # Міграція: лабораторії, створені до цього оновлення, не мають lvl_cap
    if "lvl_cap" not in lab:
        await labs_collection.update_one(
            {"user_id": user_id, "lvl_cap": {"$exists": False}},
            {"$set": {"lvl_cap": 1}}
        )
        lab["lvl_cap"] = 1

    return lab

def pathogen_cap(lvl_cap: int) -> int:
    return PATHOGEN_BASE + (lvl_cap - 1)

#======================= Біолабораторії: основні функції ==================

def skill_max(key: str) -> int:
    return SKILL_MAX.get(key, MAX_LVL)

async def refresh_pathogens(lab: dict) -> dict:
    """Дораховує пробірки, які вже встигли створитись."""
    cap = pathogen_cap(lab["lvl_cap"])
    if lab["pathogens"] >= cap:
        return lab

    period = pathogen_period_min(lab["lvl_sci"]) * 60
    made = int((time.time() - lab["pathogen_tick"]) // period)
    if made <= 0:
        return lab

    new_count = min(cap, lab["pathogens"] + made)
    if new_count >= cap:
        new_tick = time.time()
    else:
        new_tick = lab["pathogen_tick"] + made * period

    await labs_collection.update_one(
        {"user_id": lab["user_id"], "pathogens": lab["pathogens"],
         "pathogen_tick": lab["pathogen_tick"]},
        {"$set": {"pathogens": new_count, "pathogen_tick": new_tick}}
    )
    return await labs_collection.find_one({"user_id": lab["user_id"]})

async def spend_pathogen(user_id: int):
    """Атомарно забирає 1 пробірку. None, якщо пробірок немає."""
    now = time.time()
    cap_expr = {"$add": [PATHOGEN_BASE, {"$subtract": [{"$ifNull": ["$lvl_cap", 1]}, 1]}]}
    return await labs_collection.find_one_and_update(
        {"user_id": user_id, "pathogens": {"$gte": 1}},
        [{"$set": {
            "pathogen_tick": {"$cond": [
                {"$gte": ["$pathogens", cap_expr]}, now, "$pathogen_tick"
            ]},
            "pathogens": {"$subtract": ["$pathogens", 1]},
        }}],
        return_document=ReturnDocument.AFTER
    )

async def collect_income(owner_id: int):
    """Нараховує господарю вірусу ресурси від усіх його жертв."""
    now = time.time()
    total_res = 0.0
    total_exp = 0.0

    async for inf in infections_collection.find({"owner_id": owner_id}):
        until = min(now, inf["end_at"])
        hours = (until - inf["last_claim"]) / 3600

        if hours > 0:
            # Забираємо "право на нарахування" атомарно, щоб двічі не заплатити
            claimed = await infections_collection.find_one_and_update(
                {"_id": inf["_id"], "last_claim": inf["last_claim"]},
                {"$set": {"last_claim": until}}
            )
            if claimed:
                total_res += hours * inf["res_rate"]
                total_exp += hours * inf["exp_rate"]

        if now >= inf["end_at"]:
            await infections_collection.delete_one(
                {"_id": inf["_id"], "end_at": inf["end_at"]}
            )

    if total_res > 0 or total_exp > 0:
        await labs_collection.update_one(
            {"user_id": owner_id},
            {"$inc": {"bio_res": round(total_res, 2), "bio_exp": round(total_exp, 2)}}
        )

def fmt_num(x) -> str:
    return str(int(x))

async def build_lab_view(user_id: int):
    await collect_income(user_id)
    await try_bio_events(user_id)
    lab = await get_lab(user_id)
    lab = await refresh_pathogens(lab)
    now = time.time()

    active_mine = await infections_collection.count_documents(
        {"owner_id": user_id, "end_at": {"$gt": now}})
    active_on_me = await infections_collection.count_documents(
        {"victim_id": user_id, "end_at": {"$gt": now}})

    ops_total = lab["ops_total"]
    ops_ok = lab["ops_ok"]
    pct = f"{ops_ok / ops_total * 100:.1f}".replace(".", ",") if ops_total else "0,0"

    owner = escape(lab.get("owner_name") or str(user_id))
    virus = escape(lab["virus_name"])
    cap = pathogen_cap(lab["lvl_cap"])
    next_line = ""
    if lab["pathogens"] < cap:
        period = pathogen_period_min(lab["lvl_sci"]) * 60
        left_min = max(1, int((period - (now - lab["pathogen_tick"])) // 60) + 1)
        next_line = f"⏳ Наступна пробірка через ~{left_min} хв\n"

    text = (
        f"🔬 <b>Досьє лабораторії ім. {owner}</b>\n"
        f"Керівник: <a href='tg://user?id={user_id}'>{owner}</a>\n\n"
        f"🏷 Назва патогена: <b>{virus}</b>\n"
        f"🧪 Готових патогенів: {lab['pathogens']} з {cap}\n"
        f"{next_line}"
        f"👨‍🔬 Кваліфікація вчених: {lab['lvl_sci']} рів "
        f"({pathogen_period_min(lab['lvl_sci'])} хв)\n\n"
        f"〽️ <b>НАВИЧКИ:</b>\n"
        f"🧪 Місткість: {lab['lvl_cap']} рів\n"
        f"🦠 Заразність: {lab['lvl_inf']} рів\n"
        f"🛡 Імунітет: {lab['lvl_imm']} рів\n"
        f"☠️ Летальність: {lab['lvl_leth']} рів "
        f"({incubation_min(lab['lvl_leth'])} хв | {duration_days(lab['lvl_leth'])} дн)\n\n"
        f"📊 <b>СТАТИСТИКА:</b>\n"
        f"☣️ Біо-досвід: {fmt_num(lab['bio_exp'])}\n"
        f"🧬 Біо-ресурс: {fmt_num(lab['bio_res'])}\n"
        f"😷 Спецоперацій: {ops_ok} з {ops_total} ({pct}%)\n\n"
        f"🤒 Заражених: {active_mine}\n"
        f"🤒 Своїх хвороб: {active_on_me}"
    )

    rows = []
    for key, (title, field) in SKILLS.items():
        lvl = lab[field]
        if lvl >= skill_max(key):
            label = f"{title}: МАКС"
        else:
            label = f"{title} → {lvl + 1} ({upgrade_cost(lvl)}🧬)"
        rows.append([InlineKeyboardButton(text=label, callback_data=f"labup_{key}_{user_id}")])

    return text, InlineKeyboardMarkup(inline_keyboard=rows)

#================== біокоманди ==============

@router.message(Command("lab"))
async def cmd_lab(message: Message):
    await get_lab(message.from_user.id, message.from_user.first_name)
    text, kb = await build_lab_view(message.from_user.id)
    await message.answer(text, reply_markup=kb, parse_mode="HTML")

@router.message(Command("virus"))
async def cmd_virus(message: Message, command: CommandObject):
    await get_lab(message.from_user.id, message.from_user.first_name)

    name = (command.args or "").strip()
    if not name:
        await message.answer("Формат: /virus назва\nПриклад: /virus коронавірус")
        return
    if len(name) > 20:
        await message.answer("Назва задовга, максимум 20 символів")
        return

    await labs_collection.update_one(
        {"user_id": message.from_user.id}, {"$set": {"virus_name": name}}
    )
    await message.answer(f"🏷 Вірус тепер називається <b>{escape(name)}</b>", parse_mode="HTML")

@router.callback_query(F.data.startswith("labup_"))
async def lab_upgrade(callback: CallbackQuery):
    _, key, uid = callback.data.split("_")
    uid = int(uid)

    if callback.from_user.id != uid:
        await callback.answer("Це не твоя лабораторія!", show_alert=True)
        return
    if key not in SKILLS:
        await callback.answer("Невідомий навик", show_alert=True)
        return

    field = SKILLS[key][1]
    await collect_income(uid)
    lab = await refresh_pathogens(await get_lab(uid))
    lvl = lab[field]

    if lvl >= skill_max(key):
        await callback.answer("Вже максимальний рівень", show_alert=True)
        return

    cost = upgrade_cost(lvl)

    # Фільтр містить і поточний рівень, і достатність ресурсу.
    # Подвійний клік: другий не пройде, бо рівень уже змінився.
    res = await labs_collection.update_one(
        {"user_id": uid, field: lvl, "bio_res": {"$gte": cost}},
        {"$inc": {"bio_res": -cost, field: 1}}
    )
    if res.modified_count == 0:
        await callback.answer(f"Треба {cost} біо-ресурсу", show_alert=True)
        return

    # Якщо пробірки були повні, таймер "заснув" на старому часі.
    # Після збільшення місткості його треба перезапустити з цього моменту,
    # інакше нові пробірки з'явились би миттєво.
    if key == "cap" and lab["pathogens"] >= pathogen_cap(lvl):
        await labs_collection.update_one(
            {"user_id": uid}, {"$set": {"pathogen_tick": time.time()}}
        )

    text, kb = await build_lab_view(uid)
    await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    await callback.answer("Прокачано!")

@router.message(Command("infect"))
@router.message(F.text.lower() == "заразити")
async def cmd_infect(message: Message):
    if not message.reply_to_message:
        await message.answer("Відповідай «заразити» на повідомлення того, кого хочеш заразити.")
        return

    attacker = message.from_user
    target = message.reply_to_message.from_user
    now = time.time()

    if target.is_bot:
        await message.answer("Боти імунні до вірусів 🤖")
        return
    if target.id == attacker.id:
        await message.answer("Себе заражати не можна")
        return

    await get_lab(attacker.id, attacker.first_name)
    await try_bio_events(attacker.id)

    # 1. Нападник сам у інкубації? (у нього може бути кілька хвороб одразу,
    #    тому шукаємо будь-яку, що ще в інкубації)
    incubating = await infections_collection.find_one({
        "victim_id": attacker.id,
        "end_at": {"$gt": now},
        "can_infect_at": {"$gt": now},
    })
    if incubating:
        left = int(incubating["can_infect_at"] - now)
        await message.answer(f"🤒 Ти ще в інкубації. Зможеш заражати через {left} сек")
        return

    # 2. Ти вже заразив цю людину СВОЇМ вірусом?
    #    (чужі віруси на цілі нам не заважають)
    existing = await infections_collection.find_one({
        "victim_id": target.id,
        "owner_id": attacker.id,
    })
    if existing:
        if existing["end_at"] > now:
            await message.answer("🤒 Ти вже заразив цю людину, чекай, поки хвороба закінчиться")
            return
        await collect_income(attacker.id)  # виплатить і видалить прострочену

    # 3. Є пробірка?
    lab = await refresh_pathogens(await get_lab(attacker.id))
    if lab["pathogens"] < 1:
        await message.answer("🧪 Немає готових патогенів. Дочекайся, поки вчені створять нові.")
        return
    lab = await spend_pathogen(attacker.id)
    if not lab:
        await message.answer("🧪 Немає готових патогенів")
        return

    # 4. Кидаємо кубик: заразність проти імунітету цілі
    target_lab = await labs_collection.find_one({"user_id": target.id})
    imm = target_lab["lvl_imm"] if target_lab else 1
    chance = infect_chance(lab["lvl_inf"], imm)
    success = random.randint(1, 100) <= chance

    await labs_collection.update_one(
        {"user_id": attacker.id},
        {"$inc": {"ops_total": 1, "ops_ok": 1 if success else 0}}
    )

    a_name = escape(attacker.first_name)
    t_name = escape(target.first_name)
    virus = escape(lab["virus_name"])

    if not success:
        await message.answer(
            f"🛡 Імунітет <b>{t_name}</b> відбив вірус <b>{virus}</b>! "
            f"(шанс був {chance}%)",
            parse_mode="HTML"
        )
        return

    # 5. Успіх: записуємо хворобу. unique-індекс на victim_id не дасть заразити двічі
    leth = lab["lvl_leth"]
    try:
        await infections_collection.insert_one({
            "victim_id": target.id,
            "owner_id": attacker.id,
            "start": now,
            "can_infect_at": now + incubation_min(leth) * 60,
            "end_at": now + duration_days(leth) * 86400,
            "last_claim": now,
            "res_rate": res_per_hour(leth),
            "exp_rate": exp_per_hour(leth),
        })
    except DuplicateKeyError:
        # хтось заразив цю людину на мить раніше, повертаємо пробірку
        await labs_collection.update_one({"user_id": attacker.id}, {"$inc": {"pathogens": 1}})
        await message.answer("🤒 Ти вже заразив цю людину")
        return

    await message.answer(
        f"🦠 <b>{a_name}</b> заразив <b>{t_name}</b> вірусом <b>{virus}</b>!\n"
        f"Хвороба триватиме {duration_days(leth)} дн.",
        parse_mode="HTML"
    )

# ================== Біо-топ ==================

TOP_SORTS = {
    "exp": ("☣️ Біо-досвід", "bio_exp"),
    "res": ("🧬 Біо-ресурс", "bio_res"),
}

async def build_biotop(sort_key: str):
    title, field = TOP_SORTS[sort_key]
    labs = await labs_collection.find().sort(field, -1).limit(10).to_list(10)

    if not labs:
        return "Поки що немає жодної лабораторії. Створи свою: /lab", None

    medals = ["🥇", "🥈", "🥉"] + ["🔹"] * 7
    text = f"🔬 <b>Біо-топ: {title}</b>\n\n"

    for i, lab in enumerate(labs):
        name = escape(lab.get("owner_name") or str(lab["user_id"]))
        virus = escape(lab.get("virus_name", "вірус"))
        value = fmt_num(lab.get(field, 0))
        text += f"{medals[i]} {name} — <b>{value}</b>\n      🦠 {virus}\n"

    buttons = [[
        InlineKeyboardButton(
            text=("✅ " if key == sort_key else "") + label,
            callback_data=f"biotop_{key}"
        )
        for key, (label, _) in TOP_SORTS.items()
    ]]
    return text, InlineKeyboardMarkup(inline_keyboard=buttons)


@router.message(Command("biotop"))
async def cmd_biotop(message: Message):
    text, kb = await build_biotop("exp")
    await message.answer(text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data.startswith("biotop_"))
async def biotop_switch(callback: CallbackQuery):
    sort_key = callback.data.replace("biotop_", "")
    if sort_key not in TOP_SORTS:
        await callback.answer("Невідоме сортування", show_alert=True)
        return

    text, kb = await build_biotop(sort_key)
    try:
        await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    except TelegramBadRequest:
        pass  # вкладка вже відкрита, текст не змінився
    await callback.answer()

# ================== Біо-події (злодії лабораторій) ==================
BIO_EVENT_COOLDOWN = 20 * 3600   # одного гравця один і той самий злодій б'є раз на 20 год

BIO_EVENTS = {
    "1": {
        "name": "Біо-злодій", "field": "bio_res", "percent": 0.20, "days": 2,
        "start_msg": "🧬 Біо-злодій активований на 2 дні",
        "stop_msg": "Біо-злодій зупинений",
        "dm": "🧬 Біо-злодій вкрав у тебе {stolen} біо-ресурсу ({pct}%)",
        "group": "🧬 <b>Біо-злодій!</b> <a href='tg://user?id={uid}'>{name}</a> втратив {stolen} біо-ресурсу!",
    },
    "2": {
        "name": "Стирач пам'яті", "field": "bio_exp", "percent": 0.20, "days": 2,
        "start_msg": "🧠 Стирач пам'яті активований на 2 дні",
        "stop_msg": "Стирач пам'яті зупинений",
        "dm": "🧠 Стирач пам'яті стер тобі пам'ять: -{stolen} біо-досвіду ({pct}%)",
        "group": "🧠 <b>Стирач пам'яті!</b> <a href='tg://user?id={uid}'>{name}</a> забув {stolen} біо-досвіду!",
    },
    "3": {
        "name": "Крадій пробірок", "field": "pathogens", "percent": 0, "days": 2,
        "start_msg": "🧪 Крадій пробірок активований на 2 дні",
        "stop_msg": "Крадій пробірок зупинений",
        "dm": "🧪 Крадій пробірок поцупив 1 патоген з твоєї лабораторії",
        "group": "🧪 <b>Крадій пробірок!</b> <a href='tg://user?id={uid}'>{name}</a> втратив 1 патоген!",
    },
}

# ================== Біо-події: логіка ==================

async def try_bio_events(user_id: int):
    """Перевіряє активних біо-злодіїв і обкрадає лабораторію гравця."""
    settings = await settings_collection.find_one({"_id": "main"})
    if not settings:
        return

    now = time.time()
    cutoff = now - BIO_EVENT_COOLDOWN

    for num, cfg in BIO_EVENTS.items():
        if now > settings.get(f"bio_event_{num}_end", 0):
            continue  # цей злодій зараз не активний

        lab = await labs_collection.find_one({"user_id": user_id})
        if not lab:
            return

        field = cfg["field"]
        last_key = f"last_bio_event_{num}_at"
        cooldown_ok = {"$not": {"$gte": cutoff}}   # поле відсутнє або старе
        owner_name = escape(lab.get("owner_name") or str(user_id))

        if field == "pathogens":
            # Спершу дорахуємо пробірки, що вже встигли створитись
            lab = await refresh_pathogens(lab)
            if lab["pathogens"] < 1:
                continue

            cap_expr = {"$add": [PATHOGEN_BASE, {"$subtract": [{"$ifNull": ["$lvl_cap", 1]}, 1]}]}
            hit = await labs_collection.find_one_and_update(
                {"user_id": user_id, "pathogens": {"$gte": 1}, last_key: cooldown_ok},
                [{"$set": {
                    # якщо пробірки були повні, таймер створення стартує з цього моменту
                    "pathogen_tick": {"$cond": [{"$gte": ["$pathogens", cap_expr]}, now, "$pathogen_tick"]},
                    "pathogens": {"$subtract": ["$pathogens", 1]},
                    last_key: now,
                }}]
            )
            if not hit:
                continue
            stolen = 1
        else:
            value = lab.get(field, 0)
            if value < 5:
                continue
            stolen = max(1, int(value * cfg["percent"]))

            res = await labs_collection.update_one(
                {"user_id": user_id, field: {"$gte": stolen}, last_key: cooldown_ok},
                {"$inc": {field: -stolen}, "$set": {last_key: now}}
            )
            if res.modified_count == 0:
                continue

        pct = int(cfg["percent"] * 100)
        try:
            await bot.send_message(user_id, cfg["dm"].format(stolen=stolen, pct=pct))
        except Exception:
            pass
        try:
            await bot.send_message(
                GROUP_ID,
                cfg["group"].format(uid=user_id, name=owner_name, stolen=stolen),
                parse_mode="HTML"
            )
        except Exception:
            pass


@router.message(Command("bioevent_start"))
async def bioevent_start(message: Message, command: CommandObject):
    if message.from_user.id != ADMIN_ID:
        return
    num = (command.args or "").strip()
    if num not in BIO_EVENTS:
        await message.answer("Формат: /bioevent_start 1\n1 — біо-ресурс, 2 — біо-досвід, 3 — пробірки")
        return

    cfg = BIO_EVENTS[num]
    await settings_collection.update_one(
        {"_id": "main"},
        {"$set": {f"bio_event_{num}_end": time.time() + cfg["days"] * 86400}},
        upsert=True
    )
    await message.answer(cfg["start_msg"])


@router.message(Command("bioevent_stop"))
async def bioevent_stop(message: Message, command: CommandObject):
    if message.from_user.id != ADMIN_ID:
        return
    num = (command.args or "").strip()
    if num not in BIO_EVENTS:
        await message.answer("Формат: /bioevent_stop 1 (1, 2 або 3)")
        return

    await settings_collection.update_one(
        {"_id": "main"}, {"$unset": {f"bio_event_{num}_end": ""}}
    )
    await message.answer(BIO_EVENTS[num]["stop_msg"])


@router.message(Command("vaccine"))
async def cmd_vaccine(message: Message):
    if message.from_user.id != ADMIN_ID:
        return

    # Спершу виплачуємо господарям вірусів те, що вже накапало, інакше воно згорить
    owners = await infections_collection.distinct("owner_id")
    for owner_id in owners:
        await collect_income(owner_id)

    cured = await infections_collection.count_documents({})
    await infections_collection.delete_many({})
    await message.answer(f"💉 Вакцину розроблено! Вилікувано хвороб: {cured}")


# ================== Біо-видача (адмін) ==================

async def admin_give_bio(message: Message, field: str, title: str):
    if message.from_user.id != ADMIN_ID:
        return

    args = message.text.split()
    owner_name = ""
    if message.reply_to_message and len(args) == 2:
        try:
            amount = int(args[1])
        except ValueError:
            await message.answer("Відповідай на повідомлення: /givebiores 100")
            return
        target_id = message.reply_to_message.from_user.id
        owner_name = message.reply_to_message.from_user.first_name
        target_name = owner_name
    elif len(args) == 3:
        try:
            target_id = int(args[1])
            amount = int(args[2])
        except ValueError:
            await message.answer("Формат: /givebiores ID кількість")
            return
        target_name = str(target_id)
    else:
        await message.answer("Формат: /givebiores 100 (реплаєм) або /givebiores ID 100")
        return

    if amount == 0:
        await message.answer("Число не може бути нулем")
        return

    await get_lab(target_id, owner_name)   # створює лабораторію, якщо її ще немає

    # Атомарно додаємо; від'ємне число віднімає, але нижче нуля не опуститься
    lab = await labs_collection.find_one_and_update(
        {"user_id": target_id},
        [{"$set": {field: {"$max": [0, {"$add": [{"$ifNull": ["$" + field, 0]}, amount]}]}}}],
        return_document=ReturnDocument.AFTER
    )
    await message.answer(f"✅ {title}: {amount:+d} для {target_name}\nТепер: {fmt_num(lab[field])}")


@router.message(Command("givebiores"))
async def cmd_givebiores(message: Message):
    await admin_give_bio(message, "bio_res", "🧬 Біо-ресурс")


@router.message(Command("givebioexp"))
async def cmd_givebioexp(message: Message):
    await admin_give_bio(message, "bio_exp", "☣️ Біо-досвід")


# ================== Адмін ==================
@router.message(Command("admin"))
async def cmd_admin(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("ці команди лише для адміна")
        return
    
    await message.reply(
        "Привіт, братан\n\n"
        "Адмін команди:\n"
        "/thief(1-5)_start — вор\n"
        "/thief(1-5)_stop — вор стоп\n"
        "/policia — поліція\n"
        "/policia_stop — поліція стоп\n"
        "/econom_send — відправити курс долара\n"
        "/padinnia_dolary — падіння\n"
        "/rost_dolary — рост\n"
        "/stop_dolary — повернення\n"
        "/krizis — криза\n"
        "/givesalo — видати сало\n"
        "/deficit — дефіцит\n"
        "/update_prices — оновлення цін\n"
        "/bioevent_start 1-3 — біо-злодій (1 ресурс, 2 досвід, 3 пробірки)\n"
        "/bioevent_stop 1-3 — зупинити біо-злодія\n"
        "/vaccine — вилікувати всі хвороби\n"
        "/givebiores — видати біо-ресурс\n"
        "/givebioexp — видати біо-досвід"
        )

@router.message(Command("give"))
async def cmd_give(message: Message):
    if message.from_user.id != ADMIN_ID:
        return

    args = message.text.split()
    if message.reply_to_message and len(args) == 2:
        try:
            amount = int(args[1])
            target_id = message.reply_to_message.from_user.id
            target_name = message.reply_to_message.from_user.first_name
        except ValueError:
            await message.answer("Відповідай на повідомлення: /give 100")
            return
    elif len(args) == 3:
        try:
            target_id = int(args[1])
            amount = int(args[2])
            target_name = str(target_id)
        except ValueError:
            await message.answer("/give ID кількість")
            return
    else:
        await message.answer("Формат: /give 100 (реплаєм) або /give ID 100")
        return


    await update_balance(target_id, amount)
    new_bal = await get_balance(target_id)
    await message.answer(f"✅ Кинув {amount}$ на {target_name}\nТепер: {new_bal}")

@router.message(F.text.regexp(r"^/thief([1-5])?_start$"))
async def any_thief_start(message: Message):
    if message.from_user.id != ADMIN_ID:
        return

    # Визначаємо номер вора з команди (/thief_start -> "1", /thief3_start -> "3")
    cmd = message.text.split()[0]
    num = cmd.replace("/thief", "").replace("_start", "") or "1"
    cfg = THIEVES[num]

    end_time = time.time() + cfg["days"] * 24 * 3600
    await settings_collection.update_one(
        {"_id": "main"},
        {"$set": {f"thief_{num}_end": end_time}},
        upsert=True
    )
    await message.answer(cfg["start_msg"])

# Універсальна зупинка: /thief_stop, /thief2_stop ... /thief5_stop
@router.message(F.text.regexp(r"^/thief([1-5])?_stop$"))
async def any_thief_stop(message: Message):
    if message.from_user.id != ADMIN_ID:
        return

    cmd = message.text.split()[0]
    num = cmd.replace("/thief", "").replace("_stop", "") or "1"
    cfg = THIEVES[num]

    await settings_collection.update_one(
        {"_id": "main"},
        {"$unset": {f"thief_{num}_end": ""}}
    )
    await message.answer(cfg["stop_msg"])

# Перевірка всіх активних ворів
async def try_steal(user_id: int):
    settings = await settings_collection.find_one({"_id": "main"})
    if not settings:
        return

    user = await ensure_user(user_id)
    now = time.time()

    for num, cfg in THIEVES.items():
        end_time = settings.get(f"thief_{num}_end", 0)
        if now > end_time:
            continue

        # Перевірка рівня охорони
        lvl = cfg["protect_level"]
        if lvl == 1 and (user.get("has_protection") or user.get("has_protection2")):
            continue
        if lvl == 2 and user.get("has_protection2"):
            continue

        # Окремий таймер на 20 годин для кожного вора
        last = user.get(f"last_stolen_{num}_at", 0)
        if now - last < 20 * 3600:
            continue

        balance = user.get("balance", 0)
        if balance < 5:
            continue

        stolen = max(1, int(balance * cfg["percent"]))
        await update_balance(user_id, -stolen)
        user["balance"] -= stolen  # Оновлюємо локально, якщо активні одразу 2 вори

        await users_collection.update_one(
            {"user_id": user_id},
            {"$set": {f"last_stolen_{num}_at": now}}
        )

        pct_display = int(cfg["percent"] * 100)
            
        # 1. Отправляем в личку игроку
        try:
            await bot.send_message(user_id, f"🕵️ {cfg['name']} вкрав у тебе {stolen}$ ({pct_display}%)")
        except Exception:
            pass

        # 2. Получаем имя игрока и отправляем в группу
        try:
            chat_user = await bot.get_chat(user_id)
            name = escape(chat_user.first_name or str(user_id))
        except Exception:
            name = str(user_id)

        try:
            await bot.send_message(
                GROUP_ID,
                f"🕵️‍♂️ <b>Вор!</b> <a href='tg://user?id={user_id}'>{name}</a> обікрали на {stolen}$!",
                parse_mode="HTML"
            )
        except Exception:
            pass

@router.message(Command("policia"))
async def policia_start(message: Message):
    if message.from_user.id != ADMIN_ID:
        return

    end_time = time.time() + 1 * 24 * 3600
    await settings_collection.update_one(
        {"_id": "main"},
        {"$set": {"policia_end": end_time}},
        upsert=True
    )
    await message.answer("👮‍♂️ поліція пішла ловити злочинців")

@router.message(Command("policia_stop"))
async def policia_stop(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
    await settings_collection.update_one(
        {"_id": "main"},
        {"$unset": {"policia_end": ""}}
    )
    await message.answer("Міліція закінчила розшук")

async def try_arest(user_id: int):
    settings = await settings_collection.find_one({"_id": "main"})
    if not settings or "policia_end" not in settings:
        return
    if time.time() > settings["policia_end"]:
        return

    user = await ensure_user(user_id)

    # Вже сидить
    if user.get("arest"):
        return

    # Вже є активний вибір (чекаємо рішення)
    if user_id in pending_arest:
        return

    # Кулдаун 24 години між спробами
    last = user.get("last_zaderjanie_at", 0)
    if time.time() - last < 24 * 3600:
        return

# Перевірка адвоката
    if user.get("has_advocat"):
        zashiti_mene = random.randint(1, 5)
        if zashiti_mene >= 3:
            await users_collection.update_one(
                {"user_id": user_id},
                {
                    "$set": {
                        "has_advocat": False,
                        "last_zaderjanie_at": time.time()   # ← додав
                    }
                }
            )
            try:
                await bot.send_message(user_id, "⚖️ Твій адвокат відмазав тебе від ментів, але його послуги закінчились.")
            except Exception:
                pass
            return

    # Ставимо в очікування вибору
    expire = time.time() + AREST_CHOICE_TIME
    pending_arest[user_id] = expire

    # Відправляємо вибір
    text = (
        "👮‍♂️ <b>Міліція!</b>\n\n"
        "Тебе прижала міліція. Вибирай:\n"
        "• Арест на 1 день (без ферми, шопа та продажу)\n"
        "• Дати взятку 100$ (<b>Увага:</b> шанс 25%, що все одно посадять)"
    )
    buttons = [
        [InlineKeyboardButton(text="🔒 Піти в тюрму на 1 день", callback_data=f"choose_arest_{user_id}")],
        [InlineKeyboardButton(text="💸 Дати взятку 100$ (ризик 25%)", callback_data=f"try_bribe_{user_id}")]
    ]
    
    kb = InlineKeyboardMarkup(inline_keyboard=buttons)

    # Отримуємо ім'я для згадки
    try:
        chat_user = await bot.get_chat(user_id)
        name = escape(chat_user.first_name or str(user_id))
    except Exception:
        name = str(user_id)

    try:
        await bot.send_message(
            GROUP_ID,
            f"👮‍♂️ <b>Міліція!</b>\n\n"
            f"<a href='tg://user?id={user_id}'>{name}</a>, тебе прижала міліція.\n\n"
            f"Вибирай протягом 10 хвилин:\n"
            f"• Арест на 1 день\n"
            f"• Дати взятку 100$ (шанс 25%, що все одно посадять)",
            reply_markup=kb,
            parse_mode="HTML"
        )
    except Exception:
        pending_arest.pop(user_id, None)   # ← додати
        await force_arest(user_id)
        return

async def force_arest(user_id: int):
    """Примусово саджає людину"""
    end_arest = time.time() + 24 * 3600
    await users_collection.update_one(
        {"user_id": user_id},
        {
            "$set": {
                "arest": True,
                "arest_end": end_arest,
                "last_zaderjanie_at": time.time()
            }
        }
    )

    # Повідомлення в групу
    try:
        chat_user = await bot.get_chat(user_id)
        name = escape(chat_user.first_name or str(user_id))
    except Exception:
        name = str(user_id)

    try:
        await bot.send_message(
            GROUP_ID,
            f"🚨 Міліція прийшла до <a href='tg://user?id={user_id}'>{name}</a> і закрила його на 1 день!",
            parse_mode="HTML"
        )
    except Exception:
        pass

async def auto_arest():
    while True:
        await asyncio.sleep(10)
        try:
            now = time.time()
            expired = [uid for uid, exp in list(pending_arest.items()) if now >= exp]

            for user_id in expired:
                if pending_arest.pop(user_id, None) is None:
                    continue  # хтось вже обрав сам
                await force_arest(user_id)
                try:
                    await bot.send_message(
                        GROUP_ID,
                        f"⏰ Час вийшов! <a href='tg://user?id={user_id}'>Гравець</a> проігнорував міліцію і відправився в тюрму автоматично.",
                        parse_mode="HTML"
                    )
                except Exception:
                    logging.exception("auto_arest send")
        except Exception:
            logging.exception("auto_arest loop")

@router.message(Command("econom_send"))
async def cmd_econom_broadcast(message: Message, command: CommandObject):
    if message.from_user.id != ADMIN_ID:
        return

    if not command.args or command.args.strip() not in ECONOM_MESSAGES:
        await message.answer(
            "Формат: /econom_send 1\n"
            "Доступні варіанти: 1, 2, 3"
        )
        return

    msg_key = command.args.strip()
    text = ECONOM_MESSAGES[msg_key]

    cursor = users_collection.find({"has_econom": True})
    users = await cursor.to_list(length=None)

    if not users:
        await message.answer("Немає користувачів з has_econom = true")
        return

    success = 0
    failed = 0

    for user in users:
        try:
            await bot.send_message(user["user_id"], text)
            success += 1
            await asyncio.sleep(0.05)  # щоб не зловити флуд
        except Exception:
            failed += 1

    await message.answer(
        f"✅ Розсилка «{msg_key}» завершена\n"
        f"Успішно: {success}\n"
        f"Не вдалося: {failed}"
    )

@router.message(Command("padinnia_dolary"))
async def update_prices2(message: Message):
    if message.from_user.id != ADMIN_ID:
        return

    new_seed_prices = {}
    for key, data in ITEMS.items():
        change = data.get("zmina", 0)
        new_seed_prices[key] = max(1, data["seed_price"] + change)

    await settings_collection.update_one(
        {"_id": "main"},
        {"$set": {"seed_prices": new_seed_prices}},
        upsert=True
    )
    await message.answer(f"📉 Ціни на насіння виросли, долар впав!\n{new_seed_prices}")

@router.message(Command("rost_dolary"))
async def update_prices3(message: Message):
    if message.from_user.id != ADMIN_ID:
        return

    new_seed_prices = {}
    for key, data in ITEMS.items():
        change = random.randint(-data["fluct"], -1)
        new_seed_prices[key] = max(1, data["seed_price"] + change)

    await settings_collection.update_one(
        {"_id": "main"},
        {"$set": {"seed_prices": new_seed_prices}},
        upsert=True
    )
    await message.answer(f"📈 Ціни на насіння впали, долар виріс!\n{new_seed_prices}")

@router.message(Command("stop_dolary"))
async def reset_prices_command(message: Message):
    if message.from_user.id != ADMIN_ID:
        return

    # Повертаємо базові ціни тільки для насіння
    base_seed_prices = {k: v["seed_price"] for k, v in ITEMS.items()}

    await settings_collection.update_one(
        {"_id": "main"},
        {"$set": {"seed_prices": base_seed_prices}},
        upsert=True
    )
    await message.answer("🔄 Ціни на насіння стабілізовано!")

@router.message(Command("update_prices"))
async def update_prices(message: Message):
    if message.from_user.id != ADMIN_ID:
        return

    new_prices = {}
    for key, data in ITEMS.items():
        # трохи рандомимо навколо бази
        change = random.randint(-data["fluct"], data["fluct"])
        new_prices[key] = max(1, data["base_avg"] + change)

    await settings_collection.update_one(
        {"_id": "main"},
        {"$set": {"prices": new_prices}},
        upsert=True
    )
    await message.answer(f"Ціни оновлено:\n{new_prices}")

@router.message(Command("deficit"))
async def cmd_deficit(message: Message, command: CommandObject):
    if message.from_user.id != ADMIN_ID:
        return

    if not command.args:
        # Показуємо поточний статус і підказку
        settings = await settings_collection.find_one({"_id": "main"}) or {}
        def_list = settings.get("deficit_items", [])
        items_keys = ", ".join(ITEMS.keys())
        await message.answer(
            f"📦 <b>Керування дефіцитом</b>\n\n"
            f"Зараз у дефіциті: <code>{def_list if def_list else 'нічого'}</code>\n\n"
            f"Використання:\n"
            f"<code>/deficit назва</code> — вкл/викл дефіцит на товар\n"
            f"<code>/deficit all</code> — закрити весь магазин\n"
            f"<code>/deficit clear</code> — зняти весь дефіцит\n\n"
            f"Доступні ключі: <code>{items_keys}</code>",
            parse_mode="HTML"
        )
        return

    arg = command.args.strip().lower()
    settings = await settings_collection.find_one({"_id": "main"}) or {}
    def_list = set(settings.get("deficit_items", []))

    if arg == "clear":
        await settings_collection.update_one(
            {"_id": "main"},
            {"$set": {"deficit_items": []}},
            upsert=True
        )
        await message.answer("✅ Дефіцит повністю знято. Весь товар знову в наявності!")
        return

    if arg == "all":
        all_keys = list(ITEMS.keys())
        await settings_collection.update_one(
            {"_id": "main"},
            {"$set": {"deficit_items": all_keys}},
            upsert=True
        )
        await message.answer("🚨 Оголошено тотальний дефіцит! Весь товар у магазині закінчився.")
        return

    if arg not in ITEMS:
        await message.answer(f"❌ Невідомий товар. Доступні: {', '.join(ITEMS.keys())}")
        return

    # Перемикач: якщо товар вже в дефіциті — прибираємо, якщо ні — додаємо
    item_name = ITEMS[arg]["name"]
    if arg in def_list:
        def_list.remove(arg)
        status_text = f"✅ Дефіцит на <b>{item_name}</b> знято. Товар знову продається!"
    else:
        def_list.add(arg)
        status_text = f"🚨 Товар <b>{item_name}</b> тепер у дефіциті (немає в наявності)!"

    await settings_collection.update_one(
        {"_id": "main"},
        {"$set": {"deficit_items": list(def_list)}},
        upsert=True
    )
    await message.answer(status_text, parse_mode="HTML")

@router.message(Command("krizis"))
async def cmd_krizis(message: Message):
    if message.from_user.id != ADMIN_ID:
        return

    settings = await settings_collection.find_one_and_update(
        {"_id": "main"},
        [{"$set": {"krizis": {"$not": [{"$ifNull": ["$krizis", False]}]}}}],
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )

    if settings["krizis"]:
        await message.answer("Все, пізда. Криза почалась")
    else:
        await message.answer("✅ Криза закінчилась, працюємо далі")

@router.message(Command("sen"))
async def admin_send(message: Message, command: CommandObject):
    if message.from_user.id != ADMIN_ID:
        return
    if not command.args:
        await message.reply("Пиши: /sen текст")
        return
    try:
        await bot.send_message(GROUP_ID, command.args)
        await message.reply("✅ Кинув в групу")
    except Exception as e:
        await message.reply(f"❌ {e}")

@router.message(Command("senid"))
async def admin_send_id(message: Message, command: CommandObject):
    if message.from_user.id != ADMIN_ID:
        return
    if not command.args:
        await message.reply("Пиши: /senid ID текст")
        return
    parts = command.args.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("Треба: /senid ID текст")
        return
    try:
        target_id = int(parts[0])
        await bot.send_message(target_id, parts[1])
        await message.reply(f"✅ Кинув {target_id}")
    except Exception as e:
        await message.reply(f"❌ {e}")

# ================== Запуск ==================
dp.include_router(router)

async def main():
    logging.basicConfig(level=logging.INFO)
    async def safe_index(collection, keys, **kwargs):
        try:
            await collection.create_index(keys, **kwargs)
        except Exception:
            logging.exception(f"Не вдалося створити індекс для {collection.name}")

    await safe_index(users_collection, "user_id", unique=True)
    await safe_index(labs_collection, "user_id", unique=True)
    await safe_index(pigs_collection, "user_id", unique=True)
    try:
        await infections_collection.drop_index("victim_id_1")
    except Exception:
        pass
    await safe_index(infections_collection, [("victim_id", 1), ("owner_id", 1)], unique=True)
    await get_casino()
    asyncio.create_task(auto_arest())
    print("Бот стартує...")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    t = Thread(target=run_flask)
    t.daemon = True
    t.start()
    asyncio.run(main())
