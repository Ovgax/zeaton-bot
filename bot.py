"""
Zelaton Telegram Bot
---------------------
یه ربات تلگرام که فقط برای یک آیدی عددی (مالک) کار می‌کنه:

1) هر فایل موسیقی (audio) که مالک برای ربات بفرسته (با کپشن یا بدون کپشن):
   - نام خواننده (performer) روی "zelaton" ست میشه
   - اگه آیدی/یوزرنیم/لینک تلگرام داخل کپشن باشه حذف میشه
   - یه دکمه شیشه‌ای (inline button) با متن "Join us ⚠️" و لینک https://t.me/zelaton
     زیر فایل اضافه میشه

2) هر متن ساده (بدون عکس، بدون موزیک) که مالک بفرسته:
   - زیر متن خودش، یه بلوک نقل‌قول (quote) اضافه میشه که کلمه‌ی Zelaton
     رو به صورت لینک به https://t.me/zelaton نشون میده

3) عکس‌ها دست نمی‌خورن و هیچ عکس‌العملی نشون داده نمیشه.

فقط کاربری با آیدی عددی OWNER_ID می‌تونه از ربات استفاده کنه؛ بقیه نادیده گرفته میشن.
"""

import logging
import os
import re
from functools import wraps

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    ContextTypes,
    MessageHandler,
    CommandHandler,
    filters,
)

# ---------------------------------------------------------------------------
# تنظیمات
# ---------------------------------------------------------------------------

# آیدی عددی مالک؛ فقط همین آیدی اجازه‌ی استفاده از ربات رو داره
OWNER_ID = 6287577877

# توکن ربات - بهتره از متغیر محیطی خونده بشه، نه اینکه داخل کد هاردکد بشه
BOT_TOKEN = os.environ.get("BOT_TOKEN", "8987371672:AAHDGv4YEZbBw1jzln0Pd-S_6HFwlV8L3WQ")

# نام خواننده‌ای که روی همه‌ی فایل‌های موسیقی ست میشه
PERFORMER_NAME = "𝘇𝗲𝗹𝗮𝘁𝗼𝗻"

# متن و لینک دکمه‌ی شیشه‌ای زیر فایل‌های موسیقی
JOIN_BUTTON_TEXT = "𝗝𝗼𝗶𝗻 𝘂𝘀 ⚠️"
CHANNEL_LINK = "https://t.me/zelaton"

# متنی که زیر پیام‌های متنی به صورت quote اضافه میشه
QUOTE_LABEL = "Zelaton"

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# ابزارهای کمکی
# ---------------------------------------------------------------------------

# الگو برای شناسایی یوزرنیم (@something)، لینک‌های t.me و لینک‌های عمومی تلگرام
ID_PATTERNS = re.compile(
    r"(@[\w\d_]{3,32})"                 # @username
    r"|(https?://t\.me/\S+)"            # لینک t.me
    r"|(t\.me/\S+)"                     # لینک بدون https
    r"|(tg://\S+)",                     # لینک‌های tg://
    re.IGNORECASE,
)


def clean_caption(caption: str | None) -> str:
    """هر آیدی/یوزرنیم/لینک تلگرامی رو از کپشن حذف می‌کنه."""
    if not caption:
        return ""
    cleaned = ID_PATTERNS.sub("", caption)
    # فاصله‌های اضافه‌ای که بعد از حذف باقی می‌مونن رو جمع می‌کنه
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def owner_only(func):
    """دکوریتور: فقط پیام‌های OWNER_ID رو پردازش می‌کنه، بقیه رو نادیده می‌گیره."""

    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        if user is None or user.id != OWNER_ID:
            logger.info("Ignored message from non-owner user: %s", user.id if user else None)
            return
        return await func(update, context)

    return wrapper


def join_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton(JOIN_BUTTON_TEXT, url=CHANNEL_LINK)]]
    )


# ---------------------------------------------------------------------------
# هندلرها
# ---------------------------------------------------------------------------

@owner_only
async def handle_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("ربات فعاله. فقط شما اجازه استفاده دارید.")


@owner_only
async def handle_audio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """موزیک‌ها (audio) رو با تگ خواننده و کپشن تمیز و دکمه دوباره می‌فرسته."""
    message = update.message
    audio = message.audio

    original_caption = message.caption or ""
    cleaned_caption = clean_caption(original_caption)

    try:
        await message.reply_audio(
            audio=audio.file_id,
            caption=cleaned_caption if cleaned_caption else None,
            title=audio.title,          # عنوان آهنگ همون قبلی می‌مونه
            performer=PERFORMER_NAME,   # نام خواننده روی zelaton ست میشه
            reply_markup=join_keyboard(),
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Failed to resend audio: %s", exc)
        await message.reply_text("خطا در پردازش فایل موسیقی.")


@owner_only
async def handle_voice_or_audio_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """فایل‌هایی که به شکل document آپلود شدن ولی موسیقی هستن (mime audio/*)."""
    message = update.message
    document = message.document

    if not document or not (document.mime_type or "").startswith("audio/"):
        return  # سند موسیقی نیست، کاری نمی‌کنیم

    original_caption = message.caption or ""
    cleaned_caption = clean_caption(original_caption)

    try:
        await message.reply_audio(
            audio=document.file_id,
            caption=cleaned_caption if cleaned_caption else None,
            performer=PERFORMER_NAME,
            reply_markup=join_keyboard(),
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Failed to resend audio document: %s", exc)
        await message.reply_text("خطا در پردازش فایل موسیقی.")


@owner_only
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """پیام‌های متنی خالص (بدون عکس/موزیک) رو با یه بلوک quote تکمیل می‌کنه."""
    message = update.message
    original_text = message.text or ""

    # از کاراکترهای خاص HTML محافظت می‌کنیم که تگ‌ها به هم نریزن
    def escape_html(text: str) -> str:
        return (
            text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )

    safe_text = escape_html(original_text)
    quote_block = (
        f'<blockquote><a href="{CHANNEL_LINK}">{QUOTE_LABEL}</a></blockquote>'
    )

    final_text = f"{safe_text}\n\n{quote_block}" if safe_text else quote_block

    await message.reply_text(final_text, parse_mode=ParseMode.HTML)


# ---------------------------------------------------------------------------
# راه‌اندازی ربات
# ---------------------------------------------------------------------------

def build_application() -> Application:
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", handle_start))

    # فایل موسیقی که تلگرام به شکل audio تشخیص میده
    app.add_handler(MessageHandler(filters.AUDIO, handle_audio))

    # فایل‌هایی که به شکل document فرستاده شدن ولی موسیقی‌ان
    app.add_handler(MessageHandler(filters.Document.ALL, handle_voice_or_audio_document))

    # پیام متنی خالص (نه دستور، نه عکس، نه فایل)
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text)
    )

    # عکس‌ها عمداً هندل نمیشن -> هیچ اتفاقی براشون نمی‌افته

    return app


def main():
    if BOT_TOKEN == "PUT-YOUR-BOT-TOKEN-HERE":
        raise SystemExit(
            "توکن ربات رو تنظیم نکردی! متغیر محیطی BOT_TOKEN رو ست کن یا داخل کد جایگزین کن."
        )
    app = build_application()
    logger.info("Zelaton bot starting...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
