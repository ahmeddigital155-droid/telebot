# Copyright (c) 2025 zombiemousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic

import asyncio
from pyrogram import Client, enums, filters, types
from pyrogram.enums import ButtonStyle, ChatType
from pyrogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from config import OWNER_ID, zombie_id
from zombie import anon, app, config, db, lang, queue
from zombie.helpers import buttons, emojis
try:
    from zombie.core.permissions import is_admin_or_higher, is_creator_or_higher
except ImportError:
    async def is_admin_or_higher(group_id, user_id):
        if not user_id or user_id == "None":
            return False
        try:
            user_id = int(user_id)
        except (ValueError, TypeError):
            return False
        if user_id in [OWNER_ID, zombie_id] or (hasattr(app, "sudoers") and user_id in app.sudoers):
            return True
        try:
            from zombie.core.permissions import is_main_developer, is_sub_developer, is_group_owner, is_group_creator, is_group_admin
            if await is_main_developer(user_id) or await is_sub_developer(user_id):
                return True
            if await is_group_owner(group_id, user_id) or await is_group_creator(group_id, user_id) or await is_group_admin(group_id, user_id):
                return True
        except Exception:
            pass
        try:
            member = await app.get_chat_member(group_id, user_id)
            if member and member.status in [enums.ChatMemberStatus.OWNER, enums.ChatMemberStatus.ADMINISTRATOR]:
                return True
        except Exception:
            pass
        return False

    async def is_creator_or_higher(group_id, user_id):
        return await is_admin_or_higher(group_id, user_id)
from zombie.plugins.locks import is_locked, set_group_lock
from zombie.plugins.must_join import checkg_member_status


async def get_music_panel(client: Client, chat_id: int, chat_title: str):
    play_mode = await db.get_play_mode(chat_id)  # True = للمشرفين والمالك 🔒, False = للجميع 🔓
    play_locked = await is_locked(chat_id, "play_lock")  # True = معطلة 🚫, False = مفعلة ✅
    cmd_del = await db.get_cmd_delete(chat_id)  # True = مفعل, False = معطل
    is_calling = bool(await db.get_call(chat_id))
    q_len = len(queue.get_queue(chat_id))

    play_mode_str = f"للمشرفين والمالك {emojis.lock()}" if play_mode else f"للجميع {emojis.unlock()}"
    play_lock_str = f"معطلة {emojis.disabled()}" if play_locked else f"مفعلة {emojis.check()}"
    cmd_del_str = f"مفعل {emojis.check()}" if cmd_del else f"معطل {emojis.disabled()}"
    call_str = f"نشطة {emojis.check()}" if is_calling else f"غير نشطة {emojis.disabled()}"

    b = emojis.bullet()
    text = (
        "<blockquote><b>لوحة التحكم في إعدادات الميوزك</b></blockquote>\n\n"
        f"<b>{b} المجموعة:</b> {chat_title}\n"
        f"<b>{b} صلاحية التشغيل:</b> {play_mode_str}\n"
        f"<b>{b} خدمة الميوزك:</b> {play_lock_str}\n"
        f"<b>{b} حذف الأوامر:</b> {cmd_del_str}\n"
        f"<b>{b} حالة المكالمة:</b> {call_str}\n"
        f"<b>{b} قائمة الانتظار:</b> {q_len} مقطع\n\n"
        "<blockquote><b>اضغط على الأزرار بالأسفل للتعديل الفوري:</b></blockquote>"
    )

    btn_play_mode_str = "للمشرفين" if play_mode else "للجميع"
    btn_play_lock_str = "معطلة" if play_locked else "مفعلة"
    btn_cmd_del_str = "مفعل" if cmd_del else "معطل"

    keyboard = InlineKeyboardMarkup([
        [
            buttons.smart_btn(
                f"صلاحية: {btn_play_mode_str}",
                callback_data=f"msetting play_mode {chat_id}",
                icon_id=emojis.BTN.LOCK if play_mode else emojis.BTN.UNLOCK,
                fallback_emoji=emojis.STATUS.LOCK if play_mode else emojis.STATUS.UNLOCK,
                style=ButtonStyle.PRIMARY,
            ),
            buttons.smart_btn(
                f"الميوزك: {btn_play_lock_str}",
                callback_data=f"msetting lock_play {chat_id}",
                icon_id=emojis.BTN.DISABLED if play_locked else emojis.BTN.CHECK,
                fallback_emoji=emojis.STATUS.DISABLED if play_locked else emojis.STATUS.CHECK,
                style=ButtonStyle.SUCCESS if not play_locked else ButtonStyle.DANGER,
            ),
        ],
        [
            buttons.smart_btn(
                f"حذف الأوامر: {btn_cmd_del_str}",
                callback_data=f"msetting cmd_del {chat_id}",
                icon_id=emojis.BTN.CHECK if cmd_del else emojis.BTN.DISABLED,
                fallback_emoji=emojis.STATUS.CHECK if cmd_del else emojis.STATUS.DISABLED,
                style=ButtonStyle.SUCCESS if cmd_del else ButtonStyle.DANGER,
            ),
            buttons.smart_btn(
                f"تفريغ الانتظار ({q_len})",
                callback_data=f"msetting clear_q {chat_id}",
                icon_id=emojis.BTN.SWEEP,
                fallback_emoji=emojis.STATUS.SWEEP,
                style=ButtonStyle.PRIMARY,
            ),
        ],
        [
            buttons.smart_btn(
                "إنعاش المكالمة",
                callback_data=f"msetting refresh_vc {chat_id}",
                icon_id=emojis.BTN.REFRESH,
                fallback_emoji=emojis.STATUS.REFRESH,
                style=ButtonStyle.PRIMARY,
            ),
        ],
        [
            buttons.close("close_msg", text="إغلاق اللوحة"),
        ],
    ])
    return text, keyboard


