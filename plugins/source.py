import os
from pyrogram import filters, types, Client
from zombie import anon, app, config, db, lang, queue, tg, yt, logger
from zombie.helpers import buttons, utils, emojis
from zombie.helpers._play import checkUB
from config import app2, BOU_USER, OWNER_ID, channel_source, group, dev_name, source_devv, BOT_NAME, zombie_id
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, Message, LinkPreviewOptions
from pyrogram.enums import ButtonStyle
from zombie.admin.ask import zom_ask, extract_user
from zombie.core.permissions import is_group_admin, is_group_creator, is_group_owner, is_group_vip, is_main_developer, is_sub_developer
import random 

_source_media_cache = None

async def send_source_media(client: Client, message: Message, caption: str, markup: InlineKeyboardMarkup):
    global _source_media_cache

    # 1. استخدام file_id المخزن مسبقاً في الذاكرة لتسريع الرد
    if _source_media_cache:
        try:
            m_type = _source_media_cache.get("type", "video")
            file_id = _source_media_cache.get("file_id")
            if m_type == "animation":
                return await message.reply_animation(animation=file_id, caption=caption, reply_markup=markup)
            elif m_type == "photo":
                return await message.reply_photo(photo=file_id, caption=caption, reply_markup=markup)
            else:
                return await message.reply_video(video=file_id, caption=caption, reply_markup=markup)
        except Exception:
            _source_media_cache = None

    # 2. محاولة جلب رسالة القناة مباشرة لاستخراج file_id
    try:
        source_msg = await client.get_messages("Zombie_source", 9)
        if source_msg:
            if source_msg.video:
                _source_media_cache = {"type": "video", "file_id": source_msg.video.file_id}
                return await message.reply_video(
                    video=source_msg.video.file_id,
                    caption=caption,
                    reply_markup=markup
                )
            elif source_msg.animation:
                _source_media_cache = {"type": "animation", "file_id": source_msg.animation.file_id}
                return await message.reply_animation(
                    animation=source_msg.animation.file_id,
                    caption=caption,
                    reply_markup=markup
                )
            elif source_msg.photo:
                _source_media_cache = {"type": "photo", "file_id": source_msg.photo.file_id}
                return await message.reply_photo(
                    photo=source_msg.photo.file_id,
                    caption=caption,
                    reply_markup=markup
                )
            elif source_msg.document:
                _source_media_cache = {"type": "video", "file_id": source_msg.document.file_id}
                return await message.reply_video(
                    video=source_msg.document.file_id,
                    caption=caption,
                    reply_markup=markup
                )
    except Exception as e:
        logger.warning(f"Could not get source media from Zombie_source: {e}")

    # 3. محاولة نسخ الرسالة مباشرة (copy_message)
    try:
        return await client.copy_message(
            chat_id=message.chat.id,
            from_chat_id="Zombie_source",
            message_id=9,
            caption=caption,
            reply_markup=markup
        )
    except Exception as e:
        logger.warning(f"Could not copy source message: {e}")

    # 4. محاولة عبر الحساب المساعد (userbot) إن كان متصلاً
    try:
        from zombie.core.userbot import userbot
        if hasattr(userbot, "one") and getattr(userbot.one, "is_connected", False):
            ub_msg = await userbot.one.get_messages("Zombie_source", 9)
            if ub_msg:
                media = ub_msg.video or ub_msg.animation or ub_msg.document or ub_msg.photo
                if media and hasattr(media, "file_id"):
                    _source_media_cache = {"type": "video", "file_id": media.file_id}
                    return await message.reply_video(
                        video=media.file_id,
                        caption=caption,
                        reply_markup=markup
                    )
    except Exception:
        pass

    # 5. البديل الآمن: إرسال صورة أو نص لتجنب أي توقف أو خطأ
    try:
        return await message.reply_photo(
            photo="https://te.legra.ph/file/3e40a408286d4eda24191.jpg",
            caption=caption,
            reply_markup=markup
        )
    except Exception:
        return await message.reply_text(
            text=caption,
            reply_markup=markup
        )

