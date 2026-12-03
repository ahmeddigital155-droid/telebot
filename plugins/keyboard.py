# Copyright (c) 2025 zombiemousX1025
# Licensed under the MIT License.
# Personal Interactive Reply Keyboard Feature for Group Members (كيبورد الأعضاء التفاعلي الخاص)

import asyncio
from typing import List
from pyrogram import filters, types, enums
from pyrogram.enums import ButtonStyle
from pyrogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    KeyboardButton,
    CallbackQuery,
    Message
)

from config import OWNER_ID, zombie_id
from zombie import app, db
from zombie.core.mongo import mongo
from zombie.admin.ask import zom_ask
from zombie.helpers import buttons, emojis
from zombie.core.permissions import is_admin_or_higher

# —————————————————————————————— In-Memory Cache & MongoDB ——————————————————————————————
_KEYBOARD_CACHE = {}
_kb_collection = mongo.db["user_group_keyboards"]


async def get_keyboard_words(chat_id: int, user_id: int) -> List[str]:
    """استرجاع قائمة الكلمات المخصصة للعضو في المجموعة بسرعة O(1) مع كاش محلي"""
    cache_key = f"{int(chat_id)}_{int(user_id)}"
    if cache_key in _KEYBOARD_CACHE:
        return _KEYBOARD_CACHE[cache_key]
    doc = await _kb_collection.find_one({"_id": cache_key})
    words = doc.get("words", []) if doc else []
    _KEYBOARD_CACHE[cache_key] = list(words)
    return _KEYBOARD_CACHE[cache_key]


async def add_keyboard_word(chat_id: int, user_id: int, word: str) -> bool:
    """إضافة كلمة جديدة لكيبورد العضو الشخصي ومزامنتها في MongoDB"""
    cache_key = f"{int(chat_id)}_{int(user_id)}"
    words = await get_keyboard_words(chat_id, user_id)
    if word in words:
        return False
    words.append(word)
    _KEYBOARD_CACHE[cache_key] = words
    await _kb_collection.update_one(
        {"_id": cache_key},
        {
            "$addToSet": {"words": word},
            "$set": {"chat_id": int(chat_id), "user_id": int(user_id)}
        },
        upsert=True
    )
    return True


async def delete_keyboard_word(chat_id: int, user_id: int, word: str) -> bool:
    """حذف كلمة من كيبورد العضو الشخصي ومزامنتها في MongoDB"""
    cache_key = f"{int(chat_id)}_{int(user_id)}"
    words = await get_keyboard_words(chat_id, user_id)
    if word not in words:
        return False
    words.remove(word)
    _KEYBOARD_CACHE[cache_key] = words
    await _kb_collection.update_one(
        {"_id": cache_key},
        {"$pull": {"words": word}},
        upsert=True
    )
    return True


async def clear_keyboard_words(chat_id: int, user_id: int) -> None:
    """مسح كافة كلمات الكيبورد الخاصة بالعضو"""
    cache_key = f"{int(chat_id)}_{int(user_id)}"
    _KEYBOARD_CACHE[cache_key] = []
    await _kb_collection.update_one(
        {"_id": cache_key},
        {"$set": {"words": []}},
        upsert=True
    )


