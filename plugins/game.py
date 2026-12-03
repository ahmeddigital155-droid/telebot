
import random
import asyncio
from pathlib import Path
from pyrogram import filters, enums, types, Client
from random import randint
import requests
import re
from zombie import anon, app, config, db, lang, queue, tg, yt
from zombie.helpers import buttons, utils
from zombie.core.mongo import mongo
from datetime import datetime
from zombie.helpers._play import checkUB
from zombie.plugins.must_join import checkg_member_status
from config import app2, BOU_USER, OWNER_ID, channel_source
from pyrogram.types import (InlineKeyboardButton,CallbackQuery,
                            InlineKeyboardMarkup, ReplyKeyboardMarkup, Message)
import pytz
import time
from pyrogram.errors import PeerIdInvalid
from pyrogram.enums import ButtonStyle
from zombie import anon, app, config, db, lang, queue, tg, yt, logger
from zombie.core.userbot import userbot
from pytgcalls import PyTgCalls, exceptions, types
from pytz import timezone

# Marriage storage moved to MongoDB


@app.on_message(filters.command(["صفحه"], "") & filters.group, group=4565448)
async def send_qurane(client, message):
    try:
        match = re.search(r"صفحه?\s+(\d+)", message.text)
        if not match:
            return await message.reply("❌ أرسل الأمر بهذا الشكل:\n/صفحة 110")
        page_num = int(match.group(1))

        if 1 <= page_num <= 604:
            formatted_page = str(page_num).zfill(3)  # تحويل الرقم إلى ثلاث خانات
            image_url = f"https://e-quran.com/pic/p{formatted_page}.jpg"
            await message.reply_photo(
                photo=image_url,
                caption=f"📖 صفحة رقم {page_num} من المصحف الشريف"
            )
        else:
            await message.reply("❌ رقم الصفحة يجب أن يكون بين 1 و 604.")
    except Exception as e:
        await message.reply("❌ حدث خطأ أثناء جلب الصفحة.")

@app.on_message(filters.command(["صفحة"], "") & filters.group, group=45451548)
async def send_quran_page(client, message):
    try:
        match = re.search(r"صفحة?\s+(\d+)", message.text)
        if not match:
            return await message.reply("❌ أرسل الأمر بهذا الشكل:\n/صفحة 110")
        page_num = int(match.group(1))

        if 1 <= page_num <= 604:
            formatted_page = str(page_num).zfill(3)  # تحويل الرقم إلى ثلاث خانات
            image_url = f"https://e-quran.com/pic/p{formatted_page}.jpg"
            await message.reply_photo(
                photo=image_url,
                caption=f"📖 صفحة رقم {page_num} من المصحف الشريف"
            )
        else:
            await message.reply("❌ رقم الصفحة يجب أن يكون بين 1 و 604.")
    except Exception as e:
        await message.reply("❌ حدث خطأ أثناء جلب الصفحة.")
        print(e)



@app.on_message(filters.command(["زوجني", "ز"], "") & filters.group, group=534653435)
async def marriage_offer(client: Client, message: Message):
    proposer = message.from_user
    proposer_id = proposer.id

    if message.reply_to_message and message.reply_to_message.from_user:
        target_user = message.reply_to_message.from_user
    else:
        try:
            members = []
            async for member in client.get_chat_members(message.chat.id, limit=500):
                if not member.user.is_bot and member.user.id != proposer_id:
                    members.append(member.user)
            if not members:
                return await message.reply("**مافيش حد أزوّجك له في الجروب 😅**")
            target_user = random.choice(members)
        except Exception as e:
            return await message.reply("**حدث خطأ أثناء اختيار العريس/العروسة 😅**")
    target_id = target_user.id
    spouse_id = await db.get_marriage(proposer_id)
    if spouse_id:
        spouse_user = await client.get_users(spouse_id)
        return await message.reply(f"**الحقي جوزك بيجوز عليكي {spouse_user.mention} 😅**")
    
    target_spouse_id = await db.get_marriage(target_id)
    if target_spouse_id:
        spouse_user = await client.get_users(target_spouse_id)
        return await message.reply(f"**◍ الشخص الذي اخترته متزوج بالفعل\n◍ من {spouse_user.mention}!**")
    keyboard = InlineKeyboardMarkup([
        [
            buttons.confirm_btn(f"accept_{proposer_id}_{target_id}", text="قبول"),
            buttons.cancel(f"reject_{proposer_id}_{target_id}", text="رفض"),
        ]
    ])

    await message.reply(
        f"**◍ لديك طلب زواج من {proposer.mention}\n◍ هل توافق {target_user.mention}؟**",
        reply_markup=keyboard
    )

