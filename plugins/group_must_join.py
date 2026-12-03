import asyncio
from pyrogram import filters, Client
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.enums import ChatMemberStatus, ButtonStyle
from zombie import app
from zombie.helpers import buttons, emojis
from zombie.core.mongo import mongo
from zombie.admin.ask import zom_ask
from zombie.core.permissions import is_group_admin, is_group_owner, is_group_creator, is_main_developer, is_sub_developer
from config import OWNER_ID, bot_id, BOU_USER, zombie_id

# Collection for group subscriptions
group_subs_collection = mongo.db["group_subscriptions"]

# --- Database Helpers ---
async def get_group_channels(chat_id: int):
    doc = await group_subs_collection.find_one({"_id": chat_id})
    return doc.get("channels", []) if doc else []

async def add_group_channel(chat_id: int, channel: str):
    await group_subs_collection.update_one(
        {"_id": chat_id},
        {"$addToSet": {"channels": channel}},
        upsert=True
    )

async def remove_group_channel(chat_id: int, channel: str):
    await group_subs_collection.update_one(
        {"_id": chat_id},
        {"$pull": {"channels": channel}}
    )

# --- Commands ---

@app.on_message(filters.command("اضف قناه اشتراك", "") & filters.group, group=88214)
async def add_group_sub(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else None
    if not user_id: return

    # Permission check
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text("◍ هذا الأمر خاص بالمنشئ والمالكين فقط\n√")

    try:
        ask = await zom_ask(client, message, "◍ أرسل الآن معرف القناة أو رابطها (مثال: @ChannelName)\n√")
        if not ask: return
        
        channel = ask.text.strip().replace("https://t.me/", "").replace("@", "")
        await add_group_channel(message.chat.id, channel)
        await message.reply_text(f"◍ تم إضافة القناة @{channel} بنجاح لقائمة الاشتراك الإجباري\n√")
    except Exception as e:
        await message.reply_text(f"{emojis.STATUS.CROSS} حدث خطأ: {e}")

@app.on_message(filters.command("حذف قناه اشتراك", "") & filters.group, group=88215)
async def del_group_sub(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else None
    if not user_id: return

    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text("◍ هذا الأمر خاص بالمنشئ والمالكين فقط\n√")

    try:
        ask = await zom_ask(client, message, "◍ أرسل معرف القناة المراد حذفها\n√")
        if not ask: return
        
        channel = ask.text.strip().replace("https://t.me/", "").replace("@", "")
        await remove_group_channel(message.chat.id, channel)
        await message.reply_text(f"◍ تم حذف القناة @{channel} من قائمة الاشتراك الإجباري\n√")
    except Exception as e:
        await message.reply_text(f"{emojis.STATUS.CROSS} حدث خطأ: {e}")

@app.on_message(filters.command("قنوات الاشتراك", "") & filters.group, group=88216)
async def list_group_subs(client: Client, message: Message):
    channels = await get_group_channels(message.chat.id)
    if not channels:
        return await message.reply_text("◍ لا توجد قنوات اشتراك إجباري مضافة لهذا الجروب\n√")
    
    text = "◍ قنوات الاشتراك الإجباري لهذا الجروب:\n\n"
    for i, ch in enumerate(channels, 1):
        text += f"{i}- @{ch}\n"
    await message.reply_text(text)

# --- Enforcement ---

@app.on_message(filters.group & (filters.text | filters.media) & ~filters.service, group=-100)
async def check_group_subscription(client: Client, message: Message):
    if not message.from_user: return
    user_id = message.from_user.id

    exempt = any([
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_group_creator(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id]
    ])
    if exempt: return
    if user_id == (await client.get_me()).id: return
    channels = await get_group_channels(message.chat.id)
    if not channels: return
    for channel in channels:
        try:
            member = await client.get_chat_member(channel, user_id)
            if member.status in [ChatMemberStatus.BANNED, ChatMemberStatus.LEFT]:
                raise Exception("Not subscribed")
        except Exception:
            try:
                await message.delete()
            except:
                pass
            
            keyboard = InlineKeyboardMarkup([
                [buttons.smart_btn("اضغط للاشتراك بالقناة", url=f"https://t.me/{channel}", icon_id=emojis.BTN.CHECK, fallback_emoji=emojis.STATUS.CHECK, style=ButtonStyle.SUCCESS)]
            ])
            try:
                await message.reply_text(
                    f"<blockquote><b>◍ عذراً عزيزي {message.from_user.mention}،\n◍ يجب عليك الاشتراك في قناة الجروب أولاً لتتمكن من إرسال الرسائل.\n\n◍ القناة: @{channel}</b></blockquote>",
                    reply_markup=keyboard
                )
            except:
                pass
            message.stop_propagation()
            return