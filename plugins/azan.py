import asyncio
import os
import re
from pathlib import Path
from datetime import datetime
import pytz
import aiohttp
from pyrogram import filters, Client
from pyrogram.enums import ButtonStyle
from pyrogram.types import (
    InlineKeyboardButton,
    CallbackQuery,
    InlineKeyboardMarkup,
    Message,
)
from pyrogram.errors import PeerIdInvalid
from pytgcalls.types import GroupCallConfig

from zombie import app, config, db, logger
from zombie.helpers import emojis
from zombie.core.mongo import mongo
from zombie.core.userbot import userbot

__all__ = [
    "azan_loop",
    "update_prayer_times_daily_list",
    "fetch_prayer_times",
    "prayer_list",
    "_prayer_times",
]

# ==================== الإعدادات والثوابت ====================
LAT = 30.0444
LNG = 31.2357
API_KEY = "umh_3ce1e086c71b393c158e1cc2ccf8f1e3beca855d"
CAIRO_TZ = pytz.timezone("Africa/Cairo")


def get_cairo_now():
    return datetime.now(CAIRO_TZ)


API_URL = (
    f"https://ummahapi.com/api/prayer-times"
    f"?lat={LAT}&lng={LNG}&method=Egyptian&apikey={API_KEY}"
)
FALLBACK_API_URL = f"https://api.aladhan.com/v1/timings?latitude={LAT}&longitude={LNG}&method=5"

# ==================== بيانات المناطق والدول ====================
CITY_DATA = {
    "Africa/Cairo": {
        "lat": 30.0444,
        "lng": 31.2357,
        "method": "Egyptian",
        "label": "القاهرة",
        "country": "مصر",
        "flag": "🇪🇬",
    },
    "Asia/Riyadh": {
        "lat": 21.4225,
        "lng": 39.8262,
        "method": "UmmAlQura",
        "label": "مكة المكرمة",
        "country": "السعودية",
        "flag": "🕋",
    },
    "Asia/Baghdad": {
        "lat": 33.3152,
        "lng": 44.3661,
        "method": "MWL",
        "label": "بغداد",
        "country": "العراق",
        "flag": "🇮🇶",
    },
    "Africa/Khartoum": {
        "lat": 15.5007,
        "lng": 32.5599,
        "method": "Egyptian",
        "label": "الخرطوم",
        "country": "السودان",
        "flag": "🇸🇩",
    },
    "Asia/Jerusalem": {
        "lat": 31.7683,
        "lng": 35.2137,
        "method": "Egyptian",
        "label": "القدس الشريف",
        "country": "فلسطين",
        "flag": "🇵🇸",
    },
    "Asia/Dubai": {
        "lat": 25.2048,
        "lng": 55.2708,
        "method": "UmmAlQura",
        "label": "دبي",
        "country": "الإمارات",
        "flag": "🇦🇪",
    },
    "Asia/Damascus": {
        "lat": 33.5138,
        "lng": 36.2765,
        "method": "MWL",
        "label": "دمشق",
        "country": "سوريا",
        "flag": "🇸🇾",
    },
    "Asia/Amman": {
        "lat": 31.9454,
        "lng": 35.9284,
        "method": "MWL",
        "label": "عمّان",
        "country": "الأردن",
        "flag": "🇯🇴",
    },
    "Asia/Kuwait": {
        "lat": 29.3759,
        "lng": 47.9774,
        "method": "UmmAlQura",
        "label": "الكويت",
        "country": "الكويت",
        "flag": "🇰🇼",
    },
    "Africa/Tripoli": {
        "lat": 32.8872,
        "lng": 13.1913,
        "method": "Egyptian",
        "label": "طرابلس",
        "country": "ليبيا",
        "flag": "🇱🇾",
    },
    "Africa/Algiers": {
        "lat": 36.7538,
        "lng": 3.0588,
        "method": "Egyptian",
        "label": "الجزائر",
        "country": "الجزائر",
        "flag": "🇩🇿",
    },
    "Africa/Casablanca": {
        "lat": 33.5731,
        "lng": -7.5898,
        "method": "MWL",
        "label": "الدار البيضاء",
        "country": "المغرب",
        "flag": "🇲🇦",
    },
    "Africa/Tunis": {
        "lat": 36.8065,
        "lng": 10.1815,
        "method": "Egyptian",
        "label": "تونس",
        "country": "تونس",
        "flag": "🇹🇳",
    },
    "Asia/Aden": {
        "lat": 12.7855,
        "lng": 45.0187,
        "method": "UmmAlQura",
        "label": "صنعاء / عدن",
        "country": "اليمن",
        "flag": "🇾🇪",
    },
}