@app.on_callback_query(filters.regex(r"^(accept|reject)_(\d+)_(\d+)$"))
async def marriage_response(client: Client, callback_query):
    action, proposer_id, target_id = callback_query.data.split("_")
    proposer_id = int(proposer_id)
    target_id = int(target_id)

    if callback_query.from_user.id != target_id:
        await callback_query.answer("لا يمكنك الرد على هذا الطلب.", show_alert=True)
        return

    if action == "accept":
        await db.set_marriage(proposer_id, target_id)
        await callback_query.answer("تم قبول الزواج!")
        await callback_query.edit_message_text("تم قبول الزواج بنجاح ❤️")
    else:
        await callback_query.answer("تم رفض الزواج.")
        await callback_query.edit_message_text("تم رفض طلب الزواج.")

@app.on_message(filters.command(["طلاق"], "") & filters.group, group=18005655435)
async def divorce(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else "None"
    spouse_id = await db.get_marriage(user_id)
    if not spouse_id:
        return await message.reply("**اتنيل انت سنجل اصلا**")
    await db.divorce(user_id)
    await message.reply("**تم الطلاق بنجاح**")

@app.on_message(filters.command(["زوجتي"], "") & filters.group, group=18005054)
async def show_wife(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else "None"
    spouse_id = await db.get_marriage(user_id)
    if spouse_id:
        spouse = await client.get_users(spouse_id)
        await message.reply(f"**◍ زوجتك القمر هي: {spouse.mention}**")
    else:
        await message.reply("**اتنيل انت سنجل اصلا**")

@app.on_message(filters.command(["زوجي"], "") & filters.group, group=180055764)
async def show_husband(client: Client, message: Message):
    user_id = message.from_user.id if message.from_user else "None"
    spouse_id = await db.get_marriage(user_id)
    if spouse_id:
        spouse = await client.get_users(spouse_id)
        await message.reply(f"زوجك هو: {spouse.mention}")
    else:
        await message.reply("**اتنيلي انتي سنجل اصلا**")

@app.on_message(filters.command(["المتزوجين","المتجوزين","المرتبطين"], "") & filters.group, group=1234567890)
async def list_married(client: Client, message: Message):
    couples = set()
    checked = set()
    for user, spouse in db.marriage.items():
        if user in checked or str(spouse) in checked:
            continue
        couple = tuple(sorted((int(user), int(spouse))))
        couples.add(couple)
        checked.add(user)
        checked.add(str(spouse))
    if not couples:
        return await message.reply("**مقيش حد مجوز كلهم سناجل**")
    text = "قائمة المتزوجين:\n"
    for u1, u2 in couples:
        user1 = await client.get_users(u1)
        user2 = await client.get_users(u2)
        text += f"- {user1.mention} ❤️ {user2.mention}\n"
    await message.reply(text)




#............................................ اكس او ...........................................................................    
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, Message, CallbackQuery

games = {}

def create_board(board, turn=0):
    rows = []
    for i in range(0, 9, 3):
        row = []
        for j in range(3):
            idx = i + j
            symbol = board[idx]
            # تحديد الاستايل بناءً على الرمز
            if symbol == "❌":
                style = ButtonStyle.DANGER
            elif symbol == "🔵":
                style = ButtonStyle.PRIMARY
            else:
                style = ButtonStyle.DEFAULT
            row.append(InlineKeyboardButton(symbol, callback_data=f"xo_{10+idx}", style=style))
        rows.append(row)
    return InlineKeyboardMarkup(rows)

@app.on_message(filters.command(["اكس", "xo", "ox", "اكس او"], ""), group=76468513)
async def start_game(client, message: Message):
    board = ["⬜️"] * 9
    players = [message.from_user.id]
    current_player = 0
    finished = False

    m = await message.reply_text(
        "<b>🎮 تحدي X O</b>\n\n<b>• أرسل الزر أدناه للانضمام ⚔️</b>",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("انضمام للعبة ⚔️", callback_data="join_game", style=ButtonStyle.SUCCESS)]
        ])
    )

    # حفظ اللعبة بمفتاح فريد (شات + رسالة)
    games[f"{message.chat.id}:{m.id}"] = {
        "board": board,
        "players": players,
        "current_player": current_player,
        "finished": finished,
        "last_active": time.time()
    }

