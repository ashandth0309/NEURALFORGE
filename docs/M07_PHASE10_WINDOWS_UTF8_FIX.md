# M07 Phase 10 Windows UTF-8 fix

Node emits UTF-8 JSON. Python subprocess text=True on Windows may decode using cp1252. This patch uses binary pipes and explicit strict UTF-8 decoding; it preserves evaluation behavior and existing outputs.

Overlay at repository root and run verify_m07_phase10_utf8.cmd. Then rerun the existing benchmark to a fresh result directory. No source repository or dataset changes.
