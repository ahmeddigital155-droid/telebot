# Copyright (c) 2025 zombiemousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


import asyncio
import json
import os
import random
import re
from pyrogram import enums, filters, types, Client
from pyrogram.enums import ButtonStyle
from config import OWNER_ID, bot_id, BOU_USER, zombie_id
from zombie.core.permissions import is_main_developer
from zombie import app, config, db, lang, anon
from config import channel_source, group
from zombie.core.userbot import userbot
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
from zombie.helpers import buttons, utils, emojis
from zombie.helpers._thumbnails import clear_bot_thumb_cache

from pyrogram.types import (InlineKeyboardButton, CallbackQuery,
                            InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton, Message, LinkPreviewOptions)

lisss = {}

@app.on_message(filters.command(["help"]) & filters.private & ~app.bl_users)
@lang.language()
async def _help(_, m: types.Message):
    from zombie.plugins.must_join import check_chat_member_status
    if not await check_chat_member_status(m.from_user.id if m.from_user else None, m, _):
        return
    await m.reply_text(
        text=m.lang["help_menu"],
        reply_markup=buttons.help_markup(m.lang),
    )

photo_bot = f"/root/photos/{BOU_USER}.jpg"

def changeImageSize(maxWidth, maxHeight, image):
    widthRatio = maxWidth / image.size[0]
    heightRatio = maxHeight / image.size[1]
    newWidth = int(widthRatio * image.size[0])
    newHeight = int(heightRatio * image.size[1])
    newImage = image.resize((newWidth, newHeight))
    return newImage


async def gen_ot(CASER, message):
    try:
        output_filename = f"start_{BOU_USER}.png"
        if os.path.exists(output_filename):
            return output_filename

        # If we can't generate, return the splash image from config
        if not os.path.exists(photo_bot):
             return config.START_IMG

        original_image = Image.open(f"{photo_bot}")
        resized_image = original_image.resize((1280, 720))
        background = resized_image.convert("RGBA").filter(ImageFilter.BoxBlur(5))
        enhancer = ImageEnhance.Brightness(background)
        background = enhancer.enhance(0.6)
        Xcenter, Ycenter = original_image.width / 2, original_image.height / 2
        crop_box = (Xcenter - 250, Ycenter - 250, Xcenter + 250, Ycenter + 250)
        logo = original_image.crop(crop_box)
        logo.thumbnail((520, 520), Image.LANCZOS)
        logo = ImageOps.expand(logo, border=15, fill="white")
        background.paste(logo, (50, 100))
        draw = ImageDraw.Draw(background)
        
        # Fallback to default fonts if font.ttf is missing
        try:
            font_large = ImageFont.truetype("font.ttf", 70)
            font_medium = ImageFont.truetype("font.ttf", 40)
        except:
            font_large = ImageFont.load_default()
            font_medium = ImageFont.load_default()
            
        draw.text((600, 150), " Music Player BoT", fill="white", stroke_width=1, stroke_fill="white", font=font_large)
        draw.text((600, 280), " Playing Music & Video", fill="white", stroke_width=1, stroke_fill="white", font=font_medium)
        background.save(output_filename)
        return output_filename
    except Exception as e:
        print(f"An error occurred in gen_ot: {e}")
        return config.START_IMG

Keyboarddev = buttons.colored_rkm(
  [
    ["◦ الاحصائيات ◦", "◦ تشغيل مخصص ◦"],
    ["◦ ثيمات التشغيل 🎨 ◦"],
    ["◦ تعطيل التواصل ◦", "◦ تفعيل التواصل ◦"],
    ["◦ تعطيل السجل ◦", "◦ تفعيل السجل ◦"],
    ["◦ تعطيل الميديا ◦", "◦ تفعيل الميديا ◦"],
    ["◦ قسم الاذاعة ◦", "◦ قسم السورس ◦"],
    ["◦ قسم المساعد ◦"],
    ["◦ قسم الاشتراك الاجباري ◦"],
    ["◦ قسم الحظر ◦"],
    ["◦ حذف رد عام ◦", "◦ اضف رد عام ◦"],
    ["◦ الردود العامة ◦", "◦ قسم الترويج ◦"],
    ["◦ ضع اسم للبوت ◦"],
  ],
  resize_keyboard=True
)

start_enabled = True

def get_theme_name(theme_id: int) -> str:
    if theme_id == 1:
        return "سايبر نيون (شكل 1)"
    elif theme_id == 2:
        return "سبوتيفاي كلاسيك (شكل 2)"
    elif theme_id == 3:
        return "ثيم مودرن مخصص (شكل 3)"
    return f"شكل {theme_id}"

def get_theme_keyboard(current_theme: int):
    t1_check = f"{emojis.STATUS.CHECK} " if current_theme == 1 else ""
    t2_check = f"{emojis.STATUS.CHECK} " if current_theme == 2 else ""
    t3_check = f"{emojis.STATUS.CHECK} " if current_theme == 3 else ""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(f"{t1_check}🌌 ثيم سايبر نيون (شكل 1)", callback_data="set_thumb_theme_1", style=ButtonStyle.SUCCESS if current_theme == 1 else ButtonStyle.PRIMARY)
        ],
        [
            InlineKeyboardButton(f"{t2_check}🎧 سبوتيفاي كلاسيك (شكل 2)", callback_data="set_thumb_theme_2", style=ButtonStyle.SUCCESS if current_theme == 2 else ButtonStyle.PRIMARY)
        ],
        [
            InlineKeyboardButton(f"{t3_check}✨ ثيم مودرن مخصص (شكل 3)", callback_data="set_thumb_theme_3", style=ButtonStyle.SUCCESS if current_theme == 3 else ButtonStyle.PRIMARY)
        ],
        [
            buttons.close("close_theme_menu")
        ]
    ])

