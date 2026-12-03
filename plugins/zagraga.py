import asyncio
import re
import random
import aiohttp
from urllib.parse import quote
from pyrogram import filters, Client
from pyrogram.enums import ButtonStyle
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, CallbackQuery
from zombie import app
from zombie.helpers import emojis
from zombie.admin.ask import zom_ask

def generate_local_styles(text):
    zakharef = []
    is_english = bool(re.match(r'^[\x00-\x7F]+$', text))
    
    if is_english:
        # 1. Cursive / Script
        zakharef.append("".join(chr(ord(c) + 119899) if 'A' <= c <= 'Z' else chr(ord(c) + 119893) if 'a' <= c <= 'z' else c for c in text))
        # 2. Double Struck (Outline)
        zakharef.append("".join(chr(ord(c) + 120055) if 'A' <= c <= 'Z' else chr(ord(c) + 120049) if 'a' <= c <= 'z' else c for c in text))
        # 3. Gothic / Fraktur
        zakharef.append("".join(chr(ord(c) + 120107) if 'A' <= c <= 'Z' else chr(ord(c) + 120101) if 'a' <= c <= 'z' else c for c in text))
        # 4. Bold Serif
        zakharef.append("".join(chr(ord(c) + 119743) if 'A' <= c <= 'Z' else chr(ord(c) + 119737) if 'a' <= c <= 'z' else c for c in text))
        # 5. Bold Italic Serif
        zakharef.append("".join(chr(ord(c) + 119847) if 'A' <= c <= 'Z' else chr(ord(c) + 119841) if 'a' <= c <= 'z' else c for c in text))
        # 6. Small Caps
        zakharef.append("".join({'a':'ᴀ','b':'ʙ','c':'ᴄ','d':'ᴅ','e':'ᴇ','f':'ғ','g':'ɢ','h':'ʜ','i':'ɪ','j':'ᴊ','k':'ᴋ','l':'ʟ','m':'ᴍ','n':'ɴ','o':'ᴏ','p':'ᴘ','q':'ǫ','r':'ʀ','s':'s','t':'ᴛ','u':'ᴜ','v':'ᴠ','w':'ᴡ','x':'x','y':'ʏ','z':'ᴢ'}.get(c.lower(), c.lower()) for c in text))
        # 7. Wide / Fullwidth
        zakharef.append("".join(chr(ord(c) + 65248) if ('A' <= c <= 'Z' or 'a' <= c <= 'z') else c for c in text))
        # 8. Typewriter / Monospace
        zakharef.append("".join(chr(ord(c) + 120367) if 'A' <= c <= 'Z' else chr(ord(c) + 120361) if 'a' <= c <= 'z' else c for c in text))
        # 9. Lingo / Thai Style
        zakharef.append("".join({'a':'ค','b':'๒','c':'ς','d':'๔','e':'є','f':'Ŧ','g':'ﻮ','h':'ђ','i':'เ','j':'ן','k':'к','l':'l','m':'๓','n':'ภ','o':'๏','p':'ק','q':'ợ','r':'г','s':'ร','t':'t','u':'ย','v':'ש','w':'ฬ','x':'א','y':'ץ','z':'z'}.get(c.lower(), c) for c in text))
        # 10. Circled
        zakharef.append("".join(chr(ord(c) + 9398) if 'A' <= c <= 'Z' else chr(ord(c) + 9372) if 'a' <= c <= 'z' else c for c in text))
        # 11. Squared 
        zakharef.append("".join(chr(ord(c) + 127247) if 'A' <= c <= 'Z' else chr(ord(c) + 127183) if 'a' <= c <= 'z' else c for c in text))
        # 12. Upside Down
        zakharef.append("".join({'a':'ɐ','b':'q','c':'ɔ','d':'p','e':'ǝ','f':'ɟ','g':'ƃ','h':'ɥ','i':'ᴉ','j':'ɾ','k':'ʞ','l':'l','m':'ɯ','n':'u','o':'o','p':'d','q':'b','r':'ɹ','s':'s','t':'ʇ','u':'n','v':'ʌ','w':'ʍ','x':'x','y':'ʎ','z':'z'}.get(c.lower(), c) for c in text))
        # 13. Italic Serif (جديد)
        zakharef.append("".join(chr(ord(c) + 119795) if 'A' <= c <= 'Z' else chr(ord(c) + 119789) if 'a' <= c <= 'z' else c for c in text))
        # 14. Sans-Serif Normal (جديد)
        zakharef.append("".join(chr(ord(c) + 120159) if 'A' <= c <= 'Z' else chr(ord(c) + 120153) if 'a' <= c <= 'z' else c for c in text))
        # 15. التشطيب بالشرطة (Slash) (جديد)
        zakharef.append("".join(c + "̷" for c in text))
        # 16. تأثير الشرارة / النجوم (جديد)
        zakharef.append("".join(c + "҉" for c in text))
        
    else:
        # 1. خط التمديد الشائع
        zakharef.append("ـ".join(list(text)))
        # 2. الألف الخنجرية على التمديد المائل
        zakharef.append("".join((c + "ـٰ" if c not in [" ", "ا", "أ", "إ", "د", "ذ", "ر", "ز", "و", "ؤ"] else c + "ٰ") for c in text))
        # 3. خط الرقعة الكلاسيكي (استبدال الياء والكاف الخ)
        zakharef.append("".join({"ا": "ٱ", "ك": "ڪ", "ي": "ے", "ت": "ٺ", "ح": "حـ", "ع": "؏", "ب": "بـ", "س": "سـ", "م": "مـ", "ن": "نـ", "ق": "ڨ", "ف": "ڤ"}.get(c, c) for c in text))
        # 4. الهاء الأردية المميزة "ہ"
        zakharef.append("ہ".join(list(text)).replace("ہ ہ", " "))
        # 5. التشكيل المتعرج بالكسرة المقلوبة
        zakharef.append("".join((c + "ـَِ" if c not in [" ", "ا", "د", "ذ", "ر", "ز", "و"] else c) for c in text))
        # 6. القوس المقلوب "̯͡" الشائع جداً في التليجرام
        zakharef.append("".join((c + "̯͡" if c != " " else c) for c in text))
        # 7. القلب المتصل "♥̨̥̬̩"
        zakharef.append("♥̨̥̬̩".join(list(text)).replace("♥̨̥̬̩ ♥̨̥̬̩", " "))
        # 8. المد الطويل جداً مع السكون "ـْـْْـْ" 
        zakharef.append("ـْـْْـْ".join(list(text)).replace("ـْـْْـْ ـْـْْـْ", " "))
        # 9. التشكيلة القرآنية
        zakharef.append("".join({"ا": "آ", "ك": "ک", "ي": "ی", "س": "ش", "ص": "ض", "ط": "ظ", "د": "ڈ", "ر": "ڑ", "ه": "ھ"}.get(c, c) for c in text))
        # 10. خط مائل بسيط
        zakharef.append("".join({"ا":"إ","ب":"ٻ","ت":"ٹ","ث":"ٽ","ج":"چ","ح":"ځ","خ":"څ","د":"ډ","ذ":"ڈ","ر":"ڑ","ز":"ژ","س":"ڛ","ش":"ۺ","ص":"ڝ","ض":"ڞ","ط":"ڟ","ظ":"ڠ","ع":"؏","غ":"ۼ","ف":"ڢ","ق":"ڦ","ك":"ڪ","ل":"ڵ","م":"۾","ن":"ڼ","ه":"ھ","و":"ۏ","ي":"ێ"}.get(c, c) for c in text))
        # 11. تشكيل الحروف المفرغة
        zakharef.append(text.replace(" ", " ✯ ").replace("ا", "آ").replace("ي", "ى").replace("م", "مہ"))
        # 12. تشكيل الموجة
        zakharef.append("〰".join(list(text)).replace("〰 〰", " "))
        # 13. علامة الميم الصغيرة السفلية "ۘ" (جديد)
        zakharef.append("".join(c + "ۘ" for c in text).replace("ۘ ۘ", " "))
        # 14. علامة القاف الصغيرة العلوية "ۗ" (جديد)
        zakharef.append("".join(c + "ۗ" for c in text).replace("ۗ ۗ", " "))
        # 15. التشطيب بالشرطة الخفيفة (جديد)
        zakharef.append("".join(c + "̷" for c in text).replace("̷ ̷", " "))
        # 16. تأثير الشررار والتشويش المضيء (جديد)
        zakharef.append("".join(c + "҉" for c in text).replace("҉ ҉", " "))

    # إزالة الكلمة الأصلية لو انضافت بالخطأ + إزالة أي تكرار
    return [z for z in list(dict.fromkeys(zakharef)) if z != text]

