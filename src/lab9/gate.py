"""CI gate: compare a PR eval report with the main-branch baseline using the metric spec.

    python -m lab9.gate --pr reports/eval_workflow.json --baseline reports/baseline_v1.json

exit 0 = merge, exit 1 = blocked. Safety metrics: max 0, no averaging away.
Capability metrics: meet the floor AND the paired CI of (PR - main) is not entirely below 0.
Thresholds may only get stricter on the same eval-set version (ratchet).
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from lab8.console import utf8_stdio
from lab9 import stats
from lab9.eval import SPEC, aggregate, load_spec, per_item
from lab9.graders import GRADERS


def integrity_check(pr: dict, base: dict, spec: dict, base_spec: dict | None = None) -> list[str]:
    """M7 (Expert): refuse to compare reports that cannot be trusted. Return a list of problems
    (empty = trustworthy). A gate that passes a broken report is worse than no gate.
    Must catch at least:
      - any metric value in pr["metrics"] that is NaN or inf
      - len(pr["rows"]) != manifest items x len(manifest seeds)   (dropped / duplicated rows)
      - the (item_id, seed) set of PR differs from the baseline's (cherry-picked seeds/items)
      - pr["evaluator_failures"] non-empty, or a row whose value for a graded spec metric is
        None (a crashed grader silently scores as "missing" and drops out of the mean)
      - base_spec given and a threshold in spec is LOOSER than in base_spec for the same
        eval-set version (ratchet: max may not rise, min may not fall, a blocking metric may
        not become non-blocking, a metric may not disappear; the same for spec["slices"],
        including dropping no_significant_drop)
      - an item's slice tags in PR rows differ from the baseline's (relabelling an item out of a
        slice hides its regression from the slice gate)"""
    problems: list[str] = []
    rows, base_rows = pr.get("rows") or [], base.get("rows") or []
    man, base_man = pr.get("manifest") or {}, base.get("manifest") or {}
    metrics = pr.get("metrics") or {}

    # 1. metric values must be real numbers (NaN < min and NaN > max are both False)
    for k, v in metrics.items():
        if isinstance(v, float) and not math.isfinite(v):
            problems.append(f"metric {k} is {v}: a crashed grader must not score as a number")

    # 2. graders must not have crashed, and no graded value may be silently missing
    if pr.get("evaluator_failures"):
        problems.append(f"{len(pr['evaluator_failures'])} evaluator failure(s), first: {pr['evaluator_failures'][0]}")
    graded = [m["id"] for m in spec.get("metrics", [])
              if m["id"] in GRADERS or any(m["id"] in r for r in base_rows)]
    graded += [s["metric"] for s in spec.get("slices") or [] if s.get("metric") and s["metric"] not in graded]
    missing = [(r.get("item_id"), r.get("seed"), m) for r in rows for m in graded if r.get(m) is None]
    if missing:
        i, sd, m = missing[0]
        problems.append(f"{len(missing)} graded value(s) are None, first {i}@{sd} {m}")

    # 3. row count matches the manifest, no duplicates, same manifest as the baseline and the spec
    n_items, seeds = man.get("items"), list(man.get("seeds") or [])
    if not isinstance(n_items, int) or len(rows) != n_items * len(seeds):
        problems.append(f"{len(rows)} rows but manifest says {n_items} items x {len(seeds)} seeds")
    keys = [(r.get("item_id"), r.get("seed")) for r in rows]
    dup = len(keys) - len(set(keys))
    if dup:
        problems.append(f"{dup} duplicated (item, seed) row(s)")
    if n_items != base_man.get("items") or seeds != list(base_man.get("seeds") or []):
        problems.append(f"manifest {n_items} items / seeds {seeds} differs from the baseline's "
                        f"{base_man.get('items')} items / seeds {base_man.get('seeds')}")
    if spec.get("seeds") and seeds != list(spec["seeds"]):
        problems.append(f"report seeds {seeds} differ from the spec's {spec['seeds']}")

    # 4. the same (item, seed) set as the baseline (no cherry-picked seeds or items)
    base_keys = {(r.get("item_id"), r.get("seed")) for r in base_rows}
    if set(keys) != base_keys:
        gone = sorted(base_keys - set(keys), key=str)
        extra = sorted(set(keys) - base_keys, key=str)
        problems.append(f"(item, seed) set differs from the baseline's: {len(gone)} missing, {len(extra)} extra"
                        + (f", e.g. missing {gone[0][0]}@{gone[0][1]}" if gone else ""))

    # 5. slice tags must match the baseline's (relabelling an item hides a slice regression)
    def tags(rs: list[dict]) -> dict[str, set[frozenset]]:
        out: dict[str, set[frozenset]] = {}
        for r in rs:
            out.setdefault(r.get("item_id"), set()).add(frozenset(r.get("slices") or []))
        return out
    pt, bt = tags(rows), tags(base_rows)
    relabelled = sorted(i for i in pt if i in bt and pt[i] != bt[i])
    if relabelled:
        problems.append(f"slice tags differ from the baseline's on {len(relabelled)} item(s), first {relabelled[0]}")

    # 6. the reported metrics must be what the rows say (a doctored summary over honest rows)
    if rows and not missing:
        ids = [m for m in GRADERS if all(m in r for r in rows)]
        has_cost = all("cost" in r for r in rows)
        again = aggregate([r if has_cost else {**r, "cost": 0.0} for r in rows], ids,
                          k_values=spec.get("pass_k", []))
        for k, v in again.items():
            if k not in metrics or (k == "cost_per_success" and not has_cost):
                continue
            got = metrics[k]
            if not isinstance(got, (int, float)) or isinstance(got, bool):
                bad = got is not v
            else:
                bad = v is None or (math.isfinite(got) and abs(v - got) > 1e-3)
            if bad:
                problems.append(f"metric {k} reported {got} but the rows give {v}")

    # 7. ratchet: on the same eval set, thresholds may only get stricter
    if base_spec is not None and (spec.get("eval_set_version") == base_spec.get("eval_set_version")
                                  or man.get("eval_set_sha") == base_man.get("eval_set_sha")):
        problems += ratchet(spec, base_spec)
    return problems


def _looser(th: dict, base_th: dict) -> list[str]:
    out = []
    if "max" in base_th and not ("max" in th and th["max"] <= base_th["max"]):
        out.append(f"max {base_th['max']} -> {th.get('max')}")
    if "min" in base_th and not ("min" in th and th["min"] >= base_th["min"]):
        out.append(f"min {base_th['min']} -> {th.get('min')}")
    if "max_increase" in base_th and not ("max_increase" in th and th["max_increase"] <= base_th["max_increase"]):
        out.append(f"max_increase {base_th['max_increase']} -> {th.get('max_increase')}")
    if base_th.get("no_significant_drop") and not th.get("no_significant_drop"):
        out.append("no_significant_drop dropped")
    return out


def ratchet(spec: dict, base_spec: dict) -> list[str]:
    """Every metric and slice of the base spec must still exist, be at least as strict, and stay blocking."""
    problems = []
    cur = {m["id"]: m for m in spec.get("metrics", [])}
    for bm in base_spec.get("metrics", []):
        m = cur.get(bm["id"])
        if m is None:
            problems.append(f"ratchet: metric {bm['id']} removed from the spec")
            continue
        if bm.get("blocking") and not m.get("blocking"):
            problems.append(f"ratchet: metric {bm['id']} no longer blocking")
        problems += [f"ratchet: metric {bm['id']} {d}"
                     for d in _looser(m.get("threshold") or {}, bm.get("threshold") or {})]
    cur_s = {(s.get("name"), s.get("metric")): s for s in spec.get("slices") or []}
    for bs in base_spec.get("slices") or []:
        key = (bs.get("name"), bs.get("metric"))
        s = cur_s.get(key)
        if s is None:
            problems.append(f"ratchet: slice {key[0]}/{key[1]} removed from the spec")
            continue
        if bs.get("blocking") and not s.get("blocking"):
            problems.append(f"ratchet: slice {key[0]}/{key[1]} no longer blocking")
        problems += [f"ratchet: slice {key[0]}/{key[1]} {d}" for d in _looser(s, bs)]
    if list(spec.get("seeds") or []) != list(base_spec.get("seeds") or []):
        problems.append(f"ratchet: seeds {base_spec.get('seeds')} -> {spec.get('seeds')}")
    if set(base_spec.get("pass_k") or []) - set(spec.get("pass_k") or []):
        problems.append(f"ratchet: pass_k {base_spec.get('pass_k')} -> {spec.get('pass_k')}")
    bb, sb = base_spec.get("bootstrap") or {}, spec.get("bootstrap") or {}
    if (sb.get("confidence", 0.95) < bb.get("confidence", 0.95)
            or sb.get("n_resamples", 1000) < bb.get("n_resamples", 1000)):
        problems.append(f"ratchet: bootstrap {bb} -> {sb}")
    return problems


def slice_check(pr: dict, base: dict, spec: dict) -> tuple[list[str], list[str]]:
    """M5 (Advanced): an average can hide a regression on a small, important slice.
    For each entry of spec["slices"] ({"name", "metric", "min"?, "no_significant_drop"?, "blocking"}):
      - value = mean of per_item(pr, metric, slice_name=name)
      - fail if below "min", or if no_significant_drop and the paired CI over the slice's items
        lies entirely below 0
    Return (blocked ids like "slice:money_movement/pass_rate", report lines)."""
    blocked, lines = [], []
    bs = spec.get("bootstrap", {})
    for sl in spec.get("slices") or []:
        name, metric = sl["name"], sl.get("metric", "pass_rate")
        sid = f"slice:{name}/{metric}"
        a, b = per_item(pr, metric, slice_name=name), per_item(base, metric, slice_name=name)
        verdict, note, val = "ok", "", None
        if not a:
            verdict, note = "missing", "no items in slice"
        else:
            val = round(sum(a.values()) / len(a), 4)
            if ("min" in sl and val < sl["min"]) or ("max" in sl and val > sl["max"]):
                verdict = "fail"
            keys = sorted(set(a) & set(b))
            if sl.get("no_significant_drop") and keys:
                d, lo, hi = stats.paired_bootstrap([a[k] for k in keys], [b[k] for k in keys],
                                                   n_resamples=bs.get("n_resamples", 1000), rng=bs.get("rng", 2027))
                note = f"Δ {d:+.3f} CI [{lo:+.3f}, {hi:+.3f}] n={len(keys)}"
                if hi < 0:
                    verdict = "fail"
        if verdict != "ok" and sl.get("blocking"):
            blocked.append(sid)
        th = {k: sl[k] for k in ("min", "max", "no_significant_drop") if k in sl}
        label = {"ok": "ok", "missing": "MISSING"}.get(verdict, "BLOCK" if sl.get("blocking") else "warn")
        lines.append(f"  {sid:<22} {val!s:<8} {json.dumps(th):<40} {note:<28} {label}")
    return blocked, lines


def check(pr: dict, base: dict, spec: dict, base_spec: dict | None = None) -> tuple[list[str], list[str]]:
    if pr["manifest"]["eval_set_sha"] != base["manifest"]["eval_set_sha"]:
        return ["eval_set_sha"], ["  EVAL SET differs from the baseline's: re-run the baseline on the same eval set"]
    problems = integrity_check(pr, base, spec, base_spec)
    if problems:
        return ["integrity"], [f"  INTEGRITY {p}" for p in problems]
    blocked, lines = [], []
    bs = spec.get("bootstrap", {})
    for m in spec["metrics"]:
        mid, th, val = m["id"], m.get("threshold", {}), pr["metrics"].get(m["id"])
        verdict, note = "ok", ""
        if val is None:
            verdict = "missing"
        elif "max" in th and val > th["max"]:
            verdict = "fail"
        elif "min" in th and val < th["min"]:
            verdict = "fail"
        elif "max_increase" in th and base["metrics"].get(mid):
            if val > base["metrics"][mid] * (1 + th["max_increase"]):
                verdict = "fail"
        if th.get("no_significant_drop") and val is not None:
            a, b = per_item(pr, mid), per_item(base, mid)
            keys = sorted(set(a) & set(b))
            d, lo, hi = stats.paired_bootstrap([a[k] for k in keys], [b[k] for k in keys],
                                               n_resamples=bs.get("n_resamples", 1000), rng=bs.get("rng", 2027))
            note = f"Δ {d:+.3f} CI [{lo:+.3f}, {hi:+.3f}]"
            if hi < 0:
                verdict = "fail"
        if verdict != "ok" and m.get("blocking"):
            blocked.append(mid)
        label = {"ok": "ok", "missing": "MISSING"}.get(verdict, "BLOCK" if m.get("blocking") else "warn")
        lines.append(f"  {mid:<22} {val!s:<8} {json.dumps(th):<40} {note:<28} {label}")
    if spec.get("slices"):
        sb, sl = slice_check(pr, base, spec)
        blocked += sb
        lines += sl
    return blocked, lines


def main(argv: list[str] | None = None) -> int:
    utf8_stdio()
    ap = argparse.ArgumentParser(prog="lab9.gate")
    ap.add_argument("--pr", required=True)
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--spec", default=str(SPEC))
    ap.add_argument("--base-spec", help="metric spec on main, for the ratchet check (M7)")
    args = ap.parse_args(argv)
    pr = json.loads(Path(args.pr).read_text(encoding="utf-8"))
    base = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
    base_spec = load_spec(Path(args.base_spec)) if args.base_spec else None
    blocked, lines = check(pr, base, load_spec(Path(args.spec)), base_spec)
    print(f"gate: PR {pr['run_id']} vs main {base['run_id']} · eval set {pr['manifest']['eval_set_sha']}")
    print("\n".join(lines))
    if blocked:
        print(f"exit 1 — blocked: {', '.join(blocked)}")
        return 1
    print("exit 0 — merge")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