def build_group_keyboard(words: List[str], selective: bool = True) -> ReplyKeyboardMarkup:
    """
    بناء كيبورد الرد للعضو (ReplyKeyboardMarkup):
    - في أعلى الكيبورد زر ثابت بلون أحمر (DANGER): ‹ اغلاق الكيب ›.
    - الكلمات المضافة مرتبة كل 2 في صف بلون أزرق (PRIMARY) بدون أي إيموجي.
    - في أسفل الكيبورد زرين ثابتين: ‹ اضافه كلمه › بأخضر (SUCCESS) و ‹ حذف كلمه › بأحمر (DANGER).
    - selective=True: يضمن حصر ظهور الكيبورد للعضو الطالب فقط دون أي عضو آخر في الجروب.
    """
    rows = []

    # الزر العلوي الثابت لإغلاق الكيبورد بلون أحمر
    try:
        rows.append([KeyboardButton(text="اغلاق الكيب", style=ButtonStyle.DANGER, icon_custom_emoji_id= "5258318620722733379")])
    except Exception:
        rows.append([KeyboardButton(text="اغلاق الكيب")])

    for i in range(0, len(words), 2):
        row = []
        for w in words[i:i+2]:
            try:
                row.append(KeyboardButton(text=w, style=ButtonStyle.PRIMARY, icon_custom_emoji_id= "5208748315805499400"))
            except Exception:
                row.append(KeyboardButton(text=w))
        rows.append(row)

    # الزران الثابتان في أسفل الكيبورد
    try:
        bottom_row = [
            KeyboardButton(text="اضافه كلمه", style=ButtonStyle.SUCCESS, icon_custom_emoji_id= "5258108352008823107"),
            KeyboardButton(text="حذف كلمه", style=ButtonStyle.DANGER, icon_custom_emoji_id= "5258130763148172425"),
        ]
    except Exception:
        bottom_row = [
            KeyboardButton(text="اضافه كلمه"),
            KeyboardButton(text="حذف كلمه"),
        ]
    rows.append(bottom_row)

    return ReplyKeyboardMarkup(rows, resize_keyboard=True, selective=selective)


def get_keyboard_caption(words: List[str], user_id: int = None) -> str:
    """رسالة محايدة لحمل الكيبورد مع إشارة خفية للعضو لضمان تطبيق selective=True وحصر الظهور له فقط"""
    user_tag = f'<a href="tg://user?id={user_id}">\u200b</a>' if user_id else ""
    if not words:
        return (
            f"<b><blockquote>{emojis.custom(emojis.IDS.NOTE, '⌨️')}   كيبوردك التفاعلي الخاص{user_tag}</blockquote></b>\n\n"
            f"<blockquote>{emojis.bullet()} الكيبورد فارغ حالياً من أي عبارات مضافة!\n"
            f"{emojis.bullet()} اضغط على زر ‹ <b>اضافه كلمه</b> › بالأسفل لإضافة أول عبارة لك.</blockquote>"
        )
    return (
        f"<b><blockquote>{emojis.custom(emojis.IDS.NOTE, '⌨️')}   كيبوردك التفاعلي الخاص{user_tag}</blockquote></b>\n\n"
        f"<blockquote>{emojis.bullet()} اضغط على أي زر بالأسفل لإرسال النص فوراً في الجروب.\n"
        f"{emojis.bullet()} استخدم الزرين بالأسفل لإضافة أو حذف كلمات من كيبوردك.</blockquote>"
    )


async def auto_delete_msg(msg: Message, delay: int = 2):
    """حذف رسائل الكيبورد والإشعارات المؤقتة تلقائياً لتفادي تراكمها ومنع الريبلاي التلقائي"""
    await asyncio.sleep(delay)
    try:
        await msg.delete()
    except Exception:
        pass


# —————————————————————————————— أوامر فتح وقفل الكيبورد ——————————————————————————————

@app.on_message(filters.regex(r"^(كيبورد|كيب)$") & filters.group, group=777)
async def open_group_keyboard_cmd(client, message: Message):
    """أمر فتح الكيبورد الشخصي للعضو الطالب فقط مع إبقاء الرسالة لتثبيت الكيبورد"""
    if not message.from_user:
        return
    chat_id = message.chat.id
    user_id = message.from_user.id
    words = await get_keyboard_words(chat_id, user_id)
    markup = build_group_keyboard(words, selective=True)
    text = get_keyboard_caption(words, user_id=user_id)
    await message.reply_text(text, reply_markup=markup)


