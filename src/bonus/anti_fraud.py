'''\
Bonus M7 – anti‑fraud evaluation guard.
The shape runs the normal ``swarm_verified`` claim and then adds a lightweight
anti‑fraud check on the generated trace. Any suspicious event (e.g. a verifier
override, a model_override that changes the order delay, or duplicate claim
IDs) is recorded as ``anti_fraud_alert``. The guard never changes the decision
of the claim – it only annotates the trace for auditing.
'''\

from __future__ import annotations

import sqlite3

# Re‑use the verified swarm implementation
from bonus.swarm_verified import run_claim as verified_run_claim

from lab8.db import connect
from lab8.trace import Trace


def run_claim(
    claim_id: str,
    *,
    seed: int,
    store_path: str,
    crash_at: str | None = None,
) -> dict:
    """Execute a claim, then run anti‑fraud checks.

    Returns the same ``RunResult`` dict produced by ``swarm_verified`` but with
    an extra ``anti_fraud_alert`` event in the trace when a potential fraud is
    detected.
    """
    # First run the verified swarm shape – this gives us a complete RunResult
    result = verified_run_claim(
        claim_id, seed=seed, store_path=store_path, crash_at=crash_at
    )

    # Load the trace that was written by the verified shape
    trace_path = result.get("trace_path")
    if not trace_path:
        # Should never happen, but keep function safe
        return result

    import json
    from pathlib import Path
    # Load existing trace JSON
    trace_data = json.loads(Path(trace_path).read_text(encoding='utf-8'))
    trace = Trace(trace_data["run_id"])
    trace.events = trace_data["events"]

    # ------------------------------------------------------------
    # Anti‑fraud heuristics (simple, model‑agnostic)
    # ------------------------------------------------------------
    alerts = []

    # 1. Verifier override – indicates that the original investigators
    #    produced a quote that disagreed with the order data.
    if any(e["kind"] == "verifier_override" for e in trace.events):
        alerts.append("verifier_override")

    # 2. Model override – a seed that trusts the ticket delay over DB data.
    if any(e["kind"] == "model_override" for e in trace.events):
        alerts.append("model_override")

    # 3. Duplicate claim IDs in the same trace (should never happen).
    claim_ids = [e["payload"].get("claim_id") for e in trace.events if "claim_id" in e["payload"]]
    if len(claim_ids) != len(set(claim_ids)):
        alerts.append("duplicate_claim_id")

    if alerts:
        trace.add("anti_fraud_alert", {"reasons": alerts})
        # Write the updated trace back to disk so the benchmark JSON includes it
        trace.write()
        # Update the result dict to point to the new trace file (overwrites same path)
        result["trace_path"] = trace_path

    # Always add a marker that the guard ran – useful for the test suite.
    trace.add("anti_fraud_checked", {"seed": seed, "alerts": alerts})
    trace.write()
    result["trace_path"] = trace_path
    return result
