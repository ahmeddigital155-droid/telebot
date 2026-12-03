import asyncio
import random
import time
from datetime import datetime
from pyrogram import filters, Client, enums, ContinuePropagation, StopPropagation
from pyrogram.enums import ButtonStyle
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from zombie import app, db as mongo_db
from zombie.admin.ask import zom_ask
from config import BOT_NAME

# MongoDB Collections for the Bank System
bank_users = mongo_db.db.bank_users
bank_farms = mongo_db.db.bank_farms
bank_companies = mongo_db.db.bank_companies
bank_clubs = mongo_db.db.bank_clubs
bank_coupons = mongo_db.db.bank_coupons

# --- Career Tiers ---
CAREER_LEVELS = [
    (0, "قروي", "قروي"),
    (30, "نجار", "عضو عصابة"),
    (60, "صيدلي", "قاتل"),
    (90, "دكتور", "قاتل مأجور"),
    (120, "طيار", "بائع ممنوعات"),
    (150, "تاجر صغير", "مساعد رئيس عصابة"),
    (180, "بزنس مان كبير", "بق بوس العصابة"),
    (210, "وزير", "تاجر ممنوعات"),
    (240, "امير", "بائع ممنوعات دولي"),
    (270, "الملك", "ال تشابو")
]

def get_career_by_level(level: int, shkse: str):
    title = CAREER_LEVELS[0][1] # Default
    for l, good_t, evil_t in CAREER_LEVELS:
        if level >= l:
            title = good_t if shkse == "طيبة" else evil_t
    return title

# Global storage for interactive police system
# Structure: {chat_id: {robbed_id: robber_id, "amount": int, "time": int}}
# Structure: {chat_id: {robbed_id: robber_id, "amount": int, "time": int}}
last_robberies = {}

# Structure: {user_id: {"nationality": str, "bank_type": str}}
creation_sessions = {}

# Structure: {chat_id: {"members": set(), "start_time": int, "is_active": bool}}
active_heists = {}

# Market Automation State
market_status = {"is_open": False, "open_until": 0, "last_open_date": ""}
active_chats = set() # To store group IDs for broadcasting

# --- Helpers & Decorators ---

async def is_bank_member(user_id: int):
    """Check if the user has a bank account."""
    user = await bank_users.find_one({"_id": user_id})
    return user is not None

async def get_user_data(user_id: int):
    """Retrieve user data from the bank."""
    return await bank_users.find_one({"_id": user_id})

async def get_daily_quest(user_id: int):
    user_data = await get_user_data(user_id)
    if not user_data: return None
    
    quest = user_data.get("daily_quest")
    today = datetime.now().strftime("%Y-%m-%d")
    
    # Reset at midnight (if date changed)
    if not quest or quest.get("date") != today:
        types = [
            {"type": "rob", "title": "زرف المستخدمين", "target": random.randint(3, 7), "reward": 25000},
            {"type": "donate", "title": "عمل خير (تبرع)", "target": random.randint(1, 3), "reward": 15000},
            {"type": "bet", "title": "المقامرة (حظ)", "target": random.randint(5, 12), "reward": 30000},
            {"type": "transfer", "title": "تحويل اموال", "target": random.randint(2, 5), "reward": 10000},
            {"type": "market", "title": "التسوق (المعرض)", "target": 1, "reward": 20000}
        ]
        new_quest = random.choice(types)
        new_quest["current"] = 0
        new_quest["date"] = today
        new_quest["is_claimed"] = False
        await bank_users.update_one({"_id": user_id}, {"$set": {"daily_quest": new_quest}})
        return new_quest
    return quest

async def update_quest_progress(user_id: int, qtype: str):
    quest = await get_daily_quest(user_id)
    if not quest or quest.get("is_claimed"): return None
    
    if quest["type"] == qtype:
        new_current = quest["current"] + 1
        target = quest["target"]
        
        await bank_users.update_one({"_id": user_id}, {"$set": {"daily_quest.current": new_current}})
        
        is_done = new_current >= target
        if is_done:
            await bank_users.update_one(
                {"_id": user_id}, 
                {"$inc": {"balance": quest["reward"]}, "$set": {"daily_quest.is_claimed": True}}
            )
        
        return {"done": is_done, "current": new_current, "target": target}
    return None

# قائمة الكلمات المفتاحية لأوامر البنك للتحقق من القفل
BANK_COMMAND_PREFIXES = (
    "انشاء حساب بنكي", "فتح حساب", "حذف حسابي", "حذف بنكي",
    "رصيدي", "فلوسي", "حسابي", "ترتيبي", "ميدالياتي",
    "راتب", "الراتب", "يومي", "اليومي", "تحويل", "تبرع",
    "ضمان", "فك ضمان", "توب الفلوس", "المعرض", "ممتلكاتي",
    "السوق السوداء", "توب الشركات", "توب المزارع", "زرف", "هجوم",
    "تفتيش", "سطو مسلح", "سطو", "رشوة", "توب الزرف",
    "حظ", "مضاربه", "مضاربة", "استثمار", "كنز", "مهماتي",
    "البنك", "اوامر البنك", "صنع كوبون", "كوبون", "اضف فلوس", "صيانة البنك", "تصفير البنك"
)

@app.on_message(filters.group, group=195)
async def bank_lock_guard(client: Client, message: Message):
    if not message.text:
        raise ContinuePropagation
    clean_text = message.text.strip()
    is_bank_cmd = False
    for b_cmd in BANK_COMMAND_PREFIXES:
        if clean_text == b_cmd or clean_text.startswith(b_cmd + " "):
            is_bank_cmd = True
            break
    if not is_bank_cmd:
        raise ContinuePropagation

    from zombie.plugins.locks import is_locked
    if await is_locked(message.chat.id, "bank_lock"):
        await message.reply_text("<blockquote><b>◍ نظام البنك معطل في هذه المجموعة حالياً\n√</b></blockquote>")
        raise StopPropagation

    raise ContinuePropagation

@app.on_callback_query(filters.regex(r"^(bank_|confirm_delete_account)"), group=195)
async def bank_callback_guard(client: Client, query: CallbackQuery):
    if not query.message or not query.message.chat:
        raise ContinuePropagation
    from zombie.plugins.locks import is_locked
    if await is_locked(query.message.chat.id, "bank_lock"):
        await query.answer("◍ نظام البنك معطل في هذه المجموعة حالياً 🚫", show_alert=True)
        raise StopPropagation
    raise ContinuePropagation

# --- Commands ---

@app.on_message(filters.command(["انشاء حساب بنكي", "فتح حساب"], "") & filters.group, group=200)
async def create_bank_account(client: Client, message: Message):
    user_id = message.from_user.id
    
    if await is_bank_member(user_id):
        return await message.reply_text("<b>⇜ لديك حساب بنكي مسبقاً يمنجم 🎰\n√</b>")
    
    # Start Interactive Onboarding Step 1: Nationality
    creation_sessions[user_id] = {}
    
    nats = ["مصري", "سعودي", "كويتي", "اماراتي", "سوداني", "فلسطيني", "يمني", "عراقي", "جزائري"]
    buttons = []
    # Create 3x3 grid
    for i in range(0, len(nats), 3):
        row = [InlineKeyboardButton(nats[j], callback_data=f"bank_setup_nat {nats[j]}", style=ButtonStyle.PRIMARY) for j in range(i, min(i+3, len(nats)))]
        buttons.append(row)
    
    text = "<b>⇜ اهلا بك في بنك زيرو! ✨\n\n• لنقم باعداد حسابك الجديد\n• الخطوة الاولى: اختر جنسيتك :</b>"
    await message.reply_text(text, reply_markup=InlineKeyboardMarkup(buttons))

@app.on_callback_query(filters.regex(r"^bank_setup_nat (.*)$"))
async def setup_nationality_callback(client: Client, callback_query):
    user_id = callback_query.from_user.id
    if user_id not in creation_sessions: return
    
    nat = callback_query.matches[0].group(1)
    creation_sessions[user_id]["nationality"] = nat
    
    # Step 2: Bank Type
    bank_types = ["زومبي", "زيرو", "المركزي", "الاهلي"]
    buttons = [
        [InlineKeyboardButton(bank_types[0], callback_data=f"bank_setup_type {bank_types[0]}", style=ButtonStyle.PRIMARY),
         InlineKeyboardButton(bank_types[1], callback_data=f"bank_setup_type {bank_types[1]}", style=ButtonStyle.PRIMARY)],
        [InlineKeyboardButton(bank_types[2], callback_data=f"bank_setup_type {bank_types[2]}", style=ButtonStyle.PRIMARY),
         InlineKeyboardButton(bank_types[3], callback_data=f"bank_setup_type {bank_types[3]}", style=ButtonStyle.PRIMARY)]
    ]
    
    text = f"<b>⇜ جنسيتك : {nat} 🏳️\n\n• الخطوة الثانية: اختر نوع البنك المفضل لديك :</b>"
    await callback_query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(buttons))

@app.on_callback_query(filters.regex(r"^bank_setup_type (.*)$"))
async def setup_bank_type_callback(client: Client, callback_query):
    user_id = callback_query.from_user.id
    if user_id not in creation_sessions: return
    
    bank_type = callback_query.matches[0].group(1)
    creation_sessions[user_id]["bank_type"] = bank_type
    
    # Step 3: Personality
    buttons = [[
        InlineKeyboardButton("طيبة ✨😇", callback_data="bank_setup_shkse طيبة", style=ButtonStyle.PRIMARY),
        InlineKeyboardButton("شريرة 😈🧙", callback_data="bank_setup_shkse شريرة", style=ButtonStyle.PRIMARY)
    ]]
    
    text = f"<b>⇜ بنكك : {bank_type} 🏛\n\n• الخطوة الثالثة والأخيرة: اختر نمط شخصيتك :</b>"
    await callback_query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(buttons))

@app.on_callback_query(filters.regex(r"^bank_setup_shkse (.*)$"))
async def finalize_account_callback(client: Client, callback_query):
    user_id = callback_query.from_user.id
    if user_id not in creation_sessions: return
    
    shkse = callback_query.matches[0].group(1)
    session = creation_sessions[user_id]
    
    # Generate unique account number
    while True:
        acc_num = random.randint(111111, 999999)
        if not await bank_users.find_one({"account_number": acc_num}):
            break
            
    user_data = {
        "_id": user_id,
        "account_number": acc_num,
        "balance": 5000, 
        "career_level": 1,
        "rank": "مواطن",
        "shkse": shkse,
        "nationality": session["nationality"],
        "bank_type": session["bank_type"],
        "created_at": int(time.time()),
        "cooldowns": {"salary": 0, "daily": 0, "rob": 0, "attack": 0},
        "stats": {"robbed": 0, "transfers": 0, "attacks_won": 0, "attacks_lost": 0}
    }
    
    career_title = get_career_by_level(1, shkse)
    await bank_users.insert_one(user_data)
    del creation_sessions[user_id] # Clear session
    
    text = f"""
<b>⇜ تم انشاء حسابك بنجاح ✨</b>

<b>• الاسم : {callback_query.from_user.first_name}</b>
<b>• الحساب : <code>{acc_num}</code></b>
<b>• الرصيد : 5,000 جنيه 💵</b>
<b>• المهنة : {career_title}</b>
<b>• الجنسية : {user_data['nationality']}</b>
<b>• الشخصية : {user_data['shkse']}</b>
<b>• نوع البنك : {user_data['bank_type']}</b>

<b>⇜ استعمل الان امر ( رصيدي ) لمشاهدة بياناتك</b>
    """
    await callback_query.edit_message_text(text)

@app.on_message(filters.command(["حذف حسابي", "حذف بنكي"], "") & filters.group, group=245)
async def delete_my_account_cmd(client: Client, message: Message):
    user_id = message.from_user.id
    if not await is_bank_member(user_id):
        return await message.reply_text("<b>⇜ ليس لديك حساب بنكي لتطلبه حذفه 🏦\n√</b>")
    
    text = f"<b>⇜ تنبيه هام يمنجم! ⚠️🛑</b>\n\n<b>• انت على وشك حذف حسابك البنكي نهائياً.\n• سيتم مسح (الفلوس، المزارع، الشركات، النوادي).\n• لا يمكن التراجع عن هذه العملية لاحقاً.</b>\n\n<b>⇜ هل انت متأكد فعلاً؟</b>"
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("نعم، احذف الاحساب 🗑", callback_data="confirm_delete_account", style=ButtonStyle.DANGER)],
        [InlineKeyboardButton("تراجع عن الحذف 🔙", callback_data="close_msg", style=ButtonStyle.PRIMARY)]
    ])
    
    await message.reply_text(text, reply_markup=keyboard)

@app.on_callback_query(filters.regex("^confirm_delete_account$"))
async def confirm_delete_account_callback(client: Client, callback_query):
    user_id = callback_query.from_user.id
    if not await is_bank_member(user_id):
        return await callback_query.answer("ليس لديك حساب بالفعل!", show_alert=True)
    
    # Delete from all bank collections
    await bank_users.delete_one({"_id": user_id})
    await bank_farms.delete_one({"owner_id": user_id})
    await bank_clubs.delete_one({"owner_id": user_id})
    await bank_companies.delete_one({"owner_id": user_id})
    
    await callback_query.edit_message_text("<b>⇜ تم مسح جميع بياناتك البنكية بنجاح ✅✨\n• نراكم في مغامرة أخرى!</b>")