@app.on_callback_query(filters.regex("join_game"))
async def join_game(client, call: CallbackQuery):
    game_key = f"{call.message.chat.id}:{call.message.id}"
    game = games.get(game_key)
    if not game or game["finished"]:
        await call.answer("اللعبة غير صالحة", show_alert=True)
        return
    
    # Check for 5-minute timeout
    if time.time() - game.get("last_active", 0) > 300:
        game["finished"] = True
        return await call.answer("⌛️ انتهت مهلة اللعبة (5 دقائق من الخمول)", show_alert=True)

    if call.from_user.id not in game["players"]:
        game["players"].append(call.from_user.id)

    if len(game["players"]) < 2:
        await call.answer("في انتظار لاعب آخر...", show_alert=True)
        return

    game["last_active"] = time.time()
    player1 = await client.get_users(game["players"][0])
    await call.message.edit_text(
        f"<b>🎮 بدأت اللعبة!</b>\n\n"
        f"<b>❌ اللاعب 1: {player1.first_name}</b>\n"
        f"<b>🔵 اللاعب 2: {call.from_user.first_name}</b>\n\n"
        f"<b>دور اللاعب: {player1.first_name} ❌</b>",
        reply_markup=create_board(game["board"], turn=0)
    )

def check_winner(board):
    wins = [(0,1,2), (3,4,5), (6,7,8), (0,3,6), (1,4,7), (2,5,8), (0,4,8), (2,4,6)]
    for i, j, k in wins:
        if board[i] == board[j] == board[k] and board[i] != "⬜️":
            return board[i]
    return None

def is_draw(board):
    return all(cell != "⬜️" for cell in board)

@app.on_callback_query(filters.regex(r"^xo_1[0-8]$"))
async def play_move(client, call: CallbackQuery):
    game_key = f"{call.message.chat.id}:{call.message.id}"
    game = games.get(game_key)
    if not game or game["finished"]:
        await call.answer("اللعبة انتهت ⚡️", show_alert=True)
        return

    # Check for 5-minute timeout
    if time.time() - game.get("last_active", 0) > 300:
        game["finished"] = True
        return await call.answer("⌛️ انتهت مهلة اللعبة (5 دقائق من الخمول)", show_alert=True)

    user_id = call.from_user.id
    if user_id not in game["players"]:
        await call.answer("✋ لست مشاركًا في هذه اللعبة", show_alert=True)
        return

    if user_id != game["players"][game["current_player"]]:
        await call.answer("❌ ليس دورك!", show_alert=True)
        return

    index = int(call.data.split("_")[1]) - 10
    board = game["board"]

    if board[index] != "⬜️":
        await call.answer("❗️هذه الخانة مستخدمة", show_alert=True)
        return

    board[index] = "❌" if game["current_player"] == 0 else "🔵"
    game["current_player"] = 1 - game["current_player"]
    game["last_active"] = time.time()

    winner = check_winner(board)
    if winner:
        winner_id = game["players"][0 if winner == "❌" else 1]
        user = await client.get_users(winner_id)
        await call.message.edit_text(
            f"<b>🎉 مبروك الفوز!</b>\n\n"
            f"<b>الفائز هو: {user.mention} ({winner})</b>",
            reply_markup=create_board(board, turn=game["current_player"])
        )
        game["finished"] = True
        return

    if is_draw(board):
        await call.message.edit_text("<b>🤝 تعادل! اللوحة ممتلئة.</b>", reply_markup=create_board(board, turn=game["current_player"]))
        game["finished"] = True
        return

    next_player_id = game["players"][game["current_player"]]
    user = await client.get_users(next_player_id)
    symbol = "❌" if game["current_player"] == 0 else "🔵"
    
    player1 = await client.get_users(game["players"][0])
    player2 = await client.get_users(game["players"][1])
    
    await call.message.edit_text(
        f"<b>🎮 تحدي X O</b>\n\n"
        f"<b>❌ اللاعب 1: {player1.first_name}</b>\n"
        f"<b>🔵 اللاعب 2: {player2.first_name}</b>\n\n"
        f"<b>دور اللاعب: {user.first_name} {symbol}</b>",
        reply_markup=create_board(board, turn=game["current_player"])
    )
