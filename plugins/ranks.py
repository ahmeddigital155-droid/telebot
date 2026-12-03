import asyncio
import json
import os
import random
from pyrogram import enums, filters, types, Client
from config import OWNER_ID, bot_id, BOU_USER, zombie_id
from zombie import app, config, db, lang, anon
from zombie.core.userbot import userbot
from zombie.admin.ask import zom_ask, extract_user
from zombie.plugins.must_join import checkg_member_status
from zombie.core.mongo import mongo
from zombie.core.permissions import group_admins_collection, group_creators_collection, main_devs_collection, sub_devs_collection, group_vips_collection, group_owners_collection
from zombie.core.permissions import is_group_admin, is_group_creator, is_group_owner, is_group_vip, is_main_developer, is_sub_developer, is_admin_or_higher
from zombie.core.permissions import add_group_admin, add_group_owner
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
from zombie.helpers import buttons, utils, emojis
from pyrogram.enums import ChatType, ChatMemberStatus, ButtonStyle
from pyrogram.types import (InlineKeyboardButton,CallbackQuery,
                            InlineKeyboardMarkup, ReplyKeyboardMarkup, Message)


temp_storage = {}

################################################### الادمن ######################################

async def remove_group_admin(group_id, admin_id):
    await group_admins_collection.delete_one({
        "group_id": group_id,
        "admin_id": admin_id
    })


async def get_group_admins(group_id):
    admins = []
    async for doc in group_admins_collection.find({"group_id": group_id}):
        admins.append(doc["admin_id"])
    return admins


@app.on_message(filters.command(["رفع ادمن"], "") & filters.group, group=1519957)
async def promote_admin(client, message):
    
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("<blockquote><b>◕ تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n√</blockquote></b>")

    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(user_id, message)
    if not is_subscribed:
        return False

    user, user_id = await extract_user(client, message)
    if not user:
        return
    if await add_group_admin(message.chat.id, user_id):
        await message.reply(f"<blockquote><b>◕ تم رفع العضو {user.mention} ادمن بنجاح🛡\n√</blockquote></b>")
    else:
        await message.reply(f"<blockquote><b>◕ {user.mention} هو بالفعل ادمن في هذه المجموعة\n√</blockquote></b>")

