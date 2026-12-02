"""Reproducible M07 symbol localization benchmark. Does not execute fixture code.

Run from repository root: python -m benchmarks.run_benchmark
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import statistics
import time
from pathlib import Path

from services.indexer.retrieval import search_symbols, validate_index

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / "fixtures" / "known_bugs.json"
FIELDNAMES = ["case_id", "repository", "query", "expected_path", "expected_symbol", "rank", "hit_at_1", "hit_at_3", "reciprocal_rank", "latency_ms"]


def load_fixture(path: Path) -> dict:
    data = path.read_bytes()
    obj = json.loads(data)
    if obj.get("schema_version") != 1:
        raise ValueError("Unsupported fixture schema")
    repos = {}
    for repo in obj["repositories"]:
        name = repo["id"]
        if name in repos or not name:
            raise ValueError("Duplicate or empty repository")
        validate_index(repo["files"])
        repos[name] = repo["files"]
    seen = set()
    for case in obj["cases"]:
        if case["id"] in seen or case["repo"] not in repos:
            raise ValueError("Duplicate case or unknown repository")
        seen.add(case["id"])
        if not isinstance(case["query"], str) or not case["query"].strip():
            raise ValueError("Missing query")
        if not any(s["name"] == case["expected_symbol"] and f["path"] == case["expected_path"] for f in repos[case["repo"]] for s in f["symbols"]):
            raise ValueError("Expected symbol not present in indexed fixture")
    if not seen:
        raise ValueError("Fixture must contain cases")
    return obj


def evaluate(data: dict, *, repetitions: int = 1) -> tuple[list[dict], dict]:
    if not isinstance(repetitions, int) or not 1 <= repetitions <= 100:
        raise ValueError("repetitions must be 1-100")
    repos = {r["id"]: r["files"] for r in data["repositories"]}
    records = []
    for case in data["cases"]:
        elapsed = []
        for _ in range(repetitions):
            begin = time.perf_counter_ns()
            results = search_symbols(repos[case["repo"]], case["query"], limit=100)
            elapsed.append((time.perf_counter_ns() - begin) / 1e6)
        rank = next((i for i, r in enumerate(results, 1) if r["path"] == case["expected_path"] and r["name"] == case["expected_symbol"]), None)
        records.append({
            "case_id": case["id"], "repository": case["repo"], "query": case["query"],
            "expected_path": case["expected_path"], "expected_symbol": case["expected_symbol"],
            "rank": rank or "", "hit_at_1": int(rank == 1), "hit_at_3": int(rank is not None and rank <= 3),
            "reciprocal_rank": round(1 / rank, 6) if rank else 0,
            "latency_ms": round(statistics.median(elapsed), 6),
        })
    count = len(records)
    metrics = {
        "case_count": count,
        "hit_at_1": sum(r["hit_at_1"] for r in records) / count,
        "hit_at_3": sum(r["hit_at_3"] for r in records) / count,
        "mrr": sum(r["reciprocal_rank"] for r in records) / count,
        "median_latency_ms": round(statistics.median(r["latency_ms"] for r in records), 6),
        "repetitions": repetitions,
        "benchmark_scope": "Synthetic indexed symbol localization; no bug detection or patch correctness evaluated",
    }
    return records, metrics


def svg_chart(metrics: dict) -> str:
    items = [("Hit@1", metrics["hit_at_1"]), ("Hit@3", metrics["hit_at_3"]), ("MRR", metrics["mrr"])]
    bars = []
    for idx, (label, value) in enumerate(items):
        y = 92 + idx * 92
        width = round(value * 440, 2)
        bars.append(f'<text x="30" y="{y+21}" fill="#d9e3f0" font-size="16">{label}</text>')
        bars.append(f'<rect x="145" y="{y}" width="440" height="28" rx="6" fill="#26394d"/>')
        bars.append(f'<rect x="145" y="{y}" width="{width}" height="28" rx="6" fill="#46d9b0"/>')
        bars.append(f'<text x="599" y="{y+21}" fill="white" font-size="16">{value:.1%}</text>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="720" height="410" viewBox="0 0 720 410" role="img" aria-label="Symbol localization benchmark metrics">'
            '<rect width="720" height="410" fill="#101a28"/>'
            '<text x="30" y="43" fill="white" font-size="23" font-weight="bold">NEURALFORGE M07 | Synthetic symbol retrieval</text>'
            + ''.join(bars) + '<text x="30" y="380" fill="#9eb2c7" font-size="14">Synthetic metadata fixtures; not a real-world bug-finding accuracy claim</text></svg>')


def write_outputs(records: list[dict], metrics: dict, out: Path, fixture_sha256: str) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with (out / "raw_results.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(records)
    summary = {"fixture_sha256": fixture_sha256, **metrics}
    (out / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "chart.svg").write_text(svg_chart(metrics), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=FIXTURE)
    parser.add_argument("--out", type=Path, default=ROOT / "results")
    parser.add_argument("--repetitions", type=int, default=20)
    args = parser.parse_args()
    data = load_fixture(args.fixture)
    records, metrics = evaluate(data, repetitions=args.repetitions)
    digest = hashlib.sha256(args.fixture.read_bytes()).hexdigest()
    write_outputs(records, metrics, args.out, digest)
    print(json.dumps({"fixture_sha256": digest, **metrics}, indent=2))


if __name__ == "__main__":
    main()
