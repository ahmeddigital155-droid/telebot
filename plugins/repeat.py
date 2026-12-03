# Copyright (c) 2025 zombiemousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from pyrogram import filters, types
from zombie import anon, app, db, lang, queue
from zombie.helpers import can_manage_vc
from zombie.plugins.locks import play_lock


@app.on_message(filters.command(["كرر", "تكرار", "repeat"], "") & (filters.group | filters.channel), group=12454559)
@lang.language()
@can_manage_vc
async def _repeat_func(_, m: types.Message):
    chat_id = m.chat.id
    if chat_id in play_lock:
        return await m.reply_text("◍ عذراً، ميزة التشغيل معطلة في هذه المجموعة.\n√")
    
    media = queue.get_current(chat_id)
    if not media:
        media = queue.get_last(chat_id)
        if media:
            queue.add(chat_id, media)
    
    if not media:
        return await m.reply_text(m.lang["not_playing"])
        
    # Start playback
    msg = await m.reply_text(m.lang["play_again"])
    
    # Download if needed
    if not media.file_path:
        from zombie import yt
        media.file_path = await yt.download(media.id, video=media.video)
        if not media.file_path:
            return await msg.edit_text(m.lang["error_no_file"])

    await anon.play_media(chat_id, msg, media)
