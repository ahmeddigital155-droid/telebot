# Copyright (c) 2025 zombiemousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from pathlib import Path
from pyrogram import filters, types, enums
from zombie import anon, app, config, db, lang, queue, tg, yt
from zombie.helpers import buttons, utils, can_manage_vc, emojis
from zombie.helpers._play import checkUB
from zombie.plugins.must_join import checkg_member_status
from config import app2, OWNER_ID, zombie_id
from zombie.admin.ask import zom_ask
from zombie.core.permissions import is_main_developer, is_sub_developer
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def playlist_to_queue(chat_id: int, tracks: list) -> str:
    text = "<blockquote expandable>"
    for track in tracks:
        pos = queue.add(chat_id, track)
        text += f"<b>{pos}.</b> {track.title}\n"
    text = text[:1948] + "</blockquote>"
    return text
    

# channel = "KingofWatchfulness"

# async def check_join(m, user_id):
#     try:
#         await app2.get_chat_member(channel, user_id)
#         return True
#     except Exception:
#         keyboard = InlineKeyboardMarkup(
#             [[InlineKeyboardButton("اضغط هنا للاشتراك بالقناه 🚧", url=f"https://t.me/{channel}")]]
#         )
#         text = (
#             f"<blockquote><b>"
#             f"عذرا عزيزي يجب عليك الاشتراك في القناة أولًا.\n"
#             f"قناه الاشتراك:\n"
#             f"➜ @{channel}"
#             f"</b></blockquote>"
#         )
#         await m.reply_text(text=text, reply_markup=keyboard)
#         return False

