"""Bounded text exchange with explicitly selected local CLI adapters."""
import os
import selectors
import signal
import subprocess
import time

LIMIT = 1024 * 1024


class Stopped(Exception):
    def __init__(self, status):
        self.status = status


def _remaining(deadline):
    left = deadline - time.monotonic()
    if left <= 0:
        raise Stopped("timeout")
    return left


def _execute(command, cwd, env, data, deadline):
    """Bound even a hung CLI and avoid retaining raw stderr or transcript logs."""
    output = bytearray()
    rc, errors = _capture(command, cwd, env, data, deadline, output)
    return rc, output.decode("utf-8"), errors


def _capture(command, cwd, env, data, deadline, output):
    """Keep the bounded stdout prefix available to the caller even on timeout."""
    _remaining(deadline)
    with subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          start_new_session=True) as proc:
        try:
            with selectors.DefaultSelector() as streams:
                errors = bytearray()
                pending = memoryview(data)
                streams.register(proc.stdout, selectors.EVENT_READ, output)
                streams.register(proc.stderr, selectors.EVENT_READ, errors)
                if data:
                    os.set_blocking(proc.stdin.fileno(), False)
                    streams.register(proc.stdin, selectors.EVENT_WRITE)
                else:
                    proc.stdin.close()
                while streams.get_map():
                    for key, _ in streams.select(_remaining(deadline)):
                        if key.fileobj is proc.stdin:
                            try:
                                pending = pending[os.write(key.fd, pending[:4096]):]
                            except (BlockingIOError, InterruptedError):
                                continue
                            except BrokenPipeError:
                                # Drain output to preserve an actual failure or quota
                                # report. Unsent input invalidates a successful reply.
                                streams.unregister(key.fd)
                                proc.stdin.close()
                                continue
                            if not pending:
                                streams.unregister(key.fd)
                                proc.stdin.close()
                            continue
                        buf = os.read(key.fd, 65536)
                        if not buf:
                            streams.unregister(key.fd)
                        key.data.extend(buf)
                        if len(output) + len(errors) > LIMIT:
                            raise Stopped("protocol_error")
                rc = proc.wait(timeout=_remaining(deadline))
                if pending and rc == 0:
                    raise Stopped("protocol_error")
                return rc, errors.decode("utf-8", "replace")
        except subprocess.TimeoutExpired as exc:
            raise Stopped("timeout") from exc
        finally:
            # A parent may exit while its children still hold the pipes.
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