@app.on_message(filters.command(["◦ ثيمات التشغيل 🎨 ◦", "ثيمات التشغيل", "ثيم التشغيل", "شكل التشغيل"], "") & filters.private)
async def photo_themes_menu(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply("◕ هذا الأمر خاص بمطور البوت فقط\n√")

    current_theme = await db.get_photo_design()
    theme_name = get_theme_name(current_theme)
    text = (
        f"قائمة اختيار ثيم صورة تشغيل الأغاني\n\n"
        f"• الثيم المفعل حالياً: {theme_name}\n\n"
        f"اختر الثيم الذي تريد اعتماده لصورة التشغيل في المجموعات والقنوات ⬇️"
    )
    await message.reply_text(text, reply_markup=get_theme_keyboard(current_theme))


@app.on_callback_query(filters.regex(r"^set_thumb_theme_(\d+)$"))
async def set_thumb_theme_callback(client: Client, callback: CallbackQuery):
    user_id = callback.from_user.id
    allowed = any([
        await is_main_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await callback.answer("❌ هذا الإجراء مخصص لمطور البوت فقط", show_alert=True)

    current_theme = await db.get_photo_design()
    new_theme = int(callback.data.split("_")[-1])
    if current_theme == new_theme:
        return await callback.answer("ℹ️ هذا الثيم مفعل بالفعل", show_alert=False)

    await db.set_photo_design(new_theme)

    # مسح صور الثيم السابق فقط الخاصة بهذا البوت دون المساس بأي ملفات كاش أخرى
    bot_obj = await client.get_me()
    del_count = await clear_bot_thumb_cache(bot_obj.id, old_design=current_theme)

    theme_name = get_theme_name(new_theme)
    await callback.answer(f"✅ تم تفعيل {theme_name} ومسح كاش التصميم السابق تلقائياً!", show_alert=True)

    text = (
        f"🎨 قائمة اختيار ثيم صورة تشغيل الأغاني\n\n"
        f"• الثيم المفعل حالياً: {theme_name} ✅\n"
        f"• تم تنظيف كاش التصميم السابق تلقائياً.\n\n"
        f"اختر الثيم الذي تريد اعتماده لصورة التشغيل ⬇️"
    )
    try:
        await callback.edit_message_text(text, reply_markup=get_theme_keyboard(new_theme))
    except Exception:
        pass


@app.on_callback_query(filters.regex(r"^close_theme_menu$"))
async def close_theme_menu_callback(client: Client, callback: CallbackQuery):
    await callback.message.delete()


@app.on_message(filters.command(["تفعيل الاستارت 🕸"], "") & filters.private)
async def enable_start(client, message):
    global start_enabled
    user_id = message.from_user.id if message.from_user else "None"
    if message.from_user.id == OWNER_ID:
        start_enabled = True
        await message.reply("◕ تم تفعيل الاستارت بنجاح\n√")
    else:
        await message.reply("◕ تحتاج رتبه مطور اساسي علي الاقل\n√")

@app.on_message(filters.command(["تعطيل الاستارت 🚫"], "") & filters.private)
async def disable_start(client, message):
    global start_enabled
    user_id = message.from_user.id if message.from_user else "None"
    if message.from_user.id == OWNER_ID:
        start_enabled = False
        await message.reply("◕ تم تعطيل الاستارت بنجاح\n√")
    else:
        await message.reply("◕ تحتاج رتبه مطور اساسي علي الاقل\n√")


kep = buttons.colored_rkm(
    [
        ["• السورس •", "• مطور البوت •"], 
        ["• تويت •", "• صراحه •"],
        ["• معلومات دينيه •"],
        ["• اساله •", "• امثله •"],
        ["• صور •"],
        ["• نكته •", "• فزوره •"],
        ["• اعلام •", "• المختلف •"],
        ["• صور انمي •"],
        ["• عقاب •", "• تحدي •"],
        ["• صور بنات •", "• صور شباب •"],
        ["• لو خيروك •"],
    ],
    resize_keyboard=True
)
@app.on_message(filters.command(["رجوع 🔙"], "") & filters.private)
async def backkkss(app, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if allowed:
        await message.reply_text(f'💌╖أهلا بك عزيزي المطور `{message.from_user.mention}`\n🕹╢ تقدر تتحكم في بوتك عن طريق\n⌨️╢ الكيبورد اللي ظهرلك تحت ↘️\n🚪╜ للدخول لقناة السورس <a href="https://t.me/{channel_source}">دوس هنا</a>', reply_markup=Keyboarddev)
        return

@app.on_message(filters.command(["/start"], "") & filters.private)
async def for_users(app, message):
    global channel_source, photo_source, channel_userss, start_enabled
    bot_username = (await app.get_me()).username
    user = message.from_user
    user_id = user.id
    user_name = user.first_name
    user_username = user.username
    user_id = message.from_user.id if message.from_user else "None"

    is_new_user = False
    if not await db.is_user(user_id):
        await db.add_user(user_id)
        is_new_user = True

    if is_new_user:
        total_users = len(await db.get_users())
        text = (
            f"<b><blockquote>تم دخول مستخدم جديد\nعدد المستخدمين : {total_users}</blockquote>\n\n"
            f"◕ الاسم: {user_name}\n"
            f"◕ الايدي: <code>{user_id}</code>\n"
            f"◕ اليوزر: {'لا يوجد يوزر' if not user_username else user_username}"
            "</b>"
        )
        if user_username:
            button = InlineKeyboardButton(
                text=user_name,
                url=f"https://t.me/{user_username}"
            )
        else:
            button = InlineKeyboardButton(
                text=user_name,
                callback_data=f"tg://user?id={user_id}"
            )
        markup = InlineKeyboardMarkup([[button]])
        await app.send_message(
            OWNER_ID,
            text=text,
            reply_markup=markup
        )
        
    if len(message.command) > 1:
        return

    CASER = bot_username
    photo = await gen_ot(CASER, message)
    try:
        allowed = await is_main_developer(user_id) or user_id in [OWNER_ID, zombie_id]
        if allowed:
            await message.reply_text("❤️", reply_markup=kep)
            await message.reply_text(f'💌╖أهلا بك عزيزي المطور `{message.from_user.mention}`\n🕹╢ تقدر تتحكم في بوتك عن طريق\n⌨️╢ الكيبورد اللي ظهرلك تحت ↘️\n🚪╜ للدخول لقناة السورس <a href="https://t.me/{channel_source}">دوس هنا</a>', reply_markup=Keyboarddev)
            return
        else:
            from zombie.plugins.must_join import check_chat_member_status
            if not await check_chat_member_status(user_id, message, app):
                return
            if not start_enabled:
                return
            dd = await message.reply_text("❤️", reply_markup=kep)
            await message.reply_photo(
                photo=photo,
                caption=f"""⍟ 𝗧𝗵𝗲 𝗕𝗲𝘀𝘁 𝗦𝗼𝘂𝗿𝗰𝗲 𝗢𝗻 𝗧𝗲𝗹𝗲𝗴𝗿𝗮𝗺""",
                reply_markup=InlineKeyboardMarkup(
                    [
                        [
                            InlineKeyboardButton("English 🇬🇧", callback_data="english", style=ButtonStyle.PRIMARY),
                            InlineKeyboardButton("عـــربـــي 🇪🇬", callback_data="arbk", style=ButtonStyle.SUCCESS)
                        ],
                    ]
                )
            )
    except Exception as e:
        pass

@app.on_callback_query(filters.regex(pattern=r"^(arbk|english)$"))
async def admin_r98hts(client: Client, CallbackQuery):
    from zombie.plugins.must_join import check_chat_member_status
    if not await check_chat_member_status(CallbackQuery.from_user.id, CallbackQuery.message, client):
        try:
            await CallbackQuery.answer("عذراً، يجب عليك الاشتراك في القناة أولاً!", show_alert=True)
        except Exception:
            pass
        return
    global group, channel_source
    bot = await client.get_me()
    bot_username = bot.username
    usr1 = await client.get_chat(OWNER_ID)
    wenru = usr1.username
    namew = usr1.first_name
    command = CallbackQuery.matches[0].group(1)
    if command == "arbk":
        btns = [
            [buttons.smart_btn("اضف البوت الى مجموعتك", url=f"https://t.me/{bot_username}?startgroup=new", icon_id=emojis.BTN.ADD_BOT, fallback_emoji=emojis.STATUS.CHECK, style=ButtonStyle.SUCCESS)],
            [InlineKeyboardButton("القناة", url=f"https://t.me/{channel_source}", style=ButtonStyle.PRIMARY), InlineKeyboardButton("الجروب", url=f"https://t.me/{group}", style=ButtonStyle.PRIMARY)],
            [InlineKeyboardButton(f"{namew}", url=f"https://t.me/{wenru}", style=ButtonStyle.PRIMARY)]
        ]
        await CallbackQuery.answer("مرحبا بك في قسم اللغة العربية 🎧", show_alert=True)
        await CallbackQuery.edit_message_text(
            f"""- مرحباً عزيزي<b>{CallbackQuery.from_user.mention} 💌
- أنا بوت أقوم بتشغيل الموسيقى وحماية المجموعات ⚡️
- قُم بإضافتي إلى مجموعتك أو قناتك ✅
- سيتم تفعيلي وسينضم المساعد تلقائياً 🚀
- وفي حال واجهتك مشكلة تواصل مع المطور 🕵🏻‍♂️
- استخدم الأزرار بالأسفل لمعرفة كيفية التشغيل 🚦</b>""",
            reply_markup=InlineKeyboardMarkup(btns)
        )

    elif command == "english":
        btns = [
            [InlineKeyboardButton("Add the bot to your group 🚦", url=f"https://t.me/{bot_username}?startgroup=true", style=ButtonStyle.SUCCESS)],
            [InlineKeyboardButton("ᏟᎻᎪŃŃᎬᏞ", url=f"https://t.me/{channel_source}", style=ButtonStyle.PRIMARY), InlineKeyboardButton("ᏀᎡØႮᏢ", url=f"https://t.me/{group}", style=ButtonStyle.PRIMARY)],
            [InlineKeyboardButton(f"{namew}", url=f"https://t.me/{wenru}", style=ButtonStyle.PRIMARY)]
        ]
        await CallbackQuery.answer("Welcome to the English section 🎧", show_alert=True)
        await CallbackQuery.edit_message_text(
            f"""<b>- Hello {CallbackQuery.from_user.mention} 💌
- I'm a music bot that plays audio & video in voice chats ⚡️
- Add me to your group or channel ✅
- I will activate automatically and the assistant will join 🚀
- If you face any issue, contact the developer 🕵🏻‍♂️
- Use the buttons below to see usage commands 🚦</b>""",
            reply_markup=InlineKeyboardMarkup(btns)
        )



@app.on_message(filters.command(["playmode", "settings"]) & filters.group & ~app.bl_users)
@lang.language()
async def settings(_, message: types.Message):
    admin_only = await db.get_play_mode(message.chat.id)
    cmd_delete = await db.get_cmd_delete(message.chat.id)
    _language = await db.get_lang(message.chat.id)
    await message.reply_text(
        text=message.lang["start_settings"].format(message.chat.title),
        reply_markup=buttons.settings_markup(
            message.lang, admin_only, cmd_delete, _language, message.chat.id
        ),
    )


# ==================== قائمة الأوامر (الاوامر) ====================
_AWAMER_MAIN_TEXT = f"""<b><blockquote>{emojis.custom(emojis.IDS.NOTE, '📋')}    قائمة أوامر البوت</blockquote></b>

<blockquote>{emojis.bullet()} مرحباً بك في قائمة استعراض الأوامر.
{emojis.bullet()} اضغط على القسم المطلوب:</blockquote>"""

_AWAMER_MAIN_KEYBOARD = InlineKeyboardMarkup([
    [
        buttons.smart_btn("اوامر المجموعة", callback_data="awamer_group", icon_id=emojis.IDS.ADMIN, fallback_emoji="👥", style=ButtonStyle.PRIMARY),
        buttons.smart_btn("اوامر القفل والفتح", callback_data="awamer_lock", icon_id=emojis.IDS.LOCK, fallback_emoji="🔒", style=ButtonStyle.PRIMARY),
    ],
    [
        buttons.smart_btn("اوامر تفعيل و تعطيل", callback_data="awamer_toggle", icon_id=emojis.IDS.GEAR, fallback_emoji="⚙️", style=ButtonStyle.PRIMARY),
        buttons.smart_btn("اوامر المطور", callback_data="awamer_dev", icon_id=emojis.IDS.DEV, fallback_emoji="👨‍💻", style=ButtonStyle.PRIMARY),
    ],
    [
        buttons.smart_btn("اوامر الميوزك", callback_data="awamer_music", icon_id=emojis.IDS.MUSIC, fallback_emoji="🎵", style=ButtonStyle.PRIMARY),
        buttons.smart_btn("اوامر الالعاب", callback_data="awamer_games", icon_id=emojis.IDS.GAME, fallback_emoji="🎮", style=ButtonStyle.PRIMARY),
    ],
    [buttons.close("awamer_close")],
])

_AWAMER_DEV = f"""<b><blockquote>{emojis.custom(emojis.IDS.DEV, '👨‍💻')}   أوامر المطور</blockquote></b>

<blockquote expandable>
<b>‹ أوامر الإذاعة والنشر ›</b>
{emojis.bullet()} <b>اذاعه عام:</b> إذاعة عامة (خاص ومجموعات وقنوات)
{emojis.bullet()} <b>اذاعه عام بالتوجيه:</b> توجيه رسالة لجميع المحادثات
{emojis.bullet()} <b>اذاعه للمجموعات:</b> إذاعة للمجموعات فقط
{emojis.bullet()} <b>اذاعه للقنوات:</b> إذاعة للقنوات فقط
{emojis.bullet()} <b>اذاعه خاص:</b> إذاعة للمستخدمين بالخاص

<b>‹ إدارة البوت والصيانة ›</b>
{emojis.bullet()} <b>الاحصائيات:</b> عرض إحصائيات مستخدمي ومجموعات البوت
{emojis.bullet()} <b>تفعيل / تعطيل الصيانة:</b> تشغيل وضع الصيانة
{emojis.bullet()} <b>تفعيل / تعطيل التواصل:</b> استقبال رسائل المستخدمين
{emojis.bullet()} <b>الاشتراك الاجباري:</b> ضبط قناة الاشتراك الإجباري
{emojis.bullet()} <b>تحديث / ريستارت:</b> إعادة تشغيل وتحديث السورس
{emojis.bullet()} <b>تنظيف الذاكرة:</b> مسح الكاش والملفات المؤقتة

<b>‹ التحكم والسيطرة العامة ›</b>
{emojis.bullet()} <b>حظر عام / الغاء حظر عام:</b> حظر مستخدم عام
{emojis.bullet()} <b>كتم عام / الغاء كتم عام:</b> كتم مستخدم عام
{emojis.bullet()} <b>المحظورين عام:</b> عرض قائمة المحظورين عام
{emojis.bullet()} <b>رفع / تنزيل مطور:</b> تعيين مطور ثانوي
{emojis.bullet()} <b>المطورين:</b> قائمة مطوري البوت
{emojis.bullet()} <b>مغادرة المجموعات:</b> مغادرة البوت أو المساعد
</blockquote>"""

_AWAMER_LOCK = f"""<b><blockquote>{emojis.custom(emojis.IDS.LOCK, '🔒')}   أوامر القفل والفتح</blockquote></b>

<blockquote expandable>
{emojis.bullet()} <b>قفل / فتح الدردشة:</b> إرسال الرسائل بالجروب
{emojis.bullet()} <b>قفل / فتح الصور:</b> إرسال الصور
{emojis.bullet()} <b>قفل / فتح الفيديو:</b> مقاطع الفيديو
{emojis.bullet()} <b>قفل / فتح الروابط:</b> الروابط ودعوات القنوات
{emojis.bullet()} <b>قفل / فتح التوجيه:</b> إعادة توجيه الرسائل (Forward)
{emojis.bullet()} <b>قفل / فتح الملصقات:</b> إرسال الستيكرات
{emojis.bullet()} <b>قفل / فتح المتحركة:</b> الصور المتحركة (GIF)
{emojis.bullet()} <b>قفل / فتح البوتات:</b> منع إضافة بوتات أخرى
{emojis.bullet()} <b>قفل / فتح الصوت:</b> البصمات والمقاطع الصوتية
{emojis.bullet()} <b>قفل / فتح الملفات:</b> المستندات والملفات
{emojis.bullet()} <b>قفل / فتح الشارحة:</b> استخدام أوامر الشارحة (/)
{emojis.bullet()} <b>قفل / فتح التعديل:</b> تعديل الرسائل بعد إرسالها
{emojis.bullet()} <b>قفل / فتح التثبيت:</b> تثبيت الرسائل
{emojis.bullet()} <b>قفل / فتح جهات الاتصال:</b> مشاركة الأرقام وجهات الاتصال
{emojis.bullet()} <b>قفل / فتح الكلايش:</b> النصوص الطويلة المتكررة
{emojis.bullet()} <b>قفل / فتح السب:</b> الألفاظ السيئة والشتائم
{emojis.bullet()} <b>قفل / فتح الطائفية:</b> الكلمات الطائفية والتحريض
{emojis.bullet()} <b>قفل / فتح الفارسية:</b> الحروف الفارسية والأوردو
{emojis.bullet()} <b>قفل / فتح الالعاب:</b> ألعاب تيليجرام المدمجة
{emojis.bullet()} <b>قفل / فتح التشويش:</b> النصوص والميديا المشوشة (Spoiler)
{emojis.bullet()} <b>قفل / فتح تعديل الميديا:</b> تعديل الوسائط بعد إرسالها
</blockquote>"""

_AWAMER_GROUP = f"""<b><blockquote>{emojis.custom(emojis.IDS.ADMIN, '👥')}   أوامر المجموعة</blockquote></b>

<blockquote expandable>
<b>‹ أوامر الرتب والإشراف ›</b>
{emojis.bullet()} <b>رفع / تنزيل مالك:</b> رفع مالك للمجموعة
{emojis.bullet()} <b>المالكين:</b> عرض قائمة الملاك
{emojis.bullet()} <b>رفع / تنزيل منشئ:</b> رفع منشئ بالمجموعة
{emojis.bullet()} <b>المنشئين:</b> عرض قائمة المنشئين
{emojis.bullet()} <b>رفع / تنزيل ادمن:</b> رفع أدمن بالمجموعة
{emojis.bullet()} <b>الادمنيه:</b> عرض قائمة الأدمنية
{emojis.bullet()} <b>رفع / تنزيل مميز:</b> منح رتبة مميز
{emojis.bullet()} <b>المميزين:</b> عرض قائمة المميزين
{emojis.bullet()} <b>مسح الرتب:</b> مسح كافة الرتب المعينة
{emojis.bullet()} <b>رفع / تنزيل مشرف:</b> منح صلاحيات المشرفين
{emojis.bullet()} <b>تعديل صلاحيات:</b> تخصيص صلاحيات المشرفين

<b>‹ أوامر العقوبات والإدارة ›</b>
{emojis.bullet()} <b>حظر / الغاء حظر:</b> حظر عضو (بالرد أو المعرف)
{emojis.bullet()} <b>كتم / الغاء كتم:</b> كتم عضو ومنعه من الكتابة
{emojis.bullet()} <b>طرد:</b> طرد عضو من المجموعة
{emojis.bullet()} <b>تقييد / الغاء تقييد:</b> تقييد صلاحيات العضو
{emojis.bullet()} <b>مسح المكتومين / المحظورين:</b> إلغاء العقوبات جماعياً
{emojis.bullet()} <b>مسح [عدد]:</b> مسح عدد محدد من الرسائل
{emojis.bullet()} <b>تثبيت / الغاء تثبيت:</b> تثبيت الرسالة الحالية

<b>‹ الأدوات والمعلومات ›</b>
{emojis.bullet()} <b>الرابط / رابط الدعوة:</b> استخراج رابط الجروب
{emojis.bullet()} <b>ايدي / ا / id:</b> عرض بطاقة الايدي
{emojis.bullet()} <b>معلوماته / كشف:</b> كشف بيانات الحساب
{emojis.bullet()} <b>احصائيات الجروب:</b> إحصائيات الرسائل والتفاعل
{emojis.bullet()} <b>توب اليوم / الاسبوع / الشهر:</b> قائمة المتفاعلين
{emojis.bullet()} <b>تاك / @all:</b> مناداة جميع الأعضاء
{emojis.bullet()} <b>بس المنشن:</b> إيقاف عملية المناداة
{emojis.bullet()} <b>كيبورد / كيب:</b> فتح كيبورد العبارات السريعة
{emojis.bullet()} <b>قفل الكيبورد:</b> إخفاء وإغلاق كيبورد المجموعة
</blockquote>"""

_AWAMER_TOGGLE = f"""<b><blockquote>{emojis.custom(emojis.IDS.GEAR, '⚙️')}   أوامر تفعيل وتعطيل</blockquote></b>

<blockquote expandable>
{emojis.bullet()} <b>تفعيل / تعطيل الترحيب:</b> رسالة الترحيب بالأعضاء الجدد
{emojis.bullet()} <b>تفعيل / تعطيل المغادره:</b> رسالة توديع من يغادر
{emojis.bullet()} <b>تفعيل / تعطيل صورتي:</b> إظهار صورة العضو في أمر الايدي
{emojis.bullet()} <b>تفعيل / تعطيل الردود:</b> الردود التلقائية للبوت
{emojis.bullet()} <b>تفعيل / تعطيل الرفع:</b> إمكانية رفع المشرفين عبر البوت
{emojis.bullet()} <b>تفعيل / تعطيل الهمسه:</b> الرسائل السرية (الهمسات)
{emojis.bullet()} <b>تفعيل / تعطيل اطردني:</b> السماح للعضو بطرد نفسه
{emojis.bullet()} <b>تفعيل / تعطيل التاك:</b> مناداة الأعضاء عبر التاك
{emojis.bullet()} <b>تفعيل / تعطيل الاذان:</b> التنبيه الصوتي بأوقات الصلاة
{emojis.bullet()} <b>تفعيل / تعطيل التحذير:</b> تحذير الأعضاء قبل العقاب
{emojis.bullet()} <b>تفعيل / تعطيل حذف الخدمة:</b> مسح رسائل انضمام ومغادرة الأعضاء
{emojis.bullet()} <b>تفعيل / تعطيل الالعاب:</b> تشغيل أو إيقاف أوامر الألعاب
{emojis.bullet()} <b>تفعيل / تعطيل تنظيف البوت:</b> تنظيف رسائل البوت تلقائياً
</blockquote>"""

_AWAMER_MUSIC = f"""<b><blockquote>{emojis.custom(emojis.IDS.MUSIC, '🎵')}   أوامر الميوزك</blockquote></b>

<blockquote expandable>
{emojis.bullet()} <b>تشغيل / شغل / play [اسم/رابط]:</b> تشغيل مقطع صوتي في المكالمة
{emojis.bullet()} <b>فيديو / vplay [اسم/رابط]:</b> تشغيل فيديو ومشاركة الشاشة
{emojis.bullet()} <b>ايقاف / stop:</b> إنهاء التشغيل ومغادرة المكالمة
{emojis.bullet()} <b>وقف / pause:</b> إيقاف مؤقت للتشغيل
{emojis.bullet()} <b>استكمال / resume:</b> استئناف التشغيل
{emojis.bullet()} <b>تخطي / skip:</b> تخطي للأغنية التالية بالدور
{emojis.bullet()} <b>تكرار / repeat:</b> تكرار تشغيل المقطع الحالي
{emojis.bullet()} <b>الميوزك:</b> فتح لوحة التحكم التفاعلية
{emojis.bullet()} <b>تحميل / song [اسم/رابط]:</b> تحميل مقطع صوتي
{emojis.bullet()} <b>كول / انضم:</b> انضمام الحساب المساعد للمكالمة
{emojis.bullet()} <b>بنج / ping:</b> فحص سرعة استجابة البوت
</blockquote>"""

_AWAMER_GAMES = f"""<b><blockquote>{emojis.custom(emojis.IDS.GAME, '🎮')}   أوامر الألعاب</blockquote></b>

<blockquote expandable>
<b>‹ مسابقات وأسئلة ذكاء ›</b>
{emojis.bullet()} <b>فزوره / لغز:</b> حل الألغاز اليومية
{emojis.bullet()} <b>تفكيك:</b> تفكيك الكلمات إلى أحرف
{emojis.bullet()} <b>رتب / حروف:</b> إعادة ترتيب الحروف المبعثرة
{emojis.bullet()} <b>مختلف / الاختلاف:</b> البحث عن الرمز المختلف
{emojis.bullet()} <b>عواصم / اعلام:</b> مسابقة تخمين الدول والعواصم
{emojis.bullet()} <b>امثله / مثل:</b> إكمال الأمثال الشعبية

<b>‹ تسالي وصراحة ›</b>
{emojis.bullet()} <b>كت تويت / تويت:</b> تويتات وأسئلة نقاش
{emojis.bullet()} <b>صراحه / اسئلة:</b> أسئلة صراحة وجرأة
{emojis.bullet()} <b>لو خيروك:</b> الاختيار بين خيارين صعبين
{emojis.bullet()} <b>تحدي:</b> تحديات ممتعة
{emojis.bullet()} <b>عقاب:</b> عقوبات وأحكام مسلية
{emojis.bullet()} <b>نكته:</b> إرسال نكتة عشوائية
{emojis.bullet()} <b>حكم / انصحني:</b> حكم ونصائح قيمة

<b>‹ الزواج والارتباط ›</b>
{emojis.bullet()} <b>زوجني / ز:</b> طلب زواج تفاعلي من عضو
{emojis.bullet()} <b>طلاق:</b> إنهاء عقد الزواج
{emojis.bullet()} <b>زوجتي / زوجي:</b> معرفة شريكك الحالي
{emojis.bullet()} <b>المتزوجين:</b> قائمة المرتبطين بالجروب

<b>‹ وسائط واستوريات ›</b>
{emojis.bullet()} <b>غنيلي:</b> مقاطع وبصمات غنائية
{emojis.bullet()} <b>استوري / انمي / صور:</b> صور وحالات منوعة
</blockquote>"""


def build_awamer_main_rich() -> types.InputRichMessage:
    blocks = [
        types.InputRichBlockBlockQuotation(
            blocks=[
                types.InputRichBlockParagraph(
                    text=[
                        types.RichTextCustomEmoji(str(emojis.IDS.NOTE), "📋"),
                        "   قائمة أوامر البوت",
                    ]
                )
            ]
        ),
        types.InputRichBlockParagraph(
            text="مرحباً بك في قائمة استعراض الأوامر."
        ),
        types.InputRichBlockParagraph(
            text="اضغط على القسم المطلوب أدناه:"
        ),
        types.InputRichBlockButtons(
            buttons=[
                types.RichMessageButton(
                    text=[types.RichTextCustomEmoji(str(emojis.IDS.ADMIN), "👥"), "  اوامر المجموعة"],
                    callback_data="awamer_group",
                    style=ButtonStyle.PRIMARY,
                ),
                types.RichMessageButton(
                    text=[types.RichTextCustomEmoji(str(emojis.IDS.LOCK), "🔒"), "  اوامر القفل والفتح"],
                    callback_data="awamer_lock",
                    style=ButtonStyle.PRIMARY,
                ),
            ]
        ),
        types.InputRichBlockButtons(
            buttons=[
                types.RichMessageButton(
                    text=[types.RichTextCustomEmoji(str(emojis.IDS.GEAR), "⚙️"), "  اوامر تفعيل و تعطيل"],
                    callback_data="awamer_toggle",
                    style=ButtonStyle.PRIMARY,
                ),
                types.RichMessageButton(
                    text=[types.RichTextCustomEmoji(str(emojis.IDS.DEV), "👨‍💻"), "  اوامر المطور"],
                    callback_data="awamer_dev",
                    style=ButtonStyle.PRIMARY,
                ),
            ]
        ),
        types.InputRichBlockButtons(
            buttons=[
                types.RichMessageButton(
                    text=[types.RichTextCustomEmoji(str(emojis.IDS.MUSIC), "🎵"), "  اوامر الميوزك"],
                    callback_data="awamer_music",
                    style=ButtonStyle.PRIMARY,
                ),
                types.RichMessageButton(
                    text=[types.RichTextCustomEmoji(str(emojis.IDS.GAME), "🎮"), "  اوامر الالعاب"],
                    callback_data="awamer_games",
                    style=ButtonStyle.PRIMARY,
                ),
            ]
        ),
        types.InputRichBlockButtons(
            buttons=[
                types.RichMessageButton(
                    text=[types.RichTextCustomEmoji(str(emojis.BTN.CLOSE), "❌"), "  إغلاق"],
                    callback_data="awamer_close",
                    style=ButtonStyle.DANGER,
                )
            ]
        ),
    ]
    return types.InputRichMessage(blocks=blocks)


def build_awamer_detail_rich(title_emoji_id: int, title_text: str, content_raw: str) -> types.InputRichMessage:
    rich_content = buttons.text_to_rich(content_raw)
    blocks = [
        types.InputRichBlockBlockQuotation(
            blocks=[
                types.InputRichBlockParagraph(
                    text=[
                        types.RichTextCustomEmoji(str(title_emoji_id), "📋"),
                        f"   {title_text}",
                    ]
                )
            ]
        ),
        types.InputRichBlockExpandableBlockQuotation(
            text=rich_content
        ),
        types.InputRichBlockButtons(
            buttons=[
                types.RichMessageButton(
                    text=[types.RichTextCustomEmoji(str(emojis.IDS.BACK), "↩"), "  رجوع"],
                    callback_data="awamer_main",
                    style=ButtonStyle.PRIMARY,
                ),
                types.RichMessageButton(
                    text=[types.RichTextCustomEmoji(str(emojis.BTN.CLOSE), "❌"), "  إغلاق"],
                    callback_data="awamer_close",
                    style=ButtonStyle.DEFAULT,
                ),
            ]
        ),
    ]
    return types.InputRichMessage(blocks=blocks)


@app.on_message(filters.regex(r"^(الاوامر|الأوامر|اوامر)$") & filters.group, group=8888999)
async def awamer_menu(client, message):
    rich_on = await db.is_rich_media()
    if rich_on:
        try:
            return await client.send_rich_message(
                chat_id=message.chat.id,
                rich_message=build_awamer_main_rich(),
            )
        except Exception as e:
            print(f"[awamer_menu] Rich Error: {e}")

    await message.reply_text(
        _AWAMER_MAIN_TEXT,
        reply_markup=_AWAMER_MAIN_KEYBOARD,
    )


@app.on_callback_query(filters.regex(r"^awamer_(dev|hemaya|lock|group|toggle|music|games|main|close)$"))
async def awamer_callback(client, query: CallbackQuery):
    await query.answer()
    action = query.matches[0].group(1)
    if action == "close":
        try:
            await query.message.delete()
        except Exception:
            pass
        return

    rich_on = await db.is_rich_media()

    if action == "main":
        if rich_on:
            try:
                return await buttons.update_rich_message(
                    client, query.message, build_awamer_main_rich(), callback_query=query
                )
            except Exception as e:
                print(f"[awamer_callback main] Rich Error: {e}")
        await query.message.edit_text(
            _AWAMER_MAIN_TEXT,
            reply_markup=_AWAMER_MAIN_KEYBOARD,
        )
        return

    titles_info = {
        "dev": (emojis.IDS.DEV, "أوامر المطور", _AWAMER_DEV),
        "hemaya": (emojis.IDS.DEV, "أوامر المطور", _AWAMER_DEV),
        "lock": (emojis.IDS.LOCK, "أوامر القفل والفتح", _AWAMER_LOCK),
        "group": (emojis.IDS.ADMIN, "أوامر المجموعة", _AWAMER_GROUP),
        "toggle": (emojis.IDS.GEAR, "أوامر تفعيل وتعطيل", _AWAMER_TOGGLE),
        "music": (emojis.IDS.MUSIC, "أوامر الميوزك", _AWAMER_MUSIC),
        "games": (emojis.IDS.GAME, "أوامر الألعاب", _AWAMER_GAMES),
    }

    t_info = titles_info.get(action)
    if t_info and rich_on:
        try:
            eid, title, raw_text = t_info
            detail_msg = build_awamer_detail_rich(eid, title, raw_text)
            return await buttons.update_rich_message(client, query.message, detail_msg, callback_query=query)
        except Exception as e:
            print(f"[awamer_callback detail] Rich Error: {e}")

    texts = {
        "dev": _AWAMER_DEV,
        "hemaya": _AWAMER_DEV,
        "lock": _AWAMER_LOCK,
        "group": _AWAMER_GROUP,
        "toggle": _AWAMER_TOGGLE,
        "music": _AWAMER_MUSIC,
        "games": _AWAMER_GAMES,
    }
    text = texts.get(action, _AWAMER_MAIN_TEXT)
    back_btn = InlineKeyboardMarkup([
        [buttons.back("awamer_main")],
        [buttons.close("awamer_close")],
    ])
    await query.message.edit_text(text, reply_markup=back_btn)


tyet = ["اسم البست تبعك ",
" احلي شي بالصيف", 
"لو اضطريت تعيش في قصه خياله شو رح تختار",
" من ايش تخاف", 
"لو حياتك فلم ايش بيكون تصنيفه" 
"ثلاثه اشياء تخبها " , 
"اوصف نفسك بكلمه " ,
"حاجه بتكرها وليه " , 
"حاجه عملتها وندمت عليها " , 
"شخص تفتقده " , 
"موقف مستحيل تنساه " , 
"بلد نفسك تسافرها " , 
"اخر مره عيطت فيها وليه " , 
"عملت شئ حد كرهك بسببه " , 
"شي تتمني تحققه " , 
"اول صدمه في حياتك " , 
"اخر رساله جاتلك من مين ", 
" اكتر مكان بتحب تقعد فيه ", 
"حبيت كام مره " , 
"خونت كام مره ", 
"حاجه لو الزمن رجع كنت عملتها " , 
"حاجه لو الزمن رجع مكنتش عملتها " , 
"اكتر حاجه بتاخد من وقتك " , 
"شخص لا ترفض له طلب " , 
"شخص تكلمه يوميا " , 
"سهل تتعلق بشخص " , 
"بتعمل ايه لمه بتضايق " , 
"اذا جاتك خبر حلو من اول شخص تقولهوله " , 
"كلمه كل اما مامتك تشوفك تقولهالك " , 
"ميزة فيك وعيب فيك  " , 
"اسم ينادي لك اصحابك بيه " , 
"اخر مكالمه من مين " , 
"عاده وحشه بتعملها " , 
"عايز تتجوز " , 
"حاجه بتفرحك " , 
"مرتبط ولا لا " , 
"هدفك " , 
"نفسك في ايه دلوقتي " , 
"اكتر حاجه بتخاف منها " , 
"حاجه مدمن عليها " , 
"تويتر ولا انستجرام " , 
"بتكراش ع حد " , 
"حاجه عجبك في شخصيتك " , 
"عمرك عيطت ع فيلم او مسلسل " , 
"اكتر شخص تضحك معه " ,
"لو ليك 3امنيات ، تختار ايه " , 
"بتدخن " , 
"تسافر للماضي ولا للمستقبل " , 
"لو حد خانك هتسامحه " , 
"عندك كام شخص تكلمه كل يوم " , 
"كلمه بتقولها دائما " , 
"بتشجع اي نادي " , 
"حاجه لو مش حرام كنت عملتها " , 
"نوع موبايلك ", 
" اكتر ابلكيشن بتستخدمه ", 
" اسمك رباعي ", 
" طولك؟ وزنك",
"لو عندك قوه خارقه ايش بتسوي" , 
"تفضل الجمال الخارجي ولا الداخلي" , 
"لو حياتك كتاب اي عنوانه" , 
"هتعمل ايه لو ابوك بيتزوج الثانيه"]

  
sarhne = ["هل تعرضت لغدر في حياتك؟" ,
 " هل أنت مُسامح أم لا تستطيع أن تُسامح؟" , 
"هل تعرضت للخيانة في يومٍ ما؟" , 
 "ما هو القرار الذي اتخذتهُ ولم تندم عليه؟" ,  
"ما هي الشخصية المُميزة في حياتك؟" , 
 "من هو الشخص الذي تُفكر به دائمًا؟" , 
"ما هو الشخص الذي لا تستطيع أن ترفض له أي طلب؟" , 
 "هل ترى نفسك مُتناقضًا؟" ,  
"ما هو الموقف الذي تعرضت فيه إلى الاحراج الشديد؟" , 
 "هل تُتقن عملك أم تشعر بالممل؟" ,  
"هل أنت شخص عُدواني؟" , 
 "هل حاربت من أجل شخص ما؟" , 
"ما هي الكلمة التي تُربكك؟", 
 " من هو الشخص الذي تُصبح أمامه ضعيفًا؟" , 
"هل تحب المُشاركة الاجتماعية أم أنت شخص مُنطوي؟" , 
 "هل تنازلت عن مبدأك في الحياة من قبل؟" ,  
"اختصر حياتك في كلمة واحدة؟" , 
 "ما هو أسوأ خبر سمعته بحياتك؟" , 
"ما الشيء الذي يجعلك تشعر بالخوف؟" , 
 "من هو الشخص الذي لا تندم عليه إذا تركك وخرج من حياتك؟" , 
"هل انت ممن يحب التملك؟" , 
 "هل تشعر بالرضا عن نفسك؟" , 
"ما الذي يجعلك تُصاب بالغضب الشديد؟" , 
 "هل أنت شخص صريح أم مُنافق؟", 
"هل تحب جميع أخواتك بنفس المقدار أم تستثنى أحدهم في قلبك؟" , 
"هل كنت سبب في تدمير حياة أحد الأشخاص المُقربين إليك؟" , 
"من هو الشخص الذي تستطيع أن تحكي له أي مشكلة بدون خجل او تردد؟" , 
"إذا عرفت أن صديقك المُفضل يحب أختك فماذا تفعل؟" , 
"هل الملابس تُسبب لك انطباعات مُختلفة عن الأشخاص؟" , 
"ما هو الشيء الذي يُلفت انتباهك؟" , 
"ما هو رأيك في حظك؟" , 
"هل تعلقت بشخص معين لدرجة كنت لا تتخيلها؟" , 
"هل قمت بتهديد شخص قام بفعل شيء مُحرج؟" , 
"هل تشعر بالسعادة في حياتك؟" , 
"من هو الشخص الذي رحل عن الحياة وعندما تتذكره تشعر بالألم؟" , 
"من هو الشخص الذي خذلك؟" , 
"إذا قمت بتصنيف نفسك فهل تختار أنك إنسان سلبي أم إيجابي؟" , 
"متى آخر مرة قلت كلمك بحبك؟" , 
"هل تشعر بالراحة عند سماع القرآن الكريم؟" , 
"إذا تعرضت لموقف جعلك مُتهم في ارتكاب جريمة سرقة ، وأنت لم تقم بفعلها فما هو تبريرك لتُخلص نفسك من هذه الجريمة؟" , 
"هل أنت مُتعلم تعليم عالي أم تعليم مُتوسط؟" , 
"ما هو الإقرار الذي تقره أمام نفسك وأمام الجميع؟" , 
"ما رأيك ! هل يُمكن أن تتحول الصداقة إلى حب حقيقي؟" , 
"هل تعرضت للظلم من قبل؟" , 
"هل تستطيع أن تعيش بدون أصدقاء؟" , 
"ما هو الموقف الذي جعلك تكذب؟" , 
"من هو أغلى شخص في حياتك؟" , 
"هل تناولت أحد أنواع المواد الكحولية أو المُخدرات من قبل؟" , 
"إذا أصبحت رئيسًا للجمهورية فما هو أول قرار سوف تتخذه لتصليح حال البلاد؟" , 
"هل ندمت على حب شخص؟" , 
"هل ضحكت من قبل وانت في عذاء للمُتوفي؟" , 
"ما هو أصعب موقف تعرضت له في حياتك؟" , 
"من هو الشخص الذي تهرب منه؟" , 
"هل تشعر بأنك بخيل ولا تستطيع أن تُنفق ما لديك؟" , 
"هل شعرت بأنك تتمنى أن تموت؟" , 
"إذا أحببت صديقتك ، فهل تستطيع أن تُخبرها عن هذا الحب؟"]

nkta = ["نظر الأستاذ إلى الطلاب وقلهم أنتم مصابيح المستقبل، بص الطالب لزميله لقاه بسابع نومة فقال الطالب: يا أستاذ اللمبة اللي جمبي اتحرقت 👻😹",
"اتنين اغبياء واحد منهم لقى كنز من الفلوس دفنها وكتب مكانها مفيش هنا أي فلوس قام الغبي التاني أخد الفلوس وكتب أنا محفرتش هنا ومخدتش حاجة 👻😹", 
"لما بعمل دايت باكل باكل نفس الاكل بس وانا مكسوف من نفسي اتمنى يكون دا بيحرق كالوريز 👻😹",
"واحد غبي حب يدلع مراته سألها قالها كم وزنك قالتله  40 قالها الله نفس مقاس جزمتي 👻😹", 
"مره واحد قابل اتنين وهو ماشي بقوا تلاته 👻😹" 
"مرة أصالة شحنت كارت فكة جالها 60 دقيقة حياة 👻😹" , 
"مرة كتاب عطش جابوله book مايه 👻😹" ,
"مرة واحدة اسمها نهلة كبرت بقت دبانة 👻😹" , 
"مرة واحد شاف كوتشي العربية نام غطاه👻😹" , 
"مرة واحد اسمه حمدي ولما كبر بقا هبصم 👻😹" , 
"لما ابعت لحد مسدج ويعمل seen وميردش بحذفها من عندي على اساس اني كدا برد كرامتي يعني 👻😹" , 
"لو عملو جزء تاني من مسلسل شمس الزناتي هيسموه شمس الزنة الجاية 👻😹" , 
"مرة واحد جاب طاجن لاحما ومجبش لمحما 👻😹" , 
"لا بص عايزك تسيب فعلك وتمسك في رد فعلي قماشته احلي 👻😹" , 
"مرة واحد سال واحدة قالها اسمك اي قالتلو دارين قالها وانا غرفتين وصالة 👻😹" , 
"مرة واحد سال واحدة قالها اسمك اي قالتلو دارين قالها وانا غرفتين وصالة 👻😹" , 
"مرة واحد مسطول طلب من صاحبه المسطول يمشي على دخان السجارة.. قال له أنت عبيط؟ افرض طفيت السجارة اقع 👻😹", 
" مهندس برمجة اتجوز وخلف بنتين توأم.. سمى واحدة لوجين والتانية Log out 👻😹", 
"مهندس برمجة اتجوز وخلف بنتين توأم.. سمى واحدة لوجين والتانية Log out 👻😹" , 
"طفولتي ضاعت وانا بعد الكشكول ابو 60 ورقه عشان اشوف الشركة نصابة ولا لا 👻😹", 
"واحد ماشي ورا وحدة قالها الحلوة وراها مشوار؟ قالت لا.. الحلوة وراها حمار 👻😹" , 
"واحد مشغول أتجوز واحدة مشغولة خلفوا عيل مش فاضيلهم 👻😹",
"مرة القمر كان عايز يتجوز الشمس قالتله أتجوز واحد صايع طول الليل 👻😹",
"ولد بيسأل أبوه هو الحب أعمى رد عليه أبوه بص في وش أمك وأنت تعرف 👻😹",
"مرة مفتاح مات أهله ما زعلوش عليه عشان معاهم نسخة تانية 👻😹",
"ممرضة خلفت توأم سمت واحد عضل والتاني وليد 👻😹",
"مسطول أتجوز صينية قالتله مالك ساكت ليه؟ قالها مش عارف افتكرتك نايمة 👻😹",
"واحدة نجومة جوزها رماها من الدور الثالث طلعتله وقالتله بلاش الهزار البايخ ده 👻😹",
"اتنين مساطيل حبوا يسرقوا عمارة فقالوا لبعض إحنا ناخد العمارة بعيد ونسرقها برحتنا 👻😹",
"منهم بص ورا ملقاش الهدوم فقال له كفاية كدة احنا بعدنا أوى 👻😹",
"حر جدًا، قالتله مفيش مشكلة نطلعها بالليل 👻😹",
"واحد رجع في كلامه خبط اللي وراه 👻😹",
"واحد خلقه ضاق أعطاه لأخوه الصغير 👻😹",
"مرة مدرس رياضيات خلف ولدين واستنتج التالت 👻😹",
"واحد كهربائي أتجوز أربعة جابلهم مشترك 👻😹",
"كفايه عليك كده ياد يبن الحلوهه 👻😹",
"واحدة اسمها ساندي دخلت هندسة بقت ساندي متر مربع 👻😹",
"مرة شرطي مرور خلّف ولد بيتكلم بالإشارة 👻😹",
"مره واحد اسمو مرعب  كان بيرجم ابليس ف الحج قالولو ليه؟ قال عشان يمكن احتاجو 👻😹",
"ﻣﺮه واﺣﺪ ﻣﺴﻄﻮل ﻣﺎﺷﻰ ﻓﻰ اﻟﺸﺎرع ﻟﻘﻰ مذﻳﻌﻪ ﺑﺘﻘﻮﻟﻪ ﻟﻮ ﺳﻤﺤﺖ ﻓﻴﻦ اﻟﻘﻤﺮ ﻗﺎﻟﻬﺎ اﻫﻮه ﻗﺎﻟﺘﻠﻮ ﻣﺒﺮوك ﻛﺴﺒﺖ ﻋﺸﺮﻳﻦ ﺟﻨﻴﻪ ﻗﺎﻟﻬﺎ ﻓﻰ واﺣﺪ ﺗﺎﻧﻰ ﻫﻨﺎك اﻫﻮه  👻😹",
"واحد بيشتكي لصاحبه بيقوله أنا مافيش حد بيحبني ولا يفتكرني أبدًا، ومش عارف أعمل إيه قاله سهلة استلف من الناس فلوس هيسألوا عليك كل يوم 👻😹",
" مرة واحد مصري دخل سوبر ماركت في الكويت عشان يشتري ولاعة راح عشان يحاسب بيقوله الولاعة ديه بكام قاله دينار قاله منا عارف ان هي نار بس بكام 👻😹",
"بنت حبت تشتغل مع رئيس عصابة شغلها في غسيل الأموال 👻😹",
"واحد بيشتكي لصاحبه بيقوله أنا مافيش حد بيحبني ولا يفتكرني أبدًا، ومش عارف أعمل إيه قاله سهلة استلف من الناس فلوس هيسألوا عليك كل يوم 👻😹",
"ﻣﺮه واﺣﺪ ﻣﺴﻄﻮل ﻣﺎﺷﻰ ﻓﻰ اﻟﺸﺎرع ﻟﻘﻰ مذﻳﻌﻪ ﺑﺘﻘﻮﻟﻪ ﻟﻮ ﺳﻤﺤﺖ ﻓﻴﻦ اﻟﻘﻤﺮ؟ ﻗﺎﻟﻬﺎ اﻫﻮه ﻗﺎﻟﺘﻠﻮ ﻣﺒﺮوك ﻛﺴﺒﺖ ﻋﺸﺮﻳﻦ ﺟﻨﻴﻪ ﻗﺎﻟﻬﺎ ﻓﻰ واﺣﺪ ﺗﺎﻧﻰ ﻫﻨﺎك اﻫﻮه 👻😹",
"واحده ست سايقه على الجي بي اي قالها انحرفي قليلًا قلعت الطرحة 👻😹",
"مرة واحد غبي معاه عربية قديمة جدًا وبيحاول يبيعها وماحدش راضي يشتريها.. راح لصاحبه حكاله المشكلة صاحبه قاله عندي لك فكرة جهنمية هاتخليها تتباع الصبح أنت تجيب علامة مرسيدس وتحطها عليها. بعد أسبوعين صاحبه شافه صدفة قاله بعت العربية ولا لاء؟ قاله انت  مجنون حد يبيع مرسيدس 👻😹",
"مره واحد بلديتنا كان بيدق مسمار فى الحائط فالمسمار وقع منه فقال له :تعالى ف مجاش, فقال له: تعالي ف مجاش. فراح بلديتنا رامي على المسمار شوية مسمامير وقال: هاتوه 👻😹",
"واحدة عملت حساب وهمي ودخلت تكلم جوزها منه ومبسوطة أوي وبتضحك سألوها بتضحكي على إيه قالت لهم أول مرة يقول لي كلام حلو من ساعة ما اتجوزنا 👻😹",
"بنت حبت تشتغل مع رئيس عصابة شغلها في غسيل الأموال 👻😹",
"مره واحد اشترى فراخ علشان يربيها فى قفص صدره 👻😹",
"مرة واحد من الفيوم مات اهله صوصوا عليه 👻😹",
"ﻣﺮه واﺣﺪ ﻣﺴﻄﻮل ﻣﺎﺷﻰ ﻓﻰ اﻟﺸﺎرع ﻟﻘﻰ مذﻳﻌﻪ ﺑﺘﻘﻮﻟﻪ ﻟﻮ ﺳﻤﺤﺖ ﻓﻴﻦ اﻟﻘﻤﺮ ﻗﺎﻟﻬﺎ اﻫﻮه ﻗﺎﻟﺘﻠﻮ ﻣﺒﺮوك ﻛﺴﺒﺖ ﻋﺸﺮﻳﻦ ﺟﻨﻴﻪ ﻗﺎﻟﻬﺎ ﻓﻰ واﺣﺪ ﺗﺎﻧﻰ ﻫﻨﺎك اﻫﻮه 👻😹",
"مره واحد شاط كرة فى المقص اتخرمت. 👻😹",
"مرة واحد رايح لواحد صاحبهفا البواب وقفه بيقول له انت طالع لمين قاله طالع أسمر شوية لبابايا قاله يا أستاذ طالع لمين في العماره 👻😹",
" وهه عاوز تانيي 👻😹 "]

ahkam =  ["  صورة وجهك او رجلك او خشمك او يدك ؟ ",
"  اصدر اي صوت يطلبه منك الاعبين ؟ ",
"  سكر خشمك و قول كلمة من اختيار الاعبين الي معك ؟ ",
"  روح الى اي قروب عندك في الواتس اب و اكتب اي شيء يطلبه منك الاعبينالحد الاقصى 3 رسائل ؟ ",
"  قول نكتة ولازم احد الاعبين يضحك اذا ضحك يعطونك ميوت الى ان يجي دورك مرة ثانية ؟ ",
"  سمعنا صوتك و غن اي اغنية من اختيار الاعبين الي معك ؟ ",
"  ذي المرة لك لا تعيدها ؟ ",
"  ارمي جوالك على الارض بقوة و اذا انكسر صور الجوال و ارسله في الشات العام ؟ ",
"  صور اي شيء يطلبه منك الاعبين ؟ ",
"  اتصل على ابوك و قول له انك رحت مع بنت و احين هي حامل.... ؟ ",
"  سكر خشمك و قول كلمة من اختيار الاعبين الي معك ؟ ",
"  اعطي اي احد جنبك كف اذا مافيه احد جنبك اعطي نفسك و نبي نسمع صوته ؟ ",
"  ارمي جوالك على الارض بقوة و اذا انكسر صور الجوال و ارسله في الشات العام ؟ ",
"  روح عند اي احد بالخاص و قول له انك تحبه و الخ ؟ ",
"  اكتب في الشات اي شيء يطلبه منك الاعبين في الخاص ؟ ",
"  قول نكتة اذا و لازم احد الاعبين يضحك اذا محد ضحك يعطونك ميوت الى ان يجي دورك مرة ثانية ؟ ",
"  سامحتك خلاص مافيه عقاب لك  ؟ ",
"  اتصل على احد من اخوياكخوياتك , و اطلب منهم مبلغ على اساس انك صدمت بسيارتك ؟ ",
"  غير اسمك الى اسم من اختيار الاعبين الي معك ؟ ",
"  اتصل على امك و قول لها انك تحبها  ؟ ",
"  لا يوجد سؤال لك سامحتك  ؟ ",
"  قل لواحد ماتعرفه عطني كف ؟ ",
"  منشن الجميع وقل انا اكرهكم ؟ ",
"  اتصل لاخوك و قول له انك سويت حادث و الخ.... ؟ ",
"  روح المطبخ و اكسر صحن  ؟ ",
"  اعطي اي احد جنبك كف اذا مافيه احد جنبك اعطي نفسك و نبي نسمع صوت الكف ؟ ",
"  قول لاي بنت موجود في الروم كلمة حلوه ؟ ",
"  تكلم باللغة الانجليزية الين يجي دورك مرة ثانية لازم تتكلم اذا ما تكلمت تنفذ عقاب ثاني ؟ ",
"  لا تتكلم ولا كلمة الين يجي دورك مرة ثانية و اذا تكلمت يجيك باند لمدة يوم كامل من السيرفر ؟ ",
"  قول قصيدة  ؟ ",
"  تكلم باللهجة السودانية الين يجي دورك مرة ثانية ؟ ",
"  اتصل على احد من اخوياكخوياتك , و اطلب منهم مبلغ على اساس انك صدمت بسيارتك ؟ ",
"  اول واحد تشوفه عطه كف ؟ ",
"  سو مشهد تمثيلي عن اي شيء يطلبه منك الاعبين ؟ ",
"  سامحتك خلاص مافيه عقاب لك  ؟ ",
"  اتصل على ابوك و قول له انك رحت مع بنت و احين هي حامل.... ؟ ",
"  روح اكل ملح + ليمون اذا مافيه اكل اي شيء من اختيار الي معك ؟ ",
"  تاخذ عقابين ؟ ",
"  قول اسم امك افتخر بأسم امك ؟ ",
"  ارمي اي شيء قدامك على اي احد موجود او على نفسك ؟ ",
"  اذا انت ولد اكسر اغلى او احسن عطور عندك اذا انتي بنت اكسري الروج حقك او الميك اب حقك ؟ ",
"  اذهب الى واحد ماتعرفه وقل له انا كيوت وابي بوسه ؟ ",
"  تتصل على الوالدهو تقول لها خطفت شخص ؟ ",
"  تتصل على الوالدهو تقول لها تزوجت با سر ؟ ",
"  اتصل على الوالدهو تقول لهااحب وحده ؟ ",
"  تتصل على شرطي تقول له عندكم مطافي ؟ ",
"  خلاص سامحتك ؟ ",
"  تصيح في الشارع انامجنوون ؟ ",
"  تروح عند شخص وقول له احبك ؟"]

sarhneto = ["مش ناوي تبطل الكدب دا", 
"ايوه كمل كدب كمل",
"الكلام دا ميه ميه ي معلم",
"عايز اقولك خف كدب عشان هتخش النار",
"خخخش هتجيبك",
"الكدب حرام ياخي اتقي الله ",
"احلف ؟",
"انت راجل مظبوط علفكره",
"حصل حصل مصدقك ",
"انا مفهمتش انت قولت اي بس انت صح",
"كلامك عشره علي عشره ❤️",
"تعرف تسكت وتبطل هري؟"]


tyety = ["مش ناوي تبطل الكدب دا", 
"ايوه كمل كدب كمل",
"الكلام دا ميه ميه ي معلم",
"عايز اقولك خف كدب عشان هتخش النار",
"خخخش هتجيبك",
"الكدب حرام ياخي اتقي الله ",
"احلف ؟",
"انت راجل مظبوط علفكره",
"حصل حصل مصدقك ",
"انا مفهمتش انت قولت اي بس انت صح",
"كلامك عشره علي عشره ❤️",
"تعرف تسكت وتبطل هري؟"
"لو شوفتك بتكدب تني ههينك ،",
"احلا ظرطه دي ولا اي ،",
"لف ي علف وبس كدب بق ،",]

hrooof = ["بجد ولله ،", 
"مين قالك ع الجمله دي",
"روق كد وركز معايا 😂",
"حسك بتغش من حد ياض ،",
"ولله بتغش مشلاعب معاك ",
"بطل غش حرام هه🙂",
"الكدب حرام ياخي اتقي الله ",
"احلف ؟",
"جدع ياض ،",
"مين مات ؟",
"ياه ع التركيز",
"كلامك عشره علي عشره ❤️",
"بمت بسغش بق 😂🙂"
"لو شوفتك بتكدب تني ههينك ،",
"احلا ظرطه دي ولا اي ،",
"لف ي علف وبس كدب بق ،",]

anshny = ["عامل الناس بأخلاقك ولا بأخلاقهم", 
"الجمال يلفت الأنظار لكن الطيبه تلفت القلوب ", 
"الاعتذار عن الأخطاء لا يجرح كرامتك بل يجعلك كبير في نظر الناس ",
"لا ترجي السماحه من بخيل.. فما في البار لظمان ماء",
"لا تحقرون صغيره إن الجبال من الحصي",
"لا تستحي من إعطاء فإن الحرمان أقل منه ", 
"لا تظلم حتى لا تتظلم ",
"لا تقف قصاد الريح ولا تمشي معها ",
"لا تكسب موده التحكم الا بالتعقل",
"لا تمد عينك في يد غيرك ",
"لا تملح الا لمن يستحقاها ويحافظ عليها",
"لا حياه للإنسان بلا نبات",
"لا حياه في الرزق.. ولا شفاعه في الموت",
"كما تدين تدان",
"لا دين لمن لا عهد له ",
"لا مندو على الدوق فيما يحب أو بكره",
"لا مروه لمن لادين له ",
"لا يدخل الجنه من لايأمن من جازه بوائقه",
"يسروا ولا تعسروا... ويشورا ولا تنفروا",
"يدهم الصدر ما يبني العقل الواسع ",
"أثقل ما يوضع في الميزان يوم القيامة حسن الخلق ",
"أجهل الناس من ترك يقين ما عنده لظن ما عند الناس ",
"أحياناً.. ويصبح الوهم حقيقه ",
"مينفعش تعاتب حد مبيعملش حساب لزعلك عشان متزعلش مرتين . ",
"السفر ومشاهده اماكن مختلفه وجديده ",
"عدم تضيع الفرص واسثمارها لحظه مجبئها ",
" اعطاء الاخرين اكثر من ما يتوقعون",
"معامله الناس بلطف ولكن عدم السماح لاحد بستغالال ذالك ",
"تكوين صدقات جديده مع الحفظ بلاصدقاء القودامي ",
"تعلم اصول المهنه بدلا من تضيع الوقت ف تعلم حيل المهنه ",
"مدح ع الاقل ثلاث اشخاص يوميا ",
"النظر ف عيون الشخاص عند مخاطبتهم ",
"التحلي بلسماح مع الاخرين او النفس ",
"الاكثار من قول كلمه شكرا ",
" مصافحه الاخرين بثبات وقوة ",
"الابتعاد عن المناطق السيئه السمعه لتجنب الاحداث السئه ",
" ادخار 10٪ع الاقل من الدخل",
" تجنب المخاوف من خلال التعلم من تجارب مختلفه",
" الحفاظ ع السمعه لانها اغلي ما يملك الانسان",
" تحويل الاعداء الي اصدقاء من خلال القيام بعمل جيد",
"لا تصدق كل ما تسمعع. ولا تنفق كل ما تمتلك . ولا تنم قدر ما ترغب ",
" اعتني بسمعتك جيدا فستثبت للك الايام انها اغلي ما تملك",
"حين تقول والدتك ستندم ع فعل ذالك ستندم عليه غالبا.. ",
" لا تخش العقبات الكبيره فخلفها تقع الفرص العظيمه",
"قد لا يتطلب الامر اكثر من شخص واحد لقلب حياتك رأس ع عقب ",
"اختر رفيقه حياتك بحرص فهو قرار سيشكل 90٪من سعادتك او بؤسك ",
" اقلب اداءك الاصدقاء بفعل شي جميل ومفجائ لهم",
"حين تدق الفرصه ع باباك ادعوها للبيت ",
"تعلم القواعد جيدا ثن اكسر بعدها ",
"احكم ع نجاحك من خلال قدرتك ع العطاء وليس الاخذ ",
" لا تتجاهل الشيطان مهما بدل ثيابه",
"ركز ع جعل الاشياء افضل وليس اكبر او اعظم ",
"كن سعيد  بما تمتلك واعمل لامتلاك ما تريد ",
"اعط الناس اكثر من ما يتوقعون ",
" لا تكن منشغل لدرجه عدم التعرف ع اصدقاء جدد",
"استحمه يوم العيد يمعفن🐰",
"مش تحب اي حد يقرب منك ",
" خليك مع البت راجل خليك تقيل",
" انصح نفسك بنفسك بمت😂",
" كنت نصحت نفسي ياخويا🗿"]

kurok = [" |  بين الإبحار لمدة أسبوع كامل أو السفر على متن طائرة لـ 3 أيام متواصلة؟ ",
" |  بين شراء منزل صغير أو استئجار فيلا كبيرة بمبلغ معقول؟ ",
" |  أن تعيش قصة فيلم هل تختار الأكشن أو الكوميديا؟ ",
" |  بين تناول البيتزا وبين الايس كريم وذلك بشكل دائم؟ ",
" |  بين إمكانية تواجدك في الفضاء وبين إمكانية تواجدك في البحر؟ ",
" |  بين تغيير وظيفتك كل سنة أو البقاء بوظيفة واحدة طوال حياتك؟ ",
" |  أسئلة محرجة أسئلة صراحة ماذا ستختار؟ ",
" |  بين الذهاب إلى الماضي والعيش مع جدك أو بين الذهاب إلى المستقبل والعيش مع أحفادك؟ ",
"لو كنت شخص اخر هل تفضل البقاء معك أم أنك ستبتعد عن نفسك؟ ",
" |  بين الحصول على الأموال في عيد ميلادك أو على الهدايا؟ ",
" |  بين القفز بمظلة من طائرة أو الغوص في أعماق البحر؟ ",
" |  بين الاستماع إلى الأخبار الجيدة أولًا أو الاستماع إلى الأخبار السيئة أولًا؟ ",
" |  بين أن تكون رئيس لشركة فاشلة أو أن تكون موظف في شركة ناجحة؟ ",
" |  بين أن يكون لديك جيران صاخبون أو أن يكون لديك جيران فضوليون؟ ",
" |  بين أن تكون شخص مشغول دائمًا أو أن تكون شخص يشعر بالملل دائمًا؟ ",
" |  بين قضاء يوم كامل مع الرياضي الذي تشجعه أو نجم السينما الذي تحبه؟ ",
" |  بين استمرار فصل الشتاء دائمًا أو بقاء فصل الصيف؟ ",
" |  بين العيش في القارة القطبية أو العيش في الصحراء؟ ",
" |  بين أن تكون لديك القدرة على حفظ كل ما تسمع أو تقوله وبين القدرة على حفظ كل ما تراه أمامك؟ ",
" |  بين أن يكون طولك 150 سنتي متر أو أن يكون 190 سنتي متر؟ ",
" |  بين إلغاء رحلتك تمامًا أو بقائها ولكن فقدان الأمتعة والأشياء الخاص بك خلالها؟ ",
" |  بين أن تكون اللاعب الأفضل في فريق كرة فاشل أو أن تكون لاعب عادي في فريق كرة ناجح؟ ",
" |  بين ارتداء ملابس البيت لمدة أسبوع كامل أو ارتداء البدلة الرسمية لنفس المدة؟ ",
" |  بين امتلاك أفضل وأجمل منزل ولكن في حي سيء أو امتلاك أسوأ منزل ولكن في حي جيد وجميل؟ ",
" |  بين أن تكون غني وتعيش قبل 500 سنة، أو أن تكون فقير وتعيش في عصرنا الحالي؟ ",
" |  بين ارتداء ملابس الغوص ليوم كامل والذهاب إلى العمل أو ارتداء ملابس جدك/جدتك؟ ",
" |  بين قص شعرك بشكل قصير جدًا أو صبغه باللون الوردي؟ ",
" |  بين أن تضع الكثير من الملح على كل الطعام بدون علم أحد، أو أن تقوم بتناول شطيرة معجون أسنان؟ ",
" |  بين قول الحقيقة والصراحة الكاملة مدة 24 ساعة أو الكذب بشكل كامل مدة 3 أيام؟ ",
" |  بين تناول الشوكولا التي تفضلها لكن مع إضافة رشة من الملح والقليل من عصير الليمون إليها أو تناول ليمونة كاملة كبيرة الحجم؟ ",
" |  بين وضع أحمر الشفاه على وجهك ما عدا شفتين أو وضع ماسكارا على شفتين فقط؟ ",
" |  بين الرقص على سطح منزلك أو الغناء على نافذتك؟ ",
" |  بين تلوين شعرك كل خصلة بلون وبين ارتداء ملابس غير متناسقة لمدة أسبوع؟ ",
" |  بين تناول مياه غازية مجمدة وبين تناولها ساخنة؟ ",
" |  بين تنظيف شعرك بسائل غسيل الأطباق وبين استخدام كريم الأساس لغسيل الأطباق؟ ",
" |  بين تزيين طبق السلطة بالبرتقال وبين إضافة البطاطا لطبق الفاكهة؟ ",
" |  بين اللعب مع الأطفال لمدة 7 ساعات أو الجلوس دون فعل أي شيء لمدة 24 ساعة؟ ",
" |  بين شرب كوب من الحليب أو شرب كوب من شراب عرق السوس؟ ",
" |  بين الشخص الذي تحبه وصديق الطفولة؟ ",
" |  بين أمك وأبيك؟ ",
" |  بين أختك وأخيك؟ ",
" |  بين نفسك وأمك؟ ",
" |  بين صديق قام بغدرك وعدوك؟ ",
" |  بين خسارة حبيبك/حبيبتك أو خسارة أخيك/أختك؟ ",
" |  بإنقاذ شخص واحد مع نفسك بين أمك أو ابنك؟ ",
" |  بين ابنك وابنتك؟ ",
" |  بين زوجتك وابنك/ابنتك؟ ",
" |  بين جدك أو جدتك؟ ",
" |  بين زميل ناجح وحده أو زميل يعمل كفريق؟ ",
" |  بين لاعب كرة قدم مشهور أو موسيقي مفضل بالنسبة لك؟ ",
" |  بين مصور فوتوغرافي جيد وبين مصور سيء ولكنه عبقري فوتوشوب؟ ",
" |  بين سائق سيارة يقودها ببطء وبين سائق يقودها بسرعة كبيرة؟ ",
" |  بين أستاذ اللغة العربية أو أستاذ الرياضيات؟ ",
" |  بين أخيك البعيد أو جارك القريب؟ ",
" |  يبن صديقك البعيد وبين زميلك القريب؟ ",
" |  بين رجل أعمال أو أمير؟ ",
" |  بين نجار أو حداد؟ ",
" |  بين طباخ أو خياط؟ ",
" |  بين أن تكون كل ملابس بمقاس واحد كبير الحجم أو أن تكون جميعها باللون الأصفر؟ ",
" |  بين أن تتكلم بالهمس فقط طوال الوقت أو أن تصرخ فقط طوال الوقت؟ ",
" |  بين أن تمتلك زر إيقاف موقت للوقت أو أن تمتلك أزرار للعودة والذهاب عبر الوقت؟ ",
" |  بين أن تعيش بدون موسيقى أبدًا أو أن تعيش بدون تلفاز أبدًا؟ ",
" |  بين أن تعرف متى سوف تموت أو أن تعرف كيف سوف تموت؟ ",
" |  بين العمل الذي تحلم به أو بين إيجاد شريك حياتك وحبك الحقيقي؟ ",
" |  بين معاركة دب أو بين مصارعة تمساح؟ ",
" |  بين إما الحصول على المال أو على المزيد من الوقت؟ ",
" |  بين امتلاك قدرة التحدث بكل لغات العالم أو التحدث إلى الحيوانات؟ ",
" |  بين أن تفوز في اليانصيب وبين أن تعيش مرة ثانية؟ ",
" |  بأن لا يحضر أحد إما لحفل زفافك أو إلى جنازتك؟ ",
" |  بين البقاء بدون هاتف لمدة شهر أو بدون إنترنت لمدة أسبوع؟ ",
" |  بين العمل لأيام أقل في الأسبوع مع زيادة ساعات العمل أو العمل لساعات أقل في اليوم مع أيام أكثر؟ ",
" |  بين مشاهدة الدراما في أيام السبعينيات أو مشاهدة الأعمال الدرامية للوقت الحالي؟ ",
" |  بين التحدث عن كل شيء يدور في عقلك وبين عدم التحدث إطلاقًا؟ ",
" |  بين مشاهدة فيلم بمفردك أو الذهاب إلى مطعم وتناول العشاء بمفردك؟ ",
" |  بين قراءة رواية مميزة فقط أو مشاهدتها بشكل فيلم بدون القدرة على قراءتها؟ ",
" |  بين أن تكون الشخص الأكثر شعبية في العمل أو المدرسة وبين أن تكون الشخص الأكثر ذكاءً؟ ",
" |  بين إجراء المكالمات الهاتفية فقط أو إرسال الرسائل النصية فقط؟ ",
" |  بين إنهاء الحروب في العالم أو إنهاء الجوع في العالم؟ ",
" |  بين تغيير لون عينيك أو لون شعرك؟ ",
" |  بين امتلاك كل عين لون وبين امتلاك نمش على خديك؟ ",
" |  بين الخروج بالمكياج بشكل مستمر وبين الحصول على بشرة صحية ولكن لا يمكن لك تطبيق أي نوع من المكياج؟ ",
" |  بين أن تصبحي عارضة أزياء وبين ميك اب أرتيست؟ ",
" |  بين مشاهدة كرة القدم أو متابعة الأخبار؟ ",
" |  بين موت شخصية بطل الدراما التي تتابعينها أو أن يبقى ولكن يكون العمل الدرامي سيء جدًا؟ ",
" |  بين العيش في دراما قد سبق وشاهدتها ماذا تختارين بين الكوميديا والتاريخي؟ ",
" |  بين امتلاك القدرة على تغيير لون شعرك متى تريدين وبين الحصول على مكياج من قبل خبير تجميل وذلك بشكل يومي؟ ",
" |  بين نشر تفاصيل حياتك المالية وبين نشر تفاصيل حياتك العاطفية؟ ",
" |  بين البكاء والحزن وبين اكتساب الوزن؟ ",
" |  بين تنظيف الأطباق كل يوم وبين تحضير الطعام؟ ",
" |  بين أن تتعطل سيارتك في نصف الطريق أو ألا تتمكنين من ركنها بطريقة صحيحة؟ ",
" |  بين إعادة كل الحقائب التي تملكينها أو إعادة الأحذية الجميلة الخاصة بك؟ ",
" |  بين قتل حشرة أو متابعة فيلم رعب؟ ",
" |  بين امتلاك قطة أو كلب؟ ",
" |  بين الصداقة والحب ",
" |  بين تناول الشوكولا التي تحبين طوال حياتك ولكن لا يمكنك الاستماع إلى الموسيقى وبين الاستماع إلى الموسيقى ولكن لا يمكن لك تناول الشوكولا أبدًا؟ ",
" |  بين مشاركة المنزل مع عائلة من الفئران أو عائلة من الأشخاص المزعجين الفضوليين الذين يتدخلون في كل كبيرة وصغيرة؟ "]

ktabat = ["‏من علامات جمال المرأة .. بختها المايل ! ",
"‏ انك الجميع و كل من احتل قلبي🫀🤍",
"‏ ‏ لقد تْعَمقتُ بكَ كَثيراً والمِيمُ لام .♥️",
"‏ ‏ممكن اكون اختارت غلط بس والله حبيت بجد🖇️",
"‏ علينا إحياء زَمن الرّسائل الورقيّة وسط هذه الفوضى الالكترونية العَارمة. ℘︙ 💜",
"‏ يجي اي الصاروخ الصيني ده جمب الصاروخ المصري لما بيلبس العبايه السوده.🤩♥️",
"‏ كُنت أرقّ من أن أتحمّل كُل تلك القَسوة من عَينيك .🍍",
"‏أَكَان عَلَيَّ أَنْ أغْرَس انيابي فِي قَلْبِك لتشعر بِي ؟.",
"‏ : كُلما أتبع قلبي يدلني إليك .",
"‏ : أيا ليت من تَهواه العينُ تلقاهُ .",
"‏ ‏: رغبتي في مُعانقتك عميقة جداً .??",
"ويُرهقني أنّي مليء بما لا أستطيع قوله.✨",
"‏ من مراتب التعاسه إطالة الندم ع شيء إنتهى. ℘︙ ",
"‏ ‏كل العالم يهون بس الدنيا بينا تصفي 💙",
"‏ بعض الاِعتذارات يجب أن تُرفَضّ.",
"‏ ‏تبدأ حياتك محاولاً فهم كل شيء، وتنهيها محاولاً النجاة من كل ما فهمت.",
"‏ إن الأمر ينتهي بِنا إلى أعتياد أي شيء.",
"‏ هل كانت كل الطرق تؤدي إليكِ، أم أنني كنتُ أجعلها كذلك.",
"‏ ‏هَتفضل تواسيهُم واحد ورا التاني لكن أنتَ هتتنسي ومحدِش هَيواسيك.",
"‏ جَبَرَ الله قلوبِكُم ، وقَلبِي .🍫",
"‏ بس لما أنا ببقى فايق، ببقى أبكم له ودان.💖",
"‏ ‏مقدرش عالنسيان ولو طال الزمن 🖤",
"‏ أنا لستُ لأحد ولا احد لي ، أنا إنسان غريب أساعد من يحتاجني واختفي.",
"‏ ‏أحببتك وأنا منطفئ، فما بالك وأنا في كامل توهجي ؟",
"‏ لا تعودني على دفء شمسك، إذا كان في نيتك الغروب .َ",
"‏ وانتهت صداقة الخمس سنوات بموقف.",
"‏ ‏لا تحب أحداً لِدرجة أن تتقبّل أذاه.",
"‏ إنعدام الرّغبة أمام الشّيء الّذي أدمنته ، انتصار.",
"‏مش جايز , ده اكيد التأخير وارهاق القلب ده وراه عوضاً عظيماً !?? ",
" مش جايز , ده اكيد التأخير وارهاق القلب ده وراه عوضاً عظيماً !💙",
"فـ بالله صبر  وبالله يسر وبالله عون وبالله كل شيئ ♥️. ",
"أنا بعتز بنفسي جداً كصاحب وشايف اللي بيخسرني ، بيخسر أنضف وأجدع شخص ممكن يشوفه . ",
"فجأه جاتلى قافله ‏خلتنى مستعد أخسر أي حد من غير ما أندم عليه . ",
"‏اللهُم قوني بك حين يقِل صبري... ",
"‏يارب سهِل لنا كُل حاجة شايلين هَمها 💙‏ ",
"انا محتاج ايام حلوه بقي عشان مش نافع كدا ! ",
"المشكله مش اني باخد قررات غلط المشكله اني بفكر كويس فيها قبل ما اخدها .. ",
"تخيل وانت قاعد مخنوق كدا بتفكر فالمزاكره اللي مزكرتهاش تلاقي قرار الغاء الدراسه .. ",
" مكانوش يستحقوا المعافرة بأمانه.",
"‏جمل فترة في حياتي، كانت مع اكثر الناس الذين أذتني نفسيًا. ",
" ‏إحنا ليه مبنتحبش يعني فينا اي وحش!",
"أيام مُمله ومستقبل مجهول ونومٌ غير منتظموالأيامُ تمرُ ولا شيَ يتغير ", 
"عندما تهب ريح المصلحه سوف ياتي الجميع رتكدون تحت قدمك ❤️. ",
"عادي مهما تعادي اختك قد الدنيا ف عادي ❤. ",
"بقيت لوحدي بمعنا اي انا اصلا من زمان لوحدي.❤️ ",
"- ‏تجري حياتنا بما لاتشتهي أحلامنا ! ",
"تحملين كل هذا الجمال، ‏ألا تتعبين؟",
"البدايات للكل ، والثبات للصادقين ",
"مُؤخرًا اقتنعت بالجملة دي جدا : Private life always wins. ",
" الافراط في التسامح بيخللي الناس تستهين بيك🍍",
"مهما كنت كويس فـَ إنت معرض لـِ الاستبدال.. ",
"فخوره بنفسي جدًا رغم اني معملتش حاجه فـ حياتي تستحق الذكر والله . ",
"‏إسمها ليلة القدر لأنها تُغير الأقدار ,اللهُمَّ غير قدري لحالٍ تُحبه وعوضني خير .. ",
"فى احتمال كبير انها ليلة القدر ادعوا لنفسكم كتير وأدعو ربنا يشفى كل مريض. 💙 ",
"أنِر ظُلمتي، وامحُ خطيئتي، واقبل توبتي وأعتِق رقبتي يا اللّٰه. إنكَ عفوٌّ تُحِبُّ العفوَ؛ فاعفُ عني 💛 "]

azkar = ["االلَّهُمَّ أَعِنِّي عَلَى ذِكْرِكَ , وَشُكْرِكَ , وَحُسْنِ عِبَادَتِكَ🎈💞 ",
"من الأدعية النبوية المأثورة:اللهمَّ زَيِّنا بزينة الإيمان",
"اااللهم يا من رويت الأرض مطرا أمطر قلوبنا فرحا 🍂 ",
"اا‏اللَّهُـمَّ لَڪَ الحَمْـدُ مِنْ قَـا؏ِ الفُـؤَادِ إلىٰ ؏َـرشِڪَ المُقـدَّس حَمْـدَاً يُوَافِي نِـ؏ـمَڪ 💙🌸",
"﴿وَاذْكُرِ اسْمَ رَبِّكَ وَتَبَتَّلْ إِلَيْهِ تَبْتِيلًا﴾🌿✨",
"﴿وَمَن يَتَّقِ اللهَ يُكَفِّرْ عَنْهُ سَيِّئَاتِهِ وَيُعْظِمْ لَهُ أَجْرًا﴾",
"«سُبْحَانَ اللهِ ، وَالحَمْدُ للهِ ، وَلَا إلَهَ إلَّا اللهُ ، وَاللهُ أكْبَرُ ، وَلَا حَوْلَ وَلَا قُوَّةَ إلَّا بِاللهِ»🍃",
"وذُنُوبًا شوَّهتْ طُهْرَ قُلوبِنا؛ اغفِرها يا ربّ واعفُ عنَّا ❤️",
"«اللَّهُمَّ اتِ نُفُوسَنَا تَقْوَاهَا ، وَزَكِّهَا أنْتَ خَيْرُ مَنْ زَكَّاهَا ، أنْتَ وَلِيُّهَا وَمَوْلَاهَا»🌹",
"۝‏﷽إن اللَّه وملائكته يُصلُّون على النبي ياأيُّها الذين امنوا صلُّوا عليه وسلِّموا تسليما۝",
"فُسِبًحً بًحًمًدٍ ربًکْ وٌکْنِ مًنِ الَسِاجّدٍيَنِ 🌿✨",
"اأقُمً الَصّلَاةّ لَدٍلَوٌکْ الَشُمًسِ إلَيَ غُسِقُ الَلَيَلَ🥀🌺",
"نِسِتٌغُفُرکْ ربًيَ حًيَتٌ تٌلَهّيَنِا الَدٍنِيَا عٌنِ ذِکْرکْ🥺😢",
"وٌمًنِ أعٌرض عٌنِ ذِکْريَ فُإنِ لَهّ مًعٌيَشُةّ ضنِکْا 😢",
"وٌقُرأنِ الَفُجّر إنِ قُرانِ الَفُجّر کْانِ مًشُهّوٌدٍا🎀🌲",
"اأّذّأّ أّلَدِنِيِّأّ نَِّستّګوِ أّصٌلَګوِ زِّوِروِ أّلَمَقِأّبِر💔",
"حًتٌيَ لَوٌ لَمًتٌتٌقُنِ الَخِفُظُ فُمًصّاحًبًتٌ لَلَقُرانِ تٌجّعٌلَکْ مًنِ اهّلَ الَلَهّ وٌخِاصّتٌهّ❤🌱",
"وٌإذِا رضيَتٌ وٌصّبًرتٌ فُهّوٌ إرتٌقُاء وٌنِعٌمًةّ✨??",
"«ربً اجّعٌلَنِيَ مًقُيَمً الَصّلَاةّ وٌمًنِ ذِريَتٌيَ ربًنِا وٌتٌقُبًلَ دٍعٌاء 🤲",
"ااعٌلَمً انِ رحًلَةّ صّبًرکْ لَهّا نِهّايَهّ عٌظُيَمًهّ مًحًمًلَهّ بًجّوٌائزٍ ربًانِيَهّ مًدٍهّشُهّ🌚☺️",
"اإيَاکْ وٌدٍعٌوٌةّ الَمًظُلَوٌمً فُ إنِهّا تٌصّعٌدٍ الَيَ الَلَهّ کْأنِهّا شُرارهّ مًنِ نِار 🔥🥺",
"االَلَهّمً انِقُذِ صّدٍوٌرنِا مًنِ هّيَمًنِهّ الَقُلَقُ وٌصّبً عٌلَيَهّا فُيَضا مًنِ الَطِمًأنِيَنِهّ✨🌺",
"يَابًنِيَ إنِ صّلَاح الَحًيَاةّ فُ أتٌجّاهّ الَقُبًلَهّ 🥀🌿",
"الَلَهّمً ردٍنِا إلَيَکْ ردٍا جّمًيَلَا💔🥺"]

hroof = [" مدينة بحرف ع  ",
" حيوان ونبات بحرف خ  ", 
" اسم بحرف ح  ", 
" اسم ونبات بحرف م  ", 
" دولة عربية بحرف ق  ", 
" جماد بحرف ي  ", 
" نبات بحرف ج  ", 
" اسم بنت بحرف ع  ", 
" اسم ولد بحرف ع  ", 
" اسم بنت وولد بحرف ث  ", 
" جماد بحرف ج  ",
" حيوان بحرف ص  ",
" دولة بحرف س  ",
" نبات بحرف ج  ",
" مدينة بحرف ب  ",
" نبات بحرف ر  ",
" اسم بحرف ك  ",
" حيوان بحرف ظ  ",
" جماد بحرف ذ  ",
" مدينة بحرف و  ",
" اسم بحرف م  ",
" اسم بنت بحرف خ  ",
" اسم و نبات بحرف ر  ",
" نبات بحرف و  ",
" حيوان بحرف س  ",
" مدينة بحرف ك  ",
" اسم بنت بحرف ص  ",
" اسم ولد بحرف ق  ",
" نبات بحرف ز  ",
"  جماد بحرف ز  ",
"  مدينة بحرف ط  ",
"  جماد بحرف ن  ",
"  مدينة بحرف ف  ",
"  حيوان بحرف ض  ",
"  اسم بحرف ك  ",
"  نبات و حيوان و مدينة بحرف س  ", 
"  اسم بنت بحرف ج  ", 
"  مدينة بحرف ت  ", 
"  جماد بحرف ه  ", 
"  اسم بنت بحرف ر  ", 
" اسم ولد بحرف خ  ", 
" جماد بحرف ع  ",
" حيوان بحرف ح  ",
" نبات بحرف ف  ",
" اسم بنت بحرف غ  ",
" اسم ولد بحرف و  ",
" نبات بحرف ل  ",
"مدينة بحرف ع  ",
"دولة واسم بحرف ب  "]
        

msl = [
"ضربني وبكى سبقني واشتكى",
"البحر يحب الزيادة",
"↢ أكمل المثل ↢ { اضحك للدنيا ...؟ }",
"ضربني وبكى سبقني واشتكى",
"البحر يحب الزيادة",
"عشمني بالحلق خرمت انا وداني",
"ملقوش العيش ياكلوه جابو لهم عبد يلطشوه",
"ضرب الحبيب زي اكل الزبيب",
"اللي يحبه ربه يحبب فيه خلقه",
"عاكس القطة تخربشك",
"⌔︙اسرع واحد يكمل المثل ~ {مع من قلةشدو على الچلاب سروج يا}",
"من عاشر القوم اربعين يوما ياصار منهم ياصارو منه",
"كثرة المتاعب تفرق الاحباب",
"ضرب الحبيب زي اكل الزبيب",
"اجري جري الوحوش غير رزقك لن تحوش",
"↢ أكمل المثل ↢ { الخبر اللي النهاردة بفلوس ...؟ }",
"كثرة المتاعب تفرق الاحباب",
"تروح فين الشمس من على قفا الفلاح",
"سكتنا له دخل بحماره",
"يعمل من الحبة قبة",
"لاقيني ولا تغديني",
"عصفور في اليد ولا عشرة على الشجرة",
"ان دبلت الوردة ريحتها فيها",
"ضربني وبكى سبقني واشتكى",
"↢ أكمل المثل ↢ { اذا فات الفوت ماينفع ...؟ }",
"جحر ديب يساع مية حبيب",
"⌔︙اسرع واحد يكمل المثل ~ {بالحصاد}",
"عاكس القطة تخربشك",
"خالف تُعرف",
"↢ أكمل المثل ↢ { اذا فات الفوت ماينفع ...؟ }",
"أعمى ويقول شفت بعيني",
"امشي عدل يحتار عدوك فيك",
"↢ أكمل المثل ↢ { مصائب قوم عند قوم ...؟ }*",
"جحر ديب يساع مية حبيب",
"علمناهم الشحاتة سبقونا ع الابواب",
"اللي يكرهه ربنا يسلط عليه لسانه",
"خالف تُعرف",
"↢ أكمل المثل ↢ { تحت السواهي ...؟ }",
"↢ أكمل المثل ↢ { الوقت كالسيف ان لم تقطعه ...؟ }",
"البقرة لما تقع تكتر سكاكينها",
"↢ أكمل المثل ↢ { الخبر اللي النهاردة بفلوس ...؟ }*",
"↢ أكمل المثل ↢ { الخبر اللي النهاردة بفلوس ...؟ }*",
"⌔︙اسرع واحد يكمل المثل ~ {امشيولا تعبر نهر}",
"↢ أكمل المثل ↢ { رب أخ لي لم تلده أمي ينفي الأذى عني ويجلو ..؟ }",
"البيت بيت ابونا ويجو الغرب يطردونا",
"↢ أكمل المثل ↢ { تحت السواهي ...؟ }",
"↢ أكمل المثل ↢ { من عاشر حكيمًا مات ...؟ }",
"اصرف مافي الجيب يأتيك مافي الغيب",
"كل تأخيرة وفيها خيرة",
"↢ أكمل المثل ↢ { إن المعارف في أهل النهى ...؟ }",
"اللي يحبه ربه يحبب فيه خلقه",
"↢ أكمل المثل ↢ { مصائب قوم عند قوم ...؟ }*",
"من جاور الحداد انكوى بناره",
"كثرة المتاعب تفرق الاحباب",
"حرص ولا تخون*",
"الخسارة تعلم الشطارة",
"↢ أكمل المثل ↢ { إن المعارف في أهل النهى ...؟ }",
"جت الحزينة تفرح مالقتلهاش مطرح",
"↢ أكمل المثل ↢ { كرامة العبد من كرامة ...؟ }",
"↢ أكمل المثل ↢ { كرامة العبد من كرامة ...؟ }",
"ضرب الحبيب زي اكل الزبيب",
"اللي يربط في رقبته حبل الف من يسحبه",
"↢ أكمل المثل ↢ { إن المعارف في أهل النهى ...؟ }",
"كثرة المتاعب تفرق الاحباب",
"⌔︙اسرع واحد يكمل المثل ~ {ينطيللماعده سنون}",
"العبد في التفكير والرب في التدبير",
"امشي عدل يحتار عدوك فيك",
"↢ أكمل المثل ↢ { من دق الباب سمع ...؟ }",
"اللي ميشوفش من الغربال يبقا اعمى",
"الرجل تدب مطرح ماتحب",
"اتصالحت المقشة مع البلاعة والاتنين بقو جماعة",
"البقرة لما تقع تكتر سكاكينها",
"ضربني وبكى سبقني واشتكى",
"↢ أكمل المثل ↢ { الخبر اللي النهاردة بفلوس ...؟ }*",
"↢ أكمل المثل ↢ { إذا ضربت فأوجع فإن الملامة ...؟ }",
"قل له في وشه ولا تغشه",
"اصرف مافي الجيب يأتيك مافي الغيب",
"العبد في التفكير والرب في التدبير",
"يعمل من الحبة قبة",
"اللي بيته من قزاز ميحدفش الناس بالطوب",
"اللي يحبه ربه يحبب فيه خلقه",
"متخافش من الهبلة خاف من خلفتها",
"عاكس القطة تخربشك",
"متخافش من الهبلة خاف من خلفتها",
"جحر ديب يساع مية حبيب",
"⌔︙اسرع واحد يكمل المثل ~ {يامن تعب يامنيا من على الحاضر لكة}",
"طول البال يعد الجبال",
"اصرف مافي الجيب يأتيك مافي الغيب",
"⌔︙اسرع واحد يكمل المثل ~ {يامن تعب يامنيا من على الحاضر لكة}",
"مش كل مرة تسلم الجرة",
"اتصالحت المقشة مع البلاعة والاتنين بقو جماعة",
"ادي العيش لخبازه ولو اكل نصه",
"↢ أكمل المثل ↢ { الوقت كالسيف ان لم تقطعه ...؟ }",
"↢ أكمل المثل ↢ { كرامة العبد من كرامة ...؟ }",
"طول البال يعد الجبال",
"كل واحد ينام على الجنب اللي يريحه",
"ملقوش العيش ياكلوه جابو لهم عبد يلطشوه",
"↢ أكمل المثل ↢ { كرامة العبد من كرامة ...؟ }",
"عشمني بالحلق خرمت انا وداني",
"اجري جري الوحوش غير رزقك لن تحوش",
"ايد لوحدها متسقفش",
"الدنيا مرايه وريها توريك",
"⌔︙اسرع واحد يكمل المثل ~ {يامن تعب يامنيا من على الحاضر لكة}",
"ياما جاب الغراب لامه",
"اتقل عالرز يستوي",
"البقرة لما تقع تكتر سكاكينها",
"↢ أكمل المثل ↢ { اذا ماطاعك الزمن ...؟ }",
"↢ أكمل المثل ↢ { اذا كبر إبنك ...؟ }",
"لاقيني ولا تغديني",
"↢ أكمل المثل ↢ { العين بصيره واليد ...؟ }",
"↢ أكمل المثل ↢ { اذا ماطاعك الزمن ...؟ }",
"ضرب الحبيب زي اكل الزبيب",
"↢ أكمل المثل ↢ { اذا فات الفوت ماينفع ...؟ }",
"ضربني وبكى سبقني واشتكى",
"⌔︙اسرع واحد يكمل المثل ~ {قرد}",
"اتصالحت المقشة مع البلاعة والاتنين بقو جماعة",
"ان كنتم نسيتو اللي جرى هاتو الدفاتر تنقرا",
"↢ أكمل المثل ↢ { اضحك للدنيا ...؟ }",
"من عاشر القوم اربعين يوما ياصار منهم ياصارو منه",
"خنفسة شافت ولادها عالحيط قالت دا لولي وملضوم في خيط",
"طول البال يعد الجبال",
"البقرة لما تقع تكتر سكاكينها",
"⌔︙اسرع واحد يكمل المثل ~ {ينطيللماعده سنون}",
"البقرة لما تقع تكتر سكاكينها",
"↢ أكمل المثل ↢ { الخبر اللي النهاردة بفلوس ...؟ }", 
"↢ أكمل المثل ↢ { الوقت كالسيف ان لم تقطعه ...؟ }",
"العبد في التفكير والرب في التدبير",
"اللي بيته من قزاز ميحدفش الناس بالطوب",
"ان كنتم نسيتو اللي جرى هاتو الدفاتر تنقرا",
"يقتل القتيل ويمشي في جنازته",
"من عاشر القوم اربعين يوما ياصار منهم ياصارو منه",
"مش كل مرة تسلم الجرة",
"خنفسة شافت ولادها عالحيط قالت دا لولي وملضوم في خيط",
"من غربل الناس نخلوه",
"يقتل القتيل ويمشي في جنازته",
"من جاور الحداد انكوى بناره",
"البقرة لما تقع تكتر سكاكينها",
"↢ أكمل المثل ↢ { إذا ضربت فأوجع فإن الملامة ...؟ }",
"جحر ديب يساع مية حبيب",
"امشي عدل يحتار عدوك فيك",
"كل اللي يعجبك والبس اللي يعجب الناس",
"اللي يكرهه ربنا يسلط عليه لسانه",
"البحر يحب الزيادة",
"عاكس القطة تخربشك",
"لاقيني ولا تغديني",
"اللي ميشوفش من الغربال يبقا اعمى",
"كل واحد ينام على الجنب اللي يريحه",
"ايش ياخد الريح من البلاط",
"ادي العيش لخبازه ولو اكل نصه",
"ملقوش العيش ياكلوه جابو لهم عبد يلطشوه",
"↢ أكمل المثل ↢ { مصائب قوم عند قوم ...؟ }*",
"اللي يحبه ربه يحبب فيه خلقه",
"↢ أكمل المثل ↢ { القرد بعين امه ...؟ }",
"↢ أكمل المثل ↢ { دق الحديد وهو ...؟ }",
"قد النملة ويعمل عملة*",
"تروح فين الشمس من على قفا الفلاح",
"اسد عليا وفي الحروب نعامة",
"⌔︙اسرع واحد يكمل المثل ~ {قرد}",
"كل تأخيرة وفيها خيرة",
"↢ أكمل المثل ↢ { كرامة العبد من كرامة ...؟ }",
"جحر ديب يساع مية حبيب",
"↢ أكمل المثل ↢ { كرامة العبد من كرامة ...؟ }",
"↢ أكمل المثل ↢ { تحت السواهي ...؟ }",
"↢ أكمل المثل ↢ { اذا فات الفوت ماينفع ...؟ }",
"البقرة لما تقع تكتر سكاكينها",
"اللي يحبه ربه يحبب فيه خلقه",
"↢ أكمل المثل ↢ { رب أخ لي لم تلده أمي ينفي الأذى عني ويجلو ..؟ }"
            ]


@app.on_message(filters.command(["مثل","امثله","امثلة","• امثله •"], ""), group=151245)
async def amsla(client, message):
    bot_username = client.me.username
    a = random.choice(msl)
    await message.reply(f"[{a}]")


thdhbxt = [
"هل تخربني اسم والدتك ما هو.",
"ليك اسم شهره بتحبو ؟",
"ممكن تعمل اي في حياتك",                        
"انت راضي عن حياتك",            
"اسم حببتك الاوله ايه",           
"ما هو هدفك في الحياه",
"كم مجموعك الدراسي",                      
"ما هو الاكل المفضل لك",            
"هل تحب سماع القران الكريم",           
"هل تامن بالحب",
"ماهو اخطر سر اليك",                    
"هل تامن بالارتباط السوشيال",                       
"متي ستتزوج",                        
"هل تحب الفتيات ام الصبيان",                        
"ماهو قولك عندما تره ما تحب",          
"مانوع هاتفك الجوال",            
"ماذا تفعل في الشتاء",                        
"هل تحب والديك ام خوتك",                       
"هل لك اسم شهره",                        
"سبق و فعلت شي ندمان علي فعله",           
"ما هو هدفك في الوقت الحالي",                        
"ما اسم فلمك المفضل",                        
"هل تحب الصراحه ام الكذب",                        
"• أوصف نفسك بكلمة؟",                        
"ممكن تقدم نصيحه لاحدهم بعنوان متغلطش غلطتي",           
"تاريخ ميلادك ايه?",                        
"مرتبط ولا سنجل ؟",          
"انت بخير حاليا ؟",           
"اسمك ايه",                        
"منين داهيه",                        
"عندك صحاب بنات",                        
"عندك صحاب ولاد",                       
"لونك المفضل",                       
"جربت حاجه نجحت واي هي ؟",                        
"رايك في البار",                        
"مين اكتر حد بتحبه هنا",                      
"هات رقمك",                        
"بتحب المغامره",              
"احسن حاجه حصلتلك الفتره دي",            
"بتصلي",                        
"كم فرد في الاسلام",                       
"ممكن تقدم نصيحه لاحدهم بعنوان متغلطش غلطتي",                        
"كم ركعه في صلاه العصر",                      
"ما هيا اليلله التي خير من الف شهر",                        
"سرقت قبل كدا",            
"هل تحب الموسيقى",           
"هل تحب مصر",            
"لو الحمه غلت تاكل ايه",           
"ايه رايك فيا كابوت موز",            
"بتحب مين من الفنانين",                        
"امك حلوه",                        
"عندك كم اخ",                        
"تقدر تنصح غيرك",                       
"عاوز تعمل نصيبه امتي",                        
"لابس ايه دلوقتي",                        
"لابسه ايه دلوقتي",                        
"حد باسك قبل كدا",                        
"بوست حد قبل كدا",                        
"بتحب الفلوس",                        
"بتحب الكشري",                        
"نفسك تسافر فيه",                        
"عالطلاق انت كحيااان",                        
"بتعرف ترقص",                       
"بتعرف تغني",                        
"بتحب المدرسه",                        
"ارتبط من المدرسه قبل كدا",                        
"اكتر اتنين بتحب تخرج معاهم",                        
"بتحب الفصح",                     
"بتحب المناسبات",                        
"بتحب الفول",                        
"عاوز تخرج فين",                        
"جربت تموت من الجوع قبل كدا",                        
"بتحب تربي القطط",                        
"مامتك عايشه",                        
"ايه رايك في تليجرام",                        
"ايه رايك في بت اللي فكول دي",                        
"ايه رايك في اسعار في البلد",                       
"ناوي تغير فونك امتي",                       
"تعرف تشتم حد بتحبو",                        
"بتحب الصعيد",                        
"بتحب اسكندريه",                       
"متابع ايه في مسلسلات التركي",                        
"عندك واتساب",                        
"ايه رايك في الشتاء",                       
"ايه رايك في الصيف",                       
"ايه رايك في الخريف",                       
"كم فصل في سنه",                        
"قاعد فين دلوقتي",                        
"شربت حشيش قبل كدا",                       
"بتشرب سجاير",                        
"بتشربي سجاير",                        
"عيط علي حاجه قبل كدا",           
"بتنام امتي",                        
"شغال ايه",                        
"شغاله ايه",                        
"بتحب شغالك",                        
"نفسك تبقي غني",                        
"بتعرف تخبي مشعارك",            
"لون عيونك ايه",            
"لون شعرك ايه",
"حبيت كام مره 💏",             
"اتعاكست كام مره☹️☹️",                
"خونت كام مره 😈",                
"موقف محرج حصلك😳",                
"اكتر شخص حبيته وكسرك💔",                
"شايف نفسك فين  بعد 5 سنين🤑",                
"لو بقيت بنت ليوم اول حاجه هتعملها ايه والعكس لو بقيتي ولد ليوم اول حاجه هتعمليها ايه🤐🤐",                
"اغرب موقف حصلك🤨",                
"اقرب انسان لقلبك 💑",                
"قولي اغلي 5 اشخاص في حياتك 👨‍👩‍👦‍👦",                
"اوصف نفسك في كلمتين👼",                
"لو ليك 3 امنيات هيبقوا ايه 🧚‍♂️🧚‍♀️",                
"اكتر شخص بتحبه هنا مين😍",                
"اوصف صاحب ليك في 3 كلمات😌",                
"عاكست قبل كده وكان مين😘",                
"اتخانت قبل كده ؟🤣",                
"لو اتجبرت علي جواز صالونات هتوافق 👰🤵",                
"لو هترتبط بحد في الروم هيبقي مين ??",                
"اهلك بيدلعوك بيقولولك ايه 😁😁",               
"صوتك حلو؟",                
"لقيت الناس اللي بوشين؟",                
"شيء وكنت تحقق اللسان؟",                
"أنا شخص ضعيف عندما؟",                
"هل ترغب في إظهار حبك ومرفق لشخص أو رؤية هذا الضعف؟",
"هل الكذب يكون ضروري وقتا ما؟",                
"أتشعر بالوحدة على الرغم انه يحاط بك الكثير من البشر؟",                
"كيفية الكشف عن من يكمن عليك؟",               
"إذا حاول شخص ما أن يكرهه أن يقترب منك ويهتم بك تعطيه فرصة؟",                
"أشجع حاجه حلوه ف حياتك؟",                
"طريقة جيدة يقنع حتى لو كانت الفكرة خاطئة"                 
"كيف تتصرف مع من يسيئون فهمك ويأخذ على ذهنه ثم ينتظر أن يرفض؟",                
"التغيير العادي عندما يكون الشخص الذي يحبه؟",               
"المواقف الصعبة تضعف لك ولا ترفع؟",                
"نظرة و يفسد الصداقة؟",                
"‏‏لو حد قالك كلام سئ في الغالب اي رد فعلك؟",                
"شخص معاك بالحلوه والمُره؟",                
"‏هل تحب إظهار حبك وتعلقك بالشخص أم ترى ذلك ضعف؟",                
"تاخد بكلام اللي ينصحك وماتعملش اللي انت عاوزة؟",               
"اي تتمني الناس تعرفه عليك؟",                
"ابيع المجرة عشان؟",                
"أحيانا بحس ان الناس ، كمل؟",                
"صدفة العمر الحلوة هي اني؟",             
"الكُره العظيم دايم يجي بعد حُب قوي "
"صفة تحبها في نفسك؟",               
"‏الفقر فقر العقول ليس الجيوب "                
"تصلي صلواتك الخمس كلها؟",                
"‏تجامل أحد على راحتك؟",                
"اشجع شيء عملته ف حياتك؟",                
"ناوي تعمل اي النهارده؟",                
"اي بيكون شعورك لما بتشوف المطر؟",
"غيرتك هاديه ومابتعملش مشاكل؟",
"اي اكتر حاجه ندمت عليها؟",
"اي الدول اللي تتمنى تزورها؟",
"اخره مره بكيت امتي؟",
"تقييم حظك ؟ من عشره؟",
"هل تعتقد ان حظك سيئ؟",
"شـخــص تتمنــي الإنتقــام منـــه؟",
"كلمة تود سماعها كل يوم؟",
"هل تُتقن عملك أم تشعر بالممل؟",
"هل قمت بانتحال أحد الشخصيات لتكذب على من حولك؟",
"متى آخر مرة قمت بعمل مُشكلة كبيرة وتسببت في خسائر؟",
"ما هو اسوأ خبر سمعته بحياتك؟",                
"‏ هل جرحت شخص تحبه من قبل ؟",               
"ما هي العادة التي تُحب أن تبتعد عنها؟",
"‏هل تحب عائلتك ام تكرههم؟",
"‏من هو الشخص الذي يأتي في قلبك بعد الله – سبحانه وتعالى- ورسوله الكريم – صلى الله عليه وسلم؟",
"‏هل خجلت من نفسك من قبل؟",                
"‏ما هو ا الحلم الذي لم تستطيع ان تحققه؟",                
"‏ما هو الشخص الذي تحلم به كل ليلة؟",              
"‏هل تعرضت إلى موقف مُحرج جعلك تكره صاحبهُ؟",
"‏هل قمت بالبكاء أمام من تُحب؟",              
"‏ماذا تختار حبيبك أم صديقك؟",               
"‏ هل حياتك سعيدة أم حزينة؟",                
"ما هي أجمل سنة عشتها بحياتك؟",                
"‏ما هو عمرك الحقيقي؟",                
"ما هي أمنياتك المُستقبلية؟"
        ]
       
@app.on_message(filters.command(["اسال","سوال","• اساله •"], ""), group=159154)
async def c5455utt(client, message):
    a = random.choice(thdhbxt)
    await message.reply(f"[{a}]")

AQAAB_LIST = [
    "اشرب كباية ميه فيها ملح 😂",
    "ابعت فويس تقول فيه (انا فاشل 😂)",
    "غني بصوتك دلوقتي وسجلها 😂",
    "ابعت سكرين آخر محادثة عندك 😹",
    "قول سر محدش يعرفه 🤫",
    "اتصل بصاحبك وقوله انا حزين 😢",
    "غير صورتك لصورة أي كائن غريب 😂",
    "قول نكتة بايخة فالكول 😹",
    "اكتب في الجروب (انا خسرت التحدي 😭)",
    "ابعت صورتك وانت عامل وش مضحك 🤡",
    "قول اسم حد بتحبه في الجروب ❤️",
    "ابعت رقمك الحقيقي 😂",
    "اعترف بحبك لأول شخص ترد عليه 😅",
    "قول أكتر موقف محرج حصل لك 😳",
    "اعمل منشن لحد وقوله بحبك 😂",
    "قول بصوت عالي (انا مجنون 🤪)",
    "غني أغنية لحمو بيكا 🎤",
    "قول جملة باللهجة الصعيدية 😂",
    "صور نفسك وانت بتضحك غصب 😂",
    "ابعت ميم بيعبر عن حالك دلوقتي 😹",
]


@app.on_message(filters.command(["عقاب", "• عقاب •"], ""), group=1599940)
async def punishment_command(client, message):
    text = random.choice(AQAAB_LIST)
    await message.reply(f"[{text}]")



DEEN_INFO = [
    "📖 هل تعلم أن أول آية نزلت هي (اقرأ باسم ربك الذي خلق)؟",
    "📖 هل تعلم أن أطول آية في القرآن هي آية الدين في سورة البقرة؟",
    "📖 هل تعلم أن أقصر سورة في القرآن هي سورة الكوثر؟",
    "📖 هل تعلم أن القرآن نزل في 23 سنة؟",
    "📖 هل تعلم أن أول من جمع القرآن في مصحف واحد هو أبو بكر الصديق رضي الله عنه؟",
    "📖 هل تعلم أن عدد سور القرآن 114 سورة؟",
    "📖 هل تعلم أن سورة يس تُسمى قلب القرآن؟",
    "📖 هل تعلم أن سورة الفاتحة تقرأ في كل ركعة من الصلاة؟",
    "📖 هل تعلم أن سورة الكهف تُنير ما بين الجمعتين لمن قرأها؟",
    "📖 هل تعلم أن سورة الملك تشفع لقارئها حتى يُغفر له؟",
    "📖 هل تعلم أن سورة الإخلاص تعدل ثلث القرآن؟",
    "📖 هل تعلم أن من قرأ آية الكرسي بعد كل صلاة لا يمنعه من دخول الجنة إلا الموت؟",
    "🕊️ هل تعلم أن أول الأنبياء هو سيدنا آدم عليه السلام؟",
    "🕊️ هل تعلم أن خليل الرحمن هو لقب سيدنا إبراهيم عليه السلام؟",
    "🕊️ هل تعلم أن كليم الله هو لقب سيدنا موسى عليه السلام؟",
    "🕊️ هل تعلم أن روح الله هو لقب سيدنا عيسى عليه السلام؟",
    "🕊️ هل تعلم أن سيدنا نوح عليه السلام دعا قومه 950 سنة؟",
    "🕊️ هل تعلم أن نبي الله يوسف عليه السلام كان جميل الوجه حسن الخلق؟",
    "🕊️ هل تعلم أن سيدنا محمد ﷺ هو آخر الأنبياء؟",
    "🕊️ هل تعلم أن عدد الأنبياء المذكورين في القرآن 25 نبيًا؟",
    "🕌 هل تعلم أن أول من بنى الكعبة هو سيدنا إبراهيم عليه السلام؟",
    "🕌 هل تعلم أن أول مسجد بُني في الإسلام هو مسجد قباء؟",
    "🕌 هل تعلم أن عدد الصلوات المفروضة خمس صلوات في اليوم؟",
    "🕌 هل تعلم أن الزكاة أحد أركان الإسلام الخمسة؟",
    "🕌 هل تعلم أن الصيام فُرض في السنة الثانية للهجرة؟",
    "🕌 هل تعلم أن الحج ركن من أركان الإسلام؟",
    "🕌 هل تعلم أن الصدقة تطفئ غضب الرب؟",
    "🕌 هل تعلم أن قيام الليل شرف المؤمن؟",
    "🕌 هل تعلم أن صلاة الجماعة تفضل صلاة الفرد بـ27 درجة؟",
    "💖 هل تعلم أن تبسُّمك في وجه أخيك صدقة؟",
    "💖 هل تعلم أن حسن الخلق أثقل شيء في الميزان؟",
    "💖 هل تعلم أن رحمة الله أوسع من كل ذنب؟",
    "💖 هل تعلم أن الذكر حياة للقلوب؟",
    "💖 هل تعلم أن الصبر نصف الإيمان؟",
    "💖 هل تعلم أن الإحسان هو أن تعبد الله كأنك تراه؟",
    "💖 هل تعلم أن من تواضع لله رفعه؟",
    "💖 هل تعلم أن الصدق يهدي إلى البر؟",
    "💖 هل تعلم أن الحسد يأكل الحسنات كما تأكل النار الحطب؟",
    "💖 هل تعلم أن الغيبة أشد من الزنا؟",
    "💖 هل تعلم أن الكذب من صفات المنافقين؟",
    "🌟 هل تعلم أن أول من أسلم من الرجال هو أبو بكر الصديق رضي الله عنه؟",
    "🌟 هل تعلم أن أول من أسلم من النساء هي خديجة بنت خويلد رضي الله عنها؟",
    "🌟 هل تعلم أن أول من أسلم من الصبيان هو علي بن أبي طالب رضي الله عنه؟",
    "🌟 هل تعلم أن أول مؤذن في الإسلام هو بلال بن رباح رضي الله عنه؟",
    "🌟 هل تعلم أن من بشرهم النبي ﷺ بالجنة عشرة؟",
    "🌟 هل تعلم أن لقب الفاروق هو لعمر بن الخطاب رضي الله عنه؟",
    "🌟 هل تعلم أن ذو النورين هو لقب عثمان بن عفان رضي الله عنه؟",
    "🌟 هل تعلم أن أسد الله هو لقب حمزة بن عبد المطلب رضي الله عنه؟",
    "🌟 هل تعلم أن النبي ﷺ توفي وعمره 63 سنة؟",
    "☪️ هل تعلم أن الإسلام هو الدين الخاتم؟",
    "☪️ هل تعلم أن الكعبة تقع في مكة المكرمة؟",
    "☪️ هل تعلم أن الأذان شُرع في السنة الأولى للهجرة؟",
    "☪️ هل تعلم أن الدعاء سلاح المؤمن؟",
    "☪️ هل تعلم أن من توضأ فغسل ذنوبه مع الماء؟",
    "☪️ هل تعلم أن يوم الجمعة هو خير يوم طلعت عليه الشمس؟",
    "☪️ هل تعلم أن بر الوالدين من أعظم القربات؟",
    "☪️ هل تعلم أن صلة الرحم تزيد في العمر؟",
    "☪️ هل تعلم أن من صلى الفجر في جماعة فهو في ذمة الله؟",
    "☪️ هل تعلم أن الموت حق على كل نفس؟",
]

@app.on_message(filters.command(["معلومة_دينية", "معلومات دينيه", "دين", "• معلومات دينيه •"], ""), group=597)
async def deen_command(client, message):
    text = random.choice(DEEN_INFO)
    await message.reply(f"{text}")

txjfjvkbkvt = [
" اتحداك تقول سر محدش يعرفو", 
" تحداك تطلع تغني ف الكول،🤡", 
" اتحداك تقفل الكول🤡🌟", 
" اتحداك تقول حاجه محدش يعرفها عن صاحب البار،🤡", 
" اتحداك تقلد صوت حيوان😂♥", 
" اتحداك تتصل بمطعم وتقوله عايز بيبرونة😂♥🤡", 
" اتحداك تخرج من كل الجروبات ال عندك 😂♥️", 
" اتحداك تقول اخر مره اتضربت امتا🤡🤡", 
" اتحداك تحكي شويه عن شخصيتك 🤡🌟", 
" اتحداك تجيب اسكرين من سيرش جوجل بتاعك😂♥", 
" اتحداك تغير صورة البروفايل زي بتاعتي", 
" اتحداك تقولي امك اسمها اي 😹♥️", 
" اتحداك تقطع 10 جنيه دلوقتي😂♥", 
" اتحداك تقفل الكول🤡🌟", 
" اتحداك تقلد صوت حيوان😂♥", 
" اتحداك تبعت اخر سكرين شوت عندك 😹♥", 
" اتحداك تقولي امك اسمها اي 😹♥️", 
" اتحداك تقول لحد دا امك اسمها اي", 
" اتحداك تقول اكتر اكله بتحبها🤡😹", 
" اتحداك تقول اسم البيست فريند❤️😹", 
" اعمل منشن لوحده وقولها هاتي رقمك 😂♥️", 
" اتحداك تمنشن لواحد كلاون 🤡", 
" اتحداك تدخل الكول وتقولهم بصوت عالي انا حامل 😂♥️", 
" اتحداك تجيب سكرين شوت ل شات اكتر حد بتضحك معاه 😂♥️", 
" اتحداك تقول لحد دا امك اسمها اي", 
" اتحداك تغني في ريكورد وتبعتو", 
" اتحداك تقول اخر مره اتضربت امتا🤡🤡", 
" لو راجل قولي انت مرتبط بكام وحده دلوقتي 😂♥️", 
" اتحداك تبعتلي صوره حبيبتك 😂♥️", 
" غنيلي اغنيه ل حمو بيكا 😂♥️", 
" اتحداك تمنشن لحد وتقوله انت حكاك❤️😹", 
" اتحداك تمنشن اطيب واحد هنا🤡??", 
" اتحداك تقول مين الي انت بتكراش عليها هنا ♥️😹", 
" اتحداك تقول اسم حبيبتك", 
" اتحداك تقول اخر رساله جاتلك من مين", 
" اتحداك تبعت رقمك 😂♥️", 
" اتحداك تقول اسم حبيبتك", 
" اتحداك تقفل الكول 😂♥️", 
" اتحداك تقوم تصلي دلوقتي ♥️", 
" اتحداك تمنشن لحد وتقوله انت حكاك❤️😹", 
" اتحداك تقول لحد امك رقاصه", 
" اتحداك تجيب سكرين شوت ل شات اكتر حد بتضحك معاه 😂♥️", 
" اتحداك تمنشن لواحده وتقولها تيجي نتجوز ❤️😹", 
" اتحداك تقول اخر مره اتضربت امتا🤡🤡", 
" اتحداك تجيب اسكرين من سيرش جوجل بتاعك😂♥", 
" اتحداك تقول اسم اغلي صاحب بتحبه❤️😹", 
" اتحداك تمنشن اكتر واحد شايفه م محترم😹🤡", 
" اتحداك تحذف تلي دلوقتي 😂♥️", 
" اتحداك تقول بحبك لخمس منشن😂😉", 
" اتحداك تقفل الكول 😂♥️", 
" اتحداك تغني لحسن شاكوش❤️😹", 
" اتحداك تقول رايك عن السوشيال ميديا 🤡", 
"ا تحداك تتكلم بلهجة مختلفة لمدة دقيق😂♥", 
" اتحداك تعمل منشن لحد وتقول نكته سخيفة😂♥", 
" اتحداك تصور نفسك دلوقتي وتبعتها", 
" اتحداك تقول لاي حد بحبك", 
" اتحداك تنزل واقع وتقابلني 😂❤️", 
" اتحداك تقطع الهاند بتاعتك دلوقتي😂♥", 
" اتحداك تقول اخر رساله جاتلك من مين", 
" اتحداك تفتح كام وتقول كبسو كبسو🤡😹", 
" اتحداك تقوم تصلي دلوقتي ♥️", 
" اتحداك تقول انا م راجل 😹🤡", 
" اتحداك تقول مواصفات فتاة احلامك😹🩶", 
" اتحداك تطلع الكول ترقص عقباوي 😂♥️", 
" اتحداك تمنشن لواحده وتقولها امك حماتي❤️😹", 
" اتحداك تقول للقيصر بحبك 😹♥", 
" اتحداك ترمي نفسك من البلكونة 😂♥", 
" اتحداك تقولي عندك كام اكس ف حياتك 😹♥️", 
" اتحداك تقول ع عاده بتحب تعملها❤️😹", 
" اتحداك تقطع الهاند بتاعتك دلوقتي😂♥", 
" اتحداك تمنشن لواحده وتقولها امك حماتي❤️😹", 
" اتحداك تبعت اسكرين لشات اكتر واحد بتكلمه❤️😹", 
" اتحداك تقول اسم بنت معرفتش تشقطها ♥️😹", 
" اتحداك تقول مين اخر حد بعتلك رساله", 
" اتحداك تمنشن اكتر واحد شايفه م محترم😹🤡", 
" صلي على النبي وتبسم ♥️✨", 
" اتحداك تقول اسم كراش الطفوله ♥️😹", 
" اتحداك تمنشن لحد وتقوله ارقلصي😂♥", 
" اتحداك تمنشن لحد وتقوله ارقلصي😂♥", 
" اتحداك تغني لحسن شاكوش❤️😹", 
" اتحداك تقول اسم كراش الطفوله ♥️😹", 
" اتحداك تقول اسم كراش الطفوله ♥️😹", 
" اتحداك تعمل منشن لحد وتقول نكته سخيفة😂♥", 
" اتحداك تبعت رقم امك😂♥", 
" اتحداك تقلد صوت حيوان😂♥", 
" اتحداك تعمل منشن لواحد وتقولو تعال نرتبط 😂♥️", 
" اتحداك تقول بتعمل اي ف اوقات فراغك🤡😹", 
" اتحداك تقول موقف حصلك ومش قادر تنساه ♥️😹", 
" اتحداك تحط البايو بحبك الى مغلبنى 10 دقايق ??", 
" اتحداك تسال صحبك رأيه ف شخصيتك وتصرفاتك🤡🌟",
        ]
@app.on_message(filters.command(["• تحدي •"], ""), group=5998)
async def caes253ar(client, message):
    a = random.choice(txjfjvkbkvt)
    await message.reply(f"[{a}]")    



cpaesr2 = {}              
upsrs2 = {}        

patos = [
    {"name": "ماليزيا", "photo": "https://envs.sh/wfz.jpg"},
    {"name": "الاردن", "photo": "https://envs.sh/wfl.jpg"},
    {"name": "الفاتيكان", "photo": "https://envs.sh/wfJ.jpg"},
    {"name": "الصين", "photo": "https://envs.sh/wfs.jpg"},
    {"name": "النيجر", "photo": "https://envs.sh/wf9.jpg"},
    {"name": "مصر", "photo": "https://envs.sh/wfN.jpg"},
    {"name": "سويسرا", "photo": "https://envs.sh/wfM.jpg"},
    {"name": "جزر الباهاما", "photo": "https://envs.sh/wfX.jpg"},
    {"name": "تشاد", "photo": "https://envs.sh/wf6.jpg"},
    {"name": "استونيا", "photo": "https://envs.sh/wfx.jpg"},
    {"name": "ليتوانيا", "photo": "https://envs.sh/waD.jpg"},
    {"name": "انجلترا", "photo": "https://envs.sh/waE.jpg"},
    {"name": "البرازيل", "photo": "https://envs.sh/wah.jpg"},
    {"name": "الارجنتين", "photo": "https://envs.sh/wau.jpg"},
    {"name": "تونس", "photo": "https://envs.sh/wab.jpg"},
    {"name": "ليبيريا", "photo": "https://envs.sh/waP.jpg"},
    {"name": "مالي", "photo": "https://envs.sh/waw.jpg"},
    {"name": "الكونغو", "photo": "https://envs.sh/wa0.jpg"},
    {"name": "العراق", "photo": "https://envs.sh/waS.jpg"},
    {"name": "ارمينيا", "photo": "https://envs.sh/waI.jpg"},
    {"name": "اسبانيا", "photo": "https://envs.sh/waA.jpg"},
    {"name": "السنغال", "photo": "https://envs.sh/waj.jpg"},
    {"name": "البرتغال", "photo": "https://envs.sh/wac.jpg"},
    {"name": "ليتوانيا", "photo": "https://envs.sh/waD.jpg"},
    {"name": "لوكسمبورغ", "photo": "https://envs.sh/waZ.jpg"},
    {"name": "البوسنه", "photo": "https://envs.sh/waL.jpg"},
    {"name": "فلسطين", "photo": "https://envs.sh/wa5.jpg"},
    {"name": "كينيا", "photo": "https://envs.sh/waK.jpg"},
    {"name": "سان مارينو", "photo": "https://envs.sh/waz.jpg"},
    {"name": "الفلبين", "photo": "https://envs.sh/wa-.jpg"},
    {"name": "المكسيك", "photo": "https://envs.sh/wOE.jpg"},
    {"name": "لاوس", "photo": "https://envs.sh/wOQ.jpg"},
    {"name": "باكستان", "photo": "https://envs.sh/wOh.jpg"},
    {"name": "الجبل الاسود", "photo": "https://envs.sh/wO2.jpg"},
    {"name": "موزمبيق", "photo": "https://envs.sh/wOi.jpg"},
    {"name": "روسيا", "photo": "https://envs.sh/wOw.jpg"},
    {"name": "افغانستان", "photo": "https://envs.sh/wap.jpg"},
    {"name": "البرتغال", "photo": "https://envs.sh/wac.jpg"},
    {"name": "اندونيسيا", "photo": "https://envs.sh/wO0.jpg"},
    {"name": "الرأس الاخضر", "photo": "https://envs.sh/wOS.jpg"},
    {"name": "هولندا", "photo": "https://envs.sh/wOI.jpg"},
    {"name": "اندونسيا", "photo": "https://envs.sh/wO0.jpg"},
    {"name": "فنلندا", "photo": "https://envs.sh/wmu.jpg"},
    {"name": "الكونغو الديموقراطية", "photo": "https://envs.sh/wmt.jpg"},
    {"name": "النمسا", "photo": "https://envs.sh/wmP.jpg"},
    {"name": "ايطاليا", "photo": "https://envs.sh/wmq.jpg"},
    {"name": "لوكسمبورغ", "photo": "https://envs.sh/waZ.jpg"},
    {"name": "السعوديه", "photo": "https://envs.sh/wmS.jpg"},
    {"name": "كولومبيا", "photo": "https://envs.sh/wmW.jpg"},
    {"name": "نيجريا", "photo": "https://envs.sh/wmB.jpg"},
    {"name": "نيبال", "photo": "https://envs.sh/wmI.jpg"},
    {"name": "الاردن", "photo": "https://envs.sh/wfl.jpg"},
    {"name": "السويد", "photo": "https://envs.sh/wmA.jpg"},
    {"name": "ليبيريا", "photo": "https://envs.sh/waP.jpg"},
    {"name": "انغولا", "photo": "https://envs.sh/wmc.jpg"},
    {"name": "جيبوتي", "photo": "https://envs.sh/wmZ.jpg"},
    {"name": "المجر", "photo": "https://envs.sh/wfv.jpg"},
    {"name": "سوريا", "photo": "https://envs.sh/wmL.jpg"},
    {"name": "ايرلندا", "photo": "https://envs.sh/wm5.jpg"},
    {"name": "كازاخستان", "photo": "https://envs.sh/wmz.jpg"},
    {"name": "بنين", "photo": "https://envs.sh/wan.jpg"},
    {"name": "بنغلاديش", "photo": "https://envs.sh/wOt.jpg"},
    {"name": "قبرص", "photo": "https://envs.sh/wmk.jpg"},
    {"name": "تنزانيا", "photo": "https://envs.sh/wm8.jpg"},
    {"name": "افريقيا الوسطى", "photo": "https://envs.sh/wm7.jpg"},
    {"name": "مقدونيا", "photo": "https://envs.sh/PgC.jpg"},
    {"name": "موريتانيا", "photo": "https://envs.sh/wmr.jpg"},
    {"name": "غنيا الاستوائية", "photo": "https://envs.sh/wms.jpg"},
    {"name": "فرنسا", "photo": "https://envs.sh/wMF.jpg"},
    {"name": "اليابان", "photo": "https://envs.sh/wMt.jpg"},
    {"name": "فيتنام", "photo": "https://envs.sh/wMi.jpg"},
    {"name": "مالطا", "photo": "https://envs.sh/wMP.jpg"},
    {"name": "تايوان", "photo": "https://envs.sh/wM0.jpg"},
    {"name": "بوروندي", "photo": "https://envs.sh/wMB.jpg"},
    {"name": "مالاوي", "photo": "https://envs.sh/wMT.jpg"},
    {"name": "اثيوبيا", "photo": "https://envs.sh/wMp.jpg"},
    {"name": "لبنان", "photo": "https://envs.sh/wM_.jpg"},
    {"name": "البانيا", "photo": "https://envs.sh/wMj.jpg"},
    {"name": "تايلاند", "photo": "https://envs.sh/wMc.jpg"},
    {"name": "جنوب افريقيا", "photo": "https://envs.sh/wMZ.jpg"},
    {"name": "طاجيكستان", "photo": "https://envs.sh/wfk.jpg"},
    {"name": "تونس", "photo": "https://envs.sh/wab.jpg"},
    {"name": "استراليا", "photo": "https://envs.sh/wMK.jpg"},
    {"name": "السودان", "photo": "https://envs.sh/wM3.jpg"},
    {"name": "غانا", "photo": "https://envs.sh/wMC.jpg"},
    {"name": "الفاتيكان", "photo": "https://envs.sh/wfJ.jpg"},
    {"name": "قطر", "photo": "https://envs.sh/wM4.jpg"},
    {"name": "الجزائر", "photo": "https://envs.sh/wMU.jpg"},
    {"name": "جزر القمر", "photo": "https://envs.sh/wMk.jpg"},
    {"name": "البوسنه", "photo": "https://envs.sh/waL.jpg"},
    {"name": "الدنمارك", "photo": "https://envs.sh/wfm.jpg"},
    {"name": "صربيا", "photo": "https://envs.sh/wM8.jpg"},
    {"name": "البحرين", "photo": "https://envs.sh/wOu.jpg"},
    {"name": "سنغافورة", "photo": "https://envs.sh/wMo.jpg"},
    {"name": "ايران", "photo": "https://envs.sh/wMr.jpg"},
    {"name": "جيبوتي", "photo": "https://envs.sh/wmZ.jpg"},
    {"name": "أذربيجاني", "photo": "https://envs.sh/wMN.jpg"},
    {"name": "الارجنتين", "photo": "https://envs.sh/wau.jpg"},
    {"name": "اوغندا", "photo": "https://envs.sh/wfo.jpg"},
    {"name": "الارجنتين", "photo": "https://envs.sh/wmB.jpg"},
    {"name": "بلجيكا", "photo": "https://envs.sh/wMa.jpg"},
    {"name": "ايسلندا", "photo": "https://envs.sh/wMO.jpg"},
    {"name": "تشاد", "photo": "https://envs.sh/wf6.jpg"},
    {"name": "اريتريا", "photo": "https://envs.sh/wMy.jpg"},
    {"name": "سيشل", "photo": "https://envs.sh/wMx.jpg"},
    {"name": "لاوس", "photo": "https://envs.sh/wOQ.jpg"},
    {"name": "الامارات", "photo": "https://envs.sh/wXD.jpg"},
    {"name": "النرويج", "photo": "https://envs.sh/wXE.jpg"},
    {"name": "زامبيا", "photo": "https://envs.sh/wXh.jpg"},
    {"name": "ماليزيا", "photo": "https://envs.sh/wfz.jpg"},
    {"name": "المانيا", "photo": "https://envs.sh/wXd.jpg"},
    {"name": "السنغال", "photo": "https://envs.sh/waj.jpg"},
    {"name": "اوكرانيا", "photo": "https://envs.sh/wXu.jpg"},
    {"name": "الصومال", "photo": "https://envs.sh/wXt.jpg"},
    {"name": "بوركينافاسو", "photo": "https://envs.sh/wXb.jpg"},
    {"name": "ليتوانيا", "photo": "https://envs.sh/waD.jpg"},
    {"name": "سلوفينيا", "photo": "https://envs.sh/wVY.jpg"},
    {"name": "ليبيا", "photo": "https://envs.sh/wVJ.jpg"},
    {"name": "جزر المالديف", "photo": "https://envs.sh/wVo.jpg"},
    {"name": "كندا", "photo": "https://envs.sh/wVs.jpg"},
    {"name": "روسيا", "photo": "https://envs.sh/wOw.jpg"},
    {"name": "اليونان", "photo": "https://envs.sh/wVH.jpg"}
]

@app.on_message(filters.command(["اعلام", "علم","• اعلام •"], ""), group=5972)
async def aalame(client, message):
    if not message.from_user:
        return
    actor = random.choice(patos)
    bot_username = client.me.username
    user_id = message.from_user.id
    cpaesr2[user_id] = actor['name']
    upsrs2[user_id] = user_id
    await message.reply_photo(photo=actor['photo'], caption="ماهو اسم هذا العلم...؟ ")

@app.on_message(filters.text & filters.group, group=5970)
async def alamy(client, message):
    if not message.from_user:
        return
    bot_username = client.me.username
    user_id = message.from_user.id
    if user_id in upsrs2:
        correct_actor = cpaesr2.get(user_id)
        if correct_actor and message.text.lower() == correct_actor.lower():
            await message.reply_text("احسنت، الإجابة صحيحة ✨♥")
            current_points = db.points.get_data(user_id, 0)
            await db.points.set(user_id, current_points + 1)
            del cpaesr2[user_id]
            del upsrs2[user_id]
        else:
            if correct_actor:
                await message.reply_text(f"خطأ 😔💔 الإجابة هي: \n{correct_actor}")
                del cpaesr2[user_id]
                del upsrs2[user_id]
                
WORDS = [
    "قرآن", "صلاة", "جنة", "نار", "إسلام", "محمد", "مكة", "مدينة", "حج", "زكاة",
    "وضوء", "دعاء", "صبر", "إيمان", "رحمة", "توكل", "صدق", "أمانة", "سجود", "ركوع",
    "قيام", "إحسان", "كعبة", "جمعة", "صوم", "ذكر", "مغفرة", "توبة", "إخلاص", "عبادة",
    "ملائكة", "نبي", "رسول", "سنة", "قراءة", "صدقة", "طهارة", "وضوء", "بركة", "جنة",
    "نفاق", "كفر", "هدى", "حق", "باطل", "تقوى", "قلب", "نور", "ظلم", "عدل"
]

user_word = {}
active_users = {}

def shuffle_word(word):
    letters = list(word)
    random.shuffle(letters)
    return ''.join(letters)

@app.on_message(filters.text & filters.group, group=5973)
async def tafqw_answer(client, message):
    if not message.from_user:
        return
    user_id = message.from_user.id
    if user_id in active_users:
        correct = user_word.get(user_id)
        if message.text.strip() == correct:
            await message.reply_text(f"🎉 أحسنت! الإجابة الصحيحة هي: {correct} ✅")
            del active_users[user_id]
            del user_word[user_id]
        else:
            await message.reply_text("❌ خطأ، حاول مرة أخرى!")

uses1 = {}        
caear1 = {}        

questions = [
    {"photo": "ما هو عدد الكواكب في النظام الشمسي؟", "name": "8"},
    {"photo": "ما هو لون الشمس؟", "name": "أبيض"},
    {"photo": "اسمه من خمسة حروف اذا حذفت اوله بقا ثمان؟", "name": "عثمان"},
    {"photo": "ما الشئ الذي يمتلك أسنان ولا يمكنه العض؟", "name": "المشط"},
    {"photo": "شيء يتجمد إذا تم تسخينه؟", "name": "البيض"},
    {"photo": "يحملك إلى اي مكان اذا حذفت اوله اصبح عظيم الشأن واذا حذفت اخره اصبح غالي الأثمان واذا عكسته تقشعر منه الأبدان؟", "name": "درب"},
    {"photo": "نوع من أنواع الحيوانات يقوم بحك أذنه من خلال أنفه فما هو؟", "name": "الفيل"},
    {"photo": "من هو خال ابن عمتك؟", "name": "ابوك"},
    {"photo": "ما هو الشي الذي يعتبر غير نظيف اذا ابيض لونه؟", "name": "اللسان"},
    {"photo": "ماهو الشيء الذي تراه ولا يراك؟", "name": "الظل"},
    {"photo": "يطير مثل الطيور ولكنه لا يغادر مكانه؟", "name": "العلم"},
    {"photo": "ماهو الشيء الذي لايقطع إلا اذا ادخلت اصابعك في عينيه؟", "name": "المقص"},
    {"photo": "ما هو الشيء الذي يمر خلال الباب ولا يدخل؟", "name": "المفتاح"},
    {"photo": "بيت لا يوجد له أبواب ولا نوافذ فما هو؟", "name": "بيت الشعر"},
    {"photo": "ما هو الطائر الذي يستطيع تكرار كلام الإنسان بالتدريب؟", "name": "الببغاء"},
    {"photo": "اين يوجد البحر الذي بدون ماء؟", "name": "الخريطه"},
    {"photo": "لي رقبة وليس لدي رأس ولي ذراعين وليس لدي يدين ما هذا؟", "name": "القميص"},
    {"photo": "ما الشخص الي يبدو بسيط لكن يحني له الملك رأسه؟", "name": "الحلاق"},
    {"photo": "شيء اذا رايناه لا نركبه واذا ركبناه فلا نره فما هو؟", "name": "النعش"},
    {"photo": "اوله ثالث تفاحة واخر التفاح ثانيه ورابع العمر له ثالث واخر الورد باقيه؟", "name": "احمد"},
    {"photo": "من هو النبي الذي مات ولم يولد؟", "name": "ادم"},
    {"photo": "شيء من الممكن ان يكون له خيال من الامام او الخلف ومن الممكن يكون بداخله؟", "name": "الحفرة"},
    {"photo": "شيء يستطيع التحدث بكل لغات العالم؟", "name": "صدى الصوت"},
    {"photo": "لا يبتل حتى وإن دخل الماء؟", "name": "الضوء"},
    {"photo": "حيوان يمشي ويقف بالرغم من أنه ليس لديه أقدام؟", "name": "الثعبان"},
    {"photo": "نوع من انواع الطيور يتكون من حرفين واذا قلبت الكلمة صارت اسم مهنة؟", "name": "بط"},
    {"photo": "مدينة لا يطحن فيها الدقيق ولا يموت فيها الميت؟", "name": "كل المدن"},
    {"photo": "ما هو الشيء الذي يعبر البحر دون أن يتبلل غير العجل في بطن أمه؟", "name": "الطائره"},
    {"photo": "ماهو الشيء الذي يبكي اذا لففت راسه؟", "name": "الحنفيه"},
    {"photo": "انا لا املك حياة ولكنني اموت فما اكون؟", "name": "البطاريه"},
    {"photo": "ما هو الشيء الذي يطلبه الناس دائمًا وإذا جاء هربوا منه؟", "name": "المطر"},
    {"photo": "فاكهة اسمها على اسم طائر؟", "name": "الكيوي"},
    {"photo": "ما هو الجرح الذي لا ينزف دم في جسم الإنسان؟", "name": "جرح المشاعر"},
    {"photo": "يطلع من بطن امه ويحك ظهر ابوه ويموت فما هو؟", "name": "عود الكبريت"},
    {"photo": "ماهو الشيء الذي تأكل منه مع إنه لا يؤكل؟", "name": "الصحن"},
    {"photo": "ماهو الشيء الذي نرميه بعد العصر؟", "name": "البرتقال"},
    {"photo": "ما الاسم الذي إذا حذفت اوله صار اسمين؟", "name": "ياسمين"},
    {"photo": "ماهو الشيء الذي يقرصك ولا تراه؟", "name": "الجوع"},
    {"photo": "شيء موجود في الليل ثلاث مرات وفي النهار مرة واحدة؟", "name": "حرف اللام"},
    {"photo": "ما هو الطائر الذي يستطيع تكرار كلام الإنسان بالتدريب؟", "name": "حرف اللام"},
    {"photo": "كلما كان هناك المزيد قل ما تراه ما هذا؟", "name": "الضباب"},
    {"photo": "ماهو الشيء الذي يسير ولا يمتلك أقدام؟", "name": "الساعه"},
    {"photo": "يتم أخذها منك قبل أن تأخذها؟", "name": "الصوره"},
    {"photo": "ماهو الشيء الذي يوجد وسط باريس؟", "name": "حرف الراء"},
    {"photo": "هو اليف ولكن اذا صار بالأبيض والاسود صار متوحش فما يكون؟", "name": "الحمار"},
    {"photo": "شيء تسمعه ولكن لا يسمعك تراه ولكن لا يراك؟", "name": "التلفاز"},
    {"photo": "شئ قلبه ابيض ويرتدي قبعة خضراء لكن لونه اسود؟", "name": "الباذنجان"},
    {"photo": "ماهو الشيء الذي له اعين ثلاث بينما له قدم واحدة؟", "name": "اشارة المرور"},
    {"photo": "ما هو الحيوان الأبكم الذي لا يتكلم ولا نسمع له صوت؟", "name": "الزرافه"},
    {"photo": "شيء اذا لمسته يصرخ؟", "name": "الجرس"},
    {"photo": "انا املك كل المعلومات التي تعرفها وانا اصغر من قبضة يدك من اكون؟", "name": "العقل"},
    {"photo": "ما هو الشيء الذي درجة حرارته ثابته سواء وضعته في الثلاجه أو على النار؟", "name": "الفلفل"},
    {"photo": "ماهي الفاكهة الصلبة التي يوجد بداخلها حليب؟", "name": "جوز الهند"},
    {"photo": "تاجر من التجار إذا اقتلعنا عينه طار فمن هو؟", "name": "عطار"},
    {"photo": "ماهو الذي خلف الكلب اينما ذهب؟", "name": "ذيله"},
    {"photo": "بلد إسلامي اوله عبادة واخره نقود فما هو؟", "name": "الصومال"},
    {"photo": "ما هي الفاكهة التي تُجفف لتصبح زبيب؟", "name": "العنب"},
    {"photo": "شيء يغلبك دون ان يؤذيك؟", "name": "النوم"},
    {"photo": "ماهو الشيء الذي تشتريه لونه أسود ولكنك لاتستفيد منه إلا بعد أن يصبح لونه أحمر؟", "name": "الفحم"},
    {"photo": "طوله حوالي شبر ويحمل أطول من متر ماهو؟", "name": "الحذاء"},
    {"photo": "صغير الحجم لا تلقى له بال ولكن بوجهه تفتح الأبواب؟", "name": "المفتاح"},
    {"photo": "ماهما الميتتان التي يجوز اكلهما بدون اثم؟", "name": "السمك والجراد"},
    {"photo": "سيد وسيدة لديهما ست بنات وكل ابنة لها أخ واحد كم عدد أفراد العائلة؟", "name": "تسعه"},
    {"photo": "إذا كان سعيد على يمين سمير وجابر على يمين سعيد فمن يكون في الوسط؟", "name": "سعيد"},
    {"photo": "احمر وليس احمر اسود وليس اسود وابيض وليس ابيض ماهو؟", "name": "البحر"},
    {"photo": "ان ابتسمت لها ابتسمت لك ماهي؟", "name": "المراه"},
    {"photo": "ما هو أهون موجود و أعز مفقود؟", "name": "الماء"},
    {"photo": "الشيء الذي إذا ذبح بكى عليه الجميع؟", "name": "البصل"},
    {"photo": "من هو الشخص الذي يمشي على الأرض ولكنه يطول النجوم أيضًا؟", "name": "الظابط"},
    {"photo": "إنسان وزوجته لا هو من بني آدم ولا هي من بنات حواء من هما؟", "name": "ادم وحواء"},
    {"photo": "ما هو الشيء الذي يحمل طعامه فوق رأسه فإذا مشى أكل منه وإذا سكن غطى رأسه ونام؟", "name": "قلم الحبر"},
    {"photo": "ما هو الشيء الذي يحيا في أول الشهر ويموت في آخر الشهر؟", "name": "القمر"},
    {"photo": "ما الذي يمكنه أن يملأ الغرفة دون أن يشغل حيزا؟", "name": "النور"},
    {"photo": "طائر إذا قمت بقلب حروف اسمه رأيت عجب؟", "name": "بجع"},
    {"photo": "ينام بالحذاء ولا يخلعه؟", "name": "الحصان"},
    {"photo": "ما هي الكلمة الوحيدة التي تلفظ غلط دائمًا؟", "name": "غلط"},
    {"photo": "لا يبتل حتى وإن دخل الماء؟", "name": "الضوء"},
    {"photo": "اسم حيوان اذا قمت بتغيير اول حرف منه اصبح اهم عضو في جسم الإنسان؟", "name": "قلب"},
    {"photo": "ماهو الشئ الموجود في كل شيء؟", "name": "الاسم"},
    {"photo": "امرأة عقيم هل تنجب ابنتها أطفال؟", "name": "العقيم لا تلد"},
    {"photo": "ما هو الشئ الذي يمكن كسره دون ان نلمسه؟", "name": "الوعد"},
    {"photo": "قلعة خضراء وأرضها حمراء وسكانها لونهم أسود فما هي؟", "name": "البطيخه"},
    {"photo": "ماهو الذي خلف الكلب اينما ذهب؟", "name": "ذيله"},
    {"photo": "ماهي الدولة التي حارب اهلها الذباب والعصافير لخطورتها؟", "name": "الصين"},
    {"photo": "ما هي اسم الفاكهة التي سُميت بإحدى سور القرآن الكريم باسمها؟", "name": "التين"},
    {"photo": "شيء كلما كان موجود كلما قل ماتراه؟", "name": "الظلام"},
    {"photo": "عقرب لا يلدغ ولا يسبب الذعر لأي أحد حتى الأطفال؟", "name": "عقرب الساعه"},
    {"photo": "فاكهة بها حبات اللؤلؤ؟", "name": "الرمان"},
    {"photo": "شيء موجود في الدقيقة مرتين ولا يوجد في الساعة؟", "name": "حرف القاف"},
    {"photo": "مدينة سعودية اسمها على اسم نبات فما هي؟", "name": "عرعر"},
    {"photo": "ماهو الشيء الذي كلما عرضته للشمس ازداد بللا؟", "name": "الثلج"},
    {"photo": "ما هو الشيء الذى كلما خطا خطوه فقد شيئًا من ذيله؟", "name": "ابره الخياطه"},
    {"photo": "ماهو الشيء الذي يتحرك بدون أرجل ويبكي بدون عيون؟", "name": "السحاب"},
    {"photo": "ما هو الشيء الذي بإمكانك تحقيقه دون بذل عناء؟", "name": "الفشل"},
    {"photo": "شيء اذا اطعمناه لا يشبع واذا سقيناه يموت؟", "name": "النار"},
    {"photo": "شيء ليس له بداية ولا نهاية ما هو هذا الشيء؟", "name": "الدائره"},
    {"photo": "طائر يلد ولايبيض فما هو؟", "name": "الخفاش"},
    {"photo": "شيء في السماء وليس في الماء فما هو؟", "name": "حرف السين"},
    {"photo": "شيء تملكه انت ولكن يستخدمه الآخرون اكثر منك؟", "name": "الاسم"},
    {"photo": "جزء من الجنة يعيش معنا في الأرض ما هو؟", "name": "الحجر الاسود"},
    {"photo": "يمتلك بحيرات بلا ماء وأراضي بلا زرع وجبال بلا أحجار؟", "name": "الخريطه"},
    {"photo": "اي كلمة تصبح اقصر اذا اضفت لها حرف؟", "name": "قصر"},
    {"photo": "ما هي درجة القرابة طفل من والده الحقيقي لكن هذا الطفل ليس ابنه؟", "name": "ابنته"},
    {"photo": "ماهو الشجر الذي يسميه الناس قاتل ابيه؟", "name": "الموز"},
    {"photo": "شيء يمكن قياسه لكن لايمكن رؤيته؟", "name": "الوقت"},
    {"photo": "ماهو الشيء الذي ينام ولا يقوم؟", "name": "الرماد"},
    {"photo": "شيء يمشي أمامك ولا تستطيع رؤيته؟", "name": "المستقبل"},
    {"photo": "شهر هجري اذا حذفت وسطه يتحول الي فاكهة؟", "name": "رمضان"}, 
    {"photo": "هو شيء يكون لونه أخضر في الأرض وأسود في الأسواق وأحمر في الأكواب، فما هو؟", "name": "الشاي"},
    {"photo": "يمكنه رفع الأثقال، لكنه لا يستطيع أن يمسك مسمار", "name": "البحر"},
    {"photo": "يقول الحقيقة ويكذب عندما يكون جائعا", "name": "الساعه"} 
]

@app.on_message(filters.command(["لغز", "فزوره","• فزوره •"], ""), group=5974)
async def fazoraa(client, message):
    if not message.from_user:
        return
    actor = random.choice(questions)
    bot_username = client.me.username
    user_id = message.from_user.id
    caear1[user_id] = actor['name']
    uses1[user_id] = user_id
    await message.reply_text(actor['photo'])

@app.on_message(filters.text & filters.group, group=5975)
async def logzee(client, message):
    if not message.from_user:
        return
    bot_username = client.me.username
    user_id = message.from_user.id
    if user_id in uses1:
        correct_actor = caear1.get(user_id)
        if correct_actor and message.text.lower() == correct_actor.lower():
            await message.reply_text("احسنت، الإجابة صحيحة ✨♥")
            current_points = db.points.get_data(user_id, 0)
            await db.points.set(user_id, current_points + 1)
            del caear1[user_id]
            del uses1[user_id]
        else:
            if correct_actor:
                await message.reply_text(f"خطأ 😔💔 الإجابة هي: \n{correct_actor}")
                del caear1[user_id]
                del uses1[user_id]


uss2 = {}        
cear2 = {}        

qustions = [
    {"photo": "🏨🏨🏨🏨🏨🏣🏨🏨🏨🏨🏨🏨🏨🏨🏨🏨🏨🏨🏨🏨🏨🏨🏨", "name": "🏣"},
    {"photo": "❤️❤️❤️❤️❤️❤️❤️❤️❤️♥️❤️❤️❤️❤️❤️❤️", "name": "♥️"},
    {"photo": "↗️↗️↗️↗️↗️↗️↗️↗️↗️⬆️↗️↗️↗️↗️↗️↗️↗️↗️↗️↗️", "name": "⬆️"},
    {"photo": "🍅🍅🍅🍅🍅🍅🍎🍅🍅🍅🍅🍅🍅🍅🍅🍅🍅🍅🍅🍅", "name": "🍎"},
    {"photo": "📫📫📫📫📫📫📫📪📫📫📫📫📫📫📫📫📫📫📫📫", "name": "📪"},
    {"photo": "🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫🇳🇬🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫🇳🇫", "name": "🇳🇬"},
    {"photo": "💗💗💗💗💗💗💗💗💗🩷💗💗💗💗💗💗💗", "name": "🩷"},
    {"photo": "🔂🔂🔂🔂🔂🔂🔂🔁🔂🔂🔂🔂🔂🔂🔂🔂🔂🔂🔂🔂🔂🔂🔂🔂🔂🔂🔂🔂🔂🔂", "name": "🔁"},
    {"photo": "😰😰😰😰😰😰😰😰😰😰😰😰😰😰😰😰😰??😰😰😰😰😰😰😰😰😰😰", "name": "😨"},
    {"photo": "📥📥📥📤📥📥📥📥📥📥📥📥📥📥📥📥", "name": "📤"},
    {"photo": "🦡🦡🦡🦡🦝🦡🦡🦡🦡🦡🦡🦡🦡🦡🦡🦡🦡🦡🦡🦡🦡🦡🦡", "name": "🦝"},
    {"photo": "👮‍♂👮‍♂👮‍♂👮‍♂👮‍♂👮‍♂👮👮‍♂👮‍♂👮‍♂👮‍♂👮‍♂👮‍♂👮‍♂👮‍♂👮‍♂👮‍♂👮‍♂👮‍♂👮‍♂👮‍♂👮‍♂", "name": "👮"},
    {"photo": "🔼🔼🔼🔼🔼🔼🔽🔼🔼🔼🔼🔼🔼🔼🔼🔼🔼🔼🔼", "name": "🔽"},
    {"photo": "👨‍⚕👨‍⚕👨‍⚕👨‍⚕👨‍⚕👨‍⚕👨‍⚕👨‍⚕👨‍⚕👨‍⚕👨‍⚕👨‍⚕👨‍⚕👨‍⚕👨‍⚕👨‍⚕👨‍⚕👨‍⚕👨‍⚕🧑‍⚕👨‍⚕👨‍⚕👨‍⚕👨‍⚕👨‍⚕", "name": "🧑‍⚕"},
    {"photo": "💓💓💓💓💓💓💗💓💓💓💓💓💓💓💓💓💓💓💓", "name": "💗"},
    {"photo": "🚞🚞🚞🚞🚞🚃🚞🚞🚞🚞🚞🚞🚞🚞🚞🚞🚞🚞🚞🚞🚞🚞🚞🚞🚞🚞🚞", "name": "🚃"},
    {"photo": "😫😫😫😫😫😫😩😫😫😫😫😫😫😫😫😫😫😫😫😫😫", "name": "😩"},
    {"photo": "🧚‍♂🧚🧚‍♂🧚‍♂🧚‍♂🧚‍♂🧚‍♂🧚‍♂🧚‍♂🧚‍♂🧚‍♂🧚‍♂🧚‍♂🧚‍♂🧚‍♂", "name": "🧚"},
    {"photo": "😥😥😥😥😥😥😥😢😥😥😥😥😥😥😥😥😥😥😥😥😥", "name": "😢"},
    {"photo": "⌛️⌛️⌛️⌛️⌛️⌛️⌛️⌛️⌛️⌛️⌛️⌛️⌛️⌛️⌛️⌛️⌛️⌛️⌛️⏳⌛️⌛️⌛️", "name": "⏳"},
    {"photo": "🦌🦌🦌🦌🦌🦌🦌🐂🦌🦌🦌🦌🦌🦌🦌🦌🦌🦌🦌🦌🦌🦌🦌", "name": "🐂"},
    {"photo": "🌇🌇🌇🌇🌇🌆🌇🌇🌇🌇🌇🌇🌇🌇🌇🌇🌇🌇🌇🌇🌇🌇🌇🌇🌇🌇🌇🌇", "name": "🌆"},
    {"photo": "🌗🌗🌗🌗🌗🌗🌓🌗🌗🌗🌗🌗🌗🌗🌗🌗", "name": "🌓"},
    {"photo": "🤭🤭🤭🤭🤭🤭🤭🤭🤭🤭🤭🤭🤭🤭🤭🤭🤭🤭🤭🤭🤭🤭🫢🤭🤭🤭🤭🤭🤭", "name": "🫢"},
    {"photo": "◼️◼️◼️🔳◼️◼️◼️◼️◼️◼️◼️◼️◼️◼️◼️◼️◼️◼️◼️", "name": "🔳"},
    {"photo": "🐓🐓🐓🐓🐓🪿🐓🐓🐓🐓🐓🐓🐓🐓🐓🐓🐓", "name": "🪿"},
    {"photo": "🧖‍♂🧖‍♂🧖‍♂🧖‍♂🧖‍♂🧖‍♂🧖🧖‍♂🧖‍♂🧖‍♂🧖‍♂🧖‍♂🧖‍♂🧖‍♂🧖‍♂🧖‍♂🧖‍♂🧖‍♂🧖‍♂🧖‍♂🧖‍♂🧖‍♂", "name": "🧖"},
    {"photo": "🛠🛠🛠🛠🛠⚒🛠🛠🛠🛠🛠🛠🛠🛠🛠🛠🛠🛠🛠🛠🛠🛠🛠", "name": "⚒"},
    {"photo": "🕖🕖🕖🕖🕖🕖🕦🕖🕖🕖🕖🕖🕖🕖🕖🕖🕖", "name": "🕦"},
    {"photo": "😏😏😏😏😏😏😒😏😏😏😏😏😏😏😏😏😏😏", "name": "😒"},
    {"photo": "😮😮😮😮😮😮😮😦😮😮😮😮😮😮😮😮😮😮😮😮😮😮😮", "name": "😦"},
    {"photo": "🛬🛬🛬🛬🛫🛬🛬🛬🛬🛬🛬🛬🛬🛬🛬🛬🛬🛬🛬🛬🛬🛬", "name": "🛫"},
    {"photo": "🙂🙂🙂🙂🙂🙂🙂🙂🙂🙂🙂🙂🙂😶🙂🙂", "name": "😶"},
    {"photo": "🙉🙉🙉🙉🙉🙉🙉🙉🙉🙉🙉🙉🙉🙉🙉🙉🙉🙊🙉🙉", "name": "🙊"},
    {"photo": "🇵🇸🇵🇸🇵🇸🇵🇸🇵🇸🇸🇩🇵🇸🇵🇸🇵🇸🇵🇸🇵🇸🇵🇸🇵🇸🇵🇸🇵🇸🇵🇸🇵🇸", "name": "🇸🇩"},
    {"photo": "🇧🇪🇧🇪🇧🇪🇧🇪🇧🇪🇧🇪🇹🇩🇧🇪🇧🇪🇧🇪🇧🇪🇧🇪🇧🇪🇧🇪🇧🇪🇧🇪🇧🇪🇧🇪", "name": "🇹🇩"},
    {"photo": "🎥🎥🎥🎥🎥🎥🎥🎥🎥📹🎥🎥🎥🎥🎥🎥🎥🎥🎥🎥🎥🎥", "name": "📹"},
    {"photo": "🖊🖊🖊🖊🖊🖋🖊🖊🖊🖊🖊🖊🖊🖊🖊🖊🖊🖊", "name": "🖋"},
    {"photo": "🛌🛌🛌🛏🛌🛌🛌🛌🛌🛌🛌🛌🛌🛌🛌🛌", "name": "🛌"},
    {"photo": "🔒🔒🔒🔒🔒🔒🔒🔓🔒🔒🔒🔒🔒🔒🔒🔒🔒🔒", "name": "🔓"},
    {"photo": "👨‍💻👨‍💻👨‍💻👨‍💻🧑‍💻👨‍💻👨‍💻👨‍💻👨‍💻👨‍💻👨‍💻👨‍💻👨‍💻👨‍💻👨‍💻", "name": "👨‍💻"},
    {"photo": "📑📑📑📑📑📑📑📑📑📑📑📑📑📑📑📑📑📄📑📑📑📑📑📑📑📑", "name": "📄"},
    {"photo": "🦻🦻🦻🦻🦻🦻👂🦻🦻🦻🦻🦻🦻🦻🦻🦻🦻🦻🦻🦻🦻🦻", "name": "👂"},
    {"photo": "⛈⛈⛈⛈⛈⛈⛈⛈⛈⛈⛈⛈⛈⛈⛈⛈⛈⛈⛈🌨⛈⛈⛈⛈", "name": "🌨"},
    {"photo": "😚😚😚😚😚☺️😚😚😚😚😚😚😚😚😚😚😚😚😚😚😚😚", "name": "☺️"},
    {"photo": "🦏🦏🦏🦏🦏🦏🦏🦏🦏🐘🦏🦏🦏🦏🦏🦏🦏🦏🦏🦏", "name": "🐘"},
    {"photo": "💿💿💿💿💿💿💿💿📀💿💿💿💿💿💿💿", "name": "📀"},
    {"photo": "😐😐😐😐😐😐😑😐😐😐😐😐😐😐😐😐😐😐😐😐😐", "name": "😑"},
    {"photo": "❤️❤️❤️❤️❤️❤️❤️❤️❤️♥️❤️❤️❤️❤️❤️❤️", "name": "♥️"},
    {"photo": "🩶🩶🩶🩶🩶🩶🩶🩶🤍🩶🩶🩶🩶🩶🩶🩶🩶", "name": "🤍"},
    {"photo": "🏋‍♂🏋‍♂🏋‍♂🏋‍♂🏋‍♂🏋‍♂🏋‍♂🏋‍♂🏋‍♂🏋‍♂🏋‍♀🏋‍♂🏋‍♂🏋‍♂🏋‍♂🏋‍♂", "name": "🏋‍♀"},
    {"photo": "🇪🇬🇪🇬🇪🇬🇪🇬🇾🇪🇪🇬🇪🇬🇪🇬🇪🇬🇪🇬🇪🇬🇪🇬🇪🇬🇪🇬🇪🇬🇪🇬🇪🇬🇪🇬", "name": "🇾🇪"},
    {"photo": "📸📸📸📸📸📸📸📷📸📸📸📸📸📸📸📸📸📸📸📸📸📸📸📸", "name": "📷"},
    {"photo": "📲📲📲📲📲📲📲📲📲📲📲📲📲📲📲📲📱📲📲📲📲📲📲📲📲📲", "name": "📱"},
    {"photo": "🔆🔆🔆🔆🔆🔅🔆🔆🔆🔆🔆🔆🔆🔆🔆🔆🔆🔆", "name": "🔅"},
    {"photo": "🏬🏬🏬🏬🏬🏬🏬🏬🏢🏬🏬🏬🏬🏬🏬🏬🏬🏬🏬🏬🏬🏬🏬", "name": "🏢"},
    {"photo": "🥋🥋🥋🥋🥋🥋🥋🥼🥋🥋🥋🥋🥋🥋🥋🥋🥋🥋🥋", "name": "🥼"},
    {"photo": "🦌🦌🦌🦌🦌🦌🦌🐂🦌🦌🦌🦌🦌🦌🦌🦌🦌🦌🦌🦌🦌🦌🦌", "name": "🐂"},
    {"photo": "😧😧😧😧😧😧😧😧😧😧😯😧😧😧😧😧😧😧😧😧😧😧", "name": "😯"},
    {"photo": "🍽🍽🍽🍽??🍽🍽🍽🍽🍴🍽🍽🍽🍽🍽🍽🍽🍽🍽🍽", "name": "🍴"},
    {"photo": "📆📆📆📆📆📅📆📆📆📆📆📆📆📆📆📆📆📆📆📆📆📆📆📆📆📆📆📆📆📆", "name": "📅"},
    {"photo": "🍀🍀🍀🍀🍀🍀🍀🍀☘🍀🍀🍀🍀🍀🍀🍀", "name": "☘"},
    {"photo": "🚄🚄🚄🚄🚄🚄🚄🚄🚄🚄🚄🚄🚄🚄🚄🚄🚄🚅🚄🚄🚄🚄🚄🚄🚄", "name": "🚅"},
    {"photo": "👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👨‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨", "name": "👨‍❤️‍👨"},
    {"photo": "🌍🌍🌍🌍🌍🌏🌍🌍🌍🌍🌍🌍🌍🌍🌍🌍🌍🌍🌍🌍🌍", "name": "🌏"},
    {"photo": "🤹‍♀🤹‍♀🤹‍♀🤹🤹‍♀🤹‍♀🤹‍♀🤹‍♀🤹‍♀🤹‍♀🤹‍♀🤹‍♀🤹‍♀🤹‍♀🤹‍♀🤹‍♀🤹‍♀🤹‍♀🤹‍♀", "name": "🤹"},
    {"photo": "🔈🔈🔈🔈🔈🔈🔈🔈🔈🔈🔈🔈🔈🔈🔈🔉🔈🔈🔈🔈🔈", "name": "🔉"},
    {"photo": "⛰⛰⛰⛰⛰⛰🏔⛰⛰⛰⛰⛰⛰⛰⛰⛰", "name": "🏔"},
    {"photo": "😸😸😸😺😸😸😸😸😸😸😸😸😸😸😸😸😸", "name": "😺"},
    {"photo": "👩‍🦯👩‍🦯👩‍🦯👩‍🦯👩‍🦯👩‍🦯👩‍🦯👩‍🦯👩‍🦯👩‍🦯👩‍🦯🚶‍♀👩‍🦯👩‍🦯👩‍🦯👩‍🦯👩‍🦯👩‍🦯👩‍🦯", "name": "🚶‍♀"},
    {"photo": "❓❓❓❓❔❓❓❓❓❓❓❓❓❓❓❓❓", "name": "❔"},
    {"photo": "🔕🔕🔕🔕🔕🔕🔕🔕🔕🔔🔕🔕🔕🔕🔕🔕🔕🔕🔕🔕🔕🔕🔕🔕🔕🔕🔕🔕🔕", "name": "🔔"},
    {"photo": "🖐🖐🖐🖖🖐🖐🖐🖐🖐🖐🖐🖐🖐🖐🖐🖐🖐🖐", "name": "🖖"},
    {"photo": "☃️☃️☃️☃️☃️☃️☃️⛄️☃️☃️☃️☃️☃️☃️☃️☃️☃️☃️☃️☃️☃️", "name": "⛄️"},
    {"photo": "😌😌😌😌😌😌😌😌😌😌☺️😌😌😌😌😌", "name": "☺️"},
    {"photo": "👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍??👨‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨👩‍❤️‍👨", "name": "👨‍❤️‍👨"},
    {"photo": "🧥🧥🧥🧥🧥🧥🧥🧥🧥🧥🧥🥼🧥🧥🧥🧥🧥🧥🧥🧥", "name": "🥼"},
    {"photo": "⏯⏯⏯⏯⏯⏸⏯⏯⏯⏯⏯⏯⏯⏯⏯⏯⏯⏯⏯⏯⏯⏯⏯⏯⏯", "name": "⏸"},
    {"photo": "😚😚😚😚😚☺️😚😚😚😚😚😚😚😚😚😚😚😚😚😚😚😚", "name": "☺️"},
    {"photo": "🔨🔨🔨🔨⛏🔨🔨🔨🔨🔨🔨🔨🔨🔨🔨🔨🔨", "name": "⛏"},
    {"photo": "📂📂📂📂📂📂📁📂📂📂📂📂📂📂📂📂", "name": "📁"},
    {"photo": "🦀🦀🦀🦀🦀🦀🦀🦞🦀🦀🦀🦀🦀🦀🦀🦀🦀🦀🦀🦀🦀", "name": "🦞"},
    {"photo": "👿👿👿👿👿😈👿👿👿👿👿👿👿👿👿👿👿👿👿👿👿", "name": "😈"},
    {"photo": "🔳🔳🔳🔳🔳🔳🔳🔳🔳◼️🔳🔳🔳🔳🔳🔳🔳🔳🔳🔳🔳🔳🔳🔳🔳🔳🔳🔳🔳🔳", "name": "◼️"},
    {"photo": "🐼🐼🐼🐼🐼🐼🐼🐻‍❄️🐼🐼🐼🐼🐼🐼🐼🐼🐼🐼", "name": "🐻‍❄️"},
    {"photo": "🔎🔎🔎🔎🔎🔎🔎🔎🔎🔍🔎🔎🔎🔎🔎🔎🔎🔎🔎🔎🔎", "name": "🔍"},
    {"photo": "🤼‍♂🤼🤼‍♂🤼‍♂🤼‍♂🤼‍♂🤼‍♂🤼‍♂🤼‍♂🤼‍♂🤼‍♂🤼‍♂🤼‍♂🤼‍♂🤼‍♂🤼‍♂🤼‍♂🤼‍♂🤼‍♂", "name": "🤼"},
    {"photo": "👩‍🚀👩‍🚀👩‍🚀👩‍🚀👩‍🚀👩‍🚀👩‍🚀🧑‍🚀👩‍🚀👩‍🚀👩‍🚀👩‍🚀👩‍🚀👩‍🚀👩‍🚀👩‍🚀👩‍🚀👩‍🚀👩‍🚀", "name": "🧑‍🚀"}
]

@app.on_message(filters.command(["مختلف", "اختلاف","الاختلاف","• المختلف •"], ""), group=5976)
async def moktlf(client, message):
    if not message.from_user:
        return
    actor = random.choice(qustions)
    bot_username = client.me.username
    user_id = message.from_user.id
    cear2[user_id] = actor['name']
    uss2[user_id] = user_id
    await message.reply_text(actor['photo'])

@app.on_message(filters.text & filters.group, group=5977)
async def alatlaf(client, message):
    if not message.from_user:
        return
    bot_username = client.me.username
    user_id = message.from_user.id
    if user_id in uss2:
        correct_actor = cear2.get(user_id)
        if correct_actor and message.text.lower() == correct_actor.lower():
            await message.reply_text("احسنت، الإجابة صحيحة ✨♥")
            current_points = db.points.get_data(user_id, 0)
            await db.points.set(user_id, current_points + 1)
            del cear2[user_id]
            del uss2[user_id]
        else:
            if correct_actor:
                await message.reply_text(f"خطأ 😔💔 الإجابة هي: \n{correct_actor}")
                del cear2[user_id]
                del uss2[user_id]



@app.on_message(filters.command(["صراحة", "اسئلة", "اسئله", "صراحه","• صراحه •"], ""), group=5978)
async def bott1(client: Client, message):
    try:
        bar = random.choice(sarhne)
        await message.reply_text(f"{bar}")
    except:
        pass

current_word_game = {}
used_words = {}
waiting_for_answer = {}

@app.on_message(filters.text & filters.group, group=156451455)
async def check_word_answer(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else "None"
    if message.text.startswith(("/", "ركب", "تجميع", "حروف", "فكك")):
        return
    if user_id in current_word_game:
        if message.text.strip() == current_word_game[user_id]:
            current_points = db.points.get_data(user_id, 0)
            await db.points.set(user_id, current_points + 5)
            await message.reply(f"◕ إجابة صحيحة ✅ \n◕ تم إضافة 5 نقاط🔹")
            del current_word_game[user_id]
        else:
            await message.reply(f"◕ إجابة خاطئة ❌\n◕ الاجابة الصحيحة: {current_word_game[user_id]} ✔️")
            del current_word_game[user_id]

with open("/root/sanad/words.json", "r", encoding="utf-8") as f:
        words_list = json.load(f)

@app.on_message(filters.command(["فكك", "تجميع", "حروف","رتب"], "") & filters.group, group=55453146)
async def worssd_game(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else "None"
    if user_id in current_word_game:
        del current_word_game[user_id]

    if user_id not in used_words:
        used_words[user_id] = []

    remaining_words = [w for w in words_list if w not in used_words[user_id]]
    if not remaining_words:
        await message.reply("✅ لقد أكملت كل الكلمات! 🎉")
        return
    
    word = random.choice(remaining_words)
    used_words[user_id].append(word)

    shuffled = ''.join(random.sample(word, len(word)))
    while shuffled == word:
        shuffled = ''.join(random.sample(word, len(word)))

    current_word_game[user_id] = word
    await message.reply(
        f"🧩 رتب الحروف لتكوين الكلمة:\n↢ ( {' '.join(shuffled)} )\n\nأرسل الكلمة الآن 📩"
    )


@app.on_message(filters.command(["كت", "كت تويت", "• تويت •"], ""), group=598)
async def bott66(client: Client, message):
    try:
        bar = random.choice(tyet)
        await message.reply_text(f"{bar}")
    except Exception as e:
        print(e)
        pass

@app.on_message(filters.command(["نكته", "نكتة","• نكته •"], ""), group=5980)
async def bott5(client: Client, message: Message):
    bar = random.choice(nkta)
    await message.reply_text(f"{bar}؟", link_preview_options=LinkPreviewOptions(is_disabled=True))
    
@app.on_message(filters.command(["كتابه", "كتابات","• كتابات •"], ""), group=5981)
async def bnout(client: Client, message: Message):
    bar = random.choice(ktabat)
    await message.reply_text(f"{bar}؟", link_preview_options=LinkPreviewOptions(is_disabled=True))
  
@app.on_message(filters.command(["حكم", "احكام","• احكام •"], ""), group=5982)
async def bott9(client: Client, message: Message):
    bar = random.choice(ahkam)
    await message.reply_text(f"{bar}؟", link_preview_options=LinkPreviewOptions(is_disabled=True))
    
@app.on_message(filters.command(["انصحني", "نصائح","• انصحني •"], ""), group=5983)
async def botty(client: Client, message: Message):
    bar = random.choice(anshny)
    await message.reply_text(f"{bar}؟", link_preview_options=LinkPreviewOptions(is_disabled=True))

@app.on_message(filters.command(["اذكار الصباح", "اذكار","• اذكار •"], ""), group=5984)
async def axkary(client: Client, message: Message):
    bar = random.choice(azkar)
    await message.reply_text(f"{bar}؟", link_preview_options=LinkPreviewOptions(is_disabled=True))
    
@app.on_message(filters.command([" لو خيروك", "خيروك","• لو خيروك •"], ""), group=5985)
async def bott7(client: Client, message: Message):
    bar = random.choice(kurok)
    await message.reply_text(f"{bar}؟", link_preview_options=LinkPreviewOptions(is_disabled=True))
  

@app.on_message(filters.command(["• صور انمي •", "انمي"], ""),group=548878787)
async def ihd(client: Client, message: Message):
    await asyncio.sleep(1)
    rl = random.randint(2,90)
    url = f"https://t.me/LoreBots7/{rl}"
    await client.send_photo(message.chat.id,url,caption=f"🐉 ¦ تـم اختيـار انمي لـك",parse_mode=enums.ParseMode.HTML)
    reply_markup=InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        message.from_user.first_name, url=f"https://t.me/{message.from_user.username}", style=ButtonStyle.PRIMARY)
                ],
            ]
        )

@app.on_message(filters.command(["صور بنات 🧚🏻‍♀️","صور بنات","• صور بنات •"], ""),group=797787745)
async def ihd(client: Client, message: Message):
    await asyncio.sleep(1)
    rl = random.randint(2,90)
    url = f"https://t.me/vvyuol/{rl}"
    await client.send_photo(message.chat.id,url,caption=f"🐉 ¦ تـم اختيـار افتار لـك",parse_mode=enums.ParseMode.HTML)
    reply_markup=InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        message.from_user.first_name, url=f"https://t.me/{message.from_user.username}", style=ButtonStyle.PRIMARY)
                ],
            ]
        )
    