@app.on_message(filters.command(["سورس","السورس","• السورس •","السورس🚦"], "") & (filters.private | filters.group), group=54587)
async def khkhjalid(client: Client, message: Message):
    caption = """⍟ 𝚃𝙷𝙴 𝙱𝙴𝚂𝚃 𝚂𝙾𝚄𝚁𝙲𝙴 𝙾𝙽 𝚃𝙴𝙻𝙴𝙶𝚁𝙰𝙼"""
    markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("ᏟᎻᎪΝΝᎬᏞ", url=f"https://t.me/{channel_source}", style=ButtonStyle.PRIMARY),
            InlineKeyboardButton("ᏀᎡØႮᏢ", url=f"https://t.me/{group}", style=ButtonStyle.PRIMARY)
        ],
        [
            InlineKeyboardButton(f"{dev_name}", url=f"https://t.me/{source_devv}", style=ButtonStyle.DANGER)
        ],
        [
            buttons.smart_btn("اضف البوت الى مجموعتك", url=f"https://t.me/{BOU_USER}?startgroup=new", icon_id=emojis.BTN.ADD_BOT, fallback_emoji=emojis.STATUS.CHECK, style=ButtonStyle.SUCCESS)
        ],
    ])
    await send_source_media(client, message, caption, markup)
    try:
        await message.react(random.choice(emojis.REACTIONS))
    except:
        pass

async def send_dev_profile(client: Client, message: Message, user_id, emoji_id, title="مبرمج سورس زيرو"):
    try:
        user = await client.get_chat(user_id)
        name = user.first_name
        username = f"@{user.username}" if user.username else "لا يوجد"
        bio = user.bio or user.description or "لا يوجد نبذة"
        photo = user.photo.big_file_id if user.photo else None
        if photo:
            photo = await client.download_media(photo)
            
        caption = f"""
<b><blockquote>{title}  {emojis.custom(emoji_id)}</blockquote></b>

<b><blockquote>• 𝖣𝖾𝗏𝖾𝗅𝗈𝗉𝖾𝗋 𝖭𝖺𝗆𝖾 : {name}</blockquote></b>
<b><blockquote>• 𝖣𝖾𝗏𝖾𝗅𝗈𝗉𝖾𝗋 𝖴𝗌𝖾𝗋𝗇𝖺𝗆𝖾 : {username}</blockquote></b>
<b><blockquote>• 𝖣𝖾𝗏𝖾𝗅𝗈𝗉𝖾𝗋 𝖡𝗂𝗈 : {bio}</blockquote></b>
"""
        dev_url = f"https://t.me/{user.username}" if getattr(user, "username", None) else f"tg://user?id={user.id}"
        await message.reply_photo(
            photo=photo if photo else "https://te.legra.ph/file/3e40a408286d4eda24191.jpg",
            caption=caption,
            reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton(name, url=dev_url, style=ButtonStyle.PRIMARY)]]
            )
        )
        if photo:
            try: os.remove(photo)
            except: pass
        try:
            await message.react(random.choice(emojis.REACTIONS))
        except:
            pass
            
    except Exception:
        await message.reply_text(
            f"<b>◍ عذراً، يجب على المطور تفعيل البوت أولاً (إرسال /start) لكي أتمكن من عرض بياناته.</b>\n"
            f"◍ معرف المطور: `{user_id}`"
        )



@app.on_message(filters.command(["الهكر", "المبرمج", "زومبي", "مبرمج زيرو", "مبرمج السورس"], "") & (filters.private | filters.group), group=9998799787)
async def daeassev(client: Client, message: Message):
    await send_dev_profile(client, message, zombie_id, emojis.TEXT.ZOMBIE_DEV, title="مبرمج سورس زيرو")



@app.on_message(filters.command(["المطور", "مطور البوت", "• مطور البوت •"], "") & (filters.private | filters.group), group=7348787)
async def deev(client: Client, message: Message):
    await send_dev_profile(client, message, OWNER_ID, emojis.TEXT.OWNER_DEV, "مطور البوت الاساسي")
###################################################  التسليه وبوت  ##################################################

def get_dynamic_selections():
    return [
        f"اسمي {BOT_NAME} ياخي",
        f"قتلك اسمي {BOT_NAME}",
        f"نعم حبي اسمي {BOT_NAME}",
        f"قول يقلب {BOT_NAME}",
        f"ركز اسمي {BOT_NAME} يمسلم",
        f"نديني {BOT_NAME}",
        f"مش هرد عليك علشان اسمي {BOT_NAME}",
        f"اسمي {BOT_NAME} المطرشم",
        f"ينجم اسمي {BOT_NAME}",
        f"هو اسم {BOT_NAME}",
        f" انا {BOT_NAME} عجبك",
        f"انا {BOT_NAME} المطرشم",
        f"اسمي {BOT_NAME} يصحبي",
        f"سبحااااانه"
    ]

async def get_bot_name():
    global BOT_NAME
    return BOT_NAME

