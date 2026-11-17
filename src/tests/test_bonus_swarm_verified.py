'''\
Tests for Bonus B3 – swarm with verifier (swarm_verified).
We run the benchmark with the extra shape and check that the verifier
adds a ``verifier_override`` event when the seed triggers the known weakness.
'''\

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lab8.app import prepare_store
from lab8.benchmark import main as benchmark_main

# Helper to invoke the benchmark programmatically
def run_benchmark(tmp_path: Path, seeds: str = "5") -> Path:
    store_file = tmp_path / "store.sqlite"
    prepare_store(store_file)
    out_file = tmp_path / "bonus_swarm_verified.json"
    # Build command arguments list similar to CLI
    args = [
        "--shapes",
        "swarm,swarm_verified",
        "--extra-shape",
        "swarm_verified=bonus.swarm_verified:run_claim",
        "--seeds",
        seeds,
        "--out",
        str(out_file),
    ]
    benchmark_main(args)
    return out_file

def test_swarm_verified_verifier_override(tmp_path: Path):
    out_path = run_benchmark(tmp_path, seeds="5")
    report = json.loads(out_path.read_text(encoding="utf-8"))
    # report is a dict keyed by shape name; each value is a list of trial dicts
    assert "swarm_verified" in report
    trials = report["swarm_verified"]
    # At least one trial should contain a verifier_override event in its trace
    found = False
    for trial in trials:
        trace_path = Path(trial["trace_path"])
        trace = json.loads(trace_path.read_text(encoding="utf-8"))
        events = [e["kind"] for e in trace["events"]]
        if "verifier_override" in events:
            found = True
            break
    assert found, "No verifier_override event found in any trial"

def test_swarm_verified_pass_rate_matches_swarm(tmp_path: Path):
    # Run both shapes together and compare pass_rate metrics
    out_path = run_benchmark(tmp_path, seeds="5,6")
    report = json.loads(out_path.read_text(encoding="utf-8"))
    # Extract pass_rate from metrics summary (lab8.metrics.summarize already aggregated)
    # The report contains per‑shape aggregated stats under key "summary"
    assert "summary" in report
    summary = report["summary"]
    swarm_pass = summary["swarm"]["pass_rate"]
    verified_pass = summary["swarm_verified"]["pass_rate"]
    # The verifier should not change the pass/fail decisions
    assert abs(swarm_pass - verified_pass) < 1e-9
