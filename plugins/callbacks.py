# Copyright (c) 2025 zombiemousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


import re

from pyrogram import enums, filters, types

from zombie import anon, app, db, lang, queue, tg, yt
from zombie.helpers import admin_check, buttons, can_manage_vc


@app.on_callback_query(filters.regex("cancel_dl") & ~app.bl_users)
@lang.language()
async def cancel_dl(_, query: types.CallbackQuery):
    await query.answer()
    await tg.cancel(query)


@app.on_callback_query(filters.regex("controls") & ~app.bl_users)
@lang.language()
@can_manage_vc
async def _controls(_, query: types.CallbackQuery):
    args = query.data.split()
    action, chat_id = args[1], int(args[2])
    qaction = len(args) == 4
    user = query.from_user.mention

    if not await db.get_call(chat_id):
        return await query.answer(query.lang["not_playing"], show_alert=True)

    if action == "status":
        return await query.answer()
    await query.answer(query.lang["processing"], show_alert=True)

    if action == "pause":
        if not await db.playing(chat_id):
            return await query.answer(
                query.lang["play_already_paused"], show_alert=True
            )
        await anon.pause(chat_id)
        if qaction:
            return await query.edit_message_reply_markup(
                reply_markup=buttons.queue_markup(chat_id, query.lang["paused"], False)
            )
        status = query.lang["paused"]
        reply = query.lang["play_paused"].format(user)

    elif action == "resume":
        if await db.playing(chat_id):
            return await query.answer(query.lang["play_not_paused"], show_alert=True)
        await anon.resume(chat_id)
        if qaction:
            return await query.edit_message_reply_markup(
                reply_markup=buttons.queue_markup(chat_id, query.lang["playing"], True)
            )
        reply = query.lang["play_resumed"].format(user)

    elif action == "skip":
        await anon.play_next(chat_id)
        status = query.lang["skipped"]
        reply = query.lang["play_skipped"].format(user)

    elif action == "force":
        pos, media = queue.check_item(chat_id, args[3])
        if not media or pos == -1:
            return await query.edit_message_text(query.lang["play_expired"])

        m_id = queue.get_current(chat_id).message_id
        queue.force_add(chat_id, media, remove=pos)
        try:
            await app.delete_messages(
                chat_id=chat_id, message_ids=[m_id, media.message_id], revoke=True
            )
            media.message_id = None
        except:
            pass

        msg = await app.send_message(chat_id=chat_id, text=query.lang["play_next"])
        if not media.file_path:
            media.file_path = await yt.download(media.id, video=media.video)
        media.message_id = msg.id
        return await anon.play_media(chat_id, msg, media)

    elif action == "replay":
        media = queue.get_current(chat_id)
        media.user = user
        await anon.replay(chat_id)
        status = query.lang["replayed"]
        reply = query.lang["play_replayed"].format(user)

    elif action == "stop":
        await anon.stop(chat_id)
        status = query.lang["stopped"]
        reply = query.lang["play_stopped"].format(user)

    try:
        if action in ["skip", "replay", "stop"]:
            await app.send_message(chat_id, reply)
            await query.message.delete()
        else:
            mtext = re.sub(
                r"\n\n<blockquote>.*?</blockquote>",
                "",
                query.message.caption.html or query.message.text.html,
                flags=re.DOTALL,
            )
            keyboard = buttons.controls(
                chat_id, 
                status=status if action != "resume" else None,
                is_channel=(query.message.chat.type == enums.ChatType.CHANNEL)
            )
        await query.edit_message_text(
            f"{mtext}\n\n<blockquote>{reply}</blockquote>", reply_markup=keyboard
        )
    except:
        pass


