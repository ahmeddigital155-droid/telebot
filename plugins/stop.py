# Copyright (c) 2025 zombiemousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from pyrogram import filters, types, enums
from pyrogram.enums import ButtonStyle
from zombie import anon, app, db, lang
from zombie.helpers import can_manage_vc, buttons
from zombie.plugins.must_join import checkg_member_status
from pyrogram.types import (InlineKeyboardButton,CallbackQuery,
                            InlineKeyboardMarkup, ReplyKeyboardMarkup, Message)



@app.on_message(filters.command(["end", "stop", "ايقاف", "اسكت"], "") & (filters.group | filters.channel) & ~app.bl_users, group=641)
@lang.language()
@can_manage_vc
async def _stop(_, m: types.Message):
    
    if len(m.command) > 1:
        return
    if not await db.get_call(m.chat.id):
        return await m.reply_text(m.lang["not_playing"])

    if m.chat.type != enums.ChatType.CHANNEL:
        is_subscribed = await checkg_member_status(m.from_user.id, m)
        if not is_subscribed:
            return False
        
    await anon.stop(m.chat.id)
    try:
        mention = m.from_user.mention
    except Exception as e:
        if m.chat.type == enums.ChatType.CHANNEL:
            if m.chat.username:
                mention = f'<a href="https://t.me/{m.chat.username}">{m.chat.title}</a>'
            else:
                mention = m.chat.title
        else:
            mention = "Unknown"
    button = buttons.cancel_markup(text="✘")
    await m.reply_text(m.lang["play_stopped"].format(mention), reply_markup=button)
