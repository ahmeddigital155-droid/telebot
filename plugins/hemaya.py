import asyncio
import json
import os
import random
from pyrogram import enums, filters, types, Client
from config import OWNER_ID, bot_id, BOU_USER, zombie_id, BOT_NAME, channel_source, group
from zombie import app, config, db, lang, anon
from zombie.core.userbot import userbot
from pyrogram.types import ChatPermissions, ChatPrivileges
from zombie.admin.ask import zom_ask, extract_user
from zombie.core.permissions import is_group_admin, is_group_creator, is_group_owner, is_group_vip, is_main_developer, is_sub_developer
from zombie.plugins.start import gen_ot
from zombie.core.mongo import mongo
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
from zombie.helpers import buttons, utils, emojis
from pyrogram.enums import ChatType, ChatMemberStatus, ButtonStyle
from pyrogram.types import (InlineKeyboardButton,CallbackQuery,
                            InlineKeyboardMarkup, ReplyKeyboardMarkup, Message)
from pyrogram.errors import FloodWait

########################################### الاشتراك الاجباري ################################################
collection_premium = mongo.db[f"premium_status"]

async def set_premium_status(status: bool):
    await collection_premium.update_one({}, {"$set": {"premium": status}}, upsert=True)

# async def get_premium_status():
#     premium_data = await collection_premium.find_one({})
#     return premium_data.get("premium", False) if premium_data else False

async def get_premium_status():
    return True

colletion_channel = mongo.db[f"bot_chanels"]

async def add_bot_chanel(channel):
    if not await colletion_channel.find_one({"channel": channel}):
        await colletion_channel.insert_one({"channel": channel})

async def del_bot_chanel(channel):
    await colletion_channel.delete_one({"channel": channel})

async def get_bot_chanels():
    channels = []
    async for doc in colletion_channel.find({}):
        channels.append(doc["channel"])
    return channels


from pyrogram import Client, filters

@app.on_message(filters.command(["id"], "") & filters.reply, group=121240008756)
async def get_emoji_id(client, message):
    if message.reply_to_message.entities:
        for entity in message.reply_to_message.entities:
            if entity.custom_emoji_id:
                await message.reply(f"الـ ID بتاع الإيموجي هو:\n`{entity.custom_emoji_id}`")
                return
    await message.reply("الرسالة دي مفهاش Custom Emoji.")


