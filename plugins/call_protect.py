"""
نظام حماية المكالمات الصوتية والمرئية (Call Protection System)
يعمل بالكامل بنظام الأحداث اللحظية (Event-Driven Architecture) مع حوض المكالمات النشطة فقط (Active Calls Pool).

الميزات:
- استجابة فورية للأحداث (انضمام، فتح كاميرا، مشاركة شاشة) عبر الـ MTProto Raw Updates في جزء من الثانية.
- خمول تام (0% استهلاك و 0% طلبات شبكة) للجروبات التي لا تحتوي على مكالمات مفتوحة.
- حماية من الـ FloodWait حتى لو كان البوت مفعلاً في مئات المجموعات.
- حماية من الأسماء الطويلة (> 25 حرف).
- منع فتح الكاميرا ومشاركة الشاشة.
- منع الانضمام عبر القنوات.
- منع انضمام أعضاء من خارج المجموعة.
- خيارات عقوبات متعددة: (طرد من الكول، كتم في الكول، طرد من المجموعة، حظر من المجموعة، كتم في المجموعة).
- لوحة تحكم عصرية متوافقة مع التصميم المطلوب مع قائمة المحظورين وإمكانية مسحها.
"""

import asyncio
import time
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any, Set

from pyrogram import Client, filters, enums, raw, types
from pyrogram.handlers import RawUpdateHandler
from pyrogram.types import (
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    CallbackQuery,
    Message,
    ChatPermissions,
    ChatPrivileges,
    LinkPreviewOptions,
)
from pyrogram.enums import ChatType, ChatMemberStatus, ButtonStyle
from pyrogram.errors import UserNotParticipant, FloodWait

from config import OWNER_ID, zombie_id, BOT_NAME, channel_source
from zombie import app, db
from zombie.core.userbot import userbot
from zombie.core.mongo import mongo
from zombie.core.permissions import is_admin_or_higher
from zombie.helpers import buttons, emojis


# =====================================================================
# Database & In-Memory Event State Caches
# =====================================================================

call_prot_col = mongo.db["call_protection"]

call_protection_cache: Dict[int, dict] = {}
recent_actions: Dict[Tuple[int, int], float] = {}   # (chat_id, target_id) -> timestamp
active_calls_cache: Dict[int, int] = {}             # chat_id -> call_id
call_to_chat_cache: Dict[int, int] = {}             # call_id -> chat_id
call_full_cache: Dict[int, Tuple[Any, float]] = {}  # chat_id -> (call_obj, timestamp)
active_chats_in_call: Set[int] = set()              # الجروبات التي لديها مكالمة نشطة حالياً فقط
last_check_time: Dict[int, float] = {}              # chat_id -> timestamp لمنع تكرار الفحص اللحظي (Debouncing)
_handlers_registered_clients: Set[int] = set()      # حسابات المساعد المسجل عليها معالج الأحداث الخام
panel_owners: Dict[int, int] = {}                   # message_id -> user_id لصاحب أمر لوحة الكول
unmuted_participants: Set[Tuple[int, int]] = set()  # (chat_id, user_id) للأعضاء الذين تم فك كتمهم تلقائياً

DEFAULT_SETTINGS = {
    "enabled": False,         # حماية المكالمة: معطلة
    "long_names": False,      # الأسماء الطويلة: معطل
    "camera": False,          # فتح الكاميرا: معطل
    "channels": False,        # الانضمام بواسطة قناة: معطل
    "outsiders": False,       # اعضاء خارج المجموعة: معطل
    "auto_unmute": False,     # السماح بالتحدث التلقائي: معطل
    "punishment": "طرد من الكول",
    "banned_users": [],
}


async def get_call_protect_settings(chat_id: int) -> dict:
    """جلب إعدادات حماية المكالمة للشات من الكاش أو قاعدة البيانات."""
    if chat_id in call_protection_cache:
        return call_protection_cache[chat_id]

    doc = await call_prot_col.find_one({"_id": chat_id})
    if not doc:
        settings = dict(DEFAULT_SETTINGS)
        settings["_id"] = chat_id
        await call_prot_col.insert_one(settings)
    else:
        settings = {**DEFAULT_SETTINGS, **doc}

    call_protection_cache[chat_id] = settings
    return settings


async def update_call_protect_settings(chat_id: int, updates: dict):
    """تحديث إعدادات حماية المكالمة للشات في الكاش وقاعدة البيانات."""
    if chat_id in call_protection_cache:
        call_protection_cache[chat_id].update(updates)
    else:
        current = await get_call_protect_settings(chat_id)
        current.update(updates)
        call_protection_cache[chat_id] = current

    await call_prot_col.update_one({"_id": chat_id}, {"$set": updates}, upsert=True)


# =====================================================================
# UI & Keyboard Markup Builders
# =====================================================================

ICON_GREEN = 5875373479762597696
ICON_RED = 6179128006615765757


def build_call_protect_text() -> str:
    """نص لوحة التحكم الرئيسي."""
    channel_user = channel_source or "source_zero1"
    return (
        f"<b><blockquote>بوت ميوزك تشغيل اغاني - {BOT_NAME}\n"
        f"@{channel_user} .\n"
        f"حمايه الكول</blockquote></b>\n\n"
        f"<b>⇜ حماية المكالمة :</b>\n"
        f"<b>⇜ اختار الاعداد المناسب</b>\n"
    )


def build_call_protect_markup(chat_id: int, settings: dict) -> InlineKeyboardMarkup:
    """أزرار لوحة التحكم الرئيسية مع أيقونات التيليجرام المميزة (icon_custom_emoji_id) وألوان أخضر/أحمر."""
    enabled = settings.get("enabled", False)
    long_names = settings.get("long_names", False)
    camera = settings.get("camera", False)
    channels = settings.get("channels", False)
    outsiders = settings.get("outsiders", False)

    # 1. زر الحماية الرئيسي
    main_style = ButtonStyle.SUCCESS if enabled else ButtonStyle.DANGER
    main_icon = ICON_GREEN if enabled else ICON_RED
    main_status = "مفعلة" if enabled else "معطلة"
    btn_main = InlineKeyboardButton(
        f"حماية المكالمة: {main_status}",
        callback_data=f"cp_toggle_main_{chat_id}",
        style=main_style,
        icon_custom_emoji_id=main_icon,
    )

    # 2. الأسماء الطويلة
    ln_style = ButtonStyle.SUCCESS if long_names else ButtonStyle.DANGER
    ln_icon = ICON_GREEN if long_names else ICON_RED
    ln_status = "مفعل" if long_names else "معطل"
    btn_names_status = InlineKeyboardButton(
        ln_status,
        callback_data=f"cp_toggle_longnames_{chat_id}",
        style=ln_style,
        icon_custom_emoji_id=ln_icon,
    )
    btn_names_title = InlineKeyboardButton(
        "الأسماء الطويلة",
        callback_data=f"cp_toggle_longnames_{chat_id}",
        style=ln_style,
    )

    # 3. فتح الكاميرا ومشاركة الشاشة
    cam_style = ButtonStyle.SUCCESS if camera else ButtonStyle.DANGER
    cam_icon = ICON_GREEN if camera else ICON_RED
    cam_status = "مفعل" if camera else "معطل"
    btn_cam_status = InlineKeyboardButton(
        cam_status,
        callback_data=f"cp_toggle_camera_{chat_id}",
        style=cam_style,
        icon_custom_emoji_id=cam_icon,
    )
    btn_cam_title = InlineKeyboardButton(
        "فتح الكاميرا",
        callback_data=f"cp_toggle_camera_{chat_id}",
        style=cam_style,
    )

    # 4. الانضمام بواسطة قناة
    ch_style = ButtonStyle.SUCCESS if channels else ButtonStyle.DANGER
    ch_icon = ICON_GREEN if channels else ICON_RED
    ch_status = "مفعل" if channels else "معطل"
    btn_chan_status = InlineKeyboardButton(
        ch_status,
        callback_data=f"cp_toggle_channels_{chat_id}",
        style=ch_style,
        icon_custom_emoji_id=ch_icon,
    )
    btn_chan_title = InlineKeyboardButton(
        "الانضمام بواسطة قناة",
        callback_data=f"cp_toggle_channels_{chat_id}",
        style=ch_style,
    )

    # 5. أعضاء خارج المجموعة
    out_style = ButtonStyle.SUCCESS if outsiders else ButtonStyle.DANGER
    out_icon = ICON_GREEN if outsiders else ICON_RED
    out_status = "مفعل" if outsiders else "معطل"
    btn_out_status = InlineKeyboardButton(
        out_status,
        callback_data=f"cp_toggle_outsiders_{chat_id}",
        style=out_style,
        icon_custom_emoji_id=out_icon,
    )
    btn_out_title = InlineKeyboardButton(
        "اعضاء خارج المجموعة",
        callback_data=f"cp_toggle_outsiders_{chat_id}",
        style=out_style,
    )

    # 6. العقوبة والمحظورين والإغلاق
    btn_punish = InlineKeyboardButton(
        "• اختيار العقوبه •",
        callback_data=f"cp_menu_punish_{chat_id}",
        style=ButtonStyle.PRIMARY,
    )

    btn_banned = InlineKeyboardButton(
        "- المحظورين -",
        callback_data=f"cp_menu_banned_{chat_id}",
        style=ButtonStyle.PRIMARY,
    )

    btn_close = InlineKeyboardButton(
        "إغلاق ✘",
        callback_data=f"cp_close_{chat_id}",
        style=ButtonStyle.DANGER,
    )

    return InlineKeyboardMarkup([
        [btn_main],
        [btn_names_status, btn_names_title],
        [btn_cam_status, btn_cam_title],
        [btn_chan_status, btn_chan_title],
        [btn_out_status, btn_out_title],
        [btn_punish],
        [btn_banned],
        [btn_close],
    ])


def build_punishment_markup(chat_id: int, current_punish: str) -> InlineKeyboardMarkup:
    """أزرار قائمة تحديد العقوبة مع وضع ICON_GREEN للعقوبة المختارة وبدون إيموجي للبقية."""
    options = [
        "طرد من الكول",
        "كتم في الكول",
        "طرد من المجموعة",
        "حظر من المجموعة",
        "كتم في المجموعة",
    ]
    buttons = []
    for opt in options:
        is_selected = (opt == current_punish)
        buttons.append([
            InlineKeyboardButton(
                text=opt,
                callback_data=f"cp_set_punish_{chat_id}_{opt}",
                style=ButtonStyle.SUCCESS if is_selected else ButtonStyle.PRIMARY,
                icon_custom_emoji_id=ICON_GREEN if is_selected else None,
            )
        ])
    buttons.append([
        InlineKeyboardButton("« رجوع", callback_data=f"cp_back_main_{chat_id}", style=ButtonStyle.PRIMARY)
    ])
    return InlineKeyboardMarkup(buttons)


def build_banned_markup(chat_id: int) -> InlineKeyboardMarkup:
    """أزرار قائمة المحظورين مع تلوين زر المسح بالأحمر."""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🗑 مسح المحظورين", callback_data=f"cp_clear_banned_{chat_id}", style=ButtonStyle.DANGER)],
        [InlineKeyboardButton("« رجوع", callback_data=f"cp_back_main_{chat_id}", style=ButtonStyle.PRIMARY)],
    ])