#............................................ اكس او ...........................................................................    
#............................................ حجرة........................................................................... 
game_state = {}

options = ["حجرة", "ورقة", "مقص"]

def get_winner(chat_id):
    player1_choice = game_state[chat_id]["player1"]["choice"]
    player2_choice = game_state[chat_id]["player2"]["choice"]
    player1_name = game_state[chat_id]["player1"]["name"]
    player2_name = game_state[chat_id]["player2"]["name"]
    
    if player1_choice == player2_choice:
        return "تعادل"
    elif (player1_choice == "حجرة" and player2_choice == "مقص") or (player1_choice == "ورقة" and player2_choice == "حجرة") or (player1_choice == "مقص" and player2_choice == "ورقة"):
        game_state[chat_id]["player1"]["score"] += 1
        return f"{player1_name}"
    else:
        game_state[chat_id]["player2"]["score"] += 1
        return f"{player2_name}"

@app.on_message(filters.command(["حجرة"], "")& filters.group, group=589)
async def stahxrt(client, message):
    if message.chat.id not in game_state:
        game_state[message.chat.id] = {
            "player1": {
                "name": message.from_user.first_name,
                "choice": None,
                "score": 0
            },
            "player2": {
                "name": None,
                "choice": None,
                "score": 0
            }
        }
        await message.reply(
            f"{game_state[message.chat.id]['player1']['name']} بدأ لعبة حجرة ورقة مقص.\n\nانتظر اللاعب الثاني...",
            reply_markup=InlineKeyboardMarkup(
                [
                    [InlineKeyboardButton("اضغط للعب", callback_data="join", style=ButtonStyle.SUCCESS)],
                    [InlineKeyboardButton("ᏟᎻᎪΝΝᎬᏞ", url=f"https://t.me/{channel_source}", style=ButtonStyle.PRIMARY)]
                ]
            )
        )
    else:
        await message.reply_text("هناك لعبة جارية بالفعل في هذه الدردشة. انتظر حتى تنتهي.")
        
@app.on_callback_query(filters.regex("join"), group=58957)
async def joinhf(client, callback_query):
    if callback_query.message.chat.id in game_state:
        if callback_query.from_user.first_name != game_state[callback_query.message.chat.id]["player1"]["name"]:
            game_state[callback_query.message.chat.id]["player2"]["name"] = callback_query.from_user.first_name
            await callback_query.message.edit(
                f"{game_state[callback_query.message.chat.id]['player1']['name']} و {game_state[callback_query.message.chat.id]['player2']['name']} يلعبان حجرة ورقة مقص.\n\n👨‍💼 دور اللاعب: {game_state[callback_query.message.chat.id]['player1']['name']}",
                reply_markup=InlineKeyboardMarkup(
                    [
                        [InlineKeyboardButton("حجرة", callback_data="حجرة", style=ButtonStyle.PRIMARY),
                         InlineKeyboardButton("ورقة", callback_data="ورقة", style=ButtonStyle.PRIMARY),
                         InlineKeyboardButton("مقص", callback_data="مقص", style=ButtonStyle.PRIMARY)],[
                         InlineKeyboardButton("ᏟᎻᎪΝΝᎬᏞ", url=f"https://t.me/{channel_source}", style=ButtonStyle.PRIMARY)
                         ]
                    ]
                )
            )
        else:
            await callback_query.answer("انت منضم للعبه بالفعل", show_alert=True)
    else:
        await callback_query.answer("لا توجد لعبة جارية في هذه الدردشة.", show_alert=True)

