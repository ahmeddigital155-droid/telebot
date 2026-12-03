import asyncio
from pyrogram import filters, enums, Client
from pyrogram.types import Message
from zombie import app
from zombie.core.mongo import mongo
from zombie.core.permissions import (
    is_main_developer, is_sub_developer, is_group_owner, is_group_creator
)
from zombie.admin.ask import zom_ask
from zombie.plugins.must_join import checkg_member_status
from zombie.helpers import emojis
from config import OWNER_ID, zombie_id

# مجموعة قاعدة البيانات للأوامر المخصصة
custom_commands_collection = mongo.db["custom_commands"]

# قائمة الاختصارات الافتراضية لأمر (ترتيب الاوامر)
DEFAULT_SHORTCUTS = {
    "ا": "ايدي",
    "م": "رفع مميز",
    "اد": "رفع ادمن",
    "مد": "رفع مدير",
    "من": "رفع منشئ",
    "اس": "رفع منشئ الاساسي",
    "مط": "رفع مطور",
    "ثانوي": "رفع مطور ثانوي",
    "تك": "تنزيل الكل بالرد",
    "تعط": "تعطيل الايدي بالصوره",
    "تفع": "تفعيل الايدي بالصوره",
    "تغ": "تغيير الايدي",
    "تنز": "تنزيل جميع الرتب",
    "قق": "قفل الاشعارات",
    "فف": "فتح الاشعارات",
    "ر": "الرابط",
    "رر": "الردود",
    "ث": "تثبيت",
    "ك": "كشف",
    "تت": "تاك",
    "تكك": "تاك للكل",
    "رف": "رفع القيود",
    "الغ": "الغاء حظر",
    "،،": "مسح المكتومين",
    "رد": "اضف رد",
    "مر": "مسح رد",
    "امر": "اضف امر",
    "مس": "مسح سحكاتي",
    "رس": "مسح رسائلي",
    "غ": "غنيلي",
    "غغ": "اغنيه",
    "ش": "شعر",
    "ق": "قصيده",
    "ن": "نقاطي",
    "س": "اسالني",
    "ل": "لغز",
    "مع": "معاني",
    "ح": "حزوره",
    "ص": "صورتي",
    "ند": "نداء",
    "مي": "ميوزك",
}

# كاش بالذاكرة لسرعة استجابة فائقة بدون انتظار استعلامات داتابيز
CUSTOM_COMMANDS_CACHE = {}
DISABLED_OLD_COMMANDS = {}
_CACHE_LOADED = False

async def ensure_cache_loaded():
    global _CACHE_LOADED
    if _CACHE_LOADED:
        return
    try:
        CUSTOM_COMMANDS_CACHE.clear()
        DISABLED_OLD_COMMANDS.clear()
        async for doc in custom_commands_collection.find({}):
            cid = doc.get("chat_id")
            old_c = doc.get("old_cmd")
            new_c = doc.get("new_cmd")
            is_sc = doc.get("is_shortcut", False)
            if cid is not None and old_c and new_c:
                if cid not in CUSTOM_COMMANDS_CACHE:
                    CUSTOM_COMMANDS_CACHE[cid] = {}
                CUSTOM_COMMANDS_CACHE[cid][new_c] = old_c
                # إذا كان الأمر تم تغييره عبر (تغيير امر) وليس مجرد اختصار، يتم تعطيل الأمر القديم
                if not is_sc:
                    if cid not in DISABLED_OLD_COMMANDS:
                        DISABLED_OLD_COMMANDS[cid] = set()
                    DISABLED_OLD_COMMANDS[cid].add(old_c)
        _CACHE_LOADED = True
    except Exception as e:
        print(f"Error loading custom commands cache: {e}")


async def is_authorized(chat_id: int, user_id: int) -> bool:
    if not user_id:
        return False
    if user_id in [OWNER_ID, zombie_id]:
        return True
    try:
        if await is_main_developer(user_id) or await is_sub_developer(user_id):
            return True
    except Exception:
        pass
    try:
        if await is_group_creator(chat_id, user_id) or await is_group_owner(chat_id, user_id):
            return True
    except Exception:
        pass
    return False