@app.on_callback_query(filters.regex(r"^play_now (.*)$"))
@lang.language()
@can_manage_vc
async def play_now_cb(client, query: types.CallbackQuery):
    video_id = query.matches[0].group(1)
    chat_id = query.message.chat.id
    
    # Check if user is in voice call or admin (using can_manage_vc if applicable)
    # For now, let's just play it.
    
    await query.answer("◍ جاري التشغيل في المكالمة...")
    
    track = await yt.search(f"https://www.youtube.com/watch?v={video_id}", query.message.id)
    if not track:
        return await query.message.reply_text("◍ لم يتم العثور على الاغنية للتشغيل")
    
    # Add to queue
    if query.from_user:
        track.user = query.from_user.mention
        track.user_id = query.from_user.id
        track.user_name = query.from_user.first_name or "User"
        track.user_username = f"@{query.from_user.username}" if query.from_user.username else ""
    queue.force_add(chat_id, track)
    
    # Download if needed
    if not track.file_path:
        track.file_path = await yt.download(track.id)
    
    # Start playing
    await anon.play_media(chat_id, query.message, track)


@app.on_callback_query(filters.regex(r"^suggest (\-?\d+)$") & ~app.bl_users)
@lang.language()
async def suggest_cb(client, query: types.CallbackQuery):
    chat_id = int(query.matches[0].group(1))

    if not await db.get_call(chat_id):
        return await query.answer("◍ لا توجد مكالمة أو تشغيل نشط حالياً\n√", show_alert=True)

    media = queue.get_current(chat_id)
    if not media:
        return await query.answer("◍ لا توجد أغنية قيد التشغيل حالياً لعرض اقتراحات لها\n√", show_alert=True)

    await query.answer("🔍 جاري جلب الاقتراحات المشابهة...")

    search_query = getattr(media, "title", None)
    if not search_query:
        return await query.answer("◍ تعذر تحديد عنوان الأغنية الحالية\n√", show_alert=True)

    suggestions = await yt.get_suggestions(search_query, current_id=getattr(media, "id", None), limit=10)

    import html
    title_esc = html.escape(media.title)

    if not suggestions:
        return await query.message.reply_text(
            f"◍ لم يتم العثور على اقتراحات مشابهة لـ: <b>{title_esc}</b>"
        )

    is_channel = query.message.chat.type == enums.ChatType.CHANNEL
    reply_markup = buttons.suggest_markup(suggestions, chat_id, is_channel=is_channel)

    text = (
        f"💡 <b>اقتراحات مشابهة لـ:</b>\n"
        f"<blockquote><b>{title_esc}</b></blockquote>\n\n"
        f"◍ اضغط على أي أغنية لتشغيلها مباشرة في المكالمة:"
    )

    await query.message.reply_text(text, reply_markup=reply_markup)

@app.on_callback_query(filters.regex("help") & ~app.bl_users)
@lang.language()
async def _help(_, query: types.CallbackQuery):
    data = query.data.split()
    if len(data) == 1:
        return await query.answer(url=f"https://t.me/{app.username}?start=help")

    if data[1] == "back":
        return await query.edit_message_text(
            text=query.lang["help_menu"], reply_markup=buttons.help_markup(query.lang)
        )
    elif data[1] == "close":
        try:
            await query.message.delete()
            return await query.message.reply_to_message.delete()
        except:
            pass

    await query.edit_message_text(
        text=query.lang[f"help_{data[1]}"],
        reply_markup=buttons.help_markup(query.lang, True),
    )


@app.on_callback_query(filters.regex("settings") & ~app.bl_users)
@lang.language()
@admin_check
async def _settings_cb(_, query: types.CallbackQuery):
    cmd = query.data.split()
    if len(cmd) == 1:
        return await query.answer()
    await query.answer(query.lang["processing"], show_alert=True)

    chat_id = query.message.chat.id
    _admin = await db.get_play_mode(chat_id)
    _delete = await db.get_cmd_delete(chat_id)
    _language = await db.get_lang(chat_id)

    if cmd[1] == "delete":
        _delete = not _delete
        await db.set_cmd_delete(chat_id, _delete)
    elif cmd[1] == "play":
        await db.set_play_mode(chat_id, _admin)
        _admin = not _admin
    await query.edit_message_reply_markup(
        reply_markup=buttons.settings_markup(
            query.lang,
            _admin,
            _delete,
            _language,
            chat_id,
        )
    )