@app.on_message(filters.command(["play", "playforce", "vplay", "vplayforce", "تشغيل", "شغل", "فيديو"], ""), group=4512)
@lang.language()
@can_manage_vc
@checkUB
async def play_hndlr(
    _,
    m: types.Message,
    force: bool = False,
    m3u8: bool = False,
    video: bool = False,
    url: str = None,
) -> None:
    user_id = m.from_user.id if m.from_user else "None"
    if m.chat.type != enums.ChatType.CHANNEL:
        if not m.from_user:
            return await m.reply_text(f"{emojis.bullet()} يجب أن تكون مستخدماً عادياً لاستخدام هذا الأمر (وليس قناة أو آمن)\n√")
        is_subscribed = await checkg_member_status(m.from_user.id, m)
        if not is_subscribed:
            return False
    sent = await m.reply_text(m.lang["play_searching"])
    sent.lang = m.lang
    file = None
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
    tracks = []
    if m.reply_to_message and tg.get_media(m.reply_to_message):
        media = m.reply_to_message.audio or m.reply_to_message.voice or m.reply_to_message.video or m.reply_to_message.document
        video = bool(getattr(media, "mime_type", "").startswith("video/"))
        file = await tg.download(m.reply_to_message, sent)
        if not file:
            return
    elif url:
        if "playlist" in url:
            await sent.edit_text(m.lang["playlist_fetch"])
            tracks = await yt.playlist(
                config.PLAYLIST_LIMIT, mention, url, video
            )

            if not tracks:
                return await sent.edit_text(m.lang["playlist_error"])

            file = tracks[0]
            tracks.remove(file)
            file.message_id = sent.id
        else:
            file = await yt.search(url, sent.id, video=video)

        if not file:
            return await sent.edit_text(
                m.lang["play_not_found"].format(config.SUPPORT_CHAT)
            )

    elif len(m.command) >= 2:
        query = " ".join(m.command[1:])
        file = await yt.search(query, sent.id, video=video)
        if not file:
            return await sent.edit_text(
                m.lang["play_not_found"].format(config.SUPPORT_CHAT)
            )

    if not file:
        return await sent.edit_text(m.lang["play_usage"])

    if file.duration_sec > config.DURATION_LIMIT:
        return await sent.edit_text(
            m.lang["play_duration_limit"].format(config.DURATION_LIMIT // 60)
        )

    if await db.is_logger():
        await utils.play_log(m, file.title, file.duration)

    file.user = mention
    if m.from_user:
        file.user_id = m.from_user.id
        file.user_name = m.from_user.first_name or "User"
        file.user_username = f"@{m.from_user.username}" if m.from_user.username else ""
    elif m.chat:
        file.user_name = m.chat.title or "Channel"
        file.user_username = f"@{m.chat.username}" if m.chat.username else ""
    if force:
        queue.force_add(m.chat.id, file)
    else:
        position = queue.add(m.chat.id, file)

        if await db.get_call(m.chat.id):
            rich_on = await db.is_rich_media()
            if rich_on:
                try:
                    rich_blocks = [
                        types.InputRichBlockBlockQuotation(
                            blocks=[
                                types.InputRichBlockParagraph(
                                    text=[
                                        types.RichTextCustomEmoji(str(emojis.IDS.PLAY), "▶️"),
                                        f"   تمت الإضافة إلى قائمة الانتظار #{position}",
                                    ]
                                )
                            ]
                        ),
                        types.InputRichBlockParagraph(
                            text=[
                                types.RichTextCustomEmoji(str(emojis.IDS.NOTE), "🎵"),
                                "   ",
                                types.RichTextBold("المقطع ⇜ "),
                                types.RichTextUrl(text=file.title, url=file.url),
                            ]
                        ),
                        types.InputRichBlockParagraph(
                            text=[
                                types.RichTextCustomEmoji(str(emojis.IDS.SPARKLE_S), "⏱"),
                                "   ",
                                types.RichTextBold("المدة ⇜ "),
                                str(file.duration),
                            ]
                        ),
                        types.InputRichBlockParagraph(
                            text=[
                                types.RichTextCustomEmoji(str(emojis.IDS.MEMBER), "👤"),
                                "   ",
                                types.RichTextBold("بواسطة ⇜ "),
                                mention,
                            ]
                        ),
                    ]
                    rich_blocks.extend(
                        buttons.play_queued(m.chat.id, file.id, m.lang["play_now"], rich=True)
                    )
                    await sent.delete()
                    await app.send_rich_message(
                        chat_id=m.chat.id,
                        rich_message=types.InputRichMessage(blocks=rich_blocks),
                    )
                except Exception:
                    await sent.edit_text(
                        m.lang["play_queued"].format(
                            position,
                            file.url,
                            file.title,
                            file.duration,
                            mention,
                        ),
                        reply_markup=buttons.play_queued(
                            m.chat.id, file.id, m.lang["play_now"]
                        ),
                    )
            else:
                await sent.edit_text(
                    m.lang["play_queued"].format(
                        position,
                        file.url,
                        file.title,
                        file.duration,
                        mention,
                    ),
                    reply_markup=buttons.play_queued(
                        m.chat.id, file.id, m.lang["play_now"]
                    ),
                )
            if tracks:
                added = playlist_to_queue(m.chat.id, tracks)
                await app.send_message(
                    chat_id=m.chat.id,
                    text=m.lang["playlist_queued"].format(len(tracks)) + added,
                )
            return
    if not file.file_path:
        fname = f"/root/downloads/{file.id}.{'mp4' if video else 'webm'}"
        if Path(fname).exists():
            file.file_path = fname
        else:
            await sent.edit_text(m.lang["play_downloading"])
            file.file_path = await yt.download(file.id, video=video)
    await anon.play_media(chat_id=m.chat.id, message=sent, media=file)
    if not tracks:
        return
    added = playlist_to_queue(m.chat.id, tracks)
    await app.send_message(
        chat_id=m.chat.id,
        text=m.lang["playlist_queued"].format(len(tracks)) + added,
    )


@app.on_message(filters.regex(r"^◦ تشغيل مخصص ◦$") & filters.private, group=15454788)
@lang.language()
async def custom_play_hndlr(client, message):
    user_id = message.from_user.id
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} هذا الأمر مخصص للمطورين فقط\n√")
    
    # Ask for Group ID / Username
    ask_group = await zom_ask(client, message, "<blockquote><b>◕ أرسل الآن آيدي الجروب أو يوزره\n√</b></blockquote>")
    if not ask_group or not ask_group.text: return
    group_input = ask_group.text.strip()
    
    # Cast to int if numeric (handling negative signs for groups)
    if group_input.startswith("-") and group_input[1:].isdigit():
        try:
            group_input = int(group_input)
        except ValueError:
            pass
    elif group_input.isdigit():
        try:
            group_input = int(group_input)
        except ValueError:
            pass
            
    try:
        chat = await client.get_chat(group_input)
        chat_id = chat.id
    except Exception as e:
        return await message.reply_text(f"{emojis.cross()} تعذر العثور على الجروب: {e}")
    
    # Check Queue Limit
    if len(queue.get_queue(chat_id)) >= config.QUEUE_LIMIT:
        return await message.reply_text(f"{emojis.cross()} قائمة الانتظار في **{chat.title}** ممتلئة ({config.QUEUE_LIMIT})")

    # Ask for Media / Song Name
    ask_media = await zom_ask(client, message, "<blockquote><b>◕ أرسل الآن اسم الأغنية أو ملف صوتي/فيديو\n√</b></blockquote>")
    if not ask_media: return
    
    sent_private = await message.reply_text("⏳ جاري المعالجة...")
    sent_private.lang = message.lang

    video = False
    file = None
    
    # Check if user sent a file or replied to one
    media_msg = None
    if tg.get_media(ask_media):
        media_msg = ask_media
    elif ask_media.reply_to_message and tg.get_media(ask_media.reply_to_message):
        media_msg = ask_media.reply_to_message
        
    if media_msg:
        media = media_msg.audio or media_msg.voice or media_msg.video or media_msg.document
        video = bool(getattr(media, "mime_type", "").startswith("video/"))
        file = await tg.download(media_msg, sent_private)
    elif ask_media.text:
        query = ask_media.text
        # Default to audio unless specified or detected in query? 
        # For now keep it as is, standard search.
        file = await yt.search(query, sent_private.id, video=video)
        
    if not file:
        return await sent_private.edit_text(f"{emojis.cross()} لم يتم العثور على نتائج.")

    # Check duration
    if file.duration_sec > config.DURATION_LIMIT:
        return await sent_private.edit_text(f"{emojis.cross()} الملف طويل جداً. الحد الأقصى {config.DURATION_LIMIT // 60} دقيقة.")

    file.user = message.from_user.mention

    # Assistant Check & Join Logic
    assistant = await db.get_client(chat_id)
    try:
        await assistant.get_chat_member(chat_id, assistant.id)
    except Exception:
        try:
            await sent_private.edit_text(f"⏳ جاري انضمام المساعد ({assistant.name}) إلى الجروب...")
            invite_link = chat.invite_link
            if not invite_link:
                try:
                    invite_link = await client.export_chat_invite_link(chat_id)
                except Exception:
                    return await sent_private.edit_text("❌ البوت يحتاج صلاحية (إضافة أعضاء) لدعوة المساعد.")
            
            await assistant.join_chat(invite_link)
        except Exception as e:
            return await sent_private.edit_text(f"❌ حدث خطأ أثناء محاولة انضمام المساعد: {e}")

    # Check if something is playing in the target group
    if await db.get_call(chat_id):
        position = queue.add(chat_id, file)
        await sent_private.edit_text(f"{emojis.check()} تم إضافة الأغنية إلى قائمة الانتظار في الجروب: **{chat.title}**\nالترتيب: {position}")
        await client.send_message(chat_id, f"➕ تم إضافة **{file.title}** إلى قائمة الانتظار بواسطة المطور.")
        return

    # If nothing is playing, send UI message to the group
    sent_group = await client.send_message(chat_id, "⏳ جاري بدء التشغيل...")
    sent_group.lang = message.lang
    
    # Add to queue
    queue.add(chat_id, file)
    
    # Download if needed
    if not file.file_path:
        await sent_private.edit_text("⏳ جاري التحميل...")
        file.file_path = await yt.download(file.id, video=video)
    
    # Play
    try:
        await anon.play_media(chat_id=chat_id, message=sent_group, media=file)
        await sent_private.edit_text(f"{emojis.check()} تم بدء التشغيل في الجروب: {chat.title}")
    except Exception as e:
        await sent_private.edit_text(f"{emojis.cross()} حدث خطأ أثناء التشغيل: {e}")
        await sent_group.edit_text(f"{emojis.cross()} حدث خطأ أثناء التشغيل المخصص: {e}")

@app.on_message(filters.command(["مين مشغل", "مشغل", "مين شغل"], ""), group=5840008)
async def who_is_playing(_, m: types.Message):
    playing = queue.get_current(m.chat.id)
    if not playing:
        return await m.reply_text(f"<b>{emojis.bullet()} لا يوجد شيء يعمل حالياً\n√</b>")
    await m.reply_text(f"<b>{emojis.bullet()} الذي قام بالتشغيل : {playing.user}\n√</b>")
