"""M07 Phase 3: curator-audited Git fix evidence for real TypeScript benchmark cases.

Never fetches repositories or executes target code. It inspects existing local Git metadata,
compares a fix commit to its single parent, and emits a *draft* that must be human reviewed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import urlparse

from benchmarks.real_repo_benchmark import DatasetError, _relpath, _rel_dir, _git, load_cases, evaluate_real, write_real

HEX40 = re.compile(r"^[a-f0-9]{40}$")
MAX_NOTE = 2000


def _verified_url(value: str) -> str:
    if not isinstance(value, str) or len(value) > 1024 or not value.startswith("https://"):
        raise DatasetError("Issue URL must be an HTTPS URL")
    u = urlparse(value)
    if u.hostname not in {"github.com", "gitlab.com"} or u.username or u.password or u.port or not u.path.strip("/"):
        raise DatasetError("Issue URL must point to GitHub or GitLab (not automatically authenticated)")
    return value


def _changes(repo: Path, buggy: str, fixed: str) -> set[str]:
    # -- and an explicit pathspec avoid treating changed file paths as command-line switches
    p = subprocess.run(["git", "-C", str(repo), "diff", "--name-only", "--no-renames", buggy, fixed, "--"],
                       text=True, capture_output=True, timeout=15, check=False)
    if p.returncode:
        raise DatasetError("Unable to inspect fix diff")
    return set(p.stdout.splitlines())


def inspect_case(root: Path, checkout: str, index: str, repo_id: str, case_id: str,
                 fix_commit: str, issue_url: str, query: str, expected_path: str,
                 expected_symbol: str) -> dict:
    if not all(isinstance(x, str) and 0 < len(x) <= 128 for x in (repo_id, case_id, expected_symbol)):
        raise DatasetError("Invalid identifiers or symbol")
    if not isinstance(query, str) or not query.strip() or len(query) > 100:
        raise DatasetError("Invalid query")
    _relpath(expected_path)
    _verified_url(issue_url)
    if not HEX40.fullmatch(fix_commit):
        raise DatasetError("Fix commit must be 40 lowercase hex characters")
    root = root.resolve(strict=True)
    repo = (root / _rel_dir(checkout)).resolve(strict=True)
    if not repo.is_relative_to(root) or not repo.is_dir():
        raise DatasetError("Checkout escapes allowed root")
    # Must resolve to a commit object; annotated tags / branch names are not accepted.
    if _git("rev-parse", "--verify", fix_commit + "^{commit}", cwd=repo) != fix_commit:
        raise DatasetError("Fix commit does not exist")
    parents = _git("rev-list", "--parents", "-n", "1", fix_commit, cwd=repo).split()
    if len(parents) != 2:
        raise DatasetError("Fix commit must have exactly one parent")
    buggy = parents[1]
    if _git("rev-parse", "HEAD", cwd=repo) != buggy:
        raise DatasetError("Checkout HEAD must be the buggy parent revision")
    changed = _changes(repo, buggy, fix_commit)
    if expected_path not in changed:
        raise DatasetError("Expected path is not modified by fix commit")
    dataset = {"schema_version": 2, "repositories": [{"id": repo_id, "checkout": checkout,
               "index": index, "commit": buggy}], "cases": [{"id": case_id,
               "repo": repo_id, "query": query, "expected_path": expected_path,
               "expected_symbol": expected_symbol, "evidence_url": issue_url}]}
    # Reuses Phase 2 SHA-256, indexed-symbol, path/symlink, and pristine checkout checks.
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "dataset.json"
        f.write_text(json.dumps(dataset), encoding="utf-8")
        load_cases(f, root)
    return {"schema_version": 3, "review_status": "pending", "review_note": "",
            "review_fingerprint": hashlib.sha256(json.dumps(dataset, sort_keys=True).encode("utf-8")).hexdigest(),
            "fix_commit": fix_commit, "changed_ts_paths": sorted(p for p in changed if p.endswith((".ts", ".tsx"))),
            "dataset": dataset,
            "warning": "File changed by a fix is not proof this symbol contains the fault. Independently review issue and diff."}


def finalize(draft: dict, root: Path) -> tuple[dict, dict]:
    if not isinstance(draft, dict) or draft.get("schema_version") != 3:
        raise DatasetError("Expected phase 3 review document")
    if draft.get("review_status") != "approved":
        raise DatasetError("Case requires explicit curator approval")
    note = draft.get("review_note")
    if not isinstance(note, str) or not (30 <= len(note.strip()) <= MAX_NOTE):
        raise DatasetError("Please document specific reviewed issue and fix evidence (30-2000 characters)")
    dataset = draft.get("dataset")
    if not isinstance(dataset, dict) or len(dataset.get("repositories", [])) != 1 or len(dataset.get("cases", [])) != 1:
        raise DatasetError("Expected one repository and one case")
    repo_data = dataset["repositories"][0]
    case = dataset["cases"][0]
    canonical = inspect_case(root, repo_data["checkout"], repo_data["index"],
                             repo_data["id"], case["id"], draft.get("fix_commit"),
                             case["evidence_url"], case["query"],
                             case["expected_path"], case["expected_symbol"])
    if canonical["dataset"] != dataset or draft.get("review_fingerprint") != canonical["review_fingerprint"]:
        raise DatasetError("Review dataset fields were modified after inspection")
    # This cannot verify that a URL really contains a bug report or that the chosen symbol caused the bug.
    return dataset, {"case_id": case["id"], "fix_commit": draft["fix_commit"],
                     "source_commit": repo_data["commit"], "issue_url": case["evidence_url"],
                     "review_note": note.strip(), "review_status": "human_attested_not_independently_verified"}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare", help="Create pending review draft; no benchmark result")
    for key in ("allowed-root", "checkout", "index", "repo-id", "case-id", "fix-commit", "issue-url", "query", "expected-path", "expected-symbol", "draft"):
        prep.add_argument("--" + key, required=True)
    app = sub.add_parser("run-reviewed", help="Audit an approved draft; evaluate using Phase 2")
    for key in ("allowed-root", "review", "out"):
        app.add_argument("--" + key, required=True)
    args = p.parse_args()
    if args.command == "prepare":
        draft = inspect_case(Path(args.allowed_root), args.checkout, args.index, args.repo_id,
                             args.case_id, args.fix_commit, args.issue_url, args.query,
                             args.expected_path, args.expected_symbol)
        dest = Path(args.draft)
        if dest.exists():
            raise DatasetError("Refusing to overwrite existing review draft")
        dest.write_text(json.dumps(draft, indent=2) + "\n", encoding="utf-8")
        print("M07_PHASE3_DRAFT_PENDING_HUMAN_REVIEW")
    else:
        draft = json.loads(Path(args.review).read_text(encoding="utf-8"))
        dataset, attestation = finalize(draft, Path(args.allowed_root))
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        # Keep the reviewed dataset and audit metadata alongside the scored results.
        dataset_file = out / "reviewed_dataset.json"
        dataset_file.write_text(json.dumps(dataset, indent=2) + "\n", encoding="utf-8")
        cases, ctx = load_cases(dataset_file, Path(args.allowed_root))
        rows, summary = evaluate_real(cases, ctx)
        write_real(rows, summary, out)
        (out / "curator_attestation.json").write_text(json.dumps(attestation, indent=2) + "\n", encoding="utf-8")
        print("M07_PHASE3_REVIEWED_LOCAL_EVALUATION_COMPLETE")
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