def build_assistant_promotion_prompt(chat_id: int, ub_mention: str, ub_id: int, action: str) -> Tuple[str, InlineKeyboardMarkup]:
    """تجهيز رسالة طلب رفع الحساب المساعد مع زر الترقية المباشر وتنسيق blockquote وأيقونات مميزة."""
    channel_user = channel_source or "source_zero1"

    msg_text = (
        f"<b><blockquote>بوت ميوزك تشغيل اغاني - {BOT_NAME}\n"
        f"@{channel_user} .\n"
        f"تنبيه ترقية الحساب المساعد ⚠️</blockquote></b>\n\n"
        f"<b>⇜ الحساب المساعد:</b> {ub_mention}\n"
        f"<b>⇜ الحالة:</b> <code>يحتاج إلى رتبة مشرف ❌</code>\n\n"
    )

    btn_promote = InlineKeyboardButton(
        text="رفع المساعد مشرفاً الآن",
        callback_data=f"cp_promote_ub_{chat_id}_{action}",
        style=ButtonStyle.SUCCESS,
        icon_custom_emoji_id=ICON_GREEN,
    )
    btn_close = InlineKeyboardButton(
        text="إغلاق ✘",
        callback_data=f"cp_close_{chat_id}",
        style=ButtonStyle.DANGER,
    )
    markup = InlineKeyboardMarkup([[btn_promote], [btn_close]])
    return msg_text, markup


def build_assistant_promotion_rich(chat_id: int, ub_name: str, ub_id: int, action: str) -> types.InputRichMessage:
    btn_promote = types.RichMessageButton(
        text="رفع المساعد مشرفاً الآن",
        callback_data=f"cp_promote_ub_{chat_id}_{action}",
        style=ButtonStyle.SUCCESS,
    )
    btn_close = types.RichMessageButton(
        text="إغلاق ✘",
        callback_data=f"cp_close_{chat_id}",
        style=ButtonStyle.DANGER,
    )
    blocks = [
        types.InputRichBlockBlockQuotation(
            blocks=[
                types.InputRichBlockParagraph(
                    text=[
                        types.RichTextCustomEmoji(str(emojis.IDS.WARNING), "⚠️"),
                        "   تنبيه ترقية الحساب المساعد",
                    ]
                )
            ]
        ),
        types.InputRichBlockParagraph(
            text=[
                types.RichTextBold("الحساب المساعد ⇜ "),
                types.RichTextUrl(text=ub_name, url=f"tg://user?id={ub_id}"),
            ]
        ),
        types.InputRichBlockParagraph(
            text=[
                types.RichTextCustomEmoji(str(emojis.IDS.CROSS), "❌"),
                "   ",
                types.RichTextBold("الحالة ⇜ "),
                "يحتاج إلى رتبة مشرف في المجموعة",
            ]
        ),
        types.InputRichBlockButtons(buttons=[btn_promote]),
        types.InputRichBlockButtons(buttons=[btn_close]),
    ]
    return types.InputRichMessage(blocks=blocks)


def build_call_protect_rich_message(chat_id: int, settings: dict) -> types.InputRichMessage:
    enabled = settings.get("enabled", False)
    long_names = settings.get("long_names", False)
    camera = settings.get("camera", False)
    channels = settings.get("channels", False)
    outsiders = settings.get("outsiders", False)
    punish = settings.get("punishment", "طرد من الكول")

    main_style = ButtonStyle.SUCCESS if enabled else ButtonStyle.DANGER
    main_icon = str(emojis.IDS.CHECK if enabled else emojis.IDS.CROSS)
    main_fb = "✅" if enabled else "❌"
    btn_main = types.RichMessageButton(
        text=[types.RichTextCustomEmoji(main_icon, main_fb), f"  حماية المكالمة: {'مفعلة' if enabled else 'معطلة'}"],
        callback_data=f"cp_toggle_main_{chat_id}",
        style=main_style,
    )

    ln_style = ButtonStyle.SUCCESS if long_names else ButtonStyle.DANGER
    ln_icon = str(emojis.IDS.CHECK if long_names else emojis.IDS.CROSS)
    ln_fb = "✅" if long_names else "❌"
    btn_ln = types.RichMessageButton(
        text=[types.RichTextCustomEmoji(ln_icon, ln_fb), f"  الأسماء الطويلة: {'مفعل' if long_names else 'معطل'}"],
        callback_data=f"cp_toggle_longnames_{chat_id}",
        style=ln_style,
    )

    cam_style = ButtonStyle.SUCCESS if camera else ButtonStyle.DANGER
    cam_icon = str(emojis.IDS.CHECK if camera else emojis.IDS.CROSS)
    cam_fb = "✅" if camera else "❌"
    btn_cam = types.RichMessageButton(
        text=[types.RichTextCustomEmoji(cam_icon, cam_fb), f"  فتح الكاميرا: {'مفعل' if camera else 'معطل'}"],
        callback_data=f"cp_toggle_camera_{chat_id}",
        style=cam_style,
    )

    ch_style = ButtonStyle.SUCCESS if channels else ButtonStyle.DANGER
    ch_icon = str(emojis.IDS.CHECK if channels else emojis.IDS.CROSS)
    ch_fb = "✅" if channels else "❌"
    btn_ch = types.RichMessageButton(
        text=[types.RichTextCustomEmoji(ch_icon, ch_fb), f"  الانضمام بقناة: {'مفعل' if channels else 'معطل'}"],
        callback_data=f"cp_toggle_channels_{chat_id}",
        style=ch_style,
    )

    out_style = ButtonStyle.SUCCESS if outsiders else ButtonStyle.DANGER
    out_icon = str(emojis.IDS.CHECK if outsiders else emojis.IDS.CROSS)
    out_fb = "✅" if outsiders else "❌"
    btn_out = types.RichMessageButton(
        text=[types.RichTextCustomEmoji(out_icon, out_fb), f"  خارج المجموعة: {'مفعل' if outsiders else 'معطل'}"],
        callback_data=f"cp_toggle_outsiders_{chat_id}",
        style=out_style,
    )

    btn_punish = types.RichMessageButton(
        text=[types.RichTextCustomEmoji(str(emojis.IDS.TARGET), "🎯"), "  اختيار العقوبة"],
        callback_data=f"cp_menu_punish_{chat_id}",
        style=ButtonStyle.PRIMARY,
    )
    btn_banned = types.RichMessageButton(
        text=[types.RichTextCustomEmoji(str(emojis.IDS.BAN), "🚫"), "  المحظورين"],
        callback_data=f"cp_menu_banned_{chat_id}",
        style=ButtonStyle.PRIMARY,
    )
    btn_close = types.RichMessageButton(
        text=[types.RichTextCustomEmoji(str(emojis.BTN.CLOSE), "❌"), "  إغلاق"],
        callback_data=f"cp_close_{chat_id}",
        style=ButtonStyle.DANGER,
    )

    blocks = [
        types.InputRichBlockBlockQuotation(
            blocks=[
                types.InputRichBlockParagraph(
                    text=[
                        types.RichTextCustomEmoji(str(emojis.IDS.SHIELD), "🛡"),
                        "   لوحة حماية المكالمات المرئية والصوتية",
                    ]
                )
            ]
        ),
        types.InputRichBlockParagraph(
            text=[
                types.RichTextCustomEmoji(str(emojis.IDS.CHECK if enabled else emojis.IDS.CROSS), "✅" if enabled else "❌"),
                "   ",
                types.RichTextBold("حالة الحماية ⇜ "),
                "مفعلة" if enabled else "معطلة",
            ]
        ),
        types.InputRichBlockParagraph(
            text=[
                types.RichTextCustomEmoji(str(emojis.IDS.TARGET), "🎯"),
                "   ",
                types.RichTextBold("العقوبة المختارة ⇜ "),
                f"{punish}",
            ]
        ),
        types.InputRichBlockParagraph(
            text=[
                types.RichTextCustomEmoji(str(emojis.IDS.INFO), "ℹ️"),
                "   ",
                types.RichTextBold("ملاحظة ⇜ "),
                "اضغط على الأزرار أدناه لتفعيل أو تعطيل الشروط",
            ]
        ),
        types.InputRichBlockButtons(buttons=[btn_main]),
        types.InputRichBlockButtons(buttons=[btn_ln, btn_cam]),
        types.InputRichBlockButtons(buttons=[btn_ch, btn_out]),
        types.InputRichBlockButtons(buttons=[btn_punish, btn_banned]),
        types.InputRichBlockButtons(buttons=[btn_close]),
    ]
    return types.InputRichMessage(blocks=blocks)


def build_punishment_rich_message(chat_id: int, current_punish: str) -> types.InputRichMessage:
    options = [
        "طرد من الكول",
        "كتم في الكول",
        "طرد من المجموعة",
        "حظر من المجموعة",
        "كتم في المجموعة",
    ]
    button_rows = []
    for opt in options:
        is_selected = (opt == current_punish)
        btn_text = [types.RichTextCustomEmoji(str(emojis.IDS.CHECK), "✅"), f"  {opt}"] if is_selected else opt
        btn = types.RichMessageButton(
            text=btn_text,
            callback_data=f"cp_set_punish_{chat_id}_{opt}",
            style=ButtonStyle.SUCCESS if is_selected else ButtonStyle.PRIMARY,
        )
        button_rows.append(types.InputRichBlockButtons(buttons=[btn]))

    btn_back = types.RichMessageButton(
        text=[types.RichTextCustomEmoji(str(emojis.IDS.BACK), "↩"), "  رجوع"],
        callback_data=f"cp_back_main_{chat_id}",
        style=ButtonStyle.DEFAULT,
    )
    button_rows.append(types.InputRichBlockButtons(buttons=[btn_back]))

    blocks = [
        types.InputRichBlockBlockQuotation(
            blocks=[
                types.InputRichBlockParagraph(
                    text=[
                        types.RichTextCustomEmoji(str(emojis.IDS.LOCK), "🔒"),
                        "   تحديد عقوبة المخالفين في المكالمة",
                    ]
                )
            ]
        ),
        types.InputRichBlockParagraph(
            text=[
                types.RichTextCustomEmoji(str(emojis.IDS.TARGET), "🎯"),
                "   ",
                types.RichTextBold("العقوبة المحددة حالياً ⇜ "),
                f"{current_punish}",
            ]
        ),
    ]
    blocks.extend(button_rows)
    return types.InputRichMessage(blocks=blocks)


def build_banned_rich_message(chat_id: int, banned_list: list) -> types.InputRichMessage:
    btn_clear = types.RichMessageButton(
        text=[types.RichTextCustomEmoji(str(emojis.IDS.DELETE), "🗑"), "  مسح المحظورين"],
        callback_data=f"cp_clear_banned_{chat_id}",
        style=ButtonStyle.DANGER,
    )
    btn_back = types.RichMessageButton(
        text=[types.RichTextCustomEmoji(str(emojis.IDS.BACK), "↩"), "  رجوع"],
        callback_data=f"cp_back_main_{chat_id}",
        style=ButtonStyle.DEFAULT,
    )

    if not banned_list:
        content_block = types.InputRichBlockParagraph(
            text=[types.RichTextItalic("لا يوجد مستخدمون محظورون حالياً في هذه المجموعة.")]
        )
    else:
        desc_lines = []
        for idx, item in enumerate(reversed(banned_list[-15:]), 1):
            name = item.get("name", "مستخدم")
            reason = item.get("reason", "مخالفة")
            punish = item.get("punishment", "طرد")
            date = item.get("date", "")
            desc_lines.append(f"{idx}- {name} ({reason} | {punish}) [{date}]")
        content_block = types.InputRichBlockExpandableBlockQuotation(
            text="\n".join(desc_lines)
        )

    blocks = [
        types.InputRichBlockBlockQuotation(
            blocks=[
                types.InputRichBlockParagraph(
                    text=[
                        types.RichTextCustomEmoji(str(emojis.IDS.BAN), "🚫"),
                        "   قائمة المحظورين من المكالمة",
                    ]
                )
            ]
        ),
        content_block,
        types.InputRichBlockButtons(buttons=[btn_clear]),
        types.InputRichBlockButtons(buttons=[btn_back]),
    ]
    return types.InputRichMessage(blocks=blocks)