@app.on_message(filters.regex(r"^(اغلاق الكيب|إغلاق الكيب|قفل الكيبورد|قفل الكيب|اخفاء الكيبورد|إخفاء الكيبورد)$") & filters.group, group=777)
async def close_group_keyboard_cmd(client, message: Message):
    """أمر إغلاق وإخفاء الكيبورد للعضو الطالب فقط"""
    user_id = message.from_user.id if message.from_user else None
    user_tag = f'<a href="tg://user?id={user_id}">\u200b</a>' if user_id else ""
    close_msg = await message.reply_text(
        f"<b><blockquote>{emojis.check()}   تم إغلاق وإخفاء كيبوردك بنجاح.{user_tag}</blockquote></b>",
        reply_markup=ReplyKeyboardRemove(selective=True)
    )
    asyncio.create_task(auto_delete_msg(close_msg, delay=3))
    asyncio.create_task(auto_delete_msg(message, delay=3))


@app.on_message(filters.regex(r"^(مسح الكيبورد|مسح الكيب|تصفير الكيبورد)$") & filters.group, group=777)
async def clear_group_keyboard_cmd(client, message: Message):
    """أمر مسح كافة كلمات الكيبورد الخاصة بالعضو"""
    if not message.from_user:
        return
    chat_id = message.chat.id
    user_id = message.from_user.id
    await clear_keyboard_words(chat_id, user_id)
    user_tag = f'<a href="tg://user?id={user_id}">\u200b</a>'
    notify = await message.reply_text(
        f"<b><blockquote>{emojis.check()}   تم مسح جميع كلمات كيبوردك الخاص بنجاح!{user_tag}</blockquote></b>"
    )
    asyncio.create_task(auto_delete_msg(notify, delay=3))
    await message.reply_text(
        get_keyboard_caption([], user_id=user_id),
        reply_markup=build_group_keyboard([], selective=True)
    )


# —————————————————————————————— إضافة كلمة للكيبورد ——————————————————————————————

