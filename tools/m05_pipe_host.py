"""NEURALFORGE M05 named-pipe ONE-CONNECTION lab server (Windows/pywin32).

Run ONLY as NFValidatorSvc using code installed in the protected WorkerCode
folder. Not a Windows SCM service. No Docker, HTTP, TCP, or code execution.
The IPC does NOT expose the separate HMAC key to client applications.
"""
import argparse
import json
import os
import struct

from m05_isolated_worker import LAB, inspection

PIPE_NAME = r"\\.\pipe\NEURALFORGE-M05-IsolationLab-v1"
MAX_REQUEST = 4096
MAX_REPLY = 65536
REQUEST = {"version": 1, "operation": "recovery.inspect"}
# Minimum required client access, deliberately excluding FILE_APPEND_DATA /
# FILE_CREATE_PIPE_INSTANCE (0x0004). Do not use FILE_GENERIC_WRITE.
# Diagnostic-only expansion: READ_CONTROL + FILE_READ_ATTRIBUTES added.
# This intentionally EXCLUDES 0x0004 (FILE_CREATE_PIPE_INSTANCE).
# Keep this change only if live cross-account tests demonstrate necessity.
CLIENT_PIPE_RIGHTS = 0x0001 | 0x0002 | 0x0080 | 0x00020000 | 0x00100000


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_field")
        result[key] = value
    return result


def error_reply():
    return json.dumps({
        "version": 1, "operation": "recovery.inspect", "success": False,
        "error": "isolated_inspection_failed", "recovery_status": "unknown",
        "safe_to_retry": False,
    }, separators=(",", ":")).encode("ascii")


def process_authorized_request(payload, client_sid, allowed_sid, *, inspector=inspection):
    """Pure, fail-closed application gate. No DB access before SID+schema check."""
    try:
        if type(client_sid) is not str or client_sid != allowed_sid:
            raise ValueError("wrong_client_identity")
        if type(payload) is not bytes or not 0 < len(payload) <= MAX_REQUEST:
            raise ValueError("bad_length")
        doc = json.loads(payload.decode("utf-8"), object_pairs_hook=_unique,
                         parse_constant=lambda _: (_ for _ in ()).throw(ValueError("constant")))
        if (type(doc) is not dict or set(doc) != set(REQUEST)
                or type(doc.get("version")) is not int or doc != REQUEST):
            raise ValueError("wrong_request")
        report = inspector(LAB)
        reply = json.dumps({"version": 1, "operation": "recovery.inspect",
                            "success": True, "report": report},
                           sort_keys=True, allow_nan=False,
                           separators=(",", ":")).encode("utf-8")
        if not 0 < len(reply) <= MAX_REPLY:
            raise ValueError("oversized_reply")
        return reply
    except Exception:
        return error_reply()


def _read_exact(handle, count, win32file):
    result = bytearray()
    while len(result) < count:
        status, block = win32file.ReadFile(handle, count - len(result))
        if status != 0 or not block:
            raise ValueError("incomplete_pipe_frame")
        result.extend(block)
    return bytes(result)


def _read_request(handle, win32file):
    (length,) = struct.unpack("!I", _read_exact(handle, 4, win32file))
    if not 0 < length <= MAX_REQUEST:
        raise ValueError("invalid_pipe_frame_size")
    return _read_exact(handle, length, win32file)


def _get_token_user_sid(win32api, win32con, win32security):
    token = win32security.OpenProcessToken(
        win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
    sid = win32security.GetTokenInformation(token, win32security.TokenUser)[0]
    return win32security.ConvertSidToStringSid(sid), sid


def _impersonated_client_sid(handle, win32api, win32security):
    """Impersonate only to read client token; ALWAYS revert before SQLite."""
    win32security.ImpersonateNamedPipeClient(handle)
    try:
        token = win32security.OpenThreadToken(
            win32api.GetCurrentThread(), win32security.TOKEN_QUERY, True)
        sid = win32security.GetTokenInformation(token, win32security.TokenUser)[0]
        return win32security.ConvertSidToStringSid(sid)
    finally:
        win32security.RevertToSelf()


def run_once(allowed_sid):
    if os.name != "nt":
        raise RuntimeError("windows_only")
    import pywintypes
    import win32api
    import win32con
    import win32file
    import win32pipe
    import win32security
    import winerror

    service_sid_text, service_sid = _get_token_user_sid(
        win32api, win32con, win32security)
    expected_service, _, _ = win32security.LookupAccountName(None, "NFValidatorSvc")
    if service_sid_text != win32security.ConvertSidToStringSid(expected_service):
        raise RuntimeError("wrong_server_account")
    client_sid = win32security.ConvertStringSidToSid(allowed_sid)
    if client_sid == service_sid or allowed_sid in {"S-1-1-0", "S-1-5-11"}:
        raise RuntimeError("invalid_client_sid")

    acl = win32security.ACL()
    acl.AddAccessAllowedAce(win32security.ACL_REVISION,
                            win32con.GENERIC_ALL, service_sid)
    acl.AddAccessAllowedAce(win32security.ACL_REVISION,
                            CLIENT_PIPE_RIGHTS, client_sid)
    security_descriptor = win32security.SECURITY_DESCRIPTOR()
    security_descriptor.SetSecurityDescriptorDacl(True, acl, False)
    sa = pywintypes.SECURITY_ATTRIBUTES()
    sa.SECURITY_DESCRIPTOR = security_descriptor
    sa.bInheritHandle = False
    # FILE_FLAG_FIRST_PIPE_INSTANCE (0x80000) defeats an existing
    # same-name pipe instance; PIPE_REJECT_REMOTE_CLIENTS is 0x8.
    pipe = win32pipe.CreateNamedPipe(
        PIPE_NAME,
        win32pipe.PIPE_ACCESS_DUPLEX | 0x00080000,
        win32pipe.PIPE_TYPE_BYTE | win32pipe.PIPE_READMODE_BYTE
        | win32pipe.PIPE_WAIT | 0x00000008,
        1, MAX_REPLY + 4, MAX_REQUEST + 4, 3000, sa)
    try:
        print("M05_PIPE_LAB_LISTENING", flush=True)
        try:
            status = win32pipe.ConnectNamedPipe(pipe, None)
            if status not in (0, winerror.ERROR_PIPE_CONNECTED):
                raise RuntimeError("pipe_connection_failed")
        except pywintypes.error as exc:
            if exc.winerror != winerror.ERROR_PIPE_CONNECTED:
                raise
        # In byte mode, successfully reading an actual request is required
        # before ImpersonateNamedPipeClient has an authenticated client token.
        try:
            request = _read_request(pipe, win32file)
            caller = _impersonated_client_sid(pipe, win32api, win32security)
            reply = process_authorized_request(request, caller, allowed_sid)
        except Exception:
            reply = error_reply()
        frame = struct.pack("!I", len(reply)) + reply
        win32file.WriteFile(pipe, frame)
        win32file.FlushFileBuffers(pipe)
    finally:
        try:
            win32pipe.DisconnectNamedPipe(pipe)
        except Exception:
            pass
        win32file.CloseHandle(pipe)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--allow-client-sid", required=True,
                        help="Exact Windows client user SID (never Everyone/Users)")
    args = parser.parse_args()
    try:
        run_once(args.allow_client_sid)
    except Exception:
        print("M05_PIPE_LAB_FAILED", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