@app.on_message(filters.command(["رصيدي", "فلوسي", "حسابي"], "") & filters.group, group=201)
async def check_balance(client: Client, message: Message):
    user_id = message.from_user.id
    
    user_data = await get_user_data(user_id)
    if not user_data:
        return await message.reply_text("<b>⇜ ليس لديك حساب بنكي 🏦\n⇜ ارسل ( انشاء حساب بنكي ) للبدء\n√</b>")
    
    balance_formatted = "{:,}".format(user_data['balance'])
    career = get_career_by_level(user_data.get("career_level", 1), user_data.get("shkse", "طيبة"))
    
    text = f"""
<b>⇜ بيانات حسابك البنكي ✨</b>

<b>• رقم الحساب : <code>{user_data.get('account_number', 'N/A')}</code></b>
<b>• الرصيد : {balance_formatted} جنيه 💵</b>
<b>• المهنة : {career}</b>
<b>• المستوى المهني : {user_data.get('career_level', 1)}</b>
<b>• الرتبة : {user_data.get('rank', 'مواطن')}</b>
<b>• الشخصية : {user_data.get('shkse', 'طيبة')}</b>
<b>• الجنسية : {user_data.get('nationality', '🏳️')}</b>
<b>• نوع البنك : {user_data.get('bank_type', '🏛')}</b>
    """
    await message.reply_text(text)

@app.on_message(filters.command(["راتب", "الراتب"], "") & filters.group, group=202)
async def get_salary(client: Client, message: Message):
    user_id = message.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data:
        return await message.reply_text("<b>⇜ ليس لديك حساب بنكي 🏦\n√</b>")
    
    now = int(time.time())
    last_salary = user_data.get("cooldowns", {}).get("salary", 0)
    
    # 10 minutes cooldown (600 seconds)
    if now - last_salary < 600:
        remaining = 600 - (now - last_salary)
        return await message.reply_text(f"<b>⇜ مديون؟ استنى {remaining // 60} دقيقة و {remaining % 60} ثانية لراتبك الجاي ⏳\n√</b>")
    
    salary_range = user_data.get("salary_range", [500, 2000])
    salary_amount = random.randint(salary_range[0], salary_range[1])
    new_balance = user_data['balance'] + salary_amount
    new_claim_count = user_data.get("salary_claims", 0) + 1
    
    await bank_users.update_one(
        {"_id": user_id},
        {
            "$set": {
                "balance": new_balance,
                "cooldowns.salary": now,
                "salary_claims": new_claim_count
            }
        }
    )
    
    shkse = user_data.get("shkse", "طيبة")
    career_title = get_career_by_level(user_data.get("career_level", 1), shkse)
    
    await message.reply_text(
        f"<b>⌯ اشعار ايداع راتب 💰🤵‍♂️</b>\n\n"
        f"<b>• المبلغ : {salary_amount:,} جنيه 💵</b>\n"
        f"<b>• وظيفتك : {career_title}</b>\n"
        f"<b>• عدد المطالبات : {new_claim_count}</b>\n"
        f"<b>• الرصيد الحالي : {new_balance:,} جنيه 💵</b>"
    )
    
    # Auto-promotion logic if claims match thresholds (e.g., every 30 claims)
    if new_claim_count % 30 == 0:
        await message.reply_text(f"<b>⇜ كفو! وصلت لـ {new_claim_count} مطالبة 🎖📈\n• تقدر الان تطور راتبك ارسل ( تطوير راتب )</b>")

@app.on_message(filters.command(["يومية", "اليومية"], "") & filters.group, group=203)
async def get_daily(client: Client, message: Message):
    user_id = message.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data:
        return await message.reply_text("<b>⇜ ليس لديك حساب بنكي 🏦\n√</b>")
    
    now = int(time.time())
    last_daily = user_data.get("cooldowns", {}).get("daily", 0)
    
    # 24 hours cooldown (86400 seconds)
    if now - last_daily < 86400:
        remaining = 86400 - (now - last_daily)
        hours = remaining // 3600
        mins = (remaining % 3600) // 60
        return await message.reply_text(f"<b>⇜ اخذت يوميتك يطماع، استنى {hours} ساعة و {mins} دقيقة ⏳\n√</b>")
    
    daily_amount = random.randint(5000, 10000)
    new_balance = user_data['balance'] + daily_amount
    
    await bank_users.update_one(
        {"_id": user_id},
        {
            "$set": {
                "balance": new_balance,
                "cooldowns.daily": now
            }
        }
    )
    
    await message.reply_text(f"<b>⇜ تم استلام الهدية اليومية 🎁\n• المبلغ : {daily_amount:,} جنيه 💵\n• الرصيد الحالي : {new_balance:,} جنيه 💵\n√</b>")

@app.on_message(filters.command(["بخشيش", "رشوة"], "") & filters.group, group=204)
async def get_tip_or_bribe(client: Client, message: Message):
    user_id = message.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data:
        return await message.reply_text("<b>⇜ ليس لديك حساب بنكي 🏦\n√</b>")
    
    cmd = message.command[0]
    shkse = user_data.get("shkse", "طيبة")
    
    if cmd == "بخشيش" and shkse == "شريرة":
        return await message.reply_text("<b>⇜ شخصيتك شريرة، ما حد يعطيك بخشيش يا لئيم 🤣\n√</b>")
    if cmd == "رشوة" and shkse == "طيبة":
        return await message.reply_text("<b>⇜ شخصيتك طيبة، ما تطلب رشاوي يا نظيف ✨😇\n√</b>")
    
    now = int(time.time())
    # Random chance of failure for Bribe (10%)
    if cmd == "رشوة" and random.randint(1, 10) == 1:
        await bank_users.update_one({"_id": user_id}, {"$set": {"cooldowns.rob": now + 600}}) # 10 min jail
        return await message.reply_text("<b>⇜ مسكتك الشرطة وانت ترتشي! 🚔👮‍♂️\n• سيتم سجنك لمدة 10 دقائق 🏤</b>")

    last_reward = user_data.get("cooldowns", {}).get("tip", 0)
    
    if now - last_reward < 300: # 5 minutes
        remaining = 300 - (now - last_reward)
        return await message.reply_text(f"<b>⇜ استنى {remaining} ثانية رفيقي ⏳\n√</b>")
    
    amount = random.randint(200, 800) if cmd == "رشوة" else random.randint(100, 500)
    new_balance = user_data['balance'] + amount
    
    await bank_users.update_one(
        {"_id": user_id},
        {"$set": {"balance": new_balance, "cooldowns.tip": now}}
    )
    
    msg_text = f"<b>⇜ اخذت رشوة دسمة 💸🤫\n• المبلغ : {amount:,} جنيه 💵</b>" if cmd == "رشوة" else f"<b>⇜ واحد كريم عطاك بخشيش 🪙\n• المبلغ : {amount:,} جنيه 💵</b>"
    await message.reply_text(f"{msg_text}\n<b>√</b>")

@app.on_message(filters.command(["تطوير راتب"], "") & filters.group, group=205)
async def upgrade_salary(client: Client, message: Message):
    user_id = message.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data: return
    
    claims = user_data.get("salary_claims", 0)
    level = user_data.get("career_level", 1)
    
    # Milestone check: level * 30 claims required for next level
    required_claims = level * 30
    if claims < required_claims:
        return await message.reply_text(f"<b>⇜ مينفعش تطور راتبك حالياً ❌\n• تحتاج {required_claims} مطالبة، وانت عندك {claims} مطالبة ⏳</b>")
        
    cost = level * 100000
    if user_data['balance'] < cost:
        return await message.reply_text(f"<b>⇜ تطوير الراتب يكلف {cost:,} جنيه 💸</b>")
        
    await bank_users.update_one(
        {"_id": user_id},
        {"$inc": {"career_level": 1, "balance": -cost}}
    )
    
    shkse = user_data.get("shkse", "طيبة")
    new_title = get_career_by_level(level + 1, shkse)
    await message.reply_text(f"<b>⇜ مبروك تم ترقيتك! 🎖📈\n• رتبتك الجديدة : {new_title}</b>")

RANKS = ["مواطن", "موظف", "مدير", "رئيس قسم", "وزير", "الملك", "امبراطور", "زيرو"]

@app.on_message(filters.command(["تطوير رتبة", "ترقية"], "") & filters.group, group=206)
async def upgrade_rank(client: Client, message: Message):
    user_id = message.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data: return
    
    current_rank = user_data.get("rank", "مواطن")
    if current_rank not in RANKS: current_rank = "مواطن"
    
    current_index = RANKS.index(current_rank)
    if current_index == len(RANKS) - 1:
        return await message.reply_text("<b>⇜ وصلت لآخر رتبة يمنجم! 👑🤴\n√</b>")
    
    next_rank = RANKS[current_index + 1]
    upgrade_cost = (current_index + 1) * 500000
    
    if user_data['balance'] < upgrade_cost:
        return await message.reply_text(f"<b>⇜ ترقية الرتبة إلى {next_rank} تحتاج {upgrade_cost:,} جنيه 💸\n√</b>")
        
    await bank_users.update_one(
        {"_id": user_id},
        {"$inc": {"balance": -upgrade_cost}, "$set": {"rank": next_rank}}
    )
    
    await message.reply_text(f"<b>⇜ مبروك تمت ترقيتك! 🎉🎖</b>\n<b>• الرتبة الجديدة : {next_rank}</b>\n<b>• التكلفة : {upgrade_cost:,} جنيه 💵</b>")

@app.on_message(filters.command(["ضمان", "الضمان"], "") & filters.group, group=207)
async def guarantee_money(client: Client, message: Message):
    user_id = message.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data: return
    
    amount = None
    if len(message.command) >= 2:
        try: amount = int(message.command[1].replace(",", ""))
        except: pass

    if amount is None:
        ask = await zom_ask(client, message, "<b>⇜ أرسل المبلغ الذي تريد وضعه في الضمان 🔐💸\n√</b>")
        if not ask: return
        try: amount = int(ask.text.replace(",", ""))
        except: return await message.reply_text("<b>⇜ يجب إرسال مبلغ صالح ❌</b>")
        
    if amount <= 0: return
    if user_data['balance'] < amount:
        return await message.reply_text("<b>⇜ رصيدك لا يكفي لهذا الضمان 💸\n√</b>")
        
    await bank_users.update_one(
        {"_id": user_id},
        {"$inc": {"balance": -amount, "guaranteed": amount}}
    )
    
    await message.reply_text(f"<b>⇜ تم وضع {amount:,} جنيه في الضمان بنجاح 🔒✅\n• المبلغ محمي من الزرف الان!</b>")

@app.on_message(filters.command(["فك ضمان", "الغاء ضمان"], "") & filters.group, group=208)
async def unlock_guarantee(client: Client, message: Message):
    user_id = message.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data: return
    
    guaranteed = user_data.get("guaranteed", 0)
    if guaranteed <= 0:
        return await message.reply_text("<b>⇜ ما عندك شيء في الضمان اصلاً 🤣\n√</b>")
        
    # 1% Tax on unlocking
    tax = int(guaranteed * 0.01)
    returned = guaranteed - tax
    
    await bank_users.update_one(
        {"_id": user_id},
        {"$inc": {"balance": returned}, "$set": {"guaranteed": 0}}
    )
    
    await message.reply_text(
        f"<b>⇜ تم فك الضمان بنجاح 🔓🏧</b>\n\n"
        f"<b>• مصلحة الضرائب خصمت : {tax:,} جنيه 💵</b>\n"
        f"<b>• المبلغ المسترد : {returned:,} جنيه 💵</b>"
    )

@app.on_message(filters.command(["ترتيبي", "ترتيبه"], "") & filters.group, group=209)
async def show_rank_position(client: Client, message: Message):
    user_id = message.from_user.id
    if message.command[0] == "ترتيبه" and message.reply_to_message:
        user_id = message.reply_to_message.from_user.id
        
    user_data = await get_user_data(user_id)
    if not user_data:
        return await message.reply_text("<b>⇜ ما عنده حساب بنكي اصلاً 🤣\n√</b>")
        
    # Position in global sorted list
    rank_pos = await bank_users.count_documents({"balance": {"$gt": user_data['balance']}}) + 1
    
    name = "ترتيبك" if user_id == message.from_user.id else "ترتيبه"
    await message.reply_text(f"<b>⇜ {name} في البنك هو ( {rank_pos} ) 🎖✨</b>")

@app.on_message(filters.command(["تحويل"], "") & filters.group, group=210)
async def transfer_money(client: Client, message: Message):
    user_id = message.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data: return
    
    target_id = None
    target_acc = None
    amount = None
    
    if message.reply_to_message:
        target_id = message.reply_to_message.from_user.id
        amount_str = message.command[1]
    else:
        if len(message.command) < 3:
            return await message.reply_text("<b>⇜ ارسل .تحويل [المبلغ] [الحساب/الايدي] 💸\n√</b>")
        amount_str = message.command[1]
        target_raw = message.command[2]
        if len(target_raw) == 6 and target_raw.isdigit():
            target_acc = int(target_raw)
        else:
            try: target_id = int(target_raw)
            except: return await message.reply_text("<b>⇜ رقم حساب او ايدي غير صالح ⚠️</b>")
            
    try:
        amount = int(amount_str.replace(",", ""))
    except:
        return await message.reply_text("<b>⇜ ارسل مبلغ صالح للتحويل 💸\n√</b>")
        
    if amount < 100:
        return await message.reply_text("<b>⇜ الحد الادنى للتحويل هو 100 جنيه 💸\n√</b>")
        
    if user_data['balance'] < amount:
        return await message.reply_text("<b>⇜ رصيدك لا يكفي للتحويل 💸\n√</b>")

    if target_acc:
        target_user = await bank_users.find_one({"account_number": target_acc})
    else:
        target_user = await get_user_data(target_id)
        
    if not target_user:
        return await message.reply_text("<b>⇜ المستلم ليس لديه حساب بنكي 🏦\n√</b>")
    
    target_id = target_user["_id"]
    if target_id == user_id:
        return await message.reply_text("<b>⇜ بدك تحول لنفسك؟ 🤣\n√</b>")
        
    # 10% Tax
    tax = int(amount * 0.10)
    net_amount = amount - tax
    
    await bank_users.update_one({"_id": user_id}, {"$inc": {"balance": -amount}})
    await bank_users.update_one({"_id": target_id}, {"$inc": {"balance": net_amount}})
    
    card_type = user_data.get("bank_type", "🏛")
    
    receipt = f"""
<b>⌯ حوالة صادرة من بنك {card_type} ✅</b>

<b>• المرسل : {message.from_user.first_name}</b>
<b>• الحساب : <code>{user_data.get('account_number', 'N/A')}</code></b>
<b>• المستلم : {target_user.get('_id')}</b>
<b>• المبلغ المحول : {amount:,} جنيه 💵</b>
<b>• الضريبة (10%) : {tax:,} جنيه 💸</b>
<b>• الصافي للمستلم : {net_amount:,} جنيه 💵</b>
<b>• رصيدك الان : {user_data['balance'] - amount:,} جنيه 💵</b>
    """
    await message.reply_text(receipt)