@app.on_message(filters.regex(r"^(➕\s*)?اضاف[هة]\s*كلم[هة]$") & filters.group, group=777)
async def prompt_add_keyboard_word(client, message: Message):
    """التفاعل عند الضغط على زر ‹ اضافه كلمه › في الكيبورد"""
    if not message.from_user:
        return
    chat_id = message.chat.id
    user_id = message.from_user.id
    user_tag = f'<a href="tg://user?id={user_id}">\u200b</a>'

    ask_text = (
        f"<b><blockquote>{emojis.custom(emojis.IDS.NOTE, '📝')}   أرسل الآن الكلمة أو الجملة التي تريد إضافتها لكيبوردك:{user_tag}</blockquote></b>\n\n"
        f"<blockquote>{emojis.bullet()} أو أرسل « إلغاء » لإلغاء الإضافة.</blockquote>"
    )
    res = await zom_ask(client, message, ask_text, timeout=60, user_id=user_id)
    if not res or not res.text:
        return

    new_word = res.text.strip()
    if new_word.lower() in ["الغاء", "إلغاء", "cancel"]:
        cancel_msg = await res.reply_text(
            f"<b><blockquote>{emojis.custom(emojis.IDS.CROSS, '❌')}   تم إلغاء عملية الإضافة.{user_tag}</blockquote></b>"
        )
        asyncio.create_task(auto_delete_msg(cancel_msg, delay=3))
        return

    # منع إضافة الكلمات المحجوزة لأوامر التحكم
    forbidden = [
        "اغلاق الكيب", "إغلاق الكيب", "اضافه كلمه", "اضافة كلمة", "حذف كلمه", "حذف كلمة",
        "كيبورد", "كيب", "قفل الكيبورد", "قفل الكيب",
        "اخفاء الكيبورد", "إخفاء الكيبورد", "مسح الكيبورد", "مسح الكيب"
    ]
    if new_word in forbidden:
        warn_msg = await res.reply_text(
            f"<b><blockquote>{emojis.custom(emojis.IDS.WARNING, '⚠️')}   عذراً، هذا النص محجوز كأمر تحكم ولا يمكن إضافته!{user_tag}</blockquote></b>"
        )
        asyncio.create_task(auto_delete_msg(warn_msg, delay=3))
        return

    if len(new_word) > 50:
        warn_msg = await res.reply_text(
            f"<b><blockquote>{emojis.custom(emojis.IDS.WARNING, '⚠️')}   النص طويل جداً! الحد الأقصى لطول الكلمة هو 50 حرف.{user_tag}</blockquote></b>"
        )
        asyncio.create_task(auto_delete_msg(warn_msg, delay=3))
        return

    words = await get_keyboard_words(chat_id, user_id)
    if len(words) >= 50:
        warn_msg = await res.reply_text(
            f"<b><blockquote>{emojis.custom(emojis.IDS.WARNING, '⚠️')}   وصل كيبوردك الخاص للحد الأقصى (50 كلمة)! يرجى حذف بعض الكلمات أولاً.{user_tag}</blockquote></b>"
        )
        asyncio.create_task(auto_delete_msg(warn_msg, delay=3))
        return

    added = await add_keyboard_word(chat_id, user_id, new_word)
    if not added:
        warn_msg = await res.reply_text(
            f"<b><blockquote>{emojis.custom(emojis.IDS.WARNING, '⚠️')}   هذه الكلمة مضافة بالفعل في كيبوردك الخاص!{user_tag}</blockquote></b>"
        )
        asyncio.create_task(auto_delete_msg(warn_msg, delay=3))
        return

    updated_words = await get_keyboard_words(chat_id, user_id)
    notify = await res.reply_text(
        f"<b><blockquote>{emojis.custom(emojis.IDS.CHECK, '✅')}   تمت إضافة ‹ {new_word} › بنجاح إلى كيبوردك الخاص!{user_tag}</blockquote></b>"
    )
    asyncio.create_task(auto_delete_msg(notify, delay=3))

    await res.reply_text(
        get_keyboard_caption(updated_words, user_id=user_id),
        reply_markup=build_group_keyboard(updated_words, selective=True)
    )


@app.on_message(filters.regex(r"^اضف\s+(للكيبورد|للكيب)\s+(.+)$") & filters.group, group=777)
async def direct_add_keyboard_word(client, message: Message):
    """أمر الإضافة المباشر: اضف للكيب [النص]"""
    if not message.from_user:
        return
    chat_id = message.chat.id
    user_id = message.from_user.id
    new_word = message.matches[0].group(2).strip()
    user_tag = f'<a href="tg://user?id={user_id}">\u200b</a>'

    forbidden = [
        "اغلاق الكيب", "إغلاق الكيب", "اضافه كلمه", "اضافة كلمة", "حذف كلمه", "حذف كلمة",
        "كيبورد", "كيب", "قفل الكيبورد", "قفل الكيب",
        "اخفاء الكيبورد", "إخفاء الكيبورد", "مسح الكيبورد", "مسح الكيب"
    ]
    if new_word in forbidden:
        warn_msg = await message.reply_text(
            f"<b><blockquote>{emojis.custom(emojis.IDS.WARNING, '⚠️')}   عذراً، هذا النص محجوز كأمر تحكم ولا يمكن إضافته!{user_tag}</blockquote></b>"
        )
        asyncio.create_task(auto_delete_msg(warn_msg, delay=3))
        return

    if len(new_word) > 50:
        warn_msg = await message.reply_text(
            f"<b><blockquote>{emojis.custom(emojis.IDS.WARNING, '⚠️')}   النص طويل جداً! الحد الأقصى لطول الكلمة هو 50 حرف.{user_tag}</blockquote></b>"
        )
        asyncio.create_task(auto_delete_msg(warn_msg, delay=3))
        return

    words = await get_keyboard_words(chat_id, user_id)
    if len(words) >= 50:
        warn_msg = await message.reply_text(
            f"<b><blockquote>{emojis.custom(emojis.IDS.WARNING, '⚠️')}   وصل كيبوردك للحد الأقصى (50 كلمة)!{user_tag}</blockquote></b>"
        )
        asyncio.create_task(auto_delete_msg(warn_msg, delay=3))
        return

    added = await add_keyboard_word(chat_id, user_id, new_word)
    if not added:
        warn_msg = await message.reply_text(
            f"<b><blockquote>{emojis.custom(emojis.IDS.WARNING, '⚠️')}   هذه الكلمة مضافة بالفعل في كيبوردك!{user_tag}</blockquote></b>"
        )
        asyncio.create_task(auto_delete_msg(warn_msg, delay=3))
        return

    updated_words = await get_keyboard_words(chat_id, user_id)
    notify = await message.reply_text(
        f"<b><blockquote>{emojis.custom(emojis.IDS.CHECK, '✅')}   تمت إضافة ‹ {new_word} › بنجاح إلى كيبوردك!{user_tag}</blockquote></b>"
    )
    asyncio.create_task(auto_delete_msg(notify, delay=3))

    await message.reply_text(
        get_keyboard_caption(updated_words, user_id=user_id),
        reply_markup=build_group_keyboard(updated_words, selective=True)
    )


