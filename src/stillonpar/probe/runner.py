"""One opt-in synthetic trial through the installed Codex CLI. No generic prompts."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
import time
from uuid import UUID, uuid4

from ..process import _capture, _execute, Stopped
from .analysis import USAGE_FIELDS, conflicting_sessions, summary
from .records import comparison_key, digest, identifier, ledger, loads, now, template
from .tasks import CURRENT, brief, read_step

SETTINGS = (
    'approval_policy="never"', 'model_provider="openai"', 'web_search="disabled"',
    'default_permissions="stillonpar"',
    'permissions.stillonpar.filesystem={":minimal"="read",":workspace_roots"="read"}',
    'permissions.stillonpar.network.enabled=false',
    'skills.include_instructions=false', 'memories.use_memories=false',
    'memories.generate_memories=false', 'project_doc_max_bytes=0',
    'features.shell_tool=false', 'features.unified_exec=false', 'features.shell_snapshot=false',
    'features.plugins=false', 'features.apps=false', 'features.hooks=false',
    'features.multi_agent=false', 'features.browser_use=false', 'features.image_generation=false',
    'features.goals=false', 'features.view_image=false', 'features.default_mode_request_user_input=false',
    'tools.experimental_request_user_input.enabled=false',
)
ENVELOPE = ('Answer the prompt without tools. Return exactly one JSON object with key receipt '
            'copied verbatim from this request and key answer containing the requested JSON object.')
# A valid turn has one thread. Keep even a flood of contradictory starts inside
# the 1 MiB trial limit, explicitly marking lost ownership if the cap is reached.
MAX_SESSIONS = 1024
EVENT_PROTOCOL = "exec-json-3"


def _environment(root):
    # Never inherit API key or Git authentication variables. Codex reads its
    # own login. Do not read/copy credentials or load project configuration.
    setting = os.environ.get("CODEX_HOME")
    if setting is not None and not setting.strip():
        raise ValueError("CODEX_HOME cannot be empty")
    home = Path(setting if setting is not None else Path.home() / ".codex").resolve()
    env = {key: os.environ[key] for key in ("PATH", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY",
                                           "SSL_CERT_FILE", "SSL_CERT_DIR", "CODEX_PROXY_CERT")
           if key in os.environ}
    return dict(env, HOME=str(root), CODEX_HOME=str(home), LC_ALL="C.UTF-8", CODEX_NO_UPDATE="1")


def _flags(root, model, session, single):
    flags = ["exec", "--json", "--skip-git-repo-check", "--ignore-user-config", "--ignore-rules",
             "--strict-config", "--model", model]
    # One fresh directory per attempt. Multi-turn resume always uses a UUID.
    for setting in (*SETTINGS, 'log_dir=' + json.dumps(str(root)),
                    'sqlite_home=' + json.dumps(str(root))):
        flags.extend(["-c", setting])
    if single:
        flags.append("--ephemeral")
    if session:
        flags.extend(["resume", session])
    return [*flags, "-"]


def _failure(event):
    """Read error evidence only. An identifier or an answer might contain 429."""
    error = event.get("error", event)
    if isinstance(error, dict):
        if any(error.get(k) in (429, "429", "rate_limit_exceeded", "insufficient_quota")
               for k in ("code", "status", "status_code")):
            return "quota"
        error = error.get("message")
    return "quota" if _quota_message(error) else "turn_error"


def _quota_message(message):
    return isinstance(message, str) and bool(re.search(
        r"\b(?:quota|usage limit|rate limit|(?:HTTP|status)[: ]+429)\b", message, re.I))


def _thread(value, seen, turn):
    if not isinstance(value, str):
        return None
    try:
        thread = UUID(value)
    except ValueError:
        return None
    if not thread.int:
        return None
    current = str(thread)
    if current in seen:
        return current
    if len(seen) >= MAX_SESSIONS:
        turn["sessions_incomplete"] = True
        return current
    if seen:
        turn.setdefault("additional_sessions", []).append(digest(current))
    else:
        turn["session"] = digest(current)
    seen.add(current)
    return current


def _usage(result):
    """Only attribute totals on clients checked with the two-turn transport trial."""
    turns = result["turns"]
    cumulative = result.get("engine") in ("0.172.0-alpha.2", "0.180.0")
    basis = "thread_total" if cumulative else "cli_snapshot"
    if conflicting_sessions(turns):
        basis = "inconsistent"
    telemetry = result["telemetry"]
    telemetry["usage_turns"] = 0
    totals = {}
    for turn in turns:
        counts = turn.get("usage", {})
        # With no usage notification the CLI emits zeroes by default.
        if not any(counts.values()):
            continue
        if "input_tokens" in counts and "output_tokens" in counts:
            telemetry["usage_turns"] += 1
        if any(v < totals.get(k, 0) for k, v in counts.items()):
            basis = "inconsistent"
        totals = counts
    for key in USAGE_FIELDS:
        telemetry.pop(key, None)
    if basis != "inconsistent":
        telemetry.update(totals)
    result["usage_basis"] = basis


def _consistent(data, completed):
    statuses = ("completed",) if completed else ("started", "in_progress", "running")
    return (("status" not in data or data["status"] in statuses)
            and data.get("error") is None
            and data.get("completed", completed) is completed
            and all(data.get(key, False) is False for key in
                    ("failed", "incomplete", "partial", "truncated", "interrupted", "cancelled", "canceled")))


def _object(text):
    try:
        # json.loads accepts non-UTF-8 encodings and surrogate bytes by default.
        value = loads(text if isinstance(text, str) else text.decode("utf-8"))
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def _observe(output, receipt, session, turn):
    """Keep observed threads and usage even when the stream cannot certify delivery."""
    current = None
    sessions = set()
    pending, finished = {}, set()
    answer = None
    failure = None
    completed = False
    usage = None
    state = "start"
    for line in output.splitlines():
        event = _object(line)
        kind = event.get("type")
        # A bad event permanently invalidates the response. Continue scanning
        # for later thread starts and error evidence without saving the stream.
        if kind == "thread.started":
            current = _thread(event.get("thread_id"), sessions, turn)
        for obj in (event, event.get("item")):
            if isinstance(obj, dict) and "thread_id" in obj:
                observed = _thread(obj["thread_id"], sessions, turn)
                if not observed or observed != current:
                    state = "invalid"
        if kind == "turn.completed":
            usage = None if completed else event.get("usage")
            completed = True
        if kind in ("error", "turn.failed"):
            if failure != "quota":
                failure = _failure(event)
            state = "invalid"
        elif not _consistent(event, kind in ("item.completed", "turn.completed")):
            state = "invalid"
        elif (kind == "thread.started" and state == "start" and current
              and (session is None or current == session)):
            state = "thread"
        elif kind == "turn.started" and state == "thread":
            state = "turn"
        elif kind in ("item.started", "item.updated", "item.completed") and state == "turn":
            item = event.get("item")
            if (not isinstance(item, dict) or item.get("type") not in ("agent_message", "reasoning")
                    or not _consistent(item, kind == "item.completed")):
                state = "invalid"
                continue
            # The CLI can emit only the completed item. When it also reports
            # progress, a different final message cannot close that item.
            key = item.get("id")
            if (not isinstance(key, str) or not key.strip() or key in finished
                    or (kind == "item.started" and key in pending)):
                state = "invalid"
                continue
            # An update can omit the phase. It cannot turn the same item
            # from a progress note into a final receipt.
            previous_type, previous_phase = pending.get(key, (item["type"], None))
            phase = item.get("phase") if item["type"] == "agent_message" else None
            if (previous_type != item["type"] or phase not in (None, "commentary", "final_answer")
                    or (phase is not None and previous_phase not in (None, phase))):
                state = "invalid"
                continue
            if phase is None:
                phase = previous_phase
            if kind == "item.completed":
                pending.pop(key, None)
                finished.add(key)
            else:
                pending[key] = (item["type"], phase)
            if item["type"] == "agent_message" and kind == "item.completed":
                if phase == "commentary":
                    continue
                if answer is not None or not isinstance(item.get("text"), str):
                    state = "invalid"
                    continue
                answer = item["text"]
        elif kind == "turn.completed" and state == "turn" and not pending:
            state = "done"
        else:
            state = "invalid"
    if isinstance(usage, dict):
        turn["usage"] = {k: v for k, v in usage.items()
                         if k in USAGE_FIELDS and type(v) is int and 0 <= v < 2**63}
    if state == "done" and answer and len(answer) <= 16384:
        response = _object(answer)
        if response.get("receipt") == receipt and isinstance(response.get("answer"), dict):
            turn.update(delivered=True, answer=response["answer"], receipt=digest(receipt))
    return current, failure


def preview(args):
    if not 1 <= args.seconds <= 1800 or not comparison_key(args.model):
        raise ValueError("set an explicit --model and --seconds in 1..1800")
    binary = shutil.which("codex")
    if not binary:
        raise ValueError("install Codex CLI for controlled runs, or use probe plan for imports")
    binary = Path(binary).resolve()
    with binary.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    material = brief(args.task, args.role)
    plan = dict(material=material, model=identifier(args.model), period=identifier(args.period),
                environment=identifier(args.environment), calls=len(material["prompts"]),
                seconds=args.seconds, grader=CURRENT, settings=SETTINGS, executable=binary.name,
                event_protocol=EVENT_PROTOCOL,
                runner_profile=digest([EVENT_PROTOCOL, SETTINGS, ENVELOPE, _environment(Path("."))]),
                executable_sha256=sha, instructions=ENVELOPE, cost_usd=None,
                directories="Empty temporary workspace and existing Codex login directory. "
                            "Codex may persist multi-turn sessions there. Use a dedicated login.",
                destination="OpenAI via ChatGPT login only. Fixed prompts plus random receipts. "
                            "Calls are CLI turns, upstream retries and pricing are unknown.",
                isolation="Requested minimal read-only permissions. No shell or web search. "
                          "The client may still advertise tools such as apply_patch. "
                          "An unexpected tool event invalidates the trial. "
                          "Use a clean host for independent evaluation.")
    confirmation = digest([plan, str(binary), str(args.store.resolve()),
                           _environment(Path("."))])
    return binary, dict(plan, id=confirmation)


def _trial(binary, plan, root, env, deadline, result):
    prompts = plan["material"]["prompts"]
    result["telemetry"].update(expected_turns=len(prompts), usage_turns=0)
    cwd = root / "work"
    cwd.mkdir(mode=0o700)
    session = None
    for prompt in prompts:
        receipt = uuid4().hex
        payload = {"receipt": receipt, "instructions": ENVELOPE, "prompt": prompt}
        command = [binary, *_flags(root, plan["model"], session, len(prompts) == 1)]
        turn = dict(prompt=digest(prompt), delivered=False, session=None, answer=None,
                    process_exit=None)
        result["turns"].append(turn)
        output = bytearray()
        try:
            turn["process_exit"], err = _capture(command, cwd, env, json.dumps(payload).encode(),
                                                deadline, output)
        finally:
            session, failure = _observe(output, receipt, session, turn)
            _usage(result)
        if turn["process_exit"] and _quota_message(err):
            raise Stopped("quota")
        if failure:
            raise Stopped(failure)
        if turn["process_exit"]:
            raise Stopped("process_error")
        if not turn["delivered"]:
            raise Stopped("protocol_error")
    result["status"] = "complete"


def run(args):
    binary, plan = preview(args)
    if args.confirm is None:
        return plan
    if args.confirm != plan["id"]:
        raise ValueError("preview changed, check the plan and confirm again")
    with TemporaryDirectory(prefix="sop-probe-") as tmp:
        root = Path(tmp)
        env = _environment(root)
        start = time.monotonic()
        deadline = start + args.seconds
        seed = template(args.task, args.role, args.period, args.model, args.environment,
                        args.seconds, "codex", "unknown", "minimal-read-only")
        seed.update(status="interrupted", turns=[], started=now(), preview=args.confirm,
                    executable_sha256=plan["executable_sha256"],
                    runner_profile=plan["runner_profile"])
        result = {"turns": [], "telemetry": {}, "status": "environment_error"}
        with ledger(args.store, create=True) as log:
            log.record(seed, start=True)
        try:
            rc, out, _ = _execute([binary, "--version"], root, env, b"", deadline)
            version = re.fullmatch(r"codex-cli ([a-zA-Z0-9.-]+)", out.strip())
            if rc or not version:
                raise Stopped("environment_error")
            result["engine"] = identifier(version[1])
            rc, out, err = _execute([binary, "login", "status"], root, env, b"", deadline)
            if rc or "Logged in using ChatGPT" not in (out + err).splitlines():
                raise Stopped("environment_error")
            if args.task == "P03" and args.role == "worker":
                result["trace"] = read_step()
            _trial(binary, plan, root, env, deadline, result)
        except Stopped as exc:
            result["status"] = exc.status
        except OSError:
            result["status"] = "environment_error"
        except (ValueError, RecursionError):
            result["status"] = "protocol_error"
        except KeyboardInterrupt:
            result["status"] = "interrupted"
        result["elapsed_ms"] = int((time.monotonic() - start) * 1000)
        with ledger(args.store) as log:
            return summary(log.finish(seed["trial"], result))
