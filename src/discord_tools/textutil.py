"""Pure text formatting and secret detection."""

import html
import re
import unicodedata

_PARAGRAPH = re.compile(r"\r?\n[^\S\r\n]*\r?\n")
_NEWLINE = re.compile(r"\r\n|[\r\n]")
_WHITESPACE = re.compile(r"\s")
_SLUG_SEPARATOR = re.compile(
    r"[^a-z0-9\u1100-\u11ff\u3040-\u30ff\u3100-\u312f"
    r"\u3130-\u318f\u31a0-\u31bf\u31f0-\u31ff\u3400-\u4dbf"
    r"\u4e00-\u9fff\ua960-\ua97f\uac00-\ud7ff\uf900-\ufaff"
    r"\uff66-\uff9f\U0001b000-\U0001b16f"
    r"\U00020000-\U0002fa1f\U00030000-\U000323af々〇〆ー]+"
)
_DISCORD_TOKEN = re.compile(r"[MNO][A-Za-z0-9_-]{23,}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,}")
_API_KEY = re.compile(r"(?<![A-Za-z0-9])[A-Za-z0-9]{64}(?![A-Za-z0-9])")
_X_STATUS_URL = re.compile(
    r"https?://(?:(?:www|mobile)\.)?(?:x\.com|twitter\.com)/"
    r"(i/web|[a-z0-9_]{1,15})/status/([0-9]+)"
    r"(?![a-z0-9_])",
    re.IGNORECASE | re.ASCII,
)
_HTML_MARKUP = re.compile(
    r"""<!--.*?-->|<(script|style)(?=[\s/>])(?:[^<>"']|"[^"]*"|'[^']*')*>.*?</\1\s*>"""
    r"""|</?[A-Za-z](?:[^<>"']|"[^"]*"|'[^']*')*>""",
    re.DOTALL | re.IGNORECASE,
)


def extract_x_status_urls(text: str) -> list[str]:
    urls_by_id = {}
    for account, status_id in _X_STATUS_URL.findall(text):
        if "/" in account:
            account = "i"
        urls_by_id.setdefault(status_id, f"https://x.com/{account}/status/{status_id}")
    return list(urls_by_id.values())


def oembed_text(html_fragment: str) -> str:
    return " ".join(html.unescape(_HTML_MARKUP.sub(" ", html_fragment)).split())


def split_message(text: str, limit: int = 2000) -> list[str]:
    if limit < 1:
        raise ValueError("limit must be positive")
    parts = []
    remaining = text.strip()
    while len(remaining) > limit:
        window = remaining[: limit + 2]
        cut = limit
        for separator in (_PARAGRAPH, _NEWLINE, _WHITESPACE):
            boundary = max(
                (match.start() for match in separator.finditer(window)
                 if 0 < match.start() <= limit),
                default=0,
            )
            if boundary:
                cut = boundary
                break
        parts.append(remaining[:cut].rstrip())
        remaining = remaining[cut:].lstrip()
    if remaining:
        parts.append(remaining)
    return parts


def slugify(name: str) -> str:
    letters = "".join(
        char if unicodedata.category(char)[0] in "LMN" else "-"
        for char in name.lower()
    )
    return _SLUG_SEPARATOR.sub("-", letters).strip("-") or "untitled"


def message_to_markdown(msg: dict) -> str:
    author = msg.get("author") or {}
    lines = [f"### {author.get('username', 'unknown')} · {msg.get('timestamp', '')}"]
    if msg.get("content"):
        lines.append(msg["content"])
    for attachment in msg.get("attachments", []):
        lines.append(f"- 附件: {attachment['filename']} {attachment['url']}")
    for embed in msg.get("embeds", []):
        details = " ".join(value for key in ("title", "url") if (value := embed.get(key)))
        if details:
            lines.append(f"- 嵌入: {details}")
    result = "\n".join(lines)
    return re.sub(r"(?:\r\n|[\r\n])\s*\Z", "", result)


def find_secrets(text: str, secrets: dict[str, str]) -> list[str]:
    matches = [f"known:{name}" for name, value in secrets.items() if len(value) >= 8 and value in text]
    if _DISCORD_TOKEN.search(text):
        matches.append("pattern:discord-token")
    if _API_KEY.search(text):
        matches.append("pattern:api-key-64")
    return matches


def redact(text: str, token: str) -> str:
    if token:
        text = text.replace(token, "[REDACTED]")
    return _DISCORD_TOKEN.sub("[REDACTED]", text)
