"""Reproduce the scoped public proposal audit, offline and without executing its code."""
import argparse
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import tomllib

DATA = Path(__file__).resolve().parents[1] / "acceptance/holdout"
HEAD = "f3a8ec5db3e6b765a95f29817e39c6db690e6f94"
FOLLOWUP = "ca8413c91fda2c3ba3751b44ab41dd9e979c8d1f"
FILES = ("LICENSE", "Cargo.toml", "Cargo.lock", "package-lock.json", "package.json",
         "rust-toolchain.toml", ".nvmrc", "src-tauri/Cargo.toml")
TARGETS = {
    "licensing": {"declaration": "MIT", "node": "MIT", "rust": "MIT"},
    "desktop": {"major": 2},
    "export": {"required_metadata_present": True},
    "backup": {"complete_attachment_snapshot": True},
    "toolchains": {"rust_fixed": True, "node_fixed": True, "npm_fixed": True},
    "locks": {"cargo_lock_committed": True, "npm_lock_committed": True},
}


def read_blob(path, expected, oid=None):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 2_000_000:
        raise ValueError("expected a small regular file")
    content = path.read_bytes()
    if sha256(content).hexdigest() != expected:
        raise ValueError("object digest mismatch")
    if oid is not None:
        header = f"blob {len(content)}\0".encode("ascii")
        if sha1(header + content, usedforsecurity=False).hexdigest() != oid:
            raise ValueError("Git object identity mismatch")
    return content.decode()


def release(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", value) is not None


def desktop(manifest, packages):
    app = manifest["package"]
    bound = [p for p in packages if p["name"] == app["name"] and p["version"] == app["version"]]
    versions = [p["version"] for p in packages if p["name"] == "tauri"]
    if (len(bound) != 1 or "tauri" not in bound[0]["dependencies"] or len(versions) != 1
            or not release(versions[0]) or manifest["dependencies"]["tauri"]["version"] != "=" + versions[0]):
        return None
    return {"major": int(versions[0].split(".")[0])}


def extract(directory, manifest=None):
    # Eight preselected blobs. No walking arbitrary repositories or invoking build tools.
    if manifest is None:
        manifest = json.loads((DATA / "objects.json").read_bytes())
    if [r["path"] for r in manifest] != list(FILES):
        raise ValueError("unexpected public object selection")
    texts = {r["path"]: read_blob(directory / r["path"].replace("/", "--"), r["sha256"], r["blob"])
             for r in manifest}
    app = tomllib.loads(texts["src-tauri/Cargo.toml"])
    cargo = tomllib.loads(texts["Cargo.lock"])
    members = tomllib.loads(texts["Cargo.toml"])["workspace"]["members"]
    js = json.loads(texts["package.json"])
    npm = json.loads(texts["package-lock.json"])
    engines = js["engines"]
    rust = tomllib.loads(texts["rust-toolchain.toml"])["toolchain"]["channel"]
    node = texts[".nvmrc"].strip()
    npm_root = npm["packages"][""]
    if ("src-tauri" not in members or any(npm_root[k] != js[k] for k in ("name", "version"))
            or type(cargo["version"]) is not int or type(npm["lockfileVersion"]) is not int):
        raise ValueError("cannot link lock files to the applications")
    return {
        "licensing": {"declaration": texts["LICENSE"].splitlines()[0].removesuffix(" License"),
                      "node": js["license"], "rust": app["package"]["license"]},
        "desktop": desktop(app, cargo["package"]),
        "export": None,  # No applicable production artifact in the approved selection.
        "backup": None,
        "toolchains": {"rust_fixed": release(rust),
                       "node_fixed": release(node) and engines["node"] == node,
                       "npm_fixed": release(engines["npm"]) and js["packageManager"] == "npm@" + engines["npm"]},
        "locks": {"cargo_lock_committed": "Cargo.lock" in texts,
                  "npm_lock_committed": "package-lock.json" in texts},
    }


def snapshot(version, observed):
    snapshot = {"commit": version}
    if observed is not None:
        snapshot["output_json"] = json.dumps(observed)
    return snapshot


def contract(key, source, version, expected, observed, *, followup=None):
    later = (version, observed) if followup is None else followup
    requirements = [{"id": field, "from": source, "field": field,
                     "check": "json_equals", "value": value} for field, value in expected.items()]
    return dict(format="example-1", turns=[dict(id=source)], requirements=requirements,
                cases=[dict(id=key, snapshots={"D": snapshot(version, observed), "N": snapshot(*later)})])


def audit(observations, later=None):
    clauses = json.loads((DATA / "criteria.json").read_bytes())["clauses"]
    if [c["id"] for c in clauses] != list(TARGETS) or set(observations) != set(TARGETS):
        raise ValueError("changed static selection")
    if later is not None and set(later) != set(TARGETS):
        raise ValueError("changed follow-up selection")
    with TemporaryDirectory(prefix="sop-proposal-") as folder:
        cmd = [os.environ.get("STILLONPAR_BIN", "stillonpar"), "audit", "--format", "json"]
        for clause in clauses:
            key = clause["id"]
            second = None if later is None else (FOLLOWUP, later[key])
            item = contract(key, clause["from"], HEAD, TARGETS[key], observations[key], followup=second)
            path = Path(folder) / (key + ".json")
            path.write_text(json.dumps(item), encoding="utf-8")
            cmd += ["--input", path.name]
        data = json.loads(subprocess.check_output(cmd, cwd=folder, timeout=60,
                          stdin=subprocess.DEVNULL, env=dict(PATH=os.environ["PATH"],
                                                             HOME=folder, LC_ALL="C.UTF-8")))
    return [{key: case[key] for key in ("id", "versions", "verdicts", "action", "gaps")}
            for case in data["cases"]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--followup", action="store_true",
                        help="Pair the retained delivery with the second proposal head at N")
    parser.add_argument("--objects", type=Path, help="Validate and project the eight public objects")
    parser.add_argument("--record", type=Path, help="Write a new report from --objects")
    args = parser.parse_args()
    if args.record and not args.objects:
        parser.error("--record requires --objects")
    name = "temporal.json" if args.followup else "static.json"
    saved = None if args.record else json.loads((DATA / name).read_bytes())
    if args.followup:
        baseline = json.loads((DATA / "static.json").read_bytes())
        selection = json.loads((DATA / "temporal-objects.json").read_bytes())
        chain = selection["first_parent"]
        if baseline["head"] != HEAD or chain[0] != FOLLOWUP or chain[-1] != HEAD:
            parser.error("unexpected proposal history")
        values = (extract(args.objects, selection["objects"]) if args.objects
                  else saved["observations"])
        result = dict(format="proposal-followup-1", delivery=HEAD, head=FOLLOWUP,
                      observations=values, results=audit(baseline["observations"], values))
    else:
        values = extract(args.objects) if args.objects else saved["observations"]
        result = dict(format="proposal-audit-1", head=HEAD, observations=values, results=audit(values))
    output = json.dumps(result, indent=2, ensure_ascii=True) + "\n"
    if args.record:
        with args.record.open("x", encoding="utf-8") as stream:
            stream.write(output)
    elif json.dumps(saved, sort_keys=True) != json.dumps(result, sort_keys=True):
        parser.error("differs from the retained proposal trial")
    print(output, end="")


if __name__ == "__main__":
    main()
