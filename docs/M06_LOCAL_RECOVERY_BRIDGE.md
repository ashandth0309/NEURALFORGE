# M06 — Optional local read-only M05 recovery bridge

**Baseline:** NEURALFORGE `799f9e1` (M05 named-pipe lab). **Status:** implementation package; Windows runtime verification pending. Not a production-ready service.

## Scope

The API can optionally ask the M05 isolated worker for its fixed, read-only `recovery.inspect` response. The code sends no Docker command, file path, repository source, HMAC secret, or arbitrary operation. No import from M05's protected server code. Pipe name and request are fixed; returned JSON is bounded and validated. The one-shot M05 host remains unchanged.

Files: `apps/api/recovery_bridge.py` (strict contract, fixed Windows pipe client), `apps/api/recovery_routes.py` (disabled-by-default local developer HTTP adapter), API router insertion in `apps/api/main.py`, new tests, and this document.

## Security boundaries and non-goals

- **Disabled by default**: route returns 404 unless `NEURALFORGE_M06_LOCAL_LAB=1`.
- **Lab only**: endpoint requires direct loopback peer and `X-Demo-User: demo-user`, which is *not real authentication*. Do **NOT** enable it on a production server, reverse-proxied API, network listener or multi-user host. Bind Uvicorn strictly to `127.0.0.1`; loopback alone cannot distinguish local users.
- Underlying Windows pipe is the actual OS security boundary and checks the caller's Windows SID. The API must be run as the previously authorized, non-service account, not as `NFValidatorSvc` or Administrator.
- M05 is a **one-connection** blocking lab; restart M05 host for each request. Untrusted peers can stall its blocking read indefinitely. This is not a persistent service or safe production request-handling strategy.
- `CLIENT_RIGHTS = 0x00120083` mirrors the cross-account-tested M05 client mask; excludes `FILE_CREATE_PIPE_INSTANCE` (`0x4`), `GENERIC_WRITE` and `GENERIC_ALL`. Expanded metadata rights still require security review.
- Invalid/unavailable response -> generic 503. No automatic recovery, cleanup or Docker interaction. Report `safe_to_retry:false` does not authorize retry.
- Never share private key, protected SQLite, secrets, or local journal in the API, ZIP or logs.

## Offline verification (Windows CMD in project root)

```bat
C:\Python312\python.exe -m unittest apps.api.tests.test_m06_recovery_bridge apps.api.tests.test_m06_recovery_routes -v
C:\Python312\python.exe -m unittest discover -s apps/api/tests -q
C:\Python312\python.exe -m unittest discover -s services/indexer/tests -q
C:\Python312\python.exe -m unittest discover -s services/patcher/tests -q
call verify_m05_pipe.cmd
```

## Windows live lab verification (optional; do not expose externally)

1. Ensure your **M05 deployed host** is the already verified `799f9e1` version and is owned by the separate `NFValidatorSvc` account. Start it with the previously approved, exact normal-account SID; wait for `M05_PIPE_LAB_LISTENING`.
2. In a separate **normal user CMD**, after confirming the FastAPI dependencies are installed in the active Python environment, start **loopback only**:

```bat
set NEURALFORGE_M06_LOCAL_LAB=1
C:\Python312\python.exe -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8765
```

3. In a third normal user CMD (same approved identity), make a single local request:

```bat
curl.exe --fail-with-body -H "X-Demo-User: demo-user" http://127.0.0.1:8765/internal/lab/recovery
```

4. Expected: bounded JSON `success:true`, `operation:"recovery.inspect"`, `report.read_only:true`, `report.docker_contacted:false`. API must return 503 if M05 host is unavailable or returns invalid bytes. Restart M05 host before repeating its one-shot request.
5. Stop Uvicorn and clear the flag: `set NEURALFORGE_M06_LOCAL_LAB=`. Do not start M05 host with a broad SID or change security ACLs to make the test pass.

## Known verification boundaries

Local Linux verification: 52 API tests (includes 19 new M06 tests), 52 indexer tests, 18 patcher tests, 10 M05 protocol tests **passed**. The pre-existing validator suite (362 tests) did **not** pass on Linux (40 failures/errors from Windows-style Docker executable assumptions); it must be rerun on Windows as documented. No actual M06 Windows IPC request or Next.js build was executed in this environment.

## Suggested meaningful commit stages (not automatically executed)

1. `feat(m06): introduce bounded read-only recovery response schema`
2. `test(m06): reject invalid recovery payloads and unsafe states`
3. `feat(m06): add fixed local named-pipe transport`
4. `test(m06): cover transport failure and privilege mask`
5. `feat(m06): add disabled local lab API route`
6. `test(m06): cover loopback and demo-identity gates`
7. `docs(m06): explain Windows runtime verification and security limits`
8. `test(m06): document regression and staged integration acceptance`

Only create commit stages that correspond to real reviewed changes; splitting by file alone does not establish a working intermediate build. Do not backdate commits or claim unexecuted tests passed.