@app.on_message(filters.command(["زرف"], "") & filters.group, group=211)
async def rob_user(client: Client, message: Message):
    user_id = message.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data:
        return await message.reply_text("<b>⇜ ليس لديك حساب بنكي 🏦\n√</b>")
    
    if user_data.get("shkse") == "طيبة":
        return await message.reply_text("<b>⇜ شخصيتك طيبة، ما تهون عليك تزرف الناس ✨😇\n√</b>")
    
    
    now = int(time.time())
    last_rob = user_data.get("cooldowns", {}).get("rob", 0)
    
    if now - last_rob < 600:
        remaining = 600 - (now - last_rob)
        return await message.reply_text(f"<b>⇜ انت تحت المراقبة! استنى {remaining // 60} دقيقة لزرفة جيدة 🚓\n√</b>")
    
    if not message.reply_to_message:
        return await message.reply_text("<b>⇜ ارسل الامر بالرد على المستخدم اللي بتزرفه 😈\n√</b>")
    
    target_user = message.reply_to_message.from_user
    if target_user.id == user_id:
        return await message.reply_text("<b>⇜ بتزرف نفسك؟ الله يشفيك 🤡\n√</b>")
    
    target_data = await get_user_data(target_user.id)
    if not target_data:
        return await message.reply_text("<b>⇜ هذا المستخدم فقير ماعنده حساب بنكي 🏦\n√</b>")
    
    if target_data['balance'] < 1000:
        return await message.reply_text("<b>⇜ هذا الشخص مفلس لا تضيع وقتك معه 🤣\n√</b>")
    
    # Success chance: base 40%, check for Lockpick skill
    has_lockpick = "lockpick" in user_data.get("items", [])
    success_threshold = 7 if has_lockpick else 4
    success = random.randint(1, 10) <= success_threshold
    
    if success:
        steal_percent = random.randint(5, 20) / 100
        stolen_amount = int(target_data['balance'] * steal_percent)
        
        # Consume Lockpick
        if has_lockpick:
            await bank_users.update_one({"_id": user_id}, {"$pull": {"items": "lockpick"}})
            
        await bank_users.update_one({"_id": user_id}, {"$inc": {"balance": stolen_amount}, "$set": {"cooldowns.rob": now, "stats.robbed": user_data.get("stats", {}).get("robbed", 0) + 1}})
        await bank_users.update_one({"_id": target_user.id}, {"$inc": {"balance": -stolen_amount}})
        
        # Update Quest
        qres = await update_quest_progress(user_id, "rob")
        if qres:
            if qres["done"]:
                await message.reply_text(f"<b>⇜ كفو! خلصت مهمة الزرف اليومية وأخذت مكافأة إضافية 🎉💰</b>")
            else:
                await message.reply_text(f"<b>⇜ تقدم المهمة اليومية : ( {qres['current']}/{qres['target']} ) ⏳</b>")

        await message.reply_text(
            f"<b>⇜ مبروك زرفته بنجاح 😈🏧{' (باستعمال اداة الكسر 🔑)' if has_lockpick else ''}</b>\n\n"
            f"<b>• زرفت من : {target_user.first_name}</b>\n"
            f"<b>• المبلغ : {stolen_amount:,} جنيه 💵</b>\n"
            f"<b>• رصيدك الان : {user_data['balance'] + stolen_amount:,} جنيه 💵</b>"
        )
    else:
        # Failure: Jail time (longer cooldown)
        fine = random.randint(500, 1500)
        await bank_users.update_one({"_id": user_id}, {"$inc": {"balance": -fine, "cooldowns.rob": now + 600}})
        
        await message.reply_text(
            f"<b>⇜ انقبض عليك ياحرامي! 🚓🛑</b>\n\n"
            f"<b>• حاولت تزرف : {target_user.first_name}</b>\n"
            f"<b>• الغرامة : {fine:,} جنيه 💵</b>\n"
            f"<b>• الحالة : دخلت السجن لمدة 10 دقائق 🏤</b>"
        )
    
    # Track robbery for police system
    last_robberies[message.chat.id] = {
        "victim_id": target_user.id,
        "robber_id": user_id,
        "amount": stolen_amount if success else 0,
        "time": now
    }

@app.on_message(filters.command(["شرطه", "الشرطه", "شرطة"], "") & filters.group, group=212)
async def call_police(client: Client, message: Message):
    chat_id = message.chat.id
    if chat_id not in last_robberies:
        return await message.reply_text("<b>⇜ ما فيه بلاغات زرف حالياً في المجموعة 👮‍♂️\n√</b>")
    
    robbery = last_robberies[chat_id]
    now = int(time.time())
    
    # Victim can catch robber within 30 seconds
    if now - robbery['time'] > 30:
        del last_robberies[chat_id]
        return await message.reply_text("<b>⇜ انتهى الوقت والحرامي هرب بكل جرأة 🏃‍♂️💨\n√</b>")
    
    if message.from_user.id != robbery['victim_id']:
        return await message.reply_text("<b>⇜ انت لست الضحية، اترك الشرطة لصحابها 👮‍♂️⚠️\n√</b>")
    
    robber_id = robbery['robber_id']
    stolen_amount = robbery['amount']
    
    # Check for Mask
    robber_data = await get_user_data(robber_id)
    if "mask" in robber_data.get("items", []):
        await bank_users.update_one({"_id": robber_id}, {"$pull": {"items": "mask"}})
        return await message.reply_text("<b>⇜ فشلت الشرطة في التعرف على الفاعل! 🚔🌑\n• يبدو أنه كان يرتدي قناعاً احترافياً.. هباءً منثوراً! 🎭🏃‍♂️</b>")
    
    # Punishment: Fine the robber and return money
    fine = 2000
    await bank_users.update_one({"_id": robber_id}, {"$inc": {"balance": -(stolen_amount + fine)}})
    await bank_users.update_one({"_id": message.from_user.id}, {"$inc": {"balance": stolen_amount}})
    
    robber = await client.get_users(robber_id)
    await message.reply_text(
        f"<b>⇜ كفو مسكته الشرطة! 👮‍♂️⚖️</b>\n\n"
        f"<b>• الحرامي : {robber.first_name}</b>\n"
        f"<b>• تم استرداد : {stolen_amount:,} جنيه 💵</b>\n"
        f"<b>• وتم تغريمه : {fine:,} جنيه اضافية 💸</b>"
    )
    del last_robberies[chat_id]

# --- Social & Combat ---

@app.on_message(filters.command(["هجوم"], "") & filters.group, group=213)
async def attack_user(client: Client, message: Message):
    user_id = message.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data: return
    
    if not message.reply_to_message:
        return await message.reply_text("<b>⇜ ارسل الامر بالرد على خصمك ⚔️\n√</b>")
    
    target_user = message.reply_to_message.from_user
    target_data = await get_user_data(target_user.id)
    if not target_data: return
    
    now = int(time.time())
    if now - user_data.get("cooldowns", {}).get("attack", 0) < 1800: # 30 min
        return await message.reply_text("<b>⇜ جنودك متعبين، استنى شوية ⚔️⏳\n√</b>")
    
    # Simple win/loss logic based on balance (richer = more power)
    win_chance = 50
    if user_data['balance'] > target_data['balance']: win_chance += 10
    
    success = random.randint(1, 100) <= win_chance
    
    if success:
        steal_amount = int(target_data['balance'] * 0.15)
        await bank_users.update_one({"_id": user_id}, {"$inc": {"balance": steal_amount, "cooldowns.attack": now, "stats.attacks_won": 1}})
        await bank_users.update_one({"_id": target_user.id}, {"$inc": {"balance": -steal_amount, "stats.attacks_lost": 1}})
        text = f"<b>⇜ هجوم كاسح! ⚔️🔥</b>\n\n<b>• انتصرت على : {target_user.first_name}</b>\n<b>• الغنائم : {steal_amount:,} جنيه 💵</b>"
    else:
        loss_amount = int(user_data['balance'] * 0.1)
        await bank_users.update_one({"_id": user_id}, {"$inc": {"balance": -loss_amount, "cooldowns.attack": now, "stats.attacks_lost": 1}})
        text = f"<b>⇜ هجوم فاشل! 🛡❌</b>\n\n<b>• هزمت امام : {target_user.first_name}</b>\n<b>• تعويضات الحرب : {loss_amount:,} جنيه 💵</b>"
        
    await message.reply_text(text)

@app.on_message(filters.command(["تفتيش", "فحص"], "") & filters.group, group=212)
async def search_user(client: Client, message: Message):
    user_id = message.from_user.id
    if not message.reply_to_message:
        return await message.reply_text("<b>⇜ ارسل الامر بالرد على المستخدم اللي بتفتشه 🕵️‍♂️\n√</b>")
    
    target_id = message.reply_to_message.from_user.id
    target_data = await get_user_data(target_id)
    if not target_data:
        return await message.reply_text("<b>⇜ هذا الشخص ليس لديه حساب بنكي لتفتيشه 🏦\n√</b>")
        
    # Check for Cloak of Silence
    items = target_data.get("items", [])
    if "cloak" in items:
        return await message.reply_text("<b>⇜ تفتيش فاشل! 🧥🌑\n• هذا الشخص محمي بـ 'عباءة الضجيج'، لا يمكنك رؤية أسراره!</b>")
        
    # Show stats
    bal = target_data.get('balance', 0)
    level = target_data.get('career_level', 1)
    nationality = target_data.get('nationality', 'غير معروف')
    inventory = target_data.get('inventory', {})
    total_assets = sum(inventory.values()) if inventory else 0
    
    text = f"""
<b>⇜ تقرير تفتيش : {message.reply_to_message.from_user.first_name} 🕵️‍♂️📊</b>

<b>• الرصيد : {bal:,} جنيه 💵</b>
<b>• المستوى المهني : {level} 📈</b>
<b>• الجنسية : {nationality} 🏳️</b>
<b>• عدد الممتلكات : {total_assets} قطعه 🏢</b>

<b>⇜ تم التفتيش بنجاح دون علمه! (ربما) 🤐</b>
    """
    await message.reply_text(text)

# --- Exhibition (Market) System ---

MARKET_ITEMS = {
    "سيارات": {
        "فيلار": 10000000, "اكسنت": 9000000, "كامري": 8000000,
        "النترا": 7000000, "هايلكس": 6000000, "سوناتا": 5000000, "كورولا": 4000000
    },
    "طيارات": {
        "شبح": 1000000000, "سفر": 500000000, "خاصه": 200000000
    },
    "عقارات": {
        "قصر": 1000000, "فيلا": 500000, "منزل": 100000
    },
    "مجوهرات": {
        "ماسه": 1000000, "قلاده": 500000, "سوار": 200000, "خاتم": 50000
    }
}

@app.on_message(filters.command(["المعرض", "معرض"], "") & filters.group, group=214)
async def show_market(client: Client, message: Message):
    text = "<b>⇜ اهلين فيك بمعرض البنك ✨\n- يمكنك تصفح الاقسام من الازرار تحت :</b>"
    
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("سيارات 🚗", callback_data="bank_market_cat سيارات", style=ButtonStyle.PRIMARY),
            InlineKeyboardButton("طيارات ✈️", callback_data="bank_market_cat طيارات", style=ButtonStyle.PRIMARY)
        ],
        [
            InlineKeyboardButton("عقارات 🏘", callback_data="bank_market_cat عقارات", style=ButtonStyle.PRIMARY),
            InlineKeyboardButton("مجوهرات 💎", callback_data="bank_market_cat مجوهرات", style=ButtonStyle.PRIMARY)
        ],
        [
             InlineKeyboardButton("اغلاق المعرض ✘", callback_data="close_msg", style=ButtonStyle.DANGER)
        ]
    ])
    await message.reply_text(text, reply_markup=keyboard)

@app.on_callback_query(filters.regex(r"^bank_market_cat (.*)$"))
async def browse_market_category(client: Client, callback_query):
    category = callback_query.matches[0].group(1)
    if category not in MARKET_ITEMS: return
    
    items = MARKET_ITEMS[category]
    response = f"<b>⇜ قائمة {category} المتوفرة :</b>\n\n"
    
    keyboard_rows = []
    # Button style applied to items
    for name, price in items.items():
        response += f"<b>← <code>{name}</code> - {price:,} جنيه 💵</b>\n"
        # Callback data: bank_buy [category] [item_name]
        keyboard_rows.append([
            InlineKeyboardButton(f"شراء {name} 🛒", callback_data=f"bank_buy {category} {name}", style=ButtonStyle.PRIMARY)
        ])
    
    keyboard_rows.append([InlineKeyboardButton("الرجوع للمعرض 🔙", callback_data="bank_market_back", style=ButtonStyle.PRIMARY)])
    
    await callback_query.edit_message_text(response, reply_markup=InlineKeyboardMarkup(keyboard_rows))