def build_unmute_rich_message(chat_id: int, new_state: bool) -> types.InputRichMessage:
    status_icon = str(emojis.IDS.CHECK if new_state else emojis.IDS.CROSS)
    status_fb = "🟢" if new_state else "🔴"
    status_text = "مفعل" if new_state else "معطل"
    status_desc = (
        "سيتم الآن فك كتم أي عضو ينضم للمكالمة تلقائياً في القناة/المجموعة والسماح له بالتحدث فوراً."
        if new_state
        else "تم إيقاف فك الكتم التلقائي للمنضمين في المكالمة."
    )
    btn_toggle = types.RichMessageButton(
        text=[types.RichTextCustomEmoji(status_icon, status_fb), f"  {'تعطيل' if new_state else 'تفعيل'} السماح بالتحدث"],
        callback_data=f"cp_toggle_unmute_{chat_id}",
        style=ButtonStyle.DANGER if new_state else ButtonStyle.SUCCESS,
    )
    btn_close = types.RichMessageButton(
        text=[types.RichTextCustomEmoji(str(emojis.BTN.CLOSE), "❌"), "  إغلاق"],
        callback_data=f"cp_close_{chat_id}",
        style=ButtonStyle.DANGER,
    )
    blocks = [
        types.InputRichBlockBlockQuotation(
            blocks=[
                types.InputRichBlockParagraph(
                    text=[
                        types.RichTextCustomEmoji(str(emojis.IDS.MIC), "🎙"),
                        "   السماح بالتحدث في المكالمة",
                    ]
                )
            ]
        ),
        types.InputRichBlockParagraph(
            text=[
                types.RichTextCustomEmoji(status_icon, status_fb),
                "   ",
                types.RichTextBold("الحالة ⇜ "),
                status_text,
            ]
        ),
        types.InputRichBlockParagraph(
            text=[
                types.RichTextCustomEmoji(str(emojis.IDS.INFO), "ℹ️"),
                "   ",
                types.RichTextBold("التفاصيل ⇜ "),
                status_desc,
            ]
        ),
        types.InputRichBlockButtons(buttons=[btn_toggle]),
        types.InputRichBlockButtons(buttons=[btn_close]),
    ]
    return types.InputRichMessage(blocks=blocks)


async def render_unmute_panel(client: Client, chat_id: int, message_or_query: Any, new_state: bool):
    """عرض أو تحديث لوحة السماح بالتحدث بنظام Rich إذا كان مفعلاً، أو InlineKeyboardMarkup كـ Fallback."""
    rich_on = await db.is_rich_media()
    channel_user = channel_source or "source_zero1"
    status_str = '<tg-emoji emoji-id="5875373479762597696">🟢</tg-emoji>' if new_state else '<tg-emoji emoji-id="6179128006615765757">🔴</tg-emoji>'
    status_desc = (
        "سيتم الآن فك كتم أي عضو ينضم للمكالمة تلقائياً في القناة/المجموعة والسماح له بالتحدث فوراً."
        if new_state
        else "تم إيقاف فك الكتم التلقائي للمنضمين في المكالمة."
    )
    owner_id = panel_owners.get(getattr(message_or_query, "id", None) if not isinstance(message_or_query, CallbackQuery) else message_or_query.message.id)

    if rich_on:
        try:
            rich_msg = build_unmute_rich_message(chat_id, new_state)
            if isinstance(message_or_query, CallbackQuery):
                sent_msg = await buttons.update_rich_message(
                    client, message_or_query.message, rich_msg, callback_query=message_or_query
                )
                if owner_id and sent_msg:
                    panel_owners[sent_msg.id] = owner_id
                await message_or_query.answer()
                return sent_msg
            else:
                sent_msg = await client.send_rich_message(chat_id=chat_id, rich_message=rich_msg)
                if owner_id and sent_msg:
                    panel_owners[sent_msg.id] = owner_id
                return sent_msg
        except Exception as e:
            print(f"[render_unmute_panel] Rich fallback: {e}")

    # Fallback
    msg_text = (
        f"<b><blockquote>بوت ميوزك تشغيل اغاني - {BOT_NAME}\n"
        f"@{channel_user} .\n"
        f"السماح بالتحدث في المكالمة</blockquote></b>\n\n"
        f"<b>⇜ الحالة:</b> <code>{status_str}</code>\n"
        f"<b>⇜ التفاصيل:</b> <i>{status_desc}</i>"
    )
    btn_toggle = InlineKeyboardButton(
        text="تعطيل السماح بالتحدث" if new_state else "تفعيل السماح بالتحدث",
        callback_data=f"cp_toggle_unmute_{chat_id}",
        style=ButtonStyle.DANGER if new_state else ButtonStyle.SUCCESS,
        icon_custom_emoji_id=ICON_RED if new_state else ICON_GREEN,
    )
    btn_close = InlineKeyboardButton("إغلاق ✘", callback_data=f"cp_close_{chat_id}", style=ButtonStyle.DANGER)
    markup = InlineKeyboardMarkup([[btn_toggle], [btn_close]])

    if isinstance(message_or_query, CallbackQuery):
        await message_or_query.message.edit_text(msg_text, reply_markup=markup)
        await message_or_query.answer()
        return message_or_query.message
    else:
        sent_msg = await message_or_query.reply(msg_text, reply_markup=markup)
        if owner_id and sent_msg:
            panel_owners[sent_msg.id] = owner_id
        return sent_msg


async def render_call_protect_panel(client: Client, chat_id: int, message_or_query: Any, settings: dict, panel_type: str = "main", extra: Any = None):
    """عرض أو تحديث لوحة حماية الكول بنظام Rich إذا كان مفعلاً، أو InlineKeyboardMarkup كـ Fallback."""
    rich_on = await db.is_rich_media()
    owner_id = panel_owners.get(getattr(message_or_query, "id", None) if not isinstance(message_or_query, CallbackQuery) else message_or_query.message.id)

    if rich_on:
        try:
            if panel_type == "main":
                rich_msg = build_call_protect_rich_message(chat_id, settings)
            elif panel_type == "punish":
                rich_msg = build_punishment_rich_message(chat_id, extra or settings.get("punishment", "طرد من الكول"))
            elif panel_type == "banned":
                rich_msg = build_banned_rich_message(chat_id, extra if extra is not None else settings.get("banned_users", []))
            else:
                rich_msg = build_call_protect_rich_message(chat_id, settings)

            if isinstance(message_or_query, CallbackQuery):
                sent_msg = await buttons.update_rich_message(
                    client, message_or_query.message, rich_msg, callback_query=message_or_query
                )
                if owner_id and sent_msg:
                    panel_owners[sent_msg.id] = owner_id
                await message_or_query.answer()
                return sent_msg
            else:
                sent_msg = await client.send_rich_message(chat_id=chat_id, rich_message=rich_msg)
                return sent_msg
        except Exception as e:
            print(f"[CallProtect] Rich render fallback: {e}")

    # Fallback to standard Inline Keyboard
    if panel_type == "main":
        text = build_call_protect_text()
        markup = build_call_protect_markup(chat_id, settings)
    elif panel_type == "punish":
        current_punish = extra or settings.get("punishment", "طرد من الكول")
        channel_user = channel_source or "source_zero1"
        text = (
            f"<b><blockquote>بوت ميوزك تشغيل اغاني - {BOT_NAME}\n"
            f"@{channel_user} .\n"
            f"اختيار العقوبة</blockquote></b>\n\n"
            f"<b>⇜ حدد العقوبة التي يتم تطبيقها على المخالفين في المكالمة:</b>"
        )
        markup = build_punishment_markup(chat_id, current_punish)
    elif panel_type == "banned":
        banned_list = extra if extra is not None else settings.get("banned_users", [])
        channel_user = channel_source or "source_zero1"
        text = (
            f"<b><blockquote>بوت ميوزك تشغيل اغاني - {BOT_NAME}\n"
            f"@{channel_user} .\n"
            f"المحظورين من المكالمة</blockquote></b>\n\n"
        )
        if not banned_list:
            text += "<b>⇜ لا يوجد محظورين حالياً في هذه المجموعة.</b>"
        else:
            text += "<b>⇜ قائمة آخر المحظورين والمخالفين:</b>\n\n"
            for idx, item in enumerate(reversed(banned_list[-15:]), 1):
                name = item.get("name", "مستخدم")
                reason = item.get("reason", "مخالفة")
                punish = item.get("punishment", "طرد")
                date = item.get("date", "")
                text += f"<b>{idx}- {name}</b>\n   ↳ السبب: {reason} | الإجراء: {punish}\n   ↳ التاريخ: <code>{date}</code>\n\n"
        markup = build_banned_markup(chat_id)

    if isinstance(message_or_query, CallbackQuery):
        await message_or_query.message.edit_text(text, reply_markup=markup)
        await message_or_query.answer()
        return message_or_query.message
    else:
        return await message_or_query.reply(text, reply_markup=markup)


# =====================================================================
# MTProto Call & Peer Helpers
# =====================================================================

def to_input_group_call(call):
    """تحويل كائن المكالمة إلى InputGroupCall صالح للاستخدام في MTProto."""
    if isinstance(call, (raw.types.InputGroupCall, raw.types.InputGroupCallSlug)):
        return call
    if hasattr(call, "id") and hasattr(call, "access_hash"):
        return raw.types.InputGroupCall(id=call.id, access_hash=call.access_hash)
    return call


def to_input_peer(target_id: int, is_channel: bool, peer_obj=None):
    """إنشاء InputPeer مباشر دون استهلاك طلبات شبكة إذا كان الكائن متوفراً."""
    if is_channel:
        if peer_obj and hasattr(peer_obj, "access_hash"):
            return raw.types.InputPeerChannel(
                channel_id=getattr(peer_obj, "id", target_id),
                access_hash=peer_obj.access_hash,
            )
    else:
        if peer_obj and hasattr(peer_obj, "access_hash"):
            return raw.types.InputPeerUser(
                user_id=getattr(peer_obj, "id", target_id),
                access_hash=peer_obj.access_hash,
            )
    return None


async def get_active_assistant_client(chat_id: int):
    """جلب الحساب المساعد المتصل والمخصص للدردشة."""
    try:
        ub = await mongo.get_client(chat_id)
        if ub and getattr(ub, "is_connected", False):
            return ub
    except Exception:
        pass
    for cl in getattr(userbot, "clients", []):
        if getattr(cl, "is_connected", False):
            return cl
    if hasattr(userbot, "one") and getattr(userbot.one, "is_connected", False):
        return userbot.one
    return None


async def check_assistant_needs_promotion(chat_id: int) -> Tuple[bool, Optional[Any], Optional[str], Optional[int]]:
    """
    التحقق مما إذا كان الحساب المساعد يحتاج إلى ترقية لرتبة مشرف بصلاحية إدارة المحادثات المرئية.
    يقوم أولاً بضمان انضمام المساعد للدردشة، وتُترك الترقية ليتم تنفيذها عبر زر الترقية.
    Returns: (needs_promotion, ub_client, ub_mention, ub_id)
    """
    ub = await get_active_assistant_client(chat_id)
    if not ub:
        return False, None, None, None

    ub_id = getattr(ub, "id", None) or (ub.me.id if getattr(ub, "me", None) else None)
    if not ub_id:
        return False, None, None, None

    if not getattr(ub, "me", None):
        try:
            ub.me = await ub.get_me()
        except Exception:
            pass

    ub_me = getattr(ub, "me", None)
    ub_name = getattr(ub_me, "first_name", getattr(ub, "name", "المساعد")) or "المساعد"
    ub_mention = f'<a href="tg://user?id={ub_id}">{ub_name}</a>'

    # محاولة انضمام المساعد وترقيته تلقائياً فوراً إذا لم يكن متواجداً أو غير مشرف
    try:
        await ensure_ub_in_chat(ub, chat_id)
    except Exception:
        pass

    try:
        m = await app.get_chat_member(chat_id, ub_id)
        if m.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
            privs = getattr(m, "privileges", None)
            can_call = getattr(privs, "can_manage_video_chats", False) if privs else (m.status == ChatMemberStatus.OWNER)
            if can_call:
                return False, ub, ub_mention, ub_id
        return True, ub, ub_mention, ub_id
    except UserNotParticipant:
        return True, ub, ub_mention, ub_id
    except Exception:
        return False, ub, ub_mention, ub_id


