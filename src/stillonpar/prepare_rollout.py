"""Project a selected, uncompressed Codex rollout onto recorded turn events.

Only explicit event_msg boundaries and messages count. ResponseItem copies can
also contain injected context. They cannot serve as independent user requests.
"""
from datetime import datetime
import hashlib
import re
import shlex

from .evaluate import loads
from .order import epoch_us


_TYPED = {"UserMessage": "userMessage", "AgentMessage": "agentMessage",
          "CommandExecution": "commandExecution", "FileChange": "fileChange"}
_LEGACY = {"user_message": "userMessage", "agent_message": "agentMessage",
           "exec_command_end": "commandExecution", "patch_apply_end": "fileChange"}
_SKIPPED = {"token_count", "agent_reasoning", "agent_reasoning_raw_content",
            "thread_settings_applied", "thread_goal_updated"}


def _recorded_us(record):
    """Use the envelope as a conservative bound when the event has no exact time."""
    if "timestamp" not in record:
        return None
    raw = record["timestamp"]
    # fromisoformat silently discards further fractional digits. A later event
    # must not move to the cutoff just because the clock has finer precision.
    if not isinstance(raw, str) or re.search(r"[.,]\d{6}\d*[1-9]", raw):
        raise ValueError
    when = datetime.fromisoformat(raw)
    if when.tzinfo is None:
        raise ValueError
    return epoch_us(when)


def _item(event, line, recorded_ms):
    typed = event.get("type") == "item_completed"
    body = event.get("item") if typed else event
    if not isinstance(body, dict) or not isinstance(body.get("type"), str):
        raise ValueError("invalid rollout event")
    kind = (_TYPED if typed else _LEGACY).get(body["type"], "unmappedEvent")
    item = {"type": kind, "id": body.get("id") or body.get("call_id") or f"line-{line}",
            "sourceLine": line}
    if body.get("call_id"):
        item["callId"] = body["call_id"]
    for key, raw in (("startedAtMs", "started_at_ms"), ("completedAtMs", "completed_at_ms")):
        if event.get(raw):  # Codex uses zero when an old completion time is unavailable.
            item[key] = event[raw]
    if "completedAtMs" not in item and recorded_ms is not None:
        item["completedAtMs"] = recorded_ms
    if body.get("truncated") or event.get("truncated"):
        item["truncated"] = True
    if kind == "userMessage":
        item["content"] = (body.get("content", []) if typed else
                           [{"type": "text", "text": body.get("message")}])
        if any(body.get(k) for k in ("attachments", "images", "file_ids", "local_images", "audio",
                                     "audio_references", "local_audio")):
            item["truncated"] = True  # Attachments were intentionally not read.
    elif kind == "agentMessage":
        item["phase"] = body.get("phase")
        if typed:
            parts = body.get("content", [])
            if isinstance(parts, list) and all(
                    isinstance(p, dict) and p.get("type") == "Text" and not p.get("truncated")
                    and isinstance(p.get("text"), str) for p in parts):
                item["text"] = " ".join(p["text"] for p in parts)
        else:
            item["text"] = body.get("message")
    elif kind == "commandExecution":
        parts = body.get("command")
        if isinstance(parts, list) and all(isinstance(p, str) for p in parts):
            item["command"] = shlex.join(parts)  # display only
        item.update(status=body.get("status"), exitCode=body.get("exit_code"))
    elif kind == "fileChange":
        item.update(status=body.get("status"), changes=bool(body.get("changes")))
    return item


