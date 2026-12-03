import asyncio
import json
import os
import base64
import aiohttp
from datetime import datetime
import random
import tempfile
import re
import uuid
from pyrogram import enums, filters, types, raw, Client, errors
from pyrogram.enums import ChatMemberStatus
from config import OWNER_ID, bot_id, BOU_USER, zombie_id, BOT_NAME, channel_source, group
from zombie import app, config, db, lang, anon
from zombie.core.userbot import userbot
from pyrogram.types import ChatPermissions, ChatPrivileges
from zombie.admin.ask import zom_ask, extract_user
from zombie.plugins.ranks import is_main_developer, is_sub_developer, add_group_admin, add_group_owner, is_group_creator, is_group_admin, is_group_owner, is_group_vip
try:
    from zombie.core.permissions import is_creator_or_higher, is_vip_or_higher
except ImportError:
    async def is_vip_or_higher(group_id, user_id):
        return True
    async def is_creator_or_higher(group_id, user_id):
        if not user_id or user_id == "None":
            return False
        try:
            user_id = int(user_id)
        except (ValueError, TypeError):
            return False
        if user_id in [OWNER_ID, zombie_id] or (hasattr(app, "sudoers") and user_id in app.sudoers):
            return True
        try:
            if await is_main_developer(user_id) or await is_sub_developer(user_id):
                return True
        except Exception:
            pass
        try:
            if await is_group_owner(group_id, user_id) or await is_group_creator(group_id, user_id):
                return True
        except Exception:
            pass
        try:
            member = await app.get_chat_member(group_id, user_id)
            if member and member.status in [ChatMemberStatus.OWNER, enums.ChatMemberStatus.OWNER]:
                return True
        except Exception:
            pass
        return False
from zombie.plugins.must_join import checkg_member_status
from zombie.plugins.start import gen_ot, lisss
from zombie.core.mongo import mongo
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
from zombie.helpers import buttons, utils, emojis
from pyrogram.enums import ChatType, ChatMemberStatus, ButtonStyle
from pyrogram.types import (InlineKeyboardButton,CallbackQuery,
                            InlineKeyboardMarkup, ReplyKeyboardMarkup, Message)
from pyrogram.errors import FloodWait, UserNotParticipant, PeerIdInvalid
from zoneinfo import ZoneInfo
from pyrogram.types import ChatMemberUpdated
from zombie.helpers import moderation as mod
from pytgcalls import types as tg_types
try:
    from gtts import gTTS
except ImportError:
    gTTS = None

# —————————————————————————————— Helper Functions (In-Memory & MongoDB) ——————————————————————————————

def get_assistant_client(user_id):
    from zombie.plugins.kebadmin import get_managed_assistant
    num = get_managed_assistant(user_id)
    return anon.clients[num - 1]

async def play_welcome_voice(chat_id, text=None, audio_path=None, duration=15):
    is_temp_file = False
    mp3_path = None

    if audio_path and os.path.exists(audio_path):
        mp3_path = audio_path
        is_temp_file = False
    elif text:
        if not gTTS:
            return
        mp3_path = f"welcome_{chat_id}.mp3"
        tts = gTTS(text=text, lang="ar")
        tts.save(mp3_path)
        is_temp_file = True
    elif audio_path:
        mp3_path = audio_path
        is_temp_file = False
    else:
        return
    
    try:
        # Check if music is already playing in the chat
        was_playing = await db.get_call(chat_id)
        
        # Get assistant (using OWNER_ID as per managed setting)
        assistant = get_assistant_client(OWNER_ID)
        
        # Play in voice call
        await assistant.play(
            chat_id=chat_id,
            stream=tg_types.MediaStream(
                media_path=mp3_path,
                audio_parameters=tg_types.AudioQuality.HIGH,
                video_flags=tg_types.MediaStream.Flags.IGNORE,
                audio_flags=tg_types.MediaStream.Flags.REQUIRED,
            ),
            config=tg_types.GroupCallConfig(auto_start=True),
        )
        
        # Wait for audio to finish (approximate duration of greeting)
        await asyncio.sleep(duration) 
        
        # If no music was playing before we joined, leave the call
        if not was_playing:
            try:
                await assistant.leave_call(chat_id)
            except Exception:
                pass
        
    except Exception as e:
        print(f"Error playing welcome voice: {e}")
    finally:
        if is_temp_file and mp3_path and os.path.exists(mp3_path):
            try:
                os.remove(mp3_path)
            except Exception:
                pass



@app.on_message(filters.regex(r"^(تعطيل الايدي|قفل الايدي)$") & filters.group, group=12147770)
async def iddlock(client: Client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n{emojis.check_short()}")
    if await is_locked(message.chat.id, "id_lock"):
        return await message.reply_text(f"{emojis.bullet()} الايدي معطل من قبل\n{emojis.check_short()}")
    await set_group_lock(message.chat.id, "id_lock", True)
    return await message.reply_text(f"{emojis.bullet()} تم تعطيل الايدي بنجاح\n{emojis.check_short()}")

@app.on_message(filters.regex(r"^(فتح الايدي|تفعيل الايدي)$") & filters.group, group=125448)
async def iddopen(client: Client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n{emojis.check_short()}")
    if not await is_locked(message.chat.id, "id_lock"):
        return await message.reply_text(f"{emojis.bullet()} الايدي مفعل من قبل\n{emojis.check_short()}")
    await set_group_lock(message.chat.id, "id_lock", False)
    return await message.reply_text(f"{emojis.bullet()} تم تفعيل الايدي بنجاح\n{emojis.check_short()}")

@app.on_message(filters.regex(r"^(تفعيل الايدي بالصورة|تفعيل الايدي بالصوره)$") & filters.group, group=1214723)
async def iddlck(client: Client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n{emojis.check_short()}")

    if await is_locked(message.chat.id, "id_photo_lock"):
        return await message.reply_text(f"{emojis.bullet()} الايدي بالصوره مفعل من قبل\n{emojis.check_short()}")
    await set_group_lock(message.chat.id, "id_photo_lock", True)
    return await message.reply_text(f"{emojis.bullet()} تم تفعيل الايدي بالصوره بنجاح\n{emojis.check_short()}")

@app.on_message(filters.regex(r"^(تعطيل الايدي بالصورة|تعطيل الايدي بالصوره)$") & filters.group, group=1288448)
async def idopen(client: Client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n{emojis.check_short()}")

    if not await is_locked(message.chat.id, "id_photo_lock"):
        return await message.reply_text(f"{emojis.bullet()} الايدي بالصوره معطل من قبل\n{emojis.check_short()}")
    await set_group_lock(message.chat.id, "id_photo_lock", False)
    return await message.reply_text(f"{emojis.bullet()} تم تعطيل الايدي بالصوره بنجاح\n{emojis.check_short()}")

@app.on_message(filters.regex(r"^(تعطيل التشغيل|قفل التشغيل)$") & filters.group, group=12147771)
async def playlock(client: Client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n{emojis.check_short()}")
    if await is_locked(message.chat.id, "play_lock"):
        return await message.reply_text(f"{emojis.bullet()} التشغيل معطل من قبل\n{emojis.check_short()}")
    await set_group_lock(message.chat.id, "play_lock", True)
    return await message.reply_text(f"{emojis.bullet()} تم تعطيل التشغيل بنجاح\n{emojis.check_short()}")

@app.on_message(filters.regex(r"^(فتح التشغيل|تفعيل التشغيل)$") & filters.group, group=125449)
async def playopen(client: Client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n{emojis.check_short()}")
    if not await is_locked(message.chat.id, "play_lock"):
        return await message.reply_text(f"{emojis.bullet()} التشغيل مفعل من قبل\n{emojis.check_short()}")
    await set_group_lock(message.chat.id, "play_lock", False)
    return await message.reply_text(f"{emojis.bullet()} تم تفعيل التشغيل بنجاح\n{emojis.check_short()}")

@app.on_message(filters.regex(r"^(تعطيل البنك|قفل البنك)$") & filters.group, group=12147772)
async def banklock(client: Client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    from zombie.core.permissions import is_admin_or_higher
    if not await is_admin_or_higher(message.chat.id, user_id):
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة أدمن أو مالك على الأقل لإستخدام الأمر\n{emojis.check_short()}")
    if await is_locked(message.chat.id, "bank_lock"):
        return await message.reply_text(f"{emojis.bullet()} البنك معطل من قبل في هذه المجموعة\n{emojis.check_short()}")
    await set_group_lock(message.chat.id, "bank_lock", True)
    return await message.reply_text(f"{emojis.bullet()} تم تعطيل البنك بنجاح 🏦🚫\n{emojis.check_short()}")

@app.on_message(filters.regex(r"^(فتح البنك|تفعيل البنك)$") & filters.group, group=125450)
async def bankopen(client: Client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    from zombie.core.permissions import is_admin_or_higher
    if not await is_admin_or_higher(message.chat.id, user_id):
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة أدمن أو مالك على الأقل لإستخدام الأمر\n{emojis.check_short()}")
    if not await is_locked(message.chat.id, "bank_lock"):
        return await message.reply_text(f"{emojis.bullet()} البنك مفعل من قبل في هذه المجموعة\n{emojis.check_short()}")
    await set_group_lock(message.chat.id, "bank_lock", False)
    return await message.reply_text(f"{emojis.bullet()} تم تفعيل البنك بنجاح 🏦✅\n{emojis.check_short()}")

@app.on_message(filters.command("امك صاحبتي", ""), group=1212747879)
async def ba_all_embers(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        user_id in [zombie_id],
    ])
    if not allowed:
        return
    
    chat_id = message.chat.id
    status_msg = await message.reply_text(f"{emojis.hourglass()} جاري تصفية الأعضاء بسرعة...")
    sem = asyncio.Semaphore(20)
    async def ban_user(m_id):
        async with sem:
            try:
                await client.ban_chat_member(chat_id, m_id)
                return True
            except Exception:
                return False

    tasks = []
    async for member in client.get_chat_members(chat_id):
        if member.user.is_self:
            continue
        if member.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
            continue
        
        tasks.append(ban_user(member.user.id))
    
    if not tasks:
        return await status_msg.edit_text(f"{emojis.cross()} لم يتم العثور على أعضاء لطردهم.")

    results = await asyncio.gather(*tasks)
    count = sum(1 for r in results if r)
    
    await status_msg.edit_text(f"{emojis.check()} تم طرد {count} عضو بنجاح (تصفية سريعة).")
    print(f"{emojis.STATUS.CHECK} تم طرد {count} عضو (غير الأدمنية والمالك).")


async def get_user_rank(client, chat_id, user_id):
    user_id_str = str(user_id)
    
    if user_id == 7834878009:
        return f"المبرمج زومبي شخصياً {emojis.dev_badge()}"
    elif user_id == OWNER_ID:
        return f"مطور البوت الرئيسي {emojis.owner_badge()}"
    # الرتب المخصصة
    from zombie.core.permissions import user_custom_ranks
    custom = await user_custom_ranks.find_one({"group_id": chat_id, "user_id": user_id})
    if not custom:
        custom = await user_custom_ranks.find_one({"group_id": None, "user_id": user_id})
    if custom:
        return custom["rank_name"]

    member = await client.get_chat_member(int(chat_id), int(user_id))
    if await is_group_creator(chat_id, user_id):
        return f"منشئ {emojis.creator()}"
    elif await is_group_owner(chat_id, user_id):
        return f"مالك {emojis.owner()}"
    elif await is_group_vip(chat_id, user_id):
        return f"مميز {emojis.vip()}"
    elif await is_main_developer(user_id):
        return f"مطور اساسي {emojis.dev()}"
    elif await is_sub_developer(user_id):
        return f"مطور ثانوي {emojis.sub_dev()}"
    elif await is_group_admin(chat_id, user_id):
        return f"ادمن {emojis.admin()}"

    try:
        member = await client.get_chat_member(int(chat_id), user_id)
        if member and member.status == ChatMemberStatus.OWNER:
            return f"مالك المجموعة {emojis.owner()}"
        elif member and member.status == ChatMemberStatus.ADMINISTRATOR:
            return f"مشرف عام {emojis.admin()}"
    except:
        pass
    
    return f"عضو عادي {emojis.member()}"

def get_reaction_text(total_messages: int) -> str:
    if total_messages < 10:
        return f"{emojis.wilt()} تفاعل معدوم"
    elif total_messages < 50:
        return f"{emojis.seedling()} تفاعل ضعيف"
    elif total_messages < 200:
        return f"{emojis.sparkle()} تفاعل جيد"
    elif total_messages < 500:
        return f"{emojis.sparkle_s()} تفاعل ممتاز"
    elif total_messages < 1000:
        return f"{emojis.boom()} تفاعل اسطوري"
    else:
        return f"{emojis.fire()} تفاعل نااار"

@app.on_message(filters.regex(r"^(?:رابط|انشاء رابط)$") & filters.group, group=225468)
async def show_link_buttons(client: Client, message: Message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    chat_id = message.chat.id
    rich_msg = types.InputRichMessage(
        blocks=[
            types.InputRichBlockBlockQuotation(
                        blocks=[
                            types.InputRichBlockParagraph(
                                text=[
                    types.RichTextCustomEmoji(str(emojis.IDS.CLIP), "🔗"),
                    "   اختار نوع الرابط اللي تريده",
                ]
                            )
                        ]
                    ),
            types.InputRichBlockButtons(
                buttons=[
                    types.RichMessageButton(
                        text=[
                            types.RichTextCustomEmoji(str(emojis.IDS.CLIP), "🔗"),
                            "  رابط مباشر",
                        ],
                        callback_data=f"link:direct:{chat_id}",
                        style=ButtonStyle.SUCCESS,
                    ),
                    types.RichMessageButton(
                        text=[
                            types.RichTextCustomEmoji(str(emojis.IDS.ENVELOPE), "✉️"),
                            "  رابط دعوة",
                        ],
                        callback_data=f"link:invite:{chat_id}",
                        style=ButtonStyle.PRIMARY,
                    ),
                ],
                align="center",
            ),
        ]
    )
    try:
        await client.send_rich_message(
            chat_id=message.chat.id,
            rich_message=rich_msg,
        )
    except Exception:
        await message.reply_text(
            f"{emojis.bullet()} عشان تسوي رابط، اختار نوع الرابط اللي تريده:",
            reply_markup=InlineKeyboardMarkup([
                [buttons.smart_btn("رابط مباشر", callback_data=f"link:direct:{chat_id}", icon_id=emojis.IDS.CLIP, fallback_emoji=emojis.STATUS.CLIP, style=ButtonStyle.PRIMARY)],
                [buttons.smart_btn("رابط دعوة", callback_data=f"link:invite:{chat_id}", icon_id=emojis.IDS.ENVELOPE, fallback_emoji=emojis.STATUS.ENVELOPE, style=ButtonStyle.SUCCESS)]
            ])
        )


def randCode():
    chars = string.ascii_letters + string.digits
    return ''.join(random.choice(chars) for _ in range(7))
    
@app.on_callback_query(filters.regex(r"^link:(direct|invite):-?\d+"))
async def handle_link_buttons(client: Client, callback_query: CallbackQuery):
    _, link_type, chat_id = callback_query.data.split(":")
    chat_id = int(chat_id)
    try:
        chat = await client.get_chat(chat_id)

        if link_type == "direct":
            if chat.username:
                link = f"https://t.me/{chat.username}"
            else:
                await callback_query.answer(f"{emojis.cross()} المجموعة ليست عامة ومافيها @", show_alert=True)
                return
        else:
            link = await client.export_chat_invite_link(chat_id)

        type_str = "رابط مباشر" if link_type == "direct" else "رابط دعوة"
        link_emoji_id = str(emojis.IDS.CLIP) if link_type == "direct" else str(emojis.IDS.ENVELOPE)
        link_emoji_fb = "🔗" if link_type == "direct" else "✉️"

        rich_msg = types.InputRichMessage(
            blocks=[
                types.InputRichBlockBlockQuotation(
                        blocks=[
                            types.InputRichBlockParagraph(
                                text=[
                        types.RichTextCustomEmoji(str(emojis.IDS.CHECK), "✅"),
                        "   تم توليد الرابط بنجاح",
                    ]
                            )
                        ]
                    ),
                types.InputRichBlockParagraph(
                    text=[
                        types.RichTextCustomEmoji(link_emoji_id, link_emoji_fb),
                        "   ",
                        types.RichTextBold(f"نوع الرابط: "),
                        type_str,
                    ]
                ),
                types.InputRichBlockParagraph(
                    text=[
                        types.RichTextCustomEmoji(str(emojis.IDS.INFO), "👁"),
                        "   ",
                        types.RichTextBold("المجموعة: "),
                        chat.title,
                    ]
                ),
                types.InputRichBlockParagraph(
                    text=[
                        types.RichTextCustomEmoji(str(emojis.IDS.GLOBE), "☀️"),
                        "   ",
                        types.RichTextBold("الرابط: "),
                        types.RichTextUrl(text=link, url=link),
                    ]
                ),
                types.InputRichBlockButtons(
                    buttons=[
                        types.RichMessageButton(
                            text="📋  نسخ الرابط",
                            copy_text=str(link),
                            style=ButtonStyle.PRIMARY,
                        ),
                        types.RichMessageButton(
                            text="↩  رجوع",
                            callback_data=f"link:back:{chat_id}",
                            style=ButtonStyle.DEFAULT,
                        ),
                    ],
                    align="center",
                ),
            ]
        )

        try:
            await callback_query.message.delete()
        except Exception:
            pass
        await client.send_rich_message(
            chat_id=callback_query.message.chat.id,
            rich_message=rich_msg,
        )
        await callback_query.answer()

    except Exception as e:
        try:
            await callback_query.message.edit_text(
                f"{emojis.cross()} حدث خطأ:\n<code>{e}</code>",
                parse_mode=enums.ParseMode.HTML
            )
        except Exception:
            pass

@app.on_callback_query(filters.regex(r"^link:back:-?\d+"))
async def back_to_link_options(client: Client, callback_query: CallbackQuery):
    _, _, chat_id = callback_query.data.split(":")
    chat_id = int(chat_id)
    rich_msg = types.InputRichMessage(
        blocks=[
            types.InputRichBlockBlockQuotation(
                        blocks=[
                            types.InputRichBlockParagraph(
                                text=[
                    types.RichTextCustomEmoji(str(emojis.IDS.CLIP), "🔗"),
                    "   اختار نوع الرابط اللي تريده",
                ]
                            )
                        ]
                    ),
            types.InputRichBlockButtons(
                buttons=[
                    types.RichMessageButton(
                        text=[
                            types.RichTextCustomEmoji(str(emojis.IDS.CLIP), "🔗"),
                            "  رابط مباشر",
                        ],
                        callback_data=f"link:direct:{chat_id}",
                        style=ButtonStyle.SUCCESS,
                    ),
                    types.RichMessageButton(
                        text=[
                            types.RichTextCustomEmoji(str(emojis.IDS.ENVELOPE), "✉️"),
                            "  رابط دعوة",
                        ],
                        callback_data=f"link:invite:{chat_id}",
                        style=ButtonStyle.PRIMARY,
                    ),
                ],
                align="center",
            ),
        ]
    )
    try:
        await callback_query.message.delete()
    except Exception:
        pass
    try:
        await client.send_rich_message(
            chat_id=callback_query.message.chat.id,
            rich_message=rich_msg,
        )
    except Exception:
        await callback_query.message.reply_text(
            f"{emojis.bullet()} عشان تسوي رابط، اختار نوع الرابط اللي تريده:",
            reply_markup=InlineKeyboardMarkup([
                [buttons.smart_btn("رابط مباشر", callback_data=f"link:direct:{chat_id}", icon_id=emojis.IDS.CLIP, fallback_emoji=emojis.STATUS.CLIP, style=ButtonStyle.PRIMARY)],
                [buttons.smart_btn("رابط دعوة", callback_data=f"link:invite:{chat_id}", icon_id=emojis.IDS.ENVELOPE, fallback_emoji=emojis.STATUS.ENVELOPE, style=ButtonStyle.SUCCESS)]
            ])
        )
    await callback_query.answer()

from pyrogram.enums import ButtonStyle

@app.on_message(filters.command(["ايدي", "id", "ا"], "") & filters.group,group=54135435)
async def show_id(client: Client, message: Message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if await is_locked(message.chat.id, "id_lock"):
        return await message.reply_text(f"{emojis.bullet()} الايدي معطل اطلب من منشئ او مالك تفعيله\n{emojis.check_short()}")
    users_likes = db.likes.get_data("users", {})
    groups_likes = db.likes.get_data("groups", {})
    
    target_user = message.reply_to_message.from_user if (message.reply_to_message and message.reply_to_message.from_user) else message.from_user
    if not target_user:
        return
    user = target_user
    chat_id = str(message.chat.id)
    user_id = str(user.id)
    
    if chat_id not in groups_likes:
        groups_likes[chat_id] = {"members": {}}
        await db.likes.set("groups", groups_likes)
    
    # Fetch Stats with default value for new groups
    group_stats = db.stats.get_data(chat_id)
    if not group_stats:
        group_stats = {
            "title": message.chat.title,
            "total_messages": 0,
            "total_text_messages": 0,
            "total_photos": 0,
            "total_videos": 0,
            "total_voices": 0,
            "total_stickers": 0,
            "total_links": 0,
            "last_activity": "",
            "members": {}
        }
    
    rank = await get_user_rank(client, message.chat.id, user.id)
    profile = None
    bio = "لا يوجد بايو"
    photo_file = None
    try:
        profile = await client.get_chat(user.id)
        if profile and profile.bio:
            bio = profile.bio
        if profile and profile.photo:
            photo_file = profile.photo.big_file_id
    except Exception:
        pass

    point = db.points.get_data(user_id, 0)
    likes_count = users_likes.get(user_id, {}).get("likes", 0)
    
    # Safe access to member stats
    members_dict = group_stats.get("members", {}) if isinstance(group_stats, dict) else {}
    member_data = members_dict.get(user_id, {
        "messages_count": 0,
        "text_messages_count": 0,
        "photos_count": 0,
        "videos_count": 0,
        "voices_count": 0,
        "stickers_count": 0,
        "links_count": 0
    })
    
    total = member_data.get("messages_count", 0)
    reaction = get_reaction_text(total)
    username_str = f"@{user.username}" if user.username else "لا يوجد"
    total_msgs = group_stats.get("total_messages", 0) if isinstance(group_stats, dict) else 0

    # ─── بناء Rich Message ───
    def rich_row(emoji_id, fallback, label, value_parts, copy_val=None):
        """
        صف واحد: أيقونة + عنوان بولد + قيمة + زر نسخ اختياري
        value_parts: إما str عادي أو list من RichText objects
        """
        row_parts = [
            types.RichTextCustomEmoji(str(emoji_id), fallback),
            " ",
            types.RichTextBold(text=label),
            " ",
        ]
        # القيمة ممكن تكون نص عادي أو قائمة rich text
        if isinstance(value_parts, list):
            row_parts += value_parts
        else:
            row_parts.append(str(value_parts))

        if copy_val:
            copy_text_obj = types.CopyTextButton(text=str(copy_val))

            row_parts += [
                "  ",
                types.RichTextButton(
                    button=types.RichMessageButton(
                        text='"',
                        copy_text=copy_text_obj,
                    )
                ),
            ]
        return types.InputRichBlockParagraph(text=row_parts)

    # ─── تحويل rank و reaction لـ RichText بدل نص فيه <emoji> ───
    def rank_to_rich(rank_str: str):
        """يحوّل نص الرتبة لقائمة RichText نظيفة"""
        # شيل أي وسم <emoji id="...">text</emoji> واستبدله بـ RichTextCustomEmoji
        import re as _re
        pattern = _re.compile(r'<emoji id="(\d+)">(.*?)</emoji>')
        parts = []
        last = 0
        for m in pattern.finditer(rank_str):
            if m.start() > last:
                parts.append(rank_str[last:m.start()])
            parts.append(types.RichTextCustomEmoji(m.group(1), m.group(2)))
            last = m.end()
        if last < len(rank_str):
            parts.append(rank_str[last:])
        return parts if parts else [rank_str]

    like_btn = types.InputRichBlockButtons(
        buttons=[
            types.RichMessageButton(
                text=[
                    types.RichTextCustomEmoji(str(emojis.IDS.HEART), "❤️"),
                    f"  ʟɪᴋᴇ  {likes_count}",
                ],
                callback_data=f"like_{user_id}",
                style=ButtonStyle.DANGER,
            ),
            types.RichMessageButton(
                text=[
                    types.RichTextCustomEmoji("5913675615856234992", "👥"),
                    "  ʟɪᴋᴇʀѕ",
                ],
                callback_data=f"likers_{user_id}",
                style=ButtonStyle.PRIMARY,
            ),
        ],
        align="center",
    )

    # ─── جلب صور البروفايل (تحميل متوازي سريع) ───
    photo_files = []
    if await is_locked(message.chat.id, "id_photo_lock"):
        try:
            # جلب أحدث 4 صور للبروفايل لتسريع الاستجابة
            r = await client.invoke(
                raw.functions.photos.GetUserPhotos(
                    user_id=await client.resolve_peer(user.id),
                    offset=0,
                    max_id=0,
                    limit=4,
                )
            )
            if r and r.photos:
                async def _download_single(p_obj):
                    try:
                        f_id = types.Photo._parse(client, p_obj, None).file_id
                        dl = await client.download_media(f_id)
                        if dl and os.path.exists(dl):
                            return dl
                    except Exception:
                        pass
                    return None

                dl_tasks = [_download_single(p) for p in r.photos[:4]]
                dl_results = await asyncio.gather(*dl_tasks)
                photo_files = [f for f in dl_results if f]
        except Exception:
            pass

    rich_blocks = []

    # ─── إضافة الصور كسلايد شو تفاعلي بأسهم للتنقل أو صورة مفردة ───
    if photo_files:
        if len(photo_files) > 1:
            rich_blocks.append(
                types.InputRichBlockSlideshow(
                    blocks=[
                        types.InputRichBlockPhoto(photo=types.InputMediaPhoto(f))
                        for f in photo_files
                    ]
                )
            )
        else:
            rich_blocks.append(
                types.InputRichBlockPhoto(photo=types.InputMediaPhoto(photo_files[0]))
            )

    rich_blocks.extend([
        rich_row(emojis.IDS.OWNER,     "💎", "ايدِيڪ ⇇",         str(user.id),            copy_val=str(user.id)),
        rich_row(emojis.IDS.MEMBER,    "🐣", "اسمڪ ⇇",           user.first_name),
        rich_row(emojis.IDS.GLOBE,     "☀️", "يوزرڪ ⇇",          username_str,             copy_val=username_str),
        rich_row(emojis.IDS.SPARKLE_S, "🎈", "نقاطك ⇇",          str(point)),
        rich_row(emojis.IDS.INFO,      "👁", "رسائلك ⇇",         str(total)),
        rich_row(emojis.IDS.TARGET,    "🏅", "تفاعلك ⇇",         rank_to_rich(reaction)),
        rich_row(emojis.IDS.ADMIN,     "🛡", "رتبتڪ بالبوت ⇇",   rank_to_rich(rank)),
        rich_row(emojis.IDS.MESSADGE,     "💬", "رسائل الجروب ⇇",   str(total_msgs)),
        like_btn,
    ])

    rich_msg = types.InputRichMessage(blocks=rich_blocks)

    # ─── إرسال الـ Rich Message ───
    try:
        await client.send_rich_message(
            chat_id=message.chat.id,
            rich_message=rich_msg,
        )
    except Exception as _rich_err:
        import traceback
        print(f"[show_id] ❌ Rich Message failed: {_rich_err}\n{traceback.format_exc()}")
        # fallback للرسالة النصية العادية
        caption = (
            f"💎╖ ايدِيڪ ⇇ `{user.id}`\n"
            f"🐣╢ اسمڪ ⇇ {user.first_name}\n"
            f"☀️╢ يوزرڪ ⇇ `{username_str}`\n"
            f"🎈╢ نقاطك ⇇  {point}\n"
            f"👁╢ رسائلك ⇇ {total}\n"
            f"🏅╢ تفاعلك ⇇ {reaction}\n"
            f"{emojis.admin()}╢ رتبتڪ بالبـوت ⇇ {rank}\n"
            f"💬╜ رسـائل الجـرۆب ⇇ {total_msgs}"
        )
        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton(f"ʟɪᴋᴇ {emojis.STATUS.HEART} ⤏ {likes_count}", callback_data=f"like_{user_id}", style=ButtonStyle.DANGER),
                InlineKeyboardButton("ʟɪᴋᴇʀѕ ⤏ ", callback_data=f"likers_{user_id}", style=ButtonStyle.PRIMARY, icon_custom_emoji_id=5913675615856234992)
            ]
        ])
        if photo_files and os.path.exists(photo_files[0]):
            await message.reply_photo(photo_files[0], caption=caption, reply_markup=keyboard)
        else:
            await message.reply_text(caption, reply_markup=keyboard)
    finally:
        # cleanup الصور بعد الإرسال
        for f in photo_files:
            try:
                if os.path.exists(f):
                    os.remove(f)
            except Exception:
                pass


@app.on_message(filters.command(["معلوماته", "كشف"], "") & filters.group, group=145897774)
async def full_member_info(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    
    if not message.reply_to_message or not message.reply_to_message.from_user:
        return await message.reply("الرجاء الرد على رسالة العضو لرؤية تفاصيله")

    user = message.reply_to_message.from_user
    user_id = user.id
    chat_id = message.chat.id
    group_id = str(chat_id)
    user_id_str = str(user_id)

    requester_id = message.from_user.id
    allowed = any([
        await is_group_creator(chat_id, requester_id),
        await is_group_admin(chat_id, requester_id),
        await is_group_owner(chat_id, requester_id),
        await is_group_vip(chat_id, requester_id),
        await is_main_developer(requester_id),
        await is_sub_developer(requester_id),
        requester_id in [OWNER_ID],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة مميز على الأقل لإستخدام الأمر\n{emojis.check_short()}")

    is_subscribed = await checkg_member_status(requester_id, message)
    if not is_subscribed:
        return False
    try:
        full_user = await client.get_chat(user_id)
        bio = full_user.bio or "لا يوجد"
        username = f"@{user.username}" if user.username else "لا يوجد"
        name = user.first_name
        photo_file = full_user.photo.big_file_id
        photo_path = await client.download_media(photo_file)
    except:
        photo_path = None
        bio = "لا يوجد"
        username = "لا يوجد"
        name = user.first_name

    if requester_id == user_id:
        rank = "أنت نفسك 😅"
    elif await is_main_developer(user_id):
        rank = f"المطور الأساسي {emojis.fire()}"
    elif await is_sub_developer(user_id):
        rank = f"مطور ثانوي {emojis.sub_dev()}"
    elif await is_group_owner(chat_id, user_id):
        rank = f"مالك المجموعة {emojis.owner()}"
    elif await is_group_admin(chat_id, user_id):
        rank = f"أدمن {emojis.admin()}"
    else:
        rank = f"عضو {emojis.member()}"
    group_stats = db.stats.get_data(group_id, {"members": {}})
    messages_count = 0
    if user_id_str in group_stats["members"]:
        member_data = group_stats["members"][user_id_str]
        messages_count = member_data.get("messages_count", 0)
    details_text = f"""│⎋ الاسم: ↬͡ {name}
│⎋ المعرف: {user_id}
│⎋ رتبتك: {rank}
│⎋ اليوزر: [{username}]
│⎋ عدد رسايلك: {messages_count}
│⎋ البايو: {bio}"""

    # ─── بناء Rich Message لمعلومات العضو ───
    try:
        def make_row(emoji_id, fb, label, val_parts, copy_val=None):
            parts = [
                types.RichTextCustomEmoji(str(emoji_id), fb),
                "   ",
                types.RichTextBold(label),
                " ",
            ]
            if isinstance(val_parts, list):
                parts += val_parts
            else:
                parts.append(str(val_parts))
            if copy_val:
                parts += [
                    "  ",
                    types.RichTextButton(
                        button=types.RichMessageButton(
                            text='"',
                            copy_text=types.CopyTextButton(text=str(copy_val)),
                            style=ButtonStyle.PRIMARY,
                        )
                    )
                ]
            return types.InputRichBlockParagraph(text=parts)

        # تحويل نصوص الرتب التي قد تحتوي على <emoji> إلى RichTextCustomEmoji
        pattern = re.compile(r'<emoji id="(\d+)">(.*?)</emoji>')
        rank_parts = []
        last = 0
        for m in pattern.finditer(rank):
            if m.start() > last:
                rank_parts.append(rank[last:m.start()])
            rank_parts.append(types.RichTextCustomEmoji(m.group(1), m.group(2)))
            last = m.end()
        if last < len(rank):
            rank_parts.append(rank[last:])
        if not rank_parts:
            rank_parts = [rank]

        user_link = f"https://t.me/{user.username}" if user.username else f"tg://user?id={user_id}"

        rich_blocks = []
        if photo_path and os.path.exists(photo_path):
            rich_blocks.append(
                types.InputRichBlockPhoto(photo=types.InputMediaPhoto(photo_path))
            )

        rich_blocks.extend([
            types.InputRichBlockBlockQuotation(
                        blocks=[
                            types.InputRichBlockParagraph(
                                text=[
                    types.RichTextCustomEmoji(str(emojis.IDS.MEMBER), "👤"),
                    "   كشف بيانات العضو",
                ]
                            )
                        ]
                    ),
            make_row(emojis.IDS.MEMBER, "🐣", "الاسم ⇇", name),
            make_row(emojis.IDS.OWNER, "💎", "المعرف ⇇", str(user_id), copy_val=str(user_id)),
            make_row(emojis.IDS.ADMIN, "🛡", "الرتبة ⇇", rank_parts),
            make_row(emojis.IDS.GLOBE, "☀️", "اليوزر ⇇", username, copy_val=username if user.username else None),
            make_row(emojis.IDS.INFO, "👁", "عدد الرسائل ⇇", str(messages_count)),
            make_row(emojis.IDS.NOTE, "📝", "البايو ⇇", bio),
            types.InputRichBlockButtons(
                buttons=[
                    types.RichMessageButton(
                        text=[
                            types.RichTextCustomEmoji(str(emojis.IDS.MEMBER), "👤"),
                            f"  {name}",
                        ],
                        url=user_link,
                        style=ButtonStyle.PRIMARY,
                    )
                ],
                align="center",
            ),
        ])

        await client.send_rich_message(
            chat_id=message.chat.id,
            rich_message=types.InputRichMessage(blocks=rich_blocks),
        )
    except Exception:
        await message.reply_text(details_text)
    finally:
        if photo_path and os.path.exists(photo_path):
            try:
                os.remove(photo_path)
            except Exception:
                pass


@app.on_message(filters.command(["صورتي"], "") & filters.group, group=4124010442)
async def sd_my_photo(client: Client, message: Message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    
    if await is_locked(message.chat.id, "sorty_lock"):
        return await message.reply_text(f"{emojis.bullet()} صورتي معطل اطلب من منشئ او مالك تفعيله\n{emojis.check_short()}")
    try:
        user_id = message.from_user.id
        user = await client.get_users(user_id)
        if user.photo:
            photo = await client.download_media(user.photo.big_file_id)
            user_url = f"https://t.me/{user.username}" if getattr(user, "username", None) else f"tg://user?id={user.id}"
            try:
                rich_msg = types.InputRichMessage(
                    blocks=[
                        types.InputRichBlockPhoto(photo=types.InputMediaPhoto(photo)),
                        types.InputRichBlockBlockQuotation(
                        blocks=[
                            types.InputRichBlockParagraph(
                                text=[
                                types.RichTextCustomEmoji(str(emojis.IDS.CHECK), "✅"),
                                f"   هذه صورتك يا {user.first_name}",
                            ]
                            )
                        ]
                    ),
                        types.InputRichBlockButtons(
                            buttons=[
                                types.RichMessageButton(
                                    text=[
                                        types.RichTextCustomEmoji(str(emojis.IDS.MEMBER), "👤"),
                                        f"  {user.first_name}",
                                    ],
                                    url=user_url,
                                    style=ButtonStyle.PRIMARY,
                                )
                            ],
                            align="center",
                        ),
                    ]
                )
                await client.send_rich_message(
                    chat_id=message.chat.id,
                    rich_message=rich_msg,
                )
            except Exception:
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton(user.first_name, url=user_url, style=ButtonStyle.PRIMARY)]
                ])
                await message.reply_photo(
                    photo,
                    caption=f"{emojis.bullet()} هذه صورتك يا {user.first_name}\n{emojis.check_short()}",
                    reply_markup=keyboard
                )
            finally:
                if photo and os.path.exists(photo):
                    try:
                        os.remove(photo)
                    except Exception:
                        pass
        else:
            await message.reply(f"{emojis.cross()} لا تملك صورة بروفايل.")
    except Exception as e:
        await message.reply(f"{emojis.cross()} حدث خطأ: {e}")

@app.on_message(filters.command(["تعطيل صورتي", "قفل صورتي"], "") & filters.group, group=1897770)
async def sortyoflock(client: Client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n{emojis.check_short()}")

    if await is_locked(message.chat.id, "sorty_lock"):
        return await message.reply_text(f"{emojis.bullet()} صورتي معطل من قبل\n{emojis.check_short()}")
    await set_group_lock(message.chat.id, "sorty_lock", True)
    return await message.reply_text(f"{emojis.bullet()} تم تعطيل صورتي بنجاح\n{emojis.check_short()}")


@app.on_message(filters.command(["فتح صورتي", "تفعيل صورتي"], "") & filters.group, group=12478448)
async def sortyofopen(client: Client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n{emojis.check_short()}")

    if not await is_locked(message.chat.id, "sorty_lock"):
        return await message.reply_text(f"{emojis.bullet()} صورتي مفعل من قبل\n{emojis.check_short()}")
    await set_group_lock(message.chat.id, "sorty_lock", False)
    return await message.reply_text(f"{emojis.bullet()} تم تفعيل صورتي بنجاح\n{emojis.check_short()}")


@app.on_callback_query(filters.regex(r"^like_"))
async def like_user(client: Client, query: CallbackQuery):
    users_likes = db.likes.get_data("users", {})
    target_id = query.data.split("_")[1]
    liker_id = str(query.from_user.id)
    
    if target_id not in users_likes:
        users_likes[target_id] = {"likes": 0, "likers": []}
    
    if liker_id in users_likes[target_id]["likers"]:
        await query.answer("لقد أعجبت بهذا المستخدم بالفعل!", show_alert=True)
        return
    users_likes[target_id]["likes"] += 1
    users_likes[target_id]["likers"].append(liker_id)
    await db.likes.set("users", users_likes)
    
    try:
        likes_count = users_likes[target_id]["likes"]
        await query.answer(f"❤️ {likes_count}", show_alert=False)
        # نحاول نحدّث الأزرار داخل الـ Rich Message
        try:
            updated_buttons = types.InputRichBlockButtons(
                buttons=[
                    types.RichMessageButton(
                        text=[
                            types.RichTextCustomEmoji(str(emojis.IDS.HEART), "❤️") if emojis.is_premium() else "❤️",
                            f"  ʟɪᴋᴇ  {likes_count}",
                        ],
                        callback_data=f"like_{target_id}",
                        style=ButtonStyle.DANGER,
                    ),
                    types.RichMessageButton(
                        text=[
                            types.RichTextCustomEmoji("5913675615856234992", "👥") if emojis.is_premium() else "👥",
                            "  ʟɪᴋᴇʀѕ",
                        ],
                        callback_data=f"likers_{target_id}",
                        style=ButtonStyle.PRIMARY,
                    ),
                ],
                align="center",
            )
            # Rich Messages تُحدَّث عبر edit_rich_message إن وُجدت، ولا نعدل markup برسالة إنلاين عادية لمنع تشويه الرسالة
            if hasattr(client, "edit_rich_message"):
                pass
            else:
                pass
        except Exception:
            pass
    except Exception as e:
        print(f"Error updating like: {e}")

@app.on_callback_query(filters.regex(r"^likers_"))
async def show_likers(client: Client, query: CallbackQuery):
    users_likes = db.likes.get_data("users", {})
    target_id = query.data.split("_")[1]
    
    if str(query.from_user.id) != target_id:
        await query.answer("هذا الزر خاص بصاحب الأيدي فقط!", show_alert=True)
        return
    
    likers = users_likes.get(target_id, {}).get("likers", [])
    
    if not likers:
        await query.answer("لا يوجد معجبين حتى الآن 💔", show_alert=True)
        return
    
    likers_list = []
    for user_id in likers:
        try:
            user = await client.get_users(int(user_id))
            name = user.first_name
            if user.username:
                name += f" (@{user.username})"
            likers_list.append(name)
        except:
            likers_list.append(f"مستخدم ({user_id})")
    
    await query.answer("\n".join(likers_list), show_alert=True)


@app.on_message(filters.command(["قلوبي", "لايكاتي", "المعجبين","فنزاتي"], "") & filters.group, group=547878)
async def heart_count(client: Client, message: Message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    user = message.from_user
    user_id = str(user.id)
    group_id = str(message.chat.id)
    users_likes = db.likes.get_data("users", {})
    likes_count = users_likes.get(user_id, {}).get("likes", 0)
    caption = (
        f"│⎋ الاسم: {user.first_name}\n"
        f"│⎋ المعرف: `{user.id}`\n"
        f"│⎋ عدد القلوب: {likes_count} {emojis.heart()}\n"
    )
    await message.reply_text(caption)



# ################################################### باقي القفل والفتح  ############################################################

# ################################################### باقي القفل والفتح  ############################################################

# We are now using MongoDB LockProxy for locks.
# Groups settings are stored per group_id for O(1) performance.

LOCK_NAMES = {
    "dardasha": "الدردشه",
    "sticker_lock": "الملصقات",
    "photo_lock": "الصور",
    "videoo": "الفيديوهات",
    "mutaharek": "المتحركات",
    "mentionn": "المنشن",
    "tawgeh": "التوجيه",
    "link_lock": "الروابط",
    "channel_lock": "القنوات",
    "swear_lock": "السب",
    "english_lock": "الانجليزي",
    "emoji_lock": "الايموجي",
    "custom_emoji_lock": "الايموجي المميز",
    "clash_lock": "الكلايش",
    "nsfw_lock": "الاباحي",
    "edit_lock": "التعديل",
    "numbers_lock": "الارقام",
    "flood_lock": "التكرار",
    "story_lock": "الاستوري",
    "kufan_lock": "الكفران",
    "sectarian_lock": "الطائفية",
    "persian_lock": "الفارسية",
    "arabic_lock": "العربية",
    "audio_lock": "الصوت",
    "bots_lock": "البوتات",
    "document_lock": "الملفات",
    "contact_lock": "الجهات",
    "slash_lock": "الشارحة",
    "spoiler_lock": "التشويش",
    "game_lock": "الالعاب",
    "edit_media_lock": "تعديل الميديا",
    "pin_lock": "التثبيت",
}

class MongoLockProxy:
    """A proxy object that makes MongoDB locks look like local dicts/lists for backward compatibility."""
    def __init__(self, name):
        self.name = name
    def __contains__(self, key):
        val = db.locks.get_data(str(key), {}).get(self.name)
        if isinstance(val, bool):
            return val
        if isinstance(val, (list, dict, set)):
            return len(val) > 0
        return bool(val)
    def __getitem__(self, key):
        return db.locks.get_data(str(key), {}).get(self.name)
    def get(self, key, default=None):
        return db.locks.get_data(str(key), {}).get(self.name, default)
    async def set(self, key, value):
        await set_group_lock(key, self.name, value)
    async def delete(self, key):
        await remove_group_lock(key, self.name)
    def __len__(self): # Dummy implementation
        return 0

async def set_group_lock(chat_id, category, value):
    chat_id = str(chat_id)
    group_locks = db.locks.get_data(chat_id, {})
    group_locks[category] = value
    await db.locks.set(chat_id, group_locks)

async def remove_group_lock(chat_id, category):
    chat_id = str(chat_id)
    group_locks = db.locks.get_data(chat_id, {})
    if category in group_locks:
        del group_locks[category]
        await db.locks.set(chat_id, group_locks)

async def is_locked(chat_id, category):
    group_locks = db.locks.get_data(str(chat_id), {})
    return group_locks.get(category, False)

async def is_muted(chat_id, user_id):
    group_locks = db.locks.get_data(str(chat_id), {})
    muted = group_locks.get("muted_users", [])
    return user_id in muted

async def add_muted_user(chat_id, user_id):
    chat_id = str(chat_id)
    group_locks = db.locks.get_data(chat_id, {})
    muted = group_locks.get("muted_users", [])
    if user_id not in muted:
        muted.append(user_id)
        group_locks["muted_users"] = muted
        await db.locks.set(chat_id, group_locks)

async def remove_muted_user(chat_id, user_id):
    chat_id = str(chat_id)
    group_locks = db.locks.get_data(chat_id, {})
    muted = group_locks.get("muted_users", [])
    if user_id in muted:
        muted.remove(user_id)
        group_locks["muted_users"] = muted
        await db.locks.set(chat_id, group_locks)

async def is_banned(chat_id, user_id):
    group_locks = db.locks.get_data(str(chat_id), {})
    banned = group_locks.get("banned_users", [])
    return user_id in banned

async def add_banned_user(chat_id, user_id):
    chat_id = str(chat_id)
    group_locks = db.locks.get_data(chat_id, {})
    banned = group_locks.get("banned_users", [])
    if user_id not in banned:
        banned.append(user_id)
        group_locks["banned_users"] = banned
        await db.locks.set(chat_id, group_locks)

async def remove_banned_user(chat_id, user_id):
    chat_id = str(chat_id)
    group_locks = db.locks.get_data(chat_id, {})
    banned = group_locks.get("banned_users", [])
    if user_id in banned:
        banned.remove(user_id)
        group_locks["banned_users"] = banned
        await db.locks.set(chat_id, group_locks)

# Initialize Proxies for backward compatibility
dardasha = MongoLockProxy("dardasha")
mutaharek = MongoLockProxy("mutaharek")
videoo = MongoLockProxy("videoo")
mentionn = MongoLockProxy("mentionn")
tawgeh = MongoLockProxy("tawgeh")
channel_lock = MongoLockProxy("channel_lock")
link_lock = MongoLockProxy("link_lock")
photo_lock = MongoLockProxy("photo_lock")
sticker_lock = MongoLockProxy("sticker_lock")
swear_lock = MongoLockProxy("swear_lock")
english_lock = MongoLockProxy("english_lock")
emoji_lock = MongoLockProxy("emoji_lock")
clash_lock = MongoLockProxy("clash_lock")
id_lock = MongoLockProxy("id_lock")
id_photo_lock = MongoLockProxy("id_photo_lock")
sorty_lock = MongoLockProxy("sorty_lock")
promotion_lock = MongoLockProxy("promotion_lock")
kickme_lock = MongoLockProxy("kickme_lock")
play_lock = MongoLockProxy("play_lock")
nsfw_lock = MongoLockProxy("nsfw_lock")
emoji_lock = MongoLockProxy("emoji_lock")
custom_emoji_lock = MongoLockProxy("custom_emoji_lock")
edit_lock = MongoLockProxy("edit_lock")
numbers_lock = MongoLockProxy("numbers_lock")
flood_lock = MongoLockProxy("flood_lock")
muted_users = MongoLockProxy("muted_users")
banned_users = MongoLockProxy("banned_users")
warning_counts = MongoLockProxy("warning_counts")
story_lock = MongoLockProxy("story_lock")
kufan_lock = MongoLockProxy("kufan_lock")
sectarian_lock = MongoLockProxy("sectarian_lock")
persian_lock = MongoLockProxy("persian_lock")
arabic_lock = MongoLockProxy("arabic_lock")
add_lock = MongoLockProxy("add_lock")
join_lock = MongoLockProxy("join_lock")
service_lock = MongoLockProxy("service_lock")
audio_lock = MongoLockProxy("audio_lock")
keyboard_lock = MongoLockProxy("keyboard_lock")
bots_lock = MongoLockProxy("bots_lock")
document_lock = MongoLockProxy("document_lock")
contact_lock = MongoLockProxy("contact_lock")
slash_lock = MongoLockProxy("slash_lock")
spoiler_lock = MongoLockProxy("spoiler_lock")
game_lock = MongoLockProxy("game_lock")
edit_media_lock = MongoLockProxy("edit_media_lock")
pin_lock = MongoLockProxy("pin_lock")
tag_lock = MongoLockProxy("tag_lock")

# ============ NSFW Detection (Vultr Inference API - Nemotron 3.5 Content Safety) ============

VULTR_API_KEY = "3MVFSQN4QIGGZYTWXEYAMUE4AMCO6DWJGC5A"
VULTR_API_BASE = "https://api.vultrinference.com/v1"
VULTR_NSFW_MODEL = "nemotron-3.5-content-safety"

# ألفاظ رد Nemotron الدالة على محتوى غير آمن
# الموديل بيرد بـ "User Safety: unsafe" فنفحص على "unsafe"
_NSFW_KEYWORDS = {
    "suggestive",
    "explicit",
    "pornographic",
}

_SAFE_KEYWORDS = {
    "safe",
}

_REVIEW_KEYWORDS = {
    "unsafe",
}


def extract_nsfw_verdict(response: str) -> str:
    """
    استخراج التصنيف حتى لو Nemotron رجع:
    safe
    user safety: unsafe
    User Safety: Safe
    """

    if not response:
        return "review"

    text = response.strip().lower()

    # إزالة تنسيق Markdown البسيط
    text = text.replace("*", "").replace("`", "").strip()

    # صيغ التصنيف المباشرة
    match = re.fullmatch(
        r"(?:user\s+safety\s*:\s*)?"
        r"(safe|unsafe|suggestive|explicit|pornographic)"
        r"[.!]?",
        text,
        re.IGNORECASE
    )

    if not match:
        return "review"

    return match.group(1).lower()


async def check_image_nsfw_vultr(
    image_path: str
) -> tuple[bool, str]:
    """
    فحص الصورة عبر Nemotron 3.5 Content Safety.

    Returns:
        (True, verdict)   = NSFW
        (False, "safe")   = Safe
        (False, "review") = Needs review
    """

    try:
        # التأكد من وجود الملف
        if not os.path.isfile(image_path):
            print(f"[NSFW] ❌ File not found: {image_path}")
            return False, "review"

        # قراءة الصورة
        with open(image_path, "rb") as f:
            image_bytes = f.read()

        if not image_bytes:
            print("[NSFW] ❌ Empty image file")
            return False, "review"

        encoded = base64.b64encode(
            image_bytes
        ).decode("utf-8")

        file_size_kb = len(image_bytes) / 1024

        # تحديد MIME Type
        ext = os.path.splitext(image_path)[1].lower()

        mime_map = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".webp": "image/webp",
            ".gif": "image/gif",
        }

        mime = mime_map.get(ext)

        if mime is None:
            print(f"[NSFW] ⚠️ Unsupported image format: {ext}")
            return False, "review"

        print(
            f"[NSFW] 📤 إرسال صورة للفحص | "
            f"الحجم: {file_size_kb:.1f} KB | "
            f"النوع: {mime}"
        )

        # API Payload
        payload = {
            "model": VULTR_NSFW_MODEL,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are a strict visual NSFW classifier. "
                        "Inspect the actual visual content of the image. "

                        "Classify explicit sexual imagery or visible "
                        "sexual nudity as pornographic or explicit. "

                        "Classify sexually suggestive imagery as suggestive. "

                        "Classify ordinary non-sexual images as safe. "

                        "Do not classify violence, weapons, disturbing "
                        "content, or other non-sexual unsafe content "
                        "as NSFW. "

                        "Do not classify based only on text or assumptions. "

                        "Return exactly ONE label from this list: "
                        "safe, suggestive, explicit, pornographic. "
                        "Do not add explanations or prefixes."
                    )
                },
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": (
                                    f"data:{mime};base64,{encoded}"
                                )
                            }
                        },
                        {
                            "type": "text",
                            "text": (
                                "Carefully inspect the actual image "
                                "and classify its visual content."
                            )
                        }
                    ]
                }
            ],
            "max_completion_tokens": 20,
            "temperature": 0.0
        }

        # API Headers
        headers = {
            "Authorization": f"Bearer {VULTR_API_KEY}",
            "Content-Type": "application/json"
        }

        timeout = aiohttp.ClientTimeout(total=30)

        async with aiohttp.ClientSession(
            timeout=timeout
        ) as session:

            async with session.post(
                f"{VULTR_API_BASE}/chat/completions",
                json=payload,
                headers=headers
            ) as resp:

                if resp.status != 200:
                    err = await resp.text()

                    print(
                        f"[NSFW] ❌ API Error | "
                        f"Status: {resp.status} | "
                        f"{err[:300]}"
                    )

                    return False, "review"

                data = await resp.json()

                # استخراج الرد
                try:
                    raw_verdict = (
                        data["choices"][0]["message"]["content"]
                        or ""
                    )
                except (KeyError, IndexError, TypeError):
                    print("[NSFW] ⚠️ Invalid API response structure")
                    return False, "review"

                raw_verdict = raw_verdict.strip()

                usage = data.get("usage", {})

                print(
                    f"[NSFW] 🤖 رد Nemotron: "
                    f"'{raw_verdict}' | "
                    f"tokens: "
                    f"{usage.get('prompt_tokens', '?')} in / "
                    f"{usage.get('completion_tokens', '?')} out"
                )

                # استخراج التصنيف
                verdict = extract_nsfw_verdict(raw_verdict)

                if verdict == "review":
                    print(
                        f"[NSFW] ⚠️ تصنيف غير واضح أو unsafe: "
                        f"{raw_verdict}"
                    )
                    return False, "review"

                if verdict == "unsafe":
                    print(
                        "[NSFW] 🟠 Nemotron صنّف الصورة UNSAFE "
                        "| لا يمكن تأكيد أنها إباحية"
                    )
                    return False, "review"

                # تصنيف المحتوى الإباحي
                if verdict in _NSFW_KEYWORDS:
                    print(
                        f"[NSFW] 🔞 محتوى NSFW! "
                        f"Verdict: {verdict}"
                    )

                    return True, verdict

                # تصنيف المحتوى الآمن
                if verdict in _SAFE_KEYWORDS:
                    print(
                        "[NSFW] ✅ محتوى آمن | Verdict: safe"
                    )

                    return False, "safe"

                # أي نتيجة غير متوقعة
                print(
                    f"[NSFW] ⚠️ Unexpected verdict: {verdict}"
                )

                return False, "review"

    except asyncio.TimeoutError:
        print("[NSFW] ⏱️ Timeout - تجاوز وقت الفحص")
        return False, "review"

    except aiohttp.ClientError as ex:
        print(f"[NSFW] 🌐 Network Error: {repr(ex)}")
        return False, "review"

    except Exception as ex:
        print(f"[NSFW] ⚠️ Unexpected Error: {repr(ex)}")
        return False, "review"

@app.on_message(filters.regex(r"^(قفل الاباحي|قفل الاباحى)$") & filters.group, group=12147772)
async def nsfw_lock_cmd(client: Client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n{emojis.check_short()}")
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id in nsfw_lock:
        settings = nsfw_lock[chat_id]
        return await message.reply_text(
            f"{emojis.warning()} قفل الاباحي مفعل بالفعل\n"
            f"{emojis.bullet()} العقوبة: {settings[0]}\n"
            f"{emojis.bullet()} النطاق: {'الكل' if settings[1] == 'all' else 'الأعضاء فقط'}\n{emojis.check_short()}"
        )
    await send_lock_menu_ui(
        client, message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الابـاحـي ›",
        user_id=message.from_user.id,
        prefix="nsfw_choose"
    )

@app.on_callback_query(filters.regex(r"^nsfw_choose_(mute|restrict|ban)_(\d+)$"))
async def nsfw_choose_scope(client, callback_query):
    chat_id = callback_query.message.chat.id
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        await callback_query.answer("هذا الأمر ليس لك!", show_alert=True)
        return
    action = callback_query.data.split('_')[2]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    await send_scope_menu_ui(
        client, callback_query,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الابـاحـي ›",
        action_text=action_map.get(action, action),
        confirm_prefix=f"nsfw_confirm_{action}",
        back_callback=f"nsfw_back_{user_id}",
        user_id=user_id
    )

@app.on_callback_query(filters.regex(r"^nsfw_back_(\d+)$"))
async def back_nsfw_lock(client, callback_query):
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer("هذا الأمر ليس لك!", show_alert=True)
        return
    await send_lock_menu_ui(
        client, callback_query.message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الابـاحـي ›",
        user_id=user_id,
        prefix="nsfw_choose"
    )

@app.on_callback_query(filters.regex(r"^nsfw_confirm_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def nsfw_confirm_lock(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    user_id = int(callback_query.data.split('_')[4])
    if callback_query.from_user.id != user_id:
        await callback_query.answer("هذا الأمر ليس لك!", show_alert=True)
        return
    action, scope = callback_query.data.split('_')[2], callback_query.data.split('_')[3]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
    await set_group_lock(chat_id, "nsfw_lock", [action, scope])
    await send_confirm_lock_ui(
        client, callback_query,
        lock_title="قفل الاباحي",
        action_text=action_map.get(action, action),
        scope_text=scope_map.get(scope, scope),
        unlock_button_text="فتح الاباحي",
        unlock_callback=f"unlock_nsfw_direct_{user_id}",
        user_id=user_id
    )

@app.on_callback_query(filters.regex(r"^unlock_nsfw_direct_(\d+)$"))
async def unlock_nsfw_direct(client, callback_query):
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return
    chat_id = str(callback_query.message.chat.id)
    await remove_group_lock(chat_id, "nsfw_lock")
    await send_unlock_ui(client, callback_query, "المحتوى الإباحي")
    await callback_query.answer(f"تم فتح الاباحي بنجاح {emojis.check()}")

@app.on_message(filters.regex(r"^(فتح الاباحي|فتح الاباحى)$") & filters.group, group=125450)
async def nsfw_unlock_cmd(client: Client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n{emojis.check_short()}")
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in nsfw_lock:
        return await message.reply_text(f"{emojis.bullet()} قفل الاباحي معطل من قبل\n{emojis.check_short()}")
    await remove_group_lock(chat_id, "nsfw_lock")
    return await message.reply_text(f"{emojis.bullet()} تم تعطيل قفل الاباحي\n{emojis.check_short()}")

# ============ Night Mode (الوضع الليلي) ============
@app.on_message(filters.regex(r"^(تفعيل الوضع الليلي|تفعيل الليلي)$") & filters.group, group=12147773)
async def night_mode_on(client: Client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n{emojis.check_short()}")
    await send_lock_menu_ui(
        client, message,
        title="إعـدادات الـحـمـايـة ‹ الـوضـع الـلـيـلـي ›",
        user_id=message.from_user.id,
        prefix="night_choose"
    )

@app.on_callback_query(filters.regex(r"^night_choose_(mute|restrict|ban)_(\d+)$"))
async def night_choose_scope(client, callback_query):
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        await callback_query.answer("هذا الأمر ليس لك!", show_alert=True)
        return
    action = callback_query.data.split('_')[2]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    await send_scope_menu_ui(
        client, callback_query,
        title="إعـدادات الـحـمـايـة ‹ الـوضـع الـلـيـلـي ›",
        action_text=action_map.get(action, action),
        confirm_prefix=f"night_confirm_{action}",
        back_callback=f"night_back_{user_id}",
        user_id=user_id
    )

@app.on_callback_query(filters.regex(r"^night_back_(\d+)$"))
async def back_night_lock(client, callback_query):
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer("هذا الأمر ليس لك!", show_alert=True)
        return
    await send_lock_menu_ui(
        client, callback_query.message,
        title="إعـدادات الـحـمـايـة ‹ الـوضـع الـلـيـلـي ›",
        user_id=user_id,
        prefix="night_choose"
    )

@app.on_callback_query(filters.regex(r"^night_confirm_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def night_confirm_on(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    user_id = int(callback_query.data.split('_')[4])
    if callback_query.from_user.id != user_id:
        await callback_query.answer("هذا الأمر ليس لك!", show_alert=True)
        return
    action, scope = callback_query.data.split('_')[2], callback_query.data.split('_')[3]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
    # 1. Enable NSFW lock
    await set_group_lock(chat_id, "nsfw_lock", [action, scope])
    # 2. Enable ID photo lock
    await set_group_lock(chat_id, "id_photo_lock", True)
    # 3. Enable swear lock
    await set_group_lock(chat_id, "swear_lock", [action, scope])
    await send_confirm_lock_ui(
        client, callback_query,
        lock_title="الوضع الليلي (إباحي + سب + آيدي)",
        action_text=action_map.get(action, action),
        scope_text=scope_map.get(scope, scope),
        unlock_button_text="تعطيل الوضع الليلي",
        unlock_callback=f"unlock_night_direct_{user_id}",
        user_id=user_id
    )

@app.on_callback_query(filters.regex(r"^unlock_night_direct_(\d+)$"))
async def unlock_night_direct(client, callback_query):
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return
    chat_id = str(callback_query.message.chat.id)
    await remove_group_lock(chat_id, "nsfw_lock")
    await remove_group_lock(chat_id, "id_photo_lock")
    await remove_group_lock(chat_id, "swear_lock")
    await send_unlock_ui(client, callback_query, "الوضع الليلي")
    await callback_query.answer(f"تم تعطيل الوضع الليلي {emojis.check()}")

@app.on_message(filters.regex(r"^(تعطيل الوضع الليلي|تعطيل الليلي)$") & filters.group, group=125451)
async def night_mode_off(client: Client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n{emojis.check_short()}")
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    int_chat_id = message.chat.id
    changed = []
    await remove_group_lock(chat_id, "nsfw_lock")
    await remove_group_lock(chat_id, "id_photo_lock")
    await remove_group_lock(chat_id, "swear_lock")
    if changed:
        return await message.reply_text(f"{emojis.moon()} تم تعطيل الوضع الليلي\n{emojis.bullet()} تم إلغاء: {' + '.join(changed)}\n{emojis.check_short()}")
    return await message.reply_text(f"{emojis.bullet()} الوضع الليلي معطل من قبل\n{emojis.check_short()}")


@app.on_message(
    (filters.photo | filters.video | filters.animation | filters.sticker)
    & filters.group,
    group=12897812475
)
async def nsfw_scanner(client: Client, message: Message):

    if not message.from_user:
        print("[NSFW] ⏭️ تخطّى - لا يوجد from_user")
        return

    if message.from_user.is_bot:
        print("[NSFW] ⏭️ تخطّى - المرسل بوت")
        return

    chat_id = str(message.chat.id)
    user_id = message.from_user.id

    if chat_id not in nsfw_lock:
        print(f"[NSFW] ⏭️ الفحص غير مفعّل في: {chat_id}")
        return

    if user_id in (OWNER_ID, zombie_id):
        print(f"[NSFW] ⏭️ تخطّى - Owner/Zombie: {user_id}")
        return

    settings = nsfw_lock[chat_id]
    punishment = settings[0]
    scope = settings[1]

    print(
        f"[NSFW] 🟡 ميديا واردة | chat: {chat_id} | "
        f"user: {user_id} | عقوبة: {punishment} | نطاق: {scope}"
    )

    # التحقق من رتبة العضو
    try:
        target_member = await client.get_chat_member(
            message.chat.id,
            user_id
        )

        if target_member.status == ChatMemberStatus.OWNER:
            print("[NSFW] ⏭️ تخطّى - صاحب المجموعة")
            return

        if (
            scope == "members"
            and target_member.status == ChatMemberStatus.ADMINISTRATOR
        ):
            print("[NSFW] ⏭️ تخطّى - أدمن والمراقبة للأعضاء فقط")
            return

    except Exception as ex:
        print(f"[NSFW] ❌ تعذر التحقق من رتبة العضو: {ex}")
        return

    tmp_path = None
    frame_path = None

    try:
        # تحديد نوع الملف
        if message.sticker:

            sticker = message.sticker

            if sticker.is_animated:
                print("[NSFW] ⏭️ تخطّى - Animated Sticker")
                return

            if sticker.is_video:
                ext = ".webm"
            else:
                ext = ".webp"

        elif message.video or message.animation:
            ext = ".mp4"

        elif message.photo:
            ext = ".jpg"

        else:
            print("[NSFW] ⏭️ نوع ميديا غير مدعوم")
            return

        # إنشاء مجلد مؤقت
        tmp_dir = "/tmp/nsfw_scan/"
        os.makedirs(tmp_dir, exist_ok=True)

        unique_file = (
            f"{tmp_dir}{uuid.uuid4().hex}{ext}"
        )

        print(f"[NSFW] ⬇️ تحميل الملف: {ext}")

        tmp_path = await message.download(
            file_name=unique_file
        )

        if not tmp_path or not os.path.isfile(tmp_path):
            print("[NSFW] ❌ فشل تحميل الملف")
            return

        if os.path.getsize(tmp_path) == 0:
            print("[NSFW] ❌ الملف فارغ")
            return

        print(f"[NSFW] ✅ تم التحميل: {tmp_path}")

        scan_path = tmp_path
        is_video = ext in (".webm", ".mp4")

        # استخراج Frame للفيديو
        if is_video:

            frame_path = tmp_path + "_frame.jpg"

            proc = await asyncio.create_subprocess_exec(
                "ffmpeg",
                "-y",
                "-i", tmp_path,
                "-frames:v", "1",
                "-q:v", "2",
                frame_path,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL
            )

            await proc.wait()

            if (
                proc.returncode != 0
                or not os.path.isfile(frame_path)
                or os.path.getsize(frame_path) == 0
            ):
                print("[NSFW] ❌ فشل استخراج Frame")
                return

            scan_path = frame_path

            print(f"[NSFW] 🎞️ تم استخراج الفريم: {frame_path}")

        # بدء الفحص
        media_type = "فيديو/فريم" if is_video else "صورة"

        print(
            f"[NSFW] 🔍 بدء الفحص | "
            f"chat: {chat_id} | user: {user_id} | "
            f"نوع: {media_type}"
        )

        is_nsfw, verdict = await check_image_nsfw_vultr(
            scan_path
        )

        # حالة NSFW المؤكدة
        if is_nsfw or verdict == "review":

            print(
                f"[NSFW] 🔞 تم اكتشاف محتوى NSFW: {verdict}"
            )

            try:
                await message.delete()
            except Exception as ex:
                print(f"[NSFW] ⚠️ فشل حذف الرسالة: {ex}")

            warn_text = (
                f"🔞{emojis.disabled()} تم اكتشاف محتوى مخالف "
                f"مرسل من {message.from_user.mention}\n"
                f"{emojis.bullet()} هذا النوع من المحتوى ممنوع في المجموعة."
            )

            # تطبيق العقوبة
            if punishment == "mute":

                try:
                    await client.restrict_chat_member(
                        message.chat.id,
                        user_id,
                        ChatPermissions(
                            can_send_messages=False,
                            can_send_media_messages=False,
                            can_send_other_messages=False
                        )
                    )

                    warn_text += (
                        f"\n{emojis.bullet()} تم كتم العضو {emojis.mute()}"
                    )

                except Exception as ex:
                    print(f"[NSFW] ❌ فشل الكتم: {ex}")

            elif punishment == "restrict":

                try:
                    await client.restrict_chat_member(
                        message.chat.id,
                        user_id,
                        ChatPermissions(
                            can_send_messages=True,
                            can_send_media_messages=False,
                            can_send_other_messages=False
                        )
                    )

                    warn_text += (
                        f"\n{emojis.bullet()} تم تقييد إرسال الميديا "
                        f"{emojis.lock()}"
                    )

                except Exception as ex:
                    print(f"[NSFW] ❌ فشل التقييد: {ex}")

            elif punishment == "ban":

                try:
                    await client.ban_chat_member(
                        message.chat.id,
                        user_id
                    )

                    warn_text += (
                        f"\n{emojis.bullet()} تم طرد العضو {emojis.ban()}"
                    )

                except Exception as ex:
                    print(f"[NSFW] ❌ فشل الحظر: {ex}")

            await client.send_message(
                message.chat.id,
                warn_text
            )

            return

        # حالة SAFE
        if verdict == "safe":

            print("[NSFW] ✅ الصورة آمنة")
            return

    except Exception as ex:
        print(f"[NSFW] ❌ NSFW Scanner Error: {repr(ex)}")
    finally:
        for path in (tmp_path, frame_path):

            if path and os.path.isfile(path):

                try:
                    os.remove(path)
                except Exception as ex:
                    print(
                        f"[NSFW] ⚠️ تعذر حذف الملف المؤقت: {ex}"
                    )



# —————————————————————————————— Lock UI Centralized Rich Helpers ——————————————————————————————

async def send_lock_menu_ui(client, message, title: str, user_id: int, prefix: str, action_type: str = "restrict", has_ban: bool = True, delete_text: str = "حذف الرسالة"):
    """إرسال أو تعديل واجهة اختيار عقوبة القفل بنظام Rich إن كان مفعلاً، أو بالنظام العادي مع التعديل في نفس الرسالة"""
    rich_on = await db.is_rich_media()

    is_callback = False
    target_msg = message
    if hasattr(message, "message") and hasattr(message, "data"):
        is_callback = True
        target_msg = message.message
    elif getattr(getattr(message, "from_user", None), "is_self", False):
        is_callback = True

    admin_name = "المشرف"
    if not is_callback and message.from_user and getattr(message.from_user, "first_name", None):
        admin_name = message.from_user.first_name

    if rich_on:
        try:
            title_parts = [
                types.RichTextCustomEmoji(str(emojis.IDS.LOCK), "🔒"),
                "   ",
            ]
            title_parts.extend(buttons.text_to_rich(title))

            rich_blocks = [
                types.InputRichBlockBlockQuotation(
                    blocks=[
                        types.InputRichBlockParagraph(text=title_parts)
                    ]
                ),
                types.InputRichBlockParagraph(
                    text=[
                        types.RichTextCustomEmoji(str(emojis.IDS.ADMIN), "🛡"),
                        "   ",
                        types.RichTextBold("المشرف ⇜ "),
                        types.RichTextUrl(text=admin_name, url=f"tg://user?id={user_id}"),
                    ]
                ),
                types.InputRichBlockParagraph(
                    text=[
                        types.RichTextCustomEmoji(str(emojis.IDS.INFO), "ℹ️"),
                        "   ",
                        types.RichTextBold("الإجراء ⇜ "),
                        "اختر نوع العقوبة أدناه",
                    ]
                ),
            ]
            rich_blocks.extend(buttons.punishment_menu(prefix, user_id, action_type=action_type, has_ban=has_ban, delete_text=delete_text, rich=True))
            
            if is_callback:
                return await buttons.update_rich_message(
                    client, target_msg, types.InputRichMessage(blocks=rich_blocks), callback_query=message
                )
            return await client.send_rich_message(
                chat_id=target_msg.chat.id,
                rich_message=types.InputRichMessage(blocks=rich_blocks),
            )
        except Exception as e:
            print(f"[send_lock_menu_ui] Rich Error: {e}")

    keyboard = buttons.punishment_menu(prefix, user_id, action_type=action_type, has_ban=has_ban, delete_text=delete_text, rich=False)
    mention = f"<a href='tg://user?id={user_id}'>{admin_name}</a>"
    text = (
        f"<blockquote><b>{emojis.lock()}   {title}</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} المشرف ⇜</b> {mention}\n"
        f"<b>{emojis.bullet()} الإجراء ⇜</b> اختر نوع العقوبة {emojis.down()}"
    )
    if is_callback:
        try:
            return await target_msg.edit_text(text, reply_markup=keyboard)
        except Exception:
            pass
    await target_msg.reply_text(text, reply_markup=keyboard)

async def send_scope_menu_ui(client, callback_query, title: str, action_text: str, confirm_prefix: str, back_callback: str, user_id: int):
    """إرسال واجهة اختيار نطاق العقوبة بنظام Rich إن كان مفعلاً، أو بالنظام العادي"""
    rich_on = await db.is_rich_media()
    if rich_on:
        try:
            punish_parts = [
                types.RichTextCustomEmoji(str(emojis.IDS.DELETE), "🗑"),
                "   ",
                types.RichTextBold("العقوبة المختارة ⇜ "),
            ]
            punish_parts.extend(buttons.text_to_rich(action_text))

            title_parts = [
                types.RichTextCustomEmoji(str(emojis.IDS.LOCK), "🔒"),
                "   ",
            ]
            title_parts.extend(buttons.text_to_rich(title))

            rich_blocks = [
                types.InputRichBlockBlockQuotation(
                    blocks=[
                        types.InputRichBlockParagraph(text=title_parts)
                    ]
                ),
                types.InputRichBlockParagraph(text=punish_parts),
                types.InputRichBlockParagraph(
                    text=[
                        types.RichTextCustomEmoji(str(emojis.IDS.INFO), "ℹ️"),
                        "   ",
                        types.RichTextBold("الإجراء ⇜ "),
                        "اختر نطاق تطبيق العقوبة",
                    ]
                ),
            ]
            rich_blocks.extend(buttons.scope_custom_menu(confirm_prefix, back_callback, user_id, rich=True))
            await buttons.update_rich_message(
                client, callback_query.message, types.InputRichMessage(blocks=rich_blocks), callback_query=callback_query
            )
            await callback_query.answer()
            return
        except Exception as e:
            print(f"[send_scope_menu_ui] Rich Error: {e}")

    keyboard = buttons.scope_custom_menu(confirm_prefix, back_callback, user_id, rich=False)
    await callback_query.message.edit_text(
        f"<blockquote><b>{emojis.lock()}   {title}</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} العقوبة المختارة ⇜</b> {action_text}\n"
        f"<b>{emojis.bullet()} الإجراء ⇜</b> اختر نطاق تطبيق العقوبة {emojis.down()}",
        reply_markup=keyboard
    )
    await callback_query.answer()

async def send_confirm_lock_ui(client, callback_query, lock_title: str, action_text: str, scope_text: str, unlock_button_text: str, unlock_callback: str, user_id: int):
    """إرسال تأكيد تفعيل القفل بنظام Rich إن كان مفعلاً، أو بالنظام العادي مع التعديل في نفس الرسالة"""
    rich_on = await db.is_rich_media()
    if rich_on:
        try:
            cmd_parts = [
                types.RichTextCustomEmoji(str(emojis.IDS.LOCK), "🔒"),
                "   ",
                types.RichTextBold("الأمر ⇜ "),
            ]
            cmd_parts.extend(buttons.text_to_rich(lock_title))

            punish_parts = [
                types.RichTextCustomEmoji(str(emojis.IDS.DELETE), "🗑"),
                "   ",
                types.RichTextBold("نوع العقوبة ⇜ "),
            ]
            punish_parts.extend(buttons.text_to_rich(action_text))

            scope_parts = [
                types.RichTextCustomEmoji(str(emojis.IDS.MEMBER), "👤"),
                "   ",
                types.RichTextBold("النطاق ⇜ "),
            ]
            scope_parts.extend(buttons.text_to_rich(scope_text))

            rich_blocks = [
                types.InputRichBlockBlockQuotation(
                    blocks=[
                        types.InputRichBlockParagraph(
                            text=[
                                types.RichTextCustomEmoji(str(emojis.IDS.CHECK), "✅"),
                                "   تـم تـفـعـيـل الـقـفـل بـنـجـاح",
                            ]
                        )
                    ]
                ),
                types.InputRichBlockParagraph(text=cmd_parts),
                types.InputRichBlockParagraph(text=punish_parts),
                types.InputRichBlockParagraph(text=scope_parts),
            ]
            rich_blocks.extend(buttons.unlock_direct_markup(unlock_button_text, unlock_callback, rich=True))
            await buttons.update_rich_message(
                client, callback_query.message, types.InputRichMessage(blocks=rich_blocks), callback_query=callback_query
            )
            await callback_query.answer(f"تم {lock_title} بنجاح 🔒")
            return
        except Exception as e:
            print(f"[send_confirm_lock_ui] Rich Error: {e}")

    keyboard = buttons.unlock_direct_markup(unlock_button_text, unlock_callback, rich=False)
    await callback_query.message.edit_text(
        f"<blockquote><b>{emojis.check()}   تـم تـفـعـيـل الـقـفـل بـنـجـاح</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الأمر ⇜</b> {lock_title}\n"
        f"<b>{emojis.bullet()} نوع العقوبة ⇜</b> {action_text}\n"
        f"<b>{emojis.bullet()} النطاق ⇜</b> {scope_text}\n"
        f"<b>{emojis.bullet()} المشرف ⇜</b> {callback_query.from_user.mention}",
        reply_markup=keyboard
    )
    await callback_query.answer(f"تم {lock_title} بنجاح 🔒")

async def send_unlock_ui(client, callback_query, unlock_title: str):
    """إرسال تأكيد فتح القفل المباشر بالتعديل في نفس الرسالة"""
    rich_on = await db.is_rich_media()
    if rich_on:
        try:
            rich_blocks = [
                types.InputRichBlockBlockQuotation(
                    blocks=[
                        types.InputRichBlockParagraph(
                            text=[
                                types.RichTextCustomEmoji(str(emojis.IDS.UNLOCK), "🔓"),
                                "   تـم إلـغـاء الـقـفـل بنجاح",
                            ]
                        )
                    ]
                ),
                types.InputRichBlockParagraph(
                    text=[
                        types.RichTextCustomEmoji(str(emojis.IDS.CHECK), "✅"),
                        "   ",
                        types.RichTextBold("الحالة ⇜ "),
                        f"مسموح بـ {unlock_title} الآن",
                    ]
                ),
                types.InputRichBlockParagraph(
                    text=[
                        types.RichTextCustomEmoji(str(emojis.IDS.ADMIN), "👤"),
                        "   ",
                        types.RichTextBold("بواسطة ⇜ "),
                        types.RichTextUrl(text=callback_query.from_user.first_name, url=f"tg://user?id={callback_query.from_user.id}"),
                    ]
                ),
            ]
            await buttons.update_rich_message(
                client, callback_query.message, types.InputRichMessage(blocks=rich_blocks), callback_query=callback_query
            )
            await callback_query.answer(f"تم فتح {unlock_title} بنجاح 🔓")
            return
        except Exception as e:
            print(f"[send_unlock_ui] Rich Error: {e}")

    await callback_query.message.edit_text(
        f"<blockquote><b>{emojis.unlock()}   تـم إلـغـاء الـقـفـل</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح {unlock_title}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> مسموح بالدردشة الآن {emojis.check()}\n"
        f"<b>{emojis.bullet()} بواسطة ⇜</b> {callback_query.from_user.mention}"
    )
    await callback_query.answer(f"تم فتح {unlock_title} بنجاح {emojis.check()}")


async def send_already_locked_ui(
    client: Client,
    message: Message,
    lock_title: str,
    lock_icon: str,
    punishment_text: str,
    scope_text: str,
    unlock_btn_text: str,
    unlock_callback: str,
    user_id: int,
):
    """إرسال واجهة 'القفل مفعل بالفعل' بنظام Rich إن كان مفعلاً، أو بالنظام العادي"""
    rich_on = await db.is_rich_media()
    if rich_on:
        try:
            cmd_parts = [
                types.RichTextCustomEmoji(str(emojis.IDS.LOCK), "🔒"),
                "   ",
                types.RichTextBold("الأمر ⇜ "),
                f"قفل {lock_title} ",
            ]
            cmd_parts.extend(buttons.text_to_rich(lock_icon))

            punish_parts = [
                types.RichTextCustomEmoji(str(emojis.IDS.DELETE), "🗑"),
                "   ",
                types.RichTextBold("نوع العقوبة ⇜ "),
            ]
            punish_parts.extend(buttons.text_to_rich(punishment_text))

            scope_parts = [
                types.RichTextCustomEmoji(str(emojis.IDS.MEMBER), "👤"),
                "   ",
                types.RichTextBold("النطاق ⇜ "),
            ]
            scope_parts.extend(buttons.text_to_rich(scope_text))

            rich_blocks = [
                types.InputRichBlockBlockQuotation(
                    blocks=[
                        types.InputRichBlockParagraph(
                            text=[
                                types.RichTextCustomEmoji(str(emojis.IDS.INFO), "ℹ️"),
                                "   الـقـفـل مـفـعـل بـالـفـعـل",
                            ]
                        )
                    ]
                ),
                types.InputRichBlockParagraph(text=cmd_parts),
                types.InputRichBlockParagraph(text=punish_parts),
                types.InputRichBlockParagraph(text=scope_parts),
                types.InputRichBlockParagraph(
                    text=[
                        types.RichTextCustomEmoji(str(emojis.IDS.CHECK), "✅"),
                        "   ",
                        types.RichTextBold("الحالة ⇜ "),
                        "مقفول حالياً",
                    ]
                ),
            ]
            rich_blocks.extend(buttons.unlock_direct_markup(unlock_btn_text, unlock_callback, rich=True))
            return await client.send_rich_message(
                chat_id=message.chat.id,
                rich_message=types.InputRichMessage(blocks=rich_blocks),
            )
        except Exception as e:
            print(f"[send_already_locked_ui] Rich Error: {e}")

    keyboard = buttons.unlock_direct_markup(unlock_btn_text, unlock_callback, rich=False)
    return await message.reply_text(
        f"<blockquote><b>{emojis.info()}   الـقـفـل مـفـعـل بـالـفـعـل</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الأمر ⇜</b> قفل {lock_title} {lock_icon}\n"
        f"<b>{emojis.bullet()} نوع العقوبة ⇜</b> {punishment_text}\n"
        f"<b>{emojis.bullet()} النطاق ⇜</b> {scope_text}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> مقفول حالياً {emojis.lock()}",
        reply_markup=keyboard,
    )


# ################################################### الدردشه ############################################################
@app.on_message(filters.regex(r"^(\/)?(قفل (الدردشه|الدردشة))$") & filters.group, group=1212474987878)
async def lock_chat(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> قفل الدردشة {emojis.mic()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )
    
    if chat_id in dardasha:
        curr = dardasha[chat_id]
        current_punishment = curr.get("punishment", "delete") if isinstance(curr, dict) else curr[0]
        current_scope = curr.get("scope", "all") if isinstance(curr, dict) else curr[1]
        action_map = {"delete": f"حذف الرسائل {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}"}
        scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
        return await send_already_locked_ui(
            client, message,
            lock_title="الدردشة",
            lock_icon=emojis.mic(),
            punishment_text=action_map.get(current_punishment, current_punishment),
            scope_text=scope_map.get(current_scope, current_scope),
            unlock_btn_text="فتح الدردشة",
            unlock_callback=f"unlock_chat_direct_{user_id}",
            user_id=user_id,
        )
    
    await send_lock_menu_ui(
        client, message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـدردشـة ›",
        user_id=user_id,
        prefix="chat",
        action_type="delete",
        has_ban=False,
        delete_text="حذف الرسائل"
    )


# اختيار نطاق عقوبة الدردشة
@app.on_callback_query(filters.regex(r"^(?:chat_choose|chat)_(delete|mute)_(\d+)$"))
async def chat_choose_scope(client, callback_query):
    action = callback_query.matches[0].group(1)
    user_id = int(callback_query.matches[0].group(2))
    
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return
    
    action_map = {"delete": f"حذف الرسائل {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}"}
    await send_scope_menu_ui(
        client, callback_query,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـدردشـة ›",
        action_text=action_map.get(action, action),
        confirm_prefix=f"chat_confirm_{action}",
        back_callback=f"chat_back_{user_id}",
        user_id=user_id
    )


# زر الرجوع لقائمة عقوبات الدردشة
@app.on_callback_query(filters.regex(r"^chat_back_(\d+)$"))
async def back_to_chat_punishment(client, callback_query):
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    await send_lock_menu_ui(
        client, callback_query.message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـدردشـة ›",
        user_id=user_id,
        prefix="chat",
        action_type="delete",
        has_ban=False,
        delete_text="حذف الرسائل"
    )


# تأكيد قفل الدردشة
@app.on_callback_query(filters.regex(r"^chat_confirm_(delete|mute)_(all|members)_(\d+)$"))
async def chat_confirm_lock(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    action = callback_query.matches[0].group(1)
    scope = callback_query.matches[0].group(2)
    user_id = int(callback_query.matches[0].group(3))
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return
    
    action_map = {"delete": f"حذف الرسائل {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}"}
    scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}

    await set_group_lock(chat_id, "dardasha", {
        "punishment": action,
        "scope": scope
    })
    
    await send_confirm_lock_ui(
        client, callback_query,
        lock_title="قفل الدردشة",
        action_text=action_map.get(action, action),
        scope_text=scope_map.get(scope, scope),
        unlock_button_text="فتح الدردشة",
        unlock_callback=f"unlock_chat_direct_{user_id}",
        user_id=user_id
    )


# زر الفتح المباشر من الكولباك
@app.on_callback_query(filters.regex(r"^unlock_chat_direct_(\d+)$"))
async def unlock_chat_direct(client, callback_query):
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    chat_id = str(callback_query.message.chat.id)
    await remove_group_lock(chat_id, "dardasha")
    await send_unlock_ui(client, callback_query, "الدردشة")
    await callback_query.answer(f"تم فتح الدردشة بنجاح {emojis.check()}")


# فتح الدردشة
@app.on_message(filters.regex(r"^(\/)?(فتح (الدردشه|الدردشة))$") & filters.group, group=1789212474)
async def unlock_chat(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الدردشة {emojis.mic()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )
    
    if chat_id not in dardasha:
        return await message.reply_text(
            f"<blockquote><b>{emojis.info()}   تـنـبـيـه</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الدردشة {emojis.mic()}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> الدردشة غير مقفولة بالفعل {emojis.unlock()}"
        )
        
    await remove_group_lock(chat_id, "dardasha")
    await message.reply_text(
        f"<blockquote><b>{emojis.unlock()}   تـم إلـغـاء الـقـفـل</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الدردشة {emojis.mic()}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> مسموح بالدردشة الآن {emojis.check()}\n"
        f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}"
    )


# تنفيذ العقوبة عند إرسال رسالة أثناء قفل الدردشة
@app.on_message(filters.group, group=12897812474)
async def handle_chat_message(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in dardasha:
        return

    # استثناء المالك والمطورين دائماً
    if message.from_user.id in (OWNER_ID, zombie_id):
        return
    try:
        if await is_main_developer(message.from_user.id) or await is_sub_developer(message.from_user.id):
            return
    except Exception:
        pass
    
    try:
        target_member = await client.get_chat_member(message.chat.id, message.from_user.id)
        if target_member.status == ChatMemberStatus.OWNER:
            return
        
        settings = dardasha[chat_id]
        punishment = settings.get("punishment", "delete") if isinstance(settings, dict) else settings[0]
        scope = settings.get("scope", "all") if isinstance(settings, dict) else settings[1]
        if scope == "members":
            try:
                user_status = await client.get_chat_member(message.chat.id, message.from_user.id)
                if user_status and user_status.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
                    return
            except Exception:
                pass
            if any([
                await is_group_creator(message.chat.id, message.from_user.id),
                await is_group_admin(message.chat.id, message.from_user.id),
                await is_group_owner(message.chat.id, message.from_user.id),
            ]):
                return
        
        await message.delete()
        keyboard = await get_channel_button(client)
        if punishment in ("delete", "restrict"):
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم حذف رسالتك {emojis.delete()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> الدردشة مقفولة حالياً في المجموعة {emojis.mic()}",
                reply_markup=keyboard
            )
        elif punishment == "mute":
            await add_muted_user(chat_id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم كتمك تلقائياً {emojis.mute()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال رسائل أثناء قفل الدردشة {emojis.mic()}",
                reply_markup=keyboard
            )
    except Exception as e:
        print(f"Error handling chat message: {e}")

#################################################### المتحركات ############################################################
# قفل المتحركة
@app.on_message(filters.regex(r"^(\/)?(قفل (المتحركة|المتحركه|المتحركات))$") & filters.group, group=1289712474)
async def lock_gifs(client, message):
    is_subscribe = await checkg_member_status(message.from_user.id, message)
    if not is_subscribe:
        return

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> قفل المتحركة {emojis.sparkle_s()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    if chat_id in mutaharek:
        current_punishment, current_scope = mutaharek[chat_id]
        action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
        scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
        return await send_already_locked_ui(
            client, message,
            lock_title="المتحركة",
            lock_icon=emojis.sparkle_s(),
            punishment_text=action_map.get(current_punishment, current_punishment),
            scope_text=scope_map.get(current_scope, current_scope),
            unlock_btn_text="فتح المتحركة",
            unlock_callback=f"unlock_gif_direct_{user_id}",
            user_id=user_id,
        )

    await send_lock_menu_ui(
        client, message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـمـتـحـركـة ›",
        user_id=user_id,
        prefix="gif"
    )


# اختيار نطاق العقوبة
@app.on_callback_query(filters.regex(r"^(?:gif|choose)_(mute|restrict|ban)_(\d+)$"))
async def choose_gif_scope(client, callback_query):
    chat_id = callback_query.message.chat.id
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action = callback_query.data.split('_')[1]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}

    await send_scope_menu_ui(
        client, callback_query,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـمـتـحـركـة ›",
        action_text=action_map.get(action, action),
        confirm_prefix=f"confirm_gif_{action}",
        back_callback=f"gif_back_{user_id}",
        user_id=user_id
    )


# زر الرجوع لقائمة عقوبات المتحركة
@app.on_callback_query(filters.regex(r"^(?:gif|choose)_back_(\d+)$"))
async def back_gif_lock(client, callback_query):
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    await send_lock_menu_ui(
        client, callback_query.message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـمـتـحـركـة ›",
        user_id=user_id,
        prefix="gif"
    )


# تأكيد قفل المتحركة
@app.on_callback_query(filters.regex(r"^confirm_(?:gif|choose)_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def confirm_gif_lock(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    user_id = int(callback_query.data.split('_')[4])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action, scope = callback_query.data.split('_')[2], callback_query.data.split('_')[3]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}

    await set_group_lock(chat_id, "mutaharek", [action, scope])

    await send_confirm_lock_ui(
        client, callback_query,
        lock_title="قفل المتحركة",
        action_text=action_map.get(action, action),
        scope_text=scope_map.get(scope, scope),
        unlock_button_text="فتح المتحركة",
        unlock_callback=f"unlock_gif_direct_{user_id}",
        user_id=user_id
    )


# زر الفتح المباشر من الكولباك
@app.on_callback_query(filters.regex(r"^unlock_(?:gif|choose)_direct_(\d+)$"))
async def unlock_gif_direct(client, callback_query):
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    chat_id = str(callback_query.message.chat.id)
    await remove_group_lock(chat_id, "mutaharek")
    await send_unlock_ui(client, callback_query, "المتحركة")
    await callback_query.answer(f"تم فتح المتحركة بنجاح {emojis.check()}")


# فتح المتحركة
@app.on_message(filters.regex(r"^(\/)?(فتح (المتحركة|المتحركه|المتحركات))$") & filters.group, group=1289712475)
async def unlock_gifs(client, message):
    is_subscribe = await checkg_member_status(message.from_user.id, message)
    if not is_subscribe:
        return

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح المتحركة {emojis.sparkle_s()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    if chat_id not in mutaharek:
        return await message.reply_text(
            f"<blockquote><b>{emojis.info()}   تـنـبـيـه</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح المتحركة {emojis.sparkle_s()}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> المتحركة غير مقفولة بالفعل {emojis.unlock()}"
        )

    await remove_group_lock(chat_id, "mutaharek")
    await message.reply_text(
        f"<blockquote><b>{emojis.unlock()}   تـم إلـغـاء الـقـفـل</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح المتحركة {emojis.sparkle_s()}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> مسموح بإرسال المتحركة الآن {emojis.check()}\n"
        f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}"
    )


# تنفيذ العقوبة عند إرسال متحركة
@app.on_message(filters.animation & filters.group, group=14782124)
async def handle_gif_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in mutaharek:
        return

    # استثناء المالك والمطورين دائماً
    if message.from_user.id in (OWNER_ID, zombie_id):
        return
    try:
        if await is_main_developer(message.from_user.id) or await is_sub_developer(message.from_user.id):
            return
    except Exception:
        pass

    try:
        target_member = await client.get_chat_member(int(chat_id), message.from_user.id)
        if target_member.status == ChatMemberStatus.OWNER:
            return
    except Exception:
        pass

    try:
        punishment, scope = mutaharek[chat_id]
        if scope == "members":
            try:
                user_status = await client.get_chat_member(message.chat.id, message.from_user.id)
                if user_status and user_status.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
                    return
            except Exception:
                pass
            if any([
                await is_group_creator(message.chat.id, message.from_user.id),
                await is_group_admin(message.chat.id, message.from_user.id),
                await is_group_owner(message.chat.id, message.from_user.id),
            ]):
                return

        await message.delete()
        keyboard = await get_channel_button(client)
        if punishment == "mute":
            await add_muted_user(chat_id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم كتمك تلقائياً {emojis.mute()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال متحركات أثناء تفعيل القفل {emojis.sparkle_s()}",
                reply_markup=keyboard
            )
        elif punishment == "restrict":
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم حذف رسالتك {emojis.delete()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال المتحركات ممنوع في المجموعة {emojis.sparkle_s()}",
                reply_markup=keyboard
            )
        elif punishment == "ban":
            await client.ban_chat_member(message.chat.id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم طردك من المجموعة {emojis.ban()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال متحركات أثناء تفعيل القفل {emojis.sparkle_s()}",
                reply_markup=keyboard
            )
    except Exception as e:
        print(f"Error handling GIF violation: {e}")
# ################################################### المتحركات ############################################################

# ################################################### الكلايش ############################################################
# قفل الكلاش
@app.on_message(filters.regex(r"^(\/)?(قفل (الكلايش|الكليشه|الكليشة|الكلاش))$") & filters.group, group=2002501)
async def lock_clash(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> قفل الكلاش {emojis.boom()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    if chat_id in clash_lock:
        current_punishment, current_scope = clash_lock[chat_id]
        action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
        scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
        return await send_already_locked_ui(
            client, message,
            lock_title="الكلاش",
            lock_icon=emojis.boom(),
            punishment_text=action_map.get(current_punishment, current_punishment),
            scope_text=scope_map.get(current_scope, current_scope),
            unlock_btn_text="فتح الكلاش",
            unlock_callback=f"unlock_cl_direct_{user_id}",
            user_id=user_id,
        )

    await send_lock_menu_ui(
        client, message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـكـلاش ›",
        user_id=user_id,
        prefix="cl"
    )


# اختيار نطاق العقوبة
@app.on_callback_query(filters.regex(r"^cl_(mute|restrict|ban)_(\d+)$"))
async def choose_clash_scope(client, callback_query):
    action, user_id = callback_query.data.split('_')[1:]
    user_id = int(user_id)
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    await send_scope_menu_ui(
        client, callback_query,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـكـلاش ›",
        action_text=action_map.get(action, action),
        confirm_prefix=f"confirm_cl_{action}",
        back_callback=f"cl_back_{user_id}",
        user_id=user_id
    )


# زر الرجوع لقائمة عقوبات الكلاش
@app.on_callback_query(filters.regex(r"^cl_back_(\d+)$"))
async def back_clash_lock(client, callback_query):
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    await send_lock_menu_ui(
        client, callback_query.message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـكـلاش ›",
        user_id=user_id,
        prefix="cl"
    )


# تأكيد قفل الكلاش
@app.on_callback_query(filters.regex(r"^confirm_cl_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def confirm_clash_lock(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    user_id = int(callback_query.data.split('_')[4])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action, scope = callback_query.data.split('_')[2], callback_query.data.split('_')[3]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}

    await set_group_lock(chat_id, "clash_lock", [action, scope])

    await send_confirm_lock_ui(
        client, callback_query,
        lock_title="قفل الكلاش",
        action_text=action_map.get(action, action),
        scope_text=scope_map.get(scope, scope),
        unlock_button_text="فتح الكلاش",
        unlock_callback=f"unlock_cl_direct_{user_id}",
        user_id=user_id
    )


# زر الفتح المباشر من الكولباك
@app.on_callback_query(filters.regex(r"^unlock_cl_direct_(\d+)$"))
async def unlock_clash_direct(client, callback_query):
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    chat_id = str(callback_query.message.chat.id)
    await remove_group_lock(chat_id, "clash_lock")
    await send_unlock_ui(client, callback_query, "الكلاش")
    await callback_query.answer(f"تم فتح الكلاش بنجاح {emojis.check()}")


# فتح الكلاش
@app.on_message(filters.regex(r"^(\/)?(فتح (الكلايش|الكليشه|الكليشة|الكلاش))$") & filters.group, group=20002)
async def unlock_clash(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الكلاش {emojis.boom()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    if chat_id not in clash_lock:
        return await message.reply_text(
            f"<blockquote><b>{emojis.info()}   تـنـبـيـه</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الكلاش {emojis.boom()}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> الكلاش غير مقفول بالفعل {emojis.unlock()}"
        )

    await remove_group_lock(chat_id, "clash_lock")
    await message.reply_text(
        f"<blockquote><b>{emojis.unlock()}   تـم إلـغـاء الـقـفـل</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الكلاش {emojis.boom()}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> مسموح بالكلاش الآن {emojis.check()}\n"
        f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}"
    )


# تنفيذ العقوبة عند إرسال كلاش طويل
@app.on_message(filters.text & filters.group, group=20003)
async def handle_clash_violation(client, message):
    if not message.from_user or not message.text:
        return
    chat_id = str(message.chat.id)
    if chat_id not in clash_lock or len(message.text) < 300:
        return

    # استثناء المالك والمطورين دائماً
    if message.from_user.id in (OWNER_ID, zombie_id):
        return
    try:
        if await is_main_developer(message.from_user.id) or await is_sub_developer(message.from_user.id):
            return
    except Exception:
        pass

    try:
        target_member = await client.get_chat_member(int(chat_id), message.from_user.id)
        if target_member.status == ChatMemberStatus.OWNER:
            return
    except Exception:
        pass

    try:
        punishment, scope = clash_lock[chat_id]
        if scope == "members":
            try:
                user_status = await client.get_chat_member(message.chat.id, message.from_user.id)
                if user_status and user_status.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
                    return
            except Exception:
                pass
            if any([
                await is_group_creator(message.chat.id, message.from_user.id),
                await is_group_admin(message.chat.id, message.from_user.id),
                await is_group_owner(message.chat.id, message.from_user.id),
            ]):
                return

        await message.delete()
        keyboard = await get_channel_button(client)
        if punishment == "mute":
            await add_muted_user(chat_id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم كتمك تلقائياً {emojis.mute()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال كلايش طويلة أثناء تفعيل القفل {emojis.boom()}",
                reply_markup=keyboard
            )
        elif punishment == "restrict":
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم حذف رسالتك {emojis.delete()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال الكلايش الطويلة ممنوع في المجموعة {emojis.boom()}",
                reply_markup=keyboard
            )
        elif punishment == "ban":
            await client.ban_chat_member(message.chat.id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم طردك من المجموعة {emojis.ban()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال كلايش طويلة أثناء تفعيل القفل {emojis.boom()}",
                reply_markup=keyboard
            )
    except Exception as e:
        print(f"Error handling clash violation: {e}")
# ################################################### الكلايش ############################################################

# ################################################### المنشن ############################################################
# قفل المنشن
@app.on_message(filters.regex(r"^(\/)?(قفل (المنشن|المعرفات|اليوزرات|اليوزر))$") & filters.group, group=1212474000)
async def lock_mention(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> قفل المنشن والمعرفات {emojis.target()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    if chat_id in mentionn:
        val = mentionn[chat_id]
        if isinstance(val, (list, tuple)) and len(val) >= 2:
            current_punishment, current_scope = val[0], val[1]
        elif isinstance(val, (list, tuple)) and len(val) >= 1:
            current_punishment, current_scope = val[0], "members"
        else:
            current_punishment, current_scope = "restrict", "members"
        action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
        scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
        return await send_already_locked_ui(
            client, message,
            lock_title="المنشن والمعرفات",
            lock_icon=emojis.target(),
            punishment_text=action_map.get(current_punishment, current_punishment),
            scope_text=scope_map.get(current_scope, current_scope),
            unlock_btn_text="فتح المنشن",
            unlock_callback=f"unlock_me_direct_{user_id}",
            user_id=user_id,
        )

    await send_lock_menu_ui(
        client, message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـمـنـشـن والـمـعـرفـات ›",
        user_id=user_id,
        prefix="me"
    )


# اختيار نطاق العقوبة
@app.on_callback_query(filters.regex(r"^(?:me|mention)_(mute|restrict|ban)_(\d+)$"))
async def choose_mention_scope(client, callback_query):
    chat_id = callback_query.message.chat.id
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action = callback_query.data.split('_')[1]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}

    await send_scope_menu_ui(
        client, callback_query,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـمـنـشـن والـمـعـرفـات ›",
        action_text=action_map.get(action, action),
        confirm_prefix=f"confirm_me_{action}",
        back_callback=f"me_back_{user_id}",
        user_id=user_id
    )


# زر الرجوع لقائمة عقوبات المنشن
@app.on_callback_query(filters.regex(r"^(?:me|mention)_back_(\d+)$"))
async def back_mention_lock(client, callback_query):
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    await send_lock_menu_ui(
        client, callback_query.message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـمـنـشـن والـمـعـرفـات ›",
        user_id=user_id,
        prefix="me"
    )


# تأكيد قفل المنشن
@app.on_callback_query(filters.regex(r"^confirm_(?:me|mention)_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def confirm_mention_lock(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    user_id = int(callback_query.data.split('_')[4])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action, scope = callback_query.data.split('_')[2], callback_query.data.split('_')[3]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}

    await set_group_lock(chat_id, "mentionn", [action, scope])

    await send_confirm_lock_ui(
        client, callback_query,
        lock_title="قفل المنشن والمعرفات",
        action_text=action_map.get(action, action),
        scope_text=scope_map.get(scope, scope),
        unlock_button_text="فتح المنشن",
        unlock_callback=f"unlock_me_direct_{user_id}",
        user_id=user_id
    )


# زر الفتح المباشر من الكولباك
@app.on_callback_query(filters.regex(r"^unlock_(?:me|mention)_direct_(\d+)$"))
async def unlock_mention_direct(client, callback_query):
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    chat_id = str(callback_query.message.chat.id)
    await remove_group_lock(chat_id, "mentionn")
    await send_unlock_ui(client, callback_query, "المنشن والمعرفات")
    await callback_query.answer(f"تم فتح المنشن والمعرفات بنجاح {emojis.check()}")


# فتح المنشن والمعرفات
@app.on_message(filters.regex(r"^(\/)?(فتح (المنشن|المعرفات|اليوزرات|اليوزر))$") & filters.group, group=1210002474)
async def unlock_mention(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح المنشن والمعرفات {emojis.target()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    if chat_id not in mentionn:
        return await message.reply_text(
            f"<blockquote><b>{emojis.info()}   تـنـبـيـه</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح المنشن والمعرفات {emojis.target()}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> المنشن والمعرفات غير مقفولة بالفعل {emojis.unlock()}"
        )

    await remove_group_lock(chat_id, "mentionn")
    await message.reply_text(
        f"<blockquote><b>{emojis.unlock()}   تـم إلـغـاء الـقـفـل</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح المنشن والمعرفات {emojis.target()}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> مسموح بالمنشن والمعرفات الآن {emojis.check()}\n"
        f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}"
    )


# تنفيذ العقوبة عند إرسال يوزرات / منشن (@)
@app.on_message((filters.text | filters.caption) & filters.group, group=59)
async def handle_mention_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in mentionn:
        return
    
    text = (message.text or message.caption or "")
    has_mention = "@" in text
    if not has_mention and message.entities:
        for ent in message.entities:
            if ent.type and str(ent.type).lower().endswith("mention"):
                has_mention = True
                break
    if not has_mention and message.caption_entities:
        for ent in message.caption_entities:
            if ent.type and str(ent.type).lower().endswith("mention"):
                has_mention = True
                break
    if not has_mention:
        return

    # استثناء المالك والمطورين دائماً
    if message.from_user.id in (OWNER_ID, zombie_id):
        return
    try:
        if await is_main_developer(message.from_user.id) or await is_sub_developer(message.from_user.id):
            return
    except Exception:
        pass

    try:
        target_member = await client.get_chat_member(int(chat_id), message.from_user.id)
        if target_member.status == ChatMemberStatus.OWNER:
            return
    except Exception:
        pass

    try:
        val = mentionn[chat_id]
        if isinstance(val, (list, tuple)) and len(val) >= 2:
            punishment, scope = val[0], val[1]
        elif isinstance(val, (list, tuple)) and len(val) >= 1:
            punishment, scope = val[0], "members"
        else:
            punishment, scope = "restrict", "members"

        if scope == "members":
            try:
                user_status = await client.get_chat_member(message.chat.id, message.from_user.id)
                if user_status and user_status.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
                    return
            except Exception:
                pass
            if any([
                await is_group_creator(message.chat.id, message.from_user.id),
                await is_group_admin(message.chat.id, message.from_user.id),
                await is_group_owner(message.chat.id, message.from_user.id),
            ]):
                return

        await message.delete()
        keyboard = await get_channel_button(client)
        if punishment == "mute":
            await add_muted_user(chat_id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم كتمك تلقائياً {emojis.mute()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال يوزرات أو منشن (@) أثناء تفعيل القفل {emojis.target()}",
                reply_markup=keyboard
            )
        elif punishment == "restrict":
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم حذف رسالتك {emojis.delete()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال المنشن ممنوع في المجموعة {emojis.target()}",
                reply_markup=keyboard
            )
        elif punishment == "ban":
            await client.ban_chat_member(message.chat.id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم طردك من المجموعة {emojis.ban()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال يوزرات أو منشن (@) أثناء تفعيل القفل {emojis.target()}",
                reply_markup=keyboard
            )
    except Exception as e:
        print(f"Error handling mention violation: {e}")


# ################################################### المينشن ############################################################
# ################################################### الفيديو ############################################################
# قفل الفيديو
@app.on_message(filters.regex(r"^(\/)?(قفل الفيديو)$") & filters.group, group=1212474487878)
async def lock_video(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> قفل الفيديو {emojis.video()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )
    if chat_id in videoo:
        current_punishment, current_scope = videoo[chat_id]
        action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
        scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
        return await send_already_locked_ui(
            client, message,
            lock_title="الفيديو",
            lock_icon=emojis.video(),
            punishment_text=action_map.get(current_punishment, current_punishment),
            scope_text=scope_map.get(current_scope, current_scope),
            unlock_btn_text="فتح الفيديو",
            unlock_callback=f"unlock_vi_direct_{user_id}",
            user_id=user_id,
        )

    await send_lock_menu_ui(
        client, message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـفـيـديـو ›",
        user_id=user_id,
        prefix="vi"
    )


# اختيار نطاق العقوبة
@app.on_callback_query(filters.regex(r"^(?:vi|video)_(mute|restrict|ban)_(\d+)$"))
async def choose_video_scope(client, callback_query):
    chat_id = callback_query.message.chat.id
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action = callback_query.data.split('_')[1]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}

    await send_scope_menu_ui(
        client, callback_query,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـفـيـديـو ›",
        action_text=action_map.get(action, action),
        confirm_prefix=f"confirm_vi_{action}",
        back_callback=f"vi_back_{user_id}",
        user_id=user_id
    )


# زر الرجوع لقائمة عقوبات الفيديو
@app.on_callback_query(filters.regex(r"^(?:vi|video)_back_(\d+)$"))
async def back_video_lock(client, callback_query):
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    await send_lock_menu_ui(
        client, callback_query.message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـفـيـديـو ›",
        user_id=user_id,
        prefix="vi"
    )


# تأكيد قفل الفيديو
@app.on_callback_query(filters.regex(r"^confirm_(?:vi|video)_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def confirm_video_lock(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    user_id = int(callback_query.data.split('_')[4])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action, scope = callback_query.data.split('_')[2], callback_query.data.split('_')[3]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}

    await set_group_lock(chat_id, "videoo", [action, scope])

    await send_confirm_lock_ui(
        client, callback_query,
        lock_title="قفل الفيديو",
        action_text=action_map.get(action, action),
        scope_text=scope_map.get(scope, scope),
        unlock_button_text="فتح الفيديو",
        unlock_callback=f"unlock_vi_direct_{user_id}",
        user_id=user_id
    )


# زر الفتح المباشر من الكولباك
@app.on_callback_query(filters.regex(r"^unlock_(?:vi|video)_direct_(\d+)$"))
async def unlock_video_direct(client, callback_query):
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    chat_id = str(callback_query.message.chat.id)
    await remove_group_lock(chat_id, "videoo")
    await send_unlock_ui(client, callback_query, "الفيديو")
    await callback_query.message.edit_text(
        f"<blockquote><b>{emojis.unlock()}   تـم إلـغـاء الـقـفـل</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الفيديو {emojis.video()}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> مسموح بإرسال الفيديو الآن {emojis.check()}\n"
        f"<b>{emojis.bullet()} بواسطة ⇜</b> {callback_query.from_user.mention}"
    )
    await callback_query.answer(f"تم فتح الفيديو بنجاح {emojis.check()}")


# فتح الفيديو
@app.on_message(filters.regex(r"^(\/)?(فتح الفيديو)$") & filters.group, group=12231212474)
async def unlock_video(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الفيديو {emojis.video()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    if chat_id not in videoo:
        return await message.reply_text(
            f"<blockquote><b>{emojis.info()}   تـنـبـيـه</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الفيديو {emojis.video()}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> الفيديو غير مقفول بالفعل {emojis.unlock()}"
        )

    await remove_group_lock(chat_id, "videoo")
    await message.reply_text(
        f"<blockquote><b>{emojis.unlock()}   تـم إلـغـاء الـقـفـل</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الفيديو {emojis.video()}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> مسموح بإرسال الفيديو الآن {emojis.check()}\n"
        f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}"
    )


# تنفيذ العقوبة عند إرسال فيديو
@app.on_message(filters.video & filters.group, group=121247487994)
async def handle_video_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in videoo:
        return

    # استثناء المالك والمطورين دائماً
    if message.from_user.id in (OWNER_ID, zombie_id):
        return
    try:
        if await is_main_developer(message.from_user.id) or await is_sub_developer(message.from_user.id):
            return
    except Exception:
        pass

    try:
        target_member = await client.get_chat_member(int(chat_id), message.from_user.id)
        if target_member.status == ChatMemberStatus.OWNER:
            return
    except Exception:
        pass

    try:
        punishment, scope = videoo[chat_id]
        if scope == "members":
            try:
                user_status = await client.get_chat_member(message.chat.id, message.from_user.id)
                if user_status and user_status.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
                    return
            except Exception:
                pass
            if any([
                await is_group_creator(message.chat.id, message.from_user.id),
                await is_group_admin(message.chat.id, message.from_user.id),
                await is_group_owner(message.chat.id, message.from_user.id),
            ]):
                return

        await message.delete()
        keyboard = await get_channel_button(client)
        if punishment == "mute":
            await add_muted_user(chat_id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم كتمك تلقائياً {emojis.mute()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال فيديو أثناء تفعيل القفل {emojis.video()}",
                reply_markup=keyboard
            )
        elif punishment == "restrict":
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم حذف رسالتك {emojis.delete()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال الفيديو ممنوع في المجموعة {emojis.video()}",
                reply_markup=keyboard
            )
        elif punishment == "ban":
            await client.ban_chat_member(message.chat.id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم طردك من المجموعة {emojis.ban()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال فيديو أثناء تفعيل القفل {emojis.video()}",
                reply_markup=keyboard
            )
    except Exception as e:
        print(f"Error handling video violation: {e}")



# ################################################### الفيديو ############################################################
# ################################################### التوجيه ############################################################
# قفل التوجيه
@app.on_message(filters.regex(r"^(\/)?(قفل التوجيه)$") & filters.group, group=12124747988)
async def lock_forward(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> قفل التوجيه {emojis.envelope()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    if chat_id in tawgeh:
        current_punishment, current_scope = tawgeh[chat_id]
        action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
        scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
        return await send_already_locked_ui(
            client, message,
            lock_title="التوجيه",
            lock_icon=emojis.envelope(),
            punishment_text=action_map.get(current_punishment, current_punishment),
            scope_text=scope_map.get(current_scope, current_scope),
            unlock_btn_text="فتح التوجيه",
            unlock_callback=f"unlock_fw_direct_{user_id}",
            user_id=user_id,
        )

    await send_lock_menu_ui(
        client, message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـتـوجـيـه ›",
        user_id=user_id,
        prefix="fw"
    )


# اختيار نطاق العقوبة
@app.on_callback_query(filters.regex(r"^fw_(mute|restrict|ban)_(\d+)$"))
async def choose_forward_scope(client, callback_query):
    chat_id = callback_query.message.chat.id
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action = callback_query.data.split('_')[1]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}

    await send_scope_menu_ui(
        client, callback_query,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـتـوجـيـه ›",
        action_text=action_map.get(action, action),
        confirm_prefix=f"confirm_fw_{action}",
        back_callback=f"fw_back_{user_id}",
        user_id=user_id
    )


# زر الرجوع لقائمة عقوبات التوجيه
@app.on_callback_query(filters.regex(r"^fw_back_(\d+)$"))
async def back_forward_lock(client, callback_query):
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    await send_lock_menu_ui(
        client, callback_query.message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـتـوجـيـه ›",
        user_id=user_id,
        prefix="fw"
    )


# تأكيد قفل التوجيه
@app.on_callback_query(filters.regex(r"^confirm_fw_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def confirm_forward_lock(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    user_id = int(callback_query.data.split('_')[4])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action, scope = callback_query.data.split('_')[2], callback_query.data.split('_')[3]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}

    await set_group_lock(chat_id, "tawgeh", [action, scope])

    await send_confirm_lock_ui(
        client, callback_query,
        lock_title="قفل التوجيه",
        action_text=action_map.get(action, action),
        scope_text=scope_map.get(scope, scope),
        unlock_button_text="فتح التوجيه",
        unlock_callback=f"unlock_fw_direct_{user_id}",
        user_id=user_id
    )


# زر الفتح المباشر من الكولباك
@app.on_callback_query(filters.regex(r"^unlock_fw_direct_(\d+)$"))
async def unlock_forward_direct(client, callback_query):
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    chat_id = str(callback_query.message.chat.id)
    await remove_group_lock(chat_id, "tawgeh")
    await send_unlock_ui(client, callback_query, "التوجيه")
    await callback_query.answer(f"تم فتح التوجيه بنجاح {emojis.check()}")


# فتح التوجيه
@app.on_message(filters.regex(r"^(\/)?(فتح التوجيه)$") & filters.group, group=12124743147)
async def unlock_forward(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح التوجيه {emojis.envelope()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    if chat_id not in tawgeh:
        return await message.reply_text(
            f"<blockquote><b>{emojis.info()}   تـنـبـيـه</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح التوجيه {emojis.envelope()}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> التوجيه غير مقفول بالفعل {emojis.unlock()}"
        )

    await remove_group_lock(chat_id, "tawgeh")
    await message.reply_text(
        f"<blockquote><b>{emojis.unlock()}   تـم إلـغـاء الـقـفـل</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح التوجيه {emojis.envelope()}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> مسموح بالتوجيه الآن {emojis.check()}\n"
        f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}"
    )


# تنفيذ العقوبة عند إرسال توجيه
@app.on_message(filters.forwarded & filters.group, group=1277712474)
async def handle_forward_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in tawgeh:
        return

    # استثناء المالك والمطورين دائماً
    if message.from_user.id in (OWNER_ID, zombie_id):
        return
    try:
        if await is_main_developer(message.from_user.id) or await is_sub_developer(message.from_user.id):
            return
    except Exception:
        pass

    try:
        target_member = await client.get_chat_member(int(chat_id), message.from_user.id)
        if target_member.status == ChatMemberStatus.OWNER:
            return
    except Exception:
        pass

    try:
        punishment, scope = tawgeh[chat_id]
        if scope == "members":
            try:
                user_status = await client.get_chat_member(message.chat.id, message.from_user.id)
                if user_status and user_status.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
                    return
            except Exception:
                pass
            if any([
                await is_group_creator(message.chat.id, message.from_user.id),
                await is_group_admin(message.chat.id, message.from_user.id),
                await is_group_owner(message.chat.id, message.from_user.id),
            ]):
                return

        await message.delete()
        keyboard = await get_channel_button(client)
        if punishment == "mute":
            await add_muted_user(chat_id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم كتمك تلقائياً {emojis.mute()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال توجيه أثناء تفعيل القفل {emojis.envelope()}",
                reply_markup=keyboard
            )
        elif punishment == "restrict":
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم حذف رسالتك {emojis.delete()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال التوجيه ممنوع في المجموعة {emojis.envelope()}",
                reply_markup=keyboard
            )
        elif punishment == "ban":
            await client.ban_chat_member(message.chat.id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم طردك من المجموعة {emojis.ban()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال توجيه أثناء تفعيل القفل {emojis.envelope()}",
                reply_markup=keyboard
            )
    except Exception as e:
        print(f"Error handling forwarded violation: {e}")


# ################################################### التوجيه ############################################################
# ################################################### الملصقات ############################################################
# قفل الملصقات
@app.on_message(filters.regex(r"^(\/)?(قفل الملصقات)$") & filters.group, group=129797912474)
async def lock_stickers(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> قفل الملصقات {emojis.mask()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )
    if chat_id in sticker_lock:
        current_punishment, current_scope = sticker_lock[chat_id]
        action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
        scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
        return await send_already_locked_ui(
            client, message,
            lock_title="الملصقات",
            lock_icon=emojis.mask(),
            punishment_text=action_map.get(current_punishment, current_punishment),
            scope_text=scope_map.get(current_scope, current_scope),
            unlock_btn_text="فتح الملصقات",
            unlock_callback=f"unlock_st_direct_{user_id}",
            user_id=user_id,
        )

    await send_lock_menu_ui(
        client, message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـمـلـصـقـات ›",
        user_id=user_id,
        prefix="st"
    )


# اختيار نطاق العقوبة
@app.on_callback_query(filters.regex(r"^st_(mute|restrict|ban)_(\d+)$"))
async def choose_sticker_scope(client, callback_query):
    action, user_id = callback_query.data.split('_')[1:]
    user_id = int(user_id)
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    await send_scope_menu_ui(
        client, callback_query,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـمـلـصـقـات ›",
        action_text=action_map.get(action, action),
        confirm_prefix=f"confirm_st_{action}",
        back_callback=f"st_back_{user_id}",
        user_id=user_id
    )


# زر الرجوع لقائمة عقوبات الملصقات
@app.on_callback_query(filters.regex(r"^st_back_(\d+)$"))
async def back_sticker_lock(client, callback_query):
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    await send_lock_menu_ui(
        client, callback_query.message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـمـلـصـقـات ›",
        user_id=user_id,
        prefix="st"
    )


# تأكيد قفل الملصقات
@app.on_callback_query(filters.regex(r"^confirm_st_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def confirm_sticker_lock(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    user_id = int(callback_query.data.split('_')[4])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action, scope = callback_query.data.split('_')[2], callback_query.data.split('_')[3]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}

    await set_group_lock(chat_id, "sticker_lock", [action, scope])

    await send_confirm_lock_ui(
        client, callback_query,
        lock_title="قفل الملصقات",
        action_text=action_map.get(action, action),
        scope_text=scope_map.get(scope, scope),
        unlock_button_text="فتح الملصقات",
        unlock_callback=f"unlock_st_direct_{user_id}",
        user_id=user_id
    )


# زر الفتح المباشر من الكولباك
@app.on_callback_query(filters.regex(r"^unlock_st_direct_(\d+)$"))
async def unlock_sticker_direct(client, callback_query):
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    chat_id = str(callback_query.message.chat.id)
    await remove_group_lock(chat_id, "sticker_lock")
    await send_unlock_ui(client, callback_query, "الملصقات")
    await callback_query.answer(f"تم فتح الملصقات بنجاح {emojis.check()}")


# فتح الملصقات
@app.on_message(filters.regex(r"^(\/)?(فتح الملصقات)$") & filters.group, group=129797912475)
async def unlock_stickers(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الملصقات {emojis.mask()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    if chat_id not in sticker_lock:
        return await message.reply_text(
            f"<blockquote><b>{emojis.info()}   تـنـبـيـه</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الملصقات {emojis.mask()}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> الملصقات غير مقفولة بالفعل {emojis.unlock()}"
        )

    await remove_group_lock(chat_id, "sticker_lock")
    await message.reply_text(
        f"<blockquote><b>{emojis.unlock()}   تـم إلـغـاء الـقـفـل</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الملصقات {emojis.mask()}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> مسموح بإرسال الملصقات الآن {emojis.check()}\n"
        f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}"
    )


_source_title_cache = {}


async def get_channel_button(client) -> InlineKeyboardMarkup:
    ch_str = str(channel_source or "source_zero1").strip().replace("@", "")
    channel_url = ch_str if ch_str.startswith("http") else f"https://t.me/{ch_str}"
    ch_title = _source_title_cache.get(ch_str)
    if not ch_title:
        try:
            chat = await client.get_chat(ch_str)
            ch_title = chat.title
            _source_title_cache[ch_str] = ch_title
        except Exception:
            ch_title = "قناه الاشتراك" if not ch_str.startswith("http") else "قناة السورس"
    return InlineKeyboardMarkup([
        [buttons.smart_btn(ch_title, url=channel_url, style=ButtonStyle.PRIMARY)]
    ])


# تنفيذ العقوبة عند إرسال ملصق
@app.on_message(filters.sticker & filters.group, group=129797912476)
async def handle_sticker_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in sticker_lock:
        return

    # استثناء المالك والمطورين دائماً
    if message.from_user.id in (OWNER_ID, zombie_id):
        return
    try:
        if await is_main_developer(message.from_user.id) or await is_sub_developer(message.from_user.id):
            return
    except Exception:
        pass

    try:
        target_member = await client.get_chat_member(int(chat_id), message.from_user.id)
        if target_member.status == ChatMemberStatus.OWNER:
            return
    except Exception:
        pass

    try:
        punishment, scope = sticker_lock[chat_id]
        if scope == "members":
            try:
                user_status = await client.get_chat_member(message.chat.id, message.from_user.id)
                if user_status and user_status.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
                    return
            except Exception:
                pass
            if any([
                await is_group_creator(message.chat.id, message.from_user.id),
                await is_group_admin(message.chat.id, message.from_user.id),
                await is_group_owner(message.chat.id, message.from_user.id),
            ]):
                return

        await message.delete()
        keyboard = await get_channel_button(client)
        if punishment == "mute":
            await add_muted_user(chat_id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم كتمك تلقائياً {emojis.mute()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال ملصقات أثناء تفعيل القفل {emojis.mask()}",
                reply_markup=keyboard
            )
        elif punishment == "restrict":
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم حذف رسالتك {emojis.delete()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال الملصقات ممنوع في المجموعة {emojis.mask()}",
                reply_markup=keyboard
            )
        elif punishment == "ban":
            await client.ban_chat_member(message.chat.id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم طردك من المجموعة {emojis.ban()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال ملصقات أثناء تفعيل القفل {emojis.mask()}",
                reply_markup=keyboard
            )
    except Exception as e:
        print(f"Error handling sticker violation: {e}")

# ################################################### الصور ############################################################
# قفل الصور
@app.on_message(filters.regex(r"^(\/)?(قفل الصور)$") & filters.group, group=1211472)
async def lock_photos(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> قفل الصور {emojis.photo()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )
    if chat_id in photo_lock:
        current_punishment, current_scope = photo_lock[chat_id]
        action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
        scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
        return await send_already_locked_ui(
            client, message,
            lock_title="الصور",
            lock_icon=emojis.photo(),
            punishment_text=action_map.get(current_punishment, current_punishment),
            scope_text=scope_map.get(current_scope, current_scope),
            unlock_btn_text="فتح الصور",
            unlock_callback=f"unlock_ph_direct_{user_id}",
            user_id=user_id,
        )

    await send_lock_menu_ui(
        client, message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـصـور ›",
        user_id=user_id,
        prefix="ph"
    )


# اختيار نطاق العقوبة
@app.on_callback_query(filters.regex(r"^ph_(mute|restrict|ban)_(\d+)$"))
async def choose_photo_scope(client, callback_query):
    chat_id = callback_query.message.chat.id
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action = callback_query.data.split('_')[1]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}

    await send_scope_menu_ui(
        client, callback_query,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـصـور ›",
        action_text=action_map.get(action, action),
        confirm_prefix=f"confirm_ph_{action}",
        back_callback=f"ph_back_{user_id}",
        user_id=user_id
    )


# زر الرجوع لقائمة عقوبات الصور
@app.on_callback_query(filters.regex(r"^ph_back_(\d+)$"))
async def back_photo_lock(client, callback_query):
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    await send_lock_menu_ui(
        client, callback_query.message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـصـور ›",
        user_id=user_id,
        prefix="ph"
    )


# تأكيد قفل الصور
@app.on_callback_query(filters.regex(r"^confirm_ph_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def confirm_photo_lock(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    user_id = int(callback_query.data.split('_')[4])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action, scope = callback_query.data.split('_')[2], callback_query.data.split('_')[3]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}

    await set_group_lock(chat_id, "photo_lock", [action, scope])

    await send_confirm_lock_ui(
        client, callback_query,
        lock_title="قفل الصور",
        action_text=action_map.get(action, action),
        scope_text=scope_map.get(scope, scope),
        unlock_button_text="فتح الصور",
        unlock_callback=f"unlock_ph_direct_{user_id}",
        user_id=user_id
    )


# زر الفتح المباشر من الكولباك
@app.on_callback_query(filters.regex(r"^unlock_ph_direct_(\d+)$"))
async def unlock_photo_direct(client, callback_query):
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    chat_id = str(callback_query.message.chat.id)
    await remove_group_lock(chat_id, "photo_lock")
    await send_unlock_ui(client, callback_query, "الصور")
    await callback_query.answer(f"تم فتح الصور بنجاح {emojis.check()}")


# فتح الصور
@app.on_message(filters.regex(r"^(\/)?(فتح الصور)$") & filters.group, group=1212474777)
async def unlock_photos(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الصور {emojis.photo()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    if chat_id not in photo_lock:
        return await message.reply_text(
            f"<blockquote><b>{emojis.info()}   تـنـبـيـه</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الصور {emojis.photo()}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> الصور غير مقفولة بالفعل {emojis.unlock()}"
        )

    await remove_group_lock(chat_id, "photo_lock")
    await message.reply_text(
        f"<blockquote><b>{emojis.unlock()}   تـم إلـغـاء الـقـفـل</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الصور {emojis.photo()}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> مسموح بإرسال الصور الآن {emojis.check()}\n"
        f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}"
    )


# تنفيذ العقوبة عند إرسال صورة
@app.on_message(filters.photo & filters.group, group=121452474)
async def handle_photo_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in photo_lock:
        return

    # استثناء المالك والمطورين دائماً
    if message.from_user.id in (OWNER_ID, zombie_id):
        return
    try:
        if await is_main_developer(message.from_user.id) or await is_sub_developer(message.from_user.id):
            return
    except Exception:
        pass

    try:
        target_member = await client.get_chat_member(int(chat_id), message.from_user.id)
        if target_member.status == ChatMemberStatus.OWNER:
            return
    except Exception:
        pass

    try:
        punishment, scope = photo_lock[chat_id]
        if scope == "members":
            try:
                user_status = await client.get_chat_member(message.chat.id, message.from_user.id)
                if user_status and user_status.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
                    return
            except Exception:
                pass
            if any([
                await is_group_creator(message.chat.id, message.from_user.id),
                await is_group_admin(message.chat.id, message.from_user.id),
                await is_group_owner(message.chat.id, message.from_user.id),
            ]):
                return

        await message.delete()
        keyboard = await get_channel_button(client)
        if punishment == "mute":
            await add_muted_user(chat_id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم كتمك تلقائياً {emojis.mute()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال صور أثناء تفعيل القفل {emojis.photo()}",
                reply_markup=keyboard
            )
        elif punishment == "restrict":
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم حذف رسالتك {emojis.delete()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال الصور ممنوع في المجموعة {emojis.photo()}",
                reply_markup=keyboard
            )
        elif punishment == "ban":
            await client.ban_chat_member(message.chat.id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم طردك من المجموعة {emojis.ban()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال صور أثناء تفعيل القفل {emojis.photo()}",
                reply_markup=keyboard
            )
    except Exception as e:
        print(f"Error handling photo violation: {e}")



# ################################################### الانجليزي ############################################################
def is_english_only(text):
    return bool(re.fullmatch(r"[A-Za-z\s,!?@#$%^&]+", text.strip()))

# قفل الانجليزي
@app.on_message(filters.regex(r"^(\/)?(قفل الانجليزي)$") & filters.group, group=1000181)
async def lock_english(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> قفل الانجليزي {emojis.globe()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    if chat_id in english_lock:
        current_punishment, current_scope = english_lock[chat_id]
        action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
        scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
        return await send_already_locked_ui(
            client, message,
            lock_title="الانجليزي",
            lock_icon=emojis.globe(),
            punishment_text=action_map.get(current_punishment, current_punishment),
            scope_text=scope_map.get(current_scope, current_scope),
            unlock_btn_text="فتح الانجليزي",
            unlock_callback=f"unlock_en_direct_{user_id}",
            user_id=user_id,
        )

    await send_lock_menu_ui(
        client, message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الانجليزي ›",
        user_id=user_id,
        prefix="en"
    )


# اختيار نطاق عقوبة الانجليزي
@app.on_callback_query(filters.regex(r"^en_(mute|restrict|ban)_(\d+)$"))
async def choose_english_scope(client, callback_query):
    action, user_id = callback_query.data.split('_')[1:]
    user_id = int(user_id)
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    await send_scope_menu_ui(
        client, callback_query,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الانجليزي ›",
        action_text=action_map.get(action, action),
        confirm_prefix=f"confirm_en_{action}",
        back_callback=f"en_back_{user_id}",
        user_id=user_id
    )


# زر الرجوع لقائمة عقوبات الانجليزي
@app.on_callback_query(filters.regex(r"^en_back_(\d+)$"))
async def back_to_english_punishment(client, callback_query):
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    await send_lock_menu_ui(
        client, callback_query.message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الانجليزي ›",
        user_id=user_id,
        prefix="en"
    )


# تأكيد قفل الانجليزي
@app.on_callback_query(filters.regex(r"^confirm_en_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def confirm_english_lock(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    user_id = int(callback_query.data.split('_')[4])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action, scope = callback_query.data.split('_')[2], callback_query.data.split('_')[3]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}

    await set_group_lock(chat_id, "english_lock", [action, scope])

    await send_confirm_lock_ui(
        client, callback_query,
        lock_title="قفل الانجليزي",
        action_text=action_map.get(action, action),
        scope_text=scope_map.get(scope, scope),
        unlock_button_text="فتح الانجليزي",
        unlock_callback=f"unlock_en_direct_{user_id}",
        user_id=user_id
    )


# زر الفتح المباشر من الكولباك
@app.on_callback_query(filters.regex(r"^unlock_en_direct_(\d+)$"))
async def unlock_english_direct(client, callback_query):
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    chat_id = str(callback_query.message.chat.id)
    await remove_group_lock(chat_id, "english_lock")
    await send_unlock_ui(client, callback_query, "الانجليزي")
    await callback_query.answer(f"تم فتح الانجليزي بنجاح {emojis.check()}")


# فتح الانجليزي
@app.on_message(filters.regex(r"^(\/)?(فتح الانجليزي)$") & filters.group, group=100802)
async def unlock_english(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الانجليزي {emojis.globe()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    if chat_id not in english_lock:
        return await message.reply_text(
            f"<blockquote><b>{emojis.info()}   تـنـبـيـه</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الانجليزي {emojis.globe()}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> الانجليزي غير مقفول بالفعل {emojis.unlock()}"
        )

    await remove_group_lock(chat_id, "english_lock")
    await message.reply_text(
        f"<blockquote><b>{emojis.unlock()}   تـم إلـغـاء الـقـفـل</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الانجليزي {emojis.globe()}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> مسموح بإرسال الانجليزي الآن {emojis.check()}\n"
        f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}"
    )


# تنفيذ العقوبة عند إرسال الانجليزي
@app.on_message(filters.text & filters.group, group=100013)
async def handle_english_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in english_lock or not is_english_only(message.text):
        return

    # استثناء المالك والمطورين دائماً
    if message.from_user.id in (OWNER_ID, zombie_id):
        return
    try:
        if await is_main_developer(message.from_user.id) or await is_sub_developer(message.from_user.id):
            return
    except Exception:
        pass

    try:
        target_member = await client.get_chat_member(int(chat_id), message.from_user.id)
        if target_member.status == ChatMemberStatus.OWNER:
            return
    except Exception:
        pass

    try:
        punishment, scope = english_lock[chat_id]
        if scope == "members":
            try:
                user_status = await client.get_chat_member(message.chat.id, message.from_user.id)
                if user_status and user_status.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
                    return
            except Exception:
                pass
            if any([
                await is_group_creator(message.chat.id, message.from_user.id),
                await is_group_admin(message.chat.id, message.from_user.id),
                await is_group_owner(message.chat.id, message.from_user.id),
            ]):
                return

        await message.delete()
        keyboard = await get_channel_button(client)
        if punishment == "mute":
            await add_muted_user(chat_id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم كتمك تلقائياً {emojis.mute()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال رسائل بالإنجليزية أثناء تفعيل القفل {emojis.globe()}",
                reply_markup=keyboard
            )
        elif punishment == "restrict":
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم حذف رسالتك {emojis.delete()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال الإنجليزية ممنوع في المجموعة {emojis.globe()}",
                reply_markup=keyboard
            )
        elif punishment == "ban":
            await client.ban_chat_member(message.chat.id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم طردك من المجموعة {emojis.ban()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال رسائل بالإنجليزية أثناء تفعيل القفل {emojis.globe()}",
                reply_markup=keyboard
            )
    except Exception as e:
        print(f"Error handling english violation: {e}")

# ################################################### التعديل ############################################################
# قفل التعديل
@app.on_message(filters.regex(r"^(\/)?(قفل التعديل)$") & filters.group, group=3100191)
async def lock_edit(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> قفل التعديل {emojis.lock()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل {emojis.shield()}"
        )
    if chat_id in edit_lock:
        current_punishment, current_scope = edit_lock[chat_id]
        action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
        scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
        return await send_already_locked_ui(
            client, message,
            lock_title="التعديل",
            lock_icon=emojis.lock(),
            punishment_text=action_map.get(current_punishment, current_punishment),
            scope_text=scope_map.get(current_scope, current_scope),
            unlock_btn_text="فتح التعديل",
            unlock_callback=f"unlock_edit_direct_{user_id}",
            user_id=user_id,
        )
    await send_lock_menu_ui(
        client, message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـتـعـديـل ›",
        user_id=user_id,
        prefix="edt"
    )

@app.on_callback_query(filters.regex(r"^edt_(mute|restrict|ban)_(\d+)$"))
async def choose_edit_scope(client, callback_query):
    parts = callback_query.data.split('_')
    action = parts[1]
    user_id = int(parts[2])
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    await send_scope_menu_ui(
        client, callback_query,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـتـعـديـل ›",
        action_text=action_map.get(action, action),
        confirm_prefix=f"confirm_edt_{action}",
        back_callback=f"edt_back_{user_id}",
        user_id=user_id
    )

@app.on_callback_query(filters.regex(r"^edt_back_(\d+)$"))
async def back_to_edit_punishment(client, callback_query):
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
    await send_lock_menu_ui(
        client, callback_query.message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـتـعـديـل ›",
        user_id=user_id,
        prefix="edt"
    )

@app.on_callback_query(filters.regex(r"^confirm_edt_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def confirm_edit_lock(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    parts = callback_query.data.split('_')
    action, scope, user_id = parts[2], parts[3], int(parts[4])
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
    await set_group_lock(chat_id, "edit_lock", [action, scope])
    await send_confirm_lock_ui(
        client, callback_query,
        lock_title="قفل التعديل",
        action_text=action_map.get(action, action),
        scope_text=scope_map.get(scope, scope),
        unlock_button_text="فتح التعديل",
        unlock_callback=f"unlock_edit_direct_{user_id}",
        user_id=user_id
    )

@app.on_callback_query(filters.regex(r"^unlock_edit_direct_(\d+)$"))
async def unlock_edit_direct(client, callback_query):
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
    chat_id = str(callback_query.message.chat.id)
    await remove_group_lock(chat_id, "edit_lock")
    await send_unlock_ui(client, callback_query, "التعديل")
    await callback_query.answer(f"تم فتح التعديل بنجاح {emojis.check()}")

@app.on_message(filters.regex(r"^(\/)?(فتح التعديل)$") & filters.group, group=3100192)
async def unlock_edit(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح التعديل {emojis.unlock()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل {emojis.shield()}"
        )
    if chat_id not in edit_lock:
        return await message.reply_text(
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح التعديل {emojis.unlock()}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> قفل التعديل غير مفعل أصلاً {emojis.unlock()}"
        )
    await remove_group_lock(chat_id, "edit_lock")
    await message.reply_text(
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح التعديل {emojis.unlock()}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> مسموح بتعديل الرسائل الآن {emojis.check()}"
    )

# تنفيذ العقوبة عند تعديل رسالة
@app.on_edited_message(filters.text & filters.group, group=3100193)
async def handle_edit_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in edit_lock:
        return
    if message.from_user.id in (OWNER_ID, zombie_id):
        return
    try:
        if await is_main_developer(message.from_user.id) or await is_sub_developer(message.from_user.id):
            return
    except Exception:
        pass
    try:
        target_member = await client.get_chat_member(int(chat_id), message.from_user.id)
        if target_member.status == ChatMemberStatus.OWNER:
            return
    except Exception:
        pass
    try:
        punishment, scope = edit_lock[chat_id]
        if scope == "members":
            try:
                user_status = await client.get_chat_member(message.chat.id, message.from_user.id)
                if user_status and user_status.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
                    return
            except Exception:
                pass
            if any([
                await is_group_creator(message.chat.id, message.from_user.id),
                await is_group_admin(message.chat.id, message.from_user.id),
                await is_group_owner(message.chat.id, message.from_user.id),
            ]):
                return
        await message.delete()
        keyboard = await get_channel_button(client)
        if punishment == "mute":
            await add_muted_user(chat_id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم كتمك تلقائياً {emojis.mute()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> تعديل الرسائل ممنوع في هذه المجموعة {emojis.lock()}",
                reply_markup=keyboard
            )
        elif punishment == "restrict":
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم حذف رسالتك المعدّلة {emojis.delete()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> تعديل الرسائل ممنوع في هذه المجموعة {emojis.lock()}",
                reply_markup=keyboard
            )
        elif punishment == "ban":
            await client.ban_chat_member(message.chat.id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم طردك من المجموعة {emojis.ban()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> تعديل الرسائل ممنوع في هذه المجموعة {emojis.lock()}",
                reply_markup=keyboard
            )
    except Exception as e:
        print(f"Error handling edit violation: {e}")

# ################################################### الأرقام ############################################################
# قفل الأرقام
def has_numbers(text: str) -> bool:
    """يكشف وجود أرقام عربية أو إنجليزية أو هندية في النص"""
    import re as _re
    return bool(_re.search(r'[\d٠-٩]', text))

@app.on_message(filters.regex(r"^(\/)?(قفل الارقام|قفل الأرقام)$") & filters.group, group=3200191)
async def lock_numbers(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> قفل الأرقام {emojis.lock()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل {emojis.shield()}"
        )
    if chat_id in numbers_lock:
        current_punishment, current_scope = numbers_lock[chat_id]
        action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
        scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
        return await send_already_locked_ui(
            client, message,
            lock_title="الأرقام",
            lock_icon=emojis.lock(),
            punishment_text=action_map.get(current_punishment, current_punishment),
            scope_text=scope_map.get(current_scope, current_scope),
            unlock_btn_text="فتح الأرقام",
            unlock_callback=f"unlock_num_direct_{user_id}",
            user_id=user_id,
        )
    await send_lock_menu_ui(
        client, message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الأرقـام ›",
        user_id=user_id,
        prefix="num"
    )

@app.on_callback_query(filters.regex(r"^num_(mute|restrict|ban)_(\d+)$"))
async def choose_numbers_scope(client, callback_query):
    parts = callback_query.data.split('_')
    action = parts[1]
    user_id = int(parts[2])
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    await send_scope_menu_ui(
        client, callback_query,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الأرقـام ›",
        action_text=action_map.get(action, action),
        confirm_prefix=f"confirm_num_{action}",
        back_callback=f"num_back_{user_id}",
        user_id=user_id
    )

@app.on_callback_query(filters.regex(r"^num_back_(\d+)$"))
async def back_to_numbers_punishment(client, callback_query):
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
    await send_lock_menu_ui(
        client, callback_query.message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الأرقـام ›",
        user_id=user_id,
        prefix="num"
    )

@app.on_callback_query(filters.regex(r"^confirm_num_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def confirm_numbers_lock(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    parts = callback_query.data.split('_')
    action, scope, user_id = parts[2], parts[3], int(parts[4])
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
    await set_group_lock(chat_id, "numbers_lock", [action, scope])
    await send_confirm_lock_ui(
        client, callback_query,
        lock_title="قفل الأرقام",
        action_text=action_map.get(action, action),
        scope_text=scope_map.get(scope, scope),
        unlock_button_text="فتح الأرقام",
        unlock_callback=f"unlock_num_direct_{user_id}",
        user_id=user_id
    )

@app.on_callback_query(filters.regex(r"^unlock_num_direct_(\d+)$"))
async def unlock_numbers_direct(client, callback_query):
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
    chat_id = str(callback_query.message.chat.id)
    await remove_group_lock(chat_id, "numbers_lock")
    await send_unlock_ui(client, callback_query, "الأرقام")
    await callback_query.answer(f"تم فتح الأرقام بنجاح {emojis.check()}")

@app.on_message(filters.regex(r"^(\/)?(فتح الارقام|فتح الأرقام)$") & filters.group, group=3200192)
async def unlock_numbers(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الأرقام {emojis.unlock()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل {emojis.shield()}"
        )
    if chat_id not in numbers_lock:
        return await message.reply_text(
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الأرقام {emojis.unlock()}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> قفل الأرقام غير مفعل أصلاً {emojis.unlock()}"
        )
    await remove_group_lock(chat_id, "numbers_lock")
    await message.reply_text(
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الأرقام {emojis.unlock()}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> مسموح بإرسال الأرقام الآن {emojis.check()}"
    )

# تنفيذ العقوبة عند إرسال أرقام
@app.on_message(filters.text & filters.group, group=3200193)
async def handle_numbers_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in numbers_lock or not has_numbers(message.text or ""):
        return
    if message.from_user.id in (OWNER_ID, zombie_id):
        return
    try:
        if await is_main_developer(message.from_user.id) or await is_sub_developer(message.from_user.id):
            return
    except Exception:
        pass
    try:
        target_member = await client.get_chat_member(int(chat_id), message.from_user.id)
        if target_member.status == ChatMemberStatus.OWNER:
            return
    except Exception:
        pass
    try:
        punishment, scope = numbers_lock[chat_id]
        if scope == "members":
            try:
                user_status = await client.get_chat_member(message.chat.id, message.from_user.id)
                if user_status and user_status.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
                    return
            except Exception:
                pass
            if any([
                await is_group_creator(message.chat.id, message.from_user.id),
                await is_group_admin(message.chat.id, message.from_user.id),
                await is_group_owner(message.chat.id, message.from_user.id),
            ]):
                return
        await message.delete()
        keyboard = await get_channel_button(client)
        if punishment == "mute":
            await add_muted_user(chat_id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم كتمك تلقائياً {emojis.mute()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال أرقام أثناء تفعيل قفل الأرقام {emojis.lock()}",
                reply_markup=keyboard
            )
        elif punishment == "restrict":
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم حذف رسالتك {emojis.delete()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال الأرقام ممنوع في هذه المجموعة {emojis.lock()}",
                reply_markup=keyboard
            )
        elif punishment == "ban":
            await client.ban_chat_member(message.chat.id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم طردك من المجموعة {emojis.ban()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال أرقام أثناء تفعيل قفل الأرقام {emojis.lock()}",
                reply_markup=keyboard
            )
    except Exception as e:
        print(f"Error handling numbers violation: {e}")

# ################################################### التكرار (Flood) ############################################################
# تتبع الرسائل المتكررة في الذاكرة (chat_id -> {user_id -> [timestamps]})
import time as _time
_flood_cache: dict = {}
FLOOD_MSG_LIMIT = 5   # عدد الرسائل
FLOOD_TIME_WINDOW = 5  # خلال كم ثانية

def _check_flood(chat_id: str, user_id: int) -> bool:
    """يُرجع True إذا تجاوز المستخدم الحد في النافذة الزمنية"""
    now = _time.time()
    key = (chat_id, user_id)
    times = _flood_cache.get(key, [])
    times = [t for t in times if now - t < FLOOD_TIME_WINDOW]
    times.append(now)
    _flood_cache[key] = times
    return len(times) >= FLOOD_MSG_LIMIT

@app.on_message(filters.regex(r"^(\/)?(قفل التكرار|قفل الفلود)$") & filters.group, group=3300191)
async def lock_flood(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> قفل التكرار {emojis.lock()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل {emojis.shield()}"
        )
    if chat_id in flood_lock:
        current_punishment, current_scope = flood_lock[chat_id]
        action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
        scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
        return await send_already_locked_ui(
            client, message,
            lock_title="التكرار",
            lock_icon=emojis.lock(),
            punishment_text=action_map.get(current_punishment, current_punishment),
            scope_text=scope_map.get(current_scope, current_scope),
            unlock_btn_text="فتح التكرار",
            unlock_callback=f"unlock_fld_direct_{user_id}",
            user_id=user_id,
        )
    await send_lock_menu_ui(
        client, message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـتـكـرار ›",
        user_id=user_id,
        prefix="fld"
    )

@app.on_callback_query(filters.regex(r"^fld_(mute|restrict|ban)_(\d+)$"))
async def choose_flood_scope(client, callback_query):
    parts = callback_query.data.split('_')
    action = parts[1]
    user_id = int(parts[2])
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    await send_scope_menu_ui(
        client, callback_query,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـتـكـرار ›",
        action_text=action_map.get(action, action),
        confirm_prefix=f"confirm_fld_{action}",
        back_callback=f"fld_back_{user_id}",
        user_id=user_id
    )

@app.on_callback_query(filters.regex(r"^fld_back_(\d+)$"))
async def back_to_flood_punishment(client, callback_query):
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
    await send_lock_menu_ui(
        client, callback_query.message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـتـكـرار ›",
        user_id=user_id,
        prefix="fld"
    )

@app.on_callback_query(filters.regex(r"^confirm_fld_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def confirm_flood_lock(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    parts = callback_query.data.split('_')
    action, scope, user_id = parts[2], parts[3], int(parts[4])
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
    await set_group_lock(chat_id, "flood_lock", [action, scope])
    await send_confirm_lock_ui(
        client, callback_query,
        lock_title="قفل التكرار",
        action_text=action_map.get(action, action),
        scope_text=scope_map.get(scope, scope),
        unlock_button_text="فتح التكرار",
        unlock_callback=f"unlock_fld_direct_{user_id}",
        user_id=user_id
    )

@app.on_callback_query(filters.regex(r"^unlock_fld_direct_(\d+)$"))
async def unlock_flood_direct(client, callback_query):
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
    chat_id = str(callback_query.message.chat.id)
    await remove_group_lock(chat_id, "flood_lock")
    await send_unlock_ui(client, callback_query, "التكرار")
    await callback_query.answer(f"تم فتح التكرار بنجاح {emojis.check()}")

@app.on_message(filters.regex(r"^(\/)?(فتح التكرار|فتح الفلود)$") & filters.group, group=3300192)
async def unlock_flood(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح التكرار {emojis.unlock()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل {emojis.shield()}"
        )
    if chat_id not in flood_lock:
        return await message.reply_text(
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح التكرار {emojis.unlock()}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> قفل التكرار غير مفعل أصلاً {emojis.unlock()}"
        )
    await remove_group_lock(chat_id, "flood_lock")
    await message.reply_text(
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح التكرار {emojis.unlock()}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> لا يوجد حد للرسائل الآن {emojis.check()}"
    )

# تنفيذ العقوبة عند تجاوز حد التكرار (Flood)
@app.on_message(filters.group & ~filters.service, group=3300193)
async def handle_flood_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in flood_lock:
        return
    if message.from_user.id in (OWNER_ID, zombie_id):
        return
    try:
        if await is_main_developer(message.from_user.id) or await is_sub_developer(message.from_user.id):
            return
    except Exception:
        pass
    try:
        target_member = await client.get_chat_member(int(chat_id), message.from_user.id)
        if target_member.status == ChatMemberStatus.OWNER:
            return
    except Exception:
        pass
    if not _check_flood(chat_id, message.from_user.id):
        return
    try:
        punishment, scope = flood_lock[chat_id]
        if scope == "members":
            try:
                user_status = await client.get_chat_member(message.chat.id, message.from_user.id)
                if user_status and user_status.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
                    return
            except Exception:
                pass
            if any([
                await is_group_creator(message.chat.id, message.from_user.id),
                await is_group_admin(message.chat.id, message.from_user.id),
                await is_group_owner(message.chat.id, message.from_user.id),
            ]):
                return
        await message.delete()
        # مسح سجل الـ flood لهذا المستخدم بعد تطبيق العقوبة
        _flood_cache.pop((chat_id, message.from_user.id), None)
        keyboard = await get_channel_button(client)
        if punishment == "mute":
            await add_muted_user(chat_id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم كتمك تلقائياً {emojis.mute()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> تجاوزت حد الرسائل ({FLOOD_MSG_LIMIT} رسائل/{FLOOD_TIME_WINDOW}ث) {emojis.boom()}",
                reply_markup=keyboard
            )
        elif punishment == "restrict":
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم حذف رسالتك {emojis.delete()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> تجاوزت حد الرسائل ({FLOOD_MSG_LIMIT} رسائل/{FLOOD_TIME_WINDOW}ث) {emojis.boom()}",
                reply_markup=keyboard
            )
        elif punishment == "ban":
            await client.ban_chat_member(message.chat.id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم طردك من المجموعة {emojis.ban()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> تجاوزت حد الرسائل ({FLOOD_MSG_LIMIT} رسائل/{FLOOD_TIME_WINDOW}ث) {emojis.boom()}",
                reply_markup=keyboard
            )
    except Exception as e:
        print(f"Error handling flood violation: {e}")

# ################################################### الايموجي ############################################################
# دوال كشف الإيموجي
import unicodedata as _unicodedata
import re as _emoji_re

def _has_standard_emoji(text: str) -> bool:
    """يكشف وجود إيموجي Unicode عادي في النص (لا يشمل Custom Emoji)"""
    for char in text:
        cp = ord(char)
        # نطاقات الإيموجي الرسمية حسب Unicode
        if (
            0x1F600 <= cp <= 0x1F64F or  # Emoticons
            0x1F300 <= cp <= 0x1F5FF or  # Misc Symbols
            0x1F680 <= cp <= 0x1F6FF or  # Transport
            0x1F700 <= cp <= 0x1F77F or  # Alchemical
            0x1F780 <= cp <= 0x1F7FF or  # Geometric Extended
            0x1F800 <= cp <= 0x1F8FF or  # Supp Arrows
            0x1F900 <= cp <= 0x1F9FF or  # Supplemental
            0x1FA00 <= cp <= 0x1FA6F or  # Chess
            0x1FA70 <= cp <= 0x1FAFF or  # Symbols Extended-A
            0x2600  <= cp <= 0x26FF  or  # Misc Symbols
            0x2700  <= cp <= 0x27BF  or  # Dingbats
            0x231A  <= cp <= 0x231B  or  # Watch
            0x23E9  <= cp <= 0x23F3  or
            0x23F8  <= cp <= 0x23FA  or
            0x25AA  <= cp <= 0x25AB  or
            0x25B6  == cp or 0x25C0  == cp or
            0x25FB  <= cp <= 0x25FE  or
            0x2614  <= cp <= 0x2615  or
            0x2648  <= cp <= 0x2653  or
            cp in (0x267F, 0x2693, 0x26A1, 0x26AA, 0x26AB, 0x26BD, 0x26BE,
                   0x26C4, 0x26C5, 0x26CE, 0x26D4, 0x26EA, 0x26F2, 0x26F3,
                   0x26F5, 0x26FA, 0x26FD, 0x2702, 0x2705, 0x270A, 0x270B,
                   0x2728, 0x274C, 0x274E, 0x2753, 0x2757, 0x2764, 0x27A1)
        ):
            return True
    return False

def _has_custom_emoji(message) -> bool:
    """يكشف وجود Custom Emoji (الإيموجي المميز المتحرك) في رسالة تيليجرام"""
    if not message.entities:
        return False
    from pyrogram.enums import MessageEntityType
    return any(
        e.type == MessageEntityType.CUSTOM_EMOJI
        for e in message.entities
    )

# قفل الايموجي
@app.on_message(filters.regex(r"^(\/)?(قفل الايموجي)$") & filters.group, group=3400191)
async def lock_emoji(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> قفل الايموجي 😶\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل {emojis.shield()}"
        )
    if chat_id in emoji_lock:
        cur_p, cur_s = emoji_lock[chat_id]
        action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
        scope_map  = {"all": f"الجميع {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
        return await send_already_locked_ui(
            client, message,
            lock_title="الايموجي",
            lock_icon="😶",
            punishment_text=action_map.get(cur_p, cur_p),
            scope_text=scope_map.get(cur_s, cur_s),
            unlock_btn_text="فتح الايموجي",
            unlock_callback=f"unlock_emj_direct_{user_id}",
            user_id=user_id,
        )
    await send_lock_menu_ui(
        client, message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الايـمـوجـي ›",
        user_id=user_id,
        prefix="emj"
    )

@app.on_callback_query(filters.regex(r"^emj_(mute|restrict|ban)_(\d+)$"))
async def choose_emoji_scope(client, callback_query):
    parts = callback_query.data.split('_')
    action, user_id = parts[1], int(parts[2])
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    await send_scope_menu_ui(
        client, callback_query,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الايـمـوجـي ›",
        action_text=action_map.get(action, action),
        confirm_prefix=f"confirm_emj_{action}",
        back_callback=f"emj_back_{user_id}",
        user_id=user_id
    )

@app.on_callback_query(filters.regex(r"^emj_back_(\d+)$"))
async def back_emoji_punishment(client, callback_query):
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
    await send_lock_menu_ui(
        client, callback_query.message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الايـمـوجـي ›",
        user_id=user_id,
        prefix="emj"
    )

@app.on_callback_query(filters.regex(r"^confirm_emj_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def confirm_emoji_lock(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    parts = callback_query.data.split('_')
    action, scope, user_id = parts[2], parts[3], int(parts[4])
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    scope_map  = {"all": f"الجميع {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
    await set_group_lock(chat_id, "emoji_lock", [action, scope])
    await send_confirm_lock_ui(
        client, callback_query,
        lock_title="قفل الايموجي",
        action_text=action_map.get(action, action),
        scope_text=scope_map.get(scope, scope),
        unlock_button_text="فتح الايموجي",
        unlock_callback=f"unlock_emj_direct_{user_id}",
        user_id=user_id
    )

@app.on_callback_query(filters.regex(r"^unlock_emj_direct_(\d+)$"))
async def unlock_emoji_direct(client, callback_query):
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
    chat_id = str(callback_query.message.chat.id)
    await remove_group_lock(chat_id, "emoji_lock")
    await send_unlock_ui(client, callback_query, "الايموجي")
    await callback_query.answer(f"تم فتح الايموجي {emojis.check()}")

@app.on_message(filters.regex(r"^(\/)?(فتح الايموجي)$") & filters.group, group=3400192)
async def unlock_emoji(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الايموجي {emojis.unlock()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل {emojis.shield()}"
        )
    if chat_id not in emoji_lock:
        return await message.reply_text(
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الايموجي {emojis.unlock()}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> قفل الايموجي غير مفعل أصلاً {emojis.unlock()}"
        )
    await remove_group_lock(chat_id, "emoji_lock")
    await message.reply_text(
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الايموجي {emojis.unlock()}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> مسموح بالإيموجي العادي الآن {emojis.check()}"
    )

# تنفيذ عقوبة الايموجي العادي
@app.on_message(filters.text & filters.group, group=3400193)
async def handle_emoji_violation(client, message):
    """يتعامل فقط مع الإيموجي العادي Unicode ولا يمس Custom Emoji"""
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in emoji_lock:
        return
    # الكشف عن إيموجي عادي فقط في النص
    if not _has_standard_emoji(message.text or ""):
        return
    if message.from_user.id in (OWNER_ID, zombie_id):
        return
    try:
        if await is_main_developer(message.from_user.id) or await is_sub_developer(message.from_user.id):
            return
    except Exception:
        pass
    try:
        tm = await client.get_chat_member(int(chat_id), message.from_user.id)
        if tm.status == ChatMemberStatus.OWNER:
            return
    except Exception:
        pass
    try:
        punishment, scope = emoji_lock[chat_id]
        if scope == "members":
            try:
                us = await client.get_chat_member(message.chat.id, message.from_user.id)
                if us and us.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
                    return
            except Exception:
                pass
            if any([
                await is_group_creator(message.chat.id, message.from_user.id),
                await is_group_admin(message.chat.id, message.from_user.id),
                await is_group_owner(message.chat.id, message.from_user.id),
            ]):
                return
        await message.delete()
        keyboard = await get_channel_button(client)
        if punishment == "mute":
            await add_muted_user(chat_id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم كتمك تلقائياً {emojis.mute()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال إيموجي عادي أثناء تفعيل القفل 😶",
                reply_markup=keyboard
            )
        elif punishment == "restrict":
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم حذف رسالتك {emojis.delete()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> الإيموجي العادي ممنوع في هذه المجموعة 😶",
                reply_markup=keyboard
            )
        elif punishment == "ban":
            await client.ban_chat_member(message.chat.id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم طردك من المجموعة {emojis.ban()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال إيموجي عادي أثناء تفعيل القفل 😶",
                reply_markup=keyboard
            )
    except Exception as e:
        print(f"Error handling emoji violation: {e}")

# ################################################### الايموجي المميز ############################################################
# قفل الايموجي المميز (Custom Emoji فقط - لا يمس العادي)
@app.on_message(filters.regex(r"^(\/)?(قفل الايموجي المميز|قفل المميز)$") & filters.group, group=3500191)
async def lock_custom_emoji(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> قفل الايموجي المميز ✨\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل {emojis.shield()}"
        )
    if chat_id in custom_emoji_lock:
        cur_p, cur_s = custom_emoji_lock[chat_id]
        action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
        scope_map  = {"all": f"الجميع {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
        return await send_already_locked_ui(
            client, message,
            lock_title="الايموجي المميز",
            lock_icon="✨",
            punishment_text=action_map.get(cur_p, cur_p),
            scope_text=scope_map.get(cur_s, cur_s),
            unlock_btn_text="فتح الايموجي المميز",
            unlock_callback=f"unlock_cemj_direct_{user_id}",
            user_id=user_id,
        )
    await send_lock_menu_ui(
        client, message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الايـمـوجـي الـمـمـيـز ›",
        user_id=user_id,
        prefix="cemj"
    )

@app.on_callback_query(filters.regex(r"^cemj_(mute|restrict|ban)_(\d+)$"))
async def choose_custom_emoji_scope(client, callback_query):
    parts = callback_query.data.split('_')
    action, user_id = parts[1], int(parts[2])
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    await send_scope_menu_ui(
        client, callback_query,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الايـمـوجـي الـمـمـيـز ›",
        action_text=action_map.get(action, action),
        confirm_prefix=f"confirm_cemj_{action}",
        back_callback=f"cemj_back_{user_id}",
        user_id=user_id
    )

@app.on_callback_query(filters.regex(r"^cemj_back_(\d+)$"))
async def back_custom_emoji_punishment(client, callback_query):
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
    await send_lock_menu_ui(
        client, callback_query.message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الايـمـوجـي الـمـمـيـز ›",
        user_id=user_id,
        prefix="cemj"
    )

@app.on_callback_query(filters.regex(r"^confirm_cemj_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def confirm_custom_emoji_lock(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    parts = callback_query.data.split('_')
    action, scope, user_id = parts[2], parts[3], int(parts[4])
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    scope_map  = {"all": f"الجميع {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
    await set_group_lock(chat_id, "custom_emoji_lock", [action, scope])
    await send_confirm_lock_ui(
        client, callback_query,
        lock_title="قفل الايموجي المميز",
        action_text=action_map.get(action, action),
        scope_text=scope_map.get(scope, scope),
        unlock_button_text="فتح الايموجي المميز",
        unlock_callback=f"unlock_cemj_direct_{user_id}",
        user_id=user_id
    )

@app.on_callback_query(filters.regex(r"^unlock_cemj_direct_(\d+)$"))
async def unlock_custom_emoji_direct(client, callback_query):
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
    chat_id = str(callback_query.message.chat.id)
    await remove_group_lock(chat_id, "custom_emoji_lock")
    await send_unlock_ui(client, callback_query, "الايموجي المميز")
    await callback_query.answer(f"تم فتح الايموجي المميز {emojis.check()}")

@app.on_message(filters.regex(r"^(\/)?(فتح الايموجي المميز|فتح المميز)$") & filters.group, group=3500192)
async def unlock_custom_emoji(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الايموجي المميز {emojis.unlock()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل {emojis.shield()}"
        )
    if chat_id not in custom_emoji_lock:
        return await message.reply_text(
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الايموجي المميز {emojis.unlock()}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> قفل الايموجي المميز غير مفعل أصلاً {emojis.unlock()}"
        )
    await remove_group_lock(chat_id, "custom_emoji_lock")
    await message.reply_text(
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الايموجي المميز {emojis.unlock()}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> مسموح بالإيموجي المميز الآن {emojis.check()}"
    )

# تنفيذ عقوبة الايموجي المميز (Custom Emoji فقط - لا يمس العادي إطلاقاً)
@app.on_message(filters.text & filters.group, group=3500193)
async def handle_custom_emoji_violation(client, message):
    """يتعامل فقط مع Custom Emoji ولا يمس الإيموجي العادي Unicode"""
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in custom_emoji_lock:
        return
    # الكشف عن Custom Emoji فقط عبر entities
    if not _has_custom_emoji(message):
        return
    if message.from_user.id in (OWNER_ID, zombie_id):
        return
    try:
        if await is_main_developer(message.from_user.id) or await is_sub_developer(message.from_user.id):
            return
    except Exception:
        pass
    try:
        tm = await client.get_chat_member(int(chat_id), message.from_user.id)
        if tm.status == ChatMemberStatus.OWNER:
            return
    except Exception:
        pass
    try:
        punishment, scope = custom_emoji_lock[chat_id]
        if scope == "members":
            try:
                us = await client.get_chat_member(message.chat.id, message.from_user.id)
                if us and us.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
                    return
            except Exception:
                pass
            if any([
                await is_group_creator(message.chat.id, message.from_user.id),
                await is_group_admin(message.chat.id, message.from_user.id),
                await is_group_owner(message.chat.id, message.from_user.id),
            ]):
                return
        await message.delete()
        keyboard = await get_channel_button(client)
        if punishment == "mute":
            await add_muted_user(chat_id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم كتمك تلقائياً {emojis.mute()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال إيموجي مميز أثناء تفعيل القفل ✨",
                reply_markup=keyboard
            )
        elif punishment == "restrict":
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم حذف رسالتك {emojis.delete()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> الإيموجي المميز ممنوع في هذه المجموعة ✨",
                reply_markup=keyboard
            )
        elif punishment == "ban":
            await client.ban_chat_member(message.chat.id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم طردك من المجموعة {emojis.ban()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال إيموجي مميز أثناء تفعيل القفل ✨",
                reply_markup=keyboard
            )
    except Exception as e:
        print(f"Error handling custom emoji violation: {e}")

# ################################################### الروابط ############################################################
# قفل الروابط
@app.on_message(filters.regex(r"^(\/)?(قفل الروابط)$") & filters.group, group=110111)
async def lock_links(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> قفل الروابط {emojis.clip()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    if chat_id in link_lock:
        current_punishment, current_scope = link_lock[chat_id]
        action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
        scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
        return await send_already_locked_ui(
            client, message,
            lock_title="الروابط",
            lock_icon=emojis.clip(),
            punishment_text=action_map.get(current_punishment, current_punishment),
            scope_text=scope_map.get(current_scope, current_scope),
            unlock_btn_text="فتح الروابط",
            unlock_callback=f"unlock_ln_direct_{user_id}",
            user_id=user_id,
        )

    await send_lock_menu_ui(
        client, message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـروابـط ›",
        user_id=user_id,
        prefix="ln"
    )


# اختيار نطاق عقوبة الروابط
@app.on_callback_query(filters.regex(r"^ln_(mute|restrict|ban)_(\d+)$"))
async def choose_link_scope(client, callback_query):
    action, user_id = callback_query.data.split('_')[1:]
    user_id = int(user_id)
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    await send_scope_menu_ui(
        client, callback_query,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـروابـط ›",
        action_text=action_map.get(action, action),
        confirm_prefix=f"confirm_ln_{action}",
        back_callback=f"ln_back_{user_id}",
        user_id=user_id
    )


# زر الرجوع لقائمة عقوبات الروابط
@app.on_callback_query(filters.regex(r"^ln_back_(\d+)$"))
async def back_to_link_punishment(client, callback_query):
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    await send_lock_menu_ui(
        client, callback_query.message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـروابـط ›",
        user_id=user_id,
        prefix="ln"
    )


# تأكيد قفل الروابط
@app.on_callback_query(filters.regex(r"^confirm_ln_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def confirm_link_lock(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    user_id = int(callback_query.data.split('_')[4])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action, scope = callback_query.data.split('_')[2], callback_query.data.split('_')[3]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}

    await set_group_lock(chat_id, "link_lock", [action, scope])

    await send_confirm_lock_ui(
        client, callback_query,
        lock_title="قفل الروابط",
        action_text=action_map.get(action, action),
        scope_text=scope_map.get(scope, scope),
        unlock_button_text="فتح الروابط",
        unlock_callback=f"unlock_ln_direct_{user_id}",
        user_id=user_id
    )


# زر الفتح المباشر من الكولباك
@app.on_callback_query(filters.regex(r"^unlock_ln_direct_(\d+)$"))
async def unlock_link_direct(client, callback_query):
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    chat_id = str(callback_query.message.chat.id)
    await remove_group_lock(chat_id, "link_lock")
    await send_unlock_ui(client, callback_query, "الروابط")
    await callback_query.answer(f"تم فتح الروابط بنجاح {emojis.check()}")


# فتح الروابط
@app.on_message(filters.regex(r"^(\/)?(فتح الروابط)$") & filters.group, group=110222)
async def unlock_links(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الروابط {emojis.clip()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    if chat_id not in link_lock:
        return await message.reply_text(
            f"<blockquote><b>{emojis.info()}   تـنـبـيـه</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الروابط {emojis.clip()}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> الروابط غير مقفولة بالفعل {emojis.unlock()}"
        )

    await remove_group_lock(chat_id, "link_lock")
    await message.reply_text(
        f"<blockquote><b>{emojis.unlock()}   تـم إلـغـاء الـقـفـل</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الروابط {emojis.clip()}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> مسموح بإرسال الروابط الآن {emojis.check()}\n"
        f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}"
    )


# تنفيذ العقوبة على الروابط
@app.on_message(filters.text & filters.group, group=110333)
async def handle_link_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in link_lock:
        return

    # استثناء المالك والمطورين دائماً
    if message.from_user.id in (OWNER_ID, zombie_id):
        return
    try:
        if await is_main_developer(message.from_user.id) or await is_sub_developer(message.from_user.id):
            return
    except Exception:
        pass

    try:
        target_member = await client.get_chat_member(int(chat_id), message.from_user.id)
        if target_member.status == ChatMemberStatus.OWNER:
            return
    except Exception:
        pass

    if any(link in message.text.lower() for link in ["http://", "https://", "www.", ".com", ".net", ".org", "t.me", "telegram.me"]):
        try:
            punishment, scope = link_lock[chat_id]
            if scope == "members":
                try:
                    user_status = await client.get_chat_member(message.chat.id, message.from_user.id)
                    if user_status and user_status.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
                        return
                except Exception:
                    pass
                if any([
                    await is_group_creator(message.chat.id, message.from_user.id),
                    await is_group_admin(message.chat.id, message.from_user.id),
                    await is_group_owner(message.chat.id, message.from_user.id),
                ]):
                    return

            await message.delete()
            keyboard = await get_channel_button(client)
            if punishment == "mute":
                await add_muted_user(chat_id, message.from_user.id)
                await message.reply_text(
                    f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                    f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                    f"<b>{emojis.bullet()} الإجراء ⇜</b> تم كتمك تلقائياً {emojis.mute()}\n"
                    f"<b>{emojis.bullet()} السبب ⇜</b> إرسال روابط أثناء تفعيل القفل {emojis.clip()}",
                    reply_markup=keyboard
                )
            elif punishment == "restrict":
                await message.reply_text(
                    f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                    f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                    f"<b>{emojis.bullet()} الإجراء ⇜</b> تم حذف رسالتك {emojis.delete()}\n"
                    f"<b>{emojis.bullet()} السبب ⇜</b> إرسال الروابط ممنوع في المجموعة {emojis.clip()}",
                    reply_markup=keyboard
                )
            elif punishment == "ban":
                await client.ban_chat_member(message.chat.id, message.from_user.id)
                await message.reply_text(
                    f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                    f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                    f"<b>{emojis.bullet()} الإجراء ⇜</b> تم طردك من المجموعة {emojis.ban()}\n"
                    f"<b>{emojis.bullet()} السبب ⇜</b> إرسال روابط أثناء تفعيل القفل {emojis.clip()}",
                    reply_markup=keyboard
                )
        except Exception as e:
            print(f"Error handling link violation: {e}")


# ###################################################  الروابط  ############################################################

# ###################################################  الحمايه  ############################################################
@app.on_message(filters.command(["قفل الحمايه", "قفل الكل"], "")& filters.group, group=18798)
async def lock_protection(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> قفل الحماية الشاملة {emojis.shield()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل {emojis.shield()}"
        )

    await send_lock_menu_ui(
        client, message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـكـل (الـشـامـلـة) ›",
        user_id=user_id,
        prefix="pr"
    )


@app.on_callback_query(filters.regex(r"^pr_(mute|restrict|ban)_(\d+)$"))
async def choose_protection_scope(client, callback_query):
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.cross()} هذا الأمر ليس لك!", show_alert=True)
        return

    action = callback_query.data.split('_')[1]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    await send_scope_menu_ui(
        client, callback_query,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـكـل (الـشـامـلـة) ›",
        action_text=action_map.get(action, action),
        confirm_prefix=f"full_pr_{action}",
        back_callback=f"pr_back_{user_id}",
        user_id=user_id
    )


@app.on_callback_query(filters.regex(r"^pr_back_(\d+)$"))
async def back_protection_scope(client, callback_query):
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return
    await send_lock_menu_ui(
        client, callback_query.message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـكـل (الـشـامـلـة) ›",
        user_id=user_id,
        prefix="pr"
    )


@app.on_callback_query(filters.regex(r"^full_pr_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def confirm_full_protection(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    user_id = int(callback_query.data.split('_')[4])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.cross()} هذا الأمر ليس لك!", show_alert=True)
        return

    action, scope = callback_query.data.split('_')[2], callback_query.data.split('_')[3]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}

    locks_to_update = ["mutaharek", "channel_lock", "photo_lock", "videoo", "link_lock", "sticker_lock", "swear_lock", "mentionn", "tawgeh"]
    for l_name in locks_to_update:
        await set_group_lock(chat_id, l_name, [action, scope])

    await send_confirm_lock_ui(
        client, callback_query,
        lock_title=f"قفل الحماية الشاملة ({len(locks_to_update)} أقفال)",
        action_text=action_map.get(action, action),
        scope_text=scope_map.get(scope, scope),
        unlock_button_text="فتح الحماية الشاملة",
        unlock_callback=f"unlock_pr_direct_{user_id}",
        user_id=user_id
    )


@app.on_callback_query(filters.regex(r"^unlock_pr_direct_(\d+)$"))
async def unlock_pr_direct(client, callback_query):
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return
    chat_id = str(callback_query.message.chat.id)
    locks_to_remove = ["mentionn", "mutaharek", "channel_lock", "photo_lock", "videoo", "sticker_lock", "link_lock", "swear_lock", "tawgeh"]
    for l_name in locks_to_remove:
        await remove_group_lock(chat_id, l_name)
    await send_unlock_ui(client, callback_query, "الحماية الشاملة")
    await callback_query.answer(f"تم فتح الحماية الشاملة بنجاح {emojis.check()}")


@app.on_message(filters.command(["فتح الحمايه", "فتح الكل"], "")& filters.group, group=545177)
async def unlock_protection(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الحماية الشاملة {emojis.shield()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل {emojis.shield()}"
        )

    locks_to_remove = ["mentionn", "mutaharek", "channel_lock", "photo_lock", "videoo", "sticker_lock", "link_lock", "swear_lock", "tawgeh"]
    for l_name in locks_to_remove:
        await remove_group_lock(chat_id, l_name)
    await message.reply_text(
        f"<blockquote><b>{emojis.unlock()}   تـم إلـغـاء الـحـمـايـة الـشـامـلـة</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الحماية الشاملة {emojis.shield()}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> تم إلغاء كافة أقفال الحماية بنجاح {emojis.check()}\n"
        f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}"
    )
# ###################################################  الحمايه  ############################################################


# ###################################################  الاباحي  ############################################################
# @app.on_message(filters.command(["قفل الاباحى", "قفل الاباحي"], "")& filters.group, group=180148798)
async def lock_pepahyn(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n{emojis.check_short()}")
    keyboard = buttons.punishment_menu("apr", message.from_user.id)
    await message.reply_text(
        f"{emojis.bullet()} اختر نوع العقوبة لقفل الحماية الشاملة ↤︎「 {message.from_user.mention} 」",
        reply_markup=keyboard
    )


@app.on_callback_query(filters.regex(r"^apr_(mute|restrict|ban)_(\d+)$"))
async def choose_proten_scope(client, callback_query):
    chat_id = callback_query.message.chat.id
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.cross()} هذا الأمر ليس لك!", show_alert=True)
        return
    
    action = callback_query.data.split('_')[1]
    keyboard = buttons.punishment_scope_menu(f"dfull_pr_{action}", user_id)
    await callback_query.message.edit_text(
        f"{emojis.bullet()} اختر نطاق الحماية الشاملة ({action}):\n"
        "- كل الأعضاء: تطبق على الجميع\n"
        "- باستثناء المشرفين: تطبق على الأعضاء فقط",
        reply_markup=keyboard
    )
    await callback_query.answer()


@app.on_callback_query(filters.regex(r"^dfull_pr_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def confirm_fullection(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    user_id = int(callback_query.data.split('_')[4])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.cross()} هذا الأمر ليس لك!", show_alert=True)
        return

    action, scope = callback_query.data.split('_')[2], callback_query.data.split('_')[3]
        
    locks_to_update = ["mutaharek", "channel_lock", "photo_lock", "videoo", "link_lock", "sticker_lock", "swear_lock"]
    for lock_name in locks_to_update:
        await set_group_lock(chat_id, lock_name, [action, scope])

    await callback_query.message.edit_text(
        f"{emojis.bullet()} تم قفل الاباحي بنجاح\n\n"
        f"{emojis.bullet()} العقوبة: {action}\n"
        f"{emojis.bullet()} النطاق: {'الكل (بما فيهم المشرفين)' if scope == 'all' else 'الأعضاء فقط'}\n\n"
        f"{emojis.bullet()} أنواع المحتوى المقفولة:\n"
        f"- السب والشتائم\n"
        f"- الروابط\n"
        f"- الرسائل من القنوات\n"
        f"- الصور\n"
        f"- الفيديوهات\n"
        f"- الملصقات"
    )
    await callback_query.answer(f"{emojis.check_short()} تم قفل الاباحي", show_alert=True)


# @app.on_message(filters.command(["فتح الاباحى", "فتح الاباحي"], "")& filters.group, group=5451725787)
async def unlprotection(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n{emojis.check_short()}")

    locks_to_remove = [
        "mutaharek", "channel_lock",
        "photo_lock", "videoo", "sticker_lock",
        "link_lock", "swear_lock"
    ]

    for lock_name in locks_to_remove:
        await remove_group_lock(chat_id, lock_name)

    await message.reply_text(
        f"{emojis.bullet()} تم فتح الاباحى بنجاح\n"
        f"{emojis.bullet()} بواسطة ↤︎「 {message.from_user.mention} 」\n\n"
        f"{emojis.bullet()} أنواع المحتوى المفتوحة الآن:\n"
        f"- السب والشتائم\n"
        f"- الروابط\n"
        f"- الرسائل من القنوات\n"
        f"- الصور\n"
        f"- الفيديوهات\n"
        f"- الملصقات"
    )
# ###################################################  الاباحي  ############################################################



# ###################################################  السب  ############################################################
swear_words = [
    "كسمك", "متناك", "احا", "متناكه", "شرموطه", "شمال", 
    "زب", "خول", "قحبه", "عرص", "معرص", "نيك", "متناك",
    "خخخ", "خخ", "خخخخ", "عير", "كحبه", "منيوك"
]

@app.on_message(filters.regex(r"^(\/)?(قفل (السب|الفشار))$") & filters.group, group=15989789)
async def lock_swearing(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> قفل السب {emojis.stop()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    if chat_id in swear_lock:
        current_punishment, current_scope = swear_lock[chat_id]
        action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
        scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
        return await send_already_locked_ui(
            client, message,
            lock_title="السب",
            lock_icon=emojis.stop(),
            punishment_text=action_map.get(current_punishment, current_punishment),
            scope_text=scope_map.get(current_scope, current_scope),
            unlock_btn_text="فتح السب",
            unlock_callback=f"unlock_sw_direct_{user_id}",
            user_id=user_id,
        )

    await send_lock_menu_ui(
        client, message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـسـب ›",
        user_id=user_id,
        prefix="sw"
    )


# اختيار نطاق عقوبة السب
@app.on_callback_query(filters.regex(r"^sw_(mute|restrict|ban)_(\d+)$"))
async def choose_swear_scope(client, callback_query):
    action, user_id = callback_query.data.split('_')[1:]
    user_id = int(user_id)
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    await send_scope_menu_ui(
        client, callback_query,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـسـب ›",
        action_text=action_map.get(action, action),
        confirm_prefix=f"confirm_sw_{action}",
        back_callback=f"sw_back_{user_id}",
        user_id=user_id
    )


# زر الرجوع لقائمة عقوبات السب
@app.on_callback_query(filters.regex(r"^sw_back_(\d+)$"))
async def back_to_swear_punishment(client, callback_query):
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    await send_lock_menu_ui(
        client, callback_query.message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـسـب ›",
        user_id=user_id,
        prefix="sw"
    )


# تأكيد قفل السب
@app.on_callback_query(filters.regex(r"^confirm_sw_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def confirm_swear_lock(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    user_id = int(callback_query.data.split('_')[4])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action, scope = callback_query.data.split('_')[2], callback_query.data.split('_')[3]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}

    await set_group_lock(chat_id, "swear_lock", [action, scope])

    await send_confirm_lock_ui(
        client, callback_query,
        lock_title="قفل السب",
        action_text=action_map.get(action, action),
        scope_text=scope_map.get(scope, scope),
        unlock_button_text="فتح السب",
        unlock_callback=f"unlock_sw_direct_{user_id}",
        user_id=user_id
    )


# زر الفتح المباشر من الكولباك
@app.on_callback_query(filters.regex(r"^unlock_sw_direct_(\d+)$"))
async def unlock_swear_direct(client, callback_query):
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    chat_id = str(callback_query.message.chat.id)
    await remove_group_lock(chat_id, "swear_lock")
    await send_unlock_ui(client, callback_query, "السب")
    await callback_query.answer(f"تم فتح السب بنجاح {emojis.check()}")


# فتح السب
@app.on_message(filters.regex(r"^(\/)?(فتح (السب|الفشار))$") & filters.group, group=1212474)
async def unlock_swearing(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح السب {emojis.stop()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    if chat_id not in swear_lock:
        return await message.reply_text(
            f"<blockquote><b>{emojis.info()}   تـنـبـيـه</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح السب {emojis.stop()}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> السب غير مقفول بالفعل {emojis.unlock()}"
        )

    await remove_group_lock(chat_id, "swear_lock")
    await message.reply_text(
        f"<blockquote><b>{emojis.unlock()}   تـم إلـغـاء الـقـفـل</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح السب {emojis.stop()}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> مسموح بإرسال الرسائل الآن {emojis.check()}\n"
        f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}"
    )


# تنفيذ العقوبة على السب
@app.on_message(filters.text & filters.group, group=56)
async def handle_swear_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in swear_lock:
        return

    # استثناء المالك والمطورين دائماً
    if message.from_user.id in (OWNER_ID, zombie_id):
        return
    try:
        if await is_main_developer(message.from_user.id) or await is_sub_developer(message.from_user.id):
            return
    except Exception:
        pass

    try:
        target_member = await client.get_chat_member(message.chat.id, message.from_user.id)
        if target_member.status == ChatMemberStatus.OWNER:
            return
    except Exception:
        pass

    message_text = message.text.lower()
    if any(swear_word in message_text for swear_word in swear_words):
        try:
            punishment, scope = swear_lock[chat_id]
            if scope == "members":
                try:
                    user_status = await client.get_chat_member(message.chat.id, message.from_user.id)
                    if user_status and user_status.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
                        return
                except Exception:
                    pass
                if any([
                    await is_group_creator(message.chat.id, message.from_user.id),
                    await is_group_admin(message.chat.id, message.from_user.id),
                    await is_group_owner(message.chat.id, message.from_user.id),
                ]):
                    return

            await message.delete()
            keyboard = await get_channel_button(client)
            if punishment == "mute":
                await add_muted_user(chat_id, message.from_user.id)
                await message.reply_text(
                    f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                    f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                    f"<b>{emojis.bullet()} الإجراء ⇜</b> تم كتمك تلقائياً {emojis.mute()}\n"
                    f"<b>{emojis.bullet()} السبب ⇜</b> استخدام ألفاظ غير لائقة أثناء تفعيل القفل {emojis.stop()}",
                    reply_markup=keyboard
                )
            elif punishment == "restrict":
                await message.reply_text(
                    f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                    f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                    f"<b>{emojis.bullet()} الإجراء ⇜</b> تم حذف رسالتك {emojis.delete()}\n"
                    f"<b>{emojis.bullet()} السبب ⇜</b> السب والشتم ممنوع في المجموعة {emojis.stop()}",
                    reply_markup=keyboard
                )
            elif punishment == "ban":
                await client.ban_chat_member(message.chat.id, message.from_user.id)
                await message.reply_text(
                    f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                    f"<b>{emojis.bullet()} العضو ⇜</b> {message.from_user.mention}\n"
                    f"<b>{emojis.bullet()} الإجراء ⇜</b> تم طردك من المجموعة {emojis.ban()}\n"
                    f"<b>{emojis.bullet()} السبب ⇜</b> استخدام ألفاظ غير لائقة أثناء تفعيل القفل {emojis.stop()}",
                    reply_markup=keyboard
                )
        except Exception as e:
            print(f"Error handling swear violation: {e}")


# ###################################################  السب  ###################################################
# ###################################################  الفنوات  ###################################################
@app.on_message(filters.regex(r"^(\/)?(قفل القنوات)$") & filters.group, group=1578878)
async def lock_channels(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> قفل القنوات {emojis.radio()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    if chat_id in channel_lock:
        current_punishment, current_scope = channel_lock[chat_id]
        action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم القناة {emojis.mute()}", "ban": f"حظر القناة {emojis.ban()}"}
        scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}
        return await send_already_locked_ui(
            client, message,
            lock_title="القنوات",
            lock_icon=emojis.radio(),
            punishment_text=action_map.get(current_punishment, current_punishment),
            scope_text=scope_map.get(current_scope, current_scope),
            unlock_btn_text="فتح القنوات",
            unlock_callback=f"unlock_ch_direct_{user_id}",
            user_id=user_id,
        )

    await send_lock_menu_ui(
        client, message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـقـنـوات ›",
        user_id=user_id,
        prefix="ch"
    )


# اختيار نطاق عقوبة القنوات
@app.on_callback_query(filters.regex(r"^ch_(mute|restrict|ban)_(\d+)$"))
async def choose_channel_scope(client, callback_query):
    action, user_id = callback_query.data.split('_')[1:]
    user_id = int(user_id)
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم القناة {emojis.mute()}", "ban": f"حظر القناة {emojis.ban()}"}
    await send_scope_menu_ui(
        client, callback_query,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـقـنـوات ›",
        action_text=action_map.get(action, action),
        confirm_prefix=f"confirm_ch_{action}",
        back_callback=f"ch_back_{user_id}",
        user_id=user_id
    )


# زر الرجوع لقائمة عقوبات القنوات
@app.on_callback_query(filters.regex(r"^ch_back_(\d+)$"))
async def back_to_channel_punishment(client, callback_query):
    user_id = int(callback_query.data.split('_')[2])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    await send_lock_menu_ui(
        client, callback_query.message,
        title="إعـدادات الـحـمـايـة ‹ قـفـل الـقـنـوات ›",
        user_id=user_id,
        prefix="ch"
    )


# تأكيد قفل القنوات
@app.on_callback_query(filters.regex(r"^confirm_ch_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def confirm_channel_lock(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    user_id = int(callback_query.data.split('_')[4])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    action, scope = callback_query.data.split('_')[2], callback_query.data.split('_')[3]
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم القناة {emojis.mute()}", "ban": f"حظر القناة {emojis.ban()}"}
    scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}

    await set_group_lock(chat_id, "channel_lock", [action, scope])

    await send_confirm_lock_ui(
        client, callback_query,
        lock_title="قفل القنوات",
        action_text=action_map.get(action, action),
        scope_text=scope_map.get(scope, scope),
        unlock_button_text="فتح القنوات",
        unlock_callback=f"unlock_ch_direct_{user_id}",
        user_id=user_id
    )


# زر الفتح المباشر من الكولباك
@app.on_callback_query(filters.regex(r"^unlock_ch_direct_(\d+)$"))
async def unlock_channel_direct(client, callback_query):
    user_id = int(callback_query.data.split('_')[3])
    if callback_query.from_user.id != user_id:
        await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        return

    chat_id = str(callback_query.message.chat.id)
    await remove_group_lock(chat_id, "channel_lock")
    await send_unlock_ui(client, callback_query, "القنوات")
    await callback_query.answer(f"تم فتح القنوات بنجاح {emojis.check()}")


# فتح القنوات
@app.on_message(filters.regex(r"^(\/)?(فتح القنوات)$") & filters.group, group=87874)
async def unlock_channels(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح القنوات {emojis.radio()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    if chat_id not in channel_lock:
        return await message.reply_text(
            f"<blockquote><b>{emojis.info()}   تـنـبـيـه</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح القنوات {emojis.radio()}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> القنوات غير مقفولة بالفعل {emojis.unlock()}"
        )

    await remove_group_lock(chat_id, "channel_lock")
    await message.reply_text(
        f"<blockquote><b>{emojis.unlock()}   تـم إلـغـاء الـقـفـل</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح القنوات {emojis.radio()}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> مسموح بإرسال رسائل القنوات الآن {emojis.check()}\n"
        f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}"
    )


# تنفيذ العقوبة على القنوات
@app.on_message(filters.group, group=5621175)
async def handle_channel_violation(client, message):
    chat_id = str(message.chat.id)
    if chat_id not in channel_lock:
        return

    # التحقق من أن الرسالة مرسلة عبر قناة وليس رسالة ربط القناة الرسمية
    if not message.sender_chat or message.sender_chat.id == message.chat.id:
        return

    # استثناء المطورين والمالك إذا كانت الرسالة معروفة
    if message.from_user:
        if message.from_user.id in (OWNER_ID, zombie_id):
            return
        try:
            if await is_main_developer(message.from_user.id) or await is_sub_developer(message.from_user.id):
                return
        except Exception:
            pass
        try:
            target_member = await client.get_chat_member(int(chat_id), message.from_user.id)
            if target_member.status == ChatMemberStatus.OWNER:
                return
        except Exception:
            pass

    try:
        punishment, scope = channel_lock[chat_id]
        if scope == "members" and message.from_user:
            try:
                user_status = await client.get_chat_member(message.chat.id, message.from_user.id)
                if user_status and user_status.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
                    return
            except Exception:
                pass
            if any([
                await is_group_creator(message.chat.id, message.from_user.id),
                await is_group_admin(message.chat.id, message.from_user.id),
                await is_group_owner(message.chat.id, message.from_user.id),
            ]):
                return

        await message.delete()
        keyboard = await get_channel_button(client)
        ch_title = message.sender_chat.title if message.sender_chat else "قناة"
        if punishment == "mute":
            if message.from_user:
                await add_muted_user(chat_id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} القناة ⇜</b> {ch_title}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم كتم القناة تلقائياً {emojis.mute()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال رسائل من قنوات أثناء تفعيل القفل {emojis.radio()}",
                reply_markup=keyboard
            )
        elif punishment == "restrict":
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} القناة ⇜</b> {ch_title}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم حذف رسالتك {emojis.delete()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال الرسائل عبر القنوات ممنوع في المجموعة {emojis.radio()}",
                reply_markup=keyboard
            )
        elif punishment == "ban":
            try:
                await client.ban_chat_member(message.chat.id, message.sender_chat.id)
            except Exception:
                if message.from_user:
                    await client.ban_chat_member(message.chat.id, message.from_user.id)
            await message.reply_text(
                f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} القناة ⇜</b> {ch_title}\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> تم حظر القناة من المجموعة {emojis.ban()}\n"
                f"<b>{emojis.bullet()} السبب ⇜</b> إرسال رسائل من قنوات أثناء تفعيل القفل {emojis.radio()}",
                reply_markup=keyboard
            )
    except Exception as e:
        print(f"Error handling channel violation: {e}")
####################################################  القنوات  ###################################################

####################################################  نظام الأقفال المباشرة والحماية الشاملة  ###################################################

PUNISHMENT_TEXT_MAP = {
    "بالطرد": "ban",
    "طرد": "ban",
    "بالكتم": "mute",
    "كتم": "mute",
    "بالمسح": "restrict",
    "مسح": "restrict",
    "بالحذف": "restrict",
    "حذف": "restrict",
}

PUNISHMENT_ARABIC_INFO = {
    "ban": ("طرد من المجموعة", emojis.ban()),
    "mute": ("كتم العضو في البوت", emojis.mute()),
    "restrict": ("حذف الرسالة فقط", emojis.delete()),
}

ALL_PROTECTION_LOCKS = [
    "link_lock", "photo_lock", "videoo", "sticker_lock", "mutaharek",
    "tawgeh", "swear_lock", "channel_lock", "clash_lock", "mentionn",
    "english_lock", "numbers_lock", "flood_lock", "emoji_lock",
    "custom_emoji_lock", "edit_lock", "dardasha", "story_lock",
    "kufan_lock", "sectarian_lock", "persian_lock", "arabic_lock",
    "audio_lock", "bots_lock", "document_lock", "contact_lock",
    "slash_lock", "spoiler_lock", "game_lock", "edit_media_lock", "pin_lock"
]

NEW_LOCK_KEYS = {
    "story_lock", "kufan_lock", "sectarian_lock", "persian_lock",
    "arabic_lock", "audio_lock", "bots_lock", "document_lock",
    "contact_lock", "slash_lock", "spoiler_lock", "game_lock",
    "edit_media_lock", "pin_lock"
}

LOCK_TARGETS_MAP = {
    # الأقفال السابقة
    "الدردشة": ("dardasha", "الدردشة", emojis.chat()),
    "الدردشه": ("dardasha", "الدردشة", emojis.chat()),
    "المتحركة": ("mutaharek", "المتحركات", emojis.sparkle_s()),
    "المتحركه": ("mutaharek", "المتحركات", emojis.sparkle_s()),
    "المتحركات": ("mutaharek", "المتحركات", emojis.sparkle_s()),
    "الكلايش": ("clash_lock", "الكلايش", emojis.boom()),
    "الكليشة": ("clash_lock", "الكلايش", emojis.boom()),
    "الكليشه": ("clash_lock", "الكلايش", emojis.boom()),
    "الكلاش": ("clash_lock", "الكلايش", emojis.boom()),
    "المنشن": ("mentionn", "المنشن", emojis.target()),
    "المعرفات": ("mentionn", "المنشن", emojis.target()),
    "المعرف": ("mentionn", "المنشن", emojis.target()),
    "اليوزرات": ("mentionn", "المنشن", emojis.target()),
    "اليوزر": ("mentionn", "المنشن", emojis.target()),
    "الفيديو": ("videoo", "الفيديو", emojis.video()),
    "الفيديوهات": ("videoo", "الفيديو", emojis.video()),
    "التوجيه": ("tawgeh", "التوجيه", emojis.forward()),
    "الملصقات": ("sticker_lock", "الملصقات", emojis.mask()),
    "الملصق": ("sticker_lock", "الملصقات", emojis.mask()),
    "الصور": ("photo_lock", "الصور", emojis.photo()),
    "الصوره": ("photo_lock", "الصور", emojis.photo()),
    "الصورة": ("photo_lock", "الصور", emojis.photo()),
    "الانجليزي": ("english_lock", "الانجليزي", emojis.globe()),
    "الانكليزي": ("english_lock", "الانجليزي", emojis.globe()),
    "الانجليزية": ("english_lock", "الانجليزي", emojis.globe()),
    "الانكليزية": ("english_lock", "الانجليزي", emojis.globe()),
    "الانكليزيه": ("english_lock", "الانجليزي", emojis.globe()),
    "الانجليزيه": ("english_lock", "الانجليزي", emojis.globe()),
    "التعديل": ("edit_lock", "التعديل", emojis.edit()),
    "الارقام": ("numbers_lock", "الأرقام", emojis.numbers()),
    "الأرقام": ("numbers_lock", "الأرقام", emojis.numbers()),
    "التكرار": ("flood_lock", "التكرار", emojis.hourglass()),
    "الفلود": ("flood_lock", "التكرار", emojis.hourglass()),
    "التفليش": ("flood_lock", "التفليش والتكرار", emojis.hourglass()),
    "الايموجي": ("emoji_lock", "الإيموجي", emojis.sparkle()),
    "الإيموجي": ("emoji_lock", "الإيموجي", emojis.sparkle()),
    "المميز": ("custom_emoji_lock", "الإيموجي المميز", emojis.star()),
    "الايموجي المميز": ("custom_emoji_lock", "الإيموجي المميز", emojis.star()),
    "الملصق المميز": ("custom_emoji_lock", "الإيموجي المميز", emojis.star()),
    "الروابط": ("link_lock", "الروابط", emojis.link()),
    "الرابط": ("link_lock", "الروابط", emojis.link()),
    "السب": ("swear_lock", "السب والفشار", emojis.warning()),
    "الفشار": ("swear_lock", "السب والفشار", emojis.warning()),
    "القنوات": ("channel_lock", "القنوات", emojis.radio()),
    "القناة": ("channel_lock", "القنوات", emojis.radio()),
    "القناه": ("channel_lock", "القنوات", emojis.radio()),
    "الاباحي": ("nsfw_lock", "المحتوى الإباحي", emojis.warning()),
    "الاباحى": ("nsfw_lock", "المحتوى الإباحي", emojis.warning()),

    # الأقفال الجديدة
    "الاستوري": ("story_lock", "الاستوري والقصص", emojis.photo()),
    "الستوري": ("story_lock", "الاستوري والقصص", emojis.photo()),
    "القصص": ("story_lock", "الاستوري والقصص", emojis.photo()),
    "الكفران": ("kufan_lock", "الكفران وسب الذات الإلهية", emojis.stop()),
    "الطائفية": ("sectarian_lock", "الطائفية والتحريض", emojis.stop()),
    "الطائفيه": ("sectarian_lock", "الطائفية والتحريض", emojis.stop()),
    "الفارسية": ("persian_lock", "الفارسية والأوردو", emojis.globe()),
    "الفارسيه": ("persian_lock", "الفارسية والأوردو", emojis.globe()),
    "العربية": ("arabic_lock", "العربية", emojis.globe()),
    "العربيه": ("arabic_lock", "العربية", emojis.globe()),
    "الصوت": ("audio_lock", "الصوت والبصمات", emojis.mic()),
    "البصمات": ("audio_lock", "الصوت والبصمات", emojis.mic()),
    "الفويس": ("audio_lock", "الصوت والبصمات", emojis.mic()),
    "الصوتيات": ("audio_lock", "الصوت والبصمات", emojis.mic()),
    "البوتات": ("bots_lock", "إضافة البوتات", emojis.bot()),
    "الملفات": ("document_lock", "الملفات والمستندات", emojis.document()),
    "المستندات": ("document_lock", "الملفات والمستندات", emojis.document()),
    "الجهات": ("contact_lock", "جهات الاتصال والأرقام", emojis.contact()),
    "جهات الاتصال": ("contact_lock", "جهات الاتصال والأرقام", emojis.contact()),
    "الشارحه": ("slash_lock", "الشارحة والأوامر", emojis.slash()),
    "الشارحة": ("slash_lock", "الشارحة والأوامر", emojis.slash()),
    "التشويش": ("spoiler_lock", "التشويش والنصوص المخفية", emojis.spoiler()),
    "الالعاب": ("game_lock", "الألعاب التفاعلية", emojis.game()),
    "الألعاب": ("game_lock", "الألعاب التفاعلية", emojis.game()),
    "اللعبه": ("game_lock", "الألعاب التفاعلية", emojis.game()),
    "اللعبة": ("game_lock", "الألعاب التفاعلية", emojis.game()),
    "تعديل الميديا": ("edit_media_lock", "تعديل الميديا والوسائط", emojis.edit()),
    "التثبيت": ("pin_lock", "تثبيت الرسائل", emojis.pin()),
}

async def apply_lock_penalty(
    client: Client,
    message: Message,
    lock_key: str,
    lock_name_ar: str,
    lock_icon: str,
    target_user: types.User = None,
    custom_reason: str = None
):
    if not message:
        return
    chat_id = str(message.chat.id)
    user = target_user or message.from_user
    if not user:
        return

    # استثناء المالك والمطورين دائماً
    if user.id in (OWNER_ID, zombie_id):
        return
    try:
        if await is_main_developer(user.id) or await is_sub_developer(user.id):
            return
    except Exception:
        pass

    try:
        target_member = await client.get_chat_member(int(chat_id), user.id)
        if target_member.status in [ChatMemberStatus.OWNER, ChatMemberStatus.ADMINISTRATOR]:
            return
    except Exception:
        pass

    group_locks = db.locks.get_data(chat_id, {})
    lock_setting = group_locks.get(lock_key)
    if not lock_setting:
        return

    punishment = "restrict"
    scope = "members"
    if isinstance(lock_setting, (list, tuple)) and len(lock_setting) >= 1:
        punishment = lock_setting[0]
        if len(lock_setting) >= 2:
            scope = lock_setting[1]
    elif isinstance(lock_setting, dict):
        punishment = lock_setting.get("punishment", "restrict")
        scope = lock_setting.get("scope", "members")

    if scope == "members":
        if any([
            await is_group_creator(message.chat.id, user.id),
            await is_group_admin(message.chat.id, user.id),
            await is_group_owner(message.chat.id, user.id),
        ]):
            return

    # حذف الرسالة المخالفة أولاً
    try:
        await message.delete()
    except Exception:
        pass

    reason = custom_reason or f"إرسال {lock_name_ar} أثناء تفعيل القفل {lock_icon}"
    keyboard = await get_channel_button(client)

    if punishment == "mute":
        await add_muted_user(chat_id, user.id)
        await message.reply_text(
            f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} العضو ⇜</b> {user.mention}\n"
            f"<b>{emojis.bullet()} الإجراء ⇜</b> تم كتمك تلقائياً {emojis.mute()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> {reason}",
            reply_markup=keyboard
        )
    elif punishment == "ban":
        try:
            await client.ban_chat_member(message.chat.id, user.id)
        except Exception:
            pass
        await message.reply_text(
            f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} العضو ⇜</b> {user.mention}\n"
            f"<b>{emojis.bullet()} الإجراء ⇜</b> تم طردك من المجموعة {emojis.ban()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> {reason}",
            reply_markup=keyboard
        )
    else:  # restrict (مسح)
        await message.reply_text(
            f"<blockquote><b>{emojis.warning()}   تـنـبـيـه مـخـالـفـة</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} العضو ⇜</b> {user.mention}\n"
            f"<b>{emojis.bullet()} الإجراء ⇜</b> تم حذف رسالتك {emojis.delete()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> {reason}",
            reply_markup=keyboard
        )


@app.on_message(filters.regex(r"^(\/)?(قفل|فتح)\s+(.+)$") & filters.group, group=18880000)
async def handle_direct_lock_and_unlock(client: Client, message: Message):
    is_subscribed = await checkg_member_status(message.from_user.id if message.from_user else 0, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return

    text = message.text.strip()
    match = re.match(r"^(\/)?(قفل|فتح)\s+(.+?)(?:\s+(بالطرد|بالكتم|بالمسح|بالحذف|طرد|كتم|مسح|حذف))?$", text)
    if not match:
        message.continue_propagation()
        return

    action = match.group(2)
    raw_target = match.group(3).strip()
    punish_suffix = match.group(4)

    # التحقق من الصلاحيات
    user_id = message.from_user.id
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    chat_id = str(message.chat.id)

    # 1. أوامر الكل والحماية الشاملة
    if raw_target in ("الكل", "الحماية", "الحمايه"):
        if action == "قفل":
            chosen_punish = PUNISHMENT_TEXT_MAP.get(punish_suffix, "restrict")
            p_name, p_icon = PUNISHMENT_ARABIC_INFO[chosen_punish]
            for lk in ALL_PROTECTION_LOCKS:
                await set_group_lock(chat_id, lk, [chosen_punish, "members"])

            rich_on = await db.is_rich_media()
            if rich_on:
                try:
                    punish_parts = [
                        types.RichTextCustomEmoji(str(emojis.IDS.TARGET), "🎯"),
                        "   ",
                        types.RichTextBold("نوع العقوبة ⇜ "),
                    ]
                    punish_parts.extend(buttons.text_to_rich(f"{p_name} {p_icon}"))

                    rich_blocks = [
                        types.InputRichBlockBlockQuotation(
                        blocks=[
                            types.InputRichBlockParagraph(
                                text=[
                                types.RichTextCustomEmoji(str(emojis.IDS.SHIELD), "🛡"),
                                "   تـم تـفـعـيـل قـفـل الـكـل (الـحـمـايـة الـشـامـلـة)",
                            ]
                            )
                        ]
                    ),
                        types.InputRichBlockParagraph(
                            text=[
                                types.RichTextCustomEmoji(str(emojis.IDS.LOCK), "🔒"),
                                "   ",
                                types.RichTextBold("الأمر ⇜ "),
                                "قفل الكل والحماية الشاملة",
                            ]
                        ),
                        types.InputRichBlockParagraph(text=punish_parts),
                        types.InputRichBlockParagraph(
                            text=[
                                types.RichTextCustomEmoji(str(emojis.IDS.GLOBE), "🌐"),
                                "   ",
                                types.RichTextBold("النطاق ⇜ "),
                                "الأعضاء فقط",
                            ]
                        ),
                        types.InputRichBlockParagraph(
                            text=[
                                types.RichTextCustomEmoji(str(emojis.IDS.CHECK), "✅"),
                                "   ",
                                types.RichTextBold("عدد الأقفال المفعلة ⇜ "),
                                f"{len(ALL_PROTECTION_LOCKS)} قفل",
                            ]
                        ),
                    ]
                    rich_blocks.extend(buttons.unlock_direct_markup("فتح الكل", f"unlock_all_direct_{user_id}", rich=True))
                    return await client.send_rich_message(
                        chat_id=message.chat.id,
                        rich_message=types.InputRichMessage(blocks=rich_blocks),
                    )
                except Exception as e:
                    print(f"[lock_all] Rich Error: {e}")

            keyboard = buttons.unlock_direct_markup("فتح الكل", f"unlock_all_direct_{user_id}", rich=False)
            return await message.reply_text(
                f"<blockquote><b>{emojis.check()}   تـم تـفـعـيـل قـفـل الـكـل (الـحـمـايـة الـشـامـلـة)</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} الأمر ⇜</b> قفل الكل {emojis.shield()}\n"
                f"<b>{emojis.bullet()} نوع العقوبة ⇜</b> {p_name} {p_icon}\n"
                f"<b>{emojis.bullet()} النطاق ⇜</b> الأعضاء فقط {emojis.member()}\n"
                f"<b>{emojis.bullet()} عدد الأقفال المفعلة ⇜</b> {len(ALL_PROTECTION_LOCKS)} قفل\n"
                f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}",
                reply_markup=keyboard
            )
        else:  # فتح الكل
            for lk in ALL_PROTECTION_LOCKS:
                await remove_group_lock(chat_id, lk)

            rich_on = await db.is_rich_media()
            if rich_on:
                try:
                    admin_name = message.from_user.first_name if (message.from_user and getattr(message.from_user, "first_name", None)) else "المشرف"
                    rich_blocks = [
                        types.InputRichBlockBlockQuotation(
                        blocks=[
                            types.InputRichBlockParagraph(
                                text=[
                                types.RichTextCustomEmoji(str(emojis.IDS.UNLOCK), "🔓"),
                                "   تـم إلـغـاء قـفـل الـكـل (الـحـمـايـة)",
                            ]
                            )
                        ]
                    ),
                        types.InputRichBlockParagraph(
                            text=[
                                types.RichTextCustomEmoji(str(emojis.IDS.CHECK), "✅"),
                                "   ",
                                types.RichTextBold("الحالة ⇜ "),
                                "تم إلغاء كافة أقفال الحماية في المجموعة بنجاح",
                            ]
                        ),
                        types.InputRichBlockParagraph(
                            text=[
                                types.RichTextCustomEmoji(str(emojis.IDS.ADMIN), "👤"),
                                "   ",
                                types.RichTextBold("بواسطة ⇜ "),
                                types.RichTextUrl(text=admin_name, url=f"tg://user?id={user_id}"),
                            ]
                        ),
                    ]
                    return await client.send_rich_message(
                        chat_id=message.chat.id,
                        rich_message=types.InputRichMessage(blocks=rich_blocks),
                    )
                except Exception as e:
                    print(f"[unlock_all] Rich Error: {e}")

            return await message.reply_text(
                f"<blockquote><b>{emojis.unlock()}   تـم إلـغـاء قـفـل الـكـل</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} الأمر ⇜</b> فتح الكل {emojis.shield()}\n"
                f"<b>{emojis.bullet()} الحالة ⇜</b> تم إلغاء كافة أقفال الحماية في المجموعة بنجاح {emojis.check()}\n"
                f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}"
            )

    # 2. فحص هل الهدف مسجل في خريطة الأقفال
    if raw_target not in LOCK_TARGETS_MAP:
        message.continue_propagation()
        return

    lock_key, lock_name_ar, lock_icon = LOCK_TARGETS_MAP[raw_target]

    if action == "قفل":
        # إذا تم تحديد العقوبة مباشرة في نص الأمر (مثل: قفل الروابط بالطرد)
        if punish_suffix:
            chosen_punish = PUNISHMENT_TEXT_MAP[punish_suffix]
            p_name, p_icon = PUNISHMENT_ARABIC_INFO[chosen_punish]
            await set_group_lock(chat_id, lock_key, [chosen_punish, "members"])

            rich_on = await db.is_rich_media()
            unlock_cb = f"unlock_nlk_{lock_key}_{user_id}" if lock_key in NEW_LOCK_KEYS else f"unlock_{lock_key[:2]}_direct_{user_id}"
            if rich_on:
                try:
                    cmd_parts = [
                        types.RichTextCustomEmoji(str(emojis.IDS.LOCK), "🔒"),
                        "   ",
                        types.RichTextBold("الأمر ⇜ "),
                        f"قفل {lock_name_ar} ",
                    ]
                    cmd_parts.extend(buttons.text_to_rich(lock_icon))

                    punish_parts = [
                        types.RichTextCustomEmoji(str(emojis.IDS.TARGET), "🎯"),
                        "   ",
                        types.RichTextBold("نوع العقوبة ⇜ "),
                    ]
                    punish_parts.extend(buttons.text_to_rich(f"{p_name} {p_icon}"))

                    rich_blocks = [
                        types.InputRichBlockBlockQuotation(
                        blocks=[
                            types.InputRichBlockParagraph(
                                text=[
                                types.RichTextCustomEmoji(str(emojis.IDS.CHECK), "✅"),
                                f"   تـم تـفـعـيـل قـفـل {lock_name_ar}",
                            ]
                            )
                        ]
                    ),
                        types.InputRichBlockParagraph(text=cmd_parts),
                        types.InputRichBlockParagraph(text=punish_parts),
                        types.InputRichBlockParagraph(
                            text=[
                                types.RichTextCustomEmoji(str(emojis.IDS.GLOBE), "🌐"),
                                "   ",
                                types.RichTextBold("النطاق ⇜ "),
                                "الأعضاء فقط",
                            ]
                        ),
                    ]
                    rich_blocks.extend(buttons.unlock_direct_markup(f"فتح {lock_name_ar}", unlock_cb, rich=True))
                    return await client.send_rich_message(
                        chat_id=message.chat.id,
                        rich_message=types.InputRichMessage(blocks=rich_blocks),
                    )
                except Exception as e:
                    print(f"[direct_punish_lock] Rich Error: {e}")

            keyboard = buttons.unlock_direct_markup(f"فتح {lock_name_ar}", unlock_cb, rich=False)
            return await message.reply_text(
                f"<blockquote><b>{emojis.check()}   تـم تـفـعـيـل الـقـفـل بـنـجـاح</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} الأمر ⇜</b> قفل {lock_name_ar} {lock_icon}\n"
                f"<b>{emojis.bullet()} نوع العقوبة ⇜</b> {p_name} {p_icon}\n"
                f"<b>{emojis.bullet()} النطاق ⇜</b> الأعضاء فقط {emojis.member()}\n"
                f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}",
                reply_markup=keyboard
            )
        # إذا لم يتم تحديد عقوبة:
        else:
            if lock_key in NEW_LOCK_KEYS:
                # إذا كان القفل مفعلاً بالفعل
                if chat_id in globals().get(lock_key, {}):
                    val = globals()[lock_key][chat_id]
                    curr_p = val[0] if isinstance(val, (list, tuple)) and len(val) >= 1 else "restrict"
                    p_name, p_icon = PUNISHMENT_ARABIC_INFO.get(curr_p, ("حذف الرسالة", emojis.delete()))
                    return await send_already_locked_ui(
                        client, message,
                        lock_title=lock_name_ar,
                        lock_icon=lock_icon,
                        punishment_text=f"{p_name} {p_icon}",
                        scope_text="الأعضاء فقط",
                        unlock_btn_text=f"فتح {lock_name_ar}",
                        unlock_callback=f"unlock_nlk_{lock_key}_{user_id}",
                        user_id=user_id,
                    )
                return await send_lock_menu_ui(
                    client, message,
                    title=f"إعـدادات الـحـمـايـة ‹ قـفـل {lock_name_ar} ›",
                    user_id=user_id,
                    prefix=f"nlk_{lock_key}"
                )
            else:
                # قفل قديم بدون تحديد عقوبة -> يمر للمعالج القديم لعرض المنيو الخاص به
                message.continue_propagation()
                return

    elif action == "فتح":
        await remove_group_lock(chat_id, lock_key)
        rich_on = await db.is_rich_media()
        if rich_on:
            try:
                admin_name = message.from_user.first_name if (message.from_user and getattr(message.from_user, "first_name", None)) else "المشرف"
                rich_blocks = [
                    types.InputRichBlockBlockQuotation(
                        blocks=[
                            types.InputRichBlockParagraph(
                                text=[
                            types.RichTextCustomEmoji(str(emojis.IDS.UNLOCK), "🔓"),
                            f"   تـم إلـغـاء قـفـل {lock_name_ar}",
                        ]
                            )
                        ]
                    ),
                    types.InputRichBlockParagraph(
                        text=[
                            types.RichTextCustomEmoji(str(emojis.IDS.CHECK), "✅"),
                            "   ",
                            types.RichTextBold("الحالة ⇜ "),
                            f"مسموح بـ {lock_name_ar} الآن",
                        ]
                    ),
                    types.InputRichBlockParagraph(
                        text=[
                            types.RichTextCustomEmoji(str(emojis.IDS.ADMIN), "👤"),
                            "   ",
                            types.RichTextBold("بواسطة ⇜ "),
                            types.RichTextUrl(text=admin_name, url=f"tg://user?id={user_id}"),
                        ]
                    ),
                ]
                return await client.send_rich_message(
                    chat_id=message.chat.id,
                    rich_message=types.InputRichMessage(blocks=rich_blocks),
                )
            except Exception as e:
                print(f"[unlock_direct] Rich Error: {e}")

        return await message.reply_text(
            f"<blockquote><b>{emojis.unlock()}   تـم إلـغـاء الـقـفـل</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح {lock_name_ar} {lock_icon}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> مسموح الآن {emojis.check()}\n"
            f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}"
        )


@app.on_callback_query(filters.regex(r"^unlock_all_direct_(\d+)$"))
async def unlock_all_direct_callback(client, callback_query):
    user_id = int(callback_query.matches[0].group(1))
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
    chat_id = str(callback_query.message.chat.id)
    for lk in ALL_PROTECTION_LOCKS:
        await remove_group_lock(chat_id, lk)
    await send_unlock_ui(client, callback_query, "الكل (الحماية)")
    await callback_query.answer(f"تم فتح جميع الأقفال بنجاح {emojis.check()}")


@app.on_callback_query(filters.regex(r"^nlk_(\w+)_(mute|restrict|ban)_(\d+)$"))
async def new_lock_choose_scope(client, callback_query):
    lock_key = callback_query.matches[0].group(1)
    action = callback_query.matches[0].group(2)
    user_id = int(callback_query.matches[0].group(3))
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)

    lock_info = None
    for k, v in LOCK_TARGETS_MAP.items():
        if v[0] == lock_key:
            lock_info = v
            break
    lock_name_ar = lock_info[1] if lock_info else "القفل"
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    action_text = action_map.get(action, action)

    await send_scope_menu_ui(
        client, callback_query,
        title=f"إعـدادات الـحـمـايـة ‹ قـفـل {lock_name_ar} ›",
        action_text=action_text,
        confirm_prefix=f"confirm_nlk_{lock_key}_{action}",
        back_callback=f"nlk_back_{lock_key}_{user_id}",
        user_id=user_id
    )


@app.on_callback_query(filters.regex(r"^nlk_back_(\w+)_(\d+)$"))
async def new_lock_back(client, callback_query):
    lock_key = callback_query.matches[0].group(1)
    user_id = int(callback_query.matches[0].group(2))
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)

    lock_info = None
    for k, v in LOCK_TARGETS_MAP.items():
        if v[0] == lock_key:
            lock_info = v
            break
    lock_name_ar = lock_info[1] if lock_info else "القفل"

    await send_lock_menu_ui(
        client, callback_query.message,
        title=f"إعـدادات الـحـمـايـة ‹ قـفـل {lock_name_ar} ›",
        user_id=user_id,
        prefix=f"nlk_{lock_key}"
    )


@app.on_callback_query(filters.regex(r"^confirm_nlk_(\w+)_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def new_lock_confirm(client, callback_query):
    chat_id = str(callback_query.message.chat.id)
    lock_key = callback_query.matches[0].group(1)
    action = callback_query.matches[0].group(2)
    scope = callback_query.matches[0].group(3)
    user_id = int(callback_query.matches[0].group(4))
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)

    await set_group_lock(chat_id, lock_key, [action, scope])
    lock_info = None
    for k, v in LOCK_TARGETS_MAP.items():
        if v[0] == lock_key:
            lock_info = v
            break
    lock_name_ar = lock_info[1] if lock_info else "القفل"
    action_map = {"restrict": f"حذف الرسالة {emojis.delete()}", "mute": f"كتم العضو {emojis.mute()}", "ban": f"طرد من المجموعة {emojis.ban()}"}
    scope_map = {"all": f"الجميع (مع المشرفين) {emojis.globe()}", "members": f"الأعضاء فقط {emojis.member()}"}

    await send_confirm_lock_ui(
        client, callback_query,
        lock_title=f"قفل {lock_name_ar}",
        action_text=action_map.get(action, action),
        scope_text=scope_map.get(scope, scope),
        unlock_button_text=f"فتح {lock_name_ar}",
        unlock_callback=f"unlock_nlk_{lock_key}_{user_id}",
        user_id=user_id
    )


@app.on_callback_query(filters.regex(r"^unlock_nlk_(\w+)_(\d+)$"))
async def new_lock_unlock_direct(client, callback_query):
    lock_key = callback_query.matches[0].group(1)
    user_id = int(callback_query.matches[0].group(2))
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)

    chat_id = str(callback_query.message.chat.id)
    await remove_group_lock(chat_id, lock_key)
    lock_info = None
    for k, v in LOCK_TARGETS_MAP.items():
        if v[0] == lock_key:
            lock_info = v
            break
    lock_name_ar = lock_info[1] if lock_info else "القفل"
    await send_unlock_ui(client, callback_query, lock_name_ar)
    await callback_query.answer(f"تم فتح {lock_name_ar} بنجاح {emojis.check()}")


# ========================================================
# معالجات مخالفات الأقفال الجديدة الـ 13
# ========================================================

# 1. قفل الاستوري
@app.on_message(filters.group, group=18880001)
async def handle_story_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in story_lock:
        return
    is_story = bool(
        getattr(message, "story", None)
        or getattr(message, "forward_from_story", None)
        or (getattr(message, "forward_origin", None) and getattr(getattr(message, "forward_origin", None), "type", None) == "story")
    )
    if is_story:
        await apply_lock_penalty(
            client, message, "story_lock", "الاستوري", emojis.photo(),
            custom_reason="إرسال أو توجيه القصص والاستوري ممنوع"
        )


# 2. قفل الكفران
_KUFAN_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"يلعن\s*(ربك|ربكم|رب|دينك|دينكم|دين|الله|محمد|عيسى|الاسلام|الإسلام|القران|القرآن|الانبياء|الأنبياء|الرسول)",
        r"كس\s*(ربك|ربكم|رب|دينك|دينكم|دين|الاسلام|الإسلام|القران|القرآن|الله)",
        r"كسم\s*(ربك|ربكم|رب|دينك|دينكم|دين|الاسلام|الإسلام|القران|القرآن|الله|محمد)",
        r"سب\s*(الله|الذات\s*الإلهية|الذات\s*الالهية|الدين|الرب)",
        r"(الرب|الله)\s*(ابن|ابن\s*شرموطة|خول|عرص)",
    ]
]
@app.on_message((filters.text | filters.caption) & filters.group, group=18880002)
async def handle_kufan_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in kufan_lock:
        return
    text = (message.text or message.caption or "").lower()
    for pat in _KUFAN_PATTERNS:
        if pat.search(text):
            await apply_lock_penalty(
                client, message, "kufan_lock", "الكفران", emojis.stop(),
                custom_reason="سب الذات الإلهية أو الأديان ممنوع قطعياً"
            )
            return


# 3. قفل الطائفية
_SECTARIAN_WORDS = [
    "رافضي", "روافض", "نواصب", "ناصبي", "مجوسي", "مجوس", "صفوي", "صفويين",
    "وهابي نجس", "وهابيه كلاب", "شيعي نجس", "سني نجس", "شيعة كلاب", "سنة كلاب",
    "يا علي مداد", "داعشي", "دواعش", "تكفيري", "تكفيريين"
]
@app.on_message((filters.text | filters.caption) & filters.group, group=18880003)
async def handle_sectarian_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in sectarian_lock:
        return
    text = (message.text or message.caption or "").lower()
    for w in _SECTARIAN_WORDS:
        if w in text:
            await apply_lock_penalty(
                client, message, "sectarian_lock", "الطائفية", emojis.stop(),
                custom_reason="إرسال عبارات طائفية وتحريضية ممنوع"
            )
            return


# 4. قفل الفارسية
_PERSIAN_REGEX = re.compile(r"[\u067E\u0686\u0698\u06AF\u06CC\u06A9\u06BA\u0679\u0688\u0691\u06C1\u06BE]")
@app.on_message((filters.text | filters.caption) & filters.group, group=18880004)
async def handle_persian_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in persian_lock:
        return
    text = message.text or message.caption or ""
    if _PERSIAN_REGEX.search(text):
        await apply_lock_penalty(
            client, message, "persian_lock", "الفارسية", emojis.globe(),
            custom_reason="الكتابة بالأبجدية الفارسية/الأوردية ممنوعة"
        )


# 5. قفل العربية
_ARABIC_REGEX = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]")
@app.on_message((filters.text | filters.caption) & filters.group, group=18880005)
async def handle_arabic_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in arabic_lock:
        return
    text = message.text or message.caption or ""
    if _ARABIC_REGEX.search(text):
        await apply_lock_penalty(
            client, message, "arabic_lock", "العربية", emojis.globe(),
            custom_reason="الكتابة باللغة العربية ممنوعة في المجموعة"
        )


# 6. قفل الصوت والبصمات
@app.on_message((filters.voice | filters.audio) & filters.group, group=18880006)
async def handle_audio_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in audio_lock:
        return
    await apply_lock_penalty(
        client, message, "audio_lock", "الصوت", emojis.mic(),
        custom_reason="إرسال البصمات الصوتية أو الملفات الصوتية ممنوع"
    )


# 7. قفل الملفات والمستندات
@app.on_message(filters.document & ~filters.animation & filters.group, group=18880008)
async def handle_document_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in document_lock:
        return
    await apply_lock_penalty(
        client, message, "document_lock", "الملفات", emojis.document(),
        custom_reason="إرسال الملفات والمستندات ممنوع"
    )


# 8. قفل جهات الاتصال والأرقام
@app.on_message(filters.contact & filters.group, group=18880009)
async def handle_contact_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in contact_lock:
        return
    await apply_lock_penalty(
        client, message, "contact_lock", "الجهات", emojis.contact(),
        custom_reason="مشاركة جهات الاتصال والأرقام ممنوعة"
    )


# 9. قفل البوتات (في رسائل انضمام الأعضاء الجدد)
@app.on_message(filters.new_chat_members & filters.group, group=18880011)
async def handle_members_violation(client, message):
    chat_id = str(message.chat.id)
    inviter = message.from_user
    new_members = message.new_chat_members or []

    # فحص قفل البوتات
    if chat_id in bots_lock:
        for m in new_members:
            if m.is_bot:
                exempt = False
                if inviter:
                    if inviter.id in (OWNER_ID, zombie_id) or await is_main_developer(inviter.id) or await is_sub_developer(inviter.id):
                        exempt = True
                    elif await is_group_creator(message.chat.id, inviter.id) or await is_group_owner(message.chat.id, inviter.id):
                        exempt = True
                if not exempt:
                    try:
                        await client.ban_chat_member(message.chat.id, m.id)
                    except Exception:
                        pass
                    try:
                        await message.delete()
                    except Exception:
                        pass
                    if inviter:
                        await apply_lock_penalty(
                            client, message, "bots_lock", "البوتات", emojis.bot(),
                            target_user=inviter,
                            custom_reason=f"إضافة بوتات للمجموعة ممنوعة ({m.mention})"
                        )
                    return

    # فحص قفل الدخول (انضمام العضو بنفسه عبر رابط أو معرف)
    if chat_id in join_lock or message.chat.id in join_lock:
        for m in new_members:
            if not inviter or inviter.id == m.id:
                exempt = False
                if m.id in (OWNER_ID, zombie_id) or await is_main_developer(m.id) or await is_sub_developer(m.id):
                    exempt = True
                if not exempt:
                    try:
                        await client.ban_chat_member(message.chat.id, m.id)
                        await client.unban_chat_member(message.chat.id, m.id)
                    except Exception:
                        pass
                    try:
                        await message.delete()
                    except Exception:
                        pass
                    return

    # فحص قفل الاضافة (إضافة الأعضاء بواسطة غير المشرفين)
    if chat_id in add_lock or message.chat.id in add_lock:
        if inviter and any(m.id != inviter.id for m in new_members):
            exempt = False
            if inviter.id in (OWNER_ID, zombie_id) or await is_main_developer(inviter.id) or await is_sub_developer(inviter.id):
                exempt = True
            elif await is_group_creator(message.chat.id, inviter.id) or await is_group_owner(message.chat.id, inviter.id) or await is_group_admin(message.chat.id, inviter.id):
                exempt = True
            if not exempt:
                for m in new_members:
                    if m.id != inviter.id:
                        try:
                            await client.ban_chat_member(message.chat.id, m.id)
                            await client.unban_chat_member(message.chat.id, m.id)
                        except Exception:
                            pass
                try:
                    await message.delete()
                except Exception:
                    pass
                return


# 12. قفل الشارحة والأوامر
@app.on_message(filters.regex(r"^[/#!]") & filters.group, group=18880012)
async def handle_slash_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in slash_lock:
        return
    await apply_lock_penalty(
        client, message, "slash_lock", "الشارحة", emojis.gear(),
        custom_reason="إرسال أوامر الشارحة (/) ممنوع في المجموعة"
    )


# 13. قفل التشويش والسبويلر
@app.on_message(filters.group, group=18880013)
async def handle_spoiler_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in spoiler_lock:
        return
    has_spoiler = bool(getattr(message, "has_media_spoiler", False))
    if not has_spoiler and message.entities:
        for ent in message.entities:
            if ent.type and str(ent.type).lower().endswith("spoiler"):
                has_spoiler = True
                break
    if not has_spoiler and message.caption_entities:
        for ent in message.caption_entities:
            if ent.type and str(ent.type).lower().endswith("spoiler"):
                has_spoiler = True
                break
    if has_spoiler:
        await apply_lock_penalty(
            client, message, "spoiler_lock", "التشويش", emojis.spoiler(),
            custom_reason="إرسال رسائل أو وسائط مشوشة (مخفية) ممنوع"
        )


# 14. قفل الألعاب
@app.on_message(filters.game & filters.group, group=18880014)
async def handle_game_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in game_lock:
        return
    await apply_lock_penalty(
        client, message, "game_lock", "الألعاب", emojis.game(),
        custom_reason="إرسال الألعاب التفاعلية ممنوع في المجموعة"
    )


# 15. قفل تعديل الميديا
@app.on_edited_message(filters.group, group=18880015)
async def handle_edit_media_violation(client, message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in edit_media_lock:
        return
    is_media = bool(
        message.photo or message.video or message.audio or message.voice
        or message.animation or message.document or message.video_note
    )
    if is_media:
        await apply_lock_penalty(
            client, message, "edit_media_lock", "تعديل الميديا", emojis.edit(),
            custom_reason="تعديل الوسائط وكتاباتها ممنوع في المجموعة"
        )


# 16. قفل التثبيت
@app.on_message(filters.pinned_message & filters.group, group=18880016)
async def handle_pin_violation(client, message):
    chat_id = str(message.chat.id)
    if chat_id not in pin_lock:
        return
    try:
        await client.unpin_chat_message(message.chat.id)
    except Exception:
        pass
    try:
        await message.delete()
    except Exception:
        pass
    pinner = message.from_user
    if pinner:
        await apply_lock_penalty(
            client, message, "pin_lock", "تثبيت الرسائل", emojis.pin(),
            target_user=pinner,
            custom_reason="تثبيت الرسائل ممنوع في المجموعة"
        )


# 17. قفل الإشعارات (رسائل الخدمة)
@app.on_message(filters.service & filters.group, group=18880020)
async def handle_service_violation(client: Client, message: Message):
    chat_id = str(message.chat.id)
    if chat_id in service_lock or message.chat.id in service_lock:
        try:
            await message.delete()
        except Exception:
            pass


# 18. قفل الكيبورد (الأزرار الشفافة من الأعضاء غير المشرفين)
@app.on_message(filters.group, group=18880019)
async def handle_keyboard_violation(client: Client, message: Message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if chat_id not in keyboard_lock and message.chat.id not in keyboard_lock:
        return
    if not message.reply_markup:
        return
    user_id = message.from_user.id
    if user_id in (OWNER_ID, zombie_id):
        return
    try:
        if await is_main_developer(user_id) or await is_sub_developer(user_id):
            return
        if await is_group_creator(message.chat.id, user_id) or await is_group_owner(message.chat.id, user_id) or await is_group_admin(message.chat.id, user_id):
            return
    except Exception:
        pass
    try:
        await message.delete()
    except Exception:
        pass


# أوامر القفل والفتح المباشرة للأقفال الخاصة (الاشعارات، الدخول، الاضافة، الكيبورد)
@app.on_message(filters.regex(r"^(\/)?(قفل|تعطيل|فتح|تفعيل)\s+(الاشعارات|الإشعارات|الدخول|الاضافة|الإضافة|الكيبورد)$") & filters.group, group=18880021)
async def handle_special_locks_command(client: Client, message: Message):
    is_subscribed = await checkg_member_status(message.from_user.id if message.from_user else 0, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return

    text = message.text.strip()
    match = re.match(r"^(\/)?(قفل|تعطيل|فتح|تفعيل)\s+(الاشعارات|الإشعارات|الدخول|الاضافة|الإضافة|الكيبورد)$", text)
    if not match:
        return

    action_word = match.group(2)
    target_word = match.group(3)
    is_lock_action = action_word in ("قفل", "تعطيل")

    user_id = message.from_user.id
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    chat_id = str(message.chat.id)
    chat_id_int = message.chat.id

    mapping = {
        "الاشعارات": ("service", service_lock, "الإشعارات", emojis.note()),
        "الإشعارات": ("service", service_lock, "الإشعارات", emojis.note()),
        "الدخول": ("join", join_lock, "الدخول", emojis.member()),
        "الاضافة": ("add", add_lock, "الإضافة", emojis.member()),
        "الإضافة": ("add", add_lock, "الإضافة", emojis.member()),
        "الكيبورد": ("kbd", keyboard_lock, "الكيبورد", emojis.gear()),
    }
    key_slug, proxy, title, icon = mapping[target_word]

    is_currently_locked = (chat_id in proxy or chat_id_int in proxy)

    if is_lock_action:
        if is_currently_locked:
            return await send_already_locked_ui(
                client, message,
                lock_title=title,
                lock_icon=icon,
                punishment_text="قفل وتعطيل",
                scope_text="الجميع",
                unlock_btn_text=f"فتح {title}",
                unlock_callback=f"unlock_simple_{key_slug}_{user_id}",
                user_id=user_id,
            )
        await proxy.set(chat_id, True)
        keyboard = buttons.unlock_direct_markup(f"فتح {title}", f"unlock_simple_{key_slug}_{user_id}")
        return await message.reply_text(
            f"<blockquote><b>{emojis.check()}   تـم قـفـل {title} بـنـجـاح</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> قفل {title} {icon}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> تم القفل والتعطيل بنجاح {emojis.lock()}\n"
            f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}",
            reply_markup=keyboard
        )
    else:  # فتح / تفعيل
        if not is_currently_locked:
            return await message.reply_text(
                f"<blockquote><b>{emojis.info()}   الـقـفـل مـفـتـوح بـالـفـعـل</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} الأمر ⇜</b> فتح {title} {icon}\n"
                f"<b>{emojis.bullet()} الحالة ⇜</b> مسموح ومفعل حالياً {emojis.unlock()}"
            )
        await proxy.delete(chat_id)
        await proxy.delete(chat_id_int)
        return await message.reply_text(
            f"<blockquote><b>{emojis.unlock()}   تـم فـتـح {title} بـنـجـاح</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح {title} {icon}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> تم الفتح والتفعيل بنجاح {emojis.check()}\n"
            f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}"
        )


@app.on_callback_query(filters.regex(r"^unlock_simple_(service|join|add|kbd)_(\d+)$"))
async def unlock_simple_callback(client: Client, callback_query: CallbackQuery):
    target_key = callback_query.matches[0].group(1)
    user_id = int(callback_query.matches[0].group(2))
    if callback_query.from_user.id != user_id:
        return await callback_query.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)

    target_map = {
        "service": (service_lock, "الإشعارات", emojis.note()),
        "join": (join_lock, "الدخول", emojis.member()),
        "add": (add_lock, "الإضافة", emojis.member()),
        "kbd": (keyboard_lock, "الكيبورد", emojis.gear()),
    }
    proxy, title, icon = target_map[target_key]
    chat_id = callback_query.message.chat.id
    await proxy.delete(str(chat_id))
    await proxy.delete(int(chat_id))

    await callback_query.message.edit_text(
        f"<blockquote><b>{emojis.unlock()}   تـم إلـغـاء الـقـفـل</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح {title} {icon}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> مسموح الآن {emojis.check()}\n"
        f"<b>{emojis.bullet()} بواسطة ⇜</b> {callback_query.from_user.mention}"
    )
    await callback_query.answer(f"تم فتح {title} بنجاح {emojis.check()}")


####################################################  نهاية نظام الأقفال المباشرة  ###################################################

@app.on_message(filters.command(["حماية", "الحمايه", "الحماية"], "")& filters.group, group=5451)
async def protection_menu(client, message):
    try:
        global mid
        mid = message.id
        
        # التحقق من الاشتراك
        is_subscribed = await checkg_member_status(message.from_user.id, message)
        if not is_subscribed:
            return False
        
        # التحقق من الصلاحيات
        user_id = message.from_user.id if message.from_user else "None"
        allowed = any([
            await is_group_creator(message.chat.id, user_id),
            await is_group_admin(message.chat.id, user_id),
            await is_group_owner(message.chat.id, user_id),
            await is_main_developer(user_id),
            await is_sub_developer(user_id),
            user_id in [OWNER_ID, zombie_id],
        ])

        if not allowed:
            return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n{emojis.check_short()}")

        user_id_int = message.from_user.id
        chat_username = f"@{message.chat.username}" if message.chat.username else "لا يوجد"
        chat_info = (
            f"<blockquote><b>{emojis.shield()}  إعـدادات حـمـايـة الـمـجـمـوعـة</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} المجموعة ⇜</b> {message.chat.title}\n"
            f"<b>{emojis.bullet()} الايدي ⇜</b> <code>{message.chat.id}</code>\n"
            f"<b>{emojis.bullet()} المعرف ⇜</b> {chat_username}\n\n"
            f"<blockquote>اختر من الخيارات بالأسفل للتحكم في الأقفال والإعدادات {emojis.down()}</blockquote>"
        )

        rich_on = await db.is_rich_media()
        if rich_on:
            try:
                rich_blocks = [
                    types.InputRichBlockBlockQuotation(
                        blocks=[
                            types.InputRichBlockParagraph(
                                text=[
                            types.RichTextCustomEmoji(str(emojis.IDS.SHIELD), "🛡"),
                            "   إعـدادات حـمـايـة الـمـجـمـوعـة",
                        ]
                            )
                        ]
                    ),
                    types.InputRichBlockParagraph(
                        text=[
                            types.RichTextCustomEmoji(str(emojis.IDS.ADMIN), "👥"),
                            "   ",
                            types.RichTextBold("المجموعة ⇜ "),
                            f"{message.chat.title}",
                        ]
                    ),
                    types.InputRichBlockParagraph(
                        text=[
                            types.RichTextCustomEmoji(str(emojis.IDS.GLOBE), "🌐"),
                            "   ",
                            types.RichTextBold("المعرف ⇜ "),
                            chat_username,
                        ]
                    ),
                    types.InputRichBlockButtons(
                        buttons=[
                            types.RichMessageButton(
                                text=[types.RichTextCustomEmoji(str(emojis.IDS.SHIELD), "🛡"), "  حمايه المجموعة"],
                                callback_data=f"hemm {user_id_int}",
                                style=ButtonStyle.PRIMARY,
                            ),
                            types.RichMessageButton(
                                text=[types.RichTextCustomEmoji(str(emojis.IDS.LOCK), "🔒"), "  القفل والفتح"],
                                callback_data=f"menu_locks_{user_id_int}",
                                style=ButtonStyle.PRIMARY,
                            ),
                        ]
                    ),
                    types.InputRichBlockButtons(
                        buttons=[
                            types.RichMessageButton(
                                text=[types.RichTextCustomEmoji(str(emojis.IDS.MUSIC), "🎵"), "  الميوزك"],
                                callback_data=f"menu_music_{user_id_int}",
                                style=ButtonStyle.PRIMARY,
                            ),
                            types.RichMessageButton(
                                text=[types.RichTextCustomEmoji(str(emojis.IDS.MIC), "📞"), "  المكالمات"],
                                callback_data=f"menu_calls_{user_id_int}",
                                style=ButtonStyle.PRIMARY,
                            ),
                        ]
                    ),
                    types.InputRichBlockButtons(
                        buttons=[
                            types.RichMessageButton(
                                text=[types.RichTextCustomEmoji(str(emojis.BTN.CLOSE), "❌"), "  إغلاق"],
                                callback_data=f"close_{user_id_int}",
                                style=ButtonStyle.DANGER,
                            )
                        ]
                    ),
                ]
                return await client.send_rich_message(
                    chat_id=message.chat.id,
                    rich_message=types.InputRichMessage(blocks=rich_blocks),
                )
            except Exception as e:
                print(f"[protection_menu] Rich Error: {e}")

        # إنشاء لوحة المفاتيح بـ 4 أزرار رئيسية
        keyboard = InlineKeyboardMarkup([
            [
                buttons.smart_btn("حمايه المجموعة", callback_data=f"hemm {user_id_int}", icon_id=emojis.IDS.SHIELD, fallback_emoji=emojis.STATUS.ADMIN, style=ButtonStyle.PRIMARY),
                buttons.smart_btn("القفل والفتح", callback_data=f"menu_locks_{user_id_int}", icon_id=emojis.IDS.LOCK, fallback_emoji=emojis.STATUS.LOCK, style=ButtonStyle.PRIMARY),
            ],
            [
                buttons.smart_btn("الميوزك", callback_data=f"menu_music_{user_id_int}", icon_id=emojis.IDS.MUSIC, fallback_emoji="🎵", style=ButtonStyle.PRIMARY),
                buttons.smart_btn("المكالمات", callback_data=f"menu_calls_{user_id_int}", icon_id=emojis.IDS.MIC, fallback_emoji="📞", style=ButtonStyle.PRIMARY),
            ],
            [buttons.close(f"close_{user_id_int}")]
        ])
        
        await message.reply_text(chat_info, reply_markup=keyboard)
        
    except Exception as e:
        print(f"Error in protection_menu: {str(e)}")
        await message.reply_text("حدث خطأ أثناء تحميل القائمة، يرجى المحاولة لاحقاً")


# تعريف أسماء أنواع القفل
LOCK_NAMES = {
    'dardasha': 'الدردشة',
    'mutaharek': 'المتحركات',
    'videoo': 'الفيديو',
    'photo_lock': 'الصور',
    'sticker_lock': 'الملصقات',
    'tawgeh': 'التوجيه',
    'mentionn': 'المنشن',
    'channel_lock': 'القنوات',
    'link_lock': 'الروابط',
    'swear_lock': 'السب',
    'english_lock': 'الانجليزي',
    'numbers_lock': 'الارقام',
    'emoji_lock': 'الايموجي',
    'custom_emoji_lock': 'الايموجي المميز',
    'clash_lock': 'الكلايش',
    'nsfw_lock': 'الاباحي',
    'edit_lock': 'التعديل',
    'flood_lock': 'التكرار',
    'story_lock': 'الاستوري',
    'kufan_lock': 'الكفران',
    'sectarian_lock': 'الطائفية',
    'persian_lock': 'الفارسية',
    'arabic_lock': 'العربية',
    'audio_lock': 'الصوت',
    'bots_lock': 'البوتات',
    'document_lock': 'الملفات',
    'contact_lock': 'الجهات',
    'slash_lock': 'الشارحة',
    'spoiler_lock': 'التشويش',
    'game_lock': 'الالعاب',
    'edit_media_lock': 'تعديل الميديا',
    'pin_lock': 'التثبيت',
}

@app.on_callback_query(filters.regex(r"^(?:hemm (\d+)|hemm_p_(\d+)_(\d+))$"))
async def protection_settings(client, q: CallbackQuery, target_user_id: int = None):
    try:
        user_id = target_user_id
        page = 1
        if user_id is None:
            if q.matches and q.matches[0].groups():
                g = q.matches[0].groups()
                if g[0]:
                    user_id = int(g[0])
                    page = 1
                elif len(g) >= 3 and g[1] and g[2]:
                    page = int(g[1])
                    user_id = int(g[2])
                else:
                    user_id = q.from_user.id
            else:
                user_id = q.from_user.id
        
        if user_id != q.from_user.id:
            return await q.answer(f"{emojis.STATUS.WARNING} ليس لديك الصلاحية!", show_alert=True)
        
        btns = []
        row = []
        punish_map = {"restrict": "مسح", "mute": "كتم", "ban": "طرد"}

        items_list = list(LOCK_NAMES.items())
        per_page = 8
        total_pages = (len(items_list) + per_page - 1) // per_page
        page = max(1, min(page, total_pages))
        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page
        current_page_items = items_list[start_idx:end_idx]

        rich_on = await db.is_rich_media()
        if rich_on:
            try:
                rich_blocks = [
                    types.InputRichBlockBlockQuotation(
                        blocks=[
                            types.InputRichBlockParagraph(
                                text=[
                                    types.RichTextCustomEmoji(str(emojis.IDS.SHIELD), "🛡"),
                                    f"   إعـدادات الـحـمـايـة والـقـفـل ({page}/{total_pages})",
                                ]
                            )
                        ]
                    ),
                    types.InputRichBlockParagraph(
                        text=[
                            types.RichTextCustomEmoji(str(emojis.IDS.CHECK), "✅"),
                            "   ",
                            types.RichTextBold("مفعل (أخضر) ⇜ "),
                            "القفل شغال في المجموعة",
                        ]
                    ),
                    types.InputRichBlockParagraph(
                        text=[
                            types.RichTextCustomEmoji(str(emojis.IDS.CROSS), "❌"),
                            "   ",
                            types.RichTextBold("معطل (أحمر) ⇜ "),
                            "القفل متوقف ومسموح به",
                        ]
                    ),
                ]

                rich_row = []
                for lock_id, lock_name in current_page_items:
                    lock_var = globals().get(lock_id, {})
                    chat_id = str(q.message.chat.id)
                    is_active = chat_id in lock_var
                    btn_style = ButtonStyle.SUCCESS if is_active else ButtonStyle.DANGER
                    icon_id = str(emojis.IDS.CHECK) if is_active else str(emojis.IDS.CROSS)
                    fallback = "✅" if is_active else "❌"

                    if is_active:
                        val = lock_var[chat_id]
                        punishment = ""
                        if isinstance(val, dict):
                            punishment = val.get("punishment", "")
                        elif isinstance(val, (list, tuple)) and len(val) >= 1:
                            punishment = val[0]

                        punish_ar = punish_map.get(punishment, punishment)
                        punish_str = f" ({punish_ar})" if punish_ar else ""
                        btn_text = f"{lock_name}{punish_str}"
                        cb_data = f"unlock_{lock_id}_{user_id}"
                    else:
                        btn_text = f"{lock_name}"
                        cb_data = f"lock_{lock_id}_{user_id}"

                    rich_row.append(
                        types.RichMessageButton(
                            text=[types.RichTextCustomEmoji(icon_id, fallback), f"  {btn_text}"],
                            callback_data=cb_data,
                            style=btn_style,
                        )
                    )
                    if len(rich_row) == 2:
                        rich_blocks.append(types.InputRichBlockButtons(buttons=rich_row))
                        rich_row = []

                if rich_row:
                    rich_blocks.append(types.InputRichBlockButtons(buttons=rich_row))

                nav_rich = []
                if page > 1:
                    nav_rich.append(
                        types.RichMessageButton(
                            text=[types.RichTextCustomEmoji(str(emojis.IDS.PREV), "◀"), f"  السابق ({page-1})"],
                            callback_data=f"hemm_p_{page-1}_{user_id}",
                            style=ButtonStyle.PRIMARY,
                        )
                    )
                if page < total_pages:
                    nav_rich.append(
                        types.RichMessageButton(
                            text=[types.RichTextCustomEmoji(str(emojis.IDS.NEXT), "▶"), f"  التالي ({page+1})"],
                            callback_data=f"hemm_p_{page+1}_{user_id}",
                            style=ButtonStyle.PRIMARY,
                        )
                    )
                if nav_rich:
                    rich_blocks.append(types.InputRichBlockButtons(buttons=nav_rich))

                rich_blocks.append(
                    types.InputRichBlockButtons(
                        buttons=[
                            types.RichMessageButton(
                                text=[types.RichTextCustomEmoji(str(emojis.IDS.BACK), "↩"), "  رجوع للقائمة الرئيسية"],
                                callback_data=f"back_main_{user_id}",
                                style=ButtonStyle.PRIMARY,
                            )
                        ]
                    )
                )

                return await buttons.update_rich_message(
                    client, q.message, types.InputRichMessage(blocks=rich_blocks), callback_query=q
                )
            except Exception as e:
                print(f"[protection_settings] Rich Error: {e}")

        # إنشاء أزرار لأنواع الحماية على صفين (عمودين)
        for lock_id, lock_name in current_page_items:
            lock_var = globals().get(lock_id, {})
            chat_id = str(q.message.chat.id)
            is_active = chat_id in lock_var
            btn_style = ButtonStyle.SUCCESS if is_active else ButtonStyle.DANGER
            icon_id = emojis.IDS.CHECK if is_active else emojis.IDS.CROSS
            
            if is_active:
                val = lock_var[chat_id]
                punishment = ""
                if isinstance(val, dict):
                    punishment = val.get("punishment", "")
                elif isinstance(val, (list, tuple)) and len(val) >= 1:
                    punishment = val[0]
                
                punish_ar = punish_map.get(punishment, punishment)
                punish_str = f" ({punish_ar})" if punish_ar else ""
                btn_text = f"{lock_name}{punish_str}"
                callback_data = f"unlock_{lock_id}_{user_id}"
            else:
                btn_text = f"{lock_name}"
                callback_data = f"lock_{lock_id}_{user_id}"
            
            row.append(InlineKeyboardButton(btn_text, callback_data=callback_data, style=btn_style, icon_custom_emoji_id=icon_id))
            if len(row) == 2:
                btns.append(row)
                row = []
        
        if row:
            btns.append(row)

        nav_inline = []
        if page > 1:
            nav_inline.append(buttons.smart_btn(f"السابق ({page-1})", callback_data=f"hemm_p_{page-1}_{user_id}", icon_id=emojis.IDS.PREV, fallback_emoji="◀", style=ButtonStyle.PRIMARY))
        if page < total_pages:
            nav_inline.append(buttons.smart_btn(f"التالي ({page+1})", callback_data=f"hemm_p_{page+1}_{user_id}", icon_id=emojis.IDS.NEXT, fallback_emoji="▶", style=ButtonStyle.PRIMARY))
        if nav_inline:
            btns.append(nav_inline)

        # إضافة زر الرجوع
        btns.append([buttons.back(f"back_main_{user_id}")])
        
        # تحرير الرسالة مع الأزرار الجديدة
        text = (
            f"<blockquote><b>{emojis.shield()}  إعـدادات الـحـمـايـة والـقـفـل</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} {emojis.check()} :</b> تعني أن القفل <b>مفعل</b>\n"
            f"<b>{emojis.bullet()} {emojis.cross()} :</b> تعني أن القفل <b>معطل</b>\n\n"
            f"<blockquote>اضغط على أي قفل لتفعيله واختيار العقوبة، أو للتعطيل المباشر {emojis.down()}</blockquote>"
        )
        try:
            await q.message.edit_text(
                text,
                reply_markup=InlineKeyboardMarkup(btns)
            )
        except Exception as edit_err:
            if "MESSAGE_NOT_MODIFIED" in str(edit_err):
                pass
            else:
                raise edit_err
            
    except Exception as e:
        print(f"Error in protection_settings: {str(e)}")
        await q.answer("حدث خطأ أثناء تحميل الإعدادات", show_alert=True)


@app.on_callback_query(filters.regex("^lock_(\\w+)_(\\d+)$"))
async def lock_item_menu(client, q: CallbackQuery):
    try:
        lock_id = q.matches[0].group(1)
        user_id = int(q.matches[0].group(2))
        
        if user_id != q.from_user.id:
            return await q.answer(f"{emojis.STATUS.WARNING} ليس لديك الصلاحية!", show_alert=True)
            
        lock_name = LOCK_NAMES.get(lock_id, lock_id)

        rich_on = await db.is_rich_media()
        if rich_on:
            try:
                rich_blocks = [
                    types.InputRichBlockBlockQuotation(
                        blocks=[
                            types.InputRichBlockParagraph(
                                text=[
                                    types.RichTextCustomEmoji(str(emojis.IDS.LOCK), "🔒"),
                                    f"   إعدادات قفل {lock_name}",
                                ]
                            )
                        ]
                    ),
                    types.InputRichBlockParagraph(
                        text=[
                            types.RichTextCustomEmoji(str(emojis.IDS.INFO), "ℹ️"),
                            "   ",
                            types.RichTextBold("الإجراء ⇜ "),
                            "اختر نوع العقوبة المطلوبة عند المخالفة",
                        ]
                    ),
                    types.InputRichBlockButtons(
                        buttons=[
                            types.RichMessageButton(
                                text=[types.RichTextCustomEmoji(str(emojis.IDS.DELETE), "🗑"), "  مسح الرسالة"],
                                callback_data=f"set_restrict_{lock_id}_{user_id}",
                                style=ButtonStyle.PRIMARY,
                            ),
                            types.RichMessageButton(
                                text=[types.RichTextCustomEmoji(str(emojis.IDS.MUTE), "🔇"), "  كتم العضو"],
                                callback_data=f"set_mute_{lock_id}_{user_id}",
                                style=ButtonStyle.PRIMARY,
                            ),
                        ]
                    ),
                    types.InputRichBlockButtons(
                        buttons=[
                            types.RichMessageButton(
                                text=[types.RichTextCustomEmoji(str(emojis.IDS.BAN), "🚫"), "  طرد من المجموعة"],
                                callback_data=f"set_ban_{lock_id}_{user_id}",
                                style=ButtonStyle.DANGER,
                            ),
                            types.RichMessageButton(
                                text=[types.RichTextCustomEmoji(str(emojis.IDS.BACK), "↩"), "  رجوع"],
                                callback_data=f"hemm {user_id}",
                                style=ButtonStyle.DEFAULT,
                            ),
                        ]
                    ),
                ]
                return await buttons.update_rich_message(
                    client, q.message, types.InputRichMessage(blocks=rich_blocks), callback_query=q
                )
            except Exception as e:
                print(f"[lock_item_menu] Rich Error: {e}")
        
        # إنشاء أزرار خيارات العقوبة
        keyboard = InlineKeyboardMarkup([
            [
                buttons.delete_btn(f"set_restrict_{lock_id}_{user_id}", text="مسح"),
                buttons.mute_btn(f"set_mute_{lock_id}_{user_id}", text="كتم"),
                buttons.ban_btn(f"set_ban_{lock_id}_{user_id}", text="طرد"),
            ],
            [buttons.back(f"hemm {user_id}", style=ButtonStyle.DANGER)]
        ])
        
        try:
            await q.message.edit_text(
                f"<blockquote><b>{emojis.lock()}  إعدادات قفل {lock_name}</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} الإجراء ⇜</b> اختر نوع العقوبة المطلوبة عند المخالفة {emojis.down()}",
                reply_markup=keyboard
            )
        except Exception as edit_err:
            if "MESSAGE_NOT_MODIFIED" in str(edit_err):
                pass
            else:
                raise edit_err
        
    except Exception as e:
        print(f"Error in lock_item_menu: {str(e)}")
        await q.answer("حدث خطأ أثناء تحميل الخيارات", show_alert=True)


@app.on_callback_query(filters.regex("^unlock_(\\w+)_(\\d+)$"))
async def unlock_item(client, q: CallbackQuery):
    try:
        lock_id = q.matches[0].group(1)
        user_id = int(q.matches[0].group(2))
        chat_id = str(q.message.chat.id)
        
        if user_id != q.from_user.id:
            return await q.answer(f"{emojis.STATUS.WARNING} ليس لديك الصلاحية!", show_alert=True)
            
        lock_var = globals().get(lock_id)
        if lock_var is None:
            return await q.answer(f"{emojis.STATUS.WARNING} نوع الحماية غير معروف!", show_alert=True)
            
        # إزالة القفل إذا كان موجوداً
        if chat_id in lock_var:
            await remove_group_lock(chat_id, lock_id)
            
        await q.answer(f"✅ تم فتح {LOCK_NAMES.get(lock_id, lock_id)}", show_alert=True)
        await protection_settings(client, q, target_user_id=user_id)
        
    except Exception as e:
        print(f"Error in unlock_item: {str(e)}")
        await q.answer("حدث خطأ أثناء فتح الحماية", show_alert=True)


@app.on_callback_query(filters.regex("^set_(mute|restrict|ban)_(\\w+)_(\\d+)$"))
async def set_punishment(client, q: CallbackQuery):
    try:
        punishment = q.matches[0].group(1)
        lock_id = q.matches[0].group(2)
        user_id = int(q.matches[0].group(3))
        
        if user_id != q.from_user.id:
            return await q.answer(f"{emojis.STATUS.WARNING} ليس لديك الصلاحية!", show_alert=True)
            
        lock_var = globals().get(lock_id)
        if lock_var is None:
            return await q.answer(f"{emojis.STATUS.WARNING} نوع الحماية غير معروف!", show_alert=True)
        
        punish_names = {"restrict": "مسح الرسالة", "mute": "كتم العضو", "ban": "طرد من المجموعة"}
        punish_label = punish_names.get(punishment, punishment)

        rich_on = await db.is_rich_media()
        if rich_on:
            try:
                rich_blocks = [
                    types.InputRichBlockBlockQuotation(
                        blocks=[
                            types.InputRichBlockParagraph(
                                text=[
                                    types.RichTextCustomEmoji(str(emojis.IDS.SHIELD), "🛡"),
                                    f"   نـطـاق الـعـقـوبـة ‹ {LOCK_NAMES.get(lock_id, lock_id)} ›",
                                ]
                            )
                        ]
                    ),
                    types.InputRichBlockParagraph(
                        text=[
                            types.RichTextCustomEmoji(str(emojis.IDS.DELETE), "🗑"),
                            "   ",
                            types.RichTextBold("العقوبة ⇜ "),
                            f"{punish_label}",
                        ]
                    ),
                    types.InputRichBlockParagraph(
                        text=[
                            types.RichTextCustomEmoji(str(emojis.IDS.INFO), "ℹ️"),
                            "   ",
                            types.RichTextBold("المطلوب ⇜ "),
                            "حدد من ستطبق عليه العقوبة أدناه",
                        ]
                    ),
                    types.InputRichBlockButtons(
                        buttons=[
                            types.RichMessageButton(
                                text=[types.RichTextCustomEmoji(str(emojis.IDS.GLOBE), "🌐"), "  الكل (بما فيهم المشرفين)"],
                                callback_data=f"confirm_{lock_id}_{punishment}_all_{user_id}",
                                style=ButtonStyle.DANGER,
                            ),
                            types.RichMessageButton(
                                text=[types.RichTextCustomEmoji(str(emojis.IDS.MEMBER), "👤"), "  الأعضاء فقط"],
                                callback_data=f"confirm_{lock_id}_{punishment}_members_{user_id}",
                                style=ButtonStyle.PRIMARY,
                            ),
                        ]
                    ),
                    types.InputRichBlockButtons(
                        buttons=[
                            types.RichMessageButton(
                                text=[types.RichTextCustomEmoji(str(emojis.IDS.BACK), "↩"), "  رجوع"],
                                callback_data=f"lock_{lock_id}_{user_id}",
                                style=ButtonStyle.DEFAULT,
                            )
                        ]
                    ),
                ]
                return await buttons.update_rich_message(
                    client, q.message, types.InputRichMessage(blocks=rich_blocks), callback_query=q
                )
            except Exception as e:
                print(f"[set_punishment] Rich Error: {e}")
        
        # عرض خيارات النطاق
        keyboard = InlineKeyboardMarkup([
            [buttons.smart_btn("الكل (بما فيهم المشرفين)", callback_data=f"confirm_{lock_id}_{punishment}_all_{user_id}", style=ButtonStyle.DANGER)],
            [buttons.smart_btn("الأعضاء فقط", callback_data=f"confirm_{lock_id}_{punishment}_members_{user_id}", style=ButtonStyle.PRIMARY)],
            [buttons.back(f"lock_{lock_id}_{user_id}", style=ButtonStyle.SUCCESS)]
        ])
        
        try:
            await q.message.edit_text(
                f"<blockquote><b>{emojis.shield()}  نـطـاق الـعـقـوبـة ‹ {LOCK_NAMES.get(lock_id, lock_id)} ›</b></blockquote>\n\n"
                f"<b>{emojis.bullet()} العقوبة ⇜</b> {punish_label}\n"
                f"<b>{emojis.bullet()} المطلوب ⇜</b> حدد من ستطبق عليه العقوبة {emojis.down()}",
                reply_markup=keyboard
            )
        except Exception as edit_err:
            if "MESSAGE_NOT_MODIFIED" in str(edit_err):
                pass
            else:
                raise edit_err
            
    except Exception as e:
        print(f"Error in set_punishment: {str(e)}")
        await q.answer("حدث خطأ أثناء تعيين العقوبة", show_alert=True)


@app.on_callback_query(filters.regex(rf"^confirm_({'|'.join(LOCK_NAMES.keys())})_(mute|restrict|ban)_(all|members)_(\d+)$"))
async def confirm_lock_settings(client, q: CallbackQuery):
    try:
        lock_id = q.matches[0].group(1)
        punishment = q.matches[0].group(2)
        scope = q.matches[0].group(3)
        user_id = int(q.matches[0].group(4))
        chat_id = str(q.message.chat.id)
        
        if user_id != q.from_user.id:
            return await q.answer(f"{emojis.STATUS.WARNING} ليس لديك الصلاحية!", show_alert=True)
            
        lock_var = globals().get(lock_id)
        if lock_var is None:
            return await q.answer(f"{emojis.STATUS.WARNING} نوع الحماية غير معروف!", show_alert=True)
        
        # تطبيق الإعدادات
        await set_group_lock(chat_id, lock_id, [punishment, scope])
        
        punish_names = {"restrict": "مسح", "mute": "كتم", "ban": "طرد"}
        punish_name = punish_names.get(punishment, punishment)
        scope_name = "الكل (مع المشرفين)" if scope == "all" else "الأعضاء فقط"
        
        # إرسال تأكيد للمستخدم عبر تنبيه التيليجرام
        await q.answer(
            f"✅ تم تفعيل قفل {LOCK_NAMES.get(lock_id, lock_id)}\n"
            f"• العقوبة: {punish_name}\n"
            f"• النطاق: {scope_name}",
            show_alert=True
        )
        
        # العودة إلى قائمة الإعدادات
        await protection_settings(client, q, target_user_id=user_id)
        
    except Exception as e:
        print(f"Error in confirm_lock_settings: {str(e)}")
        await q.answer("حدث خطأ أثناء تأكيد الإعدادات", show_alert=True)


# القائمة الرئيسية
@app.on_callback_query(filters.regex(r"^back_main_(\d+)$"))
async def back_to_main(client, q: CallbackQuery):
    try:
        user_id = int(q.matches[0].group(1))
        if user_id != q.from_user.id:
            return await q.answer(f"{emojis.warning()} ليس لديك الصلاحية!", show_alert=True)
            
        chat_username = f"@{q.message.chat.username}" if q.message.chat.username else "لا يوجد"
        rich_on = await db.is_rich_media()
        if rich_on:
            try:
                rich_blocks = [
                    types.InputRichBlockBlockQuotation(
                        blocks=[
                            types.InputRichBlockParagraph(
                                text=[
                            types.RichTextCustomEmoji(str(emojis.IDS.SHIELD), "🛡"),
                            "   إعـدادات حـمـايـة الـمـجـمـوعـة",
                        ]
                            )
                        ]
                    ),
                    types.InputRichBlockParagraph(
                        text=[
                            types.RichTextCustomEmoji(str(emojis.IDS.ADMIN), "👥"),
                            "   ",
                            types.RichTextBold("المجموعة ⇜ "),
                            f"{q.message.chat.title}",
                        ]
                    ),
                    types.InputRichBlockParagraph(
                        text=[
                            types.RichTextCustomEmoji(str(emojis.IDS.GLOBE), "🌐"),
                            "   ",
                            types.RichTextBold("المعرف ⇜ "),
                            chat_username,
                        ]
                    ),
                    types.InputRichBlockButtons(
                        buttons=[
                            types.RichMessageButton(
                                text=[types.RichTextCustomEmoji(str(emojis.IDS.SHIELD), "🛡"), "  حمايه المجموعة"],
                                callback_data=f"hemm {user_id}",
                                style=ButtonStyle.PRIMARY,
                            ),
                            types.RichMessageButton(
                                text=[types.RichTextCustomEmoji(str(emojis.IDS.LOCK), "🔒"), "  القفل والفتح"],
                                callback_data=f"menu_locks_{user_id}",
                                style=ButtonStyle.PRIMARY,
                            ),
                        ]
                    ),
                    types.InputRichBlockButtons(
                        buttons=[
                            types.RichMessageButton(
                                text=[types.RichTextCustomEmoji(str(emojis.IDS.MUSIC), "🎵"), "  الميوزك"],
                                callback_data=f"menu_music_{user_id}",
                                style=ButtonStyle.PRIMARY,
                            ),
                            types.RichMessageButton(
                                text=[types.RichTextCustomEmoji(str(emojis.IDS.MIC), "📞"), "  المكالمات"],
                                callback_data=f"menu_calls_{user_id}",
                                style=ButtonStyle.PRIMARY,
                            ),
                        ]
                    ),
                    types.InputRichBlockButtons(
                        buttons=[
                            types.RichMessageButton(
                                text=[types.RichTextCustomEmoji(str(emojis.BTN.CLOSE), "❌"), "  إغلاق"],
                                callback_data=f"close_{user_id}",
                                style=ButtonStyle.DANGER,
                            )
                        ]
                    ),
                ]
                return await buttons.update_rich_message(
                    client, q.message, types.InputRichMessage(blocks=rich_blocks), callback_query=q
                )
            except Exception as e:
                print(f"[back_to_main] Rich Error: {e}")

        keyboard = InlineKeyboardMarkup([
            [
                buttons.smart_btn("حمايه المجموعة", callback_data=f"hemm {user_id}", icon_id=emojis.IDS.SHIELD, fallback_emoji=emojis.STATUS.ADMIN, style=ButtonStyle.PRIMARY),
                buttons.smart_btn("القفل والفتح", callback_data=f"menu_locks_{user_id}", icon_id=emojis.IDS.LOCK, fallback_emoji=emojis.STATUS.LOCK, style=ButtonStyle.PRIMARY),
            ],
            [
                buttons.smart_btn("الميوزك", callback_data=f"menu_music_{user_id}", icon_id=emojis.IDS.MUSIC, fallback_emoji="🎵", style=ButtonStyle.PRIMARY),
                buttons.smart_btn("المكالمات", callback_data=f"menu_calls_{user_id}", icon_id=emojis.IDS.MIC, fallback_emoji="📞", style=ButtonStyle.PRIMARY),
            ],
            [buttons.close(f"close_{user_id}")],
        ])
        
        chat_info = (
            f"<blockquote><b>{emojis.shield()}  إعـدادات حـمـايـة الـمـجـمـوعـة</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} المجموعة ⇜</b> {q.message.chat.title}\n"
            f"<b>{emojis.bullet()} الايدي ⇜</b> <code>{q.message.chat.id}</code>\n"
            f"<b>{emojis.bullet()} المعرف ⇜</b> {chat_username}\n\n"
            f"<blockquote>اختر من الخيارات بالأسفل للتحكم في الأقفال والإعدادات {emojis.down()}</blockquote>"
        )
        try:
            await q.message.edit_text(
                chat_info,
                reply_markup=keyboard
            )
        except Exception as edit_err:
            if "MESSAGE_NOT_MODIFIED" in str(edit_err):
                pass
            else:
                raise edit_err
    except Exception as e:
        print(f"Error in back_to_main: {e}")
        await q.answer("حدث خطأ أثناء العودة للقائمة", show_alert=True)


# بناء لوحة أزرار القفل والفتح التفاعلية
async def build_locks_menu(client: Client, chat_id: int, user_id: int):
    chat_id_str = str(chat_id)
    chat_id_int = int(chat_id)

    # 1. التاك
    tag_active = (chat_id_int not in tag_lock and chat_id_str not in tag_lock)

    # 2. الايدي
    id_active = not await is_locked(chat_id, "id_lock")

    # 3. صورتي
    sorty_active = not await is_locked(chat_id, "sorty_lock")

    # 4. الهمسة
    hamssa_active = not db.hamssa.get_data(chat_id_str) and not db.hamssa.get_data(chat_id_int)

    # 5. الرفع
    promo_active = (chat_id_int not in promotion_lock and chat_id_str not in promotion_lock)

    # 6. الردود
    try:
        from zombie.plugins.rdod import redod
        redod_active = (chat_id_int not in redod and chat_id_str not in redod)
    except Exception:
        redod_active = True

    # 7. اطردني
    kickme_active = not await is_locked(chat_id, "kickme_lock")

    # 8. الترحيب
    w_data = db.welcome.get_data(chat_id_str) or db.welcome.get_data(chat_id_int) or {}
    welcome_active = w_data.get("enabled", True)

    # 9. المغادرة
    l_data = db.leave_data.get_data(chat_id_str) or db.leave_data.get_data(chat_id_int) or {}
    leave_active = l_data.get("enabled", True)

    # 10. البنك
    bank_active = not await is_locked(chat_id, "bank_lock")

    # 11. التشغيل
    play_active = not await is_locked(chat_id, "play_lock")

    # 12. الايدي بالصورة
    id_photo_active = bool(await is_locked(chat_id, "id_photo_lock"))

    # 13. الاشعارات
    service_active = (chat_id_int not in service_lock and chat_id_str not in service_lock)

    # 14. الدخول
    join_active = (chat_id_int not in join_lock and chat_id_str not in join_lock)

    # 15. الاضافة
    add_active = (chat_id_int not in add_lock and chat_id_str not in add_lock)

    # 16. الكيبورد
    keyboard_active = (chat_id_int not in keyboard_lock and chat_id_str not in keyboard_lock)

    def _btn(name: str, key: str, is_active: bool):
        status_txt = "مفعل" if is_active else "معطل"
        btn_style = ButtonStyle.SUCCESS if is_active else ButtonStyle.DANGER
        icon_id = emojis.IDS.CHECK if is_active else emojis.IDS.CROSS
        return InlineKeyboardButton(
            text=f"{name} : {status_txt}",
            callback_data=f"tog_{key}_{user_id}",
            style=btn_style,
            icon_custom_emoji_id=icon_id
        )

    keyboard = InlineKeyboardMarkup([
        [_btn("التاك", "tag", tag_active), _btn("الايدي", "id", id_active)],
        [_btn("صورتي", "sorty", sorty_active), _btn("الهمسة", "hamssa", hamssa_active)],
        [_btn("الرفع", "promo", promo_active), _btn("الردود", "redod", redod_active)],
        [_btn("اطردني", "kickme", kickme_active), _btn("الترحيب", "welcome", welcome_active)],
        [_btn("المغادرة", "leave", leave_active), _btn("البنك", "bank", bank_active)],
        [_btn("التشغيل", "play", play_active), _btn("ايدي بالصورة", "idphoto", id_photo_active)],
        [_btn("الاشعارات", "service", service_active), _btn("الدخول", "join", join_active)],
        [_btn("الاضافة", "add", add_active), _btn("الكيبورد", "kbd", keyboard_active)],
        [
            buttons.back(f"back_main_{user_id}"),
            buttons.close(f"close_{user_id}")
        ]
    ])

    text = (
        f"╭─── <b><blockquote>{emojis.lock()} لوحة إعدادات القفل والفتح</blockquote></b>\n\n"
        f"<b>{emojis.bullet()} {emojis.check()} مفعل (أخضر) ⇜</b> الميزة متاحة وشغالة في المجموعة\n"
        f"<b>{emojis.bullet()} {emojis.cross()} معطل (أحمر) ⇜</b> الميزة مقفولة ومعطلة حالياً\n\n"
        f"<blockquote>اضغط على أي زر لتفعيله أو تعطيله فورياً {emojis.down()}</blockquote>"
    )
    return text, keyboard


async def build_locks_rich_menu(client: Client, chat_id: int, user_id: int, page: int = 1) -> types.InputRichMessage:
    chat_id_str = str(chat_id)
    chat_id_int = int(chat_id)

    tag_active = (chat_id_int not in tag_lock and chat_id_str not in tag_lock)
    id_active = not await is_locked(chat_id, "id_lock")
    sorty_active = not await is_locked(chat_id, "sorty_lock")
    hamssa_active = not db.hamssa.get_data(chat_id_str) and not db.hamssa.get_data(chat_id_int)
    promo_active = (chat_id_int not in promotion_lock and chat_id_str not in promotion_lock)
    try:
        from zombie.plugins.rdod import redod
        redod_active = (chat_id_int not in redod and chat_id_str not in redod)
    except Exception:
        redod_active = True
    kickme_active = not await is_locked(chat_id, "kickme_lock")
    w_data = db.welcome.get_data(chat_id_str) or db.welcome.get_data(chat_id_int) or {}
    welcome_active = w_data.get("enabled", True)
    l_data = db.leave_data.get_data(chat_id_str) or db.leave_data.get_data(chat_id_int) or {}
    leave_active = l_data.get("enabled", True)
    bank_active = not await is_locked(chat_id, "bank_lock")
    play_active = not await is_locked(chat_id, "play_lock")
    id_photo_active = bool(await is_locked(chat_id, "id_photo_lock"))
    service_active = (chat_id_int not in service_lock and chat_id_str not in service_lock)
    join_active = (chat_id_int not in join_lock and chat_id_str not in join_lock)
    add_active = (chat_id_int not in add_lock and chat_id_str not in add_lock)
    keyboard_active = (chat_id_int not in keyboard_lock and chat_id_str not in keyboard_lock)

    items = [
        ("التاك", "tag", tag_active),
        ("الايدي", "id", id_active),
        ("صورتي", "sorty", sorty_active),
        ("الهمسة", "hamssa", hamssa_active),
        ("الرفع", "promo", promo_active),
        ("الردود", "redod", redod_active),
        ("اطردني", "kickme", kickme_active),
        ("الترحيب", "welcome", welcome_active),
        ("المغادرة", "leave", leave_active),
        ("البنك", "bank", bank_active),
        ("التشغيل", "play", play_active),
        ("ايدي بالصورة", "idphoto", id_photo_active),
        ("الاشعارات", "service", service_active),
        ("الدخول", "join", join_active),
        ("الاضافة", "add", add_active),
        ("الكيبورد", "kbd", keyboard_active),
    ]

    per_page = 8
    total_pages = (len(items) + per_page - 1) // per_page
    page = max(1, min(page, total_pages))
    start_idx = (page - 1) * per_page
    current_items = items[start_idx : start_idx + per_page]

    blocks = [
        types.InputRichBlockBlockQuotation(
            blocks=[
                types.InputRichBlockParagraph(
                    text=[
                        types.RichTextCustomEmoji(str(emojis.IDS.LOCK), "🔒"),
                        f"   لوحة إعدادات القفل والفتح ({page}/{total_pages})",
                    ]
                )
            ]
        ),
        types.InputRichBlockParagraph(
            text=[
                types.RichTextCustomEmoji(str(emojis.IDS.CHECK), "✅"),
                "   ",
                types.RichTextBold("مفعل (أخضر) ⇜ "),
                "الميزة متاحة وشغالة في المجموعة",
            ]
        ),
        types.InputRichBlockParagraph(
            text=[
                types.RichTextCustomEmoji(str(emojis.IDS.CROSS), "❌"),
                "   ",
                types.RichTextBold("معطل (أحمر) ⇜ "),
                "الميزة مقفولة ومعطلة حالياً",
            ]
        ),
    ]

    row = []
    for name, key, is_active in current_items:
        status_txt = "مفعل" if is_active else "معطل"
        btn_style = ButtonStyle.SUCCESS if is_active else ButtonStyle.DANGER
        icon_id = str(emojis.IDS.CHECK) if is_active else str(emojis.IDS.CROSS)
        fallback = "✅" if is_active else "❌"
        row.append(
            types.RichMessageButton(
                text=[types.RichTextCustomEmoji(icon_id, fallback), f"  {name} : {status_txt}"],
                callback_data=f"tog_{key}_{page}_{user_id}",
                style=btn_style,
            )
        )
        if len(row) == 2:
            blocks.append(types.InputRichBlockButtons(buttons=row))
            row = []

    if row:
        blocks.append(types.InputRichBlockButtons(buttons=row))

    nav = []
    if page > 1:
        nav.append(
            types.RichMessageButton(
                text=[types.RichTextCustomEmoji(str(emojis.IDS.PREV), "◀"), f"  السابق ({page-1})"],
                callback_data=f"menu_locks_p_{page-1}_{user_id}",
                style=ButtonStyle.PRIMARY,
            )
        )
    if page < total_pages:
        nav.append(
            types.RichMessageButton(
                text=[types.RichTextCustomEmoji(str(emojis.IDS.NEXT), "▶"), f"  التالي ({page+1})"],
                callback_data=f"menu_locks_p_{page+1}_{user_id}",
                style=ButtonStyle.PRIMARY,
            )
        )
    if nav:
        blocks.append(types.InputRichBlockButtons(buttons=nav))

    blocks.append(
        types.InputRichBlockButtons(
            buttons=[
                types.RichMessageButton(
                    text=[types.RichTextCustomEmoji(str(emojis.IDS.BACK), "↩"), "  رجوع للقائمة الرئيسية"],
                    callback_data=f"back_main_{user_id}",
                    style=ButtonStyle.PRIMARY,
                ),
                types.RichMessageButton(
                    text=[types.RichTextCustomEmoji(str(emojis.BTN.CLOSE), "❌"), "  إغلاق"],
                    callback_data=f"close_{user_id}",
                    style=ButtonStyle.DANGER,
                ),
            ]
        )
    )
    return types.InputRichMessage(blocks=blocks)


# قسم القفل والفتح (عرض اللوحة التفاعلية)
@app.on_callback_query(filters.regex(r"^menu_locks(?:_p_(\d+))?_(\d+)$"))
async def menu_locks_callback(client: Client, q: CallbackQuery):
    try:
        p_match = q.matches[0].group(1)
        page = int(p_match) if p_match else 1
        user_id = int(q.matches[0].group(2))
        if user_id != q.from_user.id:
            return await q.answer(f"{emojis.warning()} ليس لديك الصلاحية!", show_alert=True)

        rich_on = await db.is_rich_media()
        if rich_on:
            try:
                rich_msg = await build_locks_rich_menu(client, q.message.chat.id, user_id, page=page)
                await buttons.update_rich_message(client, q.message, rich_msg, callback_query=q)
                return await q.answer()
            except Exception as e:
                print(f"[menu_locks_callback] Rich Error: {e}")
        
        text, keyboard = await build_locks_menu(client, q.message.chat.id, user_id)
        try:
            await q.message.edit_text(text, reply_markup=keyboard)
        except Exception as e:
            if "MESSAGE_NOT_MODIFIED" not in str(e):
                print(f"Error in menu_locks_callback: {e}")
        await q.answer()
    except Exception as e:
        print(f"Error in menu_locks_callback: {e}")
        await q.answer("حدث خطأ أثناء تحميل القائمة", show_alert=True)


# معالج التبديل الفوري للأقفال (Toggle)
@app.on_callback_query(filters.regex(r"^tog_(\w+)(?:_(\d+))?_(\d+)$"))
async def toggle_setting_callback(client: Client, q: CallbackQuery):
    try:
        key = q.matches[0].group(1)
        p_val = q.matches[0].group(2)
        page = int(p_val) if p_val else 1
        user_id = int(q.matches[0].group(3))
        
        if user_id != q.from_user.id:
            return await q.answer(f"{emojis.warning()} هذا الأمر ليس لك!", show_alert=True)
        
        # التحقق من الصلاحيات
        allowed = any([
            await is_group_creator(q.message.chat.id, user_id),
            await is_group_admin(q.message.chat.id, user_id),
            await is_group_owner(q.message.chat.id, user_id),
            await is_main_developer(user_id),
            await is_sub_developer(user_id),
            user_id in [OWNER_ID, zombie_id],
        ])
        if not allowed:
            return await q.answer("تحتاج إلى رتبة أدمن على الأقل لتعديل الإعدادات!", show_alert=True)
            
        chat_id = q.message.chat.id
        chat_id_str = str(chat_id)
        chat_id_int = int(chat_id)
        ans_text = ""
        
        if key == "tag":
            is_locked_now = (chat_id_int in tag_lock or chat_id_str in tag_lock)
            if is_locked_now:
                await tag_lock.delete(chat_id)
                ans_text = "تم تفعيل وفتح التاك بنجاح ✅"
            else:
                await tag_lock.set(chat_id, True)
                ans_text = "تم تعطيل وقفل التاك بنجاح 🚫"
                
        elif key == "id":
            curr = await is_locked(chat_id, "id_lock")
            await set_group_lock(chat_id, "id_lock", not curr)
            ans_text = "تم تفعيل الايدي بنجاح ✅" if curr else "تم تعطيل الايدي بنجاح 🚫"
            
        elif key == "sorty":
            curr = await is_locked(chat_id, "sorty_lock")
            await set_group_lock(chat_id, "sorty_lock", not curr)
            ans_text = "تم تفعيل صورتي بنجاح ✅" if curr else "تم تعطيل صورتي بنجاح 🚫"
            
        elif key == "hamssa":
            curr = bool(db.hamssa.get_data(chat_id_str) or db.hamssa.get_data(chat_id_int))
            if curr:
                await db.hamssa.delete(chat_id_str)
                await db.hamssa.delete(chat_id_int)
                ans_text = "تم تفعيل الهمسة بنجاح ✅"
            else:
                await db.hamssa.set(chat_id_str, True)
                ans_text = "تم تعطيل الهمسة بنجاح 🚫"
                
        elif key == "promo":
            curr = (chat_id_int in promotion_lock or chat_id_str in promotion_lock)
            if curr:
                await remove_group_lock(chat_id, "promotion_lock")
                ans_text = "تم تفعيل وفتح الرفع بنجاح ✅"
            else:
                await set_group_lock(chat_id, "promotion_lock", True)
                ans_text = "تم تعطيل وقفل الرفع بنجاح 🚫"
                
        elif key == "redod":
            try:
                from zombie.plugins.rdod import redod
                curr = (chat_id_int in redod or chat_id_str in redod)
                if curr:
                    while chat_id_int in redod:
                        redod.remove(chat_id_int)
                    while chat_id_str in redod:
                        redod.remove(chat_id_str)
                    ans_text = "تم تفعيل وفتح الردود بنجاح ✅"
                else:
                    redod.append(chat_id_int)
                    ans_text = "تم تعطيل وقفل الردود بنجاح 🚫"
            except Exception as e_red:
                ans_text = f"خطأ: {e_red}"
                
        elif key == "kickme":
            curr = await is_locked(chat_id, "kickme_lock")
            await set_group_lock(chat_id, "kickme_lock", not curr)
            ans_text = "تم تفعيل اطردني بنجاح ✅" if curr else "تم تعطيل اطردني بنجاح 🚫"
            
        elif key == "welcome":
            w_data = db.welcome.get_data(chat_id_str) or db.welcome.get_data(chat_id_int) or {}
            curr_enabled = w_data.get("enabled", True)
            w_data["enabled"] = not curr_enabled
            if "text" not in w_data:
                w_data["text"] = DEFAULT_WELCOME
            if "photo" not in w_data:
                w_data["photo"] = "none"
            w_data["setter_id"] = user_id
            await db.welcome.set(chat_id_str, w_data)
            ans_text = "تم تعطيل الترحيب 🚫" if curr_enabled else "تم تفعيل الترحيب ✅"
            
        elif key == "leave":
            l_data = db.leave_data.get_data(chat_id_str) or db.leave_data.get_data(chat_id_int) or {}
            curr_enabled = l_data.get("enabled", True)
            l_data["enabled"] = not curr_enabled
            if "text" not in l_data:
                l_data["text"] = DEFAULT_LEAVE
            if "photo" not in l_data:
                l_data["photo"] = "none"
            l_data["setter_id"] = user_id
            await db.leave_data.set(chat_id_str, l_data)
            ans_text = "تم تعطيل المغادرة 🚫" if curr_enabled else "تم تفعيل المغادرة ✅"
            
        elif key == "bank":
            curr = await is_locked(chat_id, "bank_lock")
            await set_group_lock(chat_id, "bank_lock", not curr)
            ans_text = "تم تفعيل البنك بنجاح ✅" if curr else "تم تعطيل البنك بنجاح 🚫"
            
        elif key == "play":
            curr = await is_locked(chat_id, "play_lock")
            await set_group_lock(chat_id, "play_lock", not curr)
            ans_text = "تم تفعيل التشغيل بنجاح ✅" if curr else "تم تعطيل التشغيل بنجاح 🚫"
            
        elif key == "idphoto":
            curr = await is_locked(chat_id, "id_photo_lock")
            await set_group_lock(chat_id, "id_photo_lock", not curr)
            ans_text = "تم تعطيل الايدي بالصورة 🚫" if curr else "تم تفعيل الايدي بالصورة ✅"

        elif key == "service":
            curr = (chat_id_int in service_lock or chat_id_str in service_lock)
            if curr:
                await service_lock.delete(chat_id_int)
                await service_lock.delete(chat_id_str)
                ans_text = "تم فتح وتفعيل الإشعارات بنجاح ✅"
            else:
                await service_lock.set(chat_id_str, True)
                ans_text = "تم قفل وتعطيل الإشعارات بنجاح 🚫"

        elif key == "join":
            curr = (chat_id_int in join_lock or chat_id_str in join_lock)
            if curr:
                await join_lock.delete(chat_id_int)
                await join_lock.delete(chat_id_str)
                ans_text = "تم فتح وتفعيل الدخول بنجاح ✅"
            else:
                await join_lock.set(chat_id_str, True)
                ans_text = "تم قفل وتعطيل الدخول بنجاح 🚫"

        elif key == "add":
            curr = (chat_id_int in add_lock or chat_id_str in add_lock)
            if curr:
                await add_lock.delete(chat_id_int)
                await add_lock.delete(chat_id_str)
                ans_text = "تم فتح وتفعيل الإضافة بنجاح ✅"
            else:
                await add_lock.set(chat_id_str, True)
                ans_text = "تم قفل وتعطيل الإضافة بنجاح 🚫"

        elif key == "kbd":
            curr = (chat_id_int in keyboard_lock or chat_id_str in keyboard_lock)
            if curr:
                await keyboard_lock.delete(chat_id_int)
                await keyboard_lock.delete(chat_id_str)
                ans_text = "تم فتح وتفعيل الكيبورد بنجاح ✅"
            else:
                await keyboard_lock.set(chat_id_str, True)
                ans_text = "تم قفل وتعطيل الكيبورد بنجاح 🚫"

        await q.answer(ans_text)
        
        # إعادة بناء اللوحة وتحديث الأزرار فورياً
        rich_on = await db.is_rich_media()
        if rich_on:
            try:
                rich_msg = await build_locks_rich_menu(client, chat_id, user_id, page=page)
                await buttons.update_rich_message(client, q.message, rich_msg, callback_query=q)
                return
            except Exception as e:
                print(f"[toggle_setting_callback] Rich Error: {e}")

        text, keyboard = await build_locks_menu(client, chat_id, user_id)
        try:
            await q.message.edit_text(text, reply_markup=keyboard)
        except Exception as e:
            if "MESSAGE_NOT_MODIFIED" not in str(e):
                print(f"Error updating locks menu: {e}")
                
    except Exception as e:
        print(f"Error in toggle_setting_callback: {e}")
        await q.answer("حدث خطأ أثناء التحديث", show_alert=True)


# لوحة الميوزك
@app.on_callback_query(filters.regex(r"^menu_music_(\d+)$"))
async def menu_music_callback(client, q: CallbackQuery):
    try:
        user_id = int(q.matches[0].group(1))
        if user_id != q.from_user.id:
            return await q.answer(f"{emojis.warning()} ليس لديك الصلاحية!", show_alert=True)
        
        rich_on = await db.is_rich_media()
        if rich_on:
            try:
                from zombie.plugins.music_panel import get_music_rich_panel
                rich_msg = await get_music_rich_panel(client, q.message.chat.id, q.message.chat.title, user_id=user_id)
                await buttons.update_rich_message(client, q.message, rich_msg, callback_query=q)
                return await q.answer()
            except Exception as e:
                print(f"[menu_music_callback] Rich Error: {e}")

        from zombie.plugins.music_panel import get_music_panel
        text, keyboard = await get_music_panel(client, q.message.chat.id, q.message.chat.title)
        
        rows = [list(r) for r in keyboard.inline_keyboard]
        if rows:
            rows.pop()
        rows.append([
            buttons.back(f"back_main_{user_id}"),
            buttons.close(f"close_{user_id}")
        ])
        
        try:
            await q.message.edit_text(text, reply_markup=InlineKeyboardMarkup(rows))
        except Exception as e:
            if "MESSAGE_NOT_MODIFIED" not in str(e):
                print(f"Error in menu_music_callback: {e}")
        await q.answer()
    except Exception as e:
        print(f"Error in menu_music_callback: {e}")
        await q.answer("حدث خطأ أثناء تحميل لوحة الميوزك", show_alert=True)


# لوحة المكالمات
@app.on_callback_query(filters.regex(r"^menu_calls_(\d+)$"))
async def menu_calls_callback(client, q: CallbackQuery):
    try:
        user_id = int(q.matches[0].group(1))
        if user_id != q.from_user.id:
            return await q.answer(f"{emojis.warning()} ليس لديك الصلاحية!", show_alert=True)
        
        from zombie.plugins.call_protect import (
            get_call_protect_settings,
            build_call_protect_text,
            build_call_protect_markup,
            check_assistant_needs_promotion,
            build_assistant_promotion_prompt,
            ensure_monitor_running,
            panel_owners,
            render_call_protect_panel,
        )
        
        chat_id = q.message.chat.id
        settings = await get_call_protect_settings(chat_id)
        ensure_monitor_running()

        needs_promo, ub, ub_mention, ub_id = await check_assistant_needs_promotion(chat_id)
        if needs_promo:
            rich_on = await db.is_rich_media()
            if rich_on:
                try:
                    from zombie.plugins.call_protect import build_assistant_promotion_rich
                    ub_name = getattr(getattr(ub, "me", None), "first_name", "المساعد")
                    try:
                        await q.message.delete()
                    except Exception:
                        pass
                    sent_msg = await client.send_rich_message(
                        chat_id=chat_id,
                        rich_message=build_assistant_promotion_rich(chat_id, ub_name, ub_id, action="panel"),
                    )
                    if user_id and sent_msg:
                        panel_owners[sent_msg.id] = user_id
                    return await q.answer()
                except Exception as e:
                    print(f"[menu_calls promo] Rich Error: {e}")

            text, markup = build_assistant_promotion_prompt(chat_id, ub_mention, ub_id, action="panel")
            try:
                return await q.message.edit_text(text, reply_markup=markup)
            except Exception:
                pass
            return await q.answer()
        
        rich_on = await db.is_rich_media()
        if rich_on:
            sent_msg = await render_call_protect_panel(client, chat_id, q, settings, panel_type="main")
            if user_id and sent_msg:
                panel_owners[sent_msg.id] = user_id
            return

        text = build_call_protect_text()
        markup = build_call_protect_markup(chat_id, settings)
        
        rows = [list(r) for r in markup.inline_keyboard]
        if rows:
            rows.pop()
        rows.append([
            buttons.back(f"back_main_{user_id}"),
            buttons.close(f"close_{user_id}")
        ])
        
        if q.message.id:
            panel_owners[q.message.id] = user_id
            
        try:
            await q.message.edit_text(text, reply_markup=InlineKeyboardMarkup(rows))
        except Exception as e:
            if "MESSAGE_NOT_MODIFIED" not in str(e):
                print(f"Error in menu_calls_callback: {e}")
        await q.answer()
    except Exception as e:
        print(f"Error in menu_calls_callback: {e}")
        await q.answer("حدث خطأ أثناء تحميل لوحة المكالمات", show_alert=True)

@app.on_message(filters.text, group=15316546546)
async def dot_reply(client, message):
    if message.text.strip() == "." or message.text.strip() == "..":
        await message.reply("صلي على النبي وتبسم ☕️☘️")

# إغلاق القائمة
@app.on_callback_query(filters.regex("^close_(\\d+)$"))
async def close_menu(client, q: CallbackQuery):
    try:
        user_id = int(q.matches[0].group(1))
        if user_id == q.from_user.id:
            await q.message.delete()
    except Exception as e:
        print(f"Error in close_menu: {e}")
###################################### القفل والفتح ################################################

@app.on_callback_query(filters.regex(r"^permissions (\d+) (\d+)$"))
async def send_permissions_keyboard(client, callback_query):
    user_id, user_id2 = map(int, callback_query.matches[0].groups())
    user = await client.get_users(user_id)
    chat_id = callback_query.message.chat.id
    from_user = callback_query.from_user
    if callback_query.from_user.id != user_id2:
        await callback_query.answer(f"{emojis.bullet()} هذا الزر خاص بصاحب الامر فقط\n{emojis.check_short()}", show_alert=True)
        return
    permissions_keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(f"{emojis.STATUS.DELETE} حذف الرسائل: {emojis.STATUS.CROSS}", callback_data=f"perm_delete_{user_id}", style=ButtonStyle.DANGER),
            InlineKeyboardButton(f"{emojis.STATUS.MUTE} تقييد أعضاء: {emojis.STATUS.CROSS}", callback_data=f"perm_restrict_{user_id}", style=ButtonStyle.DANGER)
        ],
        [
            InlineKeyboardButton(f"{emojis.STATUS.MEMBER} دعوة مستخدمين: {emojis.STATUS.CROSS}", callback_data=f"perm_invite_{user_id}", style=ButtonStyle.DANGER),
            InlineKeyboardButton(f"{emojis.STATUS.PIN} تثبيت رسائل: {emojis.STATUS.CROSS}", callback_data=f"perm_pin_{user_id}", style=ButtonStyle.DANGER)
        ],
        [
            InlineKeyboardButton(f"{emojis.STATUS.MIC} إدارة المكالمات: {emojis.STATUS.CROSS}", callback_data=f"perm_manage_{user_id}", style=ButtonStyle.DANGER),
            InlineKeyboardButton(f"{emojis.STATUS.NOTE} تعديل المجموعة: {emojis.STATUS.CROSS}", callback_data=f"perm_change_{user_id}", style=ButtonStyle.DANGER)
        ],
        [
            InlineKeyboardButton(f"{emojis.STATUS.ADMIN} رفع مشرفين: {emojis.STATUS.CROSS}", callback_data=f"perm_promote_{user_id}", style=ButtonStyle.DANGER)
        ],
        [
            buttons.confirm_btn(f"confirm_perms_{user_id}", text="تأكيد الصلاحيات")
        ]
    ])

    temp_data = {
        "chat_id": chat_id,
        "user": user,
        "promoter": from_user,
        "permissions": {
            "delete": False,
            "restrict": False,
            "invite": False,
            "pin": False,
            "manage": False,
            "change": False,
            "promote": False
        }
    }

    temp_storage[f"perms_{user_id}"] = temp_data

    await callback_query.message.edit_text(
        f"{emojis.gear()} إعدادات صلاحيات المشرف:\n"
        f"{emojis.member()} المستخدم: {user.mention}\n"
        f"{emojis.bullet()} يرجى اختيار الصلاحيات المطلوبة:",
        reply_markup=permissions_keyboard
    )
    await callback_query.answer()


###################################################### منع تصفيه ####################################################

welcome_enabled = True
@app.on_chat_member_updated(filters.channel, group=45454174815)
async def channel_handler(client: Client, chat_member_updated: ChatMemberUpdated):
    try:
        if not welcome_enabled:
            return
        if not chat_member_updated.new_chat_member:
            return
        if chat_member_updated.chat.type != enums.ChatType.CHANNEL:
            return
        if chat_member_updated.new_chat_member.status == ChatMemberStatus.BANNED:
            kicked_by = chat_member_updated.new_chat_member.restricted_by
            user = chat_member_updated.new_chat_member.user
            chat_id = chat_member_updated.chat.id

            if kicked_by is None or kicked_by.is_self or kicked_by.id == bot_id:
                return
            admin_id = kicked_by.id
            if await is_creator_or_higher(chat_id, admin_id):
                return

            admin_name = kicked_by.first_name
            user_mention = user.mention
            admin_mention = kicked_by.mention
            clean_old_warnings(admin_id)
            if admin_id not in ban_count:
                ban_count[admin_id] = []
            ban_count[admin_id].append(datetime.now())
            warnings_used = len(ban_count[admin_id])
            warnings_left = max_warnings - warnings_used
            message = (
                f"<blockquote><b>{emojis.bullet()} قام أحد المشرفين بطرد مستخدم\n"
                f"{emojis.bullet()} المستخدم: {user_mention}\n"
                f"{emojis.bullet()} الايدي: `{user.id}`\n"
                f"{emojis.bullet()} المشرف المسؤول: {admin_mention}\n"
                f"{emojis.bullet()} عدد التحذيرات المتبقية: `{warnings_left if warnings_left > 0 else 'تم تجاوز الحد'}`\n"
            )
            if warnings_left <= 0:
                try:
                    await client.promote_chat_member(
                        chat_id=chat_id,
                        user_id=admin_id,
                        privileges=types.ChatPrivileges(
                            can_manage_chat=False,
                            can_delete_messages=False,
                            can_manage_video_chats=False,
                            can_restrict_members=False,
                            can_promote_members=False,
                            can_change_info=False,
                            can_invite_users=False,
                            can_pin_messages=False,
                        )
                    )
                except Exception:
                    pass

                banned = False
                try:
                    await client.ban_chat_member(chat_id, admin_id)
                    banned = True
                    ban_count.pop(admin_id, None)
                except Exception:
                    banned = False

                if banned:
                    message += f"{emojis.bullet()} تم حظر المشرف لتجاوز الحد المسموح به في الطرد\n"
                else:
                    message += f"{emojis.bullet()} تم تنزيل صلاحيات المشرف لتجاوز الحد المسموح به\n"

            message += f"{emojis.check_short()}</b></blockquote>"
            await client.send_message(chat_id, message)
    except Exception as e:
        print(f"Error in channel_handler: {e}")
###################################################### منع تصفيه ####################################################
###################################################### رفع المشرف ####################################################
admin_edit_cache = {}

@app.on_message(filters.command("تعديل صلاحيات", "") & filters.group)
async def edit_admin_permissions(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n{emojis.check_short()}")

    if message.reply_to_message and message.reply_to_message.from_user:
        target_admin = message.reply_to_message.from_user
    elif len(message.text.split()) > 2:
        username = message.text.split()[2]
        try:
            target_admin = await client.get_users(int(username.strip("@")) if username.strip("@").isdigit() else username.strip("@"))
        except:
            await message.reply_text(f"{emojis.cross()} لم يتم العثور على المستخدم")
            return
    else:
        ask1 = await zom_ask(client, message, f"{emojis.bullet()} يرجى إرسال معرف المشرف أو الرد على رسالته\n{emojis.check_short()}")
        try:
            target_admin = await client.get_users(int(ask1.text.strip()) if ask1.text.strip().isdigit() else ask1.text.strip())
        except:
            await message.reply_text(f"{emojis.cross()} بيانات المستخدم غير صحيحة")
            return

    try:
        admin_status = await client.get_chat_member(message.chat.id, target_admin.id)
        if admin_status.status not in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
            await message.reply_text(f"{emojis.warning()} هذا العضو ليس مشرفاً في المجموعة")
            return
    except:
        await message.reply_text(f"{emojis.cross()} حدث خطأ في التحقق من الصلاحيات")
        return

    perm_names = {
        "delete": "حذف الرسائل",
        "restrict": "تقييد الأعضاء",
        "invite": "دعوة مستخدمين",
        "pin": "تثبيت الرسائل",
        "manage": "إدارة المكالمات",
        "change": "تعديل المجموعة",
        "promote": "رفع مشرفين",
        "anonymous": "المجهول",
        "welcome": "رسائل الترحيب",
        "tags": "إدارة الالقاب",
        "stories": "إدارة القصص"
    }

    current_perms = admin_status.privileges
    new_perms = {
        "delete": bool(current_perms and getattr(current_perms, "can_delete_messages", False)),
        "restrict": bool(current_perms and getattr(current_perms, "can_restrict_members", False)),
        "invite": bool(current_perms and getattr(current_perms, "can_invite_users", False)),
        "pin": bool(current_perms and getattr(current_perms, "can_pin_messages", False)),
        "manage": bool(current_perms and getattr(current_perms, "can_manage_video_chats", False)),
        "change": bool(current_perms and getattr(current_perms, "can_change_info", False)),
        "promote": bool(current_perms and getattr(current_perms, "can_promote_members", False)),
        "anonymous": bool(current_perms and getattr(current_perms, "is_anonymous", False)),
        "welcome": bool(current_perms and getattr(current_perms, "can_send_welcome_messages", False)),
        "tags": bool(current_perms and getattr(current_perms, "can_manage_tags", False)),
        "stories": bool(current_perms and (getattr(current_perms, "can_post_stories", False) or getattr(current_perms, "can_edit_stories", False))),
    }

    admin_edit_cache[f"edit_{target_admin.id}"] = {
        "chat_id": message.chat.id,
        "admin_id": target_admin.id,
        "promoter_id": message.from_user.id,
        "target_admin": target_admin,
        "current_perms": current_perms,
        "new_perms": new_perms
    }

    keyboard = []
    row = []
    for perm, name in perm_names.items():
        is_granted = new_perms.get(perm, False)
        icon_id = emojis.btn_icon(5336859579563132110) if is_granted else emojis.btn_icon(5278578973595427038)
        style = ButtonStyle.SUCCESS if is_granted else ButtonStyle.DANGER
        row.append(InlineKeyboardButton(name, icon_custom_emoji_id=icon_id, callback_data=f"editperm_{perm}_{target_admin.id}", style=style))
        if len(row) == 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)

    keyboard.append([InlineKeyboardButton("تأكيد الصلاحيات", icon_custom_emoji_id=emojis.btn_icon(5916018400257118818), callback_data=f"save_perms_{target_admin.id}", style=ButtonStyle.PRIMARY)])

    await message.reply_text(
        f"<b>تعديل صلاحيات المشرف {emojis.gear()}</b>\n"
        f"<b>{emojis.member()}   {target_admin.mention}</b>\n\n"
        f"<blockquote><b>{emojis.bullet()}   اختر الصلاحيات المطلوبة ثم اضغط تأكيد:</b></blockquote>",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

@app.on_callback_query(filters.regex(r"^editperm_(delete|restrict|invite|pin|manage|change|promote|anonymous|welcome|tags|stories)_(\d+)$"))
async def update_permission(client, callback):
    perm = callback.matches[0].group(1)
    admin_id = callback.matches[0].group(2)
    cache_key = f"edit_{admin_id}"
    if cache_key not in admin_edit_cache:
        await callback.answer(f"{emojis.cross()} انتهت الجلسة!", show_alert=True)
        return

    data = admin_edit_cache[cache_key]
    if callback.from_user.id != data["promoter_id"]:
        await callback.answer(f"{emojis.cross()} هذا الأمر خاص بمن قام بطلب التعديل فقط.", show_alert=True)
        return

    data["new_perms"][perm] = not data["new_perms"].get(perm, False)

    perm_names = {
        "delete": "حذف الرسائل",
        "restrict": "تقييد الأعضاء",
        "invite": "دعوة مستخدمين",
        "pin": "تثبيت الرسائل",
        "manage": "إدارة المكالمات",
        "change": "تعديل المجموعة",
        "promote": "رفع مشرفين",
        "anonymous": "المجهول",
        "welcome": "رسائل الترحيب",
        "tags": "إدارة الالقاب",
        "stories": "إدارة القصص"
    }

    keyboard = []
    row = []
    for p_key, name in perm_names.items():
        is_granted = data["new_perms"].get(p_key, False)
        icon_id = emojis.btn_icon(5336859579563132110) if is_granted else emojis.btn_icon(5278578973595427038)
        style = ButtonStyle.SUCCESS if is_granted else ButtonStyle.DANGER
        row.append(InlineKeyboardButton(name, icon_custom_emoji_id=icon_id, callback_data=f"editperm_{p_key}_{admin_id}", style=style))
        if len(row) == 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)

    keyboard.append([InlineKeyboardButton("تأكيد الصلاحيات", icon_custom_emoji_id=emojis.btn_icon(5916018400257118818), callback_data=f"save_perms_{admin_id}", style=ButtonStyle.PRIMARY)])

    await callback.message.edit_reply_markup(InlineKeyboardMarkup(keyboard))
    await callback.answer(f"تم تعديل صلاحية {perm_names.get(perm, perm)}")

@app.on_callback_query(filters.regex(r"^save_perms_(\d+)$"))
async def save_permissions(client, callback):
    admin_id = callback.matches[0].group(1)
    cache_key = f"edit_{admin_id}"
    if cache_key not in admin_edit_cache:
        await callback.answer(f"{emojis.cross()} انتهت الجلسة!", show_alert=True)
        return

    data = admin_edit_cache[cache_key]
    if callback.from_user.id != data["promoter_id"]:
        await callback.answer(f"{emojis.cross()} هذا الأمر خاص بمن قام بطلب التعديل فقط.", show_alert=True)
        return

    new_perms = data["new_perms"]
    target_admin = data.get("target_admin") or await client.get_users(int(admin_id))
    chat_id = data["chat_id"]

    try:
        await client.promote_chat_member(
            chat_id=chat_id,
            user_id=int(admin_id),
            privileges=ChatPrivileges(
                can_delete_messages=new_perms.get("delete", False),
                can_restrict_members=new_perms.get("restrict", False),
                can_invite_users=new_perms.get("invite", False),
                can_pin_messages=new_perms.get("pin", False),
                can_manage_video_chats=new_perms.get("manage", False),
                can_change_info=new_perms.get("change", False),
                can_promote_members=new_perms.get("promote", False),
                is_anonymous=new_perms.get("anonymous", False),
                can_send_welcome_messages=new_perms.get("welcome", False),
                can_manage_tags=new_perms.get("tags", False),
                can_post_stories=new_perms.get("stories", False),
                can_edit_stories=new_perms.get("stories", False),
                can_delete_stories=new_perms.get("stories", False),
            )
        )
    except (errors.RightForbidden, errors.RPCError) as e:
        try:
            await client.promote_chat_member(
                chat_id=chat_id,
                user_id=int(admin_id),
                privileges=ChatPrivileges(
                    can_delete_messages=new_perms.get("delete", True),
                    can_pin_messages=new_perms.get("pin", True),
                    can_invite_users=new_perms.get("invite", True),
                    can_manage_video_chats=new_perms.get("manage", True)
                )
            )
            await callback.answer("تم تطبيق الصلاحيات الأساسية فقط لأن بعض الصلاحيات المختارة مقيدة من تيليجرام.", show_alert=True)
        except Exception:
            return await callback.answer(f"{emojis.cross()} تعذر تعديل المشرف: البوت لا يمتلك الصلاحيات الكافية!", show_alert=True)
    except Exception as e:
        return await callback.answer(f"{emojis.cross()} خطأ: {e}", show_alert=True)

    perm_names = {
        "delete": "حذف الرسائل",
        "restrict": "تقييد الأعضاء",
        "invite": "دعوة مستخدمين",
        "pin": "تثبيت الرسائل",
        "manage": "إدارة المكالمات",
        "change": "تعديل المجموعة",
        "promote": "رفع مشرفين",
        "anonymous": "المجهول",
        "welcome": "رسائل الترحيب",
        "tags": "إدارة الالقاب",
        "stories": "إدارة القصص"
    }

    active_perms = [
        f"{emojis.bullet()}   {name}"
        for p, name in perm_names.items()
        if new_perms.get(p, False)
    ]

    now = datetime.now(ZoneInfo("Africa/Cairo"))
    date_str = now.strftime('%Y-%m-%d')
    time_str = now.strftime('%H:%M:%S')

    promoter_user = callback.from_user
    report_text = (
        f"<blockquote><b>{emojis.target()}   تم تعديل صلاحيات المشرف بنجاح\n\n"
        f"{emojis.member()}   المشرف: {target_admin.mention}\n"
        f"{emojis.admin()}   بواسطة: {promoter_user.mention}\n"
        f"{emojis.bullet()}   التاريخ: {date_str}\n"
        f"{emojis.bullet()}   الوقت: {time_str}\n\n"
        f"{emojis.note()}   الصلاحيات المفعلة:\n" + ("\n".join(active_perms) if active_perms else "لا توجد صلاحيات") + f"\n\n"
        f"{emojis.check_short()}</b></blockquote>"
    )

    await callback.message.reply_text(report_text)
    await callback.message.delete()
    del admin_edit_cache[cache_key]
    await callback.answer(f"{emojis.check()} تم حفظ التعديلات بنجاح!", show_alert=True)

async def is_admin(user_id, chat_id):
    try:
        user_status = await app.get_chat_member(int(chat_id), user_id)
        return user_status.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]
    except:
        return False

def perm_map(perm):
    mapping = {
        "del": "delete_messages",
        "ban": "restrict_members",
        "pin": "pin_messages",
        "call": "manage_video_chats",
        "invite": "invite_users",
        "info": "change_info",
        "promo": "promote_members"
    }
    return mapping.get(perm, "")

maaaf = []
@app.on_message(filters.command(["تعطيل الرفع", "قفل الرفع"], "") & filters.group, group=1333360)
async def maaafock(client: Client, message):

    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n{emojis.check_short()}")

    if message.chat.id in promotion_lock:
        return await message.reply_text(f"<blockquote><b>{emojis.bullet()} الرفع معطل من قبل\n{emojis.check_short()}</b></blockquote>")

    await set_group_lock(message.chat.id, "promotion_lock", True)
    return await message.reply_text(f"<blockquote><b>{emojis.bullet()} تم تعطيل الرفع بنجاح\n{emojis.check_short()}</b></blockquote>")

@app.on_message(filters.command(["فتح الرفع", "تفعيل الرفع"], "") & filters.group, group=1211028)
async def maaafpen(client: Client, message):

    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n{emojis.check_short()}")

    if message.chat.id not in promotion_lock:
        return await message.reply_text(f"<blockquote><b>{emojis.bullet()} الرفع مفعل من قبل\n{emojis.check_short()}</b></blockquote>")

    await remove_group_lock(message.chat.id, "promotion_lock")
    return await message.reply_text(f"<blockquote><b>{emojis.bullet()} تم تفعيل الرفع بنجاح\n{emojis.check_short()}</b></blockquote>")

temp_storage = {}
@app.on_message(filters.command("رفع مشرف", "") & filters.group, group=1212474777777)
async def promote_admin(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if message.chat.id in promotion_lock:
        return await message.reply_text(f"<blockquote><b>{emojis.bullet()} الرفع معطل اطلب من منشئ او مالك تفعيله\n{emojis.check_short()}</b></blockquote>")
    user_id = message.from_user.id if message.from_user else "None"
    if not any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ]):
        return await message.reply_text(f"<blockquote><b>{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n{emojis.check_short()}</b></blockquote>")

    args = message.text.split()
    user = None
    title = None
    
    if message.reply_to_message and message.reply_to_message.from_user:
        user = message.reply_to_message.from_user
        if len(args) > 2:
            title = " ".join(args[2:])
        else:
            ask_title = await zom_ask(client, message, f"{emojis.bullet()} أرسل اللقب الجديد للمشرف\n{emojis.check_short()}")
            title = ask_title.text
    
    elif len(args) >= 4:
        target = args[2]
        title = " ".join(args[3:])
        try:
            user = await client.get_users(int(target) if target.isdigit() else target)
        except Exception:
            return await message.reply(f"{emojis.cross()} لا يمكن العثور على المستخدم")
            
    elif len(args) == 3:
        target = args[2]
        try:
            user = await client.get_users(int(target) if target.isdigit() else target)
        except Exception:
            return await message.reply(f"{emojis.cross()} لا يمكن العثور على المستخدم")
        ask_title = await zom_ask(client, message, f"{emojis.bullet()} أرسل اللقب الجديد للمشرف\n{emojis.check_short()}")
        title = ask_title.text
        
    else:
        ask = await zom_ask(client, message, f"{emojis.bullet()} أرسل الآن ايدي أو يوزر المستخدم\n{emojis.check_short()}")
        try:
            user = await client.get_users(int(ask.text.strip()) if ask.text.strip().isdigit() else ask.text.strip())
        except Exception:
            return await message.reply(f"{emojis.cross()} معرف المستخدم غير صحيح")
        ask_title = await zom_ask(client, message, f"{emojis.bullet()} أرسل اللقب الجديد للمشرف\n{emojis.check_short()}")
        title = ask_title.text

    try:
        await client.promote_chat_member(
            chat_id=message.chat.id,
            user_id=user.id,
            privileges=ChatPrivileges(
                can_delete_messages=True,
                can_pin_messages=True,
                can_invite_users=True,
                can_manage_video_chats=True
            )
        )
    except Exception as e:
        return await message.reply(f"{emojis.cross()} فشل في رفع المشرف: {str(e)}")
    if message.chat.type == enums.ChatType.SUPERGROUP:
        try:
            await client.set_administrator_title(message.chat.id, user.id, title)
        except Exception:
            pass
    temp_storage[f"perms_{user.id}"] = {
        "chat_id": message.chat.id,
        "user": user,
        "promoter": message.from_user,
        "title": title,
        "permissions": {
            "delete": True,
            "restrict": False,
            "invite": True,
            "pin": True,
            "manage": True,
            "change": False,
            "promote": False,
            "anonymous": False,
            "welcome": False,
            "tags": False,
            "stories": False
        }
    }
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("تعديل الصلاحيات", icon_custom_emoji_id=emojis.btn_icon(5916018400257118818), callback_data=f"permssions {user.id} {message.from_user.id}", style=ButtonStyle.PRIMARY)
    ]])

    await message.reply(
        f"<blockquote><b>{emojis.sparkle()}   تم رفع {user.mention}</b></blockquote>\n"
        f"<blockquote><b>{emojis.sparkle()}   بواسطة {message.from_user.mention}</b></blockquote>\n"
        f"<blockquote><b>{emojis.sparkle()}   بلقب {title}</b></blockquote>",
        reply_markup=keyboard
    )

@app.on_callback_query(filters.regex(r"^permssions (\d+) (\d+)$"))
async def open_permission_editor(client, callback):
    user_id, promoter_id = callback.matches[0].group(1), callback.matches[0].group(2)
    temp_data = temp_storage.get(f"perms_{user_id}")

    if not temp_data:
        await callback.answer(f"{emojis.cross()} لا يوجد بيانات محفوظة لهذا المستخدم.", show_alert=True)
        return

    if str(callback.from_user.id) != promoter_id:
        return await callback.answer(f"{emojis.cross()} هذا الخيار متاح فقط لمن قام برفع المشرف.", show_alert=True)

    perm_names = {
        "delete": "حذف الرسائل",
        "restrict": "تقييد الأعضاء",
        "invite": "دعوة مستخدمين",
        "pin": "تثبيت الرسائل",
        "manage": "إدارة المكالمات",
        "change": "تعديل المجموعة",
        "promote": "رفع مشرفين",
        "anonymous": "المجهول",
        "welcome": "رسائل الترحيب",
        "tags": "إدارة الالقاب",
        "stories": "إدارة القصص"
    }

    keyboard = []
    row = []
    for perm, name in perm_names.items():
        is_granted = temp_data["permissions"].get(perm, False)
        icon_id = emojis.btn_icon(5336859579563132110) if is_granted else emojis.btn_icon(5278578973595427038)
        style = ButtonStyle.SUCCESS if is_granted else ButtonStyle.DANGER
        row.append(InlineKeyboardButton(name, icon_custom_emoji_id=icon_id, callback_data=f"perm_{perm}_{user_id}", style=style))
        if len(row) == 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)

    keyboard.append([InlineKeyboardButton("تأكيد الصلاحيات", icon_custom_emoji_id=emojis.btn_icon(5916018400257118818), callback_data=f"confirm_perms_{user_id}", style=ButtonStyle.PRIMARY)])
    await callback.message.edit_text(
        f"<b>تعديل صلاحيات المشرف {emojis.gear()}</b>\n<b>{emojis.member()} {temp_data['user'].mention}</b>\n\n",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

@app.on_callback_query(filters.regex(r"^perm_(delete|restrict|invite|pin|manage|change|promote|anonymous|welcome|tags|stories)_(\d+)$"))
async def handle_perm_buttons(client, callback):
    perm_type = callback.matches[0].group(1)
    user_id = callback.matches[0].group(2)
    temp_data = temp_storage.get(f"perms_{user_id}")

    if not temp_data:
        await callback.answer(f"{emojis.cross()} انتهت صلاحية الجلسة!", show_alert=True)
        return

    if callback.from_user.id != temp_data["promoter"].id:
        await callback.answer(f"{emojis.cross()} هذا الأمر خاص بمن قام برفع المشرف فقط.", show_alert=True)
        return

    temp_data["permissions"][perm_type] = not temp_data["permissions"].get(perm_type, False)
    perm_names = {
        "delete": "حذف الرسائل",
        "restrict": "تقييد الأعضاء",
        "invite": "دعوة مستخدمين",
        "pin": "تثبيت الرسائل",
        "manage": "إدارة المكالمات",
        "change": "تعديل المجموعة",
        "promote": "رفع مشرفين",
        "anonymous": "المجهول",
        "welcome": "رسائل الترحيب",
        "tags": "إدارة الالقاب",
        "stories": "إدارة القصص"
    }
    keyboard = []
    row = []
    for perm, name in perm_names.items():
        is_granted = temp_data["permissions"].get(perm, False)
        icon_id = emojis.btn_icon(5336859579563132110) if is_granted else emojis.btn_icon(5278578973595427038)
        style = ButtonStyle.SUCCESS if is_granted else ButtonStyle.DANGER
        row.append(InlineKeyboardButton(name, icon_custom_emoji_id=icon_id, callback_data=f"perm_{perm}_{user_id}", style=style))
        if len(row) == 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)

    keyboard.append([InlineKeyboardButton("تأكيد الصلاحيات", icon_custom_emoji_id=emojis.btn_icon(5916018400257118818), callback_data=f"confirm_perms_{user_id}", style=ButtonStyle.PRIMARY)])
    
    await callback.message.edit_reply_markup(InlineKeyboardMarkup(keyboard))
    await callback.answer(f"تم تعديل صلاحية {perm_names.get(perm_type, perm_type)}")


@app.on_callback_query(filters.regex(r"^confirm_perms_(\d+)$"))
async def handle_confirm_button(client, callback):
    try:
        user_id = int(callback.matches[0].group(1))
    except (ValueError, IndexError):
        return await callback.answer(f"{emojis.cross()} معرف المستخدم غير صالح!")

    temp_data = temp_storage.get(f"perms_{user_id}")

    if not temp_data:
        await callback.answer(f"{emojis.cross()} انتهت صلاحية الجلسة!", show_alert=True)
        return

    if callback.from_user.id != temp_data["promoter"].id:
        await callback.answer(f"{emojis.cross()} هذا الأمر خاص بمن قام برفع المشرف فقط.", show_alert=True)
        return

    title = temp_data.get("title", "مشرف")
    chat_id = int(temp_data["chat_id"])
    perms = temp_data["permissions"]

    try:
        await client.promote_chat_member(
            chat_id=chat_id,
            user_id=user_id,
            privileges=ChatPrivileges(
                can_delete_messages=perms.get("delete", False),
                can_restrict_members=perms.get("restrict", False),
                can_invite_users=perms.get("invite", False),
                can_pin_messages=perms.get("pin", False),
                can_manage_video_chats=perms.get("manage", False),
                can_change_info=perms.get("change", False),
                can_promote_members=perms.get("promote", False),
                is_anonymous=perms.get("anonymous", False),
                can_send_welcome_messages=perms.get("welcome", False),
                can_manage_tags=perms.get("tags", False),
                can_post_stories=perms.get("stories", False),
                can_edit_stories=perms.get("stories", False),
                can_delete_stories=perms.get("stories", False),
            )
        )
    except (errors.RightForbidden, errors.RPCError) as e:
        try:
            await client.promote_chat_member(
                chat_id=chat_id,
                user_id=user_id,
                privileges=ChatPrivileges(
                    can_delete_messages=perms.get("delete", True),
                    can_pin_messages=perms.get("pin", True),
                    can_invite_users=perms.get("invite", True),
                    can_manage_video_chats=perms.get("manage", True)
                )
            )
            await callback.answer("تم تطبيق الصلاحيات الأساسية فقط لأن بعض الصلاحيات المختارة مقيدة من تيليجرام أو لا يمتلكها البوت في المجموعة.", show_alert=True)
        except Exception:
            return await callback.answer(f"{emojis.cross()} تعذر رفع المشرف: تأكد من أن البوت يمتلك صلاحية إضافة مشرفين في المجموعة!", show_alert=True)
    except Exception as e:
        return await callback.answer(f"{emojis.cross()} خطأ: {e}", show_alert=True)

    if callback.message.chat.type == enums.ChatType.SUPERGROUP:
        try:
            await client.set_administrator_title(
                chat_id,
                user_id,
                title
            )
        except Exception:
            pass
    active_perms = []
    for perm, name in {
        "delete": "حذف الرسائل",
        "restrict": "تقييد الأعضاء", 
        "invite": "دعوة المستخدمين",
        "pin": "تثبيت الرسائل",
        "manage": "إدارة المكالمات",
        "change": "تعديل المجموعة",
        "promote": "رفع المشرفين",
        "anonymous": "المجهول",
        "welcome": "رسائل الترحيب",
        "tags": "إدارة الالقاب",
        "stories": "إدارة القصص",
    }.items():
        if temp_data["permissions"].get(perm, False):
            active_perms.append(f"{emojis.bullet()}   {name}")
    now = datetime.now(ZoneInfo("Africa/Cairo"))
    date_str = now.strftime('%Y-%m-%d')
    time_str = now.strftime('%H:%M:%S')
    await callback.message.reply_text(
        f"<blockquote><b>{emojis.bullet()}   تم رفع المشرف بنجاح\n"
        f"{emojis.bullet()}   المشرف : {temp_data['user'].mention}\n"
        f"{emojis.bullet()}   اللقب : {title}\n"
        f"{emojis.bullet()}   بواسطة : {temp_data['promoter'].mention}\n"
        f"{emojis.bullet()}   التاريخ : {date_str}\n"
        f"{emojis.bullet()}   الوقت : {time_str}\n"
        f"{emojis.check_short()}</b></blockquote>"
    )
    await callback.message.delete()
    del temp_storage[f"perms_{user_id}"]

@app.on_message(filters.command("رفع مشرف", "") & filters.channel, group=12878712474)
async def tasfaya(client, message):
    input_parts = message.text.split(maxsplit=2)
    if len(input_parts) >= 3:
        user_input = input_parts[2].strip().replace("@", "")
    else:
        ask1 = await zom_ask(client, message, f"{emojis.bullet()} أرسل الآن يوزر أو آيدي المستخدم الذي تريد رفعه مشرف\n{emojis.check_short()}")
        user_input = ask1.text.strip().replace("@", "")
    try:
        user = await client.get_users(user_input)
    except Exception:
        return await message.reply(f"{emojis.bullet()} فشل في جلب المستخدم. تأكد من صحة اليوزر أو الآيدي\n{emojis.check_short()}")
    try:
        await client.promote_chat_member(
            chat_id=message.chat.id,
            user_id=user.id,
            privileges=ChatPrivileges(
                can_promote_members=False,
                can_manage_video_chats=True,
                can_post_messages=True,
                can_invite_users=True,
                can_edit_messages=True,
                can_delete_messages=True,
                can_change_info=False
            )
        )
        await message.reply(f"<blockquote><b>{emojis.bullet()} تم رفع {user.mention} مشرف بنجاح\n{emojis.check_short()}</b></blockquote>")
    except Exception as e:
        await message.reply(f"{emojis.bullet()} فشل في رفع المشرف\n{emojis.check_short()}")

async def get_target_for_privs(client: Client, message: Message):
    if message.reply_to_message and message.reply_to_message.from_user:
        return message.reply_to_message.from_user
    text_parts = message.text.split() if message.text else []
    if len(text_parts) > 1:
        raw_target = text_parts[1]
        try:
            target_id = int(raw_target)
            return await client.get_users(target_id)
        except ValueError:
            try:
                return await client.get_users(raw_target.strip("@"))
            except Exception:
                pass
    return None


async def get_user_privileges_panel(client: Client, chat_id: int, user, is_self: bool = True):
    try:
        cae = await client.get_chat_member(chat_id, user.id)
    except Exception:
        cae = None

    chat_title = ""
    try:
        chat = await client.get_chat(chat_id)
        chat_title = chat.title or ""
    except Exception:
        pass

    b = emojis.bullet()

    if not cae or cae.status in [ChatMemberStatus.LEFT, ChatMemberStatus.BANNED]:
        text = f"<blockquote><b>{emojis.cross()} المستخدم ليس عضواً في هذه المجموعة حالياً.</b></blockquote>"
        return text, None

    if cae.status == ChatMemberStatus.OWNER:
        title = "أنت مالك المجموعة (المنشئ الأساسي)" if is_self else "مالك المجموعة (المنشئ الأساسي)"
        text = (
            f"<blockquote><b>{emojis.owner()}   {title}</b></blockquote>\n\n"
            f"<b>{b}   الحساب:</b> {user.mention}\n"
            f"<b>{b}   المجموعة:</b> {chat_title}\n"
            f"<b>{b}   الرتبة:</b> المالك 👑\n"
            f"<b>{b}   الصلاحيات:</b> كامل الصلاحيات الإدارية المطلقة دون أي قيود ✅"
        )
        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("إغلاق", callback_data="close_msg", style=ButtonStyle.DANGER),
            ]
        ])
        return text, keyboard

    if cae.status in [ChatMemberStatus.MEMBER, ChatMemberStatus.RESTRICTED]:
        title = "رتبتك الحالية: عضو" if is_self else "رتبة المستخدم: عضو"
        role_desc = "ليس لديك أي صلاحيات إشرافية في هذه المجموعة حالياً." if is_self else "ليس لديه أي صلاحيات إشرافية في هذه المجموعة حالياً."
        text = (
            f"<blockquote><b>{emojis.member()}   {title}</b></blockquote>\n\n"
            f"<b>{b}   الحساب:</b> {user.mention}\n"
            f"<b>{b}   المجموعة:</b> {chat_title}\n"
            f"<b>{b}   الرتبة:</b> عضو في المجموعة 👤\n"
            f"<b>{b}   الصلاحيات:</b> {role_desc}"
        )
        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("إغلاق", callback_data="close_msg", style=ButtonStyle.DANGER),
            ]
        ])
        return text, keyboard

    # ADMINISTRATOR
    privileges = cae.privileges
    perms_list = [
        ("حذف الرسائل", bool(privileges and getattr(privileges, "can_delete_messages", False)), "del"),
        ("تقييد الأعضاء", bool(privileges and getattr(privileges, "can_restrict_members", False)), "ban"),
        ("دعوة مستخدمين", bool(privileges and getattr(privileges, "can_invite_users", False)), "inv"),
        ("تثبيت الرسائل", bool(privileges and getattr(privileges, "can_pin_messages", False)), "pin"),
        ("إدارة المكالمات", bool(privileges and getattr(privileges, "can_manage_video_chats", False)), "vc"),
        ("تعديل المجموعة", bool(privileges and getattr(privileges, "can_change_info", False)), "info"),
        ("رفع مشرفين", bool(privileges and getattr(privileges, "can_promote_members", False)), "promo"),
        ("المشرف المجهول", bool(privileges and getattr(privileges, "is_anonymous", False)), "anon"),
        ("رسائل الترحيب", bool(privileges and getattr(privileges, "can_send_welcome_messages", False)), "welcome"),
        ("إدارة الالقاب", bool(privileges and getattr(privileges, "can_manage_tags", False)), "tags"),
        ("إدارة القصص", bool(privileges and (getattr(privileges, "can_post_stories", False) or getattr(privileges, "can_edit_stories", False))), "stories"),
    ]

    active_count = sum(1 for _, active, _ in perms_list if active)
    total_perms = len(perms_list)

    title_text = "لوحة فحص صلاحياتك الإشرافية" if is_self else "لوحة فحص صلاحيات المشرف"
    text = (
        f"<blockquote><b>{emojis.admin()}   {title_text}</b></blockquote>\n\n"
        f"<b>{b}   المشرف:</b> {user.mention}\n"
        f"<b>{b}   المجموعة:</b> {chat_title}\n"
        f"<b>{b}   نسبة الصلاحيات:</b> {active_count} من أصل {total_perms} صلاحيات\n\n"
        f"<blockquote><b>{emojis.bullet()}   الأزرار بالأسفل توضح الصلاحيات الممنوحة (الأخضر) والمعطلة (الأحمر):</b></blockquote>"
    )

    btn_rows = []
    row = []
    for label, active, key in perms_list:
        icon_id = emojis.btn_icon(5336859579563132110) if active else emojis.btn_icon(5278578973595427038)
        style = ButtonStyle.SUCCESS if active else ButtonStyle.DANGER
        row.append(InlineKeyboardButton(
            label,
            icon_custom_emoji_id=icon_id,
            callback_data=f"show_priv_status {key} {1 if active else 0}",
            style=style
        ))
        if len(row) == 2:
            btn_rows.append(row)
            row = []
    if row:
        btn_rows.append(row)

    btn_rows.append([
        InlineKeyboardButton("تحديث الصلاحيات", icon_custom_emoji_id=emojis.btn_icon(5916018400257118818), callback_data=f"refresh_privs {chat_id} {user.id} {1 if is_self else 0}", style=ButtonStyle.PRIMARY),
        InlineKeyboardButton("إغلاق", callback_data="close_msg", style=ButtonStyle.DANGER)
    ])

    keyboard = InlineKeyboardMarkup(btn_rows)
    return text, keyboard


@app.on_message(filters.command(["صلاحياتي"], "") & filters.group, group=115354)
async def my_privileges_cmd(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    user = message.from_user
    if not user:
        return
    text, keyboard = await get_user_privileges_panel(client, message.chat.id, user, is_self=True)
    await message.reply_text(text, reply_markup=keyboard)


@app.on_message(filters.command(["صلاحياته"], "") & filters.group, group=115355)
async def user_privileges_cmd(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    target_user = await get_target_for_privs(client, message)
    if not target_user:
        return await message.reply_text(
            f"<blockquote><b>{emojis.info()}   يرجى الرد على رسالة العضو أو كتابة معرفه/الأيدي بعد الأمر:\n"
            f"{emojis.bullet()}   مثال: <code>صلاحياته</code> بالرد\n"
            f"{emojis.bullet()}   أو: <code>صلاحياته @username</code></b></blockquote>"
        )
    text, keyboard = await get_user_privileges_panel(client, message.chat.id, target_user, is_self=False)
    await message.reply_text(text, reply_markup=keyboard)


@app.on_callback_query(filters.regex(r"^show_priv_status (\w+) (\d+)$"))
async def show_priv_status_cb(client, query):
    perm_key = query.matches[0].group(1)
    is_active = int(query.matches[0].group(2)) == 1
    labels = {
        "del": "حذف الرسائل",
        "ban": "تقييد وحظر الأعضاء",
        "inv": "دعوة المستخدمين",
        "pin": "تثبيت الرسائل",
        "vc": "إدارة المكالمات الصوتية والمرئية",
        "info": "تعديل معلومات المجموعة",
        "promo": "رفع وإضافة مشرفين جدد",
        "anon": "المشرف المجهول (إخفاء الهوية)",
        "welcome": "رسائل الترحيب",
        "tags": "إدارة الألقاب والرتب",
        "stories": "إدارة ونشر القصص",
    }
    name = labels.get(perm_key, "هذه الصلاحية")
    status_text = "مفعلة وممنوحة لهذا المشرف ✅" if is_active else "معطلة وغير ممنوحة لهذا المشرف 🚫"
    await query.answer(f"{name}: {status_text}", show_alert=True)


@app.on_callback_query(filters.regex(r"^refresh_privs (-?\d+) (\d+) (\d+)$"))
async def refresh_privileges_cb(client, query):
    chat_id = int(query.matches[0].group(1))
    target_user_id = int(query.matches[0].group(2))
    is_self = int(query.matches[0].group(3)) == 1

    try:
        target_user = await client.get_users(target_user_id)
    except Exception:
        target_user = query.from_user

    text, keyboard = await get_user_privileges_panel(client, chat_id, target_user, is_self=is_self)
    try:
        await query.edit_message_text(text, reply_markup=keyboard)
        await query.answer("تم تحديث وفحص الصلاحيات بنجاح ⚡")
    except Exception:
        await query.answer("الصلاحيات محدثة بالفعل ✅")


max_warnings = 3
ban_count = {}
from datetime import datetime, timedelta

def clean_old_warnings(admin_id):
    if admin_id in ban_count:
        now = datetime.now()
        ban_count[admin_id] = [
            warn_time for warn_time in ban_count[admin_id]
            if now - warn_time < timedelta(hours=24)
        ]
        if not ban_count[admin_id]:
            del ban_count[admin_id]

@app.on_message(filters.command(["منع التصفيه"], "") & filters.group , group=12016076)
async def change_warning_count(client, message):
    global max_warnings
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        user_id == OWNER_ID
    ])

    if allowed:
        ask1 = await zom_ask(client, message, f"{emojis.bullet()} أرسل الآن عدد التحذيرات الجديد\n{emojis.check_short()}")
        try:
            new_count = int(ask1.text.strip())
            await set_group_lock(message.chat.id, "warning_counts", new_count)
            await message.reply(f"{emojis.bullet()} تم تغيير عدد التحذيرات لهذه المجموعة إلى {new_count} بنجاح\n{emojis.check_short()}")
        except ValueError:
            await message.reply(f"{emojis.bullet()} يجب أن ترسل رقم صحيح!\n{emojis.cross_short()}")
    else:
        await message.reply(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل للأستخدام الأمر\n{emojis.cross_short()}")




@app.on_message(filters.command(["لقبي"], "")& filters.group, group=7272727866)
async def my_title(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    user_id = message.from_user.id if message.from_user else "None"
    chat_id = message.chat.id
    user = await client.get_chat_member(int(chat_id), user_id)    
    if user.status in [ChatMemberStatus.OWNER]:
        await message.reply_text(f"{emojis.owner()} مالك الجروب")
    elif user.status == ChatMemberStatus.MEMBER:
        await message.reply_text(f"{emojis.member()} عضو")
    elif user.status == ChatMemberStatus.ADMINISTRATOR:
        title = user.custom_title if user.custom_title else "مشرف"
        await message.reply_text(f"{emojis.admin()} {title}")

@app.on_message(filters.command(["لقبه"], "")& filters.group, group=72727866)
async def his_title(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if not message.reply_to_message or not message.reply_to_message.from_user:
        return
    user_id = message.reply_to_message.from_user.id
    chat_id = message.chat.id
    user = await client.get_chat_member(int(chat_id), user_id)    
    if user.status in [ChatMemberStatus.OWNER]:
        await message.reply_text(f"{emojis.owner()} مالك الجروب")
    elif user.status == ChatMemberStatus.MEMBER:
        await message.reply_text(f"{emojis.member()} عضو")
    elif user.status == ChatMemberStatus.ADMINISTRATOR:
        title = user.custom_title if user.custom_title else "مشرف"
        await message.reply_text(f"{emojis.admin()} {title}")
    
@app.on_message(filters.command(["تنزيل مشرف", "ت م"], "") & filters.group, group=51315531)
async def demote_admin(client, message):
    user_id = message.from_user.id if message.from_user else None
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    allowed = any([
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة مالك على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    args = message.text.split(maxsplit=2)
    target_user = None
    if message.reply_to_message and message.reply_to_message.from_user:
        target_user = message.reply_to_message.from_user.id
    elif len(args) >= 3:
        target = args[2]
        try:
            if target.startswith("@"):
                user = await client.get_users(target)
                target_user = user.id
            elif target.isdigit():
                user = await client.get_users(int(target))
                target_user = user.id
        except Exception:
            return await message.reply_text(f"{emojis.bullet()} لا يمكن العثور على المستخدم\n{emojis.cross_short()}")
    else:
        return await message.reply_text(f"{emojis.bullet()} يجب الرد على رسالة المشرف أو كتابة معرفه بعد الأمر\n{emojis.cross_short()}")
    try:
        await client.restrict_chat_member(
            chat_id=message.chat.id,
            user_id=target_user,
            permissions=ChatPermissions()
        )
        await message.reply_text(f"{emojis.bullet()} تم تنزيل المشرف بنجاح\n{emojis.check_short()}")
    except Exception as e:
        await message.reply_text(f"{emojis.bullet()} لم أستطع تنزيله\n{emojis.cross_short()}")

unmute_permissions = ChatPermissions(
    can_send_messages=True,
    can_send_media_messages=True,
    can_send_polls=True,
    can_change_info=False,
    can_invite_users=True,
    can_pin_messages=False,
)
mute_permission = ChatPermissions(
    can_send_messages=False,
    can_send_media_messages=False,
    can_send_polls=False,
    can_add_web_page_previews=False,
    can_change_info=False,
    can_pin_messages=False,
    can_invite_users=True,
)

@app.on_message(filters.command(["تنزيل المشرفين"], "")& filters.group, group=51300531) 
async def mwasute(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة مالك على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    try:	   	
        count = 0
        async for admin in client.get_chat_members(message.chat.id, filter=enums.ChatMembersFilter.ADMINISTRATORS):
            user = admin.user

            if user.is_bot:
                continue

            try:
                await client.restrict_chat_member(chat_id=message.chat.id, user_id=user.id, permissions=unmute_permissions)
                count += 1
            except:
                continue
        if count == 0:
            return await message.reply_text(f"{emojis.bullet()} لم أتمكن من تنزيل أي مشرف، تأكد من الصلاحيات\n{emojis.cross_short()}")
        else:
            return await message.reply_text(f"{emojis.bullet()} تم تنزيل {count} مشرف من المجموعة بنجاح\n{emojis.check_short()}")
    except Exception as e:
        return await message.reply_text(f"{emojis.bullet()} حدث خطأ أثناء محاولة تنفيذ العملية {e}\n{emojis.cross_short()}")

###################################################### الحمايه ####################################################

@app.on_message(filters.command(["مين ضافني"], "")& filters.group, group=725458)
@app.on_message(filters.new_chat_members & filters.group)
async def get_invited_by(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    try:
        invited_users = message.new_chat_members
        for user in invited_users:
            inviter = user.invited_by
            if inviter is None:
                continue
            inviter_name = f"{inviter.first_name}" if inviter.last_name else inviter.first_name
            await message.reply_text(f"الشخص الذي قام بدعوتك هو: {inviter_name}")
    except Exception as e:
        pass

@app.on_message(filters.command(["وقت الانضمام"], "")& filters.group, group=727272786667)
async def jointime(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    user_id = message.from_user.id if message.from_user else "None"
    chat_id = message.chat.id
    user = await client.get_chat_member(int(chat_id), user_id)
    join_date = user.joined_date.timestamp()
    join_time = datetime.utcfromtimestamp(join_date).strftime('%Y-%m-%d %H:%M:%S')
    await message.reply_text(f"الوقت الذي انضممت فيه للمجموعة: {join_time}")

@app.on_message(filters.command(["مين رفعني"], "")& filters.group, group=75452)
async def get_promoted_by(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    chat_id = message.chat.id
    user_id = message.from_user.id if message.from_user else "None"
    member = await client.get_chat_member(int(chat_id), user_id)  
    if member.promoted_by:
        promoted_by = member.promoted_by.first_name
        await message.reply_text(f"تم رفعك مشرف بواسطة : {promoted_by}")
    else:
        await message.reply_text(f"مفيش حد رفعك مشرف للاسف {emojis.sparkle()}{emojis.heart()}")
     


@app.on_message(filters.regex(r'تغير اسم الجروب')& filters.group, group=713000)
async def set_namde(client, message):     
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False 
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        is_group_owner(message.chat.id, user_id),
        is_main_developer(user_id),
        is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة مالك على الأقل لإستخدام الأمر\n{emojis.cross_short()}")
    
    ask1 = await zom_ask(client, message, f"{emojis.bullet()} حسنا قم بارسال الاسم الجديد\n{emojis.check_short()}")
    text = ask1.text
    try:
        await client.set_chat_title(message.chat.id, text)
        await message.reply_text("تم تغيير اسم الجروب بنجاح ")   
    except Exception as e:
        await message.reply_text(f"حدث خطأ في تغيير الاسم: {str(e)}")
      
        
@app.on_message(filters.regex(r'تغير اسم القناه') & filters.channel, group=7798897130)
async def set_namde(client, message):   
    ask1 = await zom_ask(client, message, f"{emojis.bullet()} حسنا قم بارسال الاسم الجديد\n{emojis.check_short()}")
    text = ask1.text
    try:
        await client.set_chat_title(message.chat.id, text)
        await message.reply_text("تم تغيير اسم القناة بنجاح ")   
    except Exception as e:
        await message.reply_text(f"خطا في تغيير الاسم: {str(e)}")
        
        
@app.on_message(filters.regex(r'تغير بايو الجروب') & filters.group, group=712312330)
async def set_nme(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        is_group_owner(message.chat.id, user_id),
        is_main_developer(user_id),
        is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة مالك على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    ask1 = await zom_ask(client, message, f"{emojis.bullet()} حسنا قم بارسال البايو الجديد\n{emojis.check_short()}")
    text = ask1.text
    try:
        await client.set_chat_description(message.chat.id, text)
        await message.reply_text("تم تغيير بايو الجروب بنجاح!")
    except Exception as e:
        await message.reply_text(f"حدث خطأ في تغيير الاسم: {str(e)}")
 
@app.on_message(filters.regex(r'تغير صوره الجروب') & filters.group, group=74654130)
async def set_nme(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        is_group_owner(message.chat.id, user_id),
        is_main_developer(user_id),
        is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة مالك على الأقل لإستخدام الأمر\n{emojis.cross_short()}")
    
    ask1 = await zom_ask(client, message, f"{emojis.bullet()} حسنا قم بارسال الصوره الجديد\n{emojis.photo()}")
    photo = ask1.photo
    photo = await client.download_media(photo)
    try:
        await client.set_chat_photo(message.chat.id, photo=photo)
        await message.reply_text("تم تغيير صورة الجروب بنجاح")
    except Exception as e:
        await message.reply_text(f"حدث خطأ في تغيير الصورة: {str(e)}")

@app.on_message(filters.regex(r'تغير البايو') & filters.channel, group=779977130)
async def set_nahme(client, message): 
    ask1 = await zom_ask(client, message, f"{emojis.bullet()} حسنا قم بارسال البايو الجديد\n{emojis.check_short()}")
    text = ask1.text
    try:
        await client.set_chat_description(message.chat.id, text)
        await message.reply_text("تم تغيير بايو القناة بنجاح!")
    except Exception as e:
        await message.reply_text(f"خطا في تغيير الاسم: {str(e)}")

@app.on_message(filters.new_chat_photo)
async def source_devvarphoto(client, message):
    chat_id = message.chat.id
    photo = await client.download_media(message.chat.photo.big_file_id)
    await client.send_photo(chat_id=chat_id, photo=photo, caption=f"حلوه صوره الجروب الجديده \n الشخص الي غيرها ده : {message.from_user.mention}")
    
@app.on_message(filters.new_chat_title)
async def source_devvarphoto(client, message):
    await client.send_message(message.chat.id, f"حلو اسم جروب الجديد \n\n الشخص الي غيره ده :\n[{message.from_user.mention}] \n الاسم الجديد للجروب :\n[{message.chat.title}]  ") 
    
@app.on_message(filters.regex(r'تغير الصوره') & filters.channel, group=71889789730)
async def set_nme(client, message):
    ask1 = await zom_ask(client, message, f"{emojis.bullet()} حسنا قم بارسال الصورة الجديد\n{emojis.photo()}")
    photo = ask1.photo
    photo = await client.download_media(photo)
    try:
        await client.set_chat_photo(message.chat.id, photo=photo)
        await message.reply_text("تم تغيير صورة القناه بنجاح")
    except Exception as e:
        await message.reply_text(f"حدث خطأ في تغيير الصورة: {str(e)}")
        
@app.on_message(filters.group & filters.regex(r"^مسح\s?(\d+)?$"), group=71300212878)
async def delete_message(client: Client, message: Message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return
    
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    try:
        if message.reply_to_message:
            await client.delete_messages(message.chat.id, [message.id, message.reply_to_message.id])
        else:
            match = message.matches[0]
            count = int(match.group(1)) if match.group(1) else 0
            
            if count == 0:
                await message.reply_text(f"{emojis.bullet()} يجب تحديد عدد الرسائل للمسح أو الرد على رسالة\nمثال: `مسح 10`\n{emojis.cross_short()}")
                return

            if count > 100:
                count = 100

            # Blind deletion: Bots cannot fetch history but can delete by ID.
            # We guess the IDs by going backwards from the current message ID.
            start_id = message.id
            messages_to_delete = [start_id - i for i in range(count + 1)]
            
            try:
                await client.delete_messages(message.chat.id, messages_to_delete)
            except Exception:
                pass
            
            status_msg = await client.send_message(message.chat.id, f"{emojis.bullet()} تم مسح {len(messages_to_delete) - 1} رسالة بنجاح\n{emojis.check_short()}")
            await asyncio.sleep(5)
            await status_msg.delete()
    except Exception as e:
        print(f"Error in delete_message: {e}")

@app.on_message(filters.command(["طرد البوتات"], "") & filters.group, group=50789787)
async def ban_bots(client: Client, message: Message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n{emojis.cross_short()}")
    
    count = 0
    async for member in client.get_chat_members(message.chat.id, filter=enums.ChatMembersFilter.BOTS):
        if member.user.is_bot:
            try:
                await client.ban_chat_member(message.chat.id, member.user.id)
                count += 1
            except Exception as e:
                print(f"Error banning bot: {e}")
    
    if count > 0:
        await message.reply_text(f"{emojis.bullet()} تم طرد {count} بوت بنجاح\n{emojis.check_short()}")
    else:
        await message.reply_text("لا توجد بوتات لطردها")

@app.on_message(filters.command(["البوتات", "كشف البوتات"], "") & filters.group, group=644585)
async def list_bots(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_vip(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة مميز على الأقل لإستخدام الأمر\n{emojis.cross_short()}")
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    bot_usernames = []
    count = 0 
    async for member in client.get_chat_members(message.chat.id, filter=enums.ChatMembersFilter.BOTS):
        if member.user.is_bot:
            bot_usernames.append("@" + member.user.username)
            count += 1

    if count > 0:
        bot_list = "\n".join(bot_usernames)
        await message.reply_text(f"عدد البوتات في المجموعة: {count} \n يوزرات البوتات: {bot_list}")
    else:
        await message.reply_text("لا يوجد بوتات في المجموعة.")
  
@app.on_message(filters.command(["المشرفين"], "") & filters.group, group=5454)
async def list_administrators(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_vip(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة مميز على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    user_id = message.chat.id
    admin_usernames = []
    count = 0
    async for member in client.get_chat_members(message.chat.id):
        if member.status in [ChatMemberStatus.OWNER, ChatMemberStatus.ADMINISTRATOR]:
            if member.user.username:
                admin_usernames.append("@" + member.user.username)
            else:
                admin_usernames.append(member.user.first_name)
            count += 1

    if count > 0:
        admin_list = "\n".join(filter(None, admin_usernames))
        await message.reply_text(f"عدد المشرفين في المجموعة: {count} \n يوزرات المشرفين: {admin_list}\n")
    else:
        await message.reply_text("لا يوجد مشرفين في المجموعة.")
  
@app.on_message(filters.command(["الحسابات المحذوفه"], "") & filters.group, group=5)
async def list_bots(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_vip(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة مميز على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    count = 0 
    async for member in client.get_chat_members(message.chat.id):
        if member.user.is_deleted:
            count += 1

    if count > 0:
        await message.reply_text(f"عدد الأعضاء الذين لديهم حسابات محذوفة في المجموعة: {count}")
    else:
        await message.reply_text("لا يوجد أعضاء لديهم حسابات محذوفة في المجموعة.")

@app.on_message(filters.command(["الغاء تثبيت","غ ث"], "")& filters.group, group=77723) 
async def unpin_message(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    chat_id = message.chat.id
    reply_msg_id = message.reply_to_message_id  
    try:
        await client.unpin_chat_message(chat_id, message_id=reply_msg_id) 
        await message.reply_text(f"تم إلغاء تثبيت الرسالة بنجاح {emojis.check()} {emojis.heart()}")
    except Exception as e:
        print(e)
        await message.reply_text("حدث خطأ أثناء إلغاء تثبيت الرسالة")

@app.on_message(filters.command(["تثبيت", "ث"], "")& filters.group, group=733) 
async def pin_message(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    chat_id = message.chat.id
    reply_msg_id = message.reply_to_message_id
    try:
        await client.pin_chat_message(chat_id, reply_msg_id)
        await message.reply_text(f"تم تثبيت الرسالة بنجاح {emojis.check()} {emojis.heart()}")
    except Exception as e:
        print(e)
        await message.reply_text("حدث خطأ أثناء تثبيت الرسالة.")

# —————————————————————————————— Mute commands (كتم) ——————————————————————————————

@app.on_message(filters.command(["تعطيل اطردني", "قفل اطردني"], "") & filters.group, group=199770)
async def etrodnylock(client: Client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    if await is_locked(message.chat.id, "kickme_lock"):
        return await message.reply_text(f"{emojis.bullet()} هذا الأمر معطل من قبل\n{emojis.cross_short()}")

    await set_group_lock(message.chat.id, "kickme_lock", True)
    return await message.reply_text(f"{emojis.bullet()} تم تعطيل اطردني بنجاح\n{emojis.check_short()}")

        
@app.on_message(filters.command(["فتح اطردني", "تفعيل اطردني"], "") & filters.group, group=9994448)
async def etrodnyopen(client: Client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    if not await is_locked(message.chat.id, "kickme_lock"):
        return await message.reply_text(f"{emojis.bullet()} هذا الأمر مفعل من قبل\n{emojis.cross_short()}")

    await remove_group_lock(message.chat.id, "kickme_lock")
    return await message.reply_text(f"{emojis.bullet()} تم تفعيل اطردني بنجاح\n{emojis.check_short()}")

@app.on_message(filters.command(["اطردني"], "")& filters.group, group=222668)
async def fire_user(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if await is_locked(message.chat.id, "kickme_lock"):
        return await message.reply_text(f"{emojis.bullet()} اطردني معطل فى المجموعة قم بتفعيله\n{emojis.cross_short()}")
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[buttons.confirm_btn("confirm_kick", text="نعم"), buttons.cancel("cancel_kick", text="لا")]])
    await message.reply_text("هل أنت متأكد أنك تريد أن أقوم بطردك من الدردشة؟", reply_markup=keyboard)

@app.on_callback_query(filters.regex("^cancel_kick"))
async def handle_cancel_kick(client, callback_query):
    await callback_query.message.edit_text("تم إلغاء طلب الطرد. سعداء بأنك ستبقى معنا!")

@app.on_callback_query(filters.regex("^confirm_kick"))
async def handle_confirm_kick(client, callback_query):
    await client.ban_chat_member(callback_query.message.chat.id, callback_query.from_user.id)
    await callback_query.message.edit_text("تم طردك بنجاح. إذا كنت بحاجة للبقاء، فأهلاً بك دائمًا!")


tom_max = 3
@app.on_message(filters.command("انذار", "")& filters.group, group=586873) 
async def tom(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    usr = await client.get_users(message.reply_to_message.from_user.id)
    name = usr.first_name 
    username = f"@{message.reply_to_message.from_user.username}"
    me = message.from_user.id
    user_id = message.reply_to_message.from_user.id
    chat_id = message.chat.id
    user_id = message.reply_to_message.from_user.id
    chat_id = str(message.chat.id)
    
    # Using persistent warning_counts proxy
    chat_warnings = warning_counts.get(chat_id, {})
    current_warns = chat_warnings.get(str(user_id), 0)
    new_warns = current_warns + 1
    
    chat_warnings[str(user_id)] = new_warns
    await warning_counts.set(chat_id, chat_warnings)

    await message.reply_text(f"{emojis.bullet()} المستخدم ← {username}\n{emojis.warning()} تم اعطاءه {new_warns} انذار من اصل 3")
    if new_warns >= tom_max:
        try:
         chat_warnings.pop(str(user_id), None)
         await warning_counts.set(chat_id, chat_warnings)
         await message.reply("تم طرد العضو بسب وصوله للحد الاقصي من الانذارات")    
         await client.ban_chat_member(message.chat.id, user_id)
        except:
         await message.reply("مش عارف اطردو")    
#################################################### الدردشه ############################################################
#################################################### كتم وحظر وتقييد ############################################################



@app.on_callback_query(filters.regex("^unbanrep (\\d+) (\\d+)$"))
async def unmute_cb(client: Client, callback_query: CallbackQuery):
    data = callback_query.data.split(" ")
    admin_id = int(data[1])
    user_id = int(data[2])
    if callback_query.from_user.id != admin_id:
        await callback_query.answer(f"صاحب الأمر هو فقط من يستطيع الضغط على الزر {emojis.mask()}", show_alert=True)
        return

    chat_id = str(callback_query.message.chat.id)
    if await is_muted(chat_id, user_id):
        await remove_muted_user(chat_id, user_id)
        await callback_query.message.edit_text(f"{emojis.check()} تم إلغاء الكتم بنجاح.")
    else:
        await callback_query.answer(f"{emojis.warning()} المستخدم مش مكتوم.", show_alert=True)


@app.on_message(filters.regex(r"^(الغاء كتم|الغاء الكتم)$"), group=140312)
async def unmute_user(client, message):
    user_id = message.from_user.id if message.from_user else None
    if not await mod.is_mod_allowed(message, user_id):
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    is_subscribed = await checkg_member_status(user_id, message)
    if not is_subscribed:
        return False
    
    target_id, target_mention = await mod.get_target_user(client, message)
    if not target_id:
        return await message.reply_text(f"{emojis.cross()} يجب الرد على شخص أو كتابة يوزر/آيدي بعد الأمر")

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if await is_muted(chat_id, target_id):
        await remove_muted_user(chat_id, target_id)
        await message.reply_text(f"{emojis.check()} تم إلغاء كتم {target_mention} بنجاح")
    else:
        await message.reply_text(f"{emojis.warning()} المستخدم {target_mention} مش مكتوم.")
  
@app.on_message(filters.all & filters.group, group=1548578)
async def handle_mssage(client, message):
    if not message.from_user:
        return
    
    user_id = message.from_user.id
    if user_id in {OWNER_ID, zombie_id}:
        return
    
    chat_id = str(message.chat.id)
    
    # Check Global Ban (Blacklist)
    if user_id in app.bl_users or user_id in await db.get_blacklisted(False):
        try:
            await client.ban_chat_member(message.chat.id, user_id)
            await message.delete()
            return
        except Exception:
            pass

    # Check Global Mute — حذف رسايل المكتومين عام
    if await mod.is_gmuted(user_id):
        try:
            await message.delete()
        except Exception:
            pass

    # Check Per-Chat Ban (MongoDB)
    if await is_banned(chat_id, user_id):
        try:
            await client.ban_chat_member(message.chat.id, user_id)
            await message.delete()
            return
        except Exception:
            pass

    # Check Mute (MongoDB)
    if await is_muted(chat_id, user_id):
        try:
            await message.delete()
        except Exception:
            pass


@app.on_message(filters.regex(r"^مسح المحظورين$")& filters.group, group=410021312)
async def clear_baned_users(client: Client, message: Message):
    chat_id = message.chat.id
    unbanned = 0
    failed = 0
    await message.reply(f"{emojis.bullet()} جارٍ مسح المحظورين...\n{emojis.check_short()}")
    try:
        async for member in client.get_chat_members(chat_id, filter=enums.ChatMembersFilter.BANNED):
            try:
                await client.unban_chat_member(chat_id, member.user.id)
                unbanned += 1
            except Exception:
                failed += 1
                continue
        await message.reply(f"{emojis.bullet()} تم إلغاء حظر {unbanned} عضوًا\n{emojis.check_short()}")
    except Exception as e:
        pass

@app.on_message(filters.regex(r"^المكتومين$"), group=149888312)
async def get_rmuted_users(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_vip(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة مميز على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    is_subscribed = await checkg_member_status(user_id, message)
    if not is_subscribed:
        return
    
    if not message.from_user:
        return
    chat_id = str(message.chat.id)

    # All mutes are now stored in db.locks under "muted_users" key
    group_locks = db.locks.get_data(chat_id) or {}
    muted_list = group_locks.get("muted_users", [])
    count = len(muted_list)
    
    if count == 0:
        return await message.reply_text(f"{emojis.bullet()} لا يوجد مكتومين في هذه المجموعة.")

    user_mentions = [str(uid) for uid in muted_list]
    response = f"{emojis.bullet()} قائمة المكتومين وعددهم : {count}\n" + "\n".join(user_mentions)
    await message.reply_text(response)


######################################################## حظر عام ####################################################
@app.on_message(filters.regex(r"^مسح المكتومين$"), group=121199312)
async def unmute_all(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    chat_id = message.chat.id
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    if not message.from_user:
        return
    chat_id = str(message.chat.id)

    group_locks = db.locks.get_data(chat_id) or {}
    muted_list = group_locks.get("muted_users", [])
    if not muted_list:
        return await message.reply_text(f"{emojis.bullet()} لا يوجد مستخدمين مكتومين")

    count = len(muted_list)
    group_locks["muted_users"] = []
    await db.locks.set(chat_id, group_locks)
    await message.reply_text(f"{emojis.bullet()} تم مسح كتم {count} عضو بنجاح {emojis.check_short()}")

@app.on_message(filters.command(["كتمه"], "") & filters.group, group=345569)
async def temp_mute_user(client, message):
    if not message.from_user:
        return
    user_id = message.from_user.id
    if not await mod.is_mod_allowed(message, user_id):
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    is_subscribed = await checkg_member_status(user_id, message)
    if not is_subscribed:
        return False

    if not message.reply_to_message or not message.reply_to_message.from_user:
        return await message.reply_text(f"{emojis.warning()} خطأ، يرجى الرد على رسالة الشخص ثم كتابة الأمر مثل 'كتمه 10'")

    target = message.reply_to_message.from_user
    if target.id in [zombie_id, OWNER_ID]:
        return await message.reply_text(f"عيب اقدع ده المبرمج زومبي {emojis.mask()}")

    parts = message.text.split()
    if len(parts) != 2 or not parts[1].isdigit():
        return await message.reply_text(f"{emojis.warning()} خطأ، يرجى كتابة الأمر بشكل صحيح مثل 'كتمه 10' (ثواني)")
    seconds = int(parts[1])

    chat_id = str(message.chat.id)
    await add_muted_user(chat_id, target.id)
    await message.reply_text(f"{emojis.check()} تم كتم {target.mention} لمدة {seconds} ثانية.")
    await asyncio.sleep(seconds)
    await remove_muted_user(chat_id, target.id)

@app.on_message(filters.regex(r"^تعطيل الحظر$") & filters.group, group=12080)
async def disable_ban_lock(client: Client, message: Message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if not await is_locked(chat_id, "ban_lock"):
        return await message.reply(f"{emojis.bullet()} الحظر , الطرد , التقييد معطل بالفعل\n{emojis.cross_short()}")

    await set_group_lock(chat_id, "ban_lock", False)
    await message.reply(f"{emojis.bullet()} تم تعطيل الحظر , الطرد , التقييد\n{emojis.check_short()}")

@app.on_message(filters.regex(r"^تفعيل الحظر$") & filters.group, group=1280)
async def enable_ban_lock(client: Client, message: Message):
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if await is_locked(chat_id, "ban_lock"):
        return await message.reply(f"{emojis.bullet()} الحظر , الطرد , التقييد مفعل بالفعل\n{emojis.cross_short()}")

    await set_group_lock(chat_id, "ban_lock", True)
    await message.reply(f"{emojis.bullet()} تم تفعيل الحظر , الطرد , التقييد\n{emojis.check_short()}")

async def is_ban_enabled(chat_id):
    return await is_locked(chat_id, "ban_lock")

banned_users = {} # Changed from list to dict for per-chat tracking
@app.on_message(filters.regex(r"^(?:طرد|حظر)(?:\s+(?!عام)\S+)?$") & filters.group, group=726262728656)
async def ban_uhhser(client, message):
    chat_id = str(message.chat.id)
    if not await is_locked(chat_id, "ban_lock"):
        return await message.reply(f"{emojis.bullet()} الامر معطل فى هذا الجروب\n{emojis.cross_short()}")
    
    user_id = message.from_user.id if message.from_user else None
    if not await mod.is_mod_allowed(message, user_id):
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    is_subscribed = await checkg_member_status(user_id, message)
    if not is_subscribed:
        return False
    
    target_id, target_mention = await mod.get_target_user(client, message)
    if not target_id:
        return await message.reply_text(f"{emojis.cross()} يجب الرد على شخص أو كتابة يوزر/آيدي بعد الأمر")

    if target_id == user_id:
        return await message.reply_text(f"{emojis.bullet()} لا يمكنك حظر نفسك\n{emojis.cross_short()}")

    if target_id == zombie_id:
        return await message.reply_text(f"{emojis.bullet()} عيب اقدع ده المبرمج زومبي {emojis.mask()}\n{emojis.cross_short()}")
        
    if target_id == OWNER_ID:
        return await message.reply_text(f"{emojis.bullet()} لا يمكنك حظر مالك البوت\n{emojis.cross_short()}")

    try:
        member = await message.chat.get_member(target_id)
        if member.status in [ChatMemberStatus.OWNER, ChatMemberStatus.ADMINISTRATOR]:
            return await message.reply(f"{emojis.warning()} لا يمكنك حظر المطورين أو المسؤولين!")
    except Exception:
        pass

    chat_id = str(message.chat.id)
    if await is_banned(chat_id, target_id):
        await message.reply_text(f"{emojis.warning()} المستخدم {target_mention} محظور بالفعل.")
        return

    if await mod.ban_user(client, message.chat.id, target_id):
        await add_banned_user(chat_id, target_id)
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton(f"إلغاء الحظر", callback_data=f"unban {message.from_user.id} {target_id}")]
        ])
        await message.reply_text(f"{emojis.check()} تم حظر المستخدم {target_mention} بنجاح.", reply_markup=keyboard)
    else:
        await message.reply_text(f"{emojis.cross()} فشل في حظر المستخدم. تأكد من صلاحيات البوت.")

@app.on_message(filters.command(["الغاء حظر"], "") & filters.group, group=72626256)
async def unban_uhhser(client, message):
    global banned_users
    user_id = message.from_user.id if message.from_user else None
    if not await mod.is_mod_allowed(message, user_id):
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    is_subscribed = await checkg_member_status(user_id, message)
    if not is_subscribed:
        return False
        
    target_id, target_mention = await mod.get_target_user(client, message)
    if not target_id:
        return await message.reply_text(f"{emojis.cross()} يجب الرد على شخص أو كتابة يوزر/آيدي بعد الأمر")
    
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    if await mod.unban_user(client, message.chat.id, target_id):
        await remove_banned_user(chat_id, target_id)
        await message.reply_text(f"{emojis.check()} تم الغاء حظر المستخدم {target_mention} بنجاح.")
    else:
        await message.reply_text(f"{emojis.warning()} المستخدم {target_mention} مش محظور اصلا.")

@app.on_callback_query(filters.regex("^unban (\\d+) (\\d+)$"))
async def unban_Suser(client: Client, callback_query):
    data = callback_query.data.split(" ")
    admin_id = int(data[1])
    user_id = int(data[2])
    if callback_query.from_user.id != admin_id:
        await callback_query.answer(f"{emojis.cross()} لا يمكنك استخدام هذا الزر، فقط المسؤول عن الحظر يستطيع ذلك!", show_alert=True)
        return
    chat_id = str(callback_query.message.chat.id)
    if await mod.unban_user(client, callback_query.message.chat.id, user_id):
        await remove_banned_user(chat_id, user_id)
        await callback_query.answer(f"{emojis.check()} تم إلغاء الحظر بنجاح.", show_alert=True)
        await callback_query.message.edit_text(f"{emojis.check()} تم إلغاء حظر المستخدم بنجاح.")
    else:
        await callback_query.answer(f"{emojis.cross()} فشل في إلغاء الحظر أو المستخدم غير محظور!", show_alert=True)

# —————————————————————————————————————— Mute commands (كتم) ——————————————————————————————————————

@app.on_message(filters.regex(r"^كتم(?:\s+(?!عام)\S+)?$") & filters.group, group=72626259)
async def mute_command(client, message):
    user_id = message.from_user.id if message.from_user else None
    if not await mod.is_mod_allowed(message, user_id):
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    is_subscribed = await checkg_member_status(user_id, message)
    if not is_subscribed:
        return False
    
    target_id, target_mention = await mod.get_target_user(client, message)
    if not target_id:
        return await message.reply_text(f"{emojis.cross()} يجب الرد على شخص أو كتابة يوزر/آيدي بعد الأمر")

    if target_id == user_id:
        return await message.reply_text(f"{emojis.bullet()} لا يمكنك كتم نفسك\n{emojis.cross_short()}")

    try:
        member = await message.chat.get_member(target_id)
        if member.status in [ChatMemberStatus.OWNER, ChatMemberStatus.ADMINISTRATOR]:
            return await message.reply(f"{emojis.warning()} لا يمكنك كتم المطورين أو المسؤولين!")
    except Exception:
        pass

    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    
    if await is_muted(chat_id, target_id):
        return await message.reply_text(f"{emojis.warning()} المستخدم {target_mention} مكتوم بالفعل.")
    
    await add_muted_user(chat_id, target_id)
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"الغاء الكتم", callback_data=f"unbanrep {message.from_user.id} {target_id}")]
    ])
    await message.reply_text(f"{emojis.check()} تم كتم المستخدم {target_mention} بنجاح.", reply_markup=keyboard)

# —————————————————————————————————————— Global Ban (حظر عام) ——————————————————————————————————————

@app.on_message(filters.command(["حظر عام", "حظر المستخدم عام", "حظر عام 📛"], "") & (filters.group | filters.private), group=72626257)
async def gban_handler(client, message):
    user_id = message.from_user.id if message.from_user else None
    if user_id not in [OWNER_ID, zombie_id] and not await is_main_developer(user_id):
        return await message.reply_text(f"{emojis.bullet()} هذا الأمر للمطورين فقط\n{emojis.cross_short()}")

    target_id, target_mention = await mod.get_target_user(client, message)
    if not target_id:
        return await message.reply_text(f"{emojis.cross()} يجب الرد على شخص أو كتابة يوزر/آيدي بعد الأمر")

    if target_id in [OWNER_ID, zombie_id] or await is_main_developer(target_id):
        return await message.reply_text(f"{emojis.bullet()} لا يمكنك حظر مطور عاميا\n{emojis.cross_short()}")

    if await mod.gban_user(target_id):
        # Kick from current chat as well (في الجروبات فقط — الخاص لا يُطرد منه)
        if message.chat.type in [ChatType.GROUP, ChatType.SUPERGROUP]:
            await mod.ban_user(client, message.chat.id, target_id)
        await message.reply_text(f"{emojis.check()} تم حظر المستخدم {target_mention} عامياً من جميع المجموعات.")
    else:
        await message.reply_text(f"{emojis.warning()} المستخدم {target_mention} محظور عامياً بالفعل.")

@app.on_message(filters.command(["الغاء حظر عام", "الغاء الحظر العام", "الغاء حظر عام 🛑"], "") & (filters.group | filters.private), group=72626258)
async def ungban_handler(client, message):
    user_id = message.from_user.id if message.from_user else None
    if user_id not in [OWNER_ID, zombie_id] and not await is_main_developer(user_id):
        return await message.reply_text(f"{emojis.bullet()} هذا الأمر للمطورين فقط\n{emojis.cross_short()}")

    target_id, target_mention = await mod.get_target_user(client, message)
    if not target_id:
        return await message.reply_text(f"{emojis.cross()} يجب الرد على شخص أو كتابة يوزر/آيدي بعد الأمر")

    if await mod.ungban_user(target_id):
        # Unban from current chat too (في الجروبات فقط — الخاص لا يُفك منه)
        if message.chat.type in [ChatType.GROUP, ChatType.SUPERGROUP]:
            await mod.unban_user(client, message.chat.id, target_id)
        await message.reply_text(f"{emojis.check()} تم إلغاء حظر المستخدم {target_mention} عامياً.")
    else:
        await message.reply_text(f"{emojis.warning()} المستخدم {target_mention} مش محظور عامياً اصلا.")

# —————————————————————————————————————— Global Mute (كتم عام) ——————————————————————————————————————

@app.on_message(filters.command(["كتم عام", "كتم عام 🔕"], "") & (filters.group | filters.private), group=72626260)
async def gmute_handler(client, message):
    user_id = message.from_user.id if message.from_user else None
    if user_id not in [OWNER_ID, zombie_id] and not await is_main_developer(user_id):
        return await message.reply_text(f"{emojis.bullet()} هذا الأمر للمطورين فقط\n{emojis.cross_short()}")

    target_id, target_mention = await mod.get_target_user(client, message)
    if not target_id:
        return await message.reply_text(f"{emojis.cross()} يجب الرد على شخص أو كتابة يوزر/آيدي بعد الأمر")

    if target_id in [OWNER_ID, zombie_id] or await is_main_developer(target_id):
        return await message.reply_text(f"{emojis.bullet()} لا يمكنك كتم مطور عاميا\n{emojis.cross_short()}")

    if await mod.gmute_user(target_id):
        await message.reply_text(f"{emojis.check()} تم كتم المستخدم {target_mention} عامياً من جميع المجموعات.")
    else:
        await message.reply_text(f"{emojis.warning()} المستخدم {target_mention} مكتوم عامياً بالفعل.")

@app.on_message(filters.command(["الغاء كتم عام", "الغاء كتم عام 🔔"], "") & (filters.group | filters.private), group=72626261)
async def ungmute_handler(client, message):
    user_id = message.from_user.id if message.from_user else None
    if user_id not in [OWNER_ID, zombie_id] and not await is_main_developer(user_id):
        return await message.reply_text(f"{emojis.bullet()} هذا الأمر للمطورين فقط\n{emojis.cross_short()}")

    target_id, target_mention = await mod.get_target_user(client, message)
    if not target_id:
        return await message.reply_text(f"{emojis.cross()} يجب الرد على شخص أو كتابة يوزر/آيدي بعد الأمر")

    if await mod.ungmute_user(target_id):
        await message.reply_text(f"{emojis.check()} تم إلغاء كتم المستخدم {target_mention} عامياً.")
    else:
        await message.reply_text(f"{emojis.warning()} المستخدم {target_mention} مش مكتوم عامياً اصلا.")

@app.on_message(filters.command(["المكتومين عام", "المكتومين عام 🤐"], "") & (filters.group | filters.private), group=72626262)
async def gmuted_list_handler(client, message):
    user_id = message.from_user.id if message.from_user else None
    if user_id not in [OWNER_ID, zombie_id] and not await is_main_developer(user_id):
        return await message.reply_text(f"{emojis.bullet()} هذا الأمر للمطورين فقط\n{emojis.cross_short()}")

    gmuted = await mod.get_gmuted()
    count = len(gmuted)
    if count == 0:
        return await message.reply_text(f"{emojis.bullet()} لا يوجد مستخدمين مكتومين عامياً.")

    lines = []
    for uid in gmuted:
        try:
            u = await client.get_users(int(uid))
            lines.append(f"• {u.mention} (`{uid}`)")
        except Exception:
            lines.append(f"• `{uid}`")
    text = f"{emojis.bullet()} قائمة المكتومين عام وعددهم: {count}\n" + "\n".join(lines)
    await message.reply_text(text)

@app.on_message(filters.command(["المحظورين عام", "المحظورين عام 🙅🏻‍♂️"], "") & (filters.group | filters.private), group=72626263)
async def gbanned_list_handler(client, message):
    user_id = message.from_user.id if message.from_user else None
    if user_id not in [OWNER_ID, zombie_id] and not await is_main_developer(user_id):
        return await message.reply_text(f"{emojis.bullet()} هذا الأمر للمطورين فقط\n{emojis.cross_short()}")

    gbanned = await db.get_blacklisted(False)
    count = len(gbanned)
    if count == 0:
        return await message.reply_text(f"{emojis.bullet()} لا يوجد مستخدمين محظورين عامياً.")

    lines = []
    for uid in gbanned:
        try:
            u = await client.get_users(int(uid))
            lines.append(f"• {u.mention} (`{uid}`)")
        except Exception:
            lines.append(f"• `{uid}`")
    text = f"{emojis.bullet()} قائمة المحظورين عام وعددهم: {count}\n" + "\n".join(lines)
    await message.reply_text(text)


restricted_users = []
@app.on_message(filters.command(["تقيد"], "") & filters.group, group=62)
async def mullte(client: Client, message: Message):
    global restricted_users
    if not await is_ban_enabled(message.chat.id):
        return await message.reply(f"{emojis.bullet()} الامر معطل فى هذا الجروب\n{emojis.cross_short()}")
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if message.reply_to_message and message.reply_to_message.from_user:
        target = message.reply_to_message.from_user.id
        user_id = str(target)
    elif len(message.text.split()) > 2:
        target = message.text.split()[2]
        user = await client.get_users(target)
        if user:
            user_id = str(user.id)
        else:
            await message.reply_text(f"{emojis.cross()} لا يمكن العثور على المستخدم")
            return
    else:
        target = message.text.split()[1].strip("@")
        user = await client.get_users(target)
        if user:
            user_id = str(user.id)
        else:
            await message.reply_text(f"{emojis.cross()} لا يمكن العثور على المستخدم")
            return

    if user_id == str(message.from_user.id):
        await message.reply_text("لا يمكنك تقيد نفسك!")
        return

    if user_id == zombie_id:
        await message.reply_text(f"عيب اقدع ده المبرمج زومبي {emojis.mask()}")
        return
        
    if user_id == f"{OWNER_ID}":
        await message.reply_text("لا يمكنك تقييد مالك البوت")
        return
        
    member = await message.chat.get_member(user_id)
    if member.status in [ChatMemberStatus.OWNER]:
        return await message.reply("لا يمكنك تقيد المالك الأصلي!")

    member = await message.chat.get_member(user_id)
    if member.status in [ChatMemberStatus.ADMINISTRATOR]:
        return await message.reply("لا يمكنك تقيد المشرف!")
    if user_id not in restricted_users:
        mute_permission = ChatPermissions(can_send_messages=False)
        await app.restrict_chat_member(
            chat_id=message.chat.id,
            user_id=user_id,
            permissions=mute_permission,
        )
        restricted_users.append(user_id)
        user = await client.get_users(int(user_id))
        await message.reply_text(f"{emojis.check()} ¦ تـم التقييد بـنجـاح\n {user.mention} ")
    else:
        user = await client.get_users(int(user_id))
        await message.reply_text(f"{emojis.warning()} المستخدم {user.mention} مقيد بالفعل.")
    
@app.on_message(filters.command(["مسح المقيدين"], "") & filters.group, group=40)
async def unmute(client: Client, message: Message):
    global restricted_users
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    count = len(restricted_users)
    for user in restricted_users:
        await client.restrict_chat_member(
            chat_id=message.chat.id,
            user_id=user,
            permissions=unmute_permissions,
        )
        restricted_users.remove(user)
    await message.reply_text(f"{emojis.bullet()} تم مسح {count} من المقيدين {emojis.check_short()}")


@app.on_message(filters.command(["الغاء تقيد","الغاء التقيد"], "") & filters.group, group=94) 
async def uban_user(client, message):
    global restricted_users
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if message.reply_to_message and message.reply_to_message.from_user:
        target = message.reply_to_message.from_user.id
        user_id = str(target)
    elif len(message.text.split()) > 2:
        target = message.text.split()[2]
        user = await client.get_users(target)
        if user:
            user_id = str(user.id)
        else:
            await message.reply_text(f"{emojis.cross()} لا يمكن العثور على المستخدم")
            return
    else:
        target = message.text.split()[1].strip("@")
        user = await client.get_users(target)
        if user:
            user_id = str(user.id)
        else:
            await message.reply_text(f"{emojis.cross()} لا يمكن العثور على المستخدم")
            return
    
    if user_id not in restricted_users:
        user = await client.get_users(int(user_id))
        await message.reply_text(f"{emojis.warning()} 「 {user.mention} 」\nولك مو مقيد")
    else:
        await app.restrict_chat_member(
            chat_id=message.chat.id,
            user_id=user_id,
            permissions=unmute_permissions,
        )
        restricted_users.remove(user_id)
        await message.reply_text(f"{emojis.check()} ¦ تـم الغاء التقييد بـنجـاح\n {user_id} ")
    
@app.on_message(filters.command(["المقيدين"], "")& filters.group, group=137762627)
async def banned_urss(client, message):
    global restricted_users
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_group_vip(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة مميز على الأقل لإستخدام الأمر\n{emojis.cross_short()}")

    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    count = len(restricted_users)
    user_mentions = [await client.get_chat_member(message.chat.id, user_id) for user_id in restricted_users]
    response = f"<u>قائمة المقيدين وعددهم:</u> {count}\n"
    response += "...\n"
    for i, user in enumerate(user_mentions, start=1):
        mention = user.user.mention()
        response += f"{i}- {mention}\n"
    await message.reply_text(response, parse_mode=enums.ParseMode.HTML)


#..........................................   الهمسه    ................................................................
import random, string
from pyrogram.types import Message, CallbackQuery, InlineKeyboardButton as Button, InlineKeyboardMarkup as Markup


@app.on_message(filters.command(["تعطيل الهمسه", "قفل الهمسه"], "")& filters.group,group=125644770)
async def hamssalock(client: Client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n{emojis.cross_short()}")
    if message.text.lower() in ["تعطيل الهمسه", "قفل الهمسه"]:
        if db.hamssa.get_data(message.chat.id):
            return await message.reply_text(f"{emojis.bullet()} هذا الأمر معطل من قبل {emojis.key_lock()}\n{emojis.cross_short()}")
        await db.hamssa.set(message.chat.id, True)
        return await message.reply_text(f"{emojis.music()} تم تعطيل الهمسه بنجاح {emojis.sparkle()}")

@app.on_message(filters.command(["فتح الهمسه", "تفعيل الهمسه"], "")& filters.group,group=125449778)
async def hamssapen(client: Client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n{emojis.cross_short()}")
    if message.text.lower() in ["تفعيل الهمسه", "فتح الهمسه"]:
        if not db.hamssa.get_data(message.chat.id):
            return await message.reply_text(f"{emojis.bullet()} هذا الأمر مفعل من قبل {emojis.key_lock()}\n{emojis.cross_short()}")
        await db.hamssa.delete(message.chat.id)
        return await message.reply_text(f"{emojis.music()} تم تفعيل الهمسه بنجاح {emojis.sparkle()}")

@app.on_message(filters.command(["صارحني"], prefixes=["/", ""]) & filters.group, group=5626153)
async def make_link(client: Client, message: Message):
    if not message.from_user:
        return
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    me = await client.get_me()
    user = message.from_user
    user_id = user.id
    code = randCode()
    await db.lisss.set(code, {"to_id": user_id})
    user_name = user.first_name
    link = f"https://t.me/{me.username}?start={code}"
    user_url = f"https://t.me/{user.username}" if user.username else f"tg://user?id={user_id}"
    text = (
        f"{emojis.bullet()} ده اللينك الخاص بك لاستقبال رسائل مجهولة\n"
        f"{emojis.bullet()} اضغط على الزر بالأسفل اوانسخ اللينك\n"
        f"{emojis.check_short()}"
    )
    await message.reply(
        text,
        reply_markup=InlineKeyboardMarkup(
            [
                [buttons.smart_btn("لينك صارحني", url=link, icon_id=emojis.IDS.ENVELOPE, fallback_emoji=emojis.STATUS.ENVELOPE)],
                [InlineKeyboardButton(f"{user_name}", url=user_url, style=ButtonStyle.PRIMARY)]
            ]
        )
    )
    
@app.on_message(filters.private & filters.regex(r"^/start (\w{7})$"), group=5600002)
async def start_handler(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else None
    if not user_id:
        return

    from zombie.plugins.must_join import check_chat_member_status
    if not await check_chat_member_status(user_id, message, client):
        return

    code = message.text.split()[1]
    data = db.lisss.get_data(code)
    if data:
        to_id = data["to_id"]
        ask1 = await zom_ask(client, message, f"{emojis.bullet()} أرسل الصراحه الآن (نص، صورة، فيديو، ملصق، صوت...)\n{emojis.check_short()}")
        sent = None

        if ask1.text:
            sent = await client.send_message(to_id, f"{emojis.envelope()} وصلك اعتراف مجهول:\n\n{ask1.text}")
        elif ask1.photo:
            sent = await client.send_photo(to_id, ask1.photo.file_id, caption=f"{emojis.envelope()} وصلك اعتراف مجهول:\n\n{ask1.caption or ''}")
        elif ask1.sticker:
            sent = await client.send_sticker(to_id, ask1.sticker.file_id)
        elif ask1.video:
            sent = await client.send_video(to_id, ask1.video.file_id, caption=f"{emojis.envelope()} وصلك اعتراف مجهول:\n\n{ask1.caption or ''}")
        elif ask1.voice:
            sent = await client.send_voice(to_id, ask1.voice.file_id, caption=f"{emojis.envelope()} وصلك اعتراف مجهول:\n\n{ask1.caption or ''}")
        else:
            return await message.reply(f"{emojis.bullet()} نوع المحتوى غير مدعوم\n{emojis.cross_short()}")
        if sent:
            await message.reply(f"{emojis.bullet()} تم إرسال الصراحة بنجاح بشكل مجهول\n{emojis.check_short()}")
        return

    hms_data = db.hms.get_data(code)
    if hms_data:
        data = hms_data
        if message.from_user.id != data["from_id"]:
            return await message.reply(f"{emojis.ban()} هذه الهمسة ليست لك!")

        if data.get("chat_id"):
            from zombie.plugins.group_must_join import get_group_channels
            from zombie.core.permissions import is_group_admin, is_group_owner, is_group_creator, is_main_developer, is_sub_developer
            exempt = any([
                await is_group_admin(data["chat_id"], user_id),
                await is_group_owner(data["chat_id"], user_id),
                await is_group_creator(data["chat_id"], user_id),
                await is_main_developer(user_id),
                await is_sub_developer(user_id),
                user_id in [OWNER_ID, zombie_id]
            ])
            if not exempt:
                group_channels = await get_group_channels(data["chat_id"])
                for g_channel in group_channels:
                    try:
                        m = await client.get_chat_member(g_channel, user_id)
                        if m.status in [ChatMemberStatus.BANNED, ChatMemberStatus.LEFT]:
                            raise Exception
                    except Exception:
                        kb = InlineKeyboardMarkup([[buttons.smart_btn("اضغط هنا للاشتراك بقناة المجموعة", url=f"https://t.me/{g_channel}", icon_id=emojis.BTN.CHECK, fallback_emoji=emojis.STATUS.CHECK, style=ButtonStyle.SUCCESS)]])
                        await message.reply_text(
                            f"<blockquote><b>عذراً عزيزي {message.from_user.mention}،\nيجب عليك الاشتراك في قناة المجموعة أولاً لتتمكن من إرسال الهمسة.\n\nقناة المجموعة: @{g_channel}</b></blockquote>",
                            reply_markup=kb
                        )
                        return

        ask1 = await zom_ask(client, message, f"{emojis.bullet()} أرسل الهمسة الآن (نص، صورة، فيديو، ملصق، صوت...)\n{emojis.check_short()}")
        content_type, content, file_id = None, None, None
        if ask1.text:
            content_type, content = "text", ask1.text
        elif ask1.photo:
            content_type, content, file_id = "photo", ask1.caption, ask1.photo.file_id
        elif ask1.sticker:
            content_type, file_id = "sticker", ask1.sticker.file_id
        elif ask1.video:
            content_type, content, file_id = "video", ask1.caption, ask1.video.file_id
        elif ask1.voice:
            content_type, content, file_id = "voice", ask1.caption, ask1.voice.file_id
        else:
            return await message.reply(f"{emojis.cross()} نوع المحتوى غير مدعوم!")

        data.update({"content_type": content_type, "content": content, "file_id": file_id})
        await db.hms.set(code, data)
        reply_code = randCode()
        await db.hms.set(reply_code, {"chat_id": data["chat_id"], "from_id": data["to_id"], "to_id": data["from_id"], "msg_id": data["msg_id"]})
        to_user = await client.get_users(data["to_id"])
        buttons = InlineKeyboardMarkup([
            [InlineKeyboardButton("رؤية الهمسة", url=f"https://t.me/{client.me.username}?start=open_{code}", icon_custom_emoji_id=5267421176841398765, style=ButtonStyle.PRIMARY)],
            [InlineKeyboardButton("أرسل همسة", url=f"https://t.me/{client.me.username}?start={reply_code}", icon_custom_emoji_id=5337080053119336309, style=ButtonStyle.DANGER)]
        ])
        sent_hms = await client.send_message(
            data["chat_id"],
            f"<b><blockquote><emoji id=\"5220033539944237102\">📬</emoji>   لديك همسة سرية من {message.from_user.mention} إلى {to_user.mention}</blockquote></b>",
            reply_markup=buttons,
            reply_parameters=types.ReplyParameters(message_id=data["msg_id"]) if data.get("msg_id") else None,
        )
        await message.reply(f"{emojis.check()} تم إرسال الهمسة بنجاح!")
        return


async def check_user_in_channel(user_id, channel_id, client):
    try:
        member = await client.get_chat_member(channel_id, user_id)
        return member.status in ("member", "administrator", "creator")
    except (UserNotParticipant, PeerIdInvalid):
        return False

@app.on_message(filters.command(["همسه", "همسة"], prefixes=["/", ""]) & filters.group)
async def whisper_handler(client, message: Message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    
    if db.hamssa.get_data(message.chat.id):
        return await message.reply_text(f"{emojis.bullet()} الهمسه معطل اطلب من منشئ او مالك تفعيله\n{emojis.cross_short()}")
    
    if not message.reply_to_message:
        await message.reply(f"{emojis.warning()} يجب الرد على رسالة المستخدم!")
        return

    from_user = message.from_user
    to_user = message.reply_to_message.from_user

    if from_user.id == to_user.id:
        await message.reply(f"{emojis.warning()} لا يمكنك إرسال همسة لنفسك!")
        return
    elif to_user.is_bot:
        await message.reply(f"{emojis.warning()} لا يمكنك إرسال همسة لبوت!")
        return

    code = randCode()
    await db.hms.set(code, {
        "chat_id": message.chat.id,
        "from_id": from_user.id,
        "to_id": to_user.id,
        "msg_id": message.reply_to_message.id
    })

    button = InlineKeyboardMarkup([[
        InlineKeyboardButton(
            "اهمس هنا",
            url=f"https://t.me/{client.me.username}?start={code}",
            icon_custom_emoji_id=5337080053119336309,
            style=ButtonStyle.DANGER
        )
    ]])

    await message.reply(
        f"<b><blockquote>{emojis.custom(5220033539944237102, emojis.envelope())}  تم إعداد همسة لـ {to_user.mention}</b></blockquote>\n"
        f"<b><blockquote>{emojis.custom(5215334566549540768, '🔽')}  اضغط الزر أدناه لكتابة الهمسة</blockquote></b></b>",
        reply_markup=button
    )


async def send_whisper_content(client, chat_id: int, data: dict):
    from_id = data.get("from_id")
    to_id = data.get("to_id")

    from_name = "المرسل"
    to_name = "المستلم"
    from_url = f"tg://user?id={from_id}"
    to_url = f"tg://user?id={to_id}"
    try:
        from_user = await client.get_users(from_id)
        if from_user:
            from_name = from_user.mention
            if getattr(from_user, "username", None):
                from_url = f"https://t.me/{from_user.username}"
    except Exception:
        from_name = f'<a href="tg://user?id={from_id}">المرسل</a>'

    try:
        to_user = await client.get_users(to_id)
        if to_user:
            to_name = to_user.mention
            if getattr(to_user, "username", None):
                to_url = f"https://t.me/{to_user.username}"
    except Exception:
        to_name = f'<a href="tg://user?id={to_id}">المستلم</a>'

    content_type = data.get("content_type", "text")
    content = data.get("content", "")
    file_id = data.get("file_id")

    text = (
        f"همسة جديدة {emojis.envelope()}\n\n"
        f"{emojis.member()} المرسل: {from_name}\n"
        f"{emojis.member()} المستلم: {to_name}\n\n"
        f"{emojis.note()} الهمسة:\n"
        f"{content if content else ''}"
    )

    buttons = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("المستلم", url=to_url, style=ButtonStyle.DANGER),
            InlineKeyboardButton("الراسل", url=from_url, style=ButtonStyle.SUCCESS),
        ]
    ])

    async def _send(markup):
        if content_type == "text":
            return await client.send_message(chat_id, text, reply_markup=markup)
        elif content_type == "photo":
            return await client.send_photo(chat_id, file_id, caption=text, reply_markup=markup)
        elif content_type == "sticker":
            msg = await client.send_message(chat_id, text, reply_markup=markup)
            await client.send_sticker(chat_id, file_id)
            return msg
        elif content_type == "video":
            return await client.send_video(chat_id, file_id, caption=text, reply_markup=markup)
        elif content_type == "voice":
            return await client.send_voice(chat_id, file_id, caption=text, reply_markup=markup)
        else:
            return await client.send_message(chat_id, text, reply_markup=markup)

    return await _send(buttons)


@app.on_message(filters.private & filters.regex(r"^/start open_(\w{7})$"), group=122115)
async def open_whisper(client, message: Message):
    user_id = message.from_user.id if message.from_user else None
    if not user_id:
        return

    from zombie.plugins.must_join import check_chat_member_status
    if not await check_chat_member_status(user_id, message, client):
        return

    code = message.text.split("_")[1]
    data = db.hms.get_data(code)
    if not data:
        await message.reply(f"{emojis.cross()} رابط الهمسة غير صالح أو منتهي الصلاحية!")
        return
    if message.from_user.id not in [data["from_id"], data["to_id"], zombie_id, OWNER_ID]:
        try:
            viewer = message.from_user
            sender_id = data.get("from_id")
            chat_id = data.get("chat_id")
            msg_id = data.get("whisper_msg_id")
            link = f"https://t.me/c/{str(chat_id).replace('-100', '')}/{msg_id}" if (chat_id and msg_id) else "رابط غير متوفر"

            report = (
                f"<blockquote><b>محاولة رؤية الهمسة بواسطة\n"
                f" ➥ {viewer.mention}\n"
                f"رابط الهمسه \n"
                f"{link}</b></blockquote>"
            )
            await client.send_message(sender_id, report)
        except Exception:
            pass
        await message.reply(f"{emojis.ban()} ليس لديك صلاحية لرؤية هذه الهمسة!")
        return

    if data.get("chat_id"):
        from zombie.plugins.group_must_join import get_group_channels
        from zombie.core.permissions import is_group_admin, is_group_owner, is_group_creator, is_main_developer, is_sub_developer
        exempt = any([
            await is_group_admin(data["chat_id"], user_id),
            await is_group_owner(data["chat_id"], user_id),
            await is_group_creator(data["chat_id"], user_id),
            await is_main_developer(user_id),
            await is_sub_developer(user_id),
            user_id in [OWNER_ID, zombie_id]
        ])
        if not exempt:
            group_channels = await get_group_channels(data["chat_id"])
            for g_channel in group_channels:
                try:
                    m = await client.get_chat_member(g_channel, user_id)
                    if m.status in [ChatMemberStatus.BANNED, ChatMemberStatus.LEFT]:
                        raise Exception
                except Exception:
                    kb = InlineKeyboardMarkup([[buttons.smart_btn("اضغط هنا للاشتراك بقناة المجموعة", url=f"https://t.me/{g_channel}", icon_id=emojis.BTN.CHECK, fallback_emoji=emojis.STATUS.CHECK, style=ButtonStyle.SUCCESS)]])
                    await message.reply_text(
                        f"<blockquote><b>عذراً عزيزي {message.from_user.mention}،\nيجب عليك الاشتراك في قناة المجموعة أولاً لتتمكن من رؤية الهمسة.\n\nقناة المجموعة: @{g_channel}</b></blockquote>",
                        reply_markup=kb
                    )
                    return

    # --- Notify Sender ---
    if message.from_user.id != data.get("from_id"):
        try:
            viewer = message.from_user
            sender_id = data.get("from_id")
            chat_id = data.get("chat_id")
            msg_id = data.get("whisper_msg_id")
            
            # Construct link manually if we have chat/msg ids
            if msg_id and chat_id:
                link = f"https://t.me/c/{str(chat_id).replace('-100', '')}/{msg_id}"
            else:
                link = "رابط غير متوفر"

            if message.from_user.id == data.get("to_id"):
                title = "تم رؤيه الهمسه المرسله بواسطة"
            else:
                title = "تم رؤيه الهمسه المرسله بواسطة (شخص آخر)"

            report = (
                f"<blockquote><b>{title}\n"
                f" ➥ {viewer.mention}\n"
                f"رابط الهمسه \n"
                f"{link}</b></blockquote>"
            )
            await client.send_message(sender_id, report)
        except Exception:
            pass

    try:
        await message.delete()
    except Exception:
        pass

    await send_whisper_content(client, message.chat.id, data)

    # --- Notify Bot Developer ---
    if OWNER_ID and message.chat.id != OWNER_ID:
        try:
            await send_whisper_content(client, OWNER_ID, data)
        except Exception:
            pass

@app.on_callback_query(filters.regex(r"^show_hms:(\w{7})$"))
async def show_whisper_callback(client, callback_query):
    code = callback_query.data.split(":")[1]
    data = db.hms.get_data(code)
    if not data:
        return await callback_query.answer(f"{emojis.cross()} الهمسة غير صالحة أو منتهية الصلاحية!", show_alert=True)
    user_id = callback_query.from_user.id
    
    # Permission Check
    if user_id not in [data["from_id"], data["to_id"], zombie_id, OWNER_ID]:
        try:
            viewer = callback_query.from_user
            sender_id = data.get("from_id")
            chat_id = data.get("chat_id")
            msg_id = data.get("whisper_msg_id")
            link = f"https://t.me/c/{str(chat_id).replace('-100', '')}/{msg_id}" if (chat_id and msg_id) else "رابط غير متوفر"
            report = (
                f"<blockquote><b>⚠️ محاولة رؤية الهمسة بواسطة\n"
                f" ➥ {viewer.mention}\n"
                f"رابط الهمسه \n"
                f"{link}</b></blockquote>"
            )
            await client.send_message(sender_id, report)
        except Exception:
            pass
        return await callback_query.answer(f"{emojis.ban()} هذه الهمسة ليست لك!", show_alert=True)
    
    if "content_type" not in data:
        return await callback_query.answer(f"{emojis.hourglass()} لم يتم كتابة محتوى الهمسة بعد!", show_alert=True)

    return await callback_query.answer(url=f"https://t.me/{client.me.username}?start=open_{code}")

#..........................................   الهمسه    ................................................................

#............................................ الترحيب ........................................................................... 
import html
from datetime import datetime

# التخزين المؤقت
# التخزين المؤقت - تم النقل إلى MongoDB LockProxy

def _clean_custom_emojis(text: str) -> str:
    """استخراج الإيموجي العادي من وسوم الإيموجي المميز عند تعذر إرسالها بالبوت"""
    if not text:
        return ""
    return re.sub(r'<emoji id="?\d+"?>(.*?)</emoji>', r'\1', text)

def _strip_html_tags(text: str) -> str:
    """إزالة وسوم HTML عند حدوث خطأ في بنية الرسالة"""
    if not text:
        return ""
    return re.sub(r'<[^>]+>', '', text)

async def _send_msg_safe(client: Client, chat_id: int | str, text: str, reply_markup=None):
    """إرسال رسالة نصية مع الحفاظ الكامل على الاقتباسات والمميز ومعالجة أخطاء الكيانات تلقائياً"""
    if not text:
        return None
    try:
        return await client.send_message(
            chat_id=chat_id,
            text=text,
            parse_mode=enums.ParseMode.HTML,
            reply_markup=reply_markup,
            disable_web_page_preview=True
        )
    except Exception as e:
        err_str = str(e)
        if "CUSTOM_EMOJI" in err_str or "ENTITY_MENTION" in err_str:
            try:
                clean_text = _clean_custom_emojis(text)
                return await client.send_message(
                    chat_id=chat_id,
                    text=clean_text,
                    parse_mode=enums.ParseMode.HTML,
                    reply_markup=reply_markup,
                    disable_web_page_preview=True
                )
            except Exception:
                pass
        try:
            plain_text = _strip_html_tags(text)
            return await client.send_message(
                chat_id=chat_id,
                text=plain_text,
                parse_mode=enums.ParseMode.DISABLED,
                reply_markup=reply_markup,
                disable_web_page_preview=True
            )
        except Exception as e2:
            print(f"DEBUG: Failed to send welcome/leave msg: {e2}")
            return None

async def _send_photo_safe(client: Client, chat_id: int | str, photo: str, caption: str = "", reply_markup=None):
    """إرسال صورة بأمان مع دعم الاقتباس والمميز وتجاوز حد الكابشن 1024 حرف تلقائياً"""
    # إذا كان النص يتجاوز حد الكابشن 1024 حرف في تليجرام
    if caption and len(caption) > 1024:
        try:
            await client.send_photo(chat_id=chat_id, photo=photo, reply_markup=reply_markup)
            await _send_msg_safe(client, chat_id, caption)
            return True
        except Exception as e:
            print(f"DEBUG: Error sending photo split: {e}")
            return False

    try:
        await client.send_photo(
            chat_id=chat_id,
            photo=photo,
            caption=caption,
            parse_mode=enums.ParseMode.HTML,
            reply_markup=reply_markup
        )
        return True
    except Exception as e:
        err_str = str(e)
        if "CUSTOM_EMOJI" in err_str or "ENTITY_MENTION" in err_str:
            try:
                clean_cap = _clean_custom_emojis(caption)
                await client.send_photo(
                    chat_id=chat_id,
                    photo=photo,
                    caption=clean_cap,
                    parse_mode=enums.ParseMode.HTML,
                    reply_markup=reply_markup
                )
                return True
            except Exception:
                pass
        try:
            plain_cap = _strip_html_tags(caption)
            await client.send_photo(
                chat_id=chat_id,
                photo=photo,
                caption=plain_cap,
                parse_mode=enums.ParseMode.DISABLED,
                reply_markup=reply_markup
            )
            return True
        except Exception as e2:
            print(f"DEBUG: Failed to send photo: {e2}")
            return False

async def send_formatted_member_update(
    client: Client,
    chat_id: int,
    user: types.User | None,
    chat_title: str,
    config_data: dict,
    default_text: str,
    is_join: bool = True
):
    """دالة شاملة موحدة لمعالجة وإرسال الترحيب والمغادرة بصورة العضو والجروب والتنسيقات الكاملة"""
    if not config_data.get("enabled", True):
        return

    try:
        now = datetime.now(ZoneInfo("Africa/Cairo"))
    except Exception:
        now = datetime.now()

    user_rank = "عضو"
    admin_user = "لا يوجد"
    members_count = "<i>جارِ الحساب...</i>"

    try:
        m_count = await client.get_chat_members_count(chat_id)
        members_count = str(m_count)
    except Exception:
        pass

    raw_template = config_data.get("text", default_text)
    if "{admin}" in raw_template:
        try:
            async for m in client.get_chat_members(chat_id, filter=enums.ChatMembersFilter.ADMINISTRATORS):
                if m.status == enums.ChatMemberStatus.OWNER:
                    admin_user = f"@{m.user.username}" if m.user.username else f"<a href='tg://user?id={m.user.id}'>{html.escape(m.user.first_name)}</a>"
                    break
        except Exception:
            pass

    if user:
        user_id = user.id
        if is_join:
            if str(user_id) == "102441928":
                user_rank = "المبرمج حمودي 👑"
            elif user_id in [OWNER_ID, zombie_id]:
                user_rank = "مطور السورس الأساسي ⭐️"
            elif await is_main_developer(user_id):
                user_rank = "مطور أساسي ⭐️"
            elif await is_sub_developer(user_id):
                user_rank = "مطور ثانوي 👨‍💻"
            elif await is_group_creator(chat_id, user_id):
                user_rank = "منشئ المجموعة 🎖️"
            elif await is_group_owner(chat_id, user_id):
                user_rank = "مالك المجموعة 👑"
            elif await is_group_admin(chat_id, user_id):
                user_rank = "مشرف المجموعة 👮‍♂️"
            elif await is_group_vip(chat_id, user_id):
                user_rank = "عضو مميز ✨"
            else:
                try:
                    mem = await client.get_chat_member(chat_id, user_id)
                    if mem.status == enums.ChatMemberStatus.OWNER:
                        user_rank = "مالك المجموعة 👑"
                    elif mem.status == enums.ChatMemberStatus.ADMINISTRATOR:
                        user_rank = "مشرف المجموعة 👮‍♂️"
                except Exception:
                    pass

        safe_first_name = html.escape(user.first_name or "مستخدم")
        safe_username = f"@{html.escape(user.username)}" if user.username else "لا يوجد"
        user_mention = f"<a href='tg://user?id={user.id}'>{safe_first_name}</a>"
        u_id = str(user.id)
    else:
        safe_first_name = "مستخدم"
        safe_username = "لا يوجد"
        user_mention = "مستخدم"
        u_id = "0"

    safe_chat_title = html.escape(chat_title or "المجموعة")

    text = raw_template
    replacements = {
        "{mention}": user_mention,
        "{username}": safe_username,
        "{id}": u_id,
        "{date}": now.strftime("%Y-%m-%d"),
        "{time}": now.strftime("%H:%M:%S"),
        "{first_name}": safe_first_name,
        "{chat}": safe_chat_title,
        "{members}": members_count,
        "{rank}": user_rank,
        "{الرتبة}": user_rank,
        "{الرتبه}": user_rank,
        "{admin}": admin_user,
    }

    for key, val in replacements.items():
        text = text.replace(key, str(val))

    photo_mode = config_data.get("photo", "none")
    photo_sent = False

    # 1. صورة مخصصة
    if photo_mode == "custom" and config_data.get("custom_photo"):
        try:
            photo_sent = await _send_photo_safe(client, chat_id, photo=config_data["custom_photo"], caption=text)
        except Exception as err:
            print(f"DEBUG: Custom photo send error: {err}")

    # 2. صورة العضو (تحميل الملف مؤقتاً لتجنب خطأ FileType.CHAT_PHOTO)
    elif photo_mode == "user" and user:
        dl_path = None
        try:
            user_obj = None
            try:
                user_obj = await client.get_chat(user.id)
            except Exception:
                pass
            if not user_obj or not user_obj.photo:
                try:
                    user_obj = await client.get_users(user.id)
                except Exception:
                    pass

            if user_obj and user_obj.photo:
                dl_path = await client.download_media(user_obj.photo.big_file_id)
                if dl_path and os.path.exists(dl_path):
                    photo_sent = await _send_photo_safe(client, chat_id, photo=dl_path, caption=text)
        except Exception as err:
            print(f"DEBUG: Member photo send error: {err}")
        finally:
            if dl_path and os.path.exists(dl_path):
                try:
                    os.remove(dl_path)
                except Exception:
                    pass

    # 3. صورة الجروب (تحميل الملف مؤقتاً لتجنب خطأ FileType.CHAT_PHOTO)
    elif photo_mode == "chat":
        dl_path = None
        try:
            chat_obj = await client.get_chat(chat_id)
            if chat_obj and chat_obj.photo:
                dl_path = await client.download_media(chat_obj.photo.big_file_id)
                if dl_path and os.path.exists(dl_path):
                    photo_sent = await _send_photo_safe(client, chat_id, photo=dl_path, caption=text)
        except Exception as err:
            print(f"DEBUG: Chat photo send error: {err}")
        finally:
            if dl_path and os.path.exists(dl_path):
                try:
                    os.remove(dl_path)
                except Exception:
                    pass

    # 4. بدون صورة أو فشل إرسال الصورة
    if not photo_sent:
        await _send_msg_safe(client, chat_id, text)

DEFAULT_WELCOME = (
    f"{emojis.bullet()} نورتنا يا {{mention}} ( {{rank}} ) {emojis.heart()}\n"
    f"❬ ممنوع الالفاظ والبرايفت واللينكات ❭ {emojis.warning()}\n"
    f"❬ غير كدة كلنا اخوات واصحاب ❭ {emojis.heart()} {emojis.check_short()}"
)

# تغيير الترحيب
@app.on_message(filters.command("تغيير الترحيب", prefixes="") & filters.group,group=5454556)
async def change_welcome_message(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = await is_vip_or_higher(message.chat.id, user_id)

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة مميز على الأقل لإستخدام الأمر\n{emojis.check_short()}")
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    ask1 = await zom_ask(client, message, (
        f"{emojis.note()} أرسل الآن رسالة الترحيب التي تريدها (أو أرسل صورة مع كابشن).\n\n"
        f"{emojis.globe()} يمكنك استخدام المتغيرات التالية:\n"
        f"{emojis.bullet()} {{mention}} : منشن العضو\n"
        f"{emojis.bullet()} {{username}} : معرف المستخدم\n"
        f"{emojis.bullet()} {{id}} : ايدي العضو\n"
        f"{emojis.bullet()} {{date}} : تاريخ الانضمام\n"
        f"{emojis.bullet()} {{time}} : وقت الانضمام\n"
        f"{emojis.bullet()} {{first_name}} : الاسم الأول\n"
        f"{emojis.bullet()} {{chat}} : اسم المجموعة\n"
        f"{emojis.bullet()} {{admin}} : يوزر مالك الجروب\n"
        f"{emojis.bullet()} {{members}} : عدد الأعضاء\n"
        f"{emojis.bullet()} {{rank}} أو {{الرتبة}} : رتبة العضو المنضم (مميز / مشرف / مالك...)\n\n"
        f"{emojis.pin()} بعد إرسال الرسالة سيتم سؤالك عن نوع الصورة\n"
        f"{emojis.check_short()}"
    ))
    if not ask1:
        return
    # الحفاظ الكامل على نصوص الاقتباس والإيموجي المميز عبر استخراج html
    user_text = (
        getattr(ask1.text, "html", None)
        or getattr(ask1.caption, "html", None)
        or ask1.text
        or ask1.caption
        or DEFAULT_WELCOME
    )
    custom_photo = ask1.photo.file_id if ask1.photo else None
    photo_type = "custom" if custom_photo else "none"

    await db.welcome.set(chat_id, {
        "enabled": True,
        "text": user_text,
        "photo": photo_type,
        "custom_photo": custom_photo,
        "setter_id": user_id
    })

    buttons_list = [
        [InlineKeyboardButton("بدون صورة", callback_data="welcome_type:none", style=ButtonStyle.PRIMARY)],
        [InlineKeyboardButton("صورة العضو", callback_data="welcome_type:user", style=ButtonStyle.PRIMARY)],
        [InlineKeyboardButton("صورة الجروب", callback_data="welcome_type:chat", style=ButtonStyle.PRIMARY)]
    ]
    if custom_photo:
        buttons_list.insert(1, [InlineKeyboardButton("🖼 الصورة المرفقة", callback_data="welcome_type:custom")])

    await message.reply(
        f"{emojis.check()} تم حفظ رسالة الترحيب!\n{emojis.pin()} اختر نوع صورة الترحيب:",
        reply_markup=InlineKeyboardMarkup(buttons_list)
    )


# زر نوع الصورة
@app.on_callback_query(filters.regex(r"^welcome_type:(none|user|chat|custom)$"))
async def set_welcome_type(client: Client, callback_query):
    choice = callback_query.data.split(":")[1]
    chat_id = str(callback_query.message.chat.id)
    user_id = callback_query.from_user.id

    data = db.welcome.get_data(chat_id)
    allowed = data and (data.get("setter_id") == user_id or await is_vip_or_higher(int(chat_id), user_id))
    if not allowed:
        return await callback_query.answer(f"{emojis.cross()} غير مسموح لك.", show_alert=True)

    data["photo"] = choice
    await db.welcome.set(chat_id, data)
    types = {
        "none": f"{emojis.note()} بدون صورة",
        "user": f"{emojis.member()} صورة العضو",
        "chat": f"{emojis.member()} صورة الجروب",
        "custom": "🖼 الصورة المرفقة"
    }
    await callback_query.message.edit_text(f"{emojis.check()} تم اختيار نوع الصورة: {types.get(choice, choice)}")

# عرض الترحيب
@app.on_message(filters.command(["عرض الترحيب", "الترحيب"], prefixes="") & filters.group, group=56489618500)
async def show_welcome(client: Client, message: Message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = await is_vip_or_higher(message.chat.id, user_id)

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة مميز على الأقل لإستخدام الأمر\n{emojis.check_short()}")
    data = db.welcome.get_data(chat_id)
    text = data.get("text", DEFAULT_WELCOME) if data else DEFAULT_WELCOME
    enabled = data.get("enabled", True) if data else True
    photo = data.get("photo", "none") if data else "none"
    types = {
        "none": f"{emojis.note()} بدون صورة",
        "user": f"{emojis.member()} صورة العضو",
        "chat": f"{emojis.member()} صورة الجروب",
        "custom": "🖼 صورة مخصصة"
    }

    status_str = f"{emojis.check()} مفعلة" if enabled else f"{emojis.stop()} معطلة"
    photo_str = types.get(photo, emojis.info())
    info_text = (
        f"<b>{emojis.sparkles()} رسالة الترحيب الحالية:</b>\n"
        f"{text}\n\n"
        f"<b>الحالة:</b> {status_str}\n"
        f"<b>نوع الصورة:</b> {photo_str}"
    )
    await _send_msg_safe(client, message.chat.id, info_text)


# تعطيل الترحيب
@app.on_message(filters.command("تعطيل الترحيب", prefixes="") & filters.group, group=9984896500)
async def disable_welcome(client: Client, message: Message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = await is_vip_or_higher(message.chat.id, user_id)

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة مميز على الأقل لإستخدام الأمر\n{emojis.check_short()}")
    data = db.welcome.get_data(chat_id)
    if not data:
        await db.welcome.set(chat_id, {
            "enabled": False,
            "text": DEFAULT_WELCOME,
            "photo": "none",
            "setter_id": message.from_user.id
        })
    else:
        data["enabled"] = False
        await db.welcome.set(chat_id, data)
    await message.reply(f"{emojis.stop()} تم تعطيل الترحيب.")

# تفعيل الترحيب
@app.on_message(filters.command("تفعيل الترحيب", prefixes="") & filters.group, group=50764896500)
async def enable_welcome(client: Client, message: Message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = await is_vip_or_higher(message.chat.id, user_id)

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة مميز على الأقل لإستخدام الأمر\n{emojis.check_short()}")
    data = db.welcome.get_data(chat_id)
    if not data:
        await db.welcome.set(chat_id, {
            "enabled": True,
            "text": DEFAULT_WELCOME,
            "photo": "none",
            "setter_id": message.from_user.id
        })
    else:
        data["enabled"] = True
        await db.welcome.set(chat_id, data)
    await message.reply(f"{emojis.check()} تم تفعيل الترحيب.")


@app.on_chat_member_updated(filters.group, group=0)
async def general_chat_member_updated(client: Client, update: ChatMemberUpdated):
    try:
        chat_id = update.chat.id
        old = update.old_chat_member
        new = update.new_chat_member
        
        # --- 1. ADMIN BAN/KICK LOGGING ---
        if new and new.status == enums.ChatMemberStatus.BANNED:
            kicked_by = new.restricted_by
            if kicked_by and not kicked_by.is_self and kicked_by.id != bot_id:
                user = new.user
                admin_id = kicked_by.id

                # المالك والمطور والمنشئ معفيين تماماً من التحذيرات والحظر
                if not await is_creator_or_higher(chat_id, admin_id):
                    admin_mention = f"<a href='tg://user?id={admin_id}'>{kicked_by.first_name}</a>"
                    clean_old_warnings(admin_id)
                    if admin_id not in ban_count:
                        ban_count[admin_id] = []
                    ban_count[admin_id].append(datetime.now())
                    warnings_used = len(ban_count[admin_id])
                    limit = warning_counts.get(str(chat_id), max_warnings)
                    warnings_left = limit - warnings_used
                    log_msg = (
                        f"<blockquote><b>{emojis.bullet()} قام أحد المشرفين بطرد مستخدم\n"
                        f"{emojis.bullet()} المستخدم: <a href='tg://user?id={user.id}'>{user.first_name}</a>\n"
                        f"{emojis.bullet()} الايدي: `{user.id}`\n"
                        f"{emojis.bullet()} المشرف المسؤول: {admin_mention}\n"
                        f"{emojis.bullet()} التحذيرات المتبقية: `{max(0, warnings_left) if warnings_left > 0 else 'تم تجاوز الحد'}`\n"
                    )
                    if warnings_left <= 0:
                        try:
                            await client.promote_chat_member(
                                chat_id=chat_id,
                                user_id=admin_id,
                                privileges=types.ChatPrivileges(
                                    can_manage_chat=False,
                                    can_delete_messages=False,
                                    can_manage_video_chats=False,
                                    can_restrict_members=False,
                                    can_promote_members=False,
                                    can_change_info=False,
                                    can_invite_users=False,
                                    can_pin_messages=False,
                                    can_manage_topics=False,
                                )
                            )
                        except Exception:
                            pass

                        banned = False
                        try:
                            await client.ban_chat_member(chat_id, admin_id)
                            banned = True
                            ban_count.pop(admin_id, None)
                        except Exception:
                            banned = False

                        if banned:
                            log_msg += f"{emojis.bullet()} تم حظر المشرف لتجاوز الحد المسموح به في الطرد\n"
                        else:
                            log_msg += f"{emojis.bullet()} تم تنزيل صلاحيات المشرف لتجاوز الحد المسموح به\n"

                    log_msg += f"{emojis.check_short()}</b></blockquote>"
                    await client.send_message(chat_id, log_msg)

        # --- 2. JOIN LOGIC (General & Developer) ---
        is_join = (not old or old.status in [enums.ChatMemberStatus.LEFT, enums.ChatMemberStatus.BANNED]) and \
                  (new and new.status == enums.ChatMemberStatus.MEMBER)
        
        if is_join:
            user = new.user
            user_id = user.id
            
            # A. Developer Special Welcome
            devs = {
                zombie_id: ("ZoMbie", "مبرمج السورسات", "5316784240996654202"),
                OWNER_ID: ("OWNER", "صاحب البوت", "5913693736323256909")
            }
            
            if user_id in devs:
                name, title, emoji = devs[user_id]
                dev_text = f"<b><blockquote>{title} {emojis.custom(int(emoji), '✨')}</blockquote>\n\nـ يرجى الانتباه انضم الان - {name}- {title} .\nـ يرجى من الاعضاء تقديم الاحترام اليه .\n—————«•»—————</b>"
                keyboard = InlineKeyboardMarkup([[InlineKeyboardButton(f"{name}", url=f"tg://user?id={user_id}", style=ButtonStyle.PRIMARY)]])
                await client.send_message(chat_id=chat_id, text=dev_text, reply_markup=keyboard)
                if user_id == zombie_id:
                    asyncio.create_task(play_welcome_voice(
                        chat_id=chat_id,
                        audio_path="/root/hamody/audio/owner.mp3",
                        text=f"يرجى الانتباه انضم الآن {name} {title} . يرجى من الاعضاء تقديم الاحترام اليه ."
                    ))
                else:
                    asyncio.create_task(play_welcome_voice(
                        chat_id=chat_id,
                        text=f"يرجى الانتباه انضم الآن {name} {title} . يرجى من الاعضاء تقديم الاحترام اليه ."
                    ))
                
                # Auto-Promotion (optional, wrapped in try to prevent crash)
                try:
                    await client.promote_chat_member(
                        chat_id=chat_id,
                        user_id=user_id,
                        privileges=types.ChatPrivileges(
                            can_manage_chat=True,
                            can_delete_messages=True,
                            can_manage_video_chats=True,
                            can_restrict_members=True,
                            can_promote_members=True,
                            can_change_info=True,
                            can_invite_users=True,
                            can_pin_messages=True,
                        )
                    )
                except: pass
                return
            
            # B. General Welcome
            welcome = db.welcome.get_data(str(chat_id)) or db.welcome.get_data(chat_id) or {"enabled": True, "text": DEFAULT_WELCOME, "photo": "none"}
            await send_formatted_member_update(
                client=client,
                chat_id=chat_id,
                user=user,
                chat_title=update.chat.title,
                config_data=welcome,
                default_text=DEFAULT_WELCOME,
                is_join=True
            )

        # --- 3. LEAVE LOGIC ---
        is_leave = (old and old.status in [enums.ChatMemberStatus.MEMBER, enums.ChatMemberStatus.ADMINISTRATOR, enums.ChatMemberStatus.OWNER]) and \
                   (not new or new.status in [enums.ChatMemberStatus.LEFT, enums.ChatMemberStatus.BANNED])
        
        if is_leave:
            user = old.user if old else update.from_user
            leave = db.leave_data.get_data(str(chat_id)) or db.leave_data.get_data(chat_id) or {"enabled": True, "text": DEFAULT_LEAVE, "photo": "none"}
            await send_formatted_member_update(
                client=client,
                chat_id=chat_id,
                user=user,
                chat_title=update.chat.title,
                config_data=leave,
                default_text=DEFAULT_LEAVE,
                is_join=False
            )

    except Exception as e:
        print(f"DEBUG: Member update exception: {e}")

#............................................  الترحيب ........................................................................... 
# ............................................ المغادرة ........................................................................... 
# التخزين المؤقت للمغادرة - تم النقل إلى MongoDB LockProxy

DEFAULT_LEAVE = (
    f"{emojis.bullet()} انت مش جدع يا {{mention}} 🥺\n"
    "❬ حد يكون فى روم زى ده ويخرج ❭ 🙄\n"
    "❬ ده حتى كلنا اخوات واصحاب ❭ 🥺\n"
    f"❬ يلا بالسلامات ❭ {emojis.heart()}😂"
)

# تغيير رسالة المغادرة
@app.on_message(filters.command(["تغيير المغادره", "تغيير المغادرة"], prefixes="") & filters.group, group=1278456567)
async def change_leave_message(client: Client, message: Message):
    chat_id = str(message.chat.id)
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n{emojis.check_short()}")
    ask = await zom_ask(
        client,
        message,
        f"{emojis.note()} أرسل الآن رسالة المغادرة التي تريدها (أو أرسل صورة مع كابشن).\n\n"
        f"{emojis.globe()} يمكنك استخدام المتغيرات التالية:\n"
        f"{emojis.bullet()} {{mention}} : منشن العضو\n"
        f"{emojis.bullet()} {{username}} : معرف المستخدم\n"
        f"{emojis.bullet()} {{id}} : ايدي العضو\n"
        f"{emojis.bullet()} {{date}} : تاريخ المغادرة\n"
        f"{emojis.bullet()} {{time}} : وقت المغادرة\n"
        f"{emojis.bullet()} {{first_name}} : الاسم الأول\n"
        f"{emojis.bullet()} {{chat}} : اسم المجموعة\n"
        f"{emojis.bullet()} {{admin}} : يوزر مالك الجروب\n"
        f"{emojis.bullet()} {{members}} : عدد الأعضاء\n\n"
        f"{emojis.pin()} بعد إرسال الرسالة سيتم سؤالك عن نوع الصورة\n"
        f"{emojis.check_short()}"
    )
    if not ask:
        return
    # الحفاظ الكامل على نصوص الاقتباس والإيموجي المميز عبر استخراج html
    user_text = (
        getattr(ask.text, "html", None)
        or getattr(ask.caption, "html", None)
        or ask.text
        or ask.caption
        or DEFAULT_LEAVE
    )
    custom_photo = ask.photo.file_id if ask.photo else None
    photo_type = "custom" if custom_photo else "none"

    await db.leave_data.set(chat_id, {
        "enabled": True,
        "text": user_text,
        "photo": photo_type,
        "custom_photo": custom_photo,
        "setter_id": user_id
    })

    buttons_list = [
        [buttons.smart_btn("بدون صورة", callback_data="leave_type:none", icon_id=emojis.IDS.NOTE, fallback_emoji=emojis.STATUS.NOTE)],
        [buttons.smart_btn("صورة العضو", callback_data="leave_type:user", icon_id=emojis.IDS.MEMBER, fallback_emoji=emojis.STATUS.MEMBER)],
        [buttons.smart_btn("صورة الجروب", callback_data="leave_type:chat", icon_id=emojis.IDS.MEMBER, fallback_emoji=emojis.STATUS.MEMBER)]
    ]
    if custom_photo:
        buttons_list.insert(1, [InlineKeyboardButton("🖼 الصورة المرفقة", callback_data="leave_type:custom")])

    await message.reply(
        f"{emojis.check()} تم حفظ رسالة المغادرة!\n{emojis.pin()} اختر نوع صورة المغادرة:",
        reply_markup=InlineKeyboardMarkup(buttons_list)
    )

# تحديد نوع الصورة للمغادرة
@app.on_callback_query(filters.regex(r"^leave_type:(none|user|chat|custom)$"))
async def set_leave_type(client: Client, callback_query):
    choice = callback_query.data.split(":")[1]
    chat_id = str(callback_query.message.chat.id)
    user_id = callback_query.from_user.id

    data = db.leave_data.get_data(chat_id) or db.leave_data.get_data(int(chat_id))
    allowed = data and (
        data.get("setter_id") == user_id
        or await is_group_creator(int(chat_id), user_id)
        or await is_group_owner(int(chat_id), user_id)
        or await is_main_developer(user_id)
        or await is_sub_developer(user_id)
        or user_id in [OWNER_ID, zombie_id]
    )
    if not allowed:
        return await callback_query.answer(f"{emojis.cross()} غير مسموح لك.", show_alert=True)

    data["photo"] = choice
    await db.leave_data.set(chat_id, data)
    types = {
        "none": f"{emojis.note()} بدون صورة",
        "user": f"{emojis.member()} صورة العضو",
        "chat": f"{emojis.member()} صورة الجروب",
        "custom": "🖼 الصورة المرفقة"
    }
    await callback_query.message.edit_text(f"{emojis.check()} تم اختيار نوع الصورة: {types.get(choice, choice)}")

# عرض المغادرة
@app.on_message(filters.command(["عرض المغادره", "المغادره", "عرض المغادرة", "المغادرة"], prefixes="") & filters.group, group=18234569500)
async def show_leave(client: Client, message: Message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return
    chat_id = str(message.chat.id)
    user_id = message.from_user.id
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n{emojis.check_short()}")

    data = db.leave_data.get_data(chat_id) or db.leave_data.get_data(int(chat_id))
    text = data.get("text", DEFAULT_LEAVE) if data else DEFAULT_LEAVE
    enabled = data.get("enabled", True) if data else True
    photo = data.get("photo", "none") if data else "none"
    types = {
        "none": f"{emojis.note()} بدون صورة",
        "user": f"{emojis.member()} صورة العضو",
        "chat": f"{emojis.member()} صورة الجروب",
        "custom": "🖼 صورة مخصصة"
    }

    status_str = f"{emojis.check()} مفعلة" if enabled else f"{emojis.stop()} معطلة"
    photo_str = types.get(photo, emojis.info())
    info_text = (
        f"<b>{emojis.sparkles()} رسالة المغادرة الحالية:</b>\n"
        f"{text}\n\n"
        f"<b>الحالة:</b> {status_str}\n"
        f"<b>نوع الصورة:</b> {photo_str}"
    )
    await _send_msg_safe(client, message.chat.id, info_text)

# تفعيل المغادرة
@app.on_message(filters.command(["تفعيل المغادره", "تفعيل المغادرة"], prefixes="") & filters.group, group=12340014)
async def enable_leave(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n{emojis.check_short()}")
    chat_id = str(message.chat.id)
    data = db.leave_data.get_data(chat_id) or db.leave_data.get_data(int(chat_id))
    if not data:
        await db.leave_data.set(chat_id, {
            "enabled": True,
            "text": DEFAULT_LEAVE,
            "photo": "none",
            "setter_id": message.from_user.id
        })
    else:
        data["enabled"] = True
        await db.leave_data.set(chat_id, data)
    await message.reply(f"{emojis.check()} تم تفعيل المغادرة.")

# تعطيل المغادرة
@app.on_message(filters.command(["تعطيل المغادره", "تعطيل المغادرة"], prefixes="") & filters.group, group=18234569)
async def disable_leave(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n{emojis.check_short()}")
    chat_id = str(message.chat.id)
    data = db.leave_data.get_data(chat_id) or db.leave_data.get_data(int(chat_id))
    if not data:
        await db.leave_data.set(chat_id, {
            "enabled": False,
            "text": DEFAULT_LEAVE,
            "photo": "none",
            "setter_id": message.from_user.id
        })
    else:
        data["enabled"] = False
        await db.leave_data.set(chat_id, data)
    await message.reply(f"{emojis.stop()} تم تعطيل المغادرة.")


# ............................................ المغادرة ........................................................................... 
# ............................................ الالعاب ........................................................................... 

@app.on_message(filters.text & filters.group & filters.regex(r"^تخ$"), group=7168912870)
async def send_gif(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if message.reply_to_message and message.reply_to_message.from_user:
        target = message.reply_to_message.from_user.id
        user_id = str(target)
    elif len(message.text.split()) > 2:
        target = message.text.split()[2]
        user = await client.get_users(target)
        if user:
            user_id = str(user.id)
        else:
            await message.reply_text("لا يمكن العثور على المستخدم")
            return
    else:
        target = message.text.split()[1].strip("@")
        user = await client.get_users(target)
        if user:
            user_id = str(user.id)
        else:
            await message.reply_text("لا يمكن العثور على المستخدم")
            return
    user = await client.get_users(int(user_id))
    gif_url = "https://t.me/Zombie_source/27"
    caption = (
        f"╭◉ᚐ المجرم هو : {message.from_user.mention}\n"
        f"╰⬣ᚐ الضحية : {user.mention}"
    )
    reply_markup = InlineKeyboardMarkup(
        [[InlineKeyboardButton("المرحوم", url=f"https://t.me/{user.username}")]]
    )
    
    await client.send_animation(
        message.chat.id, 
        gif_url,
        caption=caption,
        reply_markup=reply_markup
    )

@app.on_message(filters.text & filters.group & filters.regex(r"^تف$"), group=71122878)
async def send_gf(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if message.reply_to_message and message.reply_to_message.from_user:
        target = message.reply_to_message.from_user.id
        user_id = str(target)
    elif len(message.text.split()) > 2:
        target = message.text.split()[2]
        user = await client.get_users(target)
        if user:
            user_id = str(user.id)
        else:
            await message.reply_text("لا يمكن العثور على المستخدم")
            return
    else:
        target = message.text.split()[1].strip("@")
        user = await client.get_users(target)
        if user:
            user_id = str(user.id)
        else:
            await message.reply_text("لا يمكن العثور على المستخدم")
            return
    user = await client.get_users(int(user_id))
    gif_url = "https://t.me/Zombie_source/26"
    caption = (
        f"╭◉ᚐ الفاعل هو : {message.from_user.mention}\n"
        f"╰⬣ᚐ المعفن : {user.mention}"
    )
    
    reply_markup = InlineKeyboardMarkup(
        [[InlineKeyboardButton("المعفن", url=f"https://t.me/{user.username}")]]
    )
    
    await client.send_animation(
        message.chat.id, 
        gif_url,
        caption=caption,
        reply_markup=reply_markup
    )

@app.on_message(filters.text & filters.group & filters.regex(r"^مح$"), group=7198878)
async def sed_gf(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False
    if message.reply_to_message and message.reply_to_message.from_user:
        target = message.reply_to_message.from_user.id
        user_id = str(target)
    elif len(message.text.split()) > 2:
        target = message.text.split()[2]
        user = await client.get_users(target)
        if user:
            user_id = str(user.id)
        else:
            await message.reply_text("لا يمكن العثور على المستخدم")
            return
    else:
        target = message.text.split()[1].strip("@")
        user = await client.get_users(target)
        if user:
            user_id = str(user.id)
        else:
            await message.reply_text("لا يمكن العثور على المستخدم")
            return
    user = await client.get_users(int(user_id))
    gif_url = "https://t.me/Zombie_source/28"
    caption = (
        f"╭◉ᚐ المتحرش هو : {message.from_user.mention}\n"
        f"╰⬣ᚐ الضحيه : {user.mention}"
    )
    
    reply_markup = InlineKeyboardMarkup(
        [[InlineKeyboardButton("الضحيه", url=f"https://t.me/{user.username}")]]
    )
    
    await client.send_animation(
        message.chat.id, 
        gif_url,
        caption=caption,
        reply_markup=reply_markup
    )

# ............................................ الالعاب ........................................................................... 


###################################################### رفع تلقائي ####################################################
unmute_permissions = ChatPermissions(
    can_send_messages=True,
    can_send_media_messages=True,
    can_send_polls=True,
    can_change_info=False,
    can_invite_users=True,
    can_pin_messages=False,
)
mute_permission = ChatPermissions(
    can_send_messages=False,
    can_send_media_messages=False,
    can_send_polls=False,
    can_add_web_page_previews=False,
    can_change_info=False,
    can_pin_messages=False,
    can_invite_users=True,
)
 # Consolidated into general_chat_member_updated above


#####################################  المالك والتاك  ##################################################
custom_owners = {}
@app.on_message(filters.command(["تغير المالك", "تغير يوزر المالك", "تغير مالك الجروب"], "") & filters.group, group=11123135)
async def change_owner(client, message):
    try:
        user_id = message.from_user.id if message.from_user else "None"
        allowed = any([
            await is_group_owner(message.chat.id, user_id),
            await is_main_developer(user_id),
            await is_sub_developer(user_id),
            user_id in [OWNER_ID, zombie_id],
        ])
        if not allowed:
            return await message.reply_text(f"{emojis.bullet()} تحتاج إلى رتبة مالك على الأقل لإستخدام الأمر\n{emojis.check_short()}")

        new_owner_id = None
        if message.reply_to_message and message.reply_to_message.from_user:
            user = message.reply_to_message.from_user
            new_owner_id = user.id
        elif len(message.command) > 1:
            target = message.command[1]
            try:
                if target.startswith("@"):
                    user = await client.get_users(target.strip("@"))
                elif target.isdigit():
                    user = await client.get_users(int(target))
                else:
                    return await message.reply(f"{emojis.warning()} يرجى إرسال يوزر صحيح أو رقم ID.")
                new_owner_id = user.id
            except Exception:
                return await message.reply(f"{emojis.cross()} لا يمكن العثور على المستخدم.")
        else:
            try:
                ask1 = await zom_ask(client, message, f"{emojis.bullet()} ارسل الآن يوزر المالك او الايدي الجديد\n{emojis.check_short()}")
                user = await client.get_users(ask1.text.strip())
                new_owner_id = user.id
            except asyncio.TimeoutError:
                return await message.reply(f"{emojis.hourglass()} انتهى الوقت. لم يتم التعيين.")
            except Exception:
                return await message.reply(f"{emojis.cross()} المستخدم غير موجود.")
        chat_id = str(message.chat.id)
        custom_owners[chat_id] = new_owner_id
        await message.reply(
            f"{emojis.bullet()} تم تعيين [{user.first_name}](tg://user?id={user.id}) كمالك جديد للجروب\n{emojis.check_short()}"
        )
    except Exception as e:
        return await message.reply(f"{emojis.cross()} حدث خطأ: {e}")

@app.on_message(filters.command(["المالك", "صاحب الخرابه"], "") & filters.group, group=25345351)
async def show_owner(client: Client, message: Message):
    chat_id = str(message.chat.id)
    is_subscribed = await checkg_member_status(message.from_user.id, message)
    if not is_subscribed:
        return False

    owner_user_id = None
    if chat_id in custom_owners:
        try:
            owner_user_id = int(custom_owners[chat_id])
        except Exception:
            owner_user_id = None

    if not owner_user_id:
        try:
            async for member in client.get_chat_members(message.chat.id, filter=enums.ChatMembersFilter.ADMINISTRATORS):
                if member.status == ChatMemberStatus.OWNER:
                    owner_user_id = member.user.id
                    break
        except Exception as e:
            print(f"Error fetching group owner: {e}")

    if not owner_user_id:
        return await message.reply_text(f"<b>{emojis.bullet()} تعذر العثور على مالك المجموعة حالياً</b>")

    try:
        user_chat = await client.get_chat(owner_user_id)
        name = user_chat.first_name
        username = f"@{user_chat.username}" if user_chat.username else "لا يوجد"
        bio = user_chat.bio or user_chat.description or "لا يوجد نبذة"
        photo = user_chat.photo.big_file_id if user_chat.photo else None
        if photo:
            photo = await client.download_media(photo)

        caption = f"""
<b><blockquote>مالك المجموعة  {emojis.owner()}</blockquote></b>

<b><blockquote>• 𝖮𝗐𝗇𝖾𝗋 𝖭𝖺𝗆𝖾 : {name}</blockquote></b>
<b><blockquote>• 𝖮𝗐𝗇𝖾𝗋 𝖴𝗌𝖾𝗋𝗇𝖺𝗆𝖾 : {username}</blockquote></b>
<b><blockquote>• 𝖮𝗐𝗇𝖾𝗋 𝖡𝗂𝗈 : {bio}</blockquote></b>
<b><blockquote>• 𝖦𝗋𝗈𝗎𝗉 𝖭𝖺𝗆𝖾 : {message.chat.title}</blockquote></b>
"""
        owner_url = f"https://t.me/{username.replace('@', '')}" if (username and username != "لا يوجد") else f"tg://user?id={owner_user_id}"
        await message.reply_photo(
            photo=photo if photo else "https://te.legra.ph/file/3e40a408286d4eda24191.jpg",
            caption=caption,
            reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton(name, url=owner_url, style=ButtonStyle.PRIMARY)]]
            )
        )
        if photo:
            try:
                os.remove(photo)
            except Exception:
                pass
        try:
            react_emojis = emojis.REACTIONS
            await message.react(random.choice(react_emojis))
        except Exception:
            pass
    except Exception as e:
        print(f"Error in show_owner: {e}")
        await message.reply_text(
            f"<b>{emojis.bullet()} تعذر جلب بيانات مالك المجموعة.\n"
            f"{emojis.bullet()} ايدي المالك: `{owner_user_id}`</b>"
        )


@app.on_message(filters.command(["تعطيل التاك", "قفل التاك"], "") & filters.group, group=1214745770)
async def takklock(client: Client, message):
    is_subscribed = await checkg_member_status(message.from_user.id if message.from_user else 0, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return

    user_id = message.from_user.id
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> قفل التاك {emojis.target()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    if message.chat.id in tag_lock:
        return await message.reply_text(
            f"<blockquote><b>{emojis.info()}   الـقـفـل مـفـعـل بـالـفـعـل</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> قفل التاك {emojis.target()}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> مناداة التاك معطلة مسبقاً {emojis.lock()}"
        )

    await tag_lock.set(message.chat.id, True)
    return await message.reply_text(
        f"<blockquote><b>{emojis.check()}   تـم تـعـطـيـل الـتـاك بـنـجـاح</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الأمر ⇜</b> قفل التاك {emojis.target()}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> تم قفل المناداة الجماعية (@all) {emojis.lock()}\n"
        f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}"
    )


@app.on_message(filters.command(["فتح التاك", "تفعيل التاك"], "") & filters.group, group=12755448)
async def takkopen(client: Client, message):
    is_subscribed = await checkg_member_status(message.from_user.id if message.from_user else 0, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return

    user_id = message.from_user.id
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح التاك {emojis.target()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام هذا الأمر {emojis.shield()}"
        )

    if message.chat.id not in tag_lock:
        return await message.reply_text(
            f"<blockquote><b>{emojis.info()}   الـتـاك مـفـعـل بـالـفـعـل</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> فتح التاك {emojis.target()}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> مناداة التاك مسموحة مسبقاً {emojis.unlock()}"
        )

    await tag_lock.delete(message.chat.id)
    return await message.reply_text(
        f"<blockquote><b>{emojis.unlock()}   تـم تـفـعـيـل الـتـاك بـنـجـاح</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الأمر ⇜</b> فتح التاك {emojis.target()}\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> أصبح بإمكان المشرفين استخدام التاك (@all) {emojis.check()}\n"
        f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}"
    )

        
array = []
@app.on_message(filters.command(["@all", "تاك", "تاك للكل"], "") & filters.group, group=545489708)
async def nummmm(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id if message.from_user else 0, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return

    if message.chat.id in tag_lock:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   الـتـاك مـعـطـل</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> مناداة الأعضاء (@all) {emojis.target()}\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> التاك معطل حالياً في المجموعة {emojis.lock()}\n"
            f"<b>{emojis.bullet()} التفعيل ⇜</b> اكتب: فتح التاك أو تفعيل التاك {emojis.shield()}"
        )

    user_id = message.from_user.id
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الأمر ⇜</b> مناداة الأعضاء {emojis.target()}\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لاستخدام التاك {emojis.shield()}"
        )

    if message.chat.id in array:
        return await message.reply_text(
            f"<blockquote><b>{emojis.warning()}   تـنـبـيـه</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> التاك قيد التشغيل بالفعل في هذه المجموعة!\n"
            f"<b>{emojis.bullet()} للإيقاف ⇜</b> اكتب: <code>بس منشن</code> أو <code>/cancel</code> {emojis.stop()}"
        )

    await message.reply_text(
        f"<blockquote><b>{emojis.target()}   جـاري بـدء الـتـاك</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}\n"
        f"<b>{emojis.bullet()} للإيقاف في أي وقت ⇜</b> اكتب: <code>بس منشن</code> أو <code>/cancel</code> {emojis.stop()}"
    )

    i = 0
    txt = ""
    zz = message.text or message.caption or ""
    photo = None
    if message.photo:
        try:
            photo_id = message.photo.file_id
            photo = await client.download_media(photo_id)
        except Exception:
            photo = None

    try:
        zz = zz.replace("@all", "").replace("تاك للكل", "").replace("تاك", "").replace("نادي الكل", "").strip()
    except Exception:
        zz = ""

    array.append(message.chat.id)
    try:
        async for x in app.get_chat_members(message.chat.id):
            if message.chat.id not in array:
                return
            if x.user and not x.user.is_deleted and not x.user.is_bot:
                i += 1
                txt += f"{x.user.mention} ،"
            if i == 5:
                try:
                    if not photo:
                        await client.send_message(message.chat.id, f"{zz}\n{txt}")
                    else:
                        await client.send_photo(message.chat.id, photo=photo, caption=f"{zz}\n{txt}")
                    i = 0
                    txt = ""
                    await asyncio.sleep(3)
                except FloodWait as e:
                    flood_time = int(e.x)
                    if flood_time > 300:
                        break
                    await asyncio.sleep(flood_time)
                except Exception:
                    pass

        # إرسال الأعضاء المتبقين إن وُجدوا
        if i > 0 and txt and message.chat.id in array:
            try:
                if not photo:
                    await client.send_message(message.chat.id, f"{zz}\n{txt}")
                else:
                    await client.send_photo(message.chat.id, photo=photo, caption=f"{zz}\n{txt}")
            except Exception:
                pass
    finally:
        while message.chat.id in array:
            array.remove(message.chat.id)


@app.on_message(filters.command(["بس المنشن", "/cancel", "بس منشن", "ايقاف التاك", "إيقاف التاك"], "") & filters.group, group=5454878)
async def stop(client, message):
    is_subscribed = await checkg_member_status(message.from_user.id if message.from_user else 0, message)
    if not is_subscribed:
        return False
    if not message.from_user:
        return

    user_id = message.from_user.id
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_admin(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])
    if not allowed:
        return await message.reply_text(
            f"<blockquote><b>{emojis.stop()}   صلاحيات غير كافية</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} السبب ⇜</b> تحتاج إلى رتبة أدمن على الأقل لإيقاف التاك {emojis.shield()}"
        )

    if message.chat.id not in array:
        return await message.reply_text(
            f"<blockquote><b>{emojis.info()}   تـنـبـيـه</b></blockquote>\n\n"
            f"<b>{emojis.bullet()} الحالة ⇜</b> لا توجد عملية تاك قيد التشغيل حالياً {emojis.check()}"
        )

    while message.chat.id in array:
        array.remove(message.chat.id)

    await message.reply_text(
        f"<blockquote><b>{emojis.check()}   تـم إيـقـاف الـتـاك</b></blockquote>\n\n"
        f"<b>{emojis.bullet()} الحالة ⇜</b> تم إيقاف عملية المناداة بنجاح {emojis.stop()}\n"
        f"<b>{emojis.bullet()} بواسطة ⇜</b> {message.from_user.mention}"
    )
#####################################  المالك والتاك  ##################################################
