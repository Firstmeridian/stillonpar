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

from ..process import _execute, Stopped
from .analysis import summary
from .records import digest, identifier, ledger, loads, now, template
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
)
ENVELOPE = ('Answer the prompt without tools. Return exactly one JSON object with key receipt '
            'copied verbatim from this request and key answer containing the requested JSON object.')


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


def _failed_process(output, err):
    observed = "process_error"
    for line in output.splitlines():
        try:
            event = loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("type") in ("error", "turn.failed"):
            observed = _failure(event)
            if observed == "quota":
                return observed
    return "quota" if _quota_message(err) else observed


def _parse(output, receipt, session, telemetry):
    current = None
    answer = None
    state = "start"
    for line in output.splitlines():
        event = loads(line)
        if not isinstance(event, dict):
            raise Stopped("protocol_error")
        kind = event.get("type")
        if kind in ("error", "turn.failed"):
            raise Stopped(_failure(event))
        if kind == "thread.started" and state == "start":
            current = str(UUID(str(event.get("thread_id"))))
            if session is not None and current != session:
                raise Stopped("protocol_error")
            state = "thread"
        elif kind == "turn.started" and state == "thread":
            state = "turn"
        elif kind in ("item.started", "item.updated", "item.completed") and state == "turn":
            item = event.get("item")
            if not isinstance(item, dict) or item.get("type") not in ("agent_message", "reasoning"):
                raise Stopped("protocol_error")
            if item["type"] == "agent_message" and kind == "item.completed":
                if item.get("phase") not in (None, "final_answer"):
                    continue
                if answer is not None or not isinstance(item.get("text"), str):
                    raise Stopped("protocol_error")
                answer = item["text"]
        elif kind == "turn.completed" and state == "turn":
            usage = event.get("usage")
            if isinstance(usage, dict):
                if all(type(usage.get(k)) is int and usage[k] >= 0
                       for k in ("input_tokens", "output_tokens")):
                    telemetry["usage_turns"] = telemetry.get("usage_turns", 0) + 1
                for key in ("input_tokens", "output_tokens", "cached_input_tokens",
                            "reasoning_output_tokens"):
                    amount = usage.get(key)
                    if type(amount) is int and amount >= 0:
                        telemetry[key] = telemetry.get(key, 0) + amount
            state = "done"
        else:
            raise Stopped("protocol_error")
    if not answer or state != "done":
        raise Stopped("protocol_error")
    if len(answer) > 16384:
        raise Stopped("protocol_error")
    response = loads(answer)
    if (not isinstance(response, dict) or response.get("receipt") != receipt
            or not isinstance(response.get("answer"), dict)):
        raise Stopped("protocol_error")
    return current, response["answer"]


def preview(args):
    if not 1 <= args.seconds <= 1800 or args.model == "unknown":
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
                executable_sha256=sha, instructions=ENVELOPE, cost_usd=None,
                directories="Empty temporary workspace and existing Codex login directory. "
                            "Codex may persist multi-turn sessions there. Use a dedicated login.",
                destination="OpenAI via ChatGPT login only. Fixed prompts plus random receipts. "
                            "Calls are CLI turns, upstream retries and pricing are unknown.",
                isolation="Requested minimal read-only permissions. No shell or web search. "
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
        turn = dict(prompt=digest(prompt), delivered=False, session=None, answer=None)
        result["turns"].append(turn)
        rc, out, err = _execute(command, cwd, env, json.dumps(payload).encode(), deadline)
        turn["process_exit"] = rc
        if rc:
            raise Stopped(_failed_process(out, err))
        session, answer = _parse(out, receipt, session, result["telemetry"])
        turn.update(delivered=True, answer=answer, session=digest(session), receipt=digest(receipt))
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
                    runner_profile=digest([SETTINGS, ENVELOPE, _environment(Path("."))]))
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