# —————————————————————————————— حذف كلمة من الكيبورد ——————————————————————————————

@app.on_message(filters.regex(r"^(🗑️?\s*)?حذف\s*كلم[هة]$") & filters.group, group=777)
async def prompt_delete_keyboard_word(client, message: Message):
    """التفاعل عند الضغط على زر ‹ حذف كلمه › في الكيبورد"""
    if not message.from_user:
        return
    chat_id = message.chat.id
    user_id = message.from_user.id
    words = await get_keyboard_words(chat_id, user_id)
    user_tag = f'<a href="tg://user?id={user_id}">\u200b</a>'

    if not words:
        warn_msg = await message.reply_text(
            f"<b><blockquote>{emojis.custom(emojis.IDS.WARNING, '⚠️')}   لا توجد أي كلمات مضافة في كيبوردك حالياً لحذفها!{user_tag}</blockquote></b>"
        )
        asyncio.create_task(auto_delete_msg(warn_msg, delay=3))
        return

    inline_rows = []
    for idx, w in enumerate(words):
        label = f"{w[:22]}..." if len(w) > 22 else f"{w}"
        inline_rows.append([
            buttons.smart_btn(
                text=label,
                callback_data=f"delkb_{user_id}_{idx}",
                icon_id=emojis.IDS.DELETE,
                fallback_emoji="🗑️",
                style=ButtonStyle.DANGER
            )
        ])
    inline_rows.append([buttons.cancel(f"delkb_close_{user_id}", text="إلغاء")])

    text = (
        f"<b><blockquote>{emojis.custom(emojis.IDS.DELETE, '🗑️')}   اختر الكلمة التي تريد حذفها من كيبوردك:{user_tag}</blockquote></b>\n\n"
        f"<blockquote>{emojis.bullet()} اضغط على زر الكلمة لحذفها فوراً وتحديث الكيبورد.</blockquote>"
    )
    await message.reply_text(text, reply_markup=InlineKeyboardMarkup(inline_rows))