@app.on_message(filters.command(["رفع الادمنيه", "رفع الادمنية"], "") & filters.group, group=15199572)
async def promote_group_admins(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_group_creator(message.chat.id, user_id),
        await is_group_owner(message.chat.id, user_id),
        await is_main_developer(user_id),
        await is_sub_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("<blockquote><b>◕ تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n√</blockquote></b>")

    is_subscribed = await checkg_member_status(user_id, message)
    if not is_subscribed:
        return False

    count = 0
    try:
        async for member in client.get_chat_members(message.chat.id, filter=enums.ChatMembersFilter.ADMINISTRATORS):
            if member.user.is_bot:
                continue
            if await add_group_admin(message.chat.id, member.user.id):
                count += 1
    except Exception as e:
        return await message.reply(f"<blockquote><b>◕ حدث خطأ أثناء جلب المشرفين: {e}\n√</blockquote></b>")

    if count > 0:
        await message.reply(f"<blockquote><b>◕ تم رفع {count} من مشرفين المجموعة كأدمنية في البوت بنجاح🛡\n√</blockquote></b>")
    else:
        await message.reply("<blockquote><b>◕ جميع مشرفي المجموعة هم بالفعل أدمنية في البوت\n√</blockquote></b>")


@app.on_message(filters.command(["تنزيل ادمن"], "") & filters.group, group=15153457)
async def demote_admin(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(user_id, message)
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
        return await message.reply_text("<blockquote><b>◕ تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n√</blockquote></b>")
    
    user, user_id = await extract_user(client, message)
    if not user:
        return

    await remove_group_admin(message.chat.id, user_id)
    await message.reply(f"<blockquote><b>◕ تم تنزيل العضو {user.mention} من الادمنية بنجاح🛡\n√</blockquote></b>")

@app.on_message(filters.command(["الادمنيه", "الادمنية"], "") & filters.group, group=4566153457)
async def list_admins(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(user_id, message)
    if not is_subscribed:
        return False
    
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
        return await message.reply_text("<blockquote><b>◕ تحتاج إلى رتبة مميز على الأقل لإستخدام الأمر\n√</blockquote></b>")

    
    chat_id = message.chat.id
    admins = await get_group_admins(chat_id)
    
    if not admins:
        await message.reply("<blockquote><b>◕ لا يوجد أدمنية للبوت في هذه المجموعة\n√</blockquote></b>")
        return
    
    text = "<blockquote><b>◕ قائمة أدمنية البوت في هذه المجموعة:</blockquote></b>\n\n"
    for i, admin_id in enumerate(admins, start=1):
        try:
            user = await client.get_users(admin_id)
            text += f"{i}- @{user.username}\n"
        except:
            text += f"{i}- {admin_id}\n"
    await message.reply(f"<b>{text}</b>")

@app.on_message(filters.command(["تنزيل الادمنية", "مسح الادمنية", "مسح الادمنيه", "تنزيل الادمنيه"], "") & filters.group, group=4444445)
async def confirm_delete_all_admins(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(user_id, message)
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
        return await message.reply_text("<blockquote><b>◕ تحتاج إلى رتبة منشئ على الأقل لإستخدام الأمر\n√</blockquote></b>")

    admins = await get_group_admins(message.chat.id)
    if not admins:
        return await message.reply("<blockquote><b>◕ لا يوجد ادمنيه فى المجموعة\n√</blockquote></b>")

    result = await group_admins_collection.delete_many({"group_id": message.chat.id})

    if result.deleted_count > 0:
        await message.reply(f"<blockquote><b>◕ تم حذف جميع الادمنيه\n√</blockquote></b>")
    else:
        await message.reply("<blockquote><b>◕ لا يوجد ادمنيه فى المجموعة\n√</blockquote></b>")


@app.on_callback_query(filters.regex("^cancel_delete_admins$"))
async def cancel_delete_admins(client, callback_query):
    await callback_query.message.edit("تم إلغاء عملية حذف الأدمنية.")

################################################### الادمن ######################################
################################################### المنشئ #####################################

async def add_group_creator(group_id, creator_id):
    if not await group_creators_collection.find_one({"group_id": group_id, "creator_id": creator_id}):
        await group_creators_collection.insert_one({
            "group_id": group_id,
            "creator_id": creator_id
        })
        return True
    return False

async def remove_group_creator(group_id, creator_id):
    result = await group_creators_collection.delete_one({
        "group_id": group_id,
        "creator_id": creator_id
    })
    return result.deleted_count > 0

async def get_group_creators(group_id):
    creators = []
    async for doc in group_creators_collection.find({"group_id": group_id}):
        creators.append(doc["creator_id"])
    return creators


@app.on_callback_query(filters.regex(r"^permissions (\d+) (\d+)$"))
async def send_permissions_keyboard(client, callback_query):
    user_id, user_id2 = map(int, callback_query.matches[0].groups())
    user = await client.get_users(user_id)
    chat_id = callback_query.message.chat.id
    from_user = callback_query.from_user
    if callback_query.from_user.id != user_id2:
        await callback_query.answer("◕ هذا الزر خاص بصاحب الامر فقط\n√", show_alert=True)
        return
    permissions_keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🗑️ حذف الرسائل: ❌", callback_data=f"perm_delete_{user_id}", style=ButtonStyle.DANGER),
            InlineKeyboardButton("🔇 تقييد أعضاء: ❌", callback_data=f"perm_restrict_{user_id}", style=ButtonStyle.DANGER)
        ],
        [
            InlineKeyboardButton("➕ دعوة مستخدمين: ❌", callback_data=f"perm_invite_{user_id}", style=ButtonStyle.DANGER),
            InlineKeyboardButton("📌 تثبيت رسائل: ❌", callback_data=f"perm_pin_{user_id}", style=ButtonStyle.DANGER)
        ],
        [
            InlineKeyboardButton("📞 إدارة المكالمات: ❌", callback_data=f"perm_manage_{user_id}", style=ButtonStyle.DANGER),
            InlineKeyboardButton("✏️ تعديل المجموعة: ❌", callback_data=f"perm_change_{user_id}", style=ButtonStyle.DANGER)
        ],
        [
            InlineKeyboardButton("🔼 رفع مشرفين: ❌", callback_data=f"perm_promote_{user_id}", style=ButtonStyle.DANGER)
        ],
        [
            InlineKeyboardButton("✅ تأكيد الصلاحيات", callback_data=f"confirm_perms_{user_id}", style=ButtonStyle.SUCCESS)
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
        f"⚙️ إعدادات صلاحيات المشرف:\n"
        f"👤 المستخدم: {user.mention}\n"
        f"🔽 يرجى اختيار الصلاحيات المطلوبة:",
        reply_markup=permissions_keyboard
    )
    await callback_query.answer()


@app.on_message(filters.command(["رفع منشئ"], "") & filters.group, group=1519958)
async def promote_creator(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(user_id, message)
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
        return await message.reply_text("<blockquote><b>◕ تحتاج إلى رتبة مالك على الأقل لإستخدام الأمر\n√</blockquote></b>")
    
    user, user_id = await extract_user(client, message)
    if not user:
        return
    if await add_group_creator(message.chat.id, user_id):
        await message.reply(f"<blockquote><b>◕ تم رفع العضو {user.mention} منشئ بنجاح 🛠\n√</blockquote></b>")
    else:
        await message.reply(f"<blockquote><b>◕ {user.mention} هو بالفعل منشئ في هذه المجموعة\n√</blockquote></b>")

@app.on_message(filters.command(["تنزيل منشئ"], "") & filters.group, group=15153458)
async def demote_creator(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(user_id, message)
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
        return await message.reply_text("<blockquote><b>◕ تحتاج إلى رتبة مالك على الأقل لإستخدام الأمر\n√</blockquote></b>")

    user, user_id = await extract_user(client, message)
    if not user:
        return
    
    if await remove_group_creator(message.chat.id, user_id):
        await message.reply(f"<blockquote><b>◕ تم تنزيل العضو {user.mention} من المنشئين بنجاح 🛠\n√</blockquote></b>")
    else:
        await message.reply(f"<blockquote><b>◕ {user.mention} ليس منشئاً في هذه المجموعة\n√</blockquote></b>")

@app.on_message(filters.command(["المنشئين", "المشئين"], "") & filters.group, group=4566153458)
async def list_creators(client, message):
    chat_id = message.chat.id
    creators = await get_group_creators(chat_id)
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
        return await message.reply_text("<blockquote><b>◕ تحتاج إلى رتبة مميز على الأقل لإستخدام الأمر\n√</blockquote></b>")

    if not creators:
        await message.reply("<blockquote><b>◕ لا يوجد منشئين للبوت في هذه المجموعة\n√</blockquote></b>")
        return
    
    text = "<blockquote><b>◕ قائمة منشئين البوت في هذه المجموعة:</blockquote></b>\n\n"
    for creator_id in creators:
        try:
            user = await client.get_users(creator_id)
            text += f"- @{user.mention}\n"
        except:
            text += f"- {creator_id}\n"
    await message.reply(text)

@app.on_message(filters.command(["مسح المنشئين", "حذف المنشئين", "تنزيل المنشئين"], "") & filters.group, group=8888888)
async def confirm_delete_all_creators(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(user_id, message)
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
        return await message.reply_text("<blockquote><b>◕ تحتاج إلى رتبة مالك على الأقل لإستخدام الأمر\n√</blockquote></b>")

    creators = await get_group_creators(message.chat.id)
    if not creators:
        await message.reply("<blockquote><b>◕ لا يوجد منشئين فى المجموعة\n√</blockquote></b>")
        return

    result = await group_creators_collection.delete_many({"group_id": message.chat.id})

    if result.deleted_count > 0:
        await message.reply(f"<blockquote><b>◕ تم حذف جميع المنشئين\n√</blockquote></b>")
    else:
        await message.reply("<blockquote><b>◕ لا يوجد منشئين فى المجموعة\n√</blockquote></b>")

@app.on_callback_query(filters.regex("^cancel_delete_creators$"))
async def cancel_delete_creators(client, callback_query):
    await callback_query.message.edit("تم إلغاء عملية الحذف.")

@app.on_message(filters.command(["مسح الرتب", "تنزيل الرتب", "تنزيل جميع الرتب"], "") & filters.group, group=8888802488)
async def confirm_delete_all(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(user_id, message)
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
        return await message.reply_text("<blockquote><b>◕ تحتاج إلى رتبة مالك على الأقل لإستخدام الأمر\n√</blockquote></b>")

    # احذف كل الرتب
    await group_creators_collection.delete_many({"group_id": message.chat.id})
    await group_admins_collection.delete_many({"group_id": message.chat.id})
    await group_vips_collection.delete_many({"group_id": message.chat.id})

    # حذف المالكين عدا أول واحد
    owners = await get_group_owners(message.chat.id)
    if len(owners) > 1:
        owners_to_delete = owners[1:]
        for owner_id in owners_to_delete:
            await group_owners_collection.delete_one({
                "group_id": message.chat.id,
                "owner_id": owner_id
            })

    if len(owners) > 1 or any([
        await group_creators_collection.count_documents({"group_id": message.chat.id}) > 0,
        await group_admins_collection.count_documents({"group_id": message.chat.id}) > 0,
        await group_vips_collection.count_documents({"group_id": message.chat.id}) > 0
    ]):
        await message.reply("<blockquote><b>◕ تم حذف جميع الرتب\n√</blockquote></b>")
    else:
        await message.reply("<blockquote><b>◕ لا يوجد رتب فى المجموعة\n√</blockquote></b>")

################################################### المنشئ ######################################
################################################### المالك ######################################
async def remove_group_owner(group_id, owner_id):
    result = await group_owners_collection.delete_one({
        "group_id": group_id,
        "owner_id": owner_id
    })
    return result.deleted_count > 0

async def get_group_owners(group_id):
    owners = []
    async for doc in group_owners_collection.find({"group_id": group_id}):
        owners.append(doc["owner_id"])
    return owners


@app.on_message(filters.command(["رفع مالك"], "") & filters.group, group=1111111)
async def promote_owner(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(user_id, message)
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
        return await message.reply_text("<blockquote><b>◕ تحتاج إلى رتبة مالك على الأقل لإستخدام الأمر\n√</blockquote></b>")
    
    user, user_id = await extract_user(client, message)
    if not user:
        return
    if await add_group_owner(message.chat.id, user_id):
        await message.reply(f"<blockquote><b>◕ تم رفع العضو {user.mention} مالك بنجاح \n√</blockquote></b>")
    else:
        await message.reply(f"<blockquote><b>◕ {user.mention} هو بالفعل مالك في هذه المجموعة\n√</blockquote></b>")

@app.on_message(filters.command(["تنزيل مالك"], "") & filters.group, group=2222222)
async def demote_owner(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(user_id, message)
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
        return await message.reply_text("<blockquote><b>◕ تحتاج إلى رتبة مالك على الأقل لإستخدام الأمر\n√</blockquote></b>")
    
    user, user_id = await extract_user(client, message)
    if not user:
        return

    if await remove_group_owner(message.chat.id, user_id):
        await message.reply(f"<blockquote><b>◕ تم تنزيل العضو {user.mention} من المالكين بنجاح \n√</blockquote></b>")
    else:
        await message.reply(f"<blockquote><b>◕ {user.mention} ليس مالكاً في هذه المجموعة\n√</blockquote></b>")

@app.on_message(filters.command(["المالكين", "الملاك"], "") & filters.group, group=3333333)
async def list_owners(client, message):
    chat_id = message.chat.id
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
        return await message.reply_text("<blockquote><b>◕ تحتاج إلى رتبة مميز على الأقل لإستخدام الأمر\n√</blockquote></b>")

    owners = await get_group_owners(chat_id)
    if not owners:
        await message.reply("<blockquote><b>◕ لا يوجد ملاك للبوت في هذه المجموعة\n√</blockquote></b>")
        return
    text = "<blockquote><b>◕ قائمة المالكين البوت في هذه المجموعة:</blockquote></b>\n\n"
    for owner_id in owners:
        try:
            user = await client.get_users(owner_id)
            text += f"- @{user.mention}\n"
        except:
            text += f"- {owner_id}\n"
    await message.reply(text)

@app.on_message(filters.command(["تنزيل المالكين", "مسح المالكين"], "") & filters.group, group=4444444)
async def confirm_delete_all_owners(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(user_id, message)
    if not is_subscribed:
        return False

    get = await client.get_chat_member(message.chat.id, message.from_user.id)
    allowed_users = [OWNER_ID]
    if get.status != ChatMemberStatus.OWNER and message.from_user.id not in allowed_users:
        await message.reply_text("<blockquote><b>◕ فقط مالك الجروب يمكنه حذف المالكين\n√</blockquote></b>")
        return

    owners = await get_group_owners(message.chat.id)
    if len(owners) <= 1:
        return await message.reply("<blockquote><b>◕ لا يوجد مالكين إضافيين للحذف\n√</blockquote></b>")

    owners_to_delete = owners[1:]
    deleted_count = 0
    for owner_id in owners_to_delete:
        if await remove_group_owner(message.chat.id, owner_id):
            deleted_count += 1
    await message.reply(f"<blockquote><b>◕ تم حذف {deleted_count} من المالكين بنجاح\n√</blockquote></b>")


@app.on_callback_query(filters.regex("^cancel_delete_owners$"))
async def cancel_delete_owners(client, callback_query):
    await callback_query.message.edit("تم إلغاء عملية حذف المالكين.")
################################################### المالك ######################################
################################################### المميزين ######################################

async def add_group_vip(group_id, user_id):
    if not await group_vips_collection.find_one({"group_id": group_id, "user_id": user_id}):
        await group_vips_collection.insert_one({
            "group_id": group_id,
            "user_id": user_id
        })
        return True
    return False

async def remove_group_vip(group_id, user_id):
    result = await group_vips_collection.delete_one({
        "group_id": group_id,
        "user_id": user_id
    })
    return result.deleted_count > 0

async def get_group_vips(group_id):
    vips = []
    async for doc in group_vips_collection.find({"group_id": group_id}):
        vips.append(doc["user_id"])
    return vips


@app.on_message(filters.command(["رفع مميز"], "") & filters.group, group=5555555)
async def promote_vip(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(user_id, message)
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
        return await message.reply_text("<blockquote><b>◕ تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n√</blockquote></b>")

    user, user_id = await extract_user(client, message)
    if not user:
        return
    if await add_group_vip(message.chat.id, user_id):
        await message.reply(f"<blockquote><b>◕ تم رفع العضو {user.mention} مميز بنجاح \n√</blockquote></b>")
    else:
        await message.reply(f"<blockquote><b>◕ {user.mention} هو بالفعل مميز في هذه المجموعة\n√</blockquote></b>")

@app.on_message(filters.command(["تنزيل مميز"], "") & filters.group, group=66616666)
async def demote_vip(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(user_id, message)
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
        return await message.reply_text("<blockquote><b>◕ تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n√</blockquote></b>")

    user, user_id = await extract_user(client, message)
    if not user:
        return
        
    if await remove_group_vip(message.chat.id, user_id):
        await message.reply(f"<blockquote><b>◕ تم تنزيل العضو {user.mention} من المميزين بنجاح \n√</blockquote></b>")
    else:
        await message.reply(f"<blockquote><b>◕ {user.mention} ليس مميزاً في هذه المجموعة\n√</blockquote></b>")

@app.on_message(filters.command(["المميزين"], "") & filters.group, group=77777077)
async def list_vips(client, message):
    chat_id = message.chat.id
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
        return await message.reply_text("<blockquote><b>◕ تحتاج إلى رتبة مميز على الأقل لإستخدام الأمر\n√</blockquote></b>")

    vips = await get_group_vips(chat_id)
    if not vips:
        await message.reply("<blockquote><b>◕ لا يوجد مميزين في هذه المجموعة\n√</blockquote></b>")
        return
    text = "<blockquote><b>◕ قائمة مميزين البوت في هذه المجموعة:</blockquote></b>\n\n"
    for vip_id in vips:
        try:
            user = await client.get_users(vip_id)
            text += f"- @{user.mention}\n"
        except:
            text += f"- {vip_id}\n"
    await message.reply(text)

@app.on_message(filters.command(["مسح المميزين", "تنزيل المميزين"], "") & filters.group, group=88888818)
async def confirm_delete_all_vips(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(user_id, message)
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
        return await message.reply_text("<blockquote><b>◕ تحتاج إلى رتبة ادمن على الأقل لإستخدام الأمر\n√</blockquote></b>")

    vips = await get_group_vips(message.chat.id)
    if not vips:
        await message.reply("<blockquote><b>◕ لا يوجد مميزين فى المجموعة\n√</blockquote></b>")
        return

    result = await group_vips_collection.delete_many({"group_id": message.chat.id})
    if result.deleted_count > 0:
        await message.reply(f"<blockquote><b>◕ تم حذف جميع المميزين\n√</blockquote></b>")
    else:
        await message.reply("<blockquote><b>◕ لا يوجد مميزين فى المجموعة\n√</blockquote></b>")

@app.on_callback_query(filters.regex("^cancel_delete_vips$"))
async def cancel_delete_vips(client, callback_query):
    await callback_query.message.edit("تم إلغاء عملية حذف المميزين.")

################################################### المميزين ######################################
################################################### المطور الأساسي ######################################

async def add_main_developer(user_id):
    if not await main_devs_collection.find_one({"user_id": user_id}):
        await main_devs_collection.insert_one({"user_id": user_id})
        return True
    return False

async def remove_main_developer(user_id):
    result = await main_devs_collection.delete_one({"user_id": user_id})
    return result.deleted_count > 0

async def get_main_developers():
    developers = []
    async for doc in main_devs_collection.find():
        developers.append(doc["user_id"])
    return developers



@app.on_message(filters.command(["رفع مطور اساسي"], "") & filters.group, group=8888818)
async def promote_main_dev(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("<blockquote><b>◕ هذا الامر خاص بالمطور فقط\n√</blockquote></b>")
    user, user_id = await extract_user(client, message)
    if not user:
        return
    if await add_main_developer(user.id):
        await message.reply(f"<blockquote><b>◕ تم رفع العضو {user.mention} مطور اساسي بنجاح \n√</blockquote></b>")
    else:
        await message.reply(f"<blockquote><b>◕ {user.mention} مطور أساسي بالفعل.\n√</blockquote></b>")

@app.on_message(filters.command(["تنزيل مطور اساسي"], "") & filters.group, group=8818)
async def demote_main_dev(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("<blockquote><b>◕ هذا الامر خاص بالمطور فقط\n√</blockquote></b>")
    user, user_id = await extract_user(client, message)
    if not user:
        return
    if await remove_main_developer(user.id):
        await message.reply(f"<blockquote><b>◕ تم تنزيل العضو {user.mention} من المطورين الاساسين بنجاح \n√</blockquote></b>")
    else:
        await message.reply(f"<blockquote><b>◕ {user.mention} ليس مطورًا أساسيًا.\n√</blockquote></b>")


@app.on_message(filters.command(["المطورين", "المطورين 🕵🏻‍♂️"], ""), group=8814818)
async def list_main_devs(client, message):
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
        return await message.reply_text("<blockquote><b>◕ تحتاج إلى رتبة مميز على الأقل لإستخدام الأمر\n√</blockquote></b>")

    devs = await get_main_developers()
    if not devs:
        return await message.reply("<blockquote><b>◕ لا يوجد مطورين أساسيين\n√</blockquote></b>")
    text = "<blockquote><b>◕ قائمة المطورين الأساسيين للبوت في هذه المجموعة:</blockquote></b>\n\n"
    for uid in devs:
        try:
            user = await client.get_users(uid)
            text += f"- {user.mention}\n"
        except:
            text += f"- `{uid}`\n"
    await message.reply(text)


@app.on_message(filters.command(["مسح المطورين الاساسين", "تنزيل المطورين الاساسين"], "") & filters.group, group=88810818)
async def confirm_delete_ala(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    is_subscribed = await checkg_member_status(user_id, message)
    if not is_subscribed:
        return False

    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("<blockquote><b>◕ تحتاج إلى مالك البوت على الأقل لإستخدام الأمر\n√</blockquote></b>")

    devs = await get_main_developers()
    if not devs:
        await message.reply("<blockquote><b>◕ لا يوجد مطورين اساسين\n√</blockquote></b>")
        return

    result = await main_devs_collection.delete_many({})
    if result.deleted_count > 0:
        await message.reply(f"<blockquote><b>◕ تم حذف جميع المطورين الاساسين\n√</blockquote></b>")
    else:
        await message.reply("<blockquote><b>◕ لا يوجد مطورين اساسين\n√</blockquote></b>")

################################################### المطور الأساسي ######################################
################################################### المطور الثانوي ######################################
async def add_sub_developer(user_id):
    if not await sub_devs_collection.find_one({"user_id": user_id}):
        await sub_devs_collection.insert_one({"user_id": user_id})
        return True
    return False

async def remove_sub_developer(user_id):
    result = await sub_devs_collection.delete_one({"user_id": user_id})
    return result.deleted_count > 0

async def get_sub_developers():
    return [doc["user_id"] async for doc in sub_devs_collection.find()]


@app.on_message(filters.command(["رفع مطور ثانوي"], "") & filters.group, group=8898718)
async def promote_sub_dev(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("<blockquote><b>◕ هذا الامر خاص بالمطور والمطور الاساسى فقط\n√</blockquote></b>")
    user, user_id = await extract_user(client, message)
    if not user:
        return
    if await add_sub_developer(user.id):
        await message.reply(f"<blockquote><b>◕ تم رفع العضو {user.mention} مطور ثانوي بنجاح \n√</blockquote></b>")
    else:
        await message.reply(f"<blockquote><b>◕ {user.mention} مطور ثانوي بالفعل.\n√</blockquote></b>")


@app.on_message(filters.command(["تنزيل مطور ثانوي"], "") & filters.group, group=108818)
async def demote_sub_dev(client, message):
    user_id = message.from_user.id if message.from_user else "None"
    allowed = any([
        await is_main_developer(user_id),
        user_id in [OWNER_ID, zombie_id],
    ])

    if not allowed:
        return await message.reply_text("<blockquote><b>◕ هذا الامر خاص بالمطور والمطور الاساسى فقط\n√</blockquote></b>")
    user, user_id = await extract_user(client, message)
    if not user:
        return
    if await remove_sub_developer(user.id):
        await message.reply(f"<blockquote><b>◕ تم تنزيل العضو {user.mention} من المطورين الثانويين بنجاح \n√</blockquote></b>")
    else:
        await message.reply(f"<blockquote><b>◕ {user.mention} ليس مطورًا ثانويًا.\n√</blockquote></b>")


@app.on_message(filters.command(["المطورين الثانويين", "المطورين الثانويين 🧑🏻‍💻"], ""), group=888854818)
async def list_sub_devs(client, message):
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
        return await message.reply_text("<blockquote><b>◕ تحتاج إلى رتبة مميز على الأقل لإستخدام الأمر\n√</blockquote></b>")

    devs = await get_sub_developers()
    if not devs:
        return await message.reply("<blockquote><b>◕ لا يوجد مطورين ثانويين\n√</blockquote></b>")
    text = "<blockquote><b>◕ قائمة المطورين الثانويين للبوت في هذه المجموعة:</blockquote></b>\n\n"
    for uid in devs:
        try:
            user = await client.get_users(uid)
            text += f"- @{user.mention}\n"
        except:
            text += f"- `{uid}`\n"
    await message.reply(text)
################################################### المطور الثانوي ######################################
@app.on_message(filters.command("رتبتي", "") & filters.group, group=703774717)
async def check_role(client, message):
    group_id = message.chat.id
    user_id = message.from_user.id if message.from_user else "None"
    user_username = message.from_user.username
    
    if str(user_id) == "7834878009":
        await message.reply(f"<b><blockquote>ـ رتبتك : المبرمج زومبي شخصياً {emojis.custom(emojis.TEXT.ZOMBIE_DEV)}</blockquote></b>")
        return
    
    if str(user_id) == str(OWNER_ID):
        await message.reply(f"<b><blockquote>ـ رتبتك : مطور البوت الاساسي {emojis.custom(emojis.TEXT.OWNER_DEV)}</blockquote></b>")
        return

    member = await client.get_chat_member(group_id, int(user_id))
    from zombie.core.permissions import user_custom_ranks
    custom = await user_custom_ranks.find_one({"group_id": group_id, "user_id": user_id})
    if not custom:
        custom = await user_custom_ranks.find_one({"group_id": None, "user_id": user_id})
    if custom:
        await message.reply(f"◍ رتبتك في البوت » {custom['rank_name']} 🏅")
        return
    if member and member.status == ChatMemberStatus.OWNER:
        await message.reply(f"🎖️ رتبتك: مالك المجموعة {emojis.owner()}")
        return
    elif await is_group_creator(group_id, user_id):
        await message.reply(f"◍ رتبتك في البوت » منشئ {emojis.creator()}")
        return
    elif await is_group_owner(group_id, user_id):
        await message.reply(f"◍ رتبتك في البوت » مالك {emojis.owner()}")
        return
    elif await is_group_vip(group_id, user_id):
        await message.reply(f"◍ رتبتك في البوت » مميز {emojis.vip()}")
        return
    elif await is_main_developer(user_id):
        await message.reply(f"◍ رتبتك في البوت » مطور اساسي {emojis.dev()}")
        return
    elif await is_sub_developer(user_id):
        await message.reply(f"◍ رتبتك في البوت » مطور ثانوي {emojis.sub_dev()}")
        return
    elif await is_group_admin(group_id, user_id):
        await message.reply(f"◍ رتبتك في البوت » ادمن {emojis.admin()}")
        return
    elif member and member.status == ChatMemberStatus.ADMINISTRATOR:
        await message.reply(f"◍ رتبتك في البوت » مشرف جروب {emojis.admin()}")
        return
    else:
        await message.reply(f"رتبتك: عضو عادي {emojis.member()}")
        return

@app.on_message(filters.command("رتبته", "") & filters.group, group=7377894717)
async def checawk_role(client, message: Message):
    target_user = message.reply_to_message.from_user if message.reply_to_message else message.from_user
    target_id = target_user.id
    target_username = target_user.username or "بدون معرف"
    group_id = message.chat.id

    if str(target_id) == "7834878009":
        await message.reply(f"<b><blockquote>ـ رتبته : المبرمج زومبي شخصياً {emojis.custom(emojis.TEXT.ZOMBIE_DEV)}</blockquote></b>")
        return

    if str(target_id) == str(OWNER_ID):
        return await message.reply(f"<b><blockquote>ـ رتبته : مطور البوت الاساسي {emojis.custom(emojis.TEXT.OWNER_DEV)}</blockquote></b>")

    try:
        member = await client.get_chat_member(group_id, int(target_id))
    except Exception:
        return await message.reply(f"{emojis.cross()} لم أتمكن من جلب معلومات العضو في المجموعة.")

    # تحقق من الراتب المخصصة
    from zombie.core.permissions import user_custom_ranks
    custom = await user_custom_ranks.find_one({"group_id": group_id, "user_id": target_id})
    if not custom:
        custom = await user_custom_ranks.find_one({"group_id": None, "user_id": target_id})
    if custom:
        return await message.reply(f"◍ {target_username} هو: {custom['rank_name']} 🏅")

    if member and member.status == ChatMemberStatus.OWNER:
        return await message.reply(f"🎖️ {target_username} هو: مالك المجموعة {emojis.owner()}")

    if member and member.status == ChatMemberStatus.ADMINISTRATOR:
        return await message.reply(f"◍ {target_username} هو: مشرف عام {emojis.admin()}")

    if await is_group_owner(group_id, target_id):
        return await message.reply(f"◍ {target_username} هو: مالك {emojis.owner()}")

    if await is_group_creator(group_id, target_id):
        return await message.reply(f"◍ {target_username} هو: منشئ {emojis.creator()}")

    if await is_group_admin(group_id, target_id):
        return await message.reply(f"◍ {target_username} هو: أدمن {emojis.admin()}")
    
    if await is_main_developer(target_id):
        return await message.reply(f"◍ {target_username} هو: مطور أساسي {emojis.dev()}")

    if await is_sub_developer(target_id):
        return await message.reply(f"◍ {target_username} هو: مطور ثانوي {emojis.sub_dev()}")

    if await is_group_vip(group_id, target_id):
        return await message.reply(f"◍ {target_username} هو: عضو مميز {emojis.vip()}")

    return await message.reply(f"◍ {target_username} هو: عضو عادي {emojis.member()}")