@app.on_message(filters.command(["صور شباب", "• صور شباب •", "صوره شباب"], ""),group=6454879)
async def ihd(client: Client, message: Message):
    await asyncio.sleep(1)
    rl = random.randint(2,90)
    url = f"https://t.me/vgbmm/{rl}"
    await client.send_photo(message.chat.id,url,caption=f"🐉 ¦ تـم اختيـار افتار لـك",parse_mode=enums.ParseMode.HTML)
    reply_markup=InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        message.from_user.first_name, url=f"https://t.me/{message.from_user.username}", style=ButtonStyle.PRIMARY)
                ],
            ]
        )

    
@app.on_message(filters.command(["• صور •", "صورة", "صوره", "صور"], ""),group=231213221)
async def ihd(client: Client, message: Message):
    await asyncio.sleep(1)
    rl = random.randint(2,50)
    url = f"https://t.me/vnnkli/{rl}"
    await client.send_photo(message.chat.id,url,caption=f"🐉 ¦ تـم اختيـار صوره لـك",parse_mode=enums.ParseMode.HTML)
    reply_markup=InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        message.from_user.first_name, url=f"https://t.me/{message.from_user.username}", style=ButtonStyle.PRIMARY)
                ],
            ]
        )

@app.on_message(filters.command(["• غنيلي •","غنيلي"], ""),group=54641215454)
async def ihd(client: Client, message: Message):
    await asyncio.sleep(1)
    rl = random.randint(2,90)
    url = f"https://t.me/gukygn/{rl}"
    await client.send_voice(message.chat.id,url,caption=f"🐉 ¦ تـم اختيـار الاغنيه لـك",parse_mode=enums.ParseMode.HTML)
    reply_markup=InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        message.from_user.first_name, url=f"https://t.me/{message.from_user.username}", style=ButtonStyle.PRIMARY)
                ],
            ]
        )

@app.on_message(filters.command(["• استوري •", "استوريهات 📱", "استوري"], ""),group=23123121344)
async def ihd(client: Client, message: Message):
    await asyncio.sleep(1)
    rl = random.randint(1,50)
    url = f"https://t.me/yoipopl/{rl}"
    await client.send_audio(message.chat.id,url,caption=f"🐉 ¦ تـم اختيـار استوري لـك",parse_mode=enums.ParseMode.HTML)
    reply_markup=InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        message.from_user.first_name, url=f"https://t.me/{message.from_user.username}", style=ButtonStyle.PRIMARY)
                ],
            ]
        )
  
@app.on_message(filters.command(["• قران •", "قران"], ""),group=546487)
async def ihd(client: Client, message: Message):
    await asyncio.sleep(1)
    rl = random.randint(1,90)
    url = f"https://t.me/opuml/{rl}"
    await client.send_voice(message.chat.id,url,caption=F"🐉 ¦ تـم اختيـار قران لـك",parse_mode=enums.ParseMode.HTML)
    reply_markup=InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        message.from_user.first_name, url=f"https://t.me/{message.from_user.username}", style=ButtonStyle.PRIMARY)
                ],
            ]
        )