prayer_list = []
_played_today = set()

# مسار ملف الصوت
LOCAL_AUDIO_DIR = Path(__file__).resolve().parent.parent.parent.parent / "audio"


def get_audio_file(filename: str) -> str:
    local_f = LOCAL_AUDIO_DIR / filename
    if local_f.exists():
        return str(local_f)
    return f"/root/sanad/audio/{filename}"


def get_tz_now(tz_key: str):
    try:
        return datetime.now(pytz.timezone(tz_key))
    except Exception:
        return get_cairo_now()


def get_cities_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🇪🇬 القاهرة", callback_data="azan:Africa/Cairo", style=ButtonStyle.PRIMARY),
            InlineKeyboardButton("مكة المكرمة 🕋", callback_data="azan:Asia/Riyadh", style=ButtonStyle.PRIMARY),
        ],
        [
            InlineKeyboardButton("🇮🇶 بغداد", callback_data="azan:Asia/Baghdad", style=ButtonStyle.PRIMARY),
            InlineKeyboardButton("🇸🇩 الخرطوم", callback_data="azan:Africa/Khartoum", style=ButtonStyle.PRIMARY),
        ],
        [
            InlineKeyboardButton("🇵🇸 القدس", callback_data="azan:Asia/Jerusalem", style=ButtonStyle.PRIMARY),
            InlineKeyboardButton("🇦🇪 دبي", callback_data="azan:Asia/Dubai", style=ButtonStyle.PRIMARY),
        ],
        [
            InlineKeyboardButton("🇸🇾 دمشق", callback_data="azan:Asia/Damascus", style=ButtonStyle.PRIMARY),
            InlineKeyboardButton("🇯🇴 عمّان", callback_data="azan:Asia/Amman", style=ButtonStyle.PRIMARY),
        ],
        [
            InlineKeyboardButton("🇰🇼 الكويت", callback_data="azan:Asia/Kuwait", style=ButtonStyle.PRIMARY),
            InlineKeyboardButton("🇱🇾 طرابلس", callback_data="azan:Africa/Tripoli", style=ButtonStyle.PRIMARY),
        ],
        [
            InlineKeyboardButton("🇩🇿 الجزائر", callback_data="azan:Africa/Algiers", style=ButtonStyle.PRIMARY),
            InlineKeyboardButton("🇲🇦 المغرب", callback_data="azan:Africa/Casablanca", style=ButtonStyle.PRIMARY),
        ],
        [
            InlineKeyboardButton("🇹🇳 تونس", callback_data="azan:Africa/Tunis", style=ButtonStyle.PRIMARY),
            InlineKeyboardButton("🇾🇪 اليمن", callback_data="azan:Asia/Aden", style=ButtonStyle.PRIMARY),
        ],
    ])


_prayer_times = {}
_prayer_full_data = {}