async def ensure_ub_in_chat(ub, chat_id: int):
    """التأكد من انضمام الحساب المساعد داخل المجموعة/القناة (الترقية تتم فقط عند ضغط الزر)."""
    if not ub:
        return False
    ub_id = getattr(ub, "id", None) or (ub.me.id if getattr(ub, "me", None) else None)
    if not ub_id:
        return False

    member_found = False

    try:
        m = await app.get_chat_member(chat_id, ub_id)
        if m.status in [ChatMemberStatus.BANNED]:
            try:
                await app.unban_chat_member(chat_id, ub_id)
            except Exception:
                pass
        member_found = True
    except UserNotParticipant:
        try:
            await app.add_chat_members(chat_id, ub_id)
            member_found = True
        except Exception:
            try:
                chat = await app.get_chat(chat_id)
                inv = getattr(chat, "invite_link", None) or await app.export_chat_invite_link(chat_id)
                if inv:
                    await ub.join_chat(inv)
                    member_found = True
            except Exception as e_inv:
                print(f"❌ [فحص المساعد] فشل انضمام المساعد عبر الرابط: {e_inv}")
    except Exception as e:
        print(f"⚠️ [فحص المساعد] استثناء أثناء فحص المساعد في {chat_id}: {e}")

    return member_found


def register_assistant_raw_handlers():
    """تسجيل معالج الأحداث اللحظية على جميع حسابات المساعد لضمان التقاط أي تغيير في المكالمة."""
    try:
        all_cls = list(getattr(userbot, "clients", []))
        for u in [getattr(userbot, "one", None), getattr(userbot, "two", None), getattr(userbot, "three", None)]:
            if u and u not in all_cls:
                all_cls.append(u)
        for cl in all_cls:
            cl_id = getattr(cl, "id", None) or getattr(getattr(cl, "me", None), "id", None)
            if cl_id and cl_id not in _handlers_registered_clients:
                try:
                    cl.add_handler(RawUpdateHandler(call_protect_raw_update_trigger), group=771124)
                    _handlers_registered_clients.add(cl_id)
                except Exception as e:
                    print(f"⚠️ [تهيئة] فشل تسجيل المعالج على المساعد {cl_id}: {e}")
    except Exception:
        pass


async def fetch_call_and_participants(chat_id: int):
    """
    جلب المكالمة النشطة وجميع المشاركين فيها بأمان وكفاءة عالية.
    Returns: (call_obj, participants_list, users_dict, chats_dict)
    """
    ub = await get_active_assistant_client(chat_id)
    if ub:
        await ensure_ub_in_chat(ub, chat_id)

    userbots_to_check = []
    if ub and ub is not app:
        userbots_to_check.append(ub)
    for c in getattr(userbot, "clients", []):
        if c is not app and c not in userbots_to_check:
            userbots_to_check.append(c)

    now = time.time()
    call = None

    # استخدام كاش المكالمة (30 ثانية لتجنب FloodWait على GetFullChannel)
    if chat_id in call_full_cache:
        cached_call, cached_time = call_full_cache[chat_id]
        if now - cached_time < 30:
            call = cached_call

    # 1. جلب المكالمة من معلومات القناة/المجموعة عبر الحساب المساعد لضمان صحة access_hash
    if not call:
        for cl in (userbots_to_check or [app]):
            cl_label = getattr(getattr(cl, "me", None), "first_name", type(cl).__name__)
            try:
                peer = await cl.resolve_peer(chat_id)
                if isinstance(peer, raw.types.InputPeerChannel):
                    channel = raw.types.InputChannel(
                        channel_id=peer.channel_id,
                        access_hash=peer.access_hash,
                    )
                    r = await cl.invoke(raw.functions.channels.GetFullChannel(channel=channel))
                elif isinstance(peer, raw.types.InputPeerChat):
                    r = await cl.invoke(raw.functions.messages.GetFullChat(chat_id=peer.chat_id))
                else:
                    continue

                full_chat = getattr(r, "full_chat", None)
                call = getattr(full_chat, "call", None)
                if call:
                    call_full_cache[chat_id] = (call, now)
                    break
            except Exception as e:
                print(f"⚠️ [فحص المكالمة] فشل جلب معلومات الشات {chat_id} عبر {cl_label}: {e}")
                continue

    if not call:
        call_full_cache.pop(chat_id, None)
        print(f"❌ [فحص المكالمة] لم يتم العثور على أي مكالمة في الشات {chat_id}")
        return None, [], {}, {}

    input_call = to_input_group_call(call)
    c_id = getattr(call, "id", None)
    if c_id:
        active_calls_cache[chat_id] = c_id
        call_to_chat_cache[c_id] = chat_id
        active_chats_in_call.add(chat_id)

    # 2. جلب المشاركين عبر MTProto phone.GetGroupParticipants
    for cl in userbots_to_check:
        cl_label = getattr(getattr(cl, "me", None), "first_name", type(cl).__name__)
        try:
            res = await cl.invoke(
                raw.functions.phone.GetGroupParticipants(
                    call=input_call,
                    ids=[],
                    sources=[],
                    offset="",
                    limit=100,
                )
            )
            users_dict = {u.id: u for u in getattr(res, "users", [])}
            chats_dict = {c.id: c for c in getattr(res, "chats", [])}
            participants = getattr(res, "participants", [])
            if participants:
                return input_call, participants, users_dict, chats_dict
        except Exception as e:
            print(f"⚠️ [فحص المكالمة] خطأ GetGroupParticipants من {cl_label}: {e}")
            if "GROUPCALL_" in str(e):
                call_full_cache.pop(chat_id, None)

    # 3. دعم مكتبة kurigram للحساب المساعد
    for cl in userbots_to_check:
        if hasattr(cl, "get_call_members"):
            try:
                members = []
                async for m in cl.get_call_members(chat_id):
                    members.append(m)
                if members:
                    return input_call, members, {}, {}
            except Exception as e:
                print(f"⚠️ [فحص المكالمة] خطأ kurigram get_call_members: {e}")

    # 4. دعم مكتبة pytgcalls
    try:
        ptg = await mongo.get_assistant(chat_id)
        if ptg:
            parts = await ptg.get_participants(chat_id)
            if parts:
                return input_call, parts, {}, {}
    except Exception as e:
        print(f"⚠️ [فحص المكالمة] خطأ pytgcalls: {e}")

    print(f"⚠️ [فحص المكالمة] المكالمة موجودة ولكن لم يتم جلب أي مشاركين بعد للشات {chat_id}")
    return input_call, [], {}, {}


# =====================================================================
# Violation Punishment & Enforcement
# =====================================================================

async def apply_violation_punishment(
    chat_id: int,
    call,
    participant,
    target_id: int,
    target_name: str,
    is_channel: bool,
    peer_obj,
    punishment: str,
    reason: str,
):
    """تنفيذ العقوبة المحددة وتوثيق المخالفة وإشعار الشات."""
    # تسجيل المخالفة في قاعدة البيانات (آخر 50 مخالفة)
    record = {
        "id": target_id,
        "name": target_name,
        "reason": reason,
        "punishment": punishment,
        "is_channel": is_channel,
        "date": datetime.now().strftime("%Y-%m-%d %I:%M %p").replace("AM", "ص").replace("PM", "م"),
    }
    await call_prot_col.update_one(
        {"_id": chat_id},
        {"$push": {"banned_users": {"$each": [record], "$slice": -50}}},
        upsert=True,
    )

    # تجهيز الحساب المساعد وكائن العضو
    ub = await get_active_assistant_client(chat_id)
    if ub and ub is not app:
        input_peer = to_input_peer(target_id, is_channel, peer_obj)
        if not input_peer:
            try:
                input_peer = await ub.resolve_peer(target_id)
            except Exception:
                pass

        if input_peer and call:
            input_call = to_input_group_call(call)
            # كتم الصوت في المكالمة
            try:
                await ub.invoke(
                    raw.functions.phone.EditGroupCallParticipant(
                        call=input_call,
                        participant=input_peer,
                        muted=True,
                    )
                )
            except Exception:
                pass

            # إيقاف بث الكاميرا/الشاشة إذا كانت المخالفة خاصة بالفيديو
            if reason == "فتح الكاميرا ومشاركة الشاشة":
                try:
                    await ub.invoke(
                        raw.functions.phone.EditGroupCallParticipant(
                            call=input_call,
                            participant=input_peer,
                            video_stopped=True,
                        )
                    )
                except Exception:
                    pass

    target_ban_id = -1000000000000 - target_id if (is_channel and target_id > 0) else target_id

    # تطبيق العقوبة في الشات
    if punishment in ["طرد من الكول", "طرد من المجموعة"]:
        try:
            await app.ban_chat_member(chat_id, target_ban_id)
            await asyncio.sleep(0.5)
            await app.unban_chat_member(chat_id, target_ban_id)
        except Exception:
            pass

    elif punishment == "حظر من المجموعة":
        try:
            await app.ban_chat_member(chat_id, target_ban_id)
        except Exception:
            pass

    elif punishment == "كتم في المجموعة":
        if not is_channel:
            try:
                await app.restrict_chat_member(
                    chat_id,
                    target_id,
                    ChatPermissions(can_send_messages=False),
                )
            except Exception:
                pass

    # إرسال إشعار بالمخالفة في الشات
    mention = (
        f'<a href="tg://user?id={target_id}">{target_name}</a>'
        if not is_channel
        else f"<b>{target_name}</b>"
    )
    msg_text = (
        f"<b><blockquote>🛡 حماية المكالمة</blockquote></b>\n"
        f"<b>• العضو:</b> {mention}\n"
        f"<b>• السبب:</b> <code>{reason}</code>\n"
        f"<b>• الإجراء:</b> <code>{punishment}</code>"
    )
    try:
        await app.send_message(chat_id, msg_text)
    except Exception:
        pass


async def get_client_group_call_input(cl, chat_id: int, fallback_call=None):
    """جلب InputGroupCall خاص بجلسة حساب المساعد لضمان صحة الـ access_hash وتفادي GROUPCALL_FORBIDDEN."""
    try:
        peer = await cl.resolve_peer(chat_id)
        full_chat = None
        if isinstance(peer, raw.types.InputPeerChannel):
            channel = raw.types.InputChannel(channel_id=peer.channel_id, access_hash=peer.access_hash)
            r = await cl.invoke(raw.functions.channels.GetFullChannel(channel=channel))
            full_chat = getattr(r, "full_chat", None)
        elif isinstance(peer, raw.types.InputPeerChat):
            r = await cl.invoke(raw.functions.messages.GetFullChat(chat_id=peer.chat_id))
            full_chat = getattr(r, "full_chat", None)

        if full_chat:
            c_call = getattr(full_chat, "call", None)
            if c_call:
                call_full_cache[chat_id] = (c_call, time.time())
                return to_input_group_call(c_call)
    except Exception as e:
        print(f"⚠️ [فك الكتم] تعذر جلب معلومات المكالمة عبر {getattr(getattr(cl, 'me', None), 'first_name', 'UB')}: {e}")
    return to_input_group_call(fallback_call) if fallback_call else None


