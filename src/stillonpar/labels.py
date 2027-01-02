"""Recognize absent comparison evidence without changing an alias's identity."""
import re
import unicodedata


_ABSENT = frozenset({
    "unknown", "missing", "none", "null", "na", "nan", "unavailable", "unspecified",
    "notavailable", "notapplicable", "notknown", "notprovided", "notrecorded",
    "notspecified", "notset", "undisclosed", "unrecorded", "pending", "tbd",
    "未知", "缺失", "不详", "不可用", "未提供", "未记录", "未指定", "不适用",
})

_UNREPORTED = frozenset({
    "nil", "tba", "tbc", "unassigned", "notcollected", "notreported", "notdisclosed",
    "unverified", "未采集", "未报告", "未填写", "待定", "不明",
})


def missing_label(value):
    """Case and separators vary in placeholders. Keep real labels opaque to callers."""
    if not isinstance(value, str):
        return True
    label = unicodedata.normalize("NFKC", value.strip()).casefold()
    # Hangul fillers and the blank Braille cell are letters/symbols to Unicode.
    visible = "".join(ch for ch in label if ch not in "\u115f\u1160\u2800"
                      and unicodedata.category(ch)[0] in "LNS")
    if not label.isprintable() or not visible:
        return True
    words = "".join(ch for ch in visible if ch.isalnum())
    return words in _ABSENT or bool(re.fullmatch(
        r"(?:urnuuid)?0{32}|(?:sha1)?0{40}|(?:sha256)?0{64}", words))


def unreported(value):
    """Use the wider placeholder list without changing previously saved probe grades."""
    if missing_label(value):
        return True
    key = unicodedata.normalize("NFKC", value).casefold()
    return "".join(c for c in key if c.isalnum()) in _UNREPORTED


_UNPERFORMED = frozenset({
    "notrun", "nottested", "notperformed", "notchecked", "notexecuted",
    "未运行", "未执行", "未测试", "未检查", "未核验",
})


def only_placeholders(value, *, observer=False):
    """A list of omissions is still an omission. Preserve literal mentions in prose."""
    def omitted(part):
        return unreported(" ".join(part.split())) or (
            observer and "".join(c for c in part if c.isalnum()) in _UNPERFORMED)

    text = unicodedata.normalize("NFKC", value).casefold()
    if omitted(text):
        return True
    # Keep the slash in N/A from creating two apparent words. Split a
    # parenthesized gloss separately so multiword labels remain intact.
    text = re.sub(r"(?<!\w)n\s*[/\.]\s*a(?!\w)", "na", text)
    parts = re.split(r"[,;:、。|/()\[\]{}\n\r\t&+.‐‑‒–—―]+|(?<!\S)-+(?!\S)|\b(?:and|or)\b|[或和与]", text)
    # Also cover short aliases joined by an identifier separator. A
    # substantive suffix such as the number in "unknown-7" still counts.
    return any(p.strip() for p in parts) and all(
        omitted(p) or all(omitted(w) for w in re.split(r"[\s_-]+", p)) for p in parts)


def missing_evidence(value):
    """Apply current evidence requirements, independently of historical grading."""
    return unreported(value) or only_placeholders(value)


def missing_observer(value):
    """An explicit non-execution marker cannot identify a checker or environment."""
    return unreported(value) or only_placeholders(value, observer=True)
