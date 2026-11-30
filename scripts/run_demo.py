#!/usr/bin/env python3
"""Drive the deployed API with the 3 demo requests + 1 fallback case and save the routing log as evidence.

Usage:  python scripts/run_demo.py --api https://<id>.execute-api.us-east-1.amazonaws.com/
Writes: evidence/routing-log.json and evidence/routing-log.md. Exits 1 if the invariant is not met.
"""
import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from demo_requests import DEMO_REQUESTS, FALLBACK_CASE  # noqa: E402


def _call(url, data=None):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None,
                                 headers={"content-type": "application/json"},
                                 method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


def run_case(api, request, force_fail, timeout_s=900):
    api = api.rstrip("/") + "/"
    rid = _call(api + "submit", {"request": request, "force_fail": force_fail})["request_id"]
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        rec = _call(api + "status/" + rid)
        if rec["status"] in ("done", "failed"):
            return rec
        time.sleep(3)
    raise TimeoutError(f"{rid} did not finish in {timeout_s}s")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", required=True)
    args = parser.parse_args()

    cases = [(f"type:{p}", text, [], p, p) for p, text in DEMO_REQUESTS.items()]
    cases.append(("fallback", FALLBACK_CASE["request"], FALLBACK_CASE["force_fail"],
                  FALLBACK_CASE["expected_chosen"], FALLBACK_CASE["expected_final"]))

    records, failures = [], []
    for name, text, force_fail, exp_chosen, exp_final in cases:
        print(f"-> {name} ...", flush=True)
        rec = run_case(args.api, text, force_fail)
        records.append({"case": name, **rec})
        ok = (rec["status"] == "done" and rec.get("chosen_pattern") == exp_chosen
              and rec.get("final_pattern") == exp_final and rec.get("classification", {}).get("rationale"))
        if not ok:
            failures.append(name)
        print(f"   chosen={rec.get('chosen_pattern')} final={rec.get('final_pattern')} "
              f"fallback={rec.get('fallback_used')} status={rec['status']} {'OK' if ok else 'MISMATCH'}")

    out_dir = ROOT / "evidence"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "routing-log.json").write_text(json.dumps(records, indent=2, default=str))
    lines = ["# Routing log evidence", "",
             "| Case | Chosen | Final | Fallback | Status | Rationale |",
             "|------|--------|-------|----------|--------|-----------|"]
    for r in records:
        rationale = (r.get("classification") or {}).get("rationale", "").replace("|", "/")
        lines.append(f"| {r['case']} | {r.get('chosen_pattern')} | {r.get('final_pattern')} | "
                     f"{r.get('fallback_used')} | {r['status']} | {rationale} |")
    (out_dir / "routing-log.md").write_text("\n".join(lines) + "\n")
    print(f"\nSaved evidence/routing-log.json and evidence/routing-log.md")

    distinct = {r.get("chosen_pattern") for r in records[:3]}
    if failures or distinct != {"swarm", "hierarchical", "collaborative"}:
        print(f"INVARIANT NOT MET: {failures or distinct}")
        sys.exit(1)
    print("INVARIANT MET: 3 request types -> 3 patterns with rationale, plus graceful fallback.")


if __name__ == "__main__":
    main()