async def auto_unmute_participants(chat_id: int, call, participants, users_dict=None, chats_dict=None):
    """فك كتم أي مستمع في المكالمة تلقائياً في القنوات والمجموعات (السماح بالتحدث)."""
    if not call or not participants:
        return

    ub = await get_active_assistant_client(chat_id)
    clients_to_try = []
    if ub and ub is not app:
        clients_to_try.append(ub)
    for c in getattr(userbot, "clients", []):
        if c is not app and c not in clients_to_try:
            clients_to_try.append(c)

    if not clients_to_try:
        print(f"❌ [فك الكتم] لا يوجد أي حساب مساعد متصل! البوت وحده لا يستطيع تنفيذ أوامر المكالمات الصوتية.")
        return

    # التأكد من تواجد الحسابات المساعدة وصلاحياتها في القناة/المجموعة
    for cl in clients_to_try:
        await ensure_ub_in_chat(cl, chat_id)

    users_dict = users_dict or {}
    chats_dict = chats_dict or {}

    # جلب كائن المكالمة الخاص بكل مساعد لضمان صحة الـ access_hash
    client_calls_map = {}
    for cl in clients_to_try:
        cl_call = await get_client_group_call_input(cl, chat_id, fallback_call=call)
        if cl_call:
            client_calls_map[cl] = cl_call

    # 1. محاولة تعديل إعدادات الكول لمنع كتم المنضمين الجدد تلقائياً
    for client_call, c_input_call in client_calls_map.items():
        c_label = getattr(getattr(client_call, "me", None), "first_name", type(client_call).__name__)
        try:
            await client_call.invoke(
                raw.functions.phone.ToggleGroupCallSettings(
                    call=c_input_call,
                    join_muted=False,
                )
            )
            break
        except Exception as e:
            print(f"⚠️ [فك الكتم] فشل ToggleGroupCallSettings عبر {c_label}: {e}")

    # 2. فحص المشاركين وإلغاء كتم من هو مكتوم أو ليس لديه صلاحية التحدث
    bot_id_val = app.me.id if getattr(app, "me", None) else None
    assistants_ids = [getattr(c, "id", None) or getattr(getattr(c, "me", None), "id", None) for c in clients_to_try]

    for p in participants:
        is_left = getattr(p, "left", False) or getattr(p, "is_left", False)
        is_self = getattr(p, "self", False) or getattr(p, "is_self", False)

        target_id = None
        is_channel = False
        peer_obj = None

        if hasattr(p, "peer"):
            if isinstance(p.peer, raw.types.PeerUser):
                target_id = p.peer.user_id
                is_channel = False
                peer_obj = users_dict.get(target_id)
            elif isinstance(p.peer, raw.types.PeerChannel):
                target_id = p.peer.channel_id
                is_channel = True
                peer_obj = chats_dict.get(target_id)
        elif hasattr(p, "user_id"):
            target_id = p.user_id
            is_channel = (target_id < 0)
            peer_obj = users_dict.get(target_id)
        elif hasattr(p, "chat"):
            target_id = p.chat.id
            is_channel = (p.chat.type in [ChatType.CHANNEL, ChatType.SUPERGROUP])
            peer_obj = p.chat

        if not target_id:
            continue

        if is_left:
            unmuted_participants.discard((chat_id, target_id))
            continue

        if is_self:
            continue

        # استثناء البوت وحسابات المساعد
        if target_id == bot_id_val or target_id in assistants_ids:
            continue

        can_self = getattr(p, "can_self_unmute", True)
        is_muted = getattr(p, "muted", False)
        target_name = getattr(peer_obj, "first_name", "") or getattr(peer_obj, "title", str(target_id))

        # إذا كان مكتوماً أو لا يملك صلاحية فتح المايك
        if is_muted or not can_self:
            unmuted_success = False
            for cl in clients_to_try:
                cl_label = getattr(getattr(cl, "me", None), "first_name", type(cl).__name__)
                cl_input_call = client_calls_map.get(cl) or await get_client_group_call_input(cl, chat_id, fallback_call=call)
                if not cl_input_call:
                    continue

                input_peer = to_input_peer(target_id, is_channel, peer_obj)
                if not input_peer:
                    try:
                        input_peer = await cl.resolve_peer(target_id)
                    except Exception as re:
                        print(f"⚠️ [فك الكتم] تعذر resolve_peer لـ {target_id} عبر {cl_label}: {re}")

                if input_peer:
                    try:
                        await cl.invoke(
                            raw.functions.phone.EditGroupCallParticipant(
                                call=cl_input_call,
                                participant=input_peer,
                                muted=False,
                            )
                        )
                        unmuted_participants.add((chat_id, target_id))
                        unmuted_success = True
                        break
                    except Exception as edit_err:
                        print(f"❌ [فك الكتم] فشل EditGroupCallParticipant لـ {target_id} عبر {cl_label}: {edit_err}")
                        if "GROUPCALL_" in str(edit_err):
                            call_full_cache.pop(chat_id, None)
                            active_calls_cache.pop(chat_id, None)

            if not unmuted_success:
                print(f"⚠️ [فك الكتم] لم ينجح أي حساب مساعد في فك كتم {target_name} ({target_id})! راجع الأخطاء المطبوعة أعلاه.")


async def check_and_enforce_call_protection(chat_id: int, force: bool = False):
    """فحص المكالمة وتطبيق قواعد الحماية على المشاركين المخالفين مع خاصية منع التكرار اللحظي."""
    now = time.time()
    if not force and chat_id in last_check_time and (now - last_check_time[chat_id]) < 1.5:
        return
    last_check_time[chat_id] = now

    settings = await get_call_protect_settings(chat_id)
    enabled = settings.get("enabled", False)
    auto_unmute = settings.get("auto_unmute", False)

    if not enabled and not auto_unmute:
        active_chats_in_call.discard(chat_id)
        return

    call, participants, users_dict, chats_dict = await fetch_call_and_participants(chat_id)

    # تتبع حالة فتح وإغلاق المكالمة تلقائياً
    prev_call_id = active_calls_cache.get(chat_id)
    curr_call_id = getattr(call, "id", None) if call else None

    if curr_call_id:
        active_chats_in_call.add(chat_id)
        active_calls_cache[chat_id] = curr_call_id
        call_to_chat_cache[curr_call_id] = chat_id
    elif prev_call_id and not curr_call_id:
        active_chats_in_call.discard(chat_id)
        old_id = active_calls_cache.pop(chat_id, None)
        if old_id:
            call_to_chat_cache.pop(old_id, None)
        call_full_cache.pop(chat_id, None)
        for (c, u) in list(unmuted_participants):
            if c == chat_id:
                unmuted_participants.discard((c, u))

    # فك كتم المنضمين تلقائياً إذا كانت ميزة السماح بالتحدث مفعلة
    if auto_unmute and call and participants:
        await auto_unmute_participants(chat_id, call, participants, users_dict, chats_dict)

    # إذا كانت حماية المكالمة معطلة، نكتفي بميزة فك الكتم ونعود
    if not enabled:
        return

    # فتح مكالمة جديدة
    if curr_call_id and curr_call_id != prev_call_id:
        long_n = "مفعل 🚫" if settings.get("long_names", False) else "معطل ✅"
        cam = "مفعل 🚫" if settings.get("camera", False) else "معطل ✅"
        chans = "مفعل 🚫" if settings.get("channels", False) else "معطل ✅"
        outs = "مفعل 🚫" if settings.get("outsiders", False) else "معطل ✅"
        punish = settings.get("punishment", "طرد من الكول")

        notify_msg = (
            f"<b><blockquote>🎙 تم فتح مكالمة صوتية جديدة</blockquote></b>\n\n"
            f"<b>• حماية المكالمة:</b> <code>مفعلة 🛡</code>\n"
            f"<b>• الأسماء الطويلة:</b> <code>{long_n}</code>\n"
            f"<b>• فتح الكاميرا:</b> <code>{cam}</code>\n"
            f"<b>• الانضمام بقناة:</b> <code>{chans}</code>\n"
            f"<b>• خارج المجموعة:</b> <code>{outs}</code>\n"
            f"<b>• العقوبة المحددة:</b> <code>{punish}</code>\n\n"
            f"<i>👮🏻‍♂️ نظام الحماية قيد العمل تلقائياً...</i>"
        )
        try:
            await app.send_message(chat_id, notify_msg)
        except Exception:
            pass

    # إغلاق المكالمة
    elif prev_call_id and not curr_call_id:
        notify_msg = (
            f"<b><blockquote>🔕 تم إغلاق المكالمة الصوتية</blockquote></b>\n"
            f"<b>• حالة المراقبة:</b> <code>خاملة حتى بدء كول جديد 💤</code>"
        )
        try:
            await app.send_message(chat_id, notify_msg)
        except Exception:
            pass

    if not call:
        active_chats_in_call.discard(chat_id)
        return

    if not participants:
        return

    long_names_enabled = settings.get("long_names", False)
    camera_enabled = settings.get("camera", False)
    channels_enabled = settings.get("channels", False)
    outsiders_enabled = settings.get("outsiders", False)

    if not any([long_names_enabled, camera_enabled, channels_enabled, outsiders_enabled]):
        return

    # استثناء البوت وحسابات المساعد والمطورين
    bot_id_val = app.me.id if getattr(app, "me", None) else None
    assistants_ids = []
    for c in getattr(userbot, "clients", []):
        c_id = getattr(c, "id", None) or (c.me.id if getattr(c, "me", None) else None)
        if c_id and c_id not in assistants_ids:
            assistants_ids.append(c_id)
    for u in [getattr(userbot, "one", None), getattr(userbot, "two", None), getattr(userbot, "three", None)]:
        if u:
            u_id = getattr(u, "id", None) or (u.me.id if getattr(u, "me", None) else None)
            if u_id and u_id not in assistants_ids:
                assistants_ids.append(u_id)

    now = time.time()
    for k in list(recent_actions.keys()):
        if now - recent_actions[k] > 60:
            del recent_actions[k]

    punishment = settings.get("punishment", "طرد من الكول")

    for p in participants:
        # استخراج بيانات المشارك حسب نوع الكائن
        if hasattr(p, "chat") and hasattr(p, "is_video_enabled"):
            target_id = p.chat.id
            target_name = f"{p.chat.first_name or ''} {p.chat.last_name or ''}".strip() or p.chat.title or str(target_id)
            target_user = p.chat.username
            is_channel = (p.chat.type in [ChatType.CHANNEL, ChatType.SUPERGROUP])
            is_camera = bool(getattr(p, "is_video_enabled", False))
            is_screenshare = bool(getattr(p, "is_screen_sharing_enabled", False))
            is_video = is_camera or is_screenshare
            is_left = getattr(p, "is_left", False)
            is_self = getattr(p, "is_self", False)
            peer_obj = p.chat
        elif hasattr(p, "user_id") and hasattr(p, "screen_sharing"):
            target_id = p.user_id
            is_channel = (target_id < 0)
            target_name = str(target_id)
            target_user = None
            try:
                u_info = await app.get_users(target_id)
                target_name = f"{u_info.first_name or ''} {u_info.last_name or ''}".strip() or str(target_id)
                target_user = u_info.username
            except Exception:
                pass
            is_camera = bool(getattr(p, "video_camera", False))
            is_screenshare = bool(getattr(p, "screen_sharing", False))
            is_video = is_camera or is_screenshare
            is_left = False
            is_self = False
            peer_obj = None
        elif hasattr(p, "peer"):
            peer = p.peer
            is_left = getattr(p, "left", False)
            is_self = getattr(p, "self", False)
            video_stream = getattr(p, "video", None)
            pres_stream = getattr(p, "presentation", None)
            is_camera = bool(video_stream and not getattr(video_stream, "paused", False))
            is_screenshare = bool(pres_stream and not getattr(pres_stream, "paused", False))
            is_video = is_camera or is_screenshare
            if isinstance(peer, raw.types.PeerUser):
                target_id = peer.user_id
                is_channel = False
                u = users_dict.get(target_id)
                target_name = f"{getattr(u, 'first_name', '') or ''} {getattr(u, 'last_name', '') or ''}".strip() or str(target_id)
                target_user = getattr(u, "username", None)
                peer_obj = u
            elif isinstance(peer, raw.types.PeerChannel):
                target_id = peer.channel_id
                is_channel = True
                c = chats_dict.get(target_id)
                target_name = getattr(c, "title", "قناة") or "قناة"
                target_user = getattr(c, "username", None)
                peer_obj = c
            else:
                continue
        else:
            continue

        if is_left or is_self:
            continue

        # استثناء البوت وحسابات المساعد والمالك والمطورين
        if target_id == bot_id_val or target_id in assistants_ids or target_id in [OWNER_ID, zombie_id]:
            continue
        if hasattr(app, "sudoers") and target_id in app.sudoers:
            continue

        # استثناء المشرفين والإدارة من العقوبات
        is_admin = await is_admin_or_higher(chat_id, target_id)
        if is_admin:
            continue

        # منع تكرار العقوبة خلال فترة وجيزة
        if (chat_id, target_id) in recent_actions and (now - recent_actions[(chat_id, target_id)]) < 20:
            continue

        violation = None
        # 1. الأسماء الطويلة (> 25 حرف)
        if long_names_enabled and len(target_name) > 25:
            violation = ("الأسماء الطويلة", target_id, target_name, target_user, is_channel, peer_obj)

        # 2. فتح الكاميرا ومشاركة الشاشة
        elif camera_enabled and is_video:
            violation = ("فتح الكاميرا ومشاركة الشاشة", target_id, target_name, target_user, is_channel, peer_obj)

        # 3. الانضمام بالقنوات
        elif channels_enabled and is_channel:
            violation = ("الانضمام عبر القنوات", target_id, target_name, target_user, True, peer_obj)

        # 4. الانضمام من خارج المجموعة
        elif outsiders_enabled and not is_channel:
            try:
                m = await app.get_chat_member(chat_id, target_id)
                if m.status in [ChatMemberStatus.LEFT, ChatMemberStatus.BANNED]:
                    violation = ("الانضمام للمكالمة بدون الانضمام للمجموعة", target_id, target_name, target_user, False, peer_obj)
            except UserNotParticipant:
                violation = ("الانضمام للمكالمة بدون الانضمام للمجموعة", target_id, target_name, target_user, False, peer_obj)
            except Exception:
                pass

        if violation:
            reason, t_id, t_name, t_user, is_chan, peer_obj = violation
            recent_actions[(chat_id, t_id)] = now
            await apply_violation_punishment(
                chat_id=chat_id,
                call=call,
                participant=p,
                target_id=t_id,
                target_name=t_name,
                is_channel=is_chan,
                peer_obj=peer_obj,
                punishment=punishment,
                reason=reason,
            )