@app.on_callback_query(filters.regex("bank_market_back"))
async def back_to_market_main(client: Client, callback_query):
    text = "<b>⇜ اهلين فيك بمعرض البنك ✨\n- يمكنك تصفح الاقسام من الازرار تحت :</b>"
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("سيارات 🚗", callback_data="bank_market_cat سيارات", style=ButtonStyle.PRIMARY),
            InlineKeyboardButton("طيارات ✈️", callback_data="bank_market_cat طيارات", style=ButtonStyle.PRIMARY)
        ],
        [
            InlineKeyboardButton("عقارات 🏘", callback_data="bank_market_cat عقارات", style=ButtonStyle.PRIMARY),
            InlineKeyboardButton("مجوهرات 💎", callback_data="bank_market_cat مجوهرات", style=ButtonStyle.PRIMARY)
        ],
        [
             InlineKeyboardButton("اغلاق المعرض ✘", callback_data="close_msg", style=ButtonStyle.DANGER)
        ]
    ])
    await callback_query.edit_message_text(text, reply_markup=keyboard)

@app.on_callback_query(filters.regex(r"^bank_buy (.*) (.*)$"))
async def buy_item_callback(client: Client, callback_query):
    user_id = callback_query.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data:
        return await callback_query.answer("ليس لديك حساب بنكي!", show_alert=True)
    
    category = callback_query.matches[0].group(1)
    item_name = callback_query.matches[0].group(2)
    
    if category not in MARKET_ITEMS or item_name not in MARKET_ITEMS[category]:
        return await callback_query.answer("هذا العنصر غير متوفر!", show_alert=True)
        
    price = MARKET_ITEMS[category][item_name]
    
    if user_data['balance'] < price:
        return await callback_query.answer(f"رصيدك لا يكفي! تحتاج {price:,} جنيه", show_alert=True)
        
    # Subtract balance and add to inventory
    inventory_key = f"inventory.{item_name}"
    await bank_users.update_one(
        {"_id": user_id},
        {"$inc": {"balance": -price, inventory_key: 1}}
    )
    
    await callback_query.answer(f"✅ تم شراء {item_name} بنجاح!", show_alert=True)
    # Refresh user data for balance display (optional, but good practice if editing message)
    # For now, just a notification is enough.

@app.on_message(filters.regex(r"^شراء (سيارة|طيارة|عقار|مجوهرات) (.*) (\d+)$") & filters.group, group=216)
async def buy_item(client: Client, message: Message):
    user_id = message.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data:
        return await message.reply_text("<b>⇜ ليس لديك حساب بنكي 🏦\n√</b>")
    
    groups = message.matches[0].groups()
    cat_type = groups[0] # e.g. سيارة
    item_name = groups[1].strip()
    count = int(groups[2])
    
    # Map input category to MARKET_ITEMS keys
    cat_map = {"سيارة": "سيارات", "طيارة": "طيارات", "عقار": "عقارات", "مجوهرات": "مجوهرات"}
    cat_key = cat_map[cat_type]
    
    if item_name not in MARKET_ITEMS[cat_key]:
        return await message.reply_text("<b>⇜ هذا العنصر غير موجود في المعرض ❌\n√</b>")
    
    unit_price = MARKET_ITEMS[cat_key][item_name]
    total_price = unit_price * count
    
    if user_data['balance'] < total_price:
        return await message.reply_text("<b>⇜ فلوسك ما تكفي لشراء كل هذا 💸\n√</b>")
    
    # Update inventory
    inventory_key = f"inventory.{item_name}"
    await bank_users.update_one(
        {"_id": user_id},
        {
            "$inc": {"balance": -total_price, inventory_key: count}
        }
    )
    
    await message.reply_text(
        f"<b>⇜ تم الشراء بنجاح ✨</b>\n\n"
        f"<b>• النوع : {item_name}</b>\n"
        f"<b>• العدد : {count:,}</b>\n"
        f"<b>• السعر الاجمالي : {total_price:,} جنيه 💵</b>\n"
        f"<b>• رصيدك الان : {user_data['balance'] - total_price:,} جنيه 💵</b>"
    )

@app.on_message(filters.command(["ممتلكاتي"], "") & filters.group, group=217)
async def my_assets(client: Client, message: Message):
    user_id = message.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data:
        return await message.reply_text("<b>⇜ ليس لديك حساب بنكي 🏦\n√</b>")
    
    inventory = user_data.get("inventory", {})
    if not inventory:
        return await message.reply_text("<b>⇜ لا تملك اي ممتلكات حالياً 🏚\n√</b>")
    
    text = "<b>⇜ قائمة ممتلكاتك الثمينة ✨</b>\n\n"
    for item, count in inventory.items():
        if count > 0:
            text += f"<b>• {item} : {count:,}</b>\n"
    
    text += "\n<b>- يمكنك بيع ممتلكاتك بنصف السعر عن طريق امر ( بيع [النوع] [الاسم] [العدد] )</b>"
    await message.reply_text(text)

@app.on_message(filters.regex(r"^بيع (سيارة|طيارة|عقار|مجوهرات) (.*) (\d+)$") & filters.group, group=218)
async def sell_item(client: Client, message: Message):
    user_id = message.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data: return
    
    groups = message.matches[0].groups()
    item_name = groups[1].strip()
    count = int(groups[2])
    
    current_count = user_data.get("inventory", {}).get(item_name, 0)
    if current_count < count:
        return await message.reply_text("<b>⇜ ما عندك هالعدد من الممتلكات ❌\n√</b>")
    
    # Search for original price (iterate through all categories)
    price = 0
    for cat in MARKET_ITEMS.values():
        if item_name in cat:
            price = cat[item_name]
            break
    
    if price == 0: return # Should not happen
    
    return_amount = int((price * count) * 0.5)
    
    await bank_users.update_one(
        {"_id": user_id},
        {
            "$inc": {"balance": return_amount, f"inventory.{item_name}": -count}
        }
    )
    
    await message.reply_text(
        f"<b>⇜ تم البيع بنجاح! 💹💰</b>\n\n"
        f"<b>• النوع : {item_name}</b>\n"
        f"<b>• المبلغ المسترد : {return_amount:,} جنيه 💵</b>"
    )

@app.on_message(filters.regex(r"^اهداء (سيارة|طيارة|عقار|مجوهرات) (.*) (\d+)$") & filters.group, group=219)
async def gift_item(client: Client, message: Message):
    user_id = message.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data: return
    
    if not message.reply_to_message:
        return await message.reply_text("<b>⇜ ارسل الامر بالرد على المستخدم اللي بتهديه 🎁✨\n√</b>")
    
    target_user = message.reply_to_message.from_user
    if target_user.id == user_id:
        return await message.reply_text("<b>⇜ تهدي نفسك؟ 🤣\n√</b>")
        
    target_data = await get_user_data(target_user.id)
    if not target_data:
        return await message.reply_text("<b>⇜ المستلم ليس لديه حساب بنكي 🏦\n√</b>")

    groups = message.matches[0].groups()
    item_name = groups[1].strip()
    count = int(groups[2])
    
    current_count = user_data.get("inventory", {}).get(item_name, 0)
    if current_count < count:
        return await message.reply_text(f"<b>⇜ ما عندك {count} من {item_name} ❌\n√</b>")
    
    # Transfer logic
    await bank_users.update_one({"_id": user_id}, {"$inc": {f"inventory.{item_name}": -count}})
    await bank_users.update_one({"_id": target_user.id}, {"$inc": {f"inventory.{item_name}": count}})
    
    await message.reply_text(
        f"<b>⇜ تم الاهداء بنجاح! 🎁✨</b>\n\n"
        f"<b>• الهدية : {item_name}</b>\n"
        f"<b>• العدد : {count:,}</b>\n"
        f"<b>• الى : {target_user.first_name}</b>"
    )

# --- Farm System ---

CROPS = {
    "بطاطا": {"price": 100, "profit": 250, "time": 600}, # 10 min
    "طماطم": {"price": 200, "profit": 500, "time": 1200}, # 20 min
    "خيار": {"price": 300, "profit": 800, "time": 1800}, # 30 min
    "جزر": {"price": 500, "profit": 1500, "time": 3600}, # 1 hour
    "بصل": {"price": 600, "profit": 2000, "time": 5400}, # 1.5 hours
    "تفاح": {"price": 1000, "profit": 3500, "time": 10800}, # 3 hours
    "عنب": {"price": 2000, "profit": 7500, "time": 21600}, # 6 hours
    "زيتون": {"price": 5000, "profit": 20000, "time": 43200}, # 12 hours
    "نخل": {"price": 10000, "profit": 50000, "time": 86400}, # 24 hours
}

@app.on_message(filters.command(["بناء مزرعة", "انشاء مزرعة"], "") & filters.group, group=220)
async def build_farm(client: Client, message: Message):
    user_id = message.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data:
        return await message.reply_text("<b>⇜ ليس لديك حساب بنكي 🏦\n√</b>")
    
    if await bank_farms.find_one({"owner_id": user_id}):
        return await message.reply_text("<b>⇜ لديك مزرعة مسبقاً يمنجم 🌳\n√</b>")
    
    cost = 500000
    if user_data['balance'] < cost:
        return await message.reply_text(f"<b>⇜ بناء المزرعة يكلف {cost:,} جنيه، رصيدك لا يكفي 💸\n√</b>")
    
    farm_name = message.text.split(None, 2)[2] if len(message.command) > 2 else f"مزرعة {message.from_user.first_name}"
    
    await bank_users.update_one({"_id": user_id}, {"$inc": {"balance": -cost}})
    await bank_farms.insert_one({
        "owner_id": user_id,
        "name": farm_name,
        "crops": [],
        "level": 1,
        "created_at": int(time.time())
    })
    
    await message.reply_text(f"<b>⇜ مبروك! تم بناء مزرعتك بنجاح 🎉🌳</b>\n\n<b>• الاسم : {farm_name}</b>\n<b>• التكلفة : {cost:,} جنيه 💵</b>\n<b>• استعمل امر ( زراعة [النوع] [العدد] ) للبدء</b>")

@app.on_message(filters.regex(r"^زراعة (.*) (\d+)$") & filters.group, group=221)
async def plant_crops(client: Client, message: Message):
    user_id = message.from_user.id
    farm = await bank_farms.find_one({"owner_id": user_id})
    if not farm:
        return await message.reply_text("<b>⇜ ليس لديك مزرعة، ارسل ( بناء مزرعة ) 🌳\n√</b>")
    
    groups = message.matches[0].groups()
    crop_type = groups[0].strip()
    count = int(groups[1])
    
    if crop_type not in CROPS:
        return await message.reply_text(f"<b>⇜ هذا النوع غير متوفر للزراعة ❌\n- الانواع المتوفرة : {', '.join(CROPS.keys())}</b>")
    
    user_data = await get_user_data(user_id)
    total_cost = CROPS[crop_type]['price'] * count
    
    if user_data['balance'] < total_cost:
        return await message.reply_text(f"<b>⇜ رصيدك لا يكفي لشراء البذور 💸\n√</b>")
    
    harvest_time = int(time.time()) + CROPS[crop_type]['time']
    new_crop = {
        "type": crop_type,
        "count": count,
        "harvest_at": harvest_time
    }
    
    await bank_users.update_one({"_id": user_id}, {"$inc": {"balance": -total_cost}})
    await bank_farms.update_one({"owner_id": user_id}, {"$push": {"crops": new_crop}})
    
    await message.reply_text(
        f"<b>⇜ تم زراعة {count} من {crop_type} بنجاح 🌱</b>\n"
        f"<b>• وقت الحصاد : بعد {CROPS[crop_type]['time'] // 60} دقيقة ⏳</b>"
    )

@app.on_message(filters.command(["حصاد"], "") & filters.group, group=222)
async def harvest_crops(client: Client, message: Message):
    user_id = message.from_user.id
    farm = await bank_farms.find_one({"owner_id": user_id})
    if not farm or not farm.get("crops"):
        return await message.reply_text("<b>⇜ ما عندك شيء تحصده يا فلاح 👨‍🌾\n√</b>")
    
    now = int(time.time())
    total_profit = 0
    remaining_crops = []
    harvested_count = 0
    
    for crop in farm['crops']:
        if now >= crop['harvest_at']:
            profit = CROPS[crop['type']]['profit'] * crop['count']
            total_profit += profit
            harvested_count += crop['count']
        else:
            remaining_crops.append(crop)
    
    if harvested_count == 0:
        return await message.reply_text("<b>⇜ المحاصيل لم تنضج بعد، استنى شوية ⏳\n√</b>")
    
    await bank_users.update_one({"_id": user_id}, {"$inc": {"balance": total_profit}})
    await bank_farms.update_one({"owner_id": user_id}, {"$set": {"crops": remaining_crops}})
    
    await message.reply_text(
        f"<b>⇜ تم حصاد محاصيلك بنجاح 🧺✨</b>\n\n"
        f"<b>• المحاصيل المحصودة : {harvested_count} 🌾</b>\n"
        f"<b>• الربح الاجمالي : {total_profit:,} جنيه 💵</b>\n"
        f"<b>• رصيدك الان : {(await get_user_data(user_id))['balance']:,} جنيه 💵</b>"
    )

@app.on_message(filters.command(["مزرعتي"], "") & filters.group, group=223)
async def my_farm(client: Client, message: Message):
    user_id = message.from_user.id
    farm = await bank_farms.find_one({"owner_id": user_id})
    if not farm:
        return await message.reply_text("<b>⇜ ليس لديك مزرعة، ارسل ( بناء مزرعة ) 🌳\n√</b>")
    
    text = f"<b>⇜ مزرعة : {farm['name']} 🌳</b>\n\n"
    if not farm['crops']:
        text += "<b>• المزرعة خالية حالياً، ابدأ بالزراعة! 🌱</b>"
    else:
        text += "<b>• المحاصيل الحالية :</b>\n"
        now = int(time.time())
        for i, crop in enumerate(farm['crops'], 1):
            status = "جاهز للحصاد ✅" if now >= crop['harvest_at'] else f"باقي {max(0, (crop['harvest_at'] - now) // 60)} دقيقة ⏳"
            text += f"<b>{i}- {crop['type']} ({crop['count']}) -> {status}</b>\n"
    
    await message.reply_text(text)