@app.on_message(filters.group, group=54100054)
async def trmessage(client, message):
    global BOT_NAME
    if message.from_user and message.text:
        if BOT_NAME.lower() == message.text.lower():
            selections = get_dynamic_selections()
            bar = random.choice(selections)
            await message.reply(
                f'<blockquote><b>{bar}</blockquote></b>',
                link_preview_options=LinkPreviewOptions(is_disabled=True)
            )
            try:
                await message.react(random.choice(emojis.REACTIONS))
            except:
                pass

#################################################### بوت  ###################################################
@app.on_message(filters.command(["بوت", "البوت"], ""), group=5487)
async def botzomnbie(client: Client, message: Message):
    selections = get_dynamic_selections()
    bar = random.choice(selections)
    try:
        chat = await client.get_chat(channel_source)
        channel_title = chat.title
    except Exception as e:
        channel_title = "قناة البوت"
    await message.reply(
        f'<blockquote><b>{bar}</blockquote></b>',
        reply_markup=InlineKeyboardMarkup(
            [
                [InlineKeyboardButton(text=f"{channel_title}", url=f"https://t.me/{channel_source}", style=ButtonStyle.PRIMARY)]
            ]
        ),
        link_preview_options=LinkPreviewOptions(is_disabled=True)
    )
    try:
        await message.react(random.choice(emojis.REACTIONS))
    except:
        pass

@app.on_message(filters.command(["◦ ضع اسم للبوت ◦", "تعين اسم البوت"], ""),group=5478789)
async def set_bot(client: Client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        user_id in [OWNER_ID],
    ])

    if not allowed:
        return await message.reply_text("**◍ هذا الامر خاص بالمطور والمطور الاساسى فقط\n√**")
    ask1 = await zom_ask(client, message, "**◍ ارسل اسم البوت الجديد الأن\n√**")
    global BOT_NAME
    BOT_NAME = ask1.text
    await message.reply_text("**◍ تم تعيين اسم البوت بنجاح\n√**")


#################################################### تعيين  ###################################################
@app.on_message(filters.command(["◦ تعيين قناة السورس ◦", "تعيين قناة السورس 📣", "تعيين قناة السورس"], ""),group=5400389)
async def set_grouupp(client: Client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text("<b>◍ هذا الامر خاص بالمطور والمطور الاساسى فقط\n√</b>")
    ask1 = await zom_ask(client, message, "<b>◍ ارسل اسم القناه الجديد الأن\n◍ مثال : @source_zero1\n√</b>")
    global channel_source
    channel_source = ask1.text.strip().replace("@", "").replace("https://t.me/", "").replace("http://t.me/", "").replace("t.me/", "").strip()

    import config
    config.channel_source = channel_source
    try:
        from zombie import config as zconfig
        zconfig.SUPPORT_CHANNEL = f"https://t.me/{channel_source}"
    except Exception:
        pass

    import sys
    for mod_name in list(sys.modules.keys()):
        if mod_name.startswith("zombie.plugins.") or mod_name == "config":
            mod = sys.modules.get(mod_name)
            if mod and hasattr(mod, "channel_source"):
                setattr(mod, "channel_source", channel_source)

    try:
        import zombie.plugins.locks as locks_mod
        if hasattr(locks_mod, "_source_title_cache"):
            locks_mod._source_title_cache.clear()
    except Exception:
        pass

    await message.reply_text("<b>◍ تم تعيين اسم القناه بنجاح\n√</b>")

@app.on_message(filters.command(["◦ تعيين جروب السورس ◦", "تعيين جروب السورس 👥", "تعيين جروب السورس"], ""),group=5456589)
async def set_channell(client: Client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("<b>◍ هذا الامر خاص بالمطور والمطور الاساسى فقط\n√</b>")
    ask1 = await zom_ask(client, message, "<b>◍ ارسل اسم الجروب الجديد الأن\n◍ مثال : @source_zero1\n√</b>")
    global group
    group = ask1.text.strip().replace("@", "").replace("https://t.me/", "").replace("http://t.me/", "").replace("t.me/", "").strip()

    import config
    config.group = group
    try:
        from zombie import config as zconfig
        zconfig.SUPPORT_CHAT = f"https://t.me/{group}"
    except Exception:
        pass

    import sys
    for mod_name in list(sys.modules.keys()):
        if mod_name.startswith("zombie.plugins.") or mod_name == "config":
            mod = sys.modules.get(mod_name)
            if mod and hasattr(mod, "group"):
                setattr(mod, "group", group)

    await message.reply_text("<b>◍ تم تعيين اسم الجروب بنجاح\n√</b>")