# =====================================================================
# Commands & Message Handlers
# =====================================================================

@app.on_message(
    filters.command(["الكول", "حمايه الكول", "حماية الكول", "حمايه المكالمه", "حماية المكالمه"], "")
    & (filters.group | filters.channel),
    group=771122,
)
async def call_protect_cmd(client: Client, message: Message):
    """أمر فتح لوحة إعدادات حماية الكول."""
    user_id = message.from_user.id if message.from_user else None

    if user_id:
        if not await is_admin_or_higher(message.chat.id, user_id):
            return await message.reply(
                "<b><blockquote>تحتاج إلى رتبة أدمن أو مالك على الأقل لإستخدام الأمر\n√</b></blockquote>"
            )
    elif message.sender_chat:
        if message.sender_chat.id != message.chat.id:
            return await message.reply(
                "<b><blockquote>تحتاج إلى رتبة أدمن أو مالك على الأقل لإستخدام الأمر\n√</b></blockquote>"
            )
    else:
        return

    # فحص صلاحيات الحساب المساعد وترقيته
    needs_promo, ub, ub_mention, ub_id = await check_assistant_needs_promotion(message.chat.id)
    if needs_promo:
        rich_on = await db.is_rich_media()
        if rich_on:
            try:
                ub_name = getattr(getattr(ub, "me", None), "first_name", "المساعد")
                sent_msg = await client.send_rich_message(
                    chat_id=message.chat.id,
                    rich_message=build_assistant_promotion_rich(message.chat.id, ub_name, ub_id, action="panel"),
                )
                owner_id = user_id or (message.sender_chat.id if message.sender_chat else None)
                if owner_id and sent_msg:
                    panel_owners[sent_msg.id] = owner_id
                return
            except Exception as e:
                print(f"[call_protect promo] Rich Error: {e}")

        text, markup = build_assistant_promotion_prompt(message.chat.id, ub_mention, ub_id, action="panel")
        sent_msg = await message.reply(text, reply_markup=markup, link_preview_options=LinkPreviewOptions(is_disabled=True))
        owner_id = user_id or (message.sender_chat.id if message.sender_chat else None)
        if owner_id and sent_msg:
            if len(panel_owners) > 1000:
                for k in list(panel_owners.keys())[:200]:
                    del panel_owners[k]
            panel_owners[sent_msg.id] = owner_id
        return

    settings = await get_call_protect_settings(message.chat.id)
    ensure_monitor_running()
    sent_msg = await render_call_protect_panel(client, message.chat.id, message, settings, panel_type="main")

    owner_id = user_id or (message.sender_chat.id if message.sender_chat else None)
    if owner_id and sent_msg:
        if len(panel_owners) > 1000:
            for k in list(panel_owners.keys())[:200]:
                del panel_owners[k]
        panel_owners[sent_msg.id] = owner_id


@app.on_message(
    filters.command([
        "تفعيل السماح بالتحدث",
        "تعطيل السماح بالتحدث",
        "السماح بالتحدث",
        "تفعيل التحدث",
        "تعطيل التحدث",
    ], "")
    & (filters.group | filters.channel),
    group=771126,
)
async def toggle_auto_unmute_cmd(client: Client, message: Message):
    """أمر التحكم في ميزة السماح بالتحدث وفك الكتم التلقائي في القنوات والمجموعات."""
    chat_id = message.chat.id
    user_id = message.from_user.id if message.from_user else None

    # التحقق من الرتبة في القناة أو المجموعة
    if message.chat.type == ChatType.CHANNEL:
        pass
    elif user_id:
        if not await is_admin_or_higher(chat_id, user_id):
            return await message.reply(
                "<b><blockquote>تحتاج إلى رتبة أدمن أو مالك على الأقل لإستخدام الأمر\n√</blockquote></b>"
            )
    elif message.sender_chat and message.sender_chat.id != chat_id:
        return await message.reply(
            "<b><blockquote>تحتاج إلى رتبة أدمن أو مالك على الأقل لإستخدام الأمر\n√</blockquote></b>"
        )

    cmd = message.command[0] if message.command else message.text.split()[0]
    cmd = cmd.lstrip("/")

    settings = await get_call_protect_settings(chat_id)
    current_state = settings.get("auto_unmute", False)

    if "تفعيل" in cmd:
        new_state = True
    elif "تعطيل" in cmd:
        new_state = False
    else:
        new_state = not current_state

    # إذا كان المطلوب تفعيل الميزة، نتأكد أولاً أن المساعد مرفوع رول مشرف
    if new_state:
        needs_promo, ub, ub_mention, ub_id = await check_assistant_needs_promotion(chat_id)
        if needs_promo:
            rich_on = await db.is_rich_media()
            if rich_on:
                try:
                    ub_name = getattr(getattr(ub, "me", None), "first_name", "المساعد")
                    sent_msg = await client.send_rich_message(
                        chat_id=chat_id,
                        rich_message=build_assistant_promotion_rich(chat_id, ub_name, ub_id, action="unmute"),
                    )
                    owner_id = user_id or (message.sender_chat.id if message.sender_chat else None)
                    if owner_id and sent_msg:
                        panel_owners[sent_msg.id] = owner_id
                    return
                except Exception as e:
                    print(f"[unmute promo] Rich Error: {e}")

            text, markup = build_assistant_promotion_prompt(chat_id, ub_mention, ub_id, action="unmute")
            sent_msg = await message.reply(text, reply_markup=markup, link_preview_options=LinkPreviewOptions(is_disabled=True))
            owner_id = user_id or (message.sender_chat.id if message.sender_chat else None)
            if owner_id and sent_msg:
                if len(panel_owners) > 1000:
                    for k in list(panel_owners.keys())[:200]:
                        del panel_owners[k]
                panel_owners[sent_msg.id] = owner_id
            return

    await update_call_protect_settings(chat_id, {"auto_unmute": new_state})
    ensure_monitor_running()

    await render_unmute_panel(client, chat_id, message, new_state)

    if new_state:
        active_chats_in_call.add(chat_id)
        asyncio.create_task(check_and_enforce_call_protection(chat_id, force=True))


# =====================================================================
# Callback Queries
# =====================================================================