# ==================== جلب مواقيت الصلاة (UmmahAPI + AlAdhan Fallback) ====================
async def fetch_city_prayer_times(tz_key_or_session, data_or_tz_key=None, maybe_data=None):
    global _prayer_times, _prayer_full_data

    if isinstance(tz_key_or_session, aiohttp.ClientSession):
        session = tz_key_or_session
        tz_key = data_or_tz_key
        data = maybe_data or CITY_DATA.get(tz_key, CITY_DATA["Africa/Cairo"])
        should_close_session = False
    else:
        session = None
        tz_key = tz_key_or_session
        data = data_or_tz_key or CITY_DATA.get(tz_key, CITY_DATA["Africa/Cairo"])
        should_close_session = True

    lat = data.get("lat", LAT)
    lng = data.get("lng", LNG)
    method = data.get("method", "Egyptian")

    headers = {
        "X-API-Key": API_KEY,
        "User-Agent": "Mozilla/5.0",
    }

    u_url = f"https://ummahapi.com/api/prayer-times?lat={lat}&lng={lng}&method={method}&apikey={API_KEY}"
    f_url = f"https://api.aladhan.com/v1/timings?latitude={lat}&longitude={lng}&method=5"

    sources = [
        (u_url, "UmmahAPI", headers),
        (f_url, "AlAdhan", {}),
    ]

    for url, source_name, req_headers in sources:
        try:
            current_session = session if session and not session.closed else aiohttp.ClientSession()
            close_current = (current_session != session)

            try:
                async with current_session.get(
                    url,
                    headers=req_headers,
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as resp:
                    if resp.status != 200:
                        continue

                    res_json = await resp.json(content_type=None)

                    # 1. تنسيق UmmahAPI
                    if res_json.get("success") and "data" in res_json:
                        p_data = res_json["data"]
                        timings = p_data.get("prayer_times") or p_data

                        def parse_t(key):
                            t = (
                                timings.get(key)
                                or timings.get(key.lower())
                                or timings.get(key.capitalize())
                                or timings.get(key.upper())
                            )
                            if t and isinstance(t, str):
                                parts = t.strip().split()[0].split(":")
                                if len(parts) >= 2:
                                    return f"{int(parts[0]):02d}:{int(parts[1]):02d}"
                            return t

                        fajr = parse_t("fajr")
                        dhuhr = parse_t("dhuhr")
                        asr = parse_t("asr")
                        maghrib = parse_t("maghrib")
                        isha = parse_t("isha")

                        if fajr and dhuhr and asr and maghrib and isha:
                            parsed_times = {
                                "Fajr": fajr,
                                "Dhuhr": dhuhr,
                                "Asr": asr,
                                "Maghrib": maghrib,
                                "Isha": isha,
                            }
                            if tz_key == "Africa/Cairo":
                                _prayer_times = parsed_times
                                _prayer_full_data = p_data

                            tz_now = get_tz_now(tz_key)
                            today_str = tz_now.strftime("%Y-%m-%d")
                            logger.info(f"تم تحديث مواقيت الصلاة بنجاح ({data['label']} - {source_name}): {parsed_times}")
                            return {
                                "timezone": tz_key,
                                "label": data["label"],
                                "date": today_str,
                                "timings": parsed_times,
                            }

                    # 2. تنسيق AlAdhan
                    elif res_json.get("code") == 200 and "data" in res_json:
                        p_data = res_json["data"]
                        timings = p_data.get("timings", {})

                        def parse_aladhan(key):
                            t = timings.get(key)
                            if t and isinstance(t, str):
                                parts = t.strip().split()[0].split(":")
                                if len(parts) >= 2:
                                    return f"{int(parts[0]):02d}:{int(parts[1]):02d}"
                            return t

                        parsed_times = {
                            "Fajr": parse_aladhan("Fajr"),
                            "Dhuhr": parse_aladhan("Dhuhr"),
                            "Asr": parse_aladhan("Asr"),
                            "Maghrib": parse_aladhan("Maghrib"),
                            "Isha": parse_aladhan("Isha"),
                        }
                        if tz_key == "Africa/Cairo":
                            _prayer_times = parsed_times
                            _prayer_full_data = p_data

                        tz_now = get_tz_now(tz_key)
                        today_str = tz_now.strftime("%Y-%m-%d")
                        logger.info(f"تم تحديث مواقيت الصلاة بنجاح ({data['label']} - {source_name}): {parsed_times}")
                        return {
                            "timezone": tz_key,
                            "label": data["label"],
                            "date": today_str,
                            "timings": parsed_times,
                        }
            finally:
                if close_current:
                    await current_session.close()

        except Exception as e:
            logger.warning(f"فشل جلب المواقيت لمنطقة {data.get('label', tz_key)} من {source_name}: {e}")
            continue

    return None


async def fetch_prayer_times():
    """دالة توافقية لجلب مواقيت القاهرة مباشرة"""
    global _prayer_times, _prayer_full_data
    res = await fetch_city_prayer_times("Africa/Cairo", CITY_DATA["Africa/Cairo"])
    if res and res.get("timings"):
        return True
    return False


# ==================== التحديث الدوري لمواقيت الصلاة ====================
async def update_prayer_times_daily_list():
    """تحديث دوري لمواقيت الصلاة لجميع الدول والمناطق"""
    global prayer_list
    while True:
        try:
            async with aiohttp.ClientSession() as session:
                new_items = []
                for tz_key, cdata in CITY_DATA.items():
                    res = await fetch_city_prayer_times(session, tz_key, cdata)
                    if res:
                        new_items.append(res)
                    await asyncio.sleep(0.5)

                if new_items:
                    dict_map = {x["timezone"]: x for x in prayer_list}
                    for item in new_items:
                        dict_map[item["timezone"]] = item
                    prayer_list = list(dict_map.values())
                    logger.info(f"تم تحديث مواقيت الصلاة لـ {len(new_items)} منطقة بنجاح.")
        except Exception as e:
            logger.error(f"⚠️ خطأ في حلقة update_prayer_times_daily_list: {e}")

        await asyncio.sleep(6 * 3600)


# ==================== فحص الصلاة الحالية ====================
def get_current_prayer_from_list(timezone_key: str):
    try:
        tz_now = get_tz_now(timezone_key)
        now_time = tz_now.strftime("%H:%M")

        entry = next((x for x in prayer_list if x["timezone"] == timezone_key), None)
        if not entry:
            return None

        timings = entry.get("timings", {})
        prayers = {
            "Fajr": "الفجر",
            "Dhuhr": "الظهر",
            "Asr": "العصر",
            "Maghrib": "المغرب",
            "Isha": "العشاء",
        }
        for key, name in prayers.items():
            if now_time == timings.get(key):
                return name
    except Exception as e:
        logger.error(f"⚠️ خطأ أثناء فحص الصلاة لمنطقة {timezone_key}: {e}")
    return None


# ==================== تشغيل الأذان الصوتي في الكول ====================
async def play_azan(chat_id: int | str):
    azan_audio_path = get_audio_file("azan.mp3")
    try:
        ub = await mongo.get_assistant(chat_id)
        await ub.play(
            chat_id=chat_id,
            stream=azan_audio_path,
            config=GroupCallConfig(auto_start=False),
        )
    except Exception as e:
        logger.error(f"⚠️ Play Azan Error for {chat_id}: {e}")


async def stop_azan_for_chat(chat_id: int | str):
    try:
        ub = await mongo.get_assistant(chat_id)
        await ub.leave_call(chat_id, close=False)
    except Exception:
        pass


async def _handle_single_chat_azan(app_instance, chat_id, prayer, city_label):
    try:
        await app_instance.send_message(
            chat_id,
            f"<b><blockquote>🕌 حان الآن موعد أذان {prayer}\n🕊️ بتوقيت {city_label}</b></blockquote>"
        )
        await stop_azan_for_chat(chat_id)
        await play_azan(chat_id)
    except Exception as e:
        logger.error(f"⚠️ فشل إرسال الأذان للجروب {chat_id}: {e}")


# ==================== لوب تشغيل الأذان المستمر ====================
async def azan_loop(app):
    """لوب فحص مواعيد الأذان وتشغيله للجروبات المفعلة"""
    asyncio.create_task(sync_premium_task())
    while True:
        try:
            now_cairo = get_cairo_now()
            if now_cairo.hour == 0 and now_cairo.minute == 0:
                _played_today.clear()

            settings_items = list(db.azan_settings.items())
            for chat_id, data in settings_items:
                tz_key = data.get("timezone", "Africa/Cairo")
                prayer = get_current_prayer_from_list(tz_key)
                if prayer:
                    tz_now = get_tz_now(tz_key)
                    date_str = tz_now.strftime("%Y-%m-%d")
                    record_key = f"{chat_id}:{prayer}:{date_str}"
                    if record_key in _played_today:
                        continue
                    _played_today.add(record_key)

                    city_label = next(
                        (x["label"] for x in prayer_list if x["timezone"] == tz_key),
                        CITY_DATA.get(tz_key, {}).get("label", "القاهرة")
                    )

                    asyncio.create_task(_handle_single_chat_azan(app, chat_id, prayer, city_label))
        except Exception as e:
            logger.error(f"⚠️ خطأ في حلقة azan_loop: {e}")

        await asyncio.sleep(30)


# ==================== مزامنة الحساب المميز ====================
async def sync_premium_task():
    while True:
        try:
            await sync_premium_status()
        except Exception as e:
            logger.error(f"Error in sync_premium_task: {e}")
        await asyncio.sleep(86400)


async def sync_premium_status():
    try:
        if hasattr(userbot, "one"):
            target = config.OWNER_USER or config.OWNER_ID
            try:
                user_info = await userbot.one.get_users(target)
                is_premium = getattr(user_info, "is_premium", False)
                await db.set_premium_cache(is_premium)
                logger.info(f"Owner premium status synced: {is_premium}")
            except PeerIdInvalid:
                logger.warning(f"Failed to resolve owner {target}.")
    except Exception as e:
        logger.error(f"Failed to sync premium status: {e}")


# ==================== أوامر تفعيل وتعطيل وعرض الأذان ====================
@app.on_message(filters.text & ~filters.private, group=20)
async def handle_azan_command(client, msg):
    chat_id = msg.chat.id
    text = (msg.text or "").strip()

    if text == "تفعيل الاذان":
        if db.azan_settings.get_data(chat_id):
            await msg.reply_text(
                f"<b><blockquote>تم تفعيل الأذان مسبقاً لهذا الجروب {emojis.check()}</b></blockquote>"
            )
            return
        await msg.reply_text("<b><blockquote>اختر المنطقة الزمنية للجروب:</b></blockquote>", reply_markup=get_cities_keyboard())

    elif text == "تعطيل الاذان":
        if db.azan_settings.get_data(chat_id):
            await db.azan_settings.delete(chat_id)
            await msg.reply_text("<b><blockquote>تم تعطيل الأذان بنجاح</b></blockquote>")
        else:
            await msg.reply_text("<b><blockquote>الأذان معطل بالفعل</b></blockquote>")

    elif text in ["الاذان", "الآذان", "اذان", "مواعيد الاذان", "مواقيت الصلاة", "/azan", "/الاذان"]:
        azan_data = db.azan_settings.get_data(chat_id)
        if azan_data and isinstance(azan_data, dict) and azan_data.get("timezone"):
            timezone_key = azan_data["timezone"]
            is_enabled = True
        else:
            timezone_key = "Africa/Cairo"
            is_enabled = False

        city_meta = CITY_DATA.get(timezone_key, CITY_DATA["Africa/Cairo"])
        city_label = city_meta.get("label", "القاهرة")
        country = city_meta.get("country", "")
        flag = city_meta.get("flag", "🕌")

        entry = next((x for x in prayer_list if x["timezone"] == timezone_key), None)
        timings = entry.get("timings") if entry else None

        if not timings:
            try:
                fetched = await fetch_city_prayer_times(timezone_key, city_meta)
                if fetched and fetched.get("timings"):
                    timings = fetched["timings"]
                    prayer_list.append(fetched)
            except Exception as e:
                logger.error(f"Error fetching prayer times for command: {e}")

        if not timings:
            return await msg.reply_text(
                "<b><blockquote>⚠️ تعذر جلب مواقيت الصلاة حالياً، يرجى المحاولة بعد قليل.</b></blockquote>"
            )

        def to_12h(time_str):
            if not time_str:
                return "--:--"
            try:
                t = datetime.strptime(time_str, "%H:%M")
                period = "ص" if t.hour < 12 else "م"
                hour = t.strftime("%I:%M").lstrip("0")
                return f"{hour} {period}"
            except Exception:
                return time_str

        fajr = to_12h(timings.get("Fajr"))
        dhuhr = to_12h(timings.get("Dhuhr"))
        asr = to_12h(timings.get("Asr"))
        maghrib = to_12h(timings.get("Maghrib"))
        isha = to_12h(timings.get("Isha"))

        tz_now = get_tz_now(timezone_key)
        today_date = tz_now.strftime("%Y/%m/%d")
        current_clock = tz_now.strftime("%I:%M").lstrip("0") + (" ص" if tz_now.hour < 12 else " م")

        status_line = f"مفعل بالجروب {emojis.check()}" if is_enabled else "غير مفعل (التوقيت الافتراضي)"

        response_text = (
            f"<b><blockquote>🕌 مواقيت الصلاة اليوم ({today_date})</b></blockquote>\n"
            f"<b><blockquote>📍 المنطقة: {city_label} ({country}) {flag}</b></blockquote>\n"
            f"<b><blockquote>⏱️ الوقت الحالي: {current_clock}</b></blockquote>\n"
            f"<b><blockquote>"
            f"🌅 الفجـر ⇇ {fajr}\n"
            f"☀️ الظهـر ⇇ {dhuhr}\n"
            f"🌤 العصـر ⇇ {asr}\n"
            f"🌅 المغـرب ⇇ {maghrib}\n"
            f"🌙 العشـاء ⇇ {isha}"
            f"</blockquote></b>\n"
            f"<b><blockquote>📢 حالة تنبيه الأذان: {status_line}</b></blockquote>"
        )

        reply_markup = None
        if not is_enabled:
            reply_markup = InlineKeyboardMarkup([
                [InlineKeyboardButton("تفعيل الأذان واختيار دولتك 🌍", callback_data="azan:open_select")]
            ])

        await msg.reply_text(response_text, reply_markup=reply_markup)


# ==================== كول باك اختيار المنطقة ====================
@app.on_callback_query(filters.regex("^azan:"))
async def set_azan_timezone(client, callback):
    chat_id = callback.message.chat.id
    target = callback.data.split(":", 1)[1]

    if target == "open_select":
        return await callback.message.edit_text(
            "<b><blockquote>اختر المنطقة الزمنية للجروب:</b></blockquote>",
            reply_markup=get_cities_keyboard()
        )

    timezone_key = target
    if timezone_key not in CITY_DATA:
        timezone_key = "Africa/Cairo"

    await db.azan_settings.set(chat_id, {
        "enabled": True,
        "timezone": timezone_key
    })

    city_label = CITY_DATA[timezone_key]["label"]
    country = CITY_DATA[timezone_key].get("country", "")
    await callback.message.edit_text(
        f"<b><blockquote>{emojis.check()} تم تفعيل الأذان بنجاح\n📍 المنطقة المختارة: {city_label} ({country})</b></blockquote>"
    )


# ==================== أوامر الكول ====================
@app.on_message(filters.command(["قفل الكول", "اقفل الكول"], "") & filters.group, group=640012)
async def stop_chat_call(client, message):
    user_id = message.from_user.id if message.from_user else None
    if not user_id:
        return
    from zombie.plugins.must_join import checkg_member_status
    if not await checkg_member_status(user_id, message):
        return False
    from zombie.core.permissions import is_admin_or_higher
    if not await is_admin_or_higher(message.chat.id, user_id):
        return await message.reply("<b><blockquote>تحتاج إلى رتبة أدمن أو مالك على الأقل لإستخدام الأمر\n√</b></blockquote>")

    try:
        chat_id = message.chat.id
        azan_audio_path = get_audio_file("me.mp3")
        ub = await mongo.get_assistant(chat_id)
        await ub.play(
            chat_id=chat_id,
            stream=azan_audio_path,
            config=GroupCallConfig(auto_start=False),
        )
        await ub.leave_call(chat_id, close=True)
        await message.reply("<b><blockquote>تم قفل الكول بنجاح.</b></blockquote>")
    except Exception:
        pass


@app.on_message(filters.command(["فتح الكول", "افتح الكول"], "") & filters.group, group=6400012)
async def start_chat_call(client, message):
    user_id = message.from_user.id if message.from_user else None
    if not user_id:
        return
    from zombie.plugins.must_join import checkg_member_status
    if not await checkg_member_status(user_id, message):
        return False
    from zombie.core.permissions import is_admin_or_higher
    if not await is_admin_or_higher(message.chat.id, user_id):
        return await message.reply("<b><blockquote>تحتاج إلى رتبة أدمن أو مالك على الأقل لإستخدام الأمر\n√</b></blockquote>")

    try:
        chat_id = message.chat.id
        ub = await mongo.get_assistant(chat_id)
        azan_audio_path = get_audio_file("me.mp3")
        await ub.play(
            chat_id=chat_id,
            stream=azan_audio_path,
            config=GroupCallConfig(auto_start=True),
        )
        await ub.leave_call(chat_id, close=False)
        await message.reply("<b><blockquote>تم فتح الكول بنجاح.</b></blockquote>")
    except Exception:
        pass