@app.on_message(filters.regex(r"^حذف\s+من\s+(الكيبورد|الكيب)\s+(.+)$") & filters.group, group=777)
async def direct_delete_keyboard_word(client, message: Message):
    """أمر الحذف المباشر: حذف من الكيب [النص]"""
    if not message.from_user:
        return
    chat_id = message.chat.id
    user_id = message.from_user.id
    target_word = message.matches[0].group(2).strip()
    user_tag = f'<a href="tg://user?id={user_id}">\u200b</a>'

    deleted = await delete_keyboard_word(chat_id, user_id, target_word)
    if not deleted:
        warn_msg = await message.reply_text(
            f"<b><blockquote>{emojis.custom(emojis.IDS.WARNING, '⚠️')}   الكلمة ‹ {target_word} › غير موجودة في كيبوردك!{user_tag}</blockquote></b>"
        )
        asyncio.create_task(auto_delete_msg(warn_msg, delay=3))
        return

    updated_words = await get_keyboard_words(chat_id, user_id)
    notify = await message.reply_text(
        f"<b><blockquote>{emojis.check()}   تم حذف ‹ {target_word} › بنجاح!{user_tag}</blockquote></b>"
    )
    asyncio.create_task(auto_delete_msg(notify, 3))

    await message.reply_text(
        get_keyboard_caption(updated_words, user_id=user_id),
        reply_markup=build_group_keyboard(updated_words, selective=True)
    )


@app.on_callback_query(filters.regex(r"^delkb_(\d+)_(\d+)$"))
async def del_keyboard_word_callback(client, query: CallbackQuery):
    """معالجة النقر على زر حذف الكلمة من القائمة التفاعلية"""
    owner_id = int(query.matches[0].group(1))
    idx = int(query.matches[0].group(2))

    if query.from_user.id != owner_id:
        return await query.answer("⚠️ هذه القائمة مخصصة لصاحب الكيبورد فقط!", show_alert=True)

    chat_id = query.message.chat.id
    user_id = owner_id
    words = await get_keyboard_words(chat_id, user_id)

    if idx >= len(words):
        await query.answer("⚠️ هذه الكلمة غير موجودة أو تم حذفها بالفعل!", show_alert=True)
        try:
            await query.message.delete()
        except Exception:
            pass
        return

    deleted_word = words[idx]
    await delete_keyboard_word(chat_id, user_id, deleted_word)
    await query.answer(f"✅ تم حذف ‹ {deleted_word} › بنجاح!", show_alert=True)

    updated_words = await get_keyboard_words(chat_id, user_id)
    user_tag = f'<a href="tg://user?id={user_id}">\u200b</a>'

    # تحديث القائمة التفاعلية لحذف كلمات أخرى
    if not updated_words:
        try:
            await query.message.edit_text(
                f"<b><blockquote>{emojis.check()}   تم حذف ‹ {deleted_word} › بنجاح!\nأصبح كيبوردك الخاص فارغاً الآن.{user_tag}</blockquote></b>"
            )
        except Exception:
            pass
    else:
        inline_rows = []
        for i, w in enumerate(updated_words):
            label = f"{w[:22]}..." if len(w) > 22 else f"{w}"
            inline_rows.append([
                buttons.smart_btn(
                    text=label,
                    callback_data=f"delkb_{user_id}_{i}",
                    icon_id=emojis.IDS.DELETE,
                    fallback_emoji="🗑️",
                    style=ButtonStyle.DANGER
                )
            ])
        inline_rows.append([buttons.cancel(f"delkb_close_{user_id}", text="إلغاء")])
        try:
            await query.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(inline_rows))
        except Exception:
            pass

    # إرسال رسالة الكيبورد لتحديث الكيبورد لدى العضو
    try:
        await client.send_message(
            chat_id,
            get_keyboard_caption(updated_words, user_id=user_id),
            reply_to_message_id=query.message.id,
            reply_markup=build_group_keyboard(updated_words, selective=True)
        )
    except Exception:
        pass


@app.on_callback_query(filters.regex(r"^delkb_close(_\d+)?$"))
async def del_keyboard_close_callback(client, query: CallbackQuery):
    """إغلاق قائمة حذف الكلمات"""
    if query.matches[0].group(1):
        owner_id = int(query.matches[0].group(1).lstrip("_"))
        if query.from_user.id != owner_id:
            return await query.answer("⚠️ لا يمكنك إغلاق قائمة خاصة بعضو آخر!", show_alert=True)
    try:
        await query.message.delete()
    except Exception:
        pass
