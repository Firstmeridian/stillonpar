"""Read-only Git evidence and opt-in, content-addressed local snapshots."""

import base64
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile


_FORMAT = "stillonpar-snapshot-1"
_OID = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
_MODES = {"100644", "100755"}
_FILE_LIMIT = 256 * 1024
_SIDE_LIMIT = 1024 * 1024


def _git(repo, *args):
    # Use built-in plumbing only. Avoid configured monitors, replacements,
    # lazy fetching, optional index writes and inherited Git overrides.
    if not (repo / ".git").is_dir() or (repo / ".git").is_symlink():
        raise ValueError("expected a Git repository root with a local .git directory")
    try:
        return subprocess.run(
            ["git", "--git-dir=.git", "--work-tree=.", "--no-replace-objects",
             "--no-optional-locks", "--literal-pathspecs",
             "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null", *args],
            env={"PATH": os.defpath, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                 "GIT_ALLOW_PROTOCOL": "", "GIT_NO_LAZY_FETCH": "1",
                 "GIT_GRAFT_FILE": os.devnull},
            cwd=repo, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ValueError("local Git evidence unavailable") from exc


def _commit(repo, oid):
    if not isinstance(oid, str) or not _OID.fullmatch(oid):
        raise ValueError("expected a full immutable commit ID")
    try:
        actual = _git(repo, "rev-parse", "--verify", oid + "^{commit}").strip()
    except ValueError as exc:
        raise ValueError("commit unavailable in selected repository") from exc
    if actual != oid.encode():
        raise ValueError("commit ID does not match the local object")
    return oid


def _unknown(reason):
    return {"kind": "unknown", "id": None, "reason": reason}


def resolve(repo: Path, ref: dict | None) -> dict:
    """Resolve one explicit B/T/D/N mapping without filling gaps from HEAD.

    Supply kind=commit and id, range and start/end, unknown and reason, or
    snapshot and a sha256: id with a separately selected local path. Only
    commits and verified snapshots produce exact IDs. Never echo local paths.
    """
    if not isinstance(ref, dict) or not ref:
        return _unknown("missing version evidence")
    kind = ref.get("kind")
    if kind == "unknown":
        reason = ref.get("reason")
        return _unknown(reason if isinstance(reason, str) and reason else "unknown version")
    if ref.get("dirty", False) is not False:
        return _unknown("uncommitted work requires a verified snapshot")
    try:
        if kind == "commit":
            return {"kind": kind, "id": _commit(repo, ref.get("id"))}
        if kind == "range":
            start = _commit(repo, ref.get("start"))
            end = _commit(repo, ref.get("end"))
            try:
                _git(repo, "merge-base", "--is-ancestor", start, end)
            except ValueError:
                return _unknown("range ancestry cannot be verified")
            return {"kind": kind, "start": start, "end": end, "id": None,
                    "reason": "commit range only, exact version unknown"}
        if kind == "snapshot":
            return _resolve_snapshot(repo, ref)
    except ValueError as exc:
        return _unknown(str(exc))
    return _unknown("unsupported version mapping")


def _scope(paths):
    if not isinstance(paths, list) or not paths:
        raise ValueError("select at least one file")
    for name in paths:
        if not isinstance(name, str) or not name or "\0" in name:
            raise ValueError("invalid file name")
        path = Path(name)
        if (not path.parts or path.is_absolute() or str(path) != name
                or any(part.lower() in ("..", ".git") for part in path.parts)):
            raise ValueError("select literal repository-relative files outside .git")
    if len(set(paths)) != len(paths):
        raise ValueError("duplicate file selection")
    return sorted(paths)


def _encode(mode, data):
    return {"mode": mode, "data": base64.b64encode(data).decode("ascii")}


def _working(repo, name):
    # Open each component relative to its already-open parent. Never follow a
    # symlink out of scope, even if it was swapped in after preview.
    flags = os.O_RDONLY | os.O_NOFOLLOW
    parts = Path(name).parts
    parent = os.open(repo, flags | os.O_DIRECTORY)
    try:
        for part in parts[:-1]:
            child = os.open(part, flags | os.O_DIRECTORY, dir_fd=parent)
            os.close(parent)
            parent = child
            try:
                os.stat(".git", dir_fd=parent, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                raise ValueError("nested repositories are outside the selected project")
        fd = os.open(parts[-1], flags | os.O_NONBLOCK, dir_fd=parent)
        try:
            mode = os.fstat(fd).st_mode
            if not stat.S_ISREG(mode):
                raise ValueError("select regular files only")
            with os.fdopen(fd, "rb", closefd=False) as stream:
                return _encode("100755" if mode & stat.S_IXUSR else "100644", stream.read())
        finally:
            os.close(fd)
    except FileNotFoundError:
        return None  # A staged or unstaged deletion is evidence too.
    except OSError as exc:
        raise ValueError("cannot read selected files without following links") from exc
    finally:
        os.close(parent)


def _check_ancestors(repo, names, base, *, check_index, reject_links=False):
    # A gitlink can exist without a .git marker in the working directory.
    # Query only metadata. A staged gitlink and a deleted one both matter.
    parents = {str(p) for name in names for p in Path(name).parents if p.parts}
    if not parents:
        return
    paths = {os.fsencode(p) for p in parents}
    commands = [("ls-tree", "-z", base)]
    if check_index:
        commands.append(("ls-files", "--stage", "-z"))
    for command in commands:
        for row in _git(repo, *command, "--", *sorted(parents)).split(b"\0"):
            if row.partition(b"\t")[2] not in paths:
                continue
            if row.startswith(b"160000 "):
                raise ValueError("files inside submodules are outside the selected project")
            if reject_links and row.startswith(b"120000 "):
                raise ValueError("select files outside symbolic links")


def _ordinary_index(repo):
    # Git can refresh a shared index's mtime even with optional locks off.
    if any((repo / ".git").glob("sharedindex.*")):
        raise ValueError("manual snapshots do not support split index files")


def _entry(repo, name, base=None):
    if not base:
        _ordinary_index(repo)
    args = ("ls-tree", "-z", base) if base else ("ls-files", "--stage", "-v", "-z")
    row = _git(repo, *args, "--", name)
    if not row:
        return None
    if not base:
        # The snapshot stores bytes and mode only. A sparse omission or a
        # suppressed change must not look like an ordinary unstaged change.
        tag, _, row = row.partition(b" ")
        if tag.upper() == b"S":
            raise ValueError("manual snapshots do not support skip-worktree entries")
        if tag.islower():
            raise ValueError("manual snapshots do not support assume-unchanged entries")
    fields, _, filename = row.partition(b"\t")
    mode, middle, last = fields.decode("ascii").split()
    if mode not in _MODES or filename != os.fsencode(name) + b"\0":
        raise ValueError("select regular files without index conflicts")
    if base:
        return {"mode": mode, "id": last}
    if last != "0":
        raise ValueError("unmerged index entry")
    data = _git(repo, "cat-file", "blob", middle)
    if not data:
        # ls-files represents intent-to-add as an empty blob. Compare Git's
        # two index views to distinguish it from a genuinely staged empty file.
        args = ("--cached", "--raw", "--no-renames", "--no-ext-diff",
                "--no-textconv", "-z", "HEAD", "--", name)
        if (_git(repo, "diff-index", "--ita-invisible-in-index", *args) !=
                _git(repo, "diff-index", "--ita-visible-in-index", *args)):
            raise ValueError("manual snapshots do not support intent-to-add entries")
    return _encode(mode, data)


def _scan(repo, scope):
    names = _scope(scope)
    base = _git(repo, "rev-parse", "--verify", "HEAD^{commit}").decode("ascii").strip()
    _ordinary_index(repo)
    _check_ancestors(repo, names, base, check_index=True)
    files = []
    for name in names:
        working = _working(repo, name)
        head = _entry(repo, name, base)
        index = _entry(repo, name)
        if not (head or index or working):
            raise ValueError("file absent from commit, index and working tree")
        files.append({"path": name, "base": head, "index": index, "working": working})
    return {"format": _FORMAT, "base": base, "files": files}


def _digest(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _bytes(snapshot):
    return json.dumps(snapshot, sort_keys=True, separators=(",", ":")).encode("ascii")


def _layer_meta(entry):
    if entry is None:
        return None
    if (set(entry) != {"mode", "data"} or entry["mode"] not in _MODES
            or not isinstance(entry["data"], str)):
        raise ValueError("invalid file layer")
    raw = base64.b64decode(entry["data"], validate=True)
    return {"mode": entry["mode"], "bytes": len(raw), "id": _digest(raw)}


def _metadata(snapshot, captured):
    files = [{"path": item["path"], "base": item["base"],
              "index": _layer_meta(item["index"]), "working": _layer_meta(item["working"])}
             for item in snapshot["files"]]
    return {"id": _digest(_bytes(snapshot)), "base": snapshot["base"],
            "scope": [f["path"] for f in files], "files": files, "captured": captured}


def preview(repo: Path, scope: list[str]) -> dict:
    """Inventory selected regular files only. No writes or raw content in the result."""
    return _metadata(_scan(repo.resolve(), scope), False)


def capture(repo: Path, scope: list[str], preview_id: str, destination: Path) -> dict:
    """Save a matching preview privately to a new file outside the repository.

    Re-read selected layers before publication. Detect observable changes,
    without claiming a filesystem-wide atomic freeze.
    """
    repo = repo.resolve()
    try:
        output = destination.parent.resolve(strict=True) / destination.name
        if output.is_relative_to(repo) or os.path.lexists(output):
            raise ValueError("select a new destination outside the repository")
        snapshot = _scan(repo, scope)
        metadata = _metadata(snapshot, True)
        if metadata["id"] != preview_id:
            raise ValueError("preview missing or files changed, preview again")
        with tempfile.NamedTemporaryFile(dir=output.parent) as temp:
            temp.write(_bytes(snapshot))
            temp.flush()
            if snapshot != _scan(repo, scope):
                raise ValueError("files changed during capture, preview again")
            os.link(temp.name, output)  # Exclusive publication. Never replace a file.
        return metadata
    except OSError as exc:
        raise ValueError("cannot create private snapshot in selected location") from exc


def _resolve_snapshot(repo, ref):
    snapshot = _verified_snapshot(repo, ref)
    return {"kind": "snapshot", "id": ref["id"], "base": snapshot["base"],
            "scope": [item["path"] for item in snapshot["files"]]}


def _verified_snapshot(repo, ref):
    """Return the same content checked against the selected digest and local base."""
    try:
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", ref["id"]):
            raise ValueError
        path = Path(ref["path"])
        if not path.is_file() or path.is_symlink():
            raise ValueError
        data = path.read_bytes()
        if ref["id"] != _digest(data):
            raise ValueError
        snapshot = json.loads(data)
        if set(snapshot) != {"format", "base", "files"} or snapshot["format"] != _FORMAT:
            raise ValueError
        base = _commit(repo, snapshot["base"])
        paths = [item["path"] for item in snapshot["files"]]
        if _scope(paths) != paths or _bytes(snapshot) != data:
            raise ValueError
        _check_ancestors(repo, paths, base, check_index=False)
        for item in snapshot["files"]:
            if set(item) != {"path", "base", "index", "working"}:
                raise ValueError
            if item["base"] != _entry(repo, item["path"], base):
                raise ValueError
            index = _layer_meta(item["index"])
            working = _layer_meta(item["working"])
            if not (item["base"] or index or working):
                raise ValueError
        return snapshot
    except (KeyError, OSError, RecursionError, TypeError, ValueError):
        raise ValueError("snapshot missing, changed or unverifiable") from None


def _commit_bytes(repo, version, name):
    entry = _entry(repo, name, version)
    if entry is None:
        return None
    # Check the object before buffering it. A missing blob is an error even
    # when its tree entry and the containing commit are both available.
    size = int(_git(repo, "cat-file", "-s", entry["id"]))
    if size > _FILE_LIMIT:
        raise ValueError("select files of at most 256 KiB each")
    data = _git(repo, "cat-file", "blob", entry["id"])
    if len(data) != size:
        raise ValueError("incomplete local Git object")
    return data


def selected_text(repo: Path, version: str, paths: list[str],
                  snapshots: dict[str, Path]) -> dict[str, str | None]:
    """Read explicit files at one exact version. Only a known absence yields None."""
    names = _scope(paths)
    if len(names) > 32 or not all(name.isprintable() for name in names):
        raise ValueError("select at most 32 files with printable names")
    captured = None
    if isinstance(version, str) and version.startswith("sha256:"):
        snapshot = _verified_snapshot(repo, {"id": version, "path": snapshots.get(version)})
        captured = {item["path"]: item["working"] for item in snapshot["files"]}
        if set(names).difference(captured):
            raise ValueError("file outside the selected snapshot scope")
    else:
        _commit(repo, version)
        _check_ancestors(repo, names, version, check_index=False, reject_links=True)

    result = {}
    total = 0
    for name in names:
        if captured is None:
            raw = _commit_bytes(repo, version, name)
        else:
            layer = captured[name]
            raw = base64.b64decode(layer["data"], validate=True) if layer else None
        if raw is None:
            result[name] = None
            continue
        total += len(raw)
        if len(raw) > _FILE_LIMIT or total > _SIDE_LIMIT:
            raise ValueError("select at most 256 KiB per file and 1 MiB per version")
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError("select UTF-8 text files only") from None
        if not all(c.isprintable() or c in "\r\n\t" for c in text):
            raise ValueError("select text files without unsupported control characters")
        result[name] = text
    return result