# ─────────────────────────────────────────────────────────────
# 1. المعترض الذكي (Interceptor): يعمل بأولوية قصوى قبل أي هاندلر
# ─────────────────────────────────────────────────────────────
MANAGEMENT_COMMANDS = {
    "تغيير امر", "تغير امر", "تبديل امر", "ترتيب الاوامر", "ترتيب الأوامر",
    "الاوامر المغيرة", "الاوامر المغيره", "الاوامر المعدلة", "الاوامر المعدله",
    "حذف تغيير امر", "حذف امر", "حذف تغير امر", "مسح تغيير امر",
    "استرجاع الاوامر", "استرجاع الأوامر", "تصفير الاوامر", "تصفير الأوامر", "مسح الاوامر المغيرة"
}

@app.on_message(filters.group & filters.text, group=-100)
async def custom_commands_interceptor(client: Client, message: Message):
    if not message.text:
        return
    if not _CACHE_LOADED:
        await ensure_cache_loaded()

    chat_id = message.chat.id
    chat_map = CUSTOM_COMMANDS_CACHE.get(chat_id)
    disabled_set = DISABLED_OLD_COMMANDS.get(chat_id, set())

    if not chat_map and not disabled_set:
        return

    text = message.text.strip()
    first_two = " ".join(text.split()[:2]) if len(text.split()) >= 2 else text
    if text in MANAGEMENT_COMMANDS or first_two in MANAGEMENT_COMMANDS:
        return

    prefixes = ["", "/", "!", ".", "• ", "#"]

    # 1. إذا كان النص يطابق بديل أو اختصار: نقوم بتبديله للأمر الأصلي فوراً
    if chat_map:
        for new_cmd, old_cmd in chat_map.items():
            matched = False
            for p in prefixes:
                p_new = f"{p}{new_cmd}"
                if text == p_new:
                    message.text = f"{p}{old_cmd}"
                    matched = True
                    break
                elif text.startswith(f"{p_new} "):
                    rest = text[len(p_new):]
                    message.text = f"{p}{old_cmd}{rest}"
                    matched = True
                    break
            if matched:
                return

    # 2. إذا كان الأمر قديم وتم تغييره كلياً عبر (تغيير امر) وليس مجرد اختصار: يتم إيقافه
    if disabled_set:
        for old_cmd in disabled_set:
            for p in prefixes:
                p_old = f"{p}{old_cmd}"
                if text == p_old or text.startswith(f"{p_old} "):
                    message.stop_propagation()


