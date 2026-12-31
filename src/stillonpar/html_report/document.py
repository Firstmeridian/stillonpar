"""Static semantic HTML. The only executable content is the fixed control script."""
from base64 import b64encode
from collections import Counter
from hashlib import sha256
from html import escape
from importlib.metadata import PackageNotFoundError, version

from ..report import safe
from .assets import CSS, SCRIPT
from .views import Text

# A textual status always accompanies its color.
_COLORS = {
    "FIX": "red", "FAIL": "red", "RECHECK_DECLINE": "red",
    "CONFLICT": "amber", "RECOVER": "amber", "INSUFFICIENT": "amber",
    "UNKNOWN": "amber", "unresolved": "amber", "dissent": "red",
    "PASS": "green", "RECHECK_IMPROVEMENT": "green", "recorded": "blue",
    "NOT_REPRODUCED": "blue", "NO_SIGNAL": "blue",
}


def _clean(value):
    return escape(safe(value), quote=True)


def _text(value: Text):
    if isinstance(value, tuple):
        a, b = value
        return f'<span lang="en">{_clean(a)}</span><span lang="zh">{_clean(b)}</span>'
    return _clean(value)


def _facts(facts):
    items = "".join(f"<div><dt>{_text(key)}</dt><dd>{_text(value)}</dd></div>"
                    for key, value in facts)
    return f'<dl class="facts">{items}</dl>'


def _entry(row):
    fields = [f'data-result="{_clean(row.result)}"', f'data-filters="{_clean(" ".join(row.filters))}"']
    stages = ""
    for stage in ("D", "N"):
        if stage in row.stages:
            status = _clean(row.stages[stage])
            fields.append(f'data-{stage.lower()}="{status}"')
            tone = _COLORS.get(status, "slate")
            stages += f'<span class="stage {tone}"><b>{stage}</b> {status}</span>'
    if row.attempt is not None:
        fields.append(f'data-attempt="{_clean(row.attempt)}"')
    tone = _COLORS.get(row.result, "slate")
    return f"""<details class="entry" {' '.join(fields)}>
<summary><span class="pill {tone}">{_clean(row.result)}</span>
<span class="title"><strong>{_text(row.title)}</strong><small>{_text(row.reason)}</small></span>
<span class="stages">{stages}</span><span class="arrow" aria-hidden="true"></span></summary>
{_facts(row.facts)}</details>"""


def _hash(body):
    return b64encode(sha256(body.encode("utf-8")).digest()).decode("ascii")


def document(view, language, labels):
    if language not in ("en", "zh"):
        raise ValueError("unsupported HTML language")
    try:
        release = version("stillonpar")
    except PackageNotFoundError:
        release = "source"
    counts = Counter(key for row in view.rows for key in row.filters)
    badges = "".join(f'<div><dt>{_text(key)}</dt><dd>{_text(value)}</dd></div>' for key, value in view.stats)
    metadata = "".join(f'<span>{_text(key)} <b>{_text(value)}</b></span>' for key, value in view.facts)
    options = "".join(f'<option value="{_clean(key)}">{_clean(key)} · {count}</option>'
                      for key, count in counts.items())
    sections = "".join(f'<details class="extra"><summary>{_text(name)}<span class="arrow" '
                       f'aria-hidden="true"></span></summary>{_facts(rows)}</details>'
                       for name, rows in view.sections)
    items = "".join(_entry(row) for row in view.rows)
    gap = ""
    if view.gaps:
        gap = '<p class="warning">' + _text((
            f"Evidence gaps or incomplete records · {view.gaps}. Check the private JSON for details.",
            f"有 {view.gaps} 处证据缺口或不完整记录。请在本地 JSON 中核对详情。")) + "</p>"
    note = (("Original labels included. Keep this file private.", "含原始标识，请私下保管。") if labels else
            ("Local aliases follow the JSON order. Original labels are hidden.",
             "按 JSON 顺序生成本地编号，原始标识已隐藏。"))
    empty = (("No matching records", "没有匹配的记录") if items else
             ("No records in this selection. Check scope and missing inputs.", "所选范围内无记录。请核对范围及缺失输入。"))
    csp = (f"default-src 'none'; base-uri 'none'; form-action 'none'; "
           f"style-src 'sha256-{_hash(CSS)}'; script-src 'sha256-{_hash(SCRIPT)}'")
    return f"""<!doctype html>
<html lang="{language}">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{csp}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>StillOnPar · {_clean(view.title[0])} · {_clean(view.title[1])}</title>
<style>{CSS}</style>
</head>
<body>
<header><div class="wrap bar">
<div class="brand"><svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true">
<rect width="32" height="32" rx="9" fill="#60e7c0"/>
<path d="M6 18h5l4-9 4 14 3-7h4" fill="none" stroke="#102f36" stroke-width="2.8"
stroke-linecap="round" stroke-linejoin="round"/></svg>StillOnPar</div>
<div class="utilities"><span class="local">{_text(("Local report", "本地报告"))}</span>
<button id="language" type="button" class="interactive"><span lang="en"><bdi lang="zh">中文</bdi></span><span lang="zh"><bdi lang="en">English</bdi></span></button>
<button id="theme" type="button" class="interactive" aria-pressed="false">
{_text(("Dark mode", "深色模式"))}</button></div>
</div></header>
<main class="wrap">
<div class="intro"><h1>{_text(view.title)}</h1><p>{_text(view.subtitle)}</p></div>
<dl class="stats">{badges}</dl>
<div class="meta">{metadata}</div>
{gap}{sections}
<section aria-labelledby="results">
<div class="tools"><h2 id="results">{_text(view.unit)}
<output id="count" aria-live="polite">{len(view.rows)}</output></h2>
<div class="interactive actions">
<label for="filter">{_text(("Status", "状态"))}</label>
<select id="filter"><option value="">{'全部' if language == 'zh' else 'All'}</option>{options}</select>
<button id="expand" type="button" aria-pressed="false">
<span class="closed">{_text(("Expand rows", "展开各项"))}</span>
<span class="opened">{_text(("Collapse rows", "收起各项"))}</span></button></div></div>
<div id="list">{items}</div>
<p id="empty" {'hidden' if items else ''}>{_text(empty)}</p>
</section>
<footer><span>{_text(note)} {_text(("No automatic actions.", "不会自动执行操作。"))}</span>
<span>StillOnPar · {_clean(release)} · HTML 1</span></footer>
</main>
<script>{SCRIPT}</script>
</body></html>"""
