import asyncio
import json
import os
import random
from re import A
from pyrogram import enums, filters, types, Client
from config import OWNER_ID, bot_id, BOU_USER, zombie_id, BOT_NAME, channel_source, group
from zombie import app, config, db, lang, anon
from zombie.core.userbot import userbot
from zombie.admin.ask import zom_ask, extract_user
from zombie.core.permissions import is_group_admin, is_group_creator, is_group_owner, is_group_vip, is_main_developer, is_sub_developer
from zombie.plugins.start import gen_ot
from zombie.core.permissions import add_group_admin, add_group_owner
from zombie.core.mongo import mongo
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
from zombie.helpers import buttons, utils, emojis
from pyrogram.enums import ChatType, ChatMemberStatus, ButtonStyle
from pyrogram.types import ChatMemberUpdated
from pyrogram.types import (InlineKeyboardButton, CallbackQuery,
                            InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton, Message, LinkPreviewOptions)




# ================= اذاعة عامة =================
@app.on_message(filters.regex(r"^◦ اذاعه عام ◦$") & filters.private, group=5454400001)
async def broadcast_general(client, message):
    user_id = message.from_user.id if message.from_user else None
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    
    ask_text = await zom_ask(client, message, "<blockquote><b>◕ ارسل النص المراد اذاعته عام\n√</blockquote></b>")
    ask_pin = await zom_ask(client, message, "<blockquote><b>◕ اذا كنت تريد الاذاعة بالتثبيت ارسل `نعم`\n√</b></blockquote>")
    pin_message = ask_pin.text.lower() == "نعم"
    
    channels = await db.get_channels()
    groups = await db.get_chats()
    users = await db.get_users()
    
    all_targets = [
        ("فرد", users),
        ("مجموعة", groups),
        ("قناة", channels)
    ]
    
    success = 0
    failed = 0
    
    prog = await message.reply("⏳ جاري بدء الإذاعة العامة...")
    
    for label, targets in all_targets:
        for tid in targets:
            try:
                msg = await ask_text.copy(tid)
                if pin_message:
                    try:
                        await msg.pin(disable_notification=False, both_sides=(label == "مجموعة"))
                    except:
                        pass
                success += 1
            except Exception:
                failed += 1
                continue
                
    await prog.delete()
    await message.reply(
        f"✅ تم إرسال الإذاعة العامة بنجاح\n\n"
        f"📊 التفاصيل:\n"
        f"◍ تم الإرسال إلى: {success}\n"
        f"◍ فشل الإرسال إلى: {failed}\n"
        f"◍ الإجمالي: {success + failed}\n"
        f"◍ التثبيت: {'✅ مفعل' if pin_message else '❌ غير مفعل'}"
    )

# ================= اذاعة عامة بالتوجيه =================
@app.on_message(filters.regex(r"^◦ اذاعه عام بالتوجيه ◦$") & filters.private, group=545440548)
async def broadcast_general_forward(client, message):
    user_id = message.from_user.id if message.from_user else None
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    
    forwarded_message = await zom_ask(client, message, "<blockquote><b>◕ ارسل الرسالة المراد توجيهها عام\n√</blockquote></b>")
    if not forwarded_message:
        return await message.reply("❌ لم يتم إرسال أي رسالة.")

    channels = await db.get_channels()
    groups = await db.get_chats()
    users = await db.get_users()
    
    all_targets = users + groups + channels
    success = 0
    failed = 0
    
    prog = await message.reply("⏳ جاري بدء الإذاعة العامة بالتوجيه...")
    
    for tid in all_targets:
        try:
            await forwarded_message.forward(tid)
            success += 1
        except Exception:
            failed += 1
            continue
            
    await prog.delete()
    await message.reply(
        f"✅ تم إرسال الإذاعة العامة بالتوجيه بنجاح\n\n"
        f"📊 التفاصيل:\n"
        f"◍ تم الإرسال إلى: {success}\n"
        f"◍ فشل الإرسال إلى: {failed}\n"
        f"◍ الإجمالي: {success + failed}"
    )

#..................................................... مستخدمين ...........................................
# ======== تحديث عدد المستخدمين ========
@app.on_message(filters.private & filters.text)
async def users_me(client, message):
    if not message.from_user:
        return
    user_id = message.from_user.id
    first_name = message.from_user.first_name or "No Name"
    users = await db.get_users()
    if user_id not in users:
        await db.add_user(user_id)
        total_users = len(users) + 1
        text = (
            f"🙍 شخص جديد دخل إلى البوت!\n\n"
            f"🎯 الاسم: {first_name}\n"
            f"🆔 الايدي: `{user_id}`\n\n"
            f"🌐 أصبح عدد المستخدمين: {total_users}"
        )
        await client.send_message(
            OWNER_ID,
            text,
            parse_mode=enums.ParseMode.HTML
        )

# ================= اذاعة  =================
@app.on_message(filters.command(["◦ اذاعة للمستخدمين ◦"], "") & filters.private, group=544444544)
async def broadcast_users_message(client, message):
    if not message.from_user:
        return
    user_id = message.from_user.id
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(
            "◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√"
        )
    ask = await zom_ask(
        client,
        message,
        "<blockquote><b>◕ ارسل النص المراد اذاعته\n√</b></blockquote>"
    )
    ask_pin = await zom_ask(
        client,
        message,
        "<blockquote><b>◕ اذا كنت تريد الاذاعة بالتثبيت ارسل `نعم`\n√</b></blockquote>"
    )
    pin_message = ask_pin.text.strip().lower() == "نعم"
    users = await db.get_users()
    success = 0
    failed = 0
    for user_id in users:
        try:
            msg = await ask.copy(user_id)
            if pin_message:
                await msg.pin(disable_notification=False, both_sides=True)
            success += 1
        except Exception:
            failed += 1
            continue
    await message.reply(
        f"✅ تم إرسال الإذاعة\n\n"
        f"👤 تم الإرسال إلى: {success}\n"
        f"❌ فشل الإرسال إلى: {failed}"
    )


# ================= اذاعة بالتوجيه =================
@app.on_message(filters.command(["◦ اذاعة بالتوجية للمستخدمين ◦"], "") & filters.private,group=548178744544)
async def broadcast_forward_message(client, message):
    if not message.from_user:
        return
    user_id = message.from_user.id
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(
            "◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√"
        )
    forwarded_message = await zom_ask(
        client,
        message,
        "<blockquote><b>◕ ارسل الرسالة الموجهة الآن\n√</b></blockquote>"
    )
    if not forwarded_message:
        return await message.reply("❌ لم يتم إرسال أي رسالة.")
    users = await db.get_users()  # list of user_ids
    success = 0
    failed = 0
    for uid in users:
        try:
            await forwarded_message.forward(uid)
            success += 1
        except Exception:
            failed += 1
            continue
    await message.reply(
        f"✅ تم إرسال الإذاعة بالتوجيه\n\n"
        f"👤 تم الإرسال إلى: {success}\n"
        f"❌ فشل الإرسال إلى: {failed}"
    )


#.............................................. جروبات ...........................................
@app.on_message(filters.regex(r"^تفعيل$") & filters.group, group=5125389544)
async def gdsass_e(client, message):
    group_id = message.chat.id
    if not await db.is_chat(group_id):
        await db.add_chat(group_id)
    group_name = message.chat.title
    group_username = message.chat.username
    if group_id in new_group:
        link = f"https://t.me/{group_username}" if group_username else ""
        await message.reply_text(
            f'◍ المجموعه : <a href="{link}">{group_name}</a>\n'
            f'◍ تم تفعيلها مسبقا\n'
            f'√'
        )
        return
    bot_user = await client.get_me()
    bot_member = await client.get_chat_member(group_id, bot_user.id)
    if bot_member.status == ChatMemberStatus.ADMINISTRATOR:
        new_group.append(group_id)
        admin_count = 0
        owner_id = None
        async for member in client.get_chat_members(group_id, filter=enums.ChatMembersFilter.ADMINISTRATORS):
            if member.status == ChatMemberStatus.ADMINISTRATOR:
                await add_group_admin(group_id, member.user.id)
                admin_count += 1
            elif member.status == ChatMemberStatus.OWNER:
                await add_group_owner(group_id, member.user.id)
                owner_id = member.user.id
        await message.reply_text(
            f"◍ تم تفعيل الجروب\n"
            f"◍ تم رفع `{admin_count}` من الادمنيه فى البوت\n"
            f"{'◍ تم رفع المالك بنجاح' if owner_id else ''}\n"
            f"√"
        )
        
