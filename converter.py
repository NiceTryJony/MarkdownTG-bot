"""
Конвертер 'обычного' markdown в Telegram MarkdownV2.

Что реально поддерживает Telegram (официальная документация,
core.telegram.org/bots/api#markdownv2-style) -- и этот конвертер
ориентируется строго на этот список, не больше и не меньше:

  *bold*                        -- жирный
  _italic_                      -- курсив
  __underline__                 -- подчёркнутый
  ~strikethrough~                -- зачёркнутый
  ||spoiler||                    -- спойлер (скрытый текст, тап чтобы открыть)
  [текст](url)                   -- инлайн-ссылка
  `code`                          -- инлайн-код
  ```lang
  code``` -- блок кода с подсветкой языка
  Стили можно вкладывать друг в друга (жирный+курсив+т.д. одновременно)

Чего НЕТ в Telegram и не будет ни в каком parse_mode:
  - таблиц
  - заголовков (#, ##...)
  - маркированных/нумерованных списков как структуры (это просто текст)
  - любых HTML-тегов внутри code/pre кроме экранирования &, <, >

На входе принимается "человеческий" markdown:
  **bold**, *italic* или _italic_, __underline__, ~~strike~~ или ~strike~,
  ||spoiler||, `code`, ```code block```, [text](url)
"""
import re

# Символы, которые MarkdownV2 требует экранировать вне разметки
MD_V2_SPECIAL = r"_*[]()~`>#+-=|{}.!"


def escape_md_v2(text: str) -> str:
    """Экранирует спецсимволы MarkdownV2 в обычном тексте (вне разметки)."""
    return re.sub(f"([{re.escape(MD_V2_SPECIAL)}])", r"\\\1", text)


def escape_code(text: str) -> str:
    """Внутри code/pre обязательно экранируются только ` и \\ (документация, п.4)."""
    return text.replace("\\", "\\\\").replace("`", "\\`")


# --- Блочные конструкции (код-блоки) вырезаются первыми, чтобы их содержимое
# не трогала инлайн-разметка (жирный/курсив и т.п. внутри кода не парсится) ---

_CODE_BLOCK_RE = re.compile(r"```(\w+)?\n?([\s\S]*?)```")


def _extract_code_blocks(src: str):
    """Вырезает ```code``` блоки, подставляя плейсхолдеры, чтобы инлайн-парсер их не трогал."""
    blocks = []

    def repl(m):
        lang = m.group(1) or ""
        body = m.group(2)
        blocks.append((lang, body))
        return f"\x01{len(blocks) - 1}\x01"

    return _CODE_BLOCK_RE.sub(repl, src), blocks


# --- Рекурсивный инлайн-парсер: стили можно вкладывать друг в друга ---
# Единое регулярное выражение со ВСЕМИ стилевыми маркерами сразу — обязательно
# в одном re.sub за один проход, иначе результат одного правила (одиночные *)
# будет повторно съеден следующим правилом (италик съест только что созданный bold).
# Порядок альтернатив внутри выражения = приоритет: сначала более длинные/
# специфичные маркеры (__, ||, ~~, **), потом одиночные (~, *, _).

_STYLE_RE = re.compile(
    r"__(?P<underline>.+?)__"
    r"|\|\|(?P<spoiler>.+?)\|\|"
    r"|~~(?P<strike2>.+?)~~"
    r"|~(?P<strike1>.+?)~"
    r"|\*\*(?P<bold2>.+?)\*\*"
    r"|\*(?P<bold1>.+?)\*"
    r"|_(?P<italic>.+?)_",
    re.S,
)

_STYLE_MARKERS = {
    "underline": "__",
    "spoiler": "||",
    "strike2": "~",
    "strike1": "~",
    "bold2": "*",
    "bold1": "*",
    "italic": "_",
}

_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
_INLINE_CODE_RE = re.compile(r"`([^`]+)`")


def _parse_styles(text: str, tokens: list) -> str:
    """
    Один проход: находит стилевые маркеры, тело каждого рекурсивно разбирает
    дальше (вложенные стили) и ЭКРАНИРУЕТ как обычный текст (не разметку).
    Готовая MarkdownV2-обёртка сохраняется в tokens и подставляется плейсхолдером,
    чтобы последующий escape_md_v2 всего текста не испортил уже готовые маркеры.
    """
    def repl(m):
        for name, marker in _STYLE_MARKERS.items():
            body = m.group(name)
            if body is not None:
                inner = _parse_styles(body, tokens)
                tokens.append(f"{marker}{inner}{marker}")
                return f"\x04{len(tokens) - 1}\x04"
        return m.group(0)  # не должно происходить

    return _STYLE_RE.sub(repl, text)


def _parse_inline(text: str) -> str:
    """
    Разбирает инлайн-разметку, возвращая уже готовый MarkdownV2.
    Вложенные стили (**bold _italic_ bold**) обрабатываются рекурсией внутри _parse_styles.
    """
    code_tokens = []

    def repl_code(m):
        code_tokens.append(m.group(1))
        return f"\x02{len(code_tokens) - 1}\x02"

    text = _INLINE_CODE_RE.sub(repl_code, text)

    link_tokens = []

    def repl_link(m):
        link_tokens.append((m.group(1), m.group(2)))
        return f"\x03{len(link_tokens) - 1}\x03"

    text = _LINK_RE.sub(repl_link, text)

    style_tokens = []
    text = _parse_styles(text, style_tokens)

    # Весь оставшийся обычный текст (не тронутый стилями/кодом/ссылками) экранируем
    text = escape_md_v2(text)

    # Подставляем обратно уже готовые MarkdownV2-куски (их escape_md_v2 не коснулся).
    # Делаем это, пока есть хоть один плейсхолдер: вложенные стили дают плейсхолдер
    # внутри плейсхолдера (внешний __bold__ содержит невосстановленный _italic_).
    def restore_style(m):
        idx = int(m.group(1))
        return style_tokens[idx]

    while "\x04" in text:
        text = re.sub(r"\x04(\d+)\x04", restore_style, text)

    def restore_link(m):
        idx = int(m.group(1))
        link_text, url = link_tokens[idx]
        safe_text = _parse_inline(link_text)
        safe_url = url.replace("\\", "\\\\").replace(")", "\\)")
        return f"[{safe_text}]({safe_url})"

    text = re.sub(r"\x03(\d+)\x03", restore_link, text)

    def restore_code(m):
        idx = int(m.group(1))
        return f"`{escape_code(code_tokens[idx])}`"

    text = re.sub(r"\x02(\d+)\x02", restore_code, text)

    return text


def markdown_to_mdv2(src: str) -> str:
    """
    Главная функция: человеческий markdown -> валидный Telegram MarkdownV2.
    Поддерживает весь набор, который понимает сам Telegram (см. докстринг модуля).
    """
    without_blocks, blocks = _extract_code_blocks(src)
    parsed = _parse_inline(without_blocks)

    def restore_block(m):
        idx = int(m.group(1))
        lang, body = blocks[idx]
        safe_body = escape_code(body)
        return f"```{lang}\n{safe_body}```"

    parsed = re.sub(r"\x01(\d+)\x01", restore_block, parsed)
    return parsed
