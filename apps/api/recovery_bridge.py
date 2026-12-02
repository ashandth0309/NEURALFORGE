"""M06 optional, fail-closed read-only bridge to M05's local named pipe.

No imports from the M05 server: the API process must never load its SQLite key,
protected journal or server code. The Windows server remains a one-shot lab.
"""
from __future__ import annotations

import json
import os
import struct
from typing import Callable

PIPE_NAME = r"\\.\pipe\NEURALFORGE-M05-IsolationLab-v1"
REQUEST = b'{"version":1,"operation":"recovery.inspect"}'
MAX_REPLY = 65536
# M05 cross-account tested access mask; crucially no 0x0004 instance-create.
CLIENT_RIGHTS = 0x0001 | 0x0002 | 0x0080 | 0x00020000 | 0x00100000


class RecoveryBridgeUnavailable(Exception):
    """Transport unavailable or failed; never expose internal OS errors."""


def _unique(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate_field")
        out[key] = value
    return out


def validate_reply(payload: bytes) -> dict:
    """Strictly validate the allowed read-only response, no unknown fields."""
    if type(payload) is not bytes or not 0 < len(payload) <= MAX_REPLY:
        raise ValueError("invalid_reply_size")
    doc = json.loads(payload.decode("utf-8"), object_pairs_hook=_unique,
                     parse_constant=lambda _: (_ for _ in ()).throw(ValueError("bad_number")))
    if (type(doc) is not dict or set(doc) != {"version", "operation", "success", "report"}
            or type(doc["version"]) is not int or doc["version"] != 1
            or doc["operation"] != "recovery.inspect" or doc["success"] is not True):
        raise ValueError("invalid_reply_contract")
    report = doc["report"]
    expected = {"automatic_cleanup_allowed", "docker_contacted", "read_only",
                "recovery_required", "recovery_status", "report_type", "safe_to_retry",
                "schema_version", "unresolved_count"}
    if type(report) is not dict or set(report) != expected:
        raise ValueError("invalid_report_fields")
    if (report["automatic_cleanup_allowed"] is not False
            or report["docker_contacted"] is not False
            or report["read_only"] is not True
            or report["safe_to_retry"] is not False
            or type(report["recovery_required"]) is not bool
            or report["recovery_status"] not in {"none", "required", "unknown"}
            or report["report_type"] != "m05_isolated_lab_recovery"
            or type(report["schema_version"]) is not int or report["schema_version"] != 1
            or type(report["unresolved_count"]) is not int
            or not 0 <= report["unresolved_count"] <= 1_000_000):
        raise ValueError("invalid_report_values")
    if (report["recovery_required"] is False and
            (report["unresolved_count"] != 0 or report["recovery_status"] != "none")):
        raise ValueError("inconsistent_recovery")
    if report["recovery_required"] and (report["unresolved_count"] == 0 or
                                          report["recovery_status"] != "required"):
        raise ValueError("inconsistent_recovery")
    return doc


def _read_exact(handle, size: int, read: Callable) -> bytes:
    out = bytearray()
    while len(out) < size:
        status, chunk = read(handle, size - len(out))
        if status != 0 or not chunk:
            raise ValueError("short_frame")
        out.extend(chunk)
    return bytes(out)


def inspect_local_recovery() -> dict:
    """Fixed local one-shot inspection; Windows/pywin32 only.

    Production is NOT supported: M05's blocking read has no reliable deadline.
    Do not call on an externally accessible API or in a server process with
    privileged journal access. Never start a Docker subprocess or use a fallback.
    """
    if os.name != "nt":
        raise RecoveryBridgeUnavailable("windows_only")
    try:
        import win32con
        import win32file
        import win32pipe
        # Explicit local pipe; cannot be influenced by HTTP input or env vars.
        win32pipe.WaitNamedPipe(PIPE_NAME, 3000)
        handle = win32file.CreateFile(PIPE_NAME, CLIENT_RIGHTS, 0, None,
                                      win32con.OPEN_EXISTING, 0, None)
        try:
            frame = struct.pack("!I", len(REQUEST)) + REQUEST
            status, _ = win32file.WriteFile(handle, frame)
            if status != 0:
                raise ValueError("write_failed")
            (length,) = struct.unpack("!I", _read_exact(handle, 4, win32file.ReadFile))
            if not 0 < length <= MAX_REPLY:
                raise ValueError("bad_frame_length")
            return validate_reply(_read_exact(handle, length, win32file.ReadFile))
        finally:
            win32file.CloseHandle(handle)
    except Exception as exc:
        raise RecoveryBridgeUnavailable("isolated_recovery_unavailable") from exc