@app.on_message(filters.command(["◦ اضف قناة الاشتراك الخاص ◦"], "") & filters.private,group=12124688756)
async def asads_sub(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◍ هذا الامر خاص بالمطور والمطور الاساسى فقط\n√")
    if await get_premium_status():
        cancel_markup = buttons.cancel_markup(callback_data="cancel_add", text="إلغاء العملية")
        ask1 = await zom_ask(client, message, "◍ أرسل معرف القناة مثال: @ChannelName\n◍ وتأكد من رفع البوت مشرف فالقناة 👮🏻‍♂️\n√")
        channel_username = ask1.text.strip().replace("@", "")
        await add_bot_chanel(channel_username)
        await client.send_message(message.chat.id, f"◍ تم اضافة القناة للبوت {emojis.check()}\n√")
    else:
        await message.reply_text(f"◍ عذرا عزيزي هذا الامر خاص بقسم المدفوع 🖱\n◍ تواصل مع مطور السورس للاشتراك 💸\n√")

@app.on_message(filters.command(["◦ حذف قناة الاشتراك الخاص ◦"], "") & filters.private,group=1982112456)
async def aaddel_sub(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◍ هذا الامر خاص بالمطور والمطور الاساسى فقط\n√")
    if await get_premium_status():
        cancel_markup = buttons.cancel_markup(callback_data="cancel_add", text="إلغاء العملية")
        ask1 = await zom_ask(client, message, "◍ أرسل معرف القناة مثال: @ChannelName\n√")
        channel_username = ask1.text.strip().replace("@", "")
        await del_bot_chanel(channel_username)
        await client.send_message(message.chat.id, f"◍ تم حذف القناة {emojis.cross()}\n√")
    else:
        await message.reply_text(f"◍ عذرا عزيزي هذا الامر خاص بقسم المدفوع 🖱\n◍ تواصل مع مطور السورس للاشتراك 💸\n√")

  
@app.on_message(filters.command(["◦ قنوات الاشتراك الخاص ◦"], "") & filters.private,group=1531445465)
async def channells(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◍ هذا الامر خاص بالمطور والمطور الاساسى فقط\n√")
    if await get_premium_status():
        channels = await get_bot_chanels()
        if not channels:
            return await message.reply_text(f"❌ لا توجد قنوات اشتراك إجبارية للبوت @{BOU_USER}.")
        text = f"📋 قنوات الاشتراك الإجباري للبوت @{BOU_USER}:\n\n"
        text += "\n".join([f"{i + 1}- @{channel}" for i, channel in enumerate(channels)])
        await message.reply_text(text)
    else:
        await message.reply_text(f"◍ عذرا عزيزي هذا الامر خاص بقسم المدفوع 🖱\n◍ تواصل مع مطور السورس للاشتراك 💸\n√")


collection_channel = mongo.db[f"bot_channels"]

async def add_bot_channel(channel):
    if not await collection_channel.find_one({"channel": channel}):
        await collection_channel.insert_one({"channel": channel})

async def del_bot_channel(channel):
    await collection_channel.delete_one({"channel": channel})

async def get_bot_channels():
    channels = []
    async for doc in collection_channel.find({}):
        channels.append(doc["channel"])
    return channels

@app.on_message(filters.command("◦ اضف قناة الاشتراك ◦", "") & filters.private, group=54888)
async def add_bot_subscription(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◍ هذا الامر خاص بالمطور والمطور الاساسى فقط\n√")
    if await get_premium_status():
        cancel_markup = buttons.cancel_markup(callback_data="cancel_add", text="إلغاء العملية")
        ask1 = await zom_ask(client, message, "◍ أرسل معرف القناة مثال: @ChannelName\n◍ وتأكد من رفع البوت مشرف فالقناة 👮🏻‍♂️\n√")
        channel_username = ask1.text.strip().replace("@", "")
        await add_bot_channel(channel_username)
        await client.send_message(message.chat.id, f"◍ تم اضافة القناة للبوت {emojis.check()}\n√")
    else:
        await message.reply_text(f"◍ عذرا عزيزي هذا الامر خاص بقسم المدفوع 🖱\n◍ تواصل مع مطور السورس للاشتراك 💸\n√")

@app.on_message(filters.command("◦ حذف قناة الاشتراك ◦", "") & filters.private, group=544547)
async def remove_bot_subscription(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◍ هذا الامر خاص بالمطور والمطور الاساسى فقط\n√")
    if await get_premium_status():
        cancel_markup = buttons.cancel_markup(callback_data="cancel_add", text="إلغاء العملية")
        ask1 = await zom_ask(client, message, "◍ أرسل معرف القناة مثال: @ChannelName\n√")
        channel_username = ask1.text.strip().replace("@", "")
        await del_bot_channel(channel_username)
        await client.send_message(message.chat.id, f"◍ تم حذف القناة {emojis.cross()}\n√")
    else:
        await message.reply_text(f"◍ عذرا عزيزي هذا الامر خاص بقسم المدفوع 🖱\n◍ تواصل مع مطور السورس للاشتراك 💸\n√")

@app.on_message(filters.command("◦ قنوات الاشتراك ◦", "") & filters.private, group=54454)
async def list_bot_subscriptions(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("◍ هذا الامر خاص بالمطور والمطور الاساسى فقط\n√")
    if await get_premium_status():
        channels = await get_bot_channels()
        if not channels:
            return await message.reply_text(f"❌ لا توجد قنوات اشتراك إجبارية للبوت @{BOU_USER}.")
        text = f"📋 قنوات الاشتراك الإجباري للبوت @{BOU_USER}:\n\n"
        text += "\n".join([f"{i + 1}- @{channel}" for i, channel in enumerate(channels)])
        await message.reply_text(text)
    else:
        await message.reply_text(f"◍ عذرا عزيزي هذا الامر خاص بقسم المدفوع 🖱\n◍ تواصل مع مطور السورس للاشتراك 💸\n√")
########################################### الاشتراك الاجباري ################################################