# --- Soccer Club System ---

PLAYERS = {
    "ميسي": 10000000, "رونالدو": 10000000, "صلاح": 8000000,
    "نيمار": 7000000, "هالاند": 9000000, "مبابي": 9000000,
    "بنزيما": 6000000, "MODRIC": 5000000, "VINICIUS": 7000000
}

@app.on_message(filters.command(["انشاء نادي", "تأسيس نادي"], "") & filters.group, group=224)
async def create_club(client: Client, message: Message):
    user_id = message.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data:
        return await message.reply_text("<b>⇜ ليس لديك حساب بنكي 🏦\n√</b>")
    
    if await bank_clubs.find_one({"owner_id": user_id}):
        return await message.reply_text("<b>⇜ لديك نادي مسبقاً ⚽️\n√</b>")
    
    cost = 1000000
    if user_data['balance'] < cost:
        return await message.reply_text(f"<b>⇜ انشاء نادي يكلف {cost:,} جنيه، رصيدك لا يكفي 💸\n√</b>")
    
    club_name = message.text.split(None, 2)[2] if len(message.command) > 2 else f"نادي {message.from_user.first_name}"
    
    await bank_users.update_one({"_id": user_id}, {"$inc": {"balance": -cost}})
    await bank_clubs.insert_one({
        "owner_id": user_id,
        "name": club_name,
        "title": "لا يوجد",
        "energy": 100,
        "points": 0,
        "players": [],
        "last_match": 0,
        "created_at": int(time.time())
    })
    
    await message.reply_text(f"<b>⇜ مبروك! تم تأسيس ناديك بنجاح ⚽️🎉</b>\n\n<b>• الاسم : {club_name}</b>\n<b>• التكلفة : {cost:,} جنيه 💵</b>\n<b>• استعمل ( شراء لاعب [الاسم] ) لتقوية فريقك</b>")

@app.on_message(filters.command(["شراء لاعب"], "") & filters.group, group=225)
async def buy_player(client: Client, message: Message):
    user_id = message.from_user.id
    club = await bank_clubs.find_one({"owner_id": user_id})
    if not club:
        return await message.reply_text("<b>⇜ ليس لديك نادي، ارسل ( انشاء نادي ) ⚽️\n√</b>")
    
    if len(club.get("players", [])) >= 5:
        return await message.reply_text("<b>⇜ ناديك مكتمل (5/5 لاعبين)، بيع لاعب لتشتري غيره 🏟❌\n√</b>")
    
    if len(message.command) < 3:
        players_list = "\n".join([f"<b>- {name} : {price:,} جنيه</b>" for name, price in PLAYERS.items()])
        return await message.reply_text(f"<b>⇜ اللاعبين المتوفرين في السوق :</b>\n\n{players_list}")
    
    player_name = message.text.split(None, 2)[2].strip()
    if player_name not in PLAYERS:
        return await message.reply_text("<b>⇜ هذا اللاعب غير متوفر حالياً ❌</b>")
    
    cost = PLAYERS[player_name]
    user_data = await get_user_data(user_id)
    if user_data['balance'] < cost:
        return await message.reply_text(f"<b>⇜ رصيدك لا يكفي لشراء {player_name} 💸\n√</b>")
    
    # Check if already owned
    if any(p['name'] == player_name for p in club.get('players', [])):
        return await message.reply_text("<b>⇜ هدا اللاعب موجود في ناديك بالفعل 🏟✅</b>")

    new_player = {"name": player_name, "position": "لاعب", "energy": 50}
    await bank_users.update_one({"_id": user_id}, {"$inc": {"balance": -cost}})
    await bank_clubs.update_one({"owner_id": user_id}, {"$push": {"players": new_player}})
    
    await message.reply_text(f"<b>⇜ تم التعاقد مع {player_name} بنجاح! ⚽️✅\n• السعر : {cost:,} جنيه 💵\n• ناديك اصبح اقوى الان!</b>")

@app.on_message(filters.command(["ناديي"], "") & filters.group, group=226)
async def my_club(client: Client, message: Message):
    user_id = message.from_user.id
    club = await bank_clubs.find_one({"owner_id": user_id})
    if not club:
        return await message.reply_text("<b>⇜ ما عندك نادي اصلاً ⚽️\n⇜ ارسل ( انشاء نادي [الاسم] ) للبدء</b>")
        
    text = f"""
<b>⌯ تفاصيل ناديك ✨🏆</b>

<b>• الاسم : {club['name']}</b>
<b>• اللقب : {club.get('title', 'لا يوجد')}</b>
<b>• الطاقة : {club.get('energy', 100)} ⚡️</b>
<b>• النقاط : {club.get('points', 0)} 🎖</b>
<b>• اللاعبين ({len(club.get('players', []))}/5) :</b>
    """
    for i, p in enumerate(club.get('players', []), 1):
        text += f"\n<b>{i}- {p['name']} ({p['position']}) - {p['energy']}⚡️</b>"
        
    text += f"\n\n<b>← لتدريب النادي ارسل ( تدريب )</b>"
    text += f"\n<b>← لمباراة ودية ارسل ( مباراة ودية )</b>"
    text += f"\n<b>← لتغيير اللقب (25k) ارسل ( تغيير لقب [اللقب] )</b>"
    text += f"\n<b>← لبيع لاعب ارسل ( بيع لاعب [الاسم] )</b>"
    
    await message.reply_text(text)

@app.on_message(filters.command(["مباراة ودية", "مباره ودية"], "") & filters.group, group=227)
async def friendly_match(client: Client, message: Message):
    user_id = message.from_user.id
    club = await bank_clubs.find_one({"owner_id": user_id})
    if not club: return
    
    now = int(time.time())
    if now - club.get("last_match", 0) < 1200: # 20 min
        return await message.reply_text("<b>⇜ لاعبينك يحتاجون وقت للراحة بعد المباراة ⏳⚽️\n√</b>")
        
    bot_teams = ["ريال مدريد", "مانشستر سيتي", "الاهلي المصري", "الهلال السعودي", "بايرن ميونخ"]
    bot_team = random.choice(bot_teams)
    
    # Win calculation based on energy
    user_power = club.get('energy', 100) + sum(p.get('energy', 0) for p in club.get('players', []))
    bot_power = random.randint(100, 300)
    
    await bank_clubs.update_one({"owner_id": user_id}, {"$set": {"last_match": now}})
    
    if user_power > bot_power:
        await bank_clubs.update_one({"owner_id": user_id}, {"$inc": {"energy": 5, "points": 1}})
        text = f"<b>⇜ فوز مستحق! 🏆⚽️</b>\n\n<b>• ناديك : {club['name']}</b>\n<b>• الخصم : {bot_team}</b>\n<b>• النتيجة : {random.randint(2, 5)} - {random.randint(0, 1)}</b>\n<b>• المكافأة : +5 طاقة و +1 نقطة</b>"
    else:
        await bank_clubs.update_one({"owner_id": user_id}, {"$inc": {"energy": -2}})
        text = f"<b>⇜ هزيمة قوية! 🛡⚽️</b>\n\n<b>• ناديك : {club['name']}</b>\n<b>• الخصم : {bot_team}</b>\n<b>• النتيجة : {random.randint(0, 1)} - {random.randint(2, 4)}</b>\n<b>• الخسارة : -2 طاقة ناديك</b>"
        
    await message.reply_text(text)

@app.on_message(filters.command(["تغيير لقب", "تغيير لقب النادي"], "") & filters.group, group=228)
async def change_club_title(client: Client, message: Message):
    user_id = message.from_user.id
    if len(message.command) < 3:
        return await message.reply_text("<b>⇜ ارسل اللقب الجديد مع الامر ✨\nمثال: ( تغيير لقب الملوك )</b>")
        
    user_data = await get_user_data(user_id)
    if not user_data or user_data['balance'] < 25000:
        return await message.reply_text("<b>⇜ تغيير اللقب يكلف 25,000 جنيه 💸\n√</b>")
        
    new_title = message.text.split(None, 2)[2]
    await bank_users.update_one({"_id": user_id}, {"$inc": {"balance": -25000}})
    await bank_clubs.update_one({"owner_id": user_id}, {"$set": {"title": new_title}})
    
    await message.reply_text(f"<b>⇜ مبروك تم تغيير لقب ناديك الى : {new_title} 🏆✨</b>")

@app.on_message(filters.command(["بيع لاعب"], "") & filters.group, group=229)
async def sell_player_soccer(client: Client, message: Message):
    user_id = message.from_user.id
    if len(message.command) < 3:
        return await message.reply_text("<b>⇜ ارسل اسم اللاعب لبيعه بنصف السعر 💸\nمثال: ( بيع لاعب ميسي )</b>")
        
    player_name = message.text.split(None, 2)[2].strip()
    club = await bank_clubs.find_one({"owner_id": user_id})
    if not club: return
    
    players = club.get('players', [])
    player_found = next((p for p in players if p['name'] == player_name), None)
            
    if not player_found:
        return await message.reply_text("<b>⇜ هذا اللاعب ليس في ناديك ❌</b>")
        
    orig_price = PLAYERS.get(player_name, 5000000)
    sell_price = int(orig_price * 0.5)
    
    await bank_clubs.update_one({"owner_id": user_id}, {"$pull": {"players": {"name": player_name}}})
    await bank_users.update_one({"_id": user_id}, {"$inc": {"balance": sell_price}})
    
    await message.reply_text(f"<b>⇜ تم بيع اللاعب {player_name} بنجاح! ✅💰\n• القيمة المستردة: {sell_price:,} جنيه 💵</b>")

@app.on_message(filters.command(["تغيير اسم النادي", "تسمية النادي"], "") & filters.group, group=230)
async def change_club_name(client: Client, message: Message):
    user_id = message.from_user.id
    if len(message.command) < 3:
        return await message.reply_text("<b>⇜ ارسل اسم النادي الجديد يمنجم ⚽️📝\n√</b>")
    
    new_name = message.text.split(None, 2)[2]
    res = await bank_clubs.update_one({"owner_id": user_id}, {"$set": {"name": new_name}})
    
    if res.modified_count == 0:
        return await message.reply_text("<b>⇜ ليس لديك نادي لتغيير اسمه 🏟⚠️\n√</b>")
    
    await message.reply_text(f"<b>⇜ تم تغيير اسم ناديك بنجاح إلى : {new_name} ✨⚽️</b>")

# --- Company System ---

@app.on_message(filters.command(["انشاء شركة", "تأسيس شركة"], "") & filters.group, group=231)
async def create_company(client: Client, message: Message):
    user_id = message.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data:
        return await message.reply_text("<b>⇜ ليس لديك حساب بنكي 🏦\n√</b>")
    
    if await bank_companies.find_one({"owner_id": user_id}):
        return await message.reply_text("<b>⇜ لديك شركة مسبقاً 🏢\n√</b>")
    
    cost = 5000000 # 5 Million
    if user_data['balance'] < cost:
        return await message.reply_text(f"<b>⇜ تأسيس الشركة يكلف {cost:,} جنيه 💸\n√</b>")
    
    comp_name = message.text.split(None, 2)[2] if len(message.command) > 2 else f"شركة {message.from_user.first_name}"
    
    await bank_users.update_one({"_id": user_id}, {"$inc": {"balance": -cost}})
    await bank_companies.insert_one({
        "owner_id": user_id,
        "name": comp_name,
        "level": 1,
        "employees": 5,
        "daily_profit": 100000,
        "last_collect": 0
    })
    
    await message.reply_text(f"<b>⇜ مبروك! تم تأسيس شركتك بنجاح 🏢✨</b>\n\n<b>• الاسم : {comp_name}</b>\n<b>• التكلفة : {cost:,} جنيه 💵</b>\n<b>• ارباحك اليومية ستبدأ من 100,000!</b>")

@app.on_message(filters.command(["شركتي"], "") & filters.group, group=232)
async def my_company(client: Client, message: Message):
    user_id = message.from_user.id
    comp = await bank_companies.find_one({"owner_id": user_id})
    if not comp:
        return await message.reply_text("<b>⇜ ليس لديك شركة حالياً 🏢\n√</b>")
    
    text = f"<b>⇜ شركة : {comp['name']} 🏢✨</b>\n\n"
    text += f"<b>• المستوى : {comp['level']} 📈</b>\n"
    text += f"<b>• عدد الموظفين : {comp['employees']} 👥</b>\n"
    text += f"<b>• الربح اليومي : {comp['daily_profit']:,} جنيه 💵</b>\n"
    
    now = int(time.time())
    if now - comp['last_collect'] >= 86400:
        text += "\n<b>• الارباح جاهزة للاستلام! ارسل ( استلام ارباح ) 💰</b>"
    else:
        remaining = 86400 - (now - comp['last_collect'])
        text += f"\n<b>• استلام الارباح القادم بعد : {remaining // 3600} ساعة ⏳</b>"
    
    await message.reply_text(text)

@app.on_message(filters.command(["استلام ارباح", "سحب ارباح"], "") & filters.group, group=233)
async def collect_company_profit(client: Client, message: Message):
    user_id = message.from_user.id
    comp = await bank_companies.find_one({"owner_id": user_id})
    if not comp: return
    
    now = int(time.time())
    if now - comp['last_collect'] < 86400:
        remaining = 86400 - (now - comp['last_collect'])
        return await message.reply_text(f"<b>⇜ الارباح لم تجهز بعد، استنى {remaining // 3600} ساعة ⏳\n√</b>")
    
    profit = comp['daily_profit']
    await bank_users.update_one({"_id": user_id}, {"$inc": {"balance": profit}})
    await bank_companies.update_one({"owner_id": user_id}, {"$set": {"last_collect": now}})
    
    await message.reply_text(f"<b>⇜ تم استلام ارباح الشركة بنجاح! 💰✨</b>\n<b>• المبلغ : {profit:,} جنيه 💵</b>")