# ─────────────────────────────────────────────────────────────
# 2. أمر تغيير أمر (تفاعلي أو مباشر بدقة regex)
# ─────────────────────────────────────────────────────────────
@app.on_message(filters.regex(r"^(تغيير امر|تغير امر|تبديل امر|امر|أمر)(?:\s+(.+))?$") & filters.group, group=7410885)
async def change_command_cmd(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else None
    if not user_id:
        return
    chat_id = message.chat.id

    is_sub = await checkg_member_status(user_id, message)
    if not is_sub:
        return

    if not await is_authorized(chat_id, user_id):
        return await message.reply_text(
            f"<blockquote><b>{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام هذا الأمر\n{emojis.cross_short()}</b></blockquote>"
        )

    # فحص إذا تم إرسال الأمر مع البارامترات: مثلاً "تغيير امر سورس المصنع" أو "امر سورس المصنع"
    args = message.matches[0].group(2) if message.matches else None
    if args:
        text_parts = args.strip().split()
        if len(text_parts) >= 2:
            old_cmd = text_parts[0].strip()
            new_cmd = text_parts[1].strip()
        else:
            old_cmd = text_parts[0].strip()
            ask2 = await zom_ask(
                client,
                message,
                f"<blockquote><b>{emojis.bullet()} حسناً، أرسل الآن الأمر الجديد البديل لـ ‹ <code>{old_cmd}</code> ›\n{emojis.idea()}</b></blockquote>",
                timeout=60
            )
            if not ask2 or not ask2.text:
                return
            new_cmd = ask2.text.strip()
            if new_cmd in ["الغاء", "إلغاء"]:
                return await message.reply_text(f"<blockquote><b>{emojis.bullet()} تم إلغاء العملية بنجاح\n{emojis.check_short()}</b></blockquote>")
    else:
        # الطريقة التفاعلية: سؤال خطوة بخطوة عند إرسال "امر" أو "تغيير امر" فقط
        ask1 = await zom_ask(
            client,
            message,
            f"<blockquote><b>{emojis.bullet()} أرسل الآن الأمر القديم المراد تغييره (مثال: سورس أو ايدي أو كشف)\n{emojis.note()}</b></blockquote>",
            timeout=60
        )
        if not ask1 or not ask1.text:
            return

        old_cmd = ask1.text.strip()
        if old_cmd in ["الغاء", "إلغاء"]:
            return await message.reply_text(f"<blockquote><b>{emojis.bullet()} تم إلغاء العملية بنجاح\n{emojis.check_short()}</b></blockquote>")

        ask2 = await zom_ask(
            client,
            message,
            f"<blockquote><b>{emojis.bullet()} حسناً، أرسل الآن الأمر الجديد البديل لـ ‹ <code>{old_cmd}</code> ›\n{emojis.idea()}</b></blockquote>",
            timeout=60
        )
        if not ask2 or not ask2.text:
            return

        new_cmd = ask2.text.strip()
        if new_cmd in ["الغاء", "إلغاء"]:
            return await message.reply_text(f"<blockquote><b>{emojis.bullet()} تم إلغاء العملية بنجاح\n{emojis.check_short()}</b></blockquote>")

    if old_cmd == new_cmd:
        return await message.reply_text(
            f"<blockquote><b>{emojis.bullet()} الأمر الجديد هو نفس الأمر القديم!\n{emojis.cross_short()}</b></blockquote>"
        )

    # الحفظ في قاعدة البيانات والكاش كأمر مستبدل (تعطيل القديم وتفعيل الجديد)
    await custom_commands_collection.update_one(
        {"chat_id": chat_id, "new_cmd": new_cmd},
        {"$set": {"chat_id": chat_id, "old_cmd": old_cmd, "new_cmd": new_cmd, "is_shortcut": False}},
        upsert=True
    )

    if chat_id not in CUSTOM_COMMANDS_CACHE:
        CUSTOM_COMMANDS_CACHE[chat_id] = {}
    CUSTOM_COMMANDS_CACHE[chat_id][new_cmd] = old_cmd

    if chat_id not in DISABLED_OLD_COMMANDS:
        DISABLED_OLD_COMMANDS[chat_id] = set()
    DISABLED_OLD_COMMANDS[chat_id].add(old_cmd)

    await message.reply_text(
        f"<blockquote><b>{emojis.check()} تم تغيير الأمر بنجاح!\n"
        f"{emojis.bullet()} من الآن عند كتابة: ‹ <code>{new_cmd}</code> ›\n"
        f"{emojis.bullet()} سيعمل تلقائياً كأمر: ‹ <code>{old_cmd}</code> ›\n"
        f"√</b></blockquote>"
    )


# ─────────────────────────────────────────────────────────────
# 3. عرض الأوامر المغيرة في الجروب
# ─────────────────────────────────────────────────────────────
@app.on_message(filters.regex(r"^(الاوامر المغيرة|الاوامر المغيره|الاوامر المعدلة|الاوامر المعدله)$") & filters.group, group=7410886)
async def list_custom_commands(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else None
    if not user_id:
        return
    chat_id = message.chat.id

    is_sub = await checkg_member_status(user_id, message)
    if not is_sub:
        return

    if not _CACHE_LOADED:
        await ensure_cache_loaded()

    chat_map = CUSTOM_COMMANDS_CACHE.get(chat_id, {})
    if not chat_map:
        return await message.reply_text(
            f"<blockquote><b>{emojis.bullet()} لا توجد أي أوامر مغيرة في هذه المجموعة حالياً\n{emojis.check_short()}</b></blockquote>"
        )

    out = f"<blockquote><b>قائمة الأوامر المغيرة في المجموعة {emojis.gear()}</b></blockquote>\n\n"
    idx = 1
    for new_c, old_c in chat_map.items():
        out += f"<b>{idx} ↤</b> ‹ <code>{new_c}</code> › ⇜ أصله: ‹ <code>{old_c}</code> ›\n"
        idx += 1

    out += f"\n<blockquote><b>⇜ لإلغاء أي أمر أرسل: ‹ <code>حذف تغيير امر</code> ›</b></blockquote>"
    await message.reply_text(out)


# ─────────────────────────────────────────────────────────────
# 4. أمر حذف تغيير أمر معين
# ─────────────────────────────────────────────────────────────
@app.on_message(filters.regex(r"^(حذف تغيير امر|حذف امر|حذف تغير امر)(?:\s+(.+))?$") & filters.group, group=7410887)
async def delete_custom_command(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else None
    if not user_id:
        return
    chat_id = message.chat.id

    is_sub = await checkg_member_status(user_id, message)
    if not is_sub:
        return

    if not await is_authorized(chat_id, user_id):
        return await message.reply_text(
            f"<blockquote><b>{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام هذا الأمر\n{emojis.cross_short()}</b></blockquote>"
        )

    if not _CACHE_LOADED:
        await ensure_cache_loaded()

    text_parts = message.text.strip().split(None, 3)
    if len(text_parts) >= 4 and text_parts[0] in ["حذف", "مسح"] and text_parts[1] in ["تغيير", "تغير"] and text_parts[2] == "امر":
        target_cmd = text_parts[3].strip()
    else:
        ask = await zom_ask(
            client,
            message,
            f"<blockquote><b>{emojis.bullet()} أرسل الآن الأمر الجديد الذي تريد حذفه وإرجاعه للأصل\n{emojis.note()}</b></blockquote>",
            timeout=60
        )
        if not ask or not ask.text:
            return
        target_cmd = ask.text.strip()
        if target_cmd in ["الغاء", "إلغاء"]:
            return await message.reply_text(f"<blockquote><b>{emojis.bullet()} تم إلغاء العملية بنجاح\n{emojis.check_short()}</b></blockquote>")

    chat_map = CUSTOM_COMMANDS_CACHE.get(chat_id, {})
    if target_cmd not in chat_map:
        return await message.reply_text(
            f"<blockquote><b>{emojis.bullet()} الأمر ‹ <code>{target_cmd}</code> › غير موجود ضمن الأوامر المغيرة!\n{emojis.cross_short()}</b></blockquote>"
        )

    old_cmd = chat_map.pop(target_cmd)
    if chat_id in DISABLED_OLD_COMMANDS:
        DISABLED_OLD_COMMANDS[chat_id].discard(old_cmd)
    await custom_commands_collection.delete_one({"chat_id": chat_id, "new_cmd": target_cmd})

    await message.reply_text(
        f"<blockquote><b>{emojis.check()} تم حذف التغيير بنجاح!\n"
        f"{emojis.bullet()} عاد الأمر ‹ <code>{old_cmd}</code> › إلى حالته الأصلية.\n√</b></blockquote>"
    )


# ─────────────────────────────────────────────────────────────
# 5. استرجاع وتصفير كافة الأوامر المغيرة
# ─────────────────────────────────────────────────────────────
@app.on_message(filters.regex(r"^(استرجاع الاوامر|استرجاع الأوامر|تصفير الاوامر|تصفير الأوامر|مسح الاوامر المغيرة)$") & filters.group, group=7410888)
async def reset_all_custom_commands(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else None
    if not user_id:
        return
    chat_id = message.chat.id

    is_sub = await checkg_member_status(user_id, message)
    if not is_sub:
        return

    if not await is_authorized(chat_id, user_id):
        return await message.reply_text(
            f"<blockquote><b>{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام هذا الأمر\n{emojis.cross_short()}</b></blockquote>"
        )

    CUSTOM_COMMANDS_CACHE.pop(chat_id, None)
    DISABLED_OLD_COMMANDS.pop(chat_id, None)
    await custom_commands_collection.delete_many({"chat_id": chat_id})

    await message.reply_text(
        f"<blockquote><b>{emojis.check()} تم استرجاع وتصفير جميع الأوامر المغيرة بنجاح!\n"
        f"{emojis.bullet()} جميع أوامر البوت تعمل الآن بأسماءها الافتراضية.\n√</b></blockquote>"
    )


# ─────────────────────────────────────────────────────────────
# 6. أمر ترتيب الأوامر (تطبيق الاختصارات الافتراضية)
# ─────────────────────────────────────────────────────────────
@app.on_message(filters.regex(r"^(ترتيب الاوامر|ترتيب الأوامر)$") & filters.group, group=7410889)
async def setup_default_shortcuts(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else None
    if not user_id:
        return
    chat_id = message.chat.id

    is_sub = await checkg_member_status(user_id, message)
    if not is_sub:
        return

    if not await is_authorized(chat_id, user_id):
        return await message.reply_text(
            f"<blockquote><b>{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام هذا الأمر\n{emojis.cross_short()}</b></blockquote>"
        )

    if chat_id not in CUSTOM_COMMANDS_CACHE:
        CUSTOM_COMMANDS_CACHE[chat_id] = {}

    for new_cmd, old_cmd in DEFAULT_SHORTCUTS.items():
        CUSTOM_COMMANDS_CACHE[chat_id][new_cmd] = old_cmd
        if chat_id in DISABLED_OLD_COMMANDS:
            DISABLED_OLD_COMMANDS[chat_id].discard(old_cmd)
        await custom_commands_collection.update_one(
            {"chat_id": chat_id, "new_cmd": new_cmd},
            {"$set": {"chat_id": chat_id, "old_cmd": old_cmd, "new_cmd": new_cmd, "is_shortcut": True}},
            upsert=True
        )

    response_text = (
        "<b><blockquote>⌔︙تم ترتيب الاوامر بالشكل التالي ~</blockquote></b>\n\n"
        "⌔︙ايدي - ‹ ا › .\n"
        "⌔︙رفع مميز - ‹ م › .\n"
        "⌔︙رفع ادمن - ‹ اد › .\n"
        "⌔︙رفع مدير - ‹ مد › .\n"
        "⌔︙رفع منشئ - ‹ من › .\n"
        "⌔︙رفع منشئ الاساسي - ‹ اس › .\n"
        "⌔︙رفع مطور - ‹ مط › .\n"
        "⌔︙رفع مطور ثانوي - ‹ ثانوي › .\n"
        "⌔︙تنزيل الكل بالرد - ‹ تك › .\n"
        "⌔︙تعطيل الايدي بالصوره - ‹ تعط › .\n"
        "⌔︙تفعيل الايدي بالصوره - ‹ تفع › .\n"
        "⌔︙تغيير الايدي - ‹ تغ › .\n"
        "⌔︙تنزيل جميع الرتب - ‹ تنز › .\n"
        "⌔︙قفل الاشعارات - ‹ قق › .\n"
        "⌔︙فتح الاشعارات - ‹ فف › .\n"
        "⌔︙الرابط - ‹ ر › .\n"
        "⌔︙الردود - ‹ رر › .\n"
        "⌔︙تثبيت - ‹ ث › .\n"
        "⌔︙كشف - ‹ ك › .\n"
        "⌔︙تاك - ‹ تت › .\n"
        "⌔︙تاك للكل - ‹ تكك › .\n"
        "⌔︙رفع القيود - ‹ رف › .\n"
        "⌔︙الغاء حظر - ‹ الغ › .\n"
        "⌔︙مسح المكتومين - ‹ ،، › .\n"
        "⌔︙اضف رد - ‹ رد › .\n"
        "⌔︙مسح رد - ‹ مر › .\n"
        "⌔︙اضف امر - ‹ امر › .\n"
        "⌔︙مسح سحكاتي - ‹ مس › .\n"
        "⌔︙مسح رسائلي - ‹ رس › .\n"
        "⌔︙غنيلي - ‹ غ › .\n"
        "⌔︙اغنيه - ‹ غغ › .\n"
        "⌔︙شعر - ‹ ش › .\n"
        "⌔︙قصيده - ‹ ق › .\n"
        "⌔︙نقاطي - ‹ ن › .\n"
        "⌔︙اسالني - ‹ س › .\n"
        "⌔︙لغز - ‹ ل › .\n"
        "⌔︙معاني - ‹ مع › .\n"
        "⌔︙حزوره - ‹ ح › .\n"
        "⌔︙صورتي - ‹ ص › .\n"
        "⌔︙نداء - ‹ ند › .\n"
        "⌔︙ميوزك - ‹ مي › ."
    )
    await message.reply_text(response_text)