@app.on_callback_query(filters.regex("^(حجرة|ورقة|مقص)$") & filters.group, group=58965)
async def choovcse(client, callback_query):
    bot_username = client.me.username
    if callback_query.message.chat.id in game_state:
        user_choice = callback_query.data
        user_name = callback_query.from_user.first_name
        if user_name == game_state[callback_query.message.chat.id]["player1"]["name"]:
            game_state[callback_query.message.chat.id]["player1"]["choice"] = user_choice
            await callback_query.message.edit(
                f"👨‍💼 اللاعب الأول: {game_state[callback_query.message.chat.id]['player1']['name']} لقد لعب \n\n👨‍💼 اللاعب الثاني: {game_state[callback_query.message.chat.id]['player2']['name']} اختر الآن...",
                reply_markup=InlineKeyboardMarkup(
                    [
                        [InlineKeyboardButton("حجرة", callback_data="حجرة", style=ButtonStyle.PRIMARY),
                         InlineKeyboardButton("ورقة", callback_data="ورقة", style=ButtonStyle.PRIMARY),
                         InlineKeyboardButton("مقص", callback_data="مقص", style=ButtonStyle.PRIMARY)],
                         [InlineKeyboardButton("ᏟᎻᎪΝΝᎬᏞ", url=f"https://t.me/{channel_source}", style=ButtonStyle.PRIMARY)]
                    ]
                )
            )
        elif user_name == game_state[callback_query.message.chat.id]["player2"]["name"]:
            if game_state[callback_query.message.chat.id]["player1"]["choice"] is None:
                await callback_query.answer("لا يمكنك اللعب حتى يلعب اللاعب الأول.", show_alert=True)
            else:
                game_state[callback_query.message.chat.id]["player2"]["choice"] = user_choice
                winner = get_winner(callback_query.message.chat.id)
                name_player1 = game_state[callback_query.message.chat.id]['player1']['name']
                name_player2 = game_state[callback_query.message.chat.id]['player2']['name']
                choice_player1 = game_state[callback_query.message.chat.id]['player1']['choice']
                choice_player2 = game_state[callback_query.message.chat.id]['player2']['choice']
                player1_score = game_state[callback_query.message.chat.id]['player1']['score']
                player2_score = game_state[callback_query.message.chat.id]['player2']['score']
                await callback_query.message.edit(
                    f"⌯━─━─━─━──━─━─━─━─━─━─━──━⌯\n\n⚠️ الإسم : {name_player1}\n\n❓ الإختيار : {choice_player1}\n\n🛒 النقاط : {player1_score}\n\n⌯━─━─━─━──━─━─━─━─━─━─━──━⌯\n\n⚠️ الإسم : {name_player2}\n\n❓ الإختيار : {choice_player2}\n\n🛒 النقاط : {player2_score}\n\n⌯━─━─━─━──━─━─━─━─━─━─━──━⌯\n\n🕺 اللاعب الفائز هو ⤵️ \n\n{winner}\n\n⌯━─━─━─━──━─━─━─━─━─━─━──━⌯"
                )
                del game_state[callback_query.message.chat.id]
        else:
            await callback_query.answer("أنت لست جزء من هذه اللعبة.", show_alert=True)
    else:
        await callback_query.answer("لا توجد لعبة جارية في هذه الدردشة.", show_alert=True)          
#............................................ حجرة...........................................................................         
#............................................ كونكت 4 ........................................................................... 

c4_games = {}

def create_c4_board(board, turn=0):
    keyboard = []
    for row in board:
        btn_row = []
        for cell in row:
            if cell == "🔵":
                style = ButtonStyle.PRIMARY
            elif cell == "🔴":
                style = ButtonStyle.DANGER
            else:
                style = ButtonStyle.DEFAULT
            btn_row.append(InlineKeyboardButton(cell, callback_data="c4_noop", style=style))
        keyboard.append(btn_row)
    
    # تحديد ستايل أزرار التحكم حسب الدور
    control_style = ButtonStyle.PRIMARY if turn == 0 else ButtonStyle.DANGER
    
    # أرقام الأعمدة للاختيار
    keyboard.append([
        InlineKeyboardButton("1️⃣", callback_data="c4_col_0", style=control_style),
        InlineKeyboardButton("2️⃣", callback_data="c4_col_1", style=control_style),
        InlineKeyboardButton("3️⃣", callback_data="c4_col_2", style=control_style),
        InlineKeyboardButton("4️⃣", callback_data="c4_col_3", style=control_style),
        InlineKeyboardButton("5️⃣", callback_data="c4_col_4", style=control_style),
        InlineKeyboardButton("6️⃣", callback_data="c4_col_5", style=control_style),
        InlineKeyboardButton("7️⃣", callback_data="c4_col_6", style=control_style)
    ])
    return InlineKeyboardMarkup(keyboard)