@app.on_message(filters.command(["تطوير شركة"], "") & filters.group, group=234)
async def upgrade_company(client: Client, message: Message):
    user_id = message.from_user.id
    comp = await bank_companies.find_one({"owner_id": user_id})
    if not comp: return
    
    upgrade_cost = comp['level'] * 2000000
    user_data = await get_user_data(user_id)
    
    if user_data['balance'] < upgrade_cost:
        return await message.reply_text(f"<b>⇜ تطوير الشركة للمستوى التالي يحتاج {upgrade_cost:,} جنيه 💸\n√</b>")
    
    new_profit = comp['daily_profit'] + 500000
    await bank_users.update_one({"_id": user_id}, {"$inc": {"balance": -upgrade_cost}})
    await bank_companies.update_one(
        {"owner_id": user_id}, 
        {"$inc": {"level": 1, "employees": 5}, "$set": {"daily_profit": new_profit}}
    )
    
    await message.reply_text(f"<b>⇜ تم تطوير الشركة للمستوى {comp['level'] + 1}! 🏢📈</b>\n<b>• الربح اليومي الجديد : {new_profit:,} جنيه 💵</b>")


# --- Admin Commands ---

SUDO_USERS = [7834878009] # Example Sudo ID, usually should be from config

@app.on_message(filters.command(["اضف فلوس", "رفع رصيد"], "") & filters.group, group=235)
async def add_money_admin(client: Client, message: Message):
    if message.from_user.id not in SUDO_USERS: return
    
    if not message.reply_to_message:
        return await message.reply_text("<b>⇜ ارسل الامر بالرد على المستخدم ⚠️\n√</b>")
    
    amount = None
    if len(message.command) >= 3:
        try: amount = int(message.command[2])
        except: pass
    
    if amount is None:
        ask = await zom_ask(client, message, "<b>⇜ أرسل المبلغ المراد إضافته للمستخدم 💰✨\n√</b>")
        if not ask: return
        try: amount = int(ask.text.replace(",", ""))
        except: return await message.reply_text("<b>⇜ يجب إرسال مبلغ صالح ❌</b>")
    
    target_id = message.reply_to_message.from_user.id
    target_data = await get_user_data(target_id)
    if not target_data:
        return await message.reply_text("<b>⇜ المستخدم ليس لديه حساب بنكي 🏦\n√</b>")
    
    await bank_users.update_one({"_id": target_id}, {"$inc": {"balance": amount}})
    await message.reply_text(f"<b>⇜ تم اضافة {amount:,} جنيه لرصيد {message.reply_to_message.from_user.first_name} ✅</b>")

@app.on_message(filters.command(["مسح حساب"], "") & filters.group, group=236)
async def delete_account_admin(client: Client, message: Message):
    if message.from_user.id not in SUDO_USERS: return
    
    if not message.reply_to_message:
        return await message.reply_text("<b>⇜ ارسل الامر بالرد على المستخدم ⚠️\n√</b>")
    
    target_id = message.reply_to_message.from_user.id
    await bank_users.delete_one({"_id": target_id})
    await bank_farms.delete_one({"owner_id": target_id})
    await bank_clubs.delete_one({"owner_id": target_id})
    await bank_companies.delete_one({"owner_id": target_id})
    
    await message.reply_text(f"<b>⇜ تم مسح جميع بيانات الحساب البنكي لـ {message.reply_to_message.from_user.first_name} 🗑✅</b>")

@app.on_message(filters.command(["صيانة البنك"], "") & filters.group, group=237)
async def maintenance_bank(client: Client, message: Message):
    if message.from_user.id not in SUDO_USERS: return
    
    count = 0
    async for user in bank_users.find({"account_number": {"$exists": False}}):
        while True:
            acc_num = random.randint(111111, 999999)
            if not await bank_users.find_one({"account_number": acc_num}):
                break
        await bank_users.update_one({"_id": user["_id"]}, {"$set": {"account_number": acc_num, "career_level": user.get("career_level", 1)}})
        count += 1
        
    await message.reply_text(f"<b>⇜ تم تحديث {count} حساب وإضافة أرقام حسابات لهم 🛠✅</b>")

@app.on_message(filters.command(["تصفير البنك"], "") & filters.group, group=249)
async def reset_bank_command(client: Client, message: Message):
    if message.from_user.id not in SUDO_USERS: return
    
    ask = await zom_ask(client, message, "<b>⇜ هل أنت متأكد من تصفير البنك بالكامل؟ ⚠️🏦\n• سيتم مسح كافة الحسابات والممتلكات نهائياً!\nأرسل ( نعم ) للتأكيد.</b>")
    if not ask or ask.text != "نعم":
        return await message.reply_text("<b>⇜ تم إلغاء عملية التصفير ❌🏦</b>")
    
    # Wipe everything
    await bank_users.delete_many({})
    await bank_farms.delete_many({})
    await bank_clubs.delete_many({})
    await bank_companies.delete_many({})
    await bank_coupons.delete_many({})
    
    await message.reply_text("<b>⇜ تم تصفير البنك بنجاح 🧼🏦\n• جميع البيانات تم حذفها.</b>")


# --- Betting & Luck games ---

@app.on_message(filters.regex(r"^(حظ|مضاربه|استثمار)( \d+)?$") & filters.group, group=238)
async def betting_games(client: Client, message: Message):
    user_id = message.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data: return
    
    game_type = message.matches[0].group(1)
    amount_str = message.matches[0].group(2)
    
    if amount_str:
        try: amount = int(amount_str.strip())
        except: amount = None
    else:
        amount = None
        
    if amount is None:
        ask = await zom_ask(client, message, f"<b>⇜ أرسل مبلغ الرهان لـ {game_type} 🎲💰\n√</b>")
        if not ask: return
        try: amount = int(ask.text.replace(",", ""))
        except: return await message.reply_text("<b>⇜ يجب إرسال مبلغ صالح ❌</b>")
    
    if amount < 100:
        return await message.reply_text("<b>⇜ الحد الادنى للرهان 100 جنيه 💸\n√</b>")
    
    if user_data['balance'] < amount:
        return await message.reply_text("<b>⇜ رصيدك لا يكفي 💸\n√</b>")
        
    # Success chances (adjust as needed)
    is_win = random.choice([True, False])
    
    if game_type == "حظ":
        if is_win:
            new_balance = user_data['balance'] + amount
            text = f"<b>⇜ مبروك! فزت بـ {amount:,} جنيه 🎉✨</b>"
        else:
            new_balance = user_data['balance'] - amount
            text = f"<b>⇜ خسرت حظك اليوم! خصمنا منك {amount:,} جنيه 😬💔</b>"
            
    elif game_type == "مضاربه":
        percent = random.randint(1, 90)
        win_amount = int(amount * (percent / 100))
        if is_win:
            new_balance = user_data['balance'] + win_amount
            text = f"<b>⇜ مضاربة ناجحة! 📈\n• نسبة الربح : {percent}%\n• مبلغ الربح : {win_amount:,} جنيه 💵</b>"
        else:
            new_balance = user_data['balance'] - win_amount
            text = f"<b>⇜ مضاربة خاسرة! 📉\n• نسبة الخسارة : {percent}%\n• مبلغ الخسارة : {win_amount:,} جنيه 💵</b>"
            
    elif game_type == "استثمار":
        # Usually biased towards profit but small
        percent = random.randint(5, 20)
        profit = int(amount * (percent / 100))
        new_balance = user_data['balance'] + profit
        text = f"<b>⇜ استثمار رابح! 💹✨\n• الفائدة : {percent}%\n• الربح : {profit:,} جنيه 💵</b>"

    await bank_users.update_one({"_id": user_id}, {"$set": {"balance": new_balance}})
    await message.reply_text(f"{text}\n<b>• رصيدك الان : {new_balance:,} جنيه 💵</b>")
    
    # Update Quest
    if game_type == "حظ":
        qres = await update_quest_progress(user_id, "bet")
        if qres:
            if qres["done"]:
                await message.reply_text(f"<b>⇜ كفو! خلصت مهمة الحظ اليومية وأخذت مكافأة إضافية 🎉💰</b>")
            else:
                 await message.reply_text(f"<b>⇜ تقدم المهمة اليومية : ( {qres['current']}/{qres['target']} ) ⏳</b>")

@app.on_message(filters.command(["توب", "التوب"], "") & filters.group, group=239)
async def show_top(client: Client, message: Message):
    if len(message.command) < 2:
        text = "<b>⇜ قوائم التوب المتاحة :</b>\n\n"
        text += "<b>- <code>توب الفلوس</code> 💰</b>\n"
        text += "<b>- <code>توب الزرف</code> 😈</b>\n"
        text += "<b>- <code>توب الشركات</code> 🏢</b>\n"
        return await message.reply_text(text)
    
    sub = message.command[1]
    emoji_ranks = {1: "🥇", 2: "🥈", 3: "🥉"}
    
    if sub == "الفلوس":
        top_list = await bank_users.find().sort("balance", -1).limit(10).to_list(10)
        title = "أغنى 10 مستخدمين 💰"
        items = []
        for i, u in enumerate(top_list):
            rank_icon = emoji_ranks.get(i+1, f"{i+1}-")
            items.append(f"{rank_icon} {u.get('_id')} -> {u.get('balance', 0):,}💵")
            
    elif sub == "الزرف":
        top_list = await bank_users.find().sort("stats.robbed", -1).limit(10).to_list(10)
        title = "أكبر 10 حرامية 😈"
        items = []
        for i, u in enumerate(top_list):
            rank_icon = emoji_ranks.get(i+1, f"{i+1}-")
            items.append(f"{rank_icon} {u.get('_id')} -> {u.get('stats', {}).get('robbed', 0)} زرفة")
            
    elif sub == "الشركات":
        top_list = await bank_companies.find().sort("level", -1).limit(10).to_list(10)
        title = "أقوى 10 شركات 🏢"
        items = []
        for i, u in enumerate(top_list):
            rank_icon = emoji_ranks.get(i+1, f"{i+1}-")
            items.append(f"{rank_icon} {u.get('name')} -> مستوى {u.get('level')}")
            
    elif sub == "المزارع":
        top_list = await bank_farms.find().sort("level", -1).limit(10).to_list(10)
        title = "أكبر 10 مزارع 🌳"
        items = []
        for i, u in enumerate(top_list):
            rank_icon = emoji_ranks.get(i+1, f"{i+1}-")
            items.append(f"{rank_icon} {u.get('name')} -> مستوى {u.get('level')}")
    else:
        return
        
    res = f"<b>⇜ {title} :</b>\n\n" + "\n".join(items)
    await message.reply_text(res)

# --- Mini Games & Medals ---

@app.on_message(filters.command(["كنز"], "") & filters.group, group=240)
async def treasure_game(client: Client, message: Message):
    user_id = message.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data: return
    
    now = int(time.time())
    last_kenz = user_data.get("cooldowns", {}).get("kenz", 0)
    if now - last_kenz < 3600: # 1 hour
        return await message.reply_text("<b>⇜ ما فيه كنوز حالياً، جرب بعد ساعة 🏴‍☠️🗝\n√</b>")
        
    luck = random.randint(1, 100)
    if luck <= 30: # 30% Success
        amount = random.randint(5000, 25000)
        await bank_users.update_one({"_id": user_id}, {"$inc": {"balance": amount}, "$set": {"cooldowns.kenz": now}})
        text = f"<b>⇜ كفو لقيت كنز مخفي! 🏴‍☠️💎</b>\n\n<b>• القيمة : {amount:,} جنيه 💵</b>\n<b>• الحاله : تمت الاضافة لفلوسك</b>"
    else:
        await bank_users.update_one({"_id": user_id}, {"$set": {"cooldowns.kenz": now}})
        text = "<b>⇜ طلعت الرحلة وما لقيت غير الرمل والملح 🏜🐫\n• حظ اوفر المرة الجاية</b>"
        
    await message.reply_text(text)

@app.on_message(filters.command(["تبرع"], "") & filters.group, group=241)
async def donate_money(client: Client, message: Message):
    user_id = message.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data: return
    
    amount = None
    if len(message.command) >= 2:
        try: amount = int(message.command[1].replace(",", ""))
        except: pass

    if amount is None:
        ask = await zom_ask(client, message, "<b>⇜ أرسل المبلغ الذي تود التبرع به لعمل الخير ❤️💸\n√</b>")
        if not ask: return
        try: amount = int(ask.text.replace(",", ""))
        except: return await message.reply_text("<b>⇜ يجب إرسال مبلغ صالح ❌</b>")
        
    if user_data['balance'] < amount:
        return await message.reply_text("<b>⇜ رصيدك لا يكفي لهذا التبرع الكريم ⚠️</b>")
        
    # Find the poorest user (lowest balance)
    poorest = await bank_users.find().sort("balance", 1).limit(1).to_list(1)
    if not poorest: return
    
    target_id = poorest[0]["_id"]
    await bank_users.update_one({"_id": user_id}, {"$inc": {"balance": -amount}})
    await bank_users.update_one({"_id": target_id}, {"$inc": {"balance": amount}})
    
    # Update Quest
    qres = await update_quest_progress(user_id, "donate")
    if qres:
        if qres["done"]:
             await message.reply_text(f"<b>⇜ كفو! خلصت مهمة التبرع اليومية وأخذت مكافأة إضافية 🎉💰</b>")
        else:
             await message.reply_text(f"<b>⇜ تقدم المهمة اليومية : ( {qres['current']}/{qres['target']} ) ⏳</b>")

    await message.reply_text(f"<b>⇜ تم التبرع بمبلغ {amount:,} جنيه بنجاح! ❤️✨\n• شكراً لك على عمل الخير هذا</b>")

