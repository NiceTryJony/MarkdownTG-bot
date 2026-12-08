import re

MD_V2_SPECIAL = r"_*[]()~`>#+-=|{}.!"


def escape_md_v2(text: str) -> str:
    """Экранирует все спецсимволы MarkdownV2, которые не являются частью разметки."""
    return re.sub(f"([{re.escape(MD_V2_SPECIAL)}])", r"\\\1", text)


def markdown_to_mdv2(src: str) -> str:
    """
    Конвертирует 'обычный' markdown (**bold**, _italic_, `code`, ~~strike~~, [text](url))
    в валидный Telegram MarkdownV2 с корректным экранированием остального текста.
    """
    tokens = []

    def repl_code_block(m):
        tokens.append(("code_block", m.group(1)))
        return f"\x00{len(tokens) - 1}\x00"

    def repl_inline_code(m):
        tokens.append(("code", m.group(1)))
        return f"\x00{len(tokens) - 1}\x00"

    def repl_link(m):
        tokens.append(("link", m.group(1), m.group(2)))
        return f"\x00{len(tokens) - 1}\x00"

    def repl_bold(m):
        tokens.append(("bold", m.group(1)))
        return f"\x00{len(tokens) - 1}\x00"

    def repl_underline(m):
        tokens.append(("underline", m.group(1)))
        return f"\x00{len(tokens) - 1}\x00"

    def repl_strike(m):
        tokens.append(("strike", m.group(1)))
        return f"\x00{len(tokens) - 1}\x00"

    def repl_italic(m):
        tokens.append(("italic", m.group(1)))
        return f"\x00{len(tokens) - 1}\x00"

    s = src
    s = re.sub(r"```([\s\S]*?)```", repl_code_block, s)
    s = re.sub(r"`([^`]+)`", repl_inline_code, s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", repl_link, s)
    s = re.sub(r"\*\*(.+?)\*\*", repl_bold, s)
    s = re.sub(r"__(.+?)__", repl_underline, s)
    s = re.sub(r"~~(.+?)~~", repl_strike, s)
    s = re.sub(r"(?<!\*)\*(?!\*)([^*]+)\*(?!\*)", repl_italic, s)
    s = re.sub(r"(?<!_)_(?!_)([^_]+)_(?!_)", repl_italic, s)

    s = escape_md_v2(s)

    def restore(m):
        idx = int(m.group(1))
        tok = tokens[idx]
        kind = tok[0]
        if kind == "code_block":
            body = tok[1].replace("\\", "\\\\").replace("`", "\\`")
            return f"```{body}```"
        if kind == "code":
            body = tok[1].replace("\\", "\\\\").replace("`", "\\`")
            return f"`{body}`"
        if kind == "link":
            text_part = escape_md_v2(tok[1])
            url_part = tok[2].replace("\\", "\\\\").replace(")", "\\)")
            return f"[{text_part}]({url_part})"
        if kind == "bold":
            return f"*{escape_md_v2(tok[1])}*"
        if kind == "underline":
            return f"__{escape_md_v2(tok[1])}__"
        if kind == "strike":
            return f"~{escape_md_v2(tok[1])}~"
        if kind == "italic":
            return f"_{escape_md_v2(tok[1])}_"
        return ""

    s = re.sub(r"\x00(\d+)\x00", restore, s)
    return s