def check_c4_winner(board):
    # أفقي
    for r in range(6):
        for c in range(4):
            if board[r][c] == board[r][c+1] == board[r][c+2] == board[r][c+3] != "⚪":
                return board[r][c]
    # رأسي
    for r in range(3):
        for c in range(7):
            if board[r][c] == board[r+1][c] == board[r+2][c] == board[r+3][c] != "⚪":
                return board[r][c]
    # قطري (ميل موجب)
    for r in range(3, 6):
        for c in range(4):
            if board[r][c] == board[r-1][c+1] == board[r-2][c+2] == board[r-3][c+3] != "⚪":
                return board[r][c]
    # قطري (ميل سالب)
    for r in range(3):
        for c in range(4):
            if board[r][c] == board[r+1][c+1] == board[r+2][c+2] == board[r+3][c+3] != "⚪":
                return board[r][c]
    return None

def is_c4_draw(board):
    return all(board[0][c] != "⚪" for c in range(7))

@app.on_message(filters.command(["كونيكت", "connect"], ""), group=76468514)
async def start_c4(client: Client, message: Message):
    text = (
        "<b>🎮 تحدي كونكت 4 (أربعة في صف)</b>\n\n"
        f"<b>• اللاعب الأول: {message.from_user.mention}</b>\n"
        "<b>• في انتظار اللاعب الثاني للانضمام...</b>"
    )
    
    m = await message.reply_text(
        text,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("انضمام للعبة ⚔️", callback_data="join_c4", style=ButtonStyle.SUCCESS)]
        ])
    )
    
    # تهيئة اللوحة (6 صفوف × 7 أعمدة)
    board = [["⚪" for _ in range(7)] for _ in range(6)]
    
    c4_games[f"{message.chat.id}:{m.id}"] = {
        "board": board,
        "players": [message.from_user.id],
        "turn": 0, # 0 for player 1, 1 for player 2
        "finished": False
    }

@app.on_callback_query(filters.regex("^join_c4$"))
async def join_c4(client: Client, call: CallbackQuery):
    game_key = f"{call.message.chat.id}:{call.message.id}"
    game = c4_games.get(game_key)
    if not game or game["finished"]:
        return await call.answer("اللعبة غير صالحة أو انتهت.", show_alert=True)
    
    if call.from_user.id in game["players"]:
        return await call.answer("أنت مسجل بالفعل في اللعبة!", show_alert=True)
    
    if len(game["players"]) >= 2:
        return await call.answer("اللعبة مكتملة بالفعل.", show_alert=True)
    
    game["players"].append(call.from_user.id)
    player1 = await client.get_users(game["players"][0])
    
    await call.message.edit_text(
        f"<b>🎮 بدأت اللعبة!</b>\n\n"
        f"<b>🔵 اللاعب 1: {player1.first_name}</b>\n"
        f"<b>🔴 اللاعب 2: {call.from_user.first_name}</b>\n\n"
        f"<b>دور اللاعب: {player1.first_name} 🔵</b>",
        reply_markup=create_c4_board(game["board"], turn=0)
    )
    await call.answer("تم انضمامك! بالتوفيق.")

