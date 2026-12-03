# Voice Broadcast to Active Group Calls
# إذاعة صوتية للمكالمات النشطة

import os
import asyncio
from pyrogram import filters, Client
from pyrogram.types import Message
from pytgcalls import types as tg_types
from config import OWNER_ID, zombie_id
from zombie import app, db, queue
from zombie.admin.ask import zom_ask
from zombie.plugins.ranks import is_main_developer, is_sub_developer


@app.on_message(filters.command(["اذاعة صوتية", "اذاعه صوتيه", "اذاعة صوتيه", "اذاعه صوتية"], "") & filters.private, group=98712340)
async def voice_broadcast(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else None
    if not user_id:
        return
    allowed = any([
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text("◍ هذا الأمر خاص بالمطورين فقط\n√")

    ask = await zom_ask(client, message,
        "🎙 **إذاعة صوتية**\n\n"
        "◍ أرسل المحتوى اللي عايز تذيعه:\n"
        "   📹 فيديو\n"
        "   🎤 رسالة صوتية / ريكورد\n"
        "   🎵 ملف صوتي\n"
        "   📝 نص (هيتحول لصوت تلقائياً)\n\n"
        "◍ أو أرسل /cancel للإلغاء",
        timeout=120
    )
    if not ask:
        return

    if ask.text and ask.text.strip() == "/cancel":
        return await message.reply_text("◍ تم إلغاء الإذاعة الصوتية\n√")

    progress = await message.reply_text("⏳ جاري تجهيز الإذاعة الصوتية...")
    audio_path = None

    try:
        if ask.voice or ask.audio:
            audio_path = await ask.download(file_name="/tmp/broadcast_audio.ogg")
        elif ask.video or ask.video_note:
            video_path = await ask.download(file_name="/tmp/broadcast_video.mp4")
            audio_path = "/tmp/broadcast_audio_extracted.ogg"
            proc = await asyncio.create_subprocess_exec(
                "ffmpeg", "-y", "-i", video_path,
                "-vn", "-acodec", "libopus", "-b:a", "128k", audio_path,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await proc.wait()
            os.remove(video_path)
            if not os.path.exists(audio_path):
                return await progress.edit_text("❌ فشل في استخراج الصوت من الفيديو")
        elif ask.document and ask.document.mime_type and ask.document.mime_type.startswith("audio"):
            audio_path = await ask.download(file_name="/tmp/broadcast_doc_audio.ogg")
        elif ask.text:
            text = ask.text.strip()
            if not text:
                return await progress.edit_text("❌ النص فارغ")
            try:
                from gtts import gTTS
                tts = gTTS(text=text, lang="ar")
                mp3_path = "/tmp/broadcast_tts.mp3"
                tts.save(mp3_path)
                audio_path = "/tmp/broadcast_tts.ogg"
                proc = await asyncio.create_subprocess_exec(
                    "ffmpeg", "-y", "-i", mp3_path,
                    "-acodec", "libopus", "-b:a", "128k", audio_path,
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                await proc.wait()
                os.remove(mp3_path)
            except ImportError:
                return await progress.edit_text("❌ مكتبة gtts غير مثبتة\nثبتها بـ: pip install gtts")
            except Exception as e:
                return await progress.edit_text(f"❌ فشل تحويل النص لصوت: {e}")
        else:
            return await progress.edit_text("❌ نوع الملف غير مدعوم. أرسل صوت أو فيديو أو نص فقط.")

        if not audio_path or not os.path.exists(audio_path):
            return await progress.edit_text("❌ فشل في تحميل الملف الصوتي")

        total = len(db.active_calls)
        success = 0
        failed = 0

        await progress.edit_text(f"📡 جاري الإذاعة في {total} مكالمة...")

        for chat_id in list(db.active_calls):
            try:
                assistant = await db.get_assistant(chat_id)
                stream = tg_types.MediaStream(
                    media_path=audio_path,
                    audio_parameters=tg_types.AudioQuality.HIGH,
                    video_flags=tg_types.MediaStream.Flags.IGNORE,
                    audio_flags=tg_types.MediaStream.Flags.REQUIRED,
                )
                await assistant.play(
                    chat_id=chat_id,
                    stream=stream,
                    config=tg_types.GroupCallConfig(auto_start=False),
                )
                success += 1
            except Exception as e:
                failed += 1
                print(f"Broadcast error in {chat_id}: {e}")

        result = (
            f"✅ تمت الإذاعة الصوتية بنجاح\n\n"
            f"◍ المكالمات الكلية: {total}\n"
            f"◍ نجحت: {success} ✅\n"
            f"◍ فشلت: {failed} ❌"
        )
        await progress.edit_text(result)

    except Exception as e:
        await progress.edit_text(f"❌ حدث خطأ: {e}")
    finally:
        if audio_path and os.path.exists(audio_path):
            try:
                os.remove(audio_path)
            except:
                pass