async def get_music_rich_panel(client: Client, chat_id: int, chat_title: str, user_id: int = None) -> types.InputRichMessage:
    play_mode = await db.get_play_mode(chat_id)
    play_locked = await is_locked(chat_id, "play_lock")
    cmd_del = await db.get_cmd_delete(chat_id)
    is_calling = bool(await db.get_call(chat_id))
    q_len = len(queue.get_queue(chat_id))

    play_mode_str = "للمشرفين والمالك 🔒" if play_mode else "للجميع 🔓"
    play_lock_str = "معطلة 🚫" if play_locked else "مفعلة ✅"
    cmd_del_str = "مفعل ✅" if cmd_del else "معطل 🚫"
    call_str = "نشطة 🟢" if is_calling else "غير نشطة 🔴"

    btn_play_mode_str = "للمشرفين" if play_mode else "للجميع"
    btn_play_lock_str = "معطلة" if play_locked else "مفعلة"
    btn_cmd_del_str = "مفعل" if cmd_del else "معطل"

    blocks = [
        types.InputRichBlockBlockQuotation(
            blocks=[
                types.InputRichBlockParagraph(
                    text=[
                        types.RichTextCustomEmoji(str(emojis.IDS.MUSIC), "🎵"),
                        "   لوحة التحكم في إعدادات الميوزك",
                    ]
                )
            ]
        ),
        types.InputRichBlockParagraph(
            text=[
                types.RichTextCustomEmoji(str(emojis.IDS.ADMIN), "👥"),
                "   ",
                types.RichTextBold("المجموعة: "),
                f"{chat_title}",
            ]
        ),
        types.InputRichBlockParagraph(
            text=[
                types.RichTextCustomEmoji(str(emojis.IDS.LOCK), "🔒"),
                "   ",
                types.RichTextBold("صلاحية التشغيل: "),
                f"{play_mode_str}",
            ]
        ),
        types.InputRichBlockParagraph(
            text=[
                types.RichTextCustomEmoji(str(emojis.IDS.MUSIC), "🎵"),
                "   ",
                types.RichTextBold("خدمة الميوزك: "),
                f"{play_lock_str}",
            ]
        ),
        types.InputRichBlockParagraph(
            text=[
                types.RichTextCustomEmoji(str(emojis.IDS.DELETE), "🗑"),
                "   ",
                types.RichTextBold("حذف الأوامر: "),
                f"{cmd_del_str}",
            ]
        ),
        types.InputRichBlockParagraph(
            text=[
                types.RichTextCustomEmoji(str(emojis.IDS.MIC), "📞"),
                "   ",
                types.RichTextBold("حالة المكالمة: "),
                f"{call_str}",
            ]
        ),
        types.InputRichBlockParagraph(
            text=[
                types.RichTextCustomEmoji(str(emojis.IDS.LIST), "📋"),
                "   ",
                types.RichTextBold("قائمة الانتظار: "),
                f"{q_len} مقطع",
            ]
        ),
        types.InputRichBlockButtons(
            buttons=[
                types.RichMessageButton(
                    text=[types.RichTextCustomEmoji(str(emojis.BTN.LOCK if play_mode else emojis.BTN.UNLOCK), "🔒" if play_mode else "🔓"), f"  صلاحية: {btn_play_mode_str}"],
                    callback_data=f"msetting play_mode {chat_id}" + (f" {user_id}" if user_id else ""),
                    style=ButtonStyle.PRIMARY,
                ),
                types.RichMessageButton(
                    text=[types.RichTextCustomEmoji(str(emojis.BTN.DISABLED if play_locked else emojis.BTN.CHECK), "🚫" if play_locked else "✅"), f"  الميوزك: {btn_play_lock_str}"],
                    callback_data=f"msetting lock_play {chat_id}" + (f" {user_id}" if user_id else ""),
                    style=ButtonStyle.DANGER if play_locked else ButtonStyle.SUCCESS,
                ),
            ]
        ),
        types.InputRichBlockButtons(
            buttons=[
                types.RichMessageButton(
                    text=[types.RichTextCustomEmoji(str(emojis.BTN.CHECK if cmd_del else emojis.BTN.DISABLED), "✅" if cmd_del else "🚫"), f"  حذف الأوامر: {btn_cmd_del_str}"],
                    callback_data=f"msetting cmd_del {chat_id}" + (f" {user_id}" if user_id else ""),
                    style=ButtonStyle.SUCCESS if cmd_del else ButtonStyle.DANGER,
                ),
                types.RichMessageButton(
                    text=[types.RichTextCustomEmoji(str(emojis.BTN.SWEEP), "🧹"), f"  تفريغ ({q_len})"],
                    callback_data=f"msetting clear_q {chat_id}" + (f" {user_id}" if user_id else ""),
                    style=ButtonStyle.PRIMARY,
                ),
            ]
        ),
        types.InputRichBlockButtons(
            buttons=[
                types.RichMessageButton(
                    text=[types.RichTextCustomEmoji(str(emojis.BTN.REFRESH), "🔄"), "  إنعاش المكالمة"],
                    callback_data=f"msetting refresh_vc {chat_id}" + (f" {user_id}" if user_id else ""),
                    style=ButtonStyle.PRIMARY,
                ),
            ]
        ),
    ]

    last_row = []
    if user_id:
        last_row.append(
            types.RichMessageButton(
                text=[types.RichTextCustomEmoji(str(emojis.IDS.BACK), "↩"), "  رجوع للقائمة الرئيسية"],
                callback_data=f"back_main_{user_id}",
                style=ButtonStyle.PRIMARY,
            )
        )
    last_row.append(
        types.RichMessageButton(
            text=[types.RichTextCustomEmoji(str(emojis.BTN.CLOSE), "❌"), "  إغلاق اللوحة"],
            callback_data="close_msg" if not user_id else f"close_{user_id}",
            style=ButtonStyle.DANGER,
        )
    )
    blocks.append(types.InputRichBlockButtons(buttons=last_row))

    return types.InputRichMessage(blocks=blocks)