@app.on_callback_query(filters.regex("^c4_col_(\d)$"))
async def play_c4(client: Client, call: CallbackQuery):
    game_key = f"{call.message.chat.id}:{call.message.id}"
    game = c4_games.get(game_key)
    if not game or game["finished"]:
        return await call.answer("اللعبة انتهت ⚡️", show_alert=True)
    
    user_id = call.from_user.id
    if user_id not in game["players"]:
        return await call.answer("✋ لست مشاركاً في هذه اللعبة", show_alert=True)
    
    if user_id != game["players"][game["turn"]]:
        return await call.answer("❌ ليس دورك الآن!", show_alert=True)
    
    column = int(call.matches[0].group(1))
    board = game["board"]
    
    # إسقاط العملة في أول خانة فاضية من تحت
    placed = False
    symbol = "🔵" if game["turn"] == 0 else "🔴"
    
    for r in range(5, -1, -1):
        if board[r][column] == "⚪":
            board[r][column] = symbol
            placed = True
            break
    
    if not placed:
        return await call.answer("⚠️ العمود ممتلئ! اختر محموراً آخر.", show_alert=True)
    
    # التحقق من الفوز
    winner_symbol = check_c4_winner(board)
    if winner_symbol:
        winner_id = game["players"][0 if winner_symbol == "🔵" else 1]
        winner_user = await client.get_users(winner_id)
        game["finished"] = True
        await call.message.edit_text(
            f"<b>🎉 فوز ساحق!</b>\n\n"
            f"<b>الفائز هو: {winner_user.mention} ({winner_symbol})</b>",
            reply_markup=create_c4_board(board, turn=game["turn"])
        )
        return
    
    # التحقق من التعادل
    if is_c4_draw(board):
        game["finished"] = True
        await call.message.edit_text(
            "<b>🤝 تعادل! اللوحة ممتلئة.</b>",
            reply_markup=create_c4_board(board)
        )
        return
    
    # تغيير الدور
    game["turn"] = 1 - game["turn"]
    next_player_id = game["players"][game["turn"]]
    next_player = await client.get_users(next_player_id)
    next_symbol = "🔵" if game["turn"] == 0 else "🔴"
    
    player1 = await client.get_users(game["players"][0])
    player2 = await client.get_users(game["players"][1])
    
    await call.message.edit_text(
        f"<b>🎮 تحدي كونكت 4</b>\n\n"
        f"<b>🔵 اللاعب 1: {player1.first_name}</b>\n"
        f"<b>🔴 اللاعب 2: {player2.first_name}</b>\n\n"
        f"<b>دور اللاعب: {next_player.first_name} {next_symbol}</b>",
        reply_markup=create_c4_board(board, turn=game["turn"])
    )

@app.on_callback_query(filters.regex("^c4_noop$"))
async def c4_noop(client, call):
    await call.answer()

#............................................ رياضيات ........................................................................... 

math_games = {} # {chat_id: {"answer": int, "time": int}}

@app.on_message(filters.command(["رياضيات", "math"], "") & filters.group, group=76468515)
async def start_math(client: Client, message: Message):
    chat_id = message.chat.id
    
    # منع تكرار الأسئلة في نفس الوقت
    if chat_id in math_games:
        return await message.reply_text("<b>⚠️ هناك سؤال قائم بالفعل! أجب عليه أولاً.</b>")
    
    num1 = randint(1, 50)
    num2 = randint(1, 50)
    ops = ["+", "-", "*"]
    op = random.choice(ops)
    
    if op == "+":
        answer = num1 + num2
    elif op == "-":
        answer = num1 - num2
    else:
        num1 = randint(1, 15) # تصغير الأرقام في الضرب
        num2 = randint(1, 10)
        answer = num1 * num2
        
    math_games[chat_id] = {
        "answer": answer,
        "time": int(time.time())
    }
    
    await message.reply_text(
        f"<b>🧠 تحدي الذكاء السريع!</b>\n\n"
        f"<b>• أوجد ناتج العملية التالية:</b>\n"
        f"<b><pre>{num1} {op} {num2}</pre></b>\n\n"
        f"<b>أول واحد يكتب النتيجة صح هو الفائز! 🏆</b>"
    )

@app.on_message(filters.group & filters.text, group=76468516)
async def check_math_answer(client: Client, message: Message):
    chat_id = message.chat.id
    if chat_id not in math_games:
        return
    
    try:
        user_answer = int(message.text.strip())
    except ValueError:
        return
    
    game = math_games[chat_id]
    if user_answer == game["answer"]:
        taken_time = int(time.time()) - game["time"]
        del math_games[chat_id]
        
        await message.reply_text(
            f"<b>🎉 الفااااائز!</b>\n\n"
            f"<b>• البطل: {message.from_user.mention}</b>\n"
            f"<b>• الإجابة الصحيحة: {user_answer}</b>\n"
            f"<b>• السرعة: {taken_time} ثانية ⚡️</b>"
        )
