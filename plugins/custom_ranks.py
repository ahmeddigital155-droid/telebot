import asyncio
from pyrogram import filters, enums
from pyrogram.enums import ButtonStyle
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, CallbackQuery
from zombie import app, db
from zombie.core.permissions import (
    is_main_developer, is_group_owner, is_group_creator,
    custom_ranks_def, user_custom_ranks
)
from zombie.admin.ask import zom_ask, extract_user
from zombie.plugins.must_join import checkg_member_status
from config import OWNER_ID, zombie_id

# القائمة الأساسية للرتب التي يتم التوريث منها
BASE_RANKS = {
    "dev":     "مطور اساسي",
    "owner":   "مالك",
    "creator": "منشئ",
    "manager": "مدير",
    "admin":   "ادمن",
    "vip":     "مميز"
}

# ───────────────────────────── اضف رتبه ─────────────────────────────
@app.on_message(filters.regex(r"^اضف رتبه (.+)$") & filters.group, group=4584551)
async def add_rank_start(client, message):
    user_id  = message.from_user.id if message.from_user else None
    if not user_id: return
    chat_id  = message.chat.id

    # صلاحية: منشئ أو مالك المجموعة أو مطور البوت
    is_sub  = await checkg_member_status(user_id, message)
    if not is_sub: return

    allowed = (
        await is_main_developer(user_id)
        or await is_group_creator(chat_id, user_id)
        or await is_group_owner(chat_id, user_id)
        or user_id in [OWNER_ID, zombie_id]
    )
    if not allowed:
        return await message.reply_text(
            "<blockquote><b>◕ تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n√</blockquote></b>"
        )

    rank_name = message.matches[0].group(1).strip()

    # هل موجودة مسبقاً؟
    existing = await custom_ranks_def.find_one({
        "$or": [
            {"name": rank_name, "group_id": chat_id},
            {"name": rank_name, "is_global": True}
        ]
    })
    if existing:
        return await message.reply_text(
            f"<blockquote><b>◕ الرتبة '{rank_name}' موجودة بالفعل\n√</blockquote></b>"
        )

    # أزرار الصلاحيات
    rows = []
    row  = []
    for key, name in BASE_RANKS.items():
        row.append(InlineKeyboardButton(name, callback_data=f"crank_def:{chat_id}:{rank_name}:{key}", style=ButtonStyle.PRIMARY))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row: rows.append(row)

    await message.reply_text(
        f"<blockquote><b>◕ الرتبة: {rank_name}\n◕ اختر مستوى صلاحيات هذه الرتبة:\n√</blockquote></b>",
        reply_markup=InlineKeyboardMarkup(rows)
    )


@app.on_callback_query(filters.regex(r"^crank_def:(-?\d+):(.+):(.+)$"), group=4584551000)
async def save_rank_definition(client, cq: CallbackQuery):
    data      = cq.data.split(":")
    chat_id   = int(data[1])
    rank_name = data[2]
    base_rank = data[3]
    user_id   = cq.from_user.id

    allowed = (
        await is_main_developer(user_id)
        or await is_group_creator(chat_id, user_id)
        or await is_group_owner(chat_id, user_id)
        or user_id in [OWNER_ID, zombie_id]
    )
    if not allowed:
        return await cq.answer("ليس لديك صلاحية", show_alert=True)

    # احفظ التعريف (خاصة بالمجموعة افتراضياً)
    await custom_ranks_def.insert_one({
        "name":       rank_name,
        "group_id":   chat_id,
        "is_global":  False,
        "base_rank":  base_rank,
        "creator_id": user_id
    })

    await cq.message.edit_text(
        f"<blockquote><b>◕ تم تعريف رتبة ({rank_name}) بنجاح ✅\n"
        f"◕ الصلاحيات: {BASE_RANKS[base_rank]}\n"
        f"◕ الرفع العادي (خاص بالجروب): رفع {rank_name}\n"
        f"◕ الرفع الشامل (كل الجروبات): رفع {rank_name} عام\n√</blockquote></b>"
    )