def read_rollout(path, ordinal, gaps, text_mode):
    from .history import _identifier, _turn

    if not path.is_file() or path.is_symlink():
        raise ValueError("select a regular rollout file")
    where = f"index {ordinal} rollout"
    gaps.append(f"{where} event projection only, tool and history coverage unverified")
    meta, current, turns = None, None, []
    ambiguous = paginated = False
    with path.open("rb") as stream:
        for line, raw in enumerate(stream, 1):
            here = f"{where} line {line}"
            try:
                record = loads(raw.decode("utf-8"))
                body = record.get("payload") if isinstance(record, dict) else None
                if not isinstance(body, dict):
                    raise ValueError
            except ValueError:
                if meta is None:
                    raise ValueError("expected session_meta in an uncompressed rollout") from None
                gaps.append(f"{here} incomplete record")
                if current:
                    current["mismatch"] = True
                continue
            if meta is None:
                paginated = body.get("history_mode") == "paginated"
            if paginated and (type(record.get("ordinal")) is not int or record["ordinal"] != line - 1):
                gaps.append(f"{here} missing or discontinuous paginated ordinal")
                ambiguous = True
            kind = record.get("type")
            if meta is None:
                if kind != "session_meta":
                    raise ValueError("expected session_meta, not a command history")
                version = body.get("cli_version")
                if not isinstance(version, str) or not re.fullmatch(r"[0-9][\w.+-]{0,60}", version):
                    version = "unknown"
                if version != "0.172.0-alpha.2":
                    gaps.append(f"{here} unverified source version")
                meta = {"thread": _identifier(body.get("id")), "source": f"codex-rollout {version}",
                        "branch": None, "archived": False, "full_request": True}
                if body.get("truncated") or record.get("truncated"):
                    gaps.append(f"{here} incomplete session header")
                    ambiguous = True
                if body.get("history_base") or body.get("forked_from_id"):
                    gaps.append(f"{here} inherited history not reconstructed")
                    ambiguous = True
                continue
            if kind == "session_meta":
                ambiguous = True
                gaps.append(f"{here} multiple session headers")
                continue
            if kind in ("turn_context", "response_item", "token_usage_record"):
                continue
            if kind != "event_msg":
                gaps.append(f"{here} unprojected record")
                continue
            event = body.get("type")
            if not isinstance(event, str):
                raise ValueError("invalid event type")
            try:
                recorded_us = _recorded_us(record)
            except ValueError:
                recorded_us = None
                gaps.append(f"{here} invalid event timestamp")
                body = dict(body, truncated=True)
            # Keep the original rounded projection for revision pins. Its eventDigest
            # binds the raw lines, including the exact timestamps used for decisions.
            recorded_ms = None if recorded_us is None else (recorded_us + 999) // 1000
            if record.get("truncated"):
                body = dict(body, truncated=True)
            if event == "thread_rolled_back":
                gaps.append(f"{here} rollback needs a resolved page export")
                ambiguous = True
            elif event in ("task_started", "turn_started"):
                current = {"id": _identifier(body.get("turn_id")), "itemsView": "full",
                           "items": [], "startedAt": body.get("started_at"), "sourceLine": line,
                           "status": "inProgress", "truncated": True}
                if body.get("truncated") or body.get("thread_id", meta["thread"]) != meta["thread"]:
                    gaps.append(f"{here} incomplete or mismatched turn start")
                    current["mismatch"] = True
                digest = hashlib.sha256(raw)
                recorded = {"started_at": recorded_us, "items": {}}
                turns.append((current, recorded))
            elif event in _SKIPPED:
                continue
            elif current is None or body.get("turn_id", current["id"]) != current["id"] or (
                    body.get("thread_id", meta["thread"]) != meta["thread"]):
                gaps.append(f"{here} unmatched event")
                if current:
                    current["mismatch"] = True
            else:
                digest.update(raw)
                current["eventDigest"] = digest.hexdigest()
                if event in ("task_complete", "turn_complete", "turn_aborted"):
                    current["status"] = ("interrupted" if event == "turn_aborted" else
                                         "failed" if body.get("error") else "completed")
                    current["completedAt"] = body.get("completed_at")
                    if recorded_ms is not None:
                        current["completedAtMs"] = recorded_ms
                        recorded["completed_at"] = recorded_us
                    current["truncated"] = bool(current.get("mismatch") or body.get("truncated"))
                    current = None
                else:
                    current["items"].append(_item(body, line, recorded_ms))
                    if recorded_us is not None and not body.get("completed_at_ms"):
                        recorded["items"][line] = recorded_us

    if not meta:
        raise ValueError("expected rollout session_meta")
    if not turns:
        gaps.append(f"{where} no explicit turn boundaries")
    result = []
    for number, (turn, recorded) in enumerate(turns, 1):
        if ambiguous:
            turn["truncated"] = True
        location = {"index": ordinal, "page": 1, "turn": number, "line": turn["sourceLine"],
                    "page_truncated": False}
        result.append(_turn(turn, location, meta, f"{where} turn {number}", gaps, text_mode,
                            recorded=recorded))
    return result
