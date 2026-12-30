"""Recognize absent comparison evidence without changing an alias's identity."""
import re
import unicodedata


_ABSENT = frozenset({
    "unknown", "missing", "none", "null", "na", "nan", "unavailable", "unspecified",
    "notavailable", "notapplicable", "notknown", "notprovided", "notrecorded",
    "notspecified", "notset", "undisclosed", "unrecorded", "pending", "tbd",
    "未知", "缺失", "不详", "不可用", "未提供", "未记录", "未指定", "不适用",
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