@app.on_message(
    filters.command(["الميوزك", "ميوزك", "اعدادات الميوزك", "إعدادات الميوزك", "music"], "")
    & filters.group,
    group=789123,
)
async def music_panel_cmd(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else None
    if not user_id:
        return

    is_subscribed = await checkg_member_status(user_id, message)
    if not is_subscribed:
        return False

    if not await is_admin_or_higher(message.chat.id, user_id):
        return await message.reply_text(
            f"<blockquote><b>{emojis.bullet()} تحتاج إلى رتبة أدمن أو مالك على الأقل لإستخدام الأمر\n{emojis.check_short()}</b></blockquote>"
        )

    rich_on = await db.is_rich_media()
    if rich_on:
        try:
            rich_msg = await get_music_rich_panel(client, message.chat.id, message.chat.title, user_id=user_id)
            return await client.send_rich_message(chat_id=message.chat.id, rich_message=rich_msg)
        except Exception as e:
            print(f"[music_panel_cmd] Rich Error: {e}")

    text, keyboard = await get_music_panel(client, message.chat.id, message.chat.title)
    await message.reply_text(text, reply_markup=keyboard)


@app.on_callback_query(filters.regex(r"^msetting (\w+) (-?\d+)(?: (\d+))?$"))
async def music_panel_callback(client: Client, query: CallbackQuery):
    action = query.matches[0].group(1)
    chat_id = int(query.matches[0].group(2))
    user_id = query.from_user.id if query.from_user else None

    if not user_id:
        return await query.answer("◍ لا يمكن التعرف على المستخدم", show_alert=True)

    if not await is_admin_or_higher(chat_id, user_id):
        return await query.answer(
            "◍ تحتاج إلى رتبة أدمن أو مالك على الأقل لإستخدام هذا الزر\n√",
            show_alert=True,
        )

    if action == "play_mode":
        current = await db.get_play_mode(chat_id)
        await db.set_play_mode(chat_id, remove=current)
        msg = "تم تحويل صلاحية التشغيل إلى: للجميع 🔓" if current else "تم تحويل صلاحية التشغيل إلى: للمشرفين والمالك فقط 🔒"
        await query.answer(msg)

    elif action == "lock_play":
        current = await is_locked(chat_id, "play_lock")
        await set_group_lock(chat_id, "play_lock", not current)
        msg = "تم فتح وتفعيل الميوزك في المجموعة ✅" if current else "تم قفل وتعطيل الميوزك في المجموعة 🚫"
        await query.answer(msg)

    elif action == "cmd_del":
        current = await db.get_cmd_delete(chat_id)
        await db.set_cmd_delete(chat_id, not current)
        msg = "تم تعطيل حذف الأوامر 🚫" if current else "تم تفعيل حذف الأوامر تلقائياً 🗑️"
        await query.answer(msg)

    elif action == "replay":
        if not await db.get_call(chat_id):
            return await query.answer("◍ لا يوجد شيء قيد التشغيل حالياً!", show_alert=True)
        try:
            await anon.replay(chat_id)
            await query.answer("تمت إعادة تشغيل المقطع الحالي بنجاح ⥁", show_alert=True)
        except Exception as e:
            await query.answer(f"خطأ: {e}", show_alert=True)

    elif action == "clear_q":
        q = queue.get_queue(chat_id)
        if not q or len(q) <= 1:
            return await query.answer("◍ قائمة الانتظار فارغة بالفعل!", show_alert=True)
        current = q[0]
        queue.clear(chat_id)
        queue.add(chat_id, current)
        await query.answer("تم تفريغ قائمة الانتظار بنجاح 🧹", show_alert=True)

    elif action == "refresh_vc":
        if not await db.get_call(chat_id):
            return await query.answer("◍ المكالمة غير نشطة حالياً!", show_alert=True)
        try:
            await anon.replay(chat_id)
            await query.answer("تم إنعاش وتحديث اتصال المكالمة الصوتية بنجاح ⚡", show_alert=True)
        except Exception as e:
            await query.answer(f"خطأ أثناء الإنعاش: {e}", show_alert=True)

    # Refresh panel UI
    chat_title = query.message.chat.title if (query.message and query.message.chat) else "المجموعة"
    rich_on = await db.is_rich_media()
    if rich_on:
        try:
            rich_msg = await get_music_rich_panel(client, chat_id, chat_title, user_id=user_id)
            return await buttons.update_rich_message(client, query.message, rich_msg, callback_query=query)
        except Exception as e:
            print(f"[music_panel_callback] Rich Error: {e}")

    text, keyboard = await get_music_panel(client, chat_id, chat_title)
    try:
        await query.edit_message_text(text, reply_markup=keyboard)
    except Exception:
        pass
