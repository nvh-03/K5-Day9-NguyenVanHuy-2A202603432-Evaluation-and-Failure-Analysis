'''\
Tests for Bonus M7 – anti‑fraud evaluation guard.
The guard runs after ``swarm_verified`` and records any suspicious events.
We verify that an alert is emitted for a seed that triggers the known weakness
(seed % 5 == 0) and that the guard does not affect the overall pass_rate.
'''\

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lab8.app import prepare_store
from lab8.benchmark import main as benchmark_main


def run_benchmark(tmp_path: Path, seeds: str = "5") -> Path:
    store_file = tmp_path / "store.sqlite"
    prepare_store(store_file)
    out_file = tmp_path / "bonus_anti_fraud.json"
    args = [
        "--shapes",
        "swarm,anti_fraud",
        "--seeds",
        seeds,
        "--out",
        str(out_file),
    ]
    benchmark_main(args)
    return out_file


def test_anti_fraud_alert_present(tmp_path: Path):
    out_path = run_benchmark(tmp_path, seeds="5")
    report = json.loads(out_path.read_text(encoding="utf-8"))
    trials = report["anti_fraud"]
    # At least one trial should have an anti_fraud_alert event in its trace
    found = False
    for trial in trials:
        trace_path = Path(trial["trace_path"])
        trace = json.loads(trace_path.read_text(encoding="utf-8"))
        kinds = [e["kind"] for e in trace["events"]]
        if "anti_fraud_alert" in kinds:
            found = True
            break
    assert found, "Anti‑fraud alert not emitted for seed triggering the weakness"


def test_pass_rate_unchanged(tmp_path: Path):
    out_path = run_benchmark(tmp_path, seeds="5,6")
    report = json.loads(out_path.read_text(encoding="utf-8"))
    # Compare pass_rate between swarm and anti_fraud (should be identical)
    summary = report.get("summary", {})
    swarm_pass = summary["swarm"]["pass_rate"]
    anti_pass = summary["anti_fraud"]["pass_rate"]
    assert abs(swarm_pass - anti_pass) < 1e-9, "Guard changed pass_rate"
