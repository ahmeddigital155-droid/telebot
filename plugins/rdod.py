import asyncio
from datetime import datetime
import json
import os
import random
import re
from pyrogram import enums, filters, types, Client
from config import OWNER_ID, bot_id, BOU_USER, zombie_id, BOT_NAME, channel_source, group
from zombie import app, config, db, lang, anon
from zombie.core.userbot import userbot
from pyrogram.types import ChatPermissions, ChatPrivileges
from zombie.admin.ask import zom_ask, extract_user
from zombie.core.permissions import is_group_admin, is_group_creator, is_group_owner, is_group_vip, is_main_developer, is_sub_developer
from zombie.plugins.must_join import checkg_member_status
from zombie.plugins.locks import LOCK_NAMES
from zombie.plugins.start import gen_ot
from zombie.core.mongo import mongo
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
from zombie.helpers import buttons, utils, emojis
from pyrogram.enums import ChatType, ChatMemberStatus, ButtonStyle
from pyrogram.types import (InlineKeyboardButton,CallbackQuery,
                            InlineKeyboardMarkup, ReplyKeyboardMarkup, Message)
from pyrogram.errors import FloodWait, FilePartInvalid, RPCError


#............................................ الردود ........................................................................... 
rododda = db.rododda
global_replies = db.global_replies

def serialize_entities(entities):
    if not entities: return None
    return [{"type": str(e.type).split(".")[-1], "offset": e.offset, "length": e.length, "custom_emoji_id": e.custom_emoji_id} for e in entities]

def deserialize_entities(data):
    if not data: return None
    res = []
    for d in data:
        etype = getattr(enums.MessageEntityType, d["type"].upper(), enums.MessageEntityType.BOLD)
        res.append(types.MessageEntity(type=etype, offset=d["offset"], length=d["length"], custom_emoji_id=d.get("custom_emoji_id")))
    return res

def get_reply_html(reply_data: dict) -> str:
    raw_text = reply_data.get("caption_html") or reply_data.get("caption") or reply_data.get("data") or ""
    entities_data = reply_data.get("entities")
    if entities_data and not any(tag in str(raw_text) for tag in ["<b", "<i", "<blockquote", "<emoji", "<tg-emoji"]):
        try:
            from pyrogram.parser.html import HTML
            entities = deserialize_entities(entities_data)
            if entities:
                return HTML.unparse(raw_text, entities)
        except Exception:
            pass
    return str(raw_text)


def is_reply_triggered(reply_name: str, message_text: str) -> bool:
    if not reply_name or not message_text:
        return False
    
    reply_name = reply_name.strip()
    message_text = message_text.strip()
    
    # تطابق تام بين الرسالة واسم الرد
    if reply_name.lower() == message_text.lower():
        return True
    
    # تطابق ككلمة أو عبارة مستقلة (تجنب مطابقة جزء من كلمة مثل "مح" داخل "محمد")
    try:
        pattern = rf"(?<!\w){re.escape(reply_name)}(?!\w)"
        if re.search(pattern, message_text, re.IGNORECASE):
            return True
    except Exception:
        pass
        
    return False
@app.on_message(filters.text & filters.group & filters.regex(r"^شسيييشسيشسيضص$"), group=321552)
async def show_all_replies(client, message):
    group_id = str(message.chat.id)
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return False
    user_id = message.from_user.id
    member = await client.get_chat_member(message.chat.id, user_id)
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n√")

    if group_id not in rododda or not rododda[group_id]:
        return await message.reply_text(f"{emojis.info()} | لا توجد ردود محفوظة في هذه المجموعة.")
    
    lines = []
    for i, (name, content) in enumerate(rododda[group_id].items(), 1):
        type_icon = {
            "text": f"{emojis.custom(emojis.IDS.NOTE, '📝')} نص",
            "photo": f"{emojis.custom(emojis.IDS.PHOTO, '🖼')} صورة",
            "video": f"{emojis.custom(emojis.IDS.VIDEO, '🎥')} فيديو",
            "animation": f"{emojis.custom(emojis.IDS.SPARKLE_S, '🎆')} متحركة",
            "voice": f"{emojis.custom(emojis.IDS.MIC, '🎙')} بصمة",
            "audio": f"{emojis.custom(emojis.IDS.MUSIC, '🎵')} أغنية"
        }.get(content.get("type", "text"), f"{emojis.box()} وسائط")
        lines.append(f"<b>{i}</b> ↬ ‹ <code>{name}</code> › ࿓ {type_icon}")
    
    text = (
        f"<blockquote><b>{emojis.custom(emojis.IDS.NOTE, '📝')}  قـائـمـة الـردود فـي الـمـجـمـوعـة</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} عدد الردود ⇜</b> <code>{len(lines)}</code> رد\n"
        f"<blockquote expandable>" + "\n".join(lines) + "</blockquote>"
    )
    await message.reply_text(text, parse_mode=enums.ParseMode.HTML)


@app.on_message(filters.regex("حذف الردود") & filters.group, group=45852)
async def delete_all_replies(client, message):
    group_id = str(message.chat.id)
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return False
    user_id = message.from_user.id
    member = await client.get_chat_member(message.chat.id, user_id)
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n√")
    if group_id not in rododda or not rododda[group_id]:
        return await message.reply_text(f"{emojis.info()} | لا توجد ردود لحذفها.")
    try:
        ask = await zom_ask(
            client, message,
            f"<blockquote><b>{emojis.warning()}   تـحـذيـر حـذف الـردود</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} هل أنت متأكد أنك تريد حذف جميع الردود في هذه المجموعة؟</b>\n"
            f"<b>{emojis.bullet()} أرسل <code>نعم</code> للتأكيد أو <code>إلغاء</code> للإلغاء {emojis.down()}</b>",
            user_id=user_id
        )
        if ask and ask.text and ask.text.strip().lower() == "نعم":
            await rododda.delete(group_id)
            await message.reply_text(f"<blockquote><b>{emojis.check()} تم حذف جميع الردود بنجاح.</b></blockquote>", parse_mode=enums.ParseMode.HTML)
        else:
            await client.send_message(group_id, f"<blockquote><b>{emojis.cross()} تم إلغاء العملية.</b></blockquote>", parse_mode=enums.ParseMode.HTML)
    except Exception:
        await client.send_message(group_id, f"<blockquote><b>{emojis.warning()} حدث خطأ أثناء العملية.</b></blockquote>", parse_mode=enums.ParseMode.HTML)

# —————————————————————————————— نظام إدارة الردود التفاعلية والأزرار الملونة ——————————————————————————————

reply_sessions = {}

COLOR_NAMES = {
    "primary": "أزرق",
    "success": "أخضر",
    "danger": "أحمر",
    "default": "شفاف",
}

def build_reply_markup(buttons_data):
    if not buttons_data:
        return None
    keyboard = []
    style_map = {
        "primary": ButtonStyle.PRIMARY,
        "success": ButtonStyle.SUCCESS,
        "danger": ButtonStyle.DANGER,
        "default": ButtonStyle.DEFAULT,
    }
    for b in buttons_data:
        b_text = b.get("text", "رابط")
        b_url = b.get("url", "https://t.me")
        b_style = style_map.get(b.get("style", "primary"), ButtonStyle.PRIMARY)
        keyboard.append([
            buttons.smart_btn(text=b_text, url=b_url, icon_id=emojis.BTN.ADD, fallback_emoji=emojis.STATUS.PLUS, style=b_style)
        ])
    return InlineKeyboardMarkup(keyboard) if keyboard else None

def extract_message_reply_data(msg: Message) -> dict:
    if msg.text:
        text_html = getattr(msg.text, "html", None) or msg.text
        return {"type": "text", "data": text_html, "caption": text_html, "caption_html": text_html, "buttons": []}
    elif msg.photo:
        cap_html = getattr(msg.caption, "html", None) or (msg.caption or "")
        return {"type": "photo", "data": msg.photo.file_id, "caption": cap_html, "caption_html": cap_html, "buttons": []}
    elif msg.video:
        cap_html = getattr(msg.caption, "html", None) or (msg.caption or "")
        return {"type": "video", "data": msg.video.file_id, "caption": cap_html, "caption_html": cap_html, "buttons": []}
    elif msg.animation:
        cap_html = getattr(msg.caption, "html", None) or (msg.caption or "")
        return {"type": "animation", "data": msg.animation.file_id, "caption": cap_html, "caption_html": cap_html, "buttons": []}
    elif msg.voice:
        return {"type": "voice", "data": msg.voice.file_id, "caption": "", "caption_html": "", "buttons": []}
    elif msg.audio:
        cap_html = getattr(msg.caption, "html", None) or (msg.caption or "")
        return {"type": "audio", "data": msg.audio.file_id, "caption": cap_html, "caption_html": cap_html, "buttons": []}
    elif msg.sticker:
        return {"type": "sticker", "data": msg.sticker.file_id, "caption": "", "caption_html": "", "buttons": []}
    return None

def get_reply_panel_text(reply_name: str, reply_data: dict) -> str:
    type_names = {
        "text": f"{emojis.custom(emojis.IDS.NOTE, '📝')} نص",
        "photo": f"{emojis.custom(emojis.IDS.PHOTO, '🖼')} صورة",
        "video": f"{emojis.custom(emojis.IDS.VIDEO, '🎥')} فيديو",
        "animation": f"{emojis.custom(emojis.IDS.SPARKLE_S, '🎆')} متحركة",
        "voice": f"{emojis.custom(emojis.IDS.MIC, '🎙')} بصمة صوتية",
        "audio": f"{emojis.custom(emojis.IDS.MUSIC, '🎵')} ملف صوتي / أغنية",
        "sticker": f"{emojis.custom(emojis.IDS.MASK, '🎭')} ملصق"
    }
    content_type = type_names.get(reply_data.get("type", "text"), "محتوى")
    btns_count = len(reply_data.get("buttons", []))
    
    text = (
        f"<blockquote><b>{emojis.shield()}  إعـدادات الـرد ‹ {reply_name} ›</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} اسم الرد ⇜</b> <code>{reply_name}</code>\n"
        f"<b>{emojis.bullet()} نوع المحتوى ⇜</b> {content_type}\n"
        f"<b>{emojis.bullet()} الأزرار المرفقة ⇜</b> {btns_count} زر\n\n"
        f"<blockquote>يمكنك إضافة أزرار بألوان مخصصة (أزرق، أخضر، أحمر، شفاف) وتعيين روابطها، أو حفظ الرد {emojis.down()}</blockquote>"
    )
    return text

