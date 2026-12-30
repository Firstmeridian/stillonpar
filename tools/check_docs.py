"""Check paired documentation and local inline links. Standard library only."""
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
ZH = "_ZH.md"
LINK = re.compile(r"\[[^\]\n]*\]\(([^)\s]+)\)")


def english(path):
    if path.name.endswith(ZH):
        return path.with_name(path.name[:-len(ZH)] + ".md")
    return path


def read_doc(path):
    text = path.read_text(encoding="utf-8")
    # The project uses fenced examples with triple backticks or tildes.
    return re.sub(r"(?ms)^(\x60{3}|~{3})[^\n]*\n.*?^\1[ \t]*$", "", text)


def main():
    files = set(ROOT.glob("*.md"))
    for name in ("docs", "acceptance", "src/stillonpar/skill"):
        files.update((ROOT / name).rglob("*.md"))
    base = {english(path) for path in files}
    base.update(ROOT / name for name in (
        "README.md", "CHANGELOG.md", "AGENTS.md", "acceptance/README.md",
        "docs/index.md", "docs/records.md", "docs/implementation/goal.md",
        "docs/implementation/plan.md", "docs/implementation/wsl.md"))
    errors = []
    for en in sorted(base):
        zh = en.with_name(en.stem + ZH)
        for src, sibling in [(en, zh), (zh, en)]:
            label = src.relative_to(ROOT)
            if not src.is_file():
                errors.append(f"Missing document {label}")
                continue
            body = read_doc(src)
            found = False
            for raw in LINK.findall(body):
                url = urlsplit(raw)
                if url.scheme or url.netloc:
                    continue
                dst = (src.parent / unquote(url.path)).resolve() if url.path else src
                if not dst.is_relative_to(ROOT) or not dst.exists():
                    errors.append(f"{label} has an invalid local target {raw}")
                    continue
                found |= dst == sibling
                if re.fullmatch(r"t\d\d", url.fragment, re.I):
                    heading = r"(?im)^#+[ \t]+" + re.escape(url.fragment) + r"[ \t]*$"
                    if not dst.is_file() or not re.search(heading, read_doc(dst)):
                        errors.append(f"{label} has a missing milestone anchor {raw}")
            if not found:
                errors.append(f"{label} needs a link to {sibling.name}")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"{len(base)} document pairs checked. Review translation accuracy separately.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