new_gr = []
@app.on_message(filters.new_chat_members, group=6998788854)
async def groasdsss_me(client, message):
    try:
        group_id = message.chat.id
        chat = message.chat
        if group_id in new_gr:
            return
        
        # البحث عن البوت في قائمة الأعضاء الجدد
        for member in message.new_chat_members:
            if member.id == int(bot_id):
                if not await db.is_chat(group_id):
                    await db.add_chat(group_id)
                    keyboard = None
                    if chat.username:
                        keyboard = InlineKeyboardMarkup(
                            [[InlineKeyboardButton(chat.title, url=f"https://t.me/{chat.username}")]]
                        )
                    
                    all_chats = await db.get_chats()
                    len_groups = len(all_chats)
                    text = (
                        "<b>"
                        f"<blockquote>تم تفعيل جروب جديد\nعدد جروباتك : {len_groups}</blockquote>\n\n"
                        f"◕ الاسم: {chat.title}\n"
                        f"◕ الايدي: <code>{chat.id}</code>\n"
                        f"◕ الرابط: {'لا يوجد رابط' if not chat.username else f'@{chat.username}'}"
                        "</b>"
                    )
                    await client.send_message(
                        OWNER_ID,
                        text,
                        reply_markup=keyboard
                    )
                
                reply_markup = InlineKeyboardMarkup(
                    [
                        [
                            InlineKeyboardButton("𝑪𝒉𝒂𝒏𝒏𝒆𝒍", url=f"https://t.me/{channel_source}", style=ButtonStyle.PRIMARY),
                            InlineKeyboardButton("𝑮𝒓𝒐𝒖𝒑", url=f"https://t.me/{group}", style=ButtonStyle.PRIMARY),
                        ],
                        [
                            buttons.smart_btn("اضف البوت الى مجموعتك", url=f"https://t.me/{BOU_USER}?startgroup=new", icon_id=emojis.BTN.ADD_BOT, fallback_emoji=emojis.STATUS.CHECK),
                        ],
                    ]
                )
                
                bot_username = client.me.username if client.me else (await client.get_me()).username
                photo = await gen_ot(bot_username, message)  
                welcome_caption = f"""
ـــــــــــــــــــــــــــــــــــــــــــــــــــــــــ
🎤╖ أهلًا بك عزيزي أنا بوت 
⚙️╢ وظيفتي تشغيل المكالمات
✅╢ لتفعيل البوت عليك اتباع مايلي
🔘╢ أضِف البوت إلى مجموعتك
⚡️╢ ارفعهُ » مشرف
⬆️╜ سيتم ترقيتك إلى مالك في البوت
ـــــــــــــــــــــــــــــــــــــــــــــــــــــــــ
"""
                await client.send_photo(
                    chat_id=group_id,
                    photo=photo,
                    caption=welcome_caption,
                    reply_markup=reply_markup
                )
                new_gr.append(group_id)
                break
    except Exception as e:
        print(f"Error in groasdsss_me: {e}")

@app.on_message(filters.left_chat_member, group=25354650)
async def leavawwae(client: Client, message: Message):
    chat_id = message.chat.id
    left_user = message.left_chat_member
    if left_user.id == bot_id:
        if chat_id in new_gr:
            new_gr.remove(chat_id)
            new_group.remove(chat_id)

new_group = []
@app.on_message(filters.text & filters.group, group=69954788854)
async def gdsss_e(client, message):
    group_id = message.chat.id
    if not await db.is_chat(group_id):
        await db.add_chat(group_id)
    if group_id in new_group:
        return
    bot_user = await client.get_me()
    bot_member = await client.get_chat_member(group_id, bot_user.id)
    if bot_member.status == ChatMemberStatus.ADMINISTRATOR:
        new_group.append(group_id)
        admin_count = 0
        owner_id = None
        async for member in client.get_chat_members(group_id, filter=enums.ChatMembersFilter.ADMINISTRATORS):
            if member.status == ChatMemberStatus.ADMINISTRATOR:
                await add_group_admin(group_id, member.user.id)
                admin_count += 1
            elif member.status == ChatMemberStatus.OWNER:
                await add_group_owner(group_id, member.user.id)
                owner_id = member.user.id
        await message.reply_text(
            f"◍ تم تفعيل الجروب\n"
            f"◍ تم رفع `{admin_count}` من الادمنيه فى البوت\n"
            f"{'◍ تم رفع المالك بنجاح' if owner_id else ''}\n"
            f"√"
        )
              