def get_reply_panel_markup(user_id: int, buttons_list: list) -> InlineKeyboardMarkup:
    kb = []
    # 1. معاينة حية لأزرار الرد الحالية
    style_map = {
        "primary": ButtonStyle.PRIMARY,
        "success": ButtonStyle.SUCCESS,
        "danger": ButtonStyle.DANGER,
        "default": ButtonStyle.DEFAULT,
    }
    if buttons_list:
        for b in buttons_list:
            b_style = style_map.get(b.get("style", "primary"), ButtonStyle.PRIMARY)
            kb.append([
                buttons.smart_btn(text=b.get("text", "رابط"), url=b.get("url", "https://t.me"), icon_id=emojis.IDS.CLIP, fallback_emoji=emojis.STATUS.CLIP, style=b_style)
            ])

    action_row = [
        buttons.smart_btn("إضافة زر", callback_data=f"rd_add_{user_id}", icon_id=emojis.BTN.ADD, fallback_emoji=emojis.STATUS.PLUS, style=ButtonStyle.PRIMARY)
    ]
    if buttons_list:
        action_row.append(
            buttons.smart_btn("حذف زر", callback_data=f"rd_delmenu_{user_id}", icon_id=emojis.BTN.DELETE, fallback_emoji=emojis.STATUS.DELETE, style=ButtonStyle.DANGER)
        )
    kb.append(action_row)

    kb.append([
        buttons.smart_btn("تعديل المحتوى", callback_data=f"rd_edit_{user_id}", icon_id=emojis.BTN.EDIT, fallback_emoji=emojis.STATUS.EDIT, style=ButtonStyle.PRIMARY),
        buttons.smart_btn("تجربة الرد", callback_data=f"rd_test_{user_id}", icon_id=emojis.BTN.EYE, fallback_emoji=emojis.STATUS.EYE, style=ButtonStyle.PRIMARY)
    ])
    kb.append([
        buttons.smart_btn("حفظ وإنهاء", callback_data=f"rd_save_{user_id}", icon_id=emojis.BTN.SAVE, fallback_emoji=emojis.STATUS.CHECK, style=ButtonStyle.SUCCESS),
        buttons.smart_btn("قائمة الردود", callback_data=f"rd_list_{user_id}", icon_id=emojis.BTN.LIST, fallback_emoji=emojis.STATUS.LIST, style=ButtonStyle.SUCCESS)
    ])
    return InlineKeyboardMarkup(kb)

def get_edit_replies_markup(user_id: int, reply_names: list, page: int = 0, per_page: int = 10) -> tuple:
    total = len(reply_names)
    total_pages = max(1, (total + per_page - 1) // per_page)
    page = max(0, min(page, total_pages - 1))
    
    start = page * per_page
    end = min(start + per_page, total)
    current_names = reply_names[start:end]
    
    text = (
        f"<blockquote><b>{emojis.custom(emojis.IDS.GEAR, '⚙️')}  قـائـمـة الـردود لـلـتـعـديـل</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} اضغط على أي رد للبدء في تعديله {emojis.down()}:</b>\n"
        f"<b>{emojis.bullet()} إجمالي الردود ⇜</b> <code>{total}</code> رد"
    )
    
    kb = []
    row = []
    for i, name in enumerate(current_names):
        global_idx = start + i
        btn_text = f"‹ {name} ›"
        row.append(
            buttons.smart_btn(
                text=btn_text,
                callback_data=f"rd_sel_{user_id}_{global_idx}",
                icon_id=emojis.BTN.NOTE,
                fallback_emoji=emojis.STATUS.NOTE,
                style=ButtonStyle.PRIMARY
            )
        )
        if len(row) == 2:
            kb.append(row)
            row = []
    if row:
        kb.append(row)
        
    nav_row = []
    if page > 0:
        nav_row.append(
            buttons.smart_btn(
                text="السابق",
                callback_data=f"rd_epg_{user_id}_{page - 1}",
                icon_id=emojis.BTN.PREV,
                fallback_emoji=emojis.STATUS.PREV,
                style=ButtonStyle.DEFAULT
            )
        )
    if total_pages > 1:
        nav_row.append(
            buttons.smart_btn(
                text=f"{page + 1}/{total_pages}",
                callback_data="rd_noop",
                icon_id=emojis.BTN.NOTE,
                fallback_emoji=emojis.STATUS.NOTE,
                style=ButtonStyle.DEFAULT
            )
        )
    if page < total_pages - 1:
        nav_row.append(
            buttons.smart_btn(
                text="التالي",
                callback_data=f"rd_epg_{user_id}_{page + 1}",
                icon_id=emojis.BTN.NEXT,
                fallback_emoji=emojis.STATUS.NEXT,
                style=ButtonStyle.DEFAULT
            )
        )
    if nav_row:
        kb.append(nav_row)
        
    kb.append([
        buttons.close(callback_data=f"rd_close_{user_id}", text="إغلاق")
    ])
    
    return text, InlineKeyboardMarkup(kb)

def get_color_selection_markup(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            buttons.smart_btn(
                text="أزرق",
                callback_data=f"rd_clr_{user_id}_primary",
                icon_id=emojis.BTN.BLUE_CIRCLE,
                fallback_emoji=emojis.STATUS.BLUE_CIRCLE,
                style=ButtonStyle.PRIMARY
            ),
        ],
        [
            buttons.smart_btn(
                text="أخضر",
                callback_data=f"rd_clr_{user_id}_success",
                icon_id=emojis.BTN.GREEN_CIRCLE,
                fallback_emoji=emojis.STATUS.GREEN_CIRCLE,
                style=ButtonStyle.SUCCESS
            ),
        ],
        [
            buttons.smart_btn(
                text="أحمر",
                callback_data=f"rd_clr_{user_id}_danger",
                icon_id=emojis.BTN.RED_CIRCLE,
                fallback_emoji=emojis.STATUS.RED_CIRCLE,
                style=ButtonStyle.DANGER
            ),
        ],
        [
            buttons.smart_btn(
                text="شفاف",
                callback_data=f"rd_clr_{user_id}_default",
                icon_id=emojis.BTN.WHITE_CIRCLE,
                fallback_emoji=emojis.STATUS.WHITE_CIRCLE,
                style=ButtonStyle.DEFAULT
            ),
        ],
        [
            buttons.back(callback_data=f"rd_back_{user_id}", text="رجوع")
        ]
    ])

def get_delete_button_markup(user_id: int, buttons_list: list) -> InlineKeyboardMarkup:
    kb = []
    style_map = {
        "primary": ButtonStyle.PRIMARY,
        "success": ButtonStyle.SUCCESS,
        "danger": ButtonStyle.DANGER,
        "default": ButtonStyle.DEFAULT,
    }
    for idx, b in enumerate(buttons_list):
        b_style = style_map.get(b.get("style", "primary"), ButtonStyle.DANGER)
        kb.append([
            buttons.smart_btn(
                text=f"حذف: {b.get('text', '')}",
                callback_data=f"rd_rm_{user_id}_{idx}",
                icon_id=emojis.BTN.DELETE,
                fallback_emoji=emojis.STATUS.DELETE,
                style=b_style
            )
        ])
    kb.append([
        buttons.back(callback_data=f"rd_back_{user_id}", text="رجوع للإعدادات")
    ])
    return InlineKeyboardMarkup(kb)


@app.on_message(filters.regex(r"^(\/)?(حذف رد)$") & filters.group, group=51245552)
async def delete_reply(client, message):
    group_id = str(message.chat.id)
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> حذف رد {emojis.stop()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    try:
        ask = await zom_ask(
            client, message,
            f"<blockquote><b>{emojis.custom(emojis.IDS.DELETE, '🗑️')}   حـذف رد</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} أرسل الآن اسم الرد الذي تريد حذفه من المجموعة {emojis.note()}:</b>"
        )
        if not ask or not ask.text:
            return
        reply_name = ask.text.strip()
        current_rdod = rododda.get_data(group_id, {})
        if reply_name in current_rdod:
            del current_rdod[reply_name]
            await rododda.set(group_id, current_rdod)
            await message.reply_text(
                f"<blockquote><b>{emojis.check()}   تـم حـذف الـرد</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} الرد ⇜</b> <code>{reply_name}</code> تم حذفه بنجاح {emojis.custom(emojis.IDS.DELETE, '🗑️')}"
            )
        else:
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   رد غير موجود</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} الرد ⇜</b> <code>{reply_name}</code> غير موجود في المجموعة!"
            )
    except Exception as e:
        print(f"Error in delete_reply: {e}")
        await message.reply_text(f"{emojis.cross()} حدث خطأ: {e}")


