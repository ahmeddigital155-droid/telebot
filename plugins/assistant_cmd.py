# Copyright (c) 2025 zombiemousX1025
# Licensed under the MIT License.
# This file is part of Alathriaya

from pyrogram import filters, types, enums, errors
from zombie import app, userbot, db, lang, logger
from zombie.core.permissions import is_main_developer, is_sub_developer, is_group_admin, is_group_owner
from config import OWNER_ID, zombie_id

@app.on_message(filters.command(["انضم", "انضمام", "join"], "") & (filters.group | filters.channel), group=12548)
@lang.language()
async def assistant_join_handler(client, m: types.Message):
    user_id = m.from_user.id if m.from_user else None
    if not user_id:
        if m.chat.type != enums.ChatType.CHANNEL:
            return
        
    # Permission Check
    is_dev = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id]
    ])
    
    is_admin = False
    if user_id:
        is_admin = any([
            await is_group_admin(m.chat.id, user_id),
            await is_group_owner(m.chat.id, user_id)
        ])

    if not (is_dev or is_admin):
        return await m.reply_text("◍ هذا الأمر مخصص للمطورين والمسؤولين فقط\n√")

    if not userbot.clients:
        return await m.reply_text("◍ لا يوجد حسابات مساعدة مفعلة حالياً\n√")

    chat_id = m.chat.id
    
    # Get or Set assigned assistant (Consistency)
    doc = await db.assistantdb.find_one({"_id": chat_id})
    if doc:
        assistant_num = doc.get("num")
    else:
        # Assign a random assistant if not already assigned
        from random import randint
        assistant_num = randint(1, len(userbot.clients))
        await db.assistantdb.update_one(
            {"_id": chat_id},
            {"$set": {"num": assistant_num}},
            upsert=True,
        )
    
    # Ensure assistant_num is within bounds
    if assistant_num > len(userbot.clients):
        assistant_num = 1
        
    assistant = userbot.clients[assistant_num - 1]
    
    # Ensure chat is in database
    try:
        await db.add_chat(chat_id)
        if m.chat.type == enums.ChatType.CHANNEL:
            await db.add_channel(chat_id)
    except Exception as e:
        logger.error(f"Error adding chat to DB: {e}")

    # Check if already in chat
    try:
        await assistant.get_chat_member(chat_id, assistant.id)
        return await m.reply_text(f"◍ الحساب المساعد ({assistant.name}) موجود بالفعل في هذه الدردشة\n√")
    except Exception:
        pass

    # Get invite link
    invite_link = None
    if m.chat.username:
        invite_link = m.chat.username
    else:
        try:
            chat_info = await app.get_chat(chat_id)
            invite_link = chat_info.invite_link
            if not invite_link:
                invite_link = await app.export_chat_invite_link(chat_id)
        except Exception:
            return await m.reply_text("◍ يرجى رفع البوت مشرف وإعطائه صلاحية دعوة المستخدمين عبر الرابط\n√")

    if not invite_link:
        return await m.reply_text("◍ تعذر الحصول على رابط دعوة للمجموعة\n√")

    sent = await m.reply_text(f"⏳ جاري انضمام الحساب المساعد ({assistant.name})...")
    try:
        await assistant.join_chat(invite_link)
        await sent.edit_text(f"✅ تم انضمام الحساب المساعد: {assistant.name}\n◍ وتم ربطه بهذه الدردشة بنجاح.")
    except errors.UserAlreadyParticipant:
        await sent.edit_text(f"◍ الحساب المساعد ({assistant.name}) موجود بالفعل في هذه الدردشة\n√")
    except errors.InviteRequestSent:
        try:
            await app.approve_chat_join_request(chat_id, assistant.id)
            await sent.edit_text(f"✅ تم قبول طلب انضمام الحساب المساعد: {assistant.name}")
        except Exception:
            await sent.edit_text("◍ طلب الانضمام مرسل، يرجى قبوله يدوياً\n√")
    except Exception as e:
        await sent.edit_text(f"❌ حدث خطأ أثناء انضمام الحساب المساعد: {e}")


@app.on_message(filters.command(["غادر", "طرد_المساعد", "leave"], "") & (filters.group | filters.channel), group=12549)
@lang.language()
async def assistant_leave_handler(client, m: types.Message):
    user_id = m.from_user.id if m.from_user else None
    if not user_id: return
    
    # Permission Check
    is_dev = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id]
    ])
    
    is_admin = any([
        await is_group_admin(m.chat.id, user_id),
        await is_group_owner(m.chat.id, user_id)
    ])

    if not (is_dev or is_admin):
        return await m.reply_text("◍ هذا الأمر مخصص للمطورين والمسؤولين فقط\n√")

    if not userbot.clients:
        return await m.reply_text("◍ لا يوجد حسابات مساعدة مفعلة حالياً\n√")

    chat_id = m.chat.id
    
    # Determine which assistant to leave (Cleaning / Consistency)
    doc = await db.assistantdb.find_one({"_id": chat_id})
    if doc:
        assistant_num = doc.get("num")
    else:
        # If not bound, try first one as fallback
        assistant_num = 1

    if assistant_num > len(userbot.clients):
        assistant_num = 1
        
    assistant = userbot.clients[assistant_num - 1]
    
    sent = await m.reply_text(f"⏳ جاري مغادرة الحساب المساعد ({assistant.name})...")
    try:
        await assistant.leave_chat(chat_id)
        # Clean from DB (Cleaning)
        await db.assistantdb.delete_one({"_id": chat_id})
        await sent.edit_text(f"✅ غادر الحساب المساعد: {assistant.name}\n◍ وتم حذف بيانات الربط من قاعدة البيانات.")
    except Exception as e:
        await sent.edit_text(f"❌ حدث خطأ أثناء مغادرة الحساب المساعد: {e}")