@app.on_message(filters.command(["ميدالياتي", "ميداليات"], "") & filters.group, group=242)
async def my_medals(client: Client, message: Message):
    user_id = message.from_user.id
    user_data = await get_user_data(user_id)
    if not user_data: return
    
    medals = []
    if user_data.get('balance', 0) > 1000000: medals.append("💰 مليونير البنك")
    if user_data.get('stats', {}).get('robbed', 0) > 50: medals.append("😈 حرامي محترف")
    if user_data.get('stats', {}).get('attacks_won', 0) > 20: medals.append("⚔️ قائد جيوش")
    
    if not medals:
        return await message.reply_text("<b>⇜ ما عندك اي ميداليات حالياً، اجتهد اكثر! 🎖📉\n√</b>")
        
    text = f"<b>⌯ ميدالياتك في بنك قيصر 🎖✨</b>\n\n" + "\n".join([f"<b>- {m}</b>" for m in medals])
    await message.reply_text(text)

@app.on_message(filters.command(["صنع كوبون"], "") & filters.group, group=243)
async def create_coupon(client: Client, message: Message):
    if message.from_user.id not in SUDO_USERS: return
    
    # Step 1: Code
    code = None
    if len(message.command) >= 2:
        code = message.command[1]
    
    if not code:
        ask_code = await zom_ask(client, message, "<b>⇜ أرسل كود الكوبون الذي تود إنشاؤه 🎫✨\n√</b>")
        if not ask_code: return
        code = ask_code.text.strip()
        
    # Step 2: Amount
    ask_amt = await zom_ask(client, message, f"<b>⇜ الكود : {code}\n• أرسل الآن مبلغ الكوبون للشخص الواحد 💸🏦\n√</b>")
    if not ask_amt: return
    try: amount = int(ask_amt.text.replace(",", ""))
    except: return await message.reply_text("<b>⇜ يجب إرسال مبلغ صالح ❌</b>")
    
    # Step 3: Max Users
    ask_max = await zom_ask(client, message, "<b>⇜ أرسل الحد الأقصى لعدد المستخدمين (مثلاً: 10) 👥🏷\n√</b>")
    if not ask_max: return
    try: max_claims = int(ask_max.text)
    except: return await message.reply_text("<b>⇜ يجب إرسال رقم صالح ❌</b>")
    
    # Step 4: Expiry (Minutes)
    ask_time = await zom_ask(client, message, "<b>⇜ أرسل مدة صلاحية الكوبون بالدقائق (مثلاً: 60) ⏳⏲\n√</b>")
    if not ask_time: return
    try: minutes = int(ask_time.text)
    except: return await message.reply_text("<b>⇜ يجب إرسال رقم صالح ❌</b>")
    
    expires_at = int(time.time()) + (minutes * 60)
    
    coupon_data = {
        "_id": code,
        "amount": amount,
        "max_claims": max_claims,
        "claims": [],
        "expires_at": expires_at
    }
    
    await bank_coupons.update_one({"_id": code}, {"$set": coupon_data}, upsert=True)
    
    text = f"""
<b>⇜ تم انشاء الكوبون الخارق بنجاح! 🎟🔥</b>

<b>• الكود : <code>{code}</code></b>
<b>• المبلغ : {amount:,} جنيه 💵</b>
<b>• عدد الاشخاص : {max_claims:,} مستخدم 👥</b>
<b>• ينتهي بعد : {minutes} دقيقة ⏳</b>

<b>⇜ ارسل الكود في القروب الان! √</b>
    """
    await message.reply_text(text)

active_chats = set() # To store group IDs for broadcasting
market_target_time = {"hour": -1, "minute": -1}

async def market_announcer(client: Client):
    while True:
        try:
            now_dt = datetime.now()
            today = now_dt.strftime("%Y-%m-%d")
            now_ts = int(time.time())
            
            # Reset target time for new day
            if market_status["last_open_date"] != today and not market_status["is_open"]:
                if market_target_time["hour"] == -1:
                    market_target_time["hour"] = random.randint(10, 22)
                    market_target_time["minute"] = random.randint(0, 59)
                
                # Check if it's time to open
                if now_dt.hour == market_target_time["hour"] and now_dt.minute == market_target_time["minute"]:
                    market_status["is_open"] = True
                    market_status["open_until"] = now_ts + 1800 # 30 mins
                    market_status["last_open_date"] = today
                    market_target_time["hour"] = -1 # Reset for tomorrow
                    
                    announcement = "<b>⇜ وصول المهربين! 🌑🕶\n• السوق السوداء مفتوح الآن لمدة 30 دقيقة.\n√ استعمل أمر ( السوق ) للمتاجرة بالسر.</b>"
                    for chat_id in list(active_chats):
                        try:
                            await client.send_message(chat_id, announcement)
                            await asyncio.sleep(0.5)
                        except: pass
            
            # Handle Closing
            if market_status["is_open"] and now_ts > market_status["open_until"]:
                market_status["is_open"] = False
                announcement = "<b>⇜ رحل المهربون.. 🌑🏃‍♂️\n• أُغلق السوق السوداء وسيعود في وقت عشوائي غداً.</b>"
                for chat_id in list(active_chats):
                    try:
                        await client.send_message(chat_id, announcement)
                        await asyncio.sleep(0.5)
                    except: pass
                    
        except Exception as e:
            print(f"Market loop error: {e}")
            
        await asyncio.sleep(60) # Only check every minute to save resources

# --- Bank Heist ( سطو مسلح ) ---

@app.on_message(filters.command(["سطو مسلح", "سطو"], "") & filters.group, group=246)
async def start_heist(client: Client, message: Message):
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    if not await is_bank_member(user_id):
        return await message.reply_text("<b>⇜ لازم تفتح حساب بنكي عشان تشارك في السطو! 🏦</b>")
        
    if chat_id in active_heists and active_heists[chat_id]["is_active"]:
        return await message.reply_text("<b>⇜ فيه عملية سطو ماشية حالياً في القروب! جرب تنضم لها 🔫💸</b>")
        
    # Initialize Heist
    active_heists[chat_id] = {
        "members": {user_id},
        "start_time": int(time.time()),
        "is_active": True
    }
    
    text = f"""
<b>⇜ تم البدء في التخطيط لعملية سطو مسلح! 🕵️‍♂️⚔️</b>

<b>• القائد : {message.from_user.first_name}</b>
<b>• الوقت المتبقي للانطلاق : 60 ثانية ⏳</b>
<b>• عدد المشاركين حالياً : 1 شخص 👤</b>

<b>⇜ اضغط على الزر تحت للانضمام للعصابة! 👀💸</b>
    """
    
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("انضمام للعصابة 🔫", callback_data="join_heist", style=ButtonStyle.PRIMARY)
    ]])
    
    heist_msg = await message.reply_text(text, reply_markup=keyboard)
    
    # Wait 60 seconds for recruitment
    await asyncio.sleep(60)
    await resolve_heist(client, chat_id, heist_msg)

@app.on_callback_query(filters.regex("^join_heist$"))
async def join_heist_callback(client: Client, callback_query):
    chat_id = callback_query.message.chat.id
    user_id = callback_query.from_user.id
    
    if not await is_bank_member(user_id):
        return await callback_query.answer("افتح حساب بنكي اولاً!", show_alert=True)
        
    if chat_id not in active_heists or not active_heists[chat_id]["is_active"]:
        return await callback_query.answer("العملية انتهت او غير موجودة!", show_alert=True)
        
    if user_id in active_heists[chat_id]["members"]:
        return await callback_query.answer("انت مسجل في العصابة فعلاً يا وحش! 😎", show_alert=True)
        
    active_heists[chat_id]["members"].add(user_id)
    
    # Update message with new count
    count = len(active_heists[chat_id]["members"])
    text = callback_query.message.text
    # Edit the line with participant count
    import re
    new_text = re.sub(r"عدد المشاركين حالياً : \d+ شخص", f"عدد المشاركين حالياً : {count} شخص", text)
    
    try:
        await callback_query.edit_message_text(new_text, reply_markup=callback_query.message.reply_markup)
    except: pass
    
    await callback_query.answer("✅ تم انضمامك للعصابة بنجاح! جهز سلاحك ⚔️")

async def resolve_heist(client: Client, chat_id: int, heist_msg: Message):
    if chat_id not in active_heists: return
    
    heist = active_heists[chat_id]
    heist["is_active"] = False
    members = list(heist["members"])
    num_members = len(members)
    
    if num_members < 2:
        await heist_msg.edit_text("<b>⇜ تم الغاء العملية لعدم وجود عدد كافي من المشاركين (اقل من 2) 🏜🐫</b>")
        del active_heists[chat_id]
        return

    # Success chance: base 30% + 5% per extra member (max 80%)
    success_chance = min(30 + (num_members - 1) * 5, 80)
    is_success = random.randint(1, 100) <= success_chance
    
    if is_success:
        # Jackbox: 50k - 200k + bonus based on members
        base_jackpot = random.randint(50000, 200000)
        member_bonus = num_members * 10000 # 10k per member bonus
        total_jackpot = base_jackpot + member_bonus
        share = total_jackpot // num_members
        
        for m_id in members:
            await bank_users.update_one({"_id": m_id}, {"$inc": {"balance": share}})
            
        text = f"""
<b>⇜ نجااااح! تم السطو على البنك بنجاح 🏦💰🏆</b>

<b>• الجائزة الاجمالية : {total_jackpot:,} جنيه</b>
<b>• نصيب الفرد الواحد : {share:,} جنيه ✅</b>
<b>• عدد الابطال : {num_members} شخص 👥</b>

<b>⇜ تم توزيع الاموال على حساباتكم بنجاح! 🎉✨</b>
        """
        await heist_msg.edit_text(text)
    else:
        # Failed! Fine and Jail (simulated as loss of money for now + cooldown)
        fine = random.randint(5000, 15000)
        for m_id in members:
            await bank_users.update_one({"_id": m_id}, {"$inc": {"balance": -fine}})
            
        text = f"""
<b>⇜ فشل فشل! الشرطة حاصرت المكان وقبضت عليكم 🚔👮‍♂️🚨</b>

<b>• النيابة قررت غرامة : {fine:,} جنيه لكل فرد</b>
<b>• عدد المسجونين : {num_members} شخص ⛓</b>

<b>⇜ حظ اوفر العبوها صح المرة الجاية! 😬💔</b>
        """
        await heist_msg.edit_text(text)
        
    del active_heists[chat_id]

@app.on_message(filters.command(["كوبون"], "") & filters.group, group=244)
async def claim_coupon(client: Client, message: Message):
    user_id = message.from_user.id
    if not await is_bank_member(user_id): return
    
    if len(message.command) < 2:
        # Prompt for code if missing
        ask = await zom_ask(client, message, "<b>⇜ أرسل كود الكوبون للاستخدام 🎟✨\n√</b>")
        if not ask: return
        code = ask.text.strip()
    else:
        code = message.command[1]
    
    coupon = await bank_coupons.find_one({"_id": code})
    if not coupon:
        return await message.reply_text("<b>⇜ هذا الكوبون غير موجود أو انتهت صلاحيته ❌</b>")
        
    now = int(time.time())
    if now > coupon.get("expires_at", 0):
        await bank_coupons.delete_one({"_id": code})
        return await message.reply_text("<b>⇜ عذراً، هذا الكوبون انتهت صلاحيته ⏳❌</b>")
        
    if user_id in coupon.get("claims", []):
        return await message.reply_text("<b>⇜ لقد استخدمت هذا الكوبون مسبقاً يمنجم 🎰⚠️</b>")
        
    if len(coupon.get("claims", [])) >= coupon.get("max_claims", 0):
        await bank_coupons.delete_one({"_id": code})
        return await message.reply_text("<b>⇜ انتهى عدد استخدامات هذا الكوبون 👥👤❌</b>")
        
    amount = coupon["amount"]
    await bank_users.update_one({"_id": user_id}, {"$inc": {"balance": amount}})
    await bank_coupons.update_one({"_id": code}, {"$push": {"claims": user_id}})
    
    await message.reply_text(f"<b>⇜ مبروك! حصلت على {amount:,} جنيه من الكوبون 🎟✨\n• تبقى {coupon['max_claims'] - len(coupon['claims']) - 1} استخدام فقط!</b>")

@app.on_message(filters.command(["مهمتي", "مهماتي", "المهمات"], "") & filters.group, group=247)
async def show_my_quest(client: Client, message: Message):
    user_id = message.from_user.id
    quest = await get_daily_quest(user_id)
    if not quest: return
    
    status = "✅ تم الإكمال" if quest["is_claimed"] else "⏳ قيد التنفيذ"
    progress = f"{quest['current']}/{quest['target']}"
    
    text = f"""
<b>⇜ مهمتك اليومية في البنك 📜✨</b>

<b>• المهمة : {quest['title']}</b>
<b>• التقدم : ( {progress} ) {status}</b>
<b>• المكافأة : {quest['reward']:,} جنيه 💰</b>

<b>⇜ خلص المهمة عشان تاخد الجائزة تلقائياً! √</b>
    """
    await message.reply_text(text)

# --- Black Market ( السوق السوداء ) ---

BLACK_MARKET_ITEMS = {
    "mask": {
        "name": "قناع الاختفاء 🎭",
        "price": 50000,
        "skill": "يمنع كشف هويتك عند اتصال الضحية بالشرطة. يُستهلك بعد الاستخدام."
    },
    "lockpick": {
        "name": "اداة الكسر 🔑",
        "price": 30000,
        "skill": "يرفع نسبة نجاح الزرف من 40% إلى 70%. تنكسر الأداة بعد الاستخدام."
    },
    "pardon": {
        "name": "عفو ملكي 📜",
        "price": 100000,
        "skill": "يمسح وقت السجن (الكول داون) والتبليغات فوراً بمجرد الشراء."
    },
    "cloak": {
        "name": "عباءة الضجيج 🧥",
        "price": 150000,
        "skill": "تمنع أي مستخدم آخر من تفتيش حسابك لمدة 24 ساعة."
    }
}

