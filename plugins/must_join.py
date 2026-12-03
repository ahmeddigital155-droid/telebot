import asyncio
import json
import os
import random
from pyrogram import enums, filters, types, Client
from config import OWNER_ID, bot_id, BOU_USER, zombie_id, BOT_NAME, channel_source, group
from zombie import app, config, db, lang, anon
from zombie.core.userbot import userbot
from pyrogram.types import ChatPermissions, ChatPrivileges
from zombie.core.mongo import mongo
from zombie.plugins.hemaya import collection_channel, colletion_channel
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
from zombie.helpers import buttons, utils, emojis
from pyrogram.enums import ChatType, ChatMemberStatus, ButtonStyle
from pyrogram.types import (InlineKeyboardButton,CallbackQuery,
                            InlineKeyboardMarkup, ReplyKeyboardMarkup, Message)
from pyrogram.errors import FloodWait, UserNotParticipant, ChatAdminRequired
from zombie.core.permissions import is_main_developer, is_sub_developer


async def get_bot_chanels():
    channels = []
    async for doc in colletion_channel.find({}):
        channels.append(doc["channel"])
    return channels


async def check_chat_member_status(user_id, message, client=None):
    if client is None:
        client = app
    if not user_id or user_id == "None":
        user_id = message.from_user.id if message.from_user else None
    if not user_id:
        return True
    try:
        user_id = int(user_id)
    except (ValueError, TypeError):
        return True

    if user_id in [OWNER_ID, zombie_id] or await is_main_developer(user_id) or await is_sub_developer(user_id):
        return True

    private_channels = await get_bot_chanels()
    general_channels = await get_bot_channels()
    required_channels = list(dict.fromkeys(private_channels + general_channels))
    for channel in required_channels:
        try:
            member = await client.get_chat_member(channel, user_id)
            if member.status in [ChatMemberStatus.BANNED, ChatMemberStatus.LEFT]:
                raise UserNotParticipant
        except (UserNotParticipant, Exception) as e:
            if isinstance(e, ChatAdminRequired):
                continue
            try:
                await message.delete()
            except Exception:
                pass

            keyboard = InlineKeyboardMarkup(
                [[buttons.smart_btn("اضغط هنا للاشتراك بالقناة", url=f"https://t.me/{channel}", icon_id=emojis.BTN.CHECK, fallback_emoji=emojis.STATUS.CHECK, style=ButtonStyle.SUCCESS)]]
            )
            text = (
                "<blockquote><b>"
                "عذراً عزيزي يجب عليك الاشتراك في القناة أولاً.\n"
                "قناة الاشتراك:\n"
                f"➜ @{channel}"
                "</b></blockquote>"
            )
            try:
                await client.send_message(chat_id=message.chat.id, text=text, reply_markup=keyboard)
            except Exception:
                pass
            return False
    return True


async def get_bot_channels():
    channels = []
    async for doc in collection_channel.find({}):
        channels.append(doc["channel"])
    return channels


async def checkg_member_status(user_id, message):
    if not user_id or user_id == "None":
        user_id = message.from_user.id if message.from_user else None
    if not user_id:
        return True
    try:
        user_id = int(user_id)
    except (ValueError, TypeError):
        return True

    if user_id in [OWNER_ID, zombie_id] or await is_main_developer(user_id) or await is_sub_developer(user_id):
        return True

    private_channels = await get_bot_chanels()
    general_channels = await get_bot_channels()
    required_channels = list(dict.fromkeys(private_channels + general_channels))
    for channel in required_channels:
        try:
            member = await app.get_chat_member(channel, user_id)
            if member.status in [ChatMemberStatus.BANNED, ChatMemberStatus.LEFT]:
                raise UserNotParticipant
        except (UserNotParticipant, Exception) as e:
            if isinstance(e, ChatAdminRequired):
                continue
            try:
                await message.delete()
            except Exception:
                pass

            keyboard = InlineKeyboardMarkup(
                [[buttons.smart_btn("اضغط هنا للاشتراك بالقناة", url=f"https://t.me/{channel}", icon_id=emojis.BTN.CHECK, fallback_emoji=emojis.STATUS.CHECK, style=ButtonStyle.SUCCESS)]]
            )
            text = (
                "<blockquote><b>"
                "عذراً عزيزي يجب عليك الاشتراك في القناة أولاً.\n"
                "قناة الاشتراك:\n"
                f"➜ @{channel}"
                "</b></blockquote>"
            )
            try:
                await app.send_message(chat_id=message.chat.id, text=text, reply_markup=keyboard)
            except Exception:
                pass
            return False
    return True