@app.on_message(filters.regex(r"^(\/)?(اضف رد|أضف رد)$") & filters.group, group=5587552)
async def add_reply(client, message):
    group_id = str(message.chat.id)
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return False
    user_id = message.from_user.id
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> اضف رد {emojis.stop()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    try:
        ask1 = await zom_ask(
            client, message,
            f"<blockquote><b>{emojis.custom(emojis.IDS.NOTE, '📝')}   إضـافـة رد جـديـد</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} ارسل اسم الرد ليتم اضافته {emojis.custom(emojis.IDS.SPARKLE_S, '✨')}</b>",
            user_id=user_id
        )
        if not ask1 or not ask1.text:
            return
        reply_name = ask1.text.strip()
        if reply_name.lower() in ["الغاء", "إلغاء", "/cancel"]:
            return await message.reply_text(f"{emojis.check()} تم إلغاء الإضافة.")

        ask2 = await zom_ask(
            client, message,
            f"<blockquote><b>{emojis.custom(emojis.IDS.NOTE, '📝')}   مـحـتـوى الـرد ‹ {reply_name} ›</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} قم بارسال الرد الان .</b>\n"
            f"<blockquote expandable>— — — — —\n"
            f"<b>#username</b> ↬ معرف المستخدم\n"
            f"<b>#msgs</b> ↬ عدد الرسائل\n"
            f"<b>#name</b> ↬ اسم المستخدم\n"
            f"<b>#id</b> ↬ ايدي المستخدم\n"
            f"<b>#stast</b> ↬ رتبة المستخدم</blockquote>",
            user_id=user_id
        )
        if not ask2:
            return

        reply_data = extract_message_reply_data(ask2)
        if not reply_data:
            return await message.reply_text(f"{emojis.warning()} نوع المحتوى غير مدعوم.")

        current_rdod = rododda.get_data(group_id, {})
        existing_buttons = current_rdod.get(reply_name, {}).get("buttons", [])
        reply_data["buttons"] = existing_buttons
        current_rdod[reply_name] = reply_data
        await rododda.set(group_id, current_rdod)

        reply_sessions[user_id] = {
            "group_id": group_id,
            "reply_name": reply_name,
        }

        panel_text = get_reply_panel_text(reply_name, reply_data)
        panel_markup = get_reply_panel_markup(user_id, reply_data.get("buttons", []))
        await message.reply_text(panel_text, reply_markup=panel_markup)

    except Exception as e:
        print(f"Error in add_reply: {e}")
        await message.reply_text(f"{emojis.cross()} حدث خطأ أثناء إضافة الرد: {e}")


@app.on_message(filters.regex(r"^(\/)?(تعديل رد|الردود|تعديل الردود|تعديل الرد)$") & filters.group, group=5587553)
async def edit_reply_cmd(client, message):
    group_id = str(message.chat.id)
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return False
    user_id = message.from_user.id
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> تعديل الرد {emojis.stop()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    current_rdod = rododda.get_data(group_id, {})
    if not current_rdod:
        return await message.reply_text(
            f"<blockquote><b>{emojis.warning()}   لا توجد ردود</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} لا توجد أي ردود محفوظة في هذه المجموعة لتعديلها!</b>"
        )

    reply_names = list(current_rdod.keys())
    text, markup = get_edit_replies_markup(user_id, reply_names, page=0)
    await message.reply_text(text, reply_markup=markup)


@app.on_callback_query(filters.regex(r"^rd_sel_(\d+)_(\d+)$"))
async def handle_rd_select_reply(client, q: CallbackQuery):
    user_id = int(q.matches[0].group(1))
    global_idx = int(q.matches[0].group(2))
    if user_id != q.from_user.id:
        return await q.answer(f"{emojis.STATUS.WARNING} هذا الإجراء مخصص لمدير الرد فقط!", show_alert=True)
    
    group_id = str(q.message.chat.id)
    current_rdod = rododda.get_data(group_id, {})
    reply_names = list(current_rdod.keys())
    
    if not (0 <= global_idx < len(reply_names)):
        return await q.answer("الرد لم يعد موجوداً!", show_alert=True)
    
    reply_name = reply_names[global_idx]
    reply_data = current_rdod[reply_name]
    reply_sessions[user_id] = {
        "group_id": group_id,
        "reply_name": reply_name,
    }
    
    panel_text = get_reply_panel_text(reply_name, reply_data)
    panel_markup = get_reply_panel_markup(user_id, reply_data.get("buttons", []))
    await q.message.edit_text(panel_text, reply_markup=panel_markup)
    await q.answer()


@app.on_callback_query(filters.regex(r"^rd_epg_(\d+)_(\d+)$"))
async def handle_rd_edit_page(client, q: CallbackQuery):
    user_id = int(q.matches[0].group(1))
    page = int(q.matches[0].group(2))
    if user_id != q.from_user.id:
        return await q.answer(f"{emojis.STATUS.WARNING} ليس لديك الصلاحية!", show_alert=True)
    
    group_id = str(q.message.chat.id)
    current_rdod = rododda.get_data(group_id, {})
    reply_names = list(current_rdod.keys())
    
    text, markup = get_edit_replies_markup(user_id, reply_names, page=page)
    await q.message.edit_text(text, reply_markup=markup)
    await q.answer()


@app.on_callback_query(filters.regex(r"^rd_list_(\d+)$"))
async def handle_rd_list_back(client, q: CallbackQuery):
    user_id = int(q.matches[0].group(1))
    if user_id != q.from_user.id:
        return await q.answer(f"{emojis.STATUS.WARNING} ليس لديك الصلاحية!", show_alert=True)
    
    group_id = str(q.message.chat.id)
    current_rdod = rododda.get_data(group_id, {})
    reply_names = list(current_rdod.keys())
    
    if not reply_names:
        return await q.answer("لا توجد ردود محفوظة!", show_alert=True)
        
    text, markup = get_edit_replies_markup(user_id, reply_names, page=0)
    await q.message.edit_text(text, reply_markup=markup)
    await q.answer()


@app.on_callback_query(filters.regex(r"^rd_close_(\d+)$"))
async def handle_rd_close(client, q: CallbackQuery):
    user_id = int(q.matches[0].group(1))
    if user_id != q.from_user.id:
        return await q.answer(f"{emojis.STATUS.WARNING} ليس لديك الصلاحية!", show_alert=True)
    
    reply_sessions.pop(user_id, None)
    await q.message.delete()


@app.on_callback_query(filters.regex(r"^rd_noop$"))
async def handle_rd_noop(client, q: CallbackQuery):
    await q.answer()


@app.on_callback_query(filters.regex(r"^rd_add_(\d+)$"))
async def handle_rd_add_btn(client, q: CallbackQuery):
    user_id = int(q.matches[0].group(1))
    if user_id != q.from_user.id:
        return await q.answer(f"{emojis.STATUS.WARNING} هذا الإجراء مخصص لمدير الرد فقط!", show_alert=True)
    
    session = reply_sessions.get(user_id)
    if not session:
        return await q.answer("انتهت الجلسة، أعد كتابة الأمر مجدداً.", show_alert=True)
    
    reply_name = session["reply_name"]
    color_text = (
        f"<blockquote><b>{emojis.custom(emojis.IDS.PALETTE, '🎨')}   اخـتـيـار لـون الـزر الـجـديـد</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الرد ⇜</b> <code>{reply_name}</code>\n"
        f"<b>{emojis.bullet()} اختر لون الزر {emojis.down()}:</b>"
    )
    await q.message.edit_text(color_text, reply_markup=get_color_selection_markup(user_id))


@app.on_callback_query(filters.regex(r"^rd_clr_(\d+)_(primary|success|danger|default)$"))
async def handle_rd_color_pick(client, q: CallbackQuery):
    user_id = int(q.matches[0].group(1))
    chosen_color = q.matches[0].group(2)
    if user_id != q.from_user.id:
        return await q.answer(f"{emojis.STATUS.WARNING} هذا الإجراء مخصص لمدير الرد فقط!", show_alert=True)
    
    session = reply_sessions.get(user_id)
    if not session:
        return await q.answer("انتهت الجلسة، أعد كتابة الأمر مجدداً.", show_alert=True)
    
    group_id = session["group_id"]
    reply_name = session["reply_name"]
    color_ar = COLOR_NAMES.get(chosen_color, "المحدد")

    await q.answer(f"تم اختيار اللون {color_ar}")

    ask_title = await zom_ask(
        client, q,
        f"<blockquote><b>{emojis.custom(emojis.IDS.NOTE, '📝')}   عـنـوان الـزر ({color_ar})</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} أرسل الآن عنوان الزر الذي سيظهر للمستخدم {emojis.custom(emojis.IDS.SPARKLE_S, '✨')}:</b>",
        user_id=user_id
    )
    if not ask_title or not ask_title.text:
        return
    btn_title = ask_title.text.strip()
    if btn_title.lower() in ["الغاء", "إلغاء", "/cancel"]:
        return await q.message.reply_text(f"{emojis.check()} تم إلغاء إضافة الزر.")

    ask_url = await zom_ask(
        client, q,
        f"<blockquote><b>{emojis.custom(emojis.IDS.CLIP, '🔗')}   رابـط الـزر</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} أرسل رابط الزر الآن:</b>\n"
        f"<blockquote expandable><b>{emojis.bullet()} أمثلة مدعومة:</b>\n"
        f"• https://t.me/Zombie_source\n"
        f"• t.me/Zombie_source\n"
        f"• @Zombie_source</blockquote>",
        user_id=user_id
    )
    if not ask_url or not ask_url.text:
        return
    btn_url = ask_url.text.strip()
    if btn_url.lower() in ["الغاء", "إلغاء", "/cancel"]:
        return await q.message.reply_text(f"{emojis.check()} تم إلغاء إضافة الزر.")

    if not (btn_url.startswith("http://") or btn_url.startswith("https://") or btn_url.startswith("tg://")):
        if btn_url.startswith("t.me/"):
            btn_url = "https://" + btn_url
        elif btn_url.startswith("@"):
            btn_url = f"https://t.me/{btn_url.lstrip('@')}"
        else:
            btn_url = f"https://{btn_url}"

    current_rdod = rododda.get_data(group_id, {})
    if reply_name in current_rdod:
        btns = current_rdod[reply_name].get("buttons", [])
        btns.append({
            "text": btn_title,
            "url": btn_url,
            "style": chosen_color
        })
        current_rdod[reply_name]["buttons"] = btns
        await rododda.set(group_id, current_rdod)

        panel_text = get_reply_panel_text(reply_name, current_rdod[reply_name])
        panel_markup = get_reply_panel_markup(user_id, btns)
        await q.message.reply_text(panel_text, reply_markup=panel_markup)


@app.on_callback_query(filters.regex(r"^rd_delmenu_(\d+)$"))
async def handle_rd_del_menu(client, q: CallbackQuery):
    user_id = int(q.matches[0].group(1))
    if user_id != q.from_user.id:
        return await q.answer(f"{emojis.STATUS.WARNING} هذا الإجراء مخصص لمدير الرد فقط!", show_alert=True)
    
    session = reply_sessions.get(user_id)
    if not session:
        return await q.answer("انتهت الجلسة، أعد كتابة الأمر مجدداً.", show_alert=True)
    
    group_id = session["group_id"]
    reply_name = session["reply_name"]
    current_rdod = rododda.get_data(group_id, {})
    btns = current_rdod.get(reply_name, {}).get("buttons", [])
    
    if not btns:
        return await q.answer("لا توجد أزرار لحذفها!", show_alert=True)

    del_text = (
        f"<blockquote><b>{emojis.custom(emojis.IDS.DELETE, '🗑️')}   اخـتـيـار الـزر الـمـراد حـذفـه</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الرد ⇜</b> <code>{reply_name}</code>\n"
        f"<b>{emojis.bullet()} اضغط على أي زر لإزالته نهائياً {emojis.down()}:</b>"
    )
    await q.message.edit_text(del_text, reply_markup=get_delete_button_markup(user_id, btns))


@app.on_callback_query(filters.regex(r"^rd_rm_(\d+)_(\d+)$"))
async def handle_rd_remove_btn(client, q: CallbackQuery):
    user_id = int(q.matches[0].group(1))
    btn_idx = int(q.matches[0].group(2))
    if user_id != q.from_user.id:
        return await q.answer(f"{emojis.STATUS.WARNING} هذا الإجراء مخصص لمدير الرد فقط!", show_alert=True)
    
    session = reply_sessions.get(user_id)
    if not session:
        return await q.answer("انتهت الجلسة، أعد كتابة الأمر مجدداً.", show_alert=True)
    
    group_id = session["group_id"]
    reply_name = session["reply_name"]
    current_rdod = rododda.get_data(group_id, {})
    btns = current_rdod.get(reply_name, {}).get("buttons", [])

    if 0 <= btn_idx < len(btns):
        removed_btn = btns.pop(btn_idx)
        current_rdod[reply_name]["buttons"] = btns
        await rododda.set(group_id, current_rdod)
        await q.answer(f"تم حذف الزر: {removed_btn.get('text', '')} {emojis.STATUS.CHECK}", show_alert=True)

    if btns:
        del_text = (
            f"<blockquote><b>{emojis.custom(emojis.IDS.DELETE, '🗑️')}   اخـتـيـار الـزر الـمـراد حـذفـه</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الرد ⇜</b> <code>{reply_name}</code>\n"
            f"<b>{emojis.bullet()} اضغط على أي زر لإزالته نهائياً {emojis.down()}:</b>"
        )
        await q.message.edit_text(del_text, reply_markup=get_delete_button_markup(user_id, btns))
    else:
        panel_text = get_reply_panel_text(reply_name, current_rdod[reply_name])
        panel_markup = get_reply_panel_markup(user_id, [])
        await q.message.edit_text(panel_text, reply_markup=panel_markup)


@app.on_callback_query(filters.regex(r"^rd_edit_(\d+)$"))
async def handle_rd_edit_content(client, q: CallbackQuery):
    user_id = int(q.matches[0].group(1))
    if user_id != q.from_user.id:
        return await q.answer(f"{emojis.STATUS.WARNING} هذا الإجراء مخصص لمدير الرد فقط!", show_alert=True)
    
    session = reply_sessions.get(user_id)
    if not session:
        return await q.answer("انتهت الجلسة، أعد كتابة الأمر مجدداً.", show_alert=True)
    
    group_id = session["group_id"]
    reply_name = session["reply_name"]

    ask_new = await zom_ask(
        client, q,
        f"<blockquote><b>{emojis.custom(emojis.IDS.NOTE, '📝')}   تـعـديـل مـحـتـوى الـرد ‹ {reply_name} ›</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} قم بارسال الرد الجديد الان .</b>\n"
        f"<blockquote expandable>— — — — —\n"
        f"<b>#username</b> ↬ معرف المستخدم\n"
        f"<b>#msgs</b> ↬ عدد الرسائل\n"
        f"<b>#name</b> ↬ اسم المستخدم\n"
        f"<b>#id</b> ↬ ايدي المستخدم\n"
        f"<b>#stast</b> ↬ رتبة المستخدم</blockquote>",
        user_id=user_id
    )
    if not ask_new:
        return

    new_data = extract_message_reply_data(ask_new)
    if not new_data:
        return await q.message.reply_text(f"{emojis.warning()} نوع المحتوى غير مدعوم.")

    current_rdod = rododda.get_data(group_id, {})
    existing_btns = current_rdod.get(reply_name, {}).get("buttons", [])
    new_data["buttons"] = existing_btns
    current_rdod[reply_name] = new_data
    await rododda.set(group_id, current_rdod)

    await q.message.reply_text(f"<blockquote><b>{emojis.check()} تم تحديث محتوى الرد ‹ {reply_name} › بنجاح!</b></blockquote>")
    panel_text = get_reply_panel_text(reply_name, new_data)
    panel_markup = get_reply_panel_markup(user_id, existing_btns)
    await q.message.reply_text(panel_text, reply_markup=panel_markup)


@app.on_callback_query(filters.regex(r"^rd_test_(\d+)$"))
async def handle_rd_test_reply(client, q: CallbackQuery):
    user_id = int(q.matches[0].group(1))
    if user_id != q.from_user.id:
        return await q.answer(f"{emojis.STATUS.WARNING} ليس لديك الصلاحية!", show_alert=True)
    
    session = reply_sessions.get(user_id)
    if not session:
        return await q.answer("انتهت الجلسة، أعد فتح التعديل.", show_alert=True)
    
    group_id = session["group_id"]
    reply_name = session["reply_name"]
    current_rdod = rododda.get_data(group_id, {})
    if reply_name not in current_rdod:
        return await q.answer("الرد غير موجود!", show_alert=True)
    
    reply_data = current_rdod[reply_name]
    reply_text = reply_data.get("caption", "")
    entities_data = reply_data.get("entities")
    
    # محاكاة البيانات
    group_stats = db.stats.get_data(group_id, {"members": {}})
    members_dict = group_stats.get("members", {}) if isinstance(group_stats, dict) else {}
    member_data = members_dict.get(str(user_id), {}) if isinstance(members_dict, dict) else {}
    msgs_count = member_data.get("messages_count", 0) if isinstance(member_data, dict) else 0

    username_val = f"@{q.from_user.username}" if q.from_user.username else q.from_user.first_name
    name_val = q.from_user.first_name or "مستخدم"
    id_val = str(user_id)
    rank = "مشرف"

    replacements = {
        "#username": username_val,
        "#msgs": str(msgs_count),
        "#name": name_val,
        "#id": id_val,
        "#stast": rank,
        "{اليوزر}": username_val,
        "{الاسم}": name_val,
        "{الايدي}": id_val,
        "{الرتبه}": rank,
        "{الرتبة}": rank,
    }
    
    test_text = get_reply_html(reply_data)
    for p, v in replacements.items():
        test_text = test_text.replace(p, str(v))
    reply_markup = build_reply_markup(reply_data.get("buttons", []))

    await q.answer("جاري عرض تجربة الرد...")
    try:
        if reply_data["type"] == "video":
            await q.message.reply_video(reply_data["data"], caption=test_text, parse_mode=enums.ParseMode.HTML, reply_markup=reply_markup)
        elif reply_data["type"] == "photo":
            await q.message.reply_photo(reply_data["data"], caption=test_text, parse_mode=enums.ParseMode.HTML, reply_markup=reply_markup)
        elif reply_data["type"] == "animation":
            await q.message.reply_animation(reply_data["data"], caption=test_text, parse_mode=enums.ParseMode.HTML, reply_markup=reply_markup)
        elif reply_data["type"] == "voice":
            await q.message.reply_voice(reply_data["data"], caption=test_text if test_text else None, parse_mode=enums.ParseMode.HTML, reply_markup=reply_markup)
        elif reply_data["type"] == "audio":
            await q.message.reply_audio(reply_data["data"], caption=test_text, parse_mode=enums.ParseMode.HTML, reply_markup=reply_markup)
        elif reply_data["type"] == "sticker":
            await q.message.reply_sticker(reply_data["data"], reply_markup=reply_markup)
        else:
            await q.message.reply_text(test_text, parse_mode=enums.ParseMode.HTML, reply_markup=reply_markup)
    except Exception:
        if reply_data["type"] == "video":
            await q.message.reply_video(reply_data["data"], caption=test_text, parse_mode=None, reply_markup=reply_markup)
        elif reply_data["type"] == "photo":
            await q.message.reply_photo(reply_data["data"], caption=test_text, parse_mode=None, reply_markup=reply_markup)
        elif reply_data["type"] == "animation":
            await q.message.reply_animation(reply_data["data"], caption=test_text, parse_mode=None, reply_markup=reply_markup)
        elif reply_data["type"] == "voice":
            await q.message.reply_voice(reply_data["data"], caption=test_text if test_text else None, parse_mode=None, reply_markup=reply_markup)
        elif reply_data["type"] == "audio":
            await q.message.reply_audio(reply_data["data"], caption=test_text, parse_mode=None, reply_markup=reply_markup)
        elif reply_data["type"] == "sticker":
            await q.message.reply_sticker(reply_data["data"], reply_markup=reply_markup)
        else:
            await q.message.reply_text(test_text, parse_mode=None, reply_markup=reply_markup)


@app.on_callback_query(filters.regex(r"^rd_save_(\d+)$"))
async def handle_rd_save(client, q: CallbackQuery):
    user_id = int(q.matches[0].group(1))
    if user_id != q.from_user.id:
        return await q.answer(f"{emojis.STATUS.WARNING} ليس لديك الصلاحية!", show_alert=True)
    
    session = reply_sessions.pop(user_id, None)
    reply_name = session["reply_name"] if session else "الرد"
    
    await q.message.edit_text(
        f"<blockquote><b>{emojis.check()}   تـم حـفـظ الـرد ‹ {reply_name} › بـنـجـاح</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} اسم الرد ⇜</b> <code>{reply_name}</code>\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> جاهز ويعمل الآن في المجموعة {emojis.sparkle_s()}",
        reply_markup=None
    )
    await q.answer("تم حفظ الرد بنجاح!")


@app.on_callback_query(filters.regex(r"^rd_back_(\d+)$"))
async def handle_rd_back(client, q: CallbackQuery):
    user_id = int(q.matches[0].group(1))
    if user_id != q.from_user.id:
        return await q.answer(f"{emojis.STATUS.WARNING} ليس لديك الصلاحية!", show_alert=True)
    
    session = reply_sessions.get(user_id)
    if not session:
        return await q.answer("انتهت الجلسة.", show_alert=True)
    
    group_id = session["group_id"]
    reply_name = session["reply_name"]
    current_rdod = rododda.get_data(group_id, {})
    if reply_name in current_rdod:
        reply_data = current_rdod[reply_name]
        panel_text = get_reply_panel_text(reply_name, reply_data)
        panel_markup = get_reply_panel_markup(user_id, reply_data.get("buttons", []))
        await q.message.edit_text(panel_text, reply_markup=panel_markup)


@app.on_message(filters.text & filters.group, group=57854)
async def trigger_reply(client, message):
    if not message.text or not message.from_user:
        return
    group_id = str(message.chat.id)
    if group_id not in rododda or not rododda[group_id]:
        return
    
    # فرز الردود تنازلياً حسب الطول لتطبيق الرد الأطول والأدق أولاً
    for reply_name in sorted(rododda[group_id].keys(), key=len, reverse=True):
        if is_reply_triggered(reply_name, message.text):
            reply_data = rododda[group_id][reply_name]

            try:
                reply_text = reply_data.get("caption", "")
                entities_data = reply_data.get("entities")
                user_id = message.from_user.id
                
                # حساب الرتبة بدقة
                if user_id == OWNER_ID or user_id == zombie_id:
                    rank = "مطور السورس"
                elif await is_main_developer(user_id):
                    rank = "مطور اساسي"
                elif await is_sub_developer(user_id):
                    rank = "مطور ثانوي"
                elif await is_group_creator(message.chat.id, user_id):
                    rank = "منشئ"
                elif await is_group_owner(message.chat.id, user_id):
                    rank = "مالك"
                elif await is_group_admin(message.chat.id, user_id):
                    rank = "ادمن"
                elif await is_group_vip(message.chat.id, user_id):
                    rank = "مميز"
                else:
                    rank = "عضو"

                # حساب عدد رسائل العضو
                group_stats = db.stats.get_data(group_id, {"members": {}})
                members_dict = group_stats.get("members", {}) if isinstance(group_stats, dict) else {}
                member_data = members_dict.get(str(user_id), {}) if isinstance(members_dict, dict) else {}
                msgs_count = member_data.get("messages_count", 0) if isinstance(member_data, dict) else 0

                username_val = f"@{message.from_user.username}" if message.from_user.username else message.from_user.first_name
                name_val = message.from_user.first_name or "مستخدم"
                id_val = str(user_id)

                replacements = {
                    "#username": username_val,
                    "#msgs": str(msgs_count),
                    "#name": name_val,
                    "#id": id_val,
                    "#stast": rank,
                    "{اليوزر}": username_val,
                    "{الاسم}": name_val,
                    "{الايدي}": id_val,
                    "{الرتبه}": rank,
                    "{الرتبة}": rank,
                }
                
                reply_text = get_reply_html(reply_data)
                for p, v in replacements.items():
                    reply_text = reply_text.replace(p, str(v))
                reply_markup = build_reply_markup(reply_data.get("buttons", []))

                for attempt in range(3):
                    try:
                        if reply_data["type"] == "video":
                            await message.reply_video(reply_data["data"], caption=reply_text, parse_mode=enums.ParseMode.HTML, reply_markup=reply_markup)
                        elif reply_data["type"] == "photo":
                            await message.reply_photo(reply_data["data"], caption=reply_text, parse_mode=enums.ParseMode.HTML, reply_markup=reply_markup)
                        elif reply_data["type"] == "animation":
                            await message.reply_animation(reply_data["data"], caption=reply_text, parse_mode=enums.ParseMode.HTML, reply_markup=reply_markup)
                        elif reply_data["type"] == "voice":
                            await message.reply_voice(reply_data["data"], caption=reply_text if reply_text else None, parse_mode=enums.ParseMode.HTML, reply_markup=reply_markup)
                        elif reply_data["type"] == "audio":
                            await message.reply_audio(reply_data["data"], caption=reply_text, parse_mode=enums.ParseMode.HTML, reply_markup=reply_markup)
                        elif reply_data["type"] == "sticker":
                            await message.reply_sticker(reply_data["data"], reply_markup=reply_markup)
                        else:  # نص فقط
                            await message.reply_text(reply_text, parse_mode=enums.ParseMode.HTML, reply_markup=reply_markup)
                        break
                    except (FilePartInvalid, RPCError) as e:
                        if "ENTITY" in str(e) or "PARSER" in str(e) or "TAG" in str(e):
                            try:
                                if reply_data["type"] == "video":
                                    await message.reply_video(reply_data["data"], caption=reply_text, parse_mode=None, reply_markup=reply_markup)
                                elif reply_data["type"] == "photo":
                                    await message.reply_photo(reply_data["data"], caption=reply_text, parse_mode=None, reply_markup=reply_markup)
                                elif reply_data["type"] == "animation":
                                    await message.reply_animation(reply_data["data"], caption=reply_text, parse_mode=None, reply_markup=reply_markup)
                                elif reply_data["type"] == "voice":
                                    await message.reply_voice(reply_data["data"], caption=reply_text if reply_text else None, parse_mode=None, reply_markup=reply_markup)
                                elif reply_data["type"] == "audio":
                                    await message.reply_audio(reply_data["data"], caption=reply_text, parse_mode=None, reply_markup=reply_markup)
                                elif reply_data["type"] == "sticker":
                                    await message.reply_sticker(reply_data["data"], reply_markup=reply_markup)
                                else:
                                    await message.reply_text(reply_text, parse_mode=None, reply_markup=reply_markup)
                                break
                            except Exception:
                                pass
                        if attempt == 2:
                            raise e
                        await asyncio.sleep(2)
            except Exception as e:
                print(f"[{emojis.STATUS.CROSS}] Error in trigger_reply: {e}")
            break  # أول رد مطابق فقط

#............................................ الردود ........................................................................... 


#............................................ الردود العام ........................................................................... 

@app.on_message(filters.regex("◦ الردود العامة ◦") & filters.private, group = 219723435)
async def show_all_global_replies(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    group_id = message.chat.id
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    
    if not global_replies:
        return await message.reply_text(f"{emojis.info()} | لا توجد ردود عامة محفوظة.")
    
    lines = []
    for i, (name, content) in enumerate(global_replies.items(), 1):
        type_icon = {
            "text": f"{emojis.custom(emojis.IDS.NOTE, '📝')} نص",
            "photo": f"{emojis.custom(emojis.IDS.PHOTO, '🖼')} صورة",
            "video": f"{emojis.custom(emojis.IDS.VIDEO, '🎥')} فيديو",
            "animation": f"{emojis.custom(emojis.IDS.SPARKLE_S, '🎆')} متحركة",
            "voice": f"{emojis.custom(emojis.IDS.MIC, '🎙')} بصمة",
            "audio": f"{emojis.custom(emojis.IDS.MUSIC, '🎵')} أغنية"
        }.get(content.get("type", "text"), f"{emojis.box()} وسائط")
        lines.append(f"<b>{i}</b> ↬ ‹ <code>{name}</code> › ࿓ {type_icon}")
    
    text = (
        f"<blockquote><b>{emojis.custom(emojis.IDS.GLOBE, '🌐')}  قـائـمـة الـردود الـعـامـة</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} عدد الردود العامة ⇜</b> <code>{len(lines)}</code> رد\n"
        f"<blockquote expandable>" + "\n".join(lines) + "</blockquote>"
    )
    await message.reply_text(text, parse_mode=enums.ParseMode.HTML)


@app.on_message(filters.regex("◦ حذف رد عام ◦") & filters.private, group = 2102398554)
async def delete_global_reply(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    group_id = message.chat.id    
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    
    try:
        ask1 = await zom_ask(
            client, message,
            f"<blockquote><b>{emojis.custom(emojis.IDS.DELETE, '🗑️')}   حـذف رد عـام</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} أرسل اسم الرد العام الذي تريد حذفه {emojis.custom(emojis.IDS.NOTE, '📝')}:</b>"
        )
        if not ask1 or not ask1.text:
            return
        reply_name = ask1.text.strip()
        
        if reply_name in global_replies:
            await global_replies.delete(reply_name)
            await message.reply_text(
                f"<blockquote><b>{emojis.check()}   تـم حـذف الـرد الـعـام</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} الرد ⇜</b> <code>{reply_name}</code> تم حذفه بنجاح {emojis.custom(emojis.IDS.DELETE, '🗑️')}"
            )
        else:
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   رد غير موجود</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} الرد ⇜</b> <code>{reply_name}</code> غير موجود في الردود العامة {emojis.cross()}"
            )
    except Exception:
        await message.reply_text(f"{emojis.exclaim()} | حدث خطأ أثناء العملية.")


@app.on_message(filters.regex("◦ اضف رد عام ◦") & filters.private, group = 2148214)
async def add_global_reply(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    group_id = message.chat.id
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    
    try:
        ask1 = await zom_ask(
            client, message,
            f"<blockquote><b>{emojis.custom(emojis.IDS.NOTE, '📝')}   إضـافـة رد عـام</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} أرسل اسم الرد العام الآن {emojis.custom(emojis.IDS.SPARKLE_S, '✨')}:</b>"
        )
        if not ask1 or not ask1.text:
            return
        reply_name = ask1.text.strip()

        ask2 = await zom_ask(
            client, message, 
            f"<blockquote><b>{emojis.custom(emojis.IDS.NOTE, '📝')}   مـحـتـوى الـرد الـعـام ‹ {reply_name} ›</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} أرسل الآن محتوى الرد العام {emojis.down()}:</b>\n"
            f"<blockquote expandable>"
            f"• نص، صورة، فيديو، متحركة، بصمة، صوتي، ملصق\n"
            f"— — — — —\n"
            f"<b>{{اليوزر}}</b> ↬ يوزر المستخدم\n"
            f"<b>{{الاسم}}</b> ↬ اسم المستخدم\n"
            f"<b>{{الايدي}}</b> ↬ ايدي المستخدم\n"
            f"<b>{{الرتبه}}</b> ↬ رتبة المستخدم</blockquote>"
        )
        if not ask2:
            return

        reply_data = extract_message_reply_data(ask2)
        if not reply_data:
            return await message.reply_text(f"{emojis.warning()} | نوع الوسيط غير مدعوم، أرسل من الأنواع المذكورة.")
        
        await global_replies.set(reply_name, reply_data)
        await message.reply_text(
            f"<blockquote><b>{emojis.check()}   تـم حـفـظ الـرد الـعـام ‹ {reply_name} › بـنـجـاح</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> جاهز ويعمل الآن في كافة المجموعات {emojis.sparkle_s()}"
        )
    except Exception as e:
        print(e)

@app.on_message(filters.text & filters.group)
async def trigger_global_reply(client, message):
    if not message.text or not message.from_user:
        return
    if not global_replies:
        return
    
    for reply_name in sorted(global_replies.keys(), key=len, reverse=True):
        if is_reply_triggered(reply_name, message.text):
            try: 
                reply_data = global_replies[reply_name]        
                reply_text = reply_data.get("caption", "")
                entities_data = reply_data.get("entities")
                if not message.from_user: return
                user_id = message.from_user.id
                chat_member = await client.get_chat_member(message.chat.id, user_id)
                user_status = chat_member.status
                if user_status == ChatMemberStatus.OWNER:
                    rank = "مالك"
                elif user_status == ChatMemberStatus.ADMINISTRATOR:
                    rank = "مشرف"
                else:
                    rank = "عضو"
                
                replacements = {
                    "{الرتبه}": rank,
                    "{الاسم}": message.from_user.first_name,
                    "{اليوزر}": f"@{message.from_user.username}" if message.from_user.username else message.from_user.first_name,
                    "{الايدي}": message.from_user.id
                }
                
                reply_text, entities = replace_and_adjust(reply_text, entities_data, replacements)

                for attempt in range(3):
                    try:
                        if reply_data["type"] == "video":
                            await message.reply_video(reply_data["data"], caption=reply_text, caption_entities=entities)
                        elif reply_data["type"] == "photo":
                            await message.reply_photo(reply_data["data"], caption=reply_text, caption_entities=entities)
                        elif reply_data["type"] == "animation":
                            await message.reply_animation(reply_data["data"], caption=reply_text, caption_entities=entities)
                        elif reply_data["type"] == "voice":
                            await message.reply_voice(reply_data["data"])
                        elif reply_data["type"] == "audio":
                            await message.reply_audio(reply_data["data"], caption=reply_text, caption_entities=entities)
                        elif reply_data["type"] == "sticker":
                            await message.reply_sticker(reply_data["data"])
                        else:
                            await message.reply_text(reply_text, entities=entities)
                        break
                    except (FilePartInvalid, RPCError) as e:
                        if attempt == 2:
                            raise e
                        await asyncio.sleep(2)
            except Exception as e:
                await message.reply_text(f"{emojis.exclaim()} | حدث خطأ أثناء إرسال الرد.")
            break

@app.on_message(filters.group, group=-1)
async def track_message(client, message):
    if message.from_user and message.from_user.is_bot:
        return

    group_id = str(message.chat.id)
    user_id = str(message.from_user.id) if message.from_user else "unknown"
    
    group = db.stats.get_data(group_id)
    if not group:
        group = {
            "title": message.chat.title,
            "total_messages": 0,
            "total_text_messages": 0,
            "total_photos": 0,
            "total_videos": 0,
            "total_voices": 0,
            "total_stickers": 0,
            "total_links": 0,
            "last_activity": "",
            "members": {}
        }

    now = datetime.utcnow()
    today_str = now.strftime("%Y-%m-%d")
    week_str = now.strftime("%Y-%U")
    month_str = now.strftime("%Y-%m")

    member = group["members"].setdefault(user_id, {
        "first_name": message.from_user.first_name if message.from_user else "مجهول",
        "username": message.from_user.username if message.from_user and hasattr(message.from_user, 'username') else None,
        "messages_count": 0,
        "text_messages_count": 0,
        "photos_count": 0,
        "videos_count": 0,
        "voices_count": 0,
        "stickers_count": 0,
        "links_count": 0,
        "last_message": today_str,
        "today_messages": 0,
        "weekly_messages": {},
        "monthly_messages": {},
        "active_days": {}
    })
    
    if "today_messages" not in member:
        member["today_messages"] = 0
    if "weekly_messages" not in member:
        member["weekly_messages"] = {}
    if "monthly_messages" not in member:
        member["monthly_messages"] = {}
    if "active_days" not in member:
        member["active_days"] = {}

    group["total_messages"] += 1
    member["messages_count"] += 1
    member["today_messages"] += 1
    member["weekly_messages"][week_str] = member["weekly_messages"].get(week_str, 0) + 1
    member["monthly_messages"][month_str] = member["monthly_messages"].get(month_str, 0) + 1
    member["active_days"][today_str] = member["active_days"].get(today_str, 0) + 1
    member["last_message"] = today_str
    group["last_activity"] = today_str

    if message.photo:
        group["total_photos"] += 1
        member["photos_count"] += 1
    elif message.video:
        group["total_videos"] += 1
        member["videos_count"] += 1
    elif message.voice:
        group["total_voices"] += 1
        member["voices_count"] += 1
    elif message.sticker:
        group["total_stickers"] += 1
        member["stickers_count"] += 1
    elif message.text:
        if "http://" in message.text or "https://" in message.text:
            group["total_links"] += 1
            member["links_count"] += 1
        else:
            group["total_text_messages"] += 1
            member["text_messages_count"] += 1

    
    await db.stats.set(group_id, group)


@app.on_message(filters.command(["احصائيات الجروب", "الجروب", "جروب"], prefixes="") & filters.group, group=1121223)
async def group_stats(client, message):
    group_id = str(message.chat.id)
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    group = db.stats.get_data(group_id)
    if not group:
        return await message.reply(f"{emojis.cross()} لا توجد بيانات محفوظة لهذه المجموعة بعد.")
    title = group.get("title", message.chat.title)
    try:
        chat = await client.get_chat(message.chat.id)
        if chat.username:
            group_link = f"https://t.me/{chat.username}"
        else:
            invite = await client.export_chat_invite_link(chat.id)
            group_link = invite
        members_count = await client.get_chat_members_count(chat.id)
        admins = [member async for member in client.get_chat_members(chat.id, filter=enums.ChatMembersFilter.ADMINISTRATORS)]
        banned = [member async for member in client.get_chat_members(chat.id, filter=enums.ChatMembersFilter.BANNED)]
        restricted = [member async for member in client.get_chat_members(chat.id, filter=enums.ChatMembersFilter.RESTRICTED)]
        pinned_message = chat.pinned_message
        pinned_message_count = 1 if pinned_message else 0
        chat_id = str(message.chat.id)

        text = (
            f"<blockquote><b>{emojis.custom(emojis.IDS.INFO, 'ℹ️')}  معلومات القروب :</b></blockquote>\n"
            f"<b>{emojis.bullet()} اسم القروب ⇜</b>  <a href=\"{group_link}\">{title}</a>\n"
            f"<b>{emojis.bullet()} عدد الادمنيه ⇜</b> {len(admins)}\n"
            f"<b>{emojis.bullet()} عدد المحظورين ⇜</b> {len(banned)}\n"
            f"<b>{emojis.bullet()} عدد الاعضاء ⇜</b> {members_count}\n"
            f"<b>{emojis.bullet()} عدد المقيديين ⇜</b> {len(restricted)}\n"
            f"<b>{emojis.bullet()} عدد الرسائل المثبته ⇜</b> {pinned_message_count}\n"
            f"<b>{emojis.bullet()} الايدي ⇜</b> <code>{group_id}</code>\n\n"
            f"<blockquote><b>{emojis.custom(emojis.IDS.SPARKLE_S, '📊')}  تفاعل القروب :</b></blockquote>\n"
            f"<b>{emojis.bullet()} {emojis.note()} عدد الرسائل الكلي:</b> {group['total_messages']}\n"
            f"<b>{emojis.bullet()} {emojis.envelope()} الرسائل النصية:</b> {group.get('total_text_messages', 0)}\n"
            f"<b>{emojis.bullet()} {emojis.photo()} الصور:</b> {group['total_photos']}\n"
            f"<b>{emojis.bullet()} {emojis.video()} الفيديوهات:</b> {group['total_videos']}\n"
            f"<b>{emojis.bullet()} {emojis.mic()} الصوتيات:</b> {group['total_voices']}\n"
            f"<b>{emojis.bullet()} {emojis.mask()} الملصقات:</b> {group['total_stickers']}\n"
            f"<b>{emojis.bullet()} {emojis.clip()} الروابط:</b> {group['total_links']}\n\n"
            f"<blockquote><b>{emojis.custom(emojis.IDS.SHIELD, '🛡️')}  صلاحيات القروب :</b></blockquote>\n"
        )
        group_lock_settings = db.locks.get_data(chat_id, {})
        for lock_id, lock_name in LOCK_NAMES.items():
            status_val = group_lock_settings.get(lock_id)
            status_icon = emojis.check() if status_val else emojis.cross()
            text += f"<b>{emojis.bullet()} {lock_name}:</b> {status_icon}\n"
        if chat.photo:
            photo = await client.download_media(message.chat.photo.big_file_id)
            await message.reply_photo(photo, caption=text, parse_mode=enums.ParseMode.HTML)
        else:
            await message.reply(text, parse_mode=enums.ParseMode.HTML)
    except Exception as e:
        print("خطأ:", e)
        await message.reply(f"{emojis.cross()} حصل خطأ أثناء جلب البيانات.")

@app.on_message(filters.command(["رسايلي", "إحصائياتي"], prefixes="") & filters.group, group=1454011)
async def my_stats(client, message):
    group_id = str(message.chat.id)
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    user_id = str(message.from_user.id)
    group_stats = db.stats.get_data(group_id)

    if not group_stats or user_id not in group_stats["members"]:
        return await message.reply(f"{emojis.warning()} لا توجد بيانات عنك في هذا الجروب")
    member_data = group_stats["members"][user_id]
    total = member_data["messages_count"]
    if total == 0:
        return await message.reply(f"<blockquote><b>{emojis.info()} لم ترسل أي رسائل بعد في هذا الجروب</b></blockquote>")
    text_count = member_data.get("text_messages_count", 0)
    stats_text = (
        f"<blockquote><b>{emojis.custom(emojis.IDS.SPARKLE_S, '📊')}  إحصائياتك في {group_stats['title']}</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} عدد رسائلك الكلي ⇜</b> <code>{total}</code> رسالة\n\n"
        f"<blockquote expandable>"
        f"<b>{emojis.bullet()} {emojis.note()} نصوص:</b> {text_count}\n"
        f"<b>{emojis.bullet()} {emojis.photo()} صور:</b> {member_data['photos_count']}\n"
        f"<b>{emojis.bullet()} {emojis.video()} فيديوهات:</b> {member_data['videos_count']}\n"
        f"<b>{emojis.bullet()} {emojis.mic()} صوتيات:</b> {member_data['voices_count']}\n"
        f"<b>{emojis.bullet()} {emojis.clip()} روابط:</b> {member_data['links_count']}\n"
        f"<b>{emojis.bullet()} {emojis.mask()} ملصقات:</b> {member_data['stickers_count']}</blockquote>"
    )
    await message.reply(stats_text, parse_mode=enums.ParseMode.HTML)


@app.on_message(filters.command(["توب اليوم"], prefixes="") & filters.group, group=1878877)
async def top_today(client, message):
    group_id = str(message.chat.id)
    if not await checkg_member_status(message.from_user.id, message):
        return

    group = db.stats.get_data(group_id)
    if not group:
        return await message.reply(f"{emojis.cross()} لا توجد بيانات محفوظة لهذه المجموعة بعد.")

    members = group.get("members", {})
    today_str = datetime.now().strftime("%Y-%m-%d")
    top_users = [
        (int(user_id), user_data.get("active_days", {}).get(today_str, 0))
        for user_id, user_data in members.items()
        if user_data.get("active_days", {}).get(today_str, 0) > 0
    ]
    if not top_users:
        return await message.reply(f"<blockquote><b>{emojis.info()} لا أحد أرسل رسائل اليوم في هذا الجروب.</b></blockquote>")

    top_users.sort(key=lambda x: x[1], reverse=True)
    result = f"<blockquote><b>{emojis.custom(emojis.IDS.TARGET, '🏆')}  توب اليوم - {today_str}</b></blockquote>\n\n<blockquote expandable>"
    for i, (user_id, count) in enumerate(top_users[:10], start=1):
        try:
            user = await client.get_users(user_id)
            mention = f"<a href='tg://user?id={user.id}'>{user.first_name}</a>"
        except:
            mention = f"<code>{user_id}</code>"
        result += f"<b>{i}</b> ↬ {mention} ⇜ <b>{count}</b> رسالة\n"
    result += "</blockquote>"
    await message.reply(result, parse_mode=enums.ParseMode.HTML)


@app.on_message(filters.text & filters.group & filters.regex(r"^(ترند|توب|المتفاعلين)$"), group=145897)
async def group_top(client, message):
    group_id = str(message.chat.id)
    if not await checkg_member_status(message.from_user.id, message):
        return

    group = db.stats.get_data(group_id)
    if not group:
        return await message.reply(f"{emojis.warning()} لا توجد بيانات عن هذا الجروب")

    command_parts = message.text.split()
    top_type = "messages"
    if len(command_parts) > 1:
        arg = command_parts[1].lower()
        if arg in ["صور", "photos", "الصور"]:
            top_type = "photos"
        elif arg in ["فيديوهات", "videos", "الفيديوهات"]:
            top_type = "videos"
        elif arg in ["صوتيات", "voices", "الصوتيات"]:
            top_type = "voices"
        elif arg in ["ملصقات", "stickers", "الملصقات"]:
            top_type = "stickers"
        elif arg in ["روابط", "links", "الروابط"]:
            top_type = "links"

    top_stats = []
    for user_id, user_data in group["members"].items():
        count = user_data[f"{top_type}_count"] if top_type != "messages" else user_data["messages_count"]
        top_stats.append({
            "user_id": user_id,
            "username": user_data["username"],
            "first_name": user_data["first_name"],
            "count": count
        })

    top_stats_sorted = sorted(top_stats, key=lambda x: x["count"], reverse=True)
    titles = {
        "messages": f"{emojis.custom(emojis.IDS.TARGET, '🏆')} توب الأعضاء حسب عدد الرسائل",
        "photos": f"{emojis.photo()} توب الأعضاء حسب عدد الصور",
        "videos": f"{emojis.video()} توب الأعضاء حسب عدد الفيديوهات",
        "voices": f"{emojis.mic()} توب الأعضاء حسب عدد الصوتيات",
        "stickers": f"{emojis.mask()} توب الأعضاء حسب عدد الملصقات",
        "links": f"{emojis.clip()} توب الأعضاء حسب عدد الروابط"
    }
    top_text = f"<blockquote><b>{titles[top_type]} في {group['title']}</b></blockquote>\n\n<blockquote expandable>"
    for i, user in enumerate(top_stats_sorted[:20], 1):
        top_text += f"<b>{i}</b> ↬ {user['first_name']} ⇜ <b>{user['count']}</b>\n"

    if not top_stats_sorted:
        top_text += "لا توجد بيانات بعد!"
    top_text += "</blockquote>"
    await message.reply(top_text, parse_mode=enums.ParseMode.HTML)


@app.on_message(filters.command(["توب الاسبوع"], prefixes="") & filters.group, group=1454587)
async def top_week(client, message):
    if not await checkg_member_status(message.from_user.id, message):
        return

    group = db.stats.get_data(group_id)
    if not group:
        return await message.reply(f"{emojis.cross()} لا توجد بيانات محفوظة لهذه المجموعة.")

    current_week = datetime.utcnow().strftime("%Y-%U")
    members = group.get("members", {})
    sorted_week = sorted(
        members.items(),
        key=lambda x: x[1].get("weekly_messages", {}).get(current_week, 0),
        reverse=True
    )[:5]

    text = f"<blockquote><b>{emojis.custom(emojis.IDS.NOTE, '📅')}  أكثر الأعضاء تفاعلًا هذا الأسبوع:</b></blockquote>\n\n<blockquote expandable>"
    for i, (user_id, info) in enumerate(sorted_week, 1):
        name = info.get("first_name", "مجهول")
        count = info.get("weekly_messages", {}).get(current_week, 0)
        text += f"<b>{i}</b> ↬ {name} ⇜ <b>{count}</b> رسالة\n"
    text += "</blockquote>"
    await message.reply(text, parse_mode=enums.ParseMode.HTML)


@app.on_message(filters.command(["توب الشهر"], prefixes="") & filters.group, group=145458797)
async def top_month(client, message):
    if not await checkg_member_status(message.from_user.id, message):
        return

    group = db.stats.get_data(group_id)
    if not group:
        return await message.reply(f"{emojis.cross()} لا توجد بيانات محفوظة لهذه المجموعة.")

    current_month = datetime.utcnow().strftime("%Y-%m")
    members = group.get("members", {})
    sorted_month = sorted(
        members.items(),
        key=lambda x: x[1].get("monthly_messages", {}).get(current_month, 0),
        reverse=True
    )[:5]

    text = f"<blockquote><b>{emojis.custom(emojis.IDS.NOTE, '📆')}  أكثر الأعضاء تفاعلًا هذا الشهر:</b></blockquote>\n\n<blockquote expandable>"
    for i, (user_id, info) in enumerate(sorted_month, 1):
        name = info.get("first_name", "مجهول")
        count = info.get("monthly_messages", {}).get(current_month, 0)
        text += f"<b>{i}</b> ↬ {name} ⇜ <b>{count}</b> رسالة\n"
    text += "</blockquote>"
    await message.reply(text, parse_mode=enums.ParseMode.HTML)

#............................................ الردود العام ........................................................................... 


redod = []
@app.on_message(filters.command(["تعطيل الردود", "قفل الردود"], "")& filters.group,group=19647770)
async def redodlock(client: Client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n√")
    if message.text.lower() in ["تعطيل الردود", "قفل الردود"]:
        if message.chat.id in redod:
            return await message.reply_text(f"<blockquote><b>{emojis.bullet()} هذا الأمر معطل من قبل {emojis.lock()}</b></blockquote>")
        redod.append(message.chat.id)
        return await message.reply_text(f"<blockquote><b>{emojis.check()} تم قفل / تعطيل الردود بنجاح {emojis.lock()}</b></blockquote>")

@app.on_message(filters.command(["فتح الردود", "تفعيل الردود"], "")& filters.group,group=12540148)
async def redodopen(client: Client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n√")
    if message.text.lower() in ["تفعيل الردود", "فتح الردود"]:
        if not message.chat.id in redod:
            return await message.reply_text(f"<blockquote><b>{emojis.bullet()} الردود مفعلة من قبل {emojis.unlock()}</b></blockquote>")
        redod.remove(message.chat.id)
        return await message.reply_text(f"<blockquote><b>{emojis.check()} تم فتح / تفعيل الردود بنجاح {emojis.unlock()}</b></blockquote>")
   

@app.on_message(filters.text & filters.group, group=154465)
async def handle_all(c, m):
    if m.chat.id in redod:
        return
    await allreply_for_bot(c, m)


async def txt1(m: Message, trigger: str, responses: list):
    if trigger == m.text.lower():
        await m.reply(f"{random.choice(responses)}")


async def allreply_for_bot(c: Client, m: Message):
    await txt1(m, "عندك كام سنه", ["لا قول انت الاول 😂❤️", "خمنااشر وانت 🙄", "بتعرف تعد لحد كام 🙄😂"])
    await txt1(m, "حبك", ["حبككك اكترر ❤️", "مسمعكش تقولي كده تانى 🙂", "ياهلا بالخوازيق 🥺❤️", "بكرهههههك 🙂🙂"])
    await txt1(m, "حصلخير", ["حصلخير اي هيجي منين الخير وانت هنا. 🙂😂"])
    await txt1(m, "حه", ["اي يستا جيت ع الجرح 🙂😂", "عيييييييييييب 🙄", "متنرفزوناش بقا اللاه 🙄"])
    await txt1(m, "خدو مني الفون", ["كلميني ع الواتس يمزه 😂❤️"])
    await txt1(m, "بابا", ["😂❤️ مين حبيب بابا انا مين روح بابا انا نينينيني "])
    await txt1(m, "ماما", ["ست الحبايب ياحبيه ياحبيبه 😌😂"])
    await txt1(m, "شتمني", ["ولا حاجه يقلبي بكرا يتزنق ويجي حقك من غير متقل ادبك 😂❤️ مصيبه ده "])
    await txt1(m, "يبرو", ["اي يقلب البرو في حد مزعلك انا هقوم بالواجب 😂❤️"])
    await txt1(m, "يسطا", ["قابلتك ع البسطه 😂❤"])
    await txt1(m, "فرحان", ["❤️ ربنا يتمم افراحك "])
    await txt1(m, "عيب", ["سيب الواد يلعب 😂😂"])
    await txt1(m, "يحب", ["🥺❤️ اي ياكبد الحب "])
    await txt1(m, "عامل اي", ["احسن منك 😌😂👌", "الحمدلله وانت 🥺❤️", "بخير طول مانت بخير 🥺❤️"])
    await txt1(m, "بعشقك", ["وه وه قدام الناس كده عيب 🙈❤️", "راعو ان فى ناس سناجل 🥺❤️", "بشعشك بكل تفاصيلك ❤️😂"])
    await txt1(m, "انت نرم", ["الله يرحم ابوك كان بيشرب الشربه بخرطوم الغساله😂🙂"])
    await txt1(m, "خد", ["لا يعم نا ماشي سلام 🌝😂"])
    await txt1(m, "الزعامه", ["الزعامه فوق وكسكلياه ضالابواه 💔😹"])
    await txt1(m, "فين الادمن", ["ايش بتريد منه🤔"])
    await txt1(m, "هاي", ["هاى ماى جايز❤️😉"])
    await txt1(m, "هلو", ["هلو باللى سرق قلبى 🤗🌟"])
    await txt1(m, "ماشى", ["ماشى رايح فين ❤️🥺", "خد الباب وراك 😂😂", "المركب اللى تودي 🙂😂"])
    await txt1(m, "غلس", ["اهو انت💔🥺"])
    await txt1(m, "بف", ["خدوني معاكم بف..🙄💔"])
    await txt1(m, "تع بف", ["خدوني معاكم بف..🙄💔"])
    await txt1(m, "انت مين", [" بتسال لي💨🌝"])
    await txt1(m, "احبك", ["احبككك اكترر ❤️", "مسمعكش تقولي كده تانى 🙂", "ياهلا بالخوازيق 🥺❤️", "بكرهههههك 🙂🙂"])
    await txt1(m, "اوف", ["لمين هاي ؟🌚🌙"])
    await txt1(m, "في اي", ["مافيش حاجه🙄"])
    await txt1(m, "نايمين", ["انا سهران😿😹"])
    await txt1(m, "كفايه كلام", ["اسكت انت😼👊"])
    await txt1(m, "هيي", ["يالا ياض من هنا😂💔"])
    await txt1(m, "انت فين", ["بارض الله الواسعه 😽😂"])
    await txt1(m, "هه", ["ضحكه مش سالكه 😳😂"])
    await txt1(m, "البوت عطلان", ["بطلو كدب بقي 🙄🙂"])
    await txt1(m, "البوت واقف", ["لا تكذب حبي🌞"])
    await txt1(m, "المدرسه", ["اذا بتجيب اسمها بطردك🌞✨"])
    await txt1(m, "شوف", [" اشوف اي 🌝🌝"])
    await txt1(m, "🙂", ["هنكد بقا اهو 😕"])
    await txt1(m, "🚶💔", ["تعالي اشكيلي ايش فيك🙁💔"])
    await txt1(m, "🙁", [" اشكيلي هموك ليش متضايق🙁💔"])
    await txt1(m, "😳", ["اوميقد😐😹"])
    await txt1(m, "😒", ["ايش بيك ؟😟"])
    await txt1(m, "تحبني", ["اممم افكر🙁😹", "زى اختي 🙂", "ياهلا بالخوازيق 🥺❤️", "بكرهههههك 🙂🙂"])
    await txt1(m, "بتحبني", ["اممم افكر🙁😹", "زى اختي 🙂", "ياهلا بالخوازيق 🥺❤️", "وهو القمر ميتحبش ؟؟ ❤️😂"])
    await txt1(m, "باي", ["ع فين لوين رايح وسايبنى🙁💔", "بايباي 🙂", "في رعايه الله 🥺❤️", "فى ستين داهيه 🙂🙂"])
    await txt1(m, "تعالي خاص", ["لو بنت هاجي غير كدة لا 🙄😂"])
    await txt1(m, "فرخه", ["خليها تبيض😂😂😂"])
    await txt1(m, "حاضر", ["حضرلك الخير ياارب ❤️", "شطووور 🙂", "اى الاحترام ده 🙄"])
    await txt1(m, "😐", ["مالك ي حبيبي 😔"])
    await txt1(m, "ار يو ريدى", ["بكوى القميص وجهزت اهو 🔥🥺😂"])
    await txt1(m, "وات", ["ازغط بط 😳😂"])
    await txt1(m, "ملكش دعوة", ["خدو واستعوى ❤️😂"])
    await txt1(m, "ملكش دعوه", ["خدو واستعوى ❤️😂"])
    await txt1(m, "انت مالك", ["مالى فى جيبى هه ❤️😂"])
    await txt1(m, "احسن", ["جتك لحسه 😂💃"])
    await txt1(m, "نعم", ["نعم الله عليك🙂"])
    await txt1(m, "نرتبط", ["مرتبط مع نفسي واحزاني ❤️😢"])
    await txt1(m, "بلوك", ["لما اللي منك يجرحك😢"])
    await txt1(m, "انا بكرهك", ["حبني بلييز 🥺"])
    await txt1(m, "بيبى", ["قلبى ياناس قلباااااى 😂❤️"])
    await txt1(m, "ها", ["هاا ياروحي"])
    await txt1(m, "فديت", ["فدااك ♥️"])
    await txt1(m, "محدش بيسال عليا", ["بنسأل عليك ياحلووو 🖤🔍"])
    await txt1(m, "شلونكم", ["تمام وانت يكيوت ؟ 💕"])
    await txt1(m, "كداب", ["انت اللى كدااب يحليتها ❤️😹"])
    await txt1(m, "عادي", ["فى المعادى هه😂😂"])
    await txt1(m, "عجبتك", ["اكييد اكتيير 😎"])
    await txt1(m, "حبيبي", ["اوه ياه 🌝😂"])
    await txt1(m, "بت", ["ليا اسم ياض يعره يمهزء نينينينني😹😎🏃🏻‍♀"])
    await txt1(m, "روحي", ["خلصتت روحكك يبعيد😹🚶🏻‍♀💔"])
    await txt1(m, "بوتي", ["قلب بوتكك من جواا 🥺♥️"])
    await txt1(m, "مش هتيجي", ["مش هرووووح 😹🏃🏻‍♀🏃🏻‍♀"])
    await txt1(m, "تف", ["اصفخص عليك منتن ءتفووووو😹👅"])
    await txt1(m, "وه", ["بسيفلاح يعره مسمعش صوتكك😹🤸🏻‍♀🙊"])
    await txt1(m, "وهه", ["بسيفلاح يعره مسمعش صوتكك😹🤸🏻‍♀🙊"])
    await txt1(m, "اي", ["جتك اوهه م سامع ولا ايي😹👻"])
    await txt1(m, "ايي", ["جتك اوهه م سامع ولا ايي😹👻"])
    await txt1(m, "طيب", ["فرح خالتك قريب😹💋💃🏻"])
    await txt1(m, "تيب", ["فرح خالتك قريب😹💋💃🏻"])
    await txt1(m, "خلاص", ["خلصتت روحكك يبعيد😹🚶🏻‍♀💔"])
    await txt1(m, "حصل", ["حصل حصوله 😹💜"])