async def market_announcer(client: Client):
    while True:
        try:
            now = int(time.time())
            today = datetime.now().strftime("%Y-%m-%d")
            
            # Decide opening time if new day
            if market_status["last_open_date"] != today and not market_status["is_open"]:
                # Open once a day at a random hour (between 10 AM and 11 PM)
                target_hour = random.randint(10, 22)
                target_minute = random.randint(0, 59)
                
                now_dt = datetime.now()
                if now_dt.hour == target_hour and now_dt.minute == target_minute:
                    market_status["is_open"] = True
                    market_status["open_until"] = now + 1800 # 30 mins
                    market_status["last_open_date"] = today
                    
                    # Announce to all active chats
                    announcement = "<b>⇜ وصول المهربين! 🌑🕶\n• السوق السوداء مفتوح الآن لمدة 30 دقيقة.\n√ استعمل أمر ( السوق ) للمتاجرة بالسر.</b>"
                    for chat_id in list(active_chats):
                        try:
                            await client.send_message(chat_id, announcement)
                            await asyncio.sleep(0.5)
                        except: pass
            
            # Handle Closing
            if market_status["is_open"] and now > market_status["open_until"]:
                market_status["is_open"] = False
                announcement = "<b>⇜ رحل المهربون.. 🌑🏃‍♂️\n• أُغلق السوق السوداء وسيعود في وقت عشوائي غداً.</b>"
                for chat_id in list(active_chats):
                    try:
                        await client.send_message(chat_id, announcement)
                        await asyncio.sleep(0.5)
                    except: pass
                    
        except Exception as e:
            print(f"Market loop error: {e}")
            
        await asyncio.sleep(60) # Check every minute

@app.on_message(filters.command(["السوق السوداء", "السوق"], "") & filters.group, group=248)
async def black_market_main(client: Client, message: Message):
    active_chats.add(message.chat.id)
    
    # Check if open
    now = int(time.time())
    is_open = market_status["is_open"] or message.from_user.id in SUDO_USERS
    
    if not is_open:
        return await message.reply_text("<b>⇜ السوق السوداء مغلق حالياً، لا تكن مثيراً للشك! 🌑🤫\n• يفتح في اوقات عشوائية يومياً لمدة 30 دقيقة.</b>")
        
    text = "<b>⇜ مرحباً بك في السوق السوداء 🌑🕶\n• اختر الاداة التي تود رؤية تفاصيلها :</b>"
    
    btns = []
    for item_id, item in BLACK_MARKET_ITEMS.items():
        btns.append([InlineKeyboardButton(f"{item['name']} - {item['price']:,} جنيه", callback_data=f"bm_details_{item_id}", style=ButtonStyle.PRIMARY)])
    
    btns.append([InlineKeyboardButton("اغلاق السوق ✘", callback_data="close_msg", style=ButtonStyle.DANGER)])
    await message.reply_text(text, reply_markup=InlineKeyboardMarkup(btns))

@app.on_callback_query(filters.regex(r"^bm_details_(.*)$"))
async def black_market_details(client: Client, callback_query):
    item_id = callback_query.matches[0].group(1)
    item = BLACK_MARKET_ITEMS.get(item_id)
    if not item: return
    
    text = f"""
<b>⇜ تفاصيل المنتج : {item['name']} 🌑🕶</b>

<b>• المهارة : {item['skill']}</b>
<b>• السعر : {item['price']:,} جنيه 💵</b>

<b>⇜ هل تود تأكيد الشراء؟</b>
    """
    
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ تأكيد الشراء", callback_data=f"bm_buy_{item_id}", style=ButtonStyle.SUCCESS),
            InlineKeyboardButton("🔙 عودة", callback_data="bm_back", style=ButtonStyle.PRIMARY)
        ]
    ])
    await callback_query.edit_message_text(text, reply_markup=keyboard)

@app.on_callback_query(filters.regex("bm_back"))
async def black_market_back_callback(client: Client, callback_query):
    text = "<b>⇜ مرحباً بك في السوق السوداء 🌑🕶\n• اختر الاداة التي تود رؤية تفاصيلها :</b>"
    btns = []
    for item_id, item in BLACK_MARKET_ITEMS.items():
        btns.append([InlineKeyboardButton(f"{item['name']} - {item['price']:,} جنيه", callback_data=f"bm_details_{item_id}", style=ButtonStyle.PRIMARY)])
    btns.append([InlineKeyboardButton("اغلاق السوق ✘", callback_data="close_msg", style=ButtonStyle.DANGER)])
    await callback_query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(btns))

@app.on_callback_query(filters.regex(r"^bm_buy_(.*)$"))
async def black_market_confirm_buy(client: Client, callback_query):
    item_id = callback_query.matches[0].group(1)
    user_id = callback_query.from_user.id
    user_data = await get_user_data(user_id)
    
    item = BLACK_MARKET_ITEMS.get(item_id)
    if not item: return
    
    if user_data["balance"] < item["price"]:
        return await callback_query.answer("رصيدك لا يكفي يا منجم! 💸", show_alert=True)
        
    # Special case: Pardon (instant)
    if item_id == "pardon":
        await bank_users.update_one(
            {"_id": user_id},
            {"$inc": {"balance": -item["price"]}, "$set": {"cooldowns.rob": 0}}
        )
        await callback_query.answer("✅ تم منحك العفو الملكي ومسح كافة الكول داون! 📜", show_alert=True)
        return await callback_query.edit_message_text(f"<b>⇜ مبروك! حصلت على العفو الملكي 📜🔥\n• يمكنك الزرف مجدداً الآن.</b>")

    # Regular items
    await bank_users.update_one(
        {"_id": user_id},
        {"$inc": {"balance": -item["price"]}, "$push": {"items": item_id}}
    )
    
    await callback_query.answer(f"✅ تم شراء {item['name']} بنجاح! 🖤", show_alert=True)
    await callback_query.edit_message_text(f"<b>⇜ تم شراء {item['name']} بنجاح 🌑🔥\n• المهارة الآن مفعمة في حسابك.</b>")


# --- Start Background Tasks ---
asyncio.create_task(market_announcer(app))



@app.on_message(filters.command(["البنك", "اوامر البنك"], "") & filters.group, group=245)
async def bank_cat_main(client: Client, message: Message):
    text = "<b>⇜ اهلا بك في قائمة اوامر البنك ✨🏛\n- تصفح الاوامر عبر الاقسام التالية :</b>"
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("👤 الحساب", callback_data="bank_cat basics", style=ButtonStyle.SUCCESS),
            InlineKeyboardButton("💰 المالية", callback_data="bank_cat econ", style=ButtonStyle.PRIMARY)
        ],
        [
            InlineKeyboardButton("🏢 الممتلكات", callback_data="bank_cat market", style=ButtonStyle.SUCCESS),
            InlineKeyboardButton("😈 الإجرام", callback_data="bank_cat crime", style=ButtonStyle.PRIMARY)
        ],
        [
            InlineKeyboardButton("🎮 الألعاب", callback_data="bank_cat games", style=ButtonStyle.SUCCESS),
            InlineKeyboardButton("⚙️ الإدارة", callback_data="bank_cat admin", style=ButtonStyle.PRIMARY)
        ],
        [
            InlineKeyboardButton("📖 شرح الأنظمة الجديدة ✨", callback_data="bank_cat guides", style=ButtonStyle.SUCCESS)
        ],
        [InlineKeyboardButton("إغلاق القائمة ✘", callback_data="close_msg", style=ButtonStyle.DANGER)]
    ])
    await message.reply_text(text, reply_markup=keyboard)

@app.on_callback_query(filters.regex(r"^bank_cat (.*)$"))
async def bank_cat_callback(client: Client, callback_query):
    cat = callback_query.matches[0].group(1)
    
    help_data = {
        "basics": {
            "title": "👤 أوامر الحساب الأساسية",
            "cmds": [
                "( انشاء حساب بنكي ) - لفتح حساب جديد",
                "( رصيدي / حسابي ) - لعرض بطاقتك البنكية",
                "( ترتيبي ) - لمعرفة مركزك العالمي",
                "( ميدالياتي ) - لعرض انجازاتك",
                "( حذف حسابي ) - لمسح بياناتك نهائياً"
            ]
        },
        "econ": {
            "title": "💰 الأوامر المالية والاقتصاد",
            "cmds": [
                "( راتب ) - لاستلام راتبك المهني",
                "( يومي ) - لاستلام المكافأة اليومية",
                "( تحويل ) - لتحويل مبلغ لشخص آخر",
                "( تبرع ) - للتبرع بمبلغ لفقراء البنك",
                "( ضمان ) - لحماية فلوسك من الزرف",
                "( فك ضمان ) - لاسترداد المبالغ المحمية",
                "( توب الفلوس ) - قائمة أغنى 10"
            ]
        },
        "market": {
            "title": "🏢 المعرض والممتلكات",
            "cmds": [
                "( المعرض ) - لشراء سيارات وعقارات",
                "( ممتلكاتي ) - عرض ما تملك حالياً",
                "( بيع [الاسم] ) - لبيع ممتلكاتك",
                "( السوق السوداء ) - أغراض سرية (يظهر عشوائياً)",
                "( توب الشركات / المزارع ) - قائمة الأوائل"
            ]
        },
        "crime": {
            "title": "😈 الأكشن والجرائم",
            "cmds": [
                "( زرف [بالرد] ) - لسرقة شخص ما",
                "( هجوم [بالرد] ) - لقتال شخص وتكسير عظامه",
                "( تفتيش [بالرد] ) - لرؤية ما يملكه الغير",
                "( سطو مسلح ) - عملية جماعية ضخمة 🔫",
                "( رشوة ) - للخروج من السجن فوراً",
                "( توب الزرف ) - قائمة أكبر الحرامية"
            ]
        },
        "games": {
            "title": "🎮 الألعاب والتسلية",
            "cmds": [
                "( حظ ) - رهان بسيط لمضاعفة المبلغ",
                "( مضاربه ) - المتاجرة في البورصة",
                "( استثمار ) - استثمار طويل الأمد",
                "( كنز ) - البحث عن الكنوز المخفية",
                "( مهماتي ) - استعراض المهمة اليومية 📜"
            ]
        },
        "admin": {
            "title": "⚙️ أوامر المطورين والإدارة",
            "cmds": [
                "( تعطيل البنك / قفل البنك ) - لإيقاف نظام البنك بالجروب",
                "( تفعيل البنك / فتح البنك ) - لتشغيل نظام البنك بالجروب",
                "( اضف فلوس ) - لرفع رصيد مستخدم",
                "( صنع كوبون ) - لإنشاء كود هدايا",
                "( صيانة البنك ) - لتحديث أرقام الحسابات",
                "( تصفير البنك ) - (مطور فقط)"
            ]
        },
        "guides": {
            "title": "📖 دليل الأنظمة المطورة (2.0) ✨",
            "cmds": [
                "🔫 ( السطو المسلح ) : عملية جماعية! انضم للعصابة لرفع نسبة النجاح. الفوز يوزع جائزة كبرى، والفشل يعني السجن والغرامة.",
                "📜 ( المهمات اليومية ) : تتجدد آلياً للجميع الساعة 12 منتصف الليل. كل شخص له أهداف وجوائز مختلفة. ستلاحظ عداد التقدم (1/5) يظهر لك عند العمل على المهمة.",
                "🎭 ( أدوات السوق السوداء ) : 'القناع' يخفي اسمك عن الشرطة، 'أداة الكسر' ترفع نجاح الزرف لـ 70%، 'العفو' يصفر وقت السجن، و'العباءة' تمنع الآخرين من تفتيشك.",
                "🌑 ( السوق السوداء ) : متجر سري يفتح عشوائياً مرة واحدة يومياً لمدة 30 دقيقة. راقب إعلانات البوت في المجموعة فور وصول المهربين!"
            ]
        }
    }
    
    if cat not in help_data: return
    
    data = help_data[cat]
    response = f"<b>⇜ {data['title']} :</b>\n\n"
    response += "\n".join([f"<b>• {c}</b>" for c in data['cmds']])
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("الرجوع للقائمة 🔙", callback_data="bank_cat_back", style=ButtonStyle.PRIMARY)]
    ])
    
    await callback_query.edit_message_text(response, reply_markup=keyboard)

@app.on_callback_query(filters.regex("bank_cat_back"))
async def bank_cat_back(client: Client, callback_query):
    text = "<b>⇜ اهلا بك في قائمة اوامر البنك ✨🏛\n- تصفح الاوامر عبر الاقسام التالية :</b>"
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("👤 الحساب", callback_data="bank_cat basics", style=ButtonStyle.SUCCESS),
            InlineKeyboardButton("💰 المالية", callback_data="bank_cat econ", style=ButtonStyle.PRIMARY)
        ],
        [
            InlineKeyboardButton("🏢 الممتلكات", callback_data="bank_cat market", style=ButtonStyle.SUCCESS),
            InlineKeyboardButton("😈 الإجرام", callback_data="bank_cat crime", style=ButtonStyle.PRIMARY)
        ],
        [
            InlineKeyboardButton("🎮 الألعاب", callback_data="bank_cat games", style=ButtonStyle.SUCCESS),
            InlineKeyboardButton("⚙️ الإدارة", callback_data="bank_cat admin", style=ButtonStyle.PRIMARY)
        ],
        [
            InlineKeyboardButton("📖 شرح الأنظمة الجديدة ✨", callback_data="bank_cat guides", style=ButtonStyle.SUCCESS)
        ],
        [InlineKeyboardButton("إغلاق القائمة ✘", callback_data="close_msg", style=ButtonStyle.DANGER)]
    ])
    await callback_query.edit_message_text(text, reply_markup=keyboard)

# --- End of Bank System ---
