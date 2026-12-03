import asyncio
from pathlib import Path
from pyrogram import filters, enums
import requests
from zombie import anon, app, config, db, lang, queue, tg, yt
from zombie.helpers import buttons, utils, emojis
from zombie.core.mongo import mongo
from datetime import datetime
from zombie.helpers._play import checkUB
from zombie.plugins.must_join import checkg_member_status
from config import app2
from zombie.plugins.must_join import checkg_member_status
from pyrogram.types import (InlineKeyboardButton,CallbackQuery,
                            InlineKeyboardMarkup, ReplyKeyboardMarkup, Message)
                            
from pytgcalls.types import MediaStream, GroupCallConfig
from pytgcalls.types.stream import AudioQuality

@app.on_message(filters.regex("^مين في الكول$") | filters.regex("^مين ف الكول$"), group=68656565)
async def vc_members(client, message):
    
    msg = await message.reply_text("🔄 جاري جمع بيانات المشاركين في المكالمة...")
    userbot = await mongo.get_assistant(message.chat.id)
    try:
        await userbot.play(
            message.chat.id,
            MediaStream(
                "/root/sanad/audio/me.mp3",
                audio_parameters=AudioQuality.HIGH,
                video_flags=MediaStream.Flags.IGNORE,
            )
        )
    except Exception as e:
        print(f"{emojis.STATUS.CROSS} حدث خطأ أثناء انضمام الحساب المساعد للكول: {e}")
        pass

    TEXT = "<b><blockquote>تفاصيل المشاركين في المكالمة الصوتية</b></blockquote>\n\n"
    count = 0
    participants = await userbot.get_participants(message.chat.id)
    try:
        for participant in participants:
            count += 1
            user = await client.get_users(participant.user_id)
            TEXT += (
                f"<b>{count}- {user.mention}\n"
            )
        if count == 0:
            await msg.edit("<b><blockquote>لا يوجد احد في المكالمة حاليا...</b></blockquote>")
            return
        await msg.edit(TEXT)
        await userbot.leave_call(message.chat.id)
    except Exception as e:
        await msg.edit(f"{emojis.cross()} حدث خطأ:\n`{e}`")
#..........................................   دعوه    ................................................................
@app.on_message(filters.video_chat_members_invited)
async def zoharyy(client, message): 
           text = f"- قام {message.from_user.mention}\n - بدعوة : "
           x = 0
           for user in message.video_chat_members_invited.users:
             try:
               text += f'<a href="tg://user?id={user.id}">{user.first_name}</a>'
               x += 1
             except Exception:
               pass
           try:
             await message.reply(f"{text} ")
           except:
             pass           

@app.on_message(filters.video_chat_ended)
async def brah2(client, message):
    da = message.video_chat_ended.duration
    ma = divmod(da, 60)
    ho = divmod(ma[0], 60)
    day = divmod(ho[0], 24)
    if da < 60:
       await message.reply(f"- تم انهاء مكالمة الفيديو مدتها {da} ثواني")        
    elif 60 < da < 3600:
        if 1 <= ma[0] < 2:
            await message.reply(f"- تم انهاء مكالمة الفيديو مدتها دقيقه")
        elif 2 <= ma[0] < 3:
            await message.reply(f"- تم انهاء مكالمة الفيديو مدتها دقيقتين")
        elif 3 <= ma[0] < 11:
            await message.reply(f"- تم انهاء مكالمة الفيديو مدتها {ma[0]} دقايق")  
        else:
            await message.reply(f"- تم إنهاء مكالمة الفيديو مدتها {ma[0]} دقيقه")
    elif 3600 < da < 86400:
        if 1 <= ho[0] < 2:
            await message.reply(f"- تم انهاء مكالمة الفيديو مدتها ساعه")
        elif 2 <= ho[0] < 3:
            await message.reply(f"- تم انهاء مكالمة الفيديو مدتها ساعتين")
        elif 3 <= ho[0] < 11:
            await message.reply(f"- تم انهاء مكالمة الفيديو مدتها {ho[0]} ساعات")  
        else:
            await message.reply(f"- تم إنهاء مكالمة الفيديو مدتها {ho[0]} ساعة")
    else:
        if 1 <= day[0] < 2:
            await message.reply(f"- تم انهاء مكالمة الفيديو مدتها يوم")
        elif 2 <= day[0] < 3:
            await message.reply(f"- تم انهاء مكالمة الفيديو مدتها يومين")
        elif 3 <= day[0] < 11:
            await message.reply(f"- تم انهاء مكالمة الفيديو مدتها {day[0]} ايام")  
        else:
            await message.reply(f"- تم إنهاء مكالمة الفيديو مدتها {day[0]} يوم")