# ───────────────────────────── رفع / تنزيل ─────────────────────────────
@app.on_message(filters.regex(r"^(رفع|تنزيل) (.+)$") & filters.group, group=45845511125)
async def handle_rank_action(client, message):
    if not message.from_user: return

    user_id   = message.from_user.id
    chat_id   = message.chat.id
    full_text = message.text.strip()

    action    = message.matches[0].group(1)          # رفع | تنزيل
    rest      = message.matches[0].group(2).strip()  # مثل: زومبي | زومبي عام

    # هل ينتهي بـ "عام"؟
    is_global_action = rest.endswith(" عام")
    rank_name = rest[:-4].strip() if is_global_action else rest

    # البحث عن تعريف الرتبة في قاعدة البيانات
    r_def = await custom_ranks_def.find_one({
        "$or": [
            {"name": rank_name, "group_id": chat_id},
            {"name": rank_name, "is_global": True}
        ]
    })
    if not r_def: return  # مش رتبة مخصصة - البوت يتجاهل

    # صلاحيات المنفذ
    allowed = (
        await is_main_developer(user_id)
        or await is_group_creator(chat_id, user_id)
        or await is_group_owner(chat_id, user_id)
        or user_id in [OWNER_ID, zombie_id]
    )
    if r_def["base_rank"] in ["vip", "admin"]:
        allowed = allowed or await is_group_creator(chat_id, user_id) or await is_group_owner(chat_id, user_id)

    if not allowed:
        return await message.reply_text(
            "<blockquote><b>◕ ليس لديك صلاحية للتحكم بهذه الرتبة\n√</blockquote></b>"
        )

    # استخرج المستخدم المستهدف
    target_user, target_id = await extract_user(client, message)
    if not target_user: return

    # تحديد group_id للتخزين
    store_group_id = None if is_global_action else chat_id
    type_str       = "عامة (كل الجروبات)" if is_global_action else "خاصة بهذا الجروب"

    if action == "رفع":
        query = {"user_id": target_id, "rank_name": rank_name, "group_id": store_group_id}
        if await user_custom_ranks.find_one(query):
            return await message.reply_text(
                f"<blockquote><b>◕ {target_user.mention} يمتلك رتبة {rank_name} بالفعل\n√</blockquote></b>"
            )
        await user_custom_ranks.insert_one({
            "user_id":    target_id,
            "rank_name":  rank_name,
            "group_id":   store_group_id,
            "base_rank":  r_def["base_rank"]
        })
        await message.reply_text(
            f"<blockquote><b>◕ تم رفع {target_user.mention} رتبة [{rank_name}] ✅\n"
            f"◕ النوع: {type_str}\n√</blockquote></b>"
        )

    else:  # تنزيل
        query = {"user_id": target_id, "rank_name": rank_name, "group_id": store_group_id}
        res = await user_custom_ranks.delete_one(query)
        if res.deleted_count > 0:
            await message.reply_text(
                f"<blockquote><b>◕ تم تنزيل {target_user.mention} من رتبة [{rank_name}] ✅\n"
                f"◕ النوع: {type_str}\n√</blockquote></b>"
            )
        else:
            await message.reply_text(
                f"<blockquote><b>◕ {target_user.mention} لا يمتلك هذه الرتبة ({type_str})\n√</blockquote></b>"
            )


# ───────────────────────────── حذف رتبه ─────────────────────────────
@app.on_message(filters.regex(r"^حذف رتبه (.+)$") & filters.group, group=458455169998)
async def delete_rank(client, message):
    if not message.from_user: return
    user_id   = message.from_user.id
    chat_id   = message.chat.id
    rank_name = message.matches[0].group(1).strip()

    allowed = (
        await is_main_developer(user_id)
        or await is_group_creator(chat_id, user_id)
        or await is_group_owner(chat_id, user_id)
        or user_id in [OWNER_ID, zombie_id]
    )
    if not allowed: return

    # احذف التعريف (سواء محلي أو عام)
    res_local  = await custom_ranks_def.delete_one({"name": rank_name, "group_id": chat_id})
    res_global = await custom_ranks_def.delete_one({"name": rank_name, "is_global": True})

    if res_local.deleted_count == 0 and res_global.deleted_count == 0:
        return await message.reply_text(
            "<blockquote><b>◕ الرتبة غير موجودة\n√</blockquote></b>"
        )

    # امسح الرتبة من كل المستخدمين (محلية وعامة)
    await user_custom_ranks.delete_many({"rank_name": rank_name, "group_id": chat_id})
    await user_custom_ranks.delete_many({"rank_name": rank_name, "group_id": None})

    await message.reply_text(
        f"<blockquote><b>◕ تم حذف الرتبة [{rank_name}] ومسحها من جميع الأعضاء ✅\n√</blockquote></b>"
    )


# ───────────────────────────── معلومات رتبه ─────────────────────────────
@app.on_message(filters.regex(r"^رتبه (.+)$") & filters.group, group=4584877777)
async def rank_info_cmd(client, message):
    rank_name = message.matches[0].group(1).strip()
    chat_id   = message.chat.id

    r_def = await custom_ranks_def.find_one({
        "$or": [
            {"name": rank_name, "group_id": chat_id},
            {"name": rank_name, "is_global": True}
        ]
    })
    if not r_def:
        return await message.reply_text("<blockquote><b>◕ هذه الرتبة غير موجودة\n√</blockquote></b>")

    query = {"rank_name": rank_name, "group_id": None if r_def["is_global"] else chat_id}
    count = await user_custom_ranks.count_documents(query)
    type_str = "عامة 🌐" if r_def["is_global"] else "خاصة بالجروب 🏠"

    text  = f"<blockquote><b>◕ اسم الرتبة: {rank_name}\n"
    text += f"◕ النوع: {type_str}\n"
    text += f"◕ مستوى الصلاحيات: {BASE_RANKS[r_def['base_rank']]}\n"
    text += f"◕ عدد الحاملين: {count}\n√</blockquote></b>"
    await message.reply_text(text)


# ───────────────────────────── الرتب المخصصه ─────────────────────────────
@app.on_message(filters.command(["الرتب المخصصه", "الرتب المخصصة"], "") & filters.group, group=458455178455)
async def list_custom_ranks(client, message):
    chat_id = message.chat.id
    ranks   = []
    async for r in custom_ranks_def.find({
        "$or": [{"group_id": chat_id}, {"is_global": True}]
    }):
        kind = "🌐 عامة" if r["is_global"] else "🏠 خاصة"
        ranks.append(f"- {r['name']}  |  {kind}  |  صلاحيات: {BASE_RANKS[r['base_rank']]}")

    if not ranks:
        return await message.reply_text("<blockquote><b>◕ لا يوجد رتب مخصصة بعد\n√</blockquote></b>")

    text = "<blockquote><b>◕ الرتب المخصصة المتاحة:\n" + "\n".join(ranks) + "\n√</blockquote></b>"
    await message.reply_text(text)
