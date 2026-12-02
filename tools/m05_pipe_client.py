"""One-shot local-only M05 named-pipe client. No HMAC key required."""
import json
import os
import struct

from m05_pipe_host import PIPE_NAME, MAX_REPLY, REQUEST


def main():
    if os.name != "nt":
        raise RuntimeError("windows_only")
    import win32con
    import win32file
    import win32pipe
    win32pipe.WaitNamedPipe(PIPE_NAME, 3000)
    # Read/write data plus SYNCHRONIZE only. No pipe-instance creation right.
    access = 0x0001 | 0x0002 | 0x00100000
    pipe = win32file.CreateFile(PIPE_NAME, access, 0, None,
                                win32con.OPEN_EXISTING, 0, None)
    try:
        payload = json.dumps(REQUEST, separators=(",", ":")).encode("utf-8")
        win32file.WriteFile(pipe, struct.pack("!I", len(payload)) + payload)
        def read_exact(count):
            result = bytearray()
            while len(result) < count:
                status, chunk = win32file.ReadFile(pipe, count - len(result))
                if status or not chunk:
                    raise ValueError("truncated_pipe_response")
                result.extend(chunk)
            return bytes(result)
        (length,) = struct.unpack("!I", read_exact(4))
        if not 0 < length <= MAX_REPLY:
            raise ValueError("invalid_response_length")
        answer = json.loads(read_exact(length).decode("utf-8"))
        if type(answer) is not dict or answer.get("operation") != "recovery.inspect" or type(answer.get("success")) is not bool:
            raise ValueError("invalid_response")
        print(json.dumps(answer, indent=2, sort_keys=True))
        return 0 if answer["success"] else 2
    finally:
        win32file.CloseHandle(pipe)


if __name__ == "__main__":
    raise SystemExit(main())