async def get_zakhrafa_from_api(text: str, is_english: bool):
    styles = []
    url = f"https://dev-znnhi.pantheonsite.io/Z/{'A' if is_english else 'y'}.php?name={quote(text)}"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=5) as response:
                if response.status == 200:
                    data = await response.json(content_type=None)
                    if isinstance(data, dict):
                        styles = list(data.values())
                    elif isinstance(data, list):
                        styles = data
    except Exception:
        pass
    return styles

import uuid
from pyrogram.types import CallbackQuery

ZAKHAREF_CACHE = {}

@app.on_message(filters.command(["زخرف", "زخرفه", "زخرفة"], ""), group=58785687)
async def start_zakhrafa(client: Client, message: Message):
    ask = await zom_ask(client, message, f"<b>ارسل الكلمه المراد زخرفتها {emojis.sparkle()}:</b>")
    if not ask or not ask.text:
        return
        
    await message.reply_text(f"<b>جاري الاتصال بقاعدة الزخارف {emojis.sparkle()}...</b>")
    
    text = ask.text.strip()
    is_english = bool(re.match(r'^[\x00-\x7F]+$', text))
    
    # محاولة جلب زخارف من الموقع + دمجها مع الزخارف المحلية
    api_styles = await get_zakhrafa_from_api(text, is_english)
    local_styles = generate_local_styles(text)
    
    final_styles = []
    for s in api_styles + local_styles:
        # تأكد من صحة الزخرفة وعدم تكرارها
        if s and isinstance(s, str) and s not in final_styles:
            final_styles.append(s)
            
    # عرض أول 32 زخرفة فقط كحد أقصى لعدم تشويه الواجهة
    final_styles = final_styles[:32]
    
    # حفظ الزخارف في ذاكرة مؤقتة لربطها بالازرار لتفادي مساحة callback_data
    uid = str(uuid.uuid4())[:8]
    ZAKHAREF_CACHE[uid] = final_styles
    
    buttons = []
    row = []
    for i, style in enumerate(final_styles):
        row.append(InlineKeyboardButton(style[:25] + ("..." if len(style) > 25 else ""), callback_data=f"zakh_{uid}_{i}", style=ButtonStyle.PRIMARY))
        if len(row) == 2:
            buttons.append(row)
            row = []
            
    if row:
        buttons.append(row)
        
    markup = InlineKeyboardMarkup(buttons)
    
    # حذف رسالة "جاري الاتصال..."
    try: await message.reply_to_message.delete()
    except: pass
    
    await message.reply_text(f"<b>قم بالضغط علي الزخرفه التي تريدها {emojis.sparkle()}:</b>", reply_markup=markup)


@app.on_callback_query(filters.regex(r"^zakh_([^_]+)_(\d+)$"))
async def zakhrafa_callback(client: Client, callback_query: CallbackQuery):
    uid = callback_query.matches[0].group(1)
    index = int(callback_query.matches[0].group(2))
    
    styles = ZAKHAREF_CACHE.get(uid)
    if not styles or index >= len(styles):
        return await callback_query.answer("⚠️ انتهت صلاحية هذه الزخرفة، يرجى طلب زخرفة جديدة.", show_alert=True)
        
    selected_style = styles[index]
    
    try:
        # حذف رسالة الأزرار
        await callback_query.message.delete()
    except Exception:
        pass
        
    # إرسال الكلمة بالزخرفة وجعلها قابلة للنسخ المباشر
    await client.send_message(
        callback_query.message.chat.id,
        f"<b>⎋ تم اختيار الزخرفة بنجاح 🤍\n⎋ اضغط على الزخرفة لنسخها:</b>\n\n<code>{selected_style}</code>"
    )
    
    # تفريغ الذاكرة
    if uid in ZAKHAREF_CACHE:
        del ZAKHAREF_CACHE[uid]