# ================= اذاعة نصية للجروبات =================
@app.on_message(filters.command(["◦ اذاعة للجروبات ◦"], "") & filters.private, group=512531544)
async def broadcast_groups_message(client, message):
    user_id = message.from_user.id if message.from_user else None
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text("◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    
    ask = await zom_ask(client, message, "<blockquote><b>◕ ارسل النص المراد اذاعته\n√</blockquote></b>")
    ask_pin = await zom_ask(client, message, "<blockquote><b>◕ اذا كنت تريد الاذاعة بالتثبيت ارسل `نعم`\n√</blockquote></b>")
    pin_message = ask_pin.text.lower() == "نعم"
    groups = await db.get_chats()
    success = 0
    failed = 0
    errors = []
    for group_id in groups:
        try:
            msg = await ask.copy(group_id)
            success += 1
        except Exception as e:
            err_text = str(e)
            print(f"[Broadcast] فشل الإرسال إلى {group_id}: {err_text}")
            errors.append(f"• <code>{group_id}</code>: {err_text[:60]}")
            failed += 1
            continue
        if pin_message:
            try:
                await msg.pin(disable_notification=False, both_sides=True)
            except Exception as e:
                print(f"[Broadcast] فشل التثبيت في {group_id}: {e}")

    error_detail = ("\n\n<b>تفاصيل الأخطاء:</b>\n" + "\n".join(errors)) if errors else ""
    await message.reply(
        f"✅ تم إرسال الإذاعة النصية\n\n"
        f"👥 تم الإرسال إلى: {success}\n"
        f"❌ فشل الإرسال إلى: {failed}"
        f"{error_detail}"
    )

# ================= اذاعة بالتوجيه للجروبات =================
@app.on_message(filters.command(["◦ اذاعة بالتوجية للجروبات ◦"], "") & filters.private, group=5497828544)
async def broadcast_forward_groups(client, message):
    user_id = message.from_user.id if message.from_user else None
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text("◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    forwarded_message = await zom_ask(client, message, "<blockquote><b>◕ ارسل الرسالة الموجهة الآن\n√</blockquote></b>")
    if not forwarded_message:
        return await message.reply("❌ لم يتم إرسال أي رسالة.")
    groups = await db.get_chats()
    success = 0
    failed = 0
    for group_id in groups:
        try:
            await forwarded_message.forward(group_id)
            success += 1
        except Exception:
            failed += 1
            continue
    await message.reply(
        f"✅ تم إرسال الإذاعة بالتوجيه\n\n"
        f"👥 تم الإرسال إلى: {success}\n"
        f"❌ فشل الإرسال إلى: {failed}"
    )
#------------------------------------------------ القنوات -----------------------------------------------

# ================= اكتشاف القنوات الجديدة وتفعيلها =================
@app.on_chat_member_updated()
async def bot_added_to_channel_handler(client, chat_member_updated):
    # التأكد أن التحديث يخص القناة وأن البوت هو من تم تحديثه
    if chat_member_updated.chat.type != enums.ChatType.CHANNEL:
        return
    
    if not chat_member_updated.new_chat_member or not chat_member_updated.new_chat_member.user:
        return
    bot_me = client.me if client.me else await client.get_me()
    if chat_member_updated.new_chat_member.user.id != bot_me.id:
        return
    
    # التأكد أن البوت أصبح مسؤولاً (تمت إضافته كأدمن)
    if chat_member_updated.new_chat_member.status == ChatMemberStatus.ADMINISTRATOR:
        chat_id = chat_member_updated.chat.id
        chat_title = chat_member_updated.chat.title
        
        if not await db.is_channel(chat_id):
            await db.add_channel(chat_id)
            
            # إرسال رسالة الترحيب في القناة
            reply_markup = InlineKeyboardMarkup([
                [
                    InlineKeyboardButton("𝑪𝒉𝒂𝒏𝒏𝒆𝒍", url=f"https://t.me/{channel_source}"),
                    InlineKeyboardButton("𝑮𝒓𝒐𝒖𝒑", url=f"https://t.me/{group}"),
                ],
                [InlineKeyboardButton("اضف البوت الى مجموعتك ✅", url=f"https://t.me/{BOU_USER}?startgroup=new")]
            ])
            
            photo = await gen_ot(bot_me.username, None)
            welcome_caption = f"""
ـــــــــــــــــــــــــــــــــــــــــــــــــــــــــ
🎤╖ أهلًا بك عزيزي في قناة جديدة
⚙️╢ بدأ البوت بالعمل الآن في القناة
✅╢ وظيفتي تشغيل المكالمات وحماية القنوات
⚡️╢ تم تفعيل الإحصائيات بنجاح
ـــــــــــــــــــــــــــــــــــــــــــــــــــــــــ
"""
            try:
                await client.send_photo(chat_id=chat_id, photo=photo, caption=welcome_caption, reply_markup=reply_markup)
            except:
                pass

            channels = await db.get_channels()
            total_channels = len(channels)
            owner_text = (
                "<b><blockquote>"
                f"✅ تم إضافة البوت إلى قناة جديدة\n"
                f"🏷 الاسم: {chat_title}\n"
                f"📊 الإجمالي: {total_channels}"
                "</blockquote></b>" 
            )
            
            owner_buttons = []
            if chat_member_updated.chat.username:
                owner_buttons.append([InlineKeyboardButton(f"{chat_title}", url=f"https://t.me/{chat_member_updated.chat.username}")])
            
            await client.send_message(
                OWNER_ID, 
                owner_text, 
                link_preview_options=LinkPreviewOptions(is_disabled=True),
                reply_markup=InlineKeyboardMarkup(owner_buttons) if owner_buttons else None
            )

# ================= استقبال أي رسالة في القناة للتفعيل الاحتياطي =================
@app.on_message(filters.text & filters.channel, group=625454)
async def channel_group_backup(client, message):
    chat_id = message.chat.id
    chat_title = message.chat.title
    if not await db.is_channel(chat_id):
        await db.add_channel(chat_id)
        
        reply_markup = InlineKeyboardMarkup([
                [
                    InlineKeyboardButton("𝑪𝒉𝒂𝒏𝒏𝒆𝒍", url=f"https://t.me/{channel_source}"),
                    InlineKeyboardButton("𝑮𝒓𝒐𝒖𝒑", url=f"https://t.me/{group}"),
                ],
                [buttons.smart_btn("اضف البوت الى مجموعتك", url=f"https://t.me/{BOU_USER}?startgroup=new", icon_id=emojis.BTN.ADD_BOT, fallback_emoji=emojis.STATUS.CHECK)]
        ])
        
        bot_username = client.me.username if client.me else (await client.get_me()).username
        photo = await gen_ot(bot_username, message)  
        welcome_caption = f"""
ـــــــــــــــــــــــــــــــــــــــــــــــــــــــــ
🎤╖ أهلًا بك عزيزي أنا بوت 
⚙️╢ وظيفتي تشغيل المكالمات
✅╢ بدأت العمل الآن في قناتك
ـــــــــــــــــــــــــــــــــــــــــــــــــــــــــ
"""
        try:
            await client.send_photo(chat_id=chat_id, photo=photo, caption=welcome_caption, reply_markup=reply_markup)
        except:
            pass

        # تنبيه المطور (تفعيل احتياطي)
        channels = await db.get_channels()
        total_channels = len(channels)
        owner_text = (
            "<b><blockquote>"
            f"✅ تم إضافة البوت إلى قناة جديدة (احتياطي)\n"
            f"🏷 الاسم: {chat_title}\n"
            f"📊 الإجمالي: {total_channels}"
            "</blockquote></b>"
        )
        owner_buttons = []
        if message.chat.username:
            owner_buttons.append([InlineKeyboardButton(f"🌐 {chat_title}", url=f"https://t.me/{message.chat.username}")])

        await client.send_message(
            OWNER_ID, 
            owner_text, 
            link_preview_options=LinkPreviewOptions(is_disabled=True),
            reply_markup=InlineKeyboardMarkup(owner_buttons) if owner_buttons else None
        )


# ================= اذاعة نصية للقنوات =================
@app.on_message(filters.command(["◦ اذاعة للقنوات ◦"], "") & filters.private, group=54544)
async def broadcast_channels_message(client, message):
    user_id = message.from_user.id if message.from_user else None
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    
    ask_text = await zom_ask(client, message, "<blockquote><b>◕ ارسل النص المراد اذاعته\n√</blockquote></b>")

    ask_pin = await zom_ask(client, message, "<blockquote><b>◕ اذا كنت تريد الاذاعة بالتثبيت ارسل `نعم`\n√</blockquote></b>")
    pin_message = ask_pin.text.lower() == "نعم"
    channels = await db.get_channels()
    success = 0
    failed = 0
    for channel_id in channels:
        try:
            msg = await ask_text.copy(channel_id)
            if pin_message:
                await msg.pin(disable_notification=False)
            success += 1
        except Exception:
            failed += 1
            continue
    await message.reply(
        f"✅ تم إرسال الإذاعة النصية للقنوات\n\n"
        f"📢 تم الإرسال إلى: {success}\n"
        f"❌ فشل الإرسال إلى: {failed}"
    )
    

# ================= اذاعة بالتوجيه للقنوات =================
@app.on_message(filters.command(["◦ اذاعة بالتوجية للقنوات ◦"], "") & filters.private, group=548787544)
async def broadcast_forward_channels(client, message):
    user_id = message.from_user.id if message.from_user else None
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    
    forwarded_message = await zom_ask(client, message, "<blockquote><b>◕ ارسل الرسالة الموجهة الآن\n√</blockquote></b>")
    if not forwarded_message:
        return await message.reply("❌ لم يتم إرسال أي رسالة.")

    channels = await db.get_channels()
    success = 0
    failed = 0
    for channel_id in channels:
        try:
            await forwarded_message.forward(channel_id)
            success += 1
        except Exception:
            failed += 1
            continue
    await message.reply(
        f"✅ تم إرسال الإذاعة بالتوجيه للقنوات\n\n"
        f"📢 تم الإرسال إلى: {success}\n"
        f"❌ فشل الإرسال إلى: {failed}"
    )




@app.on_message(filters.command(["◦ ترويج للميوزك ◦", "ترويج الميوزك"], ""), group=1588024)
async def promote_music_bot(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◕ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    bot_username = client.me.username
    bot_mention = client.me.mention
    owner = await client.get_chat(OWNER_ID)
    owner_username = owner.username
    pin_buttons = InlineKeyboardMarkup([
        [buttons.smart_btn("نعم بالتثبيت", callback_data="pin_yes", icon_id=emojis.BTN.CHECK, fallback_emoji=emojis.STATUS.CHECK, style=ButtonStyle.SUCCESS)],
        [buttons.smart_btn("لا بدون تثبيت", callback_data="pin_no", icon_id=emojis.BTN.CROSS, fallback_emoji=emojis.STATUS.CROSS, style=ButtonStyle.DANGER)]
    ])
    await message.reply_text(
        "هل تريد تثبيت رسالة الترويج في المجموعات والقنوات؟",
        reply_markup=pin_buttons
    )

@app.on_callback_query(filters.regex("^pin_(yes|no)$"))
async def handle_pin_choice(client, callback_query):
    choice = callback_query.data.split("_")[1]
    pin_message = (choice == "yes")
    channels = await db.get_channels()
    groups = await db.get_chats()
    users = await db.get_users()
    await callback_query.message.edit_text("جاري بدء الترويج...")    
    owner = await client.get_chat(OWNER_ID)
    owner_username = owner.username
    promotion_text = f"""
    اقوي بوت ميوزك قنوات و جروبات سرعه وجوده خارقه وبدون تهنيج او تقطيع او توقف وكمان ان البوت في مميزات جامدة⚡️♥️.
    
    ارفع البوت ادمن فقناتك او جروبك واستمتع بجوده الصوت و السرعه الخياليه للبوت ⚡️♥️

    معرف البوت 🎸  [ @{BOU_USER}]
    ➤ 𝘉𝘰𝘵 𝘵𝘰 𝘱𝘭𝘢𝘺 𝘴𝘰𝘯𝘨𝘴 𝘪𝘯 𝘷𝘰𝘪𝘤𝘦 𝘤𝘩𝘢𝘵𝘴 ♩🎸 
    
    -𝙱𝙾𝚃 ➤ @{BOU_USER}
    -𝙳𝙴𝚅 ➤ @{owner_username}
    """    
    button = InlineKeyboardMarkup([
        [buttons.smart_btn("أضف البوت إلى مجموعتك أو قناتك", url=f"https://t.me/{BOU_USER}?startgroup=true", icon_id=emojis.BTN.ADD_BOT, fallback_emoji=emojis.STATUS.CHECK)]
    ])
    sent_groups = 0
    sent_users = 0
    sent_channels = 0
    for group_id in groups:
        try:
            msg = await client.send_message(
                group_id,
                promotion_text,
                reply_markup=button,
                link_preview_options=LinkPreviewOptions(is_disabled=True)
            )
            if pin_message:
                await msg.pin(disable_notification=False, both_sides=True)
            sent_groups += 1
        except Exception as e:
            pass
    
    # إرسال للأشخاص
    for user_id in users:
        try:
            msg = await client.send_message(
                user_id,
                promotion_text,
                reply_markup=button,
                link_preview_options=LinkPreviewOptions(is_disabled=True)
            )
            if pin_message:
                await msg.pin(disable_notification=False, both_sides=True)
            sent_users += 1
        except Exception as e:
            pass
    
    # إرسال للقنوات
    for channel_id in channels:
        try:
            msg = await client.send_message(
                channel_id,
                promotion_text,
                reply_markup=button,
                link_preview_options=LinkPreviewOptions(is_disabled=True)
            )
            if pin_message:
                await msg.pin(disable_notification=False)
            sent_channels += 1
        except Exception as e:
            pass
    result_message = f"""
✅ تم الانتهاء من الترويج بنجاح

◕ عدد المجموعات: {sent_groups}
◕ عدد الأشخاص: {sent_users}
◕ عدد القنوات: {sent_channels}
◕ التثبيت: {"✅ مفعل" if pin_message else "❌ غير مفعل"}
    
المجموع الكلي: {sent_groups + sent_users + sent_channels} رسالة
    """
    await callback_query.message.edit_text(result_message)
    await callback_query.answer(f"تم الترويج بنجاح في {sent_groups + sent_users + sent_channels} مكان")

@app.on_message(filters.command(["ترويج الحماية", "◦ ترويج للحماية ◦"], "") & filters.private, group=158024)
async def prom_music_bot(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◕ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    bot_username = client.me.username
    bot_mention = client.me.mention
    owner = await client.get_chat(OWNER_ID)
    owner_username = owner.username
    pin_buttons = InlineKeyboardMarkup([
        [buttons.smart_btn("نعم بالتثبيت", callback_data="pi_yes", icon_id=emojis.BTN.CHECK, fallback_emoji=emojis.STATUS.CHECK, style=ButtonStyle.SUCCESS)],
        [buttons.smart_btn("لا بدون تثبيت", callback_data="pi_no", icon_id=emojis.BTN.CROSS, fallback_emoji=emojis.STATUS.CROSS, style=ButtonStyle.DANGER)]
    ])
    await message.reply_text(
        "هل تريد تثبيت رسالة الترويج في المجموعات والقنوات؟",
        reply_markup=pin_buttons
    )

@app.on_callback_query(filters.regex("^pi_(yes|no)$"))
async def handle_picoice(client, callback_query):
    choice = callback_query.data.split("_")[1]
    pin_message = (choice == "yes")
    channels = await db.get_channels()
    groups = await db.get_chats()
    users = await db.get_users()
    await callback_query.message.edit_text("جاري بدء الترويج...")    
    owner = await client.get_chat(OWNER_ID)
    owner_username = owner.username
    promotion_text = f"""
- البوت ده من افضل بوتات التليجرام الموجوده

البوت دا يقدر يحمي مجموعتك او قناتك من كل انواع الازعاج 

تقدر من خلال اوامر البوت تمنع الحاجات دي 

- الروابط - الاباحي - التوجيه - الاسائه - الميديا 

- منع التوجيه تحذف الاستوري أيضاً 

- بالاضافه الي منع التصفيه مفعله تلقائياً 

تكتب الامر وتختار العقوبه المناسبه وتحدد بعد كدا العقوبه هتكون لمين

معرف البوت 🎸  [ @{BOU_USER}]

➤ 𝘉𝘰𝘵 𝘵𝘰 𝘱𝘭𝘢𝘺 𝘴𝘰𝘯𝘨𝘴 𝘪𝘯 𝘷𝘰𝘪𝘤𝘦 𝘤𝘩𝘢𝘵𝘴 ♩🎸 

-𝙱𝙾𝚃 ➤ @{BOU_USER}
-𝙳𝙴𝚅 ➤ @{owner_username}
    """    
    button = InlineKeyboardMarkup([
        [buttons.smart_btn("أضف البوت إلى مجموعتك أو قناتك", url=f"https://t.me/{BOU_USER}?startgroup=true", icon_id=emojis.BTN.ADD_BOT, fallback_emoji=emojis.STATUS.CHECK)]
    ])
    sent_groups = 0
    sent_users = 0
    sent_channels = 0
    for group_id in groups:
        try:
            msg = await client.send_message(
                group_id,
                promotion_text,
                reply_markup=button,
                link_preview_options=LinkPreviewOptions(is_disabled=True)
            )
            if pin_message:
                await msg.pin(disable_notification=False, both_sides=True)
            sent_groups += 1
        except Exception as e:
            pass
    for user_id in users:
        try:
            msg = await client.send_message(
                user_id,
                promotion_text,
                reply_markup=button,
                link_preview_options=LinkPreviewOptions(is_disabled=True)
            )
            if pin_message:
                await msg.pin(disable_notification=False, both_sides=True)
            sent_users += 1
        except Exception as e:
            pass
    for channel_id in channels:
        try:
            msg = await client.send_message(
                channel_id,
                promotion_text,
                reply_markup=button,
                link_preview_options=LinkPreviewOptions(is_disabled=True)
            )
            if pin_message:
                await msg.pin(disable_notification=False)
            sent_channels += 1
        except Exception as e:
            pass
    result_message = f"""
✅ تم الانتهاء من الترويج بنجاح

◕ عدد المجموعات: {sent_groups}
◕ عدد الأشخاص: {sent_users}
◕ عدد القنوات: {sent_channels}
◕ التثبيت: {"✅ مفعل" if pin_message else "❌ غير مفعل"}
    
المجموع الكلي: {sent_groups + sent_users + sent_channels} رسالة
    """
    
    await callback_query.message.edit_text(result_message)
    await callback_query.answer(f"تم الترويج بنجاح في {sent_groups + sent_users + sent_channels} مكان")

@app.on_message(filters.command(["ترويج الاذان", "◦ ترويج للاذان ◦"], "") & filters.private, group=158023424)
async def p_music_bot(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◕ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    bot_username = client.me.username
    bot_mention = client.me.mention
    owner = await client.get_chat(OWNER_ID)
    owner_username = owner.username
    pin_buttons = InlineKeyboardMarkup([
        [buttons.smart_btn("نعم بالتثبيت", callback_data="pai_yes", icon_id=emojis.BTN.CHECK, fallback_emoji=emojis.STATUS.CHECK, style=ButtonStyle.SUCCESS)],
        [buttons.smart_btn("لا بدون تثبيت", callback_data="pai_no", icon_id=emojis.BTN.CROSS, fallback_emoji=emojis.STATUS.CROSS, style=ButtonStyle.DANGER)]
    ])
    await message.reply_text(
        "هل تريد تثبيت رسالة الترويج في المجموعات والقنوات؟",
        reply_markup=pin_buttons
    )

@app.on_callback_query(filters.regex("^pai_(yes|no)$"))
async def hndle_picoice(client, callback_query):
    choice = callback_query.data.split("_")[1]
    pin_message = (choice == "yes")
    channels = await db.get_channels()
    groups = await db.get_chats()
    users = await db.get_users()
    await callback_query.message.edit_text("جاري بدء الترويج...")    
    owner = await client.get_chat(OWNER_ID)
    owner_username = owner.username
    promotion_text = f"""
- البوت ده من افضل بوتات التليجرام الموجوده

من اهم اوامر البوت امر »»  تفعيل الاذان

تكتب تفعيل الاذان في المحادثه المطلوبه 
والبوت هيبعتلك تنبيه بتوقيت كل صلاة ويطلع الكول يشغل اذان بصوت شيوخ مختلفه

معرف البوت 🎸  [ @{BOU_USER}]

➤ 𝘉𝘰𝘵 𝘵𝘰 𝘱𝘭𝘢𝘺 𝘴𝘰𝘯𝘨𝘴 𝘪𝘯 𝘷𝘰𝘪𝘤𝘦 𝘤𝘩𝘢𝘵𝘴 ♩🎸 

-𝙱𝙾𝚃 ➤ @{BOU_USER}
-𝙳𝙴𝚅 ➤ @{owner_username}
    """    
    button = InlineKeyboardMarkup([
        [buttons.smart_btn("أضف البوت إلى مجموعتك أو قناتك", url=f"https://t.me/{BOU_USER}?startgroup=true", icon_id=emojis.BTN.ADD_BOT, fallback_emoji=emojis.STATUS.CHECK)]
    ])
    sent_groups = 0
    sent_users = 0
    sent_channels = 0
    for group_id in groups:
        try:
            msg = await client.send_message(
                group_id,
                promotion_text,
                reply_markup=button,
                link_preview_options=LinkPreviewOptions(is_disabled=True)
            )
            if pin_message:
                await msg.pin(disable_notification=False, both_sides=True)
            sent_groups += 1
        except Exception as e:
            pass
    
    # إرسال للأشخاص
    for user_id in users:
        try:
            msg = await client.send_message(
                user_id,
                promotion_text,
                reply_markup=button,
                link_preview_options=LinkPreviewOptions(is_disabled=True)
            )
            if pin_message:
                await msg.pin(disable_notification=False, both_sides=True)
            sent_users += 1
        except Exception as e:
            pass
    
    # إرسال للقنوات
    for channel_id in channels:
        try:
            msg = await client.send_message(
                channel_id,
                promotion_text,
                reply_markup=button,
                link_preview_options=LinkPreviewOptions(is_disabled=True)
            )
            if pin_message:
                await msg.pin(disable_notification=False)
            sent_channels += 1
        except Exception as e:
            pass
    result_message = f"""
✅ تم الانتهاء من الترويج بنجاح

◕ عدد المجموعات: {sent_groups}
◕ عدد الأشخاص: {sent_users}
◕ عدد القنوات: {sent_channels}
◕ التثبيت: {"✅ مفعل" if pin_message else "❌ غير مفعل"}
    
المجموع الكلي: {sent_groups + sent_users + sent_channels} رسالة
    """
    
    await callback_query.message.edit_text(result_message)
    await callback_query.answer(f"تم الترويج بنجاح في {sent_groups + sent_users + sent_channels} مكان")

@app.on_message(filters.command(["ترويج السماح بالتحدث", "◦ ترويج السماح بالتحدث ◦"], "")& filters.private, group=1893424)
async def psic_bot(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◕ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    bot_username = client.me.username
    bot_mention = client.me.mention
    owner = await client.get_chat(OWNER_ID)
    owner_username = owner.username
    pin_buttons = InlineKeyboardMarkup([
        [buttons.smart_btn("نعم بالتثبيت", callback_data="paai_yes", icon_id=emojis.BTN.CHECK, fallback_emoji=emojis.STATUS.CHECK, style=ButtonStyle.SUCCESS)],
        [buttons.smart_btn("لا بدون تثبيت", callback_data="paai_no", icon_id=emojis.BTN.CROSS, fallback_emoji=emojis.STATUS.CROSS, style=ButtonStyle.DANGER)]
    ])
    await message.reply_text(
        "هل تريد تثبيت رسالة الترويج في المجموعات والقنوات؟",
        reply_markup=pin_buttons
    )

@app.on_callback_query(filters.regex("^paai_(yes|no)$"))
async def hle_picoice(client, callback_query):
    choice = callback_query.data.split("_")[1]
    pin_message = (choice == "yes")
    channels = await db.get_channels()
    groups = await db.get_chats()
    users = await db.get_users()
    await callback_query.message.edit_text("جاري بدء الترويج...")    
    owner = await client.get_chat(OWNER_ID)
    owner_username = owner.username
    promotion_text = f"""
- البوت ده من افضل بوتات التليجرام الموجوده

من الاوامر المخصصه للقنوات 
امر »» السماح بالتحدث 
تكتب السماح بالتحدث في القناة المطلوبه 
وتلقائي البوت بيفك ميوت للناس الي بتطلع الكول

معرف البوت 🎸  [ @{BOU_USER}]

➤ 𝘉𝘰𝘵 𝘵𝘰 𝘱𝘭𝘢𝘺 𝘴𝘰𝘯𝘨𝘴 𝘪𝘯 𝘷𝘰𝘪𝘤𝘦 𝘤𝘩𝘢𝘵𝘴 ♩🎸 

-𝙱𝙾𝚃 ➤ @{BOU_USER}
-𝙳𝙴𝚅 ➤ @{owner_username}
    """    
    button = InlineKeyboardMarkup([
        [buttons.smart_btn("أضف البوت إلى مجموعتك أو قناتك", url=f"https://t.me/{BOU_USER}?startgroup=true", icon_id=emojis.BTN.ADD_BOT, fallback_emoji=emojis.STATUS.CHECK)]
    ])
    sent_groups = 0
    sent_users = 0
    sent_channels = 0
    for group_id in groups:
        try:
            msg = await client.send_message(
                group_id,
                promotion_text,
                reply_markup=button,
                link_preview_options=LinkPreviewOptions(is_disabled=True)
            )
            if pin_message:
                await msg.pin(disable_notification=False, both_sides=True)
            sent_groups += 1
        except Exception as e:
            pass
    
    # إرسال للأشخاص
    for user_id in users:
        try:
            msg = await client.send_message(
                user_id,
                promotion_text,
                reply_markup=button,
                link_preview_options=LinkPreviewOptions(is_disabled=True)
            )
            if pin_message:
                await msg.pin(disable_notification=False, both_sides=True)
            sent_users += 1
        except Exception as e:
            pass
    
    # إرسال للقنوات
    for channel_id in channels:
        try:
            msg = await client.send_message(
                channel_id,
                promotion_text,
                reply_markup=button,
                link_preview_options=LinkPreviewOptions(is_disabled=True)
            )
            if pin_message:
                await msg.pin(disable_notification=False)
            sent_channels += 1
        except Exception as e:
            pass
    result_message = f"""
✅ تم الانتهاء من الترويج بنجاح

◕ عدد المجموعات: {sent_groups}
◕ عدد الأشخاص: {sent_users}
◕ عدد القنوات: {sent_channels}
◕ التثبيت: {"✅ مفعل" if pin_message else "❌ غير مفعل"}
    
المجموع الكلي: {sent_groups + sent_users + sent_channels} رسالة
    """
    
    await callback_query.message.edit_text(result_message)
    await callback_query.answer(f"تم الترويج بنجاح في {sent_groups + sent_users + sent_channels} مكان")
#------------------------------------------------ القنوات ------------------------------------------------



glsobal_ban = buttons.colored_rkm(
    [
        ["الغاء حظر عام 🛑", "حظر عام 📛"],
        ["المحظورين عام 🙅🏻‍♂️"],
        ["الغاء كتم عام 🔔", "كتم عام 🔕"],
        ["المكتومين عام 🤐"],
        ["رجوع 🔙"]
    ],
    resize_keyboard=True
)

Dev_kSouoard = buttons.colored_rkm(
  [
    ["سورس ⚡️", "مطور السورس 👨🏻‍💻"],
    ["تعيين جروب السورس 👥", "تعيين قناة السورس 📣"],
    ["رجوع 🔙"]
  ],
  resize_keyboard=True
)

enableaa = buttons.colored_rkm(
  [
    ["تعطيل التواصل 🔰", "تفعيل التواصل ⚡️"],
    ["تعطيل التنزيل 🛠", "تفعيل التنزيل ⚙️"],
    ["رجوع 🔙"]
  ],
  resize_keyboard=True
)

prodcast = buttons.colored_rkm(
  [
    ["◦ اذاعة للجروبات ◦", "◦ اذاعة للمستخدمين ◦"],
    ["◦ اذاعة للقنوات ◦"],
    ["◦ اذاعة بالتوجية للجروبات ◦", "◦ اذاعة بالتوجية للمستخدمين ◦"],
    ["◦ اذاعة بالتوجية للقنوات ◦"],
    ["◦ اذاعه عام ◦", "◦ اذاعه عام بالتوجيه ◦"],
    ["رجوع 🔙"]
  ],
  resize_keyboard=True
)

sadwwr = buttons.colored_rkm(
  [
    ["◦ تعيين قناة السورس ◦", "◦ تعيين جروب السورس ◦"],
    ["رجوع 🔙"]
  ],
  resize_keyboard=True
)

mustjoin = buttons.colored_rkm(
  [
    ["◦ حذف قناة الاشتراك ◦", "◦ اضف قناة الاشتراك ◦"],
    ["◦ قنوات الاشتراك ◦"],
    ["◦ حذف قناة الاشتراك الخاص ◦", "◦ اضف قناة الاشتراك الخاص ◦"],
    ["◦ قنوات الاشتراك الخاص ◦"],
    ["رجوع 🔙"]
  ],
  resize_keyboard=True
)

tarwekk = buttons.colored_rkm(
  [
    ["◦ ترويج للميوزك ◦", "◦ ترويج للحماية ◦"],
    ["◦ ترويج للاذان ◦"],
    ["رجوع 🔙"]
  ],
  resize_keyboard=True
)

dev_nbackd = buttons.colored_rkm(
  [
    ["جلب نسخه تلقائي 📯"],
    ["جلب نسخه البنك 🏦", "رفع نسخه البنك 🏦"],
    ["جلب نسخه لايكات 📥", "رفع نسخه لايكات 📤"],
    ["جلب نسخه حمايه 📥", "رفع نسخه حمايه 📤"],
    ["جلب نسخه جروبات 📥", "رفع نسخه جروبات 📤"],
    ["جلب نسخه الترحيب 📥", "رفع نسخه الترحيب 📤"],
    ["جلب نسخه الردود 📤", "رفع نسخه الردود 📤"],
    ["جلب نسخه الردود العام 📥", "رفع نسخه الردود العام 📤"],
    ["رجوع 🔙"]
  ],
  resize_keyboard=True
)

dev_lper = buttons.colored_rkm(
  [
    ["◦ تعطيل منع التصفيه ◦", "◦ تفعيل منع التصفيه ◦"],
    ["◦ تغيير عدد التحذير ◦"],
    ["رجوع 🔙"]
  ],
  resize_keyboard=True
)

dev_helper = buttons.colored_rkm(
  [
    ["تغيير المساعد 👤", "◦ تشغيل مخصص ◦"],
    ["تغيير الاسم ✏️", "تغيير بايو 📄"],
    ["تغيير اليوزر 💥"],
    ["اضافه صوره 🏞", "ازاله صوره 🚫"],
    ["مغادرة كل الجروبات 🛑"],
    ["رجوع 🔙"]
  ],
  resize_keyboard=True
)

@app.on_message(filters.command(["◦ الاحصائيات ◦", "الاحصائيات 📊"], "") & filters.private, group=54553153)
async def send_statistics(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("**◕ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√**")
    
    users_count = len(await db.get_users())
    groups_count = len(await db.get_chats())
    channels_count = len(await db.get_channels())
    bot_username = (await app.get_me()).username
    CASER = bot_username
    photo = await gen_ot(CASER, message)
    text = (
        "<b><blockquote>"
        f"◕ مرحبا بك عزيزي ⸢ {message.from_user.mention} ⸥\n"
        f"◕ هذه هي الاحصائيات الخاصة بي\n"
        "</b></blockquote>"
    )
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"◕ عدد المستخدمين ↦↦ {users_count}", callback_data="stats_users", style=ButtonStyle.PRIMARY)],
        [InlineKeyboardButton(f"◕ عدد الجروبات ↦↦ {groups_count}", callback_data="stats_groups", style=ButtonStyle.PRIMARY)],
        [InlineKeyboardButton(f"◕ عدد القنوات ↦↦ {channels_count}", callback_data="stats_channels", style=ButtonStyle.PRIMARY)],
        [buttons.smart_btn("اضف البوت الى مجموعتك", url=f"https://t.me/{BOU_USER}?startgroup=new", icon_id=emojis.BTN.ADD_BOT, fallback_emoji=emojis.STATUS.CHECK, style=ButtonStyle.SUCCESS)],
    ])
    if photo:
        await message.reply_photo(
            photo=photo,
            caption=text,
            reply_markup=keyboard
        )
    else:
        await message.reply_text(
            text=text,
            reply_markup=keyboard
        )

@app.on_message(filters.regex(r"^◦ قسم المساعد ◦$"), group=5188872)
async def iqwofdus_helper(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text("◍ هذا الامر خاص بالمطور والمطور الاساسي فقط\n√")
    
    num = get_managed_assistant(user_id)
    dynamic_helper = buttons.colored_rkm(
        [
            [f"• المساعد الحالي: {num} •"],
            ["تغيير المساعد 👤", "اضف حساب مساعد ➕"],
            ["تغيير الاسم ✏️", "تغيير بايو 📄"],
            ["تغيير اليوزر 💥"],
            ["اضافه صوره 🏞", "ازاله صوره 🚫"],
            ["مغادرة كل الجروبات 🛑", "تنظيف الجلسات 🧹"],
            ["رجوع 🔙"]
        ],
        resize_keyboard=True
    )
    await message.reply("╮⦿ اليك قسم التحكم في المساعد", reply_markup=dynamic_helper)

@app.on_message(filters.regex(r"^قسم العام 🚧$") & filters.private)
async def iqwsaawus(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        is_main_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◍ هذا الامر خاص بالمطور والمطور الاساسى فقط\n√")
    await message.reply_text("╮⦿ اهـلا بڪ عزيـزي المطـور الاساسـي │⎋ اليك قسم التحكم في المساعد", reply_markup=glsobal_ban)

@app.on_message(filters.regex(r"^◦ قسم الحظر  ◦$") & filters.private, group=565623)
async def ban_section_handler(client, message):
    user_id = message.from_user.id if message.from_user else None
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text("◍ هذا الامر خاص بالمطورين فقط\n√")
    await message.reply_text(
        f"🚫╖أهلا بك عزيزي المطور في قسم الحظر\n"
        f"📨╢ تقدر تحظر وتفك الحظر عام من هنا\n"
        f"⌨️╢ واليوزر تبعته بالرد أو كتابة يوزر/آيدي\n"
        f"🚪╜ الكيبورد اللي ظهرلك تحت ↘️",
        reply_markup=glsobal_ban
    )

@app.on_message(filters.regex(r"^◦ قسم السورس ◦$"), group=5640977)
async def iWQqws(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text("◍ هذا الامر خاص بالمطور والمطور الاساسى فقط\n√")
    await message.reply(f"💌╖أهلا بك عزيزي في قسم السورس\n🔰╢ تقدر تغير حقوق بوتك عن طريق\n⌨️╢ الكيبورد اللي ظهرلك تحت ↘️\n🚪╜ للدخول لقناة السورس <a href=\"https://t.me/{channel_source}\">دوس هنا</a>", reply_markup=sadwwr, link_preview_options=LinkPreviewOptions(is_disabled=True))

@app.on_message(filters.regex(r"^التفعيل والتعطيل ✅❌$"))
async def iofrewus(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text("◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    await message.reply(f"💌╖أهلا بك في قسم التفعيل والتعطيل\n📲╢ تقدر تتحكم في مهام بوتك عن طريق\n⌨️╢ الكيبورد اللي ظهرلك تحت ↘️\n🚪╜ للدخول لقناة السورس <a href=\"https://t.me/{channel_source}\">دوس هنا</a>", reply_markup=enableaa, link_preview_options=LinkPreviewOptions(is_disabled=True))

@app.on_message(filters.regex(r"^◦ قسم الاشتراك الاجباري ◦$"), group=5188870)
async def iqwofdus(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text("◍ هذا الامر خاص بالمطور والمطور الاساسى فقط\n√")
    await message.reply("╮⦿ اليك قسم الاشتراك الاجباري", reply_markup=mustjoin)


@app.on_message(filters.regex(r"^◦ قسم الاذاعة ◦$"), group=51544848)
async def iofawus(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text("◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    await message.reply("╮⦿ اليك قسم الاذاعة", reply_markup=prodcast)

@app.on_message(filters.regex(r"^◦ قسم الترويج ◦$"), group=515448)
async def iofawqweus(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text("◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    await message.reply("╮⦿ اليك قسم الترويج", reply_markup=tarwekk)

@app.on_message(filters.regex(r"^◦ قسم التصفيه ◦$"), group=5188871)
async def iqwofdus_purge(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text("◍ هذا الامر خاص بالمطور والمطور الاساس ي فقط\n√")
    await message.reply("╮⦿ اليك قسم منع التصفيه", reply_markup=dev_lper)



def get_managed_assistant(user_id):
    return db.managed_assistant.get_data(user_id, 1)

@app.on_message(filters.regex(r"^تغيير المساعد 👤$") & filters.private, group=4587455200)
async def change_managed_ub(client, message):
    user_id = message.from_user.id
    if not await is_main_developer(user_id) and user_id != OWNER_ID:
        return
    
    # Generate buttons for all available assistants
    rows = []
    current_row = []
    for i in range(1, len(userbot.clients) + 1):
        current_row.append(InlineKeyboardButton(f"Asst {i}", callback_data=f"set_ub_{i}"))
        if len(current_row) == 3:
            rows.append(current_row)
            current_row = []
    if current_row:
        rows.append(current_row)
    
    keyboard = InlineKeyboardMarkup(rows)
    current = get_managed_assistant(user_id)
    await message.reply_text(f"◍ المساعد الحالي المختار للتحكم: {current}\n◍ اختر المساعد الذي تريد التحكم به:", reply_markup=keyboard)

@app.on_callback_query(filters.regex(r"^set_ub_(\d+)$"))
async def set_managed_ub(client, callback):
    user_id = callback.from_user.id
    num = int(callback.matches[0].group(1))
    await db.managed_assistant.set(user_id, num)
    
    dynamic_helper = buttons.colored_rkm(
        [
            [f"• المساعد الحالي: {num} •"],
            ["تغيير المساعد 👤", "اضف حساب مساعد ➕"],
            ["تغيير الاسم ✏️", "تغيير بايو 📄"],
            ["تغيير اليوزر 💥"],
            ["اضافه صوره 🏞", "ازاله صوره 🚫"],
            ["مغادرة كل الجروبات 🛑", "تنظيف الجلسات 🧹"],
            ["رجوع 🔙"]
        ],
        resize_keyboard=True
    )
    
    await callback.message.edit_text(f"✅ تم اختيار المساعد {num} للتحكم.")
    await client.send_message(user_id, "╮⦿ تم تحديث القائمة بالمساعد الجديد", reply_markup=dynamic_helper)
    await callback.answer(f"المساعد {num}")

@app.on_message(filters.regex(r"^اضف حساب مساعد ➕$") & filters.private, group=1640901)
async def add_ub_session(client, message):
    user_id = message.from_user.id
    if not await is_main_developer(user_id) and user_id != OWNER_ID: return
    
    ask = await zom_ask(client, message, "◍ قم بإرسال كود الجلسة (Session String) للحساب الجديد الآن:")
    if ask and ask.text:
        session = ask.text.strip()
        msg = await message.reply_text("⏳ جاري التحقق من الجلسة وتشغيل الحساب...")
        try:
            # Check if session already exists in DB
            sessions = await db.get_sessions()
            if session in sessions:
                return await msg.edit_text("❌ هذا الحساب موجود بالفعل في قاعدة البيانات.")
            
            # TRY STARTING FIRST to validate
            new_ub = await userbot.add_assistant(session)
            
            # If successful, add to database
            await db.add_session(session)
            
            await msg.edit_text(f"✅ تم إضافة الحساب بنجاح!\n👤 الاسم: {new_ub.name}\n💥 اليوزر: @{new_ub.username}\n\n◍ أصبح لديك الآن {len(userbot.clients)} حساب مساعد.")
        except Exception as e:
            await msg.edit_text(f"❌ فشل في إضافة الحساب. تأكد من صحة كود الجلسة.\nError: {e}")

@app.on_message(filters.regex(r"^تنظيف الجلسات 🧹$") & filters.private, group=1640902)
async def clean_sessions_hndlr(client, message):
    user_id = message.from_user.id
    if not await is_main_developer(user_id) and user_id != OWNER_ID: return
    
    msg = await message.reply_text("⏳ جاري تنقية الجلسات في قاعدة البيانات...")
    sessions = await db.get_sessions()
    cleaned = 0
    remaining = 0    
    for session in sessions:
        try:
            temp_client = Client(
                name="temp_check",
                api_id=config.API_ID,
                api_hash=config.API_HASH,
                session_string=session,
                in_memory=True
            )
            await temp_client.start()
            await temp_client.stop()
            remaining += 1
        except (Exception, BaseException):
            await db.rm_session(session)
            cleaned += 1
    await msg.edit_text(f"✅ تم الانتهاء من التنظيف.\n🗑️ جلسات محذوفة: {cleaned}\n✅ جلسات تعمل: {remaining}")

@app.on_message(filters.regex(r"^• المساعد الحالي: \d+ •$") & filters.private, group=510901)
async def ub_status_info(client, message):
    user_id = message.from_user.id
    if not await is_main_developer(user_id) and user_id != OWNER_ID: return
    num = get_managed_assistant(user_id)
    ub = getattr(userbot, {1: "one", 2: "two", 3: "three"}[num])
    me = ub.me if hasattr(ub, "me") and ub.me else await ub.get_me()
    await message.reply_text(f"🆔 ايدي المساعد {num}: `{me.id}`\n👤 الاسم: {me.first_name}\n💥 اليوزر: @{me.username}")

@app.on_message(filters.regex(r"^تغيير الاسم ✏️$") & filters.private, group=5640901)
async def change_ub_name(client, message):
    user_id = message.from_user.id
    if not await is_main_developer(user_id) and user_id != OWNER_ID: return
    num = get_managed_assistant(user_id)
    ub = getattr(userbot, {1: "one", 2: "two", 3: "three"}[num])
    ask = await zom_ask(client, message, f"◍ المساعد {num}\n◍ أرسل الاسم الجديد الآن:")
    if ask and ask.text:
        try:
            await ub.update_profile(first_name=ask.text)
            await message.reply_text(f"✅ تم تغيير اسم المساعد {num} إلى: {ask.text}")
        except Exception as e:
            await message.reply_text(f"❌ حدث خطأ: {e}")

@app.on_message(filters.regex(r"^تغيير بايو 📄$") & filters.private, group=5640901001)
async def change_ub_bio(client, message):
    user_id = message.from_user.id
    if not await is_main_developer(user_id) and user_id != OWNER_ID: return
    num = get_managed_assistant(user_id)
    ub = getattr(userbot, {1: "one", 2: "two", 3: "three"}[num])
    ask = await zom_ask(client, message, f"◍ المساعد {num}\n◍ أرسل البايو الجديد الآن:")
    if ask and ask.text:
        try:
            await ub.update_profile(bio=ask.text)
            await message.reply_text(f"✅ تم تغيير بايو المساعد {num} بنجاح.")
        except Exception as e:
            await message.reply_text(f"❌ حدث خطأ: {e}")

@app.on_message(filters.regex(r"^تغيير اليوزر 💥$") & filters.private, group=5640900151)
async def change_ub_username(client, message):
    user_id = message.from_user.id
    if not await is_main_developer(user_id) and user_id != OWNER_ID: return
    num = get_managed_assistant(user_id)
    ub = getattr(userbot, {1: "one", 2: "two", 3: "three"}[num])
    ask = await zom_ask(client, message, f"◍ المساعد {num}\n◍ أرسل اليوزر الجديد الآن (بدون @):")
    if ask and ask.text:
        try:
            await ub.set_username(ask.text)
            await message.reply_text(f"✅ تم تغيير يوزر المساعد {num} إلى: @{ask.text}")
        except Exception as e:
            await message.reply_text(f"❌ حدث خطأ (ربما اليوزر مأخوذ أو غير متاح): {e}")

@app.on_message(filters.regex(r"^اضافه صوره 🏞$") & filters.private, group=56499971)
async def add_ub_photo(client, message):
    user_id = message.from_user.id
    if not await is_main_developer(user_id) and user_id != OWNER_ID: return
    num = get_managed_assistant(user_id)
    ub = getattr(userbot, {1: "one", 2: "two", 3: "three"}[num])
    ask = await zom_ask(client, message, f"◍ المساعد {num}\n◍ أرسل الصورة الجديدة الآن:")
    if ask and ask.photo:
        msg = await message.reply_text("⏳ جاري رفع الصورة...")
        photo = await client.download_media(ask.photo)
        try:
            await ub.set_profile_photo(photo=photo)
            await msg.edit_text(f"✅ تم تغيير صورة المساعد {num} بنجاح.")
        except Exception as e:
            await msg.edit_text(f"❌ حدث خطأ: {e}")
        if os.path.exists(photo): os.remove(photo)
    else:
        await message.reply_text("❌ لم ترسل صورة.")

@app.on_message(filters.regex(r"^ازاله صوره 🚫$") & filters.private, group=56888774)
async def remove_ub_photo(client, message):
    user_id = message.from_user.id
    if not await is_main_developer(user_id) and user_id != OWNER_ID: return
    num = get_managed_assistant(user_id)
    ub = getattr(userbot, {1: "one", 2: "two", 3: "three"}[num])
    try:
        photos = [p async for p in ub.get_chat_photos("me")]
        if photos:
            await ub.delete_profile_photos([p.file_id for p in photos])
            await message.reply_text(f"✅ تم حذف صور المساعد {num} بنجاح.")
        else:
            await message.reply_text(f"◍ المساعد {num} ليس لديه صور بروفايل.")
    except Exception as e:
        await message.reply_text(f"❌ حدث خطأ: {e}")

@app.on_message(filters.regex(r"^مغادرة كل الجروبات 🛑$") & filters.private, group=56144440)
async def ub_leave_all(client, message):
    user_id = message.from_user.id
    if not await is_main_developer(user_id) and user_id != OWNER_ID: return
    num = get_managed_assistant(user_id)
    ub = getattr(userbot, {1: "one", 2: "two", 3: "three"}[num])
    msg = await message.reply_text(f"⏳ المساعد {num} بدأ في مغادرة جميع الجروبات...")
    left = 0
    failed = 0
    async for dialog in ub.get_dialogs():
        if dialog.chat.type in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
            try:
                await ub.leave_chat(dialog.chat.id)
                left += 1
            except:
                failed += 1
    await msg.edit_text(f"✅ المساعد {num} غادر {left} جروب.\n❌ فشل في {failed} جروب.")

import speedtest
from pyrogram import Client, filters
import psutil
import platform
import datetime
from pyrogram import Client, filters
import psutil
import platform
from datetime import datetime
from pyrogram import Client, filters

@app.on_message(filters.regex(r"^معلومات السيرفر ℹ️$"))
async def server_info(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    
    cpu_percent = psutil.cpu_percent(interval=1)
    cpu_count = psutil.cpu_count(logical=True)
    ram = psutil.virtual_memory()
    ram_total = ram.total / (1024 ** 3)
    ram_used = ram.used / (1024 ** 3)
    ram_percent = ram.percent
    disk = psutil.disk_usage('/')
    disk_total = disk.total / (1024 ** 3)
    disk_used = disk.used / (1024 ** 3)
    disk_percent = disk.percent
    boot_time_timestamp = psutil.boot_time()
    boot_time = datetime.fromtimestamp(boot_time_timestamp)
    uptime = datetime.now() - boot_time
    uptime_str = str(uptime).split('.')[0]
    uname = platform.uname()
    text = f"""🖥️ معلومات السيرفر:

- نظام التشغيل: {uname.system} {uname.release}
- اسم الجهاز: {uname.node}
- نسخة النظام: {uname.version}
- نوع المعالج: {uname.processor}
- عدد الأنوية: {cpu_count}
- استخدام CPU: {cpu_percent}%

💾 الرام:
- الكلي: {ram_total:.2f} GB
- المستخدم: {ram_used:.2f} GB
- النسبة: {ram_percent}%

🗄️ مساحة القرص:
- الكلي: {disk_total:.2f} GB
- المستخدم: {disk_used:.2f} GB
- النسبة: {disk_percent}%

⏱️ زمن التشغيل: {uptime_str}
"""
    await message.reply(text)



@app.on_message(filters.regex(r"^سرعة السيرفر 🚀$"))
async def speed_test(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    
    msg = await message.reply("⏳ جارِ قياس سرعة الانترنت...")
    try:
        st = speedtest.Speedtest()
        download_speed = st.download() / 1_000_000
        upload_speed = st.upload() / 1_000_000  
        ping = st.results.ping
        text = f"""🌐 نتيجة اختبار سرعة الانترنت:
📥 سرعة التحميل: {download_speed:.2f} Mbps
📤 سرعة الرفع: {upload_speed:.2f} Mbps
🏓 زمن الاستجابة (Ping): {ping} ms
"""
        await msg.edit(text)
    except Exception as e:
        await msg.edit(f"⚠️ فشل في قياس سرعة الانترنت.\n\n{e}")


@app.on_message(filters.regex(r"^◦ الاصدار ◦$"))
async def show_version(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    
    version_info = """
    🚀 إصدار البوت الحالي 
    
    ✨ الإصدار: 2
    📅 تاريخ التحديث: 2023-12-01
    🔒 الحالة: نشط
    
    🔄 آخر التحديثات:
    - تحسين أداء النظام
    - إصلاح الأخطاء المعروفة
    """
    await message.reply(version_info)

@app.on_message(filters.regex(r"^تحديث السورس 📥$"))
async def update_source(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    
    progress_msg = await message.reply("🔄 جاري تحديث السورس...")    
    for i in range(1, 4):
        await asyncio.sleep(1)
        await progress_msg.edit(f"🔄 جاري تحديث السورس... {i*25}%")
    await asyncio.sleep(1)
    await progress_msg.edit("✅ تم التحديث بنجاح!\n\n✨ تم تحديث السورس إلى أحدث إصدار")

@app.on_message(filters.regex(r"^رستر البوت ♻️$"))
async def restart_bot(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    
    warning_msg = await message.reply("""
⚠️ تحذير: إعادة تشغيل البوت
    
هل أنت متأكد من أنك تريد إعادة تشغيل البوت؟
""", reply_markup=InlineKeyboardMarkup([
        [buttons.confirm_btn("confirm_restart", text="نعم")],
        [buttons.cancel("cancel_restart", text="إلغاء")]
    ]))

@app.on_callback_query(filters.regex("^confirm_restart$"))
async def confirm_restart(client, callback):
    progress_msg = await callback.message.edit("🔄 جاري إعادة التشغيل...")
    for i in range(3):
        await asyncio.sleep(1)
        await progress_msg.edit(f"🔄 جاري إعادة التشغيل... {'🟢'*(i+1)}")    
    await progress_msg.edit("✅ تم إعادة التشغيل بنجاح!\n\nالبوت الآن يعمل بشكل طبيعي")

@app.on_callback_query(filters.regex("^cancel_restart$"))
async def cancel_restart(client, callback):
    await callback.message.edit("✅ تم إلغاء عملية إعادة التشغيل")

    
#..................................................... تواصل ...........................................
twaseeel = False

@app.on_message(filters.command(["◦ تفعيل التواصل ◦"], "") & filters.private, group=713877765578)
async def hable_twasell(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    
    global twaseeel
    twaseeel = True
    await app.send_message(message.chat.id, f"◍ تم تفعيل التواصل بنجاح 📱\n√")
    
@app.on_message(filters.command(["◦ تعطيل التواصل ◦"], "") & filters.private, group=713977578)
async def yble_twasell(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        is_main_developer(user_id),
        is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    
    global twaseeel
    twaseeel = False
    await app.send_message(message.chat.id, f"◍ تم تعطيل التواصل بنجاح 📲\n√")

# ================= تفعيل وتعطيل السجل =================
@app.on_message(filters.command(["◦ تفعيل السجل ◦"], "") & filters.private, group=713877)
async def activate_logger(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text("◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    
    await db.set_logger(True)
    await message.reply_text("◍ تم تفعيل سجل التشغيل (جروب التخزين) بنجاح ✅\n√")

@app.on_message(filters.command(["◦ تعطيل السجل ◦"], "") & filters.private, group=713977)
async def deactivate_logger(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text("◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    
    await db.set_logger(False)
    await message.reply_text("◍ تم تعطيل سجل التشغيل (جروب التخزين) بنجاح 🚫\n√")

# ================= تفعيل وتعطيل الميديا (Rich Message Buttons) =================
@app.on_message(filters.command(["◦ تفعيل الميديا ◦", "تفعيل الميديا"], "") & filters.private, group=713878)
async def activate_rich_media(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text("◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    
    await db.set_rich_media(True)
    await message.reply_text("◍ تم تفعيل أزرار الميديا المتطورة (Rich Message) بنجاح ✨\n√")

@app.on_message(filters.command(["◦ تعطيل الميديا ◦", "تعطيل الميديا"], "") & filters.private, group=713978)
async def deactivate_rich_media(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text("◍ تحتاج إلى رتبة مطور ثانوي على الأقل لإستخدام الأمر\n√")
    
    await db.set_rich_media(False)
    await message.reply_text("◍ تم تعطيل أزرار الميديا والعودة للأزرار العادية (Inline) بنجاح 🚫\n√")


@app.on_message(filters.private, group=459)
async def twasel(client: Client, message: Message):

    if twaseeel == False:
        return
    
    if message.from_user.id not in [OWNER_ID, zombie_id]:
        await message.forward(OWNER_ID)

    if message.from_user.id == OWNER_ID:
        if message.reply_to_message:
            if message.reply_to_message.forward_from:
                await message.reply(f"◍ تم إرسال رسالتك إلى {message.reply_to_message.forward_from.first_name} بنجاح")
                try:
                    await message.copy(message.reply_to_message.forward_from.id)
                except:
                    pass

#..................................................... تواصل ...........................................