@app.on_callback_query(filters.regex(r"^cp_"), group=771125)
async def call_protect_callbacks(client: Client, query: CallbackQuery):
    """التعامل مع تفاعلات أزرار لوحة حماية الكول."""
    data = query.data
    user_id = query.from_user.id if query.from_user else None

    # تحليل chat_id بدقة وبطريقة منظمة
    chat_id = None
    punish_selected = None
    action_type = "panel"

    if data.startswith("cp_set_punish_"):
        # صيغة: cp_set_punish_{chat_id}_{punish_str}
        raw_payload = data[len("cp_set_punish_"):]
        if "_" in raw_payload:
            c_str, punish_selected = raw_payload.split("_", 1)
            try:
                chat_id = int(c_str)
            except ValueError:
                return await query.answer()
    elif data.startswith("cp_promote_ub_"):
        # صيغة: cp_promote_ub_{chat_id}_{action}
        parts = data.split("_")
        try:
            chat_id = int(parts[3])
            action_type = parts[4] if len(parts) > 4 else "panel"
        except (ValueError, IndexError):
            return await query.answer()
    else:
        # صيغ: cp_toggle_*_{chat_id}, cp_menu_*_{chat_id}, cp_clear_*_{chat_id}, cp_back_main_{chat_id}, cp_close_{chat_id}
        parts = data.split("_")
        try:
            chat_id = int(parts[-1])
        except (ValueError, IndexError):
            return await query.answer()

    if chat_id is None:
        return await query.answer()

    if not await is_admin_or_higher(chat_id, user_id):
        return await query.answer("⚠️ هذا الأمر مخصص للمشرفين فقط!", show_alert=True)

    # التحقق من أن العضو هو صاحب الأمر حصراً (في المجموعات)
    cmd_user_id = panel_owners.get(query.message.id)
    if not cmd_user_id and query.message.reply_to_message:
        if query.message.reply_to_message.from_user:
            cmd_user_id = query.message.reply_to_message.from_user.id
        elif query.message.reply_to_message.sender_chat:
            cmd_user_id = query.message.reply_to_message.sender_chat.id

    if cmd_user_id and query.message.chat.type != ChatType.CHANNEL and cmd_user_id > 0:
        current_sender = user_id or (query.message.sender_chat.id if getattr(query, "sender_chat", None) else None)
        if current_sender != cmd_user_id and user_id not in [OWNER_ID, zombie_id]:
            if not hasattr(app, "sudoers") or user_id not in app.sudoers:
                return await query.answer("◕ هذا الزر خاص بصاحب الامر فقط\n√", show_alert=True)

    settings = await get_call_protect_settings(chat_id)

    # معالجة زر ترقية الحساب المساعد بضغطة زر واحدة
    if data.startswith("cp_promote_ub_"):
        ub = await get_active_assistant_client(chat_id)
        if not ub:
            return await query.answer("❌ لا يوجد حساب مساعد متصل حالياً!", show_alert=True)

        ub_id = getattr(ub, "id", None) or (ub.me.id if getattr(ub, "me", None) else None)
        if not ub_id:
            return await query.answer("❌ تعذر تحديد هوية الحساب المساعد!", show_alert=True)

        # 1. التأكد من انضمام الحساب المساعد
        try:
            m = await app.get_chat_member(chat_id, ub_id)
            if m.status in [ChatMemberStatus.BANNED]:
                await app.unban_chat_member(chat_id, ub_id)
        except UserNotParticipant:
            try:
                await app.add_chat_members(chat_id, ub_id)
            except Exception:
                try:
                    chat_obj = await app.get_chat(chat_id)
                    inv = getattr(chat_obj, "invite_link", None) or await app.export_chat_invite_link(chat_id)
                    if inv:
                        await ub.join_chat(inv)
                except Exception as e_join:
                    return await query.answer(f"⚠️ تعذر انضمام الحساب المساعد: {e_join}\nيرجى إضافته إلى المجموعة أولاً.", show_alert=True)
        except Exception:
            pass

        # 2. التأكد من صلاحيات البوت
        bot_id = getattr(getattr(app, "me", None), "id", "me")
        try:
            bot_m = await app.get_chat_member(chat_id, bot_id)
            bot_privs = getattr(bot_m, "privileges", None)
            can_promote = (bot_m.status == ChatMemberStatus.OWNER) or (bot_privs and getattr(bot_privs, "can_promote_members", False))
            if not can_promote:
                return await query.answer(
                    "⚠️ البوت لا يمتلك صلاحية «إضافة مشرفين جدد»!\nيرجى إعطاء البوت هذه الصلاحية أو رفع المساعد يدوياً.",
                    show_alert=True,
                )
        except Exception:
            return await query.answer("⚠️ تعذر التحقق من صلاحيات البوت في الدردشة!", show_alert=True)

        # 3. ترقية المساعد
        is_channel = (query.message.chat.type == ChatType.CHANNEL)
        target_privs = ChatPrivileges(
            can_manage_video_chats=True,
            can_post_messages=True,
            can_edit_messages=True,
            can_invite_users=True,
        ) if is_channel else ChatPrivileges(
            can_manage_video_chats=True,
            can_invite_users=True,
            can_delete_messages=True,
        )

        try:
            await app.promote_chat_member(
                chat_id=chat_id,
                user_id=ub_id,
                privileges=target_privs,
            )
        except Exception as e_promo:
            return await query.answer(f"⚠️ تعذر رفع الحساب المساعد: {e_promo}\nيرجى رفعه يدوياً.", show_alert=True)

        await query.answer("✅ تم رفع الحساب المساعد ومنحه صلاحيات إدارة المكالمات بنجاح!", show_alert=False)

        # استكمال الإجراء المطلوب
        if action_type == "unmute":
            await update_call_protect_settings(chat_id, {"auto_unmute": True})
            ensure_monitor_running()
            await render_unmute_panel(client, chat_id, query, True)
            active_chats_in_call.add(chat_id)
            asyncio.create_task(check_and_enforce_call_protection(chat_id, force=True))
            return
        else:
            settings = await get_call_protect_settings(chat_id)
            ensure_monitor_running()
            await render_call_protect_panel(client, chat_id, query, settings, panel_type="main")
            return

    # تبديل السماح بالتحدث وفك الكتم التلقائي (في القنوات والمجموعات)
    if data.startswith("cp_toggle_unmute_"):
        new_state = not settings.get("auto_unmute", False)
        if new_state:
            needs_promo, ub, ub_mention, ub_id = await check_assistant_needs_promotion(chat_id)
            if needs_promo:
                text, markup = build_assistant_promotion_prompt(chat_id, ub_mention, ub_id, action="unmute")
                return await query.message.edit_text(text, reply_markup=markup, link_preview_options=LinkPreviewOptions(is_disabled=True))
        await update_call_protect_settings(chat_id, {"auto_unmute": new_state})
        await query.answer("✅ تم التحديث")
        await render_unmute_panel(client, chat_id, query, new_state)
        if new_state:
            active_chats_in_call.add(chat_id)
            asyncio.create_task(check_and_enforce_call_protection(chat_id, force=True))
        else:
            if not settings.get("enabled"):
                active_chats_in_call.discard(chat_id)

    # 1. تفعيل / تعطيل الحماية العامة
    elif data.startswith("cp_toggle_main_"):
        new_state = not settings.get("enabled", False)
        if new_state:
            needs_promo, ub, ub_mention, ub_id = await check_assistant_needs_promotion(chat_id)
            if needs_promo:
                text, markup = build_assistant_promotion_prompt(chat_id, ub_mention, ub_id, action="panel")
                return await query.message.edit_text(text, reply_markup=markup, link_preview_options=LinkPreviewOptions(is_disabled=True))
        await update_call_protect_settings(chat_id, {"enabled": new_state})
        await query.answer("✅ تم التحديث")
        new_settings = await get_call_protect_settings(chat_id)
        await render_call_protect_panel(client, chat_id, query, new_settings, panel_type="main")
        if new_state:
            active_chats_in_call.add(chat_id)
            asyncio.create_task(check_and_enforce_call_protection(chat_id, force=True))
        else:
            if not settings.get("auto_unmute"):
                active_chats_in_call.discard(chat_id)

    # 2. تبديل شرط الأسماء الطويلة
    elif data.startswith("cp_toggle_longnames_"):
        new_state = not settings.get("long_names", False)
        await update_call_protect_settings(chat_id, {"long_names": new_state})
        await query.answer("✅ تم التحديث")
        new_settings = await get_call_protect_settings(chat_id)
        await render_call_protect_panel(client, chat_id, query, new_settings, panel_type="main")
        if settings.get("enabled"):
            asyncio.create_task(check_and_enforce_call_protection(chat_id, force=True))

    # 3. تبديل شرط فتح الكاميرا ومشاركة الشاشة
    elif data.startswith("cp_toggle_camera_"):
        new_state = not settings.get("camera", False)
        await update_call_protect_settings(chat_id, {"camera": new_state})
        await query.answer("✅ تم التحديث")
        new_settings = await get_call_protect_settings(chat_id)
        await render_call_protect_panel(client, chat_id, query, new_settings, panel_type="main")
        if settings.get("enabled"):
            asyncio.create_task(check_and_enforce_call_protection(chat_id, force=True))

    # 4. تبديل شرط الانضمام عبر القنوات
    elif data.startswith("cp_toggle_channels_"):
        new_state = not settings.get("channels", False)
        await update_call_protect_settings(chat_id, {"channels": new_state})
        await query.answer("✅ تم التحديث")
        new_settings = await get_call_protect_settings(chat_id)
        await render_call_protect_panel(client, chat_id, query, new_settings, panel_type="main")
        if settings.get("enabled"):
            asyncio.create_task(check_and_enforce_call_protection(chat_id, force=True))

    # 5. تبديل شرط أعضاء خارج المجموعة
    elif data.startswith("cp_toggle_outsiders_"):
        new_state = not settings.get("outsiders", False)
        await update_call_protect_settings(chat_id, {"outsiders": new_state})
        await query.answer("✅ تم التحديث")
        new_settings = await get_call_protect_settings(chat_id)
        await render_call_protect_panel(client, chat_id, query, new_settings, panel_type="main")
        if settings.get("enabled"):
            asyncio.create_task(check_and_enforce_call_protection(chat_id, force=True))

    # 6. فتح قائمة اختيار العقوبة
    elif data.startswith("cp_menu_punish_"):
        current_punish = settings.get("punishment", "طرد من الكول")
        await render_call_protect_panel(client, chat_id, query, settings, panel_type="punish", extra=current_punish)

    # 7. حفظ العقوبة المحددة
    elif data.startswith("cp_set_punish_") and punish_selected:
        await update_call_protect_settings(chat_id, {"punishment": punish_selected})
        await query.answer(f"✅ تم تحديد العقوبة: {punish_selected}")
        new_settings = await get_call_protect_settings(chat_id)
        await render_call_protect_panel(client, chat_id, query, new_settings, panel_type="punish", extra=punish_selected)

    # 8. عرض قائمة المحظورين
    elif data.startswith("cp_menu_banned_"):
        banned_list = settings.get("banned_users", [])
        await render_call_protect_panel(client, chat_id, query, settings, panel_type="banned", extra=banned_list)

    # 9. مسح قائمة المحظورين
    elif data.startswith("cp_clear_banned_"):
        await update_call_protect_settings(chat_id, {"banned_users": []})
        await query.answer("🗑 تم مسح قائمة المحظورين بنجاح!", show_alert=True)
        new_settings = await get_call_protect_settings(chat_id)
        await render_call_protect_panel(client, chat_id, query, new_settings, panel_type="banned", extra=[])

    # 10. العودة للقائمة الرئيسية
    elif data.startswith("cp_back_main_"):
        await render_call_protect_panel(client, chat_id, query, settings, panel_type="main")

    # 11. إغلاق اللوحة
    elif data.startswith("cp_close_"):
        try:
            panel_owners.pop(query.message.id, None)
            await query.message.delete()
        except Exception:
            pass


# =====================================================================
# Real-Time Event Triggers & Watchdog Engine
# =====================================================================

_monitor_task = None


def ensure_monitor_running():
    """التأكد من تشغيل محرك المراقبة في الخلفية وتسجيل معالجات الأحداث."""
    global _monitor_task
    register_assistant_raw_handlers()
    if _monitor_task is None or _monitor_task.done():
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                _monitor_task = loop.create_task(call_protection_monitor())
        except Exception:
            pass


async def call_protection_monitor():
    """
    محرك المراقبة الذكي (Event-Driven Watchdog):
    1. عند بدء التشغيل: يقوم بمزامنة أولية خفيفة للجروبات المفعلة لمعرفة المكالمات المفتوحة حالياً.
    2. في الوضع الطبيعي: يراقب فقط الجروبات التي لديها مكالمة نشطة حالياً (Active Pool).
       إذا كانت جميع المكالمات مغلقة عبر الـ 50 جروب، ينام المحرك تماماً بدون إرسال أي طلب لتيليجرام (0% استهلاك و 0% FloodWait)!
    """
    await asyncio.sleep(3)
    register_assistant_raw_handlers()

    # مزامنة سريعة للأيدي في الذاكرة دون أي طلبات شبكة
    try:
        async for doc in call_prot_col.find({"$or": [{"enabled": True}, {"auto_unmute": True}]}):
            active_chats_in_call.add(doc["_id"])
    except Exception:
        pass

    # نظام الأحداث اللحظية الخامل تماماً (Pure Event-Driven Watchdog):
    # لا يوجد أي فحص دوري أو استهلاك شبكة أثناء خمول المكالمات (0% CPU و 0% FloodWait)
    while True:
        try:
            register_assistant_raw_handlers()
        except Exception:
            pass
        await asyncio.sleep(60)


