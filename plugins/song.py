import os
import asyncio
from pyrogram import filters, types
from pyrogram.enums import ButtonStyle
from zombie import app, yt, lang, queue
from zombie.helpers import buttons, emojis
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.errors import FilePartInvalid, RPCError

@app.on_message(filters.command(["تحميل", "song", "يوت", "يوتيوب"], ""), group=5188870)
@lang.language()
async def song_downloader(client, m: types.Message):
    if len(m.command) < 2:
        return await m.reply_text(f"{emojis.STATUS.BULLET} يرجى كتابة اسم الاغنية المراد تحميلها")
    query = " ".join(m.command[1:])
    sent = await m.reply_text(emojis.custom(emojis.TEXT.SPARKLE, "✨"))
    track = await yt.search(query, sent.id)
    if not track:
        return await sent.edit_text(f"{emojis.STATUS.BULLET} لم يتم العثور على الاغنية")
    try:
        file_path = await yt.download(track.id, title=track.title)
        if not file_path:
            return await sent.edit_text(f"{emojis.STATUS.BULLET} فشل في تحميل الاغنية")
        import html
        import aiohttp
        title = track.title or "Unknown"
        duration = track.duration_sec or 0
        thumb_path = None
        if track.thumbnail:
            try:
                thumb_path = f"/root/photos/{track.id}.jpg"
                async with aiohttp.ClientSession() as session:
                    async with session.get(track.thumbnail) as resp:
                        if resp.status == 200:
                            with open(thumb_path, "wb") as f:
                                f.write(await resp.read())
            except:
                thumb_path = None
        keyboard = InlineKeyboardMarkup([
            [buttons.smart_btn("تشغيل الان", callback_data=f"play_now {track.id}", icon_id=emojis.BTN.PLAY_NOW, fallback_emoji=emojis.STATUS.PLAY, style=ButtonStyle.SUCCESS)]
        ])
        for attempt in range(3):
            try:
                await m.reply_audio(
                    audio=file_path,
                    caption=f"◍ تم التحميل: <b>{html.escape(title)}</b>\n◍ بواسطة: {m.from_user.mention if m.from_user else 'Unknown'}",
                    title=title,
                    duration=duration,
                    reply_markup=keyboard,
                    thumb=thumb_path
                )
                break
            except (FilePartInvalid, RPCError) as e:
                if attempt == 2:
                    raise e
                await asyncio.sleep(2)
        await sent.delete()
        if file_path and os.path.exists(file_path):
            os.remove(file_path)
        if thumb_path and os.path.exists(thumb_path):
            os.remove(thumb_path)
    except Exception as e:
        try:
            await sent.edit_text(f"{emojis.STATUS.CROSS} حدث خطأ: {e}")
        except:
            await m.reply_text(f"{emojis.STATUS.CROSS} حدث خطأ: {e}")
