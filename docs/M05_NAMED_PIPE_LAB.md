# M05 Windows named-pipe proof of concept (NOT an installed service)

Based on `e20e573` with verified restricted NTFS code and journal lab.

## Security model

- The **server** MUST run as `NFValidatorSvc` from the administrator-owned `NEURALFORGE-M05-WorkerCode` directory.
- The **client** runs under one explicitly approved Windows user SID; pipe DACL gives that SID only data read/write and synchronization rights, not create-pipe-instance rights.
- No HMAC secret is distributed to the client. Windows checks the pipe DACL; after reading a bounded request the server impersonates the connected client, checks `TokenUser` against the allowed SID, then **reverts immediately** before calling the read-only SQLite inspection.
- Server permits only `{"version":1,"operation":"recovery.inspect"}`. No Docker, command, path or arbitrary code requests.
- Pipe is local-only with `PIPE_REJECT_REMOTE_CLIENTS`; `FILE_FLAG_FIRST_PIPE_INSTANCE` fails if an identically named pipe already exists.

**Limitations:** This is a ONE-CONNECTION interactive lab server, not a Windows SCM service. Its blocking connect/read lacks production deadlines (a client can stall it); its service lifecycle, cancellation, crash recovery, logon restrictions, authenticated client roles, pipe DACL introspection, failover, and replay model require independent review. It does not offer the full Docker recovery record report; it uses the earlier lab's read-only count report. A client holding the allowed user token can request the *same fixed read-only inspection* repeatedly. Do not expose to untrusted callers or deploy as a service until timeouts and lifecycle are addressed.

## Installation — DO NOT run until offline tests pass

1. In **normal** repo CMD, extract new files. Run `python -m unittest services.validator.tests.test_m05_pipe_protocol -v` and `python -m unittest discover -s services/validator/tests -q`.
2. Check Windows Python dependency: `C:\Python312\python.exe -c "import win32pipe, win32security; print('PYWIN32_AVAILABLE')"`. If missing, stop. Install `pywin32` only through a reviewed dependency workflow, not by running random downloaded executables.
3. In **elevated PowerShell**, copy the two new scripts from the repo to `C:\ProgramData\NEURALFORGE-M05-WorkerCode`, refusing overwrite, and compare SHA256. Ensure `NFValidatorSvc` has RX, not Modify on the code directory.
4. In the **normal user CMD**, run `whoami /user` to obtain the permitted client SID. This SID is public; do not put a password, HMAC key or private credential in the command.
5. In `NFValidatorSvc` CMD, run: `C:\Python312\python.exe C:\ProgramData\NEURALFORGE-M05-WorkerCode\m05_pipe_host.py --allow-client-sid YOUR_USER_SID`. This one-shot server blocks until one connection. It should print `M05_PIPE_LAB_LISTENING`.
6. In normal CMD, run: `C:\Python312\python.exe C:\ProgramData\NEURALFORGE-M05-WorkerCode\m05_pipe_client.py`. Note: normal user cannot read the protected code folder; for the client use the repo copy `C:\Users\Ashandth\Documents\PROJECT_ASCEND\NEURALFORGE\tools\m05_pipe_client.py` instead. It should return a read-only, zero-unresolved-count report.
7. A client with an unapproved SID should be denied by the pipe DACL. To prove this, test with another *separate* non-admin account, not with an elevated administrator token. Do not change DACLs to accommodate a denied client.

## Deployment gates still open

- Windows service installation with Service Control Manager and explicitly reviewed account Logon as Service rights.
- Bounded I/O deadlines and process lifecycle; name-squatting/integrity tests in actual Windows lab.
- Process-level restriction of code edits and sensitive files, including parent directory and Python environment writable-path audit.
- Token SID impersonation and DACL effective-rights tests across three separate principals; no unauthorized caller allowed.
- Reviewed persistent journal recovery architecture; no live Docker or untrusted code execution.