@app.on_message(filters.video_chat_started, group=771123)
async def call_protect_started(client: Client, message: Message):
    """حدث بدء مكالمة جديدة - إدخال الجروب فوراً في حوض المراقبة."""
    chat_id = message.chat.id
    active_chats_in_call.add(chat_id)


@app.on_message(filters.video_chat_ended, group=771123)
async def call_protect_ended(client: Client, message: Message):
    """حدث انتهاء المكالمة - إخراج الجروب فوراً من حوض المراقبة."""
    chat_id = message.chat.id
    active_chats_in_call.discard(chat_id)
    call_full_cache.pop(chat_id, None)
    old_call_id = active_calls_cache.pop(chat_id, None)
    if old_call_id:
        call_to_chat_cache.pop(old_call_id, None)

    for (c, u) in list(unmuted_participants):
        if c == chat_id:
            unmuted_participants.discard((c, u))

    settings = await get_call_protect_settings(chat_id)
    if settings.get("enabled"):
        duration = getattr(message.video_chat_ended, "duration", 0)
        m, s = divmod(duration, 60)
        h, m = divmod(m, 60)
        dur_str = f"{h} ساعة و {m} دقيقة" if h else f"{m} دقيقة و {s} ثانية" if m else f"{s} ثانية"

        notify_msg = (
            f"<b><blockquote>🔕 تم إغلاق المكالمة الصوتية</blockquote></b>\n"
            f"<b>• مدة المكالمة:</b> <code>{dur_str}</code>\n"
            f"<b>• حالة المراقبة:</b> <code>خاملة حتى بدء كول جديد 💤</code>"
        )
        try:
            await app.send_message(chat_id, notify_msg)
        except Exception:
            pass


@app.on_message(filters.video_chat_members_invited, group=771123)
async def call_protect_invited(client: Client, message: Message):
    """حدث دعوة أعضاء للمكالمة."""
    active_chats_in_call.add(message.chat.id)


async def fast_realtime_unmute(
    client: Client,
    chat_id: int,
    call_input,
    target_id: int,
    is_channel: bool,
    participant,
    users_dict: dict = None,
    chats_dict: dict = None,
):
    """
    فك كتم فوري لحظي للمنضم الجديد في جزء من الثانية (Pure Event-Driven):
    يستخدم كائن المكالمة القادم مباشرة في التحديث دون أي استهلاك شبكة إضافي.
    """
    users_dict = users_dict or {}
    chats_dict = chats_dict or {}

    target_name = str(target_id)
    input_peer = None

    if not is_channel:
        u = users_dict.get(target_id)
        if u:
            target_name = f"{getattr(u, 'first_name', '') or ''} {getattr(u, 'last_name', '') or ''}".strip() or str(target_id)
            if hasattr(u, "access_hash"):
                input_peer = raw.types.InputPeerUser(user_id=u.id, access_hash=u.access_hash)
    else:
        c = chats_dict.get(target_id)
        if c:
            target_name = getattr(c, "title", "قناة") or "قناة"
            if hasattr(c, "access_hash"):
                input_peer = raw.types.InputPeerChannel(channel_id=c.id, access_hash=c.access_hash)

    # تحديد الحساب المنفذ (حساب المساعد حصراً لتفادي BOT_METHOD_INVALID)
    executor = client
    if client is app:
        ub = await get_active_assistant_client(chat_id)
        if ub and ub is not app:
            executor = ub
        else:
            for cl in getattr(userbot, "clients", []):
                if cl is not app:
                    executor = cl
                    break

    if not input_peer:
        try:
            input_peer = await executor.resolve_peer(target_id)
        except Exception as e_res:
            print(f"⚠️ [فك كتم فوري] تعذر resolve_peer لـ {target_id}: {e_res}")
            return

    cl_label = getattr(getattr(executor, "me", None), "first_name", type(executor).__name__)

    # التحقق من كائن المكالمة ليكون متوافقاً مع الحساب المنفذ
    c_input = call_input
    if executor is not client or not isinstance(c_input, (raw.types.InputGroupCall, raw.types.InputGroupCallSlug)):
        c_input = await get_client_group_call_input(executor, chat_id, fallback_call=call_input)

    try:
        await executor.invoke(
            raw.functions.phone.EditGroupCallParticipant(
                call=c_input,
                participant=input_peer,
                muted=False,
            )
        )
        unmuted_participants.add((chat_id, target_id))
    except Exception as e_unmute:
        print(f"⚠️ [فك كتم لحظي] تعذر فك كتم {target_id} عبر {cl_label}: {e_unmute}")
        if "GROUPCALL_" in str(e_unmute):
            call_full_cache.pop(chat_id, None)
            active_calls_cache.pop(chat_id, None)


@app.on_raw_update(group=771124)
async def call_protect_raw_update_trigger(client: Client, update, users, chats):
    """
    استقبال تحديثات التيليجرام الخام اللحظية للمكالمات (Pure Event-Driven MTProto Updates):
    يلتقط انضمام الأعضاء، كتمهم، وفتح الكاميرا فور حدوثها في جزء من الثانية ويفك الكتم فوراً
    بدون أي حاجة لفحص دوري أو استهلاك شبكة.
    """
    try:
        # Case 1: تحديث حالة المكالمة نفسها (فتح أو إغلاق مكالمة)
        if isinstance(update, raw.types.UpdateGroupCall):
            chat_id = None
            raw_chat_id = getattr(update, "chat_id", None)
            if raw_chat_id:
                chat_id = -1000000000000 - raw_chat_id if raw_chat_id > 0 else raw_chat_id
            else:
                peer = getattr(update, "peer", None)
                if isinstance(peer, raw.types.PeerChannel):
                    chat_id = -1000000000000 - peer.channel_id
                elif isinstance(peer, raw.types.PeerChat):
                    chat_id = -peer.chat_id

            call_obj = getattr(update, "call", None)
            call_id = getattr(call_obj, "id", None) if call_obj else None
            cl_label = getattr(getattr(client, "me", None), "first_name", type(client).__name__)

            if isinstance(call_obj, raw.types.GroupCallDiscarded):
                if chat_id:
                    active_chats_in_call.discard(chat_id)
                    old_c = active_calls_cache.pop(chat_id, None)
                    if old_c:
                        call_to_chat_cache.pop(old_c, None)
                    call_full_cache.pop(chat_id, None)
                    for (c, u) in list(unmuted_participants):
                        if c == chat_id:
                            unmuted_participants.discard((c, u))
            elif isinstance(call_obj, raw.types.GroupCall):
                if chat_id:
                    active_chats_in_call.add(chat_id)
                    call_to_chat_cache[call_obj.id] = chat_id
                    active_calls_cache[chat_id] = call_obj.id

        # Case 2: تحديث مشاركي المكالمة (انضمام عضو، كتم، فتح كاميرا، شاشة، إلخ)
        elif isinstance(update, raw.types.UpdateGroupCallParticipants):
            call_id = getattr(update.call, "id", None) if getattr(update, "call", None) else None
            chat_id = call_to_chat_cache.get(call_id) if call_id else None
            if not chat_id and call_id:
                for c_id, c_call_id in list(active_calls_cache.items()):
                    if c_call_id == call_id:
                        chat_id = c_id
                        call_to_chat_cache[call_id] = chat_id
                        break
                if not chat_id and len(active_chats_in_call) == 1:
                    chat_id = list(active_chats_in_call)[0]
                    call_to_chat_cache[call_id] = chat_id

            parts = getattr(update, "participants", [])
            if not parts:
                return

            if chat_id:
                s = await get_call_protect_settings(chat_id)
                auto_unmute = s.get("auto_unmute", False)
                enabled = s.get("enabled", False)

                if not auto_unmute and not enabled:
                    return

                u_dict = users if isinstance(users, dict) else {getattr(u, "id", None): u for u in (users or [])}
                c_dict = chats if isinstance(chats, dict) else {getattr(c, "id", None): c for c in (chats or [])}

                bot_id_val = app.me.id if getattr(app, "me", None) else None
                assistants_ids = [getattr(c, "id", None) or getattr(getattr(c, "me", None), "id", None) for c in getattr(userbot, "clients", [])]

                for p in parts:
                    is_left = getattr(p, "left", False)
                    is_self = getattr(p, "self", False)
                    peer = getattr(p, "peer", None)

                    target_id = None
                    is_channel = False
                    if isinstance(peer, raw.types.PeerUser):
                        target_id = peer.user_id
                    elif isinstance(peer, raw.types.PeerChannel):
                        target_id = peer.channel_id
                        is_channel = True

                    if not target_id or is_self:
                        continue

                    if is_left:
                        unmuted_participants.discard((chat_id, target_id))
                        continue

                    if target_id == bot_id_val or target_id in assistants_ids:
                        continue

                    # 1. فك الكتم اللحظي المباشر عند الانضمام
                    if auto_unmute:
                        is_muted = getattr(p, "muted", False)
                        can_self = getattr(p, "can_self_unmute", True)
                        if (is_muted or not can_self) and (chat_id, target_id) not in unmuted_participants:
                            asyncio.create_task(
                                fast_realtime_unmute(
                                    client=client,
                                    chat_id=chat_id,
                                    call_input=update.call,
                                    target_id=target_id,
                                    is_channel=is_channel,
                                    participant=p,
                                    users_dict=u_dict,
                                    chats_dict=c_dict,
                                )
                            )

                    # 2. تطبيق قواعد الحماية اللحظية (كاميرا، أسماء طويلة، انضمام بقنوات)
                    if enabled:
                        is_admin = await is_admin_or_higher(chat_id, target_id)
                        if not is_admin:
                            video = getattr(p, "video", None)
                            pres = getattr(p, "presentation", None)
                            is_video = bool((video and not getattr(video, "paused", False)) or (pres and not getattr(pres, "paused", False)))

                            target_name = str(target_id)
                            peer_obj = None
                            if not is_channel:
                                u_obj = u_dict.get(target_id)
                                if u_obj:
                                    target_name = f"{getattr(u_obj, 'first_name', '') or ''} {getattr(u_obj, 'last_name', '') or ''}".strip() or str(target_id)
                                    peer_obj = u_obj
                            else:
                                c_obj = c_dict.get(target_id)
                                if c_obj:
                                    target_name = getattr(c_obj, "title", "قناة") or "قناة"
                                    peer_obj = c_obj

                            now = time.time()
                            if (chat_id, target_id) not in recent_actions or (now - recent_actions[(chat_id, target_id)]) > 20:
                                violation = None
                                punishment = s.get("punishment", "طرد من الكول")
                                if s.get("camera", False) and is_video:
                                    violation = ("فتح الكاميرا ومشاركة الشاشة", target_id, target_name, is_channel, peer_obj)
                                elif s.get("channels", False) and is_channel:
                                    violation = ("الانضمام عبر القنوات", target_id, target_name, True, peer_obj)
                                elif s.get("long_names", False) and len(target_name) > 25:
                                    violation = ("الأسماء الطويلة", target_id, target_name, is_channel, peer_obj)

                                if violation:
                                    r_reason, r_tid, r_tname, r_chan, r_pobj = violation
                                    recent_actions[(chat_id, target_id)] = now
                                    asyncio.create_task(
                                        apply_violation_punishment(
                                            chat_id=chat_id,
                                            call=update.call,
                                            participant=p,
                                            target_id=r_tid,
                                            target_name=r_tname,
                                            is_channel=r_chan,
                                            peer_obj=r_pobj,
                                            punishment=punishment,
                                            reason=r_reason,
                                        )
                                    )

    except Exception as e:
        print(f"⚠️ [RawUpdate] خطأ في معالجة الحدث الخام: {e}")
