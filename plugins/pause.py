# Copyright (c) 2025 zombiemousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from pyrogram import filters, types, enums
from pyrogram.enums import ButtonStyle
from zombie import anon, app, db, lang
from zombie.helpers import buttons, can_manage_vc


@app.on_message(filters.command(["pause", "وقف"], "") & (filters.group | filters.channel) & ~app.bl_users, group=12541)
@lang.language()
@can_manage_vc
async def _pause(_, m: types.Message):
    if not await db.get_call(m.chat.id):
        return await m.reply_text(m.lang["not_playing"])

    if not await db.playing(m.chat.id):
        return await m.reply_text(m.lang["play_already_paused"])

    await anon.pause(m.chat.id)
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
    await m.reply_text(
        text=m.lang["play_paused"].format(mention),
        reply_markup=buttons.controls(m.chat.id, is_channel=(m.chat.type == enums.ChatType.CHANNEL)),
    )
