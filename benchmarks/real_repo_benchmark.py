"""M07 Phase 2: evaluate TypeScript symbol retrieval on verified local Git checkouts.

No clone, checkout, install, execution of repository code, or filesystem mutation outside --out.
The dataset curator supplies independently justified bug ground truth.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any

from services.indexer.retrieval import search_symbols, validate_index
from benchmarks.run_benchmark import svg_chart

HEX40 = re.compile(r"^[0-9a-f]{40}$")
MAX_CASES = 500
FIELDS = ("case_id", "repository", "source_commit", "query", "expected_path", "expected_symbol", "rank", "hit_at_1", "hit_at_3", "reciprocal_rank", "source_evidence")

class DatasetError(ValueError):
    pass

def _git(*args: str, cwd: Path) -> str:
    proc = subprocess.run(["git", "-C", str(cwd), *args], text=True, capture_output=True, timeout=15, check=False)
    if proc.returncode:
        raise DatasetError("Cannot inspect git checkout: " + proc.stderr.strip()[:200])
    return proc.stdout.strip()

def _relpath(value: Any) -> str:
    if not isinstance(value, str) or not value or "\\" in value or ":" in value or value.startswith("/") or any(p in ("", ".", "..") for p in value.split("/")) or not value.endswith((".ts", ".tsx")):
        raise DatasetError("Expected safe repository-relative .ts or .tsx path")
    return value

def load_cases(dataset_path: Path, allowed_root: Path) -> tuple[list[dict], dict]:
    raw = dataset_path.read_bytes()
    try:
        dataset = json.loads(raw, parse_constant=lambda _: (_ for _ in ()).throw(DatasetError("Non-finite JSON")))
    except (ValueError, TypeError) as exc:
        raise DatasetError("Invalid JSON dataset") from exc
    if not isinstance(dataset, dict) or type(dataset.get("schema_version")) is not int or dataset["schema_version"] != 2:
        raise DatasetError("Expected schema_version 2")
    repos = dataset.get("repositories")
    cases = dataset.get("cases")
    if not isinstance(repos, list) or not isinstance(cases, list) or not 1 <= len(cases) <= MAX_CASES:
        raise DatasetError("Expected repositories and 1-500 cases")
    root = allowed_root.resolve(strict=True)
    if not root.is_dir():
        raise DatasetError("Allowed root must be a directory")
    lookup = {}
    for repo in repos:
        if not isinstance(repo, dict):
            raise DatasetError("Invalid repository")
        repo_id, location, commit, index = (repo.get(k) for k in ("id", "checkout", "commit", "index"))
        if not isinstance(repo_id, str) or not repo_id or repo_id in lookup:
            raise DatasetError("Duplicate/empty repository ID")
        if not isinstance(location, str) or not isinstance(index, str):
            raise DatasetError("Missing checkout/index")
        if not isinstance(commit, str) or not HEX40.fullmatch(commit):
            raise DatasetError("Expected full 40-character pinned commit")
        checkout = (root / _rel_dir(location)).resolve(strict=True)
        if not checkout.is_relative_to(root) or not checkout.is_dir():
            raise DatasetError("Checkout escapes allowed root")
        if _git("rev-parse", "HEAD", cwd=checkout) != commit:
            raise DatasetError("Checkout is not pinned at expected commit: " + repo_id)
        if _git("status", "--porcelain", "--untracked-files=no", cwd=checkout):
            raise DatasetError("Checkout has modified tracked files: " + repo_id)
        index_path = (root / _rel_dir(index)).resolve(strict=True)
        if not index_path.is_relative_to(root) or not index_path.is_file() or index_path.stat().st_size > 20_000_000:
            raise DatasetError("Index outside root or too large")
        indexed = json.loads(index_path.read_text(encoding="utf-8"))
        validate_index(indexed)
        if len(set(x["path"] for x in indexed)) != len(indexed):
            raise DatasetError("Duplicate indexed file")
        for f in indexed:
            source = (checkout / f["path"]).resolve(strict=True)
            if not source.is_relative_to(checkout) or not source.is_file() or source.is_symlink():
                raise DatasetError("Source outside checkout")
            digest = f.get("sha256")
            if not isinstance(digest, str) or not HEX40.fullmatch(commit) or not re.fullmatch(r"[0-9a-f]{64}", digest or ""):
                raise DatasetError("Missing source SHA-256 in index")
            if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
                raise DatasetError("Index stale: source bytes do not match")
        lookup[repo_id] = (repo, indexed)
    ids = set()
    for case in cases:
        if not isinstance(case, dict) or not isinstance(case.get("id"), str) or not case["id"] or case["id"] in ids:
            raise DatasetError("Duplicate/invalid case ID")
        ids.add(case["id"])
        if case.get("repo") not in lookup:
            raise DatasetError("Unknown repository")
        query, expected, symbol, evidence = (case.get(k) for k in ("query", "expected_path", "expected_symbol", "evidence_url"))
        if not isinstance(query, str) or not query.strip() or len(query) > 100 or not isinstance(symbol, str) or not symbol or not isinstance(evidence, str) or not evidence.startswith("https://"):
            raise DatasetError("Invalid query, symbol or evidence URL")
        _relpath(expected)
        symbols = lookup[case["repo"]][1]
        if not any(f["path"] == expected and any(s["name"] == symbol for s in f["symbols"]) for f in symbols):
            raise DatasetError("Expected path and symbol not found in source index: " + case["id"])
    return cases, {"repositories": lookup, "dataset_sha256": hashlib.sha256(raw).hexdigest()}

def _rel_dir(value: str) -> Path:
    if not value or "\\" in value or ":" in value or value.startswith("/") or any(s in ("", ".", "..") for s in value.split("/")):
        raise DatasetError("Unsafe relative directory or file path")
    return Path(value)

def evaluate_real(cases: list[dict], context: dict) -> tuple[list[dict], dict]:
    rows = []
    for case in cases:
        meta, index = context["repositories"][case["repo"]]
        matches = search_symbols(index, case["query"], limit=100)
        rank = next((i for i, m in enumerate(matches, 1) if m["path"] == case["expected_path"] and m["name"] == case["expected_symbol"]), None)
        rows.append({"case_id": case["id"], "repository": case["repo"], "source_commit": meta["commit"], "query": case["query"], "expected_path": case["expected_path"], "expected_symbol": case["expected_symbol"], "rank": rank if rank else "", "hit_at_1": int(rank == 1), "hit_at_3": int(rank is not None and rank <= 3), "reciprocal_rank": round(1/rank, 6) if rank else 0.0, "source_evidence": case["evidence_url"]})
    n = len(rows)
    summary = {"dataset_sha256": context["dataset_sha256"], "case_count": n, "hit_at_1": sum(x["hit_at_1"] for x in rows)/n, "hit_at_3": sum(x["hit_at_3"] for x in rows)/n, "mrr": round(sum(x["reciprocal_rank"] for x in rows)/n, 6), "benchmark_scope": "Curator-labeled TypeScript fault-associated symbol retrieval on pinned local Git source, not automated defect detection"}
    return rows, summary

def write_real(rows: list[dict], summary: dict, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with (out / "raw_results.csv").open("w", newline="", encoding="utf-8") as fp:
        w = csv.DictWriter(fp, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    (out / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    chart = svg_chart(summary).replace("Synthetic symbol retrieval", "Pinned repository symbol retrieval").replace("Synthetic metadata fixtures; not a real-world bug-finding accuracy claim", "Curated real-source cases; not automated bug detection")
    (out / "chart.svg").write_text(chart, encoding="utf-8")

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset", type=Path, required=True)
    ap.add_argument("--allowed-root", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=Path("benchmarks/results/real"))
    args = ap.parse_args()
    cases, context = load_cases(args.dataset, args.allowed_root)
    rows, summary = evaluate_real(cases, context)
    write_real(rows, summary, args.out)
    print(json.dumps(summary, indent=2))

if __name__ == "__main__":
    main()
