# Library yang mengubah markdown biasa menjadi format MarkdownV2 milik Telegram
import telegramify_markdown


# Parameter text: str  -> teks masuk berupa string
# Tanda -> str         -> function mengembalikan string
def to_telegram_markdown(text: str) -> str:
    """Ubah markdown standard (output dari LLM) menjadi Telegram MarkdownV2 yang valid"""

    # markdownify() melakukan konversi:
    # markdown biasa -> MarkdownV2 Telegram (karakter khusus di-escape otomatis)
    return telegramify_markdown.markdownify(text)